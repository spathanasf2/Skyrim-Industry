"""Gold on the ground, and the weight of coin: the records for SIHeap.psc and SIHeapPlayer.psc.

Skyrim shows a stack of any size as one coin. Here gold that the player drops lies there as what it is: purses of 500,
then sacks, then a heap of coins at their own size. It is taken piece by piece. On a town's market and by the roads the
land finds it too (fabric/core.py: drop, pick_up, finders). In a dungeon, in the wilds, in a house that the player can own
and in our bank nobody does, and there it stays for ever. In a room at an inn nobody does while the player has rented it.
As soon as somebody else owns the bed there, the gold beside it lies on the market like any other.

All pieces are activators. A thing to carry could be sold and a box could be filled, but an activator can only be taken
through SIHeap, so the count stays right. Sacks and piles have fixed bodies, purses fall. The models lie in the common
archives of the game, also the two of Dragonborn. The stock purses 09DA9C to 09DA9E name models that nobody has.

Sixteen places can have gold at one time. What falls when all are taken stays the coin of the stock game. Skyrim keeps the
count of such a stack in 16 bits with a sign, so 40,000 coins would count as less than none and a million as 16,960. That
is why more than 32,767 go back into the bag, with the stock game's "You do not have enough room to drop this object."

If coin weighs (SIHeavyCoin.esp, see branch_plugin.heavy_coin), whoever carries more than three times their limit stands
nearly still until they have dropped enough. The spell slows as the sap of the Sleeping Tree does in the stock game, only
more. It lasts for seconds and SIHeapPlayer renews it, so it ends by itself. Why it is 95 and no more: the program takes
SpeedMult without its sign and reads nought as a hundred [SkyrimSE.exe 1.7.104: 1406AE489, 1406AE49B].

    heap = Heap(builder, data)  # Learns the names
    builder.build()
    heap.add()                  # Needs SIFabricBooks, the bank's rooms and SIBackOffice

SIStreet calls Before() of SIHeap before the clock turns the day, and News() afterwards.
"""

from pathlib import Path

from integration import branch_plugin as mod
from integration.esp import ANYHOW, Alias, AliasOf, bounds, condition, model, numbers, text
from records import iter_records


SCRIPTS = ("SIHeap", "SIHeapPlayer", "SIHeapMark", "SIGold")
SHARED = 0x8  # An alias that may hold what another one holds
PLACES = 16  # At one time, in the whole land
THINGS = 128  # That stand there at one time. Skyrim has frozen with 700 more on one spot
VISITOR = 510  # The number of the player in the books, STRANGER in fabric/model.py

# 2000 to 20FF belong to the heap
IDS = {"SIHeapQuest": 0x2000, "SIHeapRoads": 0x2001, "SIHeapBurden": 0x2002, "SIHeapSlow": 0x2003,
       "SIHeapLoad": 0x2004, "HeapScale": 0x2005,
       "SIGoldPurse": 0x2010, "SIGoldSack": 0x2011, "SIGoldLargeSack": 0x2012, "SIGoldHeap1": 0x2013,
       "SIGoldHeap2": 0x2014}
SHAPES = (  # In the order of the script: name, title, mesh and its box
    ("SIGoldPurse", "Purse of Gold", r"Plants\CoinBagLarge.nif", (-8, -9, 0), (9, 8, 23)),
    ("SIGoldSack", "Sack of Gold", r"Clutter\Containers\MiscSack02SmallFlat.nif", (-16, -12, -6), (16, 12, 4)),
    ("SIGoldLargeSack", "Sack of Gold", r"Clutter\Containers\MiscSack02LargeFlat.nif", (-22, -20, -7), (22, 20, 7)),
    ("SIGoldHeap1", "Heap of Gold", r"DLC02\Clutter\DLC2CoinPile01.nif", (-35, -38, 0), (34, 37, 11)),
    ("SIGoldHeap2", "Heap of Gold", r"DLC02\Clutter\DLC2CoinPile02.nif", (-36, -39, 0), (34, 39, 8)))
# The towns in the order of the land, and where a cart leaves each: the middle of the town's cells
TOWNS = (
    ("018A56", 22714, -8751), ("018A5A", -74287, 99607), ("018A57", 139947, 28331), ("018A59", -166400, 4608),
    ("018A58", 175104, -86528), ("018A50", 30720, 105131), ("018A51", 111104, 100864), ("018A53", -38002, 67129),
    ("018A49", -31130, -87654), ("013163", 22073, -43918))
HOUSE = "0FC1A3"  # LocTypePlayerHouse, which every house that a player can own bears
# Every bed for rent in those towns: the bed, the number of its town, and the walls around it in the west, south, east and
# north. A save knows a room by its place in this list, so one more goes to its end
ROOMS = (
    ("0616CA", 0, (-256, -128, 160, 640)),  # The Bannered Mare. Only this room leads to the balcony over the hall
    ("0608A6", 1, (430, -1984, 1010, -1412)), ("0167CC", 2, (-288, -4288, 224, -3904)),
    ("01686C", 2, (2490, -2660, 3260, -1660)),  # The New Gnisis Cornerclub lets its whole attic
    ("07939F", 3, (-6640, -2240, -6190, -1792)), ("044361", 4, (384, -320, 640, 200)),
    ("013D42", 5, (930, 262, 1440, 770)), ("01759F", 6, (1630, -930, 1888, -418)), ("01738D", 7, (930, 258, 1440, 770)),
    ("09D182", 8, (-220, 319, 300, 820)), ("05EDA7", 9, (-895, -930, -630, -418)))
UNSEEN = "00003B"
CLOSED = ("SIWhiterunBranch", "Room")  # The bank's first rooms and its house, with the strongroom below
# WIRemoveItem02, 03 and 05. The thing that was dropped is their first alias. 01 is about weapons, and 04 only talk
FINDERS = "018965", "01BE4D", "035B67"
PIECES = b"roadchunk", b"roadstraight", b"roadcurve", b"roadscurve"  # How the stock game's pieces of road are called

# The spell. Each effect lowers a value of the person and gives it back at the end
SPEED, LIMIT = 30, 32  # SpeedMult and CarryWeight among the values of a person
SLOWER, LASTS = 95, 5  # Percent, seconds
PEAK = 34  # Peak Value Modifier, the sort of every stock effect that slows
GIVES_BACK, LOWERS, QUIET, NO_AREA, HIDDEN, PAINLESS, UNFELT = 0x2, 0x4, 0x10, 0x800, 0x8000, 0x4000000, 0x8000000
NONE, FIRE_AND_FORGET, ITSELF = -1, 1, 0  # No school and no resistance. How it is cast, and on whom
FIXED_COST, NO_RESISTANCE, NO_ABSORBING = 0x1, 0x100000, 0x200000
EITHER_HAND = "013F44"
PERSON = "013794"  # ActorTypeNPC. Werewolves and vampire lords do not bear it
# Nobody else is slowed. As conditions of the spell they hold even if a script is late
ONLY = "IsRidingMount", "GetSitting", "IsSwimming", "IsInScene"  # None may hold


def roads(data):
    """The pieces of road of the installed Skyrim.esm. One of them near a place means that it lies by the road."""
    return [int(record.key[-6:], 16) for record in iter_records([Path(data) / mod.MASTER], {b"STAT"})
            if record.fields.get(b"EDID", [b""])[0].lower().startswith(PIECES)]


def effect(value, *flags):
    """The data of a magic effect that lowers a value of the person who casts it, for some seconds."""
    return b"DATA", numbers(
        "IfIiiHHIfIIiiffffIiIIIIiIIIfIfIIIIIIIff", sum(flags) | GIVES_BACK | LOWERS | QUIET | NO_AREA | PAINLESS | UNFELT,
        0, 0, NONE, NONE, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, PEAK, value, 0, 0, FIRE_AND_FORGET, ITSELF, NONE,
        0, 0, 0, 1, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0)


class Heap:
    """Gold on the ground as a part of the assembly. data is the installed Data folder. The land has to be a part too."""

    def __init__(self, builder, data):
        self.builder, self.roads = builder, roads(data)
        builder.learn([{"name": name, "id": f"{number:X}"} for name, number in IDS.items()])

    def add(self):
        plugin, raw, script = self.builder.plugin, self.builder.raw, self.builder.script
        for name, title, path, low, high in SHAPES:
            plugin.add(b"ACTI", IDS[name], name, [
                bounds(low, high), (b"FULL", text(title)), model(path), (b"PNAM", bytes(4)), (b"RNAM", text("Take")),
                (b"FNAM", bytes(2))], [script("SIGold", Keeper="SIHeapQuest")])
        plugin.add(b"FLST", IDS["SIHeapRoads"], "SIHeapRoads", [
            (b"LNAM", numbers("I", raw(f"{number:06X}"))) for number in self.roads])
        plugin.place(raw("SIBackOffice"), IDS["HeapScale"], raw("SIDesk"), (384, 0, 0), persistent=True,
                     flags=mod.NO_RESPAWN)
        self.burden()
        quest, towns, east, north = raw("SIHeapQuest"), *map(list, zip(*TOWNS))
        beds, inns, walls = map(list, zip(*ROOMS))
        keeper = script(
            "SIHeap", Books="SIFabricBooks", Visitor=VISITOR, Gold="Gold", Shapes=[name for name, *_ in SHAPES],
            Mark=UNSEEN, Roads="SIHeapRoads", Towns=towns, GateX=list(map(float, east)),
            GateY=list(map(float, north)), Home=HOUSE, Closed=list(CLOSED), Finders=list(FINDERS),
            Beds=beds, Inns=inns, Walls=[float(wall) for room in walls for wall in room])
        keeper.properties["Marks"] = [AliasOf(quest, i + 1) for i in range(PLACES)]
        player = script("SIHeapPlayer", Keeper="SIHeapQuest", Gold="Gold", Burden="SIHeapBurden", Scale="HeapScale")
        mark = script("SIHeapMark", Keeper="SIHeapQuest")
        # A plugin can only fill an alias. The script empties them at once
        plugin.quest(IDS["SIHeapQuest"], "SIHeapQuest", start=True, once=True, scripts=[keeper], aliases=[
            Alias(0, "Player", raw("Player"), (player,)),
            *(Alias(i + 1, f"Place{i + 1}", raw("HeapScale"), (mark,), ANYHOW | SHARED) for i in range(PLACES))])

    def burden(self):
        """The spell of whoever carries far too much coin. Skyrim works out anew how fast somebody walks when their limit
        changes, but not when SpeedMult does. So a second effect takes one from the limit, and its end comes after that of
        the first one."""
        plugin, raw = self.builder.plugin, self.builder.raw
        plugin.add(b"MGEF", IDS["SIHeapSlow"], "SIHeapSlow", [
            (b"FULL", text("Weight of Gold")), effect(SPEED),
            (b"DNAM", text("You carry far more gold than you can bear. Drop some of it to walk on."))])
        plugin.add(b"MGEF", IDS["SIHeapLoad"], "SIHeapLoad", [
            (b"FULL", text("Weight of Gold")), effect(LIMIT, HIDDEN), (b"DNAM", text(""))])
        only = [*(condition(function, value=0) for function in ONLY),
                condition("HasKeyword", raw(PERSON), value=1)]
        effects = [row for name, magnitude, seconds in (
            ("SIHeapSlow", SLOWER, LASTS), ("SIHeapLoad", 1, LASTS + 1)) for row in (
            (b"EFID", numbers("I", raw(name))), (b"EFIT", numbers("fII", magnitude, 0, seconds)), *only)]
        plugin.add(b"SPEL", IDS["SIHeapBurden"], "SIHeapBurden", [
            bounds((0, 0, 0), (0, 0, 0)), (b"FULL", text("Weight of Gold")),
            (b"ETYP", numbers("I", raw(EITHER_HAND))), (b"DESC", text("")),
            (b"SPIT", numbers("IIIfIIffI", 0, FIXED_COST | NO_RESISTANCE | NO_ABSORBING, 0, 0, FIRE_AND_FORGET, ITSELF,
                              0, 0, 0)), *effects])
