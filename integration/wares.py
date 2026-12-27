"""Bread, ale, mead and iron ingots in the ordinary shops, at what the land asks for them: the records for SIWares.psc.

Every evening the land says how dear bread, ale and iron are in Whiterun and in Riften (land.py). No script can change
what a thing is worth. So whatever is for sale lies there as a copy of ours with another value, as in shops.py, and only
while the player talks to the merchant. The same number says how many lie there. Whoever buys one gets the ordinary
thing at once.

A window also offers whatever belongs to a counter without lying in its chest, and there it would have a second price:

- what the merchant carries. The stock list LootCitizenPocketsCommon (1046D1) puts a bottle of ale into one in four
  pockets, one of mead into another and a loaf into one in twelve. SIWares puts them away until the talk is over. What
  has been moved the game no longer takes for its own, and when it fills the pocket again, it leaves the old bottle in
  there. So SIWares takes out one of the two (SkyrimSE.exe 22DA70, 23C830, 23C380)
- loose things in the room that belong to the shop. Those in TABLES belong to a person now, who does not sell them. In
  hard times they are gone, so that somebody who only looks around sees it too
- what the player has just sold. It goes to the rest on the shelf

Swords, and ingots in Whiterun, stay with SIShops. SIWares tells it what the land asks for iron.

If food as a copy ever goes wrong in the running game, leave Wares out of assembly.py. Nobody else needs it.
"""

from collections import namedtuple
from pathlib import Path

from integration import branch_plugin as mod, land, price_ext
from integration.esp import ANYHOW, Alias, AliasOf, Form, Script, bounds, model, numbers, text
from integration.shops import INGOT, NOT_PLAYABLE
from records import iter_records


SCRIPTS = ("SIWares", "SIWaresKeeper")

# What is for sale, in the order of the script. follows is the number of the land that says how dear it is. A value is a
# whole number, so a loaf can only cost 50, 100, 150 percent and so on, and never a third more
Good = namedtuple("Good", "name title form follows worth values")
BREAD, OTHER_BREAD, ALE, MEAD = 0x065C97, 0x065C98, 0x034C5E, 0x034C5D  # Two kinds of loaves with the same name
NUMBERS = ("Bread", "Ale", "Iron")
BOTTLE = (2, 3, 4, 5, 6, 8, 10, 13, 17, 22, 30, 50)
GOODS = (
    Good("Bread", "Bread", BREAD, "Bread", 2, (1, 2, 3, 4, 5, 6, 8, 10, 14, 20)),
    Good("Ale", "Ale", ALE, "Ale", 5, BOTTLE),
    Good("Mead", "Nord Mead", MEAD, "Ale", 5, BOTTLE),
    Good("Ingot", "Iron Ingot", INGOT, "Iron", 7, (4, 5, 6, 7, 8, 9, 11, 12, 14, 16, 18, 21, 25, 28, 35, 42)))
PLAIN = ((BREAD, 0), (OTHER_BREAD, 0), (ALE, 1), (MEAD, 2), (INGOT, 3))  # Each ordinary thing, and which good it is

# Who sells how many of each good in ordinary times. The stock game gives an inn one loaf, two ales and two meads
Keeper = namedtuple("Keeper", "name person chest town sells usual partner")
KEEPERS = (
    Keeper("Hulda", 0x01A66E, 0x09CAFB, "Whiterun", "SIWaresFood", (8, 10, 8, 0), None),
    Keeper("Saadia", 0x0D7505, 0x09CAFB, "Whiterun", "SIWaresFood", (8, 10, 8, 0), 0),
    Keeper("Carlotta", 0x01A675, 0x0ABB41, "Whiterun", "SIWaresLoaves", (12, 0, 0, 0), None),
    Keeper("Elrindir", 0x01A681, 0x09F258, "Whiterun", "SIWaresDrinks", (0, 6, 6, 0), None),  # Ingots: SIShops
    Keeper("Keerava", 0x019DC8, 0x0A0704, "Riften", "SIWaresFood", (8, 10, 8, 0), None),
    # He sells three drinks of his own beside her. Nothing is laid in for him, but he puts his bottle away as well
    Keeper("Talen-Jei", 0x019DC9, 0x065C3A, "Riften", "SIWaresDrinks", (0, 0, 0, 0), None),
    Keeper("Vekel", 0x019DF9, 0x0A31C0, "Riften", "SIWaresFood", (6, 10, 8, 0), None),
    Keeper("Dirge", 0x019DFA, 0x0A31C0, "Riften", "SIWaresFood", (6, 10, 8, 0), 6),
    Keeper("Marise", 0x019E14, 0x0A31BA, "Riften", "SIWaresLoaves", (12, 0, 0, 0), None),
    Keeper("Balimund", 0x019DF1, 0x0A31BD, "Riften", "SIWaresIron", (0, 0, 0, 20), None),
    Keeper("Asbjorn", 0x019DF3, 0x0A31BD, "Riften", "SIWaresIron", (0, 0, 0, 20), 9))

# Every loose thing in the shops of both towns that is one of the goods and belongs to the shop, with the person who
# owns it now. bare is the percentage from which on it is gone. Other drinks, such as Brenuin's, stay as they are
Table = namedtuple("Table", "name room owner town follows bare things")
MARE, PRAWN, HULDA, BERSI = 0x01605E, 0x016BD9, 0x013BA3, 0x01334D
TABLES = (
    Table("MareCounter", MARE, HULDA, "Whiterun", "Bread", 150, (0x05903D, 0x05903E, 0x06170F, 0x0C9FFB)),
    Table("MareKitchen", MARE, HULDA, "Whiterun", "Bread", 250, (0x0C9FFC, 0x0C9FFD, 0x06170E, 0x0C9031)),
    Table("MareBottles", MARE, HULDA, "Whiterun", "Ale", 200,
          (0x058DC8, 0x058DCF, 0x058DF5, 0x0C9058, 0x0C9021, 0x0C9FF0, 0x0C9FF1)),
    Table("PrawnLoaves", PRAWN, BERSI, "Riften", "Bread", 200, (0x06A312, 0x06A350, 0x06A351)),
    Table("PrawnBottles", PRAWN, BERSI, "Riften", "Ale", 200, (0x06A33A, 0x06A33C)),
    Table("PrawnIngots", PRAWN, BERSI, "Riften", "Iron", 150, (0x06A333, 0x06A334)))
MARKER = 0x000034  # What nobody sees. The things of a table come and go with one

# 1B00 to 1BFF belong to the wares. A copy has the number of its row and its place there
IDS = {"SIWaresQuest": 0x1B00, "SIWaresGoods": 0x1B01, "SIWaresPlain": 0x1B02, "SIWaresCopies": 0x1B03,
       "SIWaresMark": 0x1B04, "WaresDesk": 0x1B05, "SIWaresFood": 0x1B06, "SIWaresLoaves": 0x1B07,
       "SIWaresDrinks": 0x1B08, "SIWaresIron": 0x1B09,
       **{f"SI{table.name}": 0x1B10 + i for i, table in enumerate(TABLES)}}
SELLS = {"SIWaresFood": (BREAD, OTHER_BREAD, ALE, MEAD), "SIWaresLoaves": (BREAD, OTHER_BREAD),
         "SIWaresDrinks": (ALE, MEAD), "SIWaresIron": (INGOT,)}
FIRST_COPY, ROW = 0x1B20, 0x10


def copies():
    """Every copy as (number, name, good, value), in the order of the list SIWaresCopies."""
    return [(FIRST_COPY + ROW * i + k, f"SI{good.name}Worth{value}", good, value)
            for i, good in enumerate(GOODS) for k, value in enumerate(good.values)]


def percents(good):
    """How dear each copy of a good is, in percent of the ordinary value."""
    return [value * 100 // good.worth for value in good.values]


# What SIWares.psc works out, for sessions and tests

def percent(value, follows):
    """A number of the land as percent of what is usual there."""
    return value * 100 // land.USUAL[follows.lower()] if value > 0 else 100


def nearest(good, percent):
    """The value of the copy whose price comes nearest to that of the day, by ratio."""
    row, i = percents(good), 0
    while i + 1 < len(row) and percent * percent > row[i] * row[i + 1]:
        i += 1
    return good.values[i]


def count(many, percent):
    """How many pieces lie there where many lie in ordinary times."""
    percent = max(percent, 50)
    if percent <= 100:
        return many * 100 // percent
    return 0 if percent >= 1000 or not many else max(1, many * (700 - percent) // (6 * percent))


def food(plugin, number, name, record, title, worth):
    """The same food or drink at another value. Its effects come in pairs, and nothing else about it comes twice."""
    fields = record.fields
    if {b"CTDA", b"VMAD", b"DESC"} & fields.keys():
        raise ValueError(f"{name}: food with conditions, scripts or a description is not copied")
    copied = []
    for tag, rows in fields.items():
        if tag in (b"EDID", b"EFID", b"EFIT"):
            continue
        if len(rows) != 1:
            raise ValueError(f"{name}: the order of the fields is lost")
        changed = {b"FULL": text(title), b"ENIT": numbers("I", worth) + rows[0][4:]}
        copied.append((tag, changed.get(tag, rows[0])))
    for effect, strength in zip(fields[b"EFID"], fields[b"EFIT"], strict=True):
        copied += [(b"EFID", effect), (b"EFIT", strength)]
    return plugin.add(b"ALCH", number, name, copied)


def goods(data):
    """The records of the installed game that change or are copied, by number."""
    kinds = {**{good.form: b"ALCH" for good in GOODS}, INGOT: b"MISC", MARE: b"CELL", PRAWN: b"CELL",
             **{thing: b"REFR" for table in TABLES for thing in table.things}}
    found = {}
    for record in iter_records([Path(data) / mod.MASTER], set(kinds.values())):
        number = int(record.key[-6:], 16)
        if kinds.get(number) == record.kind:
            found[number] = record
    if missing := kinds.keys() - found.keys():
        raise ValueError(f"the installed game lacks {', '.join(f'{number:06X}' for number in sorted(missing))}")
    return found


class Wares:
    """The wares as a part of the assembly. data is the installed Data folder. The land has to be a part as well."""

    def __init__(self, builder, data):
        self.builder, self.found = builder, goods(data)
        numbered = {**IDS, **{name: number for number, name, *_ in copies()}}
        builder.learn([{"name": name, "id": f"{number:X}"} for name, number in numbered.items()])

    def add(self):
        plugin, raw = self.builder.plugin, self.builder.raw
        first, made = [0], [self.copy(*row) for row in copies()]
        for good in GOODS:
            first.append(first[-1] + len(good.values))
        self.listed("SIWaresCopies", made)
        self.listed("SIWaresGoods", [self.stock(good.form) for good in GOODS])
        self.listed("SIWaresPlain", [self.stock(form) for form, _ in PLAIN])
        for name, forms in SELLS.items():
            self.listed(name, map(self.stock, forms))
        plugin.add(b"MISC", IDS["SIWaresMark"], "SIWaresMark", [
            bounds((-1, -1, 0), (1, 1, 1)), (b"FULL", text("Mark")), model(r"Clutter\Coin01.nif"),
            (b"DATA", numbers("If", 0, 0))], flags=NOT_PLAYABLE)
        plugin.place(raw("SIBackOffice"), IDS["WaresDesk"], raw("SIDesk"), (256, 0, 0), persistent=True,
                     flags=mod.NO_RESPAWN)
        for table in TABLES:
            self.table(table)
        script = self.builder.script(
            "SIWares", Books="SIFabricBooks", Shops="SIShopsQuest", Goods="SIWaresGoods", Plain="SIWaresPlain",
            Copies="SIWaresCopies", Mark="SIWaresMark", Desk="WaresDesk",
            Land=[land.NAMED(town, number) for town in land.TOWNS for number in NUMBERS],
            Middle=[land.USUAL[number.lower()] for number in NUMBERS],
            Sorts=[NUMBERS.index(good.follows) for good in GOODS], Kinds=[good for _, good in PLAIN],
            Percents=[step for good in GOODS for step in percents(good)], First=first,
            Tables=[f"SI{table.name}" for table in TABLES], TableRooms=[f"{table.room:06X}" for table in TABLES],
            TableTowns=[self.town(table) for table in TABLES], TableBare=[table.bare for table in TABLES],
            TableSorts=[NUMBERS.index(table.follows) for table in TABLES])
        plugin.quest(IDS["SIWaresQuest"], "SIWaresQuest", start=True, once=True, scripts=[script],
                     aliases=[self.keeper(i, keeper) for i, keeper in enumerate(KEEPERS)])

    def stock(self, number):
        return self.builder.raw(f"{number:06X}")

    @staticmethod
    def town(row):
        """The place of a town among those whose numbers the script reads."""
        return list(land.TOWNS).index(row.town)

    def listed(self, name, forms):
        price_ext.listed(self.builder.plugin, IDS[name], name, forms)

    def copy(self, number, name, good, value):
        plugin, record = self.builder.plugin, self.found[good.form]
        if record.kind == b"ALCH":
            return food(plugin, number, name, record, good.title, value)
        return price_ext.dear(plugin, number, name, record, good.title, round(value * 100 / good.worth))

    def table(self, table):
        """Loose goods get an owner who does not sell them, and come and go with a marker."""
        plugin, cell = self.builder.plugin, self.stock(table.room)
        if cell not in plugin.cells:  # Other parts put something into these rooms as well
            plugin.open(self.found[table.room])
        marker = plugin.place(cell, IDS[f"SI{table.name}"], self.stock(MARKER), (0, 0, 0), persistent=True)
        for thing in table.things:
            plugin.change(cell, self.found[thing], {
                b"XOWN": numbers("I", self.stock(table.owner)), b"XESP": numbers("II", marker, 0)})

    def keeper(self, number, keeper):
        quest = self.builder.raw("SIWaresQuest")
        given = dict(Wares=Form(quest), Chest=Form(self.stock(keeper.chest)), Town=self.town(keeper),
                     Sells=Form(self.builder.raw(keeper.sells)), Usual=list(keeper.usual))
        if keeper.partner is not None:
            given["Partner"] = AliasOf(quest, keeper.partner)
        return Alias(number, keeper.name, self.stock(keeper.person), (Script("SIWaresKeeper", given),), ANYHOW)
