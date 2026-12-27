"""What happens to the saves of an earlier release when a new one takes its place?

    python -B -m integration.releases                  compare build/branch with every release that is kept
    python -B -m integration.releases old.zip new.zip  compare two packages
    python -B -m integration.releases --record         add the numbers of a new release to tests/fixtures/released.json

A save knows our records by number, and what our scripts remember by name. The game lays that over the new files and
drops the rest without a word. Each difference is one of these:

lost    An old save loses something for good. Never release this.
step    An old save keeps an old value or place, or throws one away. SIBranch.Migrate() has to follow, or whatever is
        new needs a new name.
note    Harmless, or it only concerns new games.

The rules were read in SkyrimSE.exe 1.7.104 and tried in the running game. takeover.py plays old saves with new files.
"""

import argparse
import json
from pathlib import Path
import struct
import sys
from zipfile import BadZipFile

from integration import esp, pex
from integration.branch_plugin import COPIED, IDS, NAME
from integration.build_counter import installed_game
from integration.install import contents
from integration.session import PRIVATE


ROOT = Path(__file__).resolve().parents[1]
KEPT = PRIVATE.parent / "releases"  # A folder for each. Outside the repository, because the bank copied a stock room
WAITING = ROOT / "build" / "releases"  # The same for one that is not out yet, but has to be taken over already
BUILT = ROOT / "build" / "branch" / "SkyrimIndustry.zip"
NUMBERS = ROOT / "tests" / "fixtures" / "released.json"
LOST, STEP, NOTE = "lost", "step", "note"
# Thrown away on purpose. prepaid only told for one morning whether the wages had been paid ahead
GIVEN_UP = ("SIBranch.prepaid",)
# What SIHouse.psc gives another value in an old save, because the bank has moved. SIKept.psc fetches what has moved
BROUGHT = ("siwatch.bank", "siwatch.bankdoor", "siwatch.gate", "sitalk.bank")
FIXED = (b"STAT", b"SCOL", b"TREE", b"FLOR", b"FURN")  # No script can move a reference of these
SHOWS_ON_MAP = b"XMRK"  # A field of a place on the compass


class Release:
    """What a save can refer to in one release. files are those of a package, {path below Data: bytes}."""

    def __init__(self, files):
        found = esp.load(files[NAME])
        self.files = *(name.lower() for name in found.masters), NAME.lower()
        self.records = {row.id & 0xFFFFFF: row for row in found.records if row.id >> 24 == len(found.masters)}
        scripts = [pex.read(data) for path, data in files.items() if path.lower().endswith(".pex")]
        self.scripts = {script.name.lower(): script for script in scripts}

    def meaning(self, value):
        """The value of a script property, with (file, number) for a form, whatever the order of the masters is."""
        if isinstance(value, list):
            return [self.meaning(item) for item in value]
        if isinstance(value, esp.AliasOf):
            return self.meaning(esp.Form(value.quest)), value.number
        return (self.files[value >> 24], value & 0xFFFFFF) if isinstance(value, esp.Form) else value

    def attached(self, record):
        """The scripts on a record: {(number of the alias or None, name): {property: value}}."""
        payload = record.first(b"VMAD")
        found = esp.read_scripts(record.kind, payload) if payload else esp.Attachment()
        rows = [(None, script) for script in found.scripts]
        rows += [(alias.number, script) for alias, scripts in found.aliases for script in scripts]
        return {(place, script.name.lower()): {name.lower(): self.meaning(value) for name, value in
                                               script.properties.items()} for place, script in rows}

    def carried(self, record):
        """The keys of attached(). What stands somewhere has the scripts of its base as well."""
        file, number = self.meaning(esp.Form(record.number(b"NAME") if record.kind in esp.PLACED else 0))
        base = self.records.get(number) if file == self.files[-1] else None
        return self.attached(record).keys() | (self.attached(base).keys() if base else set())

    def remembered(self):
        """The numbers of all references that a script property names. A save keeps their place."""
        values = [value for row in self.records.values() for given in self.attached(row).values()
                  for value in given.values()]
        items = [item for value in values for item in (value if isinstance(value, list) else [value])]
        return {item[1] for item in items if isinstance(item, tuple) and item[0] == self.files[-1]}


    def fetched(self):
        """The numbers of everything that SIKept.psc brings to its place in an old save."""
        return {given["thing"][1] for row in self.records.values()
                for (_, script), given in self.attached(row).items() if script == "sikept"}


def entries(record, tag, value):
    """{number: bytes} of the numbered parts of a quest. Each begins with tag, and value is one of its fields."""
    found, number = {}, None
    for name, payload in record.fields:
        if name == tag:
            number = int.from_bytes(payload, "little")
            found[number] = b""
        elif name == value and number is not None:
            found[number] = payload
    return found


def _reference(old, new, was, now, what, remembered):
    if (was.flags ^ now.flags) & esp.PERSISTENT_FLAG:
        yield LOST, what, "is persistent in only one of the two"
    before, after = (struct.unpack("<6f", row.first(b"DATA")) for row in (was, now))
    rooms = [release.meaning(esp.Form(row.groups[-1][1])) for release, row in ((old, was), (new, now))]
    if rooms[0] != rooms[1] or max(abs(a - b) for a, b in zip(before, after)) > 0.01:
        base = old.records.get(was.number(b"NAME") & 0xFFFFFF)
        if was.id & 0xFFFFFF in new.fetched():
            yield NOTE, what, "has moved, and SIKept fetches it in old saves"
        elif was.first(SHOWS_ON_MAP) is not None:  # Stock quests borrow such places, and then a save keeps them
            yield STEP, what, "has moved, but not where a quest of the stock game holds it. It needs SetPosition"
        elif not remembered or was.kind == b"ACHR":
            yield NOTE, what, "has moved"
        elif base and base.kind not in FIXED:
            yield STEP, what, "has moved. In old saves it needs SetPosition and SetAngle"
        else:
            yield STEP, what, "has moved, but no script can move it in old saves. Use a new number and a new property"
    if old.meaning(esp.Form(was.number(b"NAME"))) != new.meaning(esp.Form(now.number(b"NAME"))):
        yield NOTE, what, "shows something else"


def _quest(old, new, was, now, what):
    """A quest that runs already never looks at its aliases in the plugin again."""
    before, after = ({number: release.meaning(esp.Form.from_bytes(form, "little")) for number, form in
                      entries(row, b"ALST", b"ALFR").items()} for release, row in ((old, was), (new, now)))
    for number in before.keys() | after.keys():
        if number not in after:
            yield LOST, what, f"has lost alias {number}"
        elif number not in before:
            yield STEP, what, f"has a new alias {number}, which stays empty in old saves"
        elif before[number] != after[number]:
            yield STEP, what, f"has somebody else in alias {number}, but not in old saves"
    for number in entries(was, b"QOBJ", b"").keys() - entries(now, b"QOBJ", b"").keys():
        yield LOST, what, f"has lost objective {number}"


def _records(old, new):
    remembered = old.remembered()
    for number, was in old.records.items():
        what, now = f"{was.kind.decode()} {number:X} {was.name}".rstrip(), new.records.get(number)
        if now is None or now.kind != was.kind:
            scenery = was.kind == b"REFR" and not was.flags & esp.PERSISTENT_FLAG
            yield NOTE if scenery else LOST, what, "is gone" if now is None else f"is a {now.kind.decode()} now"
            continue
        if was.kind in (b"REFR", b"ACHR"):
            yield from _reference(old, new, was, now, what, number in remembered)
        elif was.kind == b"QUST":
            yield from _quest(old, new, was, now, what)
        elif was.kind == b"MESG" and [data for tag, data in was.fields if tag == b"ITXT"] != [
                data for tag, data in now.fields if tag == b"ITXT"]:
            yield STEP, what, "has other buttons, but an old script that waits in a save counts the old ones"
        for _, script in old.carried(was) - new.carried(now):
            yield LOST, what, f"no longer has the script {script}"
        before, after = old.attached(was), new.attached(now)
        for key in before.keys() & after.keys():
            for name, value in after[key].items():
                if before[key].get(name, value) != value:
                    own = key[1] == "sifabric" and name[0] in "ms"  # Of the land of a new game. An old save keeps its own
                    brought = f"{key[1]}.{name}" in BROUGHT and "sihouse" in new.scripts
                    yield (NOTE if own or brought else STEP), what, f"gives {key[1]}.{name} another value, but " + (
                        "SIHouse does so in old saves" if brought else "not in old saves")
    for number in new.records.keys() - old.records.keys():
        yield NOTE, f"{new.records[number].kind.decode()} {number:X} {new.records[number].name}".rstrip(), "is new"


def _scripts(old, new):
    for key, was in old.scripts.items():
        now = new.scripts.get(key)
        if now is None or now.parent.lower() != was.parent.lower():
            yield LOST, was.name, "is gone" if now is None else f"extends {now.parent} instead of {was.parent}"
            continue
        for name, row in was.variables.items():
            what, after = f"{was.name}.{row.name}", now.variables.get(name)
            if after is None and not name.startswith("::"):  # Those of properties begin like that and follow below
                yield STEP, what, "is gone, and its value is thrown away"
            elif after and after.type.lower() != row.type.lower():
                yield LOST, what, f"is of the type {after.type} instead of {row.type}"
        for name, row in was.properties.items():
            after = now.properties.get(name)
            if after is None or (after.type.lower(), bool(after.variable)) != (row.type.lower(), bool(row.variable)):
                yield LOST, f"{was.name}.{row.name}", "is gone" if after is None else "is another sort of property"
        for name in now.variables.keys() - was.variables.keys():
            yield NOTE, f"{was.name}.{now.variables[name].name}", "is new"
        for state, functions in was.states.items():
            if state not in now.states:
                yield LOST, was.name, f"has lost the state {state}"
            for name, row in functions.items() if state in now.states else ():
                after = now.states[state].get(name)
                if after is None and not name.startswith("on"):
                    yield LOST, f"{was.name}.{row.name}", "is gone"
                elif after and _takes(after) != _takes(row):
                    yield LOST, f"{was.name}.{row.name}", "takes or returns something else"


def _takes(function):
    """What a call needs to know. A function that waits in a save goes on with its old code and calls the new ones."""
    return [kind.lower() for _, kind in function.params], function.result.lower()


def compare(old, new):
    """Every difference between two Releases as (lost, step or note, what it is about, what has changed)."""
    return sorted((*_records(old, new), *_scripts(old, new)), key=lambda row: ((LOST, STEP, NOTE).index(row[0]), row))


def refused(differences):
    """Those that must not go out: something is lost, or needs a step that nobody has thought of."""
    return [row for row in differences if row[0] != NOTE and row[1] not in GIVEN_UP]


# Numbers

def numbers(builder):
    """{number: name} of everything in the finished mod that a save can refer to by number.

    builder comes from assembly.assemble(). An answer has the name of its topic, and an alias counts by its quest. The
    copied pieces of the building are left out, because their numbers follow from those of the game.
    """
    plugin = builder.plugin
    names = {raw: row.name for raw, row in plugin.records.items() if row.name}
    names |= {builder.raw(name): name for name in (*IDS, *builder.plan)}
    names |= {answer.id: names[topic] for topic, answers in plugin.answers.items() for answer in answers}
    own = {raw & 0xFFFFFF: name for raw, name in names.items() if raw >> 24 == len(plugin.masters)}
    found = {f"{number:X}": name for number, name in sorted(own.items()) if number < COPIED}
    for row in plugin.records.values():
        for number, name in entries(row, b"ALST", b"ALID").items():
            found[f"{row.name}, alias {number}"] = name[:-1].decode("ascii")
    return found


def record(now, path=NUMBERS):
    """Add the numbers of a new release to the list of all that were ever given out. Returns how many are new."""
    was = json.loads(path.read_text(encoding="utf-8"))
    moved = [f"{number} was {name} and is {now.get(number, 'nothing')} now"
             for number, name in was.items() if now.get(number) != name]
    if moved:
        raise ValueError("numbers of an earlier release have changed:\n  " + "\n  ".join(moved)
                         + f"\nIf only the name is another one, change it in {path.name} first")
    lines = [""]
    for number, name in now.items():
        pair = f' "{number}": "{name}",'
        lines += [""] if len(lines[-1] + pair) > 118 else []
        lines[-1] += pair
    path.write_text("{\n" + "\n".join(lines)[:-1] + "\n}\n", encoding="utf-8", newline="\n")
    return len(now) - len(was)


def packages():
    """The package of every earlier release, by the name of its folder."""
    return {path.parent.name: path for folder in (WAITING, KEPT) for path in sorted(folder.glob(f"*/{BUILT.name}"))}


def fresh(package):
    """The same path, unless one of the sources is newer than this package. Then it is not the mod of today."""
    sources = [path for pattern in ("*.py", "integration/*.py", "integration/*.json", "integration/scripts/*.psc")
               for path in ROOT.glob(pattern)]
    latest = max(sources, key=lambda path: path.stat().st_mtime)
    if package.stat().st_mtime < latest.stat().st_mtime:
        raise ValueError(f"{package.name} is older than {latest.name}. Run python -m integration.branch_plugin first")
    return package


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("packages", nargs="*", type=Path, help="an old and a new zip")
    parser.add_argument("--notes", action="store_true", help="show the harmless differences too")
    parser.add_argument("--record", action="store_true", help="add the numbers of this build to released.json")
    args = parser.parse_args()
    if len(args.packages) not in (0, 2) or args.record and args.packages:
        parser.error("name an old and a new package, or none")
    try:
        if args.record:
            from integration import assembly  # Slow, and not needed for a comparison

            print(f"{record(numbers(assembly.assemble(installed_game() / 'Data')))} new numbers in {NUMBERS.name}")
            return 0
        old = args.packages[:1] or list(packages().values())
        if not old:
            raise ValueError("no earlier release is kept")
        new, bad = Release(contents(args.packages[1] if args.packages else fresh(BUILT))), []
        for package in old:
            found = compare(Release(contents(package)), new)
            bad += refused(found)
            print(f"{package.parent.name}: " + ", ".join(
                f"{sum(row[0] == verdict for row in found)} {verdict}" for verdict in (LOST, STEP, NOTE)))
            for verdict, what, change in found:
                if verdict != NOTE or args.notes:
                    print(f"  {verdict} {what} {change}{', on purpose' * (what in GIVEN_UP)}")
        return int(bool(bad))
    except (OSError, ValueError, BadZipFile) as error:
        parser.error(str(error))


if __name__ == "__main__":
    sys.exit(main())
