"""The one-command test, with a pretend runner in place of the game."""

import io
from contextlib import redirect_stdout
from pathlib import Path
import unittest
from unittest.mock import patch

from integration import live, session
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


if __name__ == "__main__":
    unittest.main()
