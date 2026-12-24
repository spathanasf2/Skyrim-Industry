"""Inspect one C2 checkpoint without changing game files or loading the character."""

import argparse
import io
import json
import math
import re
import struct
import sys
import zlib
from pathlib import Path

from loot import ITEMS, GOLD, direct_inventory
from records import CORE, DELETED, iter_records, profile, winning_records


QUESTS = {0x3372B: "MQ101", 0x4E50D: "MQ102", 0x2BF9C: "MQ102A", 0x2610A: "MQ102B"}
HOLDINGS = {(1, 0x14): "player", (1, 0x13487): "purse", (0, 0x78C0B): "chest"}
POSITION_FIELDS = 0x0200000E  # Move, Havok move, cell change or promotion
INVENTORY_FIELDS = 0x08000020  # Normal or leveled inventory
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


def _plugins(stream, order, *, include_groups=False):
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
    core_slots = [index for index, (name, master) in enumerate(zip(full, CORE))
                  if name == master.casefold()]
    if order is None:
        # The M0 reader compares these groups privately across its disposable saves.
        # Lacking an installed order must never imply a match to the stock profile.
        return dict(full=len(full), light=len(light), same_plugins=None, same_order=None,
                    core_slots=core_slots, plugin_groups=(tuple(full), tuple(light)))
    expected = [path.name.casefold() for path in order]
    same = set(expected) == set(saved)
    # An ESS stores separate full and light indices. Their interleaving is lost.
    rank = {name: i for i, name in enumerate(expected)}
    ordered = same and all(group == sorted(group, key=rank.__getitem__) for group in (full, light))
    result = dict(full=len(full), light=len(light), same_plugins=same, same_order=ordered,
                  core_slots=core_slots)
    if include_groups:
        result["plugin_groups"] = (tuple(full), tuple(light))
    return result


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


def _count(stream):
    """A Skyrim VSVal stores the byte length in its low two bits."""
    first = _read(stream, 1)
    extra = first[0] & 3
    if extra == 3:
        raise ValueError("unsupported count encoding")
    return int.from_bytes(first + _read(stream, extra), "little") >> 2


def _game_days(source, ids, start, end, blocks):
    """Read only the two clock globals from global data table 1."""
    if not blocks or not 0 <= start < end:
        return None
    source.seek(start)
    values = {}
    try:
        for _ in range(blocks):
            kind, size = _unpack(source, "II")
            if source.tell() + size > end:
                return None
            if kind != 3:
                source.seek(size, 1)
                continue
            if values:
                return None
            limit = source.tell() + size
            count = _count(source)
            if source.tell() + count * 7 != limit:
                return None
            for _ in range(count):
                form = _ref(source, ids)
                value, = _unpack(source, "f")
                if form in (0x38, 0x39):
                    if form in values or not math.isfinite(value):
                        return None
                    values[form] = value
    except ValueError:
        return None
    if source.tell() != end or len(values) != 2:
        return None
    hour, days = values[0x38], values[0x39]
    # Days already include fractional hours. Require agreement within a game minute.
    if days < 0 or not 0 <= hour < 24 or abs(math.remainder(days * 24 - hour, 24)) > 1 / 60:
        return None
    return days


def elapsed_hours(before, after):
    """Measure the interval between two checkpoints, including walking and dialogue."""
    start, end = before["game_days"], after["game_days"]
    if start is None or end is None or end < start:
        return None
    return round((end - start) * 24, 3)


def _quest(stream, fields):
    if fields & 1:
        _read(stream, 6)  # Generic form flags
    flags = _unpack(stream, "H")[0] if fields & 2 else None
    if fields & 4:
        _read(stream, 4)  # Script delay
    stages = None
    if fields & 0x80000000:
        count = _count(stream)
        stages = dict(struct.iter_unpack("<HB", _read(stream, 3 * count)))
        if len(stages) != count:
            raise ValueError("duplicate quest stage")
    return dict(flags=flags, stages=stages)


def _extras(stream, *, actor_ids=None):
    """Consume one supported extra-data list and retain worn and leveled markers."""
    # Sizes exclude the tag. Unsupported fields have no general length prefix.
    sizes = {22: 0, 23: 0, 24: 19, 25: 13, 28: 3, 33: 3, 36: 2, 37: 4,
             40: 4, 46: 5, 73: 1, 112: 3, 142: 3, 146: 3, 149: 7, 150: 1,
             159: 6, 160: 4, 176: 8}
    worn = leveled = False
    for _ in range(_count(stream)):
        tag, = _unpack(stream, "B")
        # Actor prefix only. See cases 29, 45 and 91 and FactionChange in
        # https://github.com/mdfairch/FallrimTools/blob/main/src/main/java/resaver/ess/ChangeFormExtraDataData.java
        if actor_ids is not None and tag == 29:  # No payload
            continue
        elif actor_ids is not None and tag == 45:
            _ref(stream, actor_ids)
            _ref(stream, actor_ids)
            # Only zero flags guarantee an empty inline NPC in this subset.
            # https://github.com/mdfairch/FallrimTools/blob/main/src/main/java/resaver/ess/ChangeFormNPC.java#L55-L114
            if _unpack(stream, "I")[0]:
                raise ValueError("unsupported inline NPC changes")
        elif actor_ids is not None and tag == 91:
            for _ in range(_count(stream) + 1):  # Counted faction ranks plus one trailing pair
                _ref(stream, actor_ids)
                _read(stream, 1)
        elif tag == 136:  # Quest alias instances
            _read(stream, 7 * _count(stream))
        elif tag == 140:  # Promoted references
            _read(stream, 3 * _count(stream))
        elif tag == 153:  # TextDisplayData on improved or renamed equipment
            first, second, mode = _unpack(stream, "3s3si")
            if first == second == bytes(3) and mode == -2:
                _read(stream, _unpack(stream, "H")[0])  # Skip the private label.
        elif tag in sizes:
            _read(stream, sizes[tag])
        else:
            raise ValueError("unsupported extra data")
        worn |= tag in (22, 23)
        leveled |= tag == 46
    return worn, leveled


def _inventory(stream, ids, fields, actor):
    """Only decode the prefix through inventory. Later actor data is out of scope."""
    if not fields & INVENTORY_FIELDS:
        return dict(status="no_inventory", entries=None)
    try:
        if fields & POSITION_FIELDS:
            _read(stream, 34 if fields & 0x02000008 else 27)
        if fields & 4:
            _read(stream, _count(stream))  # Havok
        if actor:
            _read(stream, 8)
        if fields & 1:
            _read(stream, 6)
        if fields & 0x80:  # Different base object invalidates a static comparison.
            raise ValueError("changed base object")
        if fields & 0x10:
            _read(stream, 4)
        # ACHR and REFR use different change bits to introduce an extra-data list.
        extra_fields = (6, 9, 11, 17, 18, 25, 26, 29, 30, 31) if actor else (
            6, 10, 11, 12, 17, 25, 26, 29, 31)
        if any(fields & (1 << bit) for bit in extra_fields):
            _extras(stream, actor_ids=ids if actor else None)

        entries = []
        for _ in range(_count(stream)):
            item = _ref(stream, ids)
            if not item:
                raise ValueError("null item")
            delta, = _unpack(stream, "i")
            worn = leveled = False
            for _ in range(_count(stream)):
                stack_worn, stack_leveled = _extras(stream)
                worn |= stack_worn
                leveled |= stack_leveled
            entry = dict(id=f"{item:08X}", delta=delta, worn=worn)
            if leveled:
                entry["leveled"] = True
            entries.append(entry)
    except ValueError:
        # A missed tag would shift every subsequent item. Drop the whole holding.
        return dict(status="unsupported", entries=None)
    return dict(status="decoded", entries=entries)


def _placed_state(stream, ids, fields):
    """Read a simple loose object's cell and deletion flag. Never infer from a missing record."""
    # Only movement, Havok data and an optional form-flags override are supported.
    if fields & ~7 or not fields & 6:
        return {"status": "unsupported"}
    try:
        cell = _ref(stream, ids)
        _read(stream, 24)  # Position and orientation
        if fields & 4:
            _read(stream, _count(stream))
        flags = _unpack(stream, "IH")[0] if fields & 1 else None
        if not cell or stream.read(1):
            raise ValueError("unexpected placed item data")
    except ValueError:
        return {"status": "unsupported"}
    # The verified static placement has flags zero unless overridden here.
    return {"status": "decoded", "cell": cell, "form_flags": flags,
            "deleted": bool((flags or 0) & DELETED)}


def inspect_save(stream, order, *, inventory=False, placement=None, visit_inventory=None,
                 include_groups=False):
    """Optionally visit all REFR/ACHR inventories or retain private groups for slot checks."""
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
    report = _plugins(source, order, include_groups=include_groups)
    quests = dict.fromkeys(QUESTS.values())
    report.update(number=number, level=level, world=None, xyz=None, quests=quests)
    if inventory:
        report["inventory_changes"] = dict.fromkeys(HOLDINGS.values())
    placed_id = None
    if placement is not None:
        if not report["same_order"]:
            raise ValueError("placed item check requires matching stock plugin groups")
        placed_id = int(placement["ref"], 16)
        report["placed_item"] = {**placement, "state": None}

    # Offsets refer to the file with the decompressed body in place of the block.
    ids_at, _, table1, table2, start, end, blocks, _, _, count = _unpack(source, "10I")
    _read(source, 60)
    if not source.tell() <= start - base <= end - base <= ids_at - base < len(body):
        raise ValueError("invalid save table offsets")
    clock_supported = ((order is None or report["same_order"]) and 0 in report["core_slots"]
                       and source.tell() <= table1 - base < table2 - base <= start - base)
    source.seek(ids_at - base)
    ids = _read(source, 4 * _unpack(source, "I")[0])
    report["game_days"] = (_game_days(source, ids, table1 - base, table2 - base, blocks)
                           if clock_supported else None)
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
        if visit_inventory is not None and kind in (0, 1):
            offset = source.tell()
            data = _payload(_read(source, stored), expanded) if fields & INVENTORY_FIELDS else None
            visit_inventory(kind, form, _inventory(data, ids, fields, kind == 1))
            source.seek(offset)
        if kind == 8 and form in QUESTS:
            name = QUESTS[form]
            if quests[name] is not None:
                raise ValueError("duplicate quest record")
            quests[name] = _quest(_payload(_read(source, stored), expanded), fields)
        elif kind == 0 and form == placed_id:
            if report["placed_item"]["state"] is not None:
                raise ValueError("duplicate placed item")
            data = _payload(_read(source, stored), expanded)
            report["placed_item"]["state"] = _placed_state(data, ids, fields)
        elif (kind, form) in HOLDINGS and (inventory or form == 0x14):
            name = HOLDINGS[kind, form]
            data = _payload(_read(source, stored), expanded)
            if name == "player" and fields & POSITION_FIELDS:
                if report["xyz"] is not None:
                    raise ValueError("duplicate player position")
                report["world"] = _ref(data, ids)  # May instead be an interior cell.
                report["xyz"] = list(_unpack(data, "3f"))
                _read(data, 12)  # Rotation
                if not all(map(math.isfinite, report["xyz"])):
                    raise ValueError("invalid position")
            if inventory:
                if report["inventory_changes"][name] is not None:
                    raise ValueError("duplicate holding")
                data.seek(0)
                report["inventory_changes"][name] = _inventory(data, ids, fields, kind == 1)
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
    if not re.fullmatch(r"(?:(?:Auto)?Save[0-9]+|Quicksave[0-9]*)", slot, re.I):
        raise ValueError("expected a slot such as Save1")
    matches = [p for p in directory.glob("*.ess") if p.name.lower().startswith(slot.lower() + "_")]
    if len(matches) != 1 or matches[0].is_symlink() or not matches[0].is_file():
        raise ValueError("expected exactly one regular file for the test slot")
    return matches[0]


def _adjustments(changes):
    if not changes or changes["status"] != "decoded":
        return None
    entries = changes["entries"]
    adjustments = {row["id"]: row for row in entries}
    return adjustments if len(adjustments) == len(entries) else None


def _tracked_item(value):
    item = value.upper()
    if not re.fullmatch("00[0-9A-F]{6}", item) or item in ("00000000", "0000000F"):
        raise ValueError("expected a non-coin Skyrim.esm item ID of eight hex digits")
    return item


def compare_entries(before, after):
    """Count rows by ID in any order. A quantity change counts as one changed row."""
    if not before["same_order"] or not after["same_order"]:
        raise ValueError("both checkpoints must match the stock plugin groups")
    result = {}
    for name in HOLDINGS.values():
        left = _adjustments(before["inventory_changes"][name])
        right = _adjustments(after["inventory_changes"][name])
        if left is None or right is None:
            result[name] = None
            continue
        shared = left.keys() & right.keys()
        changed = sum(left[key] != right[key] for key in shared)
        result[name] = dict(before=len(left), after=len(right),
                            only_before=len(left) - len(shared), only_after=len(right) - len(shared),
                            changed=changed, unchanged=len(shared) - changed)
    return result


def saved_differences(before, after, item):
    """Differences of saved adjustments only. Base counts and barter are excluded."""
    if not before["same_order"] or not after["same_order"]:
        raise ValueError("both checkpoints must match the stock plugin groups")
    item = _tracked_item(item)
    result = {}
    for name in HOLDINGS.values():
        left = _adjustments(before["inventory_changes"][name])
        right = _adjustments(after["inventory_changes"][name])
        if left is None or right is None:
            result[name] = None
        else:
            result[name] = {}
            for key in ("0000000F", item):
                start, end = left.get(key, {}), right.get(key, {})
                # A change of stack type can change how the base contributes.
                if start.get("leveled", False) != end.get("leveled", False):
                    result[name][key] = None
                else:
                    result[name][key] = end.get("delta", 0) - start.get("delta", 0)
    return result


def adjustment_net(differences, item):
    """Sum comparable saved changes across the three holdings, separately per item."""
    result = {}
    for key in ("0000000F", _tracked_item(item)):
        amounts = [(differences[name] or {}).get(key) for name in HOLDINGS.values()]
        result[key] = None if None in amounts else sum(amounts)
    return result


def loose_item(order, ref, item):
    """Require one unmodified, vendor-owned loose item in the selected stock profile."""
    ref, item = _tracked_item(ref), _tracked_item(item)
    key = "Skyrim.esm:" + ref
    winner = None
    for record in iter_records(order, {b"REFR"}):
        if record.key == key:
            winner = record
    if (not winner or winner.flags or winner.top_group != b"CELL"
            or set(winner.fields) != {b"NAME", b"XOWN", b"DATA"}
            or len(winner.fields[b"DATA"]) != 1 or len(winner.fields[b"DATA"][0]) != 24):
        raise ValueError("expected a simple single placed shop item")

    def link(tag):
        values = winner.fields[tag]
        if len(values) != 1 or len(values[0]) != 4:
            raise ValueError("invalid placed item reference")
        return winner.ref(int.from_bytes(values[0], "little"))

    owner = link(b"XOWN")
    if link(b"NAME") != "Skyrim.esm:" + item or owner != "Skyrim.esm:0005A665":
        raise ValueError("expected the tracked item owned by Riverwood Trader")
    return {"ref": ref, "item": item, "owner": owner}


def compare_placement(before, after):
    """Compare deletion state separately from the three signed inventory adjustments."""
    first, last = before["placed_item"], after["placed_item"]
    if not all(first[k] == last[k] for k in ("ref", "item", "owner")):
        raise ValueError("different placed items")

    def in_shop(report):
        state = report["placed_item"]["state"]
        return (report["same_order"] and report["world"] == 0x133C9 and state is not None
                and state["status"] == "decoded" and state["cell"] == report["world"])

    change = None
    if in_shop(before) and in_shop(after):
        change = int(first["state"]["deleted"]) - int(last["state"]["deleted"])
    net = after["adjustment_net"][last["item"]]
    return {"previous_state": first["state"], "nondeleted_change": change,
            "item_net_including_placement": None if None in (change, net) else net + change}


def check_pair(first, second):
    """Require separate slots and the same character token. Keep the token private."""
    if first.samefile(second):
        raise ValueError("choose two different checkpoints")
    tokens = [path.stem.split("_")[1] for path in (first, second)]
    if not re.fullmatch("[0-9a-fA-F]{8}", tokens[0]) or tokens[0] != tokens[1]:
        raise ValueError("cannot match checkpoint characters")


def player_estimate(report, records, tracked="00063B42"):
    """Project direct counts from verified core slots. Never supply these as live readings."""
    changes = _adjustments(report["inventory_changes"]["player"])
    actor = records.get("Skyrim.esm:00000007")
    if not report["same_order"] or not actor or changes is None:
        return None
    try:
        base = direct_inventory(actor, records)
    except (ValueError, struct.error):
        return None
    slots = {CORE[i].casefold(): i for i in report["core_slots"]}
    if 0 not in report["core_slots"]:
        return None
    direct = {}
    for key, amount in base.items():
        master, local = key.rsplit(":", 1)
        slot = slots.get(master.casefold())
        if slot is None or not local.startswith("00"):
            return None
        direct[f"{slot:02X}{local[2:]}"] = amount

    result = {}
    for form in sorted(set(direct) | set(changes) | {GOLD[-8:], _tracked_item(tracked)}):
        slot = int(form[:2], 16)
        if slot not in report["core_slots"]:
            return None
        item = records.get(f"{CORE[slot]}:00{form[2:]}")
        if not item or item.kind not in ITEMS:
            return None
        entry = changes.get(form, {})
        estimate = 0 if entry.get("leveled") else direct.get(form, 0)
        estimate += entry.get("delta", 0)
        if estimate < 0:
            return None
        result[form] = dict(item=item.edid, direct=direct.get(form, 0),
                            adjustment=entry.get("delta"), estimate=estimate)
        if entry.get("leveled"):
            result[form]["leveled"] = True
    return result


def distances(report, order):
    """Measure proximity only. Being near a shop cannot prove that it is unvisited."""
    if report["world"] != 0x3C or not report["same_order"]:
        return None, None
    target = trader = None
    for ref in iter_records(order, {b"REFR"}):
        if ref.key == "Skyrim.esm:00091608":
            target = None if ref.flags & DELETED else ref.fields.get(b"XTEL", [None])[0]
        elif ref.key == "Skyrim.esm:0001341F":
            trader = None if ref.flags & DELETED else ref.fields.get(b"DATA", [None])[0]
    helgen = riverwood = None
    if target and len(target) >= 16:
        door, x, y, z = struct.unpack_from("<I3f", target)
        if door == 0x5EB06:
            helgen = round(math.dist(report["xyz"], (x, y, z)), 2)
    if trader and len(trader) >= 12:
        riverwood = round(math.dist(report["xyz"], struct.unpack_from("<3f", trader)), 2)
    return helgen, riverwood


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("slot")
    parser.add_argument("data", type=Path)
    parser.add_argument("--inventory", action="store_true",
                        help="include saved inventory adjustments and the player estimate")
    parser.add_argument("--since", metavar="SLOT", help="compare saved adjustments with this slot")
    parser.add_argument("--item", help="track a Skyrim.esm item by base ID (default 00063B42)")
    parser.add_argument("--placed-ref", help="also check one loose Riverwood Trader reference")
    args = parser.parse_args()
    include_inventory = args.inventory or bool(args.since) or args.item is not None
    sys.path.insert(0, str(Path(__file__).resolve().parent / ".local/C2/deps"))
    try:
        tracked = _tracked_item(args.item if args.item is not None else "00063B42")
        path = checkpoint(args.directory, args.slot)
        order = profile(args.data)
        placement = None
        if args.placed_ref is not None:
            if not args.item:
                raise ValueError("--placed-ref requires --item")
            placement = loose_item(order, args.placed_ref, tracked)
        with path.open("rb") as stream:
            report = inspect_save(stream, order, inventory=include_inventory, placement=placement)
        if args.since:
            earlier = checkpoint(args.directory, args.since)
            check_pair(earlier, path)
            with earlier.open("rb") as stream:
                previous = inspect_save(stream, order, inventory=True, placement=placement)
            differences = saved_differences(previous, report, tracked)
            report["elapsed_game_hours"] = elapsed_hours(previous, report)
            report["entry_comparison"] = compare_entries(previous, report)
            report["adjustment_differences"] = differences
            report["adjustment_net"] = adjustment_net(differences, tracked)
            if placement is not None:
                report["placed_item"].update(compare_placement(previous, report))
        report["helgen_exit_distance"], report["trader_door_distance"] = distances(report, order)
        if include_inventory:
            records = winning_records(order, ITEMS | {b"NPC_"})
            report["player_estimate"] = player_estimate(report, records, tracked)
    except OSError:
        parser.error("cannot access the test checkpoint or game profile")
    except ValueError as error:
        parser.error(str(error))
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
