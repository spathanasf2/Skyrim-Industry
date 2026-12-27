"""Pay in person at two farms: the records, the places on the installed game, and whole paydays in the simulated game.

The real clock turns every evening with the real rules of the land. Most tests compare two lives of it: what somebody
saw in the street must not make a difference for the books. fake_payday.py has what the simulated game needs."""

from fractions import Fraction
import functools
import hashlib
from itertools import accumulate
import math
from pathlib import Path
import shutil
import struct
import tempfile
import unittest
from unittest.mock import patch

from integration import assembly, esp, navmesh, payday, pex, rehearse, releases, session_payday, takeover
from integration.branch_plugin import NAME, SCRIPTS
from integration.fake_talk import speak_to
from records import iter_records
from tests import silence, whole_mod
from tests.test_integration_compile import creation_kit


PLAN = assembly.plan("payday.json")
CHILL, PELAGIA, HOME0, PLAYER = 18, 17, 224, 510


def built():
    """The whole mod without its scripts, and those by name."""
    return whole_mod.finished(), rehearse.compiled(SCRIPTS)


class Books:
    """The rows of a script by the names that Papyrus gives them."""

    def __init__(self, thing, script="sifabric"):
        self.values = thing.scripts[script].values

    def _key(self, name):
        return next(key for key in self.values if key[1] in (f"::{name}_var".lower(), name.lower()))

    def __getitem__(self, name):
        return self.values[self._key(name)]

    def __setitem__(self, name, value):
        self.values[self._key(name)] = value


@functools.lru_cache(maxsize=1)
def curious():
    """The same mod, but whoever has something to do with the pay stops for a fight, as when Skyrim played it."""
    files = built()[0]
    contents = esp.load(files[NAME])
    rows = {row.name: row for row in contents.records}
    for name in (*payday.IDS, *payday.names(PLAN)):
        if name.startswith("SIPack"):
            whole_mod.altered(name, b"PKDT", lambda data: data[:8] + bytes([data[8] | payday.WATCHES]) + data[9:])(rows)
    return {**files, NAME: esp.dump(contents)}


@functools.lru_cache(maxsize=1)
def eve():
    """The game on the evening on which both farms have counted out the coin for tomorrow, with the player far away. The
    land decides by itself when that is and who works where. So that every land will do, the farms get six and four hands
    and coin on the evening before."""
    files, scripts = built()
    game = rehearse.world(files, scripts, creation_kit() / "Data" / "Skyrim.esm", clamp=True).game
    game.settle()
    game.leave()
    one = Farm(CHILL, game)
    one.evening()
    books, land_ = one.books, game.find("SIFabricBooks")
    busy = {CHILL, PELAGIA}
    for farm, many in ((CHILL, 6), (PELAGIA, 4)):
        books["mPayon"][farm] = books["sDays"] + 2
        books["mCoin"][farm] += 1000
        for home in one.staff(farm)[many:]:
            game.call(land_, "Leave", home)
        for home in range(HOME0, HOME0 + 240):
            here = books["mTown"][home] == 0 and books["mAway"][home] <= books["sDays"]
            if len(one.staff(farm)) < many and here and books["mBoss"][home] not in busy and (
                    home not in books["mOwner"]):
                if books["mBoss"][home] >= 0:
                    game.call(land_, "Leave", home)
                game.call(land_, "Hire", home, farm)
        for home in one.staff(farm):  # A whole week is owed. New hands are paid out of the till
            books["mSeen"][home] = books["mPayon"][farm] - 7
    one.evening()
    return game


SPOILED = {}  # Scripts with a mistake, for as long as a test plants one


class Farm:
    """One of the two farms in the finished mod, from the evening on which the coin is counted out."""

    def __init__(self, farm=CHILL, game=None):
        self.plan = next(row for row in PLAN["farms"] if row["farm"] == farm)
        self.farm, self.name = farm, self.plan["name"]
        self.take(game or eve().load({**built()[1], **SPOILED}.values() if SPOILED else None))

    def take(self, game):
        """The same farm in another game, for example one that has been loaded."""
        self.game = game
        self.wilds, self.city = game.find("stock 000D74"), game.find("stock 01A270")
        self.payer = game.find("stock 09CCDA" if self.farm == CHILL else "stock 02C927")
        self.books = Books(game.find("SIFabricBooks"))
        self.bag = Books(game.find(f"SIPayday{self.name}"), "sipaybag")
        self.line = Books(game.find(f"SIPayline{self.name}"), "sipayline")
        self.purse = Books(game.find(f"SIPayline{self.name}").aliases[0], "sipayer")
        self.people = Books(game.find("SIUsherQuest"), "siusher")["People"]
        self.till = game.find("REFR 001E01")

    # Time

    @property
    def hour(self):
        return float(self.game.clocks["game"]) % 24

    def at(self, hour):
        """Let the game run until the next time that the clock shows this hour."""
        self.game.play(Fraction((hour - self.hour) % 24 or 24).limit_denominator(3600))
        return self

    def evening(self):
        """Until the books have reckoned the next evening, and the street has heard of it."""
        before = self.books["sDays"]
        self.at(19.3)
        while self.books["sDays"] == before or self.books["sPhase"] != 4:
            self.game.play(Fraction(1, 60))
        self.game.play(Fraction(1, 20))
        return self

    def turns(self, many, hour=18.5):
        """Until so many have had their turn."""
        while self.line["Next"] < many:
            if self.hour > hour:
                raise AssertionError(f"only {self.line['Next']} had their turn by {self.hour:.2f}")
            self.game.play(Fraction(1, 1200))
        return self

    # People

    def go(self, x=300, y=-300):
        """The player comes to the desk, or stands so far from it."""
        desk = self.plan["desk"]
        self.game.player.arrive(self.game, self.wilds, (desk[0] + x, desk[1] + y, desk[2]))
        self.game.settle()
        return self

    def staff(self, farm):
        """The homes that work at a farm, without its master."""
        return [home for home in range(HOME0, HOME0 + 240)
                if self.books["mBoss"][home] == farm and home != self.books["mOwner"][farm]]

    def hands(self):
        """What each home that this farm pays in the line has to get."""
        books = self.books
        return {home: books["mDue"][self.farm] * (books["mPayon"][self.farm] - books["mSeen"][home]) // 7
                - books["mEarly"][home] for home in self.staff(self.farm)}

    def gold(self, who):
        return who.items.get(self.game.gold, 0)

    def crew(self):
        return self.line["Hands"][:self.line["Many"]]

    def told(self):
        return self.line["Told"][:self.line["Many"]]

    def bags(self):
        """Which of the three bags beside the desk can be seen."""
        return [i for i, bag in enumerate(self.line["Bags"]) if not bag.disabled]

    def works_with(self, who):
        """The package of ours that leads somebody, or None."""
        name = who.current.name if who.current else ""
        return name.removesuffix(self.name) if name.startswith("SIPack") else None

    def coins(self):
        """All real coin that has to do with the pay."""
        return sum(map(self.gold, (self.till, self.payer, self.game.player, *self.people)))

    def worth(self):
        """What each holder has, at home and in the bank, less what a bank owes others."""
        coin, saved, owed = (self.books[name] for name in ("mCoin", "mSaved", "mOwed"))
        return [a + b - c for a, b, c in zip(coin, saved, owed)]


class Played(unittest.TestCase):
    def setUp(self):
        if not creation_kit():
            self.skipTest("needs Skyrim SE with its Creation Kit")

    def same(self, one, other):
        """Two lives of the land in which everybody has the same, and the paydays go on in the same way. Whoever has the
        pay at home two hours earlier may take a little more of it to the bank, but nobody is richer or poorer."""
        for name in ("mPayon", "mLaid", "mLate", "mGiven", "mEarly", "mSeen", "mGave", "mOwing", "mBoss", "mOwner"):
            self.assertEqual(one.books[name], other.books[name], name)
        self.assertEqual(one.worth(), other.worth())
        self.assertEqual((one.books["mCoin"][PLAYER], other.books["mCoin"][PLAYER]), (0, 0))  # It is in their bag


class DayTests(Played):
    """A payday as it is meant to be."""

    def test_whoever_pays_has_fetched_the_bag_before_eleven(self):
        for farm in (CHILL, PELAGIA):
            with self.subTest(farm):
                one = Farm(farm).at(7)
                one.go()
                laid = one.books["mLaid"][farm]
                self.assertEqual((one.gold(one.payer), one.works_with(one.payer)), (0, None))
                self.assertEqual(one.at(8).works_with(one.payer), "SIPackFetch")
                bank = one.game.find("stock 036ED5")
                self.assertTrue(one.game.play_until(lambda: one.payer.cell is bank, 1.2))
                self.assertEqual((one.gold(one.payer), one.bag["Stage"]), (0, 2))
                one.game.player.arrive(one.game, bank, one.payer.position)  # The player stands beside them
                self.assertTrue(one.game.play_until(lambda: one.bag["Stage"] == 3, 1.2))
                self.assertGreaterEqual(one.hour, 9)
                self.assertEqual((one.gold(one.payer), one.gold(one.till)), (laid, 0))
                self.assertEqual(one.works_with(one.payer), "SIPackBring")
                one.go()
                desk = one.plan["desk"][:2]
                self.assertTrue(one.game.play_until(lambda: math.dist(one.payer.position[:2], desk) < 1200, 2.5))
                one.at(11)
                self.assertIsNone(one.works_with(one.payer))  # Back at their own work
                self.assertEqual(one.gold(one.payer), laid)

    def test_the_hands_come_at_six_and_each_gets_what_the_books_say(self):
        for farm in (CHILL, PELAGIA):
            with self.subTest(farm):
                one = Farm(farm).at(17)
                one.go()
                one.at(17.2)
                before, owed, laid = one.coins(), one.hands(), one.books["mLaid"][farm]
                one.at(17.98)
                crew = one.crew()
                self.assertEqual(len(crew), len(owed))
                self.assertEqual(len(set(crew)), len(crew))
                self.assertEqual({who.values["variable06"] for who in crew}, {1.0})
                self.assertEqual([one.works_with(who) for who in crew],
                                 [f"SIPackLine{i:02}" for i in range(1, len(crew) + 1)])
                near = [math.dist(who.position[:2], place[:2]) for who, place in zip(crew, one.plan["places"])]
                self.assertLess(max(near), 95)
                self.assertEqual((one.bags(), one.line["Next"]), ([], 0))
                seen = [one.turns(1).bags()]
                while one.line["Paying"]:
                    one.game.play(Fraction(1, 60))
                    seen.append(one.bags())
                self.assertLess(one.hour, 18.6)
                self.assertEqual(sorted(seen, reverse=True), seen)  # It only shrinks
                rest = laid - one.gold(crew[0])
                self.assertEqual((seen[0], seen[-1]), ([(rest >= 40) + (rest >= 120)], []))
                self.assertEqual(one.told(), [2] * len(crew))
                self.assertEqual(sorted(map(one.gold, crew)), sorted(owed.values()))
                self.assertEqual(one.gold(one.payer), laid - sum(owed.values()))
                self.assertEqual(one.line["Shows"], one.line["Tries"])
                self.assertEqual(one.coins() - before, 0)
                one.evening()
                self.assertEqual((one.bag["Paid"], one.books["mGave"][farm], one.gold(one.payer)),
                                 (sum(owed.values()), 2, 0))

    def test_the_land_is_the_same_whether_somebody_saw_it_or_not(self):
        seen, unseen = Farm(), Farm()
        for one in (seen, unseen):
            one.at(17)
        lodge = {who: who.cell for who in unseen.people}
        seen.go()
        for one in (seen, unseen):
            one.at(18.8)
        self.assertEqual((seen.line["Many"], unseen.line["Many"]), (len(seen.hands()), 0))
        self.assertEqual({who: who.cell for who in unseen.people}, lodge)  # Nobody walks
        self.assertEqual(unseen.gold(unseen.payer), 0)
        for one in (seen, unseen):
            one.evening()
        self.assertGreater(seen.bag["Paid"], 0)
        self.same(seen, unseen)

    def test_both_farms_pay_on_the_same_evening(self):
        one = Farm(CHILL).at(17)
        other = Farm(PELAGIA, one.game)
        one.go()
        one.at(18.5)
        self.assertEqual((one.told(), other.line["Many"]), ([2] * len(one.hands()), 0))  # Too far away to be seen
        other.go()
        one.at(18.75)
        self.assertEqual(other.line["Many"], len(other.hands()))  # Whoever comes late still sees it
        self.assertFalse(set(one.crew()) & set(other.crew()))
        twin = Farm()
        for each in (one, twin):
            each.evening()
        self.same(one, twin)

    def test_nobody_is_paid_twice_and_the_next_week_goes_on(self):
        one = Farm().at(17).go()
        one.evening()
        first = one.bag["Paid"]
        one.game.leave()
        while one.books["mPayon"][CHILL] != one.books["sDays"] + 1:
            one.evening()
        one.at(17).go()
        owed = sum(one.hands().values())
        one.evening()
        self.assertEqual(one.bag["Paid"], first + owed)


def together(one):
    """The coin of the farm and of its hands together."""
    return one.books["mCoin"][one.farm] + sum(one.books["mCoin"][home] for home in one.staff(one.farm))


class TheftTests(Played):
    """Coin that the player takes on the way, and what comes of it in the street and in the books."""

    def after(self, one, stolen, killed=False):
        """The evening after a theft. The books have the same as if the thief had come to them and nobody had seen the
        line. No coin is there twice."""
        twin = Farm(one.farm)
        if killed:
            twin.payer.Kill(twin.game, twin.game.player)
        twin.at(18.8)
        self.assertEqual(twin.game.call(twin.game.find("SIFabricBooks"), "Snatch", twin.farm, stolen), stolen)
        twin.books["mCoin"][PLAYER] = 0
        self.assertEqual(one.gold(one.game.player), stolen)
        paid = sum((one.line["Got"] or [])[:one.line["Many"]])
        for each in (one, twin):
            each.evening()
        self.assertEqual((one.bag["Robbed"], one.bag["Paid"]), (stolen, paid))
        self.same(one, twin)

    def test_a_stolen_bag_leaves_everybody_at_the_desk(self):
        one = Farm().at(12).go().at(12.2)
        laid = one.books["mLaid"][CHILL]
        self.assertEqual(one.game.rob(one.payer), laid)
        one.at(18.5)
        crew = one.crew()
        self.assertEqual((one.told(), one.line["Tries"]), ([3] * len(crew), 0))  # Nobody holds out an empty hand
        self.assertEqual({who.values["variable06"] for who in crew}, {2.0})
        self.assertEqual({one.works_with(who) for who in crew}, {"SIPackGrumbles"})
        self.after(one, laid)
        one.at(22.5)
        poor = [who for who in crew if one.gold(who) == 0]
        self.assertTrue(poor)
        self.assertEqual({one.works_with(who) for who in poor}, {"SIPackGrumbles"})
        self.assertEqual({who.cell for who in poor}, {one.wilds})  # And not at the inn
        one.at(23.2)
        self.assertEqual({who.values["variable06"] for who in crew}, {0.0})
        self.assertNotIn("SIPackGrumbles", {one.works_with(who) for who in crew})

    def test_whoever_takes_the_bag_from_the_barrel_has_the_coin_and_a_bounty(self):
        one = Farm().at(17).go()
        one.at(17.95)
        hold = one.game.find("stock 0267EA")
        self.assertEqual(one.bags(), [])  # Before six there is none
        one.turns(2)
        bag, = one.bags()
        left = one.gold(one.payer)
        one.game.activate(one.line["Bags"][bag])
        one.at(18.5)
        self.assertEqual((one.gold(one.payer), one.gold(one.game.player), one.bags()), (0, left, []))
        self.assertEqual(sum(hold.bounty.values()), left // 2)
        self.assertEqual(one.told(), [2, 2] + [3] * (len(one.crew()) - 2))
        self.after(one, left)

    def test_a_dead_body_keeps_the_bag_until_somebody_takes_it(self):
        one = Farm().at(9.6).go(-9000, 1000)
        one.at(9.8)
        laid = one.books["mLaid"][CHILL]
        self.assertEqual(one.gold(one.payer), laid)
        one.payer.Kill(one.game, one.game.player)
        self.assertEqual(one.game.rob(one.payer, count=40), 40)
        one.at(17).go()
        one.at(18.6)
        self.assertEqual((one.line["Many"], one.bag["Stage"]), (0, 6))  # Nobody stands before a dead body
        self.after(one, 40, killed=True)
        self.assertEqual(one.gold(one.payer), 0)
        self.assertIsNone(one.game.find(f"SIPayline{one.name}").aliases[0].reference)  # The game may take the body away
        for _ in range(9):
            one.evening()  # The next payday
        self.assertEqual(one.line["Many"], 0)

    def test_coin_that_he_puts_in_reaches_the_hands(self):
        one = Farm().at(12).go().at(12.2)
        laid, owed, theirs = one.books["mLaid"][CHILL], sum(one.hands().values()), together(one)
        one.game.rob(one.payer, count=laid - 10)
        one.game.move(one.game.gold, laid - 10, one.game.player, one.payer)  # He thinks better of it
        one.game.settle()
        self.assertEqual((one.purse["Stolen"], one.purse["Brought"], one.gold(one.payer)), (laid - 10, laid - 10, laid))
        one.at(18.8)
        self.assertEqual(one.told(), [2] * len(one.crew()))
        self.assertEqual((together(one), one.books["mCoin"][PLAYER]), (theirs, 0))
        one.evening()
        self.assertEqual((one.bag["Paid"], one.books["mGave"][CHILL]), (owed, 2))

    def test_whoever_gives_a_stolen_bag_back_has_the_hands_paid(self):
        one = Farm().at(12).go().at(12.2)
        one.game.rob(one.payer)
        self.assertEqual(one.gold(one.payer), 0)
        one.at(17.2)
        one.game.move(one.game.gold, one.gold(one.game.player), one.game.player, one.payer)
        self.after_all_are_paid(one)

    def test_whoever_gives_coin_to_a_master_without_any_has_the_hands_paid(self):
        one = Farm()
        one.books["mCoin"][CHILL] = one.books["mLaid"][CHILL] = 0
        one.bag["Day"], one.bag["Stage"] = -1, 0
        one.at(12).go().at(12.2)
        one.game.move(one.game.gold, sum(one.hands().values()), None, one.game.player)
        one.game.move(one.game.gold, one.gold(one.game.player), one.game.player, one.payer)
        self.after_all_are_paid(one)

    def after_all_are_paid(self, one):
        due = sum(one.hands().values())
        one.at(18.6)
        self.assertEqual(one.told(), [2] * len(one.crew()))
        self.assertEqual((sum(map(one.gold, one.crew())), one.bag["Paid"]), (due, due))
        one.evening()
        self.assertEqual((one.gold(one.payer), one.books["mGave"][one.farm]), (0, 2))

    def test_a_bag_that_is_emptied_while_the_evening_is_reckoned_is_not_there_twice(self):
        """The books have given that coin to the hands a moment before. A robber's sack holds 250, and the bag more."""
        for till in (1000, 0):  # What the farm has besides the bag
            with self.subTest(till):
                one = Farm()
                laid = one.books["mLaid"][CHILL] = one.books["mLaid"][CHILL] + 200  # A good week
                one.books["mCoin"][CHILL] = laid + till
                self.assertGreater(laid, 250)
                one.at(18.8).go()
                while one.books["sPhase"] == 4 or one.books["mLaid"][CHILL]:
                    self.assertLess(one.hour, 19.4)
                    one.game.play(Fraction(1, 7200))
                self.assertEqual(one.game.rob(one.payer), laid)
                for _ in range(14):
                    one.evening()
                    if one.bag["Robbed"] == laid:
                        break
                self.assertEqual((one.bag["Robbed"], one.bag["Behind"], one.gold(one.game.player)), (laid, 0, laid))
                self.assertEqual(one.books["mCoin"][PLAYER], 0)

    def test_a_theft_from_a_hand_is_none_from_the_bag(self):
        one = Farm().at(17).go()
        one.at(18.5)
        one.game.rob(one.crew()[0])
        one.evening()
        self.assertEqual(one.bag["Robbed"], 0)


class TroubleTests(Played):
    """Something comes in between. Nobody loses a coin, and the books know the same as if nothing had been seen."""

    def undisturbed(self, one, change=lambda twin: None):
        twin = Farm(one.farm)
        change(twin)
        for each in (one, twin):
            each.evening()
        self.same(one, twin)
        self.assertEqual((one.gold(one.payer), one.bags(), one.bag["Day"]), (0, [], -1))

    def test_the_player_goes_away_in_the_middle(self):
        one = Farm().at(17).go()
        one.turns(2).game.leave()
        one.at(18.6)
        self.assertEqual((one.line["Paying"], one.line["Next"] < len(one.crew())), (False, True))
        self.undisturbed(one)

    def test_hours_go_by_at_once(self):
        for hour in (12, 17.6, 18.05):
            with self.subTest(hour):
                one = Farm().at(hour).go()
                one.game.play(Fraction(1, 200))
                one.game.wait(8)
                one.game.play(Fraction(1, 5))
                twin = Farm()
                twin.at(hour)
                twin.game.wait(8)
                twin.game.play(Fraction(1, 5))
                self.same(one, twin)
                self.assertEqual((one.gold(one.payer), one.bags(), one.bag["Day"]), (0, [], -1))

    def test_whoever_waits_at_the_farm_until_the_evening_sees_the_line(self):
        """Although whoever pays was in town when the hours went by."""
        for farm in (CHILL, PELAGIA):
            with self.subTest(farm):
                one = Farm(farm).at(8.8).go()
                self.assertFalse(one.game.near(one.payer))
                one.game.wait(Fraction(88, 10))
                one.at(18.65)
                self.assertEqual(one.told(), [2] * len(one.hands()))
                self.undisturbed(one)

    def test_a_save_in_the_middle(self):
        one = Farm().at(17).go()
        one.turns(2)
        coins = one.coins()
        one.take(one.game.save().load())
        self.assertEqual(one.line["Next"], 2)
        one.at(18.6)
        self.assertEqual((one.told(), one.coins()), ([2] * len(one.crew()), coins))
        self.undisturbed(one)

    def test_whoever_pays_is_dead_before_the_day_begins(self):
        def change(one):
            one.payer.Kill(one.game, one.game.player)
        one = Farm()
        change(one)
        one.at(17).go()
        one.at(18.6)
        self.assertEqual(one.line["Many"], 0)
        self.undisturbed(one, change)

    def test_the_farm_has_another_master(self):
        one = Farm()
        self.assertEqual(one.bag["Master"], one.books["mOwner"][CHILL])

        def change(one):
            one.bag["Master"] = HOME0  # As if it had been somebody else until yesterday
            one.bag["Day"], one.bag["Stage"] = -1, 0
        change(one)
        one.at(17).go()
        one.at(18.6)
        self.assertEqual((one.bag["Stage"], one.line["Many"]), (6, 0))
        self.undisturbed(one, change)

    def test_nobody_is_paid_before_the_walls_while_the_battle_lasts(self):
        """The stock game locks the inn only when somebody comes into the city. The battle begins at the farms, so the
        quest has to do."""
        for spoil in (self.locks, self.fights):
            with self.subTest(spoil.__name__):
                one = Farm().at(17).go()
                spoil(one)
                one.at(18.6)
                self.assertEqual(one.line["Many"], 0)
                self.undisturbed(one)

    def locks(self, one):
        one.game.find("stock 01A6F4").locked = True

    def fights(self, one, stages=(1,)):
        siege = one.game.find("stock 0954E1")
        siege.running, siege.done = True, set(stages)

    def test_a_battle_that_nobody_has_joined_or_that_is_over_stops_nobody(self):
        for stages in ((0,), (0, 1, 255)):
            with self.subTest(stages):
                one = Farm().at(17).go()
                self.fights(one, stages)
                one.at(18.6)
                self.assertEqual(one.told(), [2] * len(one.crew()))

    def test_the_battle_ends_the_line(self):
        for hour in (17.8, 18.05):
            with self.subTest(hour):
                one = Farm().at(17).go()
                one.at(hour)
                self.fights(one)
                one.at(18.4)
                self.assertFalse(one.line["Paying"])
                self.assertEqual((one.bag["Stage"], {one.works_with(who) for who in one.crew()}), (6, {None}))
                self.undisturbed(one)

    def test_nobody_walks_to_the_bank_through_the_battle(self):
        for hour in (7.2, 8.2, 9.6):  # Before they set out, on the way there, and on the way back
            with self.subTest(hour):
                one = Farm().at(7).go()
                one.at(hour)
                self.fights(one)
                one.at(hour + 0.4)
                self.assertIsNone(one.works_with(one.payer))
                one.at(17)
                self.assertEqual((one.works_with(one.payer), one.bag["Stage"]), (None, 3))
                self.undisturbed(one)

    def test_whoever_was_not_paid_yesterday_does_not_wait_there_today(self):
        """The player waits a day beside those who grumble. They have been at home meanwhile."""
        one = Farm().at(12).go().at(12.2)
        one.game.rob(one.payer)
        one.at(18.6)
        crew = one.crew()
        self.assertEqual((one.line["Sour"], one.works_with(crew[0])), (len(crew), "SIPackGrumbles"))
        one.game.wait(24)
        one.game.play(Fraction(1, 5))
        self.assertEqual(one.line["Sour"], 0)
        self.assertEqual({(one.works_with(who), who.values["variable06"]) for who in crew}, {(None, 0.0)})

    def test_nobody_grumbles_in_a_battle(self):
        one = Farm().at(12).go().at(12.2)
        one.game.rob(one.payer)
        one.at(18.6)
        self.assertEqual(one.line["Sour"], len(one.crew()))
        self.fights(one)
        one.evening()
        self.assertEqual((one.line["Sour"], {one.works_with(who) for who in one.crew()}), (0, {None}))

    def test_coin_that_never_arrived_in_the_pocket_is_put_there_again(self):
        """In Skyrim all 342 coins for Wilmuth were lost in the bank. Nobody knows why, so the script looks into the pocket."""
        one = Farm().at(7).go()
        one.payer.loses = 1
        laid = one.books["mLaid"][CHILL]
        bank = one.game.find("stock 036ED5")
        self.assertTrue(one.game.play_until(lambda: one.payer.cell is bank, 2.2))
        one.game.player.arrive(one.game, bank, one.payer.position)
        self.assertTrue(one.game.play_until(lambda: one.bag["Stage"] == 3, 1.2))
        one.game.play(Fraction(1, 60))  # Three seconds
        self.assertEqual((one.gold(one.payer), one.purse["Again"]), (laid, laid))
        one.at(17).go()
        one.at(18.6)
        self.assertEqual(one.told(), [2] * len(one.crew()))
        self.assertEqual(one.gold(one.payer), laid - sum(map(one.gold, one.crew())))
        self.undisturbed(one)

    def test_a_pocket_that_keeps_nothing_leaves_the_pay_to_the_books(self):
        one = Farm().at(17).go()
        while one.hour < 18.4:
            one.payer.items.pop(one.game.gold, None)
            one.game.play(Fraction(1, 7200))
        self.assertEqual((one.line["Paying"], one.line["Ended"], one.line["Sour"], one.line["Next"]), (False, 2, 0, 0))
        self.assertEqual({who.values["variable06"] for who in one.crew()}, {0.0})  # Nobody grumbles, for they get it all
        self.undisturbed(one)

    def in_the_field(self):
        """Severio at work, a minute after six, and nobody has come yet."""
        one = Farm(PELAGIA).at(18.05)
        one.payer.arrive(one.game, one.wilds, session_payday.WORKS)
        return one

    def places(self, one, hour):
        """Where whoever pays was in each half second until then."""
        found = [one.payer.position[:2]]
        while one.hour < hour:
            one.game.play(Fraction(1, 360))
            found.append(one.payer.position[:2])
        return found

    def test_whoever_pays_is_asked_until_they_come(self):
        one = self.in_the_field()
        one.payer.slow = 3
        one.go()
        one.at(18.6)
        self.assertEqual((one.told(), one.line["Helped"]), ([2] * len(one.hands()), 0))
        self.undisturbed(one)

    def test_a_fight_on_the_way_holds_nobody(self):
        """In Skyrim Severio stopped to watch the Companions and the giant, and nobody was paid."""
        one = self.in_the_field()
        one.payer.fight = one.wilds, session_payday.FIGHT
        one.go()
        one.at(18.6)
        self.assertEqual((one.told(), one.line["Helped"]), ([2] * len(one.hands()), 0))
        self.undisturbed(one)

    def test_whoever_was_watching_a_fight_before_begins_anew_on_the_spot(self):
        one = self.in_the_field()
        one.payer.fight, one.payer.stares = (one.wilds, session_payday.FIGHT), True
        one.go()
        way = self.places(one, 18.6)
        self.assertLess(max(math.dist(a, b) for a, b in zip(way, way[1:])), 200)  # All of it on foot
        self.assertEqual((one.told(), one.line["Helped"]), ([2] * len(one.hands()), 1))
        self.undisturbed(one)

    def test_whoever_is_stuck_comes_from_the_fields_behind_the_back_of_the_player(self):
        for x, y, heading, field in (  # Severio stands north-east of the desk
                (100, 100, 40, None),  # The player looks at him
                (100, 100, 190, 0),  # At the hands. From there nobody can see the field behind the house
                (0, 1500, 180, None),  # Somebody would come up before his eyes in both fields
                (0, 1500, 280, 0)):  # He looks at none of them
            with self.subTest(x=x, y=y, heading=heading):
                one = self.in_the_field()
                one.payer.still = True
                one.go(x, y)
                one.game.player.heading = heading
                while one.hour < 18.4 and one.payer.position == session_payday.WORKS:
                    one.game.play(Fraction(1, 360))
                if field is not None:
                    self.assertEqual(one.payer.position[:2], tuple(map(float, one.plan["fields"][field][:2])))
                    one.payer.still = False
                one.at(18.65)
                self.assertEqual(one.told(), [0 if field is None else 2] * len(one.crew()))
                self.assertEqual((one.line["Helped"], one.line["Ended"]), (1, 1) if field is None else (101, 0))
                self.undisturbed(one)

    def test_nobody_waits_for_ever_for_whoever_pays(self):
        for hour in (17, 18.05):
            with self.subTest(hour):
                one = Farm().at(hour)
                one.payer.arrive(one.game, one.wilds, (30370, -11483, -4205))
                one.payer.still = True
                one.go()
                one.at(18.5)
                self.assertEqual((one.line["Paying"], one.line["Ended"], one.line["Next"], one.bag["Stage"]), (False, 1, 0, 6))
                self.assertGreater(len(one.crew()), 0)
                self.assertEqual({who.values["variable06"] for who in one.crew()}, {0.0})
                self.assertEqual({one.works_with(who) for who in one.crew()}, {None})
                self.undisturbed(one)

    def test_who_does_not_come_has_another_turn_and_then_the_books_pay(self):
        one = Farm().at(17).go()
        one.at(17.9)
        crew = one.crew()
        crew[0].still = True
        crew[0].position = (crew[0].position[0] + 200, *crew[0].position[1:])
        one.at(18.6)
        self.assertEqual((one.told(), one.crew()), ([2] * (len(crew) - 1) + [4], [*crew[1:], crew[0]]))
        self.assertEqual((one.gold(crew[0]), crew[0].values["variable06"]), (0, 0.0))
        self.undisturbed(one)

    def test_the_player_stands_in_the_line(self):
        one = Farm().at(17).go()
        one.at(17.9)
        first, place = one.crew()[0], one.plan["places"][0]
        first.still, first.position = True, (place[0] + 200, *place[1:3])  # There is no getting past him
        one.game.player.arrive(one.game, one.wilds, tuple(place[:3]))
        one.at(18.6)
        self.assertEqual(one.told()[0], 2)
        self.assertEqual(one.gold(one.game.player), 0)
        self.undisturbed(one)

    def test_the_master_has_nothing(self):
        one = Farm()
        one.books["mCoin"][CHILL] = one.books["mLaid"][CHILL] = 0
        one.bag["Day"], one.bag["Stage"] = -1, 0
        one.at(7.6).go()
        self.assertIsNone(one.at(8).works_with(one.payer))  # Nothing to fetch
        one.at(18.6)
        self.assertEqual(one.told(), [3] * len(one.crew()))
        self.assertEqual((one.line["Tries"], sum(map(one.gold, one.crew()))), (0, 0))
        one.evening()
        self.assertEqual(one.bag["Paid"], 0)

    def test_whoever_is_out_of_town_does_not_come(self):
        one = Farm()
        home = next(iter(one.hands()))
        one.books["mAway"][home] = one.books["sDays"] + 3
        many = len(one.hands())
        one.at(17).go()
        one.at(18.6)
        self.assertEqual(one.told(), [2] * (many - 1))

    def test_an_unpaid_hand_who_is_given_coin_leaves(self):
        one = Farm().at(12).go().at(12.2)
        one.game.rob(one.payer)
        one.at(18.6)
        who = one.crew()[0]
        self.assertEqual(one.works_with(who), "SIPackGrumbles")
        one.at(20.2)
        one.game.move(one.game.gold, 30, one.game.player, who)
        one.game.play(Fraction(1, 60))
        self.assertIn(who.current.name, ("SIGuestSitsMare", "SIGuestStandsMare"))

    def test_whoever_has_gone_to_the_inn_does_not_come_back_to_grumble(self):
        one = Farm().at(12).go().at(12.2)
        one.game.rob(one.payer)
        one.at(18.6)
        who = one.crew()[0]
        one.at(19.9)
        mug = int(one.game.find("SIMug").value)
        one.game.move(one.game.gold, mug - one.gold(who), one.game.player, who)
        one.at(20.9)
        self.assertGreater(math.dist(who.position[:2], one.plan["desk"][:2]), 2000)
        one.at(22.4)
        self.assertLess(one.gold(who), mug)
        self.assertIsNone(one.works_with(who))
        self.assertEqual(one.works_with(one.crew()[1]), "SIPackGrumbles")


class RecordTests(Played):
    def test_only_whoever_grumbles_stops_for_a_fight(self):
        rows = {row.name: row for row in esp.load(built()[0][NAME]).records}
        found = {name: bool(rows[name].first(b"PKDT")[8] & payday.WATCHES) for name in rows if name.startswith((
            "SIPackFetch", "SIPackBring", "SIPackPays", "SIPackLine", "SIPackGrumbles"))}
        self.assertEqual(len(found), 1 + 2 * (3 + payday.PLACES))
        self.assertEqual({name for name, watches in found.items() if watches},
                         {f"SIPackGrumbles{farm['name']}" for farm in PLAN["farms"]})

    def test_every_number_lies_in_the_block_of_the_paydays(self):
        found = payday.names(PLAN)
        self.assertEqual(len(set(found.values())), len(found))
        lines = {payday.LINE + i for i in range(len(PLAN["lines"]))}
        self.assertFalse(lines & set(found.values()))
        self.assertTrue(all(0x1E00 <= number < 0x1F00 for number in lines | set(found.values())))
        self.assertLessEqual(max(payday.IN_BLOCK.values()), payday.BLOCK - 1)
        with self.assertRaisesRegex(ValueError, "Pelagia needs 12 places"):
            payday.names({"farms": [PLAN["farms"][0], {**PLAN["farms"][1], "places": []}]})

    def test_the_guests_know_the_same_farms(self):
        self.assertEqual(assembly.plan("inns.json")["lines"], [farm["farm"] for farm in PLAN["farms"]])
        self.assertEqual({farm["farm"] for farm in PLAN["farms"]}, {CHILL, PELAGIA})

    def test_the_unpaid_answer_and_nobody_else(self):
        """With one of three recorded lines. Whoever was paid says what they always say."""
        one = Farm().at(12).go().at(12.2)
        one.game.rob(one.payer, count=one.gold(one.payer) - 30)
        one.at(18.7)
        words = {}
        for who in one.crew():
            one.game.player.arrive(one.game, who.cell, who.position)
            talk = speak_to(one.game, who)
            words[who] = talk.said[0]
            talk.leave()
        unpaid = {who for who in one.crew() if who.values["variable06"] == 2}
        self.assertEqual({who for who, said in words.items() if said and said.topic.name == "SIPaydayHello"}, unpaid)
        self.assertEqual(len(unpaid), one.told().count(3))
        self.assertTrue(unpaid)


class GroundTests(unittest.TestCase):
    """Desk, line and barrel on the ground of the installed game, and whether everybody still gets by."""

    STEP, FAR = 32, 1500  # Between the spots where the test tries to stand, and how far it looks from the desk
    DOORS = {"Chillfurrow": (31234, -9784), "Pelagia": (18241, -17837)}  # Where one comes out of the farmhouse

    @classmethod
    def setUpClass(cls):
        if not creation_kit():
            raise unittest.SkipTest("needs Skyrim SE with its Creation Kit")
        near = {(math.floor(farm["desk"][0] / 4096) + i, math.floor(farm["desk"][1] / 4096) + j)
                for farm in PLAN["farms"] for i in (-1, 0, 1) for j in (-1, 0, 1)}
        cls.heights, cls.tris, square = {}, [], None
        for item in iter_records([creation_kit() / "Data" / "Skyrim.esm"], {b"WRLD", b"CELL", b"LAND", b"NAVM"}):
            if item.kind == b"CELL":
                square = struct.unpack_from("<2i", item.fields[b"XCLC"][0]) if b"XCLC" in item.fields else None
            elif item.kind == b"NAVM":
                for payload in item.fields.get(b"NVNM", ()):
                    world, y, x = struct.unpack_from("<Ihh", payload, 8)
                    if world == 0x3C and (x, y) in near:
                        walk = navmesh.decode(payload)
                        cls.tris += [navmesh.corners_of(walk, tri) for tri in range(len(walk.tris))]
            elif item.kind == b"LAND" and item.world_id == 0x3C and square in near:
                level, *steps = struct.unpack_from("<f1089b", item.fields[b"VHGT"][0])
                for line in range(33):
                    level += steps[33 * line]
                    for column, height in enumerate(accumulate(steps[33 * line + 1:33 * line + 33], initial=level)):
                        cls.heights[32 * square[0] + column, 32 * square[1] + line] = 8 * height

    def ground(self, x, y):
        (i, u), (j, v) = (divmod(place / 128, 1) for place in (x, y))
        south, north = (self.heights[i, line] * (1 - u) + self.heights[i + 1, line] * u for line in (j, j + 1))
        return south * (1 - v) + north * v

    def walks(self, x, y):
        """Whether the walk map has this place."""
        return any(navmesh.height(*tri, x, y) is not None for tri in self.tris
                   if min(p[0] for p in tri) <= x <= max(p[0] for p in tri)
                   and min(p[1] for p in tri) <= y <= max(p[1] for p in tri))

    def test_desk_and_line_stand_on_the_ground_where_people_walk(self):
        for farm in PLAN["farms"]:
            spots = [farm["desk"], *farm["places"], *farm["fields"]]
            for x, y, z, _ in spots:
                with self.subTest(farm["name"], x=x, y=y):
                    self.assertTrue(self.walks(x, y))
                    self.assertLess(abs(z - self.ground(x, y)), 12)
            line = [farm["desk"], *farm["places"]]
            for (x, y, z, _), (east, north, up, turn) in zip(line, line[1:]):
                self.assertTrue(70 < math.dist((x, y), (east, north)) < 105, (x, y))
                self.assertLess(abs(up - z), 25)
                way = math.degrees(math.atan2(x - east, y - north)) % 360
                self.assertLess(abs((way - turn + 180) % 360 - 180), 90)  # Everybody looks towards the desk

    def test_the_barrel_stands_on_the_ground_beside_the_desk(self):
        for farm in PLAN["farms"]:
            x, y, z = farm["barrel"]
            under = [self.ground(x + i, y + j) for i in (-20, 0, 20) for j in (-20, 0, 20)]
            self.assertTrue(min(under) - 12 < z <= min(under) + 4, (farm["name"], z, min(under), max(under)))
            self.assertTrue(60 < math.dist((x, y), farm["desk"][:2]) < 100)

    def test_every_way_through_the_yard_stays_open(self):
        """From the door of the house to everywhere, with the barrel, and also while the line stands there."""
        for farm in PLAN["farms"]:
            door, desk = self.DOORS[farm["name"]], farm["desk"][:2]
            count = self.FAR // self.STEP
            free = {(i, j) for i in range(-count, count + 1) for j in range(-count, count + 1)
                    if self.walks(desk[0] + self.STEP * i, desk[1] + self.STEP * j)}
            start = min(free, key=lambda spot: math.dist(door, [a + self.STEP * b for a, b in zip(desk, spot)]))

            def reached(things):
                """Where one gets from the door past these things, given as (east, north, how close one gets)."""
                def bars(spot):
                    here = [a + self.STEP * b for a, b in zip(desk, spot)]
                    return any(math.dist(here, thing[:2]) < thing[2] for thing in things)
                found, todo = {start}, [start]
                for i, j in todo:
                    for step in ((i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)):
                        if step in free and step not in found and not bars(step):
                            found.add(step)
                            todo.append(step)
                return found, bars

            all_, _ = reached([])
            barrel = [(*farm["barrel"][:2], payday.WIDE + 16)]
            for things in (barrel, barrel + [(*place[:2], 44) for place in (farm["desk"], *farm["places"])]):
                with self.subTest(farm["name"], things=len(things)):
                    now, bars = reached(things)
                    lost = {spot for spot in all_ - now if not bars(spot)}
                    self.assertLess(len(lost), 4, sorted(lost))


def package(name):
    """The folder of an earlier release, or None if nobody has kept it."""
    path = releases.packages().get(name)
    return path and path.parent


@unittest.skipUnless(creation_kit() and package("town-1"), "needs the Creation Kit and the packages of the releases")
class OldSaveTests(unittest.TestCase):
    def test_a_save_of_each_release_gets_the_paydays_and_loses_nothing(self):
        files, scripts = built()
        skyrim = creation_kit() / "Data" / "Skyrim.esm"
        for name in sorted(releases.packages()):
            with self.subTest(name):
                old = takeover.world_of(*takeover.release(package(name), heavy=False), skyrim=skyrim, clamp=True)
                old.game.settle()
                old.game.leave()
                old.game.play(2 * 24 + 7)
                gold, people = old.game.player.items.get(old.game.gold, 0), {one.name for one in old.game.living}
                new = rehearse.world(files, scripts, skyrim, clamp=True)
                game = takeover.take_over(old, old.game.save(), new).load()
                game.settle()
                one = Farm(CHILL, game)
                for _ in range(12):  # The first evening counts nothing out, because the town has just learned to do it
                    one.evening()
                    if one.books["mPayon"][CHILL] == one.books["sDays"] + 1 and one.books["mLaid"][CHILL] > 0:
                        break
                one.at(17).go()
                owed = one.hands()
                one.at(18.7)
                self.assertGreater(len(one.crew()), 0)
                self.assertEqual(sorted(map(one.gold, one.crew())), sorted(owed.values()))
                one.evening()
                self.assertEqual(one.bag["Paid"], sum(owed.values()))
                self.assertEqual(game.player.items.get(game.gold, 0), gold)
                self.assertLessEqual(people, {one.name for one in game.living})


# Mistakes in the scripts: which one, the words that change, and which of the tests above has to notice it
BROKEN = {
    "the books never hear who was paid": (
        "SIPayline", "    Got[i] = Got[i] + much\n", "", DayTests,
        "test_the_hands_come_at_six_and_each_gets_what_the_books_say"),
    "the books hear only of the half": (
        "SIPayBag", "Faces.Handed(Farm, Line.Hands[i], n)", "Faces.Handed(Farm, Line.Hands[i], n / 2)", DayTests,
        "test_the_hands_come_at_six_and_each_gets_what_the_books_say"),
    "a coin gets lost with each hand-over": (
        "SIPayline", "        giver.RemoveItem(Gold, much, True, who)\n",
        "        giver.RemoveItem(Gold, much - 1, True, who)\n        giver.RemoveItem(Gold, 1, True)\n",
        DayTests, "test_the_hands_come_at_six_and_each_gets_what_the_books_say"),
    "the first one in the line gets everything": (
        "SIPayline", "    If much > Due[i]\n        much = Due[i]\n    EndIf\n", "", DayTests,
        "test_the_hands_come_at_six_and_each_gets_what_the_books_say"),
    "the player gets richer in the books": (
        "SIPayBag", "        coin[510] = coin[510] - lost\n", "", TheftTests,
        "test_a_stolen_bag_leaves_everybody_at_the_desk"),
    "nobody notices a theft": (
        "SIPayer", "        Stolen += part\n", "", TheftTests, "test_a_stolen_bag_leaves_everybody_at_the_desk"),
    "the hands wait for a dead man": (
        "SIPayBag", "    If Payer.IsDead() || Payer.IsDisabled()\n", "    If False\n", TheftTests,
        "test_a_dead_body_keeps_the_bag_until_somebody_takes_it"),
    "the bag stays in the pocket": (
        "SIPayBag", "    Line.Purse().Empty()\n", "", TroubleTests, "test_the_player_goes_away_in_the_middle"),
    "the unpaid go home as if nothing had happened": (
        "SIPayline", "        Corner(Sour).ForceRefTo(who) ; Stays around the desk\n", "", TheftTests,
        "test_a_stolen_bag_leaves_everybody_at_the_desk"),
    "whoever does not come holds everybody up": (
        "SIPayline", "                left -= 1\n", "", TroubleTests,
        "test_who_does_not_come_has_another_turn_and_then_the_books_pay"),
    "whoever pays walks to the bank through a battle": (
        "SIPayBag", "        ElseIf battle || !Around()\n", "        ElseIf !Around()\n", TroubleTests,
        "test_nobody_walks_to_the_bank_through_the_battle"),
    "whoever is on the way walks on through the battle": (
        "SIPayBag", "    If battle && (Stage == 2 || Back)", "    If False", TroubleTests,
        "test_nobody_walks_to_the_bank_through_the_battle"),
    "the unpaid still wait a day later": (
        "SIPayBag", " || stale || Battle()", " || Battle()", TroubleTests,
        "test_whoever_was_not_paid_yesterday_does_not_wait_there_today"),
    "whoever was at the inn comes back to the desk": (
        "SIPayBag", "            Line.Excuse()\n", "", TroubleTests,
        "test_whoever_has_gone_to_the_inn_does_not_come_back_to_grumble"),
    "an empty bag stays empty": (
        "SIPayer", "source == Game.GetPlayer() && Pays", "source == Game.GetPlayer() && Lies > 0", TheftTests,
        "test_whoever_gives_a_stolen_bag_back_has_the_hands_paid"),
    "nobody looks whether the coin is in the pocket": (
        "SIPayer", "        If have >= Lies\n", "        If True\n", TroubleTests,
        "test_coin_that_never_arrived_in_the_pocket_is_put_there_again"),
    "whoever pays is asked only once": (
        "SIPayline", "Nobody has to take over\n                Remind()\n", "Nobody has to take over\n", TroubleTests,
        "test_whoever_pays_is_asked_until_they_come"),
    "everybody waits for whoever pays": (
        "SIPayline", "                alone += 1\n", "", TroubleTests, "test_nobody_waits_for_ever_for_whoever_pays"),
    "a robber's sack holds the whole bag": (
        "SIPayBag", "Int more = Books.Take(Farm, n)", "Int more = Books.Loot(Farm, n)\n        Behind = n - more", TheftTests,
        "test_a_bag_that_is_emptied_while_the_evening_is_reckoned_is_not_there_twice"),
    "the line begins although nobody is there": (
        "SIPayBag", "    If Battle() || !Line.Watched(Line.Sight)\n", "    If False\n", DayTests,
        "test_the_land_is_the_same_whether_somebody_saw_it_or_not"),
    "whoever watches a fight is only reminded": (
        "SIPayline", "        Rouse(giver)\n", "", TroubleTests,
        "test_whoever_was_watching_a_fight_before_begins_anew_on_the_spot"),
    "whoever pays comes up before the eyes of the player": (
        "SIPayline", "    ElseIf Unseen(Fields[1])\n", "    Else\n", TroubleTests,
        "test_whoever_is_stuck_comes_from_the_fields_behind_the_back_of_the_player"),
    "whoever pays vanishes before the eyes of the player": (
        "SIPayline", "stood >= 2 * Rooted && Unseen(giver)", "stood >= 2 * Rooted", TroubleTests,
        "test_whoever_is_stuck_comes_from_the_fields_behind_the_back_of_the_player")}


def broken(name, old, new):
    """A script with this change, compiled once for each state of the scripts."""
    source = (rehearse.SOURCES / f"{name}.psc").read_text(encoding="ascii")
    if source.count(old) != 1:
        raise ValueError(f"{name}.psc has {source.count(old)} times: {old}")
    source = source.replace(old, new)
    others = [(rehearse.SOURCES / f"{one}.psc").read_text(encoding="ascii") for one in payday.SCRIPTS]
    needed = "".join([source, *others])
    output = rehearse.BUILD / f"{name}-broken-{hashlib.sha256(needed.encode()).hexdigest()[:12]}"
    if not (output / f"{name}.pex").is_file():
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            for path in rehearse.SOURCES.glob("*.psc"):
                shutil.copyfile(path, Path(folder) / path.name)
            (Path(folder) / f"{name}.psc").write_text(source, encoding="ascii")
            rehearse.build_scripts([name], output, sources=folder)
    return pex.read((output / f"{name}.pex").read_bytes())


class BrokenTests(Played):
    def test_a_script_without_a_mistake_passes(self):
        with patch.dict(SPOILED, {"SIPayline": built()[1]["SIPayline"]}):
            case = DayTests("test_the_hands_come_at_six_and_each_gets_what_the_books_say")
            found = unittest.TestResult()
            case.run(found)
            self.assertEqual((found.testsRun, found.failures, found.errors), (1, [], []))

    def test_every_mistake_is_noticed(self):
        self.noticed(list(BROKEN.items())[::3])

    def test_every_other_mistake_is_noticed(self):
        self.noticed(list(BROKEN.items())[1::3])

    def test_the_last_third_of_the_mistakes_is_noticed(self):
        self.noticed(list(BROKEN.items())[2::3])

    def noticed(self, mistakes):
        for title, (script, old, new, tests, name) in mistakes:
            with self.subTest(title), patch.dict(SPOILED, {script: broken(script, old, new)}):
                found = unittest.TestResult()
                tests(name).run(found)
                self.assertTrue(found.failures)
                self.assertEqual(found.errors, [])


class SessionTests(Played):
    """The live test, with the simulated game in place of Skyrim."""

    def lines(self, files=None, **changed):
        test, (whole, scripts) = session_payday.TEST, built()
        scripts = {**scripts, **rehearse.compiled(test.scripts), **changed}
        with patch.object(assembly, "build", lambda *_, **__: dict(files or whole)):
            made = test.files(scripts, pictures=False)
        logs, longest = silence.finish(rehearse.prepared(test, made, scripts).game)
        lines = logs[test.log.lower()]
        self.assertLess(longest[0], silence.MOST, longest[1])
        self.assertIn(test.sentinel, lines[-1].lower())
        self.assertEqual(sum("|picture|" in line for line in lines), session_payday.PICTURES)
        return lines

    def failed(self, files=None, **changed):
        found = session_payday.claims("\n".join(self.lines(files, **changed)))
        return [f"{claim} [{detail}]" for claim, held, detail in found if held is False]

    def test_every_claim_holds(self):
        self.assertEqual(self.failed(), [])

    def test_it_would_have_failed_with_what_skyrim_played(self):
        """Without the look into the pocket nobody gets a coin at Chillfurrow. If a fight interrupts the packages and
        nobody helps, Severio stays where he sees it. The session goes on to its end all the same, and the judge says
        what is missing."""
        for title, files, claims in (
                ("nobody looks whether the coin is in the pocket", None, (
                    "Chillfurrow: everybody has exactly what the books say",)),
                ("whoever watches a fight is only reminded", curious(), (
                    "Pelagia: whoever pays stands at the desk", "Pelagia: nothing breaks the line off",
                    "At Chillfurrow all are paid, at Pelagia not", "Whoever got nothing and has less than that"))):
            with self.subTest(title):
                script, old, new, *_ = BROKEN[title]
                found = self.failed(files, **{script: broken(script, old, new)})
                for claim in claims:
                    self.assertTrue(any(line.startswith(claim) for line in found), (claim, found))

    def test_the_packages_alone_bring_severio_to_the_desk(self):
        """The way out in the script is for somebody who was watching before anybody called."""
        script, old, new, *_ = BROKEN["whoever watches a fight is only reminded"]
        self.assertEqual(self.failed(**{script: broken(script, old, new)}), [])

    def test_the_judge_reads_a_log_that_breaks_off_anywhere(self):
        lines = self.lines()
        for many in range(len(lines)):
            list(session_payday.claims("\n".join(lines[:many])))

    def test_it_notices_that_nobody_wrote_down_the_pay(self):
        script, old, new, *_ = BROKEN["the books never hear who was paid"]
        found = self.failed(**{script: broken(script, old, new)})
        self.assertTrue(any("exactly what the books say" in claim for claim in found), found)


if __name__ == "__main__":
    unittest.main()
