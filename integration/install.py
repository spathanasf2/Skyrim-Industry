"""Put the finished mod into the installed Skyrim, or take it out again.

    python -m integration.install             build the mod, add its files and switch it on
    python -m integration.install --package build/branch/SkyrimIndustry.zip    use a package that is there
    python -m integration.install --remove    take all of that out again
    python -m integration.install --status    say what is installed

Only the plugin, its start list and the compiled scripts go into the Data folder. The optional
weight of coin stays out. A record with the checksum of every added file lies in
.local/installed.json. A file of the same name that the record does not know belongs to somebody
else, and then the command stops before it changes anything. Saves are never touched.
"""

import argparse
import json
from pathlib import Path
import sys
import time
import zipfile

from integration import branch_plugin, session
from integration.build_counter import installed_game


SOURCES = "Source/"  # Scripts as text. The game does not read them, and the compiler would take them for stock ones
RECORD = "installed.json"
COMMAND = "python -m integration.install"


def contents(package):
    """What a package puts into Data, by path."""
    with zipfile.ZipFile(package) as archive:
        return {name: archive.read(name) for name in archive.namelist() if not name.startswith(SOURCES)}


def record(places):
    """What this command has installed, or None."""
    try:
        return json.loads(_record(places).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None


def _record(places):
    return places.private.with_name(RECORD)


def _plugins(files):
    return tuple(name for name in files if name.lower().endswith((".esp", ".esm", ".esl")))


def _switched_off(data, plugins):
    """The plugin list without these."""
    skip = {name.casefold().encode() for name in plugins}
    return b"".join(line for line in data.splitlines(True) if line.strip().lstrip(b"*").lower() not in skip)


def _ready(places):
    """Raise ValueError if the game, its editor or an unfinished test is using the files."""
    if busy := session._running(session.GAME, session.LAUNCHER, session.EDITOR):
        raise ValueError(f"close {busy[0]} first")
    if (places.private / session.JOURNAL).exists():
        raise ValueError(f"a test session is not finished. Wait for it or run {session.RECOVER}")
    listed = places.lists / "Plugins.txt"
    if listed.is_symlink() or b"\0" in (session._content(listed) or b""):
        raise ValueError("Plugins.txt is a link or not plain text")


def _sweep(places, names):
    """Delete copies that an interruption left half written beside their files."""
    for path in (*(places.game / "Data" / name for name in names), places.lists / "Plugins.txt", _record(places)):
        if session._content(session._beside(path)) is not None:
            session._delete(session._beside(path))


def _state(places, known):
    """{path: "missing", "ours" or "changed"} for every file in a record."""
    states = {}
    for name, sums in known["files"].items():
        data = session._content(places.game / "Data" / name)
        states[name] = "missing" if data is None else "ours" if session._hash(data) in sums else "changed"
    return states


def install(files, places):
    """Add or update these files, {path below Data: bytes}, and switch their plugins on. Returns the record.

    A repeat after an interruption finishes the work, and so does remove().
    """
    _ready(places)
    data, listed = places.game / "Data", places.lists / "Plugins.txt"
    old = record(places) or {"files": {}, "folders": []}
    known = {name.casefold(): sums for name, sums in old["files"].items()}
    for name in {*files, *old["files"]}:
        there = session._content(data / name)
        if there is not None and session._hash(there) not in known.get(name.casefold(), []):
            raise ValueError(f"{name} in the Data folder is not from this command. Nothing was changed")
    _sweep(places, {*files, *old["files"]})
    sums = {name: [session._hash(content)] for name, content in files.items()}
    folders = list(old["folders"])
    for path in (data / name for name in files):
        folders += [folder for folder in (parent.relative_to(data).as_posix() for parent in reversed(path.parents)
                                          if data in parent.parents and not parent.exists()) if folder not in folders]
    # Written first: from here on every byte that this may leave behind is known as ours
    both = {name: sums.get(name, []) + old["files"].get(name, []) for name in {**old["files"], **sums}}
    new = {"when": time.strftime("%Y-%m-%d %H:%M"), "files": both, "folders": folders}
    session._keep(_record(places), json.dumps(new, indent=1).encode())
    for folder in folders:
        (data / folder).mkdir(exist_ok=True)
    for name, content in files.items():
        if session._content(data / name) != content:
            session._write(data / name, content)
    before = session._content(listed) or b""
    after = session._switched_on(_switched_off(before, _plugins(old["files"])), _plugins(files))
    if after != before:
        session._keep(listed, after)
    for name in old["files"].keys() - files.keys():
        if session._content(data / name) is not None:
            session._delete(data / name)
    new["files"] = sums
    session._keep(_record(places), json.dumps(new, indent=1).encode())
    return new


def remove(places):
    """Switch the mod off and take its files out. Returns the names that somebody else has changed since."""
    _ready(places)
    known = record(places)
    if known is None:
        raise ValueError("this command has installed nothing")
    _sweep(places, known["files"])
    data, listed, left = places.game / "Data", places.lists / "Plugins.txt", []
    before = session._content(listed)
    if before is not None and (after := _switched_off(before, _plugins(known["files"]))) != before:
        session._write(listed, after)
    for name, state in _state(places, known).items():
        if state == "ours":
            session._delete(data / name)
        elif state == "changed":
            left.append(name)
    for folder in reversed(known["folders"]):
        if (data / folder).is_dir() and not any((data / folder).iterdir()):
            session._delete(data / folder)
    session._delete(_record(places))
    return left


def status(places):
    """Lines that say what is installed and whether it is whole."""
    known = record(places)
    if known is None:
        return ["The mod is not installed."]
    listed = session._content(places.lists / "Plugins.txt") or b""
    on = {line.strip().lower() for line in listed.splitlines()}
    states = _state(places, known)
    lines = [f"Installed on {known['when']}: {len(states)} files."]
    lines += [f"  {name} is {state}" for name, state in sorted(states.items()) if state != "ours"]
    lines += [f"  {name} is switched {'on' if b'*' + name.lower().encode() in on else 'OFF'}"
              for name in _plugins(known["files"])]
    return lines


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    what = parser.add_mutually_exclusive_group()
    what.add_argument("--package", type=Path, help="install this zip instead of building a new one")
    what.add_argument("--remove", action="store_true", help="switch the mod off and delete its files")
    what.add_argument("--status", action="store_true", help="only say what is installed")
    args = parser.parse_args()
    try:
        places = session.installed()
        if args.remove:
            for name in remove(places):
                print(f"{name} has been changed since, so it stays.")
            print("The mod is out of the game. A save made with it still remembers it.")
            return
        if not args.status:
            package = args.package
            if package is None:
                output = Path(__file__).resolve().parents[1] / "build" / "branch"
                package = next(iter(branch_plugin.package(installed_game(), output, branch_plugin.COIN_WEIGHT)))
            install(contents(package), places)
        print("\n".join(status(places)))
    except (OSError, ValueError, zipfile.BadZipFile) as error:
        parser.error(str(error))


if __name__ == "__main__":
    sys.exit(main())
