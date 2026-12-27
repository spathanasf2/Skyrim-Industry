"""The rules of the fabric: 240 homes in ten towns. fabric/core.py holds them, and the compiled script has to live the very same life."""
import ast
import random
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT / "fabric"
sys.path[:0] = [str(HERE), str(ROOT)]
import build_script  # noqa: E402
import model as m  # noqa: E402
import same  # noqa: E402
import start_values  # noqa: E402
from tests.test_integration_compile import creation_kit  # noqa: E402



def random_deed(w, r):
    town, good = r.choice(m.NAMES), r.choice(m.WARES)
    return r.choice((
        ("steal", dict(town=town, holder=r.choice(w.holders(town)), coin=r.randrange(1, 2500))), ("steal", dict(town=town, good=good, count=r.randrange(1, 60))),
        ("give", dict(town=town, coin=r.randrange(1, 900))), ("buy", dict(town=town, good=good, count=r.randrange(1, 300))), ("sell", dict(town=town, good=good, count=r.randrange(1, 40))),
        ("haul", {"good": good, "count": r.randrange(1, 200), "from": town, "to": r.choice(m.NAMES)}), ("work_up", dict(town=town, good=r.choice(("ale", "tools", "cloth", "fine")), count=r.randrange(1, 20))),
        ("deposit", dict(town=town, coin=r.randrange(1, 3000))), ("withdraw", dict(town=town, coin=r.randrange(1, 3000))), ("lend", dict(town=town, coin=r.randrange(50, 900))),
        ("found", dict(town=town, kind=r.choice(m.TRADES[3:9]), coin=r.randrange(100, 1500))), ("buy_place", dict(town=town, kind=r.choice(m.TRADES[:5]), coin=9000)), ("work", dict(town=town, kind="farm", days=5)),
        ("guard", dict(town=town, holder="market", days=9)), ("guard", dict(town=town, road=True, days=9)), ("close_road", {"from": town, "to": r.choice(m.NAMES)}), ("open_road", {"from": town, "to": r.choice(m.NAMES)})))


def rule(name):
    """One rule as a tree of its program."""
    return next(n for n in ast.walk(ast.parse((HERE / "core.py").read_text(encoding="utf-8"))) if isinstance(n, ast.FunctionDef) and n.name == name)


def named(tree):
    return {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)} | {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}


def guests(w, town=0):
    return w.sign[town * m.SIGNS + 5]


def eve(seed, past=2):
    """Whiterun on an evening after which most hands of the town have their payday, found by what the masters have chosen."""
    w = m.World(seed, past=past)

    def due(k):
        return sum(w.hands[f] for f in range(m.GROUND0, m.PLACES) if 0 <= w.kind[f] < m.KEEP and w.home[f] == 0 and w.payon[f] == w.days + k)
    for _ in range(28):
        if due(1) * 2 >= sum(map(due, range(1, 9))) > 0:
            break
        w.day()
    return w


def line(w, f, wrong=1):
    """A payday in the street: on the afternoon before the evening everybody whom farm f owes gets their coin in the hand. Returns {home: coins}."""
    got = {}
    for i in range(m.P0, m.LAST):
        if w.boss[i] == f:
            got[i] = w.handed(i, w.pay_due(i))
            w.early[i] *= wrong
    return got


class Fabric(unittest.TestCase):
    # --- A full purse leads to the inn, whatever its source

    def test_a_gold_rain_in_midweek_fills_the_inn_like_a_payday_and_no_pay_leaves_it_empty(self):
        """The acceptance test of the owner. 60 coins for every home of Whiterun, three days after payday."""
        usual, rain, dry, quiet = [], [], [], []
        for seed in range(9300, 9312):
            a = eve(seed)
            b, c = a.copy(), a.copy()
            for f in range(m.TOWNS, m.PLACES):  # Tonight every till and every master's purse in town is empty
                if c.kind[f] >= 0 and c.home[f] == 0:
                    c.coin[f] = c.saved[f] = c.laid[f] = 0
                    if c.owner[f] >= m.P0:
                        c.coin[c.owner[f]] = 0
            for d in range(5):
                if d == 3:
                    for i in range(m.P0, m.LAST):
                        b.coin[i] += 60 * (b.town[i] == 0)
                for w in (a, b, c):
                    w.day()
                if d == 0:
                    usual.append(guests(a)), dry.append(guests(c))
                elif d == 3:
                    rain.append(guests(b)), quiet.append(guests(a))
                elif d == 4:
                    rain[-1] = max(rain[-1], guests(b))
        self.assertGreater(sum(usual), 10 * len(usual))
        self.assertGreaterEqual(2 * sum(rain), sum(usual))
        self.assertLess(3 * sum(dry), sum(usual))
        self.assertLess(3 * sum(quiet), sum(usual))  # Evenings thin out because purses do

    def test_the_land_with_which_every_game_begins_shows_it_as_well(self):
        """If this fails after a change of the rules: python -B fabric/start_values.py weeks 102 3, and see there how to choose another land."""
        filled, lines = start_values.weeks(lucks=3, days=42)
        self.assertGreater(min(filled.values()), 80, filled)
        for farm in (17, 18):  # Pelagia and Chillfurrow, where the street shows the line
            self.assertGreater(sorted(lines[farm])[len(lines[farm]) // 4], 3, lines)

    def test_no_line_of_the_rules_speaks_of_payday_as_a_time_for_fun(self):
        """Whoever decides about the evening and about wishes sees a purse, never wages, masters or a day of the week."""
        for name in ("evening", "wishes", "pick", "enjoy", "inns", "rest_at", "asks", "carter"):
            with self.subTest(name):
                self.assertEqual(named(rule(name)) & {"payon", "laid", "late", "due", "early", "wage", "pays", "got", "seen"}, set())
        self.assertFalse(hasattr(m, "PAYS"))  # No table of weekdays

    def test_the_masters_of_a_town_find_a_common_payday_by_themselves(self):
        together = apart = 0
        for seed in range(6):
            for past, row in ((0, 0), (2, 1)):
                w, days = m.World(seed, past=past), [0] * 7
                for f in range(m.GROUND0, m.PLACES):
                    if 0 <= w.kind[f] < m.KEEP and w.home[f] == 0:
                        days[w.payon[f] % 7] += w.hands[f]
                together, apart = together + row * max(days) * 100 // sum(days), apart + (1 - row) * max(days) * 100 // sum(days)
        self.assertGreater(together / 6, 75)
        self.assertLess(apart / 6, 60)

    def test_the_street_can_read_who_sits_at_the_inn_and_with_how_much(self):
        w = m.World(61)
        for _ in range(60):
            w.day()
            for t in range(m.TOWNS):
                row = [w.tonight[i] for i in range(m.P0, m.LAST) if w.town[i] == t]
                self.assertEqual(sum(n > 0 for n in row), guests(w, t))
            self.assertGreaterEqual(min(w.tonight), 0)
            self.assertLess(max(w.tonight), 200)

    # --- Pay in person

    def test_whoever_was_paid_in_the_street_is_not_paid_again_by_the_books(self):
        class Counting(m.World):
            def wages(self, i, f, *how):
                had = self.coin[i]
                got = m.World.wages(self, i, f, *how)
                self.told_[i] = got, self.coin[i] - had
                return got

        def paid(wrong):
            """How many hands of a farm have another number of coins or another opinion of their pay after such a payday than after one that nobody saw."""
            others = seen = 0
            for seed in (3, 4, 5):
                w = eve(seed)
                w.__class__, w.told_ = Counting, {}
                f = max((f for f in range(m.GROUND0, m.FREE) if w.kind[f] == m.FARM and w.payon[f] == w.days + 1), key=lambda f: w.laid[f])
                a, b = w.copy(), w.copy()
                a.__class__ = b.__class__ = Counting
                a.told_, b.told_ = {}, {}
                got = line(b, f, wrong)
                self.assertEqual({i: a.pay_due(i) for i in got}, got)
                a.day(), b.day()
                a.check(), b.check()
                for i, n in got.items():
                    seen += n
                    others += (n + b.told_[i][1], b.told_[i][0]) != (a.told_[i][1], a.told_[i][0])
                self.assertEqual((max(b.early), max(b.given)), (0, 0))
                self.assertLess(abs(a.coin[f] - b.coin[f]) * 4, sum(got.values()))  # Nor has the master, but for what others bought in his barn
            self.assertGreater(seen, 200)
            return others
        self.assertEqual(paid(1), 0)
        self.assertGreater(paid(0), 20)  # The planted fault: the books forget what the street has paid

    def test_a_robbed_bag_leaves_the_hands_unpaid_and_a_new_one_pays_them(self):
        w = eve(7)
        f = max((f for f in range(m.GROUND0, m.FREE) if w.kind[f] == m.FARM and w.home[f] == 0), key=lambda f: w.laid[f] * (w.payon[f] == w.days + 1))
        bag, hands = w.laid[f], [i for i in range(m.P0, m.LAST) if w.boss[i] == f]
        self.assertGreater(bag, 60)
        owed = {i: w.pay_due(i) for i in hands}
        before = w.coin[f]
        robbed = w.copy()
        self.assertEqual(robbed.snatch(f, bag), bag)  # A whole bag, however much a robber's sack holds
        self.assertEqual((robbed.laid[f], robbed.coin[f], robbed.coin[m.STRANGER]), (0, before - bag, bag))
        self.assertEqual([robbed.handed(i, 5) for i in hands], [0] * len(hands))  # Nothing is left to hand out
        helped = robbed.copy()
        self.assertEqual(helped.refill(f, bag), bag)
        self.assertEqual(helped.laid[f], bag)
        for v in (w, robbed, helped):
            v.coin[m.STRANGER] = 0
            v.day()
            v.check()
        self.assertEqual([v.gave[f] for v in (w, robbed, helped)], [2, 0, 2])
        self.assertGreater(sum(w.tonight[i] for i in hands), 2 * sum(robbed.tonight[i] for i in hands))
        self.assertGreater(sum(owed.values()), 60)

    # --- Counters, gold on the ground, beds

    def test_what_the_player_buys_and_sells_in_the_street_is_in_the_books_to_the_last_coin(self):
        w, r = m.World(62), random.Random(62)
        total = lambda: sum(w.coin) + sum(w.pot) + sum(w.lies) - w.sea
        for day in range(120):
            t, g, n, c = r.randrange(10), r.choice((m.FOOD, m.ALE, m.ORE)), r.randrange(1, 30), r.randrange(1, 200)
            w.coin[m.STRANGER] = 500
            before, shelf = total(), sum(w.stock) + sum(w.in1)
            if day % 2:
                got = w.bought(t, g, n, c)
                self.assertEqual(w.coin[m.STRANGER], 500 - c)
                self.assertEqual(shelf - sum(w.stock) - sum(w.in1), got)
            else:
                got = w.sold(t, g, n, c)
                self.assertEqual(w.coin[m.STRANGER], 500 + got)
                self.assertIn(sum(w.stock) + sum(w.in1) - shelf, (0, n))
                self.assertLessEqual(got, c)
            self.assertEqual(total(), before)
            w.coin[m.STRANGER] = 0
            w.day()
            w.check()

    def test_coin_on_the_ground_is_found_and_none_of_it_is_lost(self):
        w = m.World(63)
        w.coin[m.STRANGER] = 1_020_000
        self.assertEqual((w.drop(0, 1_000_000), w.drop(m.WIDE, 20_000), w.pick_up(0, 400), w.drop(4, 9999)), (1_000_000, 20_000, 400, 400))
        total, poor = sum(w.coin) + sum(w.pot) + sum(w.lies) - w.sea, sorted((i for i in range(m.P0, m.LAST) if w.town[i] == 0), key=lambda i: w.coin[i])
        poor = poor[:len(poor) // 3]
        w.day()
        w.check()
        self.assertEqual((sum(w.coin) + sum(w.pot) + sum(w.lies) - w.sea, w.lies[0]), (total, 0))
        self.assertGreater(sum(w.coin[i] for i in poor), 200_000)  # Whoever is poor has time
        self.assertGreater(guests(w), 20)

    def test_a_bed_costs_more_the_fewer_are_left_and_the_last_guest_sells_theirs(self):
        w = m.World(64)
        while w.host[0] < 0 or w.slept[0] >= w.beds[0]:
            w.day()
        w.coin[m.STRANGER], asked = 100_000, []
        while w.asks(0) > 0:
            asked.append(w.asks(0))
            self.assertEqual(w.last_bed(0), 0)
            self.assertEqual(w.room_for(0, asked[-1] - 1), 0)  # Not for less
            self.assertEqual(w.room_for(0, asked[-1]), asked[-1])
        self.assertEqual(asked, sorted(asked))
        self.assertEqual((w.slept[0], w.room_for(0, 10 ** 6)), (w.beds[0], 0))  # They would buy it from themselves
        w.sleeper[0] = m.P0
        had, price = w.coin[m.P0], w.last_bed(0)
        self.assertGreater(price, asked[-1])
        self.assertEqual((w.room_for(0, price), w.coin[m.P0] - had, w.slept[0]), (price, price, w.beds[0]))

    # --- Credit, boxes and robbers who plan

    def test_a_careful_debtor_pays_all_he_can_and_a_careless_one_only_the_interest(self):
        w = m.World(66)
        for i in range(m.P0, m.LAST):
            w.debt[i], w.cost_[i], w.lender[i], w.missed[i], w.coin[i] = 40, 200, m.P0 + (i - m.P0 + 8) % 240, 0, 100
            w.repay(i, 30)
            self.assertEqual(w.debt[i], 0 if w.care(i) > 5 else 40 if w.care(i) < 3 else 40 - 34, w.care(i))
            w.debt[i], w.lender[i] = 0, -1
        careless = [i for i in range(m.P0, m.LAST) if w.care(i) < 3]
        self.assertEqual(len(careless) * 4, m.FOLKS)
        self.assertEqual({w.race[i] for i in careless}, {w.race[i] for i in range(m.P0, m.LAST)})  # The nature of a home, never of a people

    def test_strongrooms_live_for_months_and_not_for_weeks(self):
        """Before they looked at what they own they closed 88 times in 10,000 days."""
        days = closed = 0
        for seed in range(900, 905):
            w, there = m.World(seed), set()
            for _ in range(600):
                w.day()
                now = {(f, w.owner[f]) for f in range(m.FREE, m.PLACES) if w.kind[f] == m.KEEP}
                days, closed, there = days + len(now), closed + sum(w.kind[f] != m.KEEP for f, _ in there - now), now
        self.assertGreater(days, 5000)
        self.assertLess(closed * 10000 / days, 50)

    def test_a_fortune_in_sight_is_carried_off_by_several_who_planned_it(self):
        def lost(**options):
            most = 0
            for seed in range(70, 76):
                w = m.World(seed, past=1, **options)
                for _ in range(60):
                    w.day()
                rich = next(i for i in range(m.P0, m.LAST) if w.town[i] == 4)
                w.coin[rich] += 30000
                for _ in range(250):
                    w.day()
                    if w.when[rich] == w.days and w.what[rich] == m.ROBBED:
                        most = max(most, w.much[rich])
                w.check()
            return most
        self.assertGreater(lost(), 2000)

    # --- Old saves

    def test_every_new_row_is_filled_when_an_older_save_goes_on(self):
        """A save keeps the rows that it knows and gets every other from the plugin: the numbers of other people."""
        script = build_script.Script()
        script.text()
        fresh = set(script.rows) - same.KNOWN
        self.assertLessEqual({"payon", "floor", "tonight", "lies", "given"}, fresh)
        said = {ast.unparse(n.value)[5:] for x in ast.walk(rule("renew")) if isinstance(x, ast.Assign) for n in x.targets if isinstance(n, ast.Subscript)}
        self.assertEqual(fresh - said, set(), "renew() has to set these")
        self.assertEqual(same.KNOWN - set(script.rows), set())  # And no row that a save knows has gone
        for parts in (0, 9, 30, 90):  # Also in the middle of a day
            w = m.World(65)
            total = sum(w.coin) + sum(w.pot) - w.sea
            same.older(w, parts, script.rows)
            w.renew()
            while w.part():
                pass
            for _ in range(28):
                w.day()
            w.check()
            self.assertEqual(sum(w.coin) + sum(w.pot) + sum(w.lies) - w.sea, total)
            self.assertEqual([i for i in range(m.P0, m.LAST) if w.seen[i] < w.days - 18 and w.away[i] <= w.days], [])  # A payday may be late, or missed on the road
            self.assertGreater(max(w.inn[:7]), 8)  # And payday goes on

    def test_no_hand_runs_away_unpaid_when_an_older_save_goes_on(self):
        """On the evening before a payday its master counts out the coin. In an older save nobody has. On each day of the week that was the pay of
        another town, and the hands of whole farms were gone after the first evening."""
        script = build_script.Script()
        script.text()
        w, before, after = m.World(66), [], []
        for parts in (0, 40, 999, 999, 999, 999, 999, 999, 999):  # At the beginning of a day, in the middle, and between two evenings
            old = w.copy()
            same.older(old, parts, script.rows)
            before.append(sum(old.hands[m.GROUND0:]))
            old.renew()
            while old.part():
                pass
            old.day()
            after.append(sum(old.hands[m.GROUND0:]))
            w.day()
        for one, other in zip(before, after):
            self.assertGreater(other, one - 8, (before, after))

    def test_every_coin_every_piece_and_every_claim_adds_up_whatever_the_visitor_does(self):
        for seed in (11, 12, 13):
            w, r = m.World(seed, past=0), random.Random(seed)
            total = w.state()["coin"] - w.state()["minted"]
            for day in range(500):
                if day > 60 and day % 3 == 0:
                    deed, how = random_deed(w, r)
                    w.do(deed, **how)
                w.day()
                if day % 5 == 0:
                    w.check()
                    s = w.state()
                    self.assertEqual(s["coin"] - s["minted"], total, (seed, day))

    def test_the_same_seed_and_deeds_give_the_same_world_and_a_copy_goes_its_own_way(self):
        def life():
            w, r = m.World(4, past=0), random.Random(4)
            for day in range(250):
                if day % 9 == 8:
                    deed, how = random_deed(w, r)
                    w.do(deed, **how)
                w.day()
            return w
        a, b = life(), life()
        self.assertEqual(a.state(), b.state())
        c = a.copy()
        c.do("steal", town="Rift", holder="people", coin=900)
        for _ in range(60):
            a.day(), b.day(), c.day()
        self.assertEqual(a.state(), b.state())
        self.assertNotEqual(a.state(), c.state())

    def test_no_rule_names_a_town_a_people_a_day_or_the_visitor(self):
        text = (HERE / "core.py").read_text(encoding="utf-8")
        rules, hands = text.split("    # --- The visitor's hands")
        code = re.sub(r'"""[\s\S]*?"""|#.*', "", rules)
        for name in (*m.NAMES, *m.PEOPLES, *m.FAITHS):
            self.assertNotIn(name, code)
        lines = [line.strip() for line in code.splitlines() if "STRANGER" in line]
        self.assertEqual([x for x in lines if not re.match(r"if f < 0 or f >= PLACES or i != STRANGER|if self.town\[i\] == t and i != STRANGER|self.pay\(f, STRANGER, self.coin\[f\]\)", x)], [])  # A few free numbers, he does not go to work by himself, and his stall pays him
        self.assertEqual(re.findall(r"self\.days (?:==|>|>=|<|<=) \d+", code), [])

    def test_the_mod_is_built_from_the_script_that_the_rules_say(self):
        """If this fails after a change of core.py, land.py or model.py: python -B fabric/build_script.py ship"""
        self.assertEqual(build_script.SHIPPED.read_text(encoding="ascii"), build_script.Script().text())

    def test_strongrooms_guards_and_insurance_need_the_weight_of_coin(self):
        def seen(**options):
            out = [0, 0, 0]
            for seed in (21, 22):
                w = m.World(seed, **options)
                for day in range(900):
                    w.day()
                    if day % 7 == 0:
                        for t in w.state()["towns"].values():
                            s = t["services"]
                            out = [a + b for a, b in zip(out, (s["keeping"], t["work"]["guards"], s["insuring"]))]
            return out
        self.assertEqual(seen(weight=0), [0, 0, 0])
        rooms, guards, _ = seen()
        self.assertGreater(rooms, 50)
        self.assertGreater(guards, 50)

    def test_ten_years_alive_in_waves(self):
        for seed in (31, 32):
            w, food, people, homes = m.World(seed), [], [], []
            for day in range(3650):
                w.day()
                if day % 30 == 0:
                    t = w.state()["towns"]
                    food.append(t["Rift"]["prices"]["food"])
                    people.append(t["Pale"]["people"])
                    homes.append(sum(t[n]["people"] for n in ("Whiterun", "Reach")))
                    self.assertLess(sum(x["hungry"] for x in t.values()), 216)
            self.assertGreater(max(food), 2 * sorted(food)[len(food) // 2])
            self.assertGreater(max(people) - min(people) + max(homes) - min(homes), 8)
            self.assertGreater(len(set(food[-40:])), 10)

    def test_a_theft_is_felt_in_fear_and_remembered_by_the_robbed(self):
        w = m.World(41)
        for _ in range(100):
            w.day()
        a, b = w.copy(), w.copy()
        self.assertGreater(b.do("steal", town="Whiterun", holder="people", coin=1500), 700)  # As much as lies in the homes of a city
        for _ in range(7):  # The town meets once a week
            a.day(), b.day()
        self.assertGreater(b.fear[0], a.fear[0] + 100)
        self.assertTrue(any(b.what[i] == m.DEED for i in range(m.P0, m.LAST)))

    def test_the_street_is_told_what_is_in_the_books(self):
        """check() counts every head, cart and look one by one. Here also: no more guests at an inn than homes explain, and nobody works for a closed place."""
        w = m.World(42)
        for day in range(1500):
            w.day()
            if day % 3 == 0:
                w.check()
                for t in range(m.TOWNS):
                    s = w.sign[t * m.SIGNS:(t + 1) * m.SIGNS]
                    self.assertGreaterEqual(min(s), 0)
                    self.assertLessEqual(s[5], w.folk[t] + 12)
                    self.assertEqual(s[15], sum(w.kind[f] == m.KEEP and w.home[f] == t for f in range(m.FREE, m.PLACES)))

    def test_the_peoples_stay_who_they_are(self):
        storm, empire = [0, 0], [0, 0]
        for seed in (51, 52, 53):
            w = m.World(seed, past=5)
            for i in range(m.P0, m.LAST):
                row = storm if m.LORD[w.town[i]] else empire
                row[0] += w.side[i] == m.SIDE0 + 1
                row[1] += 1
        self.assertGreater(storm[0] / storm[1], empire[0] / empire[1] + 0.3)

    def test_the_poor_starve_and_not_the_rich(self):
        hungry = [0, 0]
        for seed in (54, 55, 56):
            w = m.World(seed)
            for day in range(1100):
                w.day()
                if day % 14 == 0:
                    order = sorted(range(m.P0, m.LAST), key=lambda i: w.coin[i] + w.saved[i] - w.debt[i])
                    for j, part in ((0, order[:60]), (1, order[180:])):
                        hungry[j] += sum(w.hunger[i] > 0 for i in part)
        self.assertGreater(hungry[0], 2 * hungry[1])

    def test_a_year_without_harvest_is_felt(self):
        class Barren(m.World):
            def heavens(self, t):
                m.World.heavens(self, t)
                self.crop[t] = 0
        a = m.World(57)
        b = a.copy()
        b.__class__ = Barren
        hungry = [0, 0]
        for _ in range(270):
            for j, w in enumerate((a, b)):
                w.day()
                hungry[j] += sum(h > 0 for h in w.hunger)
        self.assertGreater(hungry[1], 3 * hungry[0])

    def test_a_visitor_who_offers_goods_every_week_takes_one_number_in_a_town(self):
        w = m.World(58)
        for week in range(60):
            for town in m.NAMES:
                w.do("sell", town=town, good=m.WARES[week % 8], count=5)
            for _ in range(7):
                w.day()
        w.check()
        self.assertLessEqual(sum(o == m.STRANGER for o in w.owner), 2 * m.TOWNS)
        self.assertGreater(sum(w.kept), 0)  # What nobody wanted went back to him

    def test_nothing_is_divided_below_nought_and_everything_fits_into_32_bits(self):
        said = subprocess.run([sys.executable, "-B", "dialect.py", "1", "2", "51", "20000"], cwd=HERE, capture_output=True, text=True, timeout=110).stdout
        self.assertIn("divided below nought: 0", said)
        self.assertLess(int(re.search(r"largest number ([\d,]+)", said)[1].replace(",", "")), 2 ** 31)

    def test_nobody_looks_outside_the_rows_when_a_strongroom_has_no_master(self):
        """A keeper's own debts can cost them the strongroom. If nobody else wants it, it goes on without a master, for years in one land of three. Skyrim
        writes a line into its log for each look at place -1 of a row, and dialect.py refuses it."""
        live = """import dialect
m, _ = dialect.load()
w = m.World(23, past=1)
k = next(f for f in range(m.PLACES) if w.kind[f] == m.KEEP and any(w.bank[i] == f and w.saved[i] for i in range(m.P0, m.LAST)))
w.owner[k] = -1
for _ in range(15):
    w.day()
print("masters", w.owner[k], "savers", sum(w.bank[i] == k for i in range(m.P0, m.LAST)))"""
        self.assertRegex(told(begun("-c", live)), r"masters -1 savers [1-9]")

    def test_a_flood_of_coin_leaves_with_foreign_ships_and_stays_without_them(self):
        left = []
        for hold in (2, 0):
            w = m.World(59, past=1, hold=hold)
            w.do("give", town="Whiterun", coin=2_000_000)
            for _ in range(1500):
                w.day()
            w.check()
            left.append(w.state()["coin"])
        self.assertLess(left[0], 400_000)
        self.assertGreater(left[1], 1_500_000)

    def test_ten_million_coins_break_no_number(self):
        """A visitor may own a hundred times the coin of the land. Whether he stores it or spends it, every number has to fit into the script's."""
        lives = {way: begun("rich_visitor.py", way, "9810", "1", "2", "20000000") for way in ("stores", "buys", "gives")}
        for way, life in lives.items():
            with self.subTest(way):
                self.assertIn("too large in 0 lines, wrong divisions 0", told(life))


def begun(name, *args):
    return subprocess.Popen([sys.executable, "-B", name, *args], cwd=HERE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)


def told(process):
    try:
        said = process.communicate(timeout=240)[0]
    finally:
        process.kill()
    if process.returncode:
        raise AssertionError(said[-3000:])
    return said


@unittest.skipUnless(creation_kit(), "needs Skyrim SE with its Creation Kit")
class Compiled(unittest.TestCase):
    """The rules as Skyrim runs them, in the simulated game with the engine's own speed limit."""

    @classmethod
    def setUpClass(cls):
        told(begun("build_script.py"))
        # They take a minute together and do not need each other
        cls.same, cls.clock, cls.update = begun("same.py", "80", "61", "1", "deeds"), begun("clock.py", "3"), begun("update.py", "34")
        cls.smith, cls.old = begun("smith.py"), begun("same.py", "24", "40", "1", "old")

    def test_it_lives_the_same_life_whatever_the_visitor_does(self):
        said = told(self.same)
        self.assertIn("every number the same every day", said)

    def test_a_save_of_the_first_land_lives_the_same_life_after_its_rows_were_filled(self):
        self.assertIn("every number the same every day", told(self.old))

    def test_the_clock_wakes_itself_and_lets_nobody_turn_a_day_twice(self):
        said = told(self.clock)
        self.assertIn("the street right on 30 of 30", said)
        self.assertNotIn("ANOTHER WORLD", said)
        self.assertIn("the right world in 10 of 10", said)
        self.assertIn("books wrong 0 times", said)
        self.assertIn("ten days are missing: -1", said)
        self.assertEqual(said.count("model"), 17, said)  # Thirty evenings, three days of joining, a year, eight turned back, three late, one update
        self.assertIn("280 days never happened", said)
        self.assertIn("up to date 0.0 s after", said)  # An old save does not finish its day with the old rows
        # A script is locked while somebody is inside. Without a pause between the parts of a long absence it was 4.0 s, and 5.5 in Skyrim
        self.assertLess(max(map(float, re.findall(r"the longest wait ([\d.]+) s", said))), 0.6, said)

    def test_the_smith_lays_his_shelf_as_soon_with_the_land_as_without_it(self):
        """During an absence. What he waits for is the bank, which works off the same days."""
        awake, asleep = (list(map(float, row.split(", "))) for row in re.findall(r"after \[(.*?)\] s", told(self.smith)))
        self.assertEqual(len(awake), 3)
        for with_it, without in zip(awake, asleep):
            self.assertLess(with_it, without + 0.25)

    def test_an_old_save_goes_on_with_a_newer_land(self):
        said = told(self.update)
        before, after = re.search(r"coin (\d+) -> (\d+)", said).groups()
        self.assertEqual(int(after) - int(before), 0, said)
        self.assertIn("homes without their weekly turn 0", said)


if __name__ == "__main__":
    unittest.main()
