"""What shops need beside esp.py: a stock thing at another price, lists of goods, and price lines in a perk.

The game works out a price from the value in the record of a thing. A perk knows the player and the merchant, but
never the goods, so it changes the price of everything in a shop. One kind alone gets dearer only as a copy of our own.

    stock = goods(data / "Skyrim.esm", {0x013989}, {0x09CAFD}, 0x01E711)
    copy = dear(plugin, 0x1321, "SISteelSword115", stock.records[0x013989], "Steel Sword", 115)
    price_perk(plugin, 0x1301, "SIPrices", [Entry(SELL, 1.25, [on_the_player], [on_the_merchant])])
    shown(45, factors(speech=15)[0])                         # What the window asks for a steel sword

The bytes are those of the official files. How the program handles them was read in SkyrimSE.exe 1.7.104, and every
price seen in the running game agreed to the coin.
"""

from collections import namedtuple
from dataclasses import dataclass, field
import struct

from integration.esp import numbers, text
from records import iter_records


BUY, SELL = 8, 60  # Entry points of a perk: what the player pays, and what he gets
MULTIPLY = 3  # What a line does with its number. The stock game has one more way, by an actor value of the player
HIDDEN = bytes((0, 0, 1, 1, 1))  # No trait, level 0, one rank, playable and hidden, as MGEnthirVendorPerk (06BC37)
GOODS = {b"WEAP", b"ARMO", b"MISC", b"AMMO"}  # Kinds of record that a shop of ours looks at

Goods = namedtuple("Goods", "records sold")


def goods(master, wanted, chests, keyword):
    """What Skyrim.esm holds of the wanted things, and which things with this keyword can turn up in these chests.

    chests are numbers of CONT records. Their goods come from levelled lists, which can hold further lists. Only the
    first master is read. Of the 80 official files no other one adds a sword to these chests by its records.
    """
    records, lists, marked, todo = {}, {}, [], set()
    for record in iter_records([master], {b"CONT", b"LVLI", *GOODS}):
        number = int(record.key[-6:], 16)
        if record.kind == b"LVLI":
            lists[number] = [struct.unpack_from("<I", row, 4)[0] for row in record.fields.get(b"LVLO", ())]
        elif record.kind == b"CONT":
            if number in chests:
                todo |= {struct.unpack_from("<I", row)[0] for row in record.fields.get(b"CNTO", ())}
        elif keyword in words(record.fields):
            marked.append(number)
        if number in wanted:
            records[number] = record
    if missing := set(wanted) - records.keys():
        raise ValueError(f"the installed game lacks {', '.join(f'{number:06X}' for number in sorted(missing))}")
    seen = set()
    while todo:
        number = todo.pop()
        seen.add(number)
        todo |= set(lists.get(number, ())) - seen
    return Goods(records, [number for number in marked if number in seen])


def words(fields):
    """The numbers of the keywords in {field: [payload, ...]}."""
    return {word for row in fields.get(b"KWDA", ()) for word, in struct.iter_unpack("<I", row)}


def value(fields):
    """What a thing is worth. The first number in DATA, for a weapon as for armour and other things."""
    return struct.unpack_from("<I", fields[b"DATA"][0])[0]


def dear(plugin, number, editor_id, record, title, percent):
    """The same thing at so many percent of its value: a copy with a number and a name of our own.

    Weight, damage and keywords stay, so perks, weapon racks and merchants treat it like the real one.
    """
    if any(len(rows) != 1 for rows in record.fields.values()):
        raise ValueError(f"{editor_id}: the order of the fields is lost")
    fields = {tag: rows[0] for tag, rows in record.fields.items() if tag != b"EDID"}
    if {b"VMAD", b"EITM"} & fields.keys():
        raise ValueError(f"{editor_id}: enchanted or scripted goods are not copied")
    if fields.get(b"DESC", bytes(4)) != bytes(4):  # The number of a text in a table of the stock game. Zero is none
        raise ValueError(f"{editor_id}: this thing has a description")
    fields[b"FULL"] = text(title)
    if b"DESC" in fields:
        fields[b"DESC"] = b"\0"
    fields[b"DATA"] = numbers("I", (value(record.fields) * percent + 50) // 100) + fields[b"DATA"][4:]
    return plugin.add(record.kind, number, editor_id, list(fields.items()))


def listed(plugin, number, editor_id, forms):
    """A form list. RemoveItem takes so many of every kind on it with one call."""
    return plugin.add(b"FLST", number, editor_id, [(b"LNAM", numbers("I", form)) for form in forms])


@dataclass
class Entry:
    """One price line of a perk. esp.condition() makes the conditions. Those about a global belong to the player."""
    point: int  # BUY or SELL
    factor: float
    player: list = field(default_factory=list)
    merchant: list = field(default_factory=list)


def price_perk(plugin, number, editor_id, entries):
    """A perk that nobody sees. Whichever of its lines hold are multiplied, in any order.

    The program looks at them once, when the barter window opens.
    """
    fields = [(b"DESC", b"\0"), (b"DATA", HIDDEN)]
    for entry in entries:
        if entry.point not in (BUY, SELL) or not entry.factor > 0:
            raise ValueError(f"{editor_id}: a price is multiplied by a number above zero, not {entry}")
        fields += [(b"PRKE", bytes((2, 0, 0))), (b"DATA", bytes((entry.point, MULTIPLY, 2)))]
        for tab, conditions in enumerate((entry.player, entry.merchant)):
            fields += [(b"PRKC", bytes((tab,))), *conditions] if conditions else []
        fields += [(b"EPFT", b"\1"), (b"EPFD", numbers("f", entry.factor)), (b"PRKF", b"")]
    return plugin.add(b"PERK", number, editor_id, fields)


def entries(record):
    """The price lines that a perk really has, as price_perk() takes them."""
    found, part = [], None
    for tag, payload in record.fields:
        if tag == b"PRKE":
            part, tabs = {}, ([], [])
        elif part is None:
            continue
        elif tag == b"PRKC":
            tab = tabs[payload[0]]
        elif tag == b"CTDA":
            tab.append((tag, payload))
        elif tag == b"PRKF":
            point, *rest = part[b"DATA"]
            if point not in (BUY, SELL) or rest != [MULTIPLY, 2] or part[b"EPFT"] != b"\1":
                raise ValueError(f"{record} has a line that is no plain price line")
            found.append(Entry(point, *struct.unpack("<f", part[b"EPFD"]), *tabs))
            part = None
        else:
            part[tag] = payload
    return found


# What the barter window does with a value

def factors(speech, buying=1.0, selling=1.0):
    """What one piece costs and brings, as parts of its value. buying and selling come from perks.

    Asking has no upper limit. Nobody asks less than 1.05 of the value or pays more than all of it.
    """
    base = max(1.05, 3.3 - 1.3 * speech / 100)  # The stock settings fBarterMax and fBarterMin
    return max(base * buying, 1.05), min(min(1 / base, 0.95) * selling, 1.0)


def shown(worth, factor, buying=True):
    """The price of one piece in the window. Several cost so many times that."""
    price = worth * factor
    return int((max(price, 1) if buying else price) + 0.5)
