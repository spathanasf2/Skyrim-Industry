"""The rooms of Whiterun and Riften with all, half and few of the homes lived in, with nobody at the keyboard.

    python -B -m integration.live rooms         about seven minutes
    python -B -m integration.rehearse rooms     the same in the simulated game

First SIRoomsTest asks whether the rooms do what the land says. Then it counts the homes itself. It empties and fills
Whiterun while the player is indoors, and Riften while they are in Whiterun. In both towns it takes away homes before
their eyes. Whatever is in sight has to wait until they turn round. Whiterun's boards have to outlive a save, a death
and a load. Then people move in again, and this time nobody tells the rooms to look once more.

The pictures show each town in three states, at noon and at ten in the evening. No script knows how light and boards
look, so somebody has to look at them. By day the sign is weak, and that is known.
"""

from math import radians

from integration import assembly, branch_plugin, journal, live, rooms, session_days
from integration.build_counter import installed_game
from integration.esp import Form, Script, numbers
from integration.test_plugins import CLOCK, MARKER


PLUGIN = LOG = "SIRoomsTest"
TOWNS = tuple(rooms.STREETS)
PLAN = {town: list(map(rooms.Rooms.room, assembly.plan("rooms.json")[town])) for town in TOWNS}
FULL = [assembly.plan("rooms.json")["full"][town] for town in TOWNS]
FEW = [[few for few, _ in PLAN[town]] for town in TOWNS]
STATES = "full", "half", "few"
# How many homes there are in each state of both towns
LEVELS = [level for full, few in zip(FULL, FEW) for level in (full, few[len(few) // 2 - 1], few[-1])]
SPOTS = (  # Where the player stands, and which way they look
    ("Whiterun", "from the top of the stairs", (24849, -6100, -3138), 180),
    ("Whiterun", "in the market", (25552, -7670, -3293), 220),
    ("Whiterun", "behind the gate", (20697, -6264, -3374), 150),
    ("Riften", "north side of the market", (173325, -95021, 11137), 10),
    ("Riften", "south side of the market", (173529, -95801, 11136), 40),
    ("Riften", "south of the inn", (172928, -97250, 11136), 0))
PICTURES = len(SPOTS) * len(STATES) * 2 + 1
SLOWER = 1.2  # Boards may make the picture so much slower, and two milliseconds more


def boarded(town, homes):
    """How many rooms are boarded up when so many homes are left of a full town."""
    return sum(homes <= few for few in FEW[town])


def at_most(town, homes):
    """The same if there were fewer homes before. A room fills only two homes later, or when the town is full."""
    return boarded(town, homes - (homes < FULL[town]))


def files(scripts):
    """The finished mod, and the plugin that counts homes and takes the pictures."""
    mod, contents, shop, form = session_days.beside(
        f"{PLUGIN}.esp", "Rooms that empty and fill. Not part of the mod.", scripts, named=False)
    stock = branch_plugin.stock(installed_game() / "Data", assembly.plan("site.json"), rooms.WANTED)
    streets = {"Whiterun": (stock["Streets"], stock["Whiterun"]), "Riften": (stock["RiftenStreets"], stock["Riften"])}
    streets = {town: shop.plugin.open(*row) for town, row in streets.items()}
    ours = [Form(shop.plugin.add(b"GLOB", shop.number(), f"SITestHomes{town}", [
        (b"FNAM", b"l"), (b"FLTV", numbers("f", LEVELS[3 * i]))])) for i, town in enumerate(TOWNS)]
    spots = [Form(shop.plugin.place(streets[town], shop.number(), shop.stock(MARKER), (x, y, z + 4),
                                    (0, 0, radians(turn)), persistent=True)) for town, _, (x, y, z), turn in SPOTS]
    ones = {kind: [shop.ours(int(next(row["id"] for row in rows if row["name"].endswith(f"{kind}1")), 16))
                   for town in TOWNS for _, rows in PLAN[town]] for kind in ("Boards", "Lamp", "Glow")}
    _, quiet = shop.room("SIRoomsTestRoom", 2)
    shop.quest("SIRoomsTestQuest", Script("SIRoomsTest", dict(
        Rooms=form("SIRoomsQuest"), GameHour=form(CLOCK["GameHour"]), TimeScale=form(CLOCK["TimeScale"]), Quiet=quiet,
        Ours=ours, Spots=spots, SpotTown=[TOWNS.index(town) for town, *_ in SPOTS], SpotName=[row[1] for row in SPOTS],
        TownName=list(TOWNS), StateName=list(STATES), Levels=LEVELS,
        Wanted=[boarded(i // 3, homes) for i, homes in enumerate(LEVELS)],
        Boards=ones["Boards"], Lamps=ones["Lamp"], Glow=ones["Glow"])))
    return {**mod, **shop.finish(scripts, master=contents)}


# --- What has come of it

def right(town, homes, off, boards, lamps, glow):
    """Whether a town with so many homes shows that, and its figures in words."""
    want, rooms_there = boarded(town, homes), len(FEW[town])
    return ([off, boards, lamps, glow] == [want, want, rooms_there - want, rooms_there - want],
            f"{off:g} marks off, {boards:g} rooms with boards, {lamps:g} with a lamp, {glow:g} with a glow")


def met(log):
    """Yields (what was checked, whether it held, detail). None in place of an answer asks somebody to look."""
    told = {name: [[float(word) if word.replace(".", "").isdecimal() else word for word in row] for row in rows]
            for name, rows in journal.told(log, "rooms").items()}
    land = told.get("land", [])
    yield "The land has counted its homes", len(land) == 2 and all(row[0] > 0 for row in land), ""
    for town, (homes, off, *shows) in enumerate(land):
        least, most = boarded(town, homes), at_most(town, homes)
        yield (f"{TOWNS[town]} shows the {homes:g} homes that the land counts", least <= off <= most
               and shows == [off] + [len(FEW[town]) - off] * 2, f"{off:g} boarded, {least} to {most} expected")
    for name, town, asked, title in (
            ("indoors", 0, [LEVELS[2], LEVELS[0]], "While the player is indoors every room may change at once"),
            ("elsewhere", 1, [LEVELS[5]], "A town in which nobody is changes at once")):
        rows = told.get(name, [])
        looks = [right(town, *row) for row in rows]
        yield (title, [row[0] for row in rows] == asked and all(held for held, _ in looks),
               "; ".join(detail for _, detail in looks))
    states = told.get("state", [])
    asked = [(0, homes) for homes in LEVELS[:3]] + [(0, LEVELS[0])] + [(1, homes) for homes in LEVELS[3:]]
    yield "Both towns went through every state", [tuple(row[:2]) for row in states] == asked, f"{len(states)} states"
    for town, homes, before, first, turns, *shows in states:
        town, name = int(town), f"{TOWNS[int(town)]} with {homes:g} homes"
        held, detail = right(town, homes, *shows)
        yield f"{name}: {boarded(town, homes)} rooms are boarded up", held, f"{detail}, after {turns:g} turns"
        if before != boarded(town, homes):
            yield (f"{name}: what the player sees waits until they turn round", first != boarded(town, homes),
                   f"{first:g} at first")
    near = told.get("near", [])
    yield ("With few homes the boards of every room hang in the street", len(near) == 2 * len(SPOTS) and all(
        row[3] == len(FEW[int(row[0])]) for row in near), ", ".join(f"{row[3]:g}" for row in near))
    for row in told.get("loaded", [[0, 1, 0, 0, 0, 0]]):
        held, detail = right(0, *row[1:])
        yield "The boards outlive a save, a death and a load", row[0] == 1 and row[1] == LEVELS[2] and held, detail
    pace = {name: (each, longest) for name, each, longest in told.get("pace", [])}
    yield ("Boards do not make the picture slower by a fifth",
           pace.keys() == {"full", "few"} and pace["few"][0] < pace["full"][0] * SLOWER + 0.002, ", ".join(
               f"{name}: {1000 * each:.1f} ms, longest {1000 * longest:.0f}" for name, (each, longest) in pace.items()))
    yield f"The session reached its end with {PICTURES} pictures", told.get("done") == [[PICTURES]], ""
    yield ("LOOK, without the names first: in which of the pictures from one place are fewer homes lived in?", None,
           "at night few is clearly darker than full, and no light comes through the boards")


def judge(log):
    return journal.report(met(log))


TEST = live.Test(files, tuple(dict.fromkeys((PLUGIN, "SIAlone", *rooms.SCRIPTS, *branch_plugin.SCRIPTS))),
                 (branch_plugin.NAME, f"{PLUGIN}.esp"), LOG, "rooms,done", judge, 900, simulated=dict(clamp=True))
