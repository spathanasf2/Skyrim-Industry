"""Gold on the ground in the finished mod, and what it is to carry ten million of it, with nobody at the keyboard.

    python -B -m integration.live heap         about ten minutes
    python -B -m integration.rehearse heap     the same in the simulated game

SIHeapTest drops 2,000 in a house of the player's and in the bank, 4,000, 20,000 and a million on the market of
Whiterun and 20,000 by the road to Riverwood. It lifts some, and on the first evening the land takes its share. Then come
a save, a death and a load, six million in the room for rent at the Bannered Mare, of which nobody takes a coin before the
bed is the keeper's again, twelve days in another place, after which the game has emptied every cell, and Helga's ten
million: nobody walks away with those, and whoever has dropped them does. At last there are several places on one market,
and the game saves once more. Skyrim has frozen when a trial put 700 things on one spot and saved, so no test does that
again.

On 27 December 2026 this test stood still for two minutes after it had left for twelve days, and session.py ended the
game. Nothing hung: the land takes some nine seconds of Skyrim for each day that is missing, and the script waited for all
twelve without a word. It writes a line for each of them now.

A coin weighs 0.01 here, by the optional plugin. Whether the player obeys a package nobody has seen, so the ways are only
judged if they walk. The value SpeedMult says it as well.
"""

from fractions import Fraction

from integration import branch_plugin, fake_ground, heap, journal, land, live, lodging, session_days
from integration.assembly import plan
from integration.build_counter import installed_game
from integration.esp import Alias, Script, condition, foreign, numbers
from integration.people import package_fields
from integration.test_plugins import CLOCK, PLAYER
from records import headers


PLUGIN = LOG = "SIHeapTest"
FORTUNE = 10_002_412  # Helga's
STAIRS, ROAD, HOUSE = 0x08AD69, 0x1047EA, 0x01F88E  # On the market, by the road to Riverwood, and in Breezehome
BREEZEHOME, ITS_PLACE = 0x0165A8, 0x01F86F  # The cell and its Location
BED, KEEPER = int(lodging.INNS[0].bed, 16), int(lodging.INNS[0].keeper, 16)  # For rent at the Bannered Mare
CITY, LAND = 0x01A270, 0x000D74  # Cells that hold the lasting things of Whiterun's streets and of the open land
ACROSS = 25900.0, -8150.0, -3385.0  # Where the player walks to
GROUND, BY_THE_ROAD = -3392.0, -1100.0
# Coins, and as how many things they lie there
LOOKS = {4_000: (8, 8), 20_000: (40, 40), 1_000_000: (40, 40), FORTUNE - 95_000: (90, 128)}
ROOM = 6_000_000  # In the rented room. The town cannot carry off so much in one evening
MORE = 5  # Times that another 60,000 fall on the market. What falls close to other gold joins it
SLOWER = 3  # Milliseconds that a picture may take longer than on the empty market
PICTURES = 8


def files(scripts, pictures=True):
    """The finished mod, the weight of coin, and the plugin with the test."""
    whole, contents, shop, form = session_days.beside(
        f"{PLUGIN}.esp", "Drops gold and carries too much of it. Not part of the mod.", scripts, pictures, named=False)
    plugin = shop.plugin
    room, quiet = shop.room("SIHeapTestRoom", 2)
    chest = shop.put(room, shop.crate("SIHeapTestBox"), (128, 128, 0))
    street = plugin.open(*(branch_plugin.stock(installed_game() / "Data", plan("site.json"))[name]
                           for name in ("Streets", "Whiterun")))
    goal = plugin.place(street, shop.number(), shop.stock(0x34), ACROSS, persistent=True)
    walks = plugin.add(b"GLOB", shop.number(), "SIHeapTestWalks", [(b"FNAM", b"s"), (b"FLTV", numbers("f", 0))])
    way = plugin.add(b"PACK", shop.number(), "SIHeapTestWay", package_fields(
        "Travel", {"place": ["near", goal, 50]}, conditions=[condition("GetGlobalValue", walks)], speed="run"))
    shop.quest(f"{PLUGIN}Quest", Script(PLUGIN, dict(
        Heap=form("SIHeapQuest"), Books=form("SIFabricBooks"), Clock=form("SIFabricClock"), Gold=form(0xF),
        Stairs=form(STAIRS), Road=form(ROAD), Bank=form("VisitorSpot"), House=form(HOUSE), Bed=form(BED),
        Keeper=form(KEEPER), Quiet=quiet, Chest=chest,
        GameHour=form(CLOCK["GameHour"]), Walks=walks, Fortune=FORTUNE)),
        [Alias(0, "Player", shop.stock(int(PLAYER[-8:], 16)), packages=(way,))])
    known = headers(installed_game() / "Data" / branch_plugin.MASTER, foreign(plugin.records.values()))
    made = shop.finish(scripts, kinds={number: kind for number, (kind, _) in known.items()}, master=contents)
    return {**whole, **branch_plugin.heavy_coin(branch_plugin.gold_coin(installed_game() / "Data")), **made}


def prepare(made):
    """Where the ground is, and which place belongs to whom. The script measures pictures of the screen, so they take
    their time."""
    game = made.game
    game.frame = game.frame or Fraction(1, 60)
    names = {number: made.forms["skyrim.esm", number].cell.name for number in (STAIRS, ROAD, HOUSE, BED)}
    bank = made.forms[branch_plugin.NAME.lower(), session_days.plans()["VisitorSpot"]].cell.name
    game.floors = {names[STAIRS]: GROUND, names[ROAD]: BY_THE_ROAD, names[HOUSE]: 63.0, names[BED]: 320.0,
                   bank: 64.0}
    game.areas = {**dict.fromkeys((names[STAIRS], names[BED], bank), 0x018A56), names[HOUSE]: ITS_PLACE}
    game.houses = ITS_PLACE,
    game.add(fake_ground.Location("Breezehome's place"), ITS_PLACE, "Skyrim.esm")
    game.roads = {names[ROAD]: [made.forms["skyrim.esm", ROAD].position[:2]]}


def claims(log):
    """Yields (claim, whether it holds or None for a remark, detail)."""
    said = journal.told(log, "heap")

    def rows(word, first=None):
        found = [row for row in said.get(word, ()) if first is None or row[0] == first]
        return [row[first is not None:] for row in found]

    def one(word, first=None):
        found = rows(word, first)
        return [float(value) for value in found[0]] if found else None

    heard = rows("event")
    yield ("The game names each dropped heap of gold to the script", len(heard) == 15 and all(
        row[1] == "1" for row in heard), str(heard))
    for name in ("house", "bank"):
        inside = one("inside", name)
        yield (f"Nobody comes by in the {name}", inside is not None and inside == [2000 * (1 + (name == "bank")), 0],
               str(inside))
    lies = {}
    for row in rows("lies"):
        lies.setdefault(int(row[0]), [float(value) for value in row[1:]])
    for n, (least, most) in LOOKS.items():
        row = lies.get(n)  # The heap of ten million may have joined what the town has left of the million
        yield (f"{n:,} coins lie there as {least} things{' or more' * (most > least)} that hold exactly as much",
               bool(row) and row[0] == row[1] and (row[0] == n or most > least and row[0] > n)
               and least <= row[2] <= most and row[6] == 1, f"{row[:3]}, after {row[3]:.1f} s" if row else "not said")
        if n <= 20_000:
            yield "    and the purses stand on the ground", bool(row) and all(-6 < z < 14 for z in row[4:6]), str(row)
    for row in rows("picked"):
        n, got, things, left, times = map(int, row)
        yield f"All {n:,} are taken up again, thing by thing", (got, things, left) == (n, 0, 0), f"{got}, {times} times"
    lifts = [[float(value) for value in row] for row in rows("lift")]
    yield ("Two sacks of the million are lifted, and what the player gets is gone there", len(lifts) == 2 and all(
        row[0] == row[1] for row in lifts) and lifts[0][0] > 5000, str([row[:2] for row in lifts]))
    yield ("Then there is no room for one coin more, and one can still run", len(lifts) == 2 and
           0 <= lifts[1][2] - lifts[1][3] < 0.03, str(lifts and lifts[-1][2:4]))
    yield "The script finds out what a coin weighs", bool(lifts) and all(row[4] == 0.01 for row in lifts), str(lifts)

    days = {row[0]: [float(value) for value in row[1:]] for row in rows("days")}
    yield ("The clock turns three evenings, and twelve days at once", len(days) == 4 and all(
        row[0] == row[1] for row in days.values()), str(days))
    life, before = one("life"), one("before")
    yield "A save, a death and a load change nothing", bool(before) and life == [1, *before], f"{before}, {life}"
    looks, turns = one("evening", "looks"), one("evening", "turns")
    lifted = sum(row[0] for row in lifts)
    yield ("In the evening the town takes some of the million, and the ground has what the books say",
           bool(looks) and looks[3] == looks[4] < 1_000_000 - lifted, str(looks))
    yield ("While somebody looks at the sacks none of them goes", bool(looks) and looks[0] == looks[1] and
           looks[2] == 1_000_000 - lifted, str(looks))
    yield ("As soon as nobody looks there is no more to be seen than is left", bool(turns) and turns[2] == turns[3]
           and turns[1] <= turns[0], str(turns))
    road = one("road")
    yield ("By the road to Riverwood it belongs to the road of that village", bool(road) and road[:2] == [0, 20_000],
           str(road))
    rented, over = one("room", "rented"), one("room", "over")
    yield ("Nobody takes a coin out of the room that the player has rented, and the books know nothing of it",
           bool(rented) and rented[:3] == [-2, ROOM, ROOM] and rented[3] == rented[4], str(rented))
    yield ("As soon as the bed is the keeper's again the town takes some of it in the evening, and the ground has what the "
           "books say", bool(over) and over[0] == 0 and over[1] == over[2] < ROOM and over[1] <= over[3] == over[4],
           str(over))
    left = one("left")
    yield "Nothing stands there while nobody is near", left == [0, 0], str(left)
    for name in ("house", "bank"):
        again = one("again", name)
        yield f"After twelve days the gold in the {name} is all there", again == [4000, 4, 2000], str(again)
    for name in ("road", "market"):
        again = one("again", name)
        yield (f"And on the {name} there is what the books say", bool(again) and again[0] == again[1] == again[2],
               str(again))

    walk = {row[0]: [float(value) for value in row[1:]] for row in rows("walk")}
    light, loaded, rest, after = (walk.get(name) for name in ("light", "loaded", "rest", "after"))
    whole = all((light, loaded, rest, after))
    yield "Without a load the player walks as always", whole and light[1] == 100, str(light)
    yield ("With ten million nobody gets away", whole and loaded[1] == 100 - heap.SLOWER
           and loaded[3] > FORTUNE / 110, str(loaded))
    yield "Nor with the 95,000 that are left", whole and rest[1] == 100 - heap.SLOWER, str(rest)
    free = one("free")
    yield ("As soon as enough is dropped the player walks again", whole and after[1] == 100 and after[2] == light[2]
           and bool(free) and free[0] < 3, f"after {free[0]:.1f} s, {after}" if free else "not said")
    ways = [row[0] for row in (light, loaded, rest, after)] if whole else [0] * 4
    walks = ways[0] > 200
    yield ("Units in five seconds: without a load, with ten million, with 95,000, and free again",
           (max(ways[1:3]) < ways[0] / 5 and ways[3] > ways[0] / 2) if walks else None,
           ", ".join(f"{way:.0f}" for way in ways) + ("" if walks else ". Nobody has walked, so try it by hand"))

    places = [[int(value) for value in row] for row in rows("place")]
    yield (f"All places on one market show what they have, with no more than {heap.THINGS} things",
           len(places) > 3 and all(count and n == holds for n, count, holds in places)
           and sum(count for _, count, _ in places) <= heap.THINGS, str(places))
    frames = {row[0]: 1000 * float(row[1]) for row in rows("frame")}
    empty = frames.pop("empty", None)
    yield "Milliseconds of a picture on the empty market", None, str(empty)
    for name, took in frames.items():
        yield (f"With {name} a picture takes no more than {SLOWER} longer", bool(empty) and took < empty + SLOWER,
               f"{took:.1f}")
    yield "The game has saved with all of that", "saved" in said, ""
    end, was = one("end"), one("again", "market")
    yield ("At the end every coin is on the ground or in the purse", bool(end and was) and
           end == [0, FORTUNE + MORE * 60_000 + was[0], 4000], str(end))
    yield ("LOOK: does it look like what it is, does anything float, sink or lie on its side?", None,
           f"{PICTURES} pictures")


def judge(log):
    return journal.report(claims(log))


TEST = live.Test(
    files, tuple(dict.fromkeys((PLUGIN, "SIAlone", *heap.SCRIPTS, *land.SCRIPTS, *branch_plugin.SCRIPTS))),
    (branch_plugin.NAME, branch_plugin.HEAVY_COIN, f"{PLUGIN}.esp"), LOG, "heap,done", judge, 1100,
    simulated=dict(clamp=True), prepare=prepare)
