"""What the simulated game has to know of people whom a quest calls away, and of gestures. Importing this is enough.

A script puts somebody into an alias and takes them out again. As long as they are in there, the packages of the alias
come before their own, those of the more important quest first. A gesture is only accepted from somebody who is loaded
and alive, as in Skyrim (land-payday, 27 December 2026). Nobody here knows what it looks like. And the battle for
Whiterun has not begun, as long as a test does not say so.
"""

from integration import fake_forms as ff, fake_pockets, payday, rehearse  # noqa: F401. It empties new pockets
from integration.fake_people import Actor
from integration.vm import native


class Idle(ff.Form):
    """A gesture."""


@native
def ForceRefTo(self, game, reference: "ObjectReference"):  # noqa: N802
    if reference is None or not self.quest.running:
        raise ValueError(f"{self} cannot be filled with {reference} now")
    self.reference = reference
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
    """Whoever has come to a mark looks where it looks."""
    _there(self, game)
    goal = self.current and self.current.goal(self)
    if goal and goal[3] is not None and self.current.trip:
        self.heading = goal[3].heading


@native
def StopCombatAlarm(self, game):  # noqa: N802
    """Nobody fights here."""


ff.ObjectReference.aliases = getattr(ff.ObjectReference, "aliases", ())
_there, Actor._there = Actor._there, there
ff.ReferenceAlias.ForceRefTo, ff.ReferenceAlias.Clear = ForceRefTo, Clear
ff.Quest.GetStageDone = GetStageDone
_begin, rehearse.World.__init__ = rehearse.World.__init__, begin
for _one in (PlayIdle, SetLookAt, ClearLookAt, StopCombatAlarm):
    setattr(Actor, _one.__name__, _one)
rehearse.SIMPLE.setdefault(b"IDLE", Idle)
if Idle not in rehearse.CLASSES:
    rehearse.CLASSES = *rehearse.CLASSES, Idle
