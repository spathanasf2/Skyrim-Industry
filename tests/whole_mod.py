"""The finished mod for the tests of several modules: its files, a simulated game with it, and its live sessions.

Needs Skyrim and its Creation Kit. small_town.py has the bank alone.
"""

from contextlib import redirect_stdout
import functools
from io import StringIO
from unittest.mock import patch

from integration import assembly, esp, rehearse
from integration.branch_plugin import NAME, SCRIPTS
from integration.fake_people import Actor
from integration.vm import single
from tests.test_integration_compile import creation_kit


@functools.lru_cache(maxsize=1)
def finished():
    """The finished mod without its scripts. Building takes some seconds, so a module's tests share it."""
    return assembly.build(creation_kit() / "Data", rehearse.compiled(SCRIPTS))


@functools.lru_cache(maxsize=1)
def asleep():
    """The same with a clock that never begins, so the land stands still. A test can say what its evenings bring."""
    contents = esp.load(finished()[NAME])
    altered("SIFabricClock", b"DNAM", lambda data: bytes([data[0] & ~esp.START]) + data[1:])(
        {row.name: row for row in contents.records})
    return {**finished(), NAME: esp.dump(contents)}


def world(**options):
    """The finished mod in a simulated game, before the first script has run. It is eight unless hour says otherwise."""
    return rehearse.world(finished(), rehearse.compiled(SCRIPTS), creation_kit() / "Data" / "Skyrim.esm",
                          **{"clamp": True, **options})


HOUSE = 0x036ED5  # The room of the bank


@functools.lru_cache(maxsize=1)
def ground():
    """The triangles of the walk map of the bank's house, as three corners each."""
    walk = assembly.plan(assembly.plan("house.json")["walk"])
    return [[walk["corners"][i] for i in row] for row in walk["triangles"]]


def cellar(east, north):
    """How high the floor of its cellar is at this place, or None outside its walls, which are 64 units inside the
    edges of the corner pieces. Nobody but visitors goes there, so it has no walk map."""
    rows = {row["name"]: row["at"] for row in assembly.plan("house.json")["inside"]}
    low, high = rows["CellarSouthWest"], rows["CellarNorthEast"]
    return low[2] if low[0] - 64 < east < high[0] + 64 and low[1] - 64 < north < high[1] + 64 else None


def floor(east, north):
    """How high the floor of the bank's house is at this place. None where nobody can stand."""
    for (ax, ay, a), (bx, by, b), (cx, cy, c) in ground():
        whole = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
        one = ((by - cy) * (east - cx) + (cx - bx) * (north - cy)) / whole
        two = ((cy - ay) * (east - cx) + (ax - cx) * (north - cy)) / whole
        if min(one, two, 1 - one - two) >= -0.001:
            return one * a + two * b + (1 - one - two) * c


def play(name, *changes, **options):
    """A live session with the simulated game in place of Skyrim. Each change spoils the finished plugin, whose records
    it gets by editor ID or else by number. Returns the claims that fail, the log and the game.

    The simulated game has no walls. So this refuses a session that puts the player where the house has no floor, unless
    a change may have done that."""
    contents, games, finish = esp.load(finished()[NAME]), [], rehearse.finish
    arrive, lost = Actor.arrive, []

    def stands(self, game, cell, position):
        arrive(self, game, cell, position)
        ours = "SIHouseQuest" in game.names  # In an old release this is still Severio's house
        if ours and self is game.player and cell and cell.id == HOUSE:
            heights = floor(*position[:2]), cellar(*position[:2])
            if all(height is None or abs(height - position[2]) > 25 for height in heights):
                lost.append(position)

    for change in changes:
        change({row.name or row.id & 0xFFFFFF: row for row in contents.records})
    mod = {**finished(), NAME: esp.dump(contents)}
    with patch.object(assembly, "build", lambda *_, **__: dict(mod)), \
            patch.object(rehearse, "finish", lambda game: games.append(game) or finish(game)), \
            patch.object(Actor, "arrive", stands), redirect_stdout(StringIO()) as screen:
        code, log = rehearse.play(name, **options)
    failed = [line[6:].split("  [")[0] for line in screen.getvalue().splitlines() if line.startswith("FAILS ")]
    if code != bool(failed):
        raise AssertionError(screen.getvalue())
    if lost and not changes:
        raise AssertionError(f"{name} puts the player where the bank's house has no floor: {lost}")
    return failed, log, games[0]


# Changes for play()

def without(name, *tags):
    """A record has lost these fields."""
    def change(rows):
        rows[name].fields = [(tag, data) for tag, data in rows[name].fields if tag not in tags]
    return change


def altered(name, tag, new):
    """A field of a record is new(what it was)."""
    def change(rows):
        rows[name].fields = [(key, new(data) if key == tag else data) for key, data in rows[name].fields]
    return change


def rewritten(find, old, new):
    """The compiled scripts with another number in one of their functions, which find() takes out of them."""
    real = rehearse.compiled

    def compiled(names):
        scripts = real(names)
        code = find(scripts).code
        code[:] = [(op, [new if arg == single(old) else arg for arg in args]) for op, args in code]
        return scripts

    return patch.object(rehearse, "compiled", compiled)


def other_words(log, old, new):
    """A log with other words in place of the first ones like these."""
    if old not in log.lower():
        raise ValueError(f"nobody has written {old}")
    at = log.lower().index(old)
    return log[:at] + new + log[at + len(old):]
