"""Some weeks in Whiterun and Riften with everything that the land shows, with nobody at the keyboard.

    python -B -m integration.live weeks         about twenty-four minutes
    python -B -m integration.rehearse weeks     the same in the simulated game
    ... weeks --light                           the same with coin that weighs nothing, as without install.py --heavy

The other sessions of the land look at one part each and mostly set its numbers themselves. Here a new game begins, and
the land's own numbers decide. SIWeeksTest only lets the clock go on, as somebody does who waits, and follows PLAN. The
masters choose their paydays, so the plan names a farm and not a day:

- a payday in person at the first farm, and that evening at the Mare, with a save, a death and a load in the middle
- one at the other farm, where the player takes the bag after two hands. Whoever has nothing at home either is not at
  the Mare
- the Bee and Barb and the street of Riften, and a barter window at Hulda's and one at the smith Balimund's
- 20,000 coins by the road before Whiterun, and what is left of them three days later. In 2 of 12 lives nobody has seen
  them after two
- a rain of gold: 60 coins for every home of Whiterun on a dull day. The Mare has to be full on that evening or the next
- an evening on which no bed is left in Whiterun

At each stop it writes down what the street says and what is there, and after every evening what the books say. Until the
player is at the first farm fabric/ lives the same days with the same luck, so judge() knows every number. After that
it takes the numbers from the books and asks whether the street, the pockets, the rooms, the goods and the prices follow.
"""

from fractions import Fraction
import functools
from math import radians
from statistics import median

from integration import (branch_plugin, journal, land, live, market, payday, price_ext, robot, rooms, session_days,
                         session_guests, session_land, session_rooms, session_wares, wares)
from integration.assembly import plan
from integration.build_counter import installed_game
from integration.esp import Form, Script, bounds, foreign, model, numbers, text
from integration.test_plugins import CLOCK, MARKER
from records import headers


PLUGIN = LOG = "SIWeeksTest"
TOWNS, INNS = tuple(land.TOWNS), session_guests.NAMES
FARMS = {"Chillfurrow": 18, "Pelagia": 17}  # As in payday.json. The second one is robbed
# The sorts of stops in the order of the script. A journey ends in the town that it names
KINDS = ("Mare", "Bee", "Whiterun", "Riften", "Hulda", "Balimund", "to Whiterun", "to Riften", "again", "payday", "robbed",
         "cache", "left", "rain", "beds")
EVENING, NIGHT, DAY, DUSK, SOON = 20.2, 22.5, 11.0, 17.3, 18.5
SAME, NEXT, DULL, NOW = 0, 1, -999, 999  # When: so many evenings later, on a dull day, at once. -18: before farm 18 pays
# Where the player goes, when, and at what hour. A day of the land begins at seven in the evening. A journey begins in the
# street of the other town
PLAN = (
    ("Mare", NEXT, EVENING), ("Whiterun", SAME, NIGHT),
    ("payday", -FARMS["Chillfurrow"], DUSK), ("Mare", NEXT, EVENING), ("again", NOW, 0), ("Hulda", NOW, 0),
    ("Whiterun", SAME, NIGHT),
    ("robbed", -FARMS["Pelagia"], DUSK), ("Mare", NEXT, EVENING), ("Whiterun", SAME, NIGHT), ("to Riften", NOW, 0),
    ("Balimund", SAME, DAY), ("Bee", NEXT, EVENING), ("Bee", NEXT, EVENING), ("Riften", SAME, NIGHT), ("to Whiterun", NOW, 0),
    ("cache", SAME, DAY), ("left", 3, DAY),
    ("rain", DULL, SOON), ("Mare", NEXT, EVENING), ("Mare", NEXT, EVENING),
    ("beds", NEXT, EVENING))
PICTURES = sum(kind != "rain" for kind, *_ in PLAN)
ERRANDS = {"Hulda": "Ale", "Balimund": "Iron Ingot"}  # What the customer buys, one of each
VIEWS = (-128, -1075, 72, 0), (-205, -590, 70, 40)  # From the door of each inn, as in SIGuestsTest
SPOTS = "in the market", "north side of the market"  # Of session_rooms.SPOTS, one in each town
COACHES = 0x108D8D, 0x0B0A00  # Where the carriages stop at Whiterun and Riften. The first is 480 from a piece of road
SEVERIO = 0x02C927
SLOW, SMOOTH = 60, 0.025  # Seconds that an evening may take, so that all pockets are full long before eight, and from picture to picture
CACHE, RAIN, FULL = 20000, 60, 12  # Coins by the road, for each home, and how many guests make a full room


def title(i):
    kind = PLAN[i][0]
    nights = [k for k, (name, *_) in enumerate(PLAN) if name == kind]
    what = {"again": "the Mare after the load", "Whiterun": "the street of Whiterun", "Riften": "the street of Riften",
            "Hulda": "the window of Hulda", "Balimund": "the window of Balimund", "payday": "the payday at Chillfurrow",
            "robbed": "the robbed payday at Pelagia", "cache": "gold by the road", "left": "the gold three days later",
            "rain": "the rain of gold", "beds": "no bed is left"}
    return f"Stop {i + 1} {what.get(kind, f'the {kind}' if kind in INNS else kind)}" + (
        f", {nights.index(i) + 1}" if len(nights) > 1 else "")


# --- The plugin

def files(scripts, weight=branch_plugin.COIN_WEIGHT):
    """The finished mod, the plugin that spends these weeks in it, and the window that buys by itself. weight is that of a
    coin. With 0 it is the game of somebody who has not asked for it."""
    whole, contents, shop, form = session_days.beside(
        f"{PLUGIN}.esp", "Some weeks in Whiterun and Riften. Not part of the mod.", scripts, named=False)
    plugin = shop.plugin
    _, quiet = shop.room("SIWeeksTestRoom", 2)
    stock = branch_plugin.stock(installed_game() / "Data", plan("site.json"), rooms.WANTED)
    streets = [plugin.open(stock[rooms.STREETS[town]], stock[town]) for town in TOWNS]
    spots = [next(row for row in session_rooms.SPOTS if row[1] == name) for name in SPOTS]
    streets = [Form(plugin.place(street, shop.number(), shop.stock(MARKER), (x, y, z + 4), (0, 0, radians(turn)),
                                 persistent=True)) for street, (_, _, (x, y, z), turn) in zip(streets, spots)]
    ones = {kind: [shop.ours(int(next(row["id"] for row in rows if row["name"].endswith(f"{kind}1")), 16))
                   for town in TOWNS for _, rows in session_rooms.PLAN[town]] for kind in ("Boards", "Lamp", "Glow")}
    errand = plugin.add(b"MISC", shop.number(), "SIWeeksTestErrand", [
        bounds((-1, -1, 0), (1, 1, 1)), (b"FULL", text(robot.ERRAND)), model(r"Clutter\Coin01.nif"),
        (b"KSIZ", numbers("I", 2)),
        (b"KWDA", numbers("2I", *map(shop.stock, (session_wares.TOOL, session_wares.FOOD)))),
        (b"DATA", numbers("If", 0, 0))])
    keepers = {keeper.name: keeper for keeper in wares.KEEPERS}
    plain = [number for number, _ in wares.PLAIN]
    shop.quest("SIWeeksTestQuest", Script("SIWeeksTest", dict(
        Books=form("SIFabricBooks"), Clock=form("SIFabricClock"), Wares=form("SIWaresQuest"),
        Rooms=form("SIRoomsQuest"), Usher=form("SIUsherQuest"), Branch=form("SIBranchQuest"),
        Crier=form("SIStreetQuest"), Heap=form("SIHeapQuest"), Road=form(COACHES[0]),
        Bags=[form(f"SIPayday{name}") for name in FARMS],
        Kinds=[KINDS.index(kind) for kind, *_ in PLAN], Whens=[when for _, when, _ in PLAN],
        Hours=[float(hour) for *_, hour in PLAN], Titles=[title(i) for i in range(len(PLAN))],
        Inns=list(map(form, session_guests.DOORS)), Views=[float(place) for view in VIEWS for place in view],
        Streets=streets, Coaches=list(map(form, COACHES)), Quiet=quiet,
        Signs=[form(land.NAMED(town, "Inn")) for town in TOWNS], Ranks=session_guests.RANKS,
        Boards=ones["Boards"], Lamps=ones["Lamp"], Glow=ones["Glow"],
        Traders=[form(keepers[who].person) for who in ERRANDS], Chests=[form(keepers[who].chest) for who in ERRANDS],
        Errands=[3 * i + session_wares.BUY for i in range(len(ERRANDS))],
        Buys=[plain.index(next(good.form for good in wares.GOODS if good.title == what)) for what in ERRANDS.values()],
        Talkers=list(map(form, session_wares.TALKERS)), Errand=errand, Gold=form(0xF),
        GameHour=form(CLOCK["GameHour"]))))
    known = headers(installed_game() / "Data" / branch_plugin.MASTER, foreign(plugin.records.values()))
    return {**whole, **branch_plugin.heavy_coin(branch_plugin.gold_coin(installed_game() / "Data"), weight),
            **shop.finish(scripts, kinds={form: kind for form, (kind, _) in known.items()}, master=contents),
            "Interface/bartermenu.swf": robot.window(names=tuple(ERRANDS.values()))}


def prepare(made):
    """The script measures pictures of the screen. So in the simulated game they always take their time. And gold that
    falls by the road needs ground there."""
    road = made.forms["skyrim.esm", COACHES[0]]
    made.game.floors = {**getattr(made.game, "floors", {}), road.cell.name: road.position[2]}
    made.game.roads = {**getattr(made.game, "roads", {}), road.cell.name: [road.position[:2]]}
    if who := made.forms.get(("skyrim.esm", SEVERIO)):  # He works at Pelagia Farm by day, which nobody here knows
        desk = made.forms[branch_plugin.NAME.lower(), payday.names(plan("payday.json"))["PayDeskPelagia"]]
        who.cell, who.position = desk.cell, tuple(a + b for a, b in zip(desk.position, (900, 0, 0)))
    market.open_shops(made, installed_game() / "Data" / branch_plugin.MASTER, tuple(ERRANDS.values()))
    made.game.frame = made.game.frame or Fraction(1, 60)


# --- The same days by the rules

@functools.lru_cache(maxsize=1)
def begins():
    """The land with which every game begins. Its seven years take some seconds."""
    return session_land.rules().start()


@functools.lru_cache(maxsize=4)
def lived(joined, luck, last):
    """What the street says up to that day if nobody has a hand in it, as {day: {(town, what): number}}."""
    fabric = session_land.rules()
    world, days = fabric.moved(begins(), joined, luck), {}
    while True:
        days[world.days] = {(town, what): fabric.sign(world, t, i)
                            for town, t in land.TOWNS.items() for i, what in enumerate(land.WHAT)}
        if world.days >= last:
            return days
        world.day()


def shut(town, before, homes):
    """The rooms of a town that are boarded up after an evening with so many homes, if these were before it. Somebody
    moves in again when there are two homes more, or when the town is full."""
    return frozenset(i for i, few in enumerate(session_rooms.FEW[town])
                     if homes <= few or i in before and homes < min(few + 2, session_rooms.FULL[town]))


def boards(days, told):
    """How many rooms can be boarded up in each town on each day, as {(town, day): numbers}. told are the days whose
    evening the street has surely shown. If several pass at once it may have shown the others or not."""
    found = {}
    for t, town in enumerate(TOWNS):
        states = {frozenset()}
        for day, signs in sorted(days.items()):
            after = {shut(t, state, signs[town, "Homes"]) for state in states}
            states = after if day in told else states | after
            found[t, day] = {len(state) for state in states}
    return found


# --- What has come of it

def signs_of(rows):
    """What the books say after each evening, as {day: {(town, what): number}}."""
    names = [(town, what) for town in TOWNS for what in land.WHAT]
    return {int(day): dict(zip(names, map(int, row))) for day, *row in rows if len(row) == len(names)}


def met(log):
    """Yields (what was checked, whether it held, detail). None in place of an answer asks somebody to look."""
    told = {name: [[float(word) for word in row] for row in rows]
            for name, rows in journal.told(log, "weeks").items() if "|" not in name}
    at = {name: {int(row[0]): row[1:] for row in told.get(name, [])} for name in (
        "stop", "street", "ready", "rooms", "window", "journey", "loaded", "line", "gold", "rain", "beds",
        "behind")}
    inside = {}
    for i, *row in told.get("inside", []):
        inside.setdefault(int(i), []).append(row)
    looks = {}
    for i, look, k, *row in told.get("guest", []):
        looks.setdefault(int(i), {}).setdefault(int(look), {})[int(k)] = row
    joined, luck, version = map(int, (told.get("land") or [[-1, 0, 0]])[0])
    yield "The land has joined on the first day of this game", (joined, version) == (0, 2), f"day {joined}, luck {luck}"
    evenings = told.get("evening", [])
    yield from passed(evenings)
    days = signs_of(told.get("books", []))
    yield from alone(days, at["stop"], joined, luck)
    shown = boards(days, {row[0] for row in evenings})
    purses, tonight = ({int(day): row for day, *row in told.get(name, [])} for name in ("purse", "tonight"))
    odd = [day for day, row in purses.items() if row != tonight.get(day)]
    yield ("After every evening each pocket holds what the books say its homes leave at the inn", len(purses) > 5 and not odd,
           f"{len(purses)} evenings" + (f", not on day {', '.join(map(str, odd))}" if odd else ""))
    out = {day: sum(coin > 0 for coin in row) for day, row in purses.items()}
    hands = {}
    for i, _, *row in told.get("hand", []):
        hands.setdefault(int(i), []).append(row)

    many, pace, rough, poor = {name: {} for name in INNS}, {name: {} for name in INNS}, [], []
    for i, (kind, *_) in enumerate(PLAN):
        name = title(i)
        if i not in at["stop"]:
            yield f"{name}: the player was there", False, ""
            continue
        day, phase, now, frame, longest, answers, number, books, coin = at["stop"][i]
        signs, street = days.get(int(day), {}), at["street"].get(i, [])
        wrong = [f"{what} of {town} {value:g}, not {signs[town, what]:g}" for (town, what), value in zip(signs, street)
                 if value != signs[town, what]]
        yield (f"{name}: the street has the numbers of that day", phase == 4 and not wrong
               and day == (now + 5) // 24 and len(street) == len(signs) > 0,
               "; ".join(wrong) or f"day {day:g}, a picture every {1000 * frame:.1f} ms, at most {1000 * longest:.0f}")
        rough += [name] if not 0 < frame < SMOOTH else []
        poor += [f"{name}: day {number:g}, {books:g} and {coin:g} coins"] if (
            (answers, number) != (1, now // 24) or books != coin) else []
        if kind in INNS or kind == "again":
            t = INNS.index(kind) if kind in INNS else 0
            here, number = looks.get(i, {}), signs.get((TOWNS[t], "Inn"), 0)
            meant = None if t else {k for k, coins in enumerate(purses.get(int(day), [])) if coins > 0}
            wanted = session_guests.come(number) if t else len(meant)
            yield from ((f"{name}: {claim}", held, detail) for claim, held, detail in session_guests.visit(
                t, int(number), here, spare=wanted // 7, wanted=meant))
        if kind in INNS:
            many[kind][int(day)] = sum(row[0] == 1 for row in here.get(0, {}).values())
            pace[kind][int(day)] = 1000 * frame
            _, took, settled = at["ready"].get(i, (0, 0, 0))
            yield (f"{name}: the usher was done before the player came in", settled == 1, f"after {took:.1f} s, inside "
                   + ", ".join(f"{there:g} after {seconds:.1f} s" for seconds, there in inside.get(i, [])))
        elif kind in TOWNS:
            t = TOWNS.index(kind)
            yield (f"{name}: as many rooms are boarded up as homes are gone",
                   *street_of(t, shown.get((t, int(day)), set()), at["rooms"].get(i, [0] * 4)))
        elif kind in ERRANDS:
            yield from trade(name, kind, signs, at["window"].get(i), at["behind"].get(i))
        elif kind == "again":
            loaded, news = at["loaded"].get(i, (0, 0))
            yield (f"{name}: a save was loaded, and the land told everybody once more", loaded == 1 and news > 0,
                   f"{news:g} times")
        elif kind in ("payday", "robbed"):
            yield from line(name, kind == "robbed", at["line"].get(i), hands.get(i, []))
        elif kind == "cache":
            yield (f"{name}: all of it lies there, and the books do not know it yet", at["gold"].get(i, [])[:2] == [CACHE, 0],
                   f"{at['gold'].get(i)}")
        elif kind == "left":
            lies, known = at["gold"].get(i, [0, -1])[:2]
            yield (f"{name}: people have taken some, and as much lies there as the books say", lies == known < CACHE,
                   f"{lies:g} left, {known:g} in the books")
        elif kind == "rain":
            yield from rain(name, at["rain"].get(i), int(day), out)
        elif kind == "beds":
            took, price, slept, beds = at["beds"].get(i, (0, 1, 0, 1))
            yield (f"{name}: every bed was for sale, and none is left", took > 0 and price == 0 and slept >= beds > 0,
                   f"{took:g} taken, {slept:g} of {beds:g}")
        else:
            hours, away = at["journey"].get(i, (0, 0))
            yield (f"{name}: the way takes hours, and the player is there", 0.2 < hours < 24 and away < 1000,
                   f"{hours:.1f} hours, {away:.0f} away")

    yield (f"At every stop the next picture comes within {1000 * SMOOTH:.0f} ms", bool(at["stop"]) and not rough,
           ", ".join(rough))
    yield ("The bank is always on the same day, and its strongbox holds what the books say",
           bool(at["stop"]) and not poor, "; ".join(poor))
    paid = [int(at["stop"][i][0]) + 1 for i, (kind, *_) in enumerate(PLAN) if kind == "payday" and i in at["stop"]]
    yield ("On the evening of the payday more guests have coin than on most others",
           bool(paid and out) and out.get(paid[0], 0) > median(out.values()),
           ", ".join(f"day {day}: {n}" for day, n in out.items()))
    for name in INNS:
        full, thin = (pick(many[name], key=many[name].get) if many[name] else 0 for pick in (max, min))
        yield (f"{name}: a full evening costs less than a millisecond a picture",
               len(many[name]) > 1 and pace[name][full] - pace[name][thin] < 1,
               ", ".join(f"day {day}: {n} people, {pace[name][day]:.1f} ms" for day, n in many[name].items()))
    yield f"The session reached its end with {PICTURES} pictures", told.get("done") == [[PICTURES]], ""
    yield ("LOOK, without the names first: which evenings at the Mare were full, and why?", None,
           "after the payday and after the rain of gold. On a dull evening the long bench is empty")
    yield "LOOK at the two paydays: a line before whoever pays, and after the robbery people who stay and wait", None, ""
    yield "LOOK by the road: purses or sacks, and three days later fewer of them or none", None, ""
    yield "LOOK at the last picture: somebody without a bed sits by the fire or lies on straw", None, ""
    yield "LOOK at the pictures of the inns: nobody stands in a table, in a wall or in somebody else", None, ""
    yield "LOOK at the windows: one row for each kind of bread, ale, mead and ingot, at one price", None, ""
    yield "LOOK at the streets: boards where the numbers say so, and no light behind them", None, ""


def alone(days, stops, joined, luck):
    """Until the first payday nobody has a hand in the land, so it lives as the rules say."""
    first = next(i for i, (kind, *_) in enumerate(PLAN) if kind == "payday")
    last = int(stops[first][0]) if first in stops else -1
    own = lived(max(joined, 0), luck, last) if last >= 0 else {}
    wrong = [day for day in own if day in days and days[day] != own[day]]
    yield ("Until the first payday the land lives as its rules say", bool(own) and len(days) > 0 and not wrong,
           f"days {min(own, default=0)} to {last}" + (f", but not {', '.join(map(str, wrong))}" if wrong else ""))


def line(name, robbed, row, hands):
    """What came of a payday in person. hands has (guest, what they still have to get, what they got, coin in the pocket).
    The pay of the master's own home stays in the bag."""
    _, laid, many, done, taken, left = row or [0] * 6
    got = [coin for _, _, coin, _ in hands]
    yield f"{name}: everybody had a turn", 0 < many == done == len(hands), f"{done:g} of {many:g}"
    yield (f"{name}: no coin is lost between the bag, the pockets and the player", laid == sum(got) + taken + left > 0,
           f"{laid:g} counted out, {sum(got):g} paid, {taken:g} taken, {left:g} left")
    yield (f"{name}: whoever was paid has it in the pocket", bool(hands) and all(
        coins == coin for _, _, coin, coins in hands), "")
    if robbed:
        yield (f"{name}: those behind the robbery got nothing", taken > 0 and [coin > 0 for coin in got] == [True] * 2 + [
            False] * (len(got) - 2), f"{got}")
    else:
        yield (f"{name}: everybody has what the books owed them, or the bag was empty", bool(hands) and (
            left == 0 or not any(due for _, due, *_ in hands)), f"{got}")


def rain(name, row, day, out):
    """Whether a rain of gold fills the room. day is the last evening before it, and out how many have coin on each."""
    homes, gave, before = row or [0, 0, 99]
    yield f"{name}: every home of Whiterun has got its coin", 0 < homes * RAIN == gave, f"{homes:g} homes"
    after = [out.get(day + 1, 0), out.get(day + 2, 0)]
    yield (f"{name}: the Mare is full on that evening or the next", max(after) >= FULL and before < FULL,
           f"{before:g} homes sat there the evening before, then {after[0]} and {after[1]} guests")


def passed(evenings):
    """Each evening: it came, everybody heard of it, and it took a few seconds in which the game ran smoothly."""
    seen = [int(row[0]) for row in evenings]
    yield ("The player has seen every evening once", len(seen) > 5 and seen == list(range(seen[0], seen[0] + len(seen))),
           " ".join(map(str, seen)))
    yield (f"No evening takes longer than {SLOW} seconds", bool(evenings) and all(row[1] < SLOW for row in evenings),
           ", ".join(f"{row[1]:.1f}" for row in evenings))
    yield ("Meanwhile the game runs smoothly", bool(evenings) and max(row[2] for row in evenings) < SMOOTH,
           ", ".join(f"{1000 * row[2]:.1f} ms, at most {1000 * row[3]:.0f}" for row in evenings[1:]))
    yield "The guests have heard of every evening", bool(evenings) and all(row[4] >= 1 for row in evenings), ""


def street_of(town, wanted, row):
    """Whether so many rooms are boarded up as can be, with boards on them and lamps on all others, and the figures."""
    off, boarded, lamps, glow = row
    rest = len(session_rooms.FEW[town]) - off
    return off in wanted and [boarded, lamps, glow] == [off, rest, rest], (
        f"{off:g} marks off, {boarded:g} rooms with boards, {lamps:g} with a lamp, {glow:g} with a glow, "
        f"expected {' or '.join(map(str, sorted(wanted)))}")


def trade(name, who, signs, row, behind):
    """The window of a merchant has what the numbers of that day make of the shelf, at that price. behind is what lies in
    the books behind the six counters of the land."""
    if not row or not signs or not behind:
        yield f"{name}: the player has traded there", False, ""
        return
    talking, opened, closed, waited, speech, coin, got, left, *shelf = row
    yield (f"{name}: the window opened and closed, and nothing of ours is left", (opened, closed, left) == (1, 1, 0),
           f"after {waited:.2f} s" + ("" if talking else ", and nobody reported the talk"))
    own = [signs[town, what] for town in TOWNS for what in wares.NUMBERS]
    counters = session_wares.Counters(own, own, [behind, behind])
    wanted = {what: tuple(row) for what, row in counters.shelf(0, who).items() if row[0]}
    lies = {good.title: (int(n), good.values[int(k)])
            for good, n, k in zip(wares.GOODS, shelf[::2], shelf[1::2]) if n}
    yield (f"{name}: as many lie there as the price allows, and each good has one price", lies == wanted,
           ", ".join(f"{n} {what} worth {worth}" for what, (n, worth) in lies.items()) + (
               "" if lies == wanted else f". Expected {wanted}"))
    worth = counters.bought(0, who, ERRANDS[who])
    price = price_ext.shown(worth, price_ext.factors(speech)[0]) if worth else 0
    yield f"{name}: buys {ERRANDS[who]} for {price}", (-coin, got) == (price, bool(worth)), f"{-coin:g} gold, {got:g}"


def judge(log):
    return journal.report(met(log))


TEST = live.Test(files, tuple(dict.fromkeys((PLUGIN, "SIAlone", *branch_plugin.SCRIPTS))),
                 (branch_plugin.NAME, branch_plugin.HEAVY_COIN, f"{PLUGIN}.esp"), LOG, "weeks,done", judge, 1800,
                 simulated=dict(clamp=True), prepare=prepare)
