"""The shops, from next-prices, written as section 10 of the specification asks."""
from integration import price_ext as px
from integration import branch_plugin as bp
from integration.esp import AliasOf, Alias, Form, Script, bounds, model, numbers, text
from pathlib import Path

SCRIPTS = ("SIShops", "SIShopkeeper")
IRON_SWORD, STEEL_SWORD, INGOT, STEEL_INGOT, ORE, GOLD = 0x012EB7, 0x013989, 0x05ACE4, 0x05ACE5, 0x071CF3, 0x00000F
SWORD_WORD, NO_SALE = 0x01E711, 0x0FF9FB  # WeapTypeSword. VendorNoSale hides a thing in every merchant's window
STEPS = (100, 115, 130, 150, 175, 200, 230, 260, 300, 350, 400, 500, 600)  # How dear a copy is, in percent
SHARE = 4  # What a smith pays rises by a quarter of what he asks
WANTED = {IRON_SWORD: b"WEAP", STEEL_SWORD: b"WEAP", INGOT: b"MISC"}
# person, name, chest, days until he feels it, sells our rack, smith, shares the chest of
KEEPERS = ((0x0D15B0, "Ulfberth", 0x09CAFE, 0, True, True, None), (0x01A67C, "Adrianne", 0x09CAFE, 0, True, True, 0),
           (0x01A683, "Eorlund", 0x10FDE7, 1, False, True, None), (0x01A672, "Belethor", 0x09CAF9, 2, False, False, None),
           (0x01A681, "Elrindir", 0x09F258, 2, False, False, None))
SMITHS = (0x09CAFF, 0x0C6E40, 0x10FDE8)  # Warmaiden's inside and at the forge, and Eorlund's own
# What hangs for sale on the walls of Warmaiden's, in the order in which it goes. The greatsword and the two daggers that lie
# there too are temporary, so no script may name them
RACKS = (0x1051D7, 0x1051DA, 0x1051D8, 0x1051D9, 0x1051DC, 0x1051DB)
# Dagger, war axe, mace, warhammer, battleaxe and greatsword of iron and of steel, then iron armour and both kinds of steel armour
HARDWARE = (0x01397E, 0x013790, 0x013982, 0x013981, 0x013980, 0x01359D, 0x013986, 0x013983, 0x013988, 0x013987, 0x013984, 0x01398A,
            0x012EB6, 0x012E4D, 0x012E4B, 0x012E49, 0x012E46, 0x013955, 0x013954, 0x013953, 0x013952, 0x013951, 0x0F6F24, 0x0F6F23,
            0x0F6F22, 0x0F6F21)
ARROWS = (0x01397D, 0x01397F)  # Iron, steel
MERCHANTS = {0x09CAFD, 0x10FDE6, 0x09CAF8, 0x09F257, 0x07434B, 0x078C0D}
OPTIONAL = 0x292  # An alias that may stay empty and may hold somebody who is dead, disabled or reserved by another quest
KINDS = {**{person: b"ACHR" for person, *_ in KEEPERS}, **{row[2]: b"REFR" for row in KEEPERS}, **dict.fromkeys(RACKS, b"REFR"),
         IRON_SWORD: b"WEAP", STEEL_SWORD: b"WEAP", INGOT: b"MISC", GOLD: b"MISC", SWORD_WORD: b"KYWD"}
FIRST = 0x1300  # 1300 to 13FF belong to the shops. E00 to E65 are taken by next-owning and by the mine, 1101 to 11FF by next-miners
NEW = {"SIShopsQuest": 0x00, "SIPrices": 0x01, "SIIronAt": 0x02, "SISwordsAt": 0x03, "SIAllSwords": 0x04, "SIAllMetal": 0x05,
       "SICopies": 0x06, "SIShelfMark": 0x07, "SIHardware": 0x08, "SIArrows": 0x09}  # From first on. The copies follow at +0x10, +0x20 and +0x30, one number for each step


def goods(data):
    """What the build copies from the installed game."""
    master = Path(data) / bp.MASTER
    return dict(px.ordered(master, WANTED), swords=px.on_sale(master, MERCHANTS, {SWORD_WORD}))


def paid():
    """By how much a smith pays more once iron has reached each step. The lines multiply, so each holds only its own part."""
    level = [1 + (step - 100) / 100 / SHARE for step in STEPS]
    return [(step, now / before) for step, before, now in zip(STEPS[1:], level, level[1:])]


def add_shops(plugin, found, branch, pickaxe, first=FIRST, dearer=True):
    """Adds the quest, its aliases and everything it needs. Returns the raw ID of the quest. Without dearer, goods only get fewer."""
    stock = lambda number: Form(plugin.ref(f"{bp.MASTER}:{number:08X}"))
    new = {name: first + number for name, number in NEW.items()}
    percent = {name: Form(plugin.add(b"GLOB", new[name], name, [(b"FNAM", b"s"), (b"FLTV", numbers("f", 100))])) for name in ("SIIronAt", "SISwordsAt")}
    here = [px.condition("GetInFaction", stock(shop), either=shop != SMITHS[-1]) for shop in SMITHS]
    prices = px.price_perk(plugin, new["SIPrices"], "SIPrices", [
        px.Entry(px.SELL, more, [px.condition("GetGlobalValue", percent["SIIronAt"], ">=", step)], here) for step, more in paid()])
    copies = []
    for block, number, kind, name, title in ((0x10, IRON_SWORD, b"WEAP", "SIIronSword", "Iron Sword"), (0x20, STEEL_SWORD, b"WEAP", "SISteelSword", "Steel Sword"),
                                             (0x30, INGOT, b"MISC", "SIIronIngot", "Iron Ingot")):
        copies += [px.dear(plugin, first + block + i, f"{name}{step}", kind, found[number], title, step) for i, step in enumerate(STEPS) if i or number == IRON_SWORD]
    swords = px.listed(plugin, new["SIAllSwords"], "SIAllSwords", [stock(n) for n in found["swords"]])
    metal = px.listed(plugin, new["SIAllMetal"], "SIAllMetal", [stock(n) for n in (INGOT, STEEL_INGOT, ORE)])
    hardware, arrows = (px.listed(plugin, new[name], name, [stock(n) for n in rows])
                        for name, rows in (("SIHardware", HARDWARE), ("SIArrows", ARROWS)))
    every = px.listed(plugin, new["SICopies"], "SICopies", copies)
    mark = plugin.add(b"MISC", new["SIShelfMark"], "SIShelfMark", [
        bounds((-1, -1, 0), (1, 1, 1)), (b"FULL", text("Mark")), model(r"Clutter\Coin01.nif"), (b"KSIZ", numbers("I", 1)),
        (b"KWDA", numbers("I", stock(NO_SALE))), (b"DATA", numbers("If", 0, 0))])
    plugin.records[mark].flags |= 4  # Not playable. The keyword alone hides nothing from a player with the stock perk Merchant
    quest = plugin.own(new["SIShopsQuest"])
    aliases = [Alias(i, name, stock(person), (Script("SIShopkeeper", dict(
        Shops=Form(quest), Chest=stock(chest), Lag=lag, OurRack=rack, Smith=smith, **({} if partner is None else {"Partner": AliasOf(quest, partner)}))),), OPTIONAL)
        for i, (person, name, chest, lag, rack, smith, partner) in enumerate(KEEPERS)]
    return plugin.quest(new["SIShopsQuest"], "SIShopsQuest", start=True, once=True, aliases=aliases, scripts=[Script("SIShops", dict(
        Branch=Form(branch), Dearer=dearer, Swords=Form(swords), Metal=Form(metal), Hardware=Form(hardware), Arrows=Form(arrows), HerPickaxe=Form(pickaxe), SwordWord=stock(SWORD_WORD), Steps=list(STEPS), Copies=Form(every), IronSword=stock(IRON_SWORD),
        SteelSword=stock(STEEL_SWORD), Ingot=stock(INGOT), Gold=stock(GOLD), Mark=Form(mark), Prices=Form(prices), SwordsAt=percent["SISwordsAt"],
        IronAt=percent["SIIronAt"], Racks=[stock(rack) for rack in RACKS]))])




class Shops:
    def __init__(self, builder, data):
        self.b, self.found = builder, goods(data)
    def add(self):
        add_shops(self.b.plugin, self.found, self.b.raw("SIBranchQuest"), self.b.raw("SIHallberasPickaxe"))
