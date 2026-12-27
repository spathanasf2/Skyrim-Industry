"""Let Skyrim test itself, with nobody at the keyboard.

    python -m integration.live probe     what the engine really does
    python -m integration.live battery   ten branches on one clock, repeated in branch.py
    python -m integration.live tour      pictures of the finished mod, and what is in its place

The stories (days, errand, heist, takeover, house and so on) live in modules of their own, session_<name>.py.
Each test is one start of the game. The first two save on the way and then let the player die. Skyrim
loads that save by itself, and the test goes on in there. session.py starts and closes the game
and puts every setting back. Ordinary saves are never opened. Logs and pictures stay in
.local/sessions. --judge reads one of these folders once more, without starting the game.
"""

import argparse
from dataclasses import dataclass, field
from importlib import import_module
import json
from pathlib import Path
import sys
import threading

from integration import journal, probe, session, test_plugins, tour
from integration.compile import build_scripts


BUILD = Path(__file__).resolve().parents[1] / "build" / "live"
START = "WhiterunBreezehome"  # A small stock house without people. The scripts leave it at once.
FEW = 6  # Differences of one branch that are printed


def judge_battery(log):
    """Repeat both lives in the model. Returns the number of differences."""
    first, second = journal.lives(journal.rows(log))
    logs = {"without loading": first}
    if second:
        try:
            logs["through the save"] = journal.join(first, second)
        except ValueError as error:
            print(error)
            return 1
    else:
        print("the save was never loaded")
    failures = 0
    for title, log in logs.items():
        problems, seen = journal.replay(log), journal.outside(log)
        lines = seen + [f"{name}: no journal" for name in sorted(set(test_plugins.BRANCHES) - set(problems))]
        count = len(lines) + sum(map(len, problems.values()))
        for name, found in problems.items():
            lines += [f"{name}: {line}" for line in found[:FEW]]
            lines += [f"{name}: and {len(found) - FEW} more"] if len(found) > FEW else []
        days = sum(len(rows) for rows in journal.days(log).values())
        print(f"{title}: {len(problems)} branches, {days} days, {count} differences")
        for line in lines:
            print("  " + line)
        failures += count
    return failures + (second is None)


@dataclass
class Test:
    files: object  # makes the plugin files from the compiled scripts
    scripts: tuple
    plugins: tuple
    log: str
    sentinel: str
    judge: object
    limit: int = 600  # Seconds from the start to the last line
    during: object = None  # Runs beside the real game: during(folder of its saves, event that is set at the end)
    simulated: dict = field(default_factory=dict)  # Options for the simulated game in rehearse.py
    prepare: object = None  # Adds to it what this test needs: prepare(rehearse.World), before the first script runs
    answers: tuple = ()  # The buttons that somebody presses there
    missing: object = None  # Says what the real game still needs from another session, or None: missing()
    sees: object = None  # What it reads out of its pictures, as more lines of the log: sees(folder of the pictures)


TESTS = {
    # It asks for more than there is and makes mistakes on purpose, to see what the game does
    "probe": Test(test_plugins.probe, test_plugins.PROBE_SCRIPTS, ("SIProbe.esp",), "SIProbe",
                  "probe,done", probe.judge, simulated=dict(clamp=True, careless=("SIProbe.Arithmetic",))),
    "battery": Test(test_plugins.battery, test_plugins.BATTERY_SCRIPTS, ("SIBattery.esp",), "SkyrimIndustry",
                    "battery,finished", judge_battery),
    "tour": Test(tour.files, tour.SCRIPTS, tour.PLUGINS, "SITour", "tour,done", tour.judge, 900, answers=(7,))}
STORIES = tuple(sorted(path.stem[8:] for path in Path(__file__).parent.glob("session_*.py")))  # Each has a TEST


def find(name):
    """A test by its name. The module of a story is read when somebody asks for it, because it imports this one."""
    return TESTS[name] if name in TESTS else import_module(f"integration.session_{name}").TEST


def files(test, output=BUILD, **choices):
    """Compile the scripts and build the plugins. Returns {path below Data: bytes}."""
    output = Path(output) / test.plugins[-1][:-4]
    compiled = build_scripts(test.scripts, output)
    return {**test.files(compiled, **choices),
            **{f"Scripts/{name}.pex": (output / f"{name}.pex").read_bytes() for name in compiled}}


def _beside(test, name, over):
    profile = session.installed().profile
    while not over.wait(0.2):
        if found := sorted(profile.glob(f"SI_*-{name}")):
            return test.during(found[-1], over)


def play(name, run=session.run, make=files, **choices):
    """Play a test and judge what it wrote. Returns 0 if every check held."""
    test, over = find(name), threading.Event()
    why = test.missing() if test.missing and run is session.run else None
    if why:
        raise ValueError(why)
    spec = session.Session(name, make(test, **choices), test.plugins, test.log, test.sentinel, START, total=test.limit)
    if test.during and run is session.run:
        threading.Thread(target=_beside, args=(test, name, over), daemon=True).start()
    try:
        result = run(spec)
    finally:
        over.set()
    print(f"{name}: {f'{result.status} {result.reason}'.rstrip()}, {len(result.lines)} lines in {result.folder}")
    for line in (*result.notes, *result.problems, *map(str, result.pictures)):
        print("  " + line)
    if result.missed:
        print(f"  {result.missed} of the pictures are missing or show nothing")
    if result.problems:
        print(f"Settings are not all back. Follow the message above, then run {session.RECOVER}")
    failures = test.judge(told(test, result.lines, result.folder))
    if failures:
        print(f"{failures} checks failed.")
    passed = result.status == "finished" and not (failures or result.problems or result.missed)
    print("Every check held." if passed else "This test has not passed.")
    return int(not passed)


def told(test, lines, folder):
    """The log of a session, with what the test reads out of its pictures."""
    return "\n".join((*lines, *(test.sees(Path(folder) / "pictures") if test.sees else ())))


def judge_again(name, folder):
    """Judge what an earlier session wrote, for example after a correction to the judge. Returns 0 if all of it held."""
    result = Path(folder) / "result.json"
    if not result.is_file():
        raise ValueError(f"{folder} is not the folder of a session")
    test = find(name)
    failures = test.judge(told(test, json.loads(result.read_text(encoding="utf-8"))["lines"], folder))
    print(f"{failures} checks failed." if failures else "Every check held.")
    return int(bool(failures))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("test", choices=(*TESTS, *STORIES))
    parser.add_argument("--build", action="store_true", help="only compile and build, without starting the game")
    parser.add_argument("--judge", type=Path, metavar="FOLDER", help="only judge what an earlier session wrote")
    parser.add_argument("--read", choices=tour.PAGES, help="the page that the tour opens at the end")
    parser.add_argument("--light", action="store_true", help="let coin weigh nothing in the weeks")
    args = parser.parse_args()
    if args.read and args.test != "tour":
        parser.error("only the tour opens a page")
    if args.light and args.test != "weeks":
        parser.error("only the weeks can do without the weight of coin")
    choices = {"read": args.read} if args.read else {"weight": 0} if args.light else {}
    try:
        if args.judge:
            return judge_again(args.test, args.judge)
        if args.build:
            made = files(find(args.test), **choices)
            print("\n".join(f"{len(data):7} {path}" for path, data in sorted(made.items())))
            return 0
        return play(args.test, **choices)
    except ValueError as error:
        parser.error(str(error))


if __name__ == "__main__":
    sys.exit(main())
