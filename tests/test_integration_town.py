"""The compiled town script against the reference: months of play, random strangers, and what can come between any two
steps of the script. Once as a town of figures and once with people. Without the Creation Kit all of it is skipped."""

import itertools
import random
import re
import unittest

from branch import PAID
from integration import journal
from integration.compile import SOURCES
from tests.small_town import CREW, FOOD, Town, setUpModule, world


ALL = 10**9

# What can happen at any moment, even in the middle of the branch's own work
DISTURBANCES = {
    "a thief takes 300": lambda town: town.carry("gold", -300, "VaultBox"),
    "a thief takes it all": lambda town: town.carry("gold", -ALL, "VaultBox"),
    "someone adds 40 coins": lambda town: town.carry("gold", 40, "VaultBox"),
    "a thief takes the takings": lambda town: town.carry("gold", -ALL, "MineBox"),
    "someone tips the miners": lambda town: town.carry("gold", 25, "MineBox"),
    "someone empties the crate": lambda town: [town.carry(item, -99, "ForgeBox") for item in ("iron", "sword")],
    "someone adds 7 ingots": lambda town: town.carry("iron", 7, "ForgeBox"),
    "the purse is emptied": lambda town: town.carry("gold", ALL, "VaultBox"),
    "the pack is emptied": lambda town: [town.carry(item, 99, "ForgeBox") for item in ("iron", "sword")],
    "another customer deposits": lambda town: town.game.start(town.quest, "Deposit", town.player, 90),
    "another customer withdraws": lambda town: town.game.start(town.quest, "Withdraw", town.player, 60),
    "someone reads the notice": lambda town: town.game.start(town.quest, "Refresh"),
    "nine hours pass": lambda town: town.jump(9)}
# The same where people live
AMONG_PEOPLE = {
    "Asgrim is robbed": lambda town: town.carry("gold", -ALL, "Asgrim"),
    "Brokk is robbed": lambda town: town.carry("gold", -ALL, "Brokk"),
    "Hulda is robbed": lambda town: town.carry("gold", -50, "Hulda"),
    "Ketil is robbed": lambda town: town.carry("iron", -5, "Ketil"),
    "Hallbera gets 20 septims": lambda town: town.carry("gold", 20, "Hallbera"),
    "Flavian gets a meal": lambda town: feed(town, "Flavian", 3),
    "Hallbera loses her pickaxe": lambda town: town.carry("hers", -1, "Hallbera"),
    "Hallbera gets a pickaxe": lambda town: town.carry("pickaxe", 1, "Hallbera"),
    "somebody buys her pickaxe": lambda town: town.carry("hers", -1, "Belethor"),
    "the general store is robbed": lambda town: [town.carry("gold", -ALL, name) for name in ("Belethor", "Store")],
    "the pit is emptied": lambda town: town.carry("iron", -99, "PitBox"),
    "Flavian dies": lambda town: kill(town, "Flavian"),
    "Brokk dies": lambda town: kill(town, "Brokk"),
    "Ketil dies": lambda town: kill(town, "Ketil"),
    "Hulda dies": lambda town: kill(town, "Hulda"),
    "Belethor dies": lambda town: kill(town, "Belethor")}

# Every kind of business with a request that fits, and the same in the reference. Refresh and Loaded only look
BUSINESS = {
    "Deposit": (("me", 500), lambda branch, _, amount: branch.deposit(amount)),
    "Withdraw": (("me", 200), lambda branch, _, amount: branch.withdraw(amount)),
    "Entrust": (("me",), lambda branch, _: branch.entrust()),
    "HandOver": (("me", 400), lambda branch, _, amount: branch.hand_over(amount)),
    "FirstVisit": ((), lambda branch: branch.first_visit()),
    "SellIron": (("me", 6), lambda branch, _, amount: branch.sell_iron(amount)[0]),
    "DeliverSwords": (("me", 3), lambda branch, _, amount: branch.deliver_swords(amount)[0]),
    "BuySword": (("me",), lambda branch, _: branch.buy_sword()),
    "BuyOnAccount": (("me",), lambda branch, _: branch.buy_on_account()),
    "CustomerWithdraws": ((150,), lambda branch, amount: branch.customer_withdraws(amount)),
    "Refresh": ((), None),
    "Loaded": ((), None)}

# What texts, shops and people ask of the script, and the same in the reference
FIGURES = {
    "SwordPrice": lambda b: b.sword_at, "IronPrice": lambda b: b.iron_at, "HungryDays": lambda b: b.hungry,
    "CrewState": lambda b: 2 if b.out else int(b.notice != PAID), "HandsLeft": lambda b: b.hands,
    "OwedWages": lambda b: b.owed, "Pouched": lambda b: b.pouch, "WagesLacking": lambda b: b.lacking,
    "WagesOnTheRoad": lambda b: b.wages_sent, "Owing": lambda b: max(0, -b.player_claim),
    "PlayerAccount": lambda b: b.player_claim, "TakenHome": lambda b: b.customer, "InnTakings": lambda b: b.inn,
    "LastLoad": lambda b: b._row["delivered"], "MissingLoad": lambda b: b.load_gone, "PitIron": lambda b: b.mine_iron,
    "OnTheShelf": lambda b: b.shelf, "VaultCoin": lambda b: b.vault, "MineCoin": lambda b: b.mine,
    "Loans": lambda b: b.loan + max(0, -b.player_claim), "OwnMoney": lambda b: b.equity,
    "Claims": lambda b: b.mine_claim + b.customer_claim + max(0, b.player_claim), "MineAccount": lambda b: b.mine_claim,
    "IronStock": lambda b: b.forge_iron, "SwordStock": lambda b: b.forge_sword, "Overdue": lambda b: b.backlog,
    "LastOrder": lambda b: b.rows[-1]["ordered"], "Notice": lambda b: b.notice, "Shortfall": lambda b: b.short,
    "NoticeFrom": lambda b: b.notice_day, "StrikeDay": lambda b: b.strike_first, "StrikeGap": lambda b: b.strike_short,
    "DaysLost": lambda b: b.strike_lost, "Recovering": lambda b: b.strike_lost > 0 and b.sword_at > 100,
    "CaptainPaid": lambda b: b.rescue, "DayNumber": lambda b: b.hour // 24 + 1}


def feed(town, name, count):
    """A gift of food always mixes several kinds, because RemoveItem treats a list in a way of its own."""
    return sum(town.carry(FOOD[n % len(FOOD)], 1, name) for n in range(count))


def kill(town, name):
    person = town.place(name)
    if not person.dead:
        person.Kill(town.game, town.player)


def begin(town, name):
    """Start one piece of business and return its thread."""
    args = (town.player if arg == "me" else arg for arg in BUSINESS[name][0])
    return town.game.start(town.quest, name, *args)


def disturbed(start, name, point, act):
    """The town after this business, in the middle of which something has happened."""
    town = start.copy()
    thread = begin(town, name)
    thread.interrupts[point] = lambda game: act(town)
    town.game.finish(thread)
    settle(town)
    return town


def settle(town):
    """Let all scripts come to an end. Pockets are counted again when an hour has passed."""
    town.game.finish()
    if town.people:
        town.game.play(1)


def points(start, name):
    """The switching points of this business, from which the game can go on with something else."""
    thread = begin(town := start.copy(), name)
    if town.game.finish(thread) == 0:
        raise AssertionError(f"{name} had nothing to do")
    return range(1, thread.points + 1)


def bad_day(people=False):
    """Half past six on an evening on which every kind of business has something to do. Wages are late, and so will be
    swords as soon as the script has seen that it is six. The smith has no iron, three swords are left, and the player
    has an account."""
    town = Town(12, people=people)
    town.carry("gold", -1000, "VaultBox")
    town.game.play(24 * 7 + 1)  # Day 7, nine in the evening
    for item in ("iron", "sword"):
        town.carry(item, -99, "ForgeBox")
    town.carry("sword", 3, "ForgeBox")
    town.game.play(20.5)
    town.ask("Deposit", "me", 300)
    town.game.clamp = True  # A thief can be faster, and then the branch asks for more than is left
    town.jump(1)
    return town


def disturb(test, start, names, acts, most):
    """At every switching point of these kinds of business let some of these things happen, each in its own town."""
    rolls = random.Random(5)
    for name in names:
        for point in points(start, name):
            for title in rolls.sample(list(acts), most):
                if found := disturbed(start, name, point, acts[title]).faults():
                    test.fail(f"{name}, {title} at switching point {point}: {found}")


def saved_at(start, name, point):
    """The town that goes on from a save made in the middle of this business."""
    saved = []
    disturbed(start, name, point, lambda town: saved.append(town.loaded()))
    settle(saved[0])
    return saved[0]


class TownTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.town = Town(24 * 5 + 2)  # Day 5 at 10 in the morning, after the second payroll
        cls.bad = bad_day()

    def test_month_of_play_agrees_with_the_reference(self):
        town = Town(24 * 32)
        self.assertEqual(town.faults(), [])
        self.assertEqual(town.branch["paidDay"], 29)
        self.assertEqual(len(journal.days(journal.rows("\n".join(town.journal())))["town"]), 31)

    def test_hard_times_agree_with_the_reference(self):
        """Weeks of theft bring out rules that an ordinary month never needs."""
        def every(days, *thefts):
            return lambda town, day: day < days and [town.carry(item, -ALL, box) for item, box in thefts]

        stories = {
            "the crate is emptied for three weeks": (
                every(21, ("iron", "ForgeBox")), lambda row: row["backlog"] == 20),
            "every coin is taken until the captain is broke": (
                every(60, ("gold", "VaultBox"), ("gold", "MineBox")), lambda row: row["buyer"] < 600),
            "the takings vanish while a deposit keeps the strongbox full": (
                every(40, ("gold", "MineBox")), lambda row: row["loan"] > 4800)}
        for title, (theft, reached) in stories.items():
            with self.subTest(title):
                town, seen = self.town.copy(), False
                town.game.play(3)
                town.game.call(town.quest, "Deposit", town.player, 5000 if "deposit" in title else 1)
                for day in range(80):
                    theft(town, day)
                    if day == 60 and "broke" in title:  # Coin from outside brings the town back
                        town.game.call(town.quest, "Deposit", town.player, 3000)
                    town.game.play(24)
                    town.use("AccountBook", 6, 0, 0, 7)
                    seen |= reached(town.branch)
                self.assertTrue(seen)
                self.assertEqual(town.faults(), [])

    def test_captain_pays_ahead_for_a_robbed_smith_and_is_repaid_in_swords(self):
        town, ahead = self.town.copy(), []
        town.game.play(3)  # Each theft follows the noon delivery
        for day in range(24):
            town.game.play(24)
            if day < 4:
                town.carry("iron", -99, "ForgeBox")
            ahead.append(town.branch["ahead"])
        self.assertGreater(max(ahead), 0)
        self.assertEqual(ahead[-1], 0)
        self.assertEqual(town.faults(), [])

    def test_one_long_wait_equals_many_short_ones(self):
        for people in (False, True):
            start, ends = Town(24 * 5 + 2, people=people), []
            start.carry("gold", -ALL, "VaultBox")
            for steps in ([24 * 9], [1] * 24 * 9, [8.5, 31, 0.25, 100, 76.25]):
                town = start.copy()
                for hours in steps:
                    town.game.wait(hours)
                self.assertEqual(town.faults(), [])
                ends.append({name: str(value) for (_, name), value in town.branch.values.items()
                             if name not in ("turn", "taken")})  # How often somebody was at work
            self.assertEqual(ends[1], ends[0])
            self.assertEqual(ends[2], ends[0])

    def disturb(self, *names):
        """At every switching point of these kinds of business try half of the disturbances, chosen by lot."""
        disturb(self, self.bad, names, DISTURBANCES, len(DISTURBANCES) // 2)

    def test_nothing_is_lost_or_invented_while_the_counter_is_busy(self):
        self.disturb("Deposit", "Withdraw", "CustomerWithdraws")

    def test_nothing_is_lost_or_invented_while_wages_change_hands(self):
        self.disturb("Entrust", "HandOver")

    def test_nothing_is_lost_or_invented_while_the_smith_trades(self):
        self.disturb("SellIron", "DeliverSwords")

    def test_nothing_is_lost_or_invented_while_a_sword_is_sold(self):
        self.disturb("BuySword", "BuyOnAccount")

    def test_nothing_is_lost_or_invented_while_the_branch_catches_up(self):
        self.disturb("Refresh", "Loaded")

    def test_coin_stolen_while_it_was_paid_out_is_missing_at_the_payday(self):
        """The books of the strongbox can then be below zero. Later income covers that first."""
        start = self.town.copy()
        start.game.clamp = True
        for _ in range(2):  # The second payday follows one that failed
            start.game.play(24 * 3 + 12)
            lowest = 0
            for point in points(start, "CustomerWithdraws"):
                town = disturbed(start, "CustomerWithdraws", point, DISTURBANCES["a thief takes it all"])
                town.game.call(town.quest, "Refresh")
                lowest = min(lowest, town.branch["vault"])
                town.game.play(24)
                self.assertEqual(town.faults(), [], point)
            self.assertLess(lowest, 0)
            start.carry("gold", -ALL, "VaultBox")
            start.game.play(12)
            start.game.call(start.quest, "Deposit", start.player, 300)

    def test_takings_stolen_on_their_way_to_the_bank_are_missed_by_the_mine(self):
        start = self.town.copy()
        start.game.clamp = True
        start.game.play(24 * 3 + 8.5)
        start.jump(1)  # Seven in the evening before a payday. The takings go to the bank
        owed = set()
        for point in points(start, "Refresh"):
            town = disturbed(start, "Refresh", point, lambda town: [
                town.carry("gold", -ALL, box) for box in ("MineBox", "VaultBox")])
            self.assertEqual(town.faults(), [], point)
            owed.add(town.branch["mine"])
            town.game.play(48)
            self.assertEqual(town.faults(), [], point)
        self.assertLess(min(owed), 0)

    def test_save_made_at_any_moment_goes_on(self):
        for name in BUSINESS:
            start = self.town if name == "FirstVisit" else self.bad  # No family fetches coin while wages are late
            for point in points(start, name):
                self.assertEqual(saved_at(start, name, point).faults(), [], f"{name}, switching point {point}")

    def test_crowd_in_any_order(self):
        rolls = random.Random(7)
        for seed in range(40):
            town = self.bad.copy()
            town.game.chooser = random.Random(seed)
            for _ in range(4):
                begin(town, rolls.choice(list(BUSINESS)))
                rolls.choice(list(DISTURBANCES.values()))(town)
            town.game.finish()
            self.assertEqual(town.faults(), [], f"seed {seed}")

    def test_ten_random_strangers_agree_with_the_reference(self):
        for seed in range(100, 110):
            Stranger(seed, Town(17)).live(self)

    def test_a_busy_branch_turns_everybody_away_and_nothing_moves(self):
        town = self.bad.copy()
        settle(town)
        town.branch["busy"] = True
        for name in BUSINESS.keys() - {"Loaded"}:
            self.assertIn(town.game.finish(begin(town, name)), (-1, False), name)
        town.branch["busy"] = False
        self.assertEqual(town.faults(), [])

    def test_work_that_was_lost_does_not_block_the_branch(self):
        """A script update can end a function in the middle. The next load has to notice."""
        thread = begin(town := self.town.copy(), "Deposit")
        while not town.branch["busy"]:
            town.game.step(thread)
        town.game.end(thread)
        self.assertEqual(town.game.call(town.quest, "Deposit", town.player, 10), -1)
        after = town.loaded()
        after.game.finish()
        self.assertEqual(after.game.call(after.quest, "Deposit", after.player, 10), 10)
        self.assertEqual(after.faults(), [])

    def test_somebody_at_work_shows_it_on_a_slow_pc(self):
        """Loaded() takes the lock away if nothing has moved for five seconds. Nights with people are most work."""
        PeopleTests.setUpClass()
        for start in (PeopleTests.bad, PeopleTests.sold, PeopleTests.bought):
            for name in ("Refresh", "HandOver"):
                seen, town = [], start.copy()
                thread = begin(town, name)
                thread.interrupts.update(dict.fromkeys(points(start, name), lambda _: seen.append(town.branch["turn"])))
                town.game.finish(thread)
                longest = max(len(list(same)) for _, same in itertools.groupby(seen))
                self.assertLess(longest * 0.2, 5, name)  # Seconds, if a call takes a dozen times as long as usual

    def test_loading_leaves_work_in_progress_alone(self):
        town = self.town.copy()
        town.branch["busy"] = True  # A transfer that is still going on when the save is loaded
        after = town.loaded()
        after.game.settle()
        after.branch["turn"] += 1
        while after.game.clocks["real"] < 9:
            after.game.pass_time()
            after.game.settle()
        self.assertTrue(after.branch["busy"])

    def test_branch_sleeps_until_its_next_hour_and_wakes_even_after_being_kept_out(self):
        town = self.town.copy()
        key = town.quest, "OnUpdateGameTime"
        hours = []
        while town.game.clocks["game"] < 24 * 7:
            clock, moment = town.game.timers[key]
            hours.append(float(moment) % 24)
            town.game.play(moment - town.game.clocks["game"])
        self.assertEqual([int(hour) for hour in hours[:9]], [10, 12, 18, 19, 20, 7, 8, 9, 10])
        self.assertLess(max(hour % 1 for hour in hours), 0.05)  # Never before the hour, and soon after it
        town.branch["busy"] = True  # Something holds the books for longer than the branch will wait
        town.game.play(30)
        town.branch["busy"] = False
        self.assertTrue(town.game.read(town.quest, "Behind"))
        town.game.play(0.3)
        self.assertFalse(town.game.read(town.quest, "Behind"))
        self.assertEqual(town.faults(), [])

    def test_branch_opens_at_any_hour(self):
        for hour in (0, 0.01, 7.99, 8, 12.5, 20, 23.98, 24):
            town = Town(hour=hour, people=True)
            self.assertFalse(town.game.read(town.quest, "Behind"))
            self.assertEqual(town.branch["epoch"], 24 * (int(hour // 24) + 1), hour)
            town.game.play(60)
            self.assertEqual(town.faults(), [], hour)

    def test_goods_already_in_the_boxes_are_part_of_the_opening_stock(self):
        town = Town(1, [("VaultBox", "gold", 500), ("MineBox", "gold", 9), ("ForgeBox", "iron", 33),
                        ("ForgeBox", "sword", 1), ("PitBox", "iron", 50)], people=True)
        self.assertEqual([town.held(item, town.place(box)) for box, item in (
            ("VaultBox", "gold"), ("MineBox", "gold"), ("ForgeBox", "iron"), ("ForgeBox", "sword"),
            ("PitBox", "iron"))], [1370, 0, 30, 10, 20])
        town.game.play(48)
        self.assertEqual(town.faults(), [])

    def test_very_old_save_still_keeps_its_hours(self):
        """After thousands of days a clock of 32 bits is off by up to half a minute."""
        for day in (1000, 4095, 8000):
            town = Town(24 * 9, day=day)
            self.assertEqual(town.faults(), [], day)
            self.assertEqual(town.branch["paidDay"], 9)

    def test_clock_that_runs_backwards_repeats_nothing(self):
        town = self.town.copy()
        last = town.branch["hour"]
        town.game.game_hour.value -= 6
        town.game.play(6)
        self.assertEqual(town.branch["hour"], last)
        town.game.play(48)
        self.assertEqual(town.faults(), [])


class Stranger:
    """Somebody who steals, gives, trades and kills for some weeks, and compares every answer with the reference."""

    def __init__(self, seed, town, days=25):
        self.rng, self.town, self.seed, self.days, self.log = random.Random(seed), town, seed, days, []
        self.deadly = self.rng.random() < 0.3
        self.deeds = [self.box] * 4 + [self.business] * 4 + [self.nothing]
        if town.people:
            self.deeds += [self.pocket] * 3 + [self.tool] * 2 + [self.store, self.meal, self.violence]
            if seed % 6 == 0:  # One in six is a pickpocket who leaves nothing
                self.deeds += [self.everything] * 4

    def live(self, test):
        town, end = self.town, self.town.game.clocks["game"] + 24 * self.days
        while town.game.clocks["game"] < end:
            self.rng.choice((town.game.play, town.game.wait))(self.rng.choice((1, 2, 3, 5, 11, 24, 24, 30, 60)))
            told = f"stranger {self.seed}, hour {town.branch['hour']}, after: {'; '.join(self.log[-6:])}"
            test.assertEqual(town.faults(), [], told)
            wrong = self.rng.choice(self.deeds)()
            test.assertIsNone(wrong, told)

    def note(self, text):
        self.log.append(f"at {self.town.branch['hour']} {text}")

    def nothing(self):
        self.note("nothing")

    def box(self):
        box, item, most = self.rng.choice((
            ("VaultBox", "gold", 900), ("VaultBox", "gold", ALL), ("MineBox", "gold", ALL), ("ForgeBox", "iron", 40),
            ("ForgeBox", "sword", 12), ("PitBox" if self.town.people else "ForgeBox", "iron", 40)))
        some = self.rng.randint(1, min(most, 60))
        count = self.rng.choice((-most, -most, -some, some))
        self.note(f"moves {self.town.carry(item, count, box)} of {count} {item}, {box}")

    def pocket(self):
        name = self.rng.choice((*CREW, "Hulda", "Ketil"))
        item, most = ("iron", 14) if name == "Ketil" else ("gold", 60 if name == "Hulda" else 400)
        count = self.rng.choice((-1, -1, 1)) * self.rng.randint(1, most)
        if not self.town.place(name).dead:
            self.note(f"moves {self.town.carry(item, count, name)} of {count} {item}, {name}")

    def meal(self):
        name = self.rng.choice(CREW)
        if not self.town.place(name).dead:
            self.note(f"feeds {name} {feed(self.town, name, self.rng.randint(3, 8))}")

    def tool(self):
        """Takes a pickaxe from somebody, gives one, or buys one back."""
        name, own = self.rng.choice(CREW[1:]), self.rng.choice(("hers", "pickaxe"))
        if self.rng.random() < 0.5:
            name = "Belethor"
        gives = name != "Belethor" and self.rng.random() < 0.5
        if not self.town.place(name).dead:
            self.note(f"moves {self.town.carry(own, 1 if gives else -1, name)} {own}, {name}, gives {gives}")

    def store(self):
        """Robs the general store, or leaves coin there again."""
        count = self.rng.choice((-ALL, 200))
        self.note(f"moves {[self.town.carry('gold', count, name) for name in ('Belethor', 'Store')]}, general store")

    def everything(self):
        for name in CREW[1:]:
            self.town.carry("gold", -ALL, name)
            for tool in ("pickaxe", "hers"):
                self.town.carry(tool, -9, name)
        self.note("empties three pockets, pickaxes and all")

    def violence(self):
        name = self.rng.choice((*CREW, "Ketil", "Hulda", "Belethor"))
        if self.deadly and not self.town.place(name).dead:
            looted = self.rng.random() < 0.5 and name in CREW and self.town.carry("gold", -ALL, name)
            kill(self.town, name)
            self.note(f"kills {name}, looted {looted}")

    def business(self):
        name = self.rng.choice([name for name, (_, twin) in BUSINESS.items() if twin] + ["SoldOver"])
        if name == "SoldOver":
            return self.window()
        args = [arg if arg == "me" else self.rng.choice((1, 5, 30, 300, 600, 1500)) for arg in BUSINESS[name][0]]
        branch = self.town.reference()[0]
        carried = {"Deposit": "gold", "HandOver": "gold", "SellIron": "iron", "DeliverSwords": "sword"}.get(name)
        if carried:  # He cannot give more than he has
            args[1] = min(args[1], self.town.held(carried))
        poor = name == "BuySword" and self.town.held("gold") < branch.retail()
        ours, theirs = self.town.ask(name, *args), 0 if poor else BUSINESS[name][1](branch, *args)
        self.note(f"{name}{args[1:]} gives {ours}")
        if ours != theirs:
            return f"{name}{args} gave {ours}, {theirs} in the reference"

    def window(self):
        """He buys from the rack in the smith's ordinary window, as SIShops tells it."""
        town, crate = self.town, self.town.place("ForgeBox")
        count = min(self.rng.randint(1, 3), town.held("sword", crate))
        coin = town.carry("gold", count * self.rng.randint(70, 400), "ForgeBox")
        if count:
            town.player.AddItem(town.game, town.item("sword"), count)
            self.note(f"buys {count} in the window for {coin}, {town.ask('SoldOver', crate, count, coin)}")


class PeopleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bad = bad_day(people=True)
        # After a full robbery the player sleeps from half past nine on day 4, for a day or for eleven, and from the
        # evening of day 13. Hallbera sells her pickaxe on day 5 and all three leave one after the other. On day 14 the
        # captain adds to the wages, and she comes back and buys her own pickaxe again
        town = Town(12, people=True)
        town.carry("gold", -ALL, "VaultBox")
        town.game.play(24 * 3 + 13.5)
        town.game.clamp = True
        cls.sold, cls.asleep = town.copy(), town.copy()
        cls.sold.jump(25)
        cls.asleep.jump(24 * 11)
        town.game.play(24 * 9 + 11)
        cls.bought = town.copy()
        cls.bought.jump(14)

    def test_quiet_days_agree_at_every_hour(self):
        town = Town(1, people=True)
        for _ in range(24 * 6):
            town.game.play(1)
            self.assertEqual(town.faults(), [])

    def test_twenty_random_strangers_agree_with_the_reference(self):
        for seed in range(20):
            Stranger(seed, Town(17, people=True)).live(self)

    def test_the_pickaxe_goes_to_the_store_and_comes_back(self):
        for start, shelf, drawn in ((self.sold, 1, 0), (self.bought, 0, 700)):
            town = start.copy()
            self.assertEqual(town.branch["shelf"], 1 - shelf)
            town.game.finish(begin(town, "Refresh"))
            self.assertEqual((town.branch["shelf"], town.branch["rescue"]), (shelf, drawn))
            self.assertEqual(town.held("hers", town.place("Belethor")), shelf)
            self.assertEqual(town.held("hers", town.place("Hallbera")), 1 - shelf)

    def test_a_long_sleep_moves_real_pickaxes_and_real_coin(self):
        town = self.asleep.copy()
        town.game.finish(begin(town, "Refresh"))
        self.assertEqual(town.faults(), [])
        self.assertEqual((town.branch["rescue"], town.branch["hands"], town.branch["shelf"]), (0, 3, 0))
        moves = [(move.source.name, move.target.name, move.count) for move in town.game.journal
                 if move.item is town.item("hers") and move.source]
        self.assertEqual(moves, [("Hallbera", "Belethor", 1), ("Belethor", "Hallbera", 1)])
        self.assertEqual((town.held("gold", town.place("Belethor")), town.held("gold", town.place("Store"))), (8, 695))

    def test_hallbera_gets_what_the_merchant_still_has(self):
        """He can be robbed after the script has seen that he can pay, and before he pays."""
        got = set()
        for point in points(self.sold, "Refresh"):
            town = disturbed(self.sold, "Refresh", point, AMONG_PEOPLE["the general store is robbed"])
            self.assertEqual(town.faults(), [], point)
            got |= {line for line in town.journal() if ",pocket3,-" in line}
        self.assertEqual(got, {"town,106,pocket3,-5"})

    def test_nothing_is_lost_or_invented_whatever_people_go_through(self):
        acts = {**DISTURBANCES, **AMONG_PEOPLE}
        disturb(self, self.bad, ["HandOver"], acts, 2)
        for start in (self.sold, self.bought):
            disturb(self, start, ["Refresh"], acts, 2)

    def test_save_made_at_any_moment_goes_on(self):
        """At every sixth moment of each kind of business, and at every third one of a night that changes much."""
        for start, names, every in ((self.bad, [name for name in BUSINESS if name != "FirstVisit"], 6),
                                    (Town(12, people=True), ["FirstVisit"], 6),  # Nobody fetches coin in a strike
                                    (self.sold, ["Refresh"], 3), (self.bought, ["Refresh"], 3)):
            for n, name in enumerate(names):
                for point in points(start, name)[n % every::every]:
                    self.assertEqual(saved_at(start, name, point).faults(), [], f"{name}, switching point {point}")

    def test_what_others_can_read(self):
        """Every figure for texts, shops and people, through a robbery and all that follows."""
        town = Town(12, people=True)
        town.ask("FirstVisit"), town.ask("Entrust", "me")
        stolen, felt = town.carry("gold", -ALL, "VaultBox"), True
        for day in range(1, 40):
            town.game.play(24)  # Every evening at eight, after the last hour with something to do
            if day == 1:
                for item, count, box in (("gold", -20, "MineBox"), ("iron", -3, "PitBox"), ("sword", -1, "ForgeBox")):
                    town.carry(item, count, box)
            if day == 6:
                town.ask("Deposit", "me", 700)
            self.assertEqual(town.faults(), [])
            branch, read = town.reference()[0], lambda name: town.game.read(town.quest, name)
            self.assertEqual({name: read(name) for name in FIGURES},
                             {name: figure(branch) for name, figure in FIGURES.items()}, day)
            self.assertEqual([town.ask(name) for name in ("Offer", "Bid", "Reward", "Retail")],
                             [branch.offer(), branch.offer(), branch.reward(), branch.retail()])
            made = [5, 5, 5] + [row["made"] for row in branch.rows]  # The days before the opening were ordinary ones
            self.assertEqual([town.ask("MadeBefore", ago) for ago in (1, 2, 3)], made[:-4:-1])
            self.assertEqual(read("DaysToPayroll"), max(1, branch.due_day - day))
            hungry = sum(row["out"] for row in branch.rows)
            dear = branch.sword_at > 100 or branch.out
            self.assertEqual(read("IdleDays"), hungry if dear else 0)
            felt = felt and (dear or day == 1)  # Thefts from crate and pit are forgotten with the dear days, coin never
            self.assertEqual([read(f"Missing{what}") for what in ("Coin", "Goods", "Pit")], [stolen, felt, 3 * felt])
        self.assertEqual((branch.sword_at, hungry > 0, felt, read("MissingTakings")), (100, True, False, 0))

    def test_first_evening_before_any_midnight(self):
        """A visitor can come before the branch has run a single hour. All four are at the inn, and he gets an errand.
        What he takes out of a pocket or puts into one is counted in the morning."""
        for given in (600, 300, 0):
            town = Town(0.5, people=True)
            self.assertEqual(town.branch["hour"], -1)
            self.assertEqual([town.ask("DayOf", i) for i in range(4)], [0] * 4)
            self.assertTrue(all(town.ask("HasSupper", i) for i in range(4)))
            self.assertEqual([town.held("gold", town.place(name)) for name in CREW], [0, 93, 93, 93])
            self.assertEqual((town.ask("FirstVisit"), town.ask("Entrust", "me")), (250, 600))
            self.assertEqual(town.ask("HandOver", "me", given), given)
            self.assertEqual(town.held("gold", town.place("Brokk")), given)
            self.assertEqual(town.branch["playerClaim"], {600: 30, 300: -300, 0: -600}[given])
            town.carry("gold", -40, "Asgrim")
            feed(town, "Flavian", 3)
            for _ in range(20):
                town.game.play(24)
                self.assertEqual(town.faults(), [])

    def test_first_visit_counts_the_box_before_it_takes_anything(self):
        """Somebody has emptied half of the box, or waited for days, and nobody has looked since."""
        for left, got in ((700, 100), (600, 0), (100, 0)):
            town = Town(3, people=True)
            town.carry("gold", left - town.held("gold", town.place("VaultBox")), "VaultBox")
            self.assertEqual((town.ask("FirstVisit"), town.held("gold", town.place("VaultBox"))), (got, left - got))
            self.assertEqual(town.faults(), [])
        town = Town(3, people=True)
        town.jump(22.5)  # Half past nine on day 1. The wages have left the box, and the books do not know it yet
        self.assertEqual((town.ask("FirstVisit"), town.branch["heardFrom"]), (170, 1 + 8))
        self.assertEqual(town.faults(), [])

    def test_a_first_visitor_who_brings_the_missing_sum_brings_enough(self):
        """The clerk names what the wages lack. Nobody fetches coin before the crew is paid, or she would ask twice."""
        town = self.bad.copy()
        settle(town)
        self.assertEqual(town.ask("FirstVisit"), 0)
        lacks = max(0, town.branch["owed"] - town.branch["pouch"] + 500 - town.held("gold", town.place("VaultBox")))
        self.assertGreater(lacks, 0)
        self.assertEqual((town.ask("Deposit", "me", lacks), town.ask("FirstVisit")), (lacks, 0))
        town.game.play(24)
        self.assertEqual((town.branch["noticeKind"], town.branch["owed"] < 600), (0, True))  # The crew has been paid
        self.assertEqual(town.ask("FirstVisit") > 0, town.branch["customer"] > 0)
        town.game.play(24 * 3)
        self.assertGreater(town.branch["customer"] or town.ask("FirstVisit"), 0)  # At a later visit the family comes
        self.assertEqual(town.faults(), [])

    def test_two_visitors_at_once_cost_the_family_its_coin_once(self):
        town = Town(3, people=True)
        for _ in range(3):
            town.game.start(town.quest, "FirstVisit")
        town.game.finish()
        self.assertEqual(town.branch["customer"], 250)
        self.assertEqual(town.faults(), [])

    def test_the_sword_in_the_players_hand_stays_his(self):
        """RemoveItem would take it first, improved or not, and it would end as a plain one. Nobody is disarmed for
        nothing either."""
        quiet = Town(24, people=True)
        quiet.player.EquipItem(quiet.game, quiet.item("sword"))
        self.assertEqual(quiet.ask("DeliverSwords", "me", 9), 0)
        self.assertTrue(quiet.player.IsEquipped(quiet.game, quiet.item("sword")))
        town, seen = self.bad.copy(), []
        sword, before = town.item("sword"), town.held("sword")
        town.player.EquipItem(town.game, sword)
        thread = begin(town, "DeliverSwords")
        for point in range(1, 200):
            thread.interrupts[point] = lambda game: seen.append(
                (game.player.items[sword], game.player.IsEquipped(game, sword)))
        self.assertEqual(town.game.finish(thread), 3)
        self.assertEqual({equipped for held, equipped in seen if held < before}, {False})
        self.assertEqual(seen[0], (before, True))
        town.carry("sword", town.held("sword") - 1, "ForgeBox")  # Only the one in his hand is left
        town.player.EquipItem(town.game, sword)
        self.assertEqual((town.ask("DeliverSwords", "me", 1), town.held("sword")), (0, 1))
        for right, kept in ((True, 2), (False, 1)):  # Whoever holds one in each hand, or one in the left alone
            town = self.bad.copy()
            sword, town.branch["backlog"] = town.item("sword"), 20
            town.player.left = sword
            if right:
                town.player.EquipItem(town.game, sword)
            town.ask("DeliverSwords", "me", 99)
            self.assertEqual((town.held("sword"), town.player.left), (kept, None))

    def test_no_script_line_destroys_what_a_player_may_have_made(self):
        """Without a receiver RemoveItem destroys. The script does that only with what it has counted on the desk and
        with food that somebody eats. It never puts anything on, because the game would make what is not there."""
        text = (SOURCES / "SIBranch.psc").read_text(encoding="ascii")
        calls = re.findall(r"(\w+(?:\[\w+\])?)\.RemoveItem\(([^)]*)\)", text)
        final = {(who, args.split(", ")[0]) for who, args in calls if len(args.split(", ")) < 4}
        self.assertEqual(final, {("Desk", "item"), ("who", "Meals"), ("who", "kind")})
        self.assertNotIn("EquipItem(", text.replace("UnequipItem(", ""))
        for name in ("SITalk", "SIStory", "SITeller", "SIForgeBook"):  # Here everything goes from hand to hand
            text = (SOURCES / f"{name}.psc").read_text(encoding="ascii")
            for args in re.findall(r"\w+\.RemoveItem\(([^)]*)\)", text):
                self.assertTrue(args.startswith("Letter") or len(args.split(", ")) == 4, f"{name}: {args}")
            self.assertNotIn(".AddItem(", text, name)  # What a script makes is plain

    def test_what_the_dead_carried(self):
        town = Town(24 * 5 + 1.8, people=True)  # Day 5, ten minutes to ten. All have just been paid
        purse = {name: town.held("gold", town.place(name)) for name in CREW}
        town.game.play(1)
        load = town.held("iron", town.place("Ketil"))
        self.assertGreater(load, 5)
        for name in ("Asgrim", "Ketil"):
            kill(town, name)
        town.game.play(2)
        self.assertEqual(town.faults(), [])
        self.assertEqual((town.held("gold", town.place("Asgrim")), town.held("iron", town.place("Ketil"))), (0, load))
        self.assertAlmostEqual(town.held("gold", town.place("Flavian")), sum(purse.values()) / 2, delta=1)
        town.game.play(10)
        spent = town.held("gold", town.place("Hulda")) - 7
        self.assertGreater(spent, 50)
        kill(town, "Hulda")
        town.game.play(24 * 6)
        self.assertEqual(town.faults(), [])
        self.assertEqual(town.held("gold", town.place("Hulda")), spent + 7)
        self.assertGreater(town.branch["delivered"], 0)  # Somebody without a name carries the iron

    def test_without_brokk_nobody_carries_the_wages(self):
        """What he held for them goes back into the strongbox, and the vault pays the crew by itself."""
        town = Town(24 * 5 + 2, people=True)
        self.assertEqual(town.ask("HandOver", "me", 300), 300)
        self.assertEqual(town.held("gold", town.place("Brokk")), 300)
        kill(town, "Brokk")
        town.game.play(1)
        self.assertEqual(town.faults(), [])
        self.assertEqual((town.branch["pouch"], town.held("gold", town.place("Brokk"))), (0, 0))
        self.assertIn(300, town.branch["page"])
        self.assertEqual((town.ask("Entrust", "me"), town.ask("HandOver", "me", 300)), (0, 0))
        town.game.play(24 * 8)
        self.assertEqual(town.faults(), [])
        self.assertEqual((town.branch["strikeLost"], town.branch["hired"]), (0, 1))

    def test_hallbera_keeps_a_pickaxe_that_somebody_has_given_her(self):
        town = Town(12, people=True)
        town.carry("gold", -ALL, "VaultBox")
        town.game.play(24 * 4 + 15)  # Day 5 at eleven. She has just sold it
        self.assertEqual((town.carry("hers", -1, "Belethor"), town.ask("DayOf", 3)), (1, 2))
        town.carry("hers", 1, "Hallbera")
        for _ in range(7):
            town.game.play(24)
            self.assertEqual(town.faults(), [])
            self.assertEqual(town.held("hers", town.place("Hallbera")), 1)
        self.assertEqual(town.ask("DayOf", 3), 4)  # She begs with it at her belt

    def test_whoever_robs_the_innkeeper_every_hour_gets_last_evenings_coin_once(self):
        """The rest of the town's coin stays out of his reach, and what she has of her own is not the town's loss."""
        town, loot = Town(17, people=True), []
        for _ in range(52):
            loot.append(town.carry("gold", -ALL, "Hulda"))
            town.game.play(1)
            self.assertEqual(town.faults(), [])
        evenings = [row["inn"] for row in town.reference()[0].rows]
        self.assertEqual([coins for coins in loot if coins], [7, *evenings])
        self.assertGreater(min(evenings), 100)

    def test_new_coin_in_the_innkeepers_pocket_is_hers(self):
        """Skyrim rolls her own coin anew whenever she is shown again, and what a script has taken out comes back with it.
        If the town got that, it would grow richer every evening. It gets back only what an earlier roll has cost it."""
        town = Town(24 * 5 + 21, people=True)
        for coins in (36, -30, 20, 36, -200, 40):
            town.carry("gold", coins, "Hulda")
            town.game.play(1)
            self.assertEqual(town.faults(), [])
        told = [int(line.split(",")[-1]) for line in town.journal() if ",till," in line]
        self.assertEqual(told[:3], [-30, 20, 10])
        self.assertEqual(told[4:], [40])
        self.assertLess(told[3], -40)

    def test_a_coin_stolen_back_earns_no_second_fee(self):
        """Whoever takes one coin out of Brokk's pocket can fetch one from the clerk, but he signs for it only once."""
        town = Town(24 * 5 + 21, people=True)
        self.assertEqual((town.ask("Entrust", "me"), town.ask("HandOver", "me", 600)), (600, 600))
        self.assertEqual(town.branch["playerClaim"], 30)
        for hour in range(1, 9):
            town.carry("gold", -1, "Brokk")
            town.game.play(1)
            self.assertEqual((town.ask("Entrust", "me"), town.ask("HandOver", "me", 1)), (1, 1))
            self.assertEqual(town.branch["playerClaim"], 30 - hour)
            self.assertEqual(town.faults(), [])

    def test_people_are_found_by_their_numbers_if_a_save_does_not_know_the_list(self):
        town = Town.found_in(world(people=True).game)
        town.branch["People"] = None
        self.assertEqual(town.faults(), [])
        self.assertEqual([one.name for one in town.branch["People"]], list(CREW))
        town.game.play(24 * 6)
        self.assertEqual(town.faults(), [])
        figures = Town(24)  # Without a pit nobody is missing
        self.assertIsNone(figures.branch["People"])


if __name__ == "__main__":
    unittest.main()
