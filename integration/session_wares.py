"""The live test "wares": bread, ale and iron at the prices of the land in the shops of both towns. About nine minutes.

A customer buys at the price that the land asks by itself. Three days later the test turns its numbers, so that bread
and ale cost a multiple of the usual, and the customer goes to every counter that sells bread, ale, mead or ingots. A
test copy of the barter window (robot.py) buys and sells.

What this has to settle: in an earlier trial one stock bottle at the old price lay beside the dear one, at Keerava's
and once at Hulda's. The files say that it came out of their own pockets. Here everybody gets a bottle of ale and one of
mead into theirs, and the window must offer neither. The log also says what was there before, which shows how often the
game itself puts one in.
"""

from integration import branch_plugin as mod, esp, journal, land, live, market, price_ext, robot, session_days, wares
from integration.build_counter import installed_game
from integration.esp import Form, Script, bounds, model, numbers, text
from integration.test_plugins import CLOCK
from records import headers


NAMES = "Bread", "Ale", "Iron Ingot"
BUY, SELL, LOOK = 1, 2, 3  # What robot.py does with the first name. With the second it is three more, and so on
VISITED = {  # Who and whose chest, and the stall of those who have no shop
    **{keeper.name: (keeper.person, keeper.chest, None) for keeper in wares.KEEPERS},
    "Ulfberth": (0x0D15B0, 0x09CAFE, None), "Bersi": (0x019DD0, 0x0A31BF, None),
    "Carlotta": (0x01A675, 0x0ABB41, 0x02BE20), "Marise": (0x019E14, 0x0A31BA, 0x044A00)}
PLAN = (  # Who, which good, what. The first two at the land's own prices
    ("Hulda", "Bread", BUY), ("Keerava", "Ale", BUY),
    ("Ulfberth", "Iron Ingot", BUY), ("Elrindir", "Ale", BUY), ("Hulda", "Bread", BUY), ("Hulda", "Ale", SELL),
    ("Saadia", "Ale", BUY), ("Carlotta", "Bread", BUY), ("Keerava", "Ale", BUY), ("Talen-Jei", "Ale", BUY),
    ("Vekel", "Ale", BUY), ("Dirge", "Bread", LOOK), ("Marise", "Bread", BUY), ("Balimund", "Iron Ingot", BUY),
    ("Bersi", "Bread", BUY))
PAUSE = 2
DEAR = {"Whiterun": (400, 200, 200), "Riften": (250, 260, 60)}  # Bread, ale and iron in percent of the usual
TOOL, FOOD = 0x0914EE, 0x08CDEA  # Every counter shows a thing with one of these keywords
TALKERS = 0x020545, 0x03BE26


def sign(what, percent):
    """The number of the land that means so many percent."""
    return -(-percent * land.USUAL[what.lower()] // 100)


def files(scripts, pictures=True):
    """The finished mod, the plugin with the customer beside it, and the window that buys by itself."""
    whole, contents, shop, form = session_days.beside(
        "SIWaresTest.esp", "The prices of the land in ordinary shops. Not part of the mod.", scripts, pictures)
    plugin, stock = shop.plugin, lambda number: Form(shop.stock(number))
    _, quiet = shop.room("SIWaresRoom", 2)
    errand = plugin.add(b"MISC", shop.number(), "SIWaresErrand", [
        bounds((-1, -1, 0), (1, 1, 1)), (b"FULL", text(robot.ERRAND)), model(r"Clutter\Coin01.nif"),
        (b"KSIZ", numbers("I", 2)), (b"KWDA", numbers("2I", stock(TOOL), stock(FOOD))), (b"DATA", numbers("If", 0, 0))])
    people = list(VISITED)
    shop.quest("SIWaresTestQuest", Script("SIWaresTest", dict(
        Wares=form("SIWaresQuest"), Shops=form("SIShopsQuest"), Branch=form("SIBranchQuest"),
        Books=form("SIFabricBooks"), Clock=form("SIFabricClock"),
        Land=[form(land.NAMED(town, what)) for town in land.TOWNS for what in wares.NUMBERS],
        People=[stock(person) for person, *_ in VISITED.values()],
        Chests=[stock(chest) for _, chest, _ in VISITED.values()],
        Stalls=[stock(stall) if stall else Form(0) for *_, stall in VISITED.values()], Names=people,
        Visits=[people.index(who) for who, *_ in PLAN],
        Errands=[3 * NAMES.index(good) + what for _, good, what in PLAN],
        Pause=PAUSE, Dear=[sign(what, percent) for row in DEAR.values() for what, percent in zip(wares.NUMBERS, row)],
        Copies=form("SIWaresCopies"), Older=form("SICopies"), Plain=form("SIWaresPlain"), Mark=form("SIWaresMark"),
        Desk=Form(shop.ours(wares.IDS["WaresDesk"])), Gold=stock(0xF), Errand=Form(errand), Quiet=Form(quiet),
        Talkers=[stock(one) for one in TALKERS], **{name: stock(CLOCK[name]) for name in ("GameHour", "TimeScale")})))
    known = headers(installed_game() / "Data" / mod.MASTER, esp.foreign(plugin.records.values()))
    made = shop.finish(scripts, kinds={number: kind for number, (kind, _) in known.items()}, master=contents)
    return {**whole, **made, "Interface/bartermenu.swf": robot.window(names=NAMES)}


def prepare(made):
    """In the simulated game nobody knows where the two traders of the markets spend their day. At eleven they trade."""
    market.open_shops(made, installed_game() / "Data" / mod.MASTER, NAMES)
    for person, _, stall in VISITED.values():
        if stall:
            there = made.game.forms[stall]
            made.game.forms[person].cell, made.game.forms[person].position = there.cell, there.position


class Counters:
    """What each counter has to show, visit by visit."""

    def __init__(self, own, dear):
        self.days, self.shelves, self.dealt = (own, dear), {}, [0] * 6

    def percent(self, turn, town, what):
        value = self.days[turn >= PAUSE][3 * list(land.TOWNS).index(town) + wares.NUMBERS.index(what)]
        return wares.percent(value, what)

    def shelf(self, turn, name):
        """{title: [how many lie there, what one is worth]}. The two who share a chest share it too."""
        keeper = next((row for row in wares.KEEPERS if row.name == name), None)
        if keeper is None or not any(keeper.usual):
            return {}
        return self.shelves.setdefault((keeper.chest, turn >= PAUSE), {
            good.title: [wares.count(usual, percent), wares.nearest(good, percent)]
            for good, usual in zip(wares.GOODS, keeper.usual) if usual
            for percent in [self.percent(turn, keeper.town, good.follows)]})

    def bought(self, turn, name, good):
        """What the good that the customer buys there is worth, or None if it is not for sale."""
        if name == "Ulfberth":
            return session_days.dear(7, max(100, self.percent(turn, "Whiterun", "Iron")))
        count_worth = self.shelf(turn, name).get(good)
        if not count_worth or not count_worth[0]:
            return None
        count_worth[0] -= 1
        town = next(row.town for row in wares.KEEPERS if row.name == name)
        self.dealt[3 * list(land.TOWNS).index(town) + NAMES.index(good)] += 1
        return count_worth[1]


def claims(content):
    """Yields (claim, whether it holds or None for a remark, detail)."""
    told = [[word.strip() for word in line.split("wares,", 1)[1].split(",")] for line in content.splitlines()
            if "wares," in line]
    said = {}
    for word, *row in told:
        said.setdefault(word.lower(), []).append(row)
    if not {"land", "dear", "news"} <= said.keys():
        yield "The land has spoken before the first visit and after the pause", False, ", ".join(said)
        return
    news = [list(map(float, row)) for row in said["news"]]
    yield "The land tells the shops about its numbers, and three days bring three more", (
        all(row[1] == 1 for row in news) and news[-1][0] - news[0][0] == 3), str(news)
    counters = Counters(*(list(map(int, said[title][0])) for title in ("land", "dear")))
    first = [f"{town} {what} {counters.percent(0, town, what)}%" for town in land.TOWNS for what in wares.NUMBERS]
    yield "The land's own numbers on the first day", None, ", ".join(first)
    bare = [int(counters.percent(PAUSE, table.town, table.follows) >= table.bare) for table in wares.TABLES]
    yield ("Tables are bare where bread, ale or iron are dear", said.get("tables") == [list(map(str, bare))],
           f"{said.get('tables')}")
    pockets = []
    for turn, ((name, good, what), row) in enumerate(zip(PLAN, said.get("visit", ()))):
        talking, opened, closed, ours, older, mark, pocket, desk = map(int, row[3:11])
        speech, coin, *got = float(row[11]), *map(int, row[12:18])
        chest, bag, back, ale, mead = map(int, row[18:23])
        got = [got[0] + got[1], got[2], got[4], got[3]]  # Both kinds of bread, ale, ingot, mead
        asks, pays = price_ext.factors(speech)
        title, keeper = f"{turn + 1} {name}", next((row for row in wares.KEEPERS if row.name == name), None)
        pockets.append((name, ale, mead))
        yield (f"{title}: the window opened and closed, and nothing of ours is left", row[1] == name
               and (opened, closed, chest, bag) == (1, 1, 0, 0), "" if talking else "nobody reported the talk")
        if keeper:
            wanted = sum(count for count, _ in counters.shelf(turn, name).values())
            yield f"{title}: as many lie there as the price allows", (ours, mark) == (wanted, 1), f"{ours} of {wanted}"
            yield (f"{title}: the bottles in the pocket are put away and come back",
                   (pocket, back) == (0, 0) and desk >= 2,
                   f"{pocket} in the talk, {desk} on the desk, {back:+} afterwards")
        if what == BUY:
            worth = counters.bought(turn, name, good)
            price = price_ext.shown(worth, asks) if worth else 0
            piece = [int(worth is not None and good == one) for one in (*NAMES, "")]
            yield (f"{title}: buys {good} for {price}" if worth else f"{title}: has no {good} for sale",
                   (-coin, got) == (price, piece), f"{-coin} gold, {got}")
        elif what == SELL:
            counters.shelf(turn, name)[good][0] += 1  # It goes to the rest
            price = price_ext.shown(5, pays, False)
            yield (f"{title}: the player's own {good} brings {price}", (coin, got) == (price, [0, -1, 0, 0]),
                   f"{coin}, {got}")
        else:
            yield f"{title}: nothing is bought", (coin, got) == (0, [0] * 4), f"{coin}, {got}"
    yield f"All {len(PLAN)} visits took place", len(said.get("visit", ())) == len(PLAN), ""
    yield ("The script knows what went over the counters", said.get("dealt") == [list(map(str, counters.dealt))],
           f"{said.get('dealt')}, {counters.dealt}")
    yield ("What the game itself had put into their pockets: ale and mead", None,
           "; ".join(f"{who} {bottles} {more}" for who, bottles, more in pockets))
    yield "LOOK at each window: Bread, Ale, Nord Mead and Iron Ingot have one row each and no second one", None, ""


def judge(content):
    return journal.report(claims(content))


TEST = live.Test(files, ("SIWaresTest", "SIAlone", *mod.SCRIPTS), (mod.NAME, "SIWaresTest.esp"), "SIWaresTest",
                 "wares,done", judge, limit=1100, simulated=dict(clamp=True), prepare=prepare)
