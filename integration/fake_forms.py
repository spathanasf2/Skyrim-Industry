"""The things of the simulated game: quests, boxes, doors, lists and aliases.

Classes are named like Papyrus types and their @native methods like Papyrus functions. Each gets the
FakeGame of fake_game.py, which has the clocks, the menus and the saves. That module gives out every
name in here too.
"""

from fractions import Fraction
import math
import re

from .vm import Pause, Thing, native, single


FAR = 3.4028234663852886e38  # What the game gives as the distance between two rooms
SEEN = "shown", "completed", "failed"  # What can have become of an objective that the player has seen in his journal


def milliseconds(seconds):
    """A time as the game keeps it for waits and timers: whole milliseconds, one day at most."""
    return min(int(single(seconds * 1000)), 86_400_000)


# Things with timers

class Updates(Thing):
    """What forms and aliases have in common."""

    @native
    def RegisterForSingleUpdate(self, game, seconds: "Float"):
        """The event comes after 33 milliseconds at the earliest, also for zero or less."""
        delay = Fraction(max(33, milliseconds(seconds)), 1000)
        game.register(self, "OnUpdate", "play", game.clocks["play"] + delay)

    @native
    def RegisterForSingleUpdateGameTime(self, game, hours: "Float"):
        """The game counts whole thousandths of a day and drops the rest, of the time now and of the delay.
        So the event comes up to three minutes of game time early. One hour is always cut short."""
        delay = int(single(max(hours, single(1 / 60)) * single(1000 / 24)))
        game.register(self, "OnUpdateGameTime", "game", game.when(game.thousandths() + delay))

    @native
    def UnregisterForUpdate(self, game):
        game.timers.pop((self, "OnUpdate"), None)

    @native
    def UnregisterForUpdateGameTime(self, game):
        game.timers.pop((self, "OnUpdateGameTime"), None)


class Form(Updates):
    """Anything with a form ID, which FakeGame.add gives it."""

    id = 0
    price = None  # In gold, if it is known
    fixed = False  # Whether what is made of it stays for good where a plugin has put it

    def __str__(self):
        return f"{self.name} ({self.id:08X})"

    @native
    def GetFormID(self, game) -> "Int":
        return self.id - 2**32 if self.id >= 2**31 else self.id

    @native
    def GetGoldValue(self, game) -> "Int":
        if self.price is None:
            raise ValueError(f"the price of {self} is not known here")
        return self.price


class Quest(Form):
    """running at set-up means Start Game Enabled, and None that nobody knows how far the player has come in it.
    Stages have no script fragments here.

    figures are the globals that sentences show, each with the quest's own copy of its value. aliases are
    kept by their number. asks are the conditions for everything that is said in it, see fake_talk.py. Of
    several quests the one with the highest priority speaks first.

    objectives are the numbers of the lines that the player's journal can show, and goals has what has become of
    them: shown, completed or failed. Whatever ends before it was shown is "completed unseen" or "failed unseen"."""

    asks, priority = (), 0

    def __init__(self, name, running=True, run_once=False, stages=(), objectives=()):
        super().__init__(name)
        self.running, self.run_once, self.stopped = running, run_once, False
        self.stages, self.done, self.objectives = set(stages), set(), set(objectives)
        self.figures, self.aliases, self.goals = {}, {}, {}

    def known(self):
        """This quest, unless its state is unknown. A test can set running and done."""
        if self.running is None:
            raise ValueError(f"nobody here knows how far the player has come in {self}")
        return self

    def copy_figures(self):
        """What happens at the start. A later change of a global does not reach these copies by itself."""
        self.figures = {figure: figure.value for figure in self.figures}

    @native
    def UpdateCurrentInstanceGlobal(self, game, figure: "GlobalVariable") -> "Bool":
        """A figure that the quest does not list changes nothing here. Read in SkyrimSE.exe."""
        if figure not in self.figures:
            return False
        self.figures[figure] = figure.value
        return True

    @native
    def GetAlias(self, game, number: "Int") -> "Alias":
        return self.aliases.get(number)

    @native
    def IsRunning(self, game) -> "Bool":
        return self.known().running

    @native
    def Start(self, game) -> "Bool":
        """Its scripts and those of its aliases get OnInit."""
        if self.known().running or self.stopped:
            raise ValueError(f"{self} has been started before")
        self.running = True
        self.copy_figures()
        for thing in game.things:
            if game.quest_of(thing) is self:
                game.send(thing, "OnInit")
        return True

    @native
    def Stop(self, game):
        """Its timers are lost. Threads that are running go on."""
        self.running, self.stopped = False, True
        for thing, event in list(game.timers):
            if game.quest_of(thing) is self:
                del game.timers[thing, event]

    @native
    def GetStage(self, game) -> "Int":
        return max(self.known().done, default=0)

    @native
    def SetStage(self, game, stage: "Int") -> "Bool":
        if not self.running or stage in self.done:
            raise ValueError(f"{self} is not running or has done stage {stage} before")
        if stage in self.stages:
            self.done.add(stage)
        return stage in self.stages

    def goal(self, number):
        """What has become of an objective, or None. The game only logs an unknown number, and does nothing for a
        quest that is not running."""
        if number not in self.objectives or not self.known().running:
            raise ValueError(f"{self} is not running or has no objective {number}")
        return self.goals.get(number)

    def end_goal(self, number, how, over):
        """What is over stays as it is, completed or failed. Taking either back hides the objective, whatever had
        become of it. Read in SkyrimSE.exe, like the rest about objectives."""
        state = self.goal(number)
        if not over:
            self.goals.pop(number, None)
        elif state in (None, "shown"):
            self.goals[number] = how if state else f"{how} unseen"

    @native
    def IsObjectiveDisplayed(self, game, number: "Int") -> "Bool":
        """Also after its end."""
        return self.goal(number) in SEEN

    @native
    def IsObjectiveCompleted(self, game, number: "Int") -> "Bool":
        return self.goal(number) in ("completed", "completed unseen")

    @native
    def IsObjectiveFailed(self, game, number: "Int") -> "Bool":
        return self.goal(number) in ("failed", "failed unseen")

    @native
    def SetObjectiveDisplayed(self, game, number: "Int", shown: "Bool" = True, again: "Bool" = False):
        """again begins anew with one that is over, and tells the player once more about one that is shown."""
        state = self.goal(number)
        if not shown:
            self.goals.pop(number, None)
        elif again or state not in SEEN:
            self.goals[number] = "shown"

    @native
    def SetObjectiveCompleted(self, game, number: "Int", done: "Bool" = True):
        self.end_goal(number, "completed", done)

    @native
    def SetObjectiveFailed(self, game, number: "Int", failed: "Bool" = True):
        self.end_goal(number, "failed", failed)


class GlobalVariable(Form):
    def __init__(self, name, value=0.0):
        super().__init__(name)
        self.value = single(value)

    @native
    def GetValue(self, game) -> "Float":
        return self.value

    @native
    def SetValue(self, game, value: "Float"):
        self.value = value

    @native
    def get_Value(self, game) -> "Float":
        return self.value

    @native
    def set_Value(self, game, value: "Float"):
        self.value = value

    @native
    def GetValueInt(self, game) -> "Int":
        return int(self.value)

    @native
    def SetValueInt(self, game, value: "Int"):
        self.value = single(value)

    @native
    def Mod(self, game, change: "Float") -> "Float":
        self.value = single(self.value + change)
        return self.value


class Message(Form):
    """Text with %.0f or alike for each number. Without buttons a box has just OK, which is 0.
    box=False is a line in the corner of the screen, which returns -1 at once."""

    def __init__(self, name, text, buttons=(), box=True):
        super().__init__(name)
        kinds = re.findall(r"%[-+ 0#]*\d*(?:\.\d+)?(.?)", text)
        if set(kinds) - {"f", "%"}:
            raise ValueError(f"{name} needs %.0f for a number and %% for a percent sign")
        if len(text) > 1023 or len(buttons) > 9 or kinds.count("f") > 9:
            raise ValueError(f"{name} has more than 1,023 characters, nine buttons or nine numbers")
        self.text, self.buttons, self.box, self.count = text, buttons, box, kinds.count("f")

    @native
    def Show(self, game, n1: "Float" = 0.0, n2: "Float" = 0.0, n3: "Float" = 0.0,
             n4: "Float" = 0.0, n5: "Float" = 0.0, n6: "Float" = 0.0,
             n7: "Float" = 0.0, n8: "Float" = 0.0, n9: "Float" = 0.0) -> "Int":
        return game.show(self, (n1, n2, n3, n4, n5, n6, n7, n8, n9))


class WorldSpace(Form):
    """A stretch of land. parent is the one around it, for a walled town."""

    parent = None


class Cell(Form):
    """A room or, with a world, everything of that world that this game knows. The game itself has a cell
    for every square of the map there, so a script must not compare the cells of two things outdoors.

    Without a walk map (mapped) nobody moves in a room, enters it or leaves it by himself. owner is who minds
    a visitor while the room is not public."""

    mapped, public, owner = True, True, None

    def __init__(self, name, world=None):
        super().__init__(name)
        self.world = world

    def space(self):
        """The room itself or the outermost world. Only within one do distances mean anything."""
        space = self.world or self
        while getattr(space, "parent", None):
            space = space.parent
        return space

    @native
    def IsInterior(self, game) -> "Bool":
        return self.world is None

    @native
    def SetPublic(self, game, public: "Bool" = True):
        self.public = public


class ActorBase(Form):
    pass


class Container(Form):
    pass


class Activator(Form):
    pass


class Door(Form):
    pass


# Things that stay where a plugin has put them. rehearse.py marks trees too, for which Papyrus has no type, and leaves
# out markers, which are statics that nobody sees

class Static(Form):
    fixed = True


class Furniture(Activator):
    fixed = True


class Flora(Activator):
    fixed = True


class Item(Form):
    """What an inventory can hold. Papyrus has no such type. weight is needed only for InventoryWeight."""

    def __init__(self, name, weight=None):
        super().__init__(name)
        self.weight = weight


class MiscObject(Item):
    pass


class Weapon(Item):
    pass


class Keyword(Form):
    pass


class Perk(Form):
    pass


class FormList(Form):
    def __init__(self, name, forms=()):
        super().__init__(name)
        self.forms = list(forms)

    @native
    def GetSize(self, game) -> "Int":
        return len(self.forms)

    @native
    def GetAt(self, game, index: "Int") -> "Form":
        return self.forms[index] if 0 <= index < len(self.forms) else None


def listed(item):
    """The things that a list stands for, or the thing itself."""
    return item.forms if isinstance(item, FormList) else [item]


# Things in the world

class ObjectReference(Form):
    """Something placed in the world, with an inventory of whole numbers in items. links are what it is linked
    to, by the keyword of the link or None. owner is a faction or a person's record. carried tells of a sword or
    the like that somebody has picked up. Nobody does so here by himself. follows is a thing with which this one
    appears and disappears, or, if against is set, one that takes its place."""

    owner, filters, carried, follows, against = None, (), False, None, False
    level_of_lock = 0  # 25 for an apprentice, 50 for an adept and so on
    marker, found = None, False  # A place on the map: how near the player has to come to find it, and whether he has

    def __init__(self, name, base=None, cell=None, position=(0.0, 0.0, 0.0), disabled=False):
        super().__init__(name)
        self.base, self.cell, self.position, self.disabled = base, cell, position, disabled
        self.items, self.locked, self.opened, self.blocked = {}, False, False, False
        self.leads_to = None  # For a door to another cell: (the door there, where one arrives)
        self.heading, self.links = 0.0, {}

    def arrive(self, game, cell, position):
        """Be somewhere else. What is around the player is loaded, and the scripts there hear of it."""
        around = game.around() if self is game.player else []
        before = [game.near(thing) for thing in around]
        self.cell, self.position = cell, position
        for place in game.names.values() if self is game.player else ():
            if getattr(place, "marker", None) and place.cell is cell:
                place.found = place.found or math.dist(place.position, position) < place.marker
        for thing, was in zip(around, before):
            now = game.near(thing)
            if was and not now:
                game.tell(thing, "OnCellDetach")
            elif now and not was:
                game.tell(thing, "OnCellAttach")
                if not thing.disabled:
                    game.tell(thing, "OnLoad")

    @native
    def AddItem(self, game, item: "Form", count: "Int" = 1, silent: "Bool" = False):
        """Of a list the game adds this many of every kind in it."""
        for kind in listed(item):
            game.move(kind, count, None, self)

    @native
    def RemoveItem(self, game, item: "Form", count: "Int" = 1, silent: "Bool" = False,
                   other: "ObjectReference" = None):
        """Of a list the game takes this many of every kind in it, or all of a kind that has fewer. It is not this
        many of all together. Read in SkyrimSE.exe, and seen with the chest of a merchant."""
        if not isinstance(item, FormList):
            return game.move(item, count, self, other)
        for kind in item.forms:
            if self.items.get(kind):
                game.move(kind, min(count, self.items[kind]), self, other)

    @native
    def RemoveAllItems(self, game, other: "ObjectReference" = None, keep_owner: "Bool" = False,
                       quest_items: "Bool" = False):
        for item, count in list(self.items.items()):
            game.move(item, count, self, other)

    @native
    def GetItemCount(self, game, item: "Form") -> "Int":
        if isinstance(item, Keyword):  # Whatever bears it
            return sum(count for thing, count in self.items.items() if item.id in getattr(thing, "words", ()))
        if not isinstance(item, (Item, FormList)):
            raise ValueError(f"cannot count {item}")
        return sum(self.items.get(kind, 0) for kind in listed(item))

    @native
    def AddInventoryEventFilter(self, game, item: "Form"):
        """From now on only news of these things comes."""
        self.filters = *self.filters, item

    @native
    def GetBaseObject(self, game) -> "Form":
        return self.base

    @native
    def GetParentCell(self, game) -> "Cell":
        """None outdoors while it is not loaded."""
        return self.cell if self.cell and (self.cell.world is None or game.near(self)) else None

    @native
    def GetWorldSpace(self, game) -> "WorldSpace":
        cell = self.GetParentCell(game)
        return cell and cell.world

    @native
    def Is3DLoaded(self, game) -> "Bool":
        """Skyrim keeps a street loaded after the player has gone into a house, so there it can be True
        although nobody sees the thing."""
        return not self.disabled and game.near(self)

    @native
    def IsMapMarkerVisible(self, game) -> "Bool":
        """Whether the map shows this place. The compass shows it before, as a hollow mark."""
        return self.found

    @native
    def CanFastTravelToMarker(self, game) -> "Bool":
        """Skyrim opens both at the same moment."""
        return self.found

    @native
    def IsFurnitureInUse(self, game, ignore_reserved: "Bool" = False) -> "Bool":
        return any(getattr(one, "seat", None) is self for one in game.living)

    @native
    def IsInDialogueWithPlayer(self, game) -> "Bool":
        return game.talk is not None and game.talk.person is self

    @native
    def SendStealAlarm(self, game, thief: "Actor"):
        """What fake_people.Faction.hear makes of it. Nobody minds the theft of something without an owner."""
        if self.owner:
            self.owner.hear(game, thief, self.base.GetGoldValue(game))

    @native
    def IsDeleted(self, game) -> "Bool":
        """Also true for something that a plugin has put somewhere, as long as it is carried. It is the same thing
        again when it is dropped."""
        return self.carried

    @native
    def IsDisabled(self, game) -> "Bool":
        return self.disabled

    @native
    def IsEnabled(self, game) -> "Bool":
        return not self.disabled

    def appear(self, game, there):
        """The game only logs that this does nothing to a thing that follows another one."""
        if self.follows:
            raise ValueError(f"{self} appears and disappears with {self.follows}, so no script can do that")
        self.disabled = not there
        for thing in game.names.values():
            if getattr(thing, "follows", None) is self:
                thing.disabled = self.disabled != thing.against

    @native
    def Enable(self, game, fade: "Bool" = False):
        self.appear(game, True)

    @native
    def EnableNoWait(self, game, fade: "Bool" = False):
        self.appear(game, True)

    @native
    def Disable(self, game, fade: "Bool" = False):
        self.appear(game, False)

    @native
    def DisableNoWait(self, game, fade: "Bool" = False):
        self.appear(game, False)

    @native
    def BlockActivation(self, game, blocked: "Bool" = True):
        self.blocked = blocked

    @native
    def IsActivationBlocked(self, game) -> "Bool":
        return self.blocked

    @native
    def Activate(self, game, who: "ObjectReference", default_only: "Bool" = False) -> "Bool":
        """An activator does nothing but send its event, a door may lead to another cell, and a box shows the player
        what is in it. From a room out into the open even a locked door leads. What other kinds do is not simulated."""
        if who is None:
            raise ValueError(f"nobody activates {self}")
        door = isinstance(self.base, Door) and self.leads_to and (
            not self.locked or self.cell.world is None and self.leads_to[0].cell.world is not None)
        box = type(self.base) is Container and who is game.player
        if self.disabled or not (door or box or type(self.base) in (Activator, Container)):
            raise ValueError(f"what activating {self} does is not simulated")
        if not default_only:
            game.tell(self, "OnActivate", who)
            if self.blocked:
                return False
        if door:
            there, position = self.leads_to
            who.arrive(game, there.cell, position)
        if box:
            game.open_box()
        return True

    @native
    def PlaceAtMe(self, game, form: "Form", count: "Int" = 1, persist: "Bool" = False,
                  disabled: "Bool" = False) -> "ObjectReference":
        if not isinstance(form, (Container, Activator, ActorBase)) or count < 1:
            raise ValueError(f"placing {count} of {form} is not simulated")
        for _ in range(count):
            kind = game.kinds["actor"] if isinstance(form, ActorBase) else ObjectReference
            placed = kind(f"{form.name} {len(game.names)}", form, self.cell)
            placed.position = self.position
            game.add(placed, file=None)
        placed.disabled = disabled  # The game disables only the last one
        return placed

    def free(self):
        """This thing, unless it stays where a plugin has put it. Then the game only logs that it cannot be moved.
        What a script has placed is always free."""
        if self.base and self.base.fixed and self.id >> 24 != 0xFF:
            raise ValueError(f"{self} is fixed and cannot be moved")
        return self

    @native
    def MoveTo(self, game, target: "ObjectReference", x: "Float" = 0.0, y: "Float" = 0.0, z: "Float" = 0.0,
               match_rotation: "Bool" = True):
        if target is None:
            raise ValueError(f"{self} has nowhere to go")
        self.free().arrive(game, target.cell, tuple(single(a + b) for a, b in zip(target.position, (x, y, z))))
        if match_rotation:
            self.turn(game, target.heading)

    def turn(self, game, heading):
        """The game turns a thing only if its place is loaded, and people always. It says nothing about it."""
        if hasattr(self, "live") or game.near(self):
            self.heading = heading % 360

    @native
    def GetDistance(self, game, other: "ObjectReference") -> "Float":
        """Between two rooms, or a room and the land, the game gives its largest number. A town and the land
        around it have the same coordinates."""
        if other is None or self.cell is None or other.cell is None:
            raise ValueError(f"{self} and {other} are not in the same cell")
        return math.dist(self.position, other.position) if self.cell.space() is other.cell.space() else FAR

    @native
    def SetPosition(self, game, x: "Float", y: "Float", z: "Float"):
        self.free().position = x, y, z

    @native
    def SetAngle(self, game, x: "Float", y: "Float", z: "Float"):
        """Only the heading is kept. Nobody here looks up or down."""
        self.free().turn(game, z)

    @native
    def GetAngleZ(self, game) -> "Float":
        return self.heading

    @native
    def GetPositionX(self, game) -> "Float":
        return self.position[0]

    @native
    def GetPositionY(self, game) -> "Float":
        return self.position[1]

    @native
    def GetPositionZ(self, game) -> "Float":
        return self.position[2]

    def with_one_lock(self):
        """This door and the other one, if both lead to each other."""
        there = self.leads_to and self.leads_to[0]
        return [self, there] if there and there.leads_to and there.leads_to[0] is self else [self]

    @native
    def Lock(self, game, locked: "Bool" = True, as_owner: "Bool" = False):
        """The two doors that lead to each other have one lock."""
        for door in self.with_one_lock():
            if locked != door.locked:
                door.locked = locked
                game.tell(door, "OnLockStateChanged")

    @native
    def IsLocked(self, game) -> "Bool":
        return self.locked

    @native
    def GetLockLevel(self, game) -> "Int":
        """Skyrim says the same whether the lock is open or not."""
        return self.level_of_lock

    @native
    def SetOpen(self, game, opened: "Bool" = True):
        self.opened = opened

    @native
    def GetOpenState(self, game) -> "Int":
        return 1 if self.opened else 3  # Nothing takes time to open here

    @native
    def Delete(self, game):
        """Whatever it holds is destroyed with it."""
        if self is game.player:
            raise ValueError("the player cannot be deleted")
        self.RemoveAllItems(game)
        self.UnregisterForUpdate(game)
        self.UnregisterForUpdateGameTime(game)
        self.gone = True


class Actor(ObjectReference):
    """values holds actor values by lower-case name. Asking for one that is not set is an error."""

    def __init__(self, name, base=None, cell=None, values=(), level=1):
        super().__init__(name, base, cell)
        self.values, self.level = {key.lower(): value for key, value in dict(values).items()}, level

    @native
    def Kill(self, game, killer: "Actor" = None):
        """The player's death ends this game. FakeGame.revive() gives the one that follows."""
        if self is not game.player:
            raise ValueError(f"the death of {self} is not simulated")
        if game.safe:
            raise ValueError("nobody has seen a player die in god mode, so switch it off first")
        game.over = game.dead = True

    @native
    def PathToReference(self, game, target: "ObjectReference", pace: "Float") -> "Bool":
        """Everybody arrives here, after 25 seconds. In Skyrim nobody ever did, so give people a package instead."""
        self.arrive(game, target.cell, target.position)
        return Pause("real", game.clocks["real"] + 25, True)

    @native
    def GetLevel(self, game) -> "Int":
        if self.level is None:
            raise ValueError(f"the level of {self} is not known here")
        return self.level

    @native
    def GetActorValue(self, game, name: "String") -> "Float":
        if name.lower() == "inventoryweight" and all(item.weight is not None for item in self.items):
            return sum(item.weight * count for item, count in self.items.items())
        if name.lower() not in self.values:
            raise ValueError(f"{self} has no value {name} here, or holds something of unknown weight")
        return self.values[name.lower()]


class Alias(Updates):
    def __init__(self, name, quest):
        super().__init__(name)
        self.quest = quest

    def __str__(self):
        return f"alias {self.name} on quest {self.quest}"

    @native
    def GetOwningQuest(self, game) -> "Quest":
        return self.quest


class ReferenceAlias(Alias):
    """Events of the reference in it reach its scripts too."""

    filters = packages = ()

    def __init__(self, name, quest, reference=None):
        super().__init__(name, quest)
        self.reference = reference

    @native
    def AddInventoryEventFilter(self, game, item: "Form"):
        self.filters = *self.filters, item

    @native
    def GetReference(self, game) -> "ObjectReference":
        if not self.quest.running:
            raise ValueError(f"{self} belongs to a quest that is not running")
        return self.reference

    @native
    def GetActorReference(self, game) -> "Actor":
        found = self.GetReference(game)
        return found if isinstance(found, Actor) else None

    @native
    def ForceRefTo(self, game, reference: "ObjectReference"):
        if reference is None or not self.quest.running:
            raise ValueError(f"{self} cannot be filled with {reference} now")
        self.reference = reference


class WICourierScript(Quest):
    """The stock quest with the courier and its script. In the game he sets out for the player while waiting is above
    zero, and hands over all that lies in his box. Here he comes when a test calls GiveItemsToPlayer."""

    box, waiting = None, 0

    @native
    def get_pCourierContainer(self, game) -> "ObjectReference":
        self.box = self.box or game.add(ObjectReference("the courier's box", game.add(Container("a courier's box"))))
        return self.box

    @native
    def AddItemToContainer(self, game, item: "Form", count: "Int" = 1):
        """Counts as one errand, however many things it is."""
        type(self).get_pCourierContainer(self, game).AddItem(game, item, count)
        self.waiting += 1

    @native
    def decrementItemCount(self, game):
        """For a script that has taken its errand back out of the box."""
        self.waiting -= 1

    @native
    def GiveItemsToPlayer(self, game):
        self.waiting = 0
        type(self).get_pCourierContainer(self, game).RemoveAllItems(game, game.player)
