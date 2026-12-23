"""Follow the ten audited merchant paths and their distinct placed inventories."""

import struct
from collections import Counter, defaultdict

GOLD = "Skyrim.esm:0000000F"
MISC = "Skyrim.esm:00072AE7"
APOTHECARY = "Skyrim.esm:00072AE8"
SMITH = "Skyrim.esm:00072AE9"
NAMES = {GOLD: "Gold001", MISC: "VendorGoldMisc",
         APOTHECARY: "VendorGoldApothecary", SMITH: "VendorGoldBlacksmith"}

# CONT identity, expected EDID and path, then the public comparison only.
SAMPLE = {
    "Skyrim.esm:0009CAFD": ("MerchantWhiterunWarmaidensBlacksmithChest", SMITH, 1000),
    "Skyrim.esm:0009CD45": ("MerchantWhiterunArcadiasCauldronChest", APOTHECARY, 500),
    "Skyrim.esm:00078C0C": ("MerchantRiverwoodTraderChest", MISC, 750),
    "Skyrim.esm:000A31B7": ("MerchantRiftenGrandPlazaMadesiChest", MISC, 750),
    "Skyrim.esm:000A31B4": ("MerchantRiftenGrandPlazaGrelkaChest", MISC, 750),
    "Skyrim.esm:000A29AD": ("MerchantRiftenPawnedPrawnChest", MISC, 750),
    "Skyrim.esm:000A31AF": ("MerchantRiftenScorchedHammerBlacksmithChest", SMITH, 1000),
    "Skyrim.esm:000A6C06": ("MerchantSolitudeBitsAndPieces", MISC, 750),
    "Skyrim.esm:000A6C07": ("MerchantSolitudeBlacksmith", SMITH, 1000),
    "Skyrim.esm:0007434D": ("MerchantCaravanBChest", GOLD, 750),
}


def _identity(record):
    return {"key": record.key, "edid": record.edid, "source": record.source}


def _entries(chest, name):
    if not chest or chest.kind != b"CONT" or chest.edid != name:
        raise ValueError("missing or unexpected container")
    fields = chest.fields
    entries = [struct.unpack("<Ii", v) for v in fields.get(b"CNTO", [])]
    if fields.get(b"COCT") != [struct.pack("<I", len(entries))]:
        raise ValueError("inconsistent inventory count")
    if b"COED" in fields or b"CTDA" in fields:
        raise ValueError("unsupported container metadata")
    return [(chest.ref(item), count) for item, count in entries]


def _base(records, entries, target):
    gold = records.get(GOLD)
    if not gold or gold.kind != b"MISC" or gold.edid != NAMES[GOLD]:
        raise ValueError("missing or unexpected currency record")
    selected = [(key, count) for key, count in entries if key in NAMES]
    if len(selected) != 1 or selected[0][0] != target or selected[0][1] <= 0:
        raise ValueError("missing or ambiguous base entry")
    count = selected[0][1]
    if target == GOLD:
        return count, None

    listing = records.get(target)
    if not listing or listing.kind != b"LVLI" or listing.edid != NAMES[target]:
        raise ValueError("missing or unexpected vendor list")
    f = listing.fields
    if count != 1 or b"COED" in f or b"CTDA" in f or f.get(b"LVLF") != [b"\x03"]:
        raise ValueError("unsupported vendor list structure")
    choices = [struct.unpack("<h2xIh2x", v) for v in f.get(b"LVLO", [])]
    if not choices or f.get(b"LLCT") != [bytes([len(choices)])]:
        raise ValueError("inconsistent list length")
    if any(level < 1 or listing.ref(item) != GOLD or n <= 0 for level, item, n in choices):
        raise ValueError("invalid or non-gold list entry")
    chance = f.get(b"LVLD", [])
    if len(chance) != 1 or len(chance[0]) != 1 or chance[0][0] > 100:
        raise ValueError("invalid list probability")
    if b"LVLG" in f or chance[0][0] or len(choices) > 1 or choices[0][0] > 1:
        return None, "global, chance or level dependent vendor list"
    return choices[0][2], None


def _template(records, key):
    name, target, public = SAMPLE[key]
    chest = records.get(key)
    path = [GOLD] if target == GOLD else [target, GOLD]
    row = {
        "container": key, "edid": name, "source": chest.source if chest else None,
        "cash_path": [_identity(records[k]) if k in records else {"key": k, "source": None}
                      for k in path],
        "public_coins": public, "configured_coins": None, "placed_keys": [],
        "conditional_candidates": [],
    }
    try:
        entries = _entries(chest, name)
        # These stock lists can lead to additional coins. Never add them to base.
        for item, count in entries:
            candidate = records.get(item)
            if candidate and candidate.kind == b"LVLI" and candidate.edid.startswith(
                    ("PerkMasterTraderGold", "PerkInvestor", "LItemBlacksmithMinimum")):
                row["conditional_candidates"].append({**_identity(candidate), "count": count})
        coins, reason = _base(records, entries, target)
        row.update(configured_coins=coins, status="verified" if coins else "variable", reason=reason)
    except (ValueError, struct.error) as error:
        row.update(status="unresolved", reason=str(error))
    return row


def _link(record, field):
    values = record.fields.get(field, [])
    if len(values) == 1 and len(values[0]) == 4:
        return record.ref(int.from_bytes(values[0], "little"))
    return None


def _placements(records, matches, templates):
    factions = defaultdict(list)
    for record in records.values():
        if record.kind == b"FACT":
            link = _link(record, b"VENC")
            if link in matches:
                factions[link].append(_identity(record))

    for identity, (key, ref) in sorted(matches.items()):
        if key not in templates:
            continue
        template = templates[key]
        template["placed_keys"].append(identity)
        links = sorted(factions[identity], key=lambda x: x["key"])
        status, reason = template["status"], template["reason"]
        if not links:
            status, reason = "unresolved", "no matching vendor faction"
        elif status == "verified" and (ref.flags & 0x800 or b"XESP" in ref.fields):
            status, reason = "variable", "placement initially disabled or linked to enable parent"
        yield {
            **_identity(ref), "container": key, "factions": links,
            "status": status, "reason": reason,
            "configured_coins": template["configured_coins"] if status == "verified" else None,
            "live_coins": None, "displayed_buying_power": None,
        }


def analyze(records, matches):
    """Summarize template comparisons and linked placements on separate bases."""
    indexed = {key: _template(records, key) for key in SAMPLE}
    placements = list(_placements(records, matches, indexed))
    templates = list(indexed.values())
    counts = Counter(t["status"] for t in templates)
    summary = {
        "template_count": len(templates), "placement_count": len(placements),
        "faction_links": sum(len(p["factions"]) for p in placements),
        "conditional_candidates": sum(len(t["conditional_candidates"]) for t in templates),
        **{status: counts[status] for status in ("verified", "variable", "unresolved")},
    }
    for name, rows in (("template", templates), ("placement", placements)):
        known = [r["configured_coins"] for r in rows if r["status"] == "verified"]
        complete = len(known) == len(rows)
        if name == "placement" and any(not t["placed_keys"] for t in templates):
            complete = False
        summary[name + "_known_subtotal"] = sum(known)
        summary[name + "_total"] = sum(known) if complete else None
    return {"summary": summary, "templates": templates, "placements": placements}
