"""Compare two operator-selected C2 review rows, shop entry first and post-barter second."""

import argparse
import json
import re
from pathlib import Path

from c2_log import REVISITS
from c2_save import HOLDINGS, adjustment_net
from c2_watch import DAGGER, SHOP


GOLD = "0000000F"
BRANCHES = ("Save3", "Save4", "Save5")


def _unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate observer field")
    return obj


def _integer(value):
    if value is not None and type(value) is not int:
        raise ValueError("expected a signed integer or null")
    return value


def _difference(first, last):
    return None if None in (first, last) else last - first


def _present(state):
    """Count a nondeleted reference only when the observer decoded it in this shop."""
    if state is None or state["status"] == "unsupported":
        return None
    if state["status"] != "decoded" or type(state["deleted"]) is not bool:
        raise ValueError("invalid loose item state")
    if _integer(state["cell"]) != SHOP:
        return None
    return int(not state["deleted"])


def _observation(row, branch, hours):
    slot = row["slot"]
    if ("status" in row or not re.fullmatch(r"(?:(?:Auto)?Save[0-9]+|Quicksave[0-9]*)", slot, re.I)
            or slot.lower() == branch.lower()):
        raise ValueError("expected a verified slot distinct from the baseline")
    elapsed = row["elapsed_game_hours"]
    if type(elapsed) not in (int, float) or not hours <= elapsed < hours + 24:
        raise ValueError("observation outside the requested day")
    changes = {}
    for owner in HOLDINGS.values():
        values = row["adjustment_differences"][owner]
        changes[owner] = {k: None if values is None else _integer(values[k]) for k in (GOLD, DAGGER)}
    net = adjustment_net(changes, DAGGER)
    if any(_integer(row["adjustment_net"][k]) != value for k, value in net.items()):
        raise ValueError("inconsistent inventory totals")
    item = row["placed_item"]
    if (item["ref"], item["item"], item["owner"]) != ("0005ABE7", DAGGER, "Skyrim.esm:0005A665"):
        raise ValueError("expected the Riverwood dagger")
    root, current = _present(item["previous_state"]), _present(item["state"])
    loose = _difference(root, current)
    total = None if None in (loose, net[DAGGER]) else loose + net[DAGGER]
    if (_integer(item["nondeleted_change"]) != loose
            or _integer(item["item_net_including_placement"]) != total):
        raise ValueError("inconsistent loose item totals")
    return dict(slot=slot.lower(), elapsed=elapsed, changes=changes, root=root, current=current)


def _read(path, mode, branch, hours, count):
    try:
        data = path.read_bytes()
        encoding = "utf-16" if data.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"
        lines = data.decode(encoding).splitlines()
        if len(lines) != count + 1:
            raise ValueError
        header, *rows = [json.loads(line, object_pairs_hook=_unique) for line in lines]
        if header != {"mode": mode, "baseline": branch}:
            raise ValueError
        return [_observation(row, branch, hours) for row in rows]
    except (OSError, ValueError, KeyError, TypeError, RecursionError):
        raise ValueError(f"check the {mode} log, baseline, scheduled day and row count") from None


def compare(review, branch, hours, captured=None, *, check_entry=False):
    """Compare saved adjustments against the same baseline. No live CSV is read or updated."""
    if branch not in BRANCHES or type(hours) is not int or hours not in REVISITS:
        raise ValueError("expected a C2 shop baseline and scheduled revisit")
    if check_entry and captured is None:
        raise ValueError("a preflight requires the captured entry")
    rows = _read(review, "review", branch, hours, 1 if check_entry else 2)
    if captured is not None and _read(captured, "watch", branch, hours, 1) != rows[:1]:
        raise ValueError("captured entry differs from review, check for slot rotation")
    if check_entry:
        return dict(branch=branch, hours=hours, entry_hours=rows[0]["elapsed"],
                    captured_entry_matches=True,
                    scope="Only the recorded observations match. File identity and the "
                          "effect of opening barter remain unknown.")
    first, last = rows
    if (first["slot"] == last["slot"] or first["elapsed"] >= last["elapsed"]
            or first["root"] != last["root"]):
        raise ValueError("expected distinct slots in elapsed order from one baseline")

    changes = {owner: {k: _difference(first["changes"][owner][k], last["changes"][owner][k])
                       for k in (GOLD, DAGGER)} for owner in HOLDINGS.values()}
    net = adjustment_net(changes, DAGGER)
    loose = _difference(first["current"], last["current"])
    total = None if None in (loose, net[DAGGER]) else loose + net[DAGGER]
    return dict(branch=branch, hours=hours, entry_hours=first["elapsed"], post_hours=last["elapsed"],
                interval_hours=round(last["elapsed"] - first["elapsed"], 3),
                captured_entry_matches=True if captured is not None else None,
                adjustment_differences=changes, adjustment_net=net, nondeleted_change=loose,
                item_net_including_placement=total,
                scope="This selected pair only. Matching observations cannot establish file "
                      "identity. Saved changes alone cannot identify a barter effect.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("review", type=Path, help="c2_watch review JSONL for one visit")
    parser.add_argument("--branch", choices=BRANCHES, required=True)
    parser.add_argument("--hours", choices=REVISITS, type=int, required=True)
    parser.add_argument("--captured", type=Path, help="one watch entry from this same visit")
    parser.add_argument("--check-entry", action="store_true",
                        help="compare one reviewed entry with the capture before a replay")
    args = parser.parse_args()
    try:
        print(json.dumps(compare(args.review, args.branch, args.hours, args.captured,
                                 check_entry=args.check_entry), indent=2))
    except ValueError as error:
        parser.error(str(error))
