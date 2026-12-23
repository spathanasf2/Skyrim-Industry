"""Static Gold001 paths in winning CONT, NPC_ and LVLI records.

The unit here is a template. Counts of paths say nothing about the number of
placements, where they are, the odds of a roll or a player's live inventory.
"""

import re
import struct
from collections import Counter
from dataclasses import dataclass, field

from records import Record


GOLD = "Skyrim.esm:0000000F"
ITEMS = set(b"ALCH AMMO APPA ARMO BOOK INGR KEYM LIGH MISC SCRL SLGM WEAP".split())


def _jar_or_urn(record):
    # An editor ID token or a matching model filename is only a search hint.
    # Avoid false matches like "Jarl", "Filnjar", "Burnt" and "Furniture".
    if re.search(r"(?:Jar|Urn)(?![a-z])", record.edid):
        return True
    return any(re.search(rb"(?:jar|urn)(?:(?:no|with)stand)?\d*\.nif$", model.rstrip(b"\0").lower())
               for model in record.fields.get(b"MODL", []))


@dataclass
class _Paths:
    direct: int = 0
    fixed_list: int = 0
    conditional: bool = False
    issues: set[str] = field(default_factory=set)
    gold_lists: list[str] = field(default_factory=list)
    inventory_source: str | None = None

    @property
    def any_gold(self):
        return bool(self.direct or self.fixed_list or self.conditional)


def _npc_inventory(record, records):
    """Follow only the inventory flag, resolving each TPLT in its own master table."""
    seen = set()
    while record.key not in seen:
        seen.add(record.key)
        fields = record.fields
        if b"ACBS" not in fields and b"TPLT" not in fields:
            return record
        config = fields.get(b"ACBS", [])
        if len(config) != 1 or len(config[0]) != 24:
            raise ValueError("npc_template_flags")
        flags = struct.unpack_from("<H", config[0], 18)[0]
        if not flags & 0x0100:
            return record
        if b"TPLT" not in fields:
            raise ValueError("missing_npc_template")
        targets = fields[b"TPLT"]
        if len(targets) != 1 or len(targets[0]) != 4:
            raise ValueError("malformed_npc_template")
        record = records.get(record.ref(struct.unpack("<I", targets[0])[0]))
        if not record:
            raise ValueError("missing_npc_template")
        if record.kind == b"LVLN":
            raise ValueError("leveled_npc_template")
        if record.kind != b"NPC_":
            raise ValueError("unsupported_npc_template")
    raise ValueError("npc_template_cycle")


def _entries(record):
    """Return (conditional selection, [(item key, count), ...]) for supported layouts."""
    fields = record.fields
    if b"COED" in fields or b"CTDA" in fields:
        raise ValueError("entry_metadata")
    if record.kind != b"LVLI":
        items = fields.get(b"CNTO", [])
        if (items or b"COCT" in fields) and fields.get(b"COCT") != [struct.pack("<I", len(items))]:
            raise ValueError("inventory_count")
        entries = [struct.unpack("<Ii", raw) for raw in items]
        return False, [(record.ref(item), n) for item, n in entries]

    items = fields.get(b"LVLO", [])
    if (items or b"LLCT" in fields) and fields.get(b"LLCT") != [struct.pack("<B", len(items))]:
        raise ValueError("list_count")
    for tag in (b"LVLD", b"LVLF"):
        if len(fields.get(tag, [])) != 1 or len(fields[tag][0]) != 1:
            raise ValueError("list_header")
    chance = fields[b"LVLD"][0][0]
    flags = fields[b"LVLF"][0][0]
    if chance > 100 or flags & ~0x0F:
        raise ValueError("list_header")
    if b"LVLG" in fields:
        if len(fields[b"LVLG"]) != 1 or len(fields[b"LVLG"][0]) != 4:
            raise ValueError("list_global")

    entries = [struct.unpack("<h2xIh2x", raw) for raw in items]
    if any(level < 1 for level, _, _ in entries):
        raise ValueError("invalid_level")
    if chance == 100 and b"LVLG" not in fields:
        return True, []  # A global can override the literal chance of no item.
    # Only treat level-one singleton or Use All lists as fixed. Keep special
    # loot, global overrides and level/choice-dependent amounts conditional.
    conditional = bool(chance or b"LVLG" in fields or flags & 8
                       or (len(items) > 1 and not flags & 4)
                       or any(level > 1 for level, _, _ in entries))
    return conditional, [(record.ref(item), count) for _, item, count in entries]


def direct_inventory(actor, records):
    """Return all direct item counts, or reject a partial or leveled inventory."""
    if actor.kind != b"NPC_":
        raise ValueError("expected_actor")
    _, entries = _entries(_npc_inventory(actor, records))
    counts = Counter()
    for key, amount in entries:
        if key not in records or records[key].kind not in ITEMS or amount < 0:
            raise ValueError("unresolved_inventory")
        counts[key] += amount
    return counts


def _summarize(rows):
    issues = Counter(reason for row in rows for reason in row.issues)
    return {
        "templates": len(rows),
        "direct": sum(row.direct > 0 for row in rows),
        "fixed_list": sum(row.fixed_list > 0 for row in rows),
        "conditional": sum(row.conditional for row in rows),
        "any_gold": sum(row.any_gold for row in rows),
        "unresolved": sum(bool(row.issues) for row in rows),
        "no_path": sum(not row.any_gold and not row.issues for row in rows),
        "issues": dict(sorted(issues.items())),
    }


def _label(record):
    return {"key": record.key, "edid": record.edid, "source": record.source}


def _global(record):
    return record.ref(struct.unpack("<I", record.fields[b"LVLG"][0])[0])


def _trace(record, records):
    """Show the raw selection inputs of a supported list without predicting a roll."""
    fields = record.fields
    _, items = _entries(record)
    return {
        **_label(record),
        "chance_none_field": fields[b"LVLD"][0][0],
        "global": _global(record) if b"LVLG" in fields else None,
        "entries": len(items),
        "other_choices": sorted({records[k].edid or k for k, _ in items if k in records and k != GOLD}),
        "gold_entry_counts": sorted(n for key, n in items if key == GOLD),
    }


def analyze(records: dict[str, Record]) -> dict:
    """Report overlapping counts of templates with supported paths and unknowns."""
    gold = records.get(GOLD)
    if not gold or gold.kind != b"MISC" or gold.edid != "Gold001":
        raise ValueError("missing or unexpected Gold001 identity")
    cache = {}

    def visit(record, ancestors=()):
        if record.key in ancestors:
            return _Paths(issues={"cycle"})
        if len(ancestors) >= 100:
            return _Paths(issues={"depth_limit"})
        if record.key in cache:
            return cache[record.key]
        row = _Paths()
        try:
            if record.kind == b"NPC_":
                record = _npc_inventory(record, records)
                row.inventory_source = record.key
            variable, items = _entries(record)
        except (struct.error, ValueError) as error:
            row.issues.add("malformed_entry" if isinstance(error, struct.error) else str(error))
            return row
        if record.kind == b"LVLI" and b"LVLG" in record.fields:
            target = records.get(_global(record))
            if not target or target.kind != b"GLOB":
                row.issues.add("missing_global")

        for key, count in items:
            if count <= 0:
                row.issues.add("invalid_count")
            elif key == GOLD:
                if variable:
                    row.conditional = True
                else:
                    row.direct += count
            elif key not in records:
                row.issues.add("missing_item")
            elif records[key].kind == b"LVLI":
                child = visit(records[key], ancestors + (record.key,))
                row.issues.update(child.issues)
                if child.any_gold:
                    row.gold_lists.append(key)
                    row.conditional |= variable or child.conditional
                    if not variable:
                        row.fixed_list += count * (child.direct + child.fixed_list)
            elif records[key].kind not in ITEMS:
                row.issues.add("unsupported_item")
        # A partial result from a cycle depends on which node was the root.
        if record.kind == b"LVLI" and not row.issues.intersection({"cycle", "depth_limit"}):
            cache[record.key] = row
        return row

    jars, other, npcs, lists = [], [], [], []
    examples, trace, details = [], [], []
    inherited = 0
    for record in sorted(records.values(), key=lambda r: r.key):
        if record.kind not in (b"LVLI", b"NPC_", b"CONT"):
            continue
        row = visit(record)
        status = "unresolved" if row.issues else "variable" if row.conditional else "verified"
        details.append({
            **_label(record),
            "kind": record.kind.decode("ascii"),
            "status": status,
            "configured_coins": row.direct + row.fixed_list if status == "verified" else None,
            "direct": row.direct,
            "fixed_list": row.fixed_list,
            "conditional": row.conditional,
            "issues": sorted(row.issues),
            "gold_lists": row.gold_lists,
        })
        if record.kind == b"LVLI":
            lists.append(row)
        elif record.kind == b"NPC_":
            npcs.append(row)
            details[-1]["inventory_source"] = row.inventory_source
            if row.inventory_source and row.inventory_source != record.key:
                inherited += 1
        else:
            if not _jar_or_urn(record):
                other.append(row)
                continue
            jars.append(row)
            examples.append({
                **_label(record),
                "fixed_coins": row.direct + row.fixed_list,
                "conditional": row.conditional,
                "issues": sorted(row.issues),
                "gold_lists": row.gold_lists,
            })
            if record.key == "Skyrim.esm:0001CD65":
                # Two list levels under the small ruins urn, including global paths.
                for key in sorted(set(row.gold_lists)):
                    trace.append(_trace(records[key], records))
                    for nested in sorted(set(visit(records[key]).gold_lists)):
                        trace.append(_trace(records[nested], records))

    return {
        "containers": _summarize(jars + other),
        "npcs": {**_summarize(npcs), "inherited": inherited},
        "lists": _summarize(lists),
        "jar_urn": _summarize(jars),
        "other_containers": _summarize(other),
        "jar_urn_examples": examples,
        "urn_trace": trace,
        "rows": details,
    }
