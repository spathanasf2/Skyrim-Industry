"""Prepare or check a manual Skyrim merchant log. No game or save access."""

import argparse
import csv
import json
import sys
from pathlib import Path


TRIALS = ("untouched", "gem_sale", "purchase")
BASELINE = ("control", "trading")
MEASURES = ("player_coins", "purse_coins", "chest_coins", "displayed_buying_power",
            "player_items", "purse_items", "chest_items")
HEADER = ("run", "phase", "hours", "source_save", "branch_id", *MEASURES,
          "item", "merchant_ref", "chest_ref", "game_time", "build", "profile",
          "location", "level", "speech", "perks", "notes")


def _schedule():
    for run in TRIALS:
        yield run, "before", 0
        yield run, "after", 0
        for hours in (24, 48, 72):
            yield run, "before_open", hours
            yield run, "after_open", hours
    for run in BASELINE:
        for day in range(31):
            yield run, "daily", 24 * day


def write_template(stream):
    writer = csv.DictWriter(stream, fieldnames=HEADER, lineterminator="\n")
    writer.writeheader()
    for run, phase, hours in _schedule():
        writer.writerow({"run": run, "phase": phase, "hours": hours})


def _counts(row):
    result = {}
    for name in MEASURES:
        text = row[name]
        if text and not (text.isascii() and text.isdigit()):
            raise ValueError(f"{name} must be a nonnegative integer or blank")
        result[name] = int(text) if text else None
    return result


def _read(stream):
    reader = csv.DictReader(stream, strict=True)
    if tuple(reader.fieldnames or ()) != HEADER:
        raise ValueError("expected the C2 template header")
    available = set(_schedule())
    observations, identities, saves = {}, {}, {}

    def bind(key, value):
        if value and identities.setdefault(key, value.casefold()) != value.casefold():
            raise ValueError(f"inconsistent {key}")

    def save(label, value):
        bind(label, value)
        if saves.setdefault(value.casefold(), label) != label:
            raise ValueError("save or branch_id reused across independent branches")

    for raw in reader:
        try:
            if None in raw or None in raw.values():
                raise ValueError("wrong number of columns")
            row = {name: text.strip() for name, text in raw.items()}
            run, phase = row["run"], row["phase"]
            if not row["hours"].isdigit():
                raise ValueError("expected elapsed game hours")
            hours = int(row["hours"])
            slot = (run, phase, hours)
            if slot not in available:
                raise ValueError(f"duplicate or unscheduled observation {slot}")
            available.remove(slot)
            for key in ("build", "profile", "merchant_ref", "chest_ref"):
                bind(key, row[key])
            bind("baseline item" if run in BASELINE else f"{run} item", row["item"])
            values = _counts(row)
            if all(value is None for value in values.values()):
                continue  # A schedule, setup notes or save labels alone are not evidence.

            source, branch = row["source_save"], row["branch_id"]
            if not source or not branch:
                raise ValueError("measurements require source_save and branch_id")
            revisit = run in TRIALS and hours > 0
            # Each first revisit starts from the same retained post-action save.
            # Both readings at that visit belong to the same independent branch.
            parent = run if revisit else "clean save"
            child = f"{run} {hours}h" if revisit else run
            save(parent, source)
            save(child, branch)
            observations[slot] = values
        except ValueError as error:
            raise ValueError(f"line {reader.line_num}: {error}") from error

    if identities.get("merchant_ref") and identities["merchant_ref"] == identities.get("chest_ref"):
        raise ValueError("merchant_ref and chest_ref must identify distinct holdings")
    return observations


def _difference(first, last):
    changes = {k: last[k] - first[k] if None not in (last[k], first[k]) else None
               for k in MEASURES}
    for kind in ("coins", "items"):
        # The barter display is a cross-check, never another physical holding.
        sides = [changes[f"{owner}_{kind}"] for owner in ("player", "purse", "chest")]
        changes[f"net_{kind}"] = None if None in sides else sum(sides)
    return changes


def _check_action(run, changes):
    coins, items = changes["player_coins"], changes["player_items"]
    if run == "gem_sale" and ((coins is not None and coins <= 0)
                              or (items is not None and items != -1)):
        raise ValueError("gem_sale should increase player coins and remove one gem")
    if run == "purchase" and ((coins is not None and coins >= 0)
                              or (items is not None and items <= 0)):
        raise ValueError("purchase should reduce player coins and increase purchased items")


def check(stream):
    """Compare observed pairs only. A null delta means that a reading was unavailable."""
    rows = _read(stream)
    deltas, baseline = [], []

    def compare(run, start, end):
        first, last = rows.get((run, *start)), rows.get((run, *end))
        if first is None or last is None:
            return None
        changes = _difference(first, last)
        deltas.append({"run": run, "hours": end[1], "from": start[0], "to": end[0],
                       "changes": changes})
        return changes

    for run in TRIALS:
        action = compare(run, ("before", 0), ("after", 0))
        if action:
            _check_action(run, action)
        for hours in (24, 48, 72):
            for phase in ("before_open", "after_open"):
                compare(run, ("after", 0), (phase, hours))
            compare(run, ("before_open", hours), ("after_open", hours))
    for hours in range(24, 721, 24):
        control, trading = [compare(run, ("daily", 0), ("daily", hours)) for run in BASELINE]
        if control and trading:
            baseline.append({"day": hours // 24, "changes": _difference(control, trading)})

    return {
        "planned_rows": len(list(_schedule())),
        "observed_rows": len(rows),
        "coverage": {run: sum(key[0] == run for key in rows) for run in (*TRIALS, *BASELINE)},
        "readings": {name: sum(row[name] is not None for row in rows.values()) for name in MEASURES},
        "deltas": deltas,
        "trading_minus_control_since_day_zero": baseline,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("template", help="print a blank CSV schedule")
    commands.add_parser("check", help="compare recorded readings as JSON").add_argument("csv", type=Path)
    args = parser.parse_args()
    if args.command == "template":
        write_template(sys.stdout)
        return
    try:
        with args.csv.open(encoding="utf-8-sig", newline="") as stream:
            print(json.dumps(check(stream), indent=2))
    except (OSError, csv.Error, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
