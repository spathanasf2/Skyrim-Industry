"""The mod is switched off in a week in which swords are dear. What becomes of the save?

    python -B -m integration.live removed       about two minutes, after a session "takeover"
    python -B -m integration.rehearse removed   the same with a save that the simulated game makes

Begins like session_takeover.py: a new game saves, the last save of the session "takeover" is put in that place, and
the player dies. The mod's plugin is not there, so its people, boxes and books are gone. While swords are dear, the
mod puts away weapons that hang for sale on the walls of Warmaiden's. Whether they come back by themselves decides
what the guide says about removing the mod.
"""

from math import dist

from integration import assembly, branch_plugin, esp, journal, live, rehearse, session, shops, takeover
from integration.build_counter import installed_game
from integration.session_takeover import PURSE, instead, swap
from integration.test_plugins import CLOCK, Workshop


CITY, SMITHY = 0x01A26F, (20700, -7700)  # Where the other session has saved
NEAR = 1000


def files(scripts):
    """The mod is not among them, and the runner keeps an installed one out of the game."""
    shop = Workshop("SIGone.esp", "Looks at a save whose mod is gone. Not part of the mod.")
    shop.quest("SIGoneQuest", esp.Script("SIGone", dict(
        Gold=esp.Form(branch_plugin.borrowed(shop.plugin, "Gold")), Wall=list(shops.RACKS),
        GameHour=esp.Form(shop.stock(CLOCK["GameHour"])), DaysPassed=esp.Form(shop.stock(CLOCK["GameDaysPassed"])))))
    return shop.finish(scripts)


def saved():
    """The last save of the last session "takeover" that came as far as a save of its own, or None."""
    for folder in sorted(session.PRIVATE.glob("*-takeover"), reverse=True):
        found = sorted(folder.glob("saves/Save*.ess"), key=lambda path: path.stat().st_mtime_ns)
        if len(found) > 1:  # The first one was only replaced
            return found[-1]


def during(saves, over):
    old = saved()
    if not old:
        print('No session "takeover" has left a save yet, so this one can show nothing')
        return
    swap(saves, over, old.read_bytes())


def simulated():
    """That save for the simulated game: eleven days after a robbery, and then the mod is gone."""
    data, scripts = installed_game() / "Data", rehearse.compiled((*branch_plugin.SCRIPTS, *TEST.scripts))
    old = rehearse.world(assembly.build(data, scripts), scripts, data / "Skyrim.esm", clamp=True)
    game = old.game
    game.settle()
    game.rob(old.forms[branch_plugin.NAME.lower(), 0x908])
    game.player.AddItem(game, game.gold, PURSE - game.player.items[game.gold])
    game.wait(11 * 24)
    game.player.arrive(game, old.forms["skyrim.esm", 0x01A270], (*map(float, SMITHY), -3600.0))
    game.settle()
    later = takeover.take_over(old, game.save(), rehearse.world(files(scripts), scripts, data / "Skyrim.esm"))
    later.files += ["", branch_plugin.NAME.lower()]  # Asked for a form of a missing file, Skyrim gives None
    return later


def met(log):
    """Yields (what was checked, whether it held, detail)."""
    found = {}
    for row in journal.rows(log):
        if row[0] == "gone":
            found.setdefault(row[1], []).append([float(value) for value in row[2:]])

    def told(name):
        return next(iter(found.get(name, [])), [])

    begun = [days for days, in found.get("begin", [])]
    yield ("The old save was loaded, and the mod is not there", len(begun) == 2 and begun[1] > 8 and told("mod") == [0],
           " ".join(f"{days:.1f}" for days in begun))
    world, *at = told("where") or [0, 0, 0, 0]
    yield ("The player wakes up where he saved", world == CITY and dist(at[:2], SMITHY) < NEAR,
           " ".join(f"{value:.0f}" for value in at))
    yield "The purse is untouched", told("purse") == [PURSE], ""
    # Either answer is fine. The guide has to give the right one
    count, *hidden = told("hidden") or [0]
    yield (f"For the guide: {sum(hidden):.0f} of {count:.0f} weapons are missing from the walls of Warmaiden's, and"
           f" 001051D7 is {'hidden' if hidden[:1] == [1] else 'there'}", True, "")
    yield f"For the guide: a day later {sum(told('later')[1:]):.0f} are missing", True, ""
    yield "The console brings all of them back", told("enabled") == [len(shops.RACKS)] + [0] * len(shops.RACKS), ""
    yield "The game goes on and saves", told("done") == [1] and "not_replaced" not in found, ""


def judge(log):
    return journal.report(met(log))


TEST = live.Test(files, ("SIGone", "SIAlone"), ("SIGone.esp",), "SIGone", "gone,done", judge, 300, during=during,
                 simulated=dict(clamp=True, classes=instead(simulated)))
