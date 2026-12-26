"""The camera tour: the finished mod by day, in the rain and at night, with nobody at the keyboard.

    python -B -m integration.live tour                   about six minutes and thirty pictures
    python -B -m integration.live tour --read MineDoor   with another page at the end
    python -B -m integration.rehearse tour               the same walk without pictures

It begins like somebody who knows nothing: at the city gate and on the road, where the compass shows two places that are
not on the map yet. The other stops are those of house.json, site.json and mine.json. SITour goes there, and met()
compares what it has met with the plans: whether everything is in its place, where the doors lead, and from which stop
on somebody knows the two places. Somebody still has to look at the pictures.
"""

from collections import namedtuple
import json
from math import degrees, dist

from integration import branch_plugin, esp
from integration.branch_plugin import COIN_WEIGHT, HEAVY_COIN, IDS, MASTER, NAME
from integration.build_counter import installed_game
from integration.journal import figures, report
from integration.test_plugins import CLOCK, KINDS, Workshop


SCRIPTS = ("SITour", "SIAlone", *branch_plugin.SCRIPTS)
PLUGINS = (NAME, HEAVY_COIN, "SITour.esp")
PAGES = ("AccountBook", "OrderBook", "MineNotice", "HoursSheet", "MineSheet", "MineDoor")  # What it can open at its end
COURIER, LETTER = 0x039F82, 0x861
SLACK = 40  # Units. The player settles on the floor, and loose objects can sag a little
PUSHED = 100  # Once he stood 56 units further on, exactly where he looked. Somebody had come out behind him
UNEVEN, ARRIVED = 100, 90  # The same for his height, because the ground is no floor, and for the end of a journey

CITY, BANK, LAND = range(3)  # Rooms with coordinates of their own
CLEAR, STORM = range(2)
DAY, DUSK, NIGHT, LATE = (11.0, CLEAR), (17.85, STORM), (22.0, CLEAR), (26.0, CLEAR)  # At two everybody is asleep
# Stops that no plan has. near is where the player goes first, so it must not give the place on the map away
GATE = [dict(title="compass at the city gate", near="OrderBook", at=[19600, -7428, -3643], heading=70),
        dict(title="thirty metres from the house", near="OrderBook", at=[21650, -7600, -3576], heading=75)]
ROAD = [dict(title="compass on the road", near="FieldPick3", at=[14935, -9231, -4588], heading=331)]
CAMP = dict(title="camp", near="MineTent", at=[12760, -6900, -4729], heading=12)
# By day the camera stops wherever a plan has something to look for, and at these
ALSO = ("bench", "bedroom", "office", "notice 2 reading", "forge 2 order book")
AGAIN = (
    (DUSK, "in the rain",
     ("mine 1 from the road", "bank 1 from the street", "bank 2 from the market", "bank 3 at the door")),
    (NIGHT, "at night",
     ("bank 1 from the street", "bank 2 from the market", "bank 3 at the door", "opening hours")),
    (LATE, "at night", ("camp",)))
Stop = namedtuple("Stop", "title room near at heading hour sky journey sees")


def gone(row):
    """Whether something of a plan is not to be seen, because it belongs to the bank in the arch."""
    return bool({"disabled", "until"} & row.keys())


class Route:
    """Where the camera stops, and what there is to look for."""

    def __init__(self):
        site, home, land, folk = (json.loads(branch_plugin.SITE.with_name(name).read_text(encoding="utf-8"))
                                  for name in ("site.json", "house.json", "mine.json", "people.json"))
        cells = {"Streets": [*site["outside"], *home["street"]], "Room": home["inside"], "wilds": land["scenery"]}
        self.rows, self.room = {}, {}
        for room, (cell, things) in enumerate(cells.items()):
            for row in (*things, *(row for row in folk["markers"] if row["cell"] == cell)):
                self.rows[row["name"]], self.room[row["name"]] = row, room
        self.marks = [row for row in self.rows.values() if "marker" in row]
        self.street = home["street door"]
        planned, self.stops = [*home["stops"], *site["stops"], *land["stops"]], []
        named = {stop["title"]: stop for stop in (*planned, CAMP)}
        for room, first in ((CITY, GATE), (BANK, []), (LAND, ROAD)):
            for stop in (*first, *(stop for stop in planned if self.room[stop["near"]] == room
                                   and (stop["sees"] or stop["title"] in ALSO))):
                self.stop(stop, DAY, sees=stop.get("sees", ()))
        for mark in self.marks:  # By map, as somebody can who has found them
            there = self.rows[mark["marker"]["arrive"]]
            self.stop(dict(title=f"after a journey to {mark['marker']['title']}", near=there["name"], at=there["at"],
                           heading=degrees(there["turn"][2])), DAY, journey=mark["name"])
        for light, words, titles in AGAIN:
            for title in titles:
                self.stop(dict(named[title], title=f"{title} {words}"), light)
        self.things = [(self.rows[name], i) for i, stop in enumerate(self.stops) for name in stop.sees]

    def stop(self, plan, light, journey="", sees=()):
        title, near, at, heading = (plan[key] for key in ("title", "near", "at", "heading"))
        self.stops.append(Stop(title, self.room[near], near, at, heading, *light, journey, sees))

    def found(self, mark):
        """The number of the first stop from which somebody finds a place on the map."""
        return next(i for i, stop in enumerate(self.stops) if stop.room == self.room[mark["name"]]
                    and dist(stop.at, mark["at"]) < mark["marker"]["radius"])


def files(scripts, read=PAGES[0]):
    """The mod, its optional plugin and the one that visits it. read is the page to open at the end."""
    from integration import assembly  # Imports rehearse.py, which imports live.py, which imports this module

    data = installed_game() / "Data"
    mod = assembly.build(data, scripts, pictures=True)
    gold = branch_plugin.stock(data, json.loads(branch_plugin.SITE.read_text(encoding="utf-8")))["Gold"]
    return {**mod, **branch_plugin.heavy_coin(gold), **visitor(scripts, mod, read)}


def visitor(scripts, mod, read=PAGES[0]):
    """The plugin that walks through the finished mod."""
    route, shop = Route(), Workshop("SITour.esp", "Visits the mod with a camera. Not part of it.", (MASTER, NAME))

    def ours(name):
        return shop.ours(int(route.rows[name]["id"], 16))

    stops = route.stops
    shop.quest("SITourQuest", esp.Script("SITour", dict(
        Titles=[stop.title for stop in stops], Rooms=[stop.room for stop in stops],
        Anchors=[ours(stop.near) for stop in stops],
        Journeys=[ours(stop.journey) if stop.journey else esp.Form(0) for stop in stops],
        **{key: [float(stop.at[i]) for stop in stops] for i, key in enumerate(("Xs", "Ys", "Zs"))},
        Headings=[float(stop.heading) for stop in stops], Hours=[stop.hour for stop in stops],
        Skies=[stop.sky for stop in stops],
        Things=[ours(row["name"]) for row, _ in route.things], ThingStops=[i for _, i in route.things],
        StreetDoor=shop.stock(int(route.street["cell"], 16)), ExitDoor=ours("HouseDoor"), Gate=ours("CageGate"),
        ReadLast=ours(read),
        Branch=shop.ours(IDS["SIBranchQuest"]), Courier=shop.stock(COURIER), Letter=shop.ours(LETTER),
        Gold=shop.stock(0x00000F), GameHour=shop.stock(CLOCK["GameHour"]), TimeScale=shop.stock(CLOCK["TimeScale"]))))
    return shop.finish(scripts, kinds={**KINDS, COURIER: b"QUST"}, master=esp.load(mod[NAME]))


def met(log):
    """Yields (what was checked, whether it held, detail)."""
    route, found = Route(), figures(log, "tour")

    def words(at):
        return " ".join(f"{value:.0f}" for value in at) or "nowhere"

    ready, vault, iron, swords = (found.get("branch") or [[0, 0, 0, 0]])[0]
    yield ("The branch opened with its strongbox and stock", bool(ready and vault and iron and swords),
           f"{vault:g} {iron:g} {swords:g}")
    coin = (found.get("coin") or [[0]])[0][0]
    yield ("The optional plugin gives coin its weight", abs(coin - 1000 * COIN_WEIGHT) < 1,
           f"a thousand weigh {coin:g}")
    # A door sends its user to the place that belongs to the other door
    for way, door, inside, slack in (("in", route.rows["HouseDoor"], 1, SLACK), ("out", route.street, 0, PUSHED)):
        there, *at = (found.get(way) or [[-1, 0, 0, 0]])[0]
        yield f"The door leads {way}", there == inside and dist(at, door["arrive"][0]) < slack, words(at)
    locked, state = (found.get("gate") or [[0, 0]])[0]
    yield ("The strongroom shuts and locks itself after a visit", bool(locked) and state not in (1, 2),
           f"locked {locked:g}, open state {state:g}")
    stood = {int(i): at for i, *at in found.get("stop", [])}
    lost = [f"{stop.title}: {words(stood.get(i, []))}" for i, stop in enumerate(route.stops)
            if i not in stood or dist(stood[i][:2], stop.at[:2]) > (ARRIVED if stop.journey else SLACK)
            or abs(stood[i][2] - stop.at[2]) > UNEVEN]
    yield f"The camera stood at all {len(route.stops)} stops", not lost, "; ".join(lost)
    things, wrong = {int(i): values for i, *values in found.get("thing", [])}, []
    for i, (row, _) in enumerate(route.things):
        loaded, hidden, *at = things.get(i, (0, 0, 0, 0, 0))
        # The shelf's script lays out the stock, so those pieces may be hidden or not. All others that are hidden
        # belong to the bank in the arch
        either = row["name"].startswith(("Stack", "Blade"))
        held = loaded or hidden if either else hidden if gone(row) else loaded and not hidden
        if not held or dist(at, row["at"]) > SLACK:
            wrong.append(f"{row['name']}: loaded {loaded:g}, hidden {hidden:g}, at {words(at)}")
    yield f"All {len(route.things)} things are in their places", not wrong, "; ".join(wrong)
    doors = {int(i): locked for i, locked in found.get("door", [])}
    wrong = [stop.title for i, stop in enumerate(route.stops) if doors.get(i) != (not 8 <= stop.hour < 20)]
    yield "The street door is open by day and locked at night", not wrong, "; ".join(wrong)
    known = {int(i): values for i, *values in found.get("known", [])}
    for number, mark in enumerate(route.marks):
        title, first = mark["marker"]["title"], route.found(mark)
        states = [known.get(i, [])[2 * number:2 * number + 2] for i in range(len(route.stops))]
        early = [route.stops[i].title for i in range(first) if states[i] != [0, 0]]
        yield f"Nobody knows {title} before {route.stops[first].title}", not early, "; ".join(early)
        # At the stop itself the game may not have looked around yet
        late = [route.stops[i].title for i in range(first + 1, len(states)) if states[i] != [1, 1]]
        yield f"From there on {title} is on the map, and one can travel to it", not late, "; ".join(late)
    yield "The tour reached its end", found.get("done") == [[len(route.stops)]], ""


def judge(log):
    return report(met(log))
