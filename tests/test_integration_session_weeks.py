"""The session "weeks", with the simulated game in place of Skyrim, and what its judge knows about these weeks.

A session takes nearly a minute here, so each class plays one."""

import functools
import unittest
from unittest.mock import patch

from integration import (assembly, esp, fake_ground, fake_inns, fake_payday, fake_pockets, guests, heap, land,  # noqa: F401
                         live, lodging, payday, rehearse, session_land, session_rooms, session_weeks)
from integration.build_counter import installed_game
from integration.session_weeks import FARMS, FULL, PICTURES, PLAN, RAIN, TOWNS, boards, met, shut, signs_of
from tests import whole_mod
from tests.test_integration_compile import creation_kit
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


class Together:
    """Several parts of the mod in the place of one, for as long as assembly.py does not know them."""

    def __init__(self, *parts):
        self.parts = parts

    def add(self):
        for part in self.parts:
            part.add()


NAMES = tuple(dict.fromkeys((*session_weeks.TEST.scripts, *land.SCRIPTS, *guests.SCRIPTS, *payday.SCRIPTS, *heap.SCRIPTS,
                             *lodging.SCRIPTS)))


@functools.lru_cache(maxsize=1)
def finished():
    """The mod with the paydays, the heap and the lodging, whether assembly.py knows them already or not."""
    data, stock, last = installed_game() / "Data", assembly.stock, guests.Guests

    def late(builder, inns):
        more = []
        if not hasattr(assembly, "payday"):
            builder.learn([{"name": name, "cell": f"{number:06X}"} for name, (number, _) in payday.WANTED.items()])
            more.append(payday.Payday(builder, assembly.plan("payday.json"), inns))
        more += [] if hasattr(assembly, "heap") else [heap.Heap(builder, data)]
        more += [] if hasattr(assembly, "lodging") else [lodging.Lodging(builder)]
        return Together(last(builder, inns), *more)

    with patch.object(guests, "Guests", late), patch.object(assembly, "stock", lambda data, site, more: stock(
            data, site, {**more, **payday.WANTED, **lodging.WANTED})):
        return assembly.build(data, rehearse.compiled(NAMES))


def play(*changes):
    with patch.object(whole_mod, "finished", finished), patch.object(session_weeks.TEST, "scripts", NAMES):
        return whole_mod.play("weeks", *changes)


class RuleTests(unittest.TestCase):
    """What the judge takes from fabric/, rooms.json and the plan. Nothing here needs the game."""

    def test_the_plan_finds_its_evenings_whatever_luck_a_land_has(self):
        """Within twelve evenings each farm has a payday with enough hands and coin, and there is a dull evening. A rain of
        gold on that one fills the room."""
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
            waited = 0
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
            self.assertGreater(max(after), FULL + 4, (luck, after))  # Homes. Several share a guest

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
        cls.failed, cls.log, _ = play()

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

        def at(kind, nth=0):
            return [i for i, (name, *_) in enumerate(PLAN) if name == kind][nth]

        def name(kind, nth=0):
            return session_weeks.title(at(kind, nth))

        inn, street = at("Mare", 1), at("Whiterun")
        guest, first = (next(row for row in lines if row.startswith(f"weeks,guest,{i},{look},") and row.split(",")[5] == "1")
                        for i, look in ((inn, 2), (at("Mare"), 0)))
        guest, first = (",".join(row.split(",")[1:5]) + "," for row in (guest, first))
        lies = f"rooms,{street},"
        for (old, new), complaint in (
                (other("land,", (4, "0")), "The land has joined on the first day"),
                (other("evening,7,", (2, "9")), "The player has seen every evening"),
                (other("evening,7,", (3, "20.5")), "No evening takes longer"),
                (other("evening,7,", (4, "0.03")), "Meanwhile the game runs smoothly"),
                (other("evening,7,", (6, "0")), "The guests have heard"),
                (other("purse,7,", (3, "999")), "After every evening each pocket"),
                (other("books,0,", (7, "77")), "Until the first payday the land lives"),
                (other(f"street,{inn},", (13, "7")), f"{name('Mare', 1)}: the street has the numbers"),
                (other(f"stop,{inn},", (6, "0.03"), ), "At every stop the next picture"),
                (other(f"stop,{at('Hulda')},", (11, "12")), "The bank is always on the same day"),
                (other(guest, (8, "2000.0")), f"{name('Mare', 1)}: Mare"),
                (other(first, (5, "0")), f"{name('Mare')}: Mare"),
                (other(f"loaded,{at('again')},", (3, "0")), f"{name('again')}: a save"),
                (other(lies, (3, "9"), (4, "9"), (5, "3"), (6, "3")), f"{name('Whiterun')}: as many"),
                (other(f"window,{at('Hulda')},", (4, "0")), f"{name('Hulda')}: the window opened"),
                (other(f"window,{at('Hulda')},", (13, "40")), f"{name('Hulda')}: as many lie there"),
                (other(f"window,{at('Hulda')},", (8, "-3")), f"{name('Hulda')}: buys Ale"),
                (other("journey,", (4, "5000.0")), f"{name('to Riften')}: the way takes hours"),
                (other(f"ready,{inn},", (5, "0")), f"{name('Mare', 1)}: the usher was done"),
                (other(f"line,{at('payday')},", (6, "1")), f"{name('payday')}: everybody had a turn"),
                (other(f"line,{at('payday')},", (4, "9999")), f"{name('payday')}: no coin is lost"),
                (other(f"hand,{at('payday')},0,", (7, "1")), f"{name('payday')}: whoever was paid has it"),
                (other(f"gold,{at('cache')},", (3, "19999")), f"{name('cache')}: all of it lies there"),
                (other(f"gold,{at('left')},", (3, "20000")), f"{name('left')}: people have taken some"),
                (other(f"rain,{at('rain')},", (4, "60")), f"{name('rain')}: every home of Whiterun"),
                (other(f"rain,{at('rain')},", (5, "30")), f"{name('rain')}: the Mare is full"),
                (other(f"beds,{at('beds')},", (4, "12")), f"{name('beds')}: every bed was for sale"),
                (other("done,", (2, "3")), "The session reached its end")):
            with self.subTest(complaint, new=new[:40]):
                failed = failures(other_words(self.log, old, new))
                self.assertEqual([title[:len(complaint)] for title in failed], [complaint])
        self.assertIn(f"{name('robbed')}: those behind the robbery got nothing", failures(
            self.log.lower().replace(f"weeks,line,{at('robbed')},", f"weeks,line,{at('robbed')},0,0,0,0,0,0\nweeks,line,99,")))


@unittest.skipUnless(creation_kit(), "needs the installed game and the Creation Kit")
class FaultTests(unittest.TestCase):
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
