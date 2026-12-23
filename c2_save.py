"""Read only the C2 checkpoint, plugin groups, player position and opening quests."""

import argparse
import io
import json
import math
import re
import struct
import sys
import zlib
from pathlib import Path

from records import DELETED, iter_records, profile


QUESTS = {0x3372B: "MQ101", 0x4E50D: "MQ102", 0x2BF9C: "MQ102A", 0x2610A: "MQ102B"}
POSITION_FIELDS = 0x0200000E  # Move, Havok move, cell change or promotion
MAX_BYTES = 64 * 1024 * 1024  # Small early-game test saves only.


def _read(stream, size):
    if size < 0 or size > MAX_BYTES:
        raise ValueError("invalid C2 section length")
    block = stream.read(size)
    if len(block) != size:
        raise ValueError("truncated save")
    return block


def _unpack(stream, fmt):
    layout = struct.Struct("<" + fmt)
    return layout.unpack(_read(stream, layout.size))


def _body(stream, method):
    if method == 0:
        raw = stream.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise ValueError("save exceeds C2 limit")
        return raw
    if method != 2:
        raise ValueError("expected an uncompressed or LZ4 Skyrim SE save")
    size, packed = _unpack(stream, "II")
    if not 0 < size <= MAX_BYTES:
        raise ValueError("invalid LZ4 size")
    data = _read(stream, packed)
    if stream.read(1):
        raise ValueError("unexpected data after LZ4 block")
    try:
        from lz4.block import decompress, LZ4BlockError
    except ImportError as error:
        raise ValueError("install the local lz4 dependency in docs/C2_PLAYTEST.md") from error
    try:
        raw = decompress(data, uncompressed_size=size)
    except LZ4BlockError as error:
        raise ValueError("invalid LZ4 block") from error
    if len(raw) != size:
        raise ValueError("LZ4 size mismatch")
    return raw


def _plugins(stream, order):
    def names(fmt):
        return [_read(stream, _unpack(stream, "H")[0]).decode("utf-8").casefold()
                for _ in range(_unpack(stream, fmt)[0])]

    form, size = _unpack(stream, "BI")
    if form != 78:
        raise ValueError("expected form version 78")
    full, light = names("B"), names("H")
    saved = full + light
    if stream.tell() != 5 + size or len(set(saved)) != len(saved):
        raise ValueError("malformed plugin table")
    expected = [path.name.casefold() for path in order]
    same = set(expected) == set(saved)
    # An ESS stores separate full and light indices. Their interleaving is lost.
    rank = {name: i for i, name in enumerate(expected)}
    ordered = same and all(group == sorted(group, key=rank.__getitem__) for group in (full, light))
    return dict(full=len(full), light=len(light), same_plugins=same, same_order=ordered)


def _ref(stream, ids):
    kind, index = divmod(int.from_bytes(_read(stream, 3), "big"), 1 << 22)
    if kind == 1 or (kind == 0 and index == 0):
        return index
    if kind == 2:
        return 0xFF000000 | index
    if kind != 0 or index > len(ids) // 4:
        raise ValueError("invalid form reference")
    return struct.unpack_from("<I", ids, (index - 1) * 4)[0]


def _payload(raw, size):
    if not size:
        return io.BytesIO(raw)
    if size > MAX_BYTES:
        raise ValueError("oversized change record")
    decoder = zlib.decompressobj()
    try:
        result = decoder.decompress(raw, size + 1)
    except zlib.error as error:
        raise ValueError("invalid compressed change record") from error
    if len(result) != size or not decoder.eof or decoder.unused_data:
        raise ValueError("change record size mismatch")
    return io.BytesIO(result)


def _quest(stream, fields):
    if fields & 1:
        _read(stream, 6)  # Generic form flags
    flags = _unpack(stream, "H")[0] if fields & 2 else None
    if fields & 4:
        _read(stream, 4)  # Script delay
    stages = None
    if fields & 0x80000000:
        first = _read(stream, 1)
        extra = first[0] & 3
        if extra == 3:
            raise ValueError("invalid stage count encoding")
        count = int.from_bytes(first + _read(stream, extra), "little") >> 2
        stages = dict(struct.iter_unpack("<HB", _read(stream, 3 * count)))
        if len(stages) != count:
            raise ValueError("duplicate quest stage")
    return dict(flags=flags, stages=stages)


def inspect_save(stream, order):
    if _read(stream, 13) != b"TESV_SAVEGAME":
        raise ValueError("expected a Skyrim save")
    size, version, number = _unpack(stream, "III")
    if version != 12 or not 24 <= size <= 65536:
        raise ValueError("unsupported Skyrim SE header")
    stream.seek(_unpack(stream, "H")[0], 1)  # Skip character name
    level, = _unpack(stream, "I")
    if stream.tell() > 17 + size - 10:
        raise ValueError("invalid save header")
    stream.seek(17 + size - 10)
    width, height, method = _unpack(stream, "IIH")
    if width * height * 4 > MAX_BYTES:
        raise ValueError("oversized thumbnail")
    base = stream.seek(width * height * 4, 1)  # Skip thumbnail
    body = _body(stream, method)
    source = io.BytesIO(body)
    report = _plugins(source, order)
    quests = dict.fromkeys(QUESTS.values())
    report.update(number=number, level=level, world=None, xyz=None, quests=quests)

    # Offsets refer to the file with the decompressed body in place of the block.
    ids_at, _, _, _, start, end, _, _, _, count = _unpack(source, "10I")
    _read(source, 60)
    if not source.tell() <= start - base <= end - base <= ids_at - base < len(body):
        raise ValueError("invalid save table offsets")
    source.seek(ids_at - base)
    ids = _read(source, 4 * _unpack(source, "I")[0])
    source.seek(start - base)
    for _ in range(count):
        form = _ref(source, ids)
        fields, tag, _version = _unpack(source, "IBB")
        kind, width = tag & 63, tag >> 6
        if width == 3:
            raise ValueError("invalid change record length type")
        stored, expanded = _unpack(source, "BHI"[width] * 2)
        if source.tell() + stored > end - base:
            raise ValueError("change record exceeds table")
        if kind == 8 and form in QUESTS:
            name = QUESTS[form]
            if quests[name] is not None:
                raise ValueError("duplicate quest record")
            quests[name] = _quest(_payload(_read(source, stored), expanded), fields)
        elif kind == 1 and form == 0x14 and fields & POSITION_FIELDS:
            if report["xyz"] is not None:
                raise ValueError("duplicate player position")
            actor = _payload(_read(source, stored), expanded)
            report["world"] = _ref(actor, ids)  # May instead be an interior cell.
            report["xyz"] = list(_unpack(actor, "3f"))
            _read(actor, 12)  # Rotation
            if not all(map(math.isfinite, report["xyz"])):
                raise ValueError("invalid position")
        else:
            source.seek(stored, 1)
    if source.tell() != end - base:
        raise ValueError("incomplete change table")
    return report


def checkpoint(directory, slot):
    """Never guess between characters or fall back to the standard Saves directory."""
    if (directory.name != "SI_C2" or directory.resolve().name != "SI_C2"
            or directory.is_symlink() or not directory.is_dir()):
        raise ValueError("expected the dedicated SI_C2 directory")
    if not re.fullmatch(r"(?:Auto)?Save[0-9]+", slot, re.I):
        raise ValueError("expected a slot such as Save1")
    matches = [p for p in directory.glob("*.ess") if p.name.lower().startswith(slot.lower() + "_")]
    if len(matches) != 1 or matches[0].is_symlink() or not matches[0].is_file():
        raise ValueError("expected exactly one regular file for the test slot")
    return matches[0]


def exit_distance(report, order):
    """Compare with the outdoor teleport target of Helgen Keep's exit door."""
    if report["world"] != 0x3C or not report["same_order"]:
        return None
    target = None
    for ref in iter_records(order, {b"REFR"}):
        if ref.key == "Skyrim.esm:00091608":
            target = None if ref.flags & DELETED else ref.fields.get(b"XTEL", [None])[0]
    if target and len(target) >= 16:
        door, x, y, z = struct.unpack_from("<I3f", target)
        if door == 0x5EB06:
            return round(math.dist(report["xyz"], (x, y, z)), 2)
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("slot")
    parser.add_argument("data", type=Path)
    args = parser.parse_args()
    sys.path.insert(0, str(Path(__file__).resolve().parent / ".local/C2/deps"))
    try:
        path = checkpoint(args.directory, args.slot)
        order = profile(args.data)
        with path.open("rb") as stream:
            report = inspect_save(stream, order)
        report["helgen_exit_distance"] = exit_distance(report, order)
    except OSError:
        parser.error("cannot access the test checkpoint or game profile")
    except ValueError as error:
        parser.error(str(error))
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
