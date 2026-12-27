"""The session "weeks", with the simulated game in place of Skyrim, and what its judge knows about the two weeks.

A session takes nearly a minute here, so each class plays one."""

import unittest

from integration import esp, live, session_rooms, session_weeks
from integration.session_guests import come
from integration.session_weeks import INNS, LAST, PAYDAYS, PICTURES, PLAN, TOWNS, boards, lived, met, shut
from tests import whole_mod
from tests.test_integration_compile import creation_kit
from tests.whole_mod import other_words


BOARDS = "as many rooms are boarded up as homes are gone"


def failures(log):
    return [title for title, held, _ in met(log) if held is False]


def poor_streets(log):
    """The claims about those streets of the plan where rooms have to be boarded up in the land of this log."""
    first = next(row for row in log.lower().splitlines() if row.startswith("weeks,land,"))
    joined, luck, _ = map(int, first.split(",")[2:])
    shown = boards(lived(joined, luck), set(range(LAST + 1)))
    return [f"{session_weeks.title(i)}: {BOARDS}" for i, (kind, *_) in enumerate(PLAN)
            if kind in TOWNS and 0 not in shown[TOWNS.index(kind), session_weeks.day_of(i)]]


class RuleTests(unittest.TestCase):
    """What the judge takes from fabric/, rooms.json and the plan. Nothing here needs the game."""

    def test_the_plan_has_a_payday_and_a_thin_evening_at_each_inn_whatever_luck_a_land_has(self):
        nights = {name: [session_weeks.day_of(i) for i, (kind, *_) in enumerate(PLAN) if kind == name] for name in INNS}
        for luck in range(1, 13):
            days = lived.__wrapped__(0, luck)
            self.assertEqual(list(days), list(range(LAST + 1)))
            for name, town in zip(INNS, TOWNS):
                full, thin = ([come(days[day][town, "Inn"]) for day in nights[name]
                               if (day % 7 == PAYDAYS[name]) == pay] for pay in (True, False))
                self.assertTrue(full and thin and min(full) > max(thin), (luck, name, full, thin))

    def test_a_room_stays_boarded_up_until_two_homes_more_are_there(self):
        few, full = session_rooms.FEW[0], session_rooms.FULL[0]
        none = frozenset()
        self.assertEqual(shut(0, none, few[0] + 1), none)
        self.assertEqual(shut(0, none, few[0]), {0})
        self.assertEqual(shut(0, {0}, few[0] + 1), {0})
        self.assertEqual(shut(0, {0}, few[0] + 2), none)
        self.assertEqual(shut(0, frozenset(range(len(few))), full), none)
        for homes in range(full + 1):
            self.assertEqual(len(shut(0, none, homes)), session_rooms.boarded(0, homes))

    def test_evenings_that_nobody_has_waited_for_may_have_shown_themselves_or_not(self):
        few = session_rooms.FEW[0][0]
        days = {day: {("Whiterun", "Homes"): homes, ("Riften", "Homes"): 66}
                for day, homes in enumerate((few + 1, few, few + 1, few + 1))}
        self.assertEqual([boards(days, {0, 1, 2, 3})[0, day] for day in range(4)], [{0}, {1}, {1}, {1}])
        self.assertEqual([boards(days, {0, 2, 3})[0, day] for day in range(4)], [{0}, {0, 1}, {0, 1}, {0, 1}])

    def test_an_empty_log_fails_all_that_can_fail(self):
        self.assertEqual([title for title, held, _ in met("") if held], [])


@unittest.skipUnless(creation_kit(), "needs the installed game and the Creation Kit")
class SessionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.failed, cls.log, _ = whole_mod.play("weeks")

    def test_every_claim_holds(self):
        self.assertIn("weeks", live.STORIES)
        self.assertEqual(self.failed, [])
        self.assertEqual(self.log.count("|picture|"), PICTURES)

    def test_every_claim_can_fail(self):
        lines = self.log.lower().splitlines()

        def line(start):
            return next(row for row in lines if row.startswith(f"weeks,{start}"))

        def other(start, *changes):
            """A line and the same with other words at some places. The word after weeks has the number 1."""
            words = line(start).split(",")
            for place, word in changes:
                words[place] = word
            return line(start), ",".join(words)

        inn = PLAN.index(("Mare", 2, session_weeks.EVENING))
        guest, after = f"guest,{inn},2,3,", f"guest,{inn + 1},2,3,"
        street, window, way = f"rooms,{inn - 1},", f"window,{inn + 2},", PLAN.index(("to Riften", 0, 0))
        for (old, new), complaint in (
                (other("land,", (4, "0")), "The land has joined on the first day"),
                (other("evening,7,", (2, "8")), "The player has seen every evening"),
                (other("evening,7,", (3, "20.5")), "No evening takes longer"),
                (other("evening,7,", (4, "0.03")), "Meanwhile the game runs smoothly"),
                (other("evening,7,", (6, "0")), "The guests have heard"),
                (other(f"street,{inn},", (12, "7")), "Day 2 the Mare: the street has the numbers"),
                (other(f"stop,{way},", (3, "3")), "Day 2 to Riften: the street has the numbers"),
                (other(f"stop,{way},", (6, "0.03")), "At every stop the next picture"),
                (other(f"stop,{inn},", (11, "12")), "The bank is always on the same day"),
                (other(guest, (8, "2000.0")), "Day 2 the Mare: Mare"),
                (other(after, (8, "2000.0")), "Day 2 the Mare after the load: Mare"),
                # On a thin evening nobody may be missing. On a full one one in seven may, as Skyrim has shown
                (other("guest,0,0,3,", (5, "0")), "Day 1 the Mare: Mare"),
                (other(f"loaded,{inn + 1},", (3, "0")), "Day 2 the Mare after the load: a save"),
                (other(street, (3, "9"), (4, "9"), (5, "3"), (6, "3")), "Day 1 the street of Whiterun: as many"),
                (other(street, (4, str(int(line(street).split(",")[4]) + 1))), "Day 1 the street of Whiterun: as many"),
                (other(window, (4, "0")), "Day 2 the window of Hulda: the window opened"),
                (other(window, (13, "40")), "Day 2 the window of Hulda: as many lie there"),
                (other(window, (14, "11")), "Day 2 the window of Hulda: as many lie there"),
                (other(window, (8, "-3")), "Day 2 the window of Hulda: buys Ale"),
                (other("journey,", (4, "5000.0")), "Day 2 to Riften: the way takes hours"),
                (other("dealt,", (3, "0")), "The shops have counted"),
                (other(f"ready,{inn},", (5, "0")), "Day 2 the Mare: the usher was done"),
                (other("done,", (2, "3")), "The session reached its end")):
            with self.subTest(complaint, new=new[:40]):
                failed = failures(other_words(self.log, old, new))
                self.assertEqual([title[:len(complaint)] for title in failed], [complaint])
        slow = "\n".join(",".join((*row.split(",")[:6], "0.019", *row.split(",")[7:]))
                         if row.startswith(f"weeks,stop,{inn},") else row for row in lines)
        self.assertEqual(failures(slow), ["Mare: a full evening costs less than a millisecond a picture"])


@unittest.skipUnless(creation_kit(), "needs the installed game and the Creation Kit")
class FaultTests(unittest.TestCase):
    def test_a_part_that_nobody_tells_about_the_evening_is_noticed(self):
        """What only the whole can show: each part works by itself, but the street does not know two of them. Then no
        room is ever boarded up. Which streets show it follows from the land with which every game begins."""
        def forgotten(rows):
            quest = rows["SIStreetQuest"]
            attached = esp.read_scripts(quest.kind, quest.first(b"VMAD"))
            for name in ("Wares", "Rooms"):
                del attached.scripts[0].properties[name]
            script = esp.write_scripts(quest.kind, attached)
            quest.fields = [(tag, script if tag == b"VMAD" else data) for tag, data in quest.fields]

        failed, log, _ = whole_mod.play("weeks", forgotten)
        poor = poor_streets(log)
        self.assertTrue(poor, "no street of the plan has empty homes, so the session would not notice it")
        shelf = "as many lie there as the price allows, and each good has one price"
        for complaint in (f"Day 2 the window of Hulda: {shelf}", f"Day 3 the window of Balimund: {shelf}",
                          "The shops have counted what was bought"):
            self.assertIn(complaint, failed)
        self.assertEqual([claim for claim in failed if BOARDS in claim], poor)
        self.assertEqual([claim for claim in failed if "Mare" in claim or "Bee" in claim or "numbers" in claim], [])


if __name__ == "__main__":
    unittest.main()
