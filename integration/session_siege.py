"""The battle for Whiterun burns down Severio Pelagia's house in the stock game. The bank in it still stands and works.

    python -B -m integration.live siege       about four minutes, after a session "before"
    python -B -m integration.rehearse siege   the same with saves that the simulated game makes

new      a new game. The bank is in the house from the start, and then the battle comes
before   a save of the second release, made by session_before.py. The battle is over, the house is a ruin, its owner
         lies dead in it, and the player stands where the locked strongroom is now. Then the bank moves in
after    a save of the first release. The bank moves in, somebody kills Severio, and then the battle comes

The older games take the places of the saves that the game makes, as in session_moved.py. The last game makes a save of
its own. The battle is not fought: the script switches the marks that its quest would switch, and kills Severio. While
it lasts, the stock game puts rubble and smoke on the way to the door. Nobody has tried that.
"""

from math import dist

from integration import (assembly, esp, house, journal, live, rehearse, session_before, session_days, session_takeover,
                         takeover)
from integration.branch_plugin import NAME, SCRIPTS
from integration.build_counter import installed_game
from integration.fake_people import CLASSES
from integration.session_before import STOCK as OLD
from integration.session_takeover import KEPT, RELEASE, instead, swap, week
from integration.test_plugins import CLOCK, KINDS


GAMES = {"new": "a new game, the battle after the move", "before": "the battle before the bank moves in",
         "after": "an older game, the battle after the move"}
PLUGIN = "SISiege.esp"
PLAN = assembly.plan("house.json")
ROWS = {row["name"]: row for row in PLAN["inside"]}
# What the script needs, by its name in the mod or by its number in the stock game
OURS = {"Branch": "SIBranchQuest", "Mover": "SIHouseQuest", "StreetDoor": session_days.STREET_DOOR}
STOCK = {**{name: OLD[name] for name in ("BattleOn", "BattleOff", "Gold", "Bone", "GameHour")},
         "Farm": house.WANTED["Farm"], "DaysPassed": (CLOCK["GameDaysPassed"], b"GLOB"),
         "TimeScale": (CLOCK["TimeScale"], b"GLOB")}
# What SIHouse has found: the bank in the arch, the player in Severio's house, and its owner's body. That the house was
# a ruin it did not notice in the trial, because the new marks had put it up again before any script ran
FOUND = 1 | 4 | 16
SLACK = 40  # Units. The player settles on the floor
PICTURES = {"the house from the road": "it stands, with banners and lanterns. Houses around it may be ruins",
            "the door": "no rubble lies before it"}


def files(scripts):
    """The finished mod, and the plugin that lets the battle come."""
    mod, contents, shop, form = session_days.beside(
        PLUGIN, "Lets the battle for Whiterun come. Not part of the mod.", scripts, named=False)
    _, away = shop.room("SISiegeRoom", 2)
    rubble = [form(number) for number in PLAN["ruin"] if int(number, 16) != house.WANTED["Ruin"][0]]
    shop.quest("SISiegeQuest", esp.Script("SISiege", {
        **{name: form(what) for name, what in OURS.items()},
        **{name: form(number) for name, (number, _) in STOCK.items()}, "Away": away, "Rubble": rubble}))
    kinds = {**KINDS, **dict(STOCK.values()), **dict.fromkeys((int(number, 16) for number in PLAN["ruin"]), b"REFR")}
    return {**mod, **shop.finish(scripts, kinds=kinds, master=contents)}


# --- The older games

def saves():
    """The files that take the places of the saves that the game makes. None if one is missing."""
    return [session_before.saves().get("fought"), next(iter(sorted(RELEASE.glob(KEPT))), None)]


def missing():
    if not saves()[1]:
        return f"no save of the first release is kept in {'/'.join(RELEASE.parts[-3:])}"
    return session_before.missing()


def during(folder, over):
    swap(folder, over, *(path.read_bytes() for path in saves()))


def life(i):
    """The first and the second of the older games in the simulated game."""
    scripts = rehearse.compiled(TEST.scripts)
    new = rehearse.world(files(scripts), scripts, installed_game() / "Data" / "Skyrim.esm", clamp=True,
                         classes=CLASSES if i else instead(lambda: life(1)))
    if i:
        old = week()
        new.game.move(new.game.gold, 700, None, new.forms["skyrim.esm", session_takeover.STORE])
        return takeover.take_over(old, old.game.save(), new)
    old = session_before.pretended()[0]
    return takeover.take_over(old, old.game.saves[session_before.GAMES.index("fought")], new)


# --- What has become of the house

def met(log):
    """Yields (what was checked, whether it held, detail). None in place of an answer asks somebody to look."""
    found = journal.told(log, "siege")

    def numbers(name, title):
        """The figures of the first line that begins like this."""
        return next(([float(value) for value in row[1:]] for row in found.get(name, []) if row[0] == title), [-1.0] * 9)

    def words(values):
        return " ".join(f"{value:g}" for value in values)

    begun = [row[0] for row in found.get("begin", [])]
    yield ("A new game was loaded, then one in which the battle was over, and then one without it",
           begun == list(GAMES) and "not_replaced" not in found
           and [numbers("begin", title)[:2] for title in GAMES] == [[0, 0], [1, 1], [0, 0]], " ".join(begun))
    fought, dead, repairs, room, *at = numbers("begin", "before")
    yield ("The player and its owner's body were in the house when the bank moved in",
           int(repairs) & FOUND == FOUND, f"{repairs:g}")
    yield ("Whoever saved where the locked strongroom is now stands before the counter",
           room == 1 and dist(at[:2], (-338, 140)) < SLACK, words(at))
    yield "What somebody left in Severio's cupboard is in the chest at his farm", found.get("left") == [["3"]], ""
    for title, about in {**GAMES, "again": "the next save of that game"}.items():
        on, off, shell, door, ruin, rubble, seen, other, its_ruin = numbers("house", title)
        yield f"{about}: the battle's marks are switched", (on, off) == (0, 1), words((on, off))
        if 9 not in (other, its_ruin):  # Known only while it is loaded, and not in the simulated game
            yield (f"{about}: another house of the city is a ruin", (other, its_ruin) == (1, 0),
                   words((other, its_ruin)))
        yield (f"{about}: the bank's house stands with its door, and there is no ruin and no rubble",
               (shell, door, ruin, rubble, seen) == (0, 0, 1, 0, 1), words((shell, door, ruin, rubble, seen)))
        for when, words_ in ((title, ""), (f"{title} next day", " a day later"))[:1 + (title != "again")]:
            room, x, y, z, trespasses = numbers("inside", when)[:5]
            yield (f"{about}: the street door leads in{words_}",
                   (room, trespasses) == (1, 0) and dist((x, y, z), ROWS["HouseDoor"]["arrive"][0]) < SLACK,
                   words((x, y, z)))
            ready, late, paid, _, books, box, room, *place = numbers("business", when)
            yield (f"{about}: the bank works{words_}", (ready, late, paid, room) == (1, 0, 100, 1) and books == box > 0
                   and dist(place, ROWS["VaultBox"]["at"]) < 2, words((ready, late, paid, books, box, room, *place)))
        dead, hidden, room, farm = numbers("body", title)[:4]
        # Asked while the player is in the bank: the stock game switches him on when somebody enters the room he lies in
        yield (f"{about}: Severio is dead, and his body lies neither in the bank nor at his farm",
               dead == 1 and (hidden == 1 or room == farm == 0), words((dead, hidden, room, farm)))
    dead, _, room, farm = numbers("body", "before the battle")[:4]
    yield ("In the older game he was dead before the battle, and already neither in the bank nor at his farm",
           (dead, room, farm) == (1, 0, 0), words((dead, room, farm)))
    yield "The next save was loaded too", found.get("again") == [["1"]], ""
    yield "The session reached its end", bool(found.get("done")), ""
    for title, shows in PICTURES.items():
        yield f"LOOK at {title}, three times: {shows}", None, ""


def judge(log):
    return journal.report(met(log))


TEST = live.Test(files, ("SISiege", "SIPaydayTest", "SIAlone", *SCRIPTS), (NAME, PLUGIN), "SkyrimIndustry",
                 "siege,done", judge, 780, during=during,
                 simulated=dict(clamp=True, classes=instead(lambda: life(0))), missing=missing)
