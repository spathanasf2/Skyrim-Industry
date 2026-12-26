"""The second release gets into trouble, in the simulated game. Its package stays on the PC that made it, so elsewhere
most of this is skipped."""

from functools import lru_cache
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from integration import live, releases, session, session_before
from integration.session_before import GAMES, RELEASE, at, met, town
from tests.test_integration_compile import creation_kit
from tests.whole_mod import other_words, play


@unittest.skipUnless(creation_kit() and RELEASE in releases.packages(),
                     "needs the Creation Kit and the package of the second release")
class RehearsalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.failed, cls.log, cls.game = play("before")

    def test_three_games_are_saved_in_the_middle_of_trouble(self):
        self.assertEqual(self.failed, [])
        self.assertEqual(len(self.game.saves), len(GAMES))
        self.assertIn("before", live.STORIES)
        for game, bones in zip(self.game.saves, range(1, 4)):  # By these the other sessions know them
            self.assertEqual(sum(count for item, count in game.player.items.items() if item.id == session_before.BONE),
                             bones)

    def test_the_reference_knows_each_of_these_towns(self):
        robbed, carried, fought = (town(title, self.log) for title in GAMES)
        self.assertEqual((robbed.vault, robbed.notice, robbed.wages_sent), (0, 2, 0))
        self.assertEqual((carried.notice, carried.wages_sent, carried.pouch), (0, 600, 0))
        self.assertEqual((fought.wages_sent, fought.pouch, fought.hour), (0, 600, 107))
        self.assertIsNone(town("robbed", ""))

    def test_no_script_of_the_test_names_a_place_of_the_mod(self):
        """A save keeps the place of whatever a script names. That would hide what a player's own save would do."""
        quest = self.game.names["SIBeforeQuest"]
        values = [item for value in quest.scripts["sibefore"].values.values()
                  for item in (value if isinstance(value, list) else [value])]
        places = [thing for thing in values if hasattr(thing, "position") and not hasattr(thing, "live")]
        own = {thing.name for thing in places if thing.id >> 24 == self.game.files.index("skyrimindustry.esp")}
        self.assertEqual(own, set())

    def test_every_claim_can_fail(self):
        for old, new, complaint in (
                ("whiterun,44,books,", "whiterun,44,books,1", "The books of"),
                ("before,paid,700", "before,paid,70", "700 are on"),
                ("before,books,carried,whiterun,94,books,1830,", "before,books,carried,whiterun,94,", "carried: the ref"),
                ("before,keep,robbed,1,2070,300", "before,keep,robbed,1,2070,0", "robbed: the thief"),
                ("before,keep,robbed,1,2070,300,0,0,0,1,1,1,1", "before,keep,robbed,1,2070,300,0,0,0,1,1,1,0",
                 "robbed: Solveig"),
                ("before,back,0,0", "before,back,0,300", "Fine paid"),
                ("before,keep,carried,1,0,0,600", "before,keep,carried,0,0,0,600", "carried: he is in the bank"),
                ("before,keep,carried,1,0,0,600,1,", "before,keep,carried,1,0,0,600,0,", "carried: Skarde is dead"),
                ("before,brought,3", "before,brought,1", "Brokk has got"),
                ("before,battle,0,1,1,0", "before,battle,0,1,0,1", "The battle has left"),
                ("before,keep,fought,2,0,0,0,1,1", "before,keep,fought,2,0,0,0,1,0", "fought: he is"),
                ("before,cupboard,3", "before,cupboard,0", "Three bones"),
                ("before,done", "before,over", "The session")):
            with self.subTest(complaint):
                failed = [title for title, held, _ in met(other_words(self.log, old, new)) if held is False]
                self.assertEqual(len(failed), 1, failed)
                self.assertTrue(failed[0].startswith(complaint), failed)

    def test_an_empty_log_fails_everything(self):
        self.assertEqual([title for title, held, _ in met("") if held], ["No hour came late"])


class SaveTests(unittest.TestCase):
    """What the other sessions find in the folder of this one."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.private = Path(folder.name)
        never = lru_cache(lambda: None)  # As if no rehearsal had made any saves
        for change in (patch.object(session, "PRIVATE", self.private), patch.object(session_before, "pretended", never)):
            change.start()
            self.addCleanup(change.stop)

    def session(self, name, count):
        folder = self.private / name
        (folder / "saves").mkdir(parents=True)
        for i in range(count):
            path = folder / "saves" / f"Save{count - i}_x.ess"  # The numbers say nothing, but the time does
            path.write_bytes(f"{name} {i}".encode())
            os.utime(path, (1000 + i, 1000 + i))
        (folder / "saves" / "Autosave1_x.ess").write_bytes(b"by itself")
        (folder / "result.json").write_text(json.dumps({"lines": [name]}), encoding="utf-8")

    def test_the_last_session_with_all_of_its_saves_counts(self):
        self.assertIn("integration.live before", session_before.missing())
        self.assertEqual(session_before.saves(), {})
        self.session("20270101-100000-before", 3)
        self.session("20270101-110000-before", 2)  # It was cut short
        self.session("20270101-120000-takeover", 3)
        self.assertIsNone(session_before.missing())
        self.assertEqual({title: path.read_text() for title, path in session_before.saves().items()},
                         {title: f"20270101-100000-before {i}" for i, title in enumerate(GAMES)})
        self.assertEqual(session_before.log(), "20270101-100000-before")

    def test_a_moment_that_is_not_in_the_log(self):
        self.assertEqual(set(at("robbed", "")), {0})
        self.assertEqual(at("robbed", "before,keep,Robbed,1,2070")[:2], [1, 2070])

    def test_without_the_package_nothing_is_built(self):
        with patch.multiple(releases, KEPT=self.private, WAITING=self.private):
            with self.assertRaisesRegex(ValueError, "second release is not kept"):
                session_before.files({})


if __name__ == "__main__":
    unittest.main()
