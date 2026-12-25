"""The compiled town script against the reference. Without the Creation Kit these tests are skipped."""

import random
import unittest

from tests.small_town import Town, setUpModule


class TownTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.town = Town(24 * 5 + 2)  # Day 5 at 10 in the morning, after the second payroll
        # Four days after a robbed crate, every kind of business has something to do
        cls.busy = cls.town.copy()
        cls.busy.game.play(3)
        cls.busy.carry("iron", -99, "ForgeBox")
        cls.busy.game.call(cls.busy.quest, "Deposit", cls.busy.player, 700)
        cls.busy.game.play(93)

    def test_month_of_play_agrees_with_the_reference(self):
        town = Town(24 * 32)
        self.assertEqual(town.faults(), [])
        self.assertEqual(town.branch["paidDay"], 29)

    def test_hard_times_agree_with_the_reference(self):
        """Weeks of theft bring out rules that an ordinary month never needs."""
        def every(days, *thefts):
            return lambda town, day: day < days and [town.carry(item, -10**9, box) for item, box in thefts]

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
        ends = []
        for steps in ([24 * 9], [1] * 24 * 9, [8.5, 31, 0.25, 100, 76.25]):
            town = self.town.copy()
            for hours in steps:
                town.game.wait(hours)
            self.assertEqual(town.faults(), [])
            ends.append({name: str(value) for (_, name), value in town.branch.values.items() if name != "turn"})
        self.assertEqual(ends[1], ends[0])
        self.assertEqual(ends[2], ends[0])

    # What can happen at any moment, even in the middle of the branch's own work

    DISTURBANCES = {
        "a thief takes 300": lambda town: town.carry("gold", -300, "VaultBox"),
        "a thief takes it all": lambda town: town.carry("gold", -10**9, "VaultBox"),
        "someone adds 40 coins": lambda town: town.carry("gold", 40, "VaultBox"),
        "a thief takes the takings": lambda town: town.carry("gold", -10**9, "MineBox"),
        "someone tips the miners": lambda town: town.carry("gold", 25, "MineBox"),
        "someone empties the crate": lambda town: [town.carry(item, -99, "ForgeBox") for item in ("iron", "sword")],
        "someone adds 7 ingots": lambda town: town.carry("iron", 7, "ForgeBox"),
        "the purse is emptied": lambda town: town.carry("gold", 10**9, "VaultBox"),
        "the pack is emptied": lambda town: [town.carry(item, 99, "ForgeBox") for item in ("iron", "sword")],
        "another customer deposits": lambda town: town.game.start(town.quest, "Deposit", town.player, 90),
        "another customer withdraws": lambda town: town.game.start(town.quest, "Withdraw", town.player, 60),
        "someone reads the notice": lambda town: town.game.start(town.quest, "Refresh"),
        "nine hours pass": lambda town: town.jump(9)}
    BUSINESS = {
        "Deposit": ("gold", 500), "Withdraw": ("gold", 200), "SellIron": ("iron", 6), "DeliverSwords": ("sword", 3),
        "BuySword": ("gold", None), "BuyOnAccount": ("gold", None), "CustomerWithdraws": ("gold", 150),
        "Refresh": (None, None), "Loaded": (None, None)}

    def begin(self, town, name):
        """Start one piece of business and return its thread."""
        kind, amount = self.BUSINESS[name]
        who = [] if name in ("Refresh", "Loaded", "CustomerWithdraws") else [town.player]
        return town.game.start(town.quest, name, *who, *([] if amount is None else [amount]))

    def disturbed(self, start, name, point, act):
        town = start.copy()
        thread = self.begin(town, name)
        thread.interrupts[point] = lambda game: act(town)
        town.game.finish(thread)
        town.game.finish()
        return town

    def disturb(self, *names):
        """Try every disturbance at every switching point of these kinds of business."""
        start = self.busy.copy()
        start.game.clamp = True  # A thief can be faster, and then the branch asks for more than is left
        start.jump(2.5)  # The noon delivery is due and has not run yet
        for name in names:
            thread = self.begin(town := start.copy(), name)
            self.assertNotEqual(town.game.finish(thread), 0, name)
            for point in range(1, thread.points + 1):
                for title, act in self.DISTURBANCES.items():
                    if found := self.disturbed(start, name, point, act).faults():
                        self.fail(f"{name}, {title} at switching point {point}: {found}")

    def test_nothing_is_lost_or_invented_while_the_counter_is_busy(self):
        self.disturb("Deposit", "Withdraw", "CustomerWithdraws")

    def test_nothing_is_lost_or_invented_while_the_smith_trades(self):
        self.disturb("SellIron", "DeliverSwords")

    def test_nothing_is_lost_or_invented_while_a_sword_is_sold(self):
        self.disturb("BuySword", "BuyOnAccount")

    def test_nothing_is_lost_or_invented_while_the_branch_catches_up(self):
        self.disturb("Refresh", "Loaded")

    def test_coin_stolen_while_it_was_paid_out_is_missing_at_the_payday(self):
        """The books of the strongbox can then be below zero. The captain still covers one payroll only."""
        start = self.busy.copy()
        start.game.clamp = True
        for _ in range(2):  # The second payday follows one that failed, so the captain helps out
            start.game.play(24 * 3 + 12)
            thread = self.begin(town := start.copy(), "CustomerWithdraws")
            town.game.finish(thread)
            lowest = 0
            for point in range(1, thread.points + 1):
                town = self.disturbed(start, "CustomerWithdraws", point, self.DISTURBANCES["a thief takes it all"])
                town.game.call(town.quest, "Refresh")
                lowest = min(lowest, town.branch["vault"])
                town.game.play(24)
                self.assertEqual(town.faults(), [], point)
            self.assertLess(lowest, 0)
            start.carry("gold", -10**9, "VaultBox")
            start.game.play(12)
            start.game.call(start.quest, "Deposit", start.player, 300)

    def test_takings_stolen_on_their_way_to_the_bank_are_missed_by_the_mine(self):
        start = self.town.copy()
        start.game.clamp = True
        start.game.play(24 * 3 + 8.5)
        start.jump(1)  # Seven in the evening before a payday. The takings go to the bank
        owed = set()
        thread = self.begin(town := start.copy(), "Refresh")
        town.game.finish(thread)
        for point in range(1, thread.points + 1):
            # With an empty strongbox nobody digs, so the next evening brings no takings to cover the gap
            town = self.disturbed(start, "Refresh", point, lambda town: [
                town.carry("gold", -10**9, box) for box in ("MineBox", "VaultBox")])
            self.assertEqual(town.faults(), [], point)
            owed.add(town.branch["mine"])
            town.game.play(48)
            self.assertEqual(town.faults(), [], point)
        self.assertLess(min(owed), 0)

    def test_save_made_at_any_moment_goes_on(self):
        start = self.busy.copy()
        start.jump(2.5)
        for name in self.BUSINESS:
            thread = self.begin(town := start.copy(), name)
            town.game.finish(thread)
            for point in range(1, thread.points + 1):
                saved = []
                self.disturbed(start, name, point, lambda town: saved.append(town.loaded()))
                town = saved[0]
                town.game.finish()
                self.assertEqual(town.faults(), [], f"{name} saved at switching point {point}")

    def test_crowd_in_any_order(self):
        rolls = random.Random(7)
        for seed in range(40):
            town = self.busy.copy()
            town.game.chooser, town.game.clamp = random.Random(seed), True
            for _ in range(4):
                self.begin(town, rolls.choice(list(self.BUSINESS)))
                rolls.choice(list(self.DISTURBANCES.values()))(town)
            town.game.finish()
            self.assertEqual(town.faults(), [], f"seed {seed}")

    def test_work_that_was_lost_does_not_block_the_branch(self):
        """A script update can end a function in the middle. The next load has to notice."""
        thread = self.begin(town := self.town.copy(), "Deposit")
        while not town.branch["busy"]:
            town.game.step(thread)
        town.game.end(thread)
        self.assertEqual(town.game.call(town.quest, "Deposit", town.player, 10), -1)
        after = town.loaded()
        after.game.finish()
        self.assertEqual(after.game.call(after.quest, "Deposit", after.player, 10), 10)
        self.assertEqual(after.faults(), [])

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
        self.assertEqual([int(hour) for hour in hours[:8]], [12, 18, 19, 20, 7, 8, 9, 12])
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
            town = Town(hour=hour)
            self.assertFalse(town.game.read(town.quest, "Behind"))
            self.assertEqual(town.branch["epoch"], 24 * (int(hour // 24) + 1), hour)
            town.game.play(60)
            self.assertEqual(town.faults(), [], hour)

    def test_goods_already_in_the_boxes_are_part_of_the_opening_stock(self):
        town = Town(1, [("VaultBox", "gold", 500), ("MineBox", "gold", 9), ("ForgeBox", "iron", 33),
                        ("ForgeBox", "sword", 1)])
        self.assertEqual([town.held(item, town.place(box)) for box, item in (
            ("VaultBox", "gold"), ("MineBox", "gold"), ("ForgeBox", "iron"), ("ForgeBox", "sword"))], [1370, 0, 20, 2])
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


if __name__ == "__main__":
    unittest.main()
