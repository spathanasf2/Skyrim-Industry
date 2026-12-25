"""The compiled scripts in the simulated game. Without the Creation Kit these tests are skipped."""

from collections import namedtuple
from contextlib import redirect_stdout
from fractions import Fraction
from io import StringIO
import random
import unittest
from unittest.mock import patch

from integration import journal, live, probe, rehearse, test_plugins, tour
from integration.branch_plugin import NAME, SCRIPTS, build, heavy_coin
from integration.fake_game import Actor, FakeGame
from integration.vm import native
from tests.test_integration_branch_plugin import GOLD, SITE, invented, number
from tests.test_integration_compile import creation_kit


COIN = ("vault", "town", "mine", "crew", "forge", "buyer", "customer")
# What the numbers on each page mean, in their order
PAGES = {name: namedtuple(name, fields) for name, fields in {
    "SICounterText": "purse account days", "SIReportText": "day box lent owed own missing",
    "SILedgerText": "midnight takings wages loans paid_in paid_out difference next_midnight",
    "SIOrdersText": "iron missing bid late rack price ordered made_2 made_1", "SIOpeningText": "",
    "SIWorkingText": "day days account missing", "SIVaultShortText": "day short box",
    "SIAfterText": "day strike short lost captain late days missing"}.items()}


def setUpModule():
    if not creation_kit():
        raise unittest.SkipTest("needs the Creation Kit's compiler and script sources")
    rehearse.compiled(live.TESTS["battery"].scripts + SCRIPTS)


class Town:
    """The mod in a simulated game, with a player who carries coin, iron and swords."""

    def __init__(self, hours=0, found=(), **options):
        """found is what lies in the boxes before the branch opens, as (box, item, count)."""
        scripts = rehearse.compiled(SCRIPTS)
        self.game = rehearse.world(build(SITE, invented(), scripts), scripts, **options).game
        self.branch["Tag"] = "town"  # Write a journal
        for item, count in (("gold", 5000), ("iron", 40), ("sword", 9)):
            self.player.AddItem(self.game, self.item(item), count)
        for box, item, count in found:
            self.place(box).AddItem(self.game, self.item(item), count)
        self.game.settle()
        self.before, self.past = self.totals(), []
        self.game.play(hours)

    def copy(self, game=None):
        """Another town that goes on from here, or in a game loaded from a save of this one."""
        twin = object.__new__(Town)
        twin.game, twin.before, twin.past = game or self.game.save(), self.before, list(self.past)
        return twin

    def loaded(self):
        """The town after loading a save made at this moment. Its journal goes on without a gap."""
        twin = self.copy(self.game.load())
        twin.past = self.journal()
        twin.game.logs["skyrimindustry"] = []
        return twin

    def journal(self):
        rows = [*self.game.closed_logs, *self.game.logs.items()]
        return self.past + [line for name, lines in rows if name == "skyrimindustry" for line in lines]

    def item(self, name):
        return self.game.find({"gold": "Gold001", "iron": "stock 05ACE4", "sword": "stock 012EB7"}[name])

    def place(self, name):
        """A reference by its name in the site plan."""
        return self.game.find(f"REFR {number(name):06X}")

    @property
    def player(self):
        return self.game.player

    @property
    def quest(self):
        return self.game.find("SIBranchQuest")

    @property
    def branch(self):
        return self.game.instance(self.quest, "SIBranch")

    def held(self, name, box=None):
        return (box or self.player).items.get(self.item(name), 0)

    def carry(self, name, count, box):
        """The player moves things into a box or, below zero, out of it, as far as there are any."""
        source, target = (self.player, self.place(box)) if count > 0 else (self.place(box), self.player)
        count = min(abs(count), self.held(name, source))
        if count:
            source.RemoveItem(self.game, self.item(name), count, True, target)
        return count

    def jump(self, hours):
        """The clock moves on, as during a wait, before any script notices."""
        self.game.jump(Fraction(hours))

    def totals(self):
        """Coin, and iron with each sword as two ingots, in the player's hands and in the books."""
        row, swords = self.branch, self.held("sword")
        return (self.held("gold") + sum(row[name] for name in COIN),
                self.held("iron") + row["mineIron"] + row["forgeIron"] - row["oreIn"]
                + 2 * (swords + row["forgeSword"] + row["buyerSword"] + row["swordsOut"]))

    def faults(self):
        """Everything wrong with the town once all scripts have ended."""
        game, row, found = self.game, self.branch, []
        game.clamp = False  # At rest no script may ask for more than there is
        game.call(self.quest, "Refresh")
        if self.totals() != self.before:
            found.append(f"coin and iron went from {self.before} to {self.totals()}")
        for box, item, booked, left in (
                ("VaultBox", "gold", "vault", "vaultLeft"), ("MineBox", "gold", "mine", "mineLeft"),
                ("ForgeBox", "iron", "forgeIron", "ironLeft"), ("ForgeBox", "sword", "forgeSword", "swordLeft")):
            there = self.held(item, self.place(box))
            if not there == row[left] == max(0, row[booked]):
                found.append(f"{there} {item} in the box, {row[booked]} in the books, {row[left]} last seen")
        if game.find("REFR 000832").items:
            found.append("something was left on the desk")
        if row["busy"] or game.read(self.quest, "Behind"):
            found.append("the branch is still at work")
        game.audit()
        return found + journal.replay(journal.rows("\n".join(self.journal()))).get("town", ["no journal"])

    def use(self, name, *choices):
        """The player opens a book or a notice and presses these buttons. Returns [(text, its numbers)]
        of every page shown, then the lines in the corner of the screen."""
        game = self.game
        pages, notices = len(game.shown), len(game.notices)
        game.choices.extend(choices)
        for thread in game.activate(self.place(name)):
            game.finish(thread)
        if game.choices:
            raise AssertionError(f"{len(game.choices)} buttons were never pressed")
        shown = [(row.message.name, PAGES[row.message.name](*row.numbers)) for row in game.shown[pages:]]
        for page, numbers in shown:
            if page == "SILedgerText" and sum(numbers[:-1]) != numbers[-1]:
                raise AssertionError(f"yesterday's page does not add up: {numbers}")
        return shown, game.notices[notices:]


class SelfTests(unittest.TestCase):
    """The plugins with which Skyrim will test itself pass their own judges here."""

    def play(self, name, **options):
        """The live command itself, with the simulated game in place of Skyrim. Returns the log."""
        with redirect_stdout(StringIO()) as told:
            code, log = rehearse.play(name, **options)
        self.assertEqual(code, 0, told.getvalue())
        return log

    def test_battery_agrees_with_the_reference_for_several_orders_of_events(self):
        for seed in (None, 1, 2):
            with self.subTest(seed=seed):
                self.play("battery", seed=seed)

    def test_battery_gives_the_same_verdict_at_any_hour_and_frame_rate(self):
        """In Skyrim most calls wait for the next frame. Here each one takes two."""
        for options in (dict(hour=0), dict(hour=13), dict(hour=21), dict(pace=Fraction(1, 40)),
                        dict(pace=Fraction(1, 240)), dict(frame=Fraction(16, 1000))):
            with self.subTest(**options):
                self.play("battery", **options)

    def test_probe_runs_to_its_end_and_finds_what_the_simulator_assumes(self):
        for options in ({}, dict(pace=Fraction(1, 60)), dict(frame=Fraction(16, 1000))):
            with self.subTest(**options):
                self.assertEqual(probe.answers(self.play("probe", **options))["early_timer"], [[0, 1]])

    def test_second_life_does_not_depend_on_the_news_that_a_save_was_loaded(self):
        """The probe reports that the news is missing. Everything else still counts."""
        tell = FakeGame.tell
        with patch.object(FakeGame, "tell", lambda game, thing, event, *more: [] if event == "OnPlayerLoadGame"
                          else tell(game, thing, event, *more)):
            self.play("battery")
            with redirect_stdout(StringIO()) as told:
                rehearse.play("probe")
        self.assertIn("holds A function that was waiting when saved carries on", told.getvalue())
        self.assertIn("FAILS The player alias hears that a save was loaded", told.getvalue())

    def test_a_game_that_loads_nothing_after_the_death_is_noticed(self):
        def survive(self, game, killer: "Actor" = None):
            """As if the engine did something else after the player's death."""

        with patch.object(Actor, "Kill", native(survive)):
            for name, line in (("probe", "FAILS The player's death loads the save that was made last"),
                               ("battery", "the save was never loaded")):
                with redirect_stdout(StringIO()) as told:
                    code, _ = rehearse.play(name)
                self.assertEqual(code, 1)
                self.assertIn(line, told.getvalue())

    def test_one_branch_that_never_answers_does_not_hide_the_others(self):
        scripts = rehearse.compiled(live.TESTS["battery"].scripts)
        game = rehearse.world(test_plugins.battery(scripts), scripts).game
        broken = game.instance(game.find("SIBatteryQuiet"), "SIBranch")
        while not game.over:  # The first life
            if not game.turn():
                game.pass_time()
            if broken["opened"]:
                broken["busy"] = True  # As after an error in the middle of a transfer
        self.assertLess(game.clocks["real"], 300)
        self.assertEqual(len(game.saves), 1)
        (_, lines), = game.closed_logs
        self.assertEqual({line.split(":")[0] for line in journal.outside(journal.rows("\n".join(lines)))}, {"quiet"})

    def test_tour_finds_everything_that_the_plan_names(self):
        scripts, stock = rehearse.compiled(live.TESTS["tour"].scripts), invented()
        mod = build(SITE, stock, scripts)
        files = {**mod, **heavy_coin(GOLD), **test_plugins.tour(scripts, SITE, mod[NAME])}
        game = rehearse.world(files, scripts).game
        game.choices.extend(rehearse.ANSWERS["tour"])
        lines = rehearse.finish(game, 1000)["sitour"]
        self.assertEqual([title for title, held, _ in tour.met(SITE, "\n".join(lines)) if not held], [])
        self.assertEqual([row.message.name for row in game.shown], ["SICounterText"])
        self.assertEqual(game.find("Survival_PlayerHasBeenPrompted").value, 1)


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


class VisitTests(unittest.TestCase):
    """What the player sees and does with the books, the notice and the smithy's shelf."""

    @classmethod
    def setUpClass(cls):
        cls.town = Town(24 * 5 + 2)

    def test_account_book(self):
        town = self.town.copy()
        pages, notices = town.use("AccountBook", 0, 1, 2, 3, 3, 4, 5, 7)
        self.assertEqual([numbers for _, numbers in pages], [
            (5000, 0, 4), (4900, 100, 4), (4400, 600, 4), (0, 5000, 4), (100, 4900, 4), (200, 4800, 4), (700, 4300, 4),
            (5000, 0, 4)])
        self.assertEqual(notices, [])
        self.assertEqual(town.faults(), [])

    def test_account_book_explains_what_it_cannot_do(self):
        town = self.town.copy()
        town.use("AccountBook", 2, 7)
        _, notices = town.use("AccountBook", 0, 2, 7)
        self.assertEqual(notices, ["You do not carry that much coin."] * 2)
        _, notices = town.use("AccountBook", 5, 3, 5, 7)
        self.assertEqual(notices, ["Your account does not hold that much."] * 2)

    def test_short_strongbox_pays_what_it_has(self):
        town = self.town.copy()
        town.use("AccountBook", 1, 7)
        town.carry("gold", 400 - town.held("gold", town.place("VaultBox")), "VaultBox")
        pages, notices = town.use("AccountBook", 4, 7)
        self.assertEqual(pages[1][1][1], 100)
        self.assertEqual(notices, ["The strongbox is short. The branch still owes you 100."])
        self.assertEqual(town.faults(), [])

    def test_stealing_back_a_deposit_does_not_multiply_it(self):
        """The branch owns 1,000 itself. Whatever is missing beyond that stays unpaid in the account."""
        town = self.town.copy()
        town.game.play(24 * 3)  # The day before a payday, with more than 1,000 in the box
        for _ in range(5):
            town.use("AccountBook", 1, 1, 7)
            town.carry("gold", -1000, "VaultBox")
        pages, _ = town.use("AccountBook", 6, 1, 7)
        self.assertEqual((pages[1][1].own, pages[1][1].missing), (-4000, 5000))
        pages, notices = town.use("AccountBook", 5, 7)
        self.assertEqual(town.held("gold"), 5000 + 1000)  # Everything the player ever had, and the branch's own
        self.assertEqual(notices, ["The branch has lost too much coin to pay more now. It still owes you 4000."])
        self.assertEqual(town.use("OrderBook", 3, 7)[1], ["The branch cannot pay the smith for you now."])
        self.assertEqual(town.faults(), [])

    def test_ledger_adds_up_and_the_report_matches_the_box(self):
        town = self.town.copy()
        town.use("AccountBook", 1, 3, 7)
        town.carry("gold", -250, "VaultBox")
        town.game.play(24)
        pages, _ = town.use("AccountBook", 6, 0, 0, 6, 1, 7)
        self.assertEqual([name for name, _ in pages], [
            "SICounterText", "SIReportText", "SILedgerText", "SICounterText", "SIReportText", "SICounterText"])
        report, ledger = pages[1][1], pages[2][1]
        self.assertEqual((ledger.paid_in, ledger.paid_out, ledger.difference), (500, -100, -250))
        self.assertEqual((report.day, report.box), (6, town.held("gold", town.place("VaultBox"))))
        self.assertEqual((report.own, report.missing), (1000 - 250, 250))
        self.assertEqual(report.box + report.lent - report.owed, report.own)

    def test_ledger_adds_up_on_the_first_day_too(self):
        pages, _ = Town(1).use("AccountBook", 6, 0, 0, 7)
        self.assertEqual(pages[2], ("SILedgerText", (1370, 0, 0, 0, 0, 0, 0, 1370)))

    def test_hour_that_passes_while_the_branch_wakes_is_not_skipped(self):
        """The clock moves between two calls of one waking, by seconds past noon or by whole hours."""
        for seconds, hours in ((4, 0), (0, 1), (0, 3), (0, 9)):
            start = self.town.copy()
            start.jump(Fraction(2) - Fraction(38, 3600))  # Two seconds before the branch would call it noon
            for at in range(1, 24):
                town = start.copy()
                thread = town.game.start(town.quest, "Wake")
                thread.interrupts[at] = lambda game, town=town: town.jump(hours + Fraction(seconds, 3600))
                town.game.finish(thread)
                town.game.play(Fraction(1, 5))
                self.assertFalse(town.game.read(town.quest, "Behind"), (at, seconds, hours))
                self.assertEqual(town.faults(), [])

    def test_branch_that_was_kept_busy_tries_again_soon(self):
        town = self.town.copy()
        town.branch["busy"] = True  # A customer is served while noon passes
        town.game.wait(3)
        town.game.play(Fraction(1, 25))
        town.branch["busy"] = False
        town.game.play(Fraction(1, 60))  # Three seconds. The timer of the clock would take 45
        self.assertEqual(town.branch["hour"] % 24, 13)
        self.assertEqual(town.faults(), [])

    def test_theft_on_the_first_evening_is_on_the_next_page(self):
        town = Town(1)
        self.assertEqual(town.use("AccountBook", 6, 1, 7)[0][1][1].day, 0)
        town.game.play(13)
        town.carry("gold", -10**9, "VaultBox")
        town.game.play(12)
        (_, report), (_, ledger) = town.use("AccountBook", 6, 0, 0, 7)[0][1:3]
        self.assertEqual((report.day, ledger.midnight, ledger.difference, ledger.next_midnight), (1, 1370, -1370, 0))

    def test_taking_your_own_things_back_is_no_theft(self):
        town = self.town.copy()
        town.game.play(3)

        def missing():
            pages = town.use("AccountBook", 6, 1, 7)[0][1], *town.use("OrderBook", 7)[0], *town.use("MineNotice", 0)[0]
            return [page.missing for _, page in pages]

        for name, box in (("gold", "VaultBox"), ("gold", "MineBox"), ("iron", "ForgeBox"), ("sword", "ForgeBox")):
            town.carry(name, 9, box)
            self.assertEqual(missing(), [0, 0, 0])
            town.carry(name, -9, box)
            self.assertEqual(missing(), [0, 0, 0])
        town.carry("iron", -4, "ForgeBox")
        self.assertEqual(town.use("OrderBook", 7)[0][0][1].missing, 4)
        self.assertEqual(town.faults(), [])

    def test_old_gift_does_not_hide_a_theft(self):
        for town in (Town(3), self.town.copy()):  # On the opening evening and on an ordinary day
            town.carry("gold", 500, "VaultBox")
            self.assertEqual(town.use("AccountBook", 6, 1, 7)[0][1][1].missing, 0)
            town.game.play(24)
            town.carry("gold", -300, "VaultBox")
            self.assertEqual(town.use("AccountBook", 6, 1, 7)[0][1][1].missing, 300)
            town.game.play(24)
            self.assertEqual(town.faults(), [])

    def test_quick_presses_open_one_page(self):
        for name, leave in (("AccountBook", 7), ("OrderBook", 7), ("MineNotice", 0)):
            town = self.town.copy()
            town.game.choices.append(leave)
            for _ in range(3):
                town.game.activate(town.place(name))
            town.game.finish()
            self.assertEqual(len(town.game.shown) - len(self.town.game.shown), 1, name)
            self.assertEqual(len(town.use(name, leave)[0]), 1)  # And it opens again

    def test_order_book(self):
        town = self.town.copy()
        pages, notices = town.use("OrderBook", 1, 2, 6, 0, 7)
        self.assertEqual([name for name, _ in pages], ["SIOrdersText"] * 3 + ["SIWorkingText", "SIOrdersText"])
        self.assertEqual({(page.iron, page.bid, page.missing) for name, page in pages if name == "SIOrdersText"},
                         {(20, 17, 0)})
        self.assertEqual(notices, ["The smith has enough iron. He buys from you when he has fewer than twenty ingots."])
        self.assertEqual(town.held("sword"), 10)
        self.assertEqual(town.faults(), [])

    def test_smith_keeps_room_for_the_mine_while_it_delivers(self):
        def sold(town, button):
            town.carry("iron", -99, "ForgeBox")
            purse = town.held("gold")
            pages, notices = town.use("OrderBook", button, 7)
            self.assertEqual((pages[0][1].iron, pages[0][1].bid, notices), (0, 20, []))
            self.assertEqual(town.held("gold") - purse, 20 * pages[1][1].iron)
            self.assertEqual(town.faults(), [])
            return pages[1][1].iron

        self.assertEqual(sold(self.town.copy(), 0), 5)
        # He could pay for more, but the mine delivers at noon
        rich = self.town.copy()
        for _ in range(2):
            rich.use("OrderBook", 2, 7)
        self.assertEqual(sold(rich, 1), 20)
        rich.game.play(24 * 3 + 12)
        rich.carry("gold", -10**9, "VaultBox")
        rich.game.play(12)  # Nobody digs, so he fills his store
        pages, notices = rich.use("OrderBook", 1, 7)
        self.assertEqual([page.iron for _, page in pages], [20, 20])
        self.assertEqual(notices, ["The smith has enough iron. He buys from you when he has fewer than twenty ingots."])
        rich.carry("iron", -6, "ForgeBox")
        pages, _ = rich.use("OrderBook", 1, 7)
        self.assertEqual(pages[0][1].iron, 14)
        self.assertGreater(pages[1][1].iron, 20)

    def test_trading_every_day_does_not_stop_the_mine(self):
        """One sword bought and iron sold each evening once shut the mine within nine days."""
        town = self.town.copy()
        town.game.play(9)
        for _ in range(25):
            town.use("OrderBook", 2, 1, 7)
            town.game.play(24)
            self.assertEqual(town.use("MineNotice", 0)[0][0][0], "SIWorkingText")
        self.assertEqual(town.faults(), [])

    def test_deposit_that_saves_a_payday_comes_back_in_full(self):
        """The branch first owes more than it owns. The mine's profit makes up for it."""
        town = Town(24 * 8 + 14)  # The evening before a payday
        purse = town.held("gold")
        loot = town.carry("gold", -10**9, "VaultBox")
        town.use("AccountBook", 1, 0, 7)
        self.assertGreater(town.held("gold"), purse)
        town.game.play(12)
        for _ in range(12):
            town.game.wait(24 * 8)  # Always just after a payday, when a withdrawal hurts nobody
            town.use("AccountBook", 5, 7)
        self.assertEqual(town.held("gold") - purse, loot)
        self.assertEqual(town.branch["strikeLost"], 0)
        self.assertEqual(town.faults(), [])

    def test_sword_can_be_paid_from_the_account(self):
        """The coin goes from the strongbox to the smith. The player never carries it."""
        town = self.town.copy()
        _, notices = town.use("OrderBook", 3, 7)
        self.assertEqual(notices, ["Your account does not cover one."])
        town.use("AccountBook", 0, 7)
        purse, box, smith = town.held("gold"), town.held("gold", town.place("VaultBox")), town.branch["forge"]
        _, notices = town.use("OrderBook", 3, 3, 7)
        self.assertEqual(notices, ["Your account does not cover one."])
        self.assertEqual((town.held("sword"), town.held("gold"), town.branch["playerClaim"]), (10, purse, 40))
        self.assertEqual((town.held("gold", town.place("VaultBox")), town.branch["forge"]), (box - 60, smith + 60))
        self.assertEqual(town.faults(), [])

    def test_order_book_lists_the_last_order_and_two_days_of_work(self):
        self.assertEqual(Town(2).use("OrderBook", 7)[0][0][1][-3:], (5, 5, 5))  # Ordinary days before the first
        town = self.town.copy()
        town.game.play(3)
        town.carry("iron", -99, "ForgeBox")
        for hours in (4, 4, 5, 24, 24, 24):
            days = journal.days(journal.rows("\n".join(town.journal())))["town"]
            pages, _ = town.use("OrderBook", 7)
            self.assertEqual(list(pages[0][1][-3:]), [days[-1]["ordered"], days[-2]["made"], days[-1]["made"]])
            town.game.play(hours)
        self.assertLess(min(day["made"] for day in days), 5)

    def test_order_book_shows_that_the_captain_has_run_out_of_coin(self):
        """Such a town has no late swords and ordinary prices. Only the order gives it away."""
        town = self.town.copy()
        town.branch["town"], town.branch["buyer"] = town.branch["town"] + town.branch["buyer"] - 160, 160
        town.game.play(8)
        page = town.use("OrderBook", 7)[0][0][1]
        self.assertEqual((page.ordered, page.late), (3, 0))

    def test_late_swords_are_paid_to_whoever_brings_them(self):
        town = self.town.copy()
        town.game.play(3)
        town.carry("iron", -99, "ForgeBox")  # After the noon delivery, so nothing can be made this evening
        town.carry("sword", -99, "ForgeBox")
        town.game.play(7)
        owed = town.branch["backlog"]
        self.assertEqual(owed, 5)
        purse = town.held("gold")
        pages, _ = town.use("OrderBook", 4, 5, 7)
        self.assertEqual([page.late for _, page in pages], [5, 4, 0])
        self.assertEqual(town.held("gold") - purse, 250)
        self.assertEqual(town.faults(), [])

    def test_notice_names_the_reason(self):
        fresh = Town(1)
        self.assertEqual(fresh.use("MineNotice", 0)[0], [("SIOpeningText", ())])
        town = self.town.copy()
        self.assertEqual(town.use("MineNotice", 0)[0][0][0], "SIWorkingText")
        town.game.play(24 * 3)  # Day 8, the evening before payday at the latest
        town.carry("gold", -10**9, "VaultBox")
        town.game.play(24)
        name, page = town.use("MineNotice", 0)[0][0]
        self.assertEqual(name, "SIVaultShortText")
        self.assertEqual(page, (9, 430, 170))  # The takings of the evening arrived too late
        self.assertEqual(town.use("AccountBook", 7)[0][0][1].days, 1)  # The clerk tries again tomorrow
        town.game.play(21)
        self.assertEqual(town.use("AccountBook", 7)[0][0][1].days, 0)  # That is this morning at eight

    def test_smithy_names_the_cause_for_as_long_as_swords_are_late(self):
        town = Town(24 * 8 + 14)
        town.carry("gold", -10**9, "VaultBox")
        late, told = 0, set()
        for _ in range(100):
            town.game.play(4)
            orders, (name, page) = town.use("OrderBook", 7)[0][0][1], town.use("MineNotice", 0)[0][0]
            if orders.late:
                late += 1
                told.add((name, getattr(page, "strike", 9), page.short))
        self.assertGreater(late, 60)
        self.assertEqual(told, {("SIVaultShortText", 9, 600), ("SIAfterText", 9, 600)})
        self.assertEqual(name, "SIWorkingText")
        town.game.wait(24 * 20)
        town.carry("iron", -99, "ForgeBox")
        town.game.play(16)
        town.carry("iron", -99, "ForgeBox")
        town.game.play(8)  # Late swords again, but the old strike has nothing to do with them
        self.assertGreater(town.use("OrderBook", 7)[0][0][1].late, 0)
        self.assertEqual(town.use("MineNotice", 0)[0][0][0], "SIWorkingText")

    def test_notice_tells_who_paid_the_wages(self):
        town = Town(24 * 8 + 14)
        town.carry("gold", -10**9, "VaultBox")
        town.game.play(24 * 4 + 12)
        name, page = town.use("MineNotice", 0)[0][0]
        self.assertEqual((name, page), ("SIAfterText", (13, 9, 600, 4, 600, 10, 4, 0)))

    def test_what_is_missing_from_each_box_is_written_beside_it(self):
        town = self.town.copy()
        town.game.play(3)
        coins, ingots = town.carry("gold", -100, "MineBox"), town.carry("iron", -12, "ForgeBox")
        self.assertEqual((coins, ingots), (100, 12))
        self.assertEqual(town.use("MineNotice", 0)[0][0][1].missing, 100)
        self.assertEqual(town.use("OrderBook", 7)[0][0][1].missing, 12)
        town.carry("iron", 5, "ForgeBox")
        self.assertEqual(town.use("OrderBook", 7)[0][0][1].missing, 7)
        self.assertEqual(town.use("AccountBook", 6, 1, 7)[0][1][1].missing, 0)
        self.assertEqual(town.faults(), [])

    def test_robbing_the_takings_empties_the_strongbox(self):
        """Nobody touches the strongbox. It empties because nothing is paid in any more."""
        town, loot = Town(24 + 5), []
        while len(loot) < 16:
            loot.append(town.carry("gold", -10**9, "MineBox"))
            town.game.play(24)
            name, numbers = town.use("MineNotice", 0)[0][0]
            if name == "SIVaultShortText":
                break
        self.assertEqual(name, "SIVaultShortText")
        self.assertGreater(len(loot), 5)
        self.assertEqual(set(loot), {170})
        self.assertEqual(numbers.box, town.held("gold", town.place("VaultBox")))
        self.assertEqual(town.use("AccountBook", 6, 1, 7)[0][1][1].missing, 0)
        town.game.play(24 * 4)
        self.assertEqual(town.use("MineNotice", 0)[0][0][1].missing, sum(loot))  # Here it is on record
        self.assertEqual(town.faults(), [])

    def test_a_busy_branch_says_so_and_serves_again_afterwards(self):
        town = self.town.copy()
        town.branch["busy"] = True
        self.assertEqual(town.use("AccountBook"), ([], ["The clerk is busy. Try again in a moment."]))
        self.assertEqual(town.use("OrderBook"), ([], ["The smith is busy. Try again in a moment."]))
        self.assertEqual(town.use("MineNotice"), ([], []))
        town.branch["busy"] = False
        self.assertEqual(len(town.use("AccountBook", 7)[0]), 1)

    def test_a_branch_that_gets_busy_while_a_page_is_open_moves_nothing(self):
        town = self.town.copy()
        town.game.play(3)
        town.carry("iron", -99, "ForgeBox")
        town.game.play(7)  # Late swords, a smith without iron and an account, so that every button has work to do
        town.use("AccountBook", 1, 7)

        def busy(game):
            game.instance(game.find("SIBranchQuest"), "SIBranch")["busy"] = True

        for name, buttons, notice in (("OrderBook", range(6), "The smith is busy. Try again in a moment."),
                                      ("AccountBook", range(6), "The clerk is busy. Try again in a moment.")):
            for button in buttons:
                later = town.copy()
                before = later.totals(), later.held("gold"), later.held("iron"), later.held("sword")
                _, notices = later.use(name, (button, busy))
                self.assertEqual(notices, [notice] * 2, (name, button))  # For the button, then for the next page
                later.branch["busy"] = False
                self.assertEqual((later.totals(), later.held("gold"), later.held("iron"), later.held("sword")), before)
                self.assertEqual(later.faults(), [])

    def test_a_lost_conversation_ends_when_the_place_loads_again(self):
        town = self.town.copy()
        for name, script, leave in (("AccountBook", "SITeller", 7), ("OrderBook", "SIForgeBook", 7),
                                    ("MineNotice", "SINotice", 0)):
            town.game.instance(town.place(name), script).state = "Open"  # As after an error in the middle
            self.assertEqual(town.use(name), ([], []))
            town.game.tell(town.place(name), "OnLoad")
            town.game.settle()
            self.assertEqual(len(town.use(name, leave)[0]), 1)

    def test_first_visitor_opens_a_branch_that_did_not_start_by_itself(self):
        """The game may leave a quest of a new plugin asleep in an old save."""
        new_game = FakeGame.new_game

        def asleep(game):
            game.find("SIBranchQuest").running = False
            new_game(game)

        with patch.object(FakeGame, "new_game", asleep):
            town = Town()
        self.assertEqual((town.quest.running, town.held("gold", town.place("VaultBox"))), (False, 0))
        self.assertEqual(town.use("AccountBook", 7)[0][0][1].days, 1)
        self.assertEqual((town.quest.running, town.held("gold", town.place("VaultBox"))), (True, 1370))
        town.game.play(48)
        self.assertEqual(town.branch["paidDay"], 1)

    def test_only_the_player_is_served(self):
        town = self.town.copy()
        for name in ("AccountBook", "OrderBook", "MineNotice"):
            town.game.activate(town.place(name), town.place("VaultBox"))
            town.game.finish()
        self.assertEqual(len(town.game.shown), len(self.town.game.shown))

    def test_any_visits_agree_with_the_reference(self):
        """Random customers, honest and otherwise, over about three weeks each."""
        rolls = random.Random(11)
        book = [(n,) for n in range(6)] + [(6, 1), (6, 0, 0)]
        orders = [(n,) for n in range(6)] + [(6, 0)]
        for customer in range(25):
            town = self.town.copy()
            for _ in range(20):
                deed = rolls.randrange(6)
                if deed == 0:
                    presses = [button for _ in range(rolls.randrange(4)) for button in rolls.choice(book)]
                    pages, _ = town.use("AccountBook", *presses, 7)
                    self.assertEqual(pages[-1][1][:2], (town.held("gold"), town.branch["playerClaim"]))
                elif deed == 1:
                    presses = [button for _ in range(rolls.randrange(4)) for button in rolls.choice(orders)]
                    pages, _ = town.use("OrderBook", *presses, 7)
                    self.assertEqual(pages[-1][1][0], town.held("iron", town.place("ForgeBox")))
                elif deed == 2:
                    town.carry("gold", rolls.choice((-900, -300, 200)), rolls.choice(("VaultBox", "MineBox")))
                elif deed == 3:
                    town.carry(rolls.choice(("iron", "sword")), rolls.choice((-8, -2, 3)), "ForgeBox")
                elif deed == 4:
                    town.game.play(rolls.choice((0.3, 2, 9)))
                else:
                    town.game.wait(rolls.choice((1, 8, 24, 60)))
            self.assertEqual(town.faults(), [], f"customer {customer}")

    def test_strongroom_is_locked_again_after_a_visit(self):
        town = self.town.copy()
        gate = town.place("VaultDoor")
        self.assertTrue(gate.locked)
        for _ in range(2):
            town.game.activate(town.place("StreetDoor"))
            town.game.settle()
            gate.Lock(town.game, False)  # The visitor picks it, looks around and leaves
            gate.SetOpen(town.game, True)
            town.game.play(1)
            self.assertFalse(gate.locked)
            town.game.activate(town.place("ExitDoor"))
            town.game.settle()
            self.assertEqual((gate.locked, gate.opened), (True, False))

    def test_shelf_shows_the_stock_while_someone_is_near(self):
        town = self.town.copy()
        box, stacks = town.place("ForgeBox"), [town.place(name) for name in ("Stack1", "Stack2")]
        self.assertTrue(all(row.disabled for row in stacks))
        town.player.MoveTo(town.game, box)
        town.game.settle()
        self.assertEqual([row.disabled for row in stacks], [False, False])
        self.assertEqual(town.place("Blade1").disabled, town.branch["forgeSword"] < 1)
        town.carry("iron", 4 - town.held("iron", box), "ForgeBox")
        town.game.play(0.05)  # Nobody opened a book
        self.assertEqual([row.disabled for row in stacks], [False, True])
        town.player.cell = None
        town.game.play(0.05)
        self.assertNotIn((box, "OnUpdate"), town.game.timers)


if __name__ == "__main__":
    unittest.main()
