"""This release takes over a save of the first one, in the middle of a strike, and nobody's bank is lost.

    python -B -m integration.live takeover       about four minutes
    python -B -m integration.rehearse takeover   the same with a save that the simulated game makes

The first release was played for a week, and a save of it is kept beside its package: a deposit of 700, the strongbox
emptied on the evening before the second payday, then four days without wages. SITakenOver begins in a new game and
lets it save. swap() puts the kept save in that place, the player dies, and Skyrim loads the old game with the new
files. Nine days go by there, and the game saves again. Swords are dear by then, so that second save is the one with
which session_removed.py begins.

kept() lives through the same week by the rules of the first release, branch.adopt() takes that town over as SIBranch
does, and journal.py repeats what the books have written since.
"""

from copy import deepcopy
import json
import os
import time

import branch
import branch_one
from integration import assembly, branch_plugin, esp, fake_game, journal, live, rehearse, session, takeover
from integration.branch_plugin import IDS, MASTER, NAME
from integration.build_counter import installed_game
from integration.fake_people import CLASSES
from integration.session_days import CREW, pockets
from integration.test_plugins import CLOCK, KINDS, Workshop
from integration.vm import native


RELEASE = session.PRIVATE.parent / "releases" / "town-1"
KEPT = "saves/Save*_WhiterunWorld_*.ess"  # Another one there was made inside the bank
PURSE, STOLEN = 4190, 1900  # Gold that the player carries in that save, and what he has taken out of the strongbox
HOUR, DAYS = 15, 9  # All of it happened at three in the afternoon. Days that go by after the takeover
GOLD, IRON, SWORD, COURIER, STORE = 0x00000F, 0x05ACE4, 0x012EB7, 0x039F82, 0x09CAF9
QUESTS = {"SICrewQuest": 0x1104, "SIStoryQuest": 0x860, "SITalk": 0xB08, "SIGuardTalk": 0xB0E, "SIWatchQuest": 0xD00,
          "SIShopsQuest": 0x1300, "SIHouseQuest": 0x1600}  # No save of the first release knows them
ROOM = 0x036ED5  # Of Severio Pelagia's house in Skyrim.esm, where the bank is now
GONE = ("VaultDoor", "BankSign", "StreetDoor", "HouseSign")  # Of the bank in the arch, and what there is instead
THERE = ("HouseDoor", "CageGate", "GableSign", "MovedSheet")


def kept():
    """The town in the kept save, lived once more by the rules of the first release."""
    town = branch_one.Branch()
    town.deposit(700)
    town.advance_to(3 * 24 + HOUR)
    town.take(STOLEN)
    town.advance_to(7 * 24 + HOUR)
    town.sell_iron(5)
    town.deliver_swords(1)
    town.deposit(300)
    return town


# --- What the session needs

def files(scripts):
    """The finished mod, and the plugin that looks at what it makes of the old save."""
    if not list(RELEASE.glob(KEPT)):
        raise ValueError(f"no save of the first release is kept in {'/'.join(RELEASE.parts[-3:])}")
    mod = assembly.build(installed_game() / "Data", scripts, pictures=True)
    return {**mod, **watcher(scripts, mod)}


def watcher(scripts, mod):
    shop = Workshop("SITakenOver.esp", "Watches the mod take over an old save. Not part of it.", (MASTER, NAME))
    site, home, land = (json.loads(branch_plugin.SITE.with_name(name).read_text(encoding="utf-8"))
                        for name in ("site.json", "house.json", "mine.json"))
    placed = [row for row in (*site["inside"], *home["inside"]) if row.get("persistent")]
    placed += [*site["outside"], *home["street"], *land["scenery"]]
    ids = {row["name"]: int(row["id"], 16) for row in placed}
    contents = esp.load(mod[NAME])
    there = {row.id & 0xFFFFFF for row in contents.records}  # The guards' sentence can be left out
    shop.quest("SITakenOverQuest", esp.Script("SITakenOver", dict(
        Branch=shop.ours(IDS["SIBranchQuest"]), Crew=shop.ours(QUESTS["SICrewQuest"]),
        Quests=[shop.ours(number) for number in QUESTS.values() if number in there],
        Courier=shop.stock(COURIER), Letter=shop.ours(0x861),
        Bank=shop.stock(ROOM), Gold=shop.stock(GOLD), GameHour=shop.stock(CLOCK["GameHour"]),
        DaysPassed=shop.stock(CLOCK["GameDaysPassed"]), TimeScale=shop.stock(CLOCK["TimeScale"]),
        Pairs=[ids[name] for name in (*GONE, *THERE)], Numbers=list(ids.values()),
        **{key: [float(row["at"][i]) for row in placed] for i, key in enumerate(("Xs", "Ys", "Zs"))})))
    return shop.finish(scripts, kinds={**KINDS, COURIER: b"QUST"}, master=contents)


def swap(saves, over, *olds):
    """Put old saves in the places of the first ones that this session makes, one after another. Skyrim reads the file
    again when the player dies. One rename at the end, so it never sees half of it."""
    olds, done = list(olds), set()
    while olds and not over.wait(0.2):
        for path in set(saves.glob("Save*.ess")) - done:
            size = path.stat().st_size
            time.sleep(1)
            if size and path.stat().st_size == size:  # The game has finished it
                beside = path.with_name(path.name + ".new")
                beside.write_bytes(olds.pop(0))
                os.replace(beside, path)
                done.add(path)
                break


def during(saves, over):
    swap(saves, over, next(RELEASE.glob(KEPT)).read_bytes())


# --- The same in the simulated game

def instead(town):
    """The engine of a simulated game whose first save is replaced, as swap() replaces the file. town() makes the
    game that the player's death loads."""
    class Game(fake_game.Game):
        @native
        def RequestSave(game):
            game.saves.append(town())

    return *(kind for kind in CLASSES if kind is not fake_game.Game), Game


def week():
    """The week of the kept saves with the package of the first release, as a World in which that game stands still."""
    old = takeover.world_of(*takeover.release(RELEASE), hour=HOUR, clamp=True)
    game, player, town = old.game, old.game.player, takeover.branch_of(old.game)
    for number, count in ((GOLD, PURSE + 700 - STOLEN - 5 * 20 - 50 + 300), (IRON, 30), (SWORD, 5)):
        player.AddItem(game, old.forms["skyrim.esm", number], count)
    player.arrive(game, old.forms["skyrim.esm", 0x01A270], (20689.0, -7577.0, -3638.0))
    game.settle()
    game.call(town, "Deposit", player, 700)
    game.wait(4 * 24)
    game.rob(old.forms[NAME.lower(), 0x908])
    game.wait(4 * 24)
    for what, count in (("SellIron", 5), ("DeliverSwords", 1), ("Deposit", 300)):
        game.call(town, what, player, count)
    return old


def simulated():
    """That game, taken over by this release."""
    old, data, scripts = week(), installed_game() / "Data", rehearse.compiled(TEST.scripts)
    mod = assembly.build(data, scripts)
    new = rehearse.world({**mod, **watcher(scripts, mod)}, scripts, data / "Skyrim.esm", clamp=True)
    new.game.move(new.game.gold, 700, None, new.forms["skyrim.esm", STORE])  # So it can buy a miner's pickaxe
    return takeover.take_over(old, old.game.save(), new)


# --- What has become of the town

COINS = [f"{who}'s coin" for who in CREW]
# One look of the script, after the name of the town, the hour and a word
SEEN = *journal.BOOKS, *(f"in {box}" for box in journal.BOXES), *COINS, "purse", *(f"what {who} does" for who in CREW)


def looks(rows, start, who="takeover", tag="town", purse=PURSE):
    """For every look of a script at the town with this name: what it saw, the reference at that hour, and what the two
    disagree about. Without a purse nobody compares it."""
    for i, row in enumerate(rows):
        if row[:3] != [who, "look", tag]:
            continue
        towns, _ = journal.repeat([line for line in rows[:i] if line[0] == tag], {tag: deepcopy(start)})
        town, seen = towns[tag], dict(zip(SEEN, map(int, row[5:])))
        town.advance_to(int(row[3]))
        held = pockets(town)
        wanted = [*(getattr(town, key) for key in branch.OPENING),
                  *(max(0, getattr(town, box)) for box in journal.BOXES), *(held[name] for name in COINS),
                  seen.get("purse") if purse is None else purse, *map(town.day_of, range(4))]
        yield seen, town, [f"day {town.hour // 24 + 1}: {key} is {seen.get(key)}, the reference says {value}"
                           for key, value in zip((*branch.OPENING, *SEEN[len(journal.BOOKS):]), wanted)
                           if seen.get(key) != value]


def met(log):
    """Yields (what was checked, whether it held, detail)."""
    rows, found = journal.rows(log), journal.told(log, "takeover")

    def told(name):
        return found.get(name, [])

    def words(name):
        return "; ".join(" ".join(row) for row in told(name))

    begun = [float(days) for days, in told("begin")]
    yield "The old save was loaded", len(begun) == 2 and begun[1] > 8, words("begin")
    start = branch.adopt(kept())
    start.trader = any(int(coins) >= branch.OLD_TOOL for coins, in told("trader"))
    people = [str(value) for value in (4, 1, *map(start.day_of, range(4)))]
    yield ("The books know the four of the crew and the crate at the pit", told("people")[1:2] == [people],
           f"{words('people')}. Expected second: {' '.join(people)}")
    quests = told("quests")
    count = len(quests[0]) - 1 if quests else 0
    yield ("Everything new has begun by itself", len(QUESTS) - 1 <= count <= len(QUESTS)
           and quests == [[str(count)] + ["1"] * count], words("quests"))
    hidden = [str(len(GONE) + len(THERE)), *["1"] * len(GONE), *["0"] * len(THERE)]
    yield ("Doors and signs of the bank in the arch are gone, and those of the house are there",
           told("hidden") == [hidden] * 2, words("hidden"))
    yield ("Every object stands where this release wants it",
           [there == count for count, there in told("placed")] == [True, True], words("elsewhere") or words("placed"))
    seen = list(looks(rows, start))
    yield ("Account, strongbox and debts are as the first release left them",
           bool(seen) and not seen[0][2] and seen[0][0]["missing"] == STOLEN, "; ".join(seen[0][2][:4]) if seen else "")
    yield "The old account can be used", told("business") == [["100", "100"]], words("business")
    differ = [line for _, _, lines in seen for line in lines]
    yield (f"Books, boxes, pockets and people agree with the reference for {DAYS} days",
           len(seen) == DAYS + 3 and not differ, "; ".join(differ[:6]) or f"{len(seen)} looks")
    differ = journal.repeat([row for row in rows if row[0] == "town"], {"town": start})[1]["town"]
    yield "So does the journal of the books", not differ, "; ".join(differ[:6])
    yield "No hour came late", not told("late"), words("late")
    yield ("Everybody is where his package leads, every day",
           [row[1:] for row in told("there")] == [["1"] * 8] * DAYS, words("there"))
    yield ("One letter is in the bag, or still with the courier",
           [int(bag) + int(box) for bag, box, _ in told("letter")] == [1],
           "; ".join(f"{bag} in the bag, {box} with him after {wait} seconds" for bag, box, wait in told("letter")))
    yield "The street door leads into the bank", told("inside") == [["1"]], ""
    yield "The next save was loaded too", told("again") == [["1"]], ""
    price = seen[-1][1].sword_at if seen else 0
    yield (f"Swords cost {price} percent by then, and the first weapon has gone from the walls of Warmaiden's",
           price >= 130 and told("wall") == [["1"]], "")
    yield "The session reached its end", told("done") == [["1"]] and not told("not_replaced"), ""


def judge(log):
    return journal.report(met(log))


TEST = live.Test(files, ("SITakenOver", "SIPaydayTest", "SIAlone", *branch_plugin.SCRIPTS), (NAME, "SITakenOver.esp"),
                 "SkyrimIndustry", "takeover,done", judge, during=during,
                 simulated=dict(clamp=True, classes=instead(simulated)))
