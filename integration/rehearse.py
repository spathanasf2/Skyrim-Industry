"""Play the finished plugins in the simulated game of fake_game.py, without starting Skyrim.

    python -m integration.rehearse probe     what the live probe would write
    python -m integration.rehearse battery   the ten branches, repeated in branch.py
    python -m integration.rehearse tour      a walk through the finished mod
    python -m integration.rehearse days      and so on with every other test of live.py

The world is read back from the plugin's own bytes and the scripts come from the stock
compiler. A property that points at the wrong box therefore shows up here as it would in the
game. What only the engine can answer stays open until the live test. Needs the Creation Kit.

People and conversations are read the same way:

    game = world(files, scripts, skyrim=data / "Skyrim.esm").game
    game.play_until(lambda: game.person("Tam").way)      # fake_people.py tells more
    speak_to(game, game.person("Orla")).offers           # and so does fake_talk.py
"""

import argparse
from fractions import Fraction
import functools
import hashlib
import io
import math
import re
from pathlib import Path
import struct
import sys
import wave

from integration import esp, live, pex, session
from integration.branch_plugin import PUBLIC
from integration.build_counter import installed_game
from integration.compile import SOURCES, build_scripts
from integration.fake_game import (Activator, Cell, Container, Door, FakeGame, Flora, Form, FormList, Furniture,
                                   GlobalVariable, Item, Keyword, Message, MiscObject, ObjectReference, Perk, Quest,
                                   ReferenceAlias, Static, Weapon, WICourierScript, WorldSpace)
from integration.fake_people import CARRIED, CLASSES, SPEEDS, Actor, ActorBase, Doors, Faction, Package
from integration.fake_talk import Ask, Topic, TopicInfo
from integration.people import BORROWS, OWN_SPEED, PLACES, PROTECTED, TEMPLATES, UNIQUE
from integration.talk import FLAGS, GOES_ON, KINDS as OCCASIONS, OFFERS, RECORDING
from integration.test_plugins import KINDS
from records import DELETED, headers, iter_records


BUILD = Path(__file__).resolve().parents[1] / "build" / "rehearsal"
WEIGHTS = {0x05ACE4: 1, 0x012EB7: 9}  # An iron ingot and an iron sword
SIMPLE = {b"CONT": Container, b"ACTI": Activator, b"DOOR": Door, b"MISC": MiscObject, b"WEAP": Weapon, **CARRIED,
          b"GLOB": GlobalVariable, b"CELL": Cell, b"WRLD": WorldSpace, b"KYWD": Keyword, b"FLST": FormList,
          b"FACT": Faction, b"REFR": ObjectReference, b"ACHR": Actor, b"NPC_": ActorBase, b"PACK": Package,
          b"QUST": Quest, b"DIAL": Topic, b"INFO": TopicInfo, b"PERK": Perk, b"STAT": Static, b"FURN": Furniture,
          b"FLOR": Flora}
SCRIPTED = {0x039F82: WICourierScript}  # Stock quests whose own script ours calls
# No script can move things of these kinds, unless they are markers. Read in SkyrimSE.exe, and tried with a floor
FIXED, MARKER = {b"STAT", b"SCOL", b"TREE", b"FLOR", b"FURN"}, 0x800000  # The flag counts for a STAT only
PRICED = {b"MISC", b"KEYM", b"WEAP", b"ARMO", b"INGR"}  # Their DATA begins with the price and the weight
INDIRECT = {b"WRLD", b"NPC_", b"PACK", b"FLST", b"GLOB"}  # Stock forms that are needed because of another one
ESSENTIAL, GROWS = 0x02, 0x80  # Flags of a person, whose level can follow the player's
# What somebody does who has arrived with a package of these templates: (sits, sleeps), each 3 for yes. Assumed
POSTURES = {0x019714: (3, 0), 0x0A9277: (3, 0), 0x019717: (0, 3)}  # Eat, SitTarget, Sleep
WAYS = {(tag, number): way for tag, ways in PLACES.values() for way, number in ways.items()}


def compiled(names):
    """Our scripts by name. Each is compiled once for each state of its own source and of those that it mentions, so
    somebody who works on another script at the same time costs nobody else a minute."""
    ours, found = {path.stem.lower(): path for path in SOURCES.glob("*.psc")}, {}
    texts = {}

    def needs(name, seen):
        if name in ours and name not in seen:
            seen.add(name)
            texts.setdefault(name, ours[name].read_bytes())
            for word in {word.lower() for word in re.findall(r"\w+", texts[name].decode("ascii"))} & ours.keys():
                needs(word, seen)
        return seen

    for name in names:
        digest = hashlib.sha256()
        for other in sorted(needs(name.lower(), set())):
            digest.update(other.encode() + b"\0" + texts[other] + b"\0")
        folder = BUILD / f"{name}-{digest.hexdigest()[:12]}"
        if not (folder / f"{name}.pex").is_file():
            build_scripts([name], folder)
        found[name] = pex.read((folder / f"{name}.pex").read_bytes())
    return found


def stock(path, named):
    """What Skyrim.esm knows about these forms and about others that they need, such as the way of a stock package.

    Returns it as a plugin of its own, then every door that leads to another cell, for Doors, and the kind and flags of
    each named form. Of stock people it tells where they are and who they are, but not what they do all day or carry.
    Scripts of the stock game are left out everywhere. Reading takes seconds, so the last answers are kept.
    """
    return _stock(path, path.stat().st_mtime_ns, frozenset(named))


@functools.lru_cache(maxsize=8)
def _stock(path, changed, named):
    held, lands, cell = {}, {}, 0
    for record in iter_records([path], {b"CELL", b"REFR", b"ACHR", *INDIRECT, *PRICED}):
        number, groups = int(record.key[-8:], 16), ()
        if record.kind == b"CELL":  # What stands in it follows. Outdoors one cell stands for its whole world
            if record.world_id and record.flags & esp.PERSISTENT_FLAG:
                lands[record.world_id] = number
            cell = lands.get(record.world_id, number)
            groups = ((esp.WORLD, record.world_id),) if record.world_id else ()
        elif record.kind in esp.PLACED:
            groups = ((esp.CELL, cell),)
        if number in named or record.kind in INDIRECT or record.flags & esp.PERSISTENT_FLAG or number == cell:
            fields = [(tag, data) for tag, rows in record.fields.items() for data in rows if tag != b"VMAD" and (
                record.kind != b"NPC_" or tag not in (b"PKID", b"DPLT", b"CNTO", b"FULL", b"SHRT"))]
            held[number] = esp.Record(record.kind, number, fields, record.flags, groups=groups)
    needed, todo = {}, list(named)
    while todo:
        number = todo.pop()
        if number in held and number not in needed and not held[number].flags & DELETED:
            needed[number] = held[number]
            todo += _needs(held[number])
    doors = []
    for record in held.values():
        there, *arrival = struct.unpack_from("<I3f", record.first(b"XTEL") or bytes(16))
        if there in held and not record.flags & (DELETED | esp.DISABLED_FLAG):
            doors.append((dict(record.groups)[esp.CELL], struct.unpack_from("<3f", record.first(b"DATA")),
                          dict(held[there].groups)[esp.CELL], tuple(arrival)))
    bases = {record.number(b"NAME") for record in needed.values() if record.kind == b"REFR"}
    return esp.Contents(esp.Record(b"TES4", 0, []), list(needed.values())), doors, headers(path, named | bases)


def _needs(record):
    """The numbers of the forms without which a record of the stock game means nothing here."""
    for _, label in record.groups:
        yield label
    for tag, data in record.fields:
        if (record.kind, tag) in ((b"ACHR", b"NAME"), (b"WRLD", b"WNAM"), (b"FLST", b"LNAM")):
            yield int.from_bytes(data, "little")
        elif tag == b"XLKR" or record.kind == b"PACK" and tag in (b"PLDT", b"PTDA"):
            yield int.from_bytes(data[4:8], "little")
        elif record.kind == b"PACK" and tag == b"CTDA":
            _, what, _, value, _, of, _ = esp.read_condition(data)
            yield from (form for form in (what, value, of) if isinstance(form, esp.Form))


class World:
    """Fills a simulated game with what plugin files contain. forms finds an object by file and number."""

    def __init__(self, plugins, scripts, skyrim=None, **options):
        """plugins are the bytes of each file by name, in load order. skyrim is the path of Skyrim.esm. Without it
        nobody knows where stock things are and what stock people and packages are like. It takes seconds to read, so
        it stays closed if nobody lives or speaks in the plugins."""
        classes = options.pop("classes", CLASSES)  # A test can bring one of its own in place of ours
        named = {kind.__name__ for kind in classes}
        self.game = FakeGame(scripts.values(), classes=(*classes, *(kind for kind in CLASSES if kind.__name__ not in named)),
                             **options)
        self.game.add(GlobalVariable("Survival_PlayerHasBeenPrompted"), 0x8DF, "ccqdrsse001-survivalmode.esl")
        self.forms = {("skyrim.esm", thing.id): thing for thing in self.game.forms.values()}
        self.files = {name.lower(): esp.load(data) for name, data in plugins.items()}
        self.kinds, doors = {number: (kind, 0) for number, kind in KINDS.items()}, []
        records = [record for contents in self.files.values() for record in contents.records]
        if skyrim and any(record.kind in (b"ACHR", b"INFO") for record in records):
            held, others, kinds = stock(Path(skyrim), esp.foreign(records))
            doors += others
            self.files, self.kinds = {"skyrim.esm": held, **self.files}, {**self.kinds, **kinds}
        # A property can point at any object and its script, so each step finishes before the next
        for step in (self._create, self._furnish, self._ask, self._attach, self._fill):
            for name, contents in self.files.items():
                self.masters = [*(master.lower() for master in contents.masters), name]
                self.maps = {dict(record.groups)[esp.CELL] for record in contents.records if record.kind == b"NAVM"}
                for record in contents.records:
                    step(record)
        for thing in [thing for thing in self.forms.values() if getattr(thing, "follows", None)]:
            if thing.follows.follows:
                raise ValueError(f"{thing} follows {thing.follows}, which follows something itself. Not simulated")
            thing.disabled = thing.follows.disabled != thing.against
        for door in [thing for thing in self.forms.values() if getattr(thing, "leads_to", None)]:
            there, arrival = door.leads_to
            for one in door.with_one_lock():
                one.locked = one.locked or door.locked
            if there.cell and there.cell.mapped:
                doors.append((door.cell.id, door.position, there.cell.id, arrival))
        self.game.doors = Doors(doors)
        for person in self.game.living:
            person.begin(self.game)
        self.game.new_game()

    def key(self, raw):
        """A raw ID of the file being read as (file, number)."""
        return self.masters[min(raw >> 24, len(self.masters) - 1)], raw & 0xFFFFFF

    def form(self, raw, kind=None):
        """The object behind a raw ID. Forms of the stock game appear when something names them.
        kind is what the use of a stock form tells about it."""
        file, number = key = self.key(raw)
        if key not in self.forms:
            if file != "skyrim.esm":
                raise ValueError(f"{file} has no form {number:06X}")
            known = self.kinds.get(number, (None, 0))
            kind = SCRIPTED.get(number) or SIMPLE.get(known[0]) or kind or Form
            self.forms[key] = made = self.game.add(kind(f"stock {number:06X}"), number, file)
            made.fixed, made.weight = _fixed(*known), WEIGHTS.get(number)
            if isinstance(made, Actor):
                made.base = self.game.add(ActorBase(f"record of {made.name}"), file=None)
            elif isinstance(made, Quest):
                made.running = None  # The player can be anywhere in its story
        return self.forms[key]

    def named(self, record, tag, kind=None):
        """The object that a field names, or None without the field or with a zero in it."""
        return self.form(record.number(tag), kind) if record.number(tag) else None

    def _create(self, record):
        file, number = key = self.key(record.id)
        if key in self.forms:  # A changed form of the stock game
            return
        own = file != "skyrim.esm"
        name = own and record.name or f"{record.kind.decode() if own else 'stock'} {number:06X}"
        name += f" of {file}" if name in self.game.names else ""  # Two plugins can use the same number
        if record.kind == b"QUST":
            flags, priority = struct.unpack_from("<HB", record.first(b"DNAM"))
            kind = Quest if own else SCRIPTED.get(number, Quest)
            thing = kind(name, bool(flags & 1), bool(flags & esp.ONCE))
            thing.priority = priority
        elif record.kind == b"MESG":
            thing = Message(name, record.text(b"DESC"),
                            [data[:-1].decode("cp1252") for tag, data in record.fields if tag == b"ITXT"],
                            bool(record.number(b"DNAM") & 1))
        elif record.kind == b"GLOB":
            thing = GlobalVariable(name, struct.unpack("<f", record.first(b"FLTV"))[0])
        else:
            thing = SIMPLE.get(record.kind, Form)(name)
            thing.fixed = _fixed(record.kind, record.flags)
        self.forms[key] = self.game.add(thing, number, file)

    def _furnish(self, record):
        """Give everything what its record says about it."""
        thing, kind = self.form(record.id), record.kind
        if kind in (b"REFR", b"ACHR"):
            self._place(record, thing)
        elif kind == b"QUST":
            thing.figures = {self.form(struct.unpack("<I", data)[0], GlobalVariable): 0.0
                             for tag, data in record.fields if tag == b"QTGL"}
            thing.objectives = {int.from_bytes(data, "little") for tag, data in record.fields if tag == b"QOBJ"}
            number = None
            for tag, data in record.fields:
                if tag == b"ALST":
                    number = struct.unpack("<I", data)[0]
                elif tag == b"ALFR":
                    held = self.form(struct.unpack("<I", data)[0], ObjectReference)
                    alias = ReferenceAlias(f"{thing.name} alias {number}", thing, held)
                    self.forms[(*self.key(record.id), number)] = thing.aliases[number] = self.game.add(alias)
                elif tag == b"ALPC":
                    alias.packages = *alias.packages, self.form(struct.unpack("<I", data)[0], Package)
                    held.aliases = *(one for one in held.aliases if one is not alias), alias
        elif kind == b"CELL":
            thing.world = self.form(dict(record.groups)[esp.WORLD], WorldSpace) if esp.WORLD in dict(
                record.groups) else None
            thing.public = bool(record.number(b"DATA") & PUBLIC)
            thing.owner = self.named(record, b"XOWN", Faction)
            thing.mapped = record.id in self.maps or record.id >> 24 != len(self.masters) - 1 or len(self.masters) == 1
        elif kind == b"WRLD":
            thing.parent = self.named(record, b"WNAM", WorldSpace)
        elif kind == b"FLST":
            thing.forms[:] = [self.form(int.from_bytes(data, "little")) for tag, data in record.fields
                              if tag == b"LNAM"]
        elif kind in PRICED:
            thing.price, thing.weight = struct.unpack_from("<If", record.first(b"DATA"))
        elif kind == b"NPC_":
            self._describe(record, thing)
        elif kind == b"PACK":
            self._plan(record, thing)
        elif kind == b"DLBR":
            self.named(record, b"SNAM").offer = {number: offer for offer, number in OFFERS.items()}[
                record.number(b"DNAM")]
        elif kind == b"DIAL":
            thing.quest, thing.says = self.named(record, b"QNAM", Quest), record.text(b"FULL")
            thing.kind = {tag: name for name, (tag, *_) in OCCASIONS.items()}.get(record.first(b"SNAM"))
            thing.priority = struct.unpack("<f", record.first(b"PNAM"))[0]
        elif kind == b"INFO":
            self._answer(record, thing)

    def _place(self, record, thing):
        thing.base = self.form(record.number(b"NAME"), (
            ActorBase if record.kind == b"ACHR" else Door if record.first(b"XTEL") else None))
        thing.cell = self.form(dict(record.groups)[esp.CELL], Cell)
        *position, _, _, turn = struct.unpack("<6f", record.first(b"DATA"))
        thing.position, thing.heading = tuple(position), math.degrees(turn) % 360
        if record.kind == b"ACHR":
            thing.level = None  # Until the record of the person says it
        thing.disabled = bool(record.flags & esp.DISABLED_FLAG)
        if record.first(b"XESP") and self.masters[-1] != "skyrim.esm":  # What a stock thing follows is not known here
            there, against = struct.unpack("<II", record.first(b"XESP"))
            thing.follows, thing.against = self.form(there, ObjectReference), bool(against & 1)
        thing.locked, thing.level_of_lock = record.first(b"XLOC") is not None, (record.first(b"XLOC") or b"\0")[0]
        thing.owner = self.named(record, b"XOWN", Faction)
        for keyword, there in (struct.unpack("<II", data) for tag, data in record.fields if tag == b"XLKR"):
            thing.links[self.form(keyword, Keyword) if keyword else None] = self.form(there, ObjectReference)
        if record.first(b"XMRK") is not None:
            thing.marker = struct.unpack("<f", record.first(b"XRDS"))[0]
        if record.first(b"XTEL"):
            there, *at = struct.unpack_from("<I3f", record.first(b"XTEL"))
            if self.masters[-1] != "skyrim.esm" or self.key(there) in self.forms:  # A stock door may lead nowhere here
                thing.leads_to = self.form(there, ObjectReference), tuple(at)

    def _describe(self, record, base):
        flags, level, borrowed = struct.unpack_from("<I4xH8xH", record.first(b"ACBS"))
        base.unique, base.protected, base.essential = (bool(flags & bit) for bit in (UNIQUE, PROTECTED, ESSENTIAL))
        base.level = None if flags & GROWS or borrowed & BORROWS["stats"] else level
        base.called = tuple(filter(None, (record.text(tag) for tag in (b"FULL", b"SHRT"))))
        base.crime, base.voice = self.named(record, b"CRIF", Faction), self.named(record, b"VTCK")
        base.packages, base.factions, base.carries = [], {}, []
        if record.first(b"DPLT"):
            base.fallback = self.named(record, b"DPLT", FormList).forms
        for tag, data in record.fields:
            if tag == b"PKID":
                base.packages.append(self.form(int.from_bytes(data, "little"), Package))
            elif tag == b"SNAM":
                faction, rank = struct.unpack_from("<Ib", data)
                base.factions[self.form(faction, Faction)] = rank
            elif tag == b"CNTO":
                item, count = struct.unpack("<Ii", data)
                item = self.form(item, MiscObject)
                if not isinstance(item, Item):
                    raise ValueError(f"what {base} gets out of {item} is left to chance")
                base.carries.append((item, count))

    def _plan(self, record, package):
        """When a package runs, how fast, and where it leads: to the first place or person among its values."""
        month, weekday, date, hour, minute, package.minutes = struct.unpack("<bbBbb3xi", record.first(b"PSDT"))
        if month >= 0 or weekday >= 0 or date:
            package.unknown = "runs on certain days only, and nobody here knows the date"
        package.start = None if hour < 0 else 60 * hour + max(minute, 0)
        flags, _, _, speed = struct.unpack_from("<IBBB", record.first(b"PKDT"))
        package.speed = SPEEDS[speed if flags & OWN_SPEED else 0]
        template = struct.unpack("<III", record.first(b"PKCU"))[1]
        package.trip, package.posture = template == TEMPLATES["Travel"][0], POSTURES.get(template, (0, 0))
        sort = next((data[:-1].decode() for tag, data in record.fields if tag == b"ANAM"
                     and data[:-1].decode() in PLACES), None)
        if sort:
            how, form, radius = struct.unpack("<iIi", record.first(PLACES[sort][0]))
            way = WAYS.get((PLACES[sort][0], how))
            if way is None:
                package.unknown = f"leads to a place of the sort {how}, which is not simulated"
            else:
                kind = Cell if way == "in_cell" else Keyword if way.endswith("link") else ObjectReference
                package.place = way, self.form(form, kind) if form else None, radius
        package.calls = _calls(record)

    def _answer(self, record, answer):
        flags, rest = struct.unpack("<HH", record.first(b"ENAM"))
        answer.topic = self.form(dict(record.groups)[esp.TOPIC])
        answer.topic.answers.append(answer)
        answer.flags = {name for name, bit in {**FLAGS, "goes on": GOES_ON}.items() if flags & bit}
        answer.hours, answer.says = rest * 24 / 65535, record.text(b"RNAM")
        answer.line = record.number(b"DNAM") or None
        answer.words = [data[:-1].decode("cp1252") for tag, data in record.fields if tag == b"NAM1"]
        answer.then = [self.form(int.from_bytes(data, "little")) for tag, data in record.fields if tag == b"TCLT"]
        answer.calls = _calls(record)

    def _ask(self, record):
        """The conditions of quests, packages and answers."""
        if record.kind not in (b"QUST", b"PACK", b"INFO"):
            return
        thing, asks = self.form(record.id), []
        for tag, data in record.fields:
            if tag == b"NEXT":  # Those of aliases follow
                break
            if tag != b"CTDA":
                continue
            name, what, compare, value, second, of, either = esp.read_condition(data)
            kinds = esp.FUNCTIONS.get(name, (0, ()))[1]
            if of is None:
                raise ValueError(f"{thing} asks about somebody who is not known here")
            if name == "GetIsAliasRef":
                quest = thing.topic.quest if record.kind == b"INFO" else thing
                if what not in quest.aliases:
                    raise ValueError(f"{thing} asks about alias {what}, which {quest} does not have")
                what = quest.aliases[what]
            elif isinstance(what, esp.Form) and what:
                what = self.form(what, SIMPLE.get(kinds[0]))
            elif kinds != (b"#",):
                what = None
            asks.append(Ask(name, what, esp.COMPARE[compare], (
                self.form(value, GlobalVariable) if isinstance(value, esp.Form) else value), second, (
                self.form(of, ObjectReference) if of else None), either))
        thing.asks = asks

    def _scripts(self, record):
        """Yields (object, script). Scripts of a base object belong to each of its placed copies, and those of a book
        to the copy that somebody holds in his hand to read it. It is called "<name> in hand"."""
        payload = record.first(b"VMAD")
        if payload is None:
            return
        found, thing = esp.read_scripts(record.kind, payload), self.form(record.id)
        if self.key(record.id)[0] == "skyrim.esm":  # We only change it. Scripts of the game are not known here
            found.scripts = [row for row in found.scripts if row.name.lower() in self.game.program.scripts]
        if record.kind in (b"ACTI", b"CONT", b"DOOR", b"NPC_"):
            owners = [row for row in self.forms.values() if isinstance(row, ObjectReference) and row.base is thing]
        elif record.kind == b"BOOK":
            name = f"{thing.name} in hand"
            owners = [self.game.names.get(name) or self.game.add(ObjectReference(name, thing), file=None)]
        else:
            owners = [thing]
        yield from ((owner, row) for owner in owners for row in found.scripts)
        for alias, rows in found.aliases:
            yield from ((self.value(alias), row) for row in rows)

    def _attach(self, record):
        for owner, row in self._scripts(record):
            self.game.attach(owner, row.name)

    def _fill(self, record):
        for owner, row in self._scripts(record):
            for name, item in row.properties.items():
                declared = self.game.program.property(row.name.lower(), name.lower())[1]
                kind = declared and self.game.kinds.get(declared.type.lower().removesuffix("[]"))
                self.game.fill(owner, row.name, **{name: self.value(item, kind)})

    def value(self, item, kind=None):
        """The value of a script property. kind is the engine type that the script declares for it."""
        if isinstance(item, list):
            return [self.value(row, kind) for row in item]
        if isinstance(item, esp.AliasOf):
            return self.forms[(*self.key(item.quest), item.number)]
        if not isinstance(item, esp.Form):
            return item
        return self.form(item, kind) if item else None  # Zero is an empty place in a list


def _fixed(kind, flags):
    """Whether the game refuses to move what is made of a form of this kind."""
    return kind in FIXED and not (kind == b"STAT" and flags & MARKER)


def _calls(record):
    """The functions that the game calls at certain moments, as {moment: (script, function)}."""
    payload = record.first(b"VMAD")
    found = esp.read_scripts(record.kind, payload).fragments if payload else None
    moments = [bit for bit in (esp.BEGIN, esp.END, esp.CHANGE) if found and found.events & bit]
    return {moment: (script, function) for moment, (_, script, function) in zip(moments, found.calls if found else ())}


def world(files, scripts, skyrim=None, **options):
    """A running game from {path below Data: bytes}, as the test builders return it. See World for skyrim, and
    FakeGame for the options."""
    made = World({path: data for path, data in files.items() if path.lower().endswith(".esp")}, scripts, skyrim,
                 **options)
    for path, data in files.items():
        found = RECORDING.fullmatch(path.lower())
        if found:
            plugin, _, answer, number = found.groups()
            with wave.open(io.BytesIO(data)) as sound:
                made.forms[plugin, int(answer, 16)].recorded[int(number)] = Fraction(
                    sound.getnframes(), sound.getframerate())
    return made


def finish(game, seconds=100_000):
    """Let real time pass until a script quits the game. The player's death loads the last save.

    Returns every line of each closed log, by its lower-case name, through all lives.
    """
    logs = {}
    while True:
        while not game.over:
            if game.clocks["real"] > seconds:
                raise ValueError(f"still running after {seconds} seconds")
            if not game.turn():
                game.pass_time()
        for title, lines in game.closed_logs:
            logs.setdefault(title, []).extend(lines)
        if not game.dead:
            return logs
        game = game.revive()


def packed(files):
    """The scripts by name that lie compiled among the files of a release."""
    return {Path(path).stem: pex.read(data) for path, data in files.items() if path.lower().endswith(".pex")}


def prepared(test, files, scripts, **options):
    """The simulated game with the files of a live test, before the first script runs. A test that plays an earlier
    release brings the scripts of that release among its files."""
    made = world(files, {**packed(files), **scripts}, installed_game() / "Data" / "Skyrim.esm",
                 **{**test.simulated, **options})
    if test.prepare:
        test.prepare(made)
    made.game.player.values["carryweight"] = 300.0
    made.game.choices.extend(test.answers)
    return made


def play(name, choices=None, **options):
    """Run a live test with the simulated game in place of Skyrim. Returns its exit code and its log. choices are those
    that the builder of its files takes."""
    test, logs = live.find(name), []
    scripts = compiled(test.scripts)

    def run(spec):
        lines = finish(prepared(test, spec.files, scripts, **options).game).get(spec.log.lower(), [])
        logs.append("\n".join(lines))
        done = bool(lines) and spec.sentinel in lines[-1].lower()
        return session.Result(spec.name, Path("simulated"), "finished" if done else "ended early", lines=lines)

    return live.play(name, run, lambda test: test.files(scripts, **(choices or {}))), logs[0]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("test", choices=(*live.TESTS, *live.STORIES))
    parser.add_argument("--seed", type=int, help="let scripts take turns at random, repeatably")
    parser.add_argument("--pace", type=Fraction, default=0, metavar="SECONDS",
                        help="time that passes twice in every call to the engine, for example 1/60")
    parser.add_argument("--frame", type=Fraction, default=0, metavar="SECONDS",
                        help="time of a call that has to wait for the next frame, 0.016 in the live probe")
    parser.add_argument("--light", action="store_true", help="let coin weigh nothing in the weeks")
    args = parser.parse_args()
    if args.light and args.test != "weeks":
        parser.error("only the weeks can do without the weight of coin")
    try:
        return play(args.test, {"weight": 0} if args.light else None, seed=args.seed, pace=args.pace, frame=args.frame)[0]
    except ValueError as error:
        parser.error(str(error))


# They teach the classes above what gold on the ground, beds for rent and people whom a quest calls away need
from integration import fake_ground, fake_inns, fake_payday  # noqa: E402, F401


if __name__ == "__main__":
    from integration import rehearse  # The one that has been taught, and not this copy of it

    sys.exit(rehearse.main())
