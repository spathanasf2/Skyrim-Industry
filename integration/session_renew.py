"""A game that already has a land, with the rules of the release before, goes on with those of today.

    python -B -m integration.live renew       about four minutes
    python -B -m integration.rehearse renew   the same with a save that the simulated game makes

SILandTest begins in a new game and lets it save. swap() of session_takeover.py puts a kept save of town-4 in that place,
the player dies, and Skyrim loads the older game with the new files. The save does not know the new rows and takes them from
the plugin, for a land that is not its own. So SIFabricClock has SIFabric.Renew() fill them for the people who live there.
Then come ten evenings, a payday of every master among them. What the rows have to be was compared with the rules number by
number in tests/test_integration_land.py. Here it is about Skyrim: whether the rows arrive, and whether it happens once.
"""

from fractions import Fraction

from integration import journal, live, rehearse, session, session_land, takeover
from integration.build_counter import installed_game
from integration.session_takeover import instead, swap


RELEASE = session.PRIVATE.parent / "releases" / "town-4"
KEPT = "saves/Save*_WhiterunBanneredMare_*.ess"
DAYS, EVENINGS = 9, 10  # Before the save in the simulated game, and after the load
ROWS = [224, 512, 512]  # How long the rows of paydays, of guests and of coin are
GUESTS = 10  # At the inn of each town on its best evening. Less would mean that a payday has gone by unpaid


def missing():
    if not list(RELEASE.glob(KEPT)):
        return f"no save is kept in {'/'.join(RELEASE.parts[-3:])}"


def during(saves, over):
    swap(saves, over, next(RELEASE.glob(KEPT)).read_bytes())


def simulated():
    """The game that the player's death loads in the simulated game: nine days with the package of town-4."""
    data, scripts = installed_game() / "Data", rehearse.compiled(TEST.scripts)
    old = takeover.world_of(*takeover.release(RELEASE, heavy=False), skyrim=data / "Skyrim.esm", clamp=True)
    session_land.prepare(old)
    old.game.settle()
    for _ in range(DAYS):
        old.game.play(24)
    new = rehearse.world(session_land.files(scripts), scripts, data / "Skyrim.esm", clamp=True)
    session_land.prepare(new)
    game = takeover.take_over(old, old.game.save(), new)
    game.frame = TEST.simulated["frame"]  # The days before need no pictures, but the script counts them
    return game


def met(log):
    """Yields (what was checked, whether it held, detail)."""
    found = {name: [list(map(float, [value for value in row if value not in ("renewed", "later")])) for row in rows]
             for name, rows in journal.told(log, "land").items() if name in ("begin", "renewed", "day", "evening", "street")}
    renewed = found.get("renewed", [[-1] * 7])[0]
    times, version, joined, today, *lengths = map(int, renewed)
    yield ("A new game was loaded, and then one that has had a land for days", len(found.get("begin", [])) == 2
           and 0 <= joined <= today, f"joined on day {joined}, now it is day {today}")
    yield "Its rows were brought up to date once, and the clock knows it", (times, version) == (1, 2), f"{times}, {version}"
    yield "Skyrim gave the save the rows that it did not know", lengths == ROWS, f"{lengths}"
    days = found.get("day", [])
    yield ("The books are on the day of the calendar after each evening", len(days) == EVENINGS + 1
           and all(day == int(now + 0.2083) and phase == 4 for day, phase, *_, now in (row[:8] for row in days)),
           " ".join(f"{row[0]:g}" for row in days))
    evenings = found.get("evening", [])
    coins = {row[1] for row in evenings}
    yield ("Not one coin was made or lost", len(evenings) == EVENINGS and len(coins) == 1, f"{coins}")
    yield ("Every master has a payday before them, none behind them", bool(evenings) and not any(row[4] for row in evenings),
           " ".join(f"{row[4]:g}" for row in evenings))
    guests = [[row[i] for row in evenings] for i in (2, 3)]
    yield ("Both inns have had a payday", bool(evenings) and min(map(max, guests)) >= GUESTS,
           "; ".join(" ".join(f"{n:g}" for n in row) for row in guests))
    street = found.get("street", [])
    yield ("The street was asked before each evening and has answered in time", len(street) == EVENINGS + 1
           and [b[0] - a[0] for a, b in zip(street[1:], street[2:])] == [1] * (EVENINGS - 1) and not any(row[1] for row in street),
           " ".join(f"{row[0]:g}" for row in street))
    yield "The session reached its end", "land,done" in log.lower(), ""


def judge(log):
    return journal.report(met(log))


TEST = live.Test(session_land.files, session_land.TEST.scripts, session_land.TEST.plugins, "SILandTest", "land,done", judge,
                 600, during=during, prepare=session_land.prepare, missing=missing,
                 simulated=dict(clamp=True, frame=Fraction(1, 60), classes=instead(simulated)))
