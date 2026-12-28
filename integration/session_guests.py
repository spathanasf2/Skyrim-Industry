"""The two inns with thirty-four, seventeen and four homes in the evening, with nobody at the keyboard.

    python -B -m integration.live guests         about fourteen minutes
    python -B -m integration.rehearse guests     the same in the simulated game

First the guests stand in rows in a bright room, for somebody to look at their faces. Then the clock jumps to the
evening, and as many have to be at the inns as the land says. After that SIGuestsTest decides itself: it sets the number
of the Bee, and at the Mare it gives as many people coin as came there at that number up to the last release. It visits
both inns with each of three numbers. The first visit is to the full Bee and Barb, because then the priest Maramal
preaches there. At the Mare with its last four guests one loses the purse and gets another one from the player, and a mug
is empty when the hour is full. At midnight the Bee has to empty. On the next day the player waits at the Mare until half
past eight, and people have to come in by a door. Two guests have died, one of them with coin that the player takes, and
after a week somebody else has to have the place of the other.

Simulated people know every stock door and never get into each other's way. So seats, jams, faces and the time of a
picture are for the running game.
"""

from math import dist
import re

from integration import assembly, branch_plugin, fake_pockets, guests, journal, live, session_days  # noqa: F401
from integration.build_counter import installed_game
from integration.esp import Script, bounds, foreign, lamp
from integration.test_plugins import CLOCK
from records import headers


PLUGIN = LOG = "SIGuestsTest"
PLAN = assembly.plan("inns.json")
INNS, RANKS, EACH = PLAN["inns"], PLAN["ranks"], len(PLAN["ranks"])
NAMES = "Mare", "Bee"
STEPS = 34, 17, 4  # How many sit at an inn on a payday, on the evening after and on a thin one
DOORS = 0x016072, 0x044BD7  # Something that stands in each inn
PRIEST, WAITER = 0x019DD5, 0x019DC9  # Maramal preaches to Talen-Jei. Keerava listens from behind the counter
PULPIT = 75, -273
BRYNJOLF, CITY = 0x020545, 0x01A26F
PICTURES = 4 + 4 * len(STEPS) + 5
PURSE, GIFT, SOON = 60, 45, 10  # Coins, as in the script, and seconds within which a pocket has to work
NUMBER = re.compile(r"-?\d{1,9}(\.\d+)?")  # And not a row of nineteen places
HIGH = 90  # The floors are at 64 to 71, a bench at 98 and a table at 131
# Where the street door of the Mare leads, and the one behind the kitchen. And how far one gets before a look: a round
# past nineteen people took two seconds on 27 December 2026, and the last of them had walked 350 by then
ENTRANCES, STEPS_IN = ((-125, -1102), (-1152, -576)), 450


def come(number):
    return sum(rank <= number for rank in RANKS)


def files(scripts):
    """The finished mod, and the plugin that visits the inns."""
    mod, contents, shop, form = session_days.beside(
        f"{PLUGIN}.esp", "Visits the guests of the inns. Not part of the mod.", scripts, named=False)
    _, quiet = shop.room("SIGuestsTestRoom", 2)
    bright, stage = shop.room("SIGuestsTestStage", 5)
    light = shop.plugin.add(b"LIGH", shop.number(), "SIGuestsTestLamp", [
        bounds((-8, -8, -8), (8, 8, 8)), *lamp(700, (255, 244, 225), 1.6)])
    for x in (-250, 0, 250):
        shop.put(bright, light, (x, -40, 190))
    shop.quest("SIGuestsTestQuest", Script("SIGuestsTest", dict(
        Usher=form("SIUsherQuest"), Books=form("SIFabricBooks"), Gold=form(0xF),
        Signs=[form(guests.land.NAMED(inn["town"], "Inn")) for inn in INNS],
        Rooms=list(map(form, DOORS)), Sermon=list(map(form, (PRIEST, WAITER))), Talker=form(BRYNJOLF), Quiet=quiet,
        Stage=stage, City=form(CITY), Each=EACH, Steps=list(STEPS),
        **{name: form(CLOCK[name]) for name in ("GameHour", "TimeScale")})))
    known = headers(installed_game() / "Data" / branch_plugin.MASTER, foreign(shop.plugin.records.values()))
    return {**mod, **shop.finish(scripts, kinds={form: kind for form, (kind, _) in known.items()}, master=contents)}


# --- What has come of it

def troubles(t, here):
    """Who of the guests in an inn is where nobody should be. here is {place in the list: (sits, x, y, z)}."""
    for i, (sits, *at) in here.items():
        others = [other[1:3] for j, other in here.items() if j != i and other[0] != 3]
        if not 40 < at[2] < HIGH:
            yield i, f"at the height of {at[2]:.0f}, on a table or below the floor"
        elif not sits and any(guests.within(row, *at[:2], -10) for row in INNS[t]["furniture"]):
            yield i, "inside a table or a bench"
        elif sits != 3 and any(dist(at[:2], other) < 18 for other in others):
            yield i, "inside somebody"
        elif dist(at[:2], INNS[t]["guests"][i]["at"][:2]) > 420:
            yield i, "far from the place meant"


def visit(t, number, looks, spare=0, wanted=None):
    """What one visit shows. looks has {guest: (inside, about, sits, x, y, z)} for the moment of coming in and later.
    about is 1 for the inn, 3 for the inn if the usher has sent them aside because they found no way to a seat, and 4 for the
    song of a bard, for which the stock game takes people out of their seats. On 27 December 2026 it took four at once.

    wanted: those with coin for tonight. Without it the first ones, as many as come at that number.
    spare: so many may do something else. On one payday of the two weeks in Skyrim two of fifteen came late, and one
    stood beside a bench without wanting to be there. Nobody knows why. Everybody is asked again an hour later."""
    name, first = f"{NAMES[t]}, {number} in the land", f"the first {come(number)}"
    if wanted is None:
        wanted = set(range(come(number)))
    else:
        first = "those with coin for a mug"
    begin, last = looks.get(0, {}), looks.get(2, {})
    wish, there = ({i for i, row in begin.items() if row[k] in (1, 3, 4)} for k in (1, 0))
    yield f"{name}: {first} want to be there", wish <= wanted and len(wanted - wish) <= spare, f"{sorted(i + 1 for i in wish)}"
    yield f"{name}: all of them are there when the player comes in", there <= wanted and len(wanted - there) <= spare, f"{len(there)} there"
    here = {i: row[2:] for i, row in last.items() if row[0]}
    listen = {i for i, row in last.items() if row[1] == 4}
    seats = {i for i in wanted - listen if INNS[t]["guests"][i]["does"] == "sits"}
    without = [i + 1 for i in sorted(seats) if here.get(i, [0])[0] != 3]
    yield f"{name}: everybody who wants a seat has one", len(without) <= spare, (
        f"{len(seats) - len(without)} of {len(seats)}, without one {without}")
    since = {1: looks.get(1, begin), 3: begin}  # Somebody aside may stand where they were a moment ago, but not for good
    still = [i + 1 for i in sorted(seats) if here.get(i, [3])[0] != 3
             and last[i][3:6] == since.get(last[i][1], {}).get(i, ())[3:6]]
    yield f"{name}: nobody stands still where a seat is free", not still, f"{still}"
    climbs = [f"{i + 1} was at the height of {row[5]:.0f}" for i, row in begin.items() if row[0] and row[5] >= HIGH]
    found = climbs + [f"{i + 1} is {why}" for i, why in troubles(t, here) if i not in listen]
    yield f"{name}: nobody is stuck", not found and len(here) >= len(wanted) - spare, "; ".join(found)


def met(log):
    """Yields (what was checked, whether it held, detail). None in place of an answer asks somebody to look."""
    told = {name: [[float(word) if NUMBER.fullmatch(word) else word for word in row] for row in rows]
            for name, rows in journal.told(log, "guests").items()}
    looks = {}
    for t, number, look, i, *row in told.get("guest", []):
        looks.setdefault((int(t), int(number)), {}).setdefault(int(look), {})[int(i)] = row
    land, *tonight = (told.get("land") or [[0] * 5])[0]
    yield ("The land has sent word after every evening", told.get("silent") == [[0]] if land else None,
           "" if land else "it is not part of this build")
    out, sign = tonight[:2]  # How many guests of the Mare have coin, and how many homes sit at the Bee
    yield "On the first evening as many are at both inns as the land says", tonight[2:] == [out, come(sign)], tonight
    homes, coins = (told.get("seats") or [[-1, 0]])[0]
    yield ("The land has given coin to a guest for every two or three homes that go out",
           out <= homes <= 4 * out and (coins > 0) == (homes > 0), f"{homes:g} homes, {out:g} guests, {coins:g} coins")
    for number in STEPS:
        for t in range(2):
            yield from visit(t, number, looks.get((t, number), {}))
    for t in range(2):
        seated = [sum(row[2] == 3 for row in looks.get((t, number), {}).get(2, {}).values()) for number in STEPS]
        yield f"{NAMES[t]}: the more come, the more sit", seated[0] > seated[1] > seated[2] > 0, seated
        frame = {int(row[1]): 1000 * row[2] for row in told.get("frame", []) if row[0] == t}
        yield (f"{NAMES[t]}: nineteen guests cost less than a millisecond a picture",
               len(frame) == len(STEPS) and frame[STEPS[0]] - frame[STEPS[-1]] < 1,
               ", ".join(f"{number}: {ms:.1f} ms" for number, ms in frame.items()))
    yield from pockets(told)
    yield from sermon(told.get("scene", []), looks.get((1, STEPS[0]), {}))
    ends = told.get("closing", [])
    yield ("The Bee empties within a minute after midnight", bool(ends) and ends[-1][1] <= 3,
           "; ".join(f"{seconds:.0f} s: {left:g}" for seconds, left in ends))
    yield ("All but the dead one are in the closed room after hours that nobody saw",
           told.get("home") == [[2 * EACH - 1]], "")
    mare, bee, *inside = (told.get("came") or [[0, 0, -1, -1]])[0]
    meant = str((told.get("meant") or [[""]])[0][0])
    yield from entrances(told.get("first", []), [i for i, coin in enumerate(meant) if coin == "1"])
    yield ("At the Bee as many are there at once as the land says", inside[1] == come(bee) - (bee >= RANKS[2]),
           f"{inside[1]:g}, the land says {bee:g}")
    ways = told.get("way", [])
    for part, words in enumerate(("the gate", "the temple")):
        rows = [(seconds, row[part::2].count("1")) for seconds, row in ways]
        yield (f"They come from {words} into the Mare on foot",
               bool(rows) and 5 * rows[-1][1] >= 4 * len(range(part, EACH, 2)),
               "; ".join(f"{seconds:.0f} s: {there}" for seconds, there in rows[1::3] + rows[-1:]))
    yield ("The dead one lies there, is gone a day later, and after eight days somebody lives in that place",
           told.get("life") == [["tonight", 1, 0], ["a day later", 1, 1], ["after eight days", 0, 0]], told.get("life"))
    yield f"The session reached its end with {PICTURES} pictures", told.get("done") == [[PICTURES]], ""
    yield "LOOK: the four pictures of rows", None, "no black face, no two alike in a town, and clothes that fit"
    yield "LOOK, without the names first: which evening was the full one?", None, "with 4 the long table is empty"
    yield ("LOOK: the last picture and the first of the Bee's rows", None,
           "the third guest of the Bee may be somebody else now")


def pockets(told):
    """Real coin at the Mare: after the game has made the pockets anew, stolen, given, drunk and taken from a body."""
    rows = {int(row[0]): row[1:] for row in told.get("coin", [])}
    yield ("Mare: every pocket holds what it should, also when the game has just loaded somebody for the first time",
           rows == {number: [PURSE * come(number)] * 2 for number in STEPS}, f"{rows}")
    coins, seconds, _ = (told.get("taken") or [[0, 99, 0]])[0]
    yield "Whoever has lost their purse gets up", coins == PURSE and seconds < SOON, f"{coins:g} coins, {seconds:.1f} s"
    coins, seconds = (told.get("given") or [[0, 99]])[0]
    yield "Whoever is given coin wants to be at the inn", coins == GIFT and seconds < SOON, f"{seconds:.1f} s"
    price, before, after, till, seconds, stays, drunk = (told.get("mug") or [[0, 0, 0, -1, 99, 1, 0]])[0]
    yield ("When the hour is full everybody pays a mug or more, and all of it is in the till",
           0 < 4 * price <= before - after == till, f"{before:g} coins before, {after:g} after, {till:g} in the till")
    yield "Whoever had coin for one mug only gets up", stays == 0 and seconds < 40, f"{seconds:.0f} s"
    held, now, went, stolen, slipped, again = (told.get("books") or [[0, 0, 0, 1, 1, 1]])[0]
    yield ("What the player took is gone from the books, what they gave is there, and both only once",
           now - held == GIFT - PURSE and went == PURSE + GIFT + drunk and (stolen, slipped, again) == (0, 0, 0),
           f"{now - held:+g} coins, {went:g} moved, {drunk:g} of the gift drunk")
    coins, left, stolen = (told.get("body") or [[0, 0, 0]])[0]
    yield ("A dead guest still has their coin, and the pocket knows who took it", coins == left == stolen > 0,
           f"{coins:g}, {left:g}, {stolen:g}")
    yield "And on the next evening the land has written it down by itself", told.get("settled") == [[0, 0]], (
        f"{told.get('settled')}")


def entrances(rows, meant):
    """The player waits at the Mare. rows says of each guest where in the room they are first seen, about a second at
    most after they came. People whom nobody has loaded cross the whole city in a moment, so it says nothing how soon
    they are there."""
    first = {int(i): (sits, min(dist(at[:2], door) for door in ENTRANCES)) for i, sits, *at in rows}
    wrong = [f"guest {i + 1} {'sits' if sits >= 3 else 'stands'} {far:.0f} from it"
             for i, (sits, far) in first.items() if sits >= 3 or far > STEPS_IN]
    farthest = max((far for _, far in first.values()), default=0)
    yield ("Whoever waits at the Mare sees nobody appear on a seat: all are first seen at a door",
           bool(first) and not wrong, "; ".join(wrong) or f"{len(first)} people, at most {farthest:.0f} from it")
    missing = [i + 1 for i in meant if i not in first]
    yield "And everybody comes in who has coin that evening", not missing, f"{len(meant)}, but not {missing}"


def sermon(rows, looks):
    """The priest preaches when the player first comes in, on that day to a full inn."""
    seen = {}
    for number, look, i, _, *at in rows:
        seen[int(number), int(look), int(i)] = at[:2]
    close = [f"guest {j + 1} is {dist(at, row[3:5]):.0f} from {('Maramal', 'Talen-Jei')[i]}"
             for (number, look, i), at in seen.items() if number == STEPS[0]
             for j, row in looks.get(look, {}).items() if row[0] and row[2] != 3 and dist(at, row[3:5]) < 30]
    yield "No guest stands in the way of those to whom Maramal preaches", not close, "; ".join(close)
    waits = [dist(at, PULPIT) < 60 for (number, look, i), at in seen.items() if i == 0 and number != STEPS[0]]
    yield "And at the next visit he has preached and is gone", not any(waits), ""


def judge(log):
    return journal.report(met(log))


TEST = live.Test(files, tuple(dict.fromkeys((PLUGIN, "SIAlone", *guests.SCRIPTS, *branch_plugin.SCRIPTS))),
                 (branch_plugin.NAME, f"{PLUGIN}.esp"), LOG, "guests,done", judge, 1080, simulated=dict(clamp=True))
