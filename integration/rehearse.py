"""Play the finished plugins in the simulated game of fake_game.py, without starting Skyrim.

    python -m integration.rehearse probe     what the live probe would write
    python -m integration.rehearse battery   the eight branches, repeated in branch.py
    python -m integration.rehearse tour      a walk through the finished mod

The world is read back from the plugin's own bytes and the scripts come from the stock
compiler. A property that points at the wrong box therefore shows up here as it would in the
game. What only the engine can answer stays open until the live test. Needs the Creation Kit.
"""

import argparse
from fractions import Fraction
import hashlib
from pathlib import Path
import struct
import sys

from integration import esp, live, pex, session
from integration.compile import SOURCES, build_scripts
from integration.fake_game import (Activator, ActorBase, Cell, Container, Door, FakeGame, Form, GlobalVariable, Item,
                                   Message, MiscObject, ObjectReference, Quest, ReferenceAlias, Weapon)
from integration.test_plugins import KINDS


BUILD = Path(__file__).resolve().parents[1] / "build" / "rehearsal"
WEIGHTS = {0x05ACE4: 1, 0x012EB7: 9}  # An iron ingot and an iron sword
# The probe asks for more than there is and makes mistakes on purpose, to see what the game does
OPTIONS = {"probe": dict(clamp=True, careless=("SIProbe.Arithmetic",))}
ANSWERS = {"tour": (7,)}  # Leave the book
SIMPLE = {b"CONT": Container, b"ACTI": Activator, b"DOOR": Door, b"MISC": MiscObject, b"WEAP": Weapon,
          b"GLOB": GlobalVariable, b"CELL": Cell, b"NPC_": ActorBase}


def compiled(names):
    """Our scripts by name, compiled once for each state of the sources."""
    digest = hashlib.sha256()
    for path in sorted(SOURCES.glob("*.psc")):
        digest.update(path.name.encode() + b"\0" + path.read_bytes() + b"\0")
    folder = BUILD / digest.hexdigest()[:16]
    missing = [name for name in names if not (folder / f"{name}.pex").is_file()]
    if missing:
        build_scripts(missing, folder)
    return {name: pex.read((folder / f"{name}.pex").read_bytes()) for name in names}


class World:
    """Fills a simulated game with what plugin files contain. forms finds an object by file and number."""

    def __init__(self, plugins, scripts, **options):
        """plugins are the bytes of each file by name, in load order."""
        self.game = FakeGame(scripts.values(), **options)
        self.game.add(GlobalVariable("Survival_PlayerHasBeenPrompted"), 0x8DF, "ccqdrsse001-survivalmode.esl")
        self.forms = {("skyrim.esm", thing.id): thing for thing in self.game.forms.values()}
        self.files = {name.lower(): esp.load(data) for name, data in plugins.items()}
        # A property can point at any object and its script, so each step finishes before the next
        for step in (self._create, self._furnish, self._attach, self._fill):
            for name, contents in self.files.items():
                self.masters = [*(master.lower() for master in contents.masters), name]
                for record in contents.records:
                    step(record)
        self.game.new_game()

    def key(self, raw):
        """A raw ID of the file being read as (file, number)."""
        return self.masters[min(raw >> 24, len(self.masters) - 1)], raw & 0xFFFFFF

    def form(self, raw, kind=None):
        """The object behind a raw ID. Forms of the stock game appear when something names them.
        kind is what the use of a stock form tells about it."""
        file, number = key = self.key(raw)
        if key not in self.forms:
            if file != "skyrim.esm":
                raise ValueError(f"{file} has no form {number:06X}")
            kind = kind or SIMPLE.get(KINDS.get(number), Form)
            self.forms[key] = self.game.add(kind(f"stock {number:06X}"), number, file)
            self.forms[key].weight = WEIGHTS.get(number)
        return self.forms[key]

    def _create(self, record):
        file, number = key = self.key(record.id)
        if key in self.forms:  # A changed form of the stock game
            if isinstance(self.forms[key], Item):
                self.forms[key].weight = struct.unpack_from("<f", record.first(b"DATA"), 4)[0]
            return
        name = (record.first(b"EDID") or b"\0")[:-1].decode() or f"{record.kind.decode()} {number:06X}"
        if record.kind == b"QUST":
            flags = struct.unpack_from("<H", record.first(b"DNAM"))[0]
            thing = Quest(name, bool(flags & 1), bool(flags & esp.ONCE))
        elif record.kind == b"MESG":
            thing = Message(name, record.first(b"DESC")[:-1].decode("cp1252"),
                            [data[:-1].decode("cp1252") for tag, data in record.fields if tag == b"ITXT"],
                            bool(struct.unpack("<I", record.first(b"DNAM"))[0] & 1))
        elif record.kind == b"REFR":
            thing = ObjectReference(name)
        else:
            thing = SIMPLE.get(record.kind, Form)(name)
        self.forms[key] = self.game.add(thing, number, file)

    def _furnish(self, record):
        """Give placed objects what they stand for and where they are, and quests their aliases."""
        thing = self.form(record.id)
        if record.kind == b"REFR":
            thing.base = self.form(struct.unpack("<I", record.first(b"NAME"))[0],
                                   Door if record.first(b"XTEL") else None)
            thing.cell = self.form(dict(record.groups)[esp.CELL])
            thing.position = struct.unpack_from("<3f", record.first(b"DATA"))
            thing.disabled = bool(record.flags & esp.DISABLED_FLAG)
            thing.locked = record.first(b"XLOC") is not None
            if record.first(b"XTEL"):
                there, *at = struct.unpack_from("<I3f", record.first(b"XTEL"))
                thing.leads_to = self.form(there), tuple(at)
        elif record.kind == b"QUST":
            number = None
            for tag, data in record.fields:
                if tag == b"ALST":
                    number = struct.unpack("<I", data)[0]
                elif tag == b"ALFR":
                    held = self.form(struct.unpack("<I", data)[0])
                    alias = ReferenceAlias(f"{thing.name} alias {number}", thing, held)
                    self.forms[(*self.key(record.id), number)] = self.game.add(alias)

    def _scripts(self, record):
        """Yields (object, script). Scripts of a base object belong to each of its placed copies."""
        payload = record.first(b"VMAD")
        if payload is None:
            return
        found, thing = esp.read_scripts(record.kind, payload), self.form(record.id)
        if record.kind in (b"ACTI", b"CONT", b"DOOR"):
            owners = [row for row in self.forms.values() if isinstance(row, ObjectReference) and row.base is thing]
        else:
            owners = [thing]
        yield from ((owner, row) for owner in owners for row in found.scripts)
        for alias, rows in found.aliases:
            yield from ((self.value(alias), row) for row in rows)

    def _attach(self, record):
        for owner, row in self._scripts(record):
            self.game.attach(owner, row.name)

    def _fill(self, record):
        for owner, row in self._scripts(record):
            self.game.fill(owner, row.name, **{name: self.value(item) for name, item in row.properties.items()})

    def value(self, item):
        if isinstance(item, list):
            return [self.value(row) for row in item]
        if isinstance(item, esp.AliasOf):
            return self.forms[(*self.key(item.quest), item.number)]
        return self.form(item) if isinstance(item, esp.Form) else item


def world(files, scripts, **options):
    """A running game from {path below Data: bytes}, as the test builders return it."""
    return World({path: data for path, data in files.items() if path.lower().endswith(".esp")}, scripts, **options)


def finish(game, seconds=100_000):
    """Let real time pass until a script quits the game. The player's death loads the last save.

    Returns every line of each closed log, by its lower-case name, through all lives.
    """
    logs = {}
    while True:
        while not game.over:
            if game.clocks["real"] > seconds:
                raise ValueError(f"still running after {seconds} seconds")
            if not game.turn():
                game.pass_time()
        for title, lines in game.closed_logs:
            logs.setdefault(title, []).extend(lines)
        if not game.dead:
            return logs
        game = game.revive()


def play(name, **options):
    """Run a live test with the simulated game in place of Skyrim. Returns its exit code and its log."""
    test, logs = live.TESTS[name], []
    scripts = compiled(test.scripts)

    def run(spec):
        game = world(spec.files, scripts, **{**OPTIONS.get(name, {}), **options}).game
        game.player.values["carryweight"] = 300.0
        game.choices.extend(ANSWERS.get(name, ()))
        lines = finish(game).get(spec.log.lower(), [])
        logs.append("\n".join(lines))
        done = bool(lines) and spec.sentinel in lines[-1].lower()
        return session.Result(spec.name, Path("simulated"), "finished" if done else "ended early", lines=lines)

    return live.play(name, run, lambda test: test.files(scripts)), logs[0]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("test", choices=live.TESTS)
    parser.add_argument("--seed", type=int, help="let scripts take turns at random, repeatably")
    parser.add_argument("--pace", type=Fraction, default=0, metavar="SECONDS",
                        help="time that passes twice in every call to the engine, for example 1/60")
    args = parser.parse_args()
    try:
        return play(args.test, seed=args.seed, pace=args.pace)[0]
    except ValueError as error:
        parser.error(str(error))


if __name__ == "__main__":
    sys.exit(main())
