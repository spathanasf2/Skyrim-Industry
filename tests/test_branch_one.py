"""The rules of the first release: Payday's month, the decisive runs, each rule at its limits and long play.

They no longer change. Saves of that release are still checked with them.
"""

import copy
import io
import random
import re
import runpy
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from branch_one import (ACCOUNT_SHORT, CASES, FIRST_MONTH, LIVE, OPENING, PAID, PAYDAY, VAULT_SHORT, Branch,
                        Rules, run)
from ledger import Ledger
from payday import Payday


ALL = 10**6  # More than there is of anything


def books(town):
    """Every balance and counter, detached from the branch."""
    return {key: getattr(town, key) for key in OPENING}


def column(town, key):
    return [row[key] for row in town.rows]


def changes(**values):
    """What an action does to the books, without the balances that stay as they are."""
    return {key: value for key, value in values.items() if value}


def step(hour, **balances):
    """Set balances just before a scheduled hour. Return the branch and what that hour changed."""
    town = Branch()
    town.advance_to(hour - 1)
    vars(town).update(balances)
    before = books(town)
    town.advance_to(hour)
    return town, changes(**{key: value - before[key] for key, value in books(town).items()})


# --- The original month

# Payday's names for the same purses and goods. The thief stands outside the branch's books.
PURSES = dict(vault="vault", town="borrower", mine="mine", crew="crew", forge="forge", buyer="buyer",
              customer="depositor", thief="thief")
GOODS = dict(mine_iron=("mine", "iron"), forge_iron=("forge", "iron"), forge_sword=("forge", "sword"),
             buyer_sword=("buyer", "sword"))
SHARED = ("day", "shift_cash", "shift_claim", "prepaid", "paid", "ordered", "delivered", "stock", "bid",
          "made", "sold", "backlog")

# Opening balances, decisions before the first shift or the courier's day, then (hour, from, to, coins).
MONTHS = {
    "quiet": ({}, {}, ()),
    "one load": ({}, dict(theft=400), ()),
    "two loads": ({}, dict(theft=800), ()),
    "legal withdrawal": ({}, dict(withdrawal=800), ()),
    "one payroll left": ({}, dict(theft=600), ()),
    "one coin short": ({}, dict(theft=601), ()),
    "never reopens": ({}, dict(theft=801), ()),
    "rescue one coin short": ({}, dict(theft=800, rescue=199), ()),
    "rescue": ({}, dict(theft=800, rescue=200), ()),
    "rescue at the shift": ({}, dict(theft=800), [(55, "thief", "vault", 200)]),
    "rescue just after the shift": ({}, dict(theft=800), [(56, "thief", "vault", 200)]),
    "penniless smith": ({}, {}, [(0, "forge", "thief", 400)]),
    "smith with 18 coins": ({}, dict(theft=800), [(20, "forge", "thief", 632)]),
    "borrower has 250": ({}, dict(theft=800), [(5, "town", "thief", 350)]),
    "borrower paid too late": ({}, dict(theft=800), [(130, "thief", "town", 600)]),
    "captain has 149": ({}, {}, [(0, "buyer", "thief", 7851)]),
    "captain broke with orders overdue": ({}, dict(theft=800), [(66, "buyer", "thief", 7360)]),
    "captain broke, then paid": ({}, dict(theft=800), [(73, "buyer", "thief", 7460),
                                                       (200, "thief", "buyer", 3000)]),
    "receipts stolen midweek": ({}, {}, [(60, "mine", "thief", 299)]),
    "mine account one coin short": (dict(mine_claim=599), {}, ()),
    "mine account just enough": (dict(mine_claim=600), {}, ()),
    "mine account just enough, vault short": (dict(mine_claim=600), dict(theft=800), ()),
    "cash without a claim": (dict(mine_claim=1100, mine_iron=0), {}, [(10, "forge", "thief", 400),
                                                                     (220, "buyer", "vault", 3000)]),
    "last ore in the seam": (dict(ore_in=276), {}, ()),
    "coin at the mine before day one": (dict(mine=250), {}, ()),
    "spare swords and iron": (dict(forge_sword=7, forge_iron=45, mine_iron=30), dict(theft=800), ()),
    "courier brings iron in a shortage": ({}, dict(theft=800, courier=5), ()),
    "courier meets a poor smith": ({}, dict(courier=2), [(20, "forge", "thief", 300)]),
}


class OpenedPayday(Payday):
    """The original month from other opening balances."""

    def __init__(self, opening, **decisions):
        self._opening = opening
        super().__init__(**decisions)

    def _open_book(self, holdings):
        start = self._opening
        for key, holder in PURSES.items():
            holdings[holder]["coin"] = start.get(key, 0)
        for key, (holder, asset) in GOODS.items():
            holdings[holder][asset] = start[key]
        holdings["seam"]["iron"] = 320 - start["ore_in"]
        return Ledger(holdings, claims={"mine": start["mine_claim"], "depositor": start["customer_claim"]},
                      loans={"borrower": start["loan"]})


class Month:
    """One set of decisions, made in Payday and in the branch with its PAYDAY rules."""

    def __init__(self, opening, theft=0, withdrawal=0, rescue=0, courier=None):
        self.payday = OpenedPayday({**FIRST_MONTH, **opening}, theft=theft, withdrawal=withdrawal,
                                   rescue=rescue, replacement_day=courier)
        self.branch = Branch(PAYDAY, **opening)
        self.branch.take(theft)
        self.branch.customer_withdraws(withdrawal)
        self.branch.deposit(rescue)
        self.courier = 24 * courier - 12 if courier else 0

    def advance_to(self, hour):
        """Payday's courier sells 20 iron right after the mine. In the branch a visitor does."""
        self.payday.advance_to(hour)
        if self.branch.hour < self.courier <= hour:
            self.branch.advance_to(self.courier)
            self.branch.sell_iron(20)
        self.branch.advance_to(hour)

    def move(self, source, target, coins):
        book, town = self.payday.ledger, self.branch
        book.post(f"move:{len(book.events)}", "outside", [(PURSES[source], PURSES[target], "coin", coins)])
        for purse, change in ((source, -coins), (target, coins)):
            if purse == "thief":
                town.coin_in -= change
            else:
                setattr(town, purse, getattr(town, purse) + change)

    def original(self):
        """Payday's daily rows, notices and balances in the branch's terms."""
        book, rows, notices = self.payday.ledger, self.payday.report()["daily"], []
        for row in rows:
            short = re.search(r"(account short|Bring) (\d+)", row["notice"])
            kind = PAID if not short else ACCOUNT_SHORT if short[1] == "account short" else VAULT_SHORT
            notices.append((kind, int(short[2]) if short else 0))
        balances = {key: book.balance(holder) for key, holder in PURSES.items() if key != "thief"}
        balances.update({key: book.balance(*place) for key, place in GOODS.items()})
        balances.update(mine_claim=book.claim("mine"), customer_claim=book.claim("depositor"),
                        player_claim=book.claim("rescue"), loan=book.loan("borrower"), equity=book.equity,
                        coin_in=200 - sum(book.balance(holder) for holder in ("rescue", "thief", "courier")),
                        iron_in=20 - book.balance("courier", "iron"),
                        ore_in=320 - book.balance("seam", "iron"))
        return [[row[key] for key in SHARED] for row in rows], notices, balances


class PaydayMonthTests(unittest.TestCase):
    def advance(self, month, hour):
        """Move both models to this hour, then compare every row, notice and balance."""
        month.advance_to(hour)
        rows, notices, balances = month.original()
        town = month.branch.check()
        self.assertEqual([[row[key] for key in SHARED] for row in town.rows], rows)
        self.assertEqual([(row["notice"], row["short"]) for row in town.rows], notices)
        self.assertEqual({key: getattr(town, key) for key in balances}, balances)

    def test_original_month_opens_and_runs_like_payday_itself(self):
        month = Month({})
        month.payday, month.branch = Payday(), Branch(PAYDAY)
        for day in range(31):
            self.advance(month, day * 24)

    def test_named_months_match_payday_every_day(self):
        for case, (opening, decisions, moves) in MONTHS.items():
            with self.subTest(case=case):
                month = Month(opening, **decisions)
                for day in range(1, 31):
                    for hour, *move in moves:
                        if hour // 24 + 1 == day:
                            self.advance(month, hour)
                            month.move(*move)
                    self.advance(month, day * 24)

    def test_random_openings_and_coin_moves_match_payday(self):
        limits = dict(vault=1500, town=900, mine=300, forge=600, buyer=8200, forge_iron=45, forge_sword=8,
                      mine_iron=30, mine_claim=2500, loan=5000, ore_in=320)
        for seed in range(80):
            rng = random.Random(seed)
            opening = {key: rng.randrange(limit) for key, limit in limits.items() if rng.random() < .3}
            theft = rng.randrange(opening.get("vault", 1200) + 1)
            month = Month(opening, theft, rescue=rng.choice((0, 1, 200)))
            with self.subTest(seed=seed):
                for hour in sorted(rng.sample(range(720), 12)):
                    self.advance(month, hour)
                    source, target = rng.sample(sorted(PURSES), 2)
                    held = month.payday.ledger.balance(PURSES[source])
                    if held:
                        month.move(source, target, rng.randrange(1, held + 1))
                self.advance(month, 720)

    def test_original_month_repays_a_rescuer_although_the_branch_owes_more_than_it_owns(self):
        month = Month({}, theft=1200, rescue=200)
        self.advance(month, 130)
        self.assertEqual(month.branch.equity, -200)
        month.payday.ledger.post("back", "withdrawal", [("vault", "rescue", "coin", 200)],
                                 claims={"rescue": -200})
        self.assertEqual(month.branch.withdraw(ALL), 200)
        self.advance(month, 720)

    def test_month_ends_at_hour_720(self):
        town = Branch(PAYDAY)
        town.advance_to(720)
        with self.assertRaises(ValueError):
            town.advance_to(721)
        self.assertEqual((town.hour, len(town.rows)), (720, 30))


# --- Open-ended play

def normal_from(town):
    """The day from which every shift is paid, five swords are made, nothing is overdue and iron is cheap."""
    return 1 + max((row["day"] for row in town.rows if not row["paid"] or row["made"] < 5
                    or row["backlog"] or row["bid"] != LIVE.bid), default=0)


def robbed_daily(days, hour, box):
    """Empty one box at the same hour every day."""
    town = Branch()
    for day in range(days):
        town.advance_to(day * 24 + hour)
        town.outside(box, -max(0, getattr(town, box)))
    town.advance_to(days * 24)
    return town


class OpenEndedTests(unittest.TestCase):
    def test_four_decisive_runs(self):
        calm = dict(paid=[1] * 15, made=[5] * 15, stock=[20] * 15, bid=[17] * 15, backlog=[0] * 15)
        robbed = dict(paid=[0] * 4 + [1] * 11, made=[5, 5, 0, 0] + [6] * 10 + [5],
                      stock=[10, 0, 0, 0, 2, 4, 6, 8, 10, 12, 14, 16, 18, 18, 20], bid=[20] * 14 + [17],
                      backlog=[0, 0, 5, 10, 9, 8, 7, 6, 5, 4, 3, 2, 1, 0, 0])
        for before in (0, 482):  # The nights before the first and the sixth payday
            for decisions, expected, equity in (({}, calm, 1000), (dict(take=400), calm, 600),
                                                (dict(take=800), robbed, 200),
                                                (dict(take=800, deposit=200), calm, 200)):
                with self.subTest(before=before, **decisions):
                    town = run(before // 24 + 15, before=before, **decisions)
                    for key, values in expected.items():
                        self.assertEqual(column(town, key)[-15:], values)
                    self.assertEqual(town.equity, equity)
                    self.assertEqual(town.player_claim, decisions.get("deposit", 0))

    def test_theft_and_withdrawal_differ_only_in_the_accounts(self):
        rng, equities = random.Random(4), []
        for _ in range(40):
            robbed, repaid, total = Branch(), Branch(), 0
            for hour in sorted(rng.sample(range(24 * 80), 5)):
                robbed.advance_to(hour)
                repaid.advance_to(hour)
                coins = rng.randrange(1, 601)  # Five of these stay within the customers' 3000
                total += robbed.take(coins)
                repaid.customer_withdraws(coins)
            for town in (robbed, repaid):
                town.advance_to(24 * 100)
                town.check()
            self.assertEqual((repaid.customer, repaid.customer_claim), (total, 3000 - total))
            self.assertEqual((robbed.customer, robbed.customer_claim), (0, 3000))
            self.assertEqual(repaid.equity, 1000)
            self.assertLessEqual(robbed.equity, 1000 - min(total, 1000))  # The mine makes up the rest in time
            equities.append(robbed.equity)
            for row in robbed.rows + repaid.rows:
                del row["customer"], row["customer_claim"], row["loan"]
            self.assertEqual(robbed.rows, repaid.rows)
        self.assertLess(min(equities), 0)  # Also when the thief took more than the branch owns

    def test_a_poor_captain_orders_the_same_after_a_theft_as_after_a_withdrawal(self):
        """Repaid first, whatever the branch has lost. Taxes would reach him too late to order."""
        poor = dict(vault=2000, mine_claim=2700, buyer=0, advance=100)
        robbed, repaid = Branch(**poor, customer_claim=9000), Branch(**poor, customer_claim=3000)
        self.assertEqual((robbed.equity, repaid.equity), (-4900, 1100))
        for town in (robbed, repaid):
            town.advance_to(60 * 24)
        for key in ("ordered", "made", "sold", "backlog", "buyer", "vault", "advance"):
            self.assertEqual(column(robbed, key), column(repaid, key), key)

    def test_schedule_ignores_who_is_owed_and_what_crossed_the_boundary(self):
        ignored = dict(customer=700, customer_claim=1, player_claim=900, swords_out=11, ore_in=9)
        plain, odd = run(40, take=1200), Branch(**ignored, coin_in=-40, iron_in=7, sword_in=-3)
        odd.take(1200)
        odd.advance_to(40 * 24)
        for row in plain.rows + odd.rows:
            for key in (*ignored, "loan"):  # The loan account records what the mine left to the branch
                del row[key]
        self.assertEqual(plain.rows, odd.rows)

    def test_one_long_wait_equals_many_short_ones(self):
        for seed in range(12):
            rng = random.Random(seed)
            waited, stepped = Branch(), Branch()
            for hour in sorted(rng.sample(range(24 * 200), 10)) + [24 * 200]:
                action, amount = rng.choice(ACTIONS), rng.randrange(1, 1500)
                waited.advance_to(hour)
                while stepped.hour < hour:
                    stepped.advance_to(min(hour, stepped.hour + rng.randrange(100)))
                self.assertEqual(getattr(waited, action)(amount), getattr(stepped, action)(amount))
            self.assertEqual((books(waited), waited.rows), (books(stepped), stepped.rows))

    def test_undisturbed_town_is_back_at_its_opening_before_every_payday(self):
        town = Branch()
        self.assertEqual((town.coin, town.equity), (10200, 1000))
        for payday in range(1, 92):
            town.advance_to(payday * 96)
            self.assertEqual(books(town), dict(OPENING, paid_day=payday * 4 - 3, ore_in=payday * 40,
                                               swords_out=payday * 20))
        for key, value in dict(paid=True, notice=PAID, short=0, ordered=5, delivered=10, made=5, sold=5,
                               stock=20, bid=17, backlog=0, strike_first=0, strike_short=0, strike_lost=0,
                               rescue=0).items():
            self.assertEqual(set(column(town, key)), {value}, key)

    def test_recovery_after_each_size_of_loss(self):
        for before, coins, missed, overdue, normal in (
                (0, 770, 0, 0, 1), (0, 771, 4, 10, 15), (0, 800, 4, 10, 15), (0, 1200, 4, 10, 15),
                (482, 770, 0, 0, 1), (482, 771, 4, 10, 35), (482, 800, 4, 10, 35), (482, 1370, 4, 10, 35),
                (500, 850, 0, 0, 1), (500, 851, 4, 10, 39)):
            with self.subTest(before=before, coins=coins):
                town = run(90, take=coins, before=before)
                self.assertEqual(-town.coin_in, coins)
                self.assertEqual((column(town, "paid").count(False), max(column(town, "backlog")),
                                  normal_from(town)), (missed, overdue, normal))

    def test_hours_at_which_a_theft_stops_the_mine(self):
        def harmful(coins):
            """Hours of the four days that begin with a payday at which this theft costs a shift."""
            return [hour for hour in range(96)
                    if not all(column(run(26 + hour // 24, take=coins, before=480 + hour), "paid"))]

        # Four days of takings follow the payroll of 08:00. The first arrive at 19:00.
        eve, later = [*range(8), *range(81, 96)], [*range(8), *range(19, 96)]
        for coins, hours in ((770, []), (771, eve), (850, eve), (851, later), (ALL, later)):
            self.assertEqual(harmful(coins), hours, coins)

    def test_taking_more_coin_never_helps_and_a_deposit_never_hurts(self):
        for seed in range(150):
            rng, town = random.Random(seed), Branch()
            for _ in range(rng.randrange(1, 4)):
                town.advance_to(town.hour + rng.randrange(1, 150))
                town.take(rng.choice((50, 400, 751, 5000)))
            shifts, waiting = [], []
            for change in (-rng.randrange(1, 900), 0, rng.randrange(1, 900)):
                other = copy.deepcopy(town)
                other.take(max(0, -change))
                other.deposit(max(0, change))
                other.advance_to(town.hour + 24 * 60)
                shifts.append(column(other, "paid").count(True))
                waiting.append(-sum(column(other, "backlog")))
            with self.subTest(seed=seed):
                self.assertEqual((shifts, waiting), (sorted(shifts), sorted(waiting)))

    def test_posted_shortfall_is_exactly_what_opens_the_mine(self):
        self.assertEqual((PAID, ACCOUNT_SHORT, VAULT_SHORT), (0, 1, 2))  # The game script uses the numbers
        for coins, paid in ((29, False), (30, True)):
            town = Branch()
            self.assertEqual((town.notice, town.short, town.notice_day), (PAID, 0, 0))
            town.take(800)
            town.advance_to(8)
            self.assertEqual((town.notice, town.short, town.notice_day), (VAULT_SHORT, 30, 1))
            town.deposit(coins)
            town.advance_to(32)
            self.assertEqual((town.notice, town.short, town.notice_day),
                             (PAID, 0, 2) if paid else (VAULT_SHORT, 1, 2))
            self.assertEqual(town.crew, 600 * paid)

    def test_robbing_the_mines_cash_box_empties_the_vault_in_a_week(self):
        for afternoons, missed in ((5, 0), (6, 4)):  # The strongbox itself is never touched
            for first in range(20, 24):
                town = Branch()
                for day in range(first, first + afternoons):
                    town.advance_to(day * 24 + 13)
                    town.outside("mine", -town.mine)
                town.advance_to(60 * 24)
                self.assertEqual(column(town, "paid").count(False), missed)

    def test_emptied_crate_heals_in_three_weeks_however_long_the_thefts_went_on(self):
        for days, normal in ((1, 9), (3, 18), (10, 22), (100, 22)):
            town = robbed_daily(days, 13, "forge_iron")
            self.assertEqual(max(column(town, "made")), 0)
            town.advance_to((days + 40) * 24)
            self.assertTrue(all(column(town, "paid")))
            self.assertEqual(normal_from(town) - days, normal)
            self.assertEqual(max(column(town, "backlog")), min(20, 5 * days))

    def test_delivering_every_overdue_sword_costs_the_smith_one_day_and_saves_the_town_nine(self):
        for days in (4, 10, 30):
            waiting = robbed_daily(days, 13, "forge_iron")
            helped = copy.deepcopy(waiting)
            self.assertEqual(helped.deliver_swords(ALL)[0], 20)
            for town, idle, normal in ((waiting, 0, 22), (helped, 1, 13)):
                town.advance_to((days + 30) * 24)
                self.assertEqual(column(town, "made")[days:].count(0), idle)
                self.assertEqual(normal_from(town) - days, normal)

    def test_honest_trade_never_stops_the_mine_or_drains_the_town(self):
        for swords in (1, 2):
            for every in (1, 2, 4, 7):
                for hour in (7, 19):
                    town = Branch()
                    for day in range(100):
                        town.advance_to(day * 24 + hour)
                        for _ in range(swords * (day % every == 0)):
                            town.buy_sword()
                        town.sell_iron(ALL)  # The smith is short whenever the rack was refilled
                    with self.subTest(swords=swords, every=every, hour=hour):
                        self.assertTrue(all(column(town, "paid")))
                        self.assertGreater(town.coin_in, 0)

    def test_an_account_filled_again_and_again_with_the_same_coin_pays_slowly(self):
        """The branch's own 1000 at once, then no faster than the mine earns a profit of 20 a day."""
        town, paid = Branch(), 0
        town.advance_to(20)
        for _ in range(10):
            town.deposit(1000)
            town.take(1000)
        self.assertEqual((town.coin_in, town.player_claim, town.equity), (0, 10000, -9000))
        for day in range(1, 300):
            town.advance_to(day * 24 + 12)
            paid += town.withdraw(ALL)
            self.assertLessEqual(paid, 1000 + 20 * day)
        self.assertGreater(paid, 3000)

    def test_a_deposit_that_ends_a_strike_can_be_drawn_in_full_after_seven_weeks(self):
        town = Branch()
        town.take(ALL)
        town.advance_to(10)
        town.deposit(600)
        for day, payable in ((2, 0), (6, 230), (30, 230), (52, 600)):
            town.advance_to(day * 24 - 12)
            self.assertEqual(town.payable, payable, day)
        self.assertEqual(column(town, "paid").count(False), 1)

    def test_town_comes_back_from_random_players_unless_more_than_7000_coins_are_gone(self):
        lost = []
        for seed in range(150):
            rng, town = random.Random(seed), Branch()
            greed = rng.random()
            for hour in sorted(rng.sample(range(24 * 120), rng.choice((5, 20, 60)))):
                town.advance_to(hour)
                if rng.random() < greed:
                    holding = rng.choice(("vault", "vault", "mine", "forge_iron", "forge_sword"))
                    town.outside(holding, -getattr(town, holding))
                else:
                    act = rng.choice(("deposit", "withdraw", "sell_iron", "deliver_swords"))
                    getattr(town, act)(rng.choice((5, 40, 200, 600, 2000)))
            gone = -town.coin_in
            town.advance_to(420 * 24)
            back = all(column(town, "paid")[-40:]) and not town.backlog and sum(column(town, "made")[-40:]) == 200
            lost.append((gone, back))
        self.assertEqual([gone for gone, back in lost if not back and gone <= 7000], [])
        self.assertGreater(sum(not back for _, back in lost), 5)  # The limit is a real one
        self.assertGreater(sum(back for _, back in lost), 75)

    def test_ruined_town_works_again_once_the_loot_is_back(self):
        for hour, box in ((7, "vault"), (13, "mine")):
            for account in (True, False):
                with self.subTest(box=box, account=account):
                    town = robbed_daily(100, hour, box)
                    self.assertEqual(sum(column(town, "made")[-20:]), 0)
                    town.deposit(-town.coin_in) if account else town.outside("vault", -town.coin_in)
                    town.advance_to(300 * 24)
                    self.assertLess(normal_from(town), 160)

    def test_ruined_town_reopens_for_whoever_brings_what_the_notice_asks(self):
        town, brought = robbed_daily(60, 7, "vault"), 0
        for day in range(60, 160):
            town.advance_to(day * 24 + 10)
            brought += town.deposit(town.short)
        self.assertLess(brought, 1200)
        self.assertTrue(all(column(town, "paid")[-60:]))
        self.assertGreater(sum(column(town, "made")[-40:]), 170)  # Out of 200


# --- Each scheduled hour at its limits

class DailyRuleTests(unittest.TestCase):
    def check_steps(self, hour, cases):
        for balances, expected in cases:
            with self.subTest(hour=hour, **balances):
                self.assertEqual(step(hour, **balances)[1], expected)

    def test_captain_hands_the_crew_what_the_vault_lacks_after_a_late_payroll(self):
        broke = dict(vault=0, paid_day=0, mine_iron=40)  # The pile is full, so a paid crew digs nothing
        for hour in (104, 128, 176):  # 08:00 on payday, and any later morning of the block
            for balances, captain, borrowed in (
                    (broke, 600, 0),
                    (dict(broke, vault=599), 1, 0),
                    (dict(broke, vault=600), 0, 0),
                    (dict(broke, vault=-50), 600, 0),
                    (dict(broke, forge_iron=30), 600, 0),
                    (dict(broke, buyer=600), 600, 0),
                    (dict(broke, vault=400, mine_claim=100), 200, 300),
                    (dict(broke, paid_day=4), 600, 0),  # The last payroll was three days late
                    (dict(broke, buyer=599), None, 0),
                    (dict(broke, paid_day=1), None, 0)):  # The last payroll was on time
                with self.subTest(hour=hour, **balances):
                    town, changed = step(hour, **balances)
                    if captain is None:
                        self.assertEqual((changed, town.notice, town.short), ({}, VAULT_SHORT, 600))
                        continue
                    self.assertEqual(changed, changes(
                        vault=captain - 600, mine_claim=captain - 600 + borrowed, loan=borrowed, crew=600,
                        buyer=-captain, advance=captain, paid_day=hour // 24 + 1 - balances["paid_day"]))
                    self.assertEqual((town.notice, town.short, town.rescue), (PAID, 0, captain))
        for hour in (8, 32):  # Nothing was missed before day 1
            self.assertEqual(step(hour, **broke)[1], {})
        self.assertEqual(step(128, **dict(broke, paid_day=5))[1], {})  # This block is already paid

    def test_captain_is_repaid_from_the_mines_profit(self):
        town = run(20, take=ALL)
        self.assertEqual(column(town, "advance"), [0] * 4 + [600] * 7 + [440] * 3 + [240] + [0] * 5)
        self.assertEqual(column(town, "rescue"), [0] * 4 + [600] * 4 + [0] * 12)

    def test_last_strike_is_remembered_for_the_notices(self):
        def strikes(town):
            return [(row["strike_first"], row["strike_short"], row["strike_lost"]) for row in town.rows]

        town = Branch(vault=570)
        town.advance_to(9)
        town.take(100)  # What was lacking on the first day stays on record
        town.advance_to(20 * 24)
        self.assertEqual(strikes(town), [(1, 30, lost) for lost in (1, 2, 3)] + [(1, 30, 4)] * 17)
        self.assertEqual(column(town, "short")[:5], [30, 130, 130, 130, 0])
        town.take(ALL)
        town.advance_to(21 * 24 + 9)
        town.deposit(ALL)
        town.advance_to(24 * 24)
        self.assertEqual(strikes(town)[20:], [(21, 600, 1), (21, 600, 2), (21, 600, 2), (21, 600, 2)])

    def test_captain_pays_ahead_for_overdue_swords_when_the_smith_cannot_buy_iron(self):
        def ahead(swords):
            return dict(ahead=swords, buyer=-50 * swords, forge=50 * swords)

        broke = dict(forge=0, forge_iron=0, backlog=12)
        for hour in (7, 103, 127):
            self.check_steps(hour, (
                (broke, ahead(5)),
                (dict(broke, backlog=3), ahead(3)),
                (dict(broke, backlog=0), {}),
                (dict(broke, ahead=10), ahead(2)),
                (dict(broke, ahead=12), {}),
                (dict(broke, ahead=15), {}),
                (dict(broke, buyer=149), ahead(2)),
                (dict(broke, buyer=49), {}),
                (dict(broke, forge=199), ahead(5)),
                (dict(broke, forge=200), {}),
                (dict(broke, forge_iron=9), ahead(5)),
                (dict(broke, forge_iron=10), {}),
                (dict(broke, forge=100, forge_iron=5), {}),
                (dict(broke, forge=200, forge_iron=-4), {})))

    def test_a_punctual_payroll_needs_all_the_coin_in_the_vault(self):
        paid = dict(vault=-600, crew=600, paid_day=1)
        for balances, expected, notice in (
                (dict(vault=600), dict(paid, mine_claim=-600), (PAID, 0)),
                (dict(vault=600, mine_claim=600), dict(paid, mine_claim=-600), (PAID, 0)),
                (dict(vault=600, mine_claim=599), dict(paid, mine_claim=-599, loan=1), (PAID, 0)),
                (dict(vault=600, mine_claim=0), dict(paid, loan=600), (PAID, 0)),  # The branch lends it all
                (dict(vault=599), {}, (VAULT_SHORT, 1)),
                (dict(vault=0, mine_claim=0), {}, (VAULT_SHORT, 600)),
                (dict(vault=-20), {}, (VAULT_SHORT, 620)),
                (dict(vault=0, paid_day=1), {}, (PAID, 0))):
            with self.subTest(**balances):
                town, changed = step(8, mine_iron=40, **balances)
                self.assertEqual((changed, (town.notice, town.short)), (expected, notice))

    def test_late_payroll_covers_only_the_rest_of_the_block(self):
        town = Branch(vault=0)
        town.advance_to(60)
        town.deposit(600)
        town.advance_to(8 * 24)
        self.assertEqual(column(town, "paid_day"), [0, 0, 0, 4, 5, 5, 5, 5])
        self.assertEqual(column(town, "paid"), [False] * 3 + [True] * 5)
        self.assertEqual(column(town, "prepaid"), [False] * 5 + [True] * 3)
        self.assertEqual(town.rescue, 320)  # One day of digging had brought in 280

    def test_crew_digs_faster_for_a_short_smith_and_stops_at_a_full_pile(self):
        def dug(**balances):
            return step(8, **balances)[1].get("ore_in", 0)

        self.assertEqual([dug(forge_iron=n) for n in (-3, 0, 19, 20, 30)], [14, 14, 14, 10, 10])
        self.assertEqual([dug(mine_iron=n) for n in (29, 30, 31, 39, 40, 41)], [10, 10, 9, 1, 0, 0])

    def test_a_days_digging_and_a_days_load_have_separate_limits(self):
        town = Branch(Rules(dig_short=12, load=3), forge_iron=0)
        town.advance_to(24)
        self.assertEqual((town.ore_in, town.rows[0]["delivered"], town.mine_iron), (12, 3, 9))

    def test_mine_draws_only_profit_that_the_reserve_allows_and_the_captain_comes_first(self):
        self.check_steps(9, (
            (dict(vault=1200, mine_claim=9000), {}),
            (dict(vault=-5, mine_claim=9000), {}),
            (dict(vault=1500, mine_claim=2000), {}),
            (dict(vault=1500, mine_claim=2001), dict(vault=-1, mine_claim=-1, town=1)),
            (dict(vault=1500, mine_claim=2400), dict(vault=-300, mine_claim=-300, town=300)),
            (dict(vault=1900, mine_claim=2500, advance=150),
             dict(vault=-500, mine_claim=-500, advance=-150, buyer=150, town=350)),
            (dict(vault=1500, mine_claim=2100, advance=900),
             dict(vault=-100, mine_claim=-100, advance=-100, buyer=100))))

    def test_mine_leaves_its_profit_to_a_branch_that_owes_more_than_it_owns(self):
        for customers, advance, repaid, lent_on in (  # The branch owns nothing if it owes customers 3900
                (3900, 0, 0, 0), (3901, 0, 0, 1), (9000, 0, 0, 300), (9000, 100, 100, 200),
                (3950, 100, 100, 50), (9000, 900, 300, 0)):
            balances = dict(vault=1500, mine_claim=2400, customer_claim=customers, advance=advance)
            expected = changes(vault=-300, mine_claim=-300, buyer=repaid, advance=-repaid, town=300 - repaid,
                               loan=lent_on)
            self.check_steps(9, ((balances, expected),))

    def test_branch_lends_to_a_captain_who_cannot_pay_for_a_days_swords(self):
        self.check_steps(9, (
            (dict(vault=1500, mine_claim=0, buyer=250), {}),
            (dict(vault=1500, mine_claim=0, buyer=249), dict(vault=-1, buyer=1, loan=1)),
            (dict(vault=1500, mine_claim=0, buyer=0), dict(vault=-250, buyer=250, loan=250)),
            (dict(vault=1300, mine_claim=0, buyer=0), dict(vault=-100, buyer=100, loan=100)),
            (dict(vault=1200, mine_claim=0, buyer=0), {}),
            (dict(vault=-5, mine_claim=0, buyer=0), {}),
            (dict(vault=1500, mine_claim=2100, advance=150, buyer=100),  # What the mine repays comes first
             dict(vault=-150, mine_claim=-100, advance=-100, buyer=150, loan=50))))

    def test_smith_buys_what_is_there_fits_and_can_be_paid_for(self):
        def bought(count, price):
            return dict(mine_iron=-count, forge_iron=count, forge=-count * price, mine=count * price)

        self.check_steps(12, (
            (dict(mine_iron=40, forge_iron=0), bought(14, 20)),
            (dict(mine_iron=40, forge_iron=19), bought(11, 20)),
            (dict(mine_iron=40, forge_iron=20), bought(10, 17)),
            (dict(mine_iron=3), bought(3, 17)),
            (dict(mine_iron=40, forge_iron=0, forge=199), bought(9, 20)),
            (dict(mine_iron=40, forge_iron=-6), bought(14, 20)),
            (dict(mine_iron=40, forge_iron=0, forge=19), {}),
            (dict(mine_iron=40, forge_iron=30), {}),
            (dict(mine_iron=40, forge_iron=33), {})))

    def test_orders_come_before_the_rack_and_never_use_it(self):
        def closed(made, sold, backlog=0, prepaid=0):
            owed = 50 * (sold - prepaid)
            return changes(forge_iron=-2 * made, forge_sword=made - sold, buyer_sword=sold, buyer=-owed,
                           forge=owed, backlog=backlog, ahead=-prepaid)

        self.check_steps(18, (
            (dict(forge_iron=30), closed(5, 5)),
            (dict(forge_iron=30, forge_sword=0), closed(6, 5)),
            (dict(forge_iron=30, forge_sword=-2), closed(6, 5)),
            (dict(forge_iron=30, backlog=9), closed(6, 6, -1)),
            (dict(forge_iron=9), closed(4, 4, 1)),
            (dict(forge_iron=1), closed(0, 0, 5)),
            (dict(forge_iron=-8), closed(0, 0, 5)),
            (dict(forge_iron=30, forge_sword=5), closed(2, 5)),
            (dict(forge_iron=30, forge_sword=9), closed(0, 5)),
            (dict(forge_iron=0, forge_sword=9, backlog=1), closed(0, 6, -1)),
            (dict(forge_iron=30, buyer=149), closed(2, 2)),
            (dict(forge_iron=30, buyer=149, backlog=7), closed(2, 2, -2)),
            (dict(forge_iron=30, buyer=1000, backlog=17), closed(6, 6, -3)),
            (dict(forge_iron=30, buyer=49), {}),
            (dict(forge_iron=30, backlog=9, ahead=4), closed(6, 6, -1, prepaid=4)),
            (dict(forge_iron=30, backlog=9, ahead=9), closed(6, 6, -1, prepaid=6)),
            (dict(forge_iron=30, backlog=3, ahead=3, buyer=0), closed(3, 3, -3, prepaid=3)),
            (dict(forge_iron=30, backlog=4, ahead=2, buyer=60), closed(3, 3, -3, prepaid=2)),
            (dict(forge_iron=30, ahead=8), closed(5, 5, prepaid=5))))

    def test_captain_gives_up_orders_beyond_four_days_with_what_he_paid_ahead_for_them(self):
        self.check_steps(18, (
            (dict(forge_iron=0, backlog=14), dict(backlog=5)),
            (dict(forge_iron=0, backlog=15), dict(backlog=5)),
            (dict(forge_iron=0, backlog=16), dict(backlog=4)),
            (dict(forge_iron=0, backlog=20), {}),
            (dict(forge_iron=0, backlog=18, ahead=9), dict(backlog=2, ahead=-3)),
            (dict(forge_iron=0, backlog=20, ahead=5), dict(ahead=-5)),
            (dict(forge_iron=0, backlog=20, ahead=3), dict(ahead=-3)),
            (dict(forge_iron=2, backlog=20, ahead=9), dict(forge_iron=-2, buyer_sword=1, ahead=-5))))

    def test_days_row_keeps_the_orders_overdue_at_closing_time(self):
        town = Branch(vault=0)
        town.advance_to(67)
        town.deliver_swords(2)
        town.advance_to(72)
        self.assertEqual((town.rows[-1]["backlog"], town.backlog, town.rows[-1]["swords_out"]), (5, 3, 12))

    def test_mine_banks_its_takings_at_night(self):
        self.check_steps(19, ((dict(mine=170), dict(mine=-170, vault=170, mine_claim=170)),
                              (dict(mine=0), {}),
                              (dict(mine=-50), {})))

    def test_evening_spending_returns_to_the_captain_and_spare_swords_wear_out(self):
        idle = dict(town=0, crew=0, forge=0, buyer=0, buyer_sword=0)
        self.check_steps(20, (
            (dict(idle, town=600, crew=600, forge=650, buyer=5000), dict(crew=-150, forge=-250, buyer=400)),
            (dict(idle, town=600, crew=149, forge=400, buyer=5000), dict(crew=-149, buyer=149)),
            (dict(idle, forge=399, buyer=5000), dict(town=100, buyer=-100)),
            (dict(idle, buyer=99), dict(town=99, buyer=-99)),
            (dict(idle, town=601, forge=400), dict(town=-1, buyer=1)),
            (dict(idle, buyer_sword=61), dict(buyer_sword=-1, swords_out=1)),
            (dict(idle, buyer_sword=60), {})))


# --- What the player can do

ACTIONS = ("take", "deposit", "withdraw", "customer_withdraws", "sell_iron", "deliver_swords")

# What each scheduled hour may do to a balance: 1 only adds, -1 only removes, 0 does either.
EFFECTS = {
    7: dict(buyer=-1, forge=1, ahead=1),
    8: dict(vault=-1, buyer=-1, crew=1, mine_claim=-1, loan=1, advance=1, paid_day=1, mine_iron=1, ore_in=1),
    9: dict(vault=-1, mine_claim=-1, buyer=1, advance=-1, town=1, loan=1),
    12: dict(mine_iron=-1, forge_iron=1, forge=-1, mine=1),
    18: dict(forge_iron=-1, forge_sword=0, buyer_sword=1, buyer=-1, forge=1, backlog=0, ahead=-1),
    19: dict(mine=-1, vault=1, mine_claim=1),
    20: dict(crew=-1, forge=-1, town=0, buyer=0, buyer_sword=-1, swords_out=1),
}


# The most that one count is expected to find missing below zero, with room to spare.
SURPRISES = dict(vault=1500, mine=500, forge_iron=40, forge_sword=8)


class PlayerTests(unittest.TestCase):
    def watch(self, town, hour):
        """Advance by the hour. Balances move only as each hour's rule allows, and none below zero pays."""
        totals = town.coin, town.iron
        while town.hour < hour:
            before = books(town)
            town.advance_to(town.hour + 1)
            after, effects = books(town), EFFECTS.get(town.hour % 24, {})
            wrong = [key for key in OPENING if after[key] != before[key] and (
                key not in effects or (after[key] - before[key]) * effects[key] < 0
                or before[key] < 0 and after[key] < before[key])]
            self.assertFalse(wrong, (town.hour, before, after))
            self.assertEqual((town.coin, town.iron), totals)

    def test_each_action_at_its_limits(self):
        def lifted(coins, **accounts):
            return dict(vault=-coins, coin_in=-coins, **accounts)

        def iron(count, price):
            return dict(forge_iron=count, iron_in=count, forge=-count * price, coin_in=-count * price)

        def swords(count, **more):
            return dict(backlog=-count, buyer_sword=count, sword_in=count, buyer=-50 * count,
                        coin_in=-50 * count, **more)

        for action, amount, balances, result, expected in (
                ("take", 400, {}, 400, lifted(400)),
                ("take", 5000, {}, 1370, lifted(1370)),
                ("take", 5, dict(vault=-7), 0, {}),
                ("deposit", 5000, {}, 5000, dict(vault=5000, coin_in=5000, player_claim=5000)),
                ("deposit", 5, dict(player_claim=900), 5, dict(vault=5, coin_in=5, player_claim=5)),
                ("withdraw", 300, dict(player_claim=900), 300, lifted(300, player_claim=-300)),
                ("withdraw", 5000, dict(player_claim=900), 900, lifted(900, player_claim=-900)),
                ("withdraw", 5000, dict(player_claim=5000, loan=9000), 1370,
                 lifted(1370, player_claim=-1370)),
                ("withdraw", 5, dict(player_claim=900, vault=-7, loan=9000), 0, {}),
                ("withdraw", 5, {}, 0, {}),
                ("customer_withdraws", 5000, {}, 1370,
                 dict(vault=-1370, customer=1370, customer_claim=-1370)),
                ("customer_withdraws", 5000, dict(customer_claim=40), 40,
                 dict(vault=-40, customer=40, customer_claim=-40)),
                ("customer_withdraws", 5, dict(vault=-7), 0, {}),
                ("sell_iron", 3, dict(forge_iron=0), (3, 60), iron(3, 20)),
                ("sell_iron", 99, dict(forge_iron=0), (20, 400), iron(20, 20)),
                ("sell_iron", 99, dict(forge_iron=19), (1, 20), iron(1, 20)),
                ("sell_iron", 99, {}, (0, 0), {}),
                ("sell_iron", 99, dict(forge_iron=33), (0, 0), {}),
                ("sell_iron", 99, dict(forge_iron=-4, forge=5000), (24, 480), iron(24, 20)),
                ("sell_iron", 99, dict(forge_iron=0, forge=39), (1, 20), iron(1, 20)),
                ("deliver_swords", 9, {}, (0, 0), {}),
                ("deliver_swords", 3, dict(backlog=4), (3, 150), swords(3)),
                ("deliver_swords", 9, dict(backlog=4), (4, 200), swords(4)),
                ("deliver_swords", 9, dict(backlog=4, buyer=149), (2, 100), swords(2)),
                ("deliver_swords", 3, dict(backlog=4, ahead=1), (3, 150), swords(3)),
                ("deliver_swords", 3, dict(backlog=4, ahead=4), (3, 150), swords(3, ahead=-3)),
                ("deliver_swords", 9, dict(backlog=4, ahead=1), (4, 200), swords(4, ahead=-1))):
            with self.subTest(action=action, amount=amount, **balances):
                town = Branch(**balances)
                before = books(town)
                self.assertEqual(getattr(town, action)(amount), result)
                self.assertEqual(changes(**{key: value - before[key] for key, value in books(town).items()}),
                                 expected)
                self.assertEqual((getattr(town, action)(0)), (0, 0) if type(result) is tuple else 0)

    def test_visitors_sell_to_a_short_smith_and_fill_him_up_only_during_a_strike(self):
        for vault, hour, sold in ((600, 8, (5, 1, 0, 0)), (599, 8, (15, 11, 0, 0)),
                                  (599, 104, (5, 1, 0, 0))):  # The captain has ended this strike on day 5
            town = Branch(vault=vault)
            town.advance_to(hour)
            for stock, count in zip((15, 19, 20, 25), sold):
                town.forge, town.forge_iron = 5000, stock
                self.assertEqual(town.sell_iron(99), (count, 20 * count), (vault, hour, stock))

    def test_player_is_the_last_to_be_paid_when_the_branch_owes_more_than_it_owns(self):
        for stolen, claim, payable in ((1000, 600, 600), (1001, 600, 599), (1370, 600, 230), (1370, 370, 0),
                                       (1370, 200, 0)):
            town = Branch()
            town.take(stolen)
            town.deposit(claim)
            with self.subTest(stolen=stolen, claim=claim):
                self.assertEqual((town.payable, town.withdraw(ALL), town.player_claim),
                                 (payable, payable, claim - payable))
                town.outside("vault", stolen - 1000)  # Coin that comes back frees the rest
                self.assertEqual(town.withdraw(ALL), claim - payable)

    def test_rack_price_rises_with_overdue_orders_up_to_a_ceiling(self):
        for backlog, price in ((0, 60), (1, 66), (9, 114), (10, 120), (40, 120)):
            town = Branch(backlog=backlog, forge_sword=1)
            self.assertEqual((town.buy_sword(), town.forge_sword, town.sword_in), (price, 0, -1))
            self.assertEqual((town.forge, town.coin_in), (400 + price, price))
            sold_out = books(town)
            self.assertEqual((town.buy_sword(), books(town)), (0, sold_out))
        self.assertEqual((Branch(forge_sword=2).buy_sword(), Branch(forge_sword=-1).buy_sword()), (60, 0))

    def test_buying_on_account_moves_the_price_from_the_vault_to_the_smith(self):
        for price, balances in ((60, dict(player_claim=60, vault=60, loan=9000)),
                                (60, dict(player_claim=900, forge_sword=1)),
                                (60, dict(player_claim=1060)),  # The branch owes 60 more than it owns
                                (72, dict(player_claim=900, backlog=2))):
            town = Branch(**balances)
            before = books(town)
            self.assertEqual(town.buy_on_account(), price)
            self.assertEqual(books(town), dict(
                before, vault=before["vault"] - price, player_claim=before["player_claim"] - price,
                forge=400 + price, forge_sword=before["forge_sword"] - 1, sword_in=-1))
        for refused in (dict(), dict(vault=59, loan=9000), dict(player_claim=59), dict(forge_sword=0),
                        dict(forge_sword=-1), dict(backlog=1, player_claim=65),
                        dict(loan=3800, player_claim=59)):
            with self.subTest(**refused):
                town = Branch(**{"player_claim": 900 * bool(refused), **refused})
                before = books(town)
                self.assertEqual((town.buy_on_account(), books(town)), (0, before))

    def test_physical_changes_are_counted_without_a_claim(self):
        for holding, counter in (("vault", "coin_in"), ("mine", "coin_in"), ("forge_iron", "iron_in"),
                                 ("forge_sword", "sword_in")):
            for change in (-2, 7):
                town = Branch(mine=150)
                before = books(town)
                town.outside(holding, change)
                before.update({holding: before[holding] + change, counter: change})
                self.assertEqual(books(town.check()), before)

    def test_thousands_of_random_decisions_conserve_and_never_overdraw(self):
        decisions = 0
        for seed in range(60):
            rng, town = random.Random(seed), Branch()
            for hour in sorted(rng.choices(range(24 * 60), k=60)):
                while town.hour < hour:
                    town.advance_to(town.hour + 1)
                    town.check()
                action = rng.choice((*ACTIONS, "buy_sword", "buy_on_account", "outside"))
                amount = rng.choice((1, 5, 40, 900))
                if action == "outside":
                    holding = rng.choice(("vault", "mine", "forge_iron", "forge_sword"))
                    town.outside(holding, max(-getattr(town, holding), rng.choice((-1, 1)) * amount))
                elif action in ACTIONS:
                    getattr(town, action)(amount)
                else:
                    getattr(town, action)()
                town.check()
                decisions += 1
        self.assertEqual(decisions, 3600)

    def test_books_below_zero_never_pay_out_and_are_repaid_by_income(self):
        """A count can find less than the books say, for example coin lifted during a payroll."""
        for holding, missing in SURPRISES.items():
            for hour in range(480, 576, 7):
                with self.subTest(holding=holding, hour=hour):
                    town = Branch()
                    town.advance_to(hour)
                    town.outside(holding, -getattr(town, holding) - missing)
                    with self.assertRaises(ValueError):
                        town.check()
                    self.watch(town, hour + 24 * 60)
                    town.check()
                    self.assertTrue(all(column(town, "paid")[-20:]))

    def test_repeated_surprises_conserve_and_move_the_right_way(self):
        for seed in range(40):
            rng, town = random.Random(seed), Branch()
            for hour in sorted(rng.choices(range(24 * 60), k=12)):
                self.watch(town, hour)
                holding, most = rng.choice(tuple(SURPRISES.items()))
                town.outside(holding, rng.randrange(-most, most))
                getattr(town, rng.choice(ACTIONS))(rng.randrange(1, 900))

    def test_bad_input_changes_nothing(self):
        town = run(3, take=800)
        before = books(town), len(town.rows)
        for action in ACTIONS:
            for amount in (-1, 1.0, True, "5", None):
                for other in (town, Branch()):  # Also where nothing could be sold or delivered anyway
                    with self.subTest(action=action, amount=amount), self.assertRaises(ValueError):
                        getattr(other, action)(amount)
        for holding, change in (("town", 5), ("vault", 1.0), ("vault", True)):
            with self.subTest(holding=holding, change=change), self.assertRaises(ValueError):
                town.outside(holding, change)
        for hour in (71, 73.0, True):
            with self.subTest(hour=hour), self.assertRaises(ValueError):
                town.advance_to(hour)
        town.advance_to(72)
        self.assertEqual((books(town), len(town.rows)), before)
        with self.assertRaises(ValueError):
            Branch().advance_to(-1)
        for opening in (dict(gold=5), dict(vault=1.0), dict(vault=True)):
            with self.subTest(**opening), self.assertRaises(ValueError):
                Branch(**opening)
        with self.assertRaises(AttributeError):
            LIVE.dig = 99

    def test_check_finds_coin_and_goods_that_came_from_nowhere(self):
        for holding in ("vault", "customer", "forge_iron", "buyer_sword"):
            for change in (-1, 1):
                town = run(20)
                setattr(town, holding, getattr(town, holding) + change)
                with self.subTest(holding=holding, change=change), self.assertRaises(ValueError):
                    town.check()
        for opening in (dict(vault=-1), dict(ore_in=-1)):
            with self.subTest(**opening), self.assertRaises(ValueError):
                Branch(**opening).check()
        Branch(**{key: value + 1 for key, value in OPENING.items()}).check()  # No holding has to be empty


class ReportTests(unittest.TestCase):
    def report(self, *arguments):
        out = io.StringIO()
        with patch("sys.argv", ["branch_one.py", *arguments]), redirect_stdout(out):
            runpy.run_module("branch_one", run_name="__main__")
        return out.getvalue()

    def test_report_shows_each_case_day_by_day(self):
        text = self.report()
        self.assertIn("Decisions at hour 0, then 12 days.\n", text)
        self.assertIn("\nCarry off 800\n  equity 200, customers' claim 3000\n"
                      "  crew paid      0   0   0   0   1   1   1   1   1   1   1   1\n"
                      "  swords made    5   5   0   0   6   6   6   6   6   6   6   6\n"
                      "  iron left     10   0   0   0   2   4   6   8  10  12  14  16\n"
                      "  iron bid      20  20  20  20  20  20  20  20  20  20  20  20\n"
                      "  overdue        0   0   5  10   9   8   7   6   5   4   3   2\n", text)

    def test_report_can_place_the_decision_later(self):
        text = self.report("--days", "9", "--before", "100")
        self.assertIn("Decisions at hour 100, then 9 days.\n", text)
        calm, closed = "1 1 1 1 1 1 1 1 1", "1 1 1 1 0 0 0 0 1"  # The next payday is day 5
        cases = re.findall(r"\n(.+)\n  equity (.+), customers' claim (.+)\n  crew paid (.+)", text)
        self.assertEqual([(*accounts, " ".join(paid.split())) for *accounts, paid in cases], [
            ("Nothing happens", "1000", "3000", calm),
            ("Carry off 400", "600", "3000", calm),
            ("Carry off 800", "200", "3000", closed),
            ("A customer withdraws 800", "1000", "2200", closed),
            ("Carry off 800, deposit 200", "200", "3000", calm),
            ("Carry off 1200", "-200", "3000", closed)])

    def test_case_titles_state_their_amounts(self):
        for title, choice in CASES.items():
            self.assertEqual([int(amount) for amount in re.findall(r"\d+", title)], list(choice.values()))

    def test_a_run_lasts_eight_days_unless_told_otherwise(self):
        self.assertEqual((run().hour, len(run(rules=PAYDAY).rows)), (192, 8))


if __name__ == "__main__":
    unittest.main()
