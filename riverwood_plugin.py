"""Build two local Riverwood chest experiments. Nothing is deployed or activated."""

import argparse
from io import BytesIO
from pathlib import Path
import struct
import tempfile
import zipfile

from counter_plugin import _field, _publish, _record, _z
from integration.build_counter import installed_game
import merchants
from records import CORE, HEADER, fields, iter_records, placements, profile, winning_records


OUT = Path(__file__).resolve().parent / "build" / "riverwood_test"
PLUGINS = {"control": "SIRiverwoodControl.esp", "hold": "SIRiverwoodHold.esp"}
CHEST = "Skyrim.esm:00078C0C"
REFERENCE = "Skyrim.esm:00078C0B"
LINKS = {"Skyrim.esm:0005A665", "Skyrim.esm:000AB87A"}
LABEL = "Riverwood Trader stock"
RESPAWNS = 0x02
SCHEMA = (b"EDID", b"OBND", b"FULL", b"MODL", b"MODT", b"COCT", b"CNTO", b"DATA")


def validate_source(chest):
    """Accept the audited Update.esm layout only. No generic record conversion."""
    if (chest.key != CHEST or chest.kind != b"CONT" or chest.top_group != b"CONT"
            or chest.edid != merchants.SAMPLE[CHEST][0] or chest.source != "Update.esm"
            or chest.masters != ("Skyrim.esm",) or chest.flags != 0x08000000):
        raise ValueError("unexpected Riverwood chest source or flags")
    f = chest.fields
    if (tuple(f) != SCHEMA or any(len(f[tag]) != 1 for tag in SCHEMA if tag != b"CNTO")
            or len(f[b"OBND"][0]) != 12 or len(f[b"FULL"][0]) != 4
            or not f[b"MODL"][0].endswith(b"\0") or not f[b"MODT"][0]
            or f[b"DATA"] != [bytes([RESPAWNS]) + bytes(4)]
            or len(f[b"CNTO"]) != 26 or any(len(v) != 8 for v in f[b"CNTO"])):
        raise ValueError("unsupported Riverwood chest layout")
    entries = merchants._entries(chest, chest.edid)
    # All references currently point into the first master. A different
    # schema or owner would require an explicit reference remapping policy.
    if (any(not item.startswith("Skyrim.esm:") or count <= 0 for item, count in entries)
            or [count for key, count in entries if key == "Skyrim.esm:000AC961"] != [1]):
        raise ValueError("unexpected inventory reference or investor quantity")


def stock(paths):
    if any(p.name.casefold() in {n.casefold() for n in PLUGINS.values()} for p in paths):
        raise ValueError("start with the unchanged census profile")
    records = winning_records(paths, {b"CONT", b"FACT", b"LVLI", b"MISC", b"GMST"})
    chest = records.get(CHEST)
    if not chest:
        raise ValueError("missing Riverwood chest")
    validate_source(chest)
    matches = placements(iter_records(paths, {b"REFR"}), {CHEST})
    if set(matches) != {REFERENCE} or matches[REFERENCE][1].top_group != b"CELL":
        raise ValueError("expected the single audited shop placement")
    report = merchants.analyze(records, matches)
    row, = report["placements"]
    if (row["status"] != "verified" or row["configured_coins"] != 750
            or {f["key"] for f in row["factions"]} != LINKS):
        raise ValueError("vendor links or configured gold changed")
    timers = [r.fields.get(b"DATA") for r in records.values()
              if r.kind == b"GMST" and r.edid.casefold() == "idaystorespawnvendor"]
    if timers != [[struct.pack("<i", 2)]]:
        raise ValueError("expected the stock two-day vendor setting")
    return chest


def plugin_bytes(chest, mode):
    validate_source(chest)
    if mode not in PLUGINS:
        raise ValueError("choose control or hold")
    # Nonlocalized ESPs cannot use a master's four-byte localized string ID.
    # Use the same plain label in both arms, with no copied string table.
    source = dict(chest.fields)
    source[b"FULL"] = [_z(LABEL)]
    if mode == "hold":
        flags, *weight = source[b"DATA"][0]
        source[b"DATA"] = [bytes([flags & ~RESPAWNS, *weight])]
    body = b"".join(_field(tag, payload) for tag in SCHEMA for payload in source[tag])
    override = _record(b"CONT", int(CHEST.split(":")[1], 16), body, flags=chest.flags)
    group = struct.pack("<4sI4sIII", b"GRUP", HEADER.size + len(override), b"CONT", 0, 0, 0)
    header = _field(b"HEDR", struct.pack("<fII", 1.71, 2, 0x800))
    header += _field(b"CNAM", _z("Codex")) + _field(b"SNAM", _z("Riverwood stock test"))
    for master in CORE[:2]:
        header += _field(b"MAST", _z(master)) + _field(b"DATA", bytes(8))
    return _record(b"TES4", 0, header) + group + override


def verify_pair(chest, blobs):
    """Check both files independently, including group boundaries and the single bit."""
    validate_source(chest)
    if set(blobs) != set(PLUGINS):
        raise ValueError("both trial arms required")
    try:
        for mode, blob in blobs.items():
            tag, size, flags, form = HEADER.unpack_from(blob)
            end = HEADER.size + size
            header = fields(blob[HEADER.size:end])
            group, length, label, group_type = struct.unpack_from("<4sI4sI", blob, end)
            start = end + HEADER.size
            record, size, record_flags, form_id = HEADER.unpack_from(blob, start)
            if (tag != b"TES4" or flags or form or header[b"MAST"] != list(map(_z, CORE[:2]))
                    or header[b"HEDR"] != [struct.pack("<fII", 1.71, 2, 0x800)]
                    or group != b"GRUP" or label != b"CONT" or group_type or end + length != len(blob)
                    or record != b"CONT" or record_flags != chest.flags or form_id != 0x78C0C
                    or start + HEADER.size + size != len(blob)):
                raise ValueError("unexpected header or override")
            actual = fields(blob[start + HEADER.size:])
            expected = dict(chest.fields)
            expected[b"FULL"] = [_z(LABEL)]
            expected[b"DATA"] = [b"\x02\0\0\0\0" if mode == "control" else bytes(5)]
            if actual != expected or blob != plugin_bytes(chest, mode):
                raise ValueError("unexpected change to inventory, flags or metadata")
        a, b = blobs["control"], blobs["hold"]
        if len(a) != len(b) or [(x, y) for x, y in zip(a, b) if x != y] != [(2, 0)]:
            raise ValueError("trial arms must differ in only the Respawns flag")
    except (KeyError, struct.error) as error:
        raise ValueError("malformed trial plugin") from error


def package(name, blob):
    stream = BytesIO()
    with zipfile.ZipFile(stream, "w") as archive:
        archive.writestr(zipfile.ZipInfo(name), blob, compress_type=zipfile.ZIP_DEFLATED)
    return stream.getvalue()


def verify_archives(chest, archives, paths, scratch):
    """Verify the two one-ESP archives, then read each in its own profile order."""
    blobs = {}
    for mode, name in PLUGINS.items():
        with zipfile.ZipFile(BytesIO(archives[mode])) as archive:
            if archive.namelist() != [name] or archive.getinfo(name).file_size > 4096:
                raise ValueError("expected one small trial ESP")
            blobs[mode] = archive.read(name)
    verify_pair(chest, blobs)
    for mode, name in PLUGINS.items():
        path = scratch / name
        path.write_bytes(blobs[mode])
        winner = winning_records([*paths, path], {b"CONT"}).get(CHEST)
        if not winner or winner.source != name or winner.fields[b"CNTO"] != chest.fields[b"CNTO"]:
            raise ValueError("staged plugin failed to override the audited inventory")


def prepare(data, *, verify_only=False):
    paths = profile(data)
    if any((data / name).exists() for name in PLUGINS.values()):
        raise ValueError("unexpected trial file in the base game directory")
    chest = stock(paths)
    targets = {mode: OUT / Path(name).with_suffix(".zip") for mode, name in PLUGINS.items()}
    if any(p.resolve() != p or p.is_symlink() for p in targets.values()):
        raise ValueError("refusing a redirected build path")
    if verify_only:
        archives = {mode: p.read_bytes() for mode, p in targets.items()}
    else:
        archives = {mode: package(name, plugin_bytes(chest, mode)) for mode, name in PLUGINS.items()}
        OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=OUT) as scratch:
        verify_archives(chest, archives, paths, Path(scratch))
    if not verify_only:
        for mode, path in targets.items():
            _publish(path, archives[mode])
            if path.read_bytes() != archives[mode]:
                raise ValueError("published archive differs from the checked build")
    return len(paths)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, help="stock game Data directory")
    parser.add_argument("--verify-only", action="store_true", help="check existing archives")
    args = parser.parse_args()
    try:
        count = prepare(args.data or installed_game() / "Data", verify_only=args.verify_only)
    except (OSError, KeyError, ValueError, struct.error, zipfile.BadZipFile) as error:
        parser.error(str(error) if isinstance(error, ValueError) else "read or package check failed")
    print(f"Verified two separate Riverwood archives against {count} stock inputs.")
    print("One chest override each. ESPs differ only by Respawns. Nothing installed or activated.")
    print("Use one archive per disposable profile. Both remain local in build/riverwood_test.")
