"""Real prices for integration/esp.py: price perks, dear copies of stock goods and shelves for a time of shortage.

A proposal, tried out in scratch. Everything here belongs into esp.py or branch_plugin.py. Layouts and field order are
those of the official files of version 44. Which tabs and functions exist was read in SkyrimSE.exe 1.7.104.

    goods = ordered(data, {0x013989: b"WEAP"})                     stock records with their fields in file order
    dear(plugin, 0xE10, "SISteelSword4", goods[0x013989], "Steel Sword", 4.0)
    price_perk(plugin, 0xE00, "SIPrices", [Entry(BUY, 4.0, owner=[...], merchant=[...])])
    listed(plugin, 0xE01, "SIAllSwords", forms)
"""

from dataclasses import dataclass, field
import mmap
import struct
import zlib

from integration.esp import AliasOf, Form, load, numbers, read_scripts, text
from records import iter_records


BUY, SELL = 8, 60  # Entry points Modify Buy Prices and Modify Sell Prices. Both have two tabs: perk owner, merchant
MULTIPLY, TIMES_ONE_PLUS = 3, 14  # x number, and x (1 + actor value x number)
# Condition functions by number, read from the table in SkyrimSE.exe
FUNCTIONS = {"GetIsID": 72, "GetInFaction": 71, "GetGlobalValue": 74, "GetInCurrentLoc": 359, "GetIsSex": 70}
COMPARE = ("==", "!=", ">", ">=", "<", "<=")
COMPRESSED, HEADER = 0x40000, struct.Struct("<4sIIIIHH")


# --- Stock records in file order

def _fields(raw):
    found, at, long = [], 0, None
    while at < len(raw):
        tag, size = struct.unpack_from("<4sH", raw, at)
        at += 6
        if tag == b"XXXX":
            long, = struct.unpack_from("<I", raw, at)
            at += size
            continue
        size, long = size if long is None else long, None
        found.append((tag, bytes(raw[at:at + size])))
        at += size
    return found


def ordered(master, wanted):
    """{number: [(field, payload) in file order]} of records that the stock master itself holds.

    wanted maps numbers to kinds of record. Reads Skyrim.esm only, so every form ID inside points at it too.
    """
    found, kinds = {}, set(wanted.values())
    with open(master, "rb") as stream, mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ) as data:
        at = 24 + struct.unpack_from("<I", data, 4)[0]
        while at < len(data):
            _, size, label = struct.unpack_from("<4sI4s", data, at)
            if label in kinds:
                pos, end = at + 24, at + size
                while pos < end:
                    kind, length, flags, form, _, version, _ = HEADER.unpack_from(data, pos)
                    if wanted.get(form) == kind:
                        raw = data[pos + 24:pos + 24 + length]
                        if version != 44:
                            raise ValueError(f"{kind.decode()} {form:06X} has the layout {version}, not 44")
                        found[form] = _fields(zlib.decompress(raw[4:]) if flags & COMPRESSED else raw)
                    pos += 24 + length
            at += size
    if missing := wanted.keys() - found.keys():
        raise ValueError(f"the installed game lacks {', '.join(f'{number:06X}' for number in sorted(missing))}")
    return found


def on_sale(master, chests, keywords):
    """Numbers of everything with one of these keywords that the lists of these chests can bring, in the files' order.

    chests are numbers of CONT records. Only Skyrim.esm is read, and in the 80 official files no other one adds a sword to a
    merchant of Whiterun, Riverwood or the caravans, apart from Hearthfire's wooden sword.
    """
    lists, words, todo = {}, {}, set()
    for record in iter_records([master], {b"CONT", b"LVLI", b"WEAP", b"ARMO", b"MISC", b"AMMO"}):
        number = int(record.key[-6:], 16)
        if record.kind == b"LVLI":
            lists[number] = [struct.unpack_from("<I", row, 4)[0] for row in record.fields.get(b"LVLO", ())]
        elif record.kind == b"CONT":
            if number in chests:
                todo |= {struct.unpack_from("<I", row)[0] for row in record.fields.get(b"CNTO", ())}
        else:
            words[number] = {form for row in record.fields.get(b"KWDA", ()) for form, in struct.iter_unpack("<I", row)}
    seen = set()
    while todo:
        number = todo.pop()
        seen.add(number)
        todo |= set(lists.get(number, ())) - seen
    return [number for number, held in words.items() if number in seen and held & set(keywords)]


# The price is the first number in DATA of a weapon, a piece of armour and a thing
def dear(plugin, number, editor_id, kind, fields, title, percent):
    """The same thing at so many percent of its price: a copy with our number, its name as plain text and a changed value.

    Everything else, keywords included, stays as in the stock game, so perks, racks and merchants treat it alike.
    """
    if any(tag in (b"VMAD", b"EITM") for tag, _ in fields):
        raise ValueError(f"{editor_id}: enchanted or scripted goods are not copied")
    out = []
    for tag, payload in fields:
        if tag == b"EDID":
            continue
        if tag == b"FULL":
            payload = text(title)
        elif tag == b"DESC":  # Skyrim.esm keeps texts in a table. Zero means none
            if payload != bytes(4):
                raise ValueError(f"{editor_id}: this one has a description")
            payload = b"\0"
        elif tag == b"DATA":
            value, = struct.unpack_from("<I", payload)
            payload = struct.pack("<I", (value * percent + 50) // 100) + payload[4:]
        out.append((tag, payload))
    return plugin.add(kind, number, editor_id, out)


def worth(fields):
    """The value of a stock item."""
    return struct.unpack_from("<I", next(payload for tag, payload in fields if tag == b"DATA"))[0]


# --- Lists

def listed(plugin, number, editor_id, forms):
    """A form list. RemoveItem takes everything on it out of a chest in one call."""
    return plugin.add(b"FLST", number, editor_id, [(b"LNAM", numbers("I", form)) for form in forms])


def shelf(plugin, number, editor_id, rows, chance_none=0, chance=None):
    """A levelled list that gives all of its rows, each (form, count). chance is a global that wins over chance_none."""
    fields = [(b"OBND", bytes(12)), (b"LVLD", numbers("B", chance_none)), (b"LVLF", numbers("B", 4))]
    fields += [(b"LVLG", numbers("I", chance))] if chance else []
    fields += [(b"LLCT", numbers("B", len(rows)))]
    return plugin.add(b"LVLI", number, editor_id, fields + [(b"LVLO", numbers("HHIHH", 1, 0, form, count, 0)) for form, count in rows])


# --- The perk

def condition(function, first=0, compare="==", value=1.0, either=False):
    """One condition on a tab. All of a tab have to hold, and either joins this one to the next by "or"."""
    flags = COMPARE.index(compare) << 5 | (1 if either else 0) | (4 if isinstance(value, Form) else 0)
    against = numbers("I", value) if isinstance(value, Form) else numbers("f", value)
    return b"CTDA", numbers("B3x4sH2xIIIIi", flags, against, FUNCTIONS[function], first, 0, 0, 0, -1)


@dataclass
class Entry:
    """One line of a price perk. With by=an actor value, the price is multiplied by 1 + that value x factor."""
    point: int  # BUY what the player pays, SELL what he gets
    factor: float
    owner: list = field(default_factory=list)  # Conditions on the player. Globals belong here
    merchant: list = field(default_factory=list)  # Conditions on the merchant
    by: int | None = None


def price_perk(plugin, number, editor_id, entries):
    """A perk that nobody sees: no name, no skill tree, playable and hidden as in MGEnthirVendorPerk (0006BC37)."""
    fields = [(b"DESC", b"\0"), (b"DATA", bytes((0, 0, 1, 1, 1)))]
    for entry in entries:
        if entry.point not in (BUY, SELL) or not entry.factor or entry.by is None and entry.factor < 0:
            raise ValueError("a price is multiplied by a number above zero")
        fields += [(b"PRKE", bytes((2, 0, 0))), (b"DATA", bytes((entry.point, MULTIPLY if entry.by is None else TIMES_ONE_PLUS, 2)))]
        for tab, conditions in ((0, entry.owner), (1, entry.merchant)):
            fields += [(b"PRKC", bytes((tab,))), *conditions] if conditions else []
        fields += [(b"EPFT", b"\1"), (b"EPFD", numbers("f", entry.factor))] if entry.by is None else [
            (b"EPFT", b"\2"), (b"EPFD", numbers("ff", entry.by, entry.factor))]
        fields.append((b"PRKF", b""))
    return plugin.add(b"PERK", number, editor_id, fields)


def steps(point, bits, step=1.1, owner=(), merchant=()):
    """Entries that together multiply by step ** n, where n is written in binary into these globals (each 0 or 1).

    Five globals and a step of 1.1 reach every price from x1 to x19 within five percent, without an actor value.
    """
    return [Entry(point, step ** (1 << i), [condition("GetGlobalValue", bit), *owner], list(merchant)) for i, bit in enumerate(bits)]


# --- What the game does with a price, for tests

def factors(speech, buying=1.0, selling=1.0, low=2.0, high=3.3):
    """What the barter window multiplies by when the player buys and sells. SkyrimSE.exe RVA 420BE0 and 900D25."""
    base = max(1.05, high + (low - high) * speech * 0.01)
    return max(base * buying, 1.05), min(min(1 / base, 0.95) * selling, 1.0)


def shown(value, factor, buying=True):
    """The price of one piece, rounded in the window itself (bartermenu.swf, UpdateItemCardInfo)."""
    return int((max(value * factor, 1) if buying else value * factor) + 0.5)


# --- Checks

KINDS = {"actor": (b"ACHR",), "objectreference": (b"REFR", b"ACHR"), "formlist": (b"FLST",), "keyword": (b"KYWD",), "weapon": (b"WEAP",),
         "armor": (b"ARMO",), "miscobject": (b"MISC",), "container": (b"CONT",), "perk": (b"PERK",), "faction": (b"FACT",),
         "globalvariable": (b"GLOB",), "quest": (b"QUST",), "leveleditem": (b"LVLI",), "message": (b"MESG",), "location": (b"LCTN",),
         "cell": (b"CELL",), "actorbase": (b"NPC_",), "form": None}


def check_given(data, scripts, stock):
    """As check_scripts of branch_plugin.py, with more types. stock maps numbers of Skyrim.esm to their kinds."""
    records = {row.id: row for row in load(data).records}
    carried = {}
    for row in records.values():
        payload = row.first(b"VMAD")
        if payload:
            found = read_scripts(row.kind, payload)
            carried[row.id] = {item.name.lower() for item in found.scripts}
            for alias, rows in found.aliases:
                carried[alias.quest, alias.number] = {"referencealias", *(item.name.lower() for item in rows)}
    for row in records.values():
        if row.kind in (b"REFR", b"ACHR"):  # A placed thing has the scripts of its base too
            carried[row.id] = carried.get(row.id, set()) | carried.get(int.from_bytes(row.first(b"NAME"), "little"), set())
    for row in records.values():
        payload = row.first(b"VMAD")
        if not payload:
            continue
        found = read_scripts(row.kind, payload)
        for item in [*found.scripts, *(script for _, rows in found.aliases for script in rows)]:
            compiled = {name.lower(): script for name, script in scripts.items()}[item.name.lower()]
            given = {name.lower(): value for name, value in item.properties.items()}
            for name, declared in compiled.properties.items():
                kind, value = declared.type.lower(), given.pop(name.lower(), None)
                plain = kind.removesuffix("[]") in ("int", "float", "bool", "string")
                if value is None:
                    if not plain and declared.variable and not declared.flags & 1:
                        raise ValueError(f"{item.name}.{declared.name} on {row} is empty")
                    continue
                for entry in value if isinstance(value, list) else [value]:
                    if plain == isinstance(entry, (Form, AliasOf)):
                        raise ValueError(f"{item.name}.{declared.name} on {row} does not take {entry!r}")
                    if plain or isinstance(entry, Form) and not entry:  # Form(0) says that nothing is meant
                        continue
                    if isinstance(entry, AliasOf):
                        if kind.removesuffix("[]") not in carried.get((entry.quest, entry.number), ()):
                            raise ValueError(f"{item.name}.{declared.name} on {row} needs a {declared.type}, not {entry}")
                        continue
                    base, held = kind.removesuffix("[]"), records[entry].kind if entry in records else stock.get(entry)
                    if held is None:
                        raise ValueError(f"{item.name}.{declared.name} on {row} names the unknown form {entry:08X}")
                    fits = base in carried.get(entry, ()) if base not in KINDS else KINDS[base] is None or held in KINDS[base]
                    if not fits:
                        raise ValueError(f"{item.name}.{declared.name} on {row} needs a {declared.type}, not {held.decode()} {entry:08X}")
            if given:
                raise ValueError(f"{item.name} on {row} has no property {', '.join(given)}")


def entries(record):
    """The price lines of a perk as (entry point, function, values, {tab: conditions}). Refuses broken ones."""
    found, open_entry, tab = [], None, None
    for tag, payload in record.fields:
        if tag == b"PRKE":
            open_entry, tab = [payload, None, None, {}], None
        elif open_entry is None:
            continue
        elif tag == b"DATA" and open_entry[1] is None:
            open_entry[1] = payload
        elif tag == b"PRKC":
            tab = payload[0]
            open_entry[3][tab] = []
        elif tag == b"CTDA":
            open_entry[3][tab].append(payload)
        elif tag == b"EPFD":
            open_entry[2] = payload
        elif tag == b"PRKF":
            head, data, value, tabs = open_entry
            if head[0] == 2 and data[0] in (BUY, SELL):
                point, function, count = data
                if count != 2 or any(number > 1 for number in tabs) or len(value or b"") != {MULTIPLY: 4, TIMES_ONE_PLUS: 8}.get(function):
                    raise ValueError(f"{record} has a broken entry")
                found.append((point, function, struct.unpack(f"<{len(value) // 4}f", value), tabs))
            open_entry = None
    if open_entry is not None:
        raise ValueError(f"{record} ends inside an entry")
    return found
