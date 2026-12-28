"""The land joins a save of the first release and lives there for more than two weeks.

    python -B -m integration.live land       about twelve minutes
    python -B -m integration.rehearse land   the same with a save that the simulated game makes

SILandTest begins in a new game and lets it save. swap() of session_takeover.py puts the kept save of the first release
in that place, the player dies, and Skyrim loads the old game with the new files. The land joins it on the last Sundas
before that day, with a luck of its own. Then come a quiet evening, one with an open barter window, one with a talk, a week
at once behind an open window, and a save, a death and a load in the middle of a day. At last somebody in the street does
not answer when the evening asks what has happened there: SILandPart, in the place of the gold on the ground.

After each step the script writes a checksum of six rows of the land. fabric/model.py lives the same days with the same
luck, so a single coin in another pocket would be noticed. Everybody may wait only as long as without the land: the smith
for his answer and his shelf, the player for the window and an ingot, the counter of the bank.

Skyrim gives a person five seconds after a talk with the player. Whoever speaks to them again before that is put on a list
and gets their answer when the five seconds are over [read in SkyrimSE.exe 1.7.104: 1405F0AD0 ends the talk, 1406F3576 sets
the five seconds, 1403C0EC1 looks whether it is the same person, 140704FB7 counts]. In two sessions the smith took 2.3 s
to answer while a day was reckoned, 3.1 s after his last talk, and that looked like the work of the land. So now he has
rested before every talk but one, and that one, called soon, shows the five seconds with nothing to reckon.
"""

from fractions import Fraction
import sys

from integration import journal, land, live, market, rehearse, robot, session_days, session_takeover, takeover
from integration.branch_plugin import MASTER, NAME, SCRIPTS
from integration.build_counter import installed_game
from integration.esp import Script, bounds, foreign, model, numbers, text
from integration.fake_talk import Talk
from integration.session_takeover import KEPT, RELEASE, instead, week
from integration.test_plugins import CLOCK
from integration.vm import native
from records import headers


PLUGIN, WARE = "SILandTest.esp", "Iron Ingot"
STEPS = "joined", "today", "evening", "window", "talk", "absence", "life", "slow", "last"
DROPS = 3000, 200  # Coins that our part has dropped. The first ones reach the books after the evening called slow
VISITOR, MARKET = 510, 0  # The player in the books, and the market of Whiterun
ROWS = "coin", "boss", "town", "talk", "stock", "sign"  # Of the land, in the order of the script
WINDOWS = "quiet", "reckoning", "absence"
TALKS = "quiet", "before", "soon", "reckoning", "alone", "away", "absence"  # The land is asleep in alone and away
WORKED_OFF = 6  # Seconds that three questions at the counter may take while the bank catches up with three days
REST = 5  # Seconds that Skyrim gives a person after a talk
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
    part = shop.quest("SILandTestPart", Script("SILandPart", dict(Books=form("SIFabricBooks"))))
    shop.quest("SILandTestQuest", Script("SILandTest", dict(
        Books=form("SIFabricBooks"), Clock=form("SIFabricClock"), Crier=form("SIStreetQuest"), Part=part,
        Branch=form("SIBranchQuest"),
        Shops=form("SIShopsQuest"), Smith=form(session_days.ULFBERTH), Shelf=form(session_days.HIS_CHEST), Errand=errand,
        Ingot=form(session_takeover.IRON), **{key: form(CLOCK[key]) for key in ("GameHour", "TimeScale")})))
    stock = headers(installed_game() / "Data" / MASTER, foreign(shop.plugin.records.values()))
    kinds = {number: kind for number, (kind, _) in stock.items()}
    return {**whole, **shop.finish(scripts, kinds=kinds, master=contents),
            "Interface/bartermenu.swf": market.window((WARE,))}


def prepare(made):
    market.open_shops(made, installed_game() / "Data" / MASTER, (WARE,), careful=True)


class Pending:
    """Somebody has spoken to a person who still has their five seconds."""

    def __init__(self, person, until):
        self.person, self.until = person, until

    def stops(self, game):
        return [("real", self.until)]

    def live(self, game):
        if game.clocks["real"] >= self.until:
            game.living.remove(self)
            if not game.talk and not self.person.disabled:
                Talk(game, self.person)


def needs_rest(person):
    """Teach somebody in the simulated game the five seconds after a talk. fake_people.py does not know them."""
    class Tired(type(person)):
        parted = -REST

        def appear(self, game, there):
            if not there and game.talk and game.talk.person is self:
                self.parted = game.clocks["real"]
            super().appear(game, there)

        @native
        def Activate(self, game, who: "ObjectReference", default_only: "Bool" = False) -> "Bool":
            if game.clocks["real"] >= self.parted + REST:
                return super().Activate(game, who, default_only)
            game.tell(self, "OnActivate", who)
            game.living.append(Pending(self, self.parted + REST))
            return True

    person.__class__ = Tired


def simulated():
    """The game that the player's death loads in the simulated game."""
    old, scripts = week(), rehearse.compiled(TEST.scripts)
    market.open_shops(old, installed_game() / "Data" / MASTER, (WARE,))
    new = rehearse.world(files(scripts), scripts, installed_game() / "Data" / "Skyrim.esm", clamp=True)
    prepare(new)
    game = takeover.take_over(old, old.game.save(), new)
    needs_rest(game.forms[session_days.ULFBERTH])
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


def dropped(world, coins):
    """The deed of our part by the rules."""
    world.coin[VISITOR] += coins
    world.coin[VISITOR] -= coins - world.drop(MARKET, coins)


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
    yield ("The land has joined on the last Sundas of the calendar", 0 <= joined == today - today % 7 and version == 2,
           f"day {joined} of {today}, luck {luck}")

    world, days = fabric.moved(fabric.start(), max(joined, 0), luck), {}
    for name in STEPS:
        row = line("day", name)
        if not row:
            yield f"{name}: the books were read", False, ""
            continue
        day, phase, took, picture, longest, right, all_, now, *sums = row
        for coins in DROPS if name == "last" else ():
            dropped(world, coins)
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

    street = [list(map(int, row[1:])) for row in found.get("street", [])]
    evenings, late, moved = zip(*street) if street else ((), (), ())
    yield ("The street was asked before the evenings of each step, and until the end everybody has answered in time",
           len(street) == len(STEPS) and all(a < b for a, b in zip(evenings, evenings[1:])) and not any(late[:-2]),
           f"asked {', '.join(map(str, evenings))} times, late {late[-3:]}")
    asks = {name: line("asks", name) for name in STEPS[-2:]}
    if all(asks.values()) and street:
        times, _, waits = asks["slow"]
        yield ("Somebody does not answer. The evening goes on without them after two seconds at most",
               times == 1 and 1 < waits <= 2.2 and late[-2] == 1, f"it began {waits:.2f} s after the question")
        silent, spoke = (list(map(int, *found.get(key, [[-1, -1]]))) for key in ("silent", "late"))
        yield ("What they had to say went into the books later, all of it and once", silent == [0, DROPS[0]]
               and spoke == [1, 0] and moved[-1] - moved[-3] == sum(DROPS), f"{moved[-1] - moved[-3]} coins")
        times, _, waits = asks["last"]
        yield ("With the next evening they were asked again and answered in time", times == 1 and waits < 1.5
               and late[-1] == 1, f"it began {waits:.2f} s after the question")
    else:
        yield "The part of the test was asked", False, f"{asks}"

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
               all(there == 1 and bought > 0 and shut < 20 for there, _, bought, shut, _ in windows.values()),
               ", ".join(f"{name} {row[2]:.1f} s of {row[3]:.1f}" for name, row in windows.items()))
        for name in WINDOWS[1:]:
            here = windows[name]
            yield (f"{name}: window and ingot come as fast, and the picture is as smooth",
                   here[1] <= quiet[1] + 0.25 and 0 < here[2] <= quiet[2] + 0.5 and here[4] <= 1.15 * quiet[4],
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

    talks = {name: line("talk", name) for name in TALKS}
    if all(talks.values()):
        rested = {name: row for name, row in talks.items() if name != "soon"}
        yield ("He had his rest before each talk but one", all(row[2] > REST + 1 for row in rested.values()),
               ", ".join(f"{name} {row[2]:.1f} s" for name, row in rested.items() if name != "quiet"))
        for name, asleep in (("reckoning", "alone"), ("absence", "away")):
            slow = [max(talks[other][i] for other in ("quiet", "before", asleep)) for i in (0, 1)]
            answer, shelf, _ = talks[name]
            yield (f"{name}: the smith answers and lays his shelf as soon as without the land",
                   0 <= answer <= slow[0] + 0.5 and 0 <= shelf <= slow[1] + 0.75, f"{answer:.2f} s, {shelf:.2f} s. "
                   f"With the land asleep {talks[asleep][0]:.2f} s, {talks[asleep][1]:.2f} s")
        answer, _, since = talks["soon"]
        yield ("Whoever speaks to him again at once waits for the rest of Skyrim's five seconds, with nothing to reckon",
               since < REST - 1 and answer >= 0 and REST - 0.5 <= since + answer <= REST + 1.5,
               f"{answer:.2f} s, {since:.2f} s after the talk before")
    else:
        yield "The smith answered each time", False, f"{talks}"
    counters = {name: line("counter", name) for name in ("quiet", "reckoning", "alone", "away", "absence")}
    if all(counters.values()):
        slow = max(counters[name][1] for name in ("quiet", "alone"))
        for name in ("reckoning", "absence"):
            all_, took = counters[name]
            yield (f"{name}: the counter of the bank is as fast", all_ == 1 and took <= slow + 0.5,
                   f"{took:.2f} s, without the land {slow:.2f}")
        # Three questions one after the other. The first has to wait until the bank has worked off three days
        all_, took = counters["away"]
        yield ("away: after three days the counter of the bank answers at once or in a few seconds",
               all_ == 1 and 3 * took <= WORKED_OFF, f"{3 * took:.1f} s for three answers")
    else:
        yield "The counter answered each time", False, f"{counters}"
    watch = line("watch")
    yield "A talk goes on smoothly while a day is reckoned", bool(watch) and watch[0] < 0.025, f"{watch}"
    yield "The session reached its end", bool(found.get("done")), ""
    for title, shows in SHOWS.items():
        yield f"LOOK at {title}: {shows}", None, ""


def judge(log):
    return journal.report(met(log))


TEST = live.Test(files, tuple(dict.fromkeys(("SILandTest", "SILandPart", "SIAlone", *land.SCRIPTS, *SCRIPTS))),
                 (NAME, PLUGIN), "SILandTest", "land,done", judge, 1080, during=session_takeover.during, prepare=prepare,
                 simulated=dict(clamp=True, frame=Fraction(1, 60), classes=instead(simulated)))
