"""Older games go on with the bank in its house, in the simulated game. The packages of the earlier releases stay on the
PC that made them, so elsewhere most of this is skipped."""

from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from integration import esp, live, releases, session_before, session_moved
from integration.fake_people import Actor
from integration.session_moved import GAMES, PICTURES, TEST, met, saves
from integration.session_takeover import RELEASE
from integration.vm import native
from tests.test_integration_compile import creation_kit
from tests.whole_mod import altered, other_words, play, rewritten, without


def fetches_less(rows):
    """SIHouse does not know the first of the things that it has to fetch, which is the strongbox."""
    quest = rows["SIHouseQuest"]
    attached = esp.read_scripts(quest.kind, quest.first(b"VMAD"))
    del next(row for row in attached.scripts if row.name == "SIHouse").properties["Kept"][0]
    quest.fields = [(tag, esp.write_scripts(quest.kind, attached) if tag == b"VMAD" else data)
                    for tag, data in quest.fields]


@unittest.skipUnless(creation_kit() and RELEASE.is_dir() and session_before.RELEASE in releases.packages(),
                     "needs the Creation Kit and the packages of both earlier releases")
class RehearsalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.failed, log, _ = play("moved")
        cls.log = log.lower()

    def test_three_older_games_go_on(self):
        self.assertEqual(self.failed, [])
        self.assertEqual(self.log.count("|picture|"), len(GAMES) * len(PICTURES))
        self.assertIn("moved", live.STORIES)

    def test_a_broken_move_is_noticed(self):
        for title, change, complaint in (
                ("nobody fetches the strongbox", fetches_less, "strongbox, book and marks"),
                ("the gate stays open", without(0x1627, b"XLOC"), "the strongroom is locked"),
                ("he arrives on the steps", altered(
                    0x01A6F6, b"XTEL", lambda data: data[:8] + esp.numbers("2f", -303, 60) + data[16:]),
                 "the street door leads into the house")):
            with self.subTest(title):
                self.assertEqual([claim[:len(f"{game}: {complaint}")] for game, claim in zip(
                    GAMES, play("moved", change)[0])], [f"{game}: {complaint}" for game in GAMES])

    def test_one_coin_too_many_is_noticed(self):
        """The captain gives the crew its savings when the new rules begin."""
        with rewritten(lambda scripts: scripts["SIBranch"].function("Migrate"), 279, 280):
            failed, *_ = play("moved")
        self.assertEqual([claim.split(",")[0] for claim in failed],
                         ["first: every coin", "first: five days later the books"])

    def test_a_save_that_is_not_replaced_is_noticed_and_ends(self):
        with patch.object(TEST, "simulated", dict(clamp=True)):
            failed, log, _ = play("moved")
        self.assertIn("A new game was loaded, and then the older ones, one after another", failed)
        self.assertIn("moved,not_replaced,1", log.lower())

    def test_a_game_that_loads_nothing_is_noticed(self):
        def survive(self, game, killer: "Actor" = None):
            """As if the engine did something else after the player's death."""

        with patch.object(Actor, "Kill", native(survive)):
            failed, log, _ = play("moved")
        self.assertIn("A new game was loaded, and then the older ones, one after another", failed)
        self.assertIn("moved,not_replaced,0", log.lower())

    def test_every_claim_can_fail(self):
        thing = next(line for line in self.log.splitlines() if line.startswith("moved,thing,robbed,inside,0,1,"))
        away, turned = thing.split(","), thing.split(",")
        away[6], turned[7] = "300.0", "90.0"
        looks = [line for line in self.log.splitlines() if line.startswith("moved,look,carried,")]
        poorer = looks[1].rsplit(",", 6)
        for old, new, complaint in (
                ("moved,begin,1,", "moved,begin,2,", "A new game was loaded"),
                ("moved,moved,first,35,", "moved,moved,first,33,", "first: the bank has moved"),
                ("moved,where,carried,0,", "moved,where,carried,2,", "carried: he stands in the street"),
                ("moved,staff,robbed,arrival,1,1,1,1", "moved,staff,robbed,arrival,1,1,1,2", "robbed: Solveig, Sigga"),
                ("moved,staff,carried,day,1,1", "moved,staff,carried,day,1,0", "carried: Solveig, Sigga, Deputy are"),
                ("moved,law,first,0,0,1", "moved,law,first,0,0,0", "first: hours and law"),
                ("moved,law,carried,0,0,1,1,1", "moved,law,carried,0,0,1,1,0", "carried: hours and law"),
                ("moved,law,first,0,0,1,0,0,0,0", "moved,law,first,0,0,1,0,0,0,1", "first: a sheet"),
                (thing, ",".join(away), "robbed: strongbox"), (thing, ",".join(turned), "robbed: once somebody"),
                ("moved,law,robbed,2070,300", "moved,law,robbed,2070,0", "robbed: what he has stolen"),
                ("moved,back,robbed,0,0,2070", "moved,back,robbed,0,0,2000", "robbed: he pays"),
                ("moved,errand,carried,1,3,0,1", "moved,errand,carried,1,3,0,0", "carried: the journal"),
                ("moved,inside,first,1,", "moved,inside,first,0,", "first: the street door"),
                ("moved,business,robbed,100,", "moved,business,robbed,-1,", "robbed: a hundred"),
                (looks[1], f"{poorer[0]},9999," + ",".join(poorer[2:]), "carried: five days later"),
                ("robbed,44,books,", "robbed,44,books,1", "robbed: five days later"),
                ("moved,look,", "late,3\nmoved,look,", "No hour came late"),
                ("moved,where,again,1,", "moved,where,again,0,", "The next save"),
                ("moved,done", "moved,over", "The session")):
            with self.subTest(complaint, new=new[:60]):
                failed = [claim for claim, held, _ in met(other_words(self.log, old, new)) if held is False]
                self.assertEqual(len(failed), 1, failed)
                self.assertTrue(failed[0].startswith(complaint), failed)


class SaveTests(unittest.TestCase):
    def test_what_is_missing_is_said_before_anything_starts(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(session_moved, "RELEASE", Path(folder)), \
                patch.object(session_before, "folder", lambda: None):
            self.assertEqual(saves(), [None] * len(GAMES))
            with self.assertRaisesRegex(ValueError, "inside the bank of the first release"):
                live.play("moved")
            (Path(folder) / "saves").mkdir()
            (Path(folder) / "saves" / "Save2_x_SIWhiterunBranch_000001_x.ess").write_bytes(b"old")
            with self.assertRaisesRegex(ValueError, "live before"):
                live.play("moved")


if __name__ == "__main__":
    unittest.main()
