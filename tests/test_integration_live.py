"""The one-command test, with a pretend runner in place of the game."""

import io
from contextlib import redirect_stdout
from pathlib import Path
import unittest
from unittest.mock import patch

from integration import live
from integration.session import Result
from tests.test_integration_journal import FIRST, SECOND, STAMP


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
    def play(self, *results, name="battery", branches=BRANCHES):
        """Play against prepared results. Returns the exit code, the screen and the sessions asked for."""
        asked, results = [], list(results)

        def run(session):
            asked.append(session)
            return results.pop(0)

        screen = io.StringIO()
        with patch("integration.test_plugins.BRANCHES", branches), redirect_stdout(screen):
            code = live.play(name, run, lambda test: {test.plugins[-1]: b"plugin"})
        self.assertFalse(results, "a session was expected and not started")
        return code, screen.getvalue(), asked

    def result(self, text, status="finished", saves=("made.ess",), **more):
        return Result("battery", Path("folder"), status, lines=lines(text), saves=[Path(name) for name in saves],
                      **more)

    def test_two_clean_sessions_pass(self):
        code, screen, asked = self.play(self.result(FIRST), self.result(SECOND, saves=()))
        self.assertEqual(code, 0, screen)
        self.assertIn("Every check held.", screen)
        self.assertEqual([(row.cell, row.save) for row in asked], [(live.START, None), ("", Path("made.ess"))])
        self.assertEqual({row.plugins for row in asked}, {("SIBattery.esp",)})
        self.assertEqual(asked[0].files, asked[1].files)

    def test_one_wrong_coin_fails(self):
        for texts in ((FIRST.replace("robbed,0,deposit,200", "robbed,0,deposit,201"), SECOND),
                      (FIRST, SECOND.replace("quiet,188,books,", "quiet,188,books,1"))):
            code, screen, _ = self.play(*map(self.result, texts))
            self.assertEqual(code, 1)
            self.assertNotIn("Every check held.", screen)

    def test_missing_branch_fails(self):
        code, screen, _ = self.play(self.result(FIRST), self.result(SECOND), branches=(*BRANCHES, "forgotten"))
        self.assertEqual(code, 1)
        self.assertIn("forgotten: no journal", screen)

    def test_unfinished_first_session_ends_the_test(self):
        cut = "\n".join(FIRST.splitlines()[:30])
        for status in ("silent", "crashed"):
            code, screen, asked = self.play(self.result(cut, status))
            self.assertEqual((code, len(asked)), (1, 1))
            self.assertIn("the battery stopped after", screen)
            self.assertIn("loading the save is untested", screen)
        # Finished, but the game made no save
        code, screen, asked = self.play(self.result(FIRST, saves=()))
        self.assertEqual((code, len(asked)), (1, 1))

    def test_unfinished_second_session_fails(self):
        code, screen, _ = self.play(self.result(FIRST), self.result("", "crashed"))
        self.assertEqual(code, 1)
        self.assertNotIn("Every check held.", screen)

    def test_first_answers_are_shown_when_the_second_session_may_not_start(self):
        def run(session):
            if session.save:
                raise ValueError("not started: Steam reports a running game")
            return self.result(FIRST)

        screen = io.StringIO()
        with patch("integration.test_plugins.BRANCHES", BRANCHES), redirect_stdout(screen):
            code = live.play("battery", run, lambda test: {})
        self.assertEqual(code, 1)
        for line in ("Steam reports a running game", "without loading: 4 branches, 32 days, 0 differences",
                     "loading the save is untested", "This test has not passed."):
            self.assertIn(line, screen.getvalue())

    def test_game_that_does_not_close_still_leaves_a_save_to_load(self):
        code, screen, asked = self.play(self.result(FIRST, "no exit"), self.result(SECOND, saves=()))
        self.assertEqual((code, len(asked)), (1, 2))
        self.assertIn("through the save: 4 branches, 32 days, 0 differences", screen)
        self.assertNotIn("Every check held.", screen)

    def test_a_branch_full_of_errors_does_not_push_others_off_the_screen(self):
        wrong = "\n".join(line + "1" if "quiet," in line and ",books," in line else line for line in FIRST.splitlines())
        wrong = wrong.replace("crowd,188,books,", "crowd,188,books,1")
        code, screen, _ = self.play(self.result(wrong), self.result(SECOND))
        self.assertEqual(code, 1)
        self.assertIn(f"quiet: and {8 - live.FEW} more", screen)
        self.assertIn("crowd: hour 188: shift_cash is", screen)

    def test_missed_pictures_fail_the_test(self):
        code, screen, _ = self.play(self.result(FIRST, missed=2), self.result(SECOND))
        self.assertEqual(code, 1)
        self.assertIn("2 of the pictures are missing or show nothing", screen)

    def test_second_session_loads_the_save_that_the_script_asked_for(self):
        saves = ("Autosave1_x.ess", "Save1_x.ess", "Autosave2_x.ess")
        for made, chosen in ((saves, "Save1_x.ess"), (saves[::2], "Autosave2_x.ess")):
            _, _, asked = self.play(self.result(FIRST, saves=made), self.result(SECOND))
            self.assertEqual(asked[1].save, Path(chosen))

    def test_only_the_tour_opens_a_page(self):
        for arguments, code in ((["probe", "--read", "OrderBook"], 2), (["tour", "--read", "Ledger"], 2)):
            with patch("sys.argv", ["live", *arguments]), patch("sys.stderr", io.StringIO()):
                with self.assertRaises(SystemExit) as end:
                    live.main()
                self.assertEqual(end.exception.code, code)

    def test_settings_that_are_not_back_stop_everything(self):
        code, screen, asked = self.play(self.result(FIRST, problems=["Plugins.txt was changed by something else"]))
        self.assertEqual((code, len(asked)), (1, 1))
        self.assertIn("Plugins.txt was changed", screen)
        self.assertIn("recover", screen)

    def test_probe_reports_every_assumption(self):
        code, screen, _ = self.play(self.result(PERFECT), self.result(""), name="probe")
        self.assertEqual(code, 1)  # Most answers are missing here
        self.assertIn("holds A listed start-enabled quest starts and is initialised", screen)
        self.assertIn("FAILS Boxes return to the save", screen)

    def test_nothing_starts_if_the_runner_refuses(self):
        def run(_):
            raise ValueError("not started: Steam is not running")
        with patch.object(live, "files", lambda test: {}), self.assertRaisesRegex(ValueError, "not started"):
            live.play("probe", run, live.files)


if __name__ == "__main__":
    unittest.main()
