"""The session "weeks", with the simulated game in place of Skyrim, and what its judge knows about these weeks.

A session takes nearly a minute here, so each class plays one."""

import math
import struct
import unittest
from unittest.mock import patch

from integration import esp, heap, live, session_land, session_rooms, session_weeks
from integration.fake_people import Actor
from integration.session_weeks import FARMS, PICTURES, PLAN, RAIN, TOWNS, boards, met, shut, signs_of
from records import iter_records
from tests import silence, whole_mod
from tests.test_integration_compile import creation_kit
from tests.test_integration_guests import idle
from tests.whole_mod import other_words


BOARDS = "as many rooms are boarded up as homes are gone"


def failures(log):
    return [title for title, held, _ in met(log) if held is False]


def poor_streets(log):
    """The claims about those streets of the plan where rooms have to be boarded up in the land of this log."""
    rows = [line.split(",")[2:] for line in log.lower().splitlines() if line.startswith("weeks,books,")]
    days = signs_of([list(map(int, row)) for row in rows])
    shown, stops = boards(days, set(days)), {int(row[2]): int(row[3]) for row in (
        line.split(",") for line in log.lower().splitlines()) if row[:2] == ["weeks", "stop"]}
    return [f"{session_weeks.title(i)}: {BOARDS}" for i, (kind, *_) in enumerate(PLAN)
            if kind in TOWNS and 0 not in shown[TOWNS.index(kind), stops[i]]]


def play(*changes):
    return whole_mod.play("weeks", *changes)


class RuleTests(unittest.TestCase):
    """What the judge takes from fabric/, rooms.json and the plan. Nothing here needs the game."""

    def test_the_plan_finds_its_evenings_whatever_luck_a_land_has(self):
        """Within twelve evenings each farm has a payday with enough hands and coin, and there is a dull evening. A rain of
        gold on that one brings at least half as many homes to the inn as the best evening until then, also if 20,000 coins
        have lain by the road to Riverwood since three days before."""
        rules = session_land.rules()
        for luck in range(1, 9):
            world = rules.moved(session_weeks.begins(), 0, luck)
            world.day()
            for farm in FARMS.values():
                waited = 0
                while world.payon[farm] != world.days + 1:
                    world.day()
                    waited += 1
                crew = [i for i in range(224, 464) if world.boss[i] == farm and world.owner[farm] != i]
                self.assertLess(waited, 12, (luck, farm))
                self.assertGreater(min(len(crew), world.laid[farm]), 2 if farm == FARMS["Chillfurrow"] else 1, (luck, farm))
                world.day()
            waited, best = 0, max(world.inn[:7])
            world.coin[510] += session_weeks.CACHE
            world.drop(16 + 9, session_weeks.CACHE)
            for _ in range(3):
                world.day()
            while world.sign[5] > 7 or any(world.payon[farm] == world.days + 1 for farm in range(16, 19)):
                world.day()
                waited += 1
            self.assertLess(waited, 12, luck)
            for home in range(224, 464):
                if world.town[home] == 0:
                    world.coin[510] += RAIN
                    world.gift(home, RAIN)
            after = []
            for _ in range(2):
                world.day()
                after.append(world.sign[5])
            self.assertGreaterEqual(2 * max(after), best, (luck, after))
            self.assertGreater(best, 14, luck)

    @unittest.skipUnless(creation_kit(), "needs Skyrim SE")
    def test_the_gold_falls_by_a_road_and_not_on_the_land_of_a_town(self):
        """Beside the stables of Whiterun it lay on the market for the books, because that piece of land belongs to the city.
        So 36 homes drank the town dry before the rain of gold came."""
        wanted, found, places = {session_weeks.ROAD, *session_weeks.COACHES}, {}, {}
        skyrim, world = creation_kit() / "Data" / "Skyrim.esm", None
        for row in iter_records([skyrim], {b"WRLD", b"CELL", b"REFR"}):
            number = int(row.key[-8:], 16)
            if row.kind == b"REFR":
                if number in wanted:
                    x, y = struct.unpack_from("<2f", row.fields[b"DATA"][0])
                    found[number] = math.floor((x + 200 * (number == session_weeks.ROAD)) / 4096), math.floor(y / 4096)
            elif row.kind == b"WRLD":
                world = number
            elif world == 0x3C and b"XCLC" in row.fields:
                places[struct.unpack("<2i", row.fields[b"XCLC"][0][:8])] = int.from_bytes(
                    row.fields.get(b"XLCN", [b""])[0], "little")
        towns = [int(heap.TOWNS[town][0], 16) for town in (0, 4)]
        self.assertEqual([places[found[number]] for number in session_weeks.COACHES], towns)
        self.assertEqual(places[found[session_weeks.ROAD]], 0)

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
        with silence.measured() as longest:
            cls.failed, cls.log, _ = play()
        cls.longest = longest[0]

    def test_every_claim_holds(self):
        self.assertIn("weeks", live.STORIES)
        self.assertEqual(self.failed, [])
        self.assertEqual(self.log.count("|picture|"), PICTURES)

    def test_it_never_looks_like_a_frozen_game(self):
        self.assertLess(self.longest[0], silence.MOST, self.longest[1])

    def test_on_the_payday_evening_some_come_after_the_player(self):
        """As in Skyrim: guests whom the game has never loaded are not there at the first look. If all were, nothing here would
        show that the usher fetches them."""
        i = [kind for kind, *_ in PLAN].index("Mare", 1)
        rows = [line.split(",") for line in self.log.lower().splitlines()]
        there = [int(row[4]) for row in rows if row[:3] == ["weeks", "entered", str(i)]]
        self.assertLess(there[0], there[-1])
        self.assertTrue([row for row in rows if row[:3] == ["weeks", "came", str(i)]])

    def test_on_the_second_evening_in_a_row_some_find_no_way_to_their_seat(self):
        """As in Skyrim. Here every third one does, and at the last look all of them sit."""
        i = len(PLAN) - 1 - [kind for kind, *_ in reversed(PLAN)].index("Mare")
        self.assertEqual(PLAN[i - 1][0], "Mare")
        rows = [line.split(",")[2:] for line in self.log.lower().splitlines() if line.startswith(f"weeks,guest,{i},")]
        up = {row[2] for row in rows if row[1] == "0" and row[4] == "1" and row[5] == "0"}
        down = {row[2] for row in rows if row[1] == "2" and row[5] == "3"}
        self.assertTrue(up & down, rows)

    def test_the_judge_reads_a_log_that_breaks_off_anywhere(self):
        lines = self.log.splitlines()
        for n in range(1, len(lines), 9):
            with self.subTest(n):
                self.assertTrue([title for title, held, _ in met("\n".join(lines[:n])) if held is False])
        for word in sorted({line.split(",")[1].lower() for line in lines if "|" not in line and line.count(",") > 1}):
            with self.subTest(word):
                list(met("\n".join(line for line in lines if f",{word}," not in line.lower()[:20])))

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

        def at(kind, nth=0):
            return [i for i, (name, *_) in enumerate(PLAN) if name == kind][nth]

        def name(kind, nth=0):
            return session_weeks.title(at(kind, nth))

        inn, street = at("Mare", 1), at("Whiterun")
        guest = next(row for row in lines if row.startswith(f"weeks,guest,{inn},2,") and row.split(",")[5] == "1")
        guest = ",".join(guest.split(",")[1:5]) + ","
        thin = line(f"stop,{at('Mare')},")  # An evening on which nobody has coin, and somebody is there all the same
        lies = f"rooms,{street},"
        for (old, new), complaint in (
                (other("land,", (4, "0")), "The land has joined on the first day"),
                (other("evening,7,", (2, "9")), "The player has seen every evening"),
                (other("evening,7,", (3, "60.5")), "No evening takes longer"),
                (other("evening,7,", (4, "0.03")), "Meanwhile the game runs smoothly"),
                (other("evening,7,", (6, "0")), "The guests have heard"),
                (other("purse,7,", (3, "999")), "After every evening each pocket"),
                (other("books,0,", (7, "77")), "Until the first payday the land lives"),
                (other(f"street,{inn},", (13, "7")), f"{name('Mare', 1)}: the street has the numbers"),
                (other(f"stop,{inn},", (6, "0.03"), ), "At every stop the next picture"),
                (other(f"stop,{at('Hulda')},", (11, "12")), "The bank is always on the same day"),
                (other(guest, (8, "2000.0")), f"{name('Mare', 1)}: Mare"),
                ((thin, f"{thin}\nweeks,guest,{at('Mare')},0,5,1,0,0,0.0,0.0,0.0"), f"{name('Mare')}: Mare"),
                (other(f"loaded,{at('again')},", (3, "0")), f"{name('again')}: a save"),
                (other(lies, (3, "9"), (4, "9"), (5, "3"), (6, "3")), f"{name('Whiterun')}: as many"),
                (other(f"window,{at('Hulda')},", (4, "0")), f"{name('Hulda')}: the window opened"),
                (other(f"window,{at('Hulda')},", (13, "40")), f"{name('Hulda')}: as many lie there"),
                (other(f"window,{at('Hulda')},", (8, "-3")), f"{name('Hulda')}: buys Ale"),
                (other("journey,", (4, "5000.0")), f"{name('to Riften')}: the way takes hours"),
                (other(f"ready,{inn},", (5, "0")), f"{name('Mare', 1)}: the usher was done"),
                (other(f"line,{at('payday')},", (6, "1")), f"{name('payday')}: everybody had a turn"),
                (other(f"line,{at('payday')},", (4, "9999")), f"{name('payday')}: no coin is lost"),
                (other(f"own,{at('payday')},", (3, "7")), f"{name('payday')}: no coin is lost"),
                (other(f"own,{at('payday')},", (4, "7")), f"{name('payday')}: the evening has emptied the bag"),
                ((line(f"entered,{inn},"), line(f"entered,{inn},") + f"\nweeks,came,{inn},5,4.0,-400.0,-20.0"),
                 f"{name('Mare', 1)}: whoever comes later"),
                (other(f"hand,{at('payday')},0,", (7, "1")), f"{name('payday')}: whoever was paid has it"),
                (other(f"gold,{at('cache')},", (3, "19999")), f"{name('cache')}: all of it lies there"),
                (other(f"gold,{at('cache')},", (5, "0")), f"{name('cache')}: that place counts as a road"),
                (other(f"gold,{at('left')},", (3, "20001")), f"{name('left')}: as much lies there"),
                (other(f"rain,{at('rain')},", (4, "60")), f"{name('rain')}: every home of Whiterun"),
                (other(f"rain,{at('rain')},", (5, "99")), f"{name('rain')}: on that evening or the next"),
                (other(f"beds,{at('beds')},", (4, "12")), f"{name('beds')}: no bed is left"),
                (other(f"beds,{at('beds')},", (5, "0")), f"{name('beds')}: no bed is left"),
                (other("done,", (2, "3")), "The session reached its end")):
            with self.subTest(complaint, new=new[:40]):
                failed = failures(other_words(self.log, old, new))
                self.assertEqual([title[:len(complaint)] for title in failed], [complaint])
        old, new = other(f"beds,{at('beds')},", (3, "0"))  # Strangers had taken all of them before
        self.assertEqual(failures(other_words(self.log, old, new)), [])
        self.assertIn(f"{name('robbed')}: those behind the robbery got nothing", failures(
            self.log.lower().replace(f"weeks,line,{at('robbed')},", f"weeks,line,{at('robbed')},0,0,0,0,0,0\nweeks,line,99,")))


@unittest.skipUnless(creation_kit(), "needs the installed game and the Creation Kit")
class FaultTests(unittest.TestCase):
    def test_guests_who_stand_before_a_free_seat_are_noticed(self):
        """A planted fault: the usher does nothing for them. So it was in Skyrim on 27 December 2026."""
        with idle("SIUsher", "Help"):
            failed, *_ = play()
        self.assertTrue(failed)
        self.assertEqual([claim for claim in failed if not claim.endswith((
            "everybody who wants a seat has one", "nobody stands still where a seat is free"))], [])

    def test_guests_whom_no_new_package_sets_going_are_noticed(self):
        """A planted fault: the usher sends them aside, and they do not hear it. In Skyrim they did, but only two have been
        seen, so the session has to tell the one from the other."""
        choose = Actor._choose
        with patch.object(Actor, "_choose", lambda who, game: None if who.stands else choose(who, game)):
            failed, log, _ = play()
        self.assertEqual({claim.rpartition(": ")[2] for claim in failed}, {
            "everybody who wants a seat has one", "nobody stands still where a seat is free"})
        self.assertNotRegex(log.lower(), r"weeks,guest,\d+,\d,\d+,1,3,")  # None of them stands aside

    def test_a_part_that_nobody_tells_about_the_evening_is_noticed(self):
        """What only the whole can show: each part works by itself, but the street does not know two of them. Then the
        shops know nothing of the land, and no room is ever boarded up. Which streets show it follows from the land with
        which every game begins."""
        def forgotten(rows):
            quest = rows["SIStreetQuest"]
            attached = esp.read_scripts(quest.kind, quest.first(b"VMAD"))
            for name in ("Wares", "Rooms"):
                del attached.scripts[0].properties[name]
            script = esp.write_scripts(quest.kind, attached)
            quest.fields = [(tag, script if tag == b"VMAD" else data) for tag, data in quest.fields]

        failed, log, _ = play(forgotten)
        poor = poor_streets(log)
        self.assertTrue(poor, "no street of the plan has empty homes, so the session would not notice it")
        for kind in ("Hulda", "Balimund"):
            i = [name for name, *_ in PLAN].index(kind)
            self.assertIn(f"{session_weeks.title(i)}: the player has traded there", failed)
        self.assertEqual([claim for claim in failed if BOARDS in claim], poor)
        self.assertEqual([claim for claim in failed if "Mare" in claim or "Bee" in claim or "numbers" in claim], [])


if __name__ == "__main__":
    unittest.main()
