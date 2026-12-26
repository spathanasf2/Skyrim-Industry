"""The second release gets into trouble three times and is saved each time. Older games for the bank's new house.

    python -B -m integration.live before       about two minutes. Play it before "moved" and "siege"
    python -B -m integration.rehearse before   the same in the simulated game

This is the only session that plays another release than the present one. It takes the package of the second release out
of .local/releases/town-2. Its three saves stay in the session's own folder in .local/sessions, and the other two
sessions find the newest ones there by themselves:

robbed    the strongbox is empty, the crew has got no wages, Brokk asks at the counter, and the thief stands in the
          vault with the coin and a price on his head
carried   Skarde is dead and a watchman stands in, and somebody with the wages in his bag is in the bank at night
fought    the battle for the city is over, and the player is in Severio's house, where the locked strongroom will be

The town keeps its journal, so town() knows by the rules of branch.py what the books held at each of these moments.
"""

import functools
import json

from integration import branch_plugin as mod, esp, fake_people, install, journal, live, rehearse, releases, session
from integration.build_counter import installed_game
from integration.fake_forms import Container, ObjectReference
from integration.house import WANTED
from integration.session_days import TOWN, town_books, with_journal
from integration.session_heist import Hold
from integration.test_plugins import CLOCK, KINDS, Workshop


RELEASE = "town-2"  # The folder with the package of the second release
GAMES = "robbed", "carried", "fought"
NAME, SPARE = "SIBefore.esp", "SISpare.esp"
STAFF = "Solveig", "Sigga", "Skarde", "Brokk", "Ketil"
# Numbers in the second release
OURS = {"Branch": 0x800, "Journal": 0x860, "Law": 0xD00}
PEOPLE = {"Solveig": 0xB0A, "Skarde": 0xC81, "Sigga": 0xC82, "Brokk": 0xC83, "Ketil": 0xC87}
BONE, CUPBOARD = 0x03ADA4, 0x0C831B  # A dragon's bone, and a cupboard in Severio's house
STOCK = {"Hold": (0x0267EA, b"FACT"), "OldOwner": WANTED["Severio"], "BattleOn": (0x0FC90B, b"REFR"),
         "BattleOff": (0x0FC90C, b"REFR"), "CityDoor": (0x01DB52, b"REFR"), "OldDoor": WANTED["InnerDoor"],
         "Gold": (0x00000F, b"MISC"), "Bone": (BONE, b"MISC"), "GameHour": (CLOCK["GameHour"], b"GLOB")}


def package():
    found = releases.packages().get(RELEASE)
    if not found:
        raise ValueError(f"the package of the second release is not kept in .local/releases/{RELEASE}")
    return found


def files(scripts):
    """The second release as it went out, but its town keeps a journal, and the plugin that gets it into trouble."""
    old = install.contents(package())
    old[mod.NAME] = with_journal(old[mod.NAME])
    shop = Workshop(NAME, "Gets the second release into trouble. Not part of the mod.", (mod.MASTER, mod.NAME))
    _, away = shop.room("SIBeforeRoom", 2)
    shop.quest("SIBeforeQuest", esp.Script("SIBefore", {
        **{name: shop.ours(number) for name, number in OURS.items()},
        **{name: shop.stock(number) for name, (number, _) in STOCK.items()},
        "Staff": [shop.ours(PEOPLE[name]) for name in STAFF], "Away": away}))
    scripts = {**rehearse.packed(old), **scripts}
    # A save with as many plugins as the game has now, but other ones, makes Skyrim ask for the right order, and nobody
    # answers. With one more it only misses something, and session.py keeps it quiet about that.
    spare = esp.Plugin(SPARE, (mod.MASTER,), "Skyrim Industry", "Holds nothing. Not part of the mod.")
    own = shop.finish(scripts, kinds={**KINDS, **dict(STOCK.values())}, master=esp.load(old[mod.NAME]))
    return {**old, **spare.files(), **own}


# --- What the other sessions take from it

def folder():
    """The last session "before" that has made all of its saves, or None."""
    for found in sorted(session.PRIVATE.glob("*-before"), reverse=True):
        if len(list(found.glob("saves/Save*.ess"))) == len(GAMES) and (found / "result.json").is_file():
            return found


def missing():
    """What somebody has to do before a session can go on with these saves, or None."""
    if not folder():
        return "there are no saves of the second release yet. Play  python -B -m integration.live before  first"


def saves():
    """{name of the game: path of its save}. The game has made them in this order."""
    found = folder()
    paths = sorted(found.glob("saves/Save*.ess"), key=lambda path: path.stat().st_mtime_ns) if found else []
    return dict(zip(GAMES, paths))


def log():
    """What the town and the script wrote in the session of these saves. A rehearsal has played its own one."""
    if pretended.cache_info().currsize:
        return pretended()[1]
    found = folder()
    return "\n".join(json.loads((found / "result.json").read_text(encoding="utf-8"))["lines"]) if found else ""


def town(title, content):
    """The town at the moment of a save, as a Branch of branch.py. content is a log of this session. None without it."""
    rows = journal.rows(content)
    end = next((i for i, row in enumerate(rows) if row[:3] == ["before", "keep", title]), None)
    if end is not None:
        found = journal.repeat([row for row in rows[:end] if row[0] == TOWN.lower()])[0][TOWN.lower()]
        found.advance_to(int(rows[end + 1][4]))  # The hour of the books in the next line
        return found


def at(title, content):
    """What the script has written at the moment of a save: where the player is (1 in the bank, 2 in Severio's house),
    what he has stolen, his bounty, the wages that he carries, whether the watchman and Severio's body are there. Then
    for each of STAFF 1 if he is in the bank, and 2 more if he is dead."""
    rows = journal.told(content, "before").get("keep", [])
    return next((list(map(int, row[1:])) for row in rows if row[0] == title), [0] * (6 + len(STAFF)))


@functools.lru_cache(maxsize=1)
def pretended():
    """The same session in the simulated game: the world with its saves in game.saves, and what was written."""
    scripts = rehearse.compiled(TEST.scripts)
    made = rehearse.prepared(TEST, files(scripts), scripts)
    return made, "\n".join(rehearse.finish(made.game)[TEST.log.lower()])


# --- What has come of it

def met(content):
    """Yields (what was checked, whether it held, detail)."""
    found = journal.told(content, "before")

    def numbers(name):
        return list(map(int, next(iter(found.get(name, [])), [])))

    yield from town_books(content)
    yield "700 are on his account", numbers("paid") == [700], ""
    for title in GAMES:
        seen = town(title, content)
        books = next((row[4:] for row in found.get("books", []) if row[0] == title), [])
        wanted = [str(getattr(seen, key)) for key in journal.OPENING] if seen else []
        yield (f"{title}: the reference has the same books at that moment",
               bool(seen) and books[len(journal.FIGURES):-len(journal.LOSSES)] == wanted, "")
    here, stolen, bounty, _, _, _, *staff = at("robbed", content)
    yield ("robbed: the thief stands in the vault with his loot and a price on his head",
           here == 1 and stolen > 0 and bounty == 300, f"{stolen} stolen, a bounty of {bounty}")
    yield "robbed: Solveig, Sigga, Skarde and Brokk are in the bank", staff[:4] == [1] * 4, f"{staff}"
    yield "Fine paid: nothing is missing any more", numbers("back") == [0, 0], f"{numbers('back')}"
    here, _, _, wages, watchman, _, *staff = at("carried", content)
    yield ("carried: he is in the bank with the wages in his bag",
           here == 1 and wages > 0 and numbers("carries") == [1, wages], f"{wages} septims")
    yield ("carried: Skarde is dead, and a watchman stands in for him", watchman == 1 and staff[2:3] in ([2], [3]),
           f"{staff}")
    yield "Brokk has got all of the wages", numbers("brought") == [3], f"{numbers('brought')}"
    on, off, shell, ruin = numbers("battle") or [9] * 4
    yield ("The battle has left a ruin in the place of Severio's house", (on, off, shell, ruin) == (0, 1, 1, 0),
           f"{on} {off} {shell} {ruin}")
    here, _, _, _, _, body, *_ = at("fought", content)
    yield "fought: he is in Severio's house, and so is the owner's body", (here, body) == (2, 1), f"{here} {body}"
    yield "Three bones are in Severio's cupboard", numbers("cupboard") == [3], ""
    yield "The session reached its end", bool(found.get("done")), ""


def judge(content):
    return journal.report(met(content))


# --- What the simulated game needs for this

def prepare(made):
    """The law of Whiterun as in session_heist.py, and two things that no script of that release can name."""
    game = made.game
    game.names[f"stock {STOCK['Hold'][0]:06X}"].__class__ = Hold
    house = made.forms["skyrim.esm", STOCK["OldDoor"][0]].cell
    for number, base, cell in ((CUPBOARD, Container, house), (0x028E18, None, None), (0x0FC8A8, None, None)):
        thing = ObjectReference(f"stock {number:06X}", base and game.add(base(f"base of {number:06X}"), file=None),
                                cell or made.forms["skyrim.esm", STOCK["CityDoor"][0]].cell)
        made.forms["skyrim.esm", number] = game.add(thing, number, "Skyrim.esm")
    shell, ruin = (made.forms["skyrim.esm", number] for number in (0x028E18, 0x0FC8A8))
    shell.follows, ruin.follows = (made.forms["skyrim.esm", STOCK[name][0]] for name in ("BattleOff", "BattleOn"))
    ruin.disabled = ruin.follows.disabled


TEST = live.Test(files, ("SIBefore", "SIPaydayTest", "SIAlone"), (mod.NAME, SPARE, NAME), "SkyrimIndustry",
                 "before,done", judge, 420, simulated=dict(clamp=True, classes=fake_people.CLASSES), prepare=prepare)
