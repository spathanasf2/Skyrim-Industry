"""Guests without a name for the Bannered Mare and the Bee and Barb, who come when their homes have coin for a mug.

Nineteen people belong to each inn. Nobody tells them why they go out, and nobody says why the room is full.

At the Mare the pocket decides. Each guest stands for homes of Whiterun, for the same ones as long as these live there.
Every evening SIPockets.psc puts the coin into the pocket that the books say those homes leave at the inn. The package for
the evening only asks whether it buys a mug. With each full hour a mug goes into the till, and whoever has nothing left
gets up and goes home. So a stolen purse empties a seat, and a gift fills one. The hands of the farms in lines, where
people come for their pay in person, have a face each. Somebody who knows them sees who was not paid.

At the Bee and Barb each has a rank in the faction SIGuests, and the package compares it with one global of the land, the
number of homes that sit at the inn tonight. So with 5 there come five, with 17 eleven and with 34 all. Above six one
guest stands for about two homes.

inns.json has both inns, and lines. The keys of an inn:

room       the inn
furniture  stands there for good, and only the guests sit on it. With four guests the long table is still empty. open
           says of a bench that it stands in the open, where people have to walk around it as around a table
crime      hears of crimes against these guests. citizens are the town's people
door       its stock door to the street. While that is locked nobody goes there
gate       a stock mark outside the gate of the town. Every other guest comes from there, the rest from house
house      a stock room of the town. behind is the place inside its door
guests     in the order of ranks. does says whether somebody sits near that place or stands there with a mug. faces
           are borrowed, and the game rolls one of them for each life

Whoever sits takes any free seat of the furniture within SEARCH of the own place. So each place reaches seats enough for
everybody who could be there first. In the Mare those are only our own, because nine people of the stock game and the
four of the mine need the others. Whoever finds no way to a seat stands with a mug like others, for as long as
SIUsher.psc says so. Nor does the way to a place from any door lead across a table, because a box cuts each
out of the walk map. So nothing of ours may stand at the foot of the stairs or in a doorway. The first bench of the Mare
was a table until it turned out that nobody could pass it on the way up to the room for rent.

By day they stand in a closed room that nobody can enter. SIUsher.psc carries them from there to a door and back. The
rest of the way they walk.

    guests = Guests(builder, plan)  # Learns the names
    builder.build()
    guests.add()  # The land has to be part of the same plugin
"""

from math import cos, radians, sin

from integration import esp, land
from integration.branch_plugin import NO_RESPAWN
from integration.esp import ANYHOW, Alias, Script, numbers, text
from integration.law import RESPAWNS
from integration.people import AUTO_STATS, BODY, FACE, SEX, borrows_face, package_fields


SCRIPTS = ("SIUsher", "SIPockets", "SIGuest")
# 1D00 to 1DFF belong to the guests. number() has the numbers of each inn
IDS = {"SIUsherQuest": 0x1D00, "SIGuests": 0x1D01, "SIGuestLodge": 0x1D02, "GuestLodgeMark": 0x1D03,
       "SIPocketsQuest": 0x1DE0, "SIMug": 0x1DE1, "GuestTill": 0x1DE2}
FIRST = {"way": (0x1D04, 4), "house": (0x1D0C, 1), "floor": (0x1D10, 9), "furniture": (0x1D20, 8),
         "cut": (0x1D30, 8)}
SEATS, SORTS = 20, ("person", "faces", "guest", "place")  # From 1D40 on, twenty of each sort for each inn
WAYS = "SIGuestSits", "SIGuestStands", "SIToTheGate", "SIToTheHouse"
OPENS, HOURS = 20, 4  # The books of the land close at seven, and people whom nobody sees choose at full hours
# How far from their places people look for a seat, and how far those with a mug stroll. Seen in the running game. The
# middle of the furniture counts there, not the seat
SEARCH, STROLL = 150, 130
# How many can sit there, then half the width, the front and the back edge, and whether it is a table. Measured on the
# shapes at which people stop
FURNITURE = {"0B0104": (6, 107, -95, 95, True), "0B0105": (3, 107, -52, 95, True), "02E6CF": (3, 84, -16, 16, False)}
# An invisible box on the layer that cuts it out of the walk map. The stock game has 441 of them, five around tables of
# this sort. Its height and that of its middle are the same as there
BOX, CUTS, TALL, RAISED = "000021", 49, 54, 44
PURSES = "Mare"  # The inn where the pocket decides. At the other one ranks do
HAND = "Farmhand"  # So those are called of whom each can stand for a single hand of a farm
HOMES = 240  # In the land, all towns together
SEEKS = ["GetActorValue", 74, "==", 0]  # Variable07. SIUsher.psc sets it to 1 for whoever has found no way to a seat
CITIZEN = "01326B"  # A class
OUT_OF_EVENTS = "0ABDAE"  # Whoever is in this stock faction gets no part in a random event
UNSEEN, STANDING = "00003B", "097539"  # A mark, and one at which people stand and drink
TILE, ARRIVAL = "061737", "000034"  # Of the closed room


def wanted(plan):
    """What branch_plugin.stock() has to read for a plan."""
    faces = {face for inn in plan["inns"] for guest in inn["guests"] for face in guest["faces"]}
    rooms = {inn[key] for inn in plan["inns"] for key in ("room", "house")}
    return {**{face: (int(face, 16), b"NPC_") for face in faces}, **{room: (int(room, 16), b"CELL") for room in rooms}}


def number(sort, inn, i=0):
    """The number of something in our plugin. inn is the place of the inn in the plan, and i that in the list."""
    if sort in SORTS:
        first, many = 0x1D40 + SEATS * (len(SORTS) * inn + SORTS.index(sort)), SEATS
        return first + i
    first, many = FIRST[sort]
    if i >= many:
        raise ValueError(f"there are no numbers for more than {many} of the sort {sort}")
    return first + many * inn + i


def cuts(row):
    """Whether a box cuts this piece of furniture out of the walk map."""
    return FURNITURE[row["form"]][-1] or row.get("open", False)


def within(row, x, y, more=0):
    """Whether a place lies in a piece of furniture, or no farther than more from it."""
    turn, (_, half, front, back, _) = radians(row["heading"]), FURNITURE[row["form"]]
    east, north = x - row["at"][0], y - row["at"][1]
    return abs(east * cos(turn) - north * sin(turn)) <= half + more and (
        front - more <= east * sin(turn) + north * cos(turn) <= back + more)


def names(plan):
    """Everything that a plan or a script can name, with its number."""
    found = {**IDS, **{f"GuestFloor{i + 1}": number("floor", 0, i) for i in range(FIRST["floor"][1])}}
    for t, inn in enumerate(plan["inns"]):
        if len(inn["guests"]) != len(plan["ranks"]) or len(inn["guests"]) > SEATS:
            raise ValueError(f"{inn['name']} needs a guest for each rank, and at most {SEATS}")
        found.update((f"{way}{inn['name']}", number("way", t, i)) for i, way in enumerate(WAYS))
        found[f"BehindTheDoor{inn['name']}"] = number("house", t)
        for i, row in enumerate(inn["furniture"]):
            found[f"GuestFurniture{inn['name']}{i + 1}"] = number("furniture", t, i)
            if cuts(row):
                found[f"GuestCut{inn['name']}{i + 1}"] = number("cut", t, i)
        for i in range(len(inn["guests"])):
            found.update((f"{sort.title()}{inn['name']}{i + 1:02}", number(sort, t, i)) for sort in ("guest", "place"))
    return found


class Guests:
    """Adds the guests to the plugin of a branch_plugin.Builder."""

    def __init__(self, builder, plan):
        self.builder, self.plugin, self.raw, self.plan = builder, builder.plugin, builder.raw, plan
        builder.learn([{"name": name, "id": f"{form:X}"} for name, form in names(plan).items()])

    def add(self):
        self.plugin.add(b"FACT", IDS["SIGuests"], "SIGuests", [
            (b"DATA", bytes(4)), (b"CRVA", b"\1\1" + bytes(18)), (b"VENV", bytes(12))])
        self.lodge()
        for t, inn in enumerate(self.plan["inns"]):
            for room in (inn["room"], inn["house"]):  # Another part of the mod may have opened it
                if self.raw(room) not in self.plugin.cells:
                    self.plugin.open(self.builder.stock[room])
            self.furniture(t, inn)
            self.ways(t, inn)
            for i, (rank, guest) in enumerate(zip(self.plan["ranks"], inn["guests"])):
                self.guest(t, inn, i, rank, **guest)
        self.usher()
        self.pockets()

    def lodge(self):
        """The closed room. Nobody ever loads it, so nothing there is reset either."""
        room = self.plugin.interior(IDS["SIGuestLodge"], "SIGuestLodge", fields=[
            *esp.room(), self.builder.link(b"XEZN", "NeverResets")])
        for i in range(FIRST["floor"][1]):
            self.plugin.place(room, number("floor", 0, i), self.raw(TILE), (256 * (i % 3 - 1), 256 * (i // 3 - 1), 0))
        self.plugin.place(room, IDS["GuestLodgeMark"], self.raw(ARRIVAL), (0, 0, 8), persistent=True)

    def furniture(self, t, inn):
        """It belongs to the guests, so nobody else sits down there. The walk map of the stock game knows nothing of it.
        Without the box people would take the short way over the table."""
        room = self.raw(inn["room"])
        for i, row in enumerate(inn["furniture"]):
            (x, y, z), turn = row["at"], radians(row["heading"])
            self.plugin.place(room, number("furniture", t, i), self.raw(row["form"]), (x, y, z), (0, 0, turn),
                              persistent=True, extra=[esp.owner(self.raw("SIGuests"))])
            _, half, front, back, _ = FURNITURE[row["form"]]
            if cuts(row):
                off = (front + back) / 2
                self.plugin.place(
                    room, number("cut", t, i), self.raw(BOX), (x + off * sin(turn), y + off * cos(turn), z + RAISED),
                    (0, 0, turn), persistent=True, extra=[
                        (b"XPRM", numbers("3f3ffI", half, (back - front) / 2, TALL, 1, 1, 0, 0.15, 1)),
                        (b"XTRI", numbers("I", CUTS))])

    def ways(self, t, inn):
        """Two packages that lead to the inn, for all who sit and all who stand, and two that lead home."""
        name = inn["name"]
        self.plugin.place(self.raw(inn["house"]), number("house", t), self.raw(UNSEEN), inn["behind"], persistent=True)
        asks = (["GetItemCount", "Gold", ">=", "SIMug"] if name == PURSES else
                ["GetFactionRank", "SIGuests", "<=", land.NAMED(inn["town"], "Inn")])
        seat, mug = (self.builder.conditions(rows) for rows in ([asks, SEEKS], [asks]))
        evening = dict(start=OPENS, hours=HOURS, speed="fast walk")
        near = {"gate": ["near", self.raw(inn["gate"]), 200], "house": ["near", self.raw(f"BehindTheDoor{name}"), 100]}
        for i, fields in enumerate((  # None of them opens or closes a door
                package_fields("Eat", {"place": ["near_link", SEARCH], "unlock": 0}, conditions=seat, **evening),
                package_fields("Sandbox", {"place": ["near_link", STROLL], "sleep": 0, "sit": 0}, conditions=mug,
                               **evening),
                package_fields("Travel", {"place": near["gate"]}), package_fields("Travel", {"place": near["house"]}))):
            self.plugin.add(b"PACK", number("way", t, i), f"{WAYS[i]}{name}", fields)

    def guest(self, t, inn, i, rank, called, faces, outfit, does, at, heading):
        """Somebody without a name, who can die and whose place another one takes a week later."""
        name, link, raw = f"{inn['name']}{i + 1:02}", self.builder.link, self.raw
        donors = [self.builder.stock[face] for face in faces]
        for face, donor in zip(faces, donors):  # The game would show a black face, a mute, or leave a treasure
            if borrows_face(donor.fields) or b"VTCK" not in donor.fields or b"INAM" in donor.fields:
                raise ValueError(
                    f"{name} cannot have the face {face}. Its owner borrows it, has no voice or leaves loot")
        if does not in ("sits", "stands"):
            raise ValueError(f"{name} sits or stands, but {does}?")
        faces = self.plugin.add(b"LVLN", number("faces", t, i), f"SIFaces{name}", [
            (b"OBND", bytes(12)), (b"LVLD", b"\0"), (b"LVLF", b"\0"), (b"LLCT", numbers("B", len(faces))),
            *((b"LVLO", numbers("H2xIH2x", 1, raw(face), 1)) for face in faces)])
        first = donors[0].fields  # The game replaces what follows from it by what the face of this life brings along
        sex = int.from_bytes(first[b"ACBS"][0][:4], "little") & SEX
        race, voice = (self.plugin.ref(donors[0].ref(int.from_bytes(first[tag][0], "little")))
                       for tag in (b"RNAM", b"VTCK"))
        member = (inn["crime"], 0), (inn["citizens"], 0), (OUT_OF_EVENTS, 0), ("SIGuests", rank)
        ways = [f"{way}{inn['name']}" for way in (*WAYS[does == "stands":2], WAYS[2 + i % 2])]
        person = self.plugin.add(b"NPC_", number("person", t, i), f"SIGuest{name}", [
            (b"OBND", BODY), (b"ACBS", numbers("IhhHHHHhHhH", AUTO_STATS | RESPAWNS | sex, 0, 0, 4, 0, 0, 100, 35,
                                               FACE, 0, 0)),
            *((b"SNAM", numbers("Ib3x", raw(guild), place)) for guild, place in member),
            (b"VTCK", numbers("I", voice)), (b"TPLT", numbers("I", faces)), (b"RNAM", numbers("I", race)),
            (b"AIDT", numbers("6B14x", 0, 2, 50, 3, 0, 1)), *(link(b"PKID", way) for way in ways),
            link(b"CNAM", CITIZEN), (b"FULL", text(called)), (b"DATA", b""),
            (b"DNAM", bytes([15] * 18 + [0] * 18) + numbers("4HfB3x", 50, 50, 50, 0, 0, 1)), (b"NAM5", b"\xff\0"),
            (b"NAM6", first[b"NAM6"][0]), (b"NAM7", first[b"NAM7"][0]), (b"NAM8", numbers("I", 1)),
            link(b"DOFT", outfit), link(b"CRIF", inn["crime"]), (b"QNAM", bytes(12))])
        x, y, z = at
        place = self.plugin.place(  # Nobody else leans or drinks there
            raw(inn["room"]), number("place", t, i), raw(STANDING if does == "stands" else UNSEEN), (x, y, z + 6),
            (0, 0, radians(heading)), persistent=True, extra=[esp.owner(raw("SIGuests"))] if does == "stands" else [])
        side, second = 1 - 2 * t, i > 9  # Four rows in the closed room, those of each inn face the middle
        self.plugin.place(
            raw("SIGuestLodge"), number("guest", t, i), person,
            ((i % 10 - 4.5 + second / 2) * 54, side * (190 + 75 * second), 2), (0, 0, radians(90 + 90 * side)),
            kind=b"ACHR", persistent=True, extra=[(b"XLKR", numbers("II", 0, place))])

    def usher(self):
        inns = [inn["name"] for inn in self.plan["inns"]]
        each = [f"{inn}{i + 1:02}" for inn in inns for i in range(len(self.plan["ranks"]))]
        gates = [inn["gate"] for inn in self.plan["inns"]]
        doors = [(inn["gate"], f"BehindTheDoor{inn['name']}")[i % 2] for inn in self.plan["inns"]
                 for i in range(len(self.plan["ranks"]))]
        self.plugin.quest(IDS["SIUsherQuest"], "SIUsherQuest", start=True, once=True, scripts=[self.builder.script(
            "SIUsher", People=[f"Guest{name}" for name in each], Places=[f"Place{name}" for name in each], Doors=doors,
            Gates=gates, Inns=[inn["door"] for inn in self.plan["inns"]], Wilds="00003C",
            Evenings=[f"{way}{inn}" for inn in inns for way in WAYS[:2]],
            Homes=[f"{way}{inn}" for inn in inns for way in WAYS[2:]], Lodge="GuestLodgeMark", Pockets="SIPocketsQuest")])

    def pockets(self):
        """The till stands where nobody comes. Each guest of the Mare has an alias that watches their pocket."""
        plugin, raw = self.builder.plugin, self.raw
        guests = next(inn["guests"] for inn in self.plan["inns"] if inn["name"] == PURSES)
        self.builder.figure("SIMug", f"{IDS['SIMug']:X}", 1, "s")
        plugin.place(raw("SIGuestLodge"), IDS["GuestTill"], raw("SIDesk"), (0, 0, 0), persistent=True, flags=NO_RESPAWN)
        script = self.builder.script(
            "SIPockets", Books="SIFabricBooks", Usher="SIUsherQuest", Gold="Gold", Mug="SIMug", Till="GuestTill",
            Seats=land.NAMED(self.plan["inns"][0]["town"], "Inn"), Lines=self.plan["lines"], Ranks=self.plan["ranks"],
            Hands=[i for i, guest in enumerate(guests) if guest["called"] == HAND], Face=[-1] * HOMES,
            Alone=[-1] * len(guests))
        watch = Script("SIGuest", {"Pockets": raw("SIPocketsQuest")})
        plugin.quest(IDS["SIPocketsQuest"], "SIPocketsQuest", start=True, once=True, scripts=[script], aliases=[
            Alias(i, f"Pocket{i + 1}", raw(f"Guest{PURSES}{i + 1:02}"), (watch,), ANYHOW) for i in range(len(guests))])
