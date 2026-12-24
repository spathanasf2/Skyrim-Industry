"""Screen installed jar and urn references against nearby road pieces in Tamriel."""

import argparse
from collections import Counter
import json
import math
from pathlib import Path
import struct

import loot
from map_sources import KINDS, urn_placements
from records import iter_records, placements, profile, winning_records


RADII = (512, 1024, 2048)
ROAD_PREFIXES = ("RoadChunk", "RoadStraight", "RoadCurve", "RoadSCurve", "RoadStrToCurve", "Road3way")
CATEGORIES = ("conditional_only", "fixed_entry", "no_path", "unresolved")


def position(record):
    """Require exactly one placement and three finite coordinates."""
    data = record.fields.get(b"DATA", [])
    if len(data) != 1 or len(data[0]) != 24:
        return None
    xyz = struct.unpack_from("<3f", data[0])
    return xyz if all(map(math.isfinite, xyz)) else None


def nearest(point, candidates):
    if not candidates:
        return None
    distance, key, label = min((math.dist(point, xyz), key, label)
                               for xyz, key, label in candidates)
    return dict(distance=distance, reference=key, editor_id=label)


def screen(records, examples, refs):
    """Only compare winning references in one verified world group."""
    worlds = {row.key for row in records.values() if row.kind == b"WRLD" and row.edid == "Tamriel"}
    if len(worlds) != 1:
        raise ValueError("expected one winning Tamriel worldspace")
    world = worlds.pop()
    roads = {key for key, row in records.items()
             if row.kind == b"STAT" and row.edid.startswith(ROAD_PREFIXES)}
    markers = {key for key, row in records.items()
               if row.kind == b"STAT" and row.edid == "MapMarker"}
    matches = placements(refs, roads | markers | {row["key"] for row in examples})
    urns = urn_placements(examples, matches)
    pieces, landmarks = [], []
    counts = Counter()
    for key, (base, ref) in matches.items():
        if ref.world != world or ref.top_group != b"WRLD":
            continue
        if base not in roads and base not in markers:
            continue
        point = position(ref)
        if point is None or ref.flags & 0x800 or b"XESP" in ref.fields:
            counts["road_excluded" if base in roads else "marker_excluded"] += 1
        elif base in roads:
            pieces.append((point, key, records[base].edid))
        elif ref.edid:
            landmarks.append((point, key, ref.edid))
        else:
            counts["marker_unnamed"] += 1
    if not pieces:
        raise ValueError("no usable Tamriel road pieces in the selected profile")

    rows = []
    for item in urns["references"]:
        ref = matches[item["key"]][1]
        if ref.top_group == b"CELL":
            counts["cell"] += 1
        elif ref.top_group != b"WRLD" or ref.world not in records or records[ref.world].kind != b"WRLD":
            counts["unknown_world"] += 1
        elif ref.world != world:
            counts["other_world"] += 1
        elif item["disabled_or_linked"]:
            counts["gated"] += 1
        elif (point := position(ref)) is None:
            counts["invalid_position"] += 1
        else:
            counts["compared"] += 1
            road = nearest(point, pieces)
            if road["distance"] <= RADII[-1]:
                rows.append(dict(item, road=road, nearest_named_marker=nearest(point, landmarks)))
    rows.sort(key=lambda row: (row["road"]["distance"], row["key"]))
    bands = []
    for radius in RADII:
        # Apply thresholds before rounding. The bands are cumulative.
        group = Counter(row["category"] for row in rows if row["road"]["distance"] <= radius)
        bands.append(dict(radius=radius, total=sum(group.values()),
                          **{k: group[k] for k in CATEGORIES}))
    fields = ("cell", "other_world", "unknown_world", "gated", "invalid_position", "compared",
              "road_excluded", "marker_excluded", "marker_unnamed")
    return dict(world=world, templates=len(examples), placements=len(urns["references"]),
                ruins=urns["ruins"], road_templates=len(roads), road_pieces=len(pieces),
                named_markers=len(landmarks), counts={k: counts[k] for k in fields},
                bands=bands, candidates=rows)


def scan(data_dir, order=None):
    paths = profile(data_dir, order)
    records = winning_records(paths, KINDS | {b"WRLD", b"STAT"})
    examples = loot.analyze(records)["jar_urn_examples"]
    return dict(evidence="installed_static", runtime_order_verified=False,
                order=[path.name for path in paths],
                **screen(records, examples, iter_records(paths, {b"REFR"})))


def show(result):
    print(f"Static only | {len(result['order'])} files | {result['placements']} jar/urn references"
          f" | {result['counts']['compared']} usable in Tamriel | {result['road_pieces']} road pieces")
    print("Radius  Total  Conditional  Fixed  No path  Unknown")
    for row in result["bands"]:
        print(f"{row['radius']:>6} {row['total']:>6} {row['conditional_only']:>12}"
              f" {row['fixed_entry']:>6} {row['no_path']:>8} {row['unresolved']:>8}")
    print("Nearest named marker is a hint only. Distances use 3D object origins in game units.")
    for item in result["candidates"]:
        marker = item["nearest_named_marker"]
        hint = f"{marker['editor_id']} ({marker['distance']:.0f})" if marker else "no named marker"
        print(f"{item['key']}  {item['category']}  road {item['road']['distance']:.1f}  {hint}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("--order", type=Path, help="complete analysis order, one filename per line")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        report = scan(args.data, args.order)
    except (OSError, ValueError) as error:
        parser.error(str(error) if isinstance(error, ValueError) else "unable to read selected profile")
    if args.json:
        print(json.dumps(report, sort_keys=True, indent=2))
    else:
        show(report)
