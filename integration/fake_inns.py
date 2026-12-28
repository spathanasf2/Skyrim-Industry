"""What the simulated game has to know of beds that somebody owns and of rooms for rent. Importing this is enough.

    keepers = open_inns(world)       # Before the first script runs. {name in lodging.INNS: the person}
    talk = speak_to(game, keepers["Mare"])
    talk.offers                      # With the sentence about a room and its figure

The four stock answers of RentRoomTopic and RentRoomScript are played as their files say: conditions, coin, owner, the
value Variable09, and 24 hours. In place of leading the way the keeper is at the end of it at once: the stock package
leads to within 250 units of the bed, and people stop up to 70 before a goal. Hulda stood 304 and 313 units from it. The player hears of another
place whenever they come into another cell, which is right for inns, because each is a location of its own. Nobody here
knows whether somebody wakes, what stands in the way, and what the window of a bed looks like.

And of the way to an inn: with game.unseen = math.inf people whom nobody sees are at once where they want to be. So they
were in Skyrim on 27 December 2026. Eighteen guests were called to the Mare while the player waited there, half of them
from the gate, and all came in by its doors within nine seconds. So here they stop behind the door of the room in which
the player is, and walk on from there.

A fault of the same day, for tests that ask:

    person.jams = 1    # So many times the next way to a seat or a bed is lost. They stand where they are, the game still
                       # names the package for it, and nobody can ask them to go on. Another package sets them going, or
                       # MoveTo. Two whom SIUsher.psc sent aside have shown the first of these since. The second got
                       # somebody away from a fight, and the program ends a package in the same way for both
    game.loses = True  # That happens to every third guest with a seat when the player comes back to a room from only one
                       # other. In Skyrim it was three of twelve at most, on most evenings nobody, and only guests whom the
                       # usher had carried there in the meantime
"""

import math

from integration import fake_forms as ff, fake_game, lodging, rehearse, vm
from integration.fake_people import Actor, ActorBase, Faction
from integration.fake_talk import Ask, TopicInfo
from integration.vm import native


STOPS = 313
WISH = "ccKRTSSE001_zQuest"  # A Dying Wish. It holds both beds for rent while it runs
Location = next((kind for kind in rehearse.CLASSES if kind.__name__ == "Location"), None) or type(
    "Location", (ff.Form,), {"__doc__": "Where a place belongs. Only its name matters here."})


class Things:
    @native
    def SetActorOwner(self, game, owner: "ActorBase"):
        self.owner = owner

    @native
    def GetActorOwner(self, game) -> "ActorBase":
        return self.owner if isinstance(self.owner, ActorBase) else None

    @native
    def SetFactionOwner(self, game, owner: "Faction"):
        self.owner = owner

    @native
    def GetFactionOwner(self, game) -> "Faction":
        return self.owner if isinstance(self.owner, Faction) else None

    @native
    def GetHeadingAngle(self, game, other: "ObjectReference") -> "Float":
        way = math.degrees(math.atan2(other.position[0] - self.position[0], other.position[1] - self.position[1]))
        return (way - self.heading + 180) % 360 - 180


def refusing(real):
    """The program keeps the value of a constant global whatever a script says."""
    def sets(self, game, value):
        return None if self.constant else real(self, game, value)
    sets.__annotations__, sets.__name__ = real.__annotations__, real.__name__
    return native(sets)


@native
def atan(game, value: "Float") -> "Float":
    return math.degrees(math.atan(value))


for _name in ("SetActorOwner", "GetActorOwner", "SetFactionOwner", "GetFactionOwner", "GetHeadingAngle"):
    setattr(ff.ObjectReference, _name, vars(Things)[_name])
fake_game.Math.atan = staticmethod(atan)
if Location not in rehearse.CLASSES:
    rehearse.CLASSES = *rehearse.CLASSES, Location
for _name in ("SetValue", "SetValueInt", "set_Value"):
    setattr(ff.GlobalVariable, _name, refusing(getattr(ff.GlobalVariable, _name)))
ff.GlobalVariable.constant = False
_begin, _furnish = rehearse.World.__init__, rehearse.World._furnish
vm._spelling.cache_clear()
_arrive, _activate, _walk, _choose = Actor.arrive, ff.ObjectReference.Activate, Actor._walk, Actor._choose


def arrive(self, game, cell, position):
    """Whoever is moved to the very spot where they are begins anew at once."""
    if cell is self.cell and math.dist(position, self.position) < 1:
        self.told = True
    before, self.stands = self.cell, False
    _arrive(self, game, cell, position)
    if self is game.player and cell is not before:
        game.tell(self, "OnLocationChange", None, None)
        back, self.last = self.last is cell, before
        if back and getattr(game, "loses", False):
            for who in [who for who in game.living if isinstance(who, Actor) and who.base.rolled and who.cell is cell
                        and who.current and who.current.posture[0]][::3]:
                who.jams, who.told = 1, True


def walk(self, game, units):
    room = game.player.cell
    if units == math.inf and room and self.cell is not room and room.world is None:
        doors = [i for i, (cell, _) in enumerate(self.way) if cell is room]
        if doors:
            self.cell, self.position = self.way[doors[0]]
            del self.way[:doors[0] + 1]
            if self.way:
                return
    _walk(self, game, units)


def choose(self, game):
    """Whoever has lost the way to a seat or a bed stands there for as long as they have the same package."""
    before = self.current
    _choose(self, game)
    if self.current is not before:
        self.stands = False
    if self.jams and self.current and any(self.current.posture) and not self.stands:
        self.jams, self.stands = self.jams - 1, True
    if self.stands:
        self.way, self.arrived, self.seat = [], False, None


@native
def Activate(self, game, who: "ObjectReference", default_only: "Bool" = False) -> "Bool":
    """The player lies down only in a bed that nobody else owns or uses."""
    if self not in getattr(game, "rented", ()):
        return _activate(self, game, who, default_only)
    if self.owner is who.base and not self.IsFurnitureInUse(game):
        game.slept = getattr(game, "slept", 0) + 1
        return True
    return False


def begin(self, *args, **options):
    """The quests that name a room's price run from the start, but for MQ106. And the Creation Club may be there."""
    _begin(self, *args, **options)
    self.game.add(ff.Quest(WISH, running=False), 0xD63, "cckrtsse001_altar.esl")
    for number in lodging.TELLERS:
        if quest := self.forms.get(("skyrim.esm", int(number, 16))):
            quest.running = number != lodging.TELLERS[-1]


def furnish(self, record):
    _furnish(self, record)
    if record.kind == b"GLOB":
        self.form(record.id).constant = bool(record.flags & lodging.CONSTANT)


Actor.arrive, ff.ObjectReference.Activate, Actor._walk, Actor._choose = arrive, Activate, walk, choose
Actor.jams, Actor.stands = 0, False
Actor.last = None  # The room of the player before this one
rehearse.World.__init__, rehearse.World._furnish = begin, furnish


class Rent:
    """The timer of RentRoomScript."""

    def __init__(self, game, bed, keeper):
        self.at, self.bed, self.keeper = game.clocks["game"] + 24, bed, keeper

    def stops(self, game):
        yield "game", self.at

    def live(self, game):
        if game.clocks["game"] >= self.at:
            self.bed.owner = self.keeper.base
            self.keeper.values["variable09"] = 0.0
            game.living.remove(self)


class _Lets(dict):
    """Stands for the calls of "sure thing", and does what RentRoomScript does. It names everything itself, because a
    save copies all of this."""

    def __init__(self, game, beds, gold, cost):
        super().__init__()
        self.game, self.beds, self.gold, self.cost = game, beds, gold, cost

    def get(self, moment, default=None):
        if moment == lodging.esp.BEGIN:
            game = self.game
            keeper, player = game.talk.person, game.player
            bed = self.beds[keeper]
            bed.owner = player.base
            game.living.append(Rent(game, bed, keeper))
            game.move(self.gold, int(self.cost.value), player, None)
            keeper.values["variable09"] = 1.0
            keeper.position = tuple(a + b for a, b in zip(bed.position, (STOPS, 0, 0)))
        return None, None


def open_inns(world):
    """The stock game's part of renting a room at both inns. Returns the keepers by the name of the inn."""
    game, forms = world.game, world.forms
    def at(number):
        return forms["skyrim.esm", int(number, 16) if isinstance(number, str) else number]

    topic, cost, rents, gold = (at(number) for number in (lodging.TOPIC, lodging.ROOM_COST, lodging.RENTS, 0x0F))
    game.names["RoomCost"] = game.names.pop(cost.name)  # Or the sentence would not find it
    cost.name = "RoomCost"
    keepers = {inn.name: at(inn.placed) for inn in lodging.INNS}
    beds = {at(inn.placed): at(inn.bed) for inn in lodging.INNS}
    game.rented = list(beds.values())
    for inn in lodging.INNS:
        keeper, bed = at(inn.placed), at(inn.bed)
        keeper.factions[rents] = keeper.base.factions[rents] = 0
        bed.owner = keeper.base
    for number in lodging.TELLERS:
        quest = at(number)
        quest.asks, quest.priority, quest.figures = (), 0, {cost: cost.value}
    topic.offer, topic.kind, topic.priority, topic.quest = "list", "subject", 50, at(lodging.TELLERS[0])

    def same(one, other):
        return one == other

    keeps = Ask("GetInFaction", rents, same, 1.0, None, None, False)
    let, free = (Ask("GetActorValue", lodging.LET, same, value, None, None, False) for value in (1.0, 0.0))
    rich = Ask("GetItemCount", gold, lambda one, other: one >= other, cost, None, game.player, False)
    ours, = topic.answers

    def answer(name, *asks, calls=None):
        info = game.add(TopicInfo(name), file=None)
        info.topic, info.asks, info.line, info.flags, info.calls = topic, asks, 1, set(), {} if calls is None else calls
        return info

    # The answer for Eydis, the second of the stock game, stands for nobody at these inns
    sure = answer("sure thing", keeps, free, rich, calls=_Lets(game, beds, gold, cost))
    topic.answers[:] = [answer("rented already", keeps, let), ours, sure, answer("no gold", keeps, free)]
    return keepers
