"""The land joins a save of the first release and lives there for ten days.

    python -B -m integration.live land       about six minutes
    python -B -m integration.rehearse land   the same with a save that the simulated game makes

SILandTest begins in a new game and lets it save. swap() of session_takeover.py puts the kept save of the first release
in that place, the player dies, and Skyrim loads the old game with the new files. The land joins it on the last Sundas
before that day, with a luck of its own. Then come a quiet evening, one with an open barter window, one with a talk, four
days at once behind an open window, and a save, a death and a load in the middle of a day.

After each step the script writes a checksum of six rows of the land. fabric/model.py lives the same days with the same
luck, so a single coin in another pocket would be noticed. Everybody may wait only as long as without the land: the smith
for his answer and his shelf, the player for the window and an ingot, the counter of the bank.
"""

from fractions import Fraction
import sys

from integration import journal, land, live, market, rehearse, robot, session_days, session_takeover, takeover
from integration.branch_plugin import MASTER, NAME, SCRIPTS
from integration.build_counter import installed_game
from integration.esp import Script, bounds, foreign, model, numbers, text
from integration.session_takeover import KEPT, RELEASE, instead, week
from integration.test_plugins import CLOCK
from records import headers


PLUGIN, WARE = "SILandTest.esp", "Iron Ingot"
STEPS = "joined", "today", "evening", "window", "talk", "absence", "life", "last"
ROWS = "coin", "boss", "town", "talk", "stock", "sign"  # Of the land, in the order of the script
WINDOWS = "quiet", "reckoning", "absence"
SHOWS = {"the window quiet": "it opens, sells one iron ingot and shuts by itself", "the window reckoning": "the same",
         "the smith talks while a day is reckoned": "a talk goes on", "the window absence": "the same"}


def files(scripts):
    """The finished mod, the plugin that looks at the land in it, and the window that buys by itself."""
    if not list(RELEASE.glob(KEPT)):
        raise ValueError(f"no save of the first release is kept in {'/'.join(RELEASE.parts[-3:])}")
    whole, contents, shop, form = session_days.beside(
        PLUGIN, "Watches the land join an older game. Not part of the mod.", scripts, named=False)
    errand = shop.plugin.add(b"MISC", shop.number(), "SILandTestErrand", [
        bounds((-1, -1, 0), (1, 1, 1)), (b"FULL", text(robot.ERRAND)), model(r"Clutter\Coin01.nif"),
        (b"KSIZ", numbers("I", 1)), (b"KWDA", numbers("I", form(session_days.FOR_ALL))),
        (b"DATA", numbers("If", 0, 0))])
    shop.quest("SILandTestQuest", Script("SILandTest", dict(
        Books=form("SIFabricBooks"), Clock=form("SIFabricClock"), Branch=form("SIBranchQuest"),
        Shops=form("SIShopsQuest"), Smith=form(session_days.ULFBERTH), Shelf=form(session_days.HIS_CHEST), Errand=errand,
        Ingot=form(session_takeover.IRON), **{key: form(CLOCK[key]) for key in ("GameHour", "TimeScale")})))
    stock = headers(installed_game() / "Data" / MASTER, foreign(shop.plugin.records.values()))
    kinds = {number: kind for number, (kind, _) in stock.items()}
    return {**whole, **shop.finish(scripts, kinds=kinds, master=contents),
            "Interface/bartermenu.swf": robot.window(names=(WARE,))}


def prepare(made):
    market.open_shops(made, installed_game() / "Data" / MASTER, (WARE,))


def simulated():
    """The game that the player's death loads in the simulated game."""
    old, scripts = week(), rehearse.compiled(TEST.scripts)
    market.open_shops(old, installed_game() / "Data" / MASTER, (WARE,))
    new = rehearse.world(files(scripts), scripts, installed_game() / "Data" / "Skyrim.esm", clamp=True)
    prepare(new)
    game = takeover.take_over(old, old.game.save(), new)
    game.frame = TEST.simulated["frame"]  # The week before needs no pictures, but this script counts them
    return game


# --- The same days by the rules

def rules():
    """The modules of fabric/ that know the land with which a game begins, and how it moves to another day."""
    folder = str(land.ROOT / "fabric")
    if folder not in sys.path:
        sys.path.append(folder)
    import start_values  # Has an everyday name, so it is not at the top
    return start_values


def checksum(row):
    """As SILandTest counts. Its remainders keep the sign of the number, as in Papyrus."""
    def rest(number):
        return number % 1000003 if number >= 0 else -(-number % 1000003)

    total = 7
    for value in row:
        total = rest(total * 31 + rest(value))
    return total


def part(world, phase, turn):
    """How many parts of the day after this one are over when the land first stands there."""
    world, done = world.copy(), 0
    world.begin()
    while (world.phase, world.turn_) != (phase, turn):
        done += 1
        if not world.part():
            break
    return done


def met(log):
    """Yields (what was checked, whether it held, detail). None in place of an answer asks somebody to look."""
    found, fabric = journal.told(log, "land"), rules()

    def line(name, *title):
        """The figures of the first line that begins like this, or None."""
        return next(([float(value) for value in row[len(title):]] for row in found.get(name, [])
                     if tuple(row[:len(title)]) == title), None)

    begun = [list(map(float, row)) for row in found.get("begin", [])]
    yield ("A new game was loaded, and then the older one", len(begun) == 2 and begun[0][0] < 3 <= begun[1][0]
           and "not_replaced" not in found, "; ".join(f"day {row[0]:.1f}" for row in begun))
    joined, luck, today, version = map(int, line("land") or [-1] * 4)
    yield ("The land has joined on the last Sundas of the calendar", 0 <= joined == today - today % 7 and version == 1,
           f"day {joined} of {today}, luck {luck}")

    world, days = fabric.moved(fabric.start(), max(joined, 0), luck), {}
    for name in STEPS:
        row = line("day", name)
        if not row:
            yield f"{name}: the books were read", False, ""
            continue
        day, phase, took, picture, longest, right, all_, now, *sums = row
        while world.days < min(day, max(joined, 0) + 60):
            world.day()
        days[name] = world.copy()
        same = list(map(int, sums)) == [checksum(getattr(world, key)) for key in ROWS]
        yield (f"{name}: the land is the one of the rules, on the day of the calendar",
               same and phase == 4 and day == int(now + 0.2083),
               f"day {day:g} after {took:.1f} s, a picture every {1000 * picture:.1f} ms, at most {1000 * longest:.0f}")
        yield (f"{name}: the street has all of its numbers", right == all_ == 2 * len(land.WHAT),
               f"{right:g} of {all_:g}")
    begins = [list(map(float, row)) for row in found.get("begins", [])]
    yield ("Its own timer has woken it each time",
           len(begins) == 4 and all(row[2] < 4 or row[1] >= row[0] for row in begins),
           "; ".join(f"after {row[3]:.1f} s" for row in begins))
    half, loaded = line("half") or [0, 4], line("loaded") or [0, 0, 4]
    yield ("It was saved in the middle of a day and went on from there",  # Eight seconds later it may be over
           half[1] < 4 and loaded[:2] == [1, half[0]], f"day {half[0]:g}, phase {half[1]:g}, then {loaded[2]:g}")

    towns = [list(map(float, row[1:])) for row in found.get("town", [])]
    # A day of the land ends at seven in the evening, one of the bank at midnight. The first step is in the afternoon
    lag = {(line("day", name) or [0])[0] - row[1] for name, row in list(zip(STEPS, towns))[1:]}
    yield ("The bank's books go on a day for each day beside it", len(towns) == len(STEPS) and lag == {1}
           and all(row[0] == 1 for row in towns), " ".join(f"{row[1]:g}" for row in towns))
    yield "The strongbox holds what they say", bool(towns) and all(row[2] == row[3] for row in towns), ""

    windows = {name: line("window", name) for name in WINDOWS}
    if all(windows.values()):
        quiet = windows["quiet"]
        yield ("The barter window opened, sold an ingot and shut each time",
               all(there == 1 and bought > 0 and shut < 20 for there, _, bought, shut, _ in windows.values()), "")
        for name in WINDOWS[1:]:
            here = windows[name]
            yield (f"{name}: window and ingot come as fast, and the picture is as smooth",
                   here[1] <= quiet[1] + 0.25 and here[2] <= quiet[2] + 0.5 and here[4] <= 1.15 * quiet[4],
                   "{:.2f} s, {:.2f} s, {:.3f} s. Quiet: {:.2f} s, {:.2f} s, {:.3f} s".format(
                       *(row[i] for row in (here, quiet) for i in (1, 2, 4))))
    else:
        yield "The barter window opened each time", False, f"{windows}"
    stood = line("stood", "reckoning")
    if stood and "evening" in days:
        before, after = part(days["evening"], *stood[1:3]), part(days["evening"], *stood[4:6])
        # The part at hand is finished, and one or two go by while the window opens and shuts
        yield ("An ordinary evening stands still behind the window", stood[0] == stood[3] and 0 <= after - before < 5,
               f"{after - before} parts of the day while it was open")

    talks = {name: line("talk", name) for name in ("quiet", "before", "alone", "reckoning", "absence")}
    if all(talks.values()):
        slow = [max(talks[name][i] for name in ("quiet", "before", "alone")) for i in (0, 1)]
        for name in ("reckoning", "absence"):
            answer, shelf = talks[name]
            yield (f"{name}: the smith answers and lays his shelf as soon as without the land",
                   0 <= answer <= slow[0] + 0.5 and 0 <= shelf <= slow[1] + 0.75, f"{answer:.2f} s, {shelf:.2f} s")
        yield ("How long he takes at the same moment after a jump, with the land asleep", None,
               f"{talks['alone'][0]:.2f} s, and {talks['quiet'][0]:.2f} s on a quiet day")
    else:
        yield "The smith answered each time", False, f"{talks}"
    counters = {name: line("counter", name) for name in ("quiet", "reckoning", "alone", "absence")}
    if all(counters.values()):
        slow = max(counters["quiet"][1], counters["alone"][1])
        for name in ("reckoning", "absence"):
            all_, took = counters[name]
            yield (f"{name}: the counter of the bank is as fast", all_ == 1 and took <= slow + 0.5,
                   f"{took:.2f} s, without the land {slow:.2f}")
    else:
        yield "The counter answered each time", False, f"{counters}"
    watch = line("watch")
    yield "A talk goes on smoothly while a day is reckoned", bool(watch) and watch[0] < 0.025, f"{watch}"
    yield "The session reached its end", bool(found.get("done")), ""
    for title, shows in SHOWS.items():
        yield f"LOOK at {title}: {shows}", None, ""


def judge(log):
    return journal.report(met(log))


TEST = live.Test(files, ("SILandTest", "SIAlone", *SCRIPTS), (NAME, PLUGIN), "SILandTest", "land,done", judge, 780,
                 during=session_takeover.during, prepare=prepare,
                 simulated=dict(clamp=True, frame=Fraction(1, 60), classes=instead(simulated)))
