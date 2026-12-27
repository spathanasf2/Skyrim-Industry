"""Two weeks in Whiterun and Riften with everything that the land shows, with nobody at the keyboard.

    python -B -m integration.live weeks         about twelve minutes
    python -B -m integration.rehearse weeks     the same in the simulated game

The other sessions of the land look at one part each and mostly set its numbers themselves. Here a new game begins, and
the land's own numbers decide. SIWeeksTest only lets the clock go on, as somebody does who waits, and follows PLAN: the
Bannered Mare on Whiterun's paydays and on thin evenings, the Bee and Barb on Riften's, the streets of both towns by
night, a barter window at Hulda's and one at the smith Balimund's, three journeys, three days at once, and a save, a
death and a load in the middle of the evening on which the Mare is full.

At each stop it writes down what the street says and what is there. fabric/ lives the same days with the same luck. So
judge() knows every number of the street, and from it the guests, the boarded rooms, the goods and the prices.
"""

from fractions import Fraction
import functools
from math import radians

from integration import (branch_plugin, journal, land, live, market, price_ext, robot, rooms, session_days,
                         session_guests, session_land, session_rooms, session_wares, wares)
from integration.assembly import plan
from integration.build_counter import installed_game
from integration.esp import Form, Script, bounds, foreign, model, numbers, text
from integration.test_plugins import CLOCK, MARKER
from records import headers


PLUGIN = LOG = "SIWeeksTest"
TOWNS, INNS = tuple(land.TOWNS), session_guests.NAMES
# The sorts of stops in the order of the script. A journey ends in the town that it names
KINDS = "Mare", "Bee", "Whiterun", "Riften", "Hulda", "Balimund", "to Whiterun", "to Riften", "again", "absence"
EVENING, NIGHT, DAY = 20.2, 22.5, 11.0
# Where the player goes, on which day of the land, and at what hour. A day of the land begins at seven in the evening.
# Nobody waits where no day is given. People get their pay on the second day of the week in Whiterun and on the sixth in
# Riften, whatever luck a land has. A journey begins in the street of the other town
PLAN = (
    ("Mare", 1, EVENING), ("Whiterun", 1, NIGHT),
    ("Mare", 2, EVENING), ("again", 0, 0), ("Hulda", 0, 0), ("Whiterun", 2, NIGHT), ("to Riften", 0, 0),
    ("Balimund", 3, DAY), ("Bee", 5, EVENING), ("Bee", 6, EVENING), ("Riften", 6, NIGHT), ("to Whiterun", 0, 0),
    ("Mare", 9, EVENING), ("Whiterun", 9, NIGHT), ("to Riften", 0, 0),
    ("absence", 12, EVENING), ("Bee", 0, 0), ("Bee", 13, EVENING), ("Riften", 14, NIGHT))
PAYDAYS = {"Mare": 2, "Bee": 6}  # Days of the week
LAST = max(day for _, day, _ in PLAN)
PICTURES = sum(kind != "absence" for kind, *_ in PLAN)
ERRANDS = {"Hulda": "Ale", "Balimund": "Iron Ingot"}  # What the customer buys, one of each
VIEWS = (-128, -1075, 72, 0), (-205, -590, 70, 40)  # From the door of each inn, as in SIGuestsTest
SPOTS = "in the market", "north side of the market"  # Of session_rooms.SPOTS, one in each town
COACHES = 0x108D8D, 0x0B0A00  # Where the carriages stop at Whiterun and Riften
SLOW, SMOOTH = 20, 0.025  # Seconds that an evening may take, and from picture to picture


def day_of(i):
    """The day of the land at a stop. A journey may take the player into the next one."""
    return next(day for _, day, _ in reversed(PLAN[:i + 1]) if day)


def title(i):
    kind = PLAN[i][0]
    what = {"again": "the Mare after the load", "Whiterun": "the street of Whiterun", "Riften": "the street of Riften",
            "Hulda": "the window of Hulda", "Balimund": "the window of Balimund", "absence": "three days at once"}
    return f"Day {day_of(i)} {what.get(kind, f'the {kind}' if kind in INNS else kind)}"


# --- The plugin

def files(scripts):
    """The finished mod, the plugin that spends the two weeks in it, and the window that buys by itself."""
    whole, contents, shop, form = session_days.beside(
        f"{PLUGIN}.esp", "Two weeks in Whiterun and Riften. Not part of the mod.", scripts, named=False)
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
        Kinds=[KINDS.index(kind) for kind, *_ in PLAN], Days=[day for _, day, _ in PLAN],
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
    return {**whole, **shop.finish(scripts, kinds={form: kind for form, (kind, _) in known.items()}, master=contents),
            "Interface/bartermenu.swf": robot.window(names=tuple(ERRANDS.values()))}


def prepare(made):
    """The script measures pictures of the screen. So in the simulated game they always take their time."""
    market.open_shops(made, installed_game() / "Data" / branch_plugin.MASTER, tuple(ERRANDS.values()))
    made.game.frame = made.game.frame or Fraction(1, 60)


# --- The same days by the rules

@functools.lru_cache(maxsize=1)
def begins():
    """The land with which every game begins. Its seven years take some seconds."""
    return session_land.rules().start()


@functools.lru_cache(maxsize=4)
def lived(joined, luck):
    """What the street says on each day of the two weeks, as {day: {(town, what): number}}."""
    fabric = session_land.rules()
    world, days = fabric.moved(begins(), joined, luck), {}
    while True:
        days[world.days] = {(town, what): fabric.sign(world, t, i)
                            for town, t in land.TOWNS.items() for i, what in enumerate(land.WHAT)}
        if world.days >= joined + LAST:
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

def met(log):
    """Yields (what was checked, whether it held, detail). None in place of an answer asks somebody to look."""
    told = {name: [[float(word) for word in row] for row in rows]
            for name, rows in journal.told(log, "weeks").items() if "|" not in name}
    at = {name: {int(row[0]): row[1:] for row in told.get(name, [])} for name in (
        "stop", "street", "ready", "rooms", "window", "journey", "loaded")}
    inside = {}
    for i, *row in told.get("inside", []):
        inside.setdefault(int(i), []).append(row)
    looks = {}
    for i, look, k, *row in told.get("guest", []):
        looks.setdefault(int(i), {}).setdefault(int(look), {})[int(k)] = row
    joined, luck, version = map(int, (told.get("land") or [[-1, 0, 0]])[0])
    yield "The land has joined on the first day of this game", (joined, version) == (0, 1), f"day {joined}, luck {luck}"
    evenings = told.get("evening", [])
    yield from passed(evenings)
    days = lived(max(joined, 0), luck)
    shown = boards(days, {row[0] for row in evenings})

    many, pace, rough, poor = {name: {} for name in INNS}, {name: {} for name in INNS}, [], []
    for i, (kind, planned, _) in enumerate(PLAN):
        name = title(i)
        if i not in at["stop"]:
            yield f"{name}: the player was there", False, ""
            continue
        day, phase, now, frame, longest, answers, number, books, coin = at["stop"][i]
        signs, street = days.get(int(day), {}), at["street"].get(i, [])
        wrong = [f"{what} of {town} {value:g}, not {signs[town, what]}" for (town, what), value in zip(signs, street)
                 if value != signs[town, what]]
        yield (f"{name}: the street has the numbers of that day", phase == 4 and not wrong
               and day == (now + 5) // 24 == (planned or day) and len(street) == len(signs) > 0,
               "; ".join(wrong) or f"day {day:g}, a picture every {1000 * frame:.1f} ms, at most {1000 * longest:.0f}")
        rough += [name] if not 0 < frame < SMOOTH else []
        poor += [f"{name}: day {number:g}, {books:g} and {coin:g} coins"] if (
            (answers, number) != (1, now // 24) or books != coin) else []
        if kind in INNS or kind == "again":
            t = INNS.index(kind) if kind in INNS else 0
            here, number = looks.get(i, {}), signs.get((TOWNS[t], "Inn"), 0)
            yield from ((f"{name}: {claim}", held, detail) for claim, held, detail in session_guests.visit(
                t, number, here, spare=session_guests.come(number) // 7))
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
            yield from trade(name, kind, signs, at["window"].get(i))
        elif kind == "again":
            loaded, news = at["loaded"].get(i, (0, 0))
            yield (f"{name}: a save was loaded, and the land told everybody once more", loaded == 1 and news > 0,
                   f"{news:g} times")
        elif kind != "absence":
            hours, away = at["journey"].get(i, (0, 0))
            yield (f"{name}: the way takes hours, and the player is there", 0.2 < hours < 24 and away < 1000,
                   f"{hours:.1f} hours, {away:.0f} away")

    yield (f"At every stop the next picture comes within {1000 * SMOOTH:.0f} ms", bool(at["stop"]) and not rough,
           ", ".join(rough))
    yield ("The bank is always on the same day, and its strongbox holds what the books say",
           bool(at["stop"]) and not poor, "; ".join(poor))
    for name in INNS:
        full, thin = ([day for day in many[name] if (day % 7 == PAYDAYS[name]) == pay] for pay in (True, False))
        yield (f"{name}: on every payday more people come than on any other evening", bool(full and thin) and min(
            many[name][day] for day in full) > max(many[name][day] for day in thin),
               ", ".join(f"day {day}: {n}" for day, n in many[name].items()))
        yield (f"{name}: a full evening costs less than a millisecond a picture", bool(full and thin) and max(
            pace[name][day] for day in full) - min(pace[name][day] for day in thin) < 1,
               ", ".join(f"day {day}: {ms:.1f} ms" for day, ms in pace[name].items()))
    bought = [int((town, what) in {("Whiterun", "Ale"), ("Riften", "Iron")})
              for town in TOWNS for what in wares.NUMBERS]
    yield "The shops have counted what was bought", told.get("dealt") == [bought], f"{told.get('dealt')}"
    yield f"The session reached its end with {PICTURES} pictures", told.get("done") == [[PICTURES]], ""
    yield ("LOOK, without the names first: which evenings at each inn were paydays?", None,
           "on the others the long table is nearly empty")
    yield "LOOK at the pictures of the inns: nobody stands in a table, in a wall or in somebody else", None, ""
    yield "LOOK at the windows: one row for each kind of bread, ale, mead and ingot, at one price", None, ""
    yield "LOOK at the streets: boards where the numbers say so, and no light behind them", None, ""


def passed(evenings):
    """Each evening: it came, everybody heard of it, and it took a few seconds in which the game ran smoothly."""
    hidden = {day for i, (kind, last, _) in enumerate(PLAN) if kind == "absence"
              for day in range(day_of(i - 1) + 1, last)}
    seen = [int(row[0]) for row in evenings]
    yield ("The player has seen every evening of the two weeks once, but for those of the absence",
           seen == sorted(set(seen)) and set(range(LAST + 1)) - set(seen) <= hidden, " ".join(map(str, seen)))
    yield (f"No evening takes longer than {SLOW} seconds, and the absence no longer than two of them",
           bool(evenings) and all(row[1] < SLOW * (1 + (row[0] - 1 in hidden)) for row in evenings),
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


def trade(name, who, signs, row):
    """The window of a merchant has what the numbers of that day make of the shelf, at that price."""
    if not row or not signs:
        yield f"{name}: the player has traded there", False, ""
        return
    talking, opened, closed, waited, speech, coin, got, left, *shelf = row
    yield (f"{name}: the window opened and closed, and nothing of ours is left", (opened, closed, left) == (1, 1, 0),
           f"after {waited:.2f} s" + ("" if talking else ", and nobody reported the talk"))
    own = [signs[town, what] for town in TOWNS for what in wares.NUMBERS]
    counters = session_wares.Counters(own, own)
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
                 (branch_plugin.NAME, f"{PLUGIN}.esp"), LOG, "weeks,done", judge, 900, simulated=dict(clamp=True),
                 prepare=prepare)
