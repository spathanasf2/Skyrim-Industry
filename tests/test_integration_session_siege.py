"""The battle for Whiterun and the bank's house, in the simulated game. The packages of the earlier releases stay on the
PC that made them, so elsewhere most of this is skipped."""

from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from integration import esp, live, releases, session_before, session_siege
from integration.session_siege import GAMES, PICTURES, TEST, met
from integration.session_takeover import RELEASE
from tests.test_integration_compile import creation_kit
from tests.whole_mod import altered, other_words, play


def follows(mark, against=0):
    """Something that comes and goes with a mark of the stock game."""
    return lambda data: esp.numbers("II", mark, against)


def nobody_buries_him(rows):
    """Severio is in the quest of the house, but without the script that carries his body away."""
    quest = rows["SIHouseQuest"]
    attached = esp.read_scripts(quest.kind, quest.first(b"VMAD"))
    attached.aliases = [(alias, []) for alias, _ in attached.aliases]
    quest.fields = [(tag, esp.write_scripts(quest.kind, attached) if tag == b"VMAD" else data)
                    for tag, data in quest.fields]


@unittest.skipUnless(creation_kit() and RELEASE.is_dir() and session_before.RELEASE in releases.packages(),
                     "needs the Creation Kit and the packages of both earlier releases")
class RehearsalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.failed, log, _ = play("siege")
        cls.log = log.lower()

    def test_the_bank_stands_in_all_three_games(self):
        self.assertEqual(self.failed, [])
        self.assertEqual(self.log.count("|picture|"), len(GAMES) * len(PICTURES))
        self.assertIn("siege", live.STORIES)

    def test_a_house_that_the_battle_burns_down_is_noticed(self):
        """In the stock game house and ruin follow these two marks."""
        for title, change in (("the ruin", altered(0x0FC8A8, b"XESP", follows(0x0FC90B))),
                              ("the house", altered(0x028E18, b"XESP", follows(0x0FC90C)))):
            with self.subTest(title):
                failed, *_ = play("siege", change)
                stands = [claim for claim in failed if "the bank's house stands with its door" in claim]
                self.assertEqual(len(stands), len(GAMES) + 1, failed)

    def test_a_body_that_nobody_buries_is_noticed(self):
        """The body of the older save is carried away by the move itself."""
        failed, *_ = play("siege", nobody_buries_him)
        self.assertEqual([claim.split(": ")[0] for claim in failed if "Severio is dead" in claim],
                         [GAMES["new"], GAMES["after"], "the next save of that game"])

    def test_a_save_that_is_not_replaced_is_noticed_and_ends(self):
        with patch.object(TEST, "simulated", dict(clamp=True)):
            failed, log, _ = play("siege")
        self.assertIn("A new game was loaded, then one in which the battle was over, and then one without it", failed)
        self.assertIn("siege,not_replaced,1", log.lower())

    def test_every_claim_can_fail(self):
        new, before, after = GAMES.values()
        for old, other, complaint in (
                ("siege,begin,before,1,", "siege,begin,before,0,", "A new game was loaded"),
                ("siege,begin,before,1,1,21,", "siege,begin,before,1,1,5,", "The player and its owner's body"),
                ("siege,begin,before,1,1,21,1,-338", "siege,begin,before,1,1,21,1,-192", "Whoever saved in that house"),
                ("siege,left,3", "siege,left,0", "What somebody left"),
                ("siege,house,new,0,1", "siege,house,new,1,1", f"{new}: the battle's marks"),
                ("siege,house,before,0,1,0,0,1,0,1", "siege,house,before,0,1,0,0,0,0,1", f"{before}: the bank's house"),
                ("siege,house,after,0,1,0,0,1,0,1", "siege,house,after,0,1,0,0,1,2,1", f"{after}: the bank's house"),
                ("siege,house,after,0,1,0,0,1,0,1,9,9", "siege,house,after,0,1,0,0,1,0,1,0,1",
                 f"{after}: another house"),
                ("siege,inside,new,1,", "siege,inside,new,0,", f"{new}: the street door leads in"),
                ("siege,business,before next day,1,0,100,", "siege,business,before next day,1,1,100,",
                 f"{before}: the bank works a day later"),
                ("siege,body,after,1,1,0,0", "siege,body,after,1,0,0,1", f"{after}: Severio is dead"),
                ("siege,body,before the battle,1,1,0,0", "siege,body,before the battle,1,0,0,1",
                 "In the older game he was dead"),
                ("siege,again,1", "siege,again,0", "The next save"),
                ("siege,done", "siege,over", "The session")):
            with self.subTest(complaint):
                failed = [claim for claim, held, _ in met(other_words(self.log, old, other)) if held is False]
                self.assertEqual(len(failed), 1, failed)
                self.assertTrue(failed[0].startswith(complaint), failed)


class SaveTests(unittest.TestCase):
    def test_what_is_missing_is_said_before_anything_starts(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(session_siege, "RELEASE", Path(folder)), \
                patch.object(session_before, "folder", lambda: None):
            with self.assertRaisesRegex(ValueError, "no save of the first release"):
                live.play("siege")
            (Path(folder) / "saves").mkdir()
            (Path(folder) / "saves" / "Save1_x_WhiterunWorld_000001_x.ess").write_bytes(b"old")
            with self.assertRaisesRegex(ValueError, "live before"):
                live.play("siege")


if __name__ == "__main__":
    unittest.main()
