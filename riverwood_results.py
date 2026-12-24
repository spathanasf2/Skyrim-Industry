"""Read-only comparison of a shared 48-hour Riverwood entry and two manual endpoints.

Run privately after both sessions have exited, from the project root in PowerShell.
Use the actual slots from your notes. For a purchase use SI_C2,
SI_RiverwoodControl and SI_RiverwoodHold respectively.

python -B riverwood_results.py $dataDir $entryDir Autosave2 $controlDir Save8 $holdDir Save9 --since Save5

For the sale use SI_RiverwoodSaleEntry, SI_RiverwoodSaleControl and
SI_RiverwoodSaleHold with --sale --since Save4. The sale entry can be
Autosave1 through Autosave3 or a fresh manual save.

Only purchases can omit --since and supply the age by hand. Each endpoint must follow the
entry by less than one game hour. Exit 0 means a complete comparison, 1 means
incomplete or confounded evidence, and 2 means invalid inputs. Keep results private.
"""

import argparse
from itertools import combinations
import json
from pathlib import Path
import re
import stat
import sys

from c2_save import (_adjustments, adjustment_net, check_pair, compare_entries, compare_placement,
                     elapsed_hours, inspect_save, loose_item, saved_differences)
from c2_watch import DAGGER, SHOP
from records import CORE, profile
from riverwood_plugin import PLUGINS


GOLD = "0000000F"
DIRECTORIES = {"entry": "SI_C2", "control": "SI_RiverwoodControl", "hold": "SI_RiverwoodHold"}
SALE_DIRECTORIES = {"entry": "SI_RiverwoodSaleEntry", "control": "SI_RiverwoodSaleControl",
                    "hold": "SI_RiverwoodSaleHold"}


def _select(directory, slot, role, *, sale=False):
    expected = (SALE_DIRECTORIES if sale else DIRECTORIES)[role]
    if (directory.name != expected or directory.resolve() != directory.absolute()
            or not directory.is_dir() or directory.is_symlink()):
        raise ValueError(f"expected the dedicated {expected} directory")
    matches = [p for p in directory.iterdir() if p.suffix.lower() == ".ess"
               and p.name.lower().startswith(slot.lower() + "_")]
    if len(matches) != 1:
        raise ValueError("expected one file for each selected slot")
    path, = matches
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or path.resolve() != path.absolute():
        raise ValueError("select regular, unlinked test saves")
    return path, (info.st_dev, info.st_ino, info.st_mtime_ns, info.st_size)


def _read(path, order, placement):
    with path.open("rb") as stream:
        row = inspect_save(stream, order, inventory=True, placement=placement, include_groups=True)
    if (not row["same_order"] or len(row["core_slots"]) != len(CORE)
            or row["world"] != SHOP or row["game_days"] is None):
        raise ValueError("expected matching plugin groups, Riverwood Trader and a usable game clock")
    return row


def _stable(entries):
    if entries is None:
        return None
    return not any(entries[key] for key in ("only_before", "only_after", "changed"))


def _validate_interval(start, entry, trade):
    if (start["plugin_groups"] != entry["plugin_groups"] or start["level"] != entry["level"]
            or not 48 <= (entry["game_days"] - start["game_days"]) * 24 < 49):
        raise ValueError(f"expected the {trade} and entry on the same stock profile, 48 to 49 hours apart")
    if not all(_stable(row) for row in compare_entries(start, entry).values()):
        raise ValueError(f"expected unchanged shop inventories between {trade} and entry")


def validate_sale_slot(slot):
    if (not re.fullmatch(r"Autosave[123]|Save[1-9][0-9]*", slot, re.I) or slot.casefold() == "save4"):
        raise ValueError("expected a sale entry autosave or a new manual slot")


def validate_sale_start(start):
    """Require the level-one post-sale signature in a stock _read report."""
    state = start["placed_item"]["state"]
    if (not start["same_order"] or start["world"] != SHOP or start["level"] != 1
            or start["game_days"] is None or not state or state["status"] != "decoded"
            or state["cell"] != SHOP or state["deleted"]):
        raise ValueError("expected the level 1 stock shop with the loose dagger still present")
    # The player has an explicit zero adjustment. Lucan has no dagger row.
    for name, coins, leveled, daggers in (("chest", 747, True, 1), ("purse", 14, True, None),
                                          ("player", 145, False, 0)):
        items = _adjustments(start["inventory_changes"][name])
        if items is None:
            raise ValueError(f"expected an unambiguous decoded {name} inventory")
        gold = items.get(GOLD)
        dagger = items.get(DAGGER, {})
        if (not gold or gold["delta"] != coins or gold["worn"] or gold.get("leveled", False) != leveled
                or dagger.get("delta") != daggers or dagger.get("leveled") or dagger.get("worn")):
            raise ValueError(f"expected Save4 sale adjustments in the {name} inventory")


def validate_sale_entry(start, entry):
    """Require the original sale state through the shared pre-barter entry."""
    validate_sale_start(start)
    validate_sale_start(entry)
    _validate_interval(start, entry, "sale")


def _branch(entry, last, plugin, *, sale=False):
    full, light = entry["plugin_groups"]
    if last["plugin_groups"] != ((*full, plugin.casefold()), light):
        raise ValueError("expected the branch ESP appended to the stock full group only")
    # Gate on the raw clocks before rounding the displayed interval.
    if not 0 < (last["game_days"] - entry["game_days"]) * 24 < 1 or last["level"] != entry["level"]:
        raise ValueError("expected a same-level endpoint within one game hour of the entry")

    entries = compare_entries(entry, last)
    changes = saved_differences(entry, last, DAGGER)
    issues = []
    for name, row in changes.items():
        if row is None:
            issues.append(f"{name}_inventory_unknown")
            continue
        for save in (entry, last):
            items = _adjustments(save["inventory_changes"][name])
            gold = items.get(GOLD)
            if not gold or gold["worn"]:
                row[GOLD] = None  # Never infer a zero purse from an absent gold adjustment.
        if None in row.values():
            issues.append(f"{name}_adjustment_unknown")
        if name != "chest" and not _stable(entries[name]):
            issues.append(f"{name}_entries_changed")

    net = adjustment_net(changes, DAGGER)
    placed = compare_placement(entry, dict(last, adjustment_net=net))
    if placed["nondeleted_change"] is None:
        issues.append("loose_dagger_unknown")
    elif sale and (placed["nondeleted_change"] or placed["previous_state"]["deleted"]):
        issues.append("expected_loose_dagger_to_remain_present")
    elif not sale and (placed["nondeleted_change"] or not placed["previous_state"]["deleted"]):
        issues.append("expected_loose_dagger_to_remain_deleted")
    gold_change = (changes["chest"] or {}).get(GOLD)
    return dict(elapsed_game_hours=elapsed_hours(entry, last), entry_comparison=entries,
                adjustment_differences=changes, adjustment_net=net,
                loose_dagger_change=placed["nondeleted_change"],
                dagger_net_including_placement=placed["item_net_including_placement"],
                chest_gold_stable=None if gold_change is None else gold_change == 0,
                chest_stock_stable=_stable(entries["chest"]), issues=issues)


def _sale_gold(control, hold):
    if control == 0:
        return "no_control_refill"
    if control != 3:
        return "unexpected_control_change"
    if hold == 0:
        return "control_refilled_hold_stable"
    return "hold_refilled" if hold == 3 else "unexpected_hold_change"


def compare(data, entry_dir, entry_slot, control_dir, control_slot, hold_dir, hold_slot, *,
            since=None, sale=False):
    if sale:
        if not since or since.casefold() != "save4":
            raise ValueError("the sale trial requires --since Save4")
        validate_sale_slot(entry_slot)
    elif entry_slot.lower() != "autosave2":
        raise ValueError("expected the preserved Autosave2 entry")
    manual = [control_slot, hold_slot] + ([since] if since is not None else [])
    if not all(re.fullmatch(r"Save[0-9]+", slot, re.I) for slot in manual):
        raise ValueError("use manual slots for endpoints and the trade checkpoint")

    def selection():
        result = {"entry": _select(entry_dir, entry_slot, "entry", sale=sale),
                  "control": _select(control_dir, control_slot, "control", sale=sale),
                  "hold": _select(hold_dir, hold_slot, "hold", sale=sale)}
        if since is not None:
            result["start"] = _select(entry_dir, since, "entry", sale=sale)
        return result

    selected = selection()
    for first, second in combinations(selected.values(), 2):
        check_pair(first[0], second[0])
    try:
        order = profile(data)
        placement = loose_item(order, "0005ABE7", DAGGER)
    except (ValueError, OSError):
        raise ValueError("cannot verify the stock profile and shop-owned dagger") from None
    if {path.name.casefold() for path in order} & {p.casefold() for p in PLUGINS.values()}:
        raise ValueError("the stock order must exclude both trial plugins")
    entry = _read(selected["entry"][0], order, placement)
    age = None
    if since is not None:
        start = _read(selected["start"][0], order, placement)
        if sale:
            validate_sale_entry(start, entry)
        else:
            _validate_interval(start, entry, "purchase")
        age = elapsed_hours(start, entry)
    branches = {}
    for role in ("control", "hold"):
        # The extra filename is an expectation for the ESS table. No ESP is loaded here.
        plugin = PLUGINS[role]
        last = _read(selected[role][0], [*order, Path(plugin)], placement)
        branches[role] = _branch(entry, last, plugin, sale=sale)
    if selected != selection():
        raise ValueError("a selected checkpoint changed during review")

    if any(row["issues"] for row in branches.values()):
        result = "incomplete"
    elif branches["control"]["chest_stock_stable"]:
        result = "no_control_change"
    elif branches["hold"]["chest_stock_stable"]:
        result = "control_changed_hold_stable"
    else:
        result = "both_changed"
    # A merchant can reroll other stock without losing a coin. A stable hold
    # means little if the control never reproduces a loss in the first place.
    control = (branches["control"]["adjustment_differences"]["chest"] or {}).get(GOLD)
    hold = (branches["hold"]["adjustment_differences"]["chest"] or {}).get(GOLD)
    if result == "incomplete":
        gold = "incomplete"
    elif sale:
        gold = _sale_gold(control, hold)
    elif control >= 0:
        gold = "no_control_loss"
    elif hold == 0:
        gold = "control_lost_gold_hold_stable"
    else:
        gold = "hold_lost_gold" if hold < 0 else "hold_gained_gold"
    age_key = "entry_hours_since_sale" if sale else "entry_hours_since_purchase"
    return dict(result=result, gold_result=gold, **{age_key: age}, **branches,
                scope="Chest stability compares decoded saved rows. Matching names do not verify "
                      "plugin activation, effects, shared ancestry or barter. The tracked adjustments "
                      "cannot establish conservation across all holdings.")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("data", type=Path, help="stock Data directory")
    for role in DIRECTORIES:
        parser.add_argument(role + "_dir", type=Path, help=f"{DIRECTORIES[role]} or {SALE_DIRECTORIES[role]}")
        parser.add_argument(role + "_slot")
    parser.add_argument("--sale", action="store_true", help="compare the three-coin sale trial")
    parser.add_argument("--since", metavar="SLOT", help="optional purchase slot or required sale Save4")
    args = parser.parse_args()
    sys.path.insert(0, str(Path(__file__).resolve().parent / ".local/C2/deps"))
    try:
        report = compare(**vars(args))
    except (OSError, RuntimeError, UnicodeError):
        parser.error("cannot read the selected test saves or stock profile")
    except ValueError as error:
        parser.error(str(error))
    print(json.dumps(report, indent=2, sort_keys=True))
    return int(report["result"] == "incomplete")


if __name__ == "__main__":
    raise SystemExit(main())
