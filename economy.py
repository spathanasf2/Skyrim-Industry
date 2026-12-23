"""Static base values, crafting requirements and candidate economic settings.

Verified means the selected fields decode, never that a payment, reset or
production event occurred. In particular, COBJ also includes tempering.
"""

import math
import struct


GOODS = {b"MISC": "<if", b"ARMO": "<If", b"WEAP": "<If2x"}
KINDS = set(GOODS) | {b"COBJ", b"GLOB", b"GMST"}

# Explicit selectors avoid confusing dialogue text, XP rewards and timers with gold.
SETTINGS = {
    (b"GLOB", "wage", "coins"): (
        "JobsWoodValue", "JobsOreIronValue", "JobsOreGoldValue", "JobsOreSilverValue",
        "JobsOreQuicksilverValue", "JobsOreOrichalcumValue", "JobsOreMoonstoneValue",
        "JobsOreMalachiteValue", "JobsOreEbonyValue", "JobsOreCorundumValue",
    ),
    (b"GLOB", "reward", "coins"): (
        "QuestReward01Small", "QuestReward02Medium", "QuestReward03Large", "QuestReward04Wow",
        "FavorGoldRewardSmall", "MGR11Reward01", "MGR11Reward02", "MGR11Reward03",
        "MGR11Reward04", "MGR11Reward05",
    ),
    (b"GLOB", "payment", "coins"): (
        "HorseCost", "RoomCost", "CarriageCost", "CarriageCostSmall", "HirelingGold",
    ),
    (b"GMST", "possible_removal", "coins"): ("iCrimeGoldStealHorse", "iCrimeGoldWerewolf"),
    (b"GMST", "reset", "days"): ("iDaysToRespawnVendor",),
    (b"GMST", "reset", "hours"): ("iHoursToRespawnCell", "iHoursToRespawnCellCleared"),
}
SELECTORS = {(kind, name.lower()): (name, category, unit)
             for (kind, category, unit), names in SETTINGS.items() for name in names}


def _field(record, tag, fmt):
    values = record.fields.get(tag, [])
    if len(values) != 1 or len(values[0]) != struct.calcsize(fmt):
        raise ValueError(f"missing or invalid {tag.decode()}")
    return struct.unpack(fmt, values[0])


def _setting(record):
    if record.kind == b"GMST":
        value, = _field(record, b"DATA", "<i")
    else:
        value, = _field(record, b"FLTV", "<f")
        if record.fields.get(b"FNAM") not in ([b"s"], [b"l"], [b"f"]) or not value.is_integer():
            raise ValueError("unsupported global type or non-integer amount")
    if value < 0:
        raise ValueError("negative setting")
    return int(value)


def _recipe(record, records):
    entries = record.fields.get(b"CNTO", [])
    if not entries or _field(record, b"COCT", "<I")[0] != len(entries):
        raise ValueError("missing inputs or count mismatch")
    if b"COED" in record.fields or any(len(entry) != 8 for entry in entries):
        raise ValueError("unsupported ingredient layout")

    def item(raw, count):
        key = record.ref(raw)
        if count <= 0 or not key:
            raise ValueError("invalid item or quantity")
        return {"key": key, "count": count}

    inputs = [item(*struct.unpack("<Ii", entry)) for entry in entries]
    output = item(_field(record, b"CNAM", "<I")[0], _field(record, b"NAM1", "<H")[0])
    row = {"inputs": inputs, "output": output, "condition_count": len(record.fields.get(b"CTDA", []))}
    if any(i["key"] not in records or records[i["key"]].kind not in GOODS for i in inputs + [output]):
        row.update(status="unresolved", reason="item missing or outside goods scope")
    elif row["condition_count"]:
        row.update(status="conditional", reason="conditions not evaluated")
    return row


def analyze(records):
    """Inventory selected winning records. No balances or prices are inferred."""
    coverage = {kind.decode(): dict(records=0, verified=0, conditional=0, unresolved=0, out_of_scope=0)
                for kind in sorted(KINDS)}
    report = {"coverage": coverage, "goods": [], "recipes": [], "settings": []}
    missing = {name for name, _, _ in SELECTORS.values()}
    for key in sorted(records):
        record = records[key]
        if record.kind not in KINDS:
            continue
        kind = record.kind.decode()
        counts = coverage[kind]
        counts["records"] += 1
        row = dict(key=key, kind=kind, source=record.source, editor_id=record.edid, status="verified")
        try:
            if record.kind in GOODS:
                section = "goods"
                value, weight = _field(record, b"DATA", GOODS[record.kind])
                if value < 0:
                    raise ValueError("negative base value")
                if weight < 0 or not math.isfinite(weight):
                    raise ValueError("invalid weight")
                row.update(base_value=value, weight=weight)
            elif record.kind == b"COBJ":
                section = "recipes"
                row.update(_recipe(record, records))
            else:
                section = "settings"
                selector = (record.kind, record.edid.lower())
                if selector not in SELECTORS:
                    counts["out_of_scope"] += 1
                    continue
                name, category, unit = SELECTORS[selector]
                missing.discard(name)
                row.update(candidate=category, unit=unit, configured_value=None)
                row["configured_value"] = _setting(record)
        except ValueError as error:
            row.update(status="unresolved", reason=str(error))
        report[section].append(row)
        counts[row["status"]] += 1
    report["missing_settings"] = sorted(missing)
    return report
