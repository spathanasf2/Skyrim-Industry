"""A day and a night in the bank's house, with the simulated game in place of Skyrim."""

from fractions import Fraction
import unittest
from unittest.mock import patch

from integration import esp, house, live, session_house
from integration.session_heist import Round
from integration.session_house import PEOPLE, STOPS, met
from tests.test_integration_compile import creation_kit
from tests.test_integration_session_heist import loses
from tests.whole_mod import altered, cellar, floor, other_words, play, without


def wider(data):
    """The place of a package reaches further."""
    return data[:8] + esp.numbers("I", 170)


def days_without(*packages):
    """Severio's days without some of what the quest of the house has him do."""
    def change(rows):
        gone = [esp.numbers("I", rows[name].id if name in rows else int(name, 16)) for name in packages]
        quest = rows["SIHouseQuest"]
        quest.fields = [(tag, data) for tag, data in quest.fields if tag != b"ALPC" or data not in gone]
    return change


@unittest.skipUnless(creation_kit(), "needs the installed game and the Creation Kit")
class HouseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.failed, cls.log, cls.game = play("house")

    def test_every_claim_holds_whatever_the_scripts_have_to_wait_for(self):
        self.assertEqual(self.failed, [])
        self.assertEqual(self.log.count("|picture|"), len(STOPS) + len(session_house.ALSO))
        self.assertIn("house", live.STORIES)
        for options in (dict(frame=Fraction(16, 1000)), dict(pace=Fraction(1, 60), seed=1)):
            with self.subTest(**options):
                self.assertEqual(play("house", **options)[0], [])

    def test_a_broken_house_is_noticed(self):
        for title, change, complaints in (
                ("Solveig's place at the counter reaches to her bed", altered("SIPackCounter", b"PLDT", wider),
                 ["Solveig gets up"]),
                ("she never goes to bed", loses("SIClerk", "SIPackSleep"),
                 ["At midnight Solveig", "And there she sleeps", "Solveig gets up"]),
                ("Sigga has no bench", loses("SISigga", "SIPackBench"), ["At seven Sigga", "Sigga comes"]),
                ("Ketil forgets the coin", loses("SIKetil", "SIPackCoin"), ["At six Ketil"]),
                ("Brokk does not ask", loses("SIBrokk", "SIPackAsk"), ["Brokk waits"]),
                ("Severio stands still all day", days_without(*house.DAYS), ["By day Severio"]),
                ("the trapdoor stays open", without(0x1668, b"VMAD"), ["After the visit both"]),
                ("anybody can pick the trapdoor", altered(0x1668, b"XLOC", lambda data: b"\1" + data[1:]),
                 ["The trapdoor is locked for adepts"]),
                ("the ladder leads back into the hall", altered(0x1669, b"XTEL", lambda data: data[:4] + esp.numbers(
                    "3f", -186, 0, 34) + data[16:]), ["up: the ladder", "up again: the ladder"]),
                ("the gate stays open", without(0x1627, b"VMAD"), ["Left open, it shuts"]),
                ("anybody can pick the gate", altered(0x1627, b"XLOC", lambda data: b"\1" + data[1:]),
                 ["The strongroom is locked for adepts"]),
                ("the compass does not know the bank", without(0xF56, b"XMRK", b"XRDS", b"FNAM", b"TNAM"),
                 ["Then it is on the map"])):
            with self.subTest(title):
                failed, *_ = play("house", change)
                self.assertEqual([claim[:len(complaint)] for claim, complaint in zip(failed, complaints)], complaints)
                self.assertEqual(len(failed), len(complaints), failed)

    def test_a_door_that_leads_onto_the_steps_is_noticed(self):
        """The first arrival in the running game was 55 units further, because he slid down there."""
        change = altered(0x01A6F6, b"XTEL", lambda data: data[:8] + esp.numbers("2f", -303, 60) + data[16:])
        self.assertEqual({claim[:14] for claim in play("house", change)[0]}, {"The door leads"})

    def test_a_guard_who_only_stands_is_noticed(self):
        with patch.object(Round, "WAITS", (10_000,) * 3):
            failed, *_ = play("house")
        self.assertEqual([claim[:12] for claim in failed], ["Skarde walks"])

    def test_every_claim_can_fail(self):
        walks = [line for line in self.log.lower().splitlines() if line.startswith("house,walk,")]
        evening, morning = (next(line for line in walks if f",{title}," in line) for title in ("evening", "morning"))

        def elsewhere(line, who, *place):
            row = line.split(",")
            at = 5 + 3 * PEOPLE.index(who)
            return ",".join((*row[:at], *place, *row[at + 3:]))

        for old, new, complaint in (
                ("house,mover,32,1", "house,mover,33,1", "The bank is in its house"),
                ("house,stands,0,1,1", "house,stands,0,1,0", "The house stands"),
                ("house,compass,before,0", "house,compass,before,1", "Nobody knows the bank"),
                ("house,compass,after,1,1", "house,compass,after,1,0", "Then it is on the map"),
                ("house,door,day,11.004861,0,0", "house,door,day,11.004861,0,1", "day: the street door"),
                ("house,door,opening time,7.8", "house,door,opening time,8.8", "opening time: the street door"),
                ("house,use,in,1", "house,use,in,0", "The door leads in, "),
                ("house,use,out,0,23549", "house,use,out,0,24549", "The door leads out"),
                ("house,stop,the office,110", "house,stop,the office,-110", "The player can stand"),
                ("house,stop,the counter,-300.000000,60.000000,60.000000,50",
                 "house,stop,the counter,-300.000000,60.000000,60.000000,15", "Where customers go"),
                ("house,business,300,100,200,", "house,business,300,100,200,1", "300 go in"),
                ("house,gate,at first,1,3,50", "house,gate,at first,1,3,25", "The strongroom"),
                ("house,gate,left open,0,1", "house,gate,left open,0,3", "Unlocked, it opens"),
                ("house,gate,later,1", "house,gate,later,0", "Left open"),
                (evening, elsewhere(evening, "Ketil", "1", "-338.0", "140.0"), "At six Ketil"),
                (evening, elsewhere(evening, "Solveig", "1", "-338.0", "140.0"), "Solveig stays"),
                (evening, elsewhere(evening, "Sigga", "0", "-312.0", "-66.0"), "At seven Sigga"),
                (morning, elsewhere(morning, "Brokk", "0", "12800.0", "-5960.0"), "Brokk waits"),
                (morning, elsewhere(morning, "Sigga", "1", "-312.0", "-66.0"), "Sigga comes"),
                (morning, elsewhere(morning, "Solveig", "1", "-338.0", "262.0"), "Solveig gets up"),
                ("house,stop,the cellar,272.000000,372.000000,-2998", "house,stop,the cellar,272.000000,372.000000,68",
                 "The player can stand"),
                ("house,hatch,at first,1,1", "house,hatch,at first,1,0", "The trapdoor is locked"),
                ("house,hatch,left open,0,0", "house,hatch,left open,0,1", "Unlocked from above"),
                ("house,hatch,later,1,1", "house,hatch,later,0,0", "After the visit both"),
                ("house,climb,down,1,272.000000,372.000000,-2998", "house,climb,down,1,272.000000,372.000000,68",
                 "down: the trapdoor"),
                ("house,climb,up again,1,195", "house,climb,up again,1,372", "up again: the ladder"),
                ("house,door,closed above him,20.", "house,door,closed above him,19.", "The bank had closed"),
                ("house,opens,1", "house,opens,0", "Whoever stands before the strongbox"),
                ("house,owner,alone,0,1", "house,owner,alone,0,0", "And he has the key"),
                ("house,owner,alone,0,1,1", "house,owner,alone,0,1,0", "At five in the morning"),
                ("house,owner,seen,0,1,1", "house,owner,seen,0,1,0", "Whoever visits him"),
                ("house,done,2", "house,over,2", "The session")):
            with self.subTest(complaint, new=new[:80]):
                failed = [title for title, held, _ in met(other_words(self.log, old, new)) if held is False]
                self.assertEqual(len(failed), 1, failed)
                self.assertTrue(failed[0].startswith(complaint), failed)

    def test_severio_has_to_be_out_by_day(self):
        """This is asked more than once."""
        log = self.log.lower()
        self.assertGreater(log.count("by day,0,1,0"), 1)
        failed = [title for title, held, _ in met(log.replace("by day,0,1,0", "by day,0,1,1")) if held is False]
        self.assertEqual([title[:14] for title in failed], ["By day Severio"])

    def test_a_game_that_ends_when_he_is_seen_and_a_wrong_turn_are_noticed(self):
        """Both have happened."""
        lines = self.log.splitlines()
        seen = next(i for i, line in enumerate(lines) if line.lower().startswith("house,owner,seen"))
        failed = [title for title, held, _ in met("\n".join(lines[:seen + 1])) if held is False]
        self.assertIn("Whoever visits him then finds him, and the game goes on", failed)
        road = next(i for i, line in enumerate(lines) if line.lower().startswith("house,stop,the house from the road,"))
        lines[road] = lines[road].rpartition(",")[0] + ",3.0"
        failed = [title for title, held, _ in met("\n".join(lines)) if held is False]
        self.assertEqual(failed, ["And he looks the way he should"])

    def test_an_empty_log_fails_all_that_can_fail(self):
        claims = [(title, held) for title, held, _ in met("") if held is not None]
        self.assertEqual([title for title, held in claims if held], ["No hour came late"])


class PlaceTests(unittest.TestCase):
    def test_the_player_stands_on_the_floor_of_the_house(self):
        for title, ((east, north, height, _), _) in STOPS.items():
            if abs(east) < 1000 and "farm" not in title:
                with self.subTest(title):
                    level = (cellar if height < session_house.CELLAR + 100 else floor)(east, north)
                    self.assertLess(abs(level - height), 10)

    def test_somebody_small_looks_at_the_strongbox(self):
        for title in (session_house.CLOSE, session_house.OPENED):
            eyes = STOPS[title][0][2] - session_house.CELLAR + session_house.EYES * session_house.SIZE
            self.assertTrue(session_house.BOX[0] < eyes < session_house.BOX[1], eyes)


if __name__ == "__main__":
    unittest.main()
