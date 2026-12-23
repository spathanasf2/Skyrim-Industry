"""Count configured coins in merchant-referenced holdings in the synthetic C0 format."""

import argparse
import json
from pathlib import Path


def _identifier(value, field):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be a nonempty string")
    return value


def _references(rows, section, target):
    if not isinstance(rows, list):
        raise ValueError(f"{section} must be an array")
    references = {}
    for row in rows:
        if not isinstance(row, dict) or row.keys() != {"id", target}:
            raise ValueError(f"each entry in {section} must have only id and {target}")
        key = _identifier(row["id"], f"{section} id")
        if key in references:
            raise ValueError(f"duplicate id {key!r} in {section}")
        references[key] = _identifier(row[target], target)
    return references


def _validate_sources(sources, section):
    if not isinstance(sources, dict):
        raise ValueError(f"{section} must be an object")
    for key, source in sources.items():
        _identifier(key, f"{section} id")
        if not isinstance(source, dict) or len(source) != 1:
            raise ValueError(f"expected one cash source in {section} entry {key!r}")
        if section == "templates" and "list" in source:
            _identifier(source["list"], "list")
        else:
            coins = source.get("coins")
            if type(coins) is not int or coins < 0:
                raise ValueError(f"{section} entry {key!r} requires nonnegative integer coins")


def _resolve(template_id, templates, lists):
    if template_id is None:
        return None, None, "missing_holding"
    if template_id not in templates:
        return None, None, "missing_template"
    template = templates[template_id]
    if "coins" in template:
        return "direct coins", template["coins"], None
    list_id = template["list"]
    source = f"list {list_id}"
    if list_id not in lists:
        return source, None, "missing_list"
    return source, lists[list_id]["coins"], None


def count_census(data: dict) -> dict:
    """Count each referenced holding once, keeping missing references unresolved."""
    required = {"data_kind", "merchants", "holdings", "templates", "lists"}
    if not isinstance(data, dict) or data.keys() - {"description"} != required:
        raise ValueError("expected data_kind, merchants, holdings, templates and lists")
    if data["data_kind"] != "synthetic" or not isinstance(data.get("description", ""), str):
        raise ValueError("expected synthetic data with an optional text description")

    merchants = _references(data["merchants"], "merchants", "holding")
    holdings = _references(data["holdings"], "holdings", "template")
    _validate_sources(data["templates"], "templates")
    _validate_sources(data["lists"], "lists")

    by_holding = {}
    for merchant, holding in merchants.items():
        by_holding.setdefault(holding, []).append(merchant)

    records = []
    resolved = {}
    unresolved = []
    for holding in sorted(by_holding):
        template = holdings.get(holding)
        source, coins, reason = _resolve(template, data["templates"], data["lists"])
        if reason is None:
            resolved[holding] = coins
        else:
            unresolved.append({"holding": holding, "reason": reason})
        records.append({
            "holding": holding,
            "merchants": sorted(by_holding[holding]),
            "record_source": template,
            "cash_source": source,
            "configured_coins": coins,
            "evidence_type": data["data_kind"],
            "unresolved_reason": reason,
            "live_coins": None,
            "displayed_buying_power": None,
        })

    subtotal = sum(resolved.values())
    return {
        "data_kind": data["data_kind"],
        "merchant_count": len(merchants),
        "unique_holding_count": len(records),
        "resolved_coins": resolved,
        "unresolved": unresolved,
        "known_subtotal": subtotal,
        "complete_total": None if unresolved else subtotal,
        "records": records,
    }


def _print_table(report):
    print(f"Evidence: {report['data_kind']} | Live coins and displayed buying power: unknown")
    rows = [("Holding", "Merchants", "Template", "Cash source", "Configured", "Unresolved")]
    for row in report["records"]:
        coins = row["configured_coins"]
        rows.append((
            row["holding"], ", ".join(row["merchants"]), row["record_source"] or "-",
            row["cash_source"] or "-", str(coins) if coins is not None else "unknown",
            row["unresolved_reason"] or "-",
        ))
    widths = [max(map(len, column)) for column in zip(*rows)]
    for row in rows:
        print("  ".join(cell.ljust(width) for cell, width in zip(row, widths)).rstrip())
    total = report["complete_total"]
    print(f"Known subtotal: {report['known_subtotal']} | Unresolved: {len(report['unresolved'])}"
          f" | Complete total: {total if total is not None else 'unknown'}")


def _unique_keys(pairs):
    # JSON decoding would otherwise silently replace earlier templates or lists.
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key {key!r}")
        result[key] = value
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--json", action="store_true", help="print the full JSON report")
    args = parser.parse_args()
    try:
        with args.input.open(encoding="utf-8-sig") as stream:
            report = count_census(json.load(stream, object_pairs_hook=_unique_keys))
        if args.json:
            print(json.dumps(report, indent=2))
        else:
            _print_table(report)
    except (OSError, ValueError, RecursionError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
