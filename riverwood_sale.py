"""Stage the original Riverwood sale, then preserve one verified stock revisit.

Run from the checkout with the game closed. The first command prepares Save 4.
After the visit, substitute the actual shop entry slot in the second command.

python -B riverwood_sale.py $c2Dir $dataDir
python -B riverwood_sale.py $c2Dir $dataDir --visit $waitDir Autosave2

Only the ignored private folder receives copies. No game settings are changed.
"""

import argparse
from pathlib import Path
import sys

from c2_save import check_pair, loose_item
from c2_watch import DAGGER
from records import profile
from riverwood_plugin import PLUGINS
from riverwood_results import (SALE_DIRECTORIES, _read, _select, validate_sale_entry,
                               validate_sale_slot, validate_sale_start)


ROOT = Path(__file__).resolve().parent
PRIVATE = ROOT / ".local" / "RiverwoodSale" / SALE_DIRECTORIES["entry"]


def preserve(directory, order, visit=None):
    """Pin Save 4 before the wait. Refuse any replacement or second shop entry."""
    if (PRIVATE.resolve() != PRIVATE or PRIVATE.is_symlink()
            or directory.resolve() == PRIVATE
            or {p.name.casefold() for p in order} & {p.casefold() for p in PLUGINS.values()}):
        raise ValueError("expected stock game files and an independent private folder")
    placement = loose_item(order, "0005ABE7", DAGGER)
    sources = [(directory, "Save4", False)]
    if visit is not None:
        folder, slot = visit
        validate_sale_slot(slot)
        if folder.resolve() == PRIVATE:
            raise ValueError("select the separate visit profile")
        sources.extend([(folder, "Save4", True), (folder, slot, True)])

    def select():
        return [_select(folder, slot, "entry", sale=sale) for folder, slot, sale in sources]

    selected = select()
    original = selected[0][0]
    start = _read(original, order, placement)
    validate_sale_start(start)
    if visit is not None:
        launch_copy, entry = selected[1][0], selected[2][0]
        pinned = _select(PRIVATE, "Save4", "entry", sale=True)[0]
        for path in (launch_copy, pinned):
            if (path.name != original.name or path.samefile(original)
                    or path.read_bytes() != original.read_bytes()):
                raise ValueError("the starting copies must match the original sale")
        check_pair(original, entry)
        validate_sale_entry(start, _read(entry, order, placement))
        if any(p.name not in (pinned.name, entry.name) for p in PRIVATE.iterdir()):
            raise ValueError("a different revisit is already preserved")

    source = selected[-1][0]
    data = source.read_bytes()
    if select() != selected:
        raise ValueError("source changed during review")
    PRIVATE.mkdir(parents=True, exist_ok=True)
    dest = PRIVATE / source.name
    slot = sources[-1][1]
    if not any(p.name.lower().startswith(slot.lower() + "_") for p in PRIVATE.iterdir()):
        with dest.open("xb") as stream:
            stream.write(data)
    copy = _select(PRIVATE, slot, "entry", sale=True)[0]
    if (copy.name != source.name or copy.samefile(source) or copy.read_bytes() != data
            or select() != selected):
        raise ValueError("private copy does not match its source")
    return "Verified private sale entry" if visit else "Verified private Save 4 sale baseline"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("directory", type=Path, help="original SI_C2 folder")
    parser.add_argument("data", type=Path, help="stock Data folder")
    parser.add_argument("--visit", nargs=2, metavar=("FOLDER", "SLOT"),
                        help="isolated stock revisit and its pre-barter shop slot")
    args = parser.parse_args()
    sys.path.insert(0, str(ROOT / ".local" / "C2" / "deps"))
    visit = (Path(args.visit[0]), args.visit[1]) if args.visit else None
    try:
        print(preserve(args.directory, profile(args.data), visit))
    except (OSError, ValueError, RuntimeError):
        parser.error("check the original sale, separate revisit, slot, profile and private copies")
