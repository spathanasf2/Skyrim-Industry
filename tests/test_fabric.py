"""The rules of the fabric: 240 homes in ten towns. fabric/core.py holds them, and the compiled script has to live the very same life."""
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


class Fabric(unittest.TestCase):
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
        cls.smith = begun("smith.py")

    def test_it_lives_the_same_life_whatever_the_visitor_does(self):
        said = told(self.same)
        self.assertIn("every number the same every day", said)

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
