"""Put the finished mod into the installed Skyrim, or take it out again.

    python -m integration.install             build the mod, add its files and switch it on
    python -m integration.install --package build/branch/SkyrimIndustry.zip    use a package that is there
    python -m integration.install --rare      with enchanted gear made rare (docs/RARE.md). --no-rare takes that out
    python -m integration.install --heavy     with coin that weighs (docs/BRANCH.md). --no-heavy takes that out
    python -m integration.install --remove    take all of that out again
    python -m integration.install --status    say what is installed

Only the plugin, its start list, the pictures on its signs and the compiled scripts go into the Data
folder. Rare gear and the weight of coin are plugins of their own. They come only if asked for, and then stay
through updates. A record with the checksum of every added file lies in .local/installed.json. A file of the
same name but with other bytes, which the record does not know, belongs to somebody else, and then the
command stops before it changes anything. A plugin that is on already keeps its place in the list. Saves
are never touched, and a version that would take something out of the saves of the installed one is
refused.
With --heavy every coin weighs 0.01 from the next load of any save on. Nobody's gold is moved. Whoever carries
more than three times their limit has to drop some of it before they can walk away.
A test session takes the mod out for as long as it lasts and puts it back.
"""

import argparse
import json
from pathlib import Path
import sys
import time
import zipfile

from integration import branch_plugin, rare, session
from integration.build_counter import installed_game


SOURCES = "Source/"  # Scripts as text. The game does not read them, and the compiler would take them for stock ones


def contents(package):
    """What a package of the mod puts into Data, by path. Raises ValueError if it is not one."""
    with zipfile.ZipFile(package) as archive:
        files = {name: archive.read(name) for name in archive.namelist()
                 if not name.startswith(SOURCES) and not name.endswith("/")}  # Some packers store folders, too
    if branch_plugin.NAME not in files:
        raise ValueError(f"{Path(package).name} is not a package of the mod, because {branch_plugin.NAME} does not lie"
                         " at its top. Nothing was changed")
    return files


def _ready(places):
    """Raise ValueError if an unfinished test, the game or its editor is using the files, or the list cannot change."""
    if (places.private / session.JOURNAL).exists():
        raise ValueError(f"a test session is not finished. Wait for it or run {session.RECOVER}")
    if busy := session._running(session.GAME, session.LAUNCHER, session.EDITOR):
        raise ValueError(f"close {busy[0]} first")
    session._need_swappable(places.lists / "Plugins.txt")


def _sweep(places, names):
    """Delete copies that an interruption left half written beside their files."""
    for path in (*(places.game / "Data" / name for name in names), places.lists / "Plugins.txt",
                 session._record_path(places)):
        if session._beside(path).exists():
            session._delete(session._beside(path))


def _states(places, known):
    """{path: "missing", "changed", "half updated" or "ours"} for every file in a record."""
    return {name: session._state(session._content(places.game / "Data" / name), sums)
            for name, sums in known["files"].items()}


def check_saves(files, places):
    """Raise ValueError if the saves of the installed version would lose something with these files."""
    from integration import releases  # Imports this module, so not at the top

    states = _states(places, session.record(places) or {"files": {}})
    there = {name: session._content(places.game / "Data" / name) for name, state in states.items()
             if state in ("ours", "half updated")}
    if branch_plugin.NAME in there:
        lost = releases.refused(releases.compare(releases.Release(there), releases.Release(files)))
        if lost:
            raise ValueError("saves made with the installed version would suffer, so nothing was changed. To go back to"
                             " an older version on purpose, use --remove first\n  " + "\n  ".join(map(" ".join, lost)))


def install(files, places):
    """Add or update these files, {path below Data: bytes}, and switch their plugins on.

    A repeat after an interruption finishes the work, and so does remove().
    """
    with session._alone(places):
        _ready(places)
        data, listed = places.game / "Data", places.lists / "Plugins.txt"
        old = session.record(places) or {"files": {}, "folders": []}
        spelled = {name.casefold(): name for name in old["files"]}  # To Windows, other letter case is the same file
        files = {spelled.get(name.casefold(), name): content for name, content in files.items()}
        names = dict.fromkeys((*old["files"], *files))
        strange = [name for name in names if (there := session._content(data / name)) != files.get(name)
                   and session._state(there, old["files"].get(name, [])) == "changed"]
        if strange:
            raise ValueError(f"not from this command: {', '.join(strange)} in the Data folder. Nothing was changed")
        for name in names:
            session._need_swappable(data / name, text=False)
        _sweep(places, names)
        sums = {name: [session._hash(content)] for name, content in files.items()}
        folders = list(old["folders"])
        for path in (data / name for name in files):
            missing = (parent.relative_to(data).as_posix() for parent in reversed(path.parents)
                       if data in parent.parents and not parent.exists())
            folders += [folder for folder in missing if folder not in folders]
        # Written first: from here on every byte that this may leave behind is known as ours
        both = {name: sums.get(name, []) + old["files"].get(name, []) for name in names}
        new = {"when": time.strftime("%Y-%m-%d %H:%M"), "files": both, "folders": folders}
        session._keep(session._record_path(places), json.dumps(new, indent=1).encode())
        for folder in folders:
            (data / folder).mkdir(exist_ok=True)
        for name, content in files.items():
            if session._content(data / name) != content:
                session._write(data / name, content)
        gone = [name for name in old["files"] if name not in files]
        before = session._content(listed) or b""
        off = [name for name in session._plugins(files) if not session._is_on(before, name)]  # Others keep their place
        after = session._switched_on(before, off, instead_of=session._plugins(gone))
        if after != before:
            session._keep(listed, after)
        for name in gone:
            if (data / name).exists():
                session._delete(data / name)
        new["files"] = sums
        session._keep(session._record_path(places), json.dumps(new, indent=1).encode())


def remove(places):
    """Switch the mod off and take its files out. Returns the names that somebody else has changed since."""
    with session._alone(places):
        _ready(places)
        known = session.record(places)
        if known is None:
            raise ValueError("this command has installed nothing")
        _sweep(places, known["files"])
        data, listed, left = places.game / "Data", places.lists / "Plugins.txt", []
        before = session._content(listed) or b""
        after = session._switched_off(before, session._plugins(known["files"]))
        if after != before:
            session._write(listed, after)
        for name, state in _states(places, known).items():
            if state == "changed":
                left.append(name)
            elif state != "missing":
                session._delete(data / name)
        for folder in reversed(known["folders"]):
            if (data / folder).is_dir() and not any((data / folder).iterdir()):
                session._delete(data / folder)
        session._delete(session._record_path(places))
        return left


def status(places):
    """Lines that say what is installed and whether it is whole."""
    known = session.record(places)
    if known is None:
        return ["The mod is not installed."]
    listed = session._content(places.lists / "Plugins.txt") or b""
    states = _states(places, known)
    lines = [f"Installed on {known['when']}: {len(states)} files."]
    if (places.private / session.JOURNAL).exists():
        lines.append(f"A test session is not finished and may have changed this. Wait for it or run {session.RECOVER}")
    lines += [f"  {name} is {state}" for name, state in sorted(states.items()) if state != "ours"]
    lines += [f"  {name} is switched {'on' if session._is_on(listed, name) else 'OFF'}"
              for name in session._plugins(known["files"])]
    return lines


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    what = parser.add_mutually_exclusive_group()
    what.add_argument("--package", type=Path, help="install this zip instead of building a new one")
    what.add_argument("--remove", action="store_true", help="switch the mod off and delete its files")
    what.add_argument("--status", action="store_true", help="only say what is installed")
    parser.add_argument("--rare", action=argparse.BooleanOptionalAction,
                        help="install with or without rare enchanted gear (default: as it is now)")
    parser.add_argument("--heavy", action=argparse.BooleanOptionalAction,
                        help="install with or without the weight of coin (default: as it is now)")
    args = parser.parse_args()
    for name, option in ("rare", args.rare), ("heavy", args.heavy):
        if option is not None and (args.remove or args.status):
            parser.error(f"--{name} and --no-{name} belong to an installation. --remove takes everything out")
    try:
        places = session.installed()
        if args.remove:
            for name in remove(places):
                print(f"{name} has been changed since, so it stays. Move it away before the next test or installation.")
            print("The mod is out of the game. A save made with it still remembers it.")
            return
        if not args.status:
            package = args.package
            if package is None:
                output = Path(__file__).resolve().parents[1] / "build" / "branch"
                package = next(iter(branch_plugin.package(installed_game(), output, branch_plugin.COIN_WEIGHT)))
            files, known = contents(package), session.record(places) or {"files": {}}
            if args.rare or args.rare is None and rare.NAME in known["files"]:
                files |= rare.build(places.game / "Data")
            if args.heavy or args.heavy is None and branch_plugin.HEAVY_COIN in known["files"]:
                files |= branch_plugin.heavy_coin(branch_plugin.gold_coin(places.game / "Data"))
            check_saves(files, places)
            install(files, places)
        print("\n".join(status(places)))
    except OSError as error:
        parser.error(f"{error}. If that stopped the work halfway, repeat the command before anybody plays")
    except (ValueError, zipfile.BadZipFile) as error:
        parser.error(str(error))


if __name__ == "__main__":
    sys.exit(main())
