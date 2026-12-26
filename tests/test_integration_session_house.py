"""The live session "house": its judge, its save, and the visit in the simulated game."""

from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

from integration import live, releases, session, session_house
from integration.session_house import RELEASE, TEST, met
from tests.test_integration_compile import creation_kit
from tests.whole_mod import altered, other_words, play, without


class SaveTests(unittest.TestCase):
    def test_a_save_beside_the_package_comes_before_those_of_a_session(self):
        with tempfile.TemporaryDirectory() as folder:
            kept, private = Path(folder) / "releases" / RELEASE, Path(folder) / "sessions"
            other = private / "20261226-083129-takeover" / "saves"
            (kept / "saves").mkdir(parents=True)
            other.mkdir(parents=True)
            (kept / "SkyrimIndustry.zip").write_bytes(b"")
            with patch.multiple(releases, KEPT=kept.parent, WAITING=Path(folder) / "none"), patch.object(
                    session, "PRIVATE", private):
                self.assertIsNone(session_house.saved())
                with redirect_stdout(StringIO()) as told:
                    session_house.during(Path(folder), threading.Event())  # Says so, and does not wait for ever
                self.assertIn("can show nothing", told.getvalue())
                (other / "Save1_x_WhiterunWorld_000003.ess").write_bytes(b"elsewhere")
                (other / "Autosave1_x_SIWhiterunBranch_000003.ess").write_bytes(b"played")
                self.assertEqual(session_house.saved().read_bytes(), b"played")
                (kept / "saves" / "Save2_x_SIWhiterunBranch_000001.ess").write_bytes(b"kept")
                self.assertEqual(session_house.saved().read_bytes(), b"kept")


@unittest.skipUnless(creation_kit() and RELEASE in releases.packages(),
                     "needs the Creation Kit and the package of the second release")
class RehearsalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.failed, cls.log, cls.game = play("house")

    def test_the_visit_in_the_simulated_game(self):
        self.assertEqual(self.failed, [])
        self.assertEqual(self.log.count("|picture|"), len(session_house.PICTURES))
        self.assertIn("house", live.STORIES)

    def test_a_broken_move_is_noticed(self):
        for title, change, complaint in (
                ("the ruin follows the battle",
                 altered(0x0FC8A8, b"XESP", lambda data: bytes.fromhex("0bc90f0000000000")),
                 "After the battle the house stands"),
                ("the gate stays open", without(0x1627, b"XLOC"), "day: the strongroom is locked"),
                ("the door leads onto the steps", altered(
                    0x01A6F6, b"XTEL", lambda data: data[:8] + b"\0\0\x7f\xc3" + data[12:]), "day: the street door")):
            with self.subTest(title):
                failed, *_ = play("house", change)
                self.assertTrue(any(claim.startswith(complaint) for claim in failed), failed)

    def test_every_claim_can_fail(self):
        log = self.log.lower()  # Skyrim keeps one spelling for each word
        thing = next(line for line in log.splitlines() if line.startswith("house,thing,day,0,1,"))
        away, turned = thing.split(","), thing.split(",")
        away[5], turned[6] = "300.0", "90.0"
        for old, new, complaint in (
                ("house,begin,4.", "house,begin,0.", "The old save was loaded"),
                ("house,moved,35,", "house,moved,33,", "The bank has moved"),
                ("house,where,0,", "house,where,2,", "He stands in the street"),
                (thing, ",".join(away), "Strongbox, book and marks"),
                (thing, ",".join(turned), "And once somebody has come in"),
                ("house,inside,battle,1,", "house,inside,battle,0,", "battle: the street door"),
                ("house,business,again,100,", "house,business,again,-1,", "again: a hundred septims"),
                ("house,gate,day,1,", "house,gate,day,0,", "day: the strongroom is locked"),
                ("house,staff,3,1,1,1", "house,staff,3,1,0,1", "Solveig, Sigga and Skarde"),
                ("house,sleeps,3,-503", "house,sleeps,3,-338", "At night Solveig sleeps"),
                ("house,sleeps,3", "house,sleeps,0", "At night Solveig sleeps"),
                ("house,battle,1,0,0,1,0", "house,battle,1,0,1,0,1", "After the battle the house stands"),
                ("house,body,0,1", "house,body,1,0", "Severio's body"),
                ("house,again,1", "house,again,0", "The next save was loaded"),
                ("house,done,1", "", "The session reached its end")):
            with self.subTest(complaint, new=new):
                failed = [claim for claim, held, _ in met(other_words(log, old, new)) if held is False]
                self.assertEqual(len(failed), 1, failed)
                self.assertTrue(failed[0].startswith(complaint), failed)

    def test_a_save_that_was_not_replaced_is_noticed(self):
        with patch.object(TEST, "simulated", dict(clamp=True)):
            failed, log, _ = play("house")
        self.assertIn("house,not_replaced,1", log.lower())
        self.assertIn("The old save was loaded", failed)
        self.assertIn("The session reached its end", failed)


if __name__ == "__main__":
    unittest.main()
