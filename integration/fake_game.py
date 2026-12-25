"""A small simulated Skyrim, so that compiled scripts can be tested without starting the game.

It has forms, inventories, menus, clocks, timers, logs and saves, but only the engine
functions that our scripts use and a few more that such scripts often need. Any other call
is a Fault, never a guess. A function also
refuses what we do not know the game's answer to, such as starting a stopped quest again.

    game = FakeGame([teller, branch])                       # pex.Script objects
    box = game.add(ObjectReference("Vault", game.add(Container("Strongbox"))))
    quest = game.add(Quest("Branch"))
    game.attach(quest, "SIBranch", VaultBox=box, Gold=game.gold)
    game.play(24)                                           # hours

Classes are named like Papyrus types and their @native methods like Papyrus functions. A
test may call these too, giving the game first: box.AddItem(game, game.gold, 100).
"""

from collections import Counter, namedtuple
import copy
from fractions import Fraction
import math
import random
import re

from .vm import Machine, Pause, Program, Thing, native, single


Move = namedtuple("Move", "source item count target")  # None as source or target: created or destroyed
Shown = namedtuple("Shown", "message numbers text choice")
READING = 1  # Real seconds until a player answers a message box
DYING = 8  # Real seconds from the player's death until the last save has been loaded
UNIT = Fraction(24, 1000)  # Hours. Timers in game time go by whole thousandths of a day
SOONEST = Fraction(1, 1800)  # Hours until a timer that is due at once. A tenth of a second at TimeScale 20


class Shared(list):
    """A list that a game has in common with its saves."""

    def __deepcopy__(self, memo):
        return self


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

    def __str__(self):
        return f"{self.name} ({self.id:08X})"

    @native
    def GetFormID(self, game) -> "Int":
        return self.id - 2**32 if self.id >= 2**31 else self.id


class Quest(Form):
    """running at set-up means Start Game Enabled. Stages have no script fragments here."""

    def __init__(self, name, running=True, run_once=False, stages=()):
        super().__init__(name)
        self.running, self.run_once, self.stopped = running, run_once, False
        self.stages, self.done = set(stages), set()

    @native
    def IsRunning(self, game) -> "Bool":
        return self.running

    @native
    def Start(self, game) -> "Bool":
        """Its scripts and those of its aliases get OnInit."""
        if self.running or self.stopped:
            raise ValueError(f"{self} has been started before")
        self.running = True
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
        return max(self.done, default=0)

    @native
    def SetStage(self, game, stage: "Int") -> "Bool":
        if not self.running or stage in self.done:
            raise ValueError(f"{self} is not running or has done stage {stage} before")
        if stage in self.stages:
            self.done.add(stage)
        return stage in self.stages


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


class Cell(Form):
    pass


class ActorBase(Form):
    pass


class Container(Form):
    pass


class Activator(Form):
    pass


class Door(Form):
    pass


class Item(Form):
    """What an inventory can hold. Papyrus has no such type. weight is needed only for InventoryWeight."""

    def __init__(self, name, weight=None):
        super().__init__(name)
        self.weight = weight


class MiscObject(Item):
    pass


class Weapon(Item):
    pass


# Things in the world

class ObjectReference(Form):
    """Something placed in the world, with an inventory of whole numbers in items."""

    def __init__(self, name, base=None, cell=None, position=(0.0, 0.0, 0.0), disabled=False):
        super().__init__(name)
        self.base, self.cell, self.position, self.disabled = base, cell, position, disabled
        self.items, self.locked, self.opened, self.blocked = {}, False, False, False
        self.leads_to = None  # For a door to another cell: (the door there, where one arrives)

    def arrive(self, game, cell, position):
        """Be somewhere else. What is around the player is loaded, and the scripts there hear of it."""
        before, self.cell, self.position = self.cell, cell, position
        if self is game.player and cell is not before:
            around = [thing for thing in game.things if isinstance(thing, ObjectReference) and thing.cell]
            for thing in around:
                if thing.cell is before:
                    game.tell(thing, "OnCellDetach")
                elif thing.cell is cell:
                    game.tell(thing, "OnCellAttach")
                    if not thing.disabled:
                        game.tell(thing, "OnLoad")

    @native
    def AddItem(self, game, item: "Form", count: "Int" = 1, silent: "Bool" = False):
        game.move(item, count, None, self)

    @native
    def RemoveItem(self, game, item: "Form", count: "Int" = 1, silent: "Bool" = False,
                   other: "ObjectReference" = None):
        game.move(item, count, self, other)

    @native
    def RemoveAllItems(self, game, other: "ObjectReference" = None, keep_owner: "Bool" = False,
                       quest_items: "Bool" = False):
        for item, count in list(self.items.items()):
            game.move(item, count, self, other)

    @native
    def GetItemCount(self, game, item: "Form") -> "Int":
        if not isinstance(item, Item):
            raise ValueError(f"cannot count {item}")
        return self.items.get(item, 0)

    @native
    def GetBaseObject(self, game) -> "Form":
        return self.base

    @native
    def GetParentCell(self, game) -> "Cell":
        return self.cell

    @native
    def Is3DLoaded(self, game) -> "Bool":
        return not self.disabled and self.cell is not None and self.cell is game.player.cell

    @native
    def IsDisabled(self, game) -> "Bool":
        return self.disabled

    @native
    def IsEnabled(self, game) -> "Bool":
        return not self.disabled

    @native
    def Enable(self, game, fade: "Bool" = False):
        self.disabled = False

    @native
    def EnableNoWait(self, game, fade: "Bool" = False):
        self.disabled = False

    @native
    def Disable(self, game, fade: "Bool" = False):
        self.disabled = True

    @native
    def DisableNoWait(self, game, fade: "Bool" = False):
        self.disabled = True

    @native
    def BlockActivation(self, game, blocked: "Bool" = True):
        self.blocked = blocked

    @native
    def IsActivationBlocked(self, game) -> "Bool":
        return self.blocked

    @native
    def Activate(self, game, who: "ObjectReference", default_only: "Bool" = False) -> "Bool":
        """An activator does nothing but send its event, and a door may lead to another cell. What
        other kinds do is not simulated."""
        if who is None:
            raise ValueError(f"nobody activates {self}")
        door = isinstance(self.base, Door) and self.leads_to and not self.locked
        if self.disabled or not (door or isinstance(self.base, Activator)):
            raise ValueError(f"what activating {self} does is not simulated")
        if not default_only:
            game.tell(self, "OnActivate", who)
            if self.blocked:
                return False
        if door:
            there, position = self.leads_to
            who.arrive(game, there.cell, position)
        return True

    @native
    def PlaceAtMe(self, game, form: "Form", count: "Int" = 1, persist: "Bool" = False,
                  disabled: "Bool" = False) -> "ObjectReference":
        if not isinstance(form, (Container, Activator, ActorBase)) or count < 1:
            raise ValueError(f"placing {count} of {form} is not simulated")
        for _ in range(count):
            kind = Actor if isinstance(form, ActorBase) else ObjectReference
            placed = kind(f"{form.name} {len(game.names)}", form, self.cell)
            placed.position = self.position
            game.add(placed, file=None)
        placed.disabled = disabled  # The game disables only the last one
        return placed

    @native
    def MoveTo(self, game, target: "ObjectReference", x: "Float" = 0.0, y: "Float" = 0.0, z: "Float" = 0.0,
               match_rotation: "Bool" = True):
        if target is None:
            raise ValueError(f"{self} has nowhere to go")
        self.arrive(game, target.cell, tuple(single(a + b) for a, b in zip(target.position, (x, y, z))))

    @native
    def GetDistance(self, game, other: "ObjectReference") -> "Float":
        if other is None or self.cell is None or self.cell is not other.cell:
            raise ValueError(f"{self} and {other} are not in the same cell")
        return math.dist(self.position, other.position)

    @native
    def SetPosition(self, game, x: "Float", y: "Float", z: "Float"):
        self.position = x, y, z

    @native
    def SetAngle(self, game, x: "Float", y: "Float", z: "Float"):
        """Has no effect here. No script asks which way anything faces."""

    @native
    def GetPositionX(self, game) -> "Float":
        return self.position[0]

    @native
    def GetPositionY(self, game) -> "Float":
        return self.position[1]

    @native
    def GetPositionZ(self, game) -> "Float":
        return self.position[2]

    @native
    def Lock(self, game, locked: "Bool" = True, as_owner: "Bool" = False):
        if locked != self.locked:
            self.locked = locked
            game.tell(self, "OnLockStateChanged")

    @native
    def IsLocked(self, game) -> "Bool":
        return self.locked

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
        game.over = game.dead = True

    @native
    def PathToReference(self, game, target: "ObjectReference", pace: "Float") -> "Bool":
        """Everybody arrives here, after 25 seconds. Whether they do in the game is a question for the tour."""
        self.arrive(game, target.cell, target.position)
        return Pause("real", game.clocks["real"] + 25, True)

    @native
    def GetLevel(self, game) -> "Int":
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

    def __init__(self, name, quest, reference=None):
        super().__init__(name, quest)
        self.reference = reference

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


# Static functions

class Game:
    @native
    def GetPlayer(game) -> "Actor":
        return game.player

    @native
    def GetForm(game, number: "Int") -> "Form":
        return game.forms.get(number % 2**32)

    @native
    def GetFormFromFile(game, number: "Int", file: "String") -> "Form":
        if file.lower() not in game.files:
            raise ValueError(f"there is no file {file}")
        return game.forms.get(game.files.index(file.lower()) << 24 | number % 2**24)

    @native
    def FindClosestReferenceOfTypeFromRef(game, base: "Form", center: "ObjectReference",
                                          radius: "Float") -> "ObjectReference":
        """The game looks only at what is loaded, which here is the player's cell."""
        if center is None or center.cell is not game.player.cell:
            raise ValueError(f"{center} is not where the player is")
        near = [row for row in game.names.values() if isinstance(row, ObjectReference) and row.base is base
                and row.cell is center.cell and math.dist(row.position, center.position) <= radius]
        if any(row.disabled or row.gone for row in near):
            raise ValueError(f"whether the game finds a disabled or deleted {base} is not known")
        return min(near, key=lambda row: math.dist(row.position, center.position), default=None)

    @native
    def ForceFirstPerson(game):
        """Has no effect here."""

    @native
    def RequestSave(game):
        game.save_asked = True

    @native
    def RequestAutoSave(game):
        game.save_asked = True


class Debug:
    @native
    def SetGodMode(game, on: "Bool"):
        """Nothing here can hurt the player."""

    @native
    def Notification(game, text: "String"):
        game.notices.append(text)

    @native
    def MessageBox(game, text: "String"):
        """The script does not wait for this box, but the game stands still until it is closed."""
        game.boxes.append(text)
        game.open_box()

    @native
    def Trace(game, text: "String", severity: "Int" = 0):
        if not 0 <= severity <= 2:
            raise ValueError(f"there is no severity {severity}")
        game.traces.append(text)

    @native
    def OpenUserLog(game, name: "String") -> "Bool":
        if name.lower() in game.logs or not re.fullmatch(r"[A-Za-z0-9_ ]+", name):
            return False
        game.logs[name.lower()] = []
        return True

    @native
    def TraceUser(game, name: "String", text: "String", severity: "Int" = 0) -> "Bool":
        if not 0 <= severity <= 2:
            raise ValueError(f"there is no severity {severity}")
        if name.lower() not in game.logs:
            return False
        game.logs[name.lower()].append(text)
        return True

    @native
    def CloseUserLog(game, name: "String"):
        if name.lower() in game.logs:
            game.closed_logs.append((name.lower(), game.logs.pop(name.lower())))

    @native
    def QuitGame(game):
        for thread in list(game.threads):
            game.end(thread)
        game.timers.clear()
        game.over = True


class Utility:
    @native
    def Wait(game, seconds: "Float"):
        return game.sleep("play", seconds)

    @native
    def WaitMenuMode(game, seconds: "Float"):
        return game.sleep("real", seconds)

    @native
    def WaitGameTime(game, hours: "Float"):
        """This too ends early, by up to a thousandth of a day."""
        if hours > 0:
            day = single(game.days_passed.value + single(hours * single(1 / 24)))
            return Pause("game", game.when(int(single(day * 1000))))

    @native
    def IsInMenuMode(game) -> "Bool":
        return game.in_menu()

    @native
    def GetCurrentGameTime(game) -> "Float":
        return game.days_passed.value

    @native
    def GetCurrentRealTime(game) -> "Float":
        return float(game.clocks["real"])

    @native
    def RandomInt(game, low: "Int" = 0, high: "Int" = 100) -> "Int":
        """Both numbers can come up, and their order does not matter."""
        return game.dice.randint(min(low, high), max(low, high))

    @native
    def RandomFloat(game, low: "Float" = 0.0, high: "Float" = 1.0) -> "Float":
        return game.dice.uniform(low, high)


class Math:
    @native
    def abs(game, value: "Float") -> "Float":
        return abs(value)

    @native
    def Ceiling(game, value: "Float") -> "Int":
        return math.ceil(value)

    @native
    def Floor(game, value: "Float") -> "Int":
        return math.floor(value)


CLASSES = (Form, Quest, GlobalVariable, Message, Cell, ActorBase, Container, Activator, Door, MiscObject,
           Weapon, ObjectReference, Actor, Alias, ReferenceAlias, Game, Debug, Utility, Math)


class FakeGame(Machine):
    """The world, its clocks and what the scripts did in it.

    journal   every Move of items
    choices   planned answers to message boxes: button numbers, or (number, action) to run something
              while that box is open
    shown     every Shown message
    notices, boxes and traces hold the lines of Debug's functions
    logs      the lines of each open user log by lower-case name. closed_logs has (name, lines)
    saves     what RequestSave wrote, also of games loaded from these saves

    Time has three clocks. real runs always, play stops in menus, and game holds the hours since the
    calendar began and runs TimeScale times as fast as play. All stand still while a script can run.
    """

    def __init__(self, scripts, day=0, hour=8, clamp=False, **options):
        """clamp cuts impossible item counts down, as the game may do, instead of raising. options are
        seed, limit, careless and pace of the Machine."""
        super().__init__(Program(scripts), CLASSES, **options)
        self.clamp, self.over, self.dead = clamp, False, False
        self.names, self.forms, self.files = {}, {}, []
        self.journal, self.choices, self.shown = [], [], []
        self.notices, self.boxes, self.traces, self.logs, self.closed_logs = [], [], [], {}, []
        self.saves, self.save_asked = Shared(), False
        self.dice = random.Random(0)
        self.timers = {}  # (object, event): (clock, moment)
        self.menu_until = 0  # Real time at which the last open box closes
        self.gold = self.add(MiscObject("Gold001", weight=0), 0xF, "Skyrim.esm")
        base = self.add(ActorBase("PlayerBase"), 0x7, "Skyrim.esm")
        self.player = self.add(Actor("Player", base, values={"CarryWeight": 300}), 0x14, "Skyrim.esm")
        self.game_hour = self.add(GlobalVariable("GameHour", hour), 0x38, "Skyrim.esm")
        self.days_passed = self.add(GlobalVariable("GameDaysPassed", 1), 0x39, "Skyrim.esm")
        self.time_scale = self.add(GlobalVariable("TimeScale", 20), 0x3A, "Skyrim.esm")
        self.day = day  # Midnights passed. A new game starts at 0
        self.clocks.update(play=0, game=0)
        self._pass_hours(0)  # Sets the game clock to this day and hour

    # The world

    def known(self, thing):
        """Refuse an object that was never added, is of another copy of this game or has been deleted."""
        if self.names.get(thing.name) is not thing:
            raise ValueError(f"{thing} is not in this game. Add it, or use find after loading a save")
        if thing.gone:
            raise ValueError(f"{thing} has been deleted")
        return thing

    def attach(self, thing, script, **properties):
        return super().attach(self.known(thing), script, **properties)

    def shape(self, value, kind):
        value = super().shape(value, kind)
        return self.known(value) if isinstance(value, Thing) else value

    def add(self, thing, number=None, file="Test.esp"):
        """Register a form or alias under its name and return it. number is its ID within the file."""
        if thing.name in self.names:
            raise ValueError(f"there is already something called {thing.name}")
        if isinstance(thing, Form):
            if file and file.lower() not in self.files:
                self.files.append(file.lower())
            top = self.files.index(file.lower()) if file else 0xFF
            if number is None:
                number = next(n for n in range(0x800, 2**24) if top << 24 | n not in self.forms)
            thing.id = top << 24 | number
            if thing.id in self.forms:
                raise ValueError(f"{self.forms[thing.id]} already has the ID of {thing.name}")
            self.forms[thing.id] = thing
        self.names[thing.name] = thing
        return thing

    def find(self, name):
        """The object of this name in this copy of the game."""
        return self.names[name]

    def quest_of(self, thing):
        return thing.quest if isinstance(thing, Alias) else thing if isinstance(thing, Quest) else None

    def tell(self, reference, event, *args):
        """Send an event of a reference to its scripts and to the aliases that hold it. Use this for events
        that nothing here causes by itself, such as OnLoad."""
        self.known(reference)
        holders = [thing for thing in self.things if isinstance(thing, ReferenceAlias)
                   and thing.reference is reference and thing.quest.running]
        return [thread for thing in [reference, *holders] for thread in self.send(thing, event, *args)]

    def activate(self, reference, who=None):
        """Someone uses an object, by default the player. Returns the threads that this starts."""
        before = len(self.threads)
        reference.Activate(self, who or self.player)
        return self.threads[before:]

    def new_game(self):
        """Initialise the scripts of running quests, once or twice as Skyrim does, and all others once."""
        for thing in self.things:
            quest = self.quest_of(thing)
            if quest is None or quest.running:
                for _ in range(2 if quest and not quest.run_once else 1):
                    self.send(thing, "OnInit")

    # Items

    def move(self, item, count, source, target):
        """Move items and write it down. None as source creates them, None as target destroys them."""
        if not isinstance(item, Item) or type(count) is not int or source is target:
            raise ValueError(f"cannot move {count} of {item} from {source} to {target}")
        for thing in filter(None, (item, source, target)):
            self.known(thing)
            if not isinstance(thing, (Item, Actor)) and not isinstance(thing.base, Container):
                raise ValueError(f"{thing} is not a container, so the game would do nothing")
        held = source.items.get(item, 0) if source else count
        if self.clamp and source:  # Below zero takes everything from an actor and nothing from a box
            count = held if count < 0 and isinstance(source, Actor) else max(0, min(count, held))
        if self.clamp and not count:
            return
        if not 0 < count <= held:
            raise ValueError(f"cannot move {count} of {item}" + (f", {source} has {held}" if source else ""))
        if target and target.items.get(item, 0) + count >= 2**31:
            raise ValueError(f"{target} cannot hold that much of {item}")
        if source:
            source.items[item] -= count
            if not source.items[item]:
                del source.items[item]
            self.tell(source, "OnItemRemoved", item, count, None, target)
        if target:
            target.items[item] = target.items.get(item, 0) + count
            self.tell(target, "OnItemAdded", item, count, None, source)
        self.journal.append(Move(source, item, count, target))

    def audit(self):
        """Replay the journal and compare it with every inventory. Returns how many of each item were
        created less how many were destroyed, which stays the same while scripts only move items."""
        held, made = Counter(), Counter()
        for source, item, count, target in self.journal:
            held[source, item] -= count
            held[target, item] += count
            made[item] += count * ((source is None) - (target is None))
        for thing in self.names.values():
            for item, count in getattr(thing, "items", {}).items():
                held[thing, item] -= count
        wrong = [key for key, count in held.items() if count and key[0]]
        if wrong:
            raise ValueError(f"the journal and the inventories differ for {wrong}")
        return made

    # Menus

    def in_menu(self):
        return self.clocks["real"] < self.menu_until

    def open_box(self):
        """Open a box, after those already open. Returns the real time at which it closes."""
        self.menu_until = max(self.menu_until, self.clocks["real"]) + READING
        return self.menu_until

    def show(self, message, numbers):
        """What Message.Show does: check the numbers, take the next planned choice and wait for it."""
        thread = self.running
        if not thread:
            raise ValueError(f"only a script can show {message}")
        # The compiler fills up with 0.0, so the last other operand is the last number that was meant
        _, args = thread.frames[-1].routine.code[thread.frames[-1].pc]
        meant = max((n for n, arg in enumerate(args[3:], 1) if arg != 0.0), default=0)
        if meant != message.count:
            raise ValueError(f"{message} has places for {message.count} numbers, but the script gives"
                             f" {meant}")
        numbers = numbers[:message.count]
        choice, action = -1, None
        if message.box:
            if not self.choices:
                raise ValueError(f"no choice is planned for {message}")
            choice = self.choices.pop(0)
            if isinstance(choice, tuple):
                choice, action = choice
            if not -1 <= choice < max(1, len(message.buttons)):
                raise ValueError(f"{message} has no button {choice}")
        self.shown.append(Shown(message, numbers, message.text % numbers, choice))
        if not message.box:
            return choice
        if action:  # The thread's next switching point is the moment at which the box opens
            planned = thread.interrupts.get(thread.points + 1, lambda game: None)
            thread.interrupts[thread.points + 1] = lambda game: (planned(game), action(game))
        return Pause("real", self.open_box(), choice)

    # Time

    def thousandths(self, hours=None):
        """Thousandths of a day since the calendar began, as the game counts them for scripts. They come
        from the 32-bit days of GetCurrentGameTime. hours asks about another moment than now."""
        day, hour = divmod(self.clocks["game"] if hours is None else hours, 24)
        return int(single(single(day + single(hour / 24)) * 1000))

    def when(self, count):
        """The hour at which that count of thousandths is reached, or very soon if it has been already."""
        hours = max(count * UNIT, self.clocks["game"] + SOONEST)
        while self.thousandths(hours) < count:
            hours += SOONEST
        return hours

    def register(self, thing, event, clock, moment):
        """Set the one timer of its kind that an object can have."""
        quest = self.quest_of(thing)
        if quest and not quest.running:
            raise ValueError(f"{thing} cannot set a timer while the quest is not running")
        self.timers[thing, event] = clock, moment

    def sleep(self, clock, seconds):
        """What a waiting function returns. A wait of zero or less is over at once."""
        if seconds > 0:
            return Pause(clock, self.clocks[clock] + Fraction(max(1, milliseconds(seconds)), 1000))

    def play(self, hours):
        """Let the game run for some hours of game time. Timers fire in order, each at its moment."""
        self._rest()
        end = self.clocks["game"] + Fraction(hours)
        while self.clocks["game"] < end and not self.over:
            self.pass_time(("game", end))
            self.settle()

    def wait(self, hours):
        """Wait or sleep. The clock jumps, and then every timer that came due fires once."""
        self._rest()
        self.jump(hours)
        self.settle()

    def jump(self, hours):
        """Move the clock at once, even in the middle of a function. What comes due starts with the next
        turn, so a seed can put it between any two calls of that function."""
        self._pass_hours(Fraction(hours))

    def _rest(self):
        """Go on until no box is open and nothing is left to do at this moment."""
        self.settle()
        self._tick()
        while self.in_menu() or any(self.due(*stop) for stop in self.stops()):
            self.pass_time()
            self.settle()
            self._tick()

    def _tick(self):
        """What comes with every frame outside menus: a save that was asked for, then the clock."""
        if not self.in_menu():
            if self.save_asked:
                self.save_asked = False
                self.saves.append(self.save())
            self._pass_hours(0)

    def _pass_hours(self, hours):
        """Update the clock. This is when a GameHour that a script has written takes effect. It adds one
        day at most, however far past midnight it is. A written GameDaysPassed is lost."""
        hour = self.clocks["game"] - 24 * self.day
        if self.game_hour.value != single(hour):
            hour = Fraction(self.game_hour.value)
            self.day += hour > 24
            while hour > 24:
                hour -= 24
        hour += hours
        while hour > 24:
            hour -= 24
            self.day += 1
        self.clocks["game"] = 24 * self.day + hour
        self.game_hour.value = single(hour)
        self.days_passed.value = single(self.day + single(self.game_hour.value / 24))

    def stops(self):
        menu = [("real", self.menu_until)] if self.in_menu() else []
        return [*super().stops(), *self.timers.values(), *menu]

    def due(self, clock, moment):
        return super().due(clock, moment) and (clock == "real" or not self.in_menu())

    def delay(self, clock, moment):
        if clock != "real" and self.in_menu():
            return None
        seconds = super().delay(clock, moment)
        if clock != "game" or not seconds:
            return seconds
        scale = Fraction(self.time_scale.value)
        return seconds * 3600 / scale if scale > 0 else None

    def advance(self, seconds):
        if not self.in_menu():
            self.clocks["play"] += seconds
            self._pass_hours(seconds * Fraction(self.time_scale.value) / 3600)
        super().advance(seconds)

    def wake(self):
        """Rouse sleeping functions, then fire the timers that are due, those in game time last."""
        super().wake()
        due = [(*stop, *key) for key, stop in self.timers.items() if self.due(*stop)]
        for _, _, thing, event in sorted(due, key=lambda row: (row[0] == "game", row[1])):
            del self.timers[thing, event]
            self.send(thing, event)

    def pass_time(self, *extra):
        self._tick()
        super().pass_time(*extra)

    # Saves

    def save(self):
        """A copy of everything at this moment. Load it as often as you like."""
        return copy.deepcopy(self)

    def load(self, scripts=None, running=0):
        """Go on from this save and return that game, with newer scripts if given.

        Threads go on where they were. The clock of the application shows running, which is 0 for a new
        session. No log is open, and OnPlayerLoadGame goes to the scripts on the player and on aliases
        that hold the player.
        """
        game = self.save()
        if scripts is not None:
            game.upgrade(scripts)
        past = game.clocks["real"]
        game.clocks["real"], game.menu_until = running, game.menu_until - past + running
        for thread in game.threads:
            if thread.wake and thread.wake[0] == "real":
                thread.wake = "real", thread.wake[1] - past + running
        game.logs, game.closed_logs, game.over, game.dead = {}, [], False, False
        game.tell(game.player, "OnPlayerLoadGame")
        return game

    def revive(self):
        """What follows the player's death after some seconds: the save that this session made last."""
        return self.saves[-1].load(running=self.clocks["real"] + DYING)
