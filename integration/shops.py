"""The ordinary shops of Whiterun, which feel a shortage at the smithy: the records for SIShops.psc.

Ulfberth and Adrianne sell the swords of our own rack at the price of the day. Eorlund follows a day later, Belethor
and Elrindir two. Their own goods come from outside, as in the stock game, and in bad times fewer of them arrive. A
thing that is dear is a copy of ours with a higher value. It lies on the shelf only while the player talks to the
merchant, and whoever buys it gets the ordinary thing at once. SIShops.psc tells how.

Hallbera's Pickaxe needs no copy. It lies in Belethor's own pocket, and his window offers what he carries himself. The
game hangs it on his belt whenever he comes into sight, and what a merchant wears is not for sale. So SIShops takes it
off when the talk begins. He also sells it by word of mouth, see talk.json.

If a price ever goes wrong in the running game, make dearer=False the default of add_shops(). Then swords and iron only
get fewer, everything costs what it costs in the stock game, and the swords of our own rack stay in the crate. Nobody
could buy those with coin any more, so the order book has to sell them again, as in the first release:

- texts.py, SIOrdersText: the button "Buy a sword" before "Buy on account", and "Each: %.0f" in place of "From an
  account: %.0f each".
- SIForgeBook.psc, Serve(): choice 2 becomes Bought(Branch.BuySword(who), "You cannot afford one."), each later choice
  one more than now, and the loop goes on while the choice is below 7.

SIBranch still has BuySword() for that.

Two more things can be left out on their own. With HARDWARE and ARROWS empty, everything else of iron stays in the
shops. If NewDay() in SIShops.psc no longer calls Hang(), the weapons on the walls stay where they are.
"""

from collections import namedtuple
from pathlib import Path

from integration import branch_plugin as mod, price_ext
from integration.esp import ANYHOW, Alias, AliasOf, Form, Script, bounds, condition, model, numbers, text


SCRIPTS = ("SIShops", "SIShopkeeper")
STEPS = (100, 115, 130, 150, 175, 200, 230, 260, 300, 350, 400, 500, 600)  # How dear a copy is, in percent
SHARE = 4  # What a smith pays rises by a quarter of what he asks

# Forms of the stock game. The two keywords mark every sword, and what no merchant takes
IRON_SWORD, STEEL_SWORD, INGOT, STEEL_INGOT, ORE, GOLD = 0x012EB7, 0x013989, 0x05ACE4, 0x05ACE5, 0x071CF3, 0x00000F
SWORD_WORD, NO_SALE = 0x01E711, 0x0FF9FB
Keeper = namedtuple("Keeper", "person name chest lag rack smith partner")
KEEPERS = (  # Days until he feels it, whether he sells our rack, whether he is a smith, and whose chest he shares
    Keeper(0x0D15B0, "Ulfberth", 0x09CAFE, 0, True, True, None),
    Keeper(0x01A67C, "Adrianne", 0x09CAFE, 0, True, True, 0),
    Keeper(0x01A683, "Eorlund", 0x10FDE7, 1, False, True, None),
    Keeper(0x01A672, "Belethor", 0x09CAF9, 2, False, False, None),
    Keeper(0x01A681, "Elrindir", 0x09F258, 2, False, False, None))
SMITHS = (0x09CAFF, 0x0C6E40, 0x10FDE8)  # The shops of the smiths: Warmaiden's inside and at the forge, the Skyforge
WARMAIDENS = 0x01DB4E
# What hangs for sale on its walls, in the order in which it goes. A greatsword and two daggers lie there as well, but
# they are temporary, so no script can name them
RACKS = (0x1051D7, 0x1051DA, 0x1051D8, 0x1051D9, 0x1051DC, 0x1051DB)
HARDWARE = (
    0x01397E, 0x013790, 0x013982, 0x013981, 0x013980, 0x01359D,  # Of iron: dagger, axe, mace, hammer, two large ones
    0x013986, 0x013983, 0x013988, 0x013987, 0x013984, 0x01398A,  # The same of steel
    0x012EB6, 0x012E4D, 0x012E4B, 0x012E49, 0x012E46,  # Iron armour, then steel armour of both kinds
    0x013955, 0x013954, 0x013953, 0x013952, 0x013951, 0x0F6F24, 0x0F6F23, 0x0F6F22, 0x0F6F21)
ARROWS = (0x01397D, 0x01397F)  # Iron, steel
# The chests in which every kind of sword is looked up: those above, the caravan's and the smith's in Riverwood
CHESTS = {0x09CAFD, 0x10FDE6, 0x09CAF8, 0x09F257, 0x07434B, 0x078C0D}

# 1300 to 13FF belong to the shops. A copy has the number of its row and its step
IDS = {"SIShopsQuest": 0x1300, "SIPrices": 0x1301, "SIIronAt": 0x1302, "SISwordsAt": 0x1303, "SIAllSwords": 0x1304,
       "SIAllMetal": 0x1305, "SICopies": 0x1306, "SIShelfMark": 0x1307, "SIHardware": 0x1308, "SIArrows": 0x1309}
COPIES = ((0x1310, IRON_SWORD, "SIIronSword", "Iron Sword"), (0x1320, STEEL_SWORD, "SISteelSword", "Steel Sword"),
          (0x1330, INGOT, "SIIronIngot", "Iron Ingot"))
NOT_PLAYABLE = 4  # Hides a thing from everybody. A keyword would not, because the stock perk Merchant ignores it


def goods(data):
    """What the build takes from the installed game: the records of the copied things and the numbers of all swords."""
    return price_ext.goods(Path(data) / mod.MASTER, {row[1] for row in COPIES}, CHESTS, SWORD_WORD)


def copies():
    """Every copy as (number, name, what it is a copy of, title, percent), in the order of the list SICopies.

    Only our own iron swords are copies in good times too, so that the script knows them from others.
    """
    return [(row + i, f"{name}{percent}", thing, title, percent) for row, thing, name, title in COPIES
            for i, percent in enumerate(STEPS) if i or thing == IRON_SWORD]


def paid():
    """By how much more a smith pays once iron has reached each step. All lines up to that step are multiplied, so each
    of them holds only its own part."""
    level = [1 + (step - 100) / 100 / SHARE for step in STEPS]
    return [(step, now / before) for step, before, now in zip(STEPS[1:], level, level[1:])]


def add_shops(plugin, found, branch, dearer=True):
    """Add the quest of the shops and all that it needs. found comes from goods(), branch is the quest of the town."""
    def stock(number):
        return Form(plugin.ref(f"{mod.MASTER}:{number:08X}"))

    def listed(name, forms):
        return Form(price_ext.listed(plugin, IDS[name], name, forms))

    percent = {name: Form(plugin.add(b"GLOB", IDS[name], name, [(b"FNAM", b"s"), (b"FLTV", numbers("f", 100))]))
               for name in ("SIIronAt", "SISwordsAt")}
    here = [condition("GetInFaction", stock(shop), either=shop != SMITHS[-1]) for shop in SMITHS]
    prices = price_ext.price_perk(plugin, IDS["SIPrices"], "SIPrices", [
        price_ext.Entry(price_ext.SELL, more, [condition("GetGlobalValue", percent["SIIronAt"], ">=", step)], here)
        for step, more in paid()])
    shelf = [Form(price_ext.dear(plugin, number, name, found.records[thing], title, step))
             for number, name, thing, title, step in copies()]
    mark = plugin.add(b"MISC", IDS["SIShelfMark"], "SIShelfMark", [
        bounds((-1, -1, 0), (1, 1, 1)), (b"FULL", text("Mark")), model(r"Clutter\Coin01.nif"),
        (b"KSIZ", numbers("I", 1)), (b"KWDA", numbers("I", stock(NO_SALE))), (b"DATA", numbers("If", 0, 0))],
        flags=NOT_PLAYABLE)
    quest = Form(plugin.own(IDS["SIShopsQuest"]))
    aliases = []
    for i, keeper in enumerate(KEEPERS):
        given = dict(Shops=quest, Chest=stock(keeper.chest), Lag=keeper.lag, OurRack=keeper.rack, Smith=keeper.smith)
        if keeper.partner is not None:
            given["Partner"] = AliasOf(quest, keeper.partner)
        aliases.append(Alias(i, keeper.name, stock(keeper.person), (Script("SIShopkeeper", given),), ANYHOW))
    script = Script("SIShops", dict(
        Branch=Form(branch), Dearer=dearer, Steps=list(STEPS), Copies=listed("SICopies", shelf), Mark=Form(mark),
        Swords=listed("SIAllSwords", map(stock, found.sold)), SwordWord=stock(SWORD_WORD),
        Metal=listed("SIAllMetal", map(stock, (INGOT, STEEL_INGOT, ORE))),
        Hardware=listed("SIHardware", map(stock, HARDWARE)), Arrows=listed("SIArrows", map(stock, ARROWS)),
        IronSword=stock(IRON_SWORD), SteelSword=stock(STEEL_SWORD), Ingot=stock(INGOT), Gold=stock(GOLD),
        Prices=Form(prices), SwordsAt=percent["SISwordsAt"], IronAt=percent["SIIronAt"],
        Racks=[stock(rack) for rack in RACKS], RackRoom=stock(WARMAIDENS)))
    return plugin.quest(IDS["SIShopsQuest"], "SIShopsQuest", start=True, once=True, aliases=aliases, scripts=[script])


class Shops:
    """The shops as a part of the assembly. data is the installed Data folder."""

    def __init__(self, builder, data):
        self.builder, self.found = builder, goods(data)
        numbered = {**IDS, **{name: number for number, name, *_ in copies()}}
        builder.learn([{"name": name, "id": f"{number:X}"} for name, number in numbered.items()])

    def add(self):
        add_shops(self.builder.plugin, self.found, self.builder.raw("SIBranchQuest"))
