"""The one-command test, with a pretend runner in place of the game."""

import io
from contextlib import redirect_stdout
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from integration import live, session, session_days
from integration.compile import SOURCES
from integration.session import Result
from integration.test_plugins import Workshop
from tests.test_integration_branch_plugin import COMPILED, SITE, build, invented
from tests.test_integration_journal import FIRST, SECOND, STAMP


BOTH = f"{FIRST}\n{SECOND}\n{STAMP}battery,finished,1"
BRANCHES = ("quiet", "robbed", "trader", "crowd")
PERFECT = "\n".join("probe," + line for line in """
start,1,1
pace,5,100
room,1,3
placed_near,1,1,0
placed_hidden,1,0,1
placed_far,1,0,0
placed_loose,1
""".split())


def lines(text):
    return [line.replace(STAMP, "") for line in text.splitlines()]


class LiveTests(unittest.TestCase):
    def play(self, text, status="finished", name="battery", branches=BRANCHES, **more):
        """Play against a prepared log. Returns the exit code, the screen and the session asked for."""
        asked = []

        def run(session):
            asked.append(session)
            return Result(name, Path("folder"), status, lines=lines(text), **more)

        screen = io.StringIO()
        with patch("integration.test_plugins.BRANCHES", branches), redirect_stdout(screen):
            code = live.play(name, run, lambda test: {test.plugins[-1]: b"plugin"})
        (session,) = asked
        return code, screen.getvalue(), session

    def test_a_clean_run_with_both_lives_passes(self):
        code, screen, session = self.play(BOTH)
        self.assertEqual(code, 0, screen)
        self.assertIn("Every check held.", screen)
        for title in ("without loading", "through the save"):
            self.assertIn(f"{title}: 4 branches, 32 days, 0 differences", screen)
        self.assertEqual((session.cell, session.plugins, session.total), (live.START, ("SIBattery.esp",), 600))

    def test_one_wrong_coin_fails_in_either_life(self):
        cut = len(FIRST)
        for text in (BOTH[:cut].replace("robbed,0,deposit,200", "robbed,0,deposit,201") + BOTH[cut:],
                     BOTH[:cut] + BOTH[cut:].replace("quiet,188,books,", "quiet,188,books,1")):
            code, screen, _ = self.play(text)
            self.assertEqual(code, 1)
            self.assertNotIn("Every check held.", screen)

    def test_a_save_that_was_never_loaded_fails_but_the_first_life_still_counts(self):
        code, screen, _ = self.play(f"{FIRST}\nbattery,finished,0")
        self.assertEqual(code, 1)
        for line in ("the save was never loaded", "without loading: 4 branches, 32 days, 0 differences",
                     "1 checks failed", "This test has not passed."):
            self.assertIn(line, screen)

    def test_missing_branch_fails(self):
        code, screen, _ = self.play(BOTH, branches=(*BRANCHES, "forgotten"))
        self.assertEqual(code, 1)
        self.assertIn("forgotten: no journal", screen)

    def test_whatever_cuts_the_run_short_fails_it(self):
        half = "\n".join(FIRST.splitlines()[:30])
        for status in ("silence", "ended early"):
            code, screen, _ = self.play(half, status)
            self.assertEqual(code, 1)
            self.assertIn("the battery stopped after", screen)
        code, screen, _ = self.play(BOTH, "no exit")  # Every line is there, but the game had to be ended
        self.assertEqual(code, 1)
        self.assertIn("through the save: 4 branches, 32 days, 0 differences", screen)

    def test_a_branch_full_of_errors_does_not_push_others_off_the_screen(self):
        wrong = "\n".join(line + "1" if "quiet," in line and ",books," in line else line for line in FIRST.splitlines())
        code, screen, _ = self.play(wrong.replace("crowd,188,books,", "crowd,188,books,1"))
        self.assertEqual(code, 1)
        self.assertIn(f"quiet: and {8 - live.FEW} more", screen)
        self.assertIn("crowd: hour 188: shift_cash is", screen)

    def test_missed_pictures_fail_the_test(self):
        code, screen, _ = self.play(BOTH, missed=2)
        self.assertEqual(code, 1)
        self.assertIn("2 of the pictures are missing or show nothing", screen)

    def test_settings_that_are_not_back_fail_the_test(self):
        code, screen, _ = self.play(BOTH, problems=["Plugins.txt was changed by something else"])
        self.assertEqual(code, 1)
        self.assertIn("Plugins.txt was changed", screen)
        self.assertIn("recover", screen)

    def test_only_the_tour_opens_a_page(self):
        for arguments, code in ((["probe", "--read", "OrderBook"], 2), (["tour", "--read", "Ledger"], 2)):
            with patch("sys.argv", ["live", *arguments]), patch("sys.stderr", io.StringIO()):
                with self.assertRaises(SystemExit) as end:
                    live.main()
                self.assertEqual(end.exception.code, code)

    def test_probe_reports_every_assumption(self):
        code, screen, _ = self.play(PERFECT, name="probe")
        self.assertEqual(code, 1)  # Most answers are missing here
        self.assertIn("holds A listed start-enabled quest starts and is initialised", screen)
        self.assertIn("FAILS Boxes return to the save", screen)

    def test_every_plugin_of_this_project_names_its_author(self):
        """By that name session.py finds one that is still switched on, and keeps it out of the next test."""
        for files in (build(SITE, invented(), COMPILED), Workshop("SIOld.esp", "").plugin.files()):
            plugin = next(content for name, content in files.items() if name.endswith(".esp"))
            self.assertIn(session.AUTHOR.encode() + b"\0", plugin[:200])

    def test_nothing_starts_if_the_runner_refuses(self):
        def run(_):
            raise ValueError("not started: Steam is not running")
        with patch.object(live, "files", lambda test: {}), self.assertRaisesRegex(ValueError, "not started"):
            live.play("probe", run, live.files)


class StoryTests(unittest.TestCase):
    """What a test can ask of the runner, and the stories that have a module of their own."""

    def play(self, run, **asked):
        test = live.Test(None, (), ("SIOne.esp", "SITwo.esp"), "SIOne", "one,done", lambda log: 0, **asked)
        with patch.dict(live.TESTS, one=test), redirect_stdout(io.StringIO()):
            return live.play("one", run, lambda test: {})

    def test_a_session_that_needs_another_one_says_so_before_it_builds_anything(self):
        def build(test):
            raise AssertionError("built")

        test = live.Test(None, (), ("SIOne.esp",), "SIOne", "one,done", None, missing=lambda: "play the other one first")
        with patch.dict(live.TESTS, one=test), self.assertRaisesRegex(ValueError, "play the other one first"):
            live.play("one", make=build)

    def test_what_a_test_reads_out_of_its_pictures_belongs_to_the_log(self):
        heard = []
        test = live.Test(None, (), ("SIOne.esp",), "SIOne", "one,done", lambda log: heard.append(log) or 0,
                         sees=lambda folder: [f"seen in {folder.name}"])
        with TemporaryDirectory() as folder, patch.dict(live.TESTS, one=test), redirect_stdout(io.StringIO()):
            live.play("one", lambda _: Result("one", Path(folder), "finished", lines=["one,done"]), lambda test: {})
            (Path(folder) / "result.json").write_text(json.dumps({"lines": ["one,done"]}), encoding="utf-8")
            live.judge_again("one", folder)
        self.assertEqual(heard, ["one,done\nseen in pictures"] * 2)

    def test_a_script_that_has_asked_for_a_save_goes_to_sleep_at_once(self):
        """A later release does not have the scripts of a test. A call of such a script that is under way in the save
        makes Skyrim forget all others that are, and what it was made on stays locked. That once stopped a session."""
        found = 0
        for path in Path(SOURCES).glob("*.psc"):
            lines = [line.split(";")[0].strip() for line in path.read_text(encoding="utf-8").splitlines()]
            for i, line in enumerate(lines):
                if "Game.RequestSave()" in line:
                    found += 1
                    self.assertRegex(next(filter(None, lines[i + 1:])), r"^Utility\.Wait\(", path.name)
        self.assertGreater(found, 4)

    def test_a_story_is_found_by_the_name_of_its_module(self):
        self.assertIs(live.find("days"), session_days.TEST)
        self.assertIs(live.find("battery"), live.TESTS["battery"])
        self.assertEqual(live.STORIES, (
            "before", "days", "errand", "eve", "guests", "heap", "heist", "house", "land", "lodging", "moved", "payday",
            "removed", "renew", "rooms", "siege", "takeover", "wares", "weeks"))
        self.assertTrue(all(isinstance(live.find(name), live.Test) for name in live.STORIES))

    def test_a_test_says_how_long_to_wait(self):
        asked = []

        def run(spec):
            asked.append(spec)
            return Result("one", Path("folder"), "finished")

        self.assertEqual(self.play(run, limit=77), 0)
        (spec,) = asked
        self.assertEqual((spec.total, spec.cell), (77, live.START))
        self.assertEqual((spec.plugins, spec.log, spec.sentinel), (("SIOne.esp", "SITwo.esp"), "SIOne", "one,done"))

    def test_something_can_run_beside_the_real_game(self):
        """It gets the folder of this session's saves, and hears when the game has ended. No rehearsal calls it."""
        with TemporaryDirectory() as folder:
            profile, told, ready, ended = Path(folder), [], threading.Event(), threading.Event()

            def during(saves, over):
                told.append(saves)
                ready.set()
                if over.wait(20):
                    ended.set()

            def run(spec):
                (profile / "SI_20261225-120000-other").mkdir()
                (profile / "SI_20261225-120000-one").mkdir()
                return Result("one", Path("folder"), "finished" if ready.wait(20) else "silence")

            with patch.object(session, "run", run), patch.object(session, "installed", lambda: SimpleNamespace(
                    profile=profile)):
                self.assertEqual(self.play(run, during=during), 0)
                self.assertTrue(ended.wait(20))
            self.assertEqual(told, [profile / "SI_20261225-120000-one"])
            self.assertEqual(self.play(lambda spec: Result("one", Path("folder"), "finished"), during=during), 0)
            self.assertEqual(len(told), 1)

    def test_build_starts_nothing(self):
        with patch("sys.argv", ["live", "days", "--build"]), redirect_stdout(io.StringIO()) as screen, (
                patch.object(live, "files", lambda test: {"SIDays.esp": bytes(5)})), patch.object(live, "play") as play:
            self.assertEqual(live.main(), 0)
        self.assertEqual(screen.getvalue().split(), ["5", "SIDays.esp"])
        play.assert_not_called()

    def test_an_earlier_session_can_be_judged_again(self):
        """That saves a quarter of an hour of the game when only the judge was wrong."""
        with TemporaryDirectory() as folder:
            for text, code in ((BOTH, 0), (BOTH.replace("robbed,0,deposit,200", "robbed,0,deposit,201"), 1)):
                (Path(folder) / "result.json").write_text(json.dumps({"lines": lines(text)}), encoding="utf-8")
                with patch("sys.argv", ["live", "battery", "--judge", folder]), patch.object(live, "play") as play, (
                        patch("integration.test_plugins.BRANCHES", BRANCHES)), redirect_stdout(io.StringIO()) as screen:
                    self.assertEqual(live.main(), code, screen.getvalue())
                play.assert_not_called()
            with self.assertRaisesRegex(ValueError, "is not the folder of a session"):
                live.judge_again("battery", Path(folder) / "nowhere")


if __name__ == "__main__":
    unittest.main()
