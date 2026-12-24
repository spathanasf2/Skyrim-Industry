"""Report live C2 merchant visits and optionally cross-check one saved shop entry."""

import argparse
import csv
import json
from pathlib import Path

import c2_log


BASELINES = {"untouched": "Save3", "sale": "Save4", "purchase": "Save5"}


def _entry(path, run, hours, identities, visit):
    """The operator identifies the entry. Neither time nor a slot proves its role."""
    expected = {"merchant_ref": "00013487", "chest_ref": "00078c0b", f"{run} item": "0001397e",
                run: BASELINES[run].casefold()}
    if any(identities.get(k) != v for k, v in expected.items()):
        raise ValueError("entry requires the Riverwood dagger experiment")
    data = path.read_bytes()
    encoding = "utf-16" if data.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"
    header, row = map(json.loads, data.decode(encoding).splitlines())
    if (not isinstance(header, dict) or header.get("baseline") != BASELINES[run]
            or header.get("mode") not in ("review", "watch")
            or not isinstance(row, dict) or "status" in row
            or not isinstance(row.get("slot"), str) or not row["slot"]):
        raise ValueError("expected one verified entry from the selected baseline")
    elapsed = row["elapsed_game_hours"]
    if type(elapsed) not in (int, float) or not hours <= elapsed < hours + 24:
        raise ValueError("entry falls outside the scheduled day")

    saved = {}
    for owner in ("player", "purse", "chest"):
        holding = row["adjustment_differences"][owner]
        for kind, key in (("coins", "0000000F"), ("items", "0001397E")):
            change = None if holding is None else holding[key]
            if change is not None and type(change) is not int:
                raise ValueError("expected signed saved changes")
            saved[f"{owner}_{kind}"] = change
    purse, chest = saved["purse_coins"], saved["chest_coins"]
    merchant = None if None in (purse, chest) else purse + chest
    budget = (visit["through_open"] or {}).get("displayed_buying_power")
    gap = None if None in (merchant, budget) else budget - merchant
    return dict(run=run, hours=hours, elapsed_game_hours=elapsed,
                saved_changes_to_entry=saved, saved_changes_across_open=None,
                merchant_coins_to_entry=merchant,
                displayed_budget_change_through_open=budget,
                budget_change_minus_merchant_change=gap)


def report(stream, entry=None):
    """Return numerical evidence only. Optional entry is (trial, scheduled hours, Path)."""
    rows, identities = c2_log._read(stream)
    checked = c2_log.check_rows(rows, identities)
    result = {k: checked[k] for k in ("observed_rows", "planned_rows", "coverage", "readings",
                                     "display_checks", "trading_minus_control_since_day_zero")}
    changes = {(d["run"], d["hours"], d["from"], d["to"]): d["changes"]
               for d in checked["deltas"]}
    trials = result["trials"] = {}
    for run in c2_log.TRIALS:
        visits = []
        trials[run] = dict(before=rows.get((run, "before", 0)), after=rows.get((run, "after", 0)),
                           action_change=changes.get((run, 0, "before", "after")), visits=visits)
        for hours in c2_log.REVISITS:
            visit = dict(hours=hours, before_open=rows.get((run, "before_open", hours)),
                         after_open=rows.get((run, "after_open", hours)),
                         to_entry=changes.get((run, hours, "after", "before_open")),
                         through_open=changes.get((run, hours, "after", "after_open")),
                         across_open=changes.get((run, hours, "before_open", "after_open")))
            visits.append(visit)
            if entry and entry[:2] == (run, hours):
                result["entry"] = _entry(entry[2], run, hours, identities, visit)
    if entry and "entry" not in result:
        raise ValueError("unknown trial or revisit")
    return result


def _number(value):
    return "?" if value is None else str(value)


def render(result):
    lines = [f"C2 live readings   {result['observed_rows']}/{result['planned_rows']} rows",
             "   ".join(f"{run} {n}" for run, n in result["coverage"].items()),
             "? = unknown. Nets cover only player, purse and chest changes.",
             "Changes to entry and through opening start at the same post-action reading.",
             "Across opening compares this visit alone. Intervals cannot establish a reset.",
             "",
             "                       Barter menu       Coins                       Items",
             "                       Budget Offer    Player Purse Chest   Net    Player Purse Chest   Net"]

    def line(label, values):
        if values is None:
            lines.append(f"{label:<23}unknown")
            return

        def group(kind):
            keys = [f"{owner}_{kind}" for owner in ("player", "purse", "chest", "net")]
            return " ".join(f"{_number(values[k]):>5}" for k in keys if k in values)

        lines.append(f"{label:<23}{_number(values['displayed_buying_power']):>6}"
                     f" {_number(values['displayed_items']):>5}     {group('coins'):<23}"
                     f"     {group('items')}")

    for run, trial in result["trials"].items():
        if not result["coverage"][run]:
            lines.append(f"{run}  no live readings")
            continue
        lines.append(run)
        for key in ("before", "after", "action_change"):
            line("  " + key.replace("_", " "), trial[key])
        for visit in trial["visits"]:
            label = f"  {visit['hours']}h"
            if not visit["before_open"] and not visit["after_open"]:
                lines.append(label + "  no live readings")
                continue
            line(label + "  before open", visit["before_open"])
            line("       after open", visit["after_open"])
            line("    to entry", visit["to_entry"])
            line("    through opening", visit["through_open"])
            line("    across opening", visit["across_open"])
    for row in result["display_checks"]:
        lines.append(f"{row['run']} {row['hours']}h {row['phase']}  "
                     f"budget minus purse and chest = {row['difference']}")
    if "entry" in result:
        e = result["entry"]
        lines.extend(["", f"Saved entry only   {e['run']} {e['hours']}h   "
                      f"{e['elapsed_game_hours']} game hours elapsed",
                      f"Saved purse + chest change to entry = {_number(e['merchant_coins_to_entry'])}",
                      "Live budget change through opening = "
                      + _number(e["displayed_budget_change_through_open"]),
                      "Budget change minus saved change = "
                      + _number(e["budget_change_minus_merchant_change"]),
                      "Different endpoints. No saved comparison across opening."])
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--entry", nargs=3, metavar=("TRIAL", "HOURS", "JSONL"),
                        help="identify a single c2_watch shop entry before barter")
    args = parser.parse_args()
    try:
        entry = None
        if args.entry:
            run, hours, path = args.entry
            entry = (run, int(hours), Path(path))
        with args.csv.open(encoding="utf-8-sig", newline="") as stream:
            result = report(stream, entry)
    except (OSError, csv.Error, ValueError, TypeError, KeyError):
        # Reader exceptions can contain local paths or untrusted cell values.
        parser.error("check the C2 CSV and any supplied single-entry log")
    print(json.dumps(result, indent=2) if args.json else render(result))


if __name__ == "__main__":
    main()
