"""A game that was saved in the bank behind the arch goes on, and the bank is in its house.

    python -B -m integration.live house       about four minutes
    python -B -m integration.rehearse house   the same with a save that the simulated game makes

It needs a save of the second release that was made inside the old rooms, after the third day. saved() looks for one
beside the package of that release and then among the sessions "takeover" that were played with it. SIMovedIn begins in
a new game and lets it save. That save is replaced, the player dies, and Skyrim loads the old game with the new files.
There he visits the house by day and at night and after the battle for the city, and the game saves once more.

tour, heist and errand show the same house in a new game.
"""

from math import dist

from integration import assembly, branch_plugin, esp, house, journal, live, rehearse, releases, session, takeover
from integration.branch_plugin import IDS, MASTER, NAME
from integration.build_counter import installed_game
from integration.session_takeover import instead, swap
from integration.test_plugins import CLOCK, KINDS, Workshop


RELEASE = "town-2"  # The folder with the package of the second release
STREET_DOOR, AWAY = 0x01A6F6, 0x08AFC4  # The second is a mark in Riverwood's inn
BATTLE_ON, BATTLE_OFF = 0x0FC90B, 0x0FC90C
GOLD = 0x00000F
SLACK = 40  # Units. The player settles on the floor
PLAN = assembly.plan("house.json")
ROWS = {row["name"]: row for row in (*PLAN["inside"], *PLAN["street"])}
BED, BEDROOM = (-573, 285), 200  # Beside Solveig's bed, and how far from it her room reaches
PICTURES = {
    "before the house": "two lanterns, banners, a sign in the gable, the opening hours right of the door",
    "the counter": "Solveig behind the open account book",
    "the strongbox behind the bars": "it looks towards the gate, and the gate is shut",
    "the clerk at night": "she lies in her bed, or stands beside it because she has noticed him",
    "the house after the battle": "it stands, with its door, and there is no rubble"}


def files(scripts):
    """The finished mod, and the plugin that visits the house."""
    if not (saved() or releases.packages().get(RELEASE)):
        raise ValueError(f"neither the second release nor a save of it is kept in .local/releases/{RELEASE}")
    mod = assembly.build(installed_game() / "Data", scripts, pictures=True)
    return {**mod, **watcher(scripts, mod)}


def watcher(scripts, mod):
    shop = Workshop("SIMovedIn.esp", "Watches the bank move. Not part of it.", (MASTER, NAME))
    shop.quest("SIMovedInQuest", esp.Script("SIMovedIn", dict(
        Branch=shop.ours(IDS["SIBranchQuest"]), Mover=shop.ours(house.IDS["SIHouseQuest"]),
        StreetDoor=shop.stock(STREET_DOOR), Away=shop.stock(AWAY), BattleOn=shop.stock(BATTLE_ON),
        BattleOff=shop.stock(BATTLE_OFF), Gold=shop.stock(GOLD), GameHour=shop.stock(CLOCK["GameHour"]),
        DaysPassed=shop.stock(CLOCK["GameDaysPassed"]), TimeScale=shop.stock(CLOCK["TimeScale"]))))
    return shop.finish(scripts, kinds={**KINDS, **dict.fromkeys((AWAY, BATTLE_ON, BATTLE_OFF), b"REFR")},
                       master=esp.load(mod[NAME]))


def saved():
    """A save that was made in the rooms behind the arch, or None. One beside the package comes first."""
    package = releases.packages().get(RELEASE)
    kept = sorted(package.parent.glob("saves/*_SIWhiterunBranch_*.ess")) if package else []
    played = sorted(session.PRIVATE.glob("*-takeover/saves/*_SIWhiterunBranch_*.ess"))
    return (kept or played or [None])[-1]


def during(saves, over):
    old = saved()
    if not old:
        print("No save of the second release was made inside the old bank, so this can show nothing")
        return
    swap(saves, over, old.read_bytes())


def simulated():
    """Such a save for the simulated game: four days after a robbery somebody stands in the old vault."""
    data = installed_game() / "Data"
    old = takeover.world_of(*takeover.release(releases.packages()[RELEASE].parent, heavy=False),
                            skyrim=data / "Skyrim.esm", clamp=True)
    game, vault = old.game, old.forms[NAME.lower(), 0x908]
    game.settle()
    game.rob(vault)
    game.wait(4 * 24)
    game.player.arrive(game, vault.cell, (250.0, -40.0, 64.0))
    game.settle()
    scripts = rehearse.compiled(TEST.scripts)
    mod = assembly.build(data, scripts)
    new = rehearse.world({**mod, **watcher(scripts, mod)}, scripts, data / "Skyrim.esm", clamp=True)
    return takeover.take_over(old, game.save(), new)


def met(log):
    """Yields (what was checked, whether it held, detail). None in place of an answer asks somebody to look."""
    found = journal.told(log, "house")

    def numbers(name, title=None):
        """The figures of the first such line, or of the first one with that title."""
        for row in found.get(name, []):
            if title is None or row[0] == title:
                return [float(value) for value in row[title is not None:]]
        return [-1.0] * 9

    def words(values):
        return " ".join(f"{value:g}" for value in values)

    begun = [float(days) for days, in found.get("begin", [])]
    yield "The old save was loaded", len(begun) == 2 and begun[1] >= 3, words(begun)
    repairs, done, seconds = numbers("moved")[:3]
    yield ("The bank has moved, and the player was in its old rooms", done == 1 and int(repairs) & 3 == 3,
           f"{repairs:g} after {seconds:g} seconds")
    room, *at = numbers("where")[:4]
    yield ("He stands in the street before the house",
           room == 0 and dist(at[:2], ROWS["BankMark"]["at"][:2]) < SLACK, words(at))
    things = [[row[0], *map(float, row[1:])] for row in found.get("thing", [])]
    far = [row for row in things if row[3] > 1]
    yield "Strongbox, book and marks are in their new places", len(things) >= 28 and not far, str(far[:3] or "")
    wrong = [row for row in things if row[2] == 1 and row[0] != "outside" and row[4] > 2]
    yield "And once somebody has come in they look the right way", bool(things) and not wrong, str(wrong[:3] or "")
    for title in ("day", "battle", "again"):
        room, *at = numbers("inside", title)[:4]
        held = room == 1 and (title == "again" or dist(at, ROWS["HouseDoor"]["arrive"][0]) < SLACK)
        yield f"{title}: the street door leads into the house, onto the landing of the steps", held, words(at)
        paid, drawn, books, box = numbers("business", title)[:4]
        yield (f"{title}: a hundred septims go in, and books and strongbox agree",  # A robbed bank may pay out less
               paid == 100 and 0 <= drawn <= 100 and books == box > 0, words((paid, drawn, books, box)))
        yield f"{title}: the strongroom is locked", numbers("gate", title)[:2] == [1, 3], ""
    yield "Solveig, Sigga and Skarde are at work in the house", numbers("staff")[:4] == [3, 1, 1, 1], ""
    asleep, *spot = numbers("sleeps")[:4]
    yield ("At night Solveig sleeps in her room, or gets up because somebody is there",
           asleep >= 2 and dist(spot[:2], BED) < BEDROOM, f"state {asleep:g} at {words(spot)}")
    yield ("After the battle the house stands with its door, and there is no ruin",
           numbers("battle")[:5] == [1, 0, 0, 1, 0], words(numbers("battle")[:5]))
    yield "Severio's body is not in the bank", numbers("body")[:2] == [0, 1], words(numbers("body")[:2])
    yield "The next save was loaded too", found.get("again") == [["1"]], ""
    yield "The session reached its end", bool(found.get("done")) and "not_replaced" not in found, ""
    for title, wanted in PICTURES.items():
        yield f"LOOK at {title}: {wanted}", None, ""


def judge(log):
    return journal.report(met(log))


TEST = live.Test(files, ("SIMovedIn", "SIAlone", *branch_plugin.SCRIPTS), (NAME, "SIMovedIn.esp"), "SIMovedIn",
                 "house,done", judge, during=during, simulated=dict(clamp=True, classes=instead(simulated)))
