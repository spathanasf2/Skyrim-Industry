"""Audit saved gold adjustments across one operator-selected Riverwood shop visit."""

import argparse
from collections import Counter
import json
from pathlib import Path
import sys

from c2_save import HOLDINGS, _adjustments, check_pair, checkpoint, elapsed_hours, inspect_save
from c2_watch import SHOP
from records import profile


def _snapshot(stream, order):
    records = {}

    def collect(kind, form, inventory):
        if not form or form in records:
            raise ValueError("missing or duplicate reference identity")
        rows = _adjustments(inventory)
        status = inventory["status"]
        if rows is None and status == "decoded":
            status = "duplicate_items"
        gold = rows.get("0000000F") if rows is not None else None
        records[form] = (kind, status, gold)

    info = inspect_save(stream, order, visit_inventory=collect, include_groups=True)
    if not info["same_order"] or 0 not in info["core_slots"] or info["world"] != SHOP:
        raise ValueError("expected a stock Riverwood Trader checkpoint")
    return info, records


def _coverage(records, keys):
    counts = Counter(records[key][1] if key in records else "missing" for key in keys)
    return {k: counts[k] for k in ("missing", "no_inventory", "unsupported", "duplicate_items", "decoded")}


def compare(before, after, order):
    """Count changes in comparable saved lists only. Never project a live coin balance."""
    first, left = _snapshot(before, order)
    last, right = _snapshot(after, order)
    elapsed = elapsed_hours(first, last)
    if first["plugin_groups"] != last["plugin_groups"] or elapsed is None or elapsed <= 0:
        raise ValueError("expected matching slot assignments and increasing clocks")

    keys = left.keys() | right.keys()
    counts = Counter()
    tracked = dict.fromkeys(HOLDINGS.values())
    changes = []
    for key in keys:
        if key not in left or key not in right:
            counts["missing_record"] += 1
            continue
        kind, a, start = left[key]
        other, b, end = right[key]
        if kind != other:
            raise ValueError("reference type changed")
        if a != "decoded" or b != "decoded":
            if a == b == "no_inventory":
                counts["both_without_inventory"] += 1
            elif a == "decoded":
                counts["decoded_only_before"] += 1
            elif b == "decoded":
                counts["decoded_only_after"] += 1
            else:
                counts["neither_decoded"] += 1
            continue
        # Generated references can be reused, even with identical plugin groups.
        slot = key >> 24
        if slot == 0xFF:
            counts["generated"] += 1
            continue
        if (slot == 0xFE and ((key >> 12) & 0xFFF) >= first["light"]
                or slot != 0xFE and slot >= first["full"]):
            raise ValueError("inventory reference outside the saved plugin groups")
        if (start or {}).get("leveled", False) != (end or {}).get("leveled", False):
            counts["changed_stack_type"] += 1
            continue
        change = (end or {}).get("delta", 0) - (start or {}).get("delta", 0)
        changes.append(change)
        counts["actors" if kind else "references"] += 1
        if (kind, key) in HOLDINGS:
            tracked[HOLDINGS[kind, key]] = change

    chest = tracked["chest"]
    target = -chest if chest is not None and chest < 0 else None
    return dict(elapsed_game_hours=elapsed, records_in_union=len(keys),
                before=_coverage(left, keys), after=_coverage(right, keys),
                excluded={k: counts[k] for k in ("missing_record", "both_without_inventory",
                                                "neither_decoded", "decoded_only_before",
                                                "decoded_only_after", "generated", "changed_stack_type")},
                compared=len(changes), actors=counts["actors"], references=counts["references"],
                tracked_changes=tracked,
                increases=sum(n > 0 for n in changes), decreases=sum(n < 0 for n in changes),
                known_net=sum(changes) if changes else None,
                sought_increase=target, exact_matches=changes.count(target) if target else None,
                scope="Fixed ACHR and REFR inventory adjustments only. Unreadable or missing lists "
                      "remain unknown. A match alone cannot establish a transfer.")


def audit(directory, before, after, order):
    paths = [checkpoint(directory, slot) for slot in (before, after)]
    check_pair(*paths)

    def stamps():
        return [(stat.st_size, stat.st_mtime_ns) for stat in (path.stat() for path in paths)]

    initial = stamps()
    with paths[0].open("rb") as first, paths[1].open("rb") as last:
        result = compare(first, last, order)
    if initial != stamps() or paths != [checkpoint(directory, slot) for slot in (before, after)]:
        raise ValueError("checkpoint changed during comparison")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("slot")
    parser.add_argument("data", type=Path)
    parser.add_argument("--since", required=True, metavar="SLOT")
    args = parser.parse_args()
    sys.path.insert(0, str(Path(__file__).resolve().parent / ".local/C2/deps"))
    try:
        print(json.dumps(audit(args.directory, args.since, args.slot, profile(args.data)), indent=2))
    except (OSError, ValueError):
        parser.error("check the isolated C2 shop slots, order, clock and local save dependencies")
