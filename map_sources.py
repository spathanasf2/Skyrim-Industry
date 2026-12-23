"""Map configured merchant balances, loot paths and economic settings without starting Skyrim."""

import argparse
import json
from collections import Counter
from pathlib import Path

import economy
import loot
import merchants
from records import SUFFIXES, iter_records, placements, profile, winning_records


# Include non-currency inventory items so a known ring, for example, can be
# distinguished from a dangling reference when following a treasure list.
KINDS = economy.KINDS | loot.ITEMS | {b"FACT", b"NPC_", b"CONT", b"LVLI", b"LVLN"}


def urn_placements(examples, matches):
    """Count distinct references. A worldspace group does not establish road proximity."""
    templates = {row["key"]: row for row in examples}
    rows = []
    totals = Counter()
    for key, (base, ref) in sorted(matches.items()):
        if base not in templates:
            continue
        item = templates[base]
        ruins = base.startswith("Skyrim.esm:") and item["edid"].startswith("TreasRuinsUrn")
        if item["issues"]:
            category = "unresolved"
        elif item["fixed_coins"]:
            category = "fixed_entry"
        elif item["conditional"]:
            category = "conditional_only"
        else:
            category = "no_path"
        gated = bool(ref.flags & 0x800 or b"XESP" in ref.fields)
        if ruins:
            totals["placements"] += 1
            totals[category] += 1
            totals["worldspace_group"] += ref.top_group == b"WRLD"
            totals["disabled_or_linked"] += gated
        rows.append({
            "key": key, "source": ref.source, "base": base, "ruins_sample": ruins,
            "group": ref.top_group.decode("ascii", errors="replace"),
            "disabled_or_linked": gated, "category": category,
        })
    columns = ("placements", "conditional_only", "fixed_entry", "no_path", "unresolved",
               "worldspace_group", "disabled_or_linked")
    return {"ruins": {name: totals[name] for name in columns}, "references": rows}


def scan(data_dir, order=None):
    paths = profile(data_dir, order)
    records = winning_records(paths, KINDS)
    items = loot.analyze(records)
    examples = items["jar_urn_examples"]
    selected = set(merchants.SAMPLE) | {row["key"] for row in examples}
    matches = placements(iter_records(paths, {b"REFR"}), selected)
    return {
        "evidence": "installed_static",
        "profile": {
            "selection": "explicit" if order else "five core masters plus Skyrim.ccc",
            "order": [p.name for p in paths],
            "installed": sum(p.is_file() and p.suffix.lower() in SUFFIXES for p in data_dir.iterdir()),
            "runtime_order_verified": False,
        },
        "merchants": merchants.analyze(records, matches),
        "loot": items,
        "urn_placements": urn_placements(examples, matches),
        "economy": economy.analyze(records),
    }


def show(report):
    selection = report["profile"]
    print(f"Installed configuration | {len(selection['order'])}/{selection['installed']} files"
          f" | {selection['selection']} | runtime order unverified")
    print(f"\n{'Merchant template':<43} {'Winning file':<16} {'Base':>5}  {'Public':>6}  Status")
    for row in report["merchants"]["templates"]:
        coins = row["configured_coins"] if row["configured_coins"] is not None else "?"
        status = row["status"]
        if status == "verified" and coins != row["public_coins"]:
            status += " (differs)"
        print(f"{row['edid']:<43} {row['source'] or '-':<16} {coins:>5}  {row['public_coins']:>6}  "
              f"{status}" + (f" ({row['reason']})" if row["reason"] else ""))
    summary = report["merchants"]["summary"]
    total = summary["placement_total"]
    print(f"{summary['faction_links']} faction links | {summary['placement_count']} distinct placements"
          f" | known base {summary['placement_known_subtotal']} | base total {total if total is not None else 'unknown'}")
    print("Additional conditional stock, live holdings and barter budgets are excluded.")

    print(f"\n{'Template group':<20} {'With gold path':>16} {'Fixed list':>11}"
          f" {'Direct':>8} {'Conditional':>13} {'Unresolved':>12}")
    for name in ("containers", "npcs", "lists", "jar_urn"):
        row = report["loot"][name]
        fraction = f"{row['any_gold']}/{row['templates']}"
        print(f"{name:<20} {fraction:>16} {row['fixed_list']:>11}"
              f" {row['direct']:>8} {row['conditional']:>13} {row['unresolved']:>12}")
    print("Columns overlap. Jar and urn names or models are search hints.")
    urns = report["urn_placements"]["ruins"]
    print(f"Ruins urn references: {urns['placements']} | conditional only {urns['conditional_only']}"
          f" | fixed entry {urns['fixed_entry']} | no path {urns['no_path']} | unresolved {urns['unresolved']}")
    print(f"Worldspace group {urns['worldspace_group']} | disabled or linked {urns['disabled_or_linked']}"
          " | accessibility and actual rolls unknown")

    print(f"\n{'Type':<8} {'Records':>8} {'Verified':>15} {'Conditional':>13}"
          f" {'Unresolved':>12} {'Outside scope':>15}")
    for kind, row in report["economy"]["coverage"].items():
        print(f"{kind:<8} {row['records']:>8} {row['verified']:>15} {row['conditional']:>13}"
              f" {row['unresolved']:>12} {row['out_of_scope']:>15}")
    if report["economy"]["missing_settings"]:
        print("Missing settings:", ", ".join(report["economy"]["missing_settings"]))
    print("Settings are configured candidates. No payments or resets were observed.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path, help="directory containing Skyrim.esm")
    parser.add_argument("--order", type=Path, help="complete ordered list of plugin filenames, one per line")
    parser.add_argument("--json", action="store_true", help="include per-record sources and evidence")
    args = parser.parse_args()
    try:
        report = scan(args.data, args.order)
        if args.json:
            print(json.dumps(report, sort_keys=True, allow_nan=False))
        else:
            show(report)
    except (ValueError, OSError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
