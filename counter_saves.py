"""Compare signed player gold changes in three explicit, isolated M0 manual saves."""

import argparse
from itertools import combinations
import json
from pathlib import Path
import re
import stat
import sys

from c2_save import _adjustments, check_pair, elapsed_hours, inspect_save


def _selected(directory, slots):
    """Identify the three files unambiguously before opening any save."""
    if (directory.name != "SI_M0" or directory.resolve() != directory.absolute()
            or directory.is_symlink() or not directory.is_dir()):
        raise ValueError("expected the dedicated SI_M0 directory")
    if len(slots) != 3 or not all(re.fullmatch(r"Save[0-9]{1,10}", s, re.I) for s in slots):
        raise ValueError("supply three manual slots such as Save1 Save2 Save3")
    a, b, c = (int(s[4:]) for s in slots)
    if not a < b < c:
        raise ValueError("expected increasing manual slots in opening, deposit, withdrawal order")
    paths = {}
    for slot in slots:
        matches = [p for p in directory.iterdir() if p.suffix.lower() == ".ess"
                   and p.name.lower().startswith(slot.lower() + "_")]
        if len(matches) != 1:
            raise ValueError("expected exactly one checkpoint for each manual slot")
        path, = matches
        info = path.lstat()
        if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
                or path.resolve() != path.absolute()):
            raise ValueError("expected regular, unlinked test saves")
        paths[path] = (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns)
    for first, second in combinations(paths, 2):
        check_pair(first, second)
    return paths


def _gold(report):
    # An absent adjustment can have several explanations. Compare only explicit,
    # non-leveled entries from an unambiguous, fully decoded player inventory.
    entries = _adjustments(report["inventory_changes"]["player"])
    row = (entries or {}).get("0000000F")
    if not row or row.get("leveled") or row["worn"]:
        return None
    return row["delta"]


def compare(directory, opening, deposit, withdrawal, *, wait_hours=None):
    """Return only the selected intervals. No coordinates, identity or plugin names."""
    if wait_hours is not None and (type(wait_hours) is not int or wait_hours < 1):
        raise ValueError("expected a positive number of hours")
    slots = (opening, deposit, withdrawal)
    selected = _selected(directory, slots)
    reports = []
    for path in selected:
        with path.open("rb") as stream:
            reports.append(inspect_save(stream, None, inventory=True))
    if _selected(directory, slots) != selected:
        raise ValueError("a checkpoint changed during review")
    full, light = reports[0]["plugin_groups"]
    if not full or full[0] != "skyrim.esm" or "sicounter.esp" not in full:
        raise ValueError("expected Skyrim.esm first and SICounter.esp in the full plugin group")
    if any(row["plugin_groups"] != (full, light) for row in reports[1:]):
        raise ValueError("saved full and light plugin groups must match in order")
    for before, after in combinations(reports, 2):
        if before["number"] >= after["number"]:
            raise ValueError("manual save headers must be in increasing order")
        start, end = before["game_days"], after["game_days"]
        if start is not None and end is not None and start >= end:
            raise ValueError("saved game clocks must be in increasing order")

    changes, hours = {}, {}
    gold = [_gold(row) for row in reports]
    mismatch = False
    for interval, i, j, expected in (("A_to_B", 0, 1, -100), ("B_to_C", 1, 2, 100), ("A_to_C", 0, 2, 0)):
        changes[interval] = None if None in (gold[i], gold[j]) else gold[j] - gold[i]
        if changes[interval] is not None and changes[interval] != expected:
            mismatch = True
        hours[interval] = elapsed_hours(reports[i], reports[j])
    waited = None
    if wait_hours is not None and hours["B_to_C"] is not None:
        # Compare before rounding the elapsed display to three decimals.
        waited = (reports[2]["game_days"] - reports[1]["game_days"]) * 24 >= wait_hours
    if waited is False or mismatch:
        status = "mismatch"
    elif None in changes.values() or None in hours.values():
        status = "incomplete"
    else:
        status = "match"
    return dict(status=status, player_gold_adjustment_changes=changes, elapsed_game_hours=hours,
                minimum_wait_hours=wait_hours, minimum_wait_met=waited, vault_gold=None, claim=None,
                scope="Player adjustments only. Menu choices, restart and cause are unverified.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="dedicated SI_M0 directory")
    parser.add_argument("opening", help="manual slot A")
    parser.add_argument("deposit", help="manual slot B")
    parser.add_argument("withdrawal", help="manual slot C")
    parser.add_argument("--wait-hours", type=int, help="require at least this many game hours from B to C")
    args = parser.parse_args()
    sys.path.insert(0, str(Path(__file__).resolve().parent / ".local/C2/deps"))
    try:
        report = compare(**vars(args))
    except (OSError, RuntimeError, UnicodeError):
        parser.error("cannot read the isolated test saves")
    except ValueError as error:
        parser.error(str(error))
    print(json.dumps(report, sort_keys=True, indent=2))
    return 0 if report["status"] == "match" else 1


if __name__ == "__main__":
    raise SystemExit(main())
