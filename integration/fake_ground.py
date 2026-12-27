"""What the simulated game has to know for gold on the ground and for the weight of coin. Importing this is enough.

Things that somebody drops, how they come to rest, where a place belongs, what the player sees, the reset of a cell, and
spells with their conditions. As in Skyrim, SpeedMult changes nothing about how fast somebody walks until their load or
their limit changes too. What a game knows of the land stands in these attributes, all empty at first:

    game.floors   {cell: height of its ground}. Without an entry nothing falls
    game.walls    {cell: [(west, south, east, north, height)]} for what stands on it
    game.areas    {cell: number of the Location that it belongs to}
    game.roads    {cell: [(x, y)]} pieces of road
    game.houses   numbers of Locations that bear the keyword of a player's house
    game.passing  seconds for which somebody who walks past is in the way, from the next look at something on
"""

from fractions import Fraction
import math
import struct

from integration import esp, fake_forms as ff, fake_game, fake_people, rehearse, vm
from integration.fake_people import Actor
from integration.vm import native


DAYS = 10  # After so many the game empties a cell that nobody has visited
SIGHT = 45  # Degrees to each side
SETTINGS = {"sNotEnoughRoomWarning": "You do not have enough room to drop this object."}  # Words of the stock game
LOST = set()  # Faults that a test plants: see the uses


@native
def HasKeyword(self, game, keyword: "Keyword") -> "Bool":  # noqa: N802
    return self.id & 0xFFFFFF in getattr(game, "houses", ())


Location = next((kind for kind in rehearse.CLASSES if kind.__name__ == "Location"), None) or type(
    "Location", (ff.Form,), {"__doc__": "Where a place belongs."})
Location.HasKeyword = HasKeyword


class MagicEffect(ff.Form):
    value = None


class Scene(ff.Form):
    """Something that people act out. Only whether there is one matters here."""


class Spell(ff.Form):
    """effects are (effect, magnitude, seconds, conditions), in the order of the record."""

    effects = ()

    @native
    def Cast(self, game, source: "ObjectReference", target: "ObjectReference" = None):
        """Skyrim replaces an earlier one by the same person. Nothing begins whose conditions do not hold."""
        who, now = target or source, game.clocks["play"]
        active = [row for row in getattr(who, "active", ()) if row[0] is not self]
        for effect, magnitude, seconds, asks in self.effects:
            if all(ask(who) for ask in asks):
                active.append((self, effect.value, magnitude, now + seconds, asks))
        who.active = active
        if any(row[0] is self and row[1] == "carryweight" for row in active):
            pace(who, game)


class Ask:
    """One condition of a spell."""

    def __init__(self, name, value):
        self.name, self.value = name, value

    def __call__(self, who):
        found = {"IsRidingMount": "rides", "GetSitting": "sits", "IsSwimming": "swims", "IsInScene": "scene"}
        holds = bool(getattr(who, found[self.name], None)) if self.name in found else not getattr(who, "beast", None)
        return int(holds) == self.value  # The only keyword that anybody asks for is that of people


def lowered(who, value, moment):
    """How much spells take from a value at this moment of play."""
    return sum(row[2] for row in getattr(who, "active", ()) if row[1] == value and row[3] > moment
               and all(ask(who) for ask in row[4]))


def pace(who, game, moment=None):
    """Skyrim works out anew how fast somebody walks, in percent."""
    now = game.clocks["play"] if moment is None else moment
    speed = abs(who.values.get("speedmult", 100.0) - lowered(who, "speedmult", now))
    who.walking = speed or 100.0
    return who.walking


def walks(who, game):
    """How fast somebody walks now, in percent. The end of a spell that lowers the limit counts as a change of it."""
    for *_, value, _, ends, _ in getattr(who, "active", ()):
        if value == "carryweight" and getattr(who, "looked", -1) < ends <= game.clocks["play"]:
            pace(who, game, ends)
    who.looked = game.clocks["play"]
    return getattr(who, "walking", 100.0)


def ground(game, cell, x, y):
    """How high the ground is there, with what stands on it, or None."""
    floor = getattr(game, "floors", {}).get(cell and cell.name)
    if floor is None:
        return None
    return max([floor, *(row[4] for row in getattr(game, "walls", {}).get(cell.name, ())
                         if row[0] <= x <= row[2] and row[1] <= y <= row[3])])


class Things:
    """More natives of ObjectReference."""

    stack, came = 1, ()

    @native
    def DropObject(self, game, item: "Form", count: "Int" = 1) -> "ObjectReference":
        count = min(count, self.items.get(item, 0))
        self.items[item] -= count
        if not self.items[item]:
            del self.items[item]
        turn, (x, y, z) = math.radians(self.heading), self.position
        spots = [(x + far * math.sin(turn), y + far * math.cos(turn)) for far in (90, 60, 30, 0)]  # Not behind a wall
        spot = next((at for at in spots if (ground(game, self.cell, *at) or z) < z + 60), spots[-1])
        thing = ff.ObjectReference(f"dropped {len(game.names)}", item, self.cell, (*spot, z + 60))
        game.add(thing, file=None)
        thing.stack = count
        game.journal.append(fake_game.Move(self, item, count, None))
        game.tell(self, "OnItemRemoved", item, count, None if "silent" in LOST else thing, None)
        if item.weight:
            pace(self, game)
        return thing

    @native
    def PlaceAtMe(self, game, form: "Form", count: "Int" = 1, persist: "Bool" = False,
                  disabled: "Bool" = False) -> "ObjectReference":
        if not isinstance(form, (ff.Item, ff.Static, ff.Activator)):
            return placed(self, game, form, count, persist, disabled)
        for _ in range(count):
            thing = ff.ObjectReference(f"{form.name} {len(game.names)}", form, self.cell, self.position)
            game.add(thing, file=None)
        thing.disabled = disabled
        for script, properties in getattr(form, "born", ()):
            game.attach(thing, script, **properties)
        return thing

    @native
    def GetPositionZ(self, game) -> "Float":
        """Whatever is loose lies on the ground as soon as somebody looks. A purse falls, sacks and piles do not."""
        loose = isinstance(self.base, ff.Item) or self.base is not None and self.base.name == "SIGoldPurse"
        floor = ground(game, self.cell, *self.position[:2]) if loose and game.near(self) else None
        return float(self.position[2] if floor is None else floor)

    @native
    def get_X(self, game) -> "Float":  # noqa: N802
        return float(self.position[0])

    @native
    def get_Y(self, game) -> "Float":  # noqa: N802
        return float(self.position[1])

    @native
    def get_Z(self, game) -> "Float":  # noqa: N802
        return type(self).GetPositionZ(self, game)

    @native
    def IsDeleted(self, game) -> "Bool":
        return self.gone or self.carried

    @native
    def IsInInterior(self, game) -> "Bool":
        return self.cell.world is None

    @native
    def IsInLocation(self, game, where: "Location") -> "Bool":
        return where.id & 0xFFFFFF == getattr(game, "areas", {}).get(self.cell.name)

    @native
    def GetCurrentLocation(self, game) -> "Location":
        number = getattr(game, "areas", {}).get(self.cell.name)
        return game.forms.get(number)

    @native
    def GetCurrentScene(self, game) -> "Scene":
        return getattr(self, "scene", None)

    @native
    def HasLOS(self, game, other: "ObjectReference") -> "Bool":
        if self.cell is not other.cell or "blind" in LOST:
            return False
        if getattr(game, "passing", 0):  # Skyrim sends three rays to the middle of the thing, and a person stops them
            game.passed = getattr(game, "passed", game.clocks["play"] + Fraction(game.passing))
            if game.clocks["play"] < game.passed:
                return False
        way = math.degrees(math.atan2(other.position[0] - self.position[0], other.position[1] - self.position[1]))
        return abs((way - self.heading + 180) % 360 - 180) < SIGHT

    @native
    def Activate(self, game, who: "ObjectReference", default_only: "Bool" = False) -> "Bool":
        """Whoever activates a loose thing picks it up, with all that the stack holds. Skyrim keeps that in 16 bits with a
        sign (SkyrimSE.exe 1.7.104: 140160774, 140751675), so more than 32,767 come back as less or as nothing."""
        if not isinstance(self.base, ff.Item):
            return activated(self, game, who, default_only)
        if self.blocked and not default_only or self.disabled or self.gone or self.carried:
            return False
        self.carried = True
        count = (self.stack + 0x8000) % 0x10000 - 0x8000 or 1
        if count > 0:
            game.move(self.base, count, None, who)
        return True


class People:
    """More natives of Actor, for the player."""

    @native
    def GetActorValue(self, game, name: "String") -> "Float":
        """Whatever has no known weight weighs nothing here."""
        if name.lower() == "inventoryweight":
            return float(sum((item.weight or 0) * count for item, count in self.items.items()))
        self.values.setdefault("speedmult", 100.0)
        return valued(self, game, name) - lowered(self, name.lower(), game.clocks["play"])

    @native
    def ModActorValue(self, game, name: "String", by: "Float"):
        self.values[name.lower()] = self.values[name.lower()] + by
        if name.lower() == "carryweight":
            pace(self, game)

    @native
    def IsOverEncumbered(self, game) -> "Bool":
        """God mode and a saddle lift it. Read in SkyrimSE.exe 1.7.104, 140685FC0."""
        load, limit = (type(self).GetActorValue(self, game, name) for name in ("InventoryWeight", "CarryWeight"))
        return load > limit and not game.safe and not getattr(self, "rides", False)

    @native
    def GetSitState(self, game) -> "Int":
        return 3 if getattr(self, "sits", False) else seated(self, game)

    @native
    def DispelSpell(self, game, spell: "Spell") -> "Bool":
        before, self.active = getattr(self, "active", []), [
            row for row in getattr(self, "active", ()) if row[0] is not spell]
        return len(before) > len(self.active)


@native
def IsAttached(self, game) -> "Bool":  # noqa: N802
    return self is game.player.cell


@native
def Clear(self, game):  # noqa: N802
    self.reference = None


@native
def FindClosestReferenceOfAnyTypeInListFromRef(  # noqa: N802
        game, bases: "FormList", center: "ObjectReference", radius: "Float") -> "ObjectReference":
    near = (math.dist(center.position[:2], at) for at in getattr(game, "roads", {}).get(center.cell.name, ()))
    return center if bases.forms and min(near, default=radius + 1) <= radius else None


@native
def IsMovementControlsEnabled(game) -> "Bool":  # noqa: N802
    return not getattr(game, "bound", False)


@native
def SetPlayerAIDriven(game, driven: "Bool" = True):  # noqa: N802
    """Nobody walks by that here."""


@native
def GetGameSettingString(game, name: "String") -> "String":  # noqa: N802
    return SETTINGS[name]


@native
def pow(game, x: "Float", y: "Float") -> "Float":  # noqa: A001
    return x ** y


@native
def asin(game, x: "Float") -> "Float":
    return math.degrees(math.asin(x))


@native
def atan(game, x: "Float") -> "Float":
    return math.degrees(math.atan(x))


def arrive(self, game, cell, position):
    """After ten days away a cell has only what plugins or aliases hold. What scripts and players put there is gone."""
    if self is game.player and cell is not self.cell:
        now, left = game.clocks["game"], game.__dict__.setdefault("away_since", {})
        left[self.cell and self.cell.name] = now
        if now - left.get(cell.name, now) > 24 * DAYS:
            held = [] if "forgetful" in LOST else [id(one.reference) for one in game.names.values()
                                                   if isinstance(one, ff.ReferenceAlias)]
            for thing in list(game.names.values()):
                if isinstance(thing, ff.ObjectReference) and thing.id >> 24 == 0xFF and thing.cell is cell and (
                        not thing.gone and id(thing) not in held):
                    thing.gone = True
    arrived(self, game, cell, position)


def move(self, item, count, source, target):
    moved(self, item, count, source, target)
    if getattr(item, "weight", None):
        for one in (source, target):
            if one is self.player:
                pace(one, self)


def around(self):
    return [thing for thing in all_around(self) if not thing.gone]


def furnish(self, record):
    furnished(self, record)
    if record.kind == b"MGEF":
        value = int.from_bytes(record.first(b"DATA")[0x44:0x48], "little", signed=True)
        self.form(record.id).value = {30: "speedmult", 32: "carryweight"}.get(value)


def attach(self, record):
    """What stands on an activator belongs to everything that is placed of it later, too. And a spell gets its effects
    as soon as those are known."""
    attached(self, record)
    if record.kind == b"ACTI" and record.first(b"VMAD"):
        self.form(record.id).born = [(row.name, {key: self.value(item) for key, item in row.properties.items()})
                                     for row in esp.read_scripts(record.kind, record.first(b"VMAD")).scripts
                                     if row.name.lower() in self.game.program.scripts]
    elif record.kind == b"SPEL":
        effects = []
        for tag, data in record.fields:
            if tag == b"EFID":
                effects.append([self.form(int.from_bytes(data, "little")), 0, 0, []])
            elif tag == b"EFIT":
                effects[-1][1:3] = struct.unpack("<f4xI", data)
            elif tag == b"CTDA" and effects:
                name, _, compare, value, *_ = esp.read_condition(data)
                if compare != "==":
                    raise ValueError(f"{record} asks {name} {compare}, which is not simulated")
                effects[-1][3].append(Ask(name, value))
        self.form(record.id).effects = [tuple(row) for row in effects]


placed, activated = ff.ObjectReference.PlaceAtMe, ff.ObjectReference.Activate
arrived, valued, seated = ff.ObjectReference.arrive, ff.Actor.GetActorValue, Actor.GetSitState
moved, all_around = fake_game.FakeGame.move, fake_game.FakeGame.around
furnished, attached = rehearse.World._furnish, rehearse.World._attach
for kind, row in ((ff.ObjectReference, vars(Things)), (Actor, vars(People))):
    for name, value in row.items():
        if not name.startswith("__"):
            setattr(kind, name, value)
ff.ObjectReference.arrive, fake_game.FakeGame.move, fake_game.FakeGame.around = arrive, move, around
ff.Cell.IsAttached = IsAttached
if not hasattr(ff.ReferenceAlias, "Clear"):  # fake_payday.py knows more about it
    ff.ReferenceAlias.Clear = Clear
for one in (FindClosestReferenceOfAnyTypeInListFromRef, GetGameSettingString, IsMovementControlsEnabled,
            SetPlayerAIDriven):
    setattr(fake_game.Game, one.__name__, staticmethod(one))
for one in (pow, asin, atan):
    setattr(fake_game.Math, one.__name__, staticmethod(one))
rehearse.World._furnish, rehearse.World._attach = furnish, attach
rehearse.SIMPLE.update({b"LCTN": Location, b"SPEL": Spell, b"MGEF": MagicEffect})
CLASSES = Location, Spell, MagicEffect, Scene
for place in rehearse, fake_people:
    place.CLASSES = *(kind for kind in place.CLASSES if kind is not Location), *CLASSES
vm._spelling.cache_clear()
