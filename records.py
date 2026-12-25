"""Read selected Skyrim SE record types in an explicit, reproducible file order."""

import mmap
import struct
import zlib
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path


CORE = ("Skyrim.esm", "Update.esm", "Dawnguard.esm", "HearthFires.esm", "Dragonborn.esm")
SUFFIXES = {".esm", ".esp", ".esl"}
HEADER = struct.Struct("<4sIII8x")
FIELD = struct.Struct("<4sH")
DELETED = 0x20
COMPRESSED = 0x40000


def profile(data_dir: Path, order: Path | None = None) -> list[Path]:
    """Choose the stock files or a complete, one-filename-per-line analysis order."""
    manifest = order or data_dir.parent / "Skyrim.ccc"
    names = [] if order else list(CORE)
    for line in manifest.read_text(encoding="utf-8-sig").splitlines():
        name = line.strip()
        if name and not name.startswith("#"):
            names.append(name)
    available = {p.name.lower(): p for p in data_dir.iterdir()
                 if p.suffix.lower() in SUFFIXES and p.is_file()}
    if not names or names[0].lower() != "skyrim.esm":
        raise ValueError("analysis order must start with Skyrim.esm")
    paths = []
    for name in names:
        path = available.get(name.lower())
        if path is None or path in paths:
            raise ValueError(f"missing or duplicate plugin in analysis order: {name}")
        paths.append(path)
    return paths


def _key(source, masters, raw):
    if not raw:
        return ""
    slot = raw >> 24
    if slot > len(masters):
        return ""
    owner = source if slot == len(masters) else masters[slot]
    return f"{owner}:{raw & 0xFFFFFF:08X}"


@dataclass(slots=True)
class Record:
    key: str
    kind: bytes
    source: str
    masters: tuple[str, ...]
    fields: dict[bytes, list[bytes]]
    flags: int = 0
    top_group: bytes = b""
    world_id: int = 0

    @property
    def world(self):
        """Resolve an enclosing world-children group in this file's master order."""
        return self.ref(self.world_id)

    @property
    def edid(self):
        names = self.fields.get(b"EDID")
        return names[0].rstrip(b"\0").decode("cp1252", errors="replace") if names else ""

    def ref(self, raw: int) -> str:
        return _key(self.source, self.masters, raw)


def fields(payload):
    result = defaultdict(list)
    pos = 0
    while pos < len(payload):
        tag, size = FIELD.unpack_from(payload, pos)
        pos += FIELD.size
        if tag == b"XXXX":
            if size != 4:
                raise ValueError("invalid extended size")
            size = struct.unpack_from("<I", payload, pos)[0]
            tag, _ = FIELD.unpack_from(payload, pos + 4)
            pos += 4 + FIELD.size
        if pos + size > len(payload):
            raise ValueError("truncated field")
        result[tag].append(payload[pos:pos + size])
        pos += size
    return dict(result)


def _payload(data, start, end, flags):
    raw = data[start:end]
    if flags & COMPRESSED:
        expected = struct.unpack_from("<I", raw)[0]
        decoder = zlib.decompressobj()
        raw = decoder.decompress(raw[4:], expected + 1)
        if len(raw) != expected or not decoder.eof or decoder.unused_data:
            raise ValueError("invalid compressed record")
    return fields(raw)


def _walk(data, pos, end, kinds, depth=0, top_group=b"", world_id=0):
    """Skip unrelated top-level groups. Placed references nest below CELL and WRLD."""
    if depth > 32:
        raise ValueError("excessive group nesting")
    while pos < end:
        if pos + HEADER.size > end:
            raise ValueError("truncated record header")
        kind, size, flags, form = HEADER.unpack_from(data, pos)
        body = pos + HEADER.size
        if kind == b"GRUP":
            limit = pos + size
            if limit < body or limit > end:
                raise ValueError("invalid group size")
            group = data[pos + 8:pos + 12]
            if depth or group in kinds or (b"REFR" in kinds and group in (b"CELL", b"WRLD")):
                # In a GRUP header these two slots are the label and group type.
                # Only a direct world-children group identifies a worldspace.
                child_world = world_id
                if form == 1:
                    child_world = flags if depth == 1 and top_group == b"WRLD" else 0
                yield from _walk(data, body, limit, kinds, depth + 1, top_group or group, child_world)
        else:
            limit = body + size
            if limit > end:
                raise ValueError("truncated record")
            if kind in kinds:
                yield kind, form, flags, _payload(data, body, limit, flags), top_group, world_id
        pos = limit


def iter_records(paths, kinds):
    """Yield versions including tombstones, resolving master names against earlier files."""
    loaded = {}
    for path in paths:
        try:
            with path.open("rb") as stream, mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ) as data:
                kind, size, flags, _ = HEADER.unpack_from(data)
                start = HEADER.size + size
                if kind != b"TES4" or start > len(data):
                    raise ValueError("missing or truncated TES4 header")
                header = _payload(data, HEADER.size, start, flags)
                names = [raw.rstrip(b"\0").decode("cp1252").lower()
                         for raw in header.get(b"MAST", [])]
                for name in names:
                    if name not in loaded:
                        raise ValueError(f"missing or out-of-order master {name}")
                masters = tuple(loaded[name] for name in names)
                source = "Skyrim.esm" if path.name.lower() == "skyrim.esm" else path.name
                loaded[source.lower()] = source
                for kind, raw, flags, content, scope, world_id in _walk(data, start, len(data), kinds):
                    key = _key(source, masters, raw)
                    # One stock game setting has an out-of-range slot. GMSTs are
                    # matched by editor ID below. Keep the full raw ID for evidence.
                    if not key and kind == b"GMST":
                        key = f"{source}:{raw:08X}"
                    if not key:
                        raise ValueError(f"unresolved {kind!r} record ID {raw:08X}")
                    yield Record(key, kind, source, masters, content, flags, scope, world_id)
        except (ValueError, struct.error, zlib.error) as error:
            raise ValueError(f"{path.name}: {error}") from error


def headers(path, wanted):
    """{number: (kind, flags)} for those of the wanted numbers that a file without masters holds.

    Reads no contents, so that the largest file of the game takes about a second.
    """
    found = {}
    with path.open("rb") as stream, mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ) as data:
        pos, end = 0, len(data)
        while pos < end:
            if pos + HEADER.size > end:
                raise ValueError(f"{path.name}: truncated record header")
            kind, size, flags, form = HEADER.unpack_from(data, pos)
            pos += HEADER.size
            if kind != b"GRUP":  # The records in a group follow its header
                pos += size
                if form in wanted:
                    found[form] = kind, flags
        if pos != end:
            raise ValueError(f"{path.name}: truncated record")
    return found


def archived(path):
    """The path of every file in a BSA archive, in lower case. Reads only the list at its beginning."""
    with path.open("rb") as stream:
        magic, folders, size = struct.unpack("<4s12xI8xI4x", stream.read(36))
        if magic != b"BSA\0":
            raise ValueError(f"{path.name} is not an archive")
        counts = [struct.unpack("<8xI12x", stream.read(24))[0] for _ in range(folders)]
        places = []
        for count in counts:
            places += [stream.read(stream.read(1)[0]).rstrip(b"\0")] * count
            stream.seek(16 * count, 1)
        files = stream.read(size).split(b"\0")
    return [b"\\".join(row).decode("cp1252").lower() for row in zip(places, files)]


def winning_records(paths, kinds):
    """Last version wins. Deletions remove earlier records from the inventory."""
    result = {}
    settings = {}
    for record in iter_records(paths, kinds):
        if record.kind == b"GMST" and record.edid:
            name = record.edid.lower()
            if name in settings:
                result.pop(settings[name], None)
            settings[name] = record.key
        if record.flags & DELETED:
            result.pop(record.key, None)
        else:
            result[record.key] = record
    return result


def placements(refs, bases):
    """Retain only references whose winning NAME targets a selected base."""
    matches = {}
    for ref in refs:
        values = ref.fields.get(b"NAME", [])
        base = ""
        if len(values) == 1 and len(values[0]) == 4:
            base = ref.ref(int.from_bytes(values[0], "little"))
        if base in bases and not ref.flags & DELETED:
            matches[ref.key] = (base, ref)
        else:
            # An override may change the base object or delete a previous match.
            matches.pop(ref.key, None)
    return matches
