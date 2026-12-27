"""A game of town-4b on the evening before Whiterun's payday, for the session "renew".

    python -B -m integration.live eve       about two minutes. Play it before "renew"
    python -B -m integration.rehearse eve   the same in the simulated game

Like session_before.py it plays an earlier release: the package in .local/releases/town-4b, which paid every town on a day
of its own and had no pay counted out the evening before. Its land lives for a week, and then the player saves in the full
Mare. The save stays in the session's own folder in .local/sessions, where session_renew.py finds the newest one.

Skyrim asks about the load order when a save names a plugin that is missing and the game has no fewer plugins than the
save [seen on 26 December 2026 and in the session 20261227-134637-renew]. No setting keeps that quiet, and nobody answers.
So both sessions have the same two plugins. Only what is in the second one differs, with other numbers: for the save the
quest of this session is gone, as after an update of the mod that takes something out.
"""

from fractions import Fraction
import functools
import json

from integration import esp, install, journal, live, rehearse, releases, session, session_guests, session_weeks
from integration.branch_plugin import MASTER, NAME
from integration.fake_people import CLASSES
from integration.test_plugins import CLOCK, KINDS, Workshop


RELEASE = "town-4b"  # The folder with its package
PLUGIN = "SIRenew.esp"  # Of both sessions
FIRST = 0x900  # Our numbers in it. Those of session_renew.py begin at 800
BOOKS, KEEPER = "SIFabricBooks", "SIFabricClock"  # Quests of that release
MARE = session_guests.DOORS[0]
SPOT = list(map(float, session_weeks.VIEWS[0]))  # Where the player stands in there
BOOKED, HERE = 8, 5  # The day on which the books have to be, and how many places of Whiterun pay on the next one at least


def package():
    found = releases.packages().get(RELEASE)
    if not found:
        raise ValueError(f"the package {RELEASE} is not kept in .local/releases")
    return found


def files(scripts):
    """That release as it went out, and the plugin that lives a week in it."""
    old = install.contents(package())
    contents = esp.load(old[NAME])
    ours = {row.name: row.id & 0xFFFFFF for row in contents.records if row.name in (BOOKS, KEEPER)}
    shop = Workshop(PLUGIN, "Lives a week in an earlier release. Not part of the mod.", (MASTER, NAME))
    shop.next = FIRST
    shop.quest("SIEveQuest", esp.Script("SIEve", dict(
        Books=shop.ours(ours[BOOKS]), Clock=shop.ours(ours[KEEPER]), GameHour=shop.stock(CLOCK["GameHour"]),
        Inn=shop.stock(MARE), Spot=SPOT)))
    return {**old, **shop.finish({**rehearse.packed(old), **scripts}, kinds={**KINDS, MARE: b"REFR"}, master=contents)}


# --- What session_renew.py takes from it

def asks(saved, now):
    """Does Skyrim ask about the load order? Both are names of plugins: those of a save, and those of the game."""
    return bool({name.lower() for name in saved} - {name.lower() for name in now}) and len(now) >= len(saved)


def folder():
    """The last session "eve" that has made its save and says that everything was right, or None."""
    for found in sorted(session.PRIVATE.glob("*-eve"), reverse=True):
        if (found / "result.json").is_file() and list(found.glob("saves/Save*.ess")):
            if all(held is not False for _, held, _ in met("\n".join(_lines(found)))):
                return found


def _lines(found):
    return json.loads((found / "result.json").read_text(encoding="utf-8"))["lines"]


def missing():
    """What somebody has to do before a session can go on with this save, or None."""
    if not folder():
        return f"there is no save of {RELEASE} yet. Play  python -B -m integration.live eve  first"


def save():
    """The path of the save."""
    return max(folder().glob("saves/Save*.ess"), key=lambda path: path.stat().st_mtime_ns)


def log():
    """What the script wrote in the session of this save. A rehearsal has played its own one."""
    if pretended.cache_info().currsize:
        return pretended()[1]
    found = folder()
    return "\n".join(_lines(found)) if found else ""


@functools.lru_cache(maxsize=1)
def pretended():
    """The same session in the simulated game: the world with its save in game.saves, and what was written."""
    scripts = rehearse.compiled(TEST.scripts)
    made = rehearse.prepared(TEST, files(scripts), scripts)
    return made, "\n".join(rehearse.finish(made.game)[TEST.log.lower()])


KEPT = "day", "phase", "version", "joined", "coins", "hands", "mare", "bee", "due", "now", "inside"


def kept(content):
    """What stood in the books at the moment of the save, by the names above. All -1 if the log does not say it."""
    rows = journal.figures("\n".join(line for line in content.splitlines() if "eve,kept," in line.lower()), "eve")
    row = next(iter(rows.get("kept", [])), [])
    return dict(zip(KEPT, row if len(row) == len(KEPT) else [-1] * len(KEPT)))


# --- What has come of it

def met(content):
    """Yields (what was checked, whether it held, detail). None in place of an answer asks somebody to look."""
    found, books = journal.told(content, "eve"), kept(content)
    begun = found.get("begin", [])
    yield "A new game was begun", len(begun) == 1 and float(begun[0][0]) < 1, f"{begun}"
    days = found.get("day", [])
    yield ("The books came to the day of the calendar each time", len(days) == 3 and all(
        row[1] == row[3] and row[2] == "4" for row in days), "; ".join(f"{row[0]} after {row[4]} s" for row in days if len(row) > 4))
    yield ("The land has lived for a week by the rules of that release",
           (books["day"], books["phase"], books["version"], books["joined"]) == (BOOKED, 4, 1, 0),
           f"{books['coins']:g} coins, {books['hands']:g} hands")
    yield ("The next evening is Whiterun's payday, and that of this day is over",
           books["due"] >= HERE and int(books["now"] + 0.2083) == BOOKED, f"{books['due']:g} places of Whiterun pay then")
    yield "The player saves in the Mare", books["inside"] == 1, f"{books['mare']:g} guests in the books"
    yield "The session reached its end", bool(found.get("done")), ""
    yield "LOOK at the picture: the Mare on an ordinary evening of that release", None, ""


def judge(content):
    return journal.report(met(content))


TEST = live.Test(files, ("SIEve", "SIAlone"), (NAME, PLUGIN), "SIEve", "eve,done", judge, 360,
                 simulated=dict(clamp=True, frame=Fraction(1, 60), classes=CLASSES))
