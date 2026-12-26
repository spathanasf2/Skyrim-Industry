"""Build SIRare.esp, an optional plugin that makes enchanted gear rare. It needs only Skyrim.esm, and nothing needs it.

    python -B -m integration.rare        writes build/branch/SIRare.zip and installs nothing

Stock chests, shops and pockets hand out enchanted gear through a few dozen leveled lists. rare.json names them by
number, with the rows that lead to nothing else. Where it names no rows, all of them do. Each such row now leads to a
gate, a list of ours with the old goal as its only row. A gate gives nothing in as many percent of all cases as its
dial says. The game asks the dial at every roll, so it can be turned at any time. At 0 every chance is the old one.

rare.json also says how many rows each list has. The build stops if that is no longer so or if another official file has
changed a list. Add new lists at its end, because the order gives the gates their numbers. A list from which somebody is
dressed or a quest takes its reward does not belong there, and a test looks for that. docs/RARE.md is for players.
"""

import argparse
import json
from pathlib import Path
import struct
import zipfile

from integration.build_counter import installed_game
from integration.esp import Plugin, numbers
from records import iter_records, profile


NAME, MASTER = "SIRare.esp", "Skyrim.esm"
PLAN = Path(__file__).with_name("rare.json")
TARGET = Path(__file__).resolve().parents[1] / "build" / "branch" / "SIRare.zip"
DIALS, GATES = 0x800, 0x810  # The first number of each. A save keeps the dials by number
ANY_LEVEL, EACH = 1, 2  # Of a list: all rows up to the player's level count alike, and each piece is a roll of its own
ROW = "HHIHH"  # Level, nothing, form, how many, nothing


def dial(name):
    """What a dial is called in the game's console."""
    return f"SIRare{name.title()}"


def make(plan, lists):
    """The finished Plugin. lists are the winning records of the stock lists by number, as records.py reads them."""
    plugin = Plugin(NAME, (MASTER,), "Skyrim Industry", "Enchanted gear is rare. Optional. " + ", ".join(
        map(dial, plan["dials"])) + " at 0 are the stock game.")
    dials = {name: plugin.add(b"GLOB", DIALS + i, dial(name), [(b"FNAM", b"s"), (b"FLTV", numbers("f", percent))])
             for i, (name, percent) in enumerate(plan["dials"].items())}
    gates = {}
    for number, given in plan["lists"].items():
        record, name = lists.get(int(number, 16)), given["dial"]
        rows = [list(struct.unpack("<" + ROW, row)) for row in record.fields.get(b"LVLO", ())] if record else []
        if len(rows) != given["of"] or record.source != MASTER:
            raise ValueError(f"the game has another list {number} than rare.json, so {NAME} cannot be built")
        for i in given.get("rows", range(len(rows))):
            goal = rows[i][2]
            if (name, goal) not in gates:
                gates[name, goal] = plugin.add(b"LVLI", GATES + len(gates), f"{dial(name)}{goal:06X}", [
                    (b"OBND", bytes(12)), (b"LVLD", numbers("B", plan["dials"][name])),
                    (b"LVLF", numbers("B", ANY_LEVEL | EACH)), (b"LVLG", numbers("I", dials[name])),
                    (b"LLCT", numbers("B", 1)), (b"LVLO", numbers(ROW, 1, 0, goal, 1, 0))])
            rows[i][2] = gates[name, goal]
        plugin.override(record, {b"LVLO": [numbers(ROW, *row) for row in rows]})
    return plugin


def build(data_dir):
    """What the plugin adds to the installed game, {path below Data: bytes}. Takes a few seconds."""
    lists = {int(record.key[-8:], 16): record for record in iter_records(profile(Path(data_dir)), {b"LVLI"})
             if record.key.startswith(MASTER)}  # The last official file wins
    return make(json.loads(PLAN.read_text(encoding="utf-8")), lists).files()


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--game", type=Path, help="Skyrim Special Edition directory, if it is not the registered one")
    parser.add_argument("--output", type=Path, default=TARGET, help="the zip to write (default: %(default)s)")
    args = parser.parse_args()
    try:
        files = build((args.game or installed_game()) / "Data")
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(args.output, "w") as archive:
            for path, data in files.items():
                archive.writestr(zipfile.ZipInfo(path), data, zipfile.ZIP_DEFLATED)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(args.output)
    print("\n".join(f"{len(data):8} {path}" for path, data in files.items()))
    print("Nothing was installed.")


if __name__ == "__main__":
    main()
