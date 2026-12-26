"""Three older games go on, each in the middle of trouble, and the bank is in its house.

    python -B -m integration.live moved       about five minutes, after a session "before"
    python -B -m integration.rehearse moved   the same with saves that the simulated game makes

first     a save of the first release, made inside the old bank: four days without wages, the strongbox robbed
robbed    a save of the second release: the thief stands in the old vault with the coin and a price on his head
carried   another one: at night in the closed bank, with the miners' wages in his bag. Skarde is dead

The last two come from session_before.py. SIMovedIn begins in a new game and lets it save. swap() puts the first of the
three in that place, the player dies, and Skyrim loads the old game with the new files. When the script asks for a save
again, it gets the next game. In each it looks where the move has brought everybody and everything, lets the thief pay
and the wages arrive, visits the house and lets five days go by. journal.py goes on with each town from where the save
has left it. The last game makes a save of its own, inside the house.

Together with "takeover", which follows another save of the first release for nine days, this protects every older save.
"""

from math import dist

import branch
from integration import (assembly, esp, house, journal, live, rehearse, session_before, session_days, session_takeover,
                         takeover)
from integration.branch_plugin import NAME, SCRIPTS
from integration.build_counter import installed_game
from integration.fake_people import CLASSES
from integration.session_heist import Hold
from integration.session_takeover import RELEASE, instead, kept, looks, swap, week
from integration.test_plugins import CLOCK, KINDS


INSIDE = "saves/Save*_SIWhiterunBranch_*.ess"  # The save of the first release that was made in the bank
GAMES = "first", *session_before.GAMES[:2]
PLUGIN = "SIMovedIn.esp"
# What the script needs, by its name in the mod or by its number in the stock game
OURS = {"Branch": "SIBranchQuest", "Mover": "SIHouseQuest", "Crew": "SICrewQuest", "Journal": "SIStoryQuest",
        "StreetDoor": session_days.STREET_DOOR}
STOCK = {**{name: session_before.STOCK[name] for name in ("Hold", "Gold", "Bone", "GameHour")},
         "DaysPassed": (CLOCK["GameDaysPassed"], b"GLOB"), "TimeScale": (CLOCK["TimeScale"], b"GLOB")}
ROWS = {row["name"]: row for name in ("inside", "street") for row in assembly.plan("house.json")[name]}
IN_ARCH, WITHIN = 1, 2  # What SIHouse has found: the bank in the arch, and the player in there
SLACK = 40  # Units. The player settles on the floor
THINGS = 7  # At least so many things have a mark that fetches them
STAFF = tuple(house.STAFF)
# Who has to be in the house as soon as a save is loaded, and who at ten the next morning. Sigga is not in the first
# release, so there she may have to walk in from the inn at first
AT_ONCE = {"first": ("Solveig", "Skarde"), "robbed": ("Solveig", "Sigga", "Skarde", "Brokk"),
           "carried": ("Solveig", "Deputy")}
BY_DAY = {"first": ("Solveig", "Sigga", "Skarde"), "robbed": ("Solveig", "Sigga", "Skarde"),
          "carried": ("Solveig", "Sigga", "Deputy")}
PICTURES = {"before the house": "two lanterns, banners, a sign in the gable, the opening hours right of the door",
            "the counter": "Solveig behind the open account book",
            "the strongbox in the cellar": "its lock looks at him, and nothing of it is left upstairs"}


def files(scripts):
    """The finished mod, and the plugin that goes on in the older games."""
    mod, contents, shop, form = session_days.beside(
        PLUGIN, "Goes on in games of earlier releases. Not part of the mod.", scripts, named=False)
    _, away = shop.room("SIMovedInRoom", 2)
    shop.quest("SIMovedInQuest", esp.Script("SIMovedIn", {
        **{name: form(what) for name, what in OURS.items()},
        **{name: form(number) for name, (number, _) in STOCK.items()}, "Away": away, "Games": list(GAMES)}))
    return {**mod, **shop.finish(scripts, kinds={**KINDS, **dict(STOCK.values())}, master=contents)}


# --- The older games

def saves():
    """The files that take the places of the saves of this session, in the order of GAMES. None if one is missing."""
    found = {"first": next(iter(sorted(RELEASE.glob(INSIDE))), None), **session_before.saves()}
    return [found.get(title) for title in GAMES]


def missing():
    if not saves()[0]:
        return f"no save from inside the bank of the first release is kept in {'/'.join(RELEASE.parts[-3:])}"
    return session_before.missing()


def during(folder, over):
    swap(folder, over, *(path.read_bytes() for path in saves()))


def life(i):
    """The game of that number in the simulated game. The next one takes the place of the save for which it asks."""
    scripts = rehearse.compiled(TEST.scripts)
    new = rehearse.world(files(scripts), scripts, installed_game() / "Data" / "Skyrim.esm", clamp=True,
                         classes=following(i))
    prepare(new)
    if i:
        old = session_before.pretended()[0]
        return takeover.take_over(old, old.game.saves[i - 1], new)
    old = week()
    vault = old.forms[NAME.lower(), 0x908]
    old.game.player.arrive(old.game, vault.cell, (250.0, -40.0, 64.0))
    old.game.settle()
    new.game.move(new.game.gold, 700, None, new.forms["skyrim.esm", session_takeover.STORE])
    return takeover.take_over(old, old.game.save(), new)


def following(i):
    return instead(lambda: life(i + 1)) if i + 1 < len(GAMES) else CLASSES


def prepare(made):
    made.game.names[f"stock {STOCK['Hold'][0]:06X}"].__class__ = Hold


# --- What has become of them

def met(log):
    """Yields (what was checked, whether it held, detail). None in place of an answer asks somebody to look."""
    rows, found = journal.rows(log), journal.told(log, "moved")

    def numbers(name, *title):
        """The figures of the first line that begins like this."""
        for row in found.get(name, []):
            if tuple(row[:len(title)]) == title:
                return [float(value) for value in row[len(title):]]
        return [-1.0] * 9

    def words(values):
        return " ".join(f"{value:g}" for value in values)

    begun = [(int(life), float(days)) for life, days in found.get("begin", [])]
    yield ("A new game was loaded, and then the older ones, one after another",
           [life for life, _ in begun] == list(range(-1, len(GAMES))) and "not_replaced" not in found,
           "; ".join(f"{life}: day {days:.1f}" for life, days in begun))
    for title in GAMES:
        yield from one(title, rows, numbers, words, things(found, title))
    yield "No hour came late", not [row for row in rows if row[0] == "late"], ""
    room, *at = numbers("where", "again")[:4]
    yield ("The next save was made in the house, and it was loaded too",
           found.get("again") == [["1"]] and room == 1 and dist(at[:2], (-338, 140)) < SLACK, words((room, *at)))
    yield from business("again", numbers, words)
    yield "The session reached its end", bool(found.get("done")), ""
    for title, shows in PICTURES.items():
        yield f"LOOK at {title}, three times: {shows}", None, ""


def things(found, title):
    """Yields (when, whether its new place is in the house, how far it is from there, how far it is turned away)."""
    return [(row[1], row[3] == "1", float(row[4]), float(row[5])) for row in found.get("thing", []) if row[0] == title]


def business(title, numbers, words):
    paid, drawn, books, box, locked, state = numbers("business", title)[:6]
    yield (f"{title}: a hundred septims go in, and books and strongbox agree",  # A robbed bank may pay out less
           paid == 100 and 0 <= drawn <= 100 and books == box > 0, words((paid, drawn, books, box)))
    yield f"{title}: the strongroom is locked", (locked, state) == (1, 3), ""


def one(title, rows, numbers, words, moved):
    """The claims about one of the older games."""
    repairs, done, seconds = numbers("moved", title)[:3]
    yield (f"{title}: the bank has moved, and the player was in its old rooms",
           done == 1 and int(repairs) & (IN_ARCH | WITHIN) == IN_ARCH | WITHIN,
           f"{repairs:g} after {seconds:g} seconds")
    room, *at = numbers("where", title)[:4]
    yield (f"{title}: he stands in the street before the house",
           room == 0 and dist(at[:2], ROWS["BankMark"]["at"][:2]) < SLACK, words(at))
    at_once, by_day = (dict(zip(STAFF, map(int, numbers("staff", title, when)))) for when in ("arrival", "day"))
    yield (f"{title}: {', '.join(AT_ONCE[title])} came along at once, and nobody alive is left behind",
           all(at_once.get(who) == 1 for who in AT_ONCE[title]) and 2 not in at_once.values(), f"{at_once}")
    yield (f"{title}: {', '.join(BY_DAY[title])} are at work in the house the next morning",
           all(by_day.get(who) == 1 for who in BY_DAY[title]), f"{by_day}")
    stolen, bounty, knows, *locks, exit_shut, no_sheet = numbers("law", title)[:7]
    open_now = title != "carried"  # Ten in the evening. The others come by day
    yield (f"{title}: hours and law are about the house now, and its door is {'open' if open_now else 'shut'}",
           knows == 1 and locks == [not open_now] * 2, words((knows, *locks)))
    yield f"{title}: a sheet in the arch says so, and the old exit is open", (exit_shut, no_sheet) == (0, 0), ""
    far = [row for row in moved if row[2] > 1]
    yield f"{title}: strongbox, book and marks are in their new places", len(moved) >= 2 * THINGS and not far, far[:3]
    turned = [row for row in moved if row[0] == "inside" and row[1] and row[3] > 2]
    yield f"{title}: once somebody has come in, they look the right way", bool(moved) and not turned, turned[:3]

    seen = list(looks(rows, start(title, numbers), "moved", title, None))
    yield (f"{title}: every coin, ingot, sword and claim is as the save has left it",
           bool(seen) and not seen[0][2], "; ".join(seen[0][2][:4]) if seen else "nobody looked")
    if title == "robbed":
        yield (f"{title}: what he has stolen and his bounty are as before",
               [stolen, bounty] == session_before.at(title, session_before.log())[1:3], words((stolen, bounty)))
        left, bounty, paid, missing_, books, box = numbers("back", title)[:6]
        yield (f"{title}: he pays, and all of it is back in the strongbox in the house",
               left == bounty == missing_ == 0 and paid == stolen and books == box >= stolen,
               words((left, bounty, paid, missing_, books, box)))
    if title == "carried":
        shown, handed, lacking, finished = numbers("errand", title)[:4]
        yield (f"{title}: the journal still has the errand, and Brokk signs for all of the wages",
               (shown, handed, lacking, finished) == (1, 3, 0, 1), words((shown, handed, lacking, finished)))
    room, x, y, z, tries, trespasses = numbers("inside", title)[:6]
    yield (f"{title}: the street door leads into the house, onto the landing of the steps",
           room == 1 and dist((x, y, z), ROWS["HouseDoor"]["arrive"][0]) < SLACK and trespasses == 0,
           f"{words((x, y, z))} after {tries:g} tries")
    yield from business(title, numbers, words)
    differ = [line for _, _, lines in seen[1:] for line in lines]
    differ += journal.repeat([row for row in rows if row[0] == title], {title: start(title, numbers)})[1][title]
    yield (f"{title}: five days later the books, boxes and pockets are as in the reference",
           len(seen) == 2 + (title == GAMES[-1]) and not differ, "; ".join(differ[:6]) or f"{len(seen)} looks")


def start(title, numbers):
    """The town as the save has left it, as a Branch of branch.py."""
    if title in session_before.GAMES:
        return session_before.town(title, session_before.log()) or branch.Branch()
    town = branch.adopt(kept())
    town.trader = numbers("trader", title)[0] >= branch.OLD_TOOL
    return town


def judge(log):
    return journal.report(met(log))


TEST = live.Test(files, ("SIMovedIn", "SIPaydayTest", "SIAlone", *SCRIPTS), (NAME, PLUGIN), "SkyrimIndustry",
                 "moved,done", judge, 780, during=during, simulated=dict(clamp=True, classes=following(-1)),
                 prepare=prepare, missing=missing)
