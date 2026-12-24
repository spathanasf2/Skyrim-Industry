"""Preserve a private, verified starting point for the two Riverwood trials."""

import argparse
from pathlib import Path
import sys
import tempfile

import c2_pair
from c2_save import check_pair, compare_entries, loose_item
from c2_watch import DAGGER, summary
from records import profile
from riverwood_results import _read, _select


ROOT = Path(__file__).resolve().parent
PRIVATE = ROOT / ".local" / "Riverwood"
SLOTS = ("Save5", "Autosave2")


def _files(directory):
    selected = [_select(directory, slot, "entry") for slot in SLOTS]
    check_pair(*(path for path, _ in selected))
    return selected


def preserve(directory, order, capture):
    """Copy only the baseline and entry, never overwrite an earlier private copy."""
    target = PRIVATE / "SI_C2"
    if target.resolve() != target or target.is_symlink() or directory.resolve() == target:
        raise ValueError("expected separate, unlinked input and private folders")
    selected = _files(directory)
    placement = loose_item(order, "0005ABE7", DAGGER)
    start, entry = [_read(path, order, placement) for path, _ in selected]
    if (start["plugin_groups"] != entry["plugin_groups"] or start["level"] != entry["level"]
            or not 48 <= (entry["game_days"] - start["game_days"]) * 24 < 49):
        raise ValueError("expected the original 48-hour entry and its purchase baseline")
    observation = c2_pair._observation(dict(slot=SLOTS[1], **summary(start, entry)), SLOTS[0], 48)
    if (observation["current"] != 0 or observation["root"] != 0
            or c2_pair._read(capture, "watch", SLOTS[0], 48, 1) != [observation]):
        raise ValueError("the original entry capture or loose dagger does not match")
    for row in compare_entries(start, entry).values():
        if not row or not row["before"] or any(row[k] for k in ("changed", "only_before", "only_after")):
            raise ValueError("expected stable decoded inventories before this replay")

    def verify(folder):
        copies = _files(folder)
        if any(dst.name != src.name or dst.samefile(src) or dst.read_bytes() != src.read_bytes()
               for (dst, _), (src, _) in zip(copies, selected)):
            raise ValueError("private checkpoint does not match the source")
        if selected != _files(directory):
            raise ValueError("source changed while preserving the entry")

    if target.exists():
        verify(target)
        return "Existing private checkpoints verified"
    PRIVATE.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=PRIVATE) as scratch:
        staged = Path(scratch) / "SI_C2"
        staged.mkdir()
        for path, _ in selected:
            with (staged / path.name).open("xb") as output:
                output.write(path.read_bytes())
        verify(staged)
        staged.rename(target)
    verify(target)
    return "Preserved two verified private checkpoints"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="original isolated SI_C2 directory")
    parser.add_argument("data", type=Path)
    parser.add_argument("capture", type=Path, help="original 48-hour single-entry watch log")
    args = parser.parse_args()
    sys.path.insert(0, str(ROOT / ".local" / "C2" / "deps"))
    try:
        print(preserve(args.directory, profile(args.data), args.capture))
    except (OSError, ValueError, RuntimeError):
        parser.error("check the original isolated slots, profile, entry capture and private copy")
