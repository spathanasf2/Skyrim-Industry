"""The land behind the mod: 240 homes in ten towns and what their streets show. The rules are in fabric/, see fabric/core.py.

Two quests carry it. SIFabricBooks holds every row of the land. SIFabricClock works off one day each evening and shows the
street some of the numbers, each as a global of the game. Every other part of the mod reads only those globals:

    land.TOWNS["Riften"]                  4, the number of the town in the land
    land.SIGN(4, land.BREAD)              0x185A, the number of the global in our plugin
    land.NAMED("Riften", "Bread")         SILandRiftenBread, its name for builder.raw() and in every plan
    land.USUAL["bread"]                   what stands there in the long run. value * 100 / USUAL is percent of the usual

After every evening, every absence and every load the clock tells SIStreet, and that calls News() of the parts in NEWS.
Before an evening it asks SIStreet, and that calls Before() of those which can have deeds for the books. New parts extend
SIPart, which has both functions. SIStreet.psc says how they answer.

    land = Land(builder, start_land())  # Learns the names, so that every other plan can use them
    builder.build()
    land.add()  # Every name in NEWS has to be known by then. A part that nobody has made known is left out

SIFabric.psc is written by a program. After a change of fabric/core.py: python -B fabric/build_script.py ship
The land with which every game begins is made while building and is not kept in the repository, see fabric/start_values.py.
What a save keeps for ever: every row of SIFabric with its length, and Street, Shown, Roads and Ways of the clock. A later
release changes rows only in Migrate(), and gives new towns rows of their own. Rows that a save does not know come from the
plugin, for the land of a new game. So the clock has SIFabric.Renew() fill them once for the land that lives there.
"""

import functools
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

from integration.esp import Alias, Script


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = "SIFabric", "SIFabricClock", "SIFabricPlayer", "SIStreet", "SIPart"
# The towns whose numbers the street sees
TOWNS = {"Whiterun": 0, "Riften": 4}
# What stands at each place of a town's twenty numbers
WHAT = ("Hungry", "Rags", "Idle", "Robbers", "Guards", "Inn", "Temple", "Fields", "Woods", "Mines", "Bread", "Ale", "Iron",
        "Fear", "Sky", "Boxes", "Homes", "Stalls", "Road", "Beggars")
INN, BREAD, ALE, IRON, HOMES = (WHAT.index(name) for name in ("Inn", "Bread", "Ale", "Iron", "Homes"))
# What bread, ale and iron show in the long run, the middle of both towns. It is not 100, because 100 is the price of the
# first day of a land without any history. fabric/start_values.py measures it, and a test repeats that in small
USUAL = {"bread": 75, "ale": 100, "iron": 225}
USUAL_HOMES = {"Whiterun": 44, "Riften": 64}

# 1700 to 1AFF belong to the land. 1800 to 18C7 are kept for the numbers of all ten towns, 1910 to 19FF for all roads
IDS = {"SIFabricBooks": 0x1700, "SIFabricClock": 0x1701, "SIStreetQuest": 0x1702}
WAYS = (("Riften", "Whiterun"),)  # Roads whose carts the street sees
NEWS = {"Wares": "SIWaresQuest", "Rooms": "SIRoomsQuest", "Usher": "SIUsherQuest", "Heap": "SIHeapQuest",
        "Payday": "SIPaydayQuest", "Pockets": "SIPocketsQuest", "Lodging": "SILodgingQuest"}  # Properties of SIStreet


def SIGN(town, number):  # noqa: N802. It stands for a number like those around it
    """The number of the global in our plugin."""
    return 0x1800 + len(WHAT) * town + number


def NAMED(town, what):  # noqa: N802
    return f"SILand{town}{what}"


@functools.lru_cache(maxsize=1)
def start_land():
    """The land with which every game begins, as {property of SIFabric: number or row}. It takes some seconds, once for
    each state of the rules. In a process of its own, because fabric/ has modules with everyday names."""
    fabric, digest = ROOT / "fabric", hashlib.sha256()
    for name in ("core", "land", "model", "build_script", "start_values"):
        digest.update((fabric / f"{name}.py").read_bytes())
    kept = ROOT / "build" / "land" / f"start-{digest.hexdigest()[:12]}.json"
    if not kept.is_file():
        kept.parent.mkdir(parents=True, exist_ok=True)
        made = kept.with_suffix(f".{os.getpid()}")  # Two builds at the same time do not see half a file
        done = subprocess.run([sys.executable, "-B", "start_values.py", "write", str(made)], cwd=fabric, text=True,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        if done.returncode:
            raise ValueError(f"no land to begin with: {done.stdout[-800:]}")
        made.replace(kept)
    return json.loads(kept.read_text(encoding="ascii"))


class Land:
    """The land as a part of the assembly. start comes from start_land()."""

    def __init__(self, builder, start):
        self.builder, self.start = builder, start
        # Each global with its number in the plugin and its place in the rows of the land
        self.signs = {NAMED(town, what): (SIGN(t, i), len(WHAT) * t + i)
                      for town, t in TOWNS.items() for i, what in enumerate(WHAT)}
        self.roads = {}
        for here, there in WAYS:
            way = 16 * TOWNS[here] + TOWNS[there]
            self.roads[f"SILandRoad{here}{there}"] = 0x1900 + way, way
        numbered = {**IDS, **{name: number for name, (number, _) in (*self.signs.items(), *self.roads.items())}}
        builder.learn([{"name": name, "id": f"{number:X}"} for name, number in numbered.items()])

    def add(self):
        builder, going = self.builder, self.start["mGoing"]
        # The globals are right from the first moment on, before the clock has looked
        for name, (number, i) in self.signs.items():
            builder.figure(name, f"{number:X}", self.start["mSign"][i], "l")
        for name, (number, way) in self.roads.items():
            builder.figure(name, f"{number:X}", going[way] + going[way % 16 * 16 + way // 16], "l")
        clock = builder.script(
            "SIFabricClock", Books="SIFabricBooks", Crier="SIStreetQuest", Purse=sum(self.start["mCoin"]),
            Street=list(self.signs), Shown=[i for _, i in self.signs.values()],
            Roads=list(self.roads), Ways=[i for _, i in self.roads.values()])
        street = builder.script("SIStreet", **{key: name for key, name in NEWS.items() if name in builder.plan})
        player = Alias(0, "Player", builder.raw("Player"), (Script("SIFabricPlayer"),))
        for name, script, aliases in (("SIFabricBooks", Script("SIFabric", self.start), ()),
                                      ("SIFabricClock", clock, (player,)), ("SIStreetQuest", street, ())):
            builder.plugin.quest(IDS[name], name, start=True, once=True, scripts=[script], aliases=list(aliases))
