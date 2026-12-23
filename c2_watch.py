"""Read isolated Riverwood checkpoints before autosaves rotate. No game input."""

import argparse
import json
import re
import sys
import time
from pathlib import Path

from c2_save import (adjustment_net, check_pair, checkpoint, compare_placement, elapsed_hours,
                     inspect_save, loose_item, profile, saved_differences)


DAGGER = "0001397E"
SHOP = 0x133C9


def summary(root, current):
    """Keep saved changes distinct from any observations in the barter menu."""
    if current["world"] != SHOP:
        return None
    hours = elapsed_hours(root, current)
    if root["world"] != SHOP or hours is None:
        raise ValueError("expected a shop baseline and comparable saved clocks")
    changes = saved_differences(root, current, DAGGER)
    net = adjustment_net(changes, DAGGER)
    placed = compare_placement(root, dict(current, adjustment_net=net))
    return dict(elapsed_game_hours=hours, adjustment_differences=changes,
                adjustment_net=net, placed_item={**current["placed_item"], **placed})


def _stamp(path):
    stat = path.stat()
    return stat.st_mtime_ns, stat.st_size


def _slots(directory):
    """Track slot metadata only. Revalidate each candidate through checkpoint before reading."""
    result = {}
    for path in directory.glob("*.ess"):
        slot = path.stem.split("_", 1)[0]
        if re.fullmatch(r"(?:(?:Auto)?Save\d+|Quicksave\d*)", slot, re.I) and not path.is_symlink():
            try:
                result[slot] = _stamp(path)
            except FileNotFoundError:
                continue  # The game rotated a slot during enumeration.
    return result


def _active(marker):
    if not marker.is_file() or marker.is_symlink():
        return None
    data = marker.read_bytes()
    if re.fullmatch(rb"; Skyrim Industry C2 session [0-9a-f-]{36}\r\n\[General\]\r\n"
                    rb"SLocalSavePath=SI_C2\\\r\n", data):
        return data
    return None


def new_slots(directory, marker, session):
    """Yield newly written slots after two stable polls. Never select a visit by time alone."""
    previous = _slots(directory)
    seen = previous.copy()
    while True:
        time.sleep(1)
        if _active(marker) != session:
            return
        current = _slots(directory)
        for slot, stamp in sorted(current.items(), key=lambda pair: pair[1]):
            if stamp == previous.get(slot) and stamp != seen.get(slot):
                seen[slot] = stamp
                yield slot, stamp
        previous = current


def collect(directory, baseline, order, slots):
    root_path = checkpoint(directory, baseline)
    stamp = _stamp(root_path)
    placement = loose_item(order, "0005ABE7", DAGGER)

    def read(path):
        with path.open("rb") as stream:
            return inspect_save(stream, order, inventory=True, placement=placement)

    root = read(root_path)
    if root["world"] != SHOP or root["game_days"] is None or not root["same_order"]:
        raise ValueError("invalid shop baseline")
    if slots:
        candidates = ((slot, None) for slot in slots)
    else:
        marker = directory.parent / "SkyrimCustom.ini"
        session = _active(marker)
        if session is None:
            raise ValueError("live observation requires the active isolated C2 session")
        candidates = new_slots(directory, marker, session)
    print(json.dumps({"baseline": baseline, "mode": "review" if slots else "watch"}), flush=True)
    for slot, expected in candidates:
        if _stamp(root_path) != stamp:
            raise ValueError("baseline changed during observation")
        try:
            path = checkpoint(directory, slot)
            check_pair(root_path, path)
            before = _stamp(path)
            if expected is not None and expected != before:
                raise ValueError("slot rotated")
            row = summary(root, read(path))
            if _stamp(path) != before:
                raise ValueError("slot changed during read")
        except (ValueError, OSError):
            if slots:
                raise
            row = {"status": "unverified"}
        if row is not None:
            print(json.dumps({"slot": slot, **row}, sort_keys=True), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("baseline", choices=("Save3", "Save4", "Save5"))
    parser.add_argument("data", type=Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--watch", action="store_true", help="observe new slots until C2 exits")
    mode.add_argument("--review", nargs="+", metavar="SLOT", help="check existing slots once")
    args = parser.parse_args()
    sys.path.insert(0, str(Path(__file__).resolve().parent / ".local/C2/deps"))
    try:
        collect(args.directory, args.baseline, profile(args.data), args.review)
    except (OSError, ValueError) as error:
        parser.error(str(error) if isinstance(error, ValueError) else "cannot read test profile")


if __name__ == "__main__":
    main()
