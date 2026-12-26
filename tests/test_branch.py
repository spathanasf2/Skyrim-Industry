"""The rules of the town: the calendar after a robbery, other causes and helpers, each rule at its limits, what
strangers can do, and years of random habits."""

import io
import random
import re
import runpy
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

import branch_one
from branch import (ASGRIM, BROKK, COIN, FLAVIAN, HALLBERA, ON_THE_ROAD, OPENING, PAID, SHORT, Branch, adopt, summary)


ALL = 10**6  # More than there is of anything


def books(town):
    """Every balance and counter, detached from the branch."""
    return {key: getattr(town, key) for key in OPENING}


def column(town, key):
    return [row[key] for row in town.rows]


def changes(**values):
    """What an action does to the books, without the balances that stay as they are."""
    return {key: value for key, value in values.items() if value}


def step(hour, **state):
    """Set balances and flags just before a scheduled hour. Return the branch and what that hour changed."""
    town = Branch()
    town.advance_to(hour - 1)
    vars(town).update(state)
    before = books(town)
    town.advance_to(hour)
    return town, changes(**{key: value - before[key] for key, value in books(town).items()})


def play(*acts, days=80):
    """A town in which all this happens, each as (hour, what somebody does), after so many days."""
    town = Branch()
    for hour, act in sorted(acts, key=lambda row: row[0]):
        town.advance_to(hour)
        act(town)
        town.check()
    town.advance_to(24 * days)
    return town.check()


def take(amount, holding="vault"):
    return lambda town: town.take(amount, holding)


def on(day, clock):
    """The hour count of a time on some day. Day 1 begins at hour 0, and its morning is the first payday."""
    return 24 * (day - 1) + clock


def daily(first, last, clock, act, every=1):
    return [(on(day, clock), act) for day in range(first, last + 1, every)]


def pickpocket(town):
    town.take(ALL, "crew")
    for miner in (ASGRIM, FLAVIAN, HALLBERA):
        town.tool(miner, -1)


# --- The story

EVE = 0  # The night before the first payday, when the strongbox is fullest
ROBBERY = EVE, take(ALL)
ERRAND = EVE, lambda town: (town.first_visit(), town.hand_over(town.entrust()))

# Everything is taken out of the strongbox on the eve, and nobody helps. For each day what Brokk, Asgrim, Flavian and
# Hallbera do at eleven in the morning (see day_of), the price of a sword in percent and in the smith's ordinary window,
# swords for sale, late swords, pickaxes of miners at the general store, and what the inn takes in the evening
CALENDAR = """
     1  1000  100   78  10   0  0    0
     2  1000  100   78  10   0  0    0
     3  1000  100   78  10   0  0    0
     4  1111  100   78  10   0  0    0
     5  1222  125  102  10   0  1    0
     6  1222  156  118  10   0  1    0
     7  1232  190  155  10   0  1    0
     8  1232  220  180  10   0  1    0
     9  1232  260  202  10   0  1    0
    10  1332  320  233   5   0  1    0
    11  1332  370  273   2   2  1    0
    12  1332  405  311   2   7  1    0
    13  1333  440  311   2  12  1    0
    14  0330  475  388   2  17  0  174
    15  0030  497  388   2  20  0  131
    16  0000  507  388   2  20  0   98
    18  0000  505  388   2  18  0  130
    22  0000  461  388   2  14  0  142
    23  0000  440  311   2  13  0  106
    26  0000  380  311   2  10  0  145
    28  0000  343  273   2   8  0   82
    30  0000  310  233   2   6  0  146
    34  0000  254  202   2   2  0  146
    36  0000  230  180   2   0  0   82
    38  0000  209  155   4   0  0  146
    42  0000  172  137   8   0  0  146
    46  0000  142  118  10   0  0  146
    53  0000  102   78  10   0  0   62
    54  0000  100   78  10   0  0  146
"""
STEPS = (100, 115, 130, 150, 175, 200, 230, 260, 300, 350, 400, 500, 600)  # How dear a sword on his shelf can be


def asks(percent):
    """What the window asks somebody with Speech 15 for a sword that is worth 25 on a quiet day."""
    step = min(STEPS, key=lambda step: (abs(step - percent), -step))
    return int((25 * step + 50) // 100 * (3.3 - 1.3 * 0.15) + 0.5)


# Other causes: (what happens, the first dearer day, the dearest percent, the day of that, the first ordinary day)
CAUSES = {
    "300 from the strongbox on the eve": ([(EVE, take(300))], 0, 100, 1, 0),
    "500 from the strongbox on the eve": ([(EVE, take(500))], 5, 125, 5, 10),
    "700 from the strongbox on the eve": ([(EVE, take(700))], 5, 160, 7, 17),
    "870 from the strongbox on the eve": ([(EVE, take(870))], 5, 220, 8, 26),
    "1,000 from the strongbox on the eve": ([(EVE, take(1000))], 5, 330, 11, 39),
    "1,200 from the strongbox on the eve": ([(EVE, take(1200))], 5, 387, 12, 44),
    "all of it on the eve": ([ROBBERY], 5, 507, 16, 54),
    "all of it on day 1 in the evening": ([(on(1, 20), take(ALL))], 9, 220, 12, 30),
    "all of it on day 2 in the evening": ([(on(2, 20), take(ALL))], 9, 330, 15, 43),
    "all of it on day 3 in the evening": ([(on(3, 20), take(ALL))], 9, 387, 16, 48),
    "all of it on day 4 in the evening": ([(on(4, 20), take(ALL))], 9, 507, 20, 58),
    "all of it is fetched by its owner on the eve": (
        [(EVE, lambda town: town.customer_withdraws(1370))], 5, 507, 16, 54),
    "a visit, and the wages never arrive": (
        [(EVE, lambda town: (town.first_visit(), town.entrust()))], 5, 190, 7, 22),
    "the wages never arrive": ([(EVE, lambda town: town.entrust())], 5, 160, 7, 17),
    "half of the wages arrive": (
        [(EVE, lambda town: (town.first_visit(), town.entrust(), town.hand_over(300)))], 5, 125, 5, 10),
    "the wages arrive, and the same night the box is emptied": ([ERRAND, (on(1, 2), take(ALL))], 9, 160, 11, 21),
    "the wages arrive, and the next night the box is emptied": ([ERRAND, (on(2, 2), take(ALL))], 9, 220, 12, 30),
    "the wages arrive, and before the next payday the box is emptied": (
        [ERRAND, (on(5, 0), take(ALL))], 9, 507, 20, 58),
    "the cash box on 3 afternoons": (daily(1, 3, 15, take(ALL, "mine")), 9, 125, 9, 14),
    "the cash box on 4 afternoons": (daily(1, 4, 15, take(ALL, "mine")), 9, 160, 11, 21),
    "the cash box on 6 afternoons": (daily(1, 6, 15, take(ALL, "mine")), 9, 270, 14, 37),
    "the porter robbed on his way, once": ([(on(1, 11), take(ALL, "pack"))], 2, 130, 3, 9),
    "the porter robbed on his way on 3 days": (daily(1, 3, 11, take(ALL, "pack")), 2, 210, 5, 22),
    "the porter robbed on his way on 5 days": (daily(1, 5, 11, take(ALL, "pack")), 2, 321, 7, 34),
    "the porter killed on his way": ([(on(1, 11), lambda town: town.kill_porter())], 2, 208, 6, 22),
    "the pile at the pit": ([(on(1, 9), take(ALL, "mine_iron"))], 2, 166, 4, 15),
    "the pile at the pit on 4 days": (daily(1, 4, 9, take(ALL, "mine_iron")), 2, 308, 7, 32),
    "the smith's iron": ([(on(1, 20), take(ALL, "forge_iron"))], 2, 195, 4, 18),
    "the smith's iron and swords": (
        [(on(1, 20), take(ALL, "forge_iron")), (on(1, 20), take(ALL, "forge_sword"))], 2, 278, 6, 28),
    "the pockets of three miners": ([(on(1, 21), take(ALL, "crew"))], 3, 196, 9, 23),
    "the pockets of three miners, pickaxes and all": ([(on(1, 21), pickpocket)], 3, 415, 13, 46),
    "ten swords bought in one evening": (
        [(on(1, 20), lambda town: [town.buy_sword() for _ in range(10)])], 2, 192, 4, 18),
    "three miners killed": (
        [(on(2, 6), lambda town: [town.kill(i) for i in (ASGRIM, FLAVIAN, HALLBERA)])], 3, 199, 9, 28),
    "one miner killed": ([(on(2, 6), lambda town: town.kill(FLAVIAN))], 0, 100, 1, 0)}

# What somebody does after the full robbery, in the same form
HELP = {
    "1,100 paid in before the first payday": ([(on(1, 7), lambda town: town.deposit(1100))], 0, 100, 1, 0),
    "1,100 paid in before eight on day 2": ([(on(2, 7), lambda town: town.deposit(1100))], 0, 100, 1, 0),
    "1,040 paid in before eight on day 4": ([(on(4, 7), lambda town: town.deposit(1040))], 0, 100, 1, 0),
    "700 paid in before eight on day 7": ([(on(7, 7), lambda town: town.deposit(700))], 5, 190, 7, 22),
    "700 paid in after eight on day 7": ([(on(7, 12), lambda town: town.deposit(700))], 5, 220, 8, 26),
    "700 paid in before eight on day 10": ([(on(10, 7), lambda town: town.deposit(700))], 5, 330, 11, 39),
    "all wages for Brokk on day 4": ([(on(4, 20), lambda town: town.hand_over(ALL))], 5, 125, 5, 10),
    "all wages for Brokk on day 8": ([(on(8, 20), lambda town: town.hand_over(ALL))], 5, 270, 10, 33),
    "28 meals on day 1": ([(on(1, 20), lambda town: town.outside("meals", 28))], 0, 100, 1, 0),
    "four meals every evening": (daily(1, 13, 20, lambda town: town.outside("meals", 4)), 0, 100, 1, 0),
    "four meals every evening from day 5 on": (
        daily(5, 24, 20, lambda town: town.outside("meals", 4)), 5, 160, 7, 21),
    "25 septims for each of the three every afternoon from day 4 on": (
        daily(4, 20, 17, lambda town: town.outside("crew", 75)), 5, 337, 14, 41),
    "her pickaxe for Hallbera on day 5": (
        [(on(5, 12), lambda town: (town.buy_tool(), town.tool(HALLBERA, 1)))], 5, 502, 16, 54),
    "20 ingots every other day from day 5 on": (daily(5, 39, 13, lambda town: town.sell_iron(20), 2), 5, 317, 27, 54),
    "20 ingots every other day from day 6 on": (daily(6, 39, 13, lambda town: town.sell_iron(20), 2), 5, 261, 30, 51)}


class StoryTests(unittest.TestCase):
    def outcome(self, *acts):
        found = summary(play(*acts))
        return found["first"], found["top"], found["on"], found["normal"]

    def test_calendar_of_a_full_robbery(self):
        town = play(ROBBERY, days=0)
        for day, *expected in (line.split() for line in CALENDAR.strip().splitlines()):
            with self.subTest(day=day):
                town.advance_to(on(int(day), 11))
                found = ["".join(str(town.day_of(i)) for i in range(4)), town.sword_at, asks(town.sword_at),
                         town.forge_sword, town.backlog, town.shelf]
                town.advance_to(on(int(day), 20))
                self.assertEqual([*map(str, found), str(town.inn)], expected)

    def test_every_cause_runs_through_the_same_rules(self):
        for title, (acts, *expected) in CAUSES.items():
            with self.subTest(title):
                self.assertEqual(self.outcome(*acts), tuple(expected))

    def test_what_help_changes_after_a_full_robbery(self):
        for title, (acts, *expected) in HELP.items():
            with self.subTest(title):
                self.assertEqual(self.outcome(ROBBERY, *acts), tuple(expected))

    def test_coin_that_its_owner_fetches_is_missed_like_stolen_coin(self):
        stolen, fetched = play(ROBBERY), play((EVE, lambda town: town.customer_withdraws(1370)))
        for key in ("paid", "out", "sword_at", "iron_at", "rack", "backlog", "delivered", "inn", "food", "vault"):
            self.assertEqual(column(stolen, key), column(fetched, key), key)
        # Only what strangers have is made good by the steward, and never more than that
        self.assertEqual((stolen.granted, stolen.coin_in), (1370, 0))
        self.assertEqual((fetched.granted, fetched.customer), (0, 1370))

    def test_nobody_is_wrong_and_still_the_town_goes_through_it(self):
        """After a first visit the other old family hears of it too, and fetches its coin on the eve of a payday."""
        visit = EVE, lambda town: town.first_visit()
        town = play(visit)
        self.assertEqual((town.customer, town.customer_claim), (250 + 870, 3000 - 250 - 870))
        self.assertEqual(self.outcome(visit), (17, 220, 20, 38))
        row = {row["day"]: row for row in town.rows}
        self.assertEqual([day for day in row if not row[day]["paid"]], list(range(13, 20)))
        self.assertEqual([day for day in row if row[day]["out"]], list(range(16, 20)))
        self.assertEqual([day for day in row if row[day]["shelf"]], [17, 18, 19])
        self.assertEqual([day for day in row if not row[day]["inn"]], list(range(13, 20)))
        # Whoever carries the wages before every payday softens it. With the little that the box once lacks, or with
        # a deposit of his own, he prevents it
        wages = daily(4, 76, 12, lambda town: town.hand_over(town.entrust()), 4)
        self.assertEqual(self.outcome(visit, *wages), (21, 125, 21, 26))
        lacks = daily(4, 76, 12, lambda town: town.deposit(max(0, town.lacking - town.vault)), 4)
        self.assertEqual(self.outcome(visit, *lacks, *wages), (0, 100, 1, 0))
        self.assertEqual(self.outcome(visit, (on(2, 12), lambda town: town.deposit(900))), (0, 100, 1, 0))
        # A town that has had bad days of its own by then is spared, and nobody else hears of it later
        self.assertEqual(play(visit, (on(5, 9), take(ALL))).customer, 250)

    def test_a_year_without_strangers_stays_at_the_usual_price(self):
        town = Branch()
        for payday in range(1, 92):
            town.advance_to(96 * payday)
            self.assertEqual(books(town), dict(OPENING, paid_day=4 * payday - 3, due_day=4 * payday + 1,
                                               ore_in=40 * payday, swords_out=20 * payday))
        for key, value in dict(paid=True, notice=PAID, short=0, rescue=0, out=False, hands=4, fed=0, ordered=5, made=5,
                               sold=5, delivered=10, stock=30, rack=10, backlog=0, sword_at=100, iron_at=100).items():
            self.assertEqual(set(column(town, key)), {value}, key)
        self.assertEqual(column(town, "inn")[-4:], [146, 110, 82, 62])
        self.assertEqual((town.coin, town.equity, town.granted), (sum(OPENING[key] for key in COIN), 1000, 0))

    def test_one_long_wait_equals_many_short_ones(self):
        for seed in range(12):
            rng = random.Random(seed)
            waited, stepped = Branch(), Branch()
            for hour in sorted(rng.sample(range(24 * 200), 10)) + [24 * 200]:
                act, waited_so_far = rng.choice(HABITS), waited.hour
                waited.advance_to(hour)
                for step_to in sorted(rng.choices(range(waited_so_far, hour + 1), k=9)) + [hour]:
                    stepped.advance_to(step_to)
                act(waited), act(stepped)
            self.assertEqual((books(waited), waited.rows), (books(stepped), stepped.rows))


# --- Each scheduled hour at its limits

class DailyRuleTests(unittest.TestCase):
    def check_steps(self, hour, cases, *keys):
        """Each case is (state before the hour, what it changes). keys narrows down what is compared."""
        for state, expected in cases:
            with self.subTest(hour=hour, **state):
                changed = step(hour, **state)[1]
                self.assertEqual({key: value for key, value in changed.items() if not keys or key in keys}, expected)

    def test_prices_follow_the_stock_by_a_quarter_up_and_a_twentieth_down(self):
        empty = dict(mine_iron=0, forge_iron=0, forge_sword=0, backlog=20, dry=20)
        for hour in (7, 31):
            self.check_steps(hour, (
                ({}, {}),
                (dict(forge_sword=9), dict(sword_at=10)),
                (dict(forge_sword=0), dict(sword_at=25)),
                (dict(forge_sword=0, sword_at=180), dict(sword_at=20)),
                (dict(forge_sword=-3), dict(sword_at=25)),
                (dict(forge_iron=29), dict(sword_at=3, iron_at=5)),
                (dict(mine_iron=10), dict(sword_at=25, iron_at=25)),
                (dict(mine_iron=-5, forge_iron=50), {}),
                (dict(backlog=1), dict(sword_at=5)),
                (dict(dry=1), dict(sword_at=10, iron_at=10)),
                (dict(empty, sword_at=500, iron_at=590), dict(sword_at=100, iron_at=-29)),
                (dict(empty, sword_at=300, iron_at=300), dict(sword_at=75, iron_at=75)),
                (dict(sword_at=507, iron_at=425), dict(sword_at=-25, iron_at=-21)),
                (dict(sword_at=101, iron_at=119), dict(sword_at=-1, iron_at=-5))), "sword_at", "iron_at")

    def test_captain_pays_ahead_for_overdue_swords_when_the_smith_cannot_buy_iron(self):
        def more(swords):
            return dict(ahead=swords, buyer=-50 * swords, forge=50 * swords)

        broke = dict(forge=0, forge_iron=0, backlog=12)
        self.check_steps(7, (
            (broke, more(5)), (dict(broke, backlog=3), more(3)), (dict(broke, backlog=0), {}),
            (dict(broke, ahead=10), more(2)), (dict(broke, ahead=12), {}), (dict(broke, buyer=149), more(2)),
            (dict(broke, forge=199), more(5)), (dict(broke, forge=200), {}), (dict(broke, forge_iron=9), more(5)),
            (dict(broke, forge_iron=10), {}), (dict(broke, forge=200, forge_iron=-4), {})), "ahead", "buyer", "forge")

    def test_wages_come_from_the_pouch_then_from_what_lies_above_the_cushion(self):
        """The pile is full here, so a paid crew digs nothing."""
        def paid(own=0, vault=600, lent=0, wages=600):
            return changes(pouch=-own, vault=-vault, mine_claim=lent - vault, loan=lent, crew=wages, owed=150 - wages,
                           paid_day=1, due_day=4)

        full = dict(mine_iron=30)
        for state, expected in (
                (dict(vault=1100), paid()),
                (dict(vault=0, pouch=600), paid(600, 0)),
                (dict(vault=0, pouch=700), paid(600, 0)),
                (dict(vault=800, pouch=300), paid(300, 300)),
                (dict(vault=1100, mine_claim=100), paid(lent=500)),
                (dict(vault=1400, owed=900), paid(vault=900, wages=900)),
                (dict(owed=0), dict(paid(vault=150, wages=150), owed=150)),  # Nobody goes home from a payday with less
                (dict(vault=1098), {}), (dict(vault=-20), {}), (dict(vault=1098, pouch=-1), {})):
            with self.subTest(**state):
                town, changed = step(8, **full, **state)
                if expected:
                    self.assertEqual((changed, town.notice, town.short, town.rescue), (expected, PAID, 0, 0))
                else:
                    self.assertEqual((changed, town.notice, town.short), (dict(owed=150), SHORT, 1100 - town.vault))
        self.assertEqual(step(8, **full, vault=0, due_day=2)[1], dict(owed=150))  # Not due yet

    def test_captain_adds_what_is_lacking_once_swords_are_dear_enough(self):
        """A percent for every two coins, but not more than 450. After two weeks of late wages twenty percent less every
        day."""
        def rescued(lacking, price, late=0, owed=600, **state):
            day = 40
            town, changed = step(on(day, 8), vault=500 + owed - lacking, sword_at=price, due_day=day - late, owed=owed,
                                 strike_first=day - late if late else 0, strike_lost=late, crew=600, **state)
            self.assertEqual(town.rescue, changed.get("advance", 0))
            self.assertEqual(town.rescue, -changed.get("buyer", 0))
            return town.rescue

        for lacking, price in ((1, 100), (2, 101), (200, 200), (600, 400)):
            self.assertEqual(rescued(lacking, price), lacking)
            self.assertEqual(rescued(lacking, price - 1), 0)
        self.assertEqual((rescued(600, 400, buyer=600), rescued(600, 400, buyer=599)), (600, 0))
        self.assertEqual((rescued(1050, 550, owed=1050), rescued(1050, 549, owed=1050)), (1050, 0))
        for late, price in ((14, 400), (15, 380), (20, 280), (29, 100)):
            self.assertEqual((rescued(600, price, late), rescued(600, price - 1, late)), (600, 0), late)

    def test_wages_on_the_road_are_not_paid_twice_but_only_for_one_morning(self):
        town = play((EVE, lambda town: town.entrust()), days=0)
        town.advance_to(on(1, 8))
        self.assertEqual((town.notice, town.short, town.wages_sent, town.strike_lost), (ON_THE_ROAD, 600, 0, 1))
        town.deposit(600)  # In vain for today, but tomorrow the vault pays
        town.advance_to(on(2, 8))
        self.assertEqual((town.notice, town.paid_day, town.owed), (PAID, 2, 150))
        # Whoever brings them back to the counter before the payday has done no harm
        town = play((EVE, lambda town: town.entrust()), (on(1, 7), lambda town: town.deposit(600)), days=1)
        self.assertEqual((town.paid_day, town.player_claim), (1, 0))

    def test_a_crew_that_cannot_buy_bread_looks_for_food_and_people_leave(self):
        late = dict(vault=0, mine_iron=30)  # Nobody gets wages, and there is nothing to dig
        for state, out, fed, owed in (
                (dict(crew=75), False, 0, 750), (dict(crew=74), True, 0, 600), (dict(crew=0), True, 0, 600),
                (dict(crew=56, meals=1), False, 1, 712), (dict(crew=55, meals=1), True, 0, 600),
                (dict(crew=0, meals=9), False, 4, 600), (dict(crew=75, owed=1799), False, 0, 1949),
                (dict(crew=75, owed=1800), True, 0, 1800), (dict(crew=0, meals=9, owed=1800), True, 0, 1800)):
            with self.subTest(**state):
                town, changed = step(8, **late, **state)
                self.assertEqual((town.out, town.fed, town.owed, town.hungry), (out, fed, owed, int(out)))
                self.assertEqual(changed.get("meals", 0), -fed)
        # Whoever is paid but was robbed eats what he has been given, too. Nobody eats as long as he can buy his bread
        self.assertEqual([(town.out, town.fed) for town, _ in (
            step(32, crew=0), step(32, crew=0, meals=4), step(32, crew=74, meals=4), step(32, crew=75, meals=4))],
            [(True, 0), (False, 4), (False, 4), (False, 0)])
        self.assertFalse(step(32, crew=0, hands=0, dead=[True] * 4)[0].out)  # There is nobody left to be hungry
        left = [step(8, **late, crew=0, hungry=days, hands=4)[0].hands for days in range(12)]
        self.assertEqual(left, [4, 4, 4, 3, 4, 4, 3, 4, 4, 3, 4, 4])
        self.assertEqual(step(8, **late, crew=0, hungry=3, hands=1)[0].hands, 1)

    def test_whoever_digs_needs_a_pickaxe_and_room_on_the_pile(self):
        def dug(**state):
            return step(32, **state)[1].get("ore_in", 0)

        self.assertEqual([dug(mine_iron=n) for n in (-3, 0, 16, 17, 29, 30, 31)], [14, 14, 14, 13, 1, 0, 0])
        self.assertEqual([dug(hands=n, mine_iron=0) for n in (3, 2, 1)], [14, 10, 7])  # One comes back each day
        self.assertEqual([dug(tools=tools, mine_iron=0) for tools in ([0, 1, 1, 0], [0, 0, 0, 0])], [10, 3])

    def test_a_paid_miner_buys_an_old_pickaxe_or_a_new_one(self):
        def bought(**state):
            town, changed = step(32, tools=[0, 1, 0, 1], mine_claim=0, **state)
            keys = "shelf", "crew", "forge", "forge_iron", "picks_out", "coin_in"
            return town.tools[FLAVIAN], {key: changed[key] for key in keys if key in changed}

        new = dict(crew=-20, forge=20, picks_out=1)
        self.assertEqual(bought(shelf=1), (1, dict(shelf=-1, crew=-5, coin_in=-5)))
        self.assertEqual(bought(shelf=1, crew=5, meals=4), (1, dict(shelf=-1, crew=-5, coin_in=-5)))
        self.assertEqual(bought(), (1, new))  # Out of an ingot from the pit
        self.assertEqual(bought(crew=20, meals=4), (1, new))
        self.assertEqual(bought(shelf=1, crew=4, meals=4), (0, {}))
        self.assertEqual(bought(crew=19, meals=4), (0, {}))
        with patch("branch.DIG", 0):
            self.assertEqual(bought(mine_iron=0), (1, dict(new, forge_iron=-1)))  # Out of the smith's
            self.assertEqual(bought(mine_iron=0, forge_iron=0), (0, {}))

    def test_mine_draws_only_profit_that_the_reserve_allows_and_the_captain_comes_first(self):
        self.check_steps(9, (
            (dict(vault=1200, mine_claim=9000), {}),
            (dict(vault=-5, mine_claim=9000), {}),
            (dict(vault=1500, mine_claim=2000), {}),
            (dict(vault=1500, mine_claim=2400), dict(vault=-300, mine_claim=-300, town=300)),
            (dict(vault=1500, mine_claim=2400, notice=SHORT), {}),  # No profit while wages are late
            (dict(vault=1900, mine_claim=2500, advance=150),
             dict(vault=-500, mine_claim=-500, advance=-150, buyer=150, town=350)),
            (dict(vault=1500, mine_claim=2400, customer_claim=9000),  # A branch that owes more than it owns
             dict(vault=-300, mine_claim=-300, town=300, loan=300)),
            (dict(vault=1500, mine_claim=0, buyer=249), dict(vault=-1, buyer=1, loan=1)),
            (dict(vault=1300, mine_claim=0, buyer=0), dict(vault=-100, buyer=100, loan=100))))

    def test_hallbera_sells_her_pickaxe_on_the_second_hungry_day(self):
        hungry, sold = dict(out=True, hungry=2, notice=SHORT, mine_iron=0), dict(shelf=1, crew=5, coin_in=5)
        self.check_steps(on(1, 10), (
            (hungry, sold), (dict(hungry, hungry=1), {}), (dict(hungry, out=False), {}), (dict(hungry, gift=True), {}),
            (dict(hungry, trader=False), {}), (dict(hungry, tools=[0, 1, 1, 0]), {}), (dict(hungry, hands=2), sold),
            (dict(hungry, hands=1), {}), (dict(hungry, dead=[False, False, False, True], hands=3), {}),
            (dict(hungry, people=False), {})))
        self.assertEqual(step(on(1, 10), **hungry)[0].tools, [0, 1, 1, 0])

    def test_porter_takes_what_the_smith_has_room_for_and_brings_the_rest_home(self):
        def taken(**state):
            return step(on(1, 10), **state)[1].get("pack", 0)

        self.assertEqual([taken(mine_iron=n) for n in (0, 5, 14, 30)], [0, 5, 10, 10])
        self.assertEqual([taken(mine_iron=30, forge_iron=n) for n in (-9, 0, 26, 27, 39, 40, 41)],
                         [14, 14, 14, 13, 1, 0, 0])
        self.assertEqual((taken(mine_iron=30, forge_iron=0, pack=5), taken(porter_back=2)), (9, 0))
        self.assertEqual(taken(mine_iron=30, forge_iron=0, pack=20), 0)  # Somebody has given him more

        def bought(count, price, back=0):
            return changes(mine_iron=back, pack=-count - back, forge_iron=count, forge=-count * price,
                           mine=count * price)

        self.check_steps(on(1, 12), (
            (dict(pack=14, forge_iron=0), bought(14, 20)), (dict(pack=14, forge_iron=19), bought(14, 20)),
            (dict(pack=14, forge_iron=20), bought(14, 17)), (dict(pack=14, forge_iron=30), bought(10, 17, 4)),
            (dict(pack=14, forge_iron=45), bought(0, 17, 14)),
            (dict(pack=14, forge_iron=0, forge=199), bought(9, 20, 5)), (dict(pack=0), {}),
            (dict(pack=-3), dict(mine_iron=-3, pack=3))))  # Lifted at noon. The pile makes up for it
        self.assertEqual([(town.loaded, town.load_gone) for town, _ in (
            step(on(1, 12), pack=10), step(on(1, 12), pack=4), step(on(1, 12), pack=12))], [(0, 0), (0, 6), (0, 0)])

    def test_orders_come_first_and_the_rack_serves_them_down_to_two_swords(self):
        def closed(made, sold, backlog=0, prepaid=0):
            charged = 50 * (sold - prepaid)
            return changes(forge_iron=-2 * made, forge_sword=made - sold, buyer_sword=sold, buyer=-charged,
                           forge=charged, backlog=backlog, ahead=-prepaid)

        self.check_steps(on(1, 18), (
            ({}, closed(5, 5)),
            (dict(forge_sword=0), closed(6, 5)),
            (dict(forge_sword=9), closed(6, 5)),
            (dict(forge_sword=14), closed(1, 5)),
            (dict(forge_sword=15), closed(0, 5)),
            (dict(forge_iron=1), closed(0, 5)),  # Out of the rack
            (dict(forge_iron=1, forge_sword=5), closed(0, 3, 2)),
            (dict(forge_iron=-8, forge_sword=2), closed(0, 0, 5)),
            (dict(forge_sword=2, backlog=9), closed(6, 6, -1)),
            (dict(backlog=9), closed(6, 14, -9)),
            (dict(forge_sword=2, buyer=149), closed(6, 2)),
            (dict(forge_sword=2, buyer=49), closed(6, 0)),
            (dict(forge_sword=2, backlog=9, ahead=4), closed(6, 6, -1, prepaid=4)),
            (dict(forge_sword=2, backlog=3, ahead=3, buyer=0), closed(6, 3, -3, prepaid=3))),
            "forge_iron", "forge_sword", "buyer_sword", "buyer", "forge", "backlog", "ahead")

    def test_captain_gives_up_orders_beyond_four_days_with_what_he_paid_ahead_for_them(self):
        empty = dict(forge_iron=0, forge_sword=2)
        self.check_steps(on(1, 18), (
            (dict(empty, backlog=15), dict(backlog=5)), (dict(empty, backlog=16), dict(backlog=4)),
            (dict(empty, backlog=20), {}), (dict(empty, backlog=18, ahead=9), dict(backlog=2, ahead=-3)),
            (dict(empty, backlog=20, ahead=5), dict(ahead=-5))), "backlog", "ahead")

    def test_days_without_iron_are_counted_up_to_twenty_and_forgotten_one_by_one(self):
        self.check_steps(on(1, 18), (
            ({}, {}), (dict(forge_iron=19), dict(dry=1)), (dict(forge_iron=20), {}), (dict(dry=7), dict(dry=-1)),
            (dict(forge_iron=0, dry=19), dict(dry=1)), (dict(forge_iron=0, dry=20), {})), "dry")

    def test_takings_go_to_the_bank_and_the_other_family_waits_for_a_full_box(self):
        def fetched(coins):
            return changes(vault=-coins, customer=coins, customer_claim=-coins)

        self.check_steps(on(4, 19), (
            (dict(mine=170), dict(mine=-170, vault=170, mine_claim=170)),
            (dict(mine=-50), {}),
            (dict(mine=0, heard=4), fetched(870)),
            (dict(mine=0, heard=4, vault=600), fetched(600)),
            (dict(mine=0, heard=4, customer_claim=100), fetched(100)),
            (dict(mine=0, heard=5), {}),
            (dict(mine=0, heard=4, sword_at=101), {}),
            (dict(mine=0, heard=4, due_day=6), {}),
            (dict(mine=0, heard=4, notice=SHORT), {})))
        self.assertEqual([step(on(4, 19), heard=4, **state)[0].heard for state in (
            {}, dict(notice=SHORT), dict(sword_at=101), dict(due_day=6))], [0, 0, 4, 4])

    def test_evening_spending_returns_to_the_captain_and_spare_swords_wear_out(self):
        idle = dict(town=0, crew=0, forge=0, buyer=0, buyer_sword=0)
        self.check_steps(on(1, 20), (
            (dict(idle, town=600, crew=600, forge=650, buyer=5000), dict(crew=-150, forge=-50, buyer=200)),
            (dict(idle, crew=600, notice=SHORT), dict(crew=-75, town=75)),
            (dict(idle, crew=600, notice=SHORT, fed=3), dict(crew=-18, town=18)),
            (dict(idle, crew=600, notice=SHORT, fed=4), {}),
            (dict(idle, crew=600, out=True, hands=3), dict(crew=-56, town=56)),
            (dict(idle, crew=30, notice=SHORT), dict(crew=-30, town=30)),
            (dict(idle, crew=-30), {}),
            (dict(idle, buyer=99), dict(town=99, buyer=-99)),
            (dict(idle, buyer=500), dict(town=100, buyer=-100)),
            (dict(idle, town=601), dict(town=-1, buyer=1)),
            (dict(idle, buyer_sword=61), dict(buyer_sword=-1, swords_out=1)),
            (dict(idle, coin_in=-30), dict(town=25, coin_in=25)),  # The Jarl's steward sends what upkeep takes at once
            (dict(idle, coin_in=-3), dict(town=3, coin_in=3)),
            (dict(idle, coin_in=30), {})))
        for state, spent in ((dict(crew=600), (100, 50)), (dict(crew=600, notice=SHORT), (0, 75)),
                             (dict(crew=600, out=True), (0, 75))):
            town, _ = step(on(1, 20), **state)
            self.assertEqual((town.inn, town.food), spent)


# --- Who is there

class PeopleTests(unittest.TestCase):
    def who(self, **state):
        town = Branch()
        vars(town).update(state)
        return "".join(str(int(town.present(i))) for i in range(4))

    def test_people_leave_in_a_fixed_order(self):
        """Hands without a name first, then Flavian, Asgrim and Hallbera. Brokk never."""
        self.assertEqual([self.who(hands=n) for n in (4, 3, 2, 1)], ["1111", "1101", "1001", "1000"])
        for dead, present in (([False, True, False, False], ["1011", "1001", "1000"]),
                              ([True, False, False, False], ["0111", "0101", "0001"]),
                              ([False, False, False, True], ["1110", "1100", "1000"])):
            self.assertEqual([self.who(dead=dead, hands=n) for n in (3, 2, 1)], present)
            self.assertEqual(self.who(dead=dead, hands=4), present[0])  # Somebody new has come

    def test_whoever_had_left_takes_the_place_of_a_dead_one(self):
        town = play(ROBBERY, days=0)
        town.advance_to(on(8, 12))
        self.assertEqual([town.day_of(i) for i in range(4)], [1, 2, 3, 2])
        town.kill(ASGRIM)
        self.assertEqual((town.hands, [town.day_of(i) for i in range(4)]), (3, [1, 3, 2, 2]))
        town.kill(HALLBERA)
        self.assertEqual((town.hands, [town.day_of(i) for i in range(4)]), (2, [1, 3, 2, 3]))

    def test_those_who_are_in_town_share_the_crews_purse(self):
        town = Branch(pouch=300, crew=200)
        for town.hands, coins in ((1, [300, 0, 0, 0]), (2, [300, 0, 0, 200]), (3, [300, 100, 0, 100]),
                                  (4, [300, 67, 67, 66])):  # The first one gets the odd coin
            self.assertEqual(town.purses(), coins)
        town.kill(ASGRIM)
        town.outside("crew", -201)  # Somebody has picked more pockets than the books knew of
        self.assertEqual(town.purses(), [300, 0, 0, 0])

    def test_what_each_does_by_day(self):
        for state, does in (
                (dict(hour=on(2, 9)), "0000"),
                (dict(hour=on(1, 7)), "1000"),  # Wages are due
                (dict(hour=on(1, 7), pouch=600), "0000"),
                (dict(hour=on(1, 7), pouch=599), "1000"),
                (dict(hour=on(2, 9), tools=[0, 1, 0, 1]), "0010"),
                (dict(hour=on(2, 9), out=True, hungry=1), "0111"),
                (dict(hour=on(2, 9), out=True, hungry=2, tools=[0, 1, 1, 0]), "0222"),
                (dict(hour=on(2, 9), out=True, hungry=2, gift=True), "0224"),
                (dict(hour=on(2, 9), out=True, hungry=2, gift=True, tools=[0, 1, 1, 0]), "0222"),
                (dict(hour=on(2, 9), out=True, hungry=2, hands=2, gift=True), "0334"),
                (dict(hour=on(2, 9), people=False), "0333")):
            with self.subTest(**state):
                town = Branch()
                vars(town).update(dict(due_day=5 if state["hour"] > 24 else 1), **state)
                self.assertEqual("".join(str(town.day_of(i)) for i in range(4)), does)

    def test_supper_at_the_inn_is_for_those_who_are_paid(self):
        for state, supper in ((dict(), [True] * 4), (dict(crew=20), [True] * 4), (dict(crew=19), [False] * 4),
                              (dict(notice=SHORT), [False] * 4), (dict(out=True), [False] * 4),
                              (dict(hands=2), [True, False, False, True])):
            town = Branch()
            vars(town).update(state)
            self.assertEqual([town.supper(i) for i in range(4)], supper)

    def test_what_the_dead_carried_goes_on(self):
        town = Branch(pouch=200)
        town.kill(BROKK)
        self.assertEqual((town.pouch, town.vault, town.mine_claim, town.hands), (0, 1370 + 200, 2170 + 200, 3))
        self.assertEqual((town.entrust(), town.hand_over(600)), (0, 0))  # Nobody carries or signs any more
        town.advance_to(on(9, 9))  # The vault pays the crew by itself, and each payday brings one new hand
        self.assertEqual((column(town, "paid"), town.hired, town.hands), ([True] * 8, 1, 4))
        before = books(town)
        town.kill(BROKK)
        self.assertEqual(books(town), before)

    def test_a_dead_porter_is_replaced_after_three_days(self):
        town = play((on(1, 11), lambda town: town.kill_porter()), days=6)
        self.assertEqual(column(town, "delivered"), [0, 0, 0, 14, 14, 14])
        self.assertEqual(town.iron_in, -10)  # What he had on him

    def test_a_pickaxe_that_comes_back_stays(self):
        town = play(ROBBERY, days=0)
        town.advance_to(on(5, 11))
        self.assertEqual((town.shelf, town.tools[HALLBERA]), (1, 0))
        town.buy_tool()
        town.tool(HALLBERA, 1)
        town.advance_to(on(10, 0))
        self.assertEqual((town.shelf, town.tools[HALLBERA]), (0, 1))


# --- What strangers can do

class StrangerTests(unittest.TestCase):
    def test_each_action_at_its_limits(self):
        def lifted(coins, **accounts):
            return dict(vault=-coins, coin_in=-coins, **accounts)

        def iron(count, price):
            return dict(forge_iron=count, iron_in=count, forge=-count * price, coin_in=-count * price)

        def swords(count, price, **more):
            return dict(backlog=-count, buyer_sword=count, sword_in=count, buyer=-price * count, coin_in=-price * count,
                        **more)

        late = dict(notice=SHORT)
        for action, amount, state, result, expected in (
                ("take", 400, {}, 400, lifted(400)),
                ("take", 5000, {}, 1370, lifted(1370)),
                ("take", 5, dict(vault=-7), 0, {}),
                ("deposit", 5000, {}, 5000, dict(vault=5000, coin_in=5000, player_claim=5000)),
                ("deposit", 5, dict(wages_sent=600), 5, dict(vault=5, coin_in=5, player_claim=5, wages_sent=-5)),
                ("deposit", 900, dict(wages_sent=600), 900,
                 dict(vault=900, coin_in=900, player_claim=900, wages_sent=-600)),
                ("withdraw", 300, dict(player_claim=900), 300, lifted(300, player_claim=-300)),
                ("withdraw", 5000, dict(player_claim=900), 900, lifted(900, player_claim=-900)),
                ("withdraw", 5000, dict(player_claim=5000, loan=9800), 1370, lifted(1370, player_claim=-1370)),
                ("withdraw", 5, dict(player_claim=900, vault=-7, loan=9000), 0, {}),
                ("withdraw", 5, {}, 0, {}),
                ("withdraw", 5, dict(player_claim=-600), 0, {}),
                ("customer_withdraws", 5000, {}, 1370, dict(vault=-1370, customer=1370, customer_claim=-1370)),
                ("customer_withdraws", 5000, dict(customer_claim=40), 40,
                 dict(vault=-40, customer=40, customer_claim=-40)),
                ("customer_withdraws", 5, dict(vault=-7), 0, {}),
                ("sell_iron", 3, dict(late, forge_iron=0), (3, 51), iron(3, 17)),
                ("sell_iron", 3, dict(forge_iron=0, out=True), (3, 51), iron(3, 17)),
                ("sell_iron", 99, dict(late, forge_iron=0, forge=9999), (40, 680), iron(40, 17)),
                ("sell_iron", 99, dict(late, forge_iron=19, forge=9999), (21, 357), iron(21, 17)),
                ("sell_iron", 99, dict(late, forge_iron=20), (0, 0), {}),
                ("sell_iron", 99, dict(forge_iron=0), (0, 0), {}),  # In good times the mine brings enough
                ("sell_iron", 99, dict(late, forge_iron=0, forge=60, iron_at=600), (2, 50), iron(2, 25)),
                ("deliver_swords", 9, {}, (0, 0), {}),
                ("deliver_swords", 3, dict(backlog=4), (3, 150), swords(3, 50)),
                ("deliver_swords", 9, dict(backlog=4, sword_at=250), (4, 500), swords(4, 125)),
                ("deliver_swords", 9, dict(backlog=4, sword_at=600), (4, 600), swords(4, 150)),
                ("deliver_swords", 9, dict(backlog=4, buyer=149), (2, 100), swords(2, 50)),
                ("deliver_swords", 3, dict(backlog=4, ahead=4), (3, 150), swords(3, 50, ahead=-3)),
                ("hand_over", 200, {}, 200,
                 dict(pouch=200, coin_in=200, player_claim=200, mine_claim=-200, signed=200)),
                ("hand_over", 5000, {}, 600,
                 dict(pouch=600, coin_in=600, player_claim=600, mine_claim=-600, signed=600)),
                ("hand_over", 5000, dict(owed=1050), 1050,
                 dict(pouch=1050, coin_in=1050, player_claim=1050, mine_claim=-1050, signed=1050)),
                ("hand_over", 5000, dict(pouch=450), 150,
                 dict(pouch=150, coin_in=150, player_claim=150, mine_claim=-150, signed=150)),
                ("hand_over", 5, dict(pouch=600), 0, {}),
                ("hand_over", 600, dict(mine_claim=100), 600,
                 dict(pouch=600, coin_in=600, player_claim=600, mine_claim=-100, loan=500, signed=600)),
                ("hand_over", 600, dict(wages_sent=600, player_claim=-600), 600,  # With the clerk's fee
                 dict(pouch=600, coin_in=600, player_claim=630, mine_claim=-630, wages_sent=-600, signed=600)),
                ("hand_over", 300, dict(wages_sent=600, player_claim=-600), 300,
                 dict(pouch=300, coin_in=300, player_claim=300, mine_claim=-300, wages_sent=-300, signed=300)),
                ("hand_over", 600, dict(signed=600), 600, dict(pouch=600, coin_in=600)),  # Stolen back, brought again
                ("hand_over", 600, dict(signed=500), 600,
                 dict(pouch=600, coin_in=600, player_claim=100, mine_claim=-100, signed=100))):
            with self.subTest(action=action, amount=amount, **state):
                town = Branch()
                vars(town).update(state)
                before = books(town)
                self.assertEqual(getattr(town, action)(amount), result)
                self.assertEqual(changes(**{key: value - before[key] for key, value in books(town).items()}), expected)
                self.assertEqual((getattr(town, action)(0)), (0, 0) if type(result) is tuple else 0)

    def test_clerk_hands_out_what_brokk_lacks_to_one_carrier_at_a_time(self):
        for state, due in ((dict(), 600), (dict(pouch=250), 350), (dict(owed=900), 900), (dict(vault=600), 600),
                           (dict(vault=599), 0), (dict(pouch=600), 0), (dict(player_claim=-1), 0),
                           (dict(wages_sent=1), 0), (dict(dead=[True, False, False, False]), 0)):
            with self.subTest(**state):
                town = Branch()
                vars(town).update(state)
                before = books(town)
                self.assertEqual(town.entrust(), due)
                self.assertEqual(changes(**{key: value - before[key] for key, value in books(town).items()}),
                                 changes(vault=-due, coin_in=-due, player_claim=-due, wages_sent=due))
                self.assertEqual(town.entrust(), 0)

    def test_first_visit_never_costs_the_next_wages(self):
        for state, got in ((dict(), 250), (dict(vault=850), 250), (dict(vault=700), 100), (dict(vault=600), 0),
                           (dict(vault=10), 0), (dict(vault=200, pouch=600), 200), (dict(customer=1), 0)):
            with self.subTest(**state):
                town = Branch(**state)
                self.assertEqual((town.first_visit(), town.heard), (got, 9 if got else 0))
                self.assertEqual(town.first_visit(), 0 if got or town.customer else got)
        town = Branch()
        town.notice = SHORT  # The crew waits for its wages, so every coin is for them
        self.assertEqual((town.first_visit(), town.heard), (0, 0))

    def test_player_is_the_last_to_be_paid_when_the_branch_owes_more_than_it_owns(self):
        for stolen, claim, payable in ((1000, 600, 600), (1001, 600, 599), (1370, 600, 230), (1370, 370, 0)):
            town = Branch()
            town.take(stolen)
            town.deposit(claim)
            with self.subTest(stolen=stolen, claim=claim):
                self.assertEqual((town.payable, town.withdraw(ALL), town.player_claim),
                                 (payable, payable, claim - payable))
                town.outside("vault", stolen - 1000)  # Coin that comes back frees the rest
                self.assertEqual(town.withdraw(ALL), claim - payable)

    def test_deposit_that_saves_the_town_comes_back_in_full(self):
        """The branch first owes more than it owns. After five weeks the mine's profit has made up for that."""
        for amount, day in ((1100, 1), (1040, 4), (700, 10)):
            town = play(ROBBERY, (on(day, 7), lambda town: town.deposit(amount)), days=35)
            back = 0
            for _ in range(4):  # As much as lies in the box on each day of a block
                town.advance_to(town.hour + 24)
                back += town.withdraw(ALL)
            self.assertEqual(back, amount)

    def test_the_same_coin_is_not_credited_again_and_again(self):
        """Paid in and stolen back ten times, it frees the branch's own 1,000 at once and the rest no faster than the
        mine earns a profit. What Brokk has signed for, and lost again, he does not sign for twice."""
        town, paid = Branch(), 0
        town.advance_to(20)
        for _ in range(10):
            town.deposit(1000)
            town.take(1000)
        self.assertEqual((town.coin_in, town.player_claim, town.equity), (0, 10000, -9000))
        for day in range(1, 300):
            town.advance_to(on(day, 12) + 24)
            paid += town.withdraw(ALL)
            self.assertLessEqual(paid, 1000 + 20 * day)
        self.assertGreater(paid, 3000)
        town = Branch()
        for _ in range(10):
            self.assertEqual((town.hand_over(600), town.take(600, "pouch")), (600, 600))
        self.assertEqual((town.player_claim, town.coin_in), (600, 0))

    def test_rack_sells_at_the_price_of_the_day(self):
        for percent, price in ((100, 60), (125, 75), (507, 304)):
            town = Branch(sword_at=percent, forge_sword=1)
            self.assertEqual((town.buy_sword(), town.forge_sword, town.sword_in), (price, 0, -1))
            self.assertEqual((town.forge, town.coin_in), (600 + price, price))
            sold_out = books(town)
            self.assertEqual((town.buy_sword(), books(town)), (0, sold_out))
        town = Branch(sword_at=507)
        self.assertEqual((town.buy_sword(388), town.forge), (388, 988))  # In the smith's ordinary window
        for claim in (75, 100):
            town = Branch(player_claim=claim, sword_at=125, forge_sword=1)
            self.assertEqual((town.buy_on_account(), town.player_claim, town.vault, town.forge),
                             (75, claim - 75, 1295, 675))
            self.assertEqual((town.forge_sword, town.sword_in, town.coin_in), (0, -1, 0))
        for refused in (dict(player_claim=74), dict(player_claim=900, forge_sword=0),
                        dict(player_claim=900, vault=74, loan=9000), dict(player_claim=74 + 1000, loan=3800)):
            town = Branch(**{"sword_at": 125, **refused})
            before = books(town)
            self.assertEqual((town.buy_on_account(), books(town)), (0, before))

    def test_whoever_brings_every_late_sword_sells_thirty_six(self):
        town, sold = Branch(), []
        town.take(ALL)
        for day in range(1, 40):
            town.advance_to(on(day, 21))
            sold.append(town.deliver_swords(20))
        self.assertEqual([sum(row) for row in zip(*sold)], [36, 5400])
        self.assertGreater(town.buyer, 1000)

    def test_physical_changes_are_counted_without_a_claim(self):
        for holding, counter in (("vault", "coin_in"), ("mine", "coin_in"), ("pouch", "coin_in"), ("crew", "coin_in"),
                                 ("town", "coin_in"), ("mine_iron", "iron_in"), ("pack", "iron_in"),
                                 ("forge_iron", "iron_in"), ("forge_sword", "sword_in"), ("meals", None)):
            for change in (-2, 7):
                town = Branch(mine=150, pouch=20, pack=3, meals=4)
                before = books(town)
                town.outside(holding, change)
                before[holding] += change
                if counter:
                    before[counter] = change
                self.assertEqual(books(town.check()), before)

    def test_bad_input_changes_nothing(self):
        town = play(ROBBERY, days=3)
        before = books(town), len(town.rows)
        for action in ("take", "deposit", "withdraw", "customer_withdraws", "sell_iron", "deliver_swords", "hand_over",
                       "buy_sword"):
            for amount in (-1, 1.0, True, "5"):
                with self.subTest(action=action, amount=amount), self.assertRaises(ValueError):
                    getattr(town, action)(amount)
        for holding, change in (("buyer", 5), ("customer", 5), ("vault", 1.0), ("vault", True)):
            with self.subTest(holding=holding, change=change), self.assertRaises(ValueError):
                town.outside(holding, change)
        self.assertEqual((books(town), len(town.rows)), before)
        for opening in (dict(gold=5), dict(vault=1.0), dict(vault=True)):
            with self.subTest(**opening), self.assertRaises(ValueError):
                Branch(**opening)

    def test_check_finds_coin_and_goods_that_came_from_nowhere(self):
        for holding in ("vault", "crew", "pouch", "forge_iron", "pack", "buyer_sword", "picks_out"):
            for change in (-1, 1):
                town = Branch(pouch=5, pack=5, picks_out=5)
                setattr(town, holding, getattr(town, holding) + change)
                with self.subTest(holding=holding, change=change), self.assertRaises(ValueError):
                    town.check()
        for opening in (dict(vault=-1), dict(meals=-1), dict(player_claim=-1801)):
            with self.subTest(**opening), self.assertRaises(ValueError):
                Branch(**opening).check()
        Branch(player_claim=-1800).check()


# --- Years of strangers

HABITS = (take(ALL), take(400), take(ALL, "mine"), take(ALL, "mine_iron"), take(ALL, "forge_iron"),
          take(5, "forge_sword"), take(ALL, "pack"), take(90, "crew"), pickpocket,
          lambda town: town.deliver_swords(20), lambda town: town.sell_iron(40), lambda town: town.buy_sword(),
          lambda town: town.hand_over(town.entrust()), lambda town: town.entrust(), lambda town: town.hand_over(200),
          lambda town: town.deposit(500), lambda town: town.withdraw(ALL), lambda town: town.first_visit(),
          lambda town: town.outside("meals", 4), lambda town: town.outside("crew", 75),
          lambda town: (town.buy_tool(), town.tool(HALLBERA, 1)))


class YearsTests(unittest.TestCase):
    def well(self, town, days):
        """Leave the town alone. Is it as on a quiet day afterwards?"""
        town.advance_to((town.hour // 24 + days) * 24)
        town.check()
        return (town.sword_at == 100 and town.hands == town.members
                and all(row["paid"] and not row["out"] for row in town.rows[-8:]))

    def test_one_evening_of_pickpocketing_does_not_end_the_mine(self):
        for hour in (9, 13, 21, 30):  # From the payday's morning to the next one
            town = play((hour, pickpocket), days=0)
            self.assertTrue(self.well(town, 60), f"taken at hour {hour}")

    def test_honest_iron_does_not_ruin_the_town(self):
        """An ingot that somebody sells to a smith in need is one that he does not buy from the mine."""
        for first in (5, 6):  # On odd days and on even ones
            for every, load in ((1, 10), (1, 40), (2, 20)):
                town = play(ROBBERY, *daily(first, 100, 13, lambda town: town.sell_iron(load), every), days=100)
                self.assertTrue(self.well(town, 60), f"{load} ingots every {every} days from day {first}")

    def test_nobody_sells_the_smith_his_own_iron_in_good_times(self):
        town, earned = Branch(), 0
        for day in range(1, 31):
            town.advance_to(on(day, 21))
            for _ in range(5):
                stolen = town.take(ALL, "forge_iron")
                sold, coins = town.sell_iron(stolen)
                town.outside("forge_iron", stolen - sold)
                earned += coins
        self.assertEqual(earned, 0)

    def test_eight_robberies_in_a_year(self):
        town = play(*daily(1, 360, 0, take(ALL), 48), days=360)
        self.assertTrue(self.well(town, 100))

    def test_every_town_comes_back_from_a_year_of_habits(self):
        """Forty towns, each with a few habits of thieves, traders and helpers. Some of them kill."""
        for seed in range(40):
            rng, town, plan = random.Random(seed), Branch(), {}
            habits = rng.sample(HABITS, 4)
            if seed % 5 == 0:
                habits += [lambda town: town.kill(rng.randrange(4)),
                           lambda town: town.porter_back or town.kill_porter()]
            for act in habits:
                every, hour = rng.choice((1, 3, 7, 14, 30, 48)), rng.randrange(24)
                for day in range(rng.randrange(every), 365, every):
                    plan.setdefault(24 * day + hour, []).append(act)
            for hour in sorted(plan):
                town.advance_to(hour)
                for act in plan[hour]:
                    act(town)
                    town.check()
            left = sum(getattr(town, key) for key in COIN)
            self.assertLessEqual(left, town.coin + max(0, town.coin_in), seed)  # The steward never sends too much
            self.assertTrue(self.well(town, 200), f"seed {seed}: {left} coins left")

    def test_books_below_zero_never_pay_out_and_are_repaid_by_income(self):
        """A count can find less than the books say, for example coin lifted during a payroll."""
        for holding, missing in dict(vault=1500, mine=500, crew=600, pouch=200, mine_iron=30, forge_iron=40,
                                     forge_sword=8, pack=9).items():
            for hour in range(480, 576, 7):
                with self.subTest(holding=holding, hour=hour):
                    town = Branch()
                    town.advance_to(hour)
                    town.outside(holding, -getattr(town, holding) - missing)
                    with self.assertRaises(ValueError):
                        town.check()
                    while town.hour < hour + 24 * 60:
                        before, total = books(town), (town.coin, town.iron)
                        town.advance_to(town.hour + 1)
                        lower = [key for key in (*COIN, "mine_iron", "forge_iron", "forge_sword")
                                 if before[key] < 0 and getattr(town, key) < before[key]]
                        self.assertEqual(lower, [], town.hour)
                        self.assertEqual((town.coin, town.iron), total)
                    if holding != "pouch":  # Only Brokk himself can make up for what is missing from his pocket
                        town.check()
                    self.assertTrue(all(column(town, "paid")[-20:]))


# --- A town of the first release goes on

class AdoptTests(unittest.TestCase):
    def old(self, hour, *acts):
        """A town under the old rules. Each act is (hour, what somebody does)."""
        town = branch_one.Branch()
        for when, act in acts:
            town.advance_to(when)
            act(town)
        town.advance_to(hour)
        return town.check()

    def test_a_quiet_town_notices_nothing_whatever_the_hour(self):
        for hour in range(24 * 5):
            old = self.old(hour)
            coin = sum(getattr(old, key) for key in branch_one.COIN)
            town = adopt(old)
            self.assertEqual(sum(getattr(town, key) for key in COIN), coin)
            self.assertEqual((town.hour, town.crew, town.forge), (hour, old.crew + 279, old.forge + 200))
            self.assertEqual((town.mine_iron + town.pack, town.forge_iron, town.forge_sword),
                             (old.mine_iron + 20, old.forge_iron + 10, old.forge_sword + 8))
            town.check().advance_to(24 * 100)
            self.assertEqual({(row["paid"], row["sword_at"], row["out"], row["backlog"]) for row in town.check().rows},
                             {(True, 100, False, 0)}, hour)

    def test_wages_are_counted_from_the_last_payday(self):
        for hour, owed, due in ((0, 600, 1), (7, 600, 1), (8, 150, 5), (31, 150, 5), (32, 300, 5), (95, 600, 5),
                                (96 + 7, 600, 5), (96 + 8, 150, 9)):
            town = adopt(self.old(hour))
            self.assertEqual((town.owed, town.due_day), (owed, due), hour)
        late = self.old(on(4, 9), (0, lambda town: town.take(800)), (on(3, 12), lambda town: town.deposit(600)))
        self.assertEqual((late.paid_day, adopt(late).owed, adopt(late).due_day), (4, 150, 5))

    def test_trouble_stays_trouble(self):
        old = self.old(on(3, 12), (0, lambda town: town.take(800)))
        town = adopt(old)
        self.assertEqual((town.notice, town.short, town.strike_first, town.strike_lost), (SHORT, 30, 1, 3))
        for key in ("mine_iron", "forge_iron", "forge_sword"):
            self.assertEqual(getattr(town, key), getattr(old, key))
        town.advance_to(on(4, 9))
        self.assertEqual((town.notice, town.strike_first, town.strike_lost), (SHORT, 1, 4))
        self.assertGreater(town.sword_at, 100)
        town.advance_to(on(100, 0))
        self.assertEqual((town.sword_at, town.notice), (100, PAID))

    def test_only_a_quiet_town_has_dug_more(self):
        for state, more in ((dict(), True), (dict(forge_iron=14), True), (dict(forge_iron=13), False),
                            (dict(backlog=1), False), (dict(notice=branch_one.VAULT_SHORT), False)):
            with self.subTest(**state):
                old = self.old(24 * 9)
                vars(old).update(state)
                town = adopt(old)
                self.assertEqual((town.ore_in > old.ore_in, town.forge_sword > old.forge_sword), (more, more))

    def test_a_bought_sword_is_no_trouble(self):
        """The smith makes another one, and until noon a few ingots are missing. A sword is then as dear as it would be
        for the same purchase under the rules of today, and not for longer than some days."""
        for swords in (1, 2):
            for bought in (8, 13, 17, 19, 21):
                for later in range(48):
                    old = self.old(24 * 5 + bought + later, *[(24 * 5 + bought, branch_one.Branch.buy_sword)] * swords)
                    town = adopt(old)
                    town.advance_to(24 * 40)
                    self.assertLessEqual(max(row["sword_at"] for row in town.rows), 125, (swords, bought, later))
                    self.assertLess(sum(row["sword_at"] > 100 for row in town.rows), 9, (swords, bought, later))

    def test_savings_come_out_of_the_captains_purse(self):
        for buyer, crew, forge in ((479, 279, 200), (300, 279, 21), (279, 279, 0), (100, 100, 0), (0, 0, 0)):
            old = branch_one.Branch(buyer=buyer)
            town = adopt(old)
            self.assertEqual((town.crew, town.forge - old.forge, town.buyer), (crew, forge, buyer - crew - forge))

    def test_accounts_and_every_other_balance_are_kept(self):
        for seed in range(60):
            rng, old = random.Random(seed), branch_one.Branch()
            for hour in sorted(rng.sample(range(24 * 60), 8)):
                old.advance_to(hour)
                act = rng.choice(("take", "deposit", "withdraw", "sell_iron", "deliver_swords"))
                getattr(old, act)(rng.choice((5, 90, 900)))
            old.advance_to(rng.randrange(old.hour, 24 * 62))
            town = adopt(old)
            for key in ("vault", "mine", "customer", "loan", "mine_claim", "customer_claim", "player_claim", "advance",
                        "ahead", "backlog", "paid_day", "coin_in", "iron_in", "sword_in"):
                self.assertEqual(getattr(town, key), getattr(old, key), key)
            town.check().advance_to(old.hour + 24 * 200)
            town.check()
            self.assertEqual((town.sword_at, town.notice, town.hands), (100, PAID, 4), f"seed {seed}")


class ReportTests(unittest.TestCase):
    def test_report_shows_the_town_day_by_day(self):
        out = io.StringIO()
        with patch("sys.argv", ["branch.py", "870", "1370", "--days", "16"]), redirect_stdout(out):
            runpy.run_module("branch", run_name="__main__")
        text = out.getvalue()
        self.assertEqual(re.findall(r"Synthetic\. (\d+) coins", text), ["870", "1370"])
        self.assertEqual(re.findall(r"top (\d+), on (\d+), normal (\d+)", text),
                         [("220", "8", "26"), ("507", "16", "54")])
        prices = [line.split()[2:] for line in text.splitlines() if line.startswith("  sword %")]
        self.assertEqual(prices[1], "100 100 100 100 125 156 190 220 260 320 370 405 440 475 497 507".split())
        self.assertLess(max(map(len, text.splitlines())), 121)


if __name__ == "__main__":
    unittest.main()
