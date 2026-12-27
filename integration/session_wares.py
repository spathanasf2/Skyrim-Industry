"""The live test "wares": bread, ale and iron at the prices of the land in the shops of both towns. About ten minutes.

A customer buys at the price that the land asks by itself. Three days later the test turns its numbers, so that bread
and ale cost a multiple of the usual, and the customer goes to every counter that sells bread, ale, mead or ingots. A
test copy of the barter window (robot.py) buys and sells.

The books. What was paid at the first two counters has to be in the till of the land after the next evening, without
anybody's help. At the end the test itself asks for it, twice, and counts all coin of the land before and after.

The merchants' own gold stays what it is, in the chest and in the purse that they carry beside it. The game rolls that
purse anew whenever they are shown again, 5 to 23 coins, and Hulda also has there what the mine's crew has left at the inn.
On 27 December 2026 this test counted both together, and only after the merchant had been shown again. So fifteen of fifteen
failed, also where nothing had been bought. Now it looks before that.

Who pays. The window shows chest and purse as one sum. When the player buys, the coin goes into the chest. When they sell, it
comes out of the chest, and out of the purse only what the chest does not have. In the second run of that day Hulda had 100
and 157 coins, Balimund 1,102 and 10. Each paid 2, the script put 2 into the chest, and both purses were as before. This test
had believed that the purse pays first, so it failed twice. The program shows why: it lists the purse and then the chest,
always at the front, and pays from the front. Since then one of the two sales finds a single coin in the chest. The rest
comes out of the purse, and the script has to give it back there. That has only been simulated so far.

Pockets. The game puts a drink and something to eat into everybody's pocket by itself, and a window would offer them at
the old price. Here whoever has no ale or no mead gets one from the player, and the window must offer neither. To end a
talk the merchant is made to vanish and is shown again, and then the game fills the pocket anew, every time. On 27
December 2026 that left one bottle more in some pockets. So the log says what is in there before each talk, during it,
after it and once the game has filled it again: at Hulda's once, after three days twice in a row without leaving the
room, and at last again on coming back.
"""

from integration import branch_plugin as mod, esp, journal, land, live, market, price_ext, robot, session_days, wares
from integration.build_counter import installed_game
from integration.esp import Form, Script, bounds, model, numbers, text
from integration.test_plugins import CLOCK
from records import headers


NAMES = "Bread", "Ale", "Iron Ingot"
PURSE = range(5, 24)  # Coins that the game puts into the pocket of a citizen (CoinPurseGoldSmall in Skyrim.esm)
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
    ("Balimund", "Iron Ingot", SELL), ("Bersi", "Bread", BUY), ("Hulda", "Bread", LOOK))
PAUSE = 2
POOR = 5  # At this visit the chest has one coin left. It is not filled again on the same day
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
        Pause=PAUSE, Poor=POOR,
        Dear=[sign(what, percent) for row in DEAR.values() for what, percent in zip(wares.NUMBERS, row)],
        Copies=form("SIWaresCopies"), Older=form("SICopies"), Plain=form("SIWaresPlain"), Mark=form("SIWaresMark"),
        Desk=Form(shop.ours(wares.IDS["WaresDesk"])), Gold=stock(0xF), Errand=Form(errand), Quiet=Form(quiet),
        Talkers=[stock(one) for one in TALKERS], **{name: stock(CLOCK[name]) for name in ("GameHour", "TimeScale")})))
    known = headers(installed_game() / "Data" / mod.MASTER, esp.foreign(plugin.records.values()))
    made = shop.finish(scripts, kinds={number: kind for number, (kind, _) in known.items()}, master=contents)
    return {**whole, **made, "Interface/bartermenu.swf": market.window(NAMES)}


def prepare(made):
    """In the simulated game nobody knows where the two traders of the markets spend their day. At eleven they trade.
    And every pocket has a drink from the game, not only every second one, and a few coins."""
    market.open_shops(made, installed_game() / "Data" / mod.MASTER, NAMES, careful=True)
    drinks, loaves = ([made.game.forms[form] for form in row]
                      for row in ((wares.ALE, wares.MEAD), (wares.BREAD, wares.OTHER_BREAD)))
    for person, *_ in VISITED.values():
        made.game.stock_pocket(made.game.forms[person], drinks, [*loaves, None],
                               [(made.game.gold, coins) for coins in PURSE])
    for person, _, stall in VISITED.values():
        if stall:
            there = made.game.forms[stall]
            made.game.forms[person].cell, made.game.forms[person].position = there.cell, there.position


class Counters:
    """What each counter has to show, visit by visit. lying is what the books say about the places behind them, before and
    after the pause: pieces, room and coin for each number of the land."""

    def __init__(self, own, dear, lying):
        self.days, self.shelves, self.dealt = (own, dear), {}, [0] * 6
        self.behind = [[row[i:i + 3] for i in range(0, 18, 3)] for row in lying]
        self.paid, self.got = [0, 0], [0, 0]  # At the counters of the land, before the pause and after it

    def percent(self, turn, town, what):
        value = self.days[turn >= PAUSE][3 * list(land.TOWNS).index(town) + wares.NUMBERS.index(what)]
        return wares.percent(value, what)

    def shelf(self, turn, name):
        """{title: [how many lie there, what one is worth]}. The two who share a chest share it too."""
        keeper = next((row for row in wares.KEEPERS if row.name == name), None)
        if keeper is None or not any(keeper.usual):
            return {}
        rows = self.shelves.setdefault((keeper.chest, turn >= PAUSE), {
            good.title: [wares.count(usual, percent), wares.nearest(good, percent)]
            for good, usual in zip(wares.GOODS, keeper.usual) if usual
            for percent in [self.percent(turn, keeper.town, good.follows)]})
        shown = {}  # Never more than lies in the books, and a smith shows the whole heap
        for good in wares.GOODS:
            if good.title in rows:
                each = wares.stuff()[wares.NUMBERS.index(good.follows)][1]
                there = max(0, self.place(turn, keeper, good)[0]) // each - shown.get(good.follows, 0)
                rows[good.title][0] = there if each > 1 else min(rows[good.title][0], there)
                shown[good.follows] = shown.get(good.follows, 0) + rows[good.title][0]
        return rows

    def place(self, turn, keeper, good):
        """[pieces, room, coin] of the place behind this counter."""
        return self.behind[turn >= PAUSE][3 * list(land.TOWNS).index(keeper.town) + wares.NUMBERS.index(good.follows)]

    def moved(self, turn, name, title, count, coin):
        """count pieces have gone over the counter, below zero to the player."""
        keeper = next((row for row in wares.KEEPERS if row.name == name), None)
        good = next((good for good in wares.GOODS if good.title == title), None)
        if keeper and good and count:
            place, each = self.place(turn, keeper, good), wares.stuff()[wares.NUMBERS.index(good.follows)][1]
            place[0] += count * each
            place[1] -= count * each
            place[2] -= coin if count > 0 else 0
            (self.got if count > 0 else self.paid)[turn >= PAUSE] += coin

    def sells(self, turn, name, title, pays):
        """What the player gets for one piece of their own. Nought, and it comes back, if the place cannot pay for it."""
        keeper = next(row for row in wares.KEEPERS if row.name == name)
        good = next(good for good in wares.GOODS if good.title == title)
        worth = wares.nearest(good, self.percent(turn, keeper.town, good.follows))
        _, room, till = self.place(turn, keeper, good)
        each = wares.stuff()[wares.NUMBERS.index(good.follows)][1]
        return wares.taken(1, self.offered(title, pays), worth, till, room // each)

    @staticmethod
    def offered(title, pays):
        """What the window pays for it, whatever the counter says to that."""
        return price_ext.shown(next(good for good in wares.GOODS if good.title == title).worth, pays, False)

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
    if not {"land", "dear", "news"} <= said.keys() or len(said.get("lying", ())) < 2:
        yield "The land has spoken before the first visit and after the pause", False, ", ".join(said)
        return
    news = [list(map(float, row)) for row in said["news"]]
    yield "The land tells the shops about its numbers, and three days bring three more", (
        all(row[1] == 1 for row in news) and news[-1][0] - news[0][0] == 3), str(news)
    counters = Counters(*(list(map(int, said[title][0])) for title in ("land", "dear")),
                        [list(map(int, row)) for row in said["lying"]])
    first = [f"{town} {what} {counters.percent(0, town, what)}%" for town in land.TOWNS for what in wares.NUMBERS]
    yield "The land's own numbers on the first day", None, ", ".join(first)
    bare = [int(counters.percent(PAUSE, table.town, table.follows) >= table.bare) for table in wares.TABLES]
    yield ("Tables are bare where bread, ale or iron are dear", said.get("tables") == [list(map(str, bare))],
           f"{said.get('tables')}")
    pockets = {int(row[0]): (row[1], *(list(map(int, row[i:i + 3])) for i in (2, 7, 10)), list(map(int, row[5:7])))
               for row in said.get("pocket", ())}
    slipped, purses = {}, []  # What the player has given them so far, ale and mead. And their own coin
    for turn, ((name, good, what), row) in enumerate(zip(PLAN, said.get("visit", ()))):
        talking, opened, closed, ours, older, mark, pocket, desk = map(int, row[3:11])
        speech, coin, *got = float(row[11]), *map(int, row[12:18])
        chest, bag, own, *purse = map(int, row[18:24])  # The purse before the deal, after it and once shown again
        got = [got[0] + got[1], got[2], got[4], got[3]]  # Both kinds of bread, ale, ingot, mead
        asks, pays = price_ext.factors(speech)
        title, keeper = f"{turn + 1} {name}", next((row for row in wares.KEEPERS if row.name == name), None)
        yield (f"{title}: the window opened and closed, and nothing of ours is left", row[1] == name
               and (opened, closed, chest, bag) == (1, 1, 0, 0), "" if talking else "nobody reported the talk")
        if keeper:
            wanted = sum(count for count, _ in counters.shelf(turn, name).values())
            yield f"{title}: as many lie there as the price allows", (ours, mark) == (wanted, 1), f"{ours} of {wanted}"
            _, before, after, _, gifts = pockets[turn]
            theirs = slipped[name] = [old + new for old, new in zip(slipped.get(name, (0, 0)), gifts)]
            before = [before[0], before[1] + gifts[0], before[2] + gifts[1]]
            detail = f"bread, ale, mead {before} before, {after} afterwards, {theirs} from the player"
            yield (f"{title}: what is in the pocket is put away during the talk", (pocket, desk) == (0, sum(before)),
                   f"{pocket} in the talk, {desk} on the desk of {sum(before)}")
            yield (f"{title}: it comes back, all that is theirs and nothing new",
                   all(low <= now <= high for low, now, high in zip((0, *theirs), after, before)), detail)
            yield (f"{title}: and no more of the game's own than one drink and one loaf",
                   after[0] <= 1 and sum(after[1:]) - sum(theirs) <= 1, detail)
            if purse:
                purses.append(f"{turn + 1} {name} {purse}")
            yield (f"{title}: the merchant's own gold stays what it is", bool(purse) and own == 0 and purse[0] == purse[1],
                   f"{own} more in the chest, {purse[1] - purse[0]} more in the purse" if purse else "not said")
        if what == BUY:
            worth = counters.bought(turn, name, good)
            if not keeper and worth is None and good in NAMES[:2] and pockets[turn][1][NAMES.index(good)]:
                worth = next(row.worth for row in wares.GOODS if row.title == good)  # What they carry, as in the stock game
            price = price_ext.shown(worth, asks) if worth else 0
            piece = [int(worth is not None and good == one) for one in (*NAMES, "")]
            yield (f"{title}: buys {good} for {price}" if worth else f"{title}: has no {good} for sale",
                   (-coin, got) == (price, piece), f"{-coin} gold, {got}")
            counters.moved(turn, name, good, -sum(piece), price)
        elif what == SELL:
            takes, price = counters.sells(turn, name, good, pays)
            counters.shelf(turn, name)[good][0] += takes  # It goes to the rest
            piece = [-takes * (good == one) for one in (*NAMES, "")]
            yield (f"{title}: the player's own {good} brings {price}", (coin, got) == (price, piece), f"{coin}, {got}")
            counters.moved(turn, name, good, takes, price)
        else:
            yield f"{title}: nothing is bought", (coin, got) == (0, [0] * 4), f"{coin}, {got}"
    yield f"All {len(PLAN)} visits took place", len(said.get("visit", ())) == len(PLAN), ""
    yield ("The script knows what went over the counters", said.get("dealt") == [list(map(str, counters.dealt))],
           f"{said.get('dealt')}, {counters.dealt}")
    (paid, more), (got, less) = counters.paid, counters.got
    evening = [list(map(int, row)) for row in said.get("evening", ())]
    yield ("What was paid before the pause is in the books after the next evening", bool(evening) and evening[0][1::2]
           == [paid, got, 0, 0] and not any(evening[0][4:]), f"{paid} paid, {got} got, {evening}")
    books = [list(map(int, row)) for row in said.get("books", ())]
    yield ("What was paid since then goes into the books, once, and not one coin more", bool(books) and (
        books[0][1], books[0][3], books[0][5] - books[0][4], books[0][6] - books[0][5], *books[0][7:]) == (
            more, less, more - less, 0, 0, 0, 0, 0), f"{more} paid, {less} got, {books}")
    yield ("Bread, ale, mead in the pockets before each talk, after it and once the game has filled them again", None,
           "; ".join(f"{turn + 1} {who} {before} {after} {again}"
                     for turn, (who, before, after, again, _) in pockets.items()))
    yield "Coins in the merchant's own purse before the deal, after it and once shown again", None, "; ".join(purses)
    yield "LOOK at each window: Bread, Ale, Nord Mead and Iron Ingot have one row each and no second one", None, ""


def judge(content):
    return journal.report(claims(content))


TEST = live.Test(files, ("SIWaresTest", "SIAlone", *mod.SCRIPTS), (mod.NAME, "SIWaresTest.esp"), "SIWaresTest",
                 "wares,done", judge, limit=1200, simulated=dict(clamp=True), prepare=prepare)
