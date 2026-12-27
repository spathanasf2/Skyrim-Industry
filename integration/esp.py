"""Write and strictly read the small Skyrim SE plugins this project builds.

The caller chooses every form ID. Saves refer to forms by number, so a number must never
move between builds. Every build is decoded again and checked before it is returned.

Layouts, flag bits and field order were taken from the 80 official files of Skyrim SE
1.7.104. records.py reads those files and supplies the records to override.
"""

from collections import Counter
from dataclasses import dataclass, field
import math
import operator
import re
import struct
import zlib

from integration import navmesh
from records import COMPRESSED, DELETED, headers


VERSION = 44  # Layout of every record written here
HEADER = "4sIIIIHH"  # The first 24 bytes of every record and every group
FIRST_ID, LAST_ID = 0x800, 0xFFFFFE  # Lower numbers belong to the engine
PLAYER = "Skyrim.esm:00000014"  # Placed by the engine itself, so no file holds a record for it
MAP_MARKER = "Skyrim.esm:00000010"  # What every place on the map is a reference of
NO_PICTURE = 0x28  # An empty texture set that the engine itself brings
PERSISTENT_FLAG, DISABLED_FLAG = 0x400, 0x800  # A disabled reference starts out invisible
PARTIAL = 0x4000  # Of such a copy of a cell or world the game takes only what is inside. No official file has one
LOCALIZED = 0x80  # Header flag of a file that keeps its texts in separate tables
# Quest flags. 0x001 marks exactly the 330 quests listed in skyrim.seq. The engine starts those with
# 0x010, which is all but one of them. 0x100 is on all 20 numbered main quests and on no repeatable job.
START, ONCE = 0x011, 0x100
ANYHOW = 0x292  # An alias that may stay empty, and may hold somebody dead, disabled or reserved by another quest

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


def _words(row):
    """Read "XLOC:4=KEYM NAME" as (word, number or -1, kinds of record)."""
    for word in row.split():
        head, _, kinds = word.partition("=")
        name, _, number = head.partition(":")
        yield name, int(number or -1), tuple(kind.encode() for kind in kinds.split("|")) if kinds else ()


def _table(rows):
    """Expand {kind: "XLOC:4 NAME"} into {(kind, field): number}."""
    return {(kind, tag.encode()): number for kind, row in rows.items() for tag, number, _ in _words(row)}


def _leads(rows):
    """Expand {kind: "XLKR:0=KYWD XLKR:4=REFR"} into {(kind, field): [(number, kinds of record), ...]}."""
    found = {}
    for kind, row in rows.items():
        for tag, *lead in _words(row):
            found.setdefault((kind, tag.encode()), []).append(lead)
    return found


def _look(table, kind, *tags):
    """What a table says about the first of these fields in this kind of record, or else in any kind."""
    for tag in tags:
        for key in ((kind, tag), (b"", tag)):
            if key in table:
                return table[key]


ITEMS = "ARMO|WEAP|BOOK|MISC|ALCH|KEYM|INGR|SCRL|AMMO|SLGM|LIGH"  # What somebody can carry
LOOT = f"LVLI|{ITEMS}"  # The same, or a list from which the game picks something
THINGS = f"{LOOT}|STAT|TREE|MSTT|ACTI|CONT|FURN|FLOR|IDLM|SOUN|DOOR|TXST|ASPC|APPA|TACT|ADDN|SPEL"
THERE = "REFR|ACHR|PHZD"  # What stands somewhere, and can be named
SOUNDS = "YNAM=SNDR ZNAM=SNDR"  # When it is picked up and put down
# Fields that hold form IDs. In the official files they always lead to a record of one of these kinds, apart
# from the player and one deleted region. A number is the byte offset of a single ID. Without one, the whole
# field is a list of IDs. Without kinds, anything will do. _meanings() adds a digit to the names of some fields.
FORMS = _leads({
    b"": f"KWDA=KYWD CNTO:0={LOOT} COED:0=FACT|NPC_ PLDT0:4={THERE} PLDT1:4=CELL PLDT6:4=KYWD PLVD0:4={THERE} "
         f"PLVD1:4=CELL PTDA0:4={THERE} PTDA1:4 PTDA3:4=KYWD PDTO0:4=DIAL",
    b"LVLI": f"LVLG=GLOB LVLO:4={LOOT}", b"FLST": "LNAM", b"MESG": "QNAM=QUST", b"OTFT": "INAM=ARMO|LVLI",
    b"REFR": f"NAME={THINGS} XOWN=FACT|NPC_ XESP:0={THERE} XTEL:0=REFR XLOC:4=KEYM XLKR:0=KYWD XLKR:4={THERE} "
             f"XLRT=LCRT XLCN=LCTN XLRL=LCTN XEZN=ECZN XEMI=REGN|LIGH XLIB=LVLI XNDP:0=NAVM INAM=IDLE XAPR:0={THERE}",
    b"ACHR": f"NAME=NPC_ XOWN=FACT|NPC_ XESP:0={THERE} XLKR:0=KYWD XLKR:4={THERE} XLRT=LCRT XLCN=LCTN XLRL=LCTN "
             f"XEZN=ECZN INAM=IDLE XAPR:0={THERE} XHOR=ACHR",
    b"WRLD": "CNAM=CLMT NAM2=WATR NAM3=WATR XLCN=LCTN WNAM=WRLD ZNAM=MUSC XEZN=ECZN LTMP=LGTM",
    b"CELL": "LTMP=LGTM XOWN=FACT|NPC_ XLCN=LCTN XEZN=ECZN XCMO=MUSC XCAS=ASPC XCIM=IMGS XCWT=WATR XCCM=REGN "
             "XCLR=REGN XILL=FLST|NPC_",
    b"QUST": f"ALFR={THERE} ALUA=NPC_ ALCO ALEQ=QUST ALFC=FACT ALFL=LCTN ALPC=PACK ALSP=SPEL ALRT=LCRT ALDN=MESG "
             "KNAM=KYWD QTGL=GLOB ECOR=FLST SPOR=FLST OCOR=FLST GWOR=FLST VTCK=FLST|NPC_ NAM0=QUST",
    b"NPC_": "RNAM=RACE WNAM=ARMO CNAM=CLAS DOFT=OTFT SOFT=OTFT VTCK=VTYP TPLT=NPC_|LVLN ZNAM=CSTY CRIF=FACT "
             "INAM=LVLI PNAM=HDPT PKID=PACK DPLT=FLST SPLO=SPEL|SHOU|LVSP SNAM:0=FACT PRKR:0=PERK ANAM=ARMO "
             "ATKR=RACE HCLF=CLFM FTST=TXST CSCR=NPC_ CSDI=SNDR ECOR=FLST SPOR=FLST GNAM=FLST",
    b"PACK": "CNAM=CSTY QNAM=QUST PKCU:4=PACK INAM=IDLE IDLA=IDLE",
    b"FACT": "VENC=REFR VEND=FLST JAIL=REFR WAIT=REFR STOL=REFR PLCN=REFR CRGR=FLST JOUT=OTFT XNAM:0=FACT",
    b"DIAL": "BNAM=DLBR QNAM=QUST", b"DLBR": "QNAM=QUST SNAM=DIAL",
    b"INFO": "PNAM=INFO TCLT=DIAL DNAM=INFO ANAM=NPC_ TWAT=DIAL ONAM=SOPM SNAM=IDLE LNAM=IDLE TPIC=DIAL TRDT:16=SNDR",
    b"PERK": "NNAM=PERK DATA0:0=QUST DATA1=SPEL EPFD3=LVLI EPFD4=SPEL EPFD5=SPEL",
    b"ACTI": "SNAM=SNDR VNAM=SNDR KNAM=KYWD WNAM=WATR", b"CONT": "SNAM=SNDR QNAM=SNDR",
    b"DOOR": "SNAM=SNDR ANAM=SNDR BNAM=SNDR", b"FURN": "KNAM=KYWD", b"COBJ": f"CNAM={LOOT} BNAM=KYWD",
    b"MISC": SOUNDS, b"KEYM": SOUNDS, b"BOOK": "YNAM=SNDR INAM=STAT DATA4:4=SPEL", b"LIGH": "SNAM=SNDR",
    b"STAT": "DNAM:4=MATO", b"MSTT": "SNAM=SNDR", b"LCTN": "PNAM=LCTN FNAM=FACT NAM1=MUSC",
    b"WEAP": "ETYP=EQUP EITM=ENCH BIDS=IPDS BAMT=MATT INAM=IPDS WNAM=STAT CNAM=WEAP SNAM=SNDR XNAM=SNDR TNAM=SNDR "
             "UNAM=SNDR NAM9=SNDR NAM8=SNDR"})
# Bytes in a field of a version 44 record. Every official file agrees.
SIZES = _table({
    b"": "OBND:12 KSIZ:4 COCT:4 CNTO:8 COED:12 CTDA:32 PLDT:12 PLVD:12 PTDA:12 PDTO:8",
    b"MESG": "INAM:4 DNAM:4 TNAM:4 QNAM:4", b"CONT": "DATA:5", b"MISC": "DATA:8", b"KEYM": "DATA:8",
    b"REFR": "NAME:4 DATA:24 XSCL:4 XTEL:32 XLOC:20 XOWN:4 XESP:8 XLKR:8 XAPR:8 XNDP:8 XPRD:4 XPPA:0 INAM:4 "
             "XMRK:0 FNAM:1 TNAM:2 XRDS:4 XLIG:20 XPRM:32 XTRI:4",
    b"ACHR": "NAME:4 DATA:24 XSCL:4 XOWN:4 XESP:8 XLKR:8 XAPR:8 XPRD:4 XPPA:0 INAM:4", b"FLST": "LNAM:4",
    b"CELL": "DATA:2 XCLC:12 XCLL:92 LTMP:4 XCLW:4 XOWN:4", b"LVLI": "LVLO:12", b"TES4": "HEDR:12 DATA:8",
    b"NPC_": "ACBS:24 AIDT:20 DATA:0 DNAM:52 NAM5:2 NAM6:4 NAM7:4 NAM8:4 QNAM:12 SNAM:8 PRKR:8 SPCT:4 PRKZ:4 PKID:4 "
             "RNAM:4 VTCK:4 TPLT:4 CNAM:4 DOFT:4 SOFT:4 DPLT:4 CRIF:4 INAM:4 ZNAM:4",
    b"PACK": "PKDT:12 PSDT:12 PKCU:12 QNAM:4 XNAM:1 UNAM:1 POBA:0 POEA:0 POCA:0 INAM:4",
    b"FACT": "DATA:4 CRVA:20 VENC:4 VEND:4 VENV:12 XNAM:12 JAIL:4 WAIT:4 STOL:4 PLCN:4 CRGR:4 JOUT:4",
    b"QUST": "DNAM:12 QTGL:4 NEXT:0 ANAM:4 ALST:4 FNAM:4 ALFR:4 ALUA:4 VTCK:4 ALED:0 QOBJ:2 QSTA:8",
    b"DIAL": "PNAM:4 BNAM:4 QNAM:4 DATA:4 SNAM:4 TIFC:4", b"DLBR": "QNAM:4 TNAM:4 DNAM:4 SNAM:4",
    b"INFO": "ENAM:4 PNAM:4 CNAM:1 TCLT:4 DNAM:4 TRDT:24 ANAM:4 TWAT:4 ONAM:4", b"GLOB": "FNAM:1 FLTV:4",
    b"PERK": "DATA:5 DATA0:8 DATA1:4 DATA2:3 PRKE:3 PRKF:0 PRKC:1 EPFT:1 EPF3:4 NNAM:4",
    b"BOOK": "DATA:16 YNAM:4 INAM:4", b"LIGH": "DATA:48 FNAM:4 SNAM:4", b"TXST": "DNAM:2", b"STAT": "DNAM:12",
    b"MSTT": "DATA:1", b"DOOR": "FNAM:1", b"ACTI": "PNAM:4 FNAM:2", b"FURN": "PNAM:4 FNAM:2 MNAM:4 WBDT:2",
    b"WEAP": "DATA:10 DNAM:100 CRDT:24 VNAM:4"})
COUNTS = {b"COCT": (b"CNTO", 8), b"KSIZ": (b"KWDA", 4), b"LLCT": (b"LVLO", 12), b"SPCT": (b"SPLO", 4),
          b"PRKZ": (b"PRKR", 8)}  # Entries and their size
# Fields without which no version 44 record of the official files goes.
NEEDED = {kind.encode(): tuple(row.encode().split()) for kind, row in {
    "REFR": "NAME DATA", "ACHR": "NAME DATA", "QUST": "DNAM", "MESG": "DESC DNAM", "GLOB": "FNAM FLTV", "OTFT": "INAM",
    "NPC_": "OBND ACBS RNAM AIDT CNAM DATA DNAM NAM5 NAM6 NAM7 NAM8 QNAM", "FACT": "DATA CRVA VENV",
    "PACK": "PKDT PSDT PKCU XNAM POBA POEA POCA", "DIAL": "PNAM DATA SNAM TIFC", "DLBR": "QNAM TNAM DNAM SNAM",
    "INFO": "ENAM CNAM", "BOOK": "OBND DESC DATA CNAM", "KEYM": "OBND DATA", "LIGH": "OBND DATA FNAM",
    "PERK": "DESC DATA", "TXST": "OBND TX00 TX01 DNAM", "STAT": "OBND DNAM", "MSTT": "OBND MODL DATA",
    "DOOR": "OBND FNAM", "ACTI": "OBND PNAM FNAM", "FURN": "OBND PNAM FNAM MNAM WBDT",
    "WEAP": "OBND DESC DATA DNAM CRDT VNAM"}.items()}
# In a localized file these hold the number of a text instead.
TEXT = _table({b"": "FULL DESC ITXT SHRT", b"INFO": "NAM1 RNAM", b"BOOK": "CNAM", b"ACTI": "RNAM",
               b"FACT": "MNAM FNAM", b"PERK": "EPF2", b"QUST": "NNAM CNAM"})
# The only fields in SIZES and TEXT that one record may hold several times.
LISTS = _table({
    b"": "CNTO COED CTDA", b"FLST": "LNAM", b"LVLI": "LVLO", b"MESG": "ITXT", b"REFR": "XLKR XAPR",
    b"ACHR": "XLKR XAPR", b"NPC_": "SNAM PRKR PKID", b"PACK": "PLDT PTDA PDTO QNAM UNAM INAM",
    b"FACT": "XNAM MNAM FNAM", b"INFO": "TCLT TRDT NAM1", b"PERK": "DATA PRKE PRKF PRKC EPFT EPF2 EPF3",
    b"QUST": "QTGL ALST FNAM ALFR ALUA VTCK ALED COCT KSIZ QOBJ NNAM QSTA CNAM"})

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
        return f"{self.kind.decode('latin-1')} {self.id:08X} {self.name}".rstrip()

    @property
    def name(self):
        """The editor ID, or nothing."""
        return self.text(b"EDID")

    def first(self, tag):
        """The first payload stored under a name, or None."""
        return next((payload for name, payload in self.fields if name == tag), None)

    def number(self, tag):
        """The form or whole number in a field, or 0 without it."""
        return int.from_bytes(self.first(tag) or b"", "little")

    def text(self, tag):
        """The plain text in a field, or nothing."""
        return (self.first(tag) or b"\0")[:-1].decode("cp1252", "replace")

    def grouped(self):
        """The fields as records.py has them: {name: [payload, ...]}."""
        found = {}
        for tag, payload in self.fields:
            found.setdefault(tag, []).append(payload)
        return found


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


def pictures(rows):
    """Pictures of our own on parts of a mesh, each as (name of the part, its place in the file, a texture set)."""
    return b"MODS", numbers("I", len(rows)) + b"".join(
        numbers("I", len(part)) + part.encode("ascii") + numbers("Ii", picture, place) for part, place, picture in rows)


def read_pictures(payload):
    """The rows that pictures() takes for this field."""
    stream, rows = _Reader(payload), []
    for _ in range(stream.number("I")):
        part, (picture, place) = stream.take(stream.number("I")).decode("cp1252"), stream.numbers("Ii")
        rows.append((part, place, Form(picture)))
    if stream.left:
        raise ValueError("unexpected data after the pictures of a mesh")
    return rows


def lamp(radius, colour, fade):
    """The fields of a light that burns day and night, flickers and casts no shadow. fade is its strength."""
    flags = 0x0001 | 0x0008  # It can change, and it flickers
    beam = 1, 90, 1  # How fast light fades with the distance, then two values for spots and shadows
    flicker = 0.3333, 0.2, 8  # How often, how strongly and how far, as in the candles of the stock streets
    return [(b"DATA", numbers("iI4BI6fIf", -1, radius, *colour, 0, flags, *beam, *flicker, 0, 0)),
            (b"FNAM", numbers("f", fade))]


def _spot(position, rotation):
    """A position and the direction to face there, in radians around each axis."""
    if any(abs(angle) > 6.2832 for angle in rotation):
        raise ValueError("a full turn is 6.2832, because angles are in radians")
    return numbers("6f", *position, *rotation)


def teleport(door, position, rotation=(0, 0, 0)):
    """Make a door lead to another door. Whoever uses it arrives at this position near that door."""
    return b"XTEL", numbers("I", door) + _spot(position, rotation) + bytes(4)


def portal(walk_map, triangle):
    """The triangle in front of a door, for the field right after teleport(). navmesh.py finds it."""
    return b"XNDP", numbers("IHH", walk_map, triangle, 0)


def on_compass(title, sort, arrival, radius):
    """The fields that make a reference of MAP_MARKER a place on the compass and on the map.

    The compass shows it hollow from afar. Whoever comes within radius has found it, and then the map sends travellers
    to the reference arrival. sort is the picture, such as 3 for a settlement and 15 for a mine.
    """
    return [(b"XMRK", b""), (b"FNAM", b"\0"), (b"FULL", text(title)), (b"TNAM", numbers("H", sort)),
            (b"XRDS", numbers("f", radius)), (b"XLKR", numbers("II", 0, arrival))]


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


# Conditions

COMPARE = {"==": operator.eq, "!=": operator.ne, ">": operator.gt, ">=": operator.ge, "<": operator.lt,
           "<=": operator.le}
# What a condition can ask, each with its number in the table of SkyrimSE.exe and with the kinds of record that it can
# ask about. An empty kind at the end allows to leave that out, and # stands for a plain number. A yes counts as 1.
#   GetCurrentTime          the hour of the day. Half past one in the afternoon is 13.5
#   GetIsID                 is it this person, named by the NPC_ and not by the ACHR, or one of these things?
#   GetIsAliasRef           is it the one behind the alias with this number in the same quest?
#   GetRelationshipRank     from -4 for an enemy over 0 for a stranger to 4 for a lover
#   GetCrimeGold            the bounty with this faction, or else with that of the person who is asked
#   GetActorValue           the value with this number, such as 68 to 77 for Variable01 to Variable10
#   LocationHasKeyword      does the place have it where the person is? HasKeyword is about the person
#   GetStageDone            needs the number of the stage as second value
FUNCTIONS = {name: (number, kinds) for name, number, kinds in _words(f"""
    GetCurrentTime:18 GetRandomPercent:77 GetGlobalValue:74=GLOB GetItemCount:47={ITEMS}|FLST
    GetIsID:72=NPC_|HAZD|{THINGS} GetIsVoiceType:426=VTYP|FLST GetIsAliasRef:566=# HasKeyword:560=KYWD
    GetDead:46 GetDeadCount:84=NPC_ GetActorValue:14=# GetRelationshipRank:403=ACHR HasLinkedRef:362=KYWD|
    GetInFaction:71=FACT GetFactionRank:73=FACT GetCrimeGold:459=FACT| GetCrimeGoldViolent:375=FACT|
    GetCrimeGoldNonviolent:376=FACT| GetInCell:67=CELL GetInCurrentLoc:359=LCTN GetInWorldspace:310=WRLD|FLST
    LocationHasKeyword:562=KYWD GetQuestRunning:56=QUST GetQuestCompleted:543=QUST GetStage:58=QUST
    GetStageDone:59=QUST GetSitting:159 IsSwimming:185 IsRidingMount:327 IsInScene:590""")}


def condition(function, first=0, compare="==", value=1, second=None, of=0, either=False):
    """One condition of a package, an answer or a quest. All in a row have to hold.

    first is what the function asks for, as a Form. value is a number or the Form of a global. The question goes to
    the person who speaks or acts, or to a placed reference given as of. either joins this condition with the next
    one, so that one of them is enough. check() finds out whether each form is of the right kind.
    """
    if function not in FUNCTIONS or compare not in COMPARE:
        raise ValueError(f"no condition can ask {function} {compare}")
    number, kinds = FUNCTIONS[function]
    if kinds == (b"#",):
        fits = type(first) is int and first >= 0
    elif isinstance(first, Form) and first:
        fits = bool(kinds)
    else:
        fits = first == 0 and (not kinds or b"" in kinds)
    if not fits or (second is None) == (function == "GetStageDone"):
        raise ValueError(f"{function} cannot ask for {first!r}{'' if second is None else f' and {second}'}")
    if of and not isinstance(of, Form):
        raise ValueError(f"only a placed reference can be asked, not {of!r}")
    how = list(COMPARE).index(compare) << 5 | isinstance(value, Form) << 2 | bool(either)
    return b"CTDA", (numbers("B3x", how) + numbers("I" if isinstance(value, Form) else "f", value)
                     + numbers("H2xIIIIi", number, first, second or 0, 2 if of else 0, of, -1))


def read_condition(payload):
    """The values that condition() takes for this field.

    A function that FUNCTIONS does not know comes as its number, and of is None if somebody else is asked who
    cannot be named here, such as the target of an attack.
    """
    how, value, function, first, second, run, of, _ = _Reader(payload).numbers("B3x4sH2xIIIIi")
    name, kinds = next(((name, kinds) for name, (number, kinds) in FUNCTIONS.items() if number == function),
                       (function, ()))
    if how >> 5 >= len(COMPARE):
        raise ValueError("unknown comparison in a condition")
    if kinds and kinds != (b"#",) and not how & 0b1010:  # Otherwise it counts aliases or values of a package
        first = Form(first)
    value = Form.from_bytes(value, "little") if how & 4 else struct.unpack("<f", value)[0]
    of = None if run not in (0, 2) or how & 16 else Form(of) if run else 0
    return name, first, list(COMPARE)[how >> 5], value, second if name == "GetStageDone" else None, of, bool(how & 1)


def blocks(rows):
    """Conditions as read_condition() gives them, in lists of neighbours that are joined by "or".

    In each list one has to hold. The last of all may be joined with a neighbour that never comes.
    """
    found = [[]]
    for row in rows:
        found[-1].append(row)
        if not row[-1]:
            found.append([])
    return [block for block in found if block]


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
BEGIN, END, CHANGE = 1, 2, 4  # Events of an answer or a package. Only a package can change to another one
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


def _meanings(record):
    """Yields (field, its name in the tables, payload).

    A number at the start of a field or in an earlier one can decide what the field holds. For these cases the
    tables have names that end in that number.
    """
    part, values = b"", False
    for tag, payload in record.fields:
        name, first = tag, int.from_bytes(payload[:4], "little")
        if tag in (b"PLDT", b"PLVD", b"PTDA", b"PDTO"):
            name += b"%d" % first  # The sort of place, target or topic
        elif (record.kind, tag) == (b"BOOK", b"DATA"):
            name += b"%d" % (first & 4)  # Whether it teaches a spell
        elif record.kind == b"PERK" and tag in (b"PRKE", b"EPFT"):
            part = b"%d" % (first & 0xFF)  # The sort of effect or value that follows
        elif record.kind == b"PERK" and tag in (b"DATA", b"EPFD"):
            name += part
        elif (record.kind, tag) == (b"PACK", b"PKCU"):
            values = True
        elif values and tag == b"CNAM":
            name = b""  # One of the values, and no longer the combat style
        yield tag, name, payload


def _check_fields(record, localized):
    """Refuse missing or repeated fields, wrong sizes and counts, and a number in place of a text."""
    names = [tag for tag, _ in record.fields]
    missing = [tag for tag in NEEDED.get(record.kind, ()) if tag not in names]
    if missing and record.version == VERSION and not record.flags & DELETED:
        raise ValueError(f"{record} lacks {missing}")
    for tag, name, payload in _meanings(record):
        size, words = _look(SIZES, record.kind, name, tag), _look(TEXT, record.kind, tag)
        if (size, words) != (None, None) or tag in (b"EDID", b"VMAD"):
            many = _look(LISTS, record.kind, tag) or record.kind == b"TES4"  # Each master there has its DATA
            if names.count(tag) > 1 and not many:
                raise ValueError(f"{record} holds {tag} twice")
        if record.version == VERSION and size not in (None, len(payload)):
            raise ValueError(f"{record} has {len(payload)} bytes in {tag}, not {size}")
        if tag == b"EDID" or words and not localized:
            if not re.fullmatch(rb"[\t\n\r -\xff]*\0", payload):
                raise ValueError(f"{record} has no plain text in {tag}")
    for tag, (entry, size) in COUNTS.items():
        count = sum(int.from_bytes(payload, "little") for name, payload in record.fields if name == tag)
        # Only some old quests list the items of an alias without their number
        if count * size != sum(len(row) for name, row in record.fields if name == entry) and (
                tag in names or record.kind != b"QUST"):
            raise ValueError(f"{record} has a wrong count of {entry} in {tag}, or none")


def links(record):
    """Every form or alias that a record names in a known field, a script or a condition: (field, target, kinds)."""
    for tag, name, payload in _meanings(record):
        if tag == b"VMAD":
            yield from ((tag, target, ()) for target in read_scripts(record.kind, payload).targets())
        elif tag == b"CTDA":
            function, first, _, value, _, of, _ = read_condition(payload)
            asked = (first, FUNCTIONS.get(function, (0, ()))[1]), (value, (b"GLOB",)), (of, (b"REFR", b"ACHR"))
            yield from ((tag, form, kinds) for form, kinds in asked if isinstance(form, Form))
        elif tag == b"MODS":
            yield from ((tag, picture, (b"TXST",)) for _, _, picture in read_pictures(payload))
        for place, kinds in _look(FORMS, record.kind, name) or ():
            stream = _Reader(payload if place < 0 else payload[place:place + 4])
            while stream.left:
                yield tag, Form(stream.number("I")), kinds


def foreign(records):
    """The raw IDs of all forms in the first master that these records name."""
    named = {getattr(link, "quest", link) for record in records for _, link, _ in links(record)}
    return {form for form in named if form and not form >> 24}


def _check_links(record, own, stock, slot):
    """Refuse a form or alias that this file should hold and does not, or that is the wrong one for its place.

    stock holds the forms of the first master without their fields, or is None if nobody looked there.
    """
    for tag, link, kinds in links(record):
        form = link.quest if isinstance(link, AliasOf) else link
        target = own.get(form) or (stock or {}).get(form)
        if form >> 24 > slot:
            raise ValueError(f"{record} names a file outside the master list in {tag}")
        if form and target is None and (form >> 24 == slot or form >> 24 == 0 and stock is not None):
            raise ValueError(f"{record} names the missing form {form:08X} in {tag}")
        if target is None:
            continue
        if target.kind in PLACED and not target.flags & PERSISTENT_FLAG:
            raise ValueError(f"{record} names {target} in {tag}, which has to be persistent")
        # Whatever is placed has bounds, and doors lead to each other
        lacks = form in own and tag in (b"NAME", b"XTEL") and not target.first(b"OBND" if tag == b"NAME" else tag)
        if lacks or kinds and target.kind not in kinds and record.version == VERSION:
            sorts = "" if lacks else f". Expected {b', '.join(kinds).decode()}"
            raise ValueError(f"{record} names {target} in {tag}, which is the wrong sort of record there{sorts}")
        if form in own and isinstance(link, AliasOf):
            ids = [payload for name, payload in target.fields if name in (b"ALST", b"ALLS")]
            if link.number not in [int.from_bytes(payload, "little") for payload in ids]:
                raise ValueError(f"{record} names alias {link.number}, which {target} does not have")


def _check_walk(record, own, slot):
    """Refuse a walk map, or its entry in the list of all maps, that names a room or a door which this file lacks."""
    for tag, payload in record.fields:
        if tag == b"NVNM":
            walk = navmesh.decode(payload)
            forms = [door for _, door in walk.doors]
        elif tag == b"NVMI":
            walk = navmesh.decode_info(payload)
            forms = [walk.mesh, *walk.doors]
        else:
            continue
        lost = [f"{form:08X}" for form in (*forms, walk.world or walk.cell) if form >> 24 == slot and form not in own]
        if lost:
            raise ValueError(f"{record} names the missing form {', '.join(lost)} in {tag}")


def check(data, master=None):
    """Decode a plugin, refuse mistakes that can be found without the game, and return the contents.

    Fields that the tables above do not name are passed over. A form of a master is checked for its place in the
    master list only. Given the path of the first master, which has to be Skyrim.esm, its forms are looked up there
    too: each has to exist, be of the right kind and, where it is placed somewhere, be persistent.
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
        name = record.name.lower()
        if record.id in own or name and name in names:
            raise ValueError(f"{record} repeats an ID or an editor ID")
        if record.id >> 24 > len(masters) or not record.id & 0xFFFFFF:
            raise ValueError(f"{record} belongs to no file in the master list")
        own[record.id] = record
        names.add(name)
    stock, answers = None, Counter(record.groups[-1][1] for record in records if record.kind == b"INFO")
    if master:
        stock = {form: Record(kind, form, [], flags) for form, (kind, flags)
                 in headers(master, foreign(records)).items() if not flags & DELETED}
        for kind, form in (b"ACHR", int(PLAYER[-8:], 16)), (b"TXST", NO_PICTURE):
            stock[form] = Record(kind, form, [], PERSISTENT_FLAG)
    for record in records:
        _check_fields(record, bool(found.header.flags & LOCALIZED))
        _check_links(record, own, stock, len(masters))
        _check_walk(record, own, len(masters))
        count = record.number(b"TIFC")
        # A changed topic of a master may still count the answers that stay there
        if record.kind == b"DIAL" and record.version == VERSION and record.id >> 24 == len(masters) and (
                count != answers[record.id]):
            raise ValueError(f"{record} counts {count} answers and has {answers[record.id]}")
    return found


# Building

@dataclass(frozen=True)
class Alias:
    """A quest alias that always holds the same placed reference, for example ref(PLAYER).

    The quest cannot start while another quest has reserved that reference, unless flags has
    0x200. The player can never be reserved. packages come before those that a person has himself.
    """
    id: int
    name: str
    reference: int
    scripts: tuple = ()
    flags: int = 0
    packages: tuple = ()


def _attach(kind, scripts, aliases=(), fragments=None):
    """The script field of a new record in a list, or an empty list without scripts."""
    for rows in (scripts, *(rows for _, rows in aliases)):
        for names in ([row.name for row in rows], *(list(row.properties) for row in rows)):
            if len({name.lower() for name in names}) != len(names) or not all(
                    re.fullmatch(r"\w+", name, re.ASCII) for name in names):
                raise ValueError(f"scripts and their properties need different one-word names, not {names}")
    calls = {fragments.script, *(name for _, name, _ in fragments.calls)} if fragments else set()
    if not calls <= {row.name for row in scripts}:
        raise ValueError(f"functions of {', '.join(calls)} are called, which is not attached")
    attached = Attachment(list(scripts), fragments, list(aliases))
    return [(b"VMAD", write_scripts(kind, attached))] if scripts or aliases else []


class Plugin:
    """A plugin under construction. Methods that add a record return its raw ID as a Form.

    That Form can be used at once as a base, a script property or a door. Numbers from 0x800
    up are free for the plugin's own records. own() gives the Form of one that comes later.
    """

    def __init__(self, name, masters=("Skyrim.esm",), author="", description="", version=1.71):
        self.name, self.masters, self.version = name, tuple(masters), version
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
        self.answers = {}  # Raw ID of a topic to its answers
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
        name = record.name.lower()
        if record.id in self.records or name in self.editor_ids:
            raise ValueError(f"the ID or the editor ID of {record} is already used")
        self.editor_ids |= {name} - {""}
        self.records[record.id] = record
        return record.id

    def _new(self, kind, form, editor_id, fields, flags=0):
        if not re.fullmatch(r"[A-Za-z]\w*", editor_id, re.ASCII) and (editor_id or kind not in PLACED):
            raise ValueError(f"an editor ID has only letters and digits, not {editor_id!r}")
        named = [(b"EDID", text(editor_id))] if editor_id else []
        return self._store(Record(kind, self.own(form), [*named, *fields], flags))

    def add(self, kind, form, editor_id, fields=(), scripts=(), flags=0, fragments=None):
        """A new record of any kind that needs no groups of its own. fields are in file order.

        fragments are functions in one of the scripts that the game calls, for example when a package begins.
        """
        if kind not in KINDS or kind in INNER:
            raise ValueError(f"{kind!r} is not the kind of a separate record")
        return self._new(kind, form, editor_id, [*_attach(kind, scripts, fragments=fragments), *fields], flags)

    def quest(self, form, editor_id, scripts=(), aliases=(), start=False, once=False, priority=0, name=None,
              conditions=(), shows=()):
        """A quest, here a home for scripts and for what people say.

        start makes it begin by itself, and once lets it begin a single time only. conditions apply to everything
        that is said in it. shows are the globals that the player's sentences name as <Global=EditorID>.
        """
        aliases = list(aliases)
        raw, ids = self.own(form), [row.id for row in aliases]
        if len(set(ids)) != len(ids) or not all(row.reference for row in aliases):
            raise ValueError("each alias needs a number of its own and a reference")
        attached = [(AliasOf(raw, row.id), row.scripts) for row in aliases if row.scripts]
        fields = _attach(b"QUST", scripts, attached)
        fields += [(b"FULL", text(name))] if name else []
        flags = (START if start else 0) | (ONCE if once else 0)
        fields += [(b"DNAM", numbers("HBBII", flags, priority, 0, 0, 0)),
                   *((b"QTGL", numbers("I", shown)) for shown in shows), *conditions, (b"NEXT", b""),
                   (b"ANAM", numbers("I", max(ids, default=-1) + 1))]  # The next free alias number
        for row in aliases:
            fields += [(b"ALST", numbers("I", row.id)), (b"ALID", text(row.name)),
                       (b"FNAM", numbers("I", row.flags)), (b"ALFR", numbers("I", row.reference)),
                       *((b"ALPC", numbers("I", package)) for package in row.packages),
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

    def topic(self, form, editor_id, fields):
        """Something to talk about. Its answers follow through answer(), which also counts them."""
        raw = self._new(b"DIAL", form, editor_id, [*fields, (b"TIFC", bytes(4))])
        self.answers[raw] = []
        return raw

    def answer(self, topic, form, fields, flags=0, hours=0, scripts=(), fragments=None):
        """The next answer to a topic. The game gives the first one whose conditions hold.

        fields are those after the link to the answer before it. hours have to pass until it is given again.
        """
        if topic not in self.answers or not 0 <= hours <= 24:
            raise ValueError("an answer needs a topic of this plugin, and rests for 24 hours at most")
        rows = self.answers[topic]
        raw = self._store(Record(b"INFO", self.own(form), [
            *_attach(b"INFO", scripts, fragments=fragments), (b"ENAM", numbers("HH", flags, int(hours * 65535 / 24))),
            (b"PNAM", numbers("I", rows[-1].id if rows else 0)), (b"CNAM", b"\0"), *fields]))
        rows.append(self.records[raw])
        self.records[topic].fields[-1] = b"TIFC", numbers("I", len(rows))
        return raw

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
            names = {tag for tag in held if _look(TEXT, record.kind, tag)}
            names |= {b"DATA"} if record.kind == b"GMST" and record.edid[:1] in "sS" else set()
            if record.kind not in PLAIN or b"COED" in held:
                raise ValueError(f"the order of the fields in {record.key} is unknown, so pass them all")
            if changes.keys() - held or (names & held) - changes.keys():
                raise ValueError(f"change only fields that {record.key} has, and give its names as text")
            fields = [(tag, payload) for tag, payloads in {**record.fields, **changes}.items()
                      if (record.kind, tag) not in PER_FILE for payload in payloads]
        world = self.ref(record.world) if record.world else 0
        if world and (world not in self.records or not record.flags & PERSISTENT_FLAG):
            raise ValueError("of the cells of a world only the one for its lasting things can be opened")
        raw = self._store(Record(record.kind, self.ref(record.key), list(fields), record.flags))
        if record.kind == b"CELL":
            self.cells[raw] = world, []
        return raw

    def open(self, cell, world=None):
        """Open a cell of a master, so that place() can add to it. records.py supplies the records.

        The cells of a world lie in squares, apart from the one that keeps its lasting things. Only that one can be
        opened, together with its world. The game takes nothing from these copies but what is put inside, so the
        names and settings there stay as the other files have them.
        """
        if cell.kind != b"CELL" or world and (cell.world != world.key or not cell.flags & PERSISTENT_FLAG):
            raise ValueError("expected a cell, and with a world the one that keeps its lasting things")
        for record in (world, cell) if world else (cell,):
            raw = self.override(record, {b"FULL": []} if b"FULL" in record.fields else None)
            self.records[raw].flags |= PARTIAL
        return raw

    def take_over(self, room, changes, drop=()):
        """Make a room of a master ours: its settings are replaced, and what stands in it can be changed.

        room comes from records.py. changes maps fields to new payloads, and drop has those to leave out. All others
        stay as they are, and so does everything in the room that change() is not called for.
        """
        if room.kind != b"CELL" or room.world:
            raise ValueError("expected a room")
        kept = [(tag, payload) for tag, (payload, *_) in room.fields.items() if tag not in drop]
        fields = [(tag, changes.get(tag, payload)) for tag, payload in kept]
        return self.override(room, fields=fields + [row for row in changes.items() if row[0] not in dict(kept)])

    def change(self, cell, record, changes=None, drop=(), persistent=False):
        """Replace something that a master has placed in an open cell. Every field that is not named stays as it is.

        persistent makes it known to scripts even while nobody is near. In a city it also moves to the one cell that
        keeps the lasting things.
        """
        if cell not in self.cells or record.kind not in PLACED:
            raise ValueError("expected something that stands in a cell which this plugin replaces")
        changes = dict(changes or {})
        fields = [(tag, changes.pop(tag, payload)) for tag, payloads in record.fields.items() for payload in payloads
                  if tag not in drop]
        last = next(i for i, (tag, _) in enumerate(fields) if tag in (b"XSCL", b"DATA"))
        fields[last:last] = changes.items()
        flags = record.flags | PERSISTENT_FLAG * persistent
        raw = self._store(Record(record.kind, self.ref(record.key), fields, flags))
        self.cells[cell][1].append(self.records[raw])
        return raw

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
        # Stored, 0.01 is slightly less than that. Official files stop at 10, but the game itself has no such limit
        if scale is not None and not 0.01 <= round(scale, 4) <= 20:
            raise ValueError("the scale runs from 0.01 to 20")
        extra = list(extra)
        if {tag for tag, _ in extra} & {b"EDID", b"VMAD", b"NAME", b"XSCL", b"DATA"}:
            raise ValueError("extra repeats a field that has its own argument")
        fields = [*_attach(kind, scripts), (b"NAME", numbers("I", base)), *extra]
        fields += [] if scale is None else [(b"XSCL", numbers("f", scale))]
        fields += [(b"DATA", _spot(position, rotation))]
        raw = self._new(kind, form, editor_id, fields, flags)
        contents.append(self.records[raw])
        return raw

    def walk_map(self, cell, form, payload):
        """Tell people where they can walk in a cell of this plugin. navmesh.py makes the payload.

        form is a number of our own, or ref() of a map in a master that this one replaces.
        """
        if cell not in self.cells:
            raise ValueError("expected a cell that this plugin defines or replaces")
        raw = form if isinstance(form, Form) else self.own(form)
        self._store(Record(b"NAVM", raw, [(b"NVNM", payload)], COMPRESSED))
        self.cells[cell][1].append(self.records[raw])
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
                tops[row.kind] += [Group(TOPIC, raw, self.answers[raw])] if self.answers.get(raw) else []
        tops[b"CELL"] = [Group(BLOCK, block, [Group(SUBBLOCK, *part) for part in sorted(parts.items())])
                         for block, parts in sorted(blocks.items())]
        return [Group(TOP, kind, items) for kind, items in tops.items() if items]

    def data(self):
        """The finished file, decoded again and checked."""
        groups = self._groups()
        used = [raw & 0xFFFFFF for raw in self.records if raw >> 24 == len(self.masters)]
        next_id = max(used, default=FIRST_ID - 1) + 1
        fields = [(b"HEDR", numbers("fII", self.version, _count(groups), next_id)), (b"CNAM", text(self.author))]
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
