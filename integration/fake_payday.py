"""What the simulated game has to know of people whom a quest calls away, and of gestures. Importing this is enough.

A script puts somebody into an alias and takes them out again. As long as they are in there, the packages of the alias
come before their own, those of the more important quest first. A gesture is only accepted from somebody who is loaded
and alive, as in Skyrim (land-payday, 27 December 2026). Nobody here knows what it looks like. And the battle for
Whiterun has not begun, as long as a test does not say so.

Whoever has come to a mark takes some seconds to turn where it looks. Two faults of the same day, for tests that ask:

    person.slow = 3     # Does not hear a call to an errand that comes so many seconds after the script has set it, and
                        # never thinks of it alone. Severio went on working for three minutes
    person.loses = 1    # So many times the coin that a script takes out of a box for this pocket never arrives. In the
                        # bank all 342 coins for Wilmuth were lost. Nobody knows why
"""

import functools

from integration import fake_forms as ff, fake_pockets, payday, rehearse  # noqa: F401. It empties new pockets
from integration.fake_people import Actor
from integration.vm import native


class Idle(ff.Form):
    """A gesture."""


@native
def ForceRefTo(self, game, reference: "ObjectReference"):  # noqa: N802
    if reference is None or not self.quest.running:
        raise ValueError(f"{self} cannot be filled with {reference} now")
    self.reference, self.filled = reference, game.clocks["play"]
    if self.packages and self not in reference.aliases:  # Whether it still holds them is asked with every choice
        reference.aliases = tuple(sorted((*reference.aliases, self), key=lambda one: (
            -one.quest.priority, next(number for number, row in one.quest.aliases.items() if row is one))))


@native
def Clear(self, game):  # noqa: N802
    self.reference = None


@native
def GetStageDone(self, game, stage: "Int") -> "Bool":  # noqa: N802
    return stage in self.known().done


def begin(self, *args, **options):
    _begin(self, *args, **options)
    if siege := self.forms.get(("skyrim.esm", int(payday.SIEGE, 16))):
        siege.running = False


@native
def PlayIdle(self, game, idle: "Idle") -> "Bool":  # noqa: N802
    accepted = game.near(self) and not self.dead and not self.disabled
    self.gestures = (*getattr(self, "gestures", ()), idle) if accepted else getattr(self, "gestures", ())
    return accepted


@native
def SetLookAt(self, game, target: "ObjectReference", path: "Bool" = False):  # noqa: N802
    self.sight = target


@native
def ClearLookAt(self, game):  # noqa: N802
    self.sight = None


def there(self, game):
    """Whoever has come to a mark turns where it looks."""
    _there(self, game)
    goal = self.current and self.current.goal(self)
    if goal and goal[3] is not None and self.current.trip:
        self.turns = game.clocks["play"] + TURN, goal[3]


@native
def GetAngleZ(self, game) -> "Float":  # noqa: N802
    if self.turns and game.clocks["play"] >= self.turns[0]:
        self.heading, self.turns = self.turns[1].heading, None
    return self.heading


def arrive(self, game, cell, position):
    _arrive(self, game, cell, position)
    self.turns = None


@native
def EvaluatePackage(self, game):  # noqa: N802
    _evaluate(self, game)
    self.asked = True


def choose(self, game):
    """Whoever is slow knows of an errand only if somebody asks them some time after they got it."""
    asked, self.asked, all_ = self.asked, False, self.aliases
    if self.slow:
        self.aliases = tuple(one for one in all_ if self.current in one.packages or asked and (
            game.clocks["play"] - one.filled >= self.slow))
    _choose(self, game)
    self.aliases = all_


@functools.wraps(ff.ObjectReference.RemoveItem)  # The game knows an engine function by what is written on it
def RemoveItem(self, game, item, count=1, silent=False, other=None):  # noqa: N802
    if getattr(other, "loses", 0) and not isinstance(self, Actor):
        other.loses, other = other.loses - 1, None
    _remove(self, game, item, count, silent, other)


@native
def StopCombatAlarm(self, game):  # noqa: N802
    """Nobody fights here."""


ff.ObjectReference.aliases = getattr(ff.ObjectReference, "aliases", ())
_there, Actor._there = Actor._there, there
_arrive, Actor.arrive = Actor.arrive, arrive
_choose, Actor._choose = Actor._choose, choose
_evaluate, Actor.EvaluatePackage = Actor.EvaluatePackage, EvaluatePackage
_remove, ff.ObjectReference.RemoveItem = ff.ObjectReference.RemoveItem, RemoveItem
TURN = 4  # Seconds. In Skyrim one of eight looked to the desk right after they had come, and later all of them
Actor.slow = Actor.loses = 0
Actor.turns, Actor.asked, ff.ReferenceAlias.filled = None, False, 0
Actor.GetAngleZ = GetAngleZ
ff.ReferenceAlias.ForceRefTo, ff.ReferenceAlias.Clear = ForceRefTo, Clear
ff.Quest.GetStageDone = GetStageDone
_begin, rehearse.World.__init__ = rehearse.World.__init__, begin
for _one in (PlayIdle, SetLookAt, ClearLookAt, StopCombatAlarm):
    setattr(Actor, _one.__name__, _one)
rehearse.SIMPLE.setdefault(b"IDLE", Idle)
if Idle not in rehearse.CLASSES:
    rehearse.CLASSES = *rehearse.CLASSES, Idle
