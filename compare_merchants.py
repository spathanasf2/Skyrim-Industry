"""Check two specific base-gold paths in a local Skyrim SE Data directory."""

import argparse
import mmap
import struct
from collections import defaultdict
from pathlib import Path


# Skyrim.esm object IDs are selectors. Verify the editor IDs before using them.
GOLD, APOTHECARY = 0x00000F, 0x072AE8
ARCADIA, CARAVAN = 0x09CD45, 0x07434D
TARGETS = {
    GOLD: (b"MISC", b"Gold001"),
    APOTHECARY: (b"LVLI", b"VendorGoldApothecary"),
    ARCADIA: (b"CONT", b"MerchantWhiterunArcadiasCauldronChest"),
    CARAVAN: (b"CONT", b"MerchantCaravanBChest"),
}
HEADER = struct.Struct("<4sIII8x")
FIELD = struct.Struct("<4sH")


def _fields(payload):
    fields = defaultdict(list)
    pos = 0
    while pos < len(payload):
        if pos + FIELD.size > len(payload):
            raise ValueError("truncated field header")
        tag, size = FIELD.unpack_from(payload, pos)
        pos += FIELD.size
        if tag == b"XXXX" or pos + size > len(payload):
            raise ValueError("extended or truncated field in selected record")
        fields[tag].append(payload[pos:pos + size])
        pos += size
    return fields


def _selected(name, data):
    """Read flat CONT, LVLI and MISC groups only, skipping other groups by size."""
    if len(data) < HEADER.size or data[:4] != b"TES4":
        raise ValueError("missing TES4 header")
    pos = HEADER.size + HEADER.unpack_from(data)[1]
    if pos > len(data):
        raise ValueError("truncated TES4 header")
    masters = [m.rstrip(b"\0").lower() for m in _fields(data[HEADER.size:pos])[b"MAST"]]
    if name.lower() == "skyrim.esm":
        slot = 0
    elif b"skyrim.esm" in masters:
        slot = masters.index(b"skyrim.esm")
    else:
        return

    # The high byte is a file-local master index, not a runtime load order.
    prefix = slot << 24
    while pos < len(data):
        if pos + HEADER.size > len(data) or data[pos:pos + 4] != b"GRUP":
            raise ValueError("expected a top-level group")
        _, size, _, group_type = HEADER.unpack_from(data, pos)
        group = data[pos + 8:pos + 12]
        end = pos + size  # GRUP sizes include the header. Record sizes exclude it.
        if size < HEADER.size or end > len(data) or group_type != 0:
            raise ValueError("invalid top-level group")
        if group not in (b"CONT", b"LVLI", b"MISC"):
            pos = end
            continue
        pos += HEADER.size
        while pos < end:
            if pos + HEADER.size > end:
                raise ValueError("truncated record header")
            kind, size, flags, form = HEADER.unpack_from(data, pos)
            pos += HEADER.size
            if kind != group or pos + size > end:
                raise ValueError("unexpected or truncated record")
            key = form - prefix
            if key in TARGETS:
                signature, editor = TARGETS[key]
                if flags & (0x20 | 0x40000):
                    raise ValueError(f"deleted or compressed target {key:08X}")
                fields = _fields(data[pos:pos + size])
                if kind != signature or fields[b"EDID"] != [editor + b"\0"]:
                    raise ValueError(f"unexpected identity for {key:08X}")
                yield key, prefix, fields
            pos += size


def _quantity(key, prefix, fields):
    if key == GOLD:
        return None  # Only the identity of the currency record matters here.
    if b"COED" in fields or b"CTDA" in fields:
        raise ValueError("unsupported entry metadata or condition")
    if key == APOTHECARY:
        if (fields[b"LVLD"] != [b"\0"] or b"LVLG" in fields
                or fields[b"LVLF"] != [b"\x03"] or fields[b"LLCT"] != [b"\x01"]
                or len(fields[b"LVLO"]) != 1):
            raise ValueError("conditional or unsupported vendor list")
        level, item, count = struct.unpack("<h2xIh2x", fields[b"LVLO"][0])
        if level != 1 or item != prefix + GOLD or count <= 0:
            raise ValueError("expected a single level-one Gold001 entry")
        return count

    entries = [struct.unpack("<Ii", value) for value in fields[b"CNTO"]]
    if fields[b"COCT"] != [struct.pack("<I", len(entries))]:
        raise ValueError("container count mismatch")
    # Only follow the audited path. Other inventory may include conditional gold.
    wanted = prefix + (APOTHECARY if key == ARCADIA else GOLD)
    amounts = [count for item, count in entries if item == wanted]
    if len(amounts) != 1 or amounts[0] <= 0 or (key == ARCADIA and amounts[0] != 1):
        raise ValueError("missing, ambiguous or unsupported container entry")
    return amounts[0]


def compare(plugins):
    """Require agreement across versions instead of guessing load order."""
    amounts = {}
    sources = defaultdict(list)
    for name, data in plugins:
        try:
            for key, prefix, fields in _selected(name, data):
                amount = _quantity(key, prefix, fields)
                if name in sources[key] or (key in amounts and amounts[key] != amount):
                    raise ValueError(f"duplicate or conflicting version of {key:08X}")
                amounts[key] = amount
                sources[key].append(name)
        except (struct.error, ValueError) as error:
            raise ValueError(f"{name}: {error}") from error

    for key in TARGETS:
        if not any(name.lower() == "skyrim.esm" for name in sources[key]):
            raise ValueError(f"missing Skyrim.esm record {key:08X}")
    return {
        ARCADIA: {
            "configured_coins": amounts[APOTHECARY],
            "sources": sources[ARCADIA],
            "list_sources": sources[APOTHECARY],
            "gold_sources": sources[GOLD],
        },
        CARAVAN: {
            "configured_coins": amounts[CARAVAN],
            "sources": sources[CARAVAN],
            "gold_sources": sources[GOLD],
        },
    }


def _plugins(paths):
    for path in paths:
        with path.open("rb") as stream, mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ) as data:
            yield path.name, data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path, help="directory containing Skyrim.esm")
    args = parser.parse_args()
    try:
        paths = [p for p in args.data.iterdir() if p.suffix.lower() in {".esm", ".esl", ".esp"}]
        paths.sort(key=lambda p: (p.name.lower() != "skyrim.esm", p.name.lower()))
        result = compare(_plugins(paths))
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(f"Installed static records | {len(paths)} plugin files | audited base entries only")
    print(f"Gold001 ({GOLD:08X}): {', '.join(result[ARCADIA]['gold_sources'])}")
    print(f"VendorGoldApothecary ({APOTHECARY:08X}): {', '.join(result[ARCADIA]['list_sources'])}")
    for key, path in ((ARCADIA, "VendorGoldApothecary -> Gold001"), (CARAVAN, "Gold001 directly")):
        row = result[key]
        print(f"{TARGETS[key][1].decode()} ({key:08X}) | {path} | {row['configured_coins']} coins")
        print(f"  Container versions: {', '.join(row['sources'])}")
    print("Other inventory, active load order, live holdings and displayed buying power are unmeasured.")


if __name__ == "__main__":
    main()
