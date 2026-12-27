"""The whole mod in the game with the engine's speed limit and its script locks: how soon the smith lays his shelf when somebody speaks to him
while three days are worked off, with the land awake and with the land asleep.   python -B smith.py [seconds after the jump] ...
In a live session the shelf came after 1.9 s then. The bank works off the same three days, and the smith asks the bank.
"""
import sys
from fractions import Fraction

import sliced  # noqa: F401  Before the others, because it puts its own game into rehearse
from integration import market, rehearse, session_days  # noqa: E402
from integration.build_counter import installed_game  # noqa: E402
from integration.fake_talk import Talk  # noqa: E402
from integration.branch_plugin import SCRIPTS  # noqa: E402
from tests import whole_mod  # noqa: E402


def rest(game, seconds):
    end = game.clocks["real"] + Fraction(seconds)
    while game.clocks["real"] < end:
        game.turn() or game.pass_time(("real", end))


def shelves(files, moments):
    """How many seconds the shelf takes at each moment after a jump of three days."""
    world = rehearse.world(files, rehearse.compiled(SCRIPTS), installed_game() / "Data" / "Skyrim.esm", clamp=True, frame=Fraction(1, 60))
    market.open_shops(world, installed_game() / "Data" / "Skyrim.esm", ("Iron Ingot",))
    game, took = world.game, []
    rest(game, 60)
    game.time_scale.value, game.game_hour.value = 1.0, 19.4
    rest(game, 30)
    smith = game.forms[session_days.ULFBERTH]
    game.player.arrive(game, smith.cell, smith.position)
    for moment in moments:
        now = game.save()
        smith, shelf, copies = now.forms[session_days.ULFBERTH], now.forms[session_days.HIS_CHEST], now.find("SICopies")
        for _ in range(3):
            now.game_hour.value += 24.0
            rest(now, Fraction(1, 10))
        rest(now, Fraction(moment))
        now.tell(smith, "OnActivate", now.player)
        Talk(now, smith)
        came = now.clocks["real"]
        while not shelf.GetItemCount(now, copies) and now.clocks["real"] < came + 10:
            now.turn() or now.pass_time(("real", now.clocks["real"] + now.frame))
        took.append(round(float(now.clocks["real"] - came), 2))
    return took, now.instance(now.find("SIFabricBooks"), "SIFabric")["sDays"]


if __name__ == "__main__":
    for name, files in (("awake", whole_mod.finished()), ("asleep", whole_mod.asleep())):
        print(f"the land is {name}: the shelf after {{}} s, the land on day {{}}".format(*shelves(files, sys.argv[1:] or ("0.25", "1", "3"))), flush=True)
