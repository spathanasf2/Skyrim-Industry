"""Let Skyrim test itself, with nobody at the keyboard.

    python -m integration.live probe     what the engine really does
    python -m integration.live battery   eight branches on one clock, repeated in branch.py
    python -m integration.live tour      pictures of the finished mod, and what is in its place

The first two are pairs of sessions. The first begins a new game, writes one save and ends by
itself. The second loads that save and goes on. session.py starts and closes the game and puts
every setting back. Ordinary saves are never opened. Logs and pictures stay in .local/sessions.
"""

import argparse
from dataclasses import dataclass
import json
from pathlib import Path
import sys

from integration import branch_plugin, journal, probe, session, test_plugins, tour
from integration.build_counter import installed_game
from integration.compile import build_scripts


BUILD = Path(__file__).resolve().parents[1] / "build" / "live"
START = "WhiterunBreezehome"  # A small stock house without people. The scripts leave it at once.
FEW = 6  # Differences of one branch that are printed


def judge_tour(log, _=None):
    lines, failures = probe.report(tour.met(json.loads(branch_plugin.SITE.read_text(encoding="utf-8")), log), {})
    print("\n".join(lines))
    return failures


def judge_probe(first, second):
    """Print every answer. Returns the number of assumptions that failed."""
    failures = 0
    for log, judge in ((first, probe.first), (second, probe.second)):
        if log is not None:
            found = probe.answers(log)
            lines, failed = probe.report(judge(found), found)
            print("\n".join(lines))
            failures += failed
    return failures


def judge_battery(first, second):
    """Repeat both runs in the model. Returns the number of differences."""
    logs = {"without loading": journal.rows(first)}
    if second is not None:
        try:
            logs["through the save"] = journal.join(logs["without loading"], journal.rows(second))
        except ValueError as error:
            print(error)
            return 1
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
    return failures


def tour_files(scripts, read="AccountBook"):
    """The mod, its optional plugin and the one that visits it. read is the page to open at the end."""
    site = json.loads(branch_plugin.SITE.read_text(encoding="utf-8"))
    found = branch_plugin.stock(installed_game() / "Data", site)
    mod = branch_plugin.build(site, found, scripts)
    return {**mod, **branch_plugin.heavy_coin(found["Gold"]),
            **test_plugins.tour(scripts, site, mod[branch_plugin.NAME], read)}


@dataclass
class Test:
    files: object  # makes the plugin files from the compiled scripts
    scripts: tuple
    plugins: tuple
    log: str
    sentinel: str
    judge: object
    sessions: int = 2
    limit: int = 600  # Seconds from the start to the last line


TESTS = {
    "probe": Test(test_plugins.probe, test_plugins.PROBE_SCRIPTS, ("SIProbe.esp",), "SIProbe",
                  "probe,done", judge_probe),
    "battery": Test(test_plugins.battery, test_plugins.BATTERY_SCRIPTS, ("SIBattery.esp",), "SkyrimIndustry",
                    "battery,done", judge_battery),
    "tour": Test(tour_files, test_plugins.TOUR_SCRIPTS, (branch_plugin.NAME, branch_plugin.HEAVY_COIN, "SITour.esp"),
                 "SITour", "tour,done", judge_tour, 1, 900)}


def files(test, output=BUILD, **choices):
    """Compile the scripts and build the plugins. Returns {path below Data: bytes}."""
    output = Path(output) / test.plugins[-1][:-4]
    compiled = build_scripts(test.scripts, output)
    return {**test.files(compiled, **choices),
            **{f"Scripts/{name}.pex": (output / f"{name}.pex").read_bytes() for name in compiled}}


def asked_for(saves):
    """The save that the script asked for. Skyrim may add saves of its own, for example after a journey."""
    own = ("autosave", "quicksave")
    return ([path for path in saves if not path.name.lower().startswith(own)] or saves)[-1]


def play(name, run=session.run, make=files, **choices):
    """Play every session of a test and judge what they wrote. Returns 0 if every check held.

    The second session needs the save of the first. If it cannot take place, the first one still counts.
    """
    test = TESTS[name]
    parts, logs, start, complete = make(test, **choices), [], {"cell": START}, True
    for title in (name, f"{name}-loaded")[:test.sessions]:
        try:
            result = run(session.Session(title, parts, test.plugins, test.log, test.sentinel,
                                         total=test.limit, **start))
        except ValueError as error:
            if not logs:
                raise  # Nothing has happened yet
            print(f"{title}: {error}")
            break
        print(f"{title}: {f'{result.status} {result.reason}'.rstrip()}, {len(result.lines)} lines in {result.folder}")
        for line in (*result.notes, *result.problems, *map(str, result.pictures)):
            print("  " + line)
        logs.append("\n".join(result.lines))
        if result.missed:
            print(f"  {result.missed} of the pictures are missing or show nothing")
        complete = complete and result.status == "finished" and not (result.problems or result.missed)
        if result.problems:
            print(f"Settings are not all back. Follow the message above, then run {session.RECOVER}")
            break
        if result.status not in ("finished", "no exit") or not result.saves:  # Both end with the last line
            break
        start = {"save": asked_for(result.saves)}
    failures = test.judge(logs[0], logs[1] if len(logs) > 1 else None)
    if len(logs) < test.sessions:
        complete = False
        print("The second session did not take place, so loading the save is untested.")
    if failures:
        print(f"{failures} checks failed.")
    print("Every check held." if complete and not failures else "This test has not passed.")
    return int(bool(failures) or not complete)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("test", choices=TESTS)
    parser.add_argument("--build", action="store_true", help="only compile and build, without starting the game")
    parser.add_argument("--read", choices=test_plugins.PAGES, help="the page that the tour opens at the end")
    args = parser.parse_args()
    if args.read and args.test != "tour":
        parser.error("only the tour opens a page")
    choices = {"read": args.read} if args.read else {}
    try:
        if args.build:
            made = files(TESTS[args.test], **choices)
            print("\n".join(f"{len(data):7} {path}" for path, data in sorted(made.items())))
            return 0
        return play(args.test, **choices)
    except ValueError as error:
        parser.error(str(error))


if __name__ == "__main__":
    sys.exit(main())
