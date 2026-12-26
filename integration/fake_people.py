"""People for the simulated game: what they do all day, what they carry, and what can happen to them.

    game = FakeGame(scripts, classes=CLASSES)        # rehearse.World does all of this from the plugin's own bytes
    porter = game.person("Tam")
    game.play_until(lambda: porter.way)              # Until he sets out
    game.play(0.2)
    porter.cell, porter.position                     # Somewhere on the road, whether anybody sees him or not
    game.rob(porter)                                 # Everything that he had in gold

A person takes the first package that fits the hour and whose conditions hold. The choice is made again at every full
hour, every fifteen seconds near the player, and a moment after EvaluatePackage. Then the person walks to where the
package leads and stays there.

Shown by Skyrim on 25 December 2026: the choice of packages, the speed of people, that they stop some way before a
mark, that nobody moves in a room without a walk map or gets into it by himself, that a dead body keeps what it
carried, and what an alarm adds to a bounty. People whom nobody saw walked their way, stood still for a while or were
at the goal at once. The game can do any of that, so repeat a test with unseen=0, 1 and math.inf.

Assumed: ways are straight and twice as long, a clock that jumps moves everybody on, locks and gates stop nobody,
nobody walks a round, whoever talks stands still, and the order in which packages and scripts hear of a change.
"""

from fractions import Fraction
import math

from . import fake_forms, fake_game
from .esp import BEGIN, CHANGE, END
from .fake_forms import Form, Item, MiscObject, ReferenceAlias, Weapon
from .fake_talk import Talk, Topic, TopicInfo, fitting, holds, run
from .vm import Pause, native


AGAIN = 15  # Seconds of play after which somebody near the player chooses again
FRAME = Fraction(1, 60)  # Seconds until somebody notices a new hour or follows EvaluatePackage
SPEEDS = 80.1, 268.5, 370.0, 123.6  # Units a second at a walk, jog, run and fast walk. From the game's own settings
WINDING = 2  # The real ways that were measured are 1.3 to 3 times as long as the straight line
REACH = 70  # Units before a mark at which people stop. Three who were watched stopped at 70, 70 and 78
DECAY = 24  # Hours until the game takes a dead body away, unless an alias holds it. A script still finds what it had


# Papyrus types of what somebody can carry, by the kind of record
CARRIED = {kind: type(name, (parent,), {}) for kind, name, parent in (
    (b"ALCH", "Potion", Item), (b"AMMO", "Ammo", Item), (b"ARMO", "Armor", Item), (b"BOOK", "Book", Item),
    (b"INGR", "Ingredient", Item), (b"KEYM", "Key", MiscObject), (b"LIGH", "Light", Item), (b"SCRL", "Scroll", Item),
    (b"SLGM", "SoulGem", MiscObject), (b"LVLI", "LeveledItem", Form))}


class Doors:
    """Every door that people know: {number of a cell: [(place, number of the cell behind it, place of arrival)]}.

    Nothing in here changes while a game runs, so all its copies share it."""

    def __init__(self, doors=()):
        self.behind, self.known = {}, {}
        for cell, *door in doors:
            self.behind.setdefault(cell, []).append(door)

    def __deepcopy__(self, memo):
        return self

    def rooms(self, start, goal):
        """The numbers of the cells to go through, with as few doors as possible, or None."""
        if (start, goal) not in self.known:
            chains, todo = {start: [start]}, [start]
            for cell in todo:  # Grows on the way
                for _, behind, _ in self.behind.get(cell, ()):
                    if behind not in chains:
                        chains[behind] = [*chains[cell], behind]
                        todo.append(behind)
            self.known[start, goal] = chains.get(goal)
        return self.known[start, goal]

    def way(self, game, start, position, goal, end):
        """The points to walk to as (cell, position): each door on the way, the place behind it, and the end. Without
        an end, the room is enough. None if no way leads there or a walk map is missing."""
        rooms = self.rooms(start.id, goal.id) if start.mapped and goal.mapped else None
        if rooms is None:
            return None
        points, cell = [], start
        for number, behind in zip(rooms, rooms[1:]):
            door, _, arrival = min((row for row in self.behind[number] if row[1] == behind),
                                   key=lambda row: math.dist(row[0], position))
            after = game.forms.get(behind) or game.add(fake_forms.Cell(f"stock {behind:06X}"), behind, "Skyrim.esm")
            points += [(cell, door), (after, arrival)]
            cell, position = after, arrival
        far = math.dist(position, end) if end else 0
        if far > REACH:
            points.append((cell, tuple(b + (a - b) * REACH / far for a, b in zip(position, end))))
        return points


class Package(Form):
    """What somebody does at some time of the day.

    start and minutes give the time of the day in minutes, without a start it is any time. place is (way, form, radius)
    with the ways of PLACES in people.py. posture is what GetSitState and GetSleepState say of somebody who is there.
    trip tells whether it ends on arrival, as a Travel package does, and calls has functions as {moment: (script,
    function)}. unknown says why nobody can follow it here, and is an error as soon as somebody might."""

    start, minutes, asks, place, speed, trip, posture = None, 0, (), ("near_start", None, 0), SPEEDS[0], False, (0, 0)
    unknown = None

    def __init__(self, name):
        super().__init__(name)
        self.calls = {}

    def fits(self, game, who):
        if self.unknown:
            raise ValueError(f"{self} {self.unknown}")
        late = (60 * game.game_hour.value - (self.start or 0)) % 1440
        return (self.start is None or late < self.minutes) and holds(game, self.asks, who)

    def goal(self, who):
        """Where it leads as (cell, position, radius, thing), or None if there is nothing to go to."""
        way, form, radius = self.place
        if way == "in_cell":
            return form, None, 0, None
        if way == "near_start":
            return *who.home, radius, None
        thing = who.links.get(form) if way.endswith("link") else form
        if thing is not None and thing.cell is None:
            raise ValueError(f"nobody here knows where {thing} is, to which {self} leads. Skyrim.esm knows it")
        return thing and (thing.cell, thing.position, radius, thing)


class Faction(Form):
    """bounty is what the player owes there, for violence (True) and for everything else (False)."""

    def __init__(self, name):
        super().__init__(name)
        self.bounty = {False: 0, True: 0}

    def hear(self, game, thief, price):
        """An alarm about something that was stolen from this faction. One of its members has to be there or be
        unique, or it is nobody's loss. Then one witness of the same hold is enough, and the bounty is half the
        price, or 1 at least."""
        people = [one for one in game.living if isinstance(one, Actor)]
        there = [one for one in people if game.near(one) and not one.dead and not one.disabled]
        losers = [one for one in people if self in one.factions and (one.base.unique or one in there)]
        hold = next((one.base.crime for one in losers if one.base.crime), None)
        if hold and any(one.watches and one.base.crime is hold for one in there):
            hold.bounty[False] += max(1, price // 2)

    @native
    def GetCrimeGold(self, game) -> "Int":
        return sum(self.bounty.values())

    @native
    def ModCrimeGold(self, game, amount: "Int", violent: "Bool" = False):
        self.bounty[violent] = max(0, self.bounty[violent] + amount)

    @native
    def SetCrimeGold(self, game, gold: "Int"):
        self.bounty[False] = gold


class ActorBase(fake_forms.ActorBase):
    """The record of a person. called is the name and the short name, packages are in their order of importance,
    fallback those for the time when none of them fits, carries [(item, count)], and crime the faction that hears of
    crimes. level and voice are None if they are not known."""

    called, level, voice, crime, deaths = (), None, None, None, 0
    unique = protected = essential = False

    def __init__(self, name):
        super().__init__(name)
        self.packages, self.fallback, self.factions, self.carries = [], [], {}, []

    def hear(self, game, thief, price):
        """An alarm about something that belongs to one person. Only factions have been watched, see Faction."""
        raise ValueError(f"what {self} does about a theft is not known")

    @native
    def IsUnique(self, game) -> "Bool":
        return self.unique

    @native
    def IsProtected(self, game) -> "Bool":
        return self.protected

    @native
    def SetProtected(self, game, protected: "Bool" = True):
        self.protected = protected


class Actor(fake_forms.Actor):
    """The player or somebody who lives here.

    current is the package that runs, way the points still to go to as (cell, position), seat the thing in use, and
    home the place in the plugin. aliases hold him in a quest, whose packages come before his own while it runs. What a
    stock person carries or does all day is unknown here: he has nothing and stays, unless a quest of ours sends him
    somewhere. A test can set watches to False for somebody who looks the other way when something is stolen."""

    dead = gone_from_sight = still = arrived = told = seen = follower = False
    watches = True
    home = current = seat = hour = lived = died = left = None  # hour is that of his last choice
    aliases = ()
    looks = 0  # The moment of play at which he looks again if the player is near

    def __init__(self, name, base=None, cell=None, values=(), level=1):
        super().__init__(name, base, cell, {**{f"Variable{n:02}": 0.0 for n in range(1, 11)}, **dict(values)}, level)
        self.way, self.factions, self.ranks, self.worn, self.perks = [], {}, {}, [], set()

    @property
    def called(self):
        return self.base.name, *self.base.called

    def begin(self, game):
        """Take the things and the place that the records give."""
        self.home, self.factions = (self.cell, self.position), dict(self.base.factions)
        self.level = self.base.level or self.level
        for item, count in self.base.carries:
            game.move(item, count, None, self)

    def arrive(self, game, cell, position):
        super().arrive(game, cell, position)
        self.way, self.arrived, self.seat = [], False, None

    # What happens by itself, for FakeGame

    def _busy(self, game):
        """Whether this person does nothing by himself now."""
        return self.gone or self.dead or self.disabled or game.talk is not None and game.talk.person is self

    def _pace(self, game):
        """Units along the straight line that he makes in a second."""
        return self.current.speed / WINDING * (1 if game.near(self) else game.unseen)

    def stops(self, game):
        """The next moments at which something changes: a full hour, another look around, the end of a stretch.
        All of them lie ahead, so that time goes on."""
        if self._busy(game):
            return
        now = game.clocks["game"]
        hour = math.floor(now)
        yield "game", hour + 1
        if self.told or self.hour != hour:  # The clock has jumped, or he has never looked
            yield "play", game.clocks["play"] + FRAME
        if game.near(self):
            yield "play", max(self.looks, game.clocks["play"] + FRAME)
        scale, pace = Fraction(game.time_scale.value), self._pace(game) if self.way else 0
        if pace and scale > 0:
            cell, end = self.way[0]
            far = math.dist(self.position, end) if cell is self.cell else 0
            yield "game", now + Fraction(max(1, math.ceil(60 * far / pace)), 60) * scale / 3600

    def live(self, game):
        """Everything since the last moment: the way gone by the clock of the game, then the choice of a package."""
        now, play, since = game.clocks["game"], game.clocks["play"], self.lived
        self.lived = now
        if not self._busy(game):
            if self.way and now > since and game.time_scale.value > 0:
                self._walk(game, self._pace(game) * float((now - since) * 3600 / Fraction(game.time_scale.value)))
            if self.told or self.hour != math.floor(now) or game.near(self) and play >= self.looks:
                self.told, self.hour, self.looks = False, math.floor(now), play + AGAIN
                self._choose(game)
        near = not self.disabled and game.near(self)
        if near and not self.seen and self.dead and now - self.died >= DECAY and not self._held(game):
            self.gone_from_sight = True
        if near != self.seen:
            self.seen = near
            game.tell(self, "OnLoad" if near else "OnUnload")

    def _held(self, game):
        return any(isinstance(one, ReferenceAlias) and one.reference is self for one in game.names.values())

    def _choose(self, game):
        """The first package that fits. Whoever is not where it leads sets out, if he can."""
        given = [row for one in self.aliases if one.reference is self and one.quest.running for row in one.packages]
        found = next((row for row in (*given, *self.base.packages, *self.base.fallback) if row.fits(game, self)), None)
        if found is not self.current:
            before, self.current, self.arrived, self.seat = self.current, found, False, None
            if before:
                game.tell(self, "OnPackageChange", before)
                run(game, before, CHANGE, self)
            if found:
                game.tell(self, "OnPackageStart", found)
                run(game, found, BEGIN, self)
        goal = found and not self.still and found.goal(self)
        self.way = []
        if not goal:
            return
        cell, position, radius, _ = goal
        if self.cell is cell and (position is None or math.dist(self.position, position) <= max(radius, REACH) + 1):
            if not self.arrived:
                self._there(game)
        elif self.cell is not None:
            self.way = (game.doors or Doors()).way(game, self.cell, self.position, cell, position) or []

    def _walk(self, game, units):
        while self.way:
            cell, end = self.way[0]
            far = math.dist(self.position, end) if cell is self.cell else 0  # Through a door in no time
            if far > units:
                self.position = tuple(a + (b - a) * units / far for a, b in zip(self.position, end))
                return
            units -= far
            self.cell, self.position = self.way.pop(0)
        self._there(game)

    def _there(self, game):
        """At the goal. A trip ends here, and a thing that a package leads to is in use."""
        self.arrived, self.seat = True, self.current.goal(self)[3]
        if self.current.trip:
            game.tell(self, "OnPackageEnd", self.current)
            run(game, self.current, END, self)

    # Packages and places

    @native
    def EvaluatePackage(self, game):
        """The person chooses a moment later, so a script has to wait before it asks what he does now."""
        self.told = not self.disabled

    @native
    def GetCurrentPackage(self, game) -> "Package":
        return self.current

    @native
    def MoveToPackageLocation(self, game):
        """At once, even into a room without a walk map."""
        goal = self.current and self.current.goal(self)
        if goal:
            self.arrive(game, goal[0], goal[1] or (0.0, 0.0, 0.0))

    @native
    def MoveToMyEditorLocation(self, game):
        self.arrive(game, *self.home)

    @native
    def SetPosition(self, game, x: "Float", y: "Float", z: "Float"):
        self.arrive(game, self.cell, (x, y, z))

    @native
    def SetDontMove(self, game, still: "Bool" = True):
        self.still, self.way = still, [] if still else self.way

    @native
    def GetSitState(self, game) -> "Int":
        return self.current.posture[0] if self.arrived else 0

    @native
    def GetSleepState(self, game) -> "Int":
        return self.current.posture[1] if self.arrived else 0

    @native
    def Is3DLoaded(self, game) -> "Bool":
        return not self.gone_from_sight and super().Is3DLoaded(game)

    @native
    def Activate(self, game, who: "ObjectReference", default_only: "Bool" = False) -> "Bool":
        """The player speaks to a person. What else activating somebody does is not simulated."""
        if who is not game.player or self.dead:
            raise ValueError(f"what {who} does with {self} is not simulated")
        if not default_only:
            game.tell(self, "OnActivate", who)
            if self.blocked:
                return False
        Talk(game, self)
        return True

    @native
    def Say(self, game, topic: "Topic", speaker: "Actor" = None, inside: "Bool" = False):
        """What this person has to say to a topic, without a conversation."""
        answer = fitting(game, topic, self)
        if answer:
            answer.given = game.clocks["game"]
            for moment in (BEGIN, END):
                run(game, answer, moment, self)

    # Life and death

    @native
    def IsDead(self, game) -> "Bool":
        return self.dead

    @native
    def Kill(self, game, killer: "Actor" = None):
        """A dead body stays where it is and keeps what it carries. Only the player can kill a protected person."""
        if self is game.player:
            return super().Kill(game, killer)
        if self.base.essential or self.base.protected and killer is not game.player:
            raise ValueError(f"what killing {self} does is not known, who is protected")
        if not self.dead:
            self.arrive(game, self.cell, self.position)
            self.dead, self.died = True, game.clocks["game"]
            self.base.deaths += 1
            game.tell(self, "OnDying", killer)
            game.tell(self, "OnDeath", killer)

    @native
    def Resurrect(self, game):
        """Alive again on the spot, but with empty pockets."""
        self.RemoveAllItems(game)
        self.dead, self.gone_from_sight, self.told = False, False, True

    @native
    def Reset(self, game, target: "ObjectReference" = None):
        """Alive again at the first place, with the things of the record and nothing else."""
        self.Resurrect(game)
        self.arrive(game, *((target.cell, target.position) if target else self.home))
        for item, count in self.base.carries:
            game.move(item, count, None, self)

    # What somebody is, has and wears

    @native
    def GetActorBase(self, game) -> "ActorBase":
        return self.base

    @native
    def GetLeveledActorBase(self, game) -> "ActorBase":
        return self.base

    @native
    def SetActorValue(self, game, name: "String", value: "Float"):
        self.values[name.lower()] = value

    @native
    def IsInFaction(self, game, faction: "Faction") -> "Bool":
        return faction in self.factions

    @native
    def AddToFaction(self, game, faction: "Faction"):
        self.factions.setdefault(faction, 0)

    @native
    def RemoveFromFaction(self, game, faction: "Faction"):
        self.factions.pop(faction, None)

    @native
    def GetRelationshipRank(self, game, other: "Actor") -> "Int":
        return self.ranks.get(other, 0)

    @native
    def SetRelationshipRank(self, game, other: "Actor", rank: "Int"):
        self.ranks[other] = other.ranks[self] = rank

    @native
    def IsPlayerTeammate(self, game) -> "Bool":
        return self.follower

    @native
    def IsTrespassing(self, game) -> "Bool":
        """Only the player can trespass, in a room that has an owner and is not public."""
        return self is game.player and self.cell is not None and not self.cell.public and (
            self.cell.owner is not None and self.cell.owner not in self.factions)

    @native
    def IsInCombat(self, game) -> "Bool":
        """Nobody fights here."""
        return False

    @native
    def EquipItem(self, game, item: "Form", locked: "Bool" = False, silent: "Bool" = False):
        if not self.items.get(item):
            raise ValueError(f"{self} has no {item} to wear")
        self.worn = [*self.worn, item] if item not in self.worn else self.worn

    @native
    def UnequipItem(self, game, item: "Form", locked: "Bool" = False, silent: "Bool" = False):
        """Out of both hands. Read in SkyrimSE.exe."""
        self.worn = [thing for thing in self.worn if thing is not item]
        self.left = None if self.left is item else self.left

    @native
    def IsEquipped(self, game, item: "Form") -> "Bool":
        """Of a weapon this tells only whether it is in the right hand. Read in SkyrimSE.exe."""
        return item in self.worn and self.items.get(item, 0) > 0

    @native
    def GetEquippedWeapon(self, game, left: "Bool" = False) -> "Weapon":
        """A test puts a weapon into the left hand by setting left."""
        held = [self.left] if left else [item for item in self.worn if isinstance(item, Weapon)]
        return next((item for item in held if self.items.get(item, 0) > 0), None)

    @native
    def HasPerk(self, game, perk: "Perk") -> "Bool":
        return perk in self.perks

    @native
    def AddPerk(self, game, perk: "Perk"):
        self.perks.add(perk)

    @native
    def RemovePerk(self, game, perk: "Perk"):
        self.perks.discard(perk)

    @native
    def ShowGiftMenu(self, game, giving: "Bool", kinds: "FormList" = None, stolen: "Bool" = False,
                     favor: "Bool" = True) -> "Int":
        """Takes the next planned choice, which is {item: count}. What the game would return is not known, and no
        script of ours looks at it."""
        gifts = game.choices.pop(0) if game.choices else None
        if not isinstance(gifts, dict) or kinds and not set(gifts) <= set(kinds.forms):
            raise ValueError(f"no gift that fits is planned for {self}, but {gifts}")
        source, target = (game.player, self) if giving else (self, game.player)
        for item, count in gifts.items():
            game.move(item, count, source, target)
        return Pause("real", game.open_box(), 0)


CLASSES = (*(kind for kind in fake_game.CLASSES if kind.__name__ not in ("Actor", "ActorBase")),
           ActorBase, Actor, Package, Faction, Topic, TopicInfo, *CARRIED.values())

# What can happen to somebody at any moment. A test calls these between two moments of a game, with the person's name.
# Saving and loading in the middle is game.load(), which returns the game that goes on
DISTURBANCES = {
    "is robbed": lambda game, name: game.rob(game.person(name)),
    "dies": lambda game, name: game.person(name).Kill(game, game.player),
    "is left alone by the player": lambda game, name: game.leave(),
    "is not seen for a month": lambda game, name: game.wait(24 * 30)}
