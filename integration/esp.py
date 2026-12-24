"""Write and strictly read the small Skyrim SE plugins this project builds.

The caller chooses every form ID. Saves refer to forms by number, so a number must never
move between builds. Every build is decoded again and checked before it is returned.

Layouts, flag bits and field order were taken from the 80 official files of Skyrim SE
1.7.104. records.py reads those files and supplies the records to override.
"""

from dataclasses import dataclass, field
import math
import re
import struct
import zlib

from records import COMPRESSED, DELETED


VERSION = 44  # Layout of every record written here
HEADER = "4sIIIIHH"  # The first 24 bytes of every record and every group
FIRST_ID, LAST_ID = 0x800, 0xFFFFFE  # Lower numbers belong to the engine
PLAYER = "Skyrim.esm:00000014"  # Placed by the engine itself, so no file holds a record for it
PERSISTENT_FLAG, DISABLED_FLAG = 0x400, 0x800  # A disabled reference starts out invisible
LOCALIZED = 0x80  # Header flag of a file that keeps its texts in separate tables
# Quest flags. 0x001 marks exactly the 330 quests listed in skyrim.seq. The engine starts those with
# 0x010, which is all but one of them. 0x100 is on all 20 numbered main quests and on no repeatable job.
START, ONCE = 0x011, 0x100

# Top-level record kinds in the order that the official files keep.
KINDS = tuple(kind.encode() for kind in (
    "GMST KYWD LCRT AACT TXST GLOB CLAS FACT HDPT HAIR EYES RACE SOUN ASPC MGEF SCPT LTEX ENCH SPEL SCRL "
    "ACTI TACT ARMO BOOK CONT DOOR INGR LIGH MISC APPA STAT SCOL MSTT PWAT GRAS TREE CLDC FLOR FURN WEAP "
    "AMMO NPC_ LVLN KEYM ALCH IDLM COBJ PROJ HAZD SLGM LVLI WTHR CLMT SPGD RFCT REGN NAVI CELL WRLD DIAL "
    "QUST IDLE PACK CSTY LSCR LVSP ANIO WATR EFSH EXPL DEBR IMGS IMAD FLST PERK BPTD ADDN AVIF CAMS CPTH "
    "VTYP MATT IPCT IPDS ARMA ECZN LCTN MESG RGDL DOBJ LGTM MUSC FSTP FSTS SMBN SMQN SMEN DLBR MUST DLVW "
    "WOOP SHOU EQUP RELA SCEN ASTP OTFT ARTO MATO MOVT SNDR DUAL SNCT SOPM COLL CLFM REVB VOLI").split())
PLACED = tuple(b"REFR ACHR PGRE PHZD PMIS PARW PBEA PFLA PCON PBAR".split())

# Group types. Blocks divide the interior cells, grids the exterior cells of a worldspace.
TOP, WORLD, BLOCK, SUBBLOCK, GRID, SUBGRID, CELL, TOPIC, PERSISTENT, TEMPORARY = range(10)
# What may sit directly inside each group type: record kinds, then further group types.
INSIDE = {WORLD: ((b"CELL",), (CELL, GRID)), BLOCK: ((), (SUBBLOCK,)), SUBBLOCK: ((b"CELL",), (CELL,)),
          GRID: ((), (SUBGRID,)), SUBGRID: ((b"CELL",), (CELL,)), CELL: ((), (PERSISTENT, TEMPORARY)),
          TOPIC: ((b"INFO",), ()), PERSISTENT: (PLACED, ()), TEMPORARY: ((*PLACED, b"LAND", b"NAVM"), ())}
INNER = {b"CELL": BLOCK, b"WRLD": WORLD, b"DIAL": TOPIC}  # Top-level kinds that hold further groups
OWNER = {WORLD: b"WRLD", CELL: b"CELL", TOPIC: b"DIAL"}  # These groups follow the record they belong to


def _table(rows):
    """Expand "XLOC:4 NAME" into {(kind, field): number}, with -1 where no number is given."""
    return {(kind, tag.encode()): int(number or -1) for kind, row in rows.items()
            for tag, _, number in (word.partition(":") for word in row.split())}


# Fields that hold form IDs. In the official files they always lead to a record, apart from the
# player and one deleted region. A number is the byte offset of a single ID. Without one, the
# whole field is a list of IDs.
FORMS = _table({
    b"": "KWDA CNTO:0 COED:0", b"LVLI": "LVLG LVLO:4", b"FLST": "LNAM", b"MESG": "QNAM", b"OTFT": "INAM",
    b"REFR": "NAME XOWN XESP:0 XTEL:0 XLOC:4 XLKR XLRT XLCN XLRL XEZN XEMI XLIB XNDP:0",
    b"ACHR": "NAME XOWN XESP:0 XLKR XLRT XLCN XLRL XEZN", b"WRLD": "CNAM NAM2 NAM3 XLCN WNAM ZNAM XEZN LTMP",
    b"CELL": "LTMP XOWN XLCN XEZN XCMO XCAS XCIM XCWT XCCM XCLR XILL", b"COBJ": "CNAM BNAM",
    b"QUST": "ALFR ALUA ALCO ALEQ ALFC ALFL ALPC ALSP ALRT ALDN KNAM QTGL ECOR SPOR VTCK",
    b"NPC_": "RNAM WNAM CNAM DOFT SOFT VTCK TPLT ZNAM CRIF INAM PNAM PKID SPLO SNAM:0 PRKR:0",
    b"FACT": "VENC VEND JAIL WAIT STOL PLCN CRGR JOUT XNAM:0 PLVD:4", b"ACTI": "SNAM VNAM KNAM WNAM",
    b"CONT": "SNAM QNAM", b"DOOR": "SNAM ANAM BNAM", b"FURN": "KNAM", b"MISC": "YNAM ZNAM",
    b"KEYM": "YNAM ZNAM", b"BOOK": "YNAM INAM"})
# Bytes in a field of a version 44 record. Every official file agrees.
SIZES = _table({
    b"": "OBND:12 KSIZ:4 COCT:4 CNTO:8 COED:12", b"MESG": "INAM:4 DNAM:4 TNAM:4 QNAM:4", b"CONT": "DATA:5",
    b"REFR": "NAME:4 DATA:24 XSCL:4 XTEL:32 XLOC:20 XOWN:4 XESP:8 XLKR:8 XNDP:8", b"MISC": "DATA:8",
    b"ACHR": "NAME:4 DATA:24 XSCL:4 XOWN:4 XESP:8 XLKR:8", b"GLOB": "FNAM:1 FLTV:4", b"FLST": "LNAM:4",
    b"CELL": "DATA:2 XCLC:12 XCLL:92 LTMP:4 XCLW:4 XOWN:4", b"NPC_": "SNAM:8 PRKR:8", b"LVLI": "LVLO:12",
    b"FACT": "DATA:4 VENC:4 VEND:4 VENV:12 PLVD:12 XNAM:12", b"TES4": "HEDR:12 DATA:8",
    b"QUST": "DNAM:12 NEXT:0 ANAM:4 ALST:4 FNAM:4 ALFR:4 ALUA:4 VTCK:4 ALED:0"})
COUNTS = {b"COCT": (b"CNTO", 8), b"KSIZ": (b"KWDA", 4), b"LLCT": (b"LVLO", 12)}  # Entries and their size
NEEDED = {b"REFR": (b"NAME", b"DATA"), b"ACHR": (b"NAME", b"DATA"), b"QUST": (b"DNAM",),
          b"MESG": (b"DESC", b"DNAM")}
TEXT = {b"FULL", b"DESC", b"ITXT"}  # In a localized file these hold the number of a text instead
# The only fields in SIZES and TEXT that one record may hold several times.
LISTS = set(b"CNTO COED COCT KSIZ LNAM LVLO SNAM PRKR XNAM XLKR ITXT ALST FNAM ALFR ALUA VTCK ALED".split())

# records.py groups the fields of a record by name. Only these kinds can be put back in file
# order from that, and their layout is the same in every record version found.
PLAIN = {b"CELL", b"CONT", b"DOOR", b"FLST", b"GLOB", b"GMST", b"KEYM", b"KYWD", b"LVLI", b"MISC", b"WRLD"}
# A world's offset table and its list of large objects describe the file they came from.
PER_FILE = {(b"WRLD", b"OFST"), (b"WRLD", b"RNAM")}


class Form(int):
    """A raw form ID: the place of a file in the master list, then a number within that file.

    The type tells a script property that holds a form from one that holds a number.
    Form(0) is None.
    """

    def __repr__(self):
        return f"Form({self:#010x})"


@dataclass
class Record:
    kind: bytes
    id: int
    fields: list  # (name, payload) in file order
    flags: int = 0
    version: int = VERSION
    groups: tuple = ()  # Enclosing (type, label) pairs from the outside in, set by load()

    def __str__(self):
        return f"{self.kind.decode('latin-1')} {self.id:08X}"

    def first(self, tag):
        """The first payload stored under a name, or None."""
        return next((payload for name, payload in self.fields if name == tag), None)


@dataclass
class Group:
    type: int
    label: object  # A record kind for a top-level group, otherwise a number
    items: list = field(default_factory=list)


@dataclass
class Contents:
    """A decoded plugin."""
    header: Record
    groups: list

    @property
    def masters(self):
        names = [payload for tag, payload in self.header.fields if tag == b"MAST"]
        return tuple(name.rstrip(b"\0").decode("cp1252") for name in names)

    @property
    def records(self):
        def walk(items):
            for item in items:
                yield from walk(item.items) if isinstance(item, Group) else [item]
        return list(walk(self.groups))


# Payloads

def text(value):
    """Zero-terminated text. ASCII only, because other letters are untested in such a plugin."""
    if "\0" in value:
        raise ValueError("text cannot contain a zero byte")
    return value.encode("ascii") + b"\0"


def numbers(layout, *values):
    """Unpadded little-endian numbers in the notation of the struct module."""
    try:
        packed = struct.pack("<" + layout, *values)
    except (struct.error, OverflowError) as error:
        raise ValueError(f"{values} does not fit the layout {layout}") from error
    stored = struct.unpack("<" + layout, packed)
    if not all(math.isfinite(value) for value in stored if isinstance(value, float)):
        raise ValueError("numbers must be finite")
    return packed


def model(path):
    """The mesh of an object, named from below Data\\Meshes."""
    name = path.lower()
    if not re.fullmatch(r"[^\\/:]+(\\[^\\/:]+)*\.nif", name) or name.startswith(("data\\", "meshes\\")):
        raise ValueError(f"expected a mesh path such as Clutter\\Box.nif, not {path}")
    return b"MODL", text(path)


def bounds(low, high):
    """The box around an object, from its lowest to its highest corner in whole units."""
    if any(a > b for a, b in zip(low, high)):
        raise ValueError("the first corner must be the lower one")
    return b"OBND", numbers("6h", *low, *high)


def _spot(position, rotation):
    """A position and the direction to face there, in radians around each axis."""
    if any(abs(angle) > 6.2832 for angle in rotation):
        raise ValueError("a full turn is 6.2832, because angles are in radians")
    return numbers("6f", *position, *rotation)


def teleport(door, position, rotation=(0, 0, 0)):
    """Make a door lead to another door. Whoever uses it arrives at this position near that door."""
    return b"XTEL", numbers("I", door) + _spot(position, rotation) + bytes(4)


def lock(level, key=0):
    """A lock to pick, from 1 (novice) over 25, 50 and 75 to 100, or 255 for one that needs its key."""
    if level not in (1, 25, 50, 75, 100, 255):
        raise ValueError("unknown lock level")
    return b"XLOC", numbers("B3xI12x", level, key)


def owner(form):
    """The actor or faction that a placed object belongs to."""
    return b"XOWN", numbers("I", form)


def room(template=0):
    """The fields of a dry interior cell, lit by a lighting template or evenly in grey."""
    grey, black = b"\x80\x80\x80\0", bytes(4)
    light = numbers("4s4s4s2f2i3f24s4sf4s3fI", grey, black, black, 0, 0, 0, 0, 0, 0, 1, grey * 6,
                    black, 1, black, 1, 0, 0, 0x7FF if template else 0)
    return [(b"DATA", numbers("H", 1)), (b"XCLL", light), (b"LTMP", numbers("I", template)),
            (b"XCLW", numbers("f", 0))]


# Script attachments

@dataclass(frozen=True)
class AliasOf:
    """The value of a script property that holds one alias of a quest."""
    quest: int
    number: int


@dataclass
class Script:
    """A script and its property values: Form, AliasOf, str, int, float, bool or a list of these."""
    name: str
    properties: dict = field(default_factory=dict)
    flags: int = 0  # 1 comes from the base record, 3 was removed from it
    removed: tuple = ()  # Properties that a base record sets and this one drops


@dataclass
class Fragments:
    """Functions that the engine calls, for example when a quest reaches a stage.

    calls holds (numbers, script, function). Dialogue, packages and scenes begin with one
    call for each bit set in events. A quest's numbers are its stage, 0, log entry and 1.
    """
    script: str = ""
    events: int = 0
    calls: list = field(default_factory=list)


@dataclass
class Attachment:
    """Everything in one script field. aliases holds (AliasOf, scripts) and belongs to quests."""
    scripts: list = field(default_factory=list)
    fragments: Fragments | None = None
    aliases: list = field(default_factory=list)
    version: int = 5
    layout: int = 2  # Older records store the parts of a form property in another order

    def targets(self):
        """Every form and alias named here, including the quest behind each alias script."""
        rows = [*self.scripts, *(row for _, scripts in self.aliases for row in scripts)]
        values = [value for row in rows for value in row.properties.values()]
        items = [item for value in values for item in (value if isinstance(value, list) else [value])]
        return [alias for alias, _ in self.aliases] + [i for i in items if isinstance(i, (Form, AliasOf))]


EVENTS = (b"INFO", b"PACK", b"SCEN")
CALLS = {b"QUST": "HhiB", b"PERK": "HhB", b"SCEN": "BBhbB"}  # Numbers ahead of each counted call
TYPES = {Form: 1, AliasOf: 1, str: 2, int: 3, float: 4, bool: 5}  # A list adds 10
SCALARS = {3: "i", 4: "f", 5: "B"}
TARGET = {1: "IhH", 2: "HhI"}  # Form ID, alias number and an unused zero, or the reverse


class _Reader:
    """Take values one after another and refuse to read past the end."""

    def __init__(self, data):
        self.data, self.pos = data, 0

    @property
    def left(self):
        return len(self.data) - self.pos

    def take(self, size):
        if not 0 <= size <= self.left:
            raise ValueError("data ends too early")
        self.pos += size
        return self.data[self.pos - size:self.pos]

    def numbers(self, layout):
        return struct.unpack("<" + layout, self.take(struct.calcsize("<" + layout)))

    def number(self, layout):
        return self.numbers(layout)[0]

    def text(self):
        return self.take(self.number("H")).decode("ascii")

    def target(self, layout):
        row = self.numbers(TARGET[layout])
        form, alias, unused = row if layout == 1 else row[::-1]
        if unused:
            raise ValueError("unexpected number beside a form")
        return Form(form) if alias == -1 else AliasOf(Form(form), alias)

    def value(self, kind, layout):
        if kind == 1:
            return self.target(layout)
        if kind == 2:
            return self.text()
        if kind in SCALARS:
            value = self.number(SCALARS[kind])
            if kind == 5 and value > 1 or not math.isfinite(value):
                raise ValueError("invalid true, false or fraction")
            return value == 1 if kind == 5 else value
        values = [self.value(kind - 10, layout) for _ in range(self.number("I"))] if 11 <= kind <= 15 else []
        if not values:
            raise ValueError(f"unknown or empty property of type {kind}")
        return values

    def scripts(self, layout):
        found = []
        for _ in range(self.number("H")):
            script = Script(self.text(), flags=self.number("B"))
            for _ in range(self.number("H")):
                name, (kind, status) = self.text(), self.numbers("BB")
                if name in script.properties or status not in (1, 3):
                    raise ValueError(f"repeated or invalid property {name}")
                script.properties[name] = self.value(kind, layout)
                script.removed += (name,) * (status == 3)
            found.append(script)
        return found

    def calls(self, layout, count):
        return [(self.numbers(layout), self.text(), self.text()) for _ in range(count)]


def read_scripts(kind, payload):
    """Decode a VMAD field. The kind of record decides what may follow the scripts."""
    stream = _Reader(payload)
    version, layout = stream.numbers("hh")
    if version not in (4, 5) or layout not in TARGET:
        raise ValueError(f"unknown script layout {version}, {layout}")
    found = Attachment(stream.scripts(layout), version=version, layout=layout)
    if stream.left and kind in (*EVENTS, *CALLS):
        if stream.number("B") != 2:
            raise ValueError("unknown fragment layout")
        events = stream.number("B") if kind in EVENTS else 0
        count = stream.number("H") if kind == b"QUST" else 0  # Ahead of the name in quests only
        found.fragments = Fragments(stream.text(), events, stream.calls("B", bin(events).count("1")))
        if kind in CALLS:
            count = count if kind == b"QUST" else stream.number("H")
            found.fragments.calls += stream.calls(CALLS[kind], count)
        for _ in range(stream.number("H") if kind == b"QUST" else 0):
            alias = stream.target(layout)
            if not isinstance(alias, AliasOf) or stream.numbers("hh") != (version, layout):
                raise ValueError("invalid alias scripts")
            found.aliases.append((alias, stream.scripts(layout)))
    if stream.left:
        raise ValueError("unexpected data after the scripts")
    return found


def write_scripts(kind, attached):
    """Encode a VMAD field. read_scripts returns an equal attachment."""
    def name(value):
        return numbers("H", len(value)) + value.encode("ascii")

    def many(rows, encode):
        return numbers("H", len(rows)) + b"".join(map(encode, rows))

    def target(item):
        form, alias = (item.quest, item.number) if isinstance(item, AliasOf) else (item, -1)
        if isinstance(item, AliasOf) and alias < 0:  # In the file, -1 stands for the form itself
            raise ValueError(f"no alias has the number {alias}")
        row = (form, alias, 0) if attached.layout == 1 else (0, alias, form)
        return numbers(TARGET[attached.layout], *row)

    def value(item):
        """The type number and the encoded value."""
        if isinstance(item, (list, tuple)):
            parts = [value(entry) for entry in item]
            if len({code for code, _ in parts}) != 1 or parts[0][0] > 10:
                raise ValueError("a list property needs one or more values of one type")
            return parts[0][0] + 10, numbers("I", len(parts)) + b"".join(payload for _, payload in parts)
        code = TYPES.get(type(item))
        if code is None:
            raise ValueError(f"no script property can hold {item!r}")
        return code, target(item) if code == 1 else name(item) if code == 2 else numbers(SCALARS[code], item)

    def script(row):
        def entry(item):
            code, payload = value(item[1])
            return name(item[0]) + numbers("BB", code, 3 if item[0] in row.removed else 1) + payload
        return name(row.name) + numbers("B", row.flags) + many(row.properties.items(), entry)

    def calls(layout, rows):
        return b"".join(numbers(layout, *row) + name(owner) + name(function) for row, owner, function in rows)

    head = numbers("hh", attached.version, attached.layout)
    body, found = head + many(attached.scripts, script), attached.fragments
    if found is None and not attached.aliases:
        return body
    if kind not in (*EVENTS, *CALLS) or attached.aliases and kind != b"QUST":
        raise ValueError(f"{kind!r} records have no such script fragments or aliases")
    found = found or Fragments()
    first = bin(found.events).count("1")
    if (found.events and kind not in EVENTS) or (len(found.calls) > first and kind not in CALLS):
        raise ValueError(f"{kind!r} records have no such script fragments")
    count = numbers("H", len(found.calls) - first)
    body += b"\2" + (numbers("B", found.events) if kind in EVENTS else b"")
    body += (count if kind == b"QUST" else b"") + name(found.script) + calls("B", found.calls[:first])
    if kind in CALLS:
        body += (b"" if kind == b"QUST" else count) + calls(CALLS[kind], found.calls[first:])
    if kind == b"QUST":
        body += many(attached.aliases, lambda row: target(row[0]) + head + many(row[1], script))
    return body


# Files

def _field(tag, payload):
    """One field. XXXX announces the size of a payload that is too long for 16 bits."""
    if len(tag) != 4 or tag != tag.upper():
        raise ValueError(f"a field name has four capital letters or digits, not {tag!r}")
    if len(payload) > 0xFFFF:
        return numbers("4sHI4sH", b"XXXX", 4, len(payload), tag, 0) + payload
    return numbers("4sH", tag, len(payload)) + payload


def _fields(body, flags):
    if flags & COMPRESSED:
        size, unpacker = _Reader(body).number("I"), zlib.decompressobj()
        try:
            body = unpacker.decompress(body[4:], size + 1)
        except zlib.error as error:
            raise ValueError("damaged compressed record") from error
        if len(body) != size or not unpacker.eof or unpacker.unused_data:
            raise ValueError("damaged compressed record")
    stream, found, long = _Reader(body), [], None
    while stream.left or long is not None:
        tag, size = stream.numbers("4sH")
        if tag == b"XXXX" and size == 4 and long is None:
            long = stream.number("I")
        elif tag == b"XXXX" or (size and long is not None):
            raise ValueError("invalid extended size")
        else:
            found.append((tag, stream.take(size if long is None else long)))
            long = None
    return found


def dump(contents):
    """Encode a plugin. Dates stay zero, so equal contents give equal files."""
    def encode(item):
        if isinstance(item, Group):
            body = b"".join(map(encode, item.items))
            label = item.label if item.type == TOP else numbers("I", item.label)
            return numbers("4sI4sI8x", b"GRUP", 24 + len(body), label, item.type) + body
        body = b"".join(_field(*row) for row in item.fields)
        if item.flags & COMPRESSED:
            body = numbers("I", len(body)) + zlib.compress(body, 9)
        return numbers(HEADER, item.kind, len(body), item.flags, item.id, 0, item.version, 0) + body
    return b"".join(map(encode, [contents.header, *contents.groups]))


def load(data):
    """Decode a whole plugin. Each part must end exactly where its container says it does."""
    def read(stream, groups=()):
        items = []
        while stream.left:
            kind, size, flags, form, _, version, _ = stream.numbers(HEADER)
            if kind != b"GRUP":
                fields = _fields(bytes(stream.take(size)), flags)
                items.append(Record(kind, form, fields, flags, version, groups))
                continue
            if form > TEMPORARY or len(groups) > 5:
                raise ValueError(f"unknown group type {form} or too many groups inside each other")
            # A group has its label and its type where a record has flags and an ID
            label = numbers("I", flags) if form == TOP else flags
            inside = _Reader(stream.take(size - 24))  # The size of a group includes its own header
            items.append(Group(form, label, read(inside, (*groups, (form, label)))))
        return items

    items = read(_Reader(memoryview(data)))
    if not items or not isinstance(items[0], Record) or items[0].kind != b"TES4":
        raise ValueError("not a Skyrim plugin")
    return Contents(items[0], items[1:])


def _count(items):
    """Records and groups at every level. The file header stores this number."""
    return sum(1 + (_count(item.items) if isinstance(item, Group) else 0) for item in items)


def _blocks(form):
    """The block and sub-block of an interior cell: the last two decimal digits of its number."""
    number = form & 0xFFFFFF
    return number % 10, number // 10 % 10


def _check_cell(cell, groups):
    """Refuse a cell whose flags, group and block labels disagree.

    Interior cells sit in numbered blocks and exterior ones in blocks of the map. A worldspace
    keeps one more cell beside those blocks, for its persistent references.
    """
    kind = groups[-1][0]
    interior, persistent = bool((cell.first(b"DATA") or b"\0")[0] & 1), bool(cell.flags & PERSISTENT_FLAG)
    if (interior, persistent) != (kind == SUBBLOCK, kind == WORLD):
        raise ValueError(f"the flags of {cell} disagree with its group")
    if kind == SUBBLOCK:
        labels = _blocks(cell.id)
    elif kind == SUBGRID:
        x, y = _Reader(cell.first(b"XCLC") or b"").numbers("ii")
        labels = tuple(int.from_bytes(numbers("hh", y >> shift, x >> shift), "little") for shift in (5, 3))
    if kind != WORLD and labels != (groups[-2][1], groups[-1][1]):
        raise ValueError(f"{cell} is in the wrong block")


def _check_nesting(items, groups=()):
    """Refuse a record or group in the wrong place, and a label that names something else."""
    kind, label = groups[-1] if groups else (None, None)
    kinds, inner = INSIDE.get(kind, ((), (TOP,)))
    if kind == TOP:
        kinds = () if label == b"CELL" else (label,)  # Interior cells lie in blocks, one level below
        inner = (INNER.get(label),)
    before, seen = None, set()
    for item in items:
        if isinstance(item, Record):
            if item.kind not in kinds:
                raise ValueError(f"{item} is in the wrong group")
            if kind in (PERSISTENT, TEMPORARY) and (kind == PERSISTENT) != bool(item.flags & PERSISTENT_FLAG):
                raise ValueError(f"the persistent flag of {item} disagrees with its group")
            if item.kind == b"CELL":
                _check_cell(item, groups)
        else:
            fits = item.type in inner and (item.type, item.label) not in seen
            if item.type in OWNER:  # Comes directly after its record
                fits = fits and before == (OWNER[item.type], item.label)
            elif item.type == TOP:
                fits = fits and item.label in KINDS
            elif item.type in (PERSISTENT, TEMPORARY):
                fits = fits and item.label == label and (TEMPORARY, label) not in seen
            if not fits:
                raise ValueError(f"group {item.type, item.label} is misplaced, repeated or mislabelled")
            seen.add((item.type, item.label))
            _check_nesting(item.items, (*groups, (item.type, item.label)))
        before = (item.kind, item.id) if isinstance(item, Record) else None


def _check_fields(record, localized):
    """Refuse missing or repeated fields, wrong sizes and counts, and a number in place of a text."""
    names = [tag for tag, _ in record.fields]
    if not record.flags & DELETED and not set(names).issuperset(NEEDED.get(record.kind, ())):
        raise ValueError(f"{record} lacks one of {NEEDED[record.kind]}")
    for tag, payload in record.fields:
        size = SIZES.get((record.kind, tag), SIZES.get((b"", tag)))
        single = (size is not None or tag in (b"EDID", b"VMAD", *TEXT)) and tag not in LISTS
        if single and names.count(tag) > 1 and record.kind != b"TES4":  # Each master there has its DATA
            raise ValueError(f"{record} holds {tag} twice")
        if record.version == VERSION and size not in (None, len(payload)):
            raise ValueError(f"{record} has {len(payload)} bytes in {tag}, not {size}")
        if tag == b"EDID" or tag in TEXT and not localized:
            if not re.fullmatch(rb"[\t\n\r -\xff]*\0", payload):
                raise ValueError(f"{record} has no plain text in {tag}")
    for tag, (entry, size) in COUNTS.items():
        count = sum(int.from_bytes(payload, "little") for name, payload in record.fields if name == tag)
        # Only some old quests list the items of an alias without their number
        if count * size != sum(len(row) for name, row in record.fields if name == entry) and (
                tag in names or record.kind != b"QUST"):
            raise ValueError(f"{record} has a wrong count of {entry} in {tag}, or none")


def _links(record):
    """Every form or alias that the known fields and scripts of a record name, with the field."""
    for tag, payload in record.fields:
        place = FORMS.get((record.kind, tag), FORMS.get((b"", tag)))
        if tag == b"VMAD":
            yield from ((tag, target) for target in read_scripts(record.kind, payload).targets())
        elif place is not None:
            stream = _Reader(payload if place < 0 else payload[place:place + 4])
            while stream.left:
                yield tag, Form(stream.number("I"))


def _fits(record, tag, target):
    """Whether a link leads to the right sort of record, and not to an object in place of a reference to it.

    Whatever is placed has bounds, only a person stands on an NPC_, and doors lead to each other.
    """
    return {b"NAME": target.first(b"OBND") and (record.kind == b"ACHR") == (target.kind == b"NPC_"),
            b"XTEL": target.first(b"XTEL"), b"ALFR": target.kind in PLACED,
            b"XOWN": target.kind in (b"FACT", b"NPC_")}.get(tag, True)


def _check_links(record, own, slot):
    """Refuse a form or alias that this file should hold and does not, or that no file can hold."""
    for tag, link in _links(record):
        form = link.quest if isinstance(link, AliasOf) else link
        target = own.get(form)
        if form >> 24 > slot:
            raise ValueError(f"{record} names a file outside the master list in {tag}")
        if form and form >> 24 == slot and target is None:
            raise ValueError(f"{record} names the missing form {form:08X} in {tag}")
        if target and target.kind in PLACED and not target.flags & PERSISTENT_FLAG:
            raise ValueError(f"{record} names {target} in {tag}, which has to be persistent")
        if target and not _fits(record, tag, target):
            raise ValueError(f"{record} names {target} in {tag}, which is the wrong sort of record there")
        if target and isinstance(link, AliasOf):
            ids = [payload for name, payload in target.fields if name in (b"ALST", b"ALLS")]
            if link.number not in [int.from_bytes(payload, "little") for payload in ids]:
                raise ValueError(f"{record} names alias {link.number}, which {target} does not have")


def check(data):
    """Decode a plugin, refuse mistakes that can be found without the game, and return the contents.

    Fields that the tables above do not name are passed over. A form of a master is checked
    for its place in the master list only, not for its existence.
    """
    found = load(data)
    records, masters = found.records, [name.lower() for name in found.masters]
    _check_fields(found.header, True)
    count = _Reader(found.header.first(b"HEDR") or b"").numbers("fII")[1]
    if count != _count(found.groups):
        raise ValueError(f"the header counts {count} records and groups, not {_count(found.groups)}")
    if len(set(masters)) != len(masters):
        raise ValueError("a master is listed twice")
    _check_nesting(found.groups)
    own, names = {}, set()
    for record in records:
        name = (record.first(b"EDID") or b"").lower()
        if record.id in own or name and name in names:
            raise ValueError(f"{record} repeats an ID or an editor ID")
        if record.id >> 24 > len(masters) or not record.id & 0xFFFFFF:
            raise ValueError(f"{record} belongs to no file in the master list")
        own[record.id] = record
        names.add(name)
    for record in records:
        _check_fields(record, bool(found.header.flags & LOCALIZED))
        _check_links(record, own, len(masters))
    return found


# Building

@dataclass(frozen=True)
class Alias:
    """A quest alias that always holds the same placed reference, for example ref(PLAYER).

    The quest cannot start while another quest has reserved that reference, unless flags has
    0x200. The player can never be reserved.
    """
    id: int
    name: str
    reference: int
    scripts: tuple = ()
    flags: int = 0


def _attach(kind, scripts, aliases=()):
    """The script field of a new record in a list, or an empty list without scripts."""
    for rows in (scripts, *(rows for _, rows in aliases)):
        for names in ([row.name for row in rows], *(list(row.properties) for row in rows)):
            if len({name.lower() for name in names}) != len(names) or not all(
                    re.fullmatch(r"\w+", name, re.ASCII) for name in names):
                raise ValueError(f"scripts and their properties need different one-word names, not {names}")
    attached = Attachment(list(scripts), aliases=list(aliases))
    return [(b"VMAD", write_scripts(kind, attached))] if scripts or aliases else []


class Plugin:
    """A plugin under construction. Methods that add a record return its raw ID as a Form.

    That Form can be used at once as a base, a script property or a door. Numbers from 0x800
    up are free for the plugin's own records. own() gives the Form of one that comes later.
    """

    def __init__(self, name, masters=("Skyrim.esm",), author="", description=""):
        self.name, self.masters = name, tuple(masters)
        files = [*self.masters, name]
        if not all(re.fullmatch(r"[\w' -]+\.es[mpl]", file, re.ASCII | re.IGNORECASE) for file in files):
            raise ValueError("expected plain file names without a folder")
        self.slots = {file.lower(): slot for slot, file in enumerate(files)}
        if len(self.slots) != len(files) or not name.lower().endswith(".esp"):
            raise ValueError("expected an .esp file, with each master listed once")
        if len(author) > 511 or len(description) > 511:
            raise ValueError("the game reads 511 letters of an author or a description")
        self.author, self.description = author, description
        self.records = {}  # Raw ID to record, in the order added
        self.cells = {}  # Raw ID of a cell to the raw ID of its world, 0 for an interior, and its contents
        self.editor_ids = set()

    def own(self, form):
        """The raw ID of a record that this plugin defines, now or later."""
        if type(form) is not int or not FIRST_ID <= form <= LAST_ID:
            raise ValueError(f"form IDs run from {FIRST_ID:#x} to {LAST_ID:#x}, so {form} cannot be used")
        return Form(len(self.masters) << 24 | form)

    def ref(self, key):
        """The raw ID for a key as records.py spells it, such as Skyrim.esm:0009424C."""
        file, _, number = key.rpartition(":")
        if file.lower() not in self.slots or not re.fullmatch("00[0-9A-Fa-f]{6}", number):
            raise ValueError(f"{key} is not a form in a listed master")
        return Form(self.slots[file.lower()] << 24 | int(number, 16))

    def _store(self, record):
        name = (record.first(b"EDID") or b"").lower()
        if record.id in self.records or name in self.editor_ids:
            raise ValueError(f"the ID or the editor ID of {record} is already used")
        self.editor_ids |= {name} - {b""}
        self.records[record.id] = record
        return record.id

    def _new(self, kind, form, editor_id, fields, flags=0):
        if not re.fullmatch(r"[A-Za-z]\w*", editor_id, re.ASCII) and (editor_id or kind not in PLACED):
            raise ValueError(f"an editor ID has only letters and digits, not {editor_id!r}")
        named = [(b"EDID", text(editor_id))] if editor_id else []
        return self._store(Record(kind, self.own(form), [*named, *fields], flags))

    def add(self, kind, form, editor_id, fields=(), scripts=(), flags=0):
        """A new record of any kind that needs no groups of its own. fields are in file order."""
        if kind not in KINDS or kind in INNER:
            raise ValueError(f"{kind!r} is not the kind of a separate record")
        return self._new(kind, form, editor_id, [*_attach(kind, scripts), *fields], flags)

    def quest(self, form, editor_id, scripts=(), aliases=(), start=False, once=False, priority=0, name=None):
        """A quest, here mainly a home for scripts.

        start makes it begin by itself, and once lets it begin a single time only.
        """
        aliases = list(aliases)
        raw, ids = self.own(form), [row.id for row in aliases]
        if len(set(ids)) != len(ids) or not all(row.reference for row in aliases):
            raise ValueError("each alias needs a number of its own and a reference")
        attached = [(AliasOf(raw, row.id), row.scripts) for row in aliases if row.scripts]
        fields = _attach(b"QUST", scripts, attached)
        fields += [(b"FULL", text(name))] if name else []
        flags = (START if start else 0) | (ONCE if once else 0)
        fields += [(b"DNAM", numbers("HBBII", flags, priority, 0, 0, 0)), (b"NEXT", b""),
                   (b"ANAM", numbers("I", max(ids, default=-1) + 1))]  # The next free alias number
        for row in aliases:
            fields += [(b"ALST", numbers("I", row.id)), (b"ALID", text(row.name)),
                       (b"FNAM", numbers("I", row.flags)), (b"ALFR", numbers("I", row.reference)),
                       (b"VTCK", bytes(4)), (b"ALED", b"")]
        return self._new(b"QUST", form, editor_id, fields)

    def message(self, form, editor_id, body, buttons=(), title=None, seconds=None):
        """A box that waits for a button or, given seconds, a passing note in the corner.

        Message.Show fills in %.0f and the like, and returns the number of the button from 0.
        """
        if isinstance(buttons, str) or len(body) > 1023 or len(buttons) > 9:
            raise ValueError("a box holds 1023 characters and a list of up to 9 buttons")
        if seconds is not None and (buttons or seconds < 1):
            raise ValueError("a passing note lasts at least a second and has no buttons")
        fields = [(b"DESC", text(body))] + ([(b"FULL", text(title))] if title else [])
        fields += [(b"INAM", bytes(4)), (b"DNAM", numbers("I", 1 if seconds is None else 0))]
        fields += [] if seconds is None else [(b"TNAM", numbers("I", seconds))]
        return self._new(b"MESG", form, editor_id, fields + [(b"ITXT", text(label)) for label in buttons])

    def interior(self, form, editor_id, name=None, fields=None):
        """A new interior cell. fields replaces the plain room that room() describes."""
        title = [(b"FULL", text(name))] if name else []
        raw = self._new(b"CELL", form, editor_id, title + list(room() if fields is None else fields))
        self.cells[raw] = 0, []
        return raw

    def override(self, record, changes=None, fields=None):
        """Replace a record of a master, keeping its ID and flags. records.py supplies the record.

        The game takes the whole record from the last plugin that holds it, so begin with the
        winning one. changes maps a field to its new payloads, and an empty list drops the
        field. Names need new text here, because a master may keep them in a separate table.
        A kind outside PLAIN needs all its fields as pairs in file order instead.
        """
        files = [*record.masters, record.source]
        if [file.lower() for file in files] != [file.lower() for file in self.masters[:len(files)]]:
            raise ValueError(f"{record.key} needs these first masters in this order: {', '.join(files)}")
        if record.flags & DELETED or record.kind not in KINDS:
            raise ValueError(f"{record.key} is deleted or not a separate record")
        if fields is None:
            changes, held = changes or {}, record.fields.keys()
            names = TEXT | ({b"DATA"} if record.kind == b"GMST" and record.edid[:1] in "sS" else set())
            if record.kind not in PLAIN or b"COED" in held:
                raise ValueError(f"the order of the fields in {record.key} is unknown, so pass them all")
            if changes.keys() - held or (names & held) - changes.keys():
                raise ValueError(f"change only fields that {record.key} has, and give its names as text")
            fields = [(tag, payload) for tag, payloads in {**record.fields, **changes}.items()
                      if (record.kind, tag) not in PER_FILE for payload in payloads]
        world = self.ref(record.world) if record.world else 0
        if world and (world not in self.records or not record.flags & PERSISTENT_FLAG):
            raise ValueError("only the persistent cell of a world can be replaced, through persistent_cell")
        raw = self._store(Record(record.kind, self.ref(record.key), list(fields), record.flags))
        if record.kind == b"CELL":
            self.cells[raw] = world, []
        return raw

    def persistent_cell(self, world, cell, name=None):
        """Open the persistent cell of a master's worldspace, so that place() can add to it.

        Both records come from records.py. name is the plain text for the name of the world.
        """
        if cell.kind != b"CELL" or cell.world != world.key or not cell.flags & PERSISTENT_FLAG:
            raise ValueError("expected a worldspace and its persistent cell")
        self.override(world, {b"FULL": [text(name)]} if name else None)
        return self.override(cell)

    def place(self, cell, form, base, position, rotation=(0, 0, 0), kind=b"REFR", persistent=False,
              scale=None, editor_id="", scripts=(), extra=(), flags=0):
        """Put an object (REFR) or an actor (ACHR) into a cell. Angles are in radians.

        Anything that a script, an alias, a door or a link names has to be persistent. The
        game knows other references only while their cell is loaded.
        """
        if cell not in self.cells or not base or kind not in (b"REFR", b"ACHR"):
            raise ValueError("expected an object or actor, and a cell that this plugin defines or replaces")
        world, contents = self.cells[cell]
        flags |= PERSISTENT_FLAG if persistent else 0
        if world and not flags & PERSISTENT_FLAG:
            raise ValueError("this cell of a world holds persistent references only")
        if scale is not None and not 0.01 <= round(scale, 4) <= 10:  # Stored, 0.01 is slightly less than that
            raise ValueError("the scale runs from 0.01 to 10")
        extra = list(extra)
        if {tag for tag, _ in extra} & {b"EDID", b"VMAD", b"NAME", b"XSCL", b"DATA"}:
            raise ValueError("extra repeats a field that has its own argument")
        fields = [*_attach(kind, scripts), (b"NAME", numbers("I", base)), *extra]
        fields += [] if scale is None else [(b"XSCL", numbers("f", scale))]
        fields += [(b"DATA", _spot(position, rotation))]
        raw = self._new(kind, form, editor_id, fields, flags)
        contents.append(self.records[raw])
        return raw

    def _groups(self):
        """Every record inside its groups, in the order that the official files keep."""
        def furnished(cell):
            """A cell, then the group with its references."""
            found = []
            for kind, flag in ((PERSISTENT, PERSISTENT_FLAG), (TEMPORARY, 0)):
                rows = [row for row in self.cells[cell][1] if row.flags & PERSISTENT_FLAG == flag]
                found += [Group(kind, cell, rows)] if rows else []
            return [self.records[cell]] + ([Group(CELL, cell, found)] if found else [])

        tops, blocks = {kind: [] for kind in KINDS}, {}
        for raw, row in self.records.items():
            if raw in self.cells:
                if not self.cells[raw][0]:  # The cell of a world is written with its world
                    block, subblock = _blocks(raw)
                    blocks.setdefault(block, {}).setdefault(subblock, []).extend(furnished(raw))
            elif row.kind in tops:
                inside = [item for cell, (world, _) in self.cells.items() if world == raw
                          for item in furnished(cell)]
                tops[row.kind] += [row] + ([Group(WORLD, raw, inside)] if inside else [])
        tops[b"CELL"] = [Group(BLOCK, block, [Group(SUBBLOCK, *part) for part in sorted(parts.items())])
                         for block, parts in sorted(blocks.items())]
        return [Group(TOP, kind, items) for kind, items in tops.items() if items]

    def data(self):
        """The finished file, decoded again and checked."""
        groups = self._groups()
        used = [raw & 0xFFFFFF for raw in self.records if raw >> 24 == len(self.masters)]
        next_id = max(used, default=FIRST_ID - 1) + 1
        fields = [(b"HEDR", numbers("fII", 1.71, _count(groups), next_id)), (b"CNAM", text(self.author))]
        fields += [(b"SNAM", text(self.description))] if self.description else []
        for master in self.masters:
            fields += [(b"MAST", text(master)), (b"DATA", bytes(8))]
        blob = dump(Contents(Record(b"TES4", 0, fields), groups))
        check(blob)
        return blob

    def start_list(self, leave_out=()):
        """The contents of Data\\SEQ\\<name>.seq: raw IDs of the quests here that start by themselves.

        A quest in leave_out is missing on purpose, to test whether the game needs the list.
        """
        starts = [raw for raw, row in self.records.items() if row.kind == b"QUST"
                  and raw >> 24 == len(self.masters) and (row.first(b"DNAM") or b"\0")[0] & START]
        leave_out = set(leave_out)
        if not leave_out <= set(starts):
            raise ValueError("only quests of this plugin that start by themselves can be left out")
        return b"".join(numbers("I", raw) for raw in starts if raw not in leave_out)

    def files(self):
        """Every file to install, by its path below Data."""
        found, starts = {self.name: self.data()}, self.start_list()
        if starts:
            found[f"SEQ/{self.name[:-4]}.seq"] = starts
        return found
