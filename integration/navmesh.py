"""Write and strictly read walk maps, which tell people where they can go.

A walk map is a NAVM record in its cell. The one NAVI record lists every walk map with its doors, so that
somebody can plan a way through rooms that are not loaded.

    walk = geometry(corners, triangles, cell, doors=[(x, y, z, door)])
    encode(walk)                       the NVNM field of a NAVM record
    listing([info(walk, map)], roads)  the fields of a NAVI record
    faults(walk)                       everything that no sound map of the stock game does

Layout and rules were taken from the 20,224 maps in the 80 official files of Skyrim SE 1.7.104. All of them
come back as the same bytes after decode() and encode().
"""

from collections import defaultdict
from dataclasses import dataclass, field
import math
import struct


VERSION = 12  # Of every map, and of the NAVI record
CELL, DOOR = 0xA5E9A03C, 0xE48B73F3  # Checksums of the class names PathingCell and PathingDoor
# Flags of a triangle. The bits 1, 2 and 4 say that an edge leads to another map
FOUND, DOORWAY, WATER, PREFERRED = 0x800, 0x400, 0x200, 0x40
KNOWN_FLAGS, KNOWN_COVER = 0x1F47, 0x4FFF
NAVI = 0x012FB4  # The one NAVI record. The game adds the entries of every plugin together
ISLAND = 0x20
MOST_SQUARES = 12


@dataclass
class Mesh:
    """One walk map. finish() fills in everything after cover."""
    world: int = 0  # Raw ID of the worldspace, or 0 for an interior
    cell: int = 0  # Raw ID of the interior, or grid y and grid x as two signed 16-bit numbers
    verts: list = field(default_factory=list)  # Corners as (x, y, z)
    tris: list = field(default_factory=list)  # Three corners, neighbours over 0-1, 1-2 and 2-0, flags, cover
    links: list = field(default_factory=list)  # (kind, map, triangle). A flagged edge has an index here as neighbour
    doors: list = field(default_factory=list)  # (triangle, raw ID of a door)
    cover: list = field(default_factory=list)  # Triangles with something to hide behind. May stay empty
    size: int = 0  # A grid of size x size squares lies over the map
    step: tuple = (0.0, 0.0)
    low: tuple = (0.0, 0.0, 0.0)
    high: tuple = (0.0, 0.0, 0.0)
    grid: list = field(default_factory=list)  # The triangles in each square, row by row from the south-west


@dataclass
class Info:
    """What the NAVI record says about one map. All of it follows from the map."""
    mesh: int = 0
    flags: int = 0  # ISLAND, or 0x40 for ten crossroads of the stock game
    at: tuple = (0.0, 0.0, 0.0)  # The mean of all corners
    share: float = 0.0  # Preferred triangles among all
    merged: list = field(default_factory=list)  # Other maps next to this one
    wanted: list = field(default_factory=list)  # Those that a preferred triangle leads to
    doors: list = field(default_factory=list)
    island: tuple = ()  # Low corner, high corner, triangles and corners of a separate piece
    world: int = 0
    cell: int = 0


class _Reader:
    """Take values one after another and refuse to read past the end."""

    def __init__(self, data):
        self.data, self.pos = data, 0

    def take(self, layout):
        size = struct.calcsize("<" + layout)
        if self.pos + size > len(self.data):
            raise ValueError("a walk map ends too early")
        self.pos += size
        return struct.unpack_from("<" + layout, self.data, self.pos - size)

    def rows(self, layout):
        """A list, which begins with the number of its entries."""
        count, = self.take("I")
        if count * struct.calcsize("<" + layout) > len(self.data) - self.pos:
            raise ValueError("a walk map ends too early")
        return [self.take(layout) for _ in range(count)]

    def column(self, layout):
        return [value for value, in self.rows(layout)]

    def end(self):
        if self.pos != len(self.data):
            raise ValueError(f"{len(self.data) - self.pos} bytes too many in a walk map")


def _rows(layout, items):
    return struct.pack("<I", len(items)) + b"".join(struct.pack("<" + layout, *item) for item in items)


def _column(layout, items):
    return struct.pack(f"<I{len(items)}{layout}", len(items), *items)


def decode(data):
    """The Mesh in the NVNM field of a NAVM record."""
    stream = _Reader(data)
    version, kind, world, cell = stream.take("4I")
    if (version, kind) != (VERSION, CELL):
        raise ValueError(f"unknown walk map {version}, {kind:08X}")
    walk = Mesh(world, cell, stream.rows("3f"), [list(tri) for tri in stream.rows("3H3h2H")], stream.rows("IIH"))
    doors = stream.rows("HII")
    if any(kind != DOOR for _, kind, _ in doors):
        raise ValueError("unknown kind of door")
    walk.doors, walk.cover = [(tri, door) for tri, _, door in doors], stream.column("H")
    walk.size, = stream.take("I")
    if walk.size > MOST_SQUARES:
        raise ValueError(f"a walk map has at most {MOST_SQUARES} squares in a row")
    walk.step, walk.low, walk.high = stream.take("2f"), stream.take("3f"), stream.take("3f")
    walk.grid = [stream.column("H") for _ in range(walk.size ** 2)]
    stream.end()
    return walk


def encode(walk):
    """The NVNM field for a Mesh."""
    return b"".join([
        struct.pack("<4I", VERSION, CELL, walk.world, walk.cell), _rows("3f", walk.verts), _rows("3H3h2H", walk.tris),
        _rows("IIH", walk.links), _rows("HII", [(tri, DOOR, door) for tri, door in walk.doors]),
        _column("H", walk.cover), struct.pack("<I8f", walk.size, *walk.step, *walk.low, *walk.high),
        *(_column("H", square) for square in walk.grid)])


def decode_info(data):
    """The Info in one NVMI field of the NAVI record."""
    stream = _Reader(data)
    entry = Info(*stream.take("II"), stream.take("3f"), *stream.take("f"), stream.column("I"), stream.column("I"))
    doors = stream.rows("II")
    if any(kind != DOOR for kind, _ in doors):
        raise ValueError("unknown kind of door")
    entry.doors = [door for _, door in doors]
    if stream.take("B")[0]:
        entry.island = stream.take("3f"), stream.take("3f"), stream.rows("3H"), stream.rows("3f")
    kind, entry.world, entry.cell = stream.take("3I")
    if kind != CELL:
        raise ValueError("unknown kind of cell")
    stream.end()
    return entry


def encode_info(entry):
    """The NVMI field for an Info."""
    island = b""
    if entry.island:
        low, high, triangles, corners = entry.island
        island = struct.pack("<6f", *low, *high) + _rows("3H", triangles) + _rows("3f", corners)
    return b"".join([
        struct.pack("<II4f", entry.mesh, entry.flags, *entry.at, entry.share), _column("I", entry.merged),
        _column("I", entry.wanted), _rows("II", [(DOOR, door) for door in entry.doors]),
        struct.pack("<B", bool(entry.island)), island, struct.pack("<3I", CELL, entry.world, entry.cell)])


# Making one

def _single(value):
    """The number that a file with 32-bit fractions can hold."""
    return struct.unpack("<f", struct.pack("<f", value))[0]


def area(a, b, c):
    """Twice the area seen from above. Positive if the corners run counter-clockwise."""
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def height(a, b, c, x, y):
    """The height of a triangle at a place, or None beside it."""
    whole = area(a, b, c)
    if not whole:
        return None
    u, v, w = area(b, c, (x, y)) / whole, area(c, a, (x, y)) / whole, area(a, b, (x, y)) / whole
    return u * a[2] + v * b[2] + w * c[2] if min(u, v, w) >= -1e-6 else None


def touches(a, b, c, west, south, east, north):
    """Does a triangle, seen from above, share a point with a square?"""
    if (max(a[0], b[0], c[0]) < west or min(a[0], b[0], c[0]) > east
            or max(a[1], b[1], c[1]) < south or min(a[1], b[1], c[1]) > north):
        return False
    square = (west, south), (east, south), (east, north), (west, north)
    turn = 1 if area(a, b, c) >= 0 else -1  # Some edge has the whole square on its outer side if they are apart
    return not any(all(turn * area(p, q, corner) < 0 for corner in square) for p, q in ((a, b), (b, c), (c, a)))


def squares(count):
    """How many squares a map with so many triangles has in a row. True for every official map."""
    return 1 if count < 17 else min(MOST_SQUARES, count // 50 + 2)


def corners_of(walk, tri):
    return [walk.verts[i] for i in walk.tris[tri][:3]]


def in_square(walk, square, slack):
    """The triangles that touch one square of the grid, made larger by slack."""
    west = walk.low[0] + square % walk.size * walk.step[0]
    south = walk.low[1] + square // walk.size * walk.step[1]
    box = west - slack, south - slack, west + walk.step[0] + slack, south + walk.step[1] + slack
    return [tri for tri in range(len(walk.tris)) if touches(*corners_of(walk, tri), *box)]


def finish(walk):
    """Fill in the bounds and the grid."""
    walk.verts = [tuple(map(_single, corner)) for corner in walk.verts]
    walk.low, walk.high = (tuple(map(edge, zip(*walk.verts))) for edge in (min, max))
    walk.size = squares(len(walk.tris))
    walk.step = tuple(_single((walk.high[axis] - walk.low[axis]) / walk.size) for axis in (0, 1))
    walk.grid = [in_square(walk, square, 0.01) for square in range(walk.size ** 2)]
    return walk


def under(walk, x, y, z, slack=60.0):
    """The triangle at a place, the one nearest in height if there are several storeys, or None."""
    levels = ((height(*corners_of(walk, tri), x, y), tri) for tri in range(len(walk.tris)))
    near = [(abs(level - z), tri) for level, tri in levels if level is not None and abs(level - z) <= slack]
    return min(near)[1] if near else None


def geometry(corners, triangles, cell, doors=(), world=0, flags=None):
    """A complete walk map from corners and triangles, which run counter-clockwise seen from above.

    doors holds (x, y, z, door): the place where somebody stands who has just come in through that door. The
    XTEL field of the door on the other side names it. In the official files a door belongs to that triangle.
    """
    sides = {}
    for number, tri in enumerate(triangles):
        for edge in range(3):
            side = tri[edge], tri[(edge + 1) % 3]
            if side in sides:
                raise ValueError(f"triangles {sides[side]} and {number} lie on the same side of an edge")
            sides[side] = number
    walk = Mesh(world, cell, [tuple(corner) for corner in corners])
    for number, tri in enumerate(triangles):
        near = [sides.get((tri[(edge + 1) % 3], tri[edge]), -1) for edge in range(3)]
        walk.tris.append([*tri, *near, FOUND | (flags[number] if flags else 0), 0])
    finish(walk)
    for door in doors:
        add_door(walk, *door)
    walk.doors.sort()
    return walk


def add_door(walk, x, y, z, door):
    """Join a door to the triangle where its user arrives. Works for the maps of the stock game as well."""
    tri = under(walk, x, y, z)
    if tri is None:
        raise ValueError(f"nobody can walk at {x:.0f}, {y:.0f}, {z:.0f}, where the door {door:08X} leads")
    walk.tris[tri][6] |= DOORWAY
    walk.doors.append((tri, door))
    return tri


def info(walk, number, main=True):
    """The entry of a walk map in the NAVI record. number is the raw ID of its NAVM record.

    A cell has one main map. An entry for a separate piece beside it carries the whole geometry.
    """
    wanted, merged = [], []
    for tri in walk.tris:
        others = [walk.links[tri[3 + edge]][1] for edge in range(3) if tri[6] >> edge & 1]
        (wanted if tri[6] & PREFERRED else merged).extend(others)
    wanted = list(dict.fromkeys(wanted))
    merged = [other for other in dict.fromkeys(merged) if other not in wanted]
    at = tuple(_single(math.fsum(axis) / len(walk.verts)) for axis in zip(*walk.verts))
    share = _single(sum(bool(tri[6] & PREFERRED) for tri in walk.tris) / len(walk.tris))
    island = () if main else (walk.low, walk.high, [tuple(tri[:3]) for tri in walk.tris], list(walk.verts))
    return Info(number, 0 if main else ISLAND, at, share, merged, wanted, [door for _, door in walk.doors], island,
                walk.world, walk.cell)


def listing(entries, roads):
    """The fields of a NAVI record. roads is the NVPP field of the stock record, which every official plugin repeats.

    An entry replaces an earlier one for the same map. All other entries of earlier plugins stay.
    """
    return [(b"NVER", struct.pack("<I", VERSION)), *((b"NVMI", encode_info(entry)) for entry in entries),
            (b"NVPP", roads)]


# Checking one

def pieces(walk):
    """Groups of triangles that hang together."""
    seen, found = set(), []
    for start in range(len(walk.tris)):
        if start in seen:
            continue
        seen.add(start)
        todo, group = [start], []
        while todo:
            group.append(todo.pop())
            tri = walk.tris[group[-1]]
            near = {tri[3 + edge] for edge in range(3) if not tri[6] >> edge & 1} - {-1} - seen
            seen |= near
            todo += near
        found.append(group)
    return found


def _faulty_triangle(walk, tri):
    """Yields what is wrong with the numbers of one triangle."""
    size = area(*corners_of(walk, tri))
    if size < 1:
        yield "a triangle runs clockwise" if size < 0 else "a triangle without area"
    *corners, _, _, _, flags, cover = walk.tris[tri]
    if flags & ~KNOWN_FLAGS or cover & ~KNOWN_COVER:
        yield "an unknown triangle flag"
    for edge in range(3):
        near = walk.tris[tri][3 + edge]
        if flags >> edge & 1:
            if not 0 <= near < len(walk.links):
                yield "an edge names a link that does not exist"
        elif not -1 <= near < len(walk.tris):
            yield "a neighbour that does not exist"
        elif near >= 0:
            back, other = (corners[(edge + 1) % 3], corners[edge]), walk.tris[near]
            if not any(other[3 + side] == tri and (other[side], other[(side + 1) % 3]) == back for side in range(3)):
                yield "neighbours disagree about their edge"


def _faulty_net(walk):
    """Yields what is wrong with corners and edges as a whole."""
    sides = defaultdict(list)
    for number, tri in enumerate(walk.tris):
        for edge in range(3):
            sides[tri[edge], tri[(edge + 1) % 3]].append((number, edge))
    if len({corner for side in sides for corner in side}) != len(walk.verts):
        yield "a corner that nobody uses"
    if len(set(walk.verts)) != len(walk.verts):
        yield "two corners at the same place"
    for side, users in sides.items():
        if len(users) > 1:
            yield "two triangles on the same side of an edge"
        if side[::-1] in sides and any(walk.tris[number][3 + edge] == -1 for number, edge in users):
            yield "two triangles share an edge and do not know it"
    linked = sorted(tri[3 + edge] for tri in walk.tris for edge in range(3) if tri[6] >> edge & 1)
    if linked != list(range(len(walk.links))) or any(kind > 2 for kind, _, _ in walk.links):
        yield "a link that no edge uses, or two edges use, or of an unknown kind"
    if {tri for tri, _ in walk.doors} != {number for number, tri in enumerate(walk.tris) if tri[6] & DOORWAY}:
        yield "door triangles and door flags disagree"
    if walk.cover != sorted(set(walk.cover)) or walk.cover and walk.cover[-1] >= len(walk.tris):
        yield "a wrong list of cover"


def _faulty_grid(walk):
    """Yields what is wrong with the bounds and the squares."""
    if [tuple(map(edge, zip(*walk.verts))) for edge in (min, max)] != [tuple(walk.low), tuple(walk.high)]:
        yield "wrong bounds"
    widths = [walk.high[axis] - walk.low[axis] for axis in (0, 1)]
    if walk.size != squares(len(walk.tris)) or len(walk.grid) != walk.size ** 2:
        yield "a wrong number of squares"
    elif any(abs(step * walk.size - width) > 1e-5 * max(1, width) for step, width in zip(walk.step, widths)):
        yield "a wrong width of the squares"
    elif any(square != sorted(set(square)) for square in walk.grid):
        yield "a square without order"
    elif set().union(*walk.grid) != set(range(len(walk.tris))):
        yield "a triangle in no square, or a square with one that does not exist"
    elif any(set(in_square(walk, number, -0.05)) - set(square) for number, square in enumerate(walk.grid)):
        yield "a square misses a triangle"


def faults(walk):
    """What is wrong with a walk map, as short texts. Of the official maps indoors, 92 percent have no fault."""
    if not walk.tris or not walk.verts:
        return ["no ground"]
    if not all(math.isfinite(value) for row in (*walk.verts, walk.low, walk.high, walk.step) for value in row):
        return ["a number that is not finite"]
    if any(corner >= len(walk.verts) for tri in walk.tris for corner in tri[:3]):
        return ["a triangle names a corner that does not exist"]
    found = [fault for tri in range(len(walk.tris)) for fault in _faulty_triangle(walk, tri)]
    return list(dict.fromkeys([*found, *_faulty_net(walk), *_faulty_grid(walk)]))
