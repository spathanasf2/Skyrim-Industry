"""A save goes on without the mod, in the simulated game. Without the Creation Kit most of this is skipped."""

from contextlib import redirect_stdout
from io import StringIO
import os
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

from integration import session, session_removed
from integration.fake_forms import ObjectReference
from integration.session_removed import TEST, during, met, saved
from integration.vm import native
from tests.test_integration_compile import creation_kit
from tests.whole_mod import finished, play


@unittest.skipUnless(creation_kit(), "needs the Creation Kit's compiler and script sources")
class RehearsalTests(unittest.TestCase):
    def test_the_game_goes_on_without_the_mod(self):
        failed, log, _ = play("removed")
        log = log.lower()
        self.assertEqual(failed, [])
        self.assertIn("For the guide: 6 of 6 weapons are missing from the walls of Warmaiden's, and 001051D7 is hidden",
                      [title for title, _, _ in met(log)])
        for old, new, complaint in (
                ("gone,mod,0", "gone,mod,1", "The old save was loaded, and the mod is not there"),
                ("gone,where,", "gone,where,9", "The player wakes up where he saved"),
                ("gone,purse,4190", "gone,purse,4189", "The purse is untouched"),
                ("gone,enabled,6,0", "gone,enabled,6,1", "The console brings all of them back"),
                ("gone,done,1", "", "The game goes on and saves")):
            with self.subTest(complaint):
                self.assertIn(old, log)
                self.assertEqual([title for title, held, _ in met(log.replace(old, new)) if not held], [complaint])
        self.assertIn("001051D7 is there", " ".join(title for title, _, _ in met(log.replace(
            "gone,hidden,6,1", "gone,hidden,6,0"))))

    def test_a_mod_that_is_still_there_is_noticed(self):
        alone = session_removed.files
        with patch.object(session_removed, "files", lambda scripts: {**alone(scripts), **finished()}):
            failed, *_ = play("removed")
        self.assertEqual(failed, ["The old save was loaded, and the mod is not there"])

    def test_weapons_that_do_not_come_back_are_noticed(self):
        def fail(self, game, fade: "Bool" = False):
            """As if the engine had forgotten how to show them."""

        with patch.object(ObjectReference, "Enable", native(fail)):
            failed, *_ = play("removed")
        self.assertEqual(failed, ["The console brings all of them back"])

    def test_a_save_that_is_not_replaced_is_noticed_and_ends(self):
        with patch.object(TEST, "simulated", dict(clamp=True)):
            failed, log, _ = play("removed")
        self.assertIn("The old save was loaded, and the mod is not there", failed)
        self.assertIn("The game goes on and saves", failed)
        self.assertIn("gone,not_replaced,1", log.lower())


class SaveTests(unittest.TestCase):
    def test_the_last_save_of_the_last_takeover_with_one_of_its_own_is_taken(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(session, "PRIVATE", Path(folder)):
            self.assertIsNone(saved())
            for number, name in enumerate((
                    "20270101-100000-takeover/saves/Save1_b.ess", "20270101-100000-takeover/saves/Save1_a.ess",
                    "20270101-100000-takeover/saves/Autosave1_a.ess",
                    "20270102-100000-takeover/saves/Save1_c.ess",  # Has not come far enough
                    "20270103-100000-tour/saves/Save1_d.ess", "20270103-100000-tour/saves/Save1_e.ess")):
                path = Path(folder, name)
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(name.encode())
                os.utime(path, (number, number))
            self.assertEqual(saved().name, "Save1_a.ess")

    def test_without_such_a_save_nothing_is_replaced(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(session, "PRIVATE", Path(folder)):
            with redirect_stdout(StringIO()) as told:
                during(Path(folder), threading.Event())  # Would wait for a save otherwise
        self.assertIn('No session "takeover" has left a save yet', told.getvalue())


if __name__ == "__main__":
    unittest.main()
