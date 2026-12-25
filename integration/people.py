"""Put people into the mod: persons with a borrowed face, what they do all day, and where they stand.

A plan in the manner of site.json holds everything that is a matter of taste. Its lists are the arguments of
People.fill(), and the keys of a row are the arguments of the method that reads it. A name can come from any plan of
the mod. Six digits stand for a form in Skyrim.esm.

The faces are those of stock people whom hardly anybody ever meets. Nothing of them is copied. The game itself looks up
head, race, sex, voice and size of the person named as face.

    found = branch_plugin.stock(data, site, people.wanted(plan))
    builder = branch_plugin.Builder(site, found)
    crew = people.People(builder, plan)  # Now every plan can use these names
    builder.build()
    crew.add()
    people.check(builder.plugin.data(), data / "Skyrim.esm")  # Reads the finished file again
"""

from itertools import product
from math import radians, tau
import struct

from integration import esp
from integration.esp import COMPARE, Form, numbers, text
from records import archived, iter_records


# Packages. Each follows a stock template and hands it values by number. The rows hold a template's number in
# Skyrim.esm, its version, which a package repeats, and its next free number. Then comes each value as (number, our
# name for it, sort, value if none is given).
def _habits(special):
    return [(14, "unlock", "Bool", 0), (1, "eat", "Bool", 1), (3, "sleep", "Bool", 1), (4, "talk", "Bool", 1),
            (5, "idles", "Bool", 1), (6, "sit", "Bool", 1), (special, "special", "Bool", 1), (7, "wander", "Bool", 0),
            (25, "roads", "Bool", 0), (27, "ride", "Bool", 0), (29, "energy", "Float", 50)]


TEMPLATES = {
    # Go there and stay
    "Travel": (0x016FAA, 3, 0x05, [(0, "place", "Location", None), (2, "ride", "Bool", 0), (4, "roads", "Bool", 0)]),
    # Spend the time there with whatever the place offers
    "Sandbox": (0x01C254, 10, 0x20, [(0, "place", "Location", None), *_habits(31)]),
    # The same, but with tools in hand at places to work
    "SandboxWorking": (0x0604EE, 11, 0x20, [(0, "place", "Location", None), *_habits(31)]),
    # The same, and turn to somebody who is at another place
    "SandboxAndKeepEyeOn": (0x06C872, 11, 0x27, [
        (0, "place", "Location", None), (32, "watch", "SingleRef", None), (36, "watched", "Location", None),
        (34, "pursuit", "Location", None), *_habits(38)]),
    # Walk from marker to marker, each of which is linked to the next
    "Patrol": (0x017723, 3, 0x09, [
        (0, "from", "SingleRef", None), (1, "radius", "Float", 150), (2, "repeat", "Bool", 1),
        (4, "nearest", "Bool", 1), (6, "ride", "Bool", 0), (8, "static", "Bool", 0)])}
_ANY = lambda kind: numbers("iIi", 2, kind, 0)
TEMPLATES.update({
    "Eat": (0x019714, 8, 0x24, [
        (0, "place", "Location", None), (21, "unlock", "Bool", 1), (1, "food", "TargetSelector", 15), (4, "found", "ObjectList", 0),
        (5, "seats", "TargetSelector", 27), (6, "seat", "ObjectList", 0), (10, "pieces", "Int", 1), (12, "own_food", "Bool", 1), (16, "ride", "Bool", 0),
        (14, "never", "Bool", 0), (23, "pretend", "Bool", 1), (25, "eat", "Bool", 1), (26, "sleep", "Bool", 0), (27, "talk", "Bool", 1), (28, "idles", "Bool", 1),
        (33, "special", "Bool", 1), (29, "sit", "Bool", 1), (30, "wander", "Bool", 1), (35, "far", "Float", 300), (8, "roads", "Bool", 0), (32, "energy", "Float", 0)]),
    "Sleep": (0x019717, 6, 0x1B, [
        (0, "place", "Location", None), (1, "beds", "TargetSelector", 26), (15, "lock", "Bool", 1), (13, "warn", "Bool", 1), (11, "ride", "Bool", 0),
        (2, "bed", "ObjectList", 0), (8, "never", "Bool", 0), (17, "eat", "Bool", 0), (18, "sleep", "Bool", 1), (19, "talk", "Bool", 1), (20, "idles", "Bool", 1),
        (21, "sit", "Bool", 1), (25, "special", "Bool", 1), (22, "wander", "Bool", 1), (26, "far", "Float", 300), (6, "roads", "Bool", 0), (24, "energy", "Float", 50)]),
    "SitTarget": (0x0A9277, 2, 0x11, [(16, "seat", "SingleRef", None), (3, "wait", "Float", 0), (4, "stop", "Bool", 0)])})
# Ways to name a place or somebody, each as [way, form, radius]. The form of a link is its keyword, if it has one.
# near_start is around the spot where the plugin puts the person.
PLACES = {"Location": (b"PLDT", {"near": 0, "in_cell": 1, "near_start": 3, "near_link": 6}),
          "SingleRef": (b"PTDA", {"the": 0, "the_link": 3})}
FORMS = {"near": (1,), "in_cell": (1,), "the": (1,), "near_start": (0,)}  # How many each can have, else 0 or 1
SPEEDS = {"walk": 0, "jog": 1, "run": 2, "fast walk": 3}
OWN_SPEED = 0x2000  # Without this flag the game chooses the speed
INSTANCE = 18  # The type of a package that somebody can have. 19 is a template
CHATTY = 0xFEFF  # Greets, chats, watches fights and reacts to the player, as in 1,605 of 7,857 official packages


def _value(name, sort, value):
    """The field that hands over one value."""
    if sort == "Bool" and value in (0, 1):
        return b"CNAM", numbers("B", value)
    if sort == "Int":
        return b"CNAM", numbers("i", value)
    if sort == "TargetSelector":
        return b"PTDA", _ANY(value)
    if sort == "ObjectList":
        return b"CNAM", bytes(4)
    if sort == "Float" and isinstance(value, (int, float)):
        return b"CNAM", numbers("f", value)
    if sort in PLACES and value and isinstance(value, (list, tuple)):
        tag, ways = PLACES[sort]
        way, *rest = value
        forms = [item for item in rest if isinstance(item, Form)]
        radius = [item for item in rest if not isinstance(item, Form)]
        if way in ways and len(forms) in FORMS.get(way, (0, 1)) and len(radius) < 2 and min(radius, default=0) >= 0:
            return tag, numbers("iIi", ways[way], *(forms or [0]), *(radius or [0]))
    expected = {"Bool": "0 or 1", "Float": "a number"}.get(sort) or (
        f"one of {', '.join(PLACES[sort][1])} with its form and radius")
    raise ValueError(f"{name} needs {expected}, not {value}")


PACKAGE_FLAGS = {"unarmed": 0x200000, "drawn": 0x800000}


def package_fields(template, values, start=None, hours=0, conditions=(), speed=None, more=()):
    """The fields of a package. values gives numbers and places under the names in TEMPLATES.

    start is the full hour at which it begins, for up to 24 hours. Without it the package fits at any time. Of all
    packages of a person the first one runs that fits the hour and whose conditions hold.
    """
    if template not in TEMPLATES:
        raise ValueError(f"there is no template {template}")
    if speed is not None and speed not in SPEEDS:
        raise ValueError(f"there is no speed {speed}")
    if start is None and hours or start is not None and not (start in range(24) and hours in range(1, 25)):
        raise ValueError("a package runs all day, or from a full hour for 1 to 24 hours")
    base, version, marker, inputs = TEMPLATES[template]
    unknown = values.keys() - {name for _, name, *_ in inputs}
    if unknown:
        raise ValueError(f"{template} has no value called {', '.join(unknown)}")
    given = [row for _, name, sort, default in inputs
             for row in ((b"ANAM", text(sort)), _value(name, sort, values.get(name, default)))]
    nothing = [(b"INAM", bytes(4)), (b"PDTO", bytes(8))]  # No gesture and no words at the beginning, end or change
    flags, pace = (OWN_SPEED, SPEEDS[speed]) if speed else (0, SPEEDS["run"])
    flags |= sum(PACKAGE_FLAGS[flag] for flag in more)
    return [(b"PKDT", numbers("IBBBBHH", flags, INSTANCE, 0, pace, 0, CHATTY, 0)),
            (b"PSDT", numbers("bbBbb3xi", -1, -1, 0, -1 if start is None else start, -1, hours * 60)), *conditions,
            (b"PKCU", numbers("III", len(inputs), base, version)), *given,
            *((b"UNAM", numbers("B", number)) for number, *_ in inputs), (b"XNAM", numbers("B", marker)),
            (b"POBA", b""), *nothing, (b"POEA", b""), *nothing, (b"POCA", b""), *nothing]


# People
AUTO_STATS, UNIQUE, PROTECTED = 0x10, 0x20, 0x800  # Only the player can kill a protected person
SEX = 0x80001  # Female, and the walk of the other sex. Both belong to the face
FACE = 0x001  # Face, race, sex, voice and size come from somebody else
FACE_FILE = r"meshes\actors\character\facegendata\facegeom\skyrim.esm\{:08x}.nif"  # Its name is the owner's number
BORROWS = {"stats": 0x002, "spells": 0x008, "attacks": 0x800}  # What else can come from there
BODY = numbers("6h", -22, -14, 0, 22, 14, 128)  # As in stock people of any size


def wanted(plan):
    """What branch_plugin.stock() has to read for a plan, in the manner of its BORROWED."""
    return {row[key]: (int(row[key], 16), kind) for rows, key, kind in (
        ("people", "face", b"NPC_"), ("cells", "cell", b"CELL"), ("cells", "world", b"WRLD"))
        for row in plan.get(rows, ()) if row.get(key)}


class People:
    """Adds the people of a plan to the plugin of a branch_plugin.Builder. add() needs the finished building."""

    def __init__(self, builder, plan):
        self.builder, self.plugin, self.raw, self.plan = builder, builder.plugin, builder.raw, plan
        lists = "globals", "outfits", "cells", "markers", "things", "packages", "people"
        rows = [row for key in lists for row in plan.get(key, ())]
        rows += [row["placed"] for row in plan.get("people", ()) if "placed" in row]
        builder.learn([row for row in rows if "name" in row])

    def add(self):
        self.builder.each([self.plan], self.fill)

    def fill(self, globals=(), outfits=(), cells=(), markers=(), things=(), packages=(), people=(), food=(), where=()):
        for rows, make in ((globals, self.builder.figure), (outfits, self.outfit), (cells, self.open),
                           (markers, self.marker), (things, self.thing), (packages, self.package), (people, self.person)):
            self.builder.each(rows, make)

    def record(self, digits):
        """What branch_plugin.stock() has read of a form."""
        if digits not in self.builder.stock:
            raise ValueError(f"{digits} was not read from the game. Give people.wanted(plan) to stock()")
        return self.builder.stock[digits]

    def outfit(self, name, id, items):
        """Clothes to wear. items are pieces or leveled lists of them."""
        if not items:
            raise ValueError("needs a piece to wear")
        pieces = b"".join(numbers("I", self.raw(item)) for item in items)
        self.plugin.add(b"OTFT", int(id, 16), name, [(b"INAM", pieces)])

    def open(self, name, cell, world=None):
        """A cell of the game that gets something of ours.

        With world this is the one cell that keeps the lasting things in the open land of that world, or in the
        streets of a walled town.
        """
        self.plugin.open(self.record(cell), self.record(world) if world else None)

    def link(self, name, keyword=None):
        return b"XLKR", numbers("II", self.raw(keyword) if keyword else 0, self.raw(name))

    def marker(self, name, id, form, cell, at, heading=0, persistent=False, wait=None, next=None, owner=None):
        """Something to lean on, a spot to stand or write at, or one stop of a round.

        wait are the seconds at a stop, and next names the stop after it. A stop is always persistent, and so has to
        be what a package names. Only the members of owner use the marker.
        """
        extra = []
        if wait is not None:  # Nothing to do or say there
            extra += [(b"XPRD", numbers("f", wait)), (b"XPPA", b""), (b"INAM", bytes(4)), (b"PDTO", bytes(8))]
        extra += [self.link(next)] if next else []
        extra += [esp.owner(self.raw(owner))] if owner else []
        self.plugin.place(self.raw(cell), int(id, 16), self.raw(form), at, (0, 0, radians(heading) % tau),
                          persistent=persistent or wait is not None, extra=extra)

    def thing(self, name, id, form, cell, at, turn, owner, follows):
        """Something with an owner that is there as long as another one is."""
        self.plugin.place(self.raw(cell), int(id, 16), self.raw(form), at, turn, persistent=True, extra=[
            esp.owner(self.raw(owner)), (b"XESP", numbers("II", self.raw(follows), 0))])

    def package(self, name, id, template, values, start=None, hours=0, when=(), speed=None, scripts=(), begin=None,
                end=None, change=None, flags=()):
        """What somebody does at some time of the day.

        package_fields() tells about values, start, hours and speed, and Builder.conditions() about when. begin, end
        and change name functions that take the Actor, as Builder.attach() describes.
        """
        def value(given):
            """A number as it is, and a place with forms for the names after its first word."""
            if not isinstance(given, list):
                return given
            place = given[:1] + [self.raw(item) if isinstance(item, str) else item for item in given[1:]]
            if "in_cell" in place and any(self.plugin.cells.get(form, (0,))[0] for form in place[1:]):
                raise ValueError(f"{given[1]} is open land and no room. Name something there and a radius")
            return place

        fields = package_fields(template, {key: value(given) for key, given in values.items()}, start, hours,
                                self.builder.conditions(when), speed, flags)
        self.plugin.add(b"PACK", int(id, 16), name, fields, **self.builder.attach(scripts, begin, end, change))

    def person(self, name, id, called, face, outfit, crime, factions, packages, placed, short=None, job=None,
               level=None, borrows=(), aggression=0, courage=2, helps=1, style=None, protected=True, carries=(),
               fallback=None, sleepwear=None, scripts=()):
        """Somebody who exists once. job is a class. crime is the faction that hears of crimes against this person,
        who becomes a member of it.

        fallback is a list of packages for the time when none of the others fits. carries has [item, count] pairs.
        borrows can add stats, spells and attacks of the face's owner. Stats bring a job and a level, which can grow
        with that of the player. Nobody attacks others with aggression 0, or flees with courage 4. helps are nobody
        (0), allies (1) or friends too (2), and style is a way to fight.
        """
        donor = self.record(face)
        if b"VTCK" not in donor.fields:
            raise ValueError(f"the owner of the face {face} has no voice")
        if set(borrows) - BORROWS.keys():
            raise ValueError(f"nobody can borrow {', '.join(set(borrows) - BORROWS.keys())}")
        if (job is None) != ("stats" in borrows) or job is None and level is not None:
            raise ValueError("needs either a job, and perhaps a level, or borrowed stats, which bring both")
        level = 4 if level is None else level
        if aggression not in range(4) or courage not in range(5) or helps not in range(3) or level < 1:
            raise ValueError(f"no person has {aggression=}, {courage=}, {helps=} and {level=}")
        if any(count < 1 for _, count in carries):
            raise ValueError("nobody carries less than one of a thing")
        sex = struct.unpack_from("<I", donor.fields[b"ACBS"][0])[0] & SEX
        flags = AUTO_STATS | UNIQUE | PROTECTED * protected | sex
        race, voice, trade = (self.plugin.ref(donor.ref(int.from_bytes(donor.fields[tag][0], "little")))
                              for tag in (b"RNAM", b"VTCK", b"CNAM"))

        def one(tag, form):
            return [(tag, numbers("I", self.raw(form)))] if form else []

        fields = [
            (b"OBND", BODY), (b"ACBS", numbers("IhhHHHHhHhH", flags, 0, 0, level, 0, 0, 100, 35,
                                               FACE | sum(BORROWS[part] for part in borrows), 0, 0)),
            *((b"SNAM", numbers("Ib3x", self.raw(guild), 0)) for guild in dict.fromkeys([*factions, crime]) if guild),
            (b"VTCK", numbers("I", voice)), *one(b"TPLT", face), (b"RNAM", numbers("I", race))]
        if carries:
            fields += [(b"COCT", numbers("I", len(carries))),
                       *((b"CNTO", numbers("Ii", self.raw(item), count)) for item, count in carries)]
        fields += [
            (b"AIDT", numbers("6B14x", aggression, courage, 50, 3, 0, helps)),  # Average energy, commits no crime
            *(row for name in packages for row in one(b"PKID", name)),
            (b"CNAM", numbers("I", self.raw(job) if job else trade)), (b"FULL", text(called)),
            *([(b"SHRT", text(short))] if short else []), (b"DATA", b""),
            (b"DNAM", bytes([15] * 18 + [0] * 18) + numbers("4HfB3x", 50, 50, 50, 0, 0, 1)),  # The game improves them
            *one(b"ZNAM", style), (b"NAM5", b"\xff\0"), (b"NAM6", donor.fields[b"NAM6"][0]),
            (b"NAM7", donor.fields[b"NAM7"][0]),
            (b"NAM8", numbers("I", 1)), *one(b"DOFT", outfit), *one(b"SOFT", sleepwear), *one(b"DPLT", fallback),
            *one(b"CRIF", crime), (b"QNAM", bytes(12))]
        self.plugin.add(b"NPC_", int(id, 16), name, fields, **self.builder.attach(scripts))
        self.builder.each([placed], self.stand, person=name)

    def stand(self, name, id, cell, at, heading, person, links=()):
        """Where a person is at the beginning. links are [what] or [what, keyword], as to the first stop of a round."""
        self.plugin.place(self.raw(cell), int(id, 16), self.raw(person), at, (0, 0, radians(heading) % tau),
                          kind=b"ACHR", persistent=True, extra=[self.link(*link) for link in links])


# Check

# The value that decides whether a package of these stock templates locks or unlocks doors. No others can
DOORS = {0x019714: 21, 0x03DC58: 21, 0x019717: 15, 0x0DD745: 15, **dict.fromkeys(
    (0x01C254, 0x05FAD4, 0x0604EE, 0x06434E, 0x068B86, 0x06C872, 0x06C873), 14)}
DOOR_FLAGS = 0xC0  # The same for any package, at its beginning and at its end
ELSEWHERE = {b"Location\0", b"SingleRef\0", b"TargetSelector\0", b"Topic\0"}  # Values that are not in CNAM
TRACKS_CRIME = 0x40  # Without this flag a faction hears of nothing


def _number(fields, tag):
    """The form in a field, or 0 without that field."""
    return int.from_bytes(fields.get(tag, [b""])[0][:4], "little")


def borrows_face(fields):
    """Whether the face, and the voice with it, comes from the person named as template."""
    return struct.unpack_from("<H", fields[b"ACBS"][0], 18)[0] & FACE


def _check_face(fields, known, files):
    """Refuse a face that the game would show black or exchange, and one whose owner drops loot."""
    donor = known.get(_number(fields, b"TPLT"))
    if donor is None or not borrows_face(fields) or borrows_face(donor):
        raise ValueError("has to borrow the face of somebody who has one of his own")
    if files and FACE_FILE.format(_number(fields, b"TPLT")) not in files:
        raise ValueError("has a face that the game has no file for")
    if b"VTCK" not in donor or any(donor[tag] != fields.get(tag) for tag in (b"RNAM", b"VTCK")):
        raise ValueError("has another race or voice than the face")
    if _number(donor, b"INAM"):
        raise ValueError("would leave the loot of the face's owner behind when he dies")
    while _number(donor, b"TPLT"):
        donor = known.get(_number(donor, b"TPLT"))
        if donor is None:  # The game would put a random person there
            raise ValueError("has a face that ends in a leveled list")


def _fits(fields, hour, switches, links):
    """Whether a package runs at this hour. None if only the game can tell.

    switches has the value of every global that counts, and links the keywords of what the person is linked to.
    Without the link by which a package names its place, it leads nowhere.
    """
    def answer(function, first, compare, value, second, of, either):
        known = {"GetGlobalValue": switches.get(first), "HasLinkedRef": first in links}.get(function)
        if known is not None and of == 0 and not isinstance(value, Form):
            return COMPARE[compare](known, value)

    month, weekday, date, start, minute, minutes = struct.unpack("<bbBbb3xi", fields[b"PSDT"][0])
    needs = [True if month < 0 and weekday < 0 and not date else None,
             start < 0 or (60 * (hour - start) - max(minute, 0)) % 1440 < minutes]
    needs += [Form.from_bytes(place[4:8], "little") in links for tag, ways in PLACES.values()
              for place in fields.get(tag, ()) if place[0] in (ways.get("near_link"), ways.get("the_link"))]
    for block in esp.blocks(map(esp.read_condition, fields.get(b"CTDA", ()))):
        answers = [answer(*ask) for ask in block]
        needs.append(True in answers or (None if None in answers else False))
    return False if False in needs else None if None in needs else True


def _check_day(fields, known, links, switches):
    """Refuse a package that works doors or never has its turn, and an hour without a package.

    A door that a script has locked would be open again as soon as such a person comes by. The hours have to be full
    while a global of ours is 0, 1 or a value that the packages ask for, whatever the answers to other questions are.
    """
    forms = [int.from_bytes(row, "little") for row in fields.get(b"PKID", ())]
    packages, values, used = [known[form] for form in forms], {}, set()
    for form, package in zip(forms, packages):
        if _works_doors(package):
            raise ValueError(f"would lock or unlock doors with {form:08X}")
        if package[b"PKDT"][0][4] != INSTANCE or b"QNAM" in package:
            raise ValueError(f"cannot have {form:08X}, which is a template or belongs to a quest")
        for function, first, compare, value, *_ in map(esp.read_condition, package.get(b"CTDA", ())):
            if function == "GetGlobalValue" and first in switches and not isinstance(value, Form):
                beyond = {"<=": 1, ">": 1, ">=": -1, "<": -1}.get(compare, 0)  # The nearest value with the other answer
                values.setdefault(first, {0, 1}).update((value, max(0, value + beyond)))
    for state in product(*values.values()):
        state = dict(zip(values, state))
        for hour in range(24):
            runs = [_fits(package, hour, state, links) for package in packages]
            if True in runs:
                runs = runs[:runs.index(True) + 1]  # No other gets a turn
            elif not _number(fields, b"DPLT"):  # A list of packages for all other times
                rest = " and ".join(f"{switches[form]} is {value:g}" for form, value in state.items())
                raise ValueError(f"has no package at {hour}:00" + (f" while {rest}" if rest else ""))
            used |= {form for form, fits in zip(forms, runs) if fits is not False}
    # The first one that fits at any time may wait for ever. It is there for values that nobody has thought of
    net = next((form for form, package in zip(forms, packages)
                if all(_fits(package, hour, {}, links) for hour in range(24))), None)
    idle = [f"{form:08X}" for form in forms if form not in used | {net}]
    if idle:
        raise ValueError(f"never comes to {', '.join(idle)}, because others fit first or a link is missing")


def _works_doors(fields):
    """Whether a package locks or unlocks the doors that belong to the person or to one of his factions."""
    if _number(fields, b"PKDT") & DOOR_FLAGS:
        return True
    number = DOORS.get(struct.unpack("<III", fields[b"PKCU"][0])[1])
    if number is None:
        return False
    numbered = [payload[0] for payload in fields[b"UNAM"]]
    if number not in numbered:  # Then the template's own value counts
        return True
    plain = [i for i, sort in enumerate(fields[b"ANAM"][:len(numbered)]) if sort not in ELSEWHERE]
    values = fields[b"CNAM"][-len(plain):]  # A combat style can stand before them
    return values[plain.index(numbered.index(number))] != b"\0"


def _check_template(fields, known):
    """Refuse a package that hands over other values than its template takes."""
    count, base, version = struct.unpack("<III", fields[b"PKCU"][0])
    offered = known[base]
    size, _, newest = struct.unpack("<III", offered[b"PKCU"][0])
    sorts = dict(zip(offered[b"UNAM"][:size], offered[b"ANAM"]))  # More of both follows in the template
    if version != newest or count != size or sorted(fields[b"UNAM"]) != sorted(sorts):
        raise ValueError(f"does not fit version {newest} of its template")
    if fields[b"ANAM"] != [sorts[number] for number in fields[b"UNAM"]]:
        raise ValueError("gives its template a value of the wrong sort")


def check(data, skyrim):
    """Read the finished plugin again and compare its people with the game. Returns the contents.

    Refuses people who would stand there with a black face or with nothing to do, packages that would never run, and
    crimes that nobody would hear of. skyrim is the path of Skyrim.esm, which has to be the first master.
    """
    found = esp.check(data, skyrim)
    known = {int(row.key[-8:], 16): row.fields for row in iter_records([skyrim], {b"NPC_", b"PACK", b"FACT"})}
    known |= {row.id: row.grouped() for row in found.records}
    files = {file for path in skyrim.parent.glob("Skyrim - Meshes*.bsa") for file in archived(path)}
    switches, links = {Form(row.id): row.name for row in found.records if row.kind == b"GLOB"}, {}
    for row in found.records:
        if row.kind == b"ACHR":
            links.setdefault(row.number(b"NAME"), set()).update(
                Form.from_bytes(link[:4], "little") for link in known[row.id].get(b"XLKR", ()))
    for row in found.records:
        if row.id >> 24 != len(found.masters):  # Changed people of the game keep their own faces and days
            continue
        fields, crime = known[row.id], row.number(b"CRIF")
        try:
            if row.kind == b"NPC_" and struct.unpack_from("<I", row.first(b"ACBS"))[0] & 0x08:
                continue  # A nameless guard. The game rolls one
            if row.kind == b"NPC_":
                _check_face(fields, known, files)
                _check_day(fields, known, links.get(row.id, ()), switches)
                if crime and not _number(known[crime], b"DATA") & TRACKS_CRIME:
                    raise ValueError(f"tells crimes to {crime:08X}, a faction that takes no notice of them")
            elif row.kind == b"PACK":
                _check_template(fields, known)
        except ValueError as error:
            raise ValueError(f"{row} {error}") from error
    return found
