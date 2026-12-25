"""The live tests, rehearsed in the simulated game. Without the Creation Kit these tests are skipped."""

from contextlib import redirect_stdout
from fractions import Fraction
from io import StringIO
import unittest
from unittest.mock import patch

from integration import journal, live, probe, rehearse, test_plugins, tour
from integration.branch_plugin import NAME, build, heavy_coin
from integration.fake_game import Actor, FakeGame
from integration.vm import native
from tests.small_town import setUpModule
from tests.test_integration_branch_plugin import GOLD, SITE, invented


class SelfTests(unittest.TestCase):
    """The plugins with which Skyrim will test itself pass their own judges here."""

    def play(self, name, **options):
        """The live command itself, with the simulated game in place of Skyrim. Returns the log."""
        with redirect_stdout(StringIO()) as told:
            code, log = rehearse.play(name, **options)
        self.assertEqual(code, 0, told.getvalue())
        return log

    def test_battery_agrees_with_the_reference_for_several_orders_of_events(self):
        for seed in (None, 1, 2):
            with self.subTest(seed=seed):
                self.play("battery", seed=seed)

    def test_battery_gives_the_same_verdict_at_any_hour_and_frame_rate(self):
        """In Skyrim most calls wait for the next frame. Here each one takes two."""
        for options in (dict(hour=0), dict(hour=13), dict(hour=21), dict(pace=Fraction(1, 40)),
                        dict(pace=Fraction(1, 240)), dict(frame=Fraction(16, 1000))):
            with self.subTest(**options):
                self.play("battery", **options)

    def test_probe_runs_to_its_end_and_finds_what_the_simulator_assumes(self):
        for options in ({}, dict(pace=Fraction(1, 60)), dict(frame=Fraction(16, 1000))):
            with self.subTest(**options):
                self.assertEqual(probe.answers(self.play("probe", **options))["early_timer"], [[0, 1]])

    def test_second_life_does_not_depend_on_the_news_that_a_save_was_loaded(self):
        """The probe reports that the news is missing. Everything else still counts."""
        tell = FakeGame.tell
        with patch.object(FakeGame, "tell", lambda game, thing, event, *more: [] if event == "OnPlayerLoadGame"
                          else tell(game, thing, event, *more)):
            self.play("battery")
            with redirect_stdout(StringIO()) as told:
                rehearse.play("probe")
        self.assertIn("holds A function that was waiting when saved carries on", told.getvalue())
        self.assertIn("FAILS The player alias hears that a save was loaded", told.getvalue())

    def test_a_game_that_loads_nothing_after_the_death_is_noticed(self):
        def survive(self, game, killer: "Actor" = None):
            """As if the engine did something else after the player's death."""

        with patch.object(Actor, "Kill", native(survive)):
            for name, line in (("probe", "FAILS The player's death loads the save that was made last"),
                               ("battery", "the save was never loaded")):
                with redirect_stdout(StringIO()) as told:
                    code, _ = rehearse.play(name)
                self.assertEqual(code, 1)
                self.assertIn(line, told.getvalue())

    def test_one_branch_that_never_answers_does_not_hide_the_others(self):
        scripts = rehearse.compiled(live.TESTS["battery"].scripts)
        game = rehearse.world(test_plugins.battery(scripts), scripts).game
        broken = game.instance(game.find("SIBatteryQuiet"), "SIBranch")
        while not game.over:  # The first life
            if not game.turn():
                game.pass_time()
            if broken["opened"]:
                broken["busy"] = True  # As after an error in the middle of a transfer
        self.assertLess(game.clocks["real"], 300)
        self.assertEqual(len(game.saves), 1)
        (_, lines), = game.closed_logs
        self.assertEqual({line.split(":")[0] for line in journal.outside(journal.rows("\n".join(lines)))}, {"quiet"})

    def test_tour_finds_everything_that_the_plan_names(self):
        scripts, stock = rehearse.compiled(live.TESTS["tour"].scripts), invented()
        mod = build(SITE, stock, scripts)
        files = {**mod, **heavy_coin(GOLD), **test_plugins.tour(scripts, SITE, mod[NAME])}
        game = rehearse.world(files, scripts).game
        game.choices.extend(rehearse.ANSWERS["tour"])
        lines = rehearse.finish(game, 1000)["sitour"]
        self.assertEqual([title for title, held, _ in tour.met(SITE, "\n".join(lines)) if not held], [])
        self.assertEqual([row.message.name for row in game.shown], ["SICounterText"])
        self.assertEqual(game.find("Survival_PlayerHasBeenPrompted").value, 1)


if __name__ == "__main__":
    unittest.main()
