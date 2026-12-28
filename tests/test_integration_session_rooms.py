"""The session "rooms", with the simulated game in place of Skyrim."""

from fractions import Fraction
import struct
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from integration import live, session_rooms
from integration.session_rooms import PICTURES, PLAN, met
from tests import silence, whole_mod
from tests.test_integration_compile import creation_kit
from tests.test_integration_rooms import whole
from tests.whole_mod import altered, other_words, rewritten


def play(*changes, **options):
    with patch.object(whole_mod, "finished", whole):
        return whole_mod.play("rooms", *changes, **options)


def number(name):
    """The number of a thing in some room."""
    return next(int(row["id"], 16) for town in PLAN.values() for _, rows in town for row in rows if row["name"] == name)


@unittest.skipUnless(creation_kit(), "needs the installed game and the Creation Kit")
class RoomTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.failed, cls.log, cls.game = play()

    def test_every_claim_holds_whatever_the_scripts_have_to_wait_for(self):
        self.assertEqual(self.failed, [])
        self.assertEqual(self.log.count("|picture|"), PICTURES)
        self.assertIn("rooms", live.STORIES)
        for options in (dict(frame=Fraction(16, 1000)), dict(pace=Fraction(1, 60), seed=1)):
            with self.subTest(**options):
                self.assertEqual(play(**options)[0], [])

    def test_even_eight_slow_turns_never_look_like_a_frozen_game(self):
        """They take three minutes, and session.py closes the game after two without a line. Here the rooms look around only
        every fifty seconds, so the last turns do not help either."""
        def look(scripts):
            return scripts["SIRooms"].states[""]["onupdate"] if "SIRooms" in scripts else SimpleNamespace(code=[])

        with rewritten(look, 15.0, 50.0), silence.measured() as longest:
            failed, log, _ = play()
        self.assertEqual(failed, ["Whiterun with 50 homes: 0 rooms are boarded up"])
        self.assertIn("rooms,turned,0,8,", log.lower())
        self.assertLess(longest[0][0], silence.MOST, longest[0][1])

    def test_every_quarter_turn_has_room_for_a_look(self):
        """The player turned every sixteen seconds at first, and on 27 December 2026 one of nine rooms was still wrong after
        four turns. With a picture every 24 ms the old rhythm writes the same line here."""
        def change(scripts):
            return scripts["SIRoomsTest"].states[""]["change"] if "SIRoomsTest" in scripts else SimpleNamespace(code=[])

        slow = dict(frame=Fraction(24, 1000))
        self.assertEqual(play(**slow)[0], [])
        with rewritten(change, 22.5, 16.0), rewritten(change, 8, 4):
            failed, log, _ = play(**slow)
        self.assertEqual(failed, ["Whiterun with 50 homes: 0 rooms are boarded up"])
        self.assertIn("rooms,state,0,50,12,9,4,1,1,11,11", log.lower())

    def test_a_lamp_that_burns_in_an_empty_room_is_noticed(self):
        change = altered(number("MareAtticLamp1"), b"XESP", lambda data: data[:4] + struct.pack("<I", 1))
        failed, *_ = play(change)
        self.assertIn("The boards outlive a save, a death and a load", failed)
        self.assertEqual([claim for claim in failed if "Riften" in claim], [])

    def test_boards_that_appear_before_somebody_are_noticed(self):
        with rewritten(lambda scripts: scripts["SIRooms"].states[""]["behind"], -0.17, 9.0):
            failed, *_ = play()
        self.assertTrue(failed)
        self.assertEqual([claim for claim in failed if not claim.endswith("waits until they turn round")], [])

    def test_every_claim_can_fail(self):
        land = next(line for line in self.log.lower().splitlines() if line.startswith("rooms,land,"))
        for old, new, complaint in (
                (land, land.rpartition(",")[0] + ",13", "Whiterun shows the"),
                ("rooms,elsewhere,37,12,12,0", "rooms,elsewhere,37,12,12,1", "A town in which nobody is"),
                ("rooms,indoors,19,12", "rooms,indoors,19,11", "While the player is indoors"),
                ("rooms,state,1,66,", "rooms,lost,1,66,", "Both towns went through every state"),
                ("rooms,near,0,2,night,12", "rooms,near,0,2,night,11", "With few homes the boards"),
                ("rooms,loaded,1", "rooms,loaded,0", "The boards outlive a save"),
                ("rooms,pace,few,", "rooms,pace,few,1", "Boards do not make the picture slower"),
                (f"rooms,done,{PICTURES}", "rooms,done,1", "The session reached its end")):
            with self.subTest(complaint):
                failed = [title for title, held, _ in met(other_words(self.log, old, new)) if held is False]
                self.assertEqual([title[:len(complaint)] for title in failed], [complaint])

    def test_an_empty_log_fails_all_that_can_fail(self):
        self.assertEqual([title for title, held, _ in met("") if held], [])


if __name__ == "__main__":
    unittest.main()
