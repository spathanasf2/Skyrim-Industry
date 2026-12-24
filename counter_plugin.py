"""Build a test-only Skyrim SE plugin without editing a game installation.

For public field layouts see the xEdit TES5 definitions linked in the pilot notes.
The three records here are new, with no world edits or automatic startup.
"""

import argparse
from io import BytesIO
from pathlib import Path
import struct
import subprocess
import tempfile
import zipfile

from integration.build_counter import build, installed_game, validate_pex
from records import DELETED, HEADER, fields, iter_records, profile


ROOT = Path(__file__).resolve().parent
OUT = ROOT / "build" / "counter_game"
PLUGIN = "SICounter.esp"
SCRIPT = "SICounterScript"
BUTTONS = ("Deposit 100", "Withdraw 100", "Cancel")
PROMPT = ("Coin carried   %.0f\nCoin in vault   %.0f\nYour balance   %.0f\n"
          "Game day   %.3f\n\nChoose a transaction or cancel.")
BOX = r"Clutter\Common\StrongBox01.nif"
FORMS = {b"CONT": (0x801, "SICounterVault"), b"QUST": (0x800, "SICounter"),
         b"MESG": (0x802, "SICounterMenu")}


def _z(text):
    return text.encode("ascii") + b"\0"


def _field(tag, payload):
    return struct.pack("<4sH", tag, len(payload)) + payload


def _record(kind, form_id, payload, *, flags=0):
    return struct.pack("<4sIIIIHH", kind, len(payload), flags, form_id, 0, 44, 0) + payload


def _group(kind, payload):
    local_id, editor_id = FORMS[kind]
    # Index 0 belongs to the sole master. All three new forms belong to index 1.
    record = _record(kind, (1 << 24) | local_id, _field(b"EDID", _z(editor_id)) + payload)
    return struct.pack("<4sI4sIII", b"GRUP", len(record) + 24, kind, 0, 0, 0) + record


def plugin_bytes():
    """One manual quest, an empty non-respawning container and a modal message."""
    header = _record(b"TES4", 0, b"".join((
        _field(b"HEDR", struct.pack("<fII", 1.71, 6, 0x803)),
        _field(b"CNAM", _z("Codex")),
        _field(b"SNAM", _z("Skyrim Industry - isolated custody trial")),
        _field(b"MAST", _z("Skyrim.esm")),
        _field(b"DATA", bytes(8)),
    )))
    vault = _group(b"CONT", b"".join((
        _field(b"OBND", struct.pack("<6h", -15, -10, 0, 15, 10, 15)),
        _field(b"FULL", _z("Test vault")),
        _field(b"MODL", _z(BOX)),
        _field(b"DATA", struct.pack("<Bf", 0, 0.0)),
    )))
    # VMAD v5, object format 2. One length-prefixed script with no properties,
    # quest fragments or aliases. DNAM permits one explicit start per timeline.
    script = SCRIPT.encode("ascii")
    vmad = struct.pack("<4H", 5, 2, 1, len(script)) + script + struct.pack("<BH", 0, 0)
    quest = _group(b"QUST", b"".join((
        _field(b"VMAD", vmad),
        _field(b"DNAM", struct.pack("<HBBII", 0x100, 10, 0, 0, 0)),
        _field(b"NEXT", b""),
        _field(b"ANAM", bytes(4)),
    )))
    menu = _group(b"MESG", b"".join((
        _field(b"DESC", _z(PROMPT)),
        _field(b"FULL", _z("Skyrim Industry | Test counter")),
        _field(b"INAM", bytes(4)),
        _field(b"DNAM", struct.pack("<I", 1)),
        *(_field(b"ITXT", _z(label)) for label in BUTTONS),
    )))
    return header + vault + quest + menu


def verify_plugin(blob):
    """Reject unplanned master, override, group, flag or script changes in the built file."""
    try:
        kind, size, flags, form = HEADER.unpack_from(blob)
        end = HEADER.size + size
        header = fields(blob[HEADER.size:end])
        if (kind != b"TES4" or flags or form or header[b"MAST"] != [b"Skyrim.esm\0"]
                or struct.unpack_from("<II", header[b"HEDR"][0], 4) != (6, 0x803)):
            raise ValueError("unexpected header")
        for tag, (local_id, editor_id) in FORMS.items():
            group, length, label, level = struct.unpack_from("<4sI4sI", blob, end)
            start = end + HEADER.size
            end += length
            kind, size, flags, form, _, version, _ = struct.unpack_from("<4sIIIIHH", blob, start)
            if (group != b"GRUP" or label != tag or level != 0 or kind != tag
                    or version != 44 or flags or form != 0x1000000 + local_id or end > len(blob)
                    or start + HEADER.size + size != end):
                raise ValueError("unexpected group, override or record header")
            row = fields(blob[start + HEADER.size:end])
            if row[b"EDID"] != [_z(editor_id)]:
                raise ValueError("wrong editor ID")
            if tag == b"QUST":
                binding, = row[b"VMAD"]
                if (struct.unpack_from("<4H", binding) != (5, 2, 1, len(SCRIPT))
                        or binding[8:] != SCRIPT.encode("ascii") + bytes(3)
                        or struct.unpack_from("<H", row[b"DNAM"][0])[0] != 0x100):
                    raise ValueError("unexpected quest binding or startup mode")
            if tag == b"CONT" and (row[b"DATA"] != [bytes(5)] or b"CNTO" in row):
                raise ValueError("vault must be empty and non-respawning")
            if tag == b"MESG" and (row[b"ITXT"] != [_z(x) for x in BUTTONS]
                                   or row[b"DESC"] != [_z(PROMPT)]
                                   or row[b"DNAM"] != [b"\1\0\0\0"]):
                raise ValueError("menu differs from the script contract")
        if end != len(blob) or blob != plugin_bytes():
            raise ValueError("unexpected plugin data")
    except (KeyError, struct.error) as error:
        raise ValueError("invalid counter plugin") from error


def _publish(path, contents):
    """Replace the previous artifact only after a complete write on the same volume."""
    with tempfile.TemporaryDirectory(dir=path.parent) as scratch:
        staging = Path(scratch) / path.name
        staging.write_bytes(contents)
        if staging.read_bytes() != contents:
            raise ValueError("incomplete artifact write")
        staging.replace(path)


def check_stock(data, plugin):
    """Read only the census order and the project artifact. No inference about a live load order."""
    if (data / PLUGIN).exists() or (data / "Scripts" / (SCRIPT + ".pex")).exists():
        raise ValueError("existing counter files in the base game profile")
    verify_plugin(plugin.read_bytes())
    paths = profile(data)
    kinds = {*FORMS, b"MISC"}
    editor_ids = {eid.casefold() for _, eid in FORMS.values()}
    gold = None
    attached = {}
    for row in iter_records([*paths, plugin], kinds):
        if row.source == PLUGIN:
            attached[row.kind] = row.edid
        elif row.edid.casefold() in editor_ids:
            raise ValueError("counter editor ID collision in selected records")
        if row.key == "Skyrim.esm:0000000F":
            gold = row
    if not gold or gold.kind != b"MISC" or gold.edid != "Gold001" or gold.flags & DELETED:
        raise ValueError("stock currency missing or changed")
    if attached != {tag: edid for tag, (_, edid) in FORMS.items()}:
        raise ValueError("incomplete staged plugin")
    return len(paths)


def package(directory):
    """Package only the plugin and the result of the local compiler, never the build tree."""
    plugin = (directory / "Data" / PLUGIN).read_bytes()
    verify_plugin(plugin)
    script = (directory / "Data" / "Scripts" / (SCRIPT + ".pex")).read_bytes()
    validate_pex(script)
    parts = {PLUGIN: plugin, "Scripts/" + SCRIPT + ".pex": script}
    target = directory / "SICounter-test.zip"
    stream = BytesIO()
    with zipfile.ZipFile(stream, "w") as archive:
        for path, content in parts.items():
            archive.writestr(zipfile.ZipInfo(path), content, compress_type=zipfile.ZIP_DEFLATED)
    with zipfile.ZipFile(stream) as archive:
        if archive.namelist() != list(parts) or any(archive.read(k) != v for k, v in parts.items()):
            raise ValueError("package verification failed")
    _publish(target, stream.getvalue())
    return target


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", action="store_true", help="compile the script and build a local test ZIP")
    parser.add_argument("--check-stock", action="store_true",
                        help="compare the staged ESP to selected records in the local census order")
    args = parser.parse_args()
    try:
        plugin = OUT / "Data" / PLUGIN
        target = OUT / "SICounter-test.zip"
        if plugin.resolve() != plugin or target.resolve() != target:
            raise ValueError("refusing a redirected build path")
        if args.package:
            build(installed_game().resolve())
        plugin.parent.mkdir(parents=True, exist_ok=True)
        data = plugin_bytes()
        verify_plugin(data)
        _publish(plugin, data)
        verify_plugin(plugin.read_bytes())
        print(f"Checked {plugin.relative_to(ROOT)} with 3 new forms and no overrides.")
        if args.check_stock:
            count = check_stock(installed_game() / "Data", plugin)
            print(f"Stock check passed across {count} inputs. Active game order remains unverified.")
        if args.package:
            target = package(OUT)
            print(f"Checked {target.relative_to(ROOT)}. No installation or activation performed.")
    except (OSError, subprocess.CalledProcessError, ValueError) as error:
        parser.error(str(error) if isinstance(error, ValueError) else "local build or packaging failed")


if __name__ == "__main__":
    main()
