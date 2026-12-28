"""Rooms at the Bannered Mare and the Bee and Barb with the price of the day, for as long as there are any.

The stock game keeps the only bed for rent of each inn for the player, at ten coins. The land knows better. Every
evening carters, foreign crews and people without a home take rooms, each gives a tenth of their coin at most, and the
price follows how full the house was. SILodging.psc shows that:

    A room free       The keeper's sentence names the price of the next one. The stock script does the rest
    None left         It says so, and the keeper cannot help. Somebody lies in the very bed for rent
    They wake up      and sell the bed for what the land's last guest wants, about twice the price
    A full house      also has people for whom no bed is left. They sit in the hall on their bedrolls until eleven, then
                      they lie down there. One of them stands for two parties

Two records of the stock game change, for every inn at once: RoomCost loses the flag that no script may set it, and
RentRoomTopic has one more answer. At all other inns the script leaves ten coins and a free room, as before. No keeper
leaves the faction JobRentRoomFaction and RentRoomScript stays, so quests that need either go on. Beds that quests use
(09F255 in the Mare, those of the Civil War) are never touched, and while the quest A Dying Wish of the Creation Club
holds beds for rent, both inns are as in the stock game.

The six people come over the gap that nobody can walk like the guests, with an SIUsher of their own. It also sees to
those who lose the way to a bed or a seat before the eyes of the player. Each has a place in KITS: a bedroll, a seat
on it and a sack beside it. The walk map of the stock game knows nothing of them, and people take the shortest way
without a look at the floor. So all lie beside the ways that everybody goes: from door to door, to the stairs and to
the counter. A sack bars the way like a table, so a box cuts it out of the walk map. All of this comes and goes with
the bedroll, which lies there only when somebody needs it.

    lodging = Lodging(builder)  # Learns the names. The land has to be part of the same plugin
    builder.build()
    lodging.add()
"""

from collections import namedtuple
from math import radians

from integration import esp, guests, land
from integration.branch_plugin import CAN_OWN
from integration.esp import Alias, Form, Script, bounds, model, numbers, text
from integration.law import RESPAWNS
from integration.people import AUTO_STATS, BODY, FACE, SEX, borrows_face, package_fields
from integration.talk import FLAGS, answer_fields, branch_fields, topic_fields


SCRIPTS = ("SILodging", "SILodgingPlayer", "SILodgingAnswer")

# Each inn: its room, the bed for rent, who lets it (the person and the one placed there), a spot beside the bed, its
# street door, a mark before the gate of the town, and who hears of crimes there and belongs to the town
Inn = namedtuple("Inn", "name town room bed keeper placed beside door gate crime citizens")
INNS = (
    Inn("Mare", "Whiterun", "01605E", "0616CA", "013BA3", "01A66E", (-176, 268, 322), "01A6F4", "0E732C", "0267EA",
        "028172"),
    Inn("Bee", "Riften", "016BDF", "044361", "013365", "019DC8", (499, -115, 321), "042279", "0E732E", "02816B",
        "028186"))

# Where they lie: the middle of the bedroll, on the floor, the way to its head, the way somebody on it looks, and the
# sack: its middle, how it is turned and how large it is. The first of each inn is for the lodger who has sold the bed,
# with neither seat nor sack
Kit = namedtuple("Kit", "at heading looks sack")
KITS = (
    Kit((-21, -1012, 69), 0, 0, None), Kit((75, -830, 69), 0, 300, (63, -950, 0, 1)),
    Kit((118, 323, 70), 90, 270, (8, 331, 90, 0.6)),  # Behind the low table
    Kit((-262, 67, 65), 270, 0, None),  # Above the cellar
    Kit((420, -434, 65), 0, 0, (356, -506, 10, 1)), Kit((337, -694, 65), 270, 60, (301, -621, 90, 1)))  # The kitchen
ROLL, WIDE, LONG, THICK = "036ED3", 42, 89, 12  # Bedroll01. Half its width, half its length, and what one steps over
SACK = 22, 30, 28  # Half its size

# Who they are, in the order of KITS. The game rolls one of the faces for each life. No face is twice at an inn, not
# even among its guests, so those of the Mare come from the Bee's list and the other way round
Person = namedtuple("Person", "called faces outfit")
PEOPLE = (
    Person("Carter", ("109A7E", "105562"), "0330B9"), Person("Newcomer", ("074F78", "103512"), "09593C"),
    Person("Drover", ("1034FF", "106118"), "02D75E"),
    Person("Carter", ("1051FB", "1034F5"), "0330B9"), Person("Newcomer", ("074F8D", "0F84A3"), "01DC10"),
    Person("Drover", ("1034FB", "1065EF"), "0DAB76"))
EACH = len(PEOPLE) // len(INNS)

# When. The books of the land close twelve minutes after seven in the evening
BEDTIME, UP = 20, 7  # Whoever has a room goes up to bed at once
COME, LIE = 20, 23  # The others sit there first

# Of the stock game
ROOM_COST, CONSTANT, TOPIC, RENTED = 0x09CC98, 0x40, 0x09CC92, 0x09CC93  # The last is the first answer of the topic
STOCK_ANSWERS = 4
RENTS = "09CC97"  # JobRentRoomFaction
TELLERS = "013EB3", "045486", "032926"  # DialogueGeneric, DialogueRiverwood_Revised and MQ106 name RoomCost
HELPLESS, SURE, NO = 0x0DBA24, 0x0E0CC2, 0x0E0CC4  # Recorded lines. Every voice of a grown person has them
LET = 76  # The actor value Variable09 of a keeper: 1 while the player has the room
CITIZEN, OUT_OF_EVENTS, UNSEEN, ARRIVAL, TILE = "01326B", "0ABDAE", "00003B", "000034", "061737"
SITS = "0C4EFD"  # SitCrossLeggedMarker
WANTED = {"RoomCost": (ROOM_COST, b"GLOB"), "RentRoomTopic": (TOPIC, b"DIAL"),
          **{inn.room: (int(inn.room, 16), b"CELL") for inn in INNS},
          **{face: (int(face, 16), b"NPC_") for person in PEOPLE for face in person.faces}}

# 1F00 to 1FFF belong to the lodging: what there is once, then 1F20 to 1F3F for the Mare and 1F40 to 1F5F for the Bee
IDS = {"SILodgingQuest": 0x1F00, "SILodgers": 0x1F01, "SILodgersRest": 0x1F02, "LodgersRestMark": 0x1F03,
       "SIPorterQuest": 0x1F04, "SILodgingTalk": 0x1F05, "SILodgingBed": 0x1F06, "SILodgingSells": 0x1F07,
       "LodgingYes": 0x1F08, "LodgingNo": 0x1F09, "LodgingNone": 0x1F0A, "SIRoomsLeft": 0x1F0B, "SILodgerHere": 0x1F0C,
       "SIBedCost": 0x1F0D, "SIBundle": 0x1F0E, "LodgersFloor1": 0x1F14, "LodgersFloor2": 0x1F15}
OWN = ("BesideTheBed", "SILodgerSleeps", "SILodgerLies", "SIStrangerLeaves", "SIStrangerSits1", "SIStrangerSits2",
       "SIStrangerLies1", "SIStrangerLies2", "Roll0", "Roll1", "Roll2", "Seat1", "Seat2", "Sack1", "Sack2", None,
       "SIStranger0", "SIStranger1", "SIStranger2", "SIStrangerFaces0", "SIStrangerFaces1", "SIStrangerFaces2",
       "Stranger0", "Stranger1", "Stranger2", None, "SIRoomTaken", "SIWithoutRoom", "Cut1", "Cut2")
FIRST, BLOCK = 0x1F20, 0x20


def names():
    """Everything that another plan or a script can name, with its number."""
    return {**IDS, **{f"{name}{inn.name}": FIRST + BLOCK * t + i for t, inn in enumerate(INNS)
                      for i, name in enumerate(OWN) if name}}


class Lodging:
    """The rooms as a part of the assembly. branch_plugin.stock() has to read WANTED for it."""

    def __init__(self, builder):
        self.builder, self.plugin, self.raw = builder, builder.plugin, builder.raw
        self.numbers = names()
        builder.learn([{"name": name, "id": f"{number:X}"} for name, number in self.numbers.items()])

    def add(self):
        plugin, builder = self.plugin, self.builder
        plugin.add(b"FACT", IDS["SILodgers"], "SILodgers", [
            (b"DATA", numbers("I", CAN_OWN)), (b"CRVA", b"\1\1" + bytes(18)), (b"VENV", bytes(12))])
        for name, value in (("SIRoomsLeft", 1), ("SILodgerHere", 0), ("SIBedCost", 0)):
            builder.figure(name, f"{IDS[name]:X}", value)
        plugin.add(b"STAT", IDS["SIBundle"], "SIBundle", [
            bounds((-20, -27, -28), (20, 30, 42)), model(r"Clutter\Containers\MiscSackLarge.nif"),
            (b"DNAM", numbers("fII", 90, 0, 0))])
        cost = self.stock_records()
        self.rest()
        for t, inn in enumerate(INNS):
            for name in ("SIRoomTaken", "SIWithoutRoom"):
                builder.figure(name + inn.name, f"{self.numbers[name + inn.name]:X}")
            if self.raw(inn.room) not in plugin.cells:  # Another part of the mod may have opened it
                plugin.open(builder.stock[inn.room])
            self.kits(inn, KITS[EACH * t:EACH * (t + 1)])
            self.packages(inn)
            for i, person in enumerate(PEOPLE[EACH * t:EACH * (t + 1)]):
                self.person(t, inn, i, *person)
        self.sale()
        self.quests(cost)

    def stock_records(self):
        """The price can change, and the player's list has one more answer. Returns the number of the price."""
        plugin, stock = self.plugin, self.builder.stock
        cost = plugin.override(stock["RoomCost"])
        plugin.records[cost].flags &= ~CONSTANT
        says = {b"EDID": text("RentRoomTopic"), b"FULL": text("I'd like to rent a room. (<Global=RoomCost> gold)")}
        topic = plugin.override(stock["RentRoomTopic"], fields=[
            (tag, says.get(tag, rows[0])) for tag, rows in stock["RentRoomTopic"].fields.items()])
        plugin.answers[topic] = []
        none = plugin.answer(topic, IDS["LodgingNone"], answer_fields(
            shares=plugin.ref(f"Skyrim.esm:{HELPLESS:08X}"), says="I'd like to rent a room. (none left tonight)",
            conditions=self.builder.conditions([
                ["GetInFaction", RENTS, "==", 1], ["GetActorValue", LET, "==", 0],
                ["GetGlobalValue", "SIRoomsLeft", "<=", 0]])), **self.tells(0))
        # It follows the answer for whoever has the room already. The four of the stock game stay where they are
        plugin.records[none].fields = [
            (tag, numbers("I", plugin.ref(f"Skyrim.esm:{RENTED:08X}")) if tag == b"PNAM" else payload)
            for tag, payload in plugin.records[none].fields]
        plugin.records[topic].fields[-1] = b"TIFC", numbers("I", STOCK_ANSWERS + 1)
        return cost

    def tells(self, what):
        """What an answer does."""
        return self.builder.attach({"SILodgingAnswer": dict(Lodging="SILodgingQuest", What=what)},
                                   begin="SILodgingAnswer.Fragment_0")

    def rest(self):
        """The closed room in which they are by day. Nobody ever loads it."""
        room = self.plugin.interior(IDS["SILodgersRest"], "SILodgersRest", fields=[
            *esp.room(), self.builder.link(b"XEZN", "NeverResets")])
        for i in (0, 1):
            self.plugin.place(room, IDS[f"LodgersFloor{i + 1}"], self.raw(TILE), (256 * i - 128, 0, 0))
        self.plugin.place(room, IDS["LodgersRestMark"], self.raw(ARRIVAL), (0, 0, 8), persistent=True)

    def kits(self, inn, kits):
        """Bedrolls, seats and sacks. All are gone until a script shows the bedroll, also the boxes around the sacks."""
        room, ours = self.raw(inn.room), [esp.owner(self.raw("SILodgers"))]
        self.plugin.place(room, self.numbers[f"BesideTheBed{inn.name}"], self.raw(UNSEEN), inn.beside, persistent=True)
        for i, kit in enumerate(kits):
            roll = self.plugin.place(room, self.numbers[f"Roll{i}{inn.name}"], self.raw(ROLL), kit.at,
                                     (0, 0, radians(kit.heading)), persistent=True, extra=ours,
                                     flags=esp.DISABLED_FLAG)
            follows = b"XESP", numbers("II", roll, 0)
            if i:
                x, y, z = kit.at
                self.plugin.place(room, self.numbers[f"Seat{i}{inn.name}"], self.raw(SITS), (x, y, z + THICK),
                                  (0, 0, radians(kit.looks)), persistent=True, extra=[*ours, follows])
                east, north, turn, size = kit.sack
                half = [size * part for part in SACK]
                self.plugin.place(room, self.numbers[f"Sack{i}{inn.name}"], self.raw("SIBundle"),
                                  (east, north, z + half[2]), (0, 0, radians(turn)), persistent=True,
                                  scale=None if size == 1 else size, extra=[follows])
                self.plugin.place(room, self.numbers[f"Cut{i}{inn.name}"], self.raw(guests.BOX),
                                  (east, north, z + guests.RAISED), (0, 0, radians(turn)), persistent=True, extra=[
                                      (b"XPRM", numbers("3f3ffI", *half[:2], guests.TALL, 1, 1, 0, 0.15, 1)),
                                      (b"XTRI", numbers("I", guests.CUTS)), follows])

    def packages(self, inn):
        """Two packages of the lodger, two of each stranger without a bed, and one that leads out of town."""
        def pack(name, template, values, start=None, end=None, **when):
            when = {key: [[*ask]] for key, ask in when.items()}
            hours, flags = 0 if start is None else (end - start) % 24, ("unarmed",) if template == "Sleep" else ()
            self.plugin.add(b"PACK", self.numbers[name + inn.name], name + inn.name, package_fields(
                template, values, start, hours, self.builder.conditions(when.get("only", ())), "fast walk", flags))

        def bed(form):
            return {"place": ["near", self.raw(form), 120], "beds": ["the", self.raw(form)], "lock": 0, "warn": 0}

        taken, without = f"SIRoomTaken{inn.name}", f"SIWithoutRoom{inn.name}"
        pack("SILodgerSleeps", "Sleep", bed(inn.bed), BEDTIME, UP, only=("GetGlobalValue", taken, "==", 1))
        pack("SILodgerLies", "Sleep", bed(f"Roll0{inn.name}"), BEDTIME, UP, only=("GetGlobalValue", taken, "==", 2))
        for i in range(1, EACH):
            there = "GetGlobalValue", without, ">=", i
            pack(f"SIStrangerSits{i}", "SitTarget", {"seat": ["the", self.raw(f"Seat{i}{inn.name}")]}, COME, LIE,
                 only=there)
            pack(f"SIStrangerLies{i}", "Sleep", bed(f"Roll{i}{inn.name}"), LIE, UP, only=there)
        pack("SIStrangerLeaves", "Travel", {"place": ["near", self.raw(inn.gate), 200]})

    def person(self, t, inn, i, called, faces, outfit):
        """Somebody without a name, who can die and whose place another one takes a week later. As in guests.py."""
        name, link, raw = f"{i}{inn.name}", self.builder.link, self.raw
        donors = [self.builder.stock[face] for face in faces]
        for face, donor in zip(faces, donors):  # The game would show a black face, a mute, or leave a treasure
            if borrows_face(donor.fields) or b"VTCK" not in donor.fields or b"INAM" in donor.fields:
                raise ValueError(f"{called} of the {inn.name} cannot have the face {face}. Its owner borrows it, has "
                                 "no voice or leaves loot")
        rolled = self.plugin.add(b"LVLN", self.numbers[f"SIStrangerFaces{name}"], f"SIStrangerFaces{name}", [
            (b"OBND", bytes(12)), (b"LVLD", b"\0"), (b"LVLF", b"\0"), (b"LLCT", numbers("B", len(faces))),
            *((b"LVLO", numbers("H2xIH2x", 1, raw(face), 1)) for face in faces)])
        first = donors[0].fields  # The game replaces what follows from it by what the face of this life brings along
        sex = int.from_bytes(first[b"ACBS"][0][:4], "little") & SEX
        race, voice = (self.plugin.ref(donors[0].ref(int.from_bytes(first[tag][0], "little")))
                       for tag in (b"RNAM", b"VTCK"))
        does = [f"SIStrangerSits{i}", f"SIStrangerLies{i}"] if i else ["SILodgerSleeps", "SILodgerLies"]
        member = (inn.crime, 0), (inn.citizens, 0), (OUT_OF_EVENTS, 0), ("SILodgers", int(i == 0))
        person = self.plugin.add(b"NPC_", self.numbers[f"SIStranger{name}"], f"SIStranger{name}", [
            (b"OBND", BODY), (b"ACBS", numbers("IhhHHHHhHhH", AUTO_STATS | RESPAWNS | sex, 0, 0, 4, 0, 0, 100, 35,
                                               FACE, 0, 0)),
            *((b"SNAM", numbers("Ib3x", raw(guild), rank)) for guild, rank in member),
            (b"VTCK", numbers("I", voice)), (b"TPLT", numbers("I", rolled)), (b"RNAM", numbers("I", race)),
            (b"AIDT", numbers("6B14x", 0, 2, 50, 3, 0, 1)),
            *(link(b"PKID", f"{package}{inn.name}") for package in (*does, "SIStrangerLeaves")),
            link(b"CNAM", CITIZEN), (b"FULL", text(called)), (b"DATA", b""),
            (b"DNAM", bytes([15] * 18 + [0] * 18) + numbers("4HfB3x", 50, 50, 50, 0, 0, 1)), (b"NAM5", b"\xff\0"),
            (b"NAM6", first[b"NAM6"][0]), (b"NAM7", first[b"NAM7"][0]), (b"NAM8", numbers("I", 1)),
            link(b"DOFT", outfit), link(b"CRIF", inn.crime), (b"QNAM", bytes(12))])
        self.plugin.place(raw("SILodgersRest"), self.numbers[f"Stranger{name}"], person, (
            140 * i - 140, 60 - 120 * t, 2), (0, 0, 0), kind=b"ACHR", persistent=True)

    def sale(self):
        """What a lodger can be asked. Only recorded lines, and only where the bed is theirs to give."""
        plugin, conditions = self.plugin, self.builder.conditions
        line = {name: plugin.ref(f"Skyrim.esm:{number:08X}") for name, number in (("sure", SURE), ("no", NO))}
        quest, branch, topic = (self.raw(name) for name in ("SILodgingTalk", "SILodgingBed", "SILodgingSells"))
        voices = sorted({plugin.ref(donor.ref(int.from_bytes(donor.fields[b"VTCK"][0], "little")))
                         for person in PEOPLE[::EACH] for donor in map(self.builder.stock.get, person.faces)})
        plugin.quest(IDS["SILodgingTalk"], "SILodgingTalk", start=True, once=True, priority=40,
                     shows=[self.raw("SIBedCost")], conditions=conditions([
                         ["GetFactionRank", "SILodgers", "==", 1], ["GetGlobalValue", "SILodgerHere", "==", 1],
                         [["GetIsVoiceType", voice, "==", 1] for voice in voices]]))
        plugin.add(b"DLBR", IDS["SILodgingBed"], "SILodgingBed", branch_fields(quest, topic))
        plugin.topic(IDS["SILodgingSells"], "SILodgingSells", topic_fields(
            quest, branch, "Would you give me your bed? (<Global=SIBedCost> gold)", priority=60))
        plugin.answer(topic, IDS["LodgingYes"], answer_fields(shares=line["sure"], conditions=conditions([
            ["GetItemCount", "Gold", ">=", "SIBedCost", "Player"]])), **self.tells(1), flags=FLAGS["goodbye"])
        plugin.answer(topic, IDS["LodgingNo"], answer_fields(shares=line["no"]))

    def quests(self, cost):
        def each(*parts):
            return [f"{part}{inn.name}" for inn in INNS for part in parts]

        people = each("Stranger0", "Stranger1", "Stranger2")
        script = self.builder.script(
            "SILodging", Books="SIFabricBooks", Porter="SIPorterQuest",
            Towns=[land.TOWNS[inn.town] for inn in INNS], Beds=[inn.bed for inn in INNS],
            Keepers=[inn.keeper for inn in INNS], Taken=each("SIRoomTaken"), Without=each("SIWithoutRoom"),
            People=people, Kits=each("Roll0", "Roll1", "Roll2"), Guild="SILodgers", RoomCost=cost, Left="SIRoomsLeft",
            Here="SILodgerHere", BedCost="SIBedCost", Tellers=[*TELLERS, "SILodgingTalk"], Gold="Gold")
        player = Script("SILodgingPlayer", dict(Lodging=Form(self.raw("SILodgingQuest")), Gold=Form(self.raw("Gold"))))
        self.plugin.quest(IDS["SILodgingQuest"], "SILodgingQuest", start=True, once=True, scripts=[script], aliases=[
            Alias(0, "Player", self.raw("Player"), (player,))])
        self.plugin.quest(IDS["SIPorterQuest"], "SIPorterQuest", start=True, once=True, scripts=[self.builder.script(
            "SIUsher", People=people, Places=each("BesideTheBed", "Seat1", "Seat2"),
            Doors=[inn.gate for inn in INNS for _ in range(EACH)], Gates=[inn.gate for inn in INNS],
            Inns=[inn.door for inn in INNS], Wilds="00003C", Lodge="LodgersRestMark", Homes=each("SIStrangerLeaves"),
            Evenings=each("SILodgerSleeps", "SILodgerLies", "SIStrangerSits1", "SIStrangerSits2", "SIStrangerLies1",
                          "SIStrangerLies2"))])
