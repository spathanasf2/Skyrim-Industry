"""Conservation, exposure and recovery on the combined regional clock."""

import json
import unittest

from corridor import Corridor, route_report
from ledger import Ledger
from logistics import advance_shipments, dispatch
from payday import Payday


class RegionalStockTests(unittest.TestCase):
    def test_stock_cannot_replace_an_existing_holding(self):
        for bad in (False, {"vault": {}}, {"sawmill": {"log": -1}}, {"wagon": {}}):
            with self.assertRaises(ValueError):
                Payday(extra_holders=("wagon",), extra_stock=bad)
        extras = {"sawmill": {"log": 3}}
        run = Payday(extra_stock=extras)
        extras["sawmill"]["log"] = 100
        self.assertEqual(Payday.from_json(run.to_json()).ledger.balance("sawmill", "log"), 3)

    def test_unfunded_backlog_credit_is_refused(self):
        class Phantom(Payday):
            def _fill_backlog(self, day, backlog):
                return backlog
        run = Phantom(theft=800)
        run.advance_to(72)
        with self.assertRaises(ValueError):
            run.advance_to(96)
        self.assertEqual(run.ledger.balance("buyer", "sword"), 10)

    def test_sawmill_replay_and_freight_guards(self):
        book = Ledger({"forest": {"log": 2}, "cart": {}, "mill": {}})
        dispatch(book, "logs", "forest", "cart", "mill", "log", 2, 2, 4)
        before = book.to_json()
        for owner, recipe in [("cart", "saw_logs"), ("mill", "saw_logs"), ("forest", "print")]:
            with self.assertRaises(ValueError):
                book.craft("saw", owner, 1, recipe=recipe)
            self.assertEqual(book.to_json(), before)
        advance_shipments(book, 4)
        self.assertTrue(book.craft("saw", "mill", 2, recipe="saw_logs"))
        loaded = Ledger.from_json(book.to_json())
        self.assertFalse(loaded.craft("saw", "mill", 2, recipe="saw_logs"))
        self.assertEqual(loaded.inventory("mill"), {"plank": 4})
        self.assertEqual(loaded.total("log"), 0)


class RouteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = route_report()

    def test_compensation_is_limited_and_cannot_buy_back_lost_time(self):
        covered = self.cases["cover"]
        self.assertEqual(covered["raiders"], {"iron": 10})
        self.assertEqual((covered["assessed"], covered["paid"], covered["unpaid"]), (130, 130, 0))
        thin = self.cases["thin_cover"]
        self.assertEqual((thin["paid"], thin["unpaid"], thin["reserve"]), (30, 100, 0))
        self.assertEqual(thin["imports"], covered["imports"])
        self.assertEqual(thin["daily"], covered["daily"])
        self.assertEqual(covered["purse_delta"] - thin["purse_delta"], 100)
        self.assertEqual(self.cases["raid"]["raiders"], {"iron": 10})
        self.assertEqual(self.cases["guard"]["raiders"], {"iron": 5})
        self.assertEqual(self.cases["guard"]["escort_cost"], 14)

    def test_no_claim_until_arrival_and_no_double_collect_on_reload(self):
        run = Corridor(cover=True)
        run.advance_to(24)
        initial = run.to_json()
        self.assertTrue(run.raid("iron:1", "loss", 7))
        run.advance_to(31)
        self.assertEqual(run.report()["assessed"], 0)
        fork = Corridor.from_json(run.to_json())
        fork.advance_to(32)
        self.assertEqual(fork.report()["paid"], 91)
        self.assertFalse(fork.raid("iron:1", "loss", 7))
        with self.assertRaises(ValueError):
            fork.raid("iron:1", "new", 1)
        with self.assertRaises(ValueError):
            fork.raid("iron:1", "loss", 6)
        fork.advance_to(720)
        run.advance_to(720)
        self.assertEqual(fork.to_json(), run.to_json())
        alternative = Corridor.from_json(initial)
        alternative.advance_to(720)
        self.assertEqual(alternative.report()["assessed"], 0)
        self.assertEqual(alternative.ledger.total(), run.ledger.total())

    def test_escort_protects_the_same_five_units_on_repeated_attacks(self):
        run = Corridor(escort=True, cover=True)
        run.advance_to(24)
        for key in ("first", "again", "last"):
            self.assertTrue(run.raid("iron:1", key, 4))
        self.assertEqual(run.ledger.balance("raiders", "iron"), 5)
        run = Corridor.from_json(run.to_json())
        run.advance_to(32)
        self.assertEqual(run.report()["paid"], 65)

    def test_underwriting_transfers_risk_to_the_owner(self):
        safe, hit = self.cases["underwrite"], self.cases["sword_loss"]
        self.assertEqual((safe["premiums"], safe["paid"], safe["reserve"]), (10, 0, 210))
        self.assertEqual((hit["paid"], hit["reserve"], hit["underwriting_result"]), (160, 50, -150))
        self.assertEqual(hit["raiders"], {"sword": 5})
        self.assertEqual(safe["buyer_swords"] - hit["buyer_swords"], 5)
        self.assertEqual(safe["physical_coin"], hit["physical_coin"])
        self.assertEqual((safe["owner_cash_change"], hit["owner_cash_change"]), (20, -140))

    def test_empty_mine_cannot_be_mistaken_for_a_wagon_delay(self):
        run = Corridor(owned=True, mine_stock=10, logs=0, rival=False)
        run.advance_to(48)
        self.assertEqual(run.report()["delayed"], [])
        self.assertEqual(run.report()["orders"][-1]["reason"], "pit empty")

    def test_repairs_expansion_and_competing_military_demand(self):
        wagons, stranded = self.cases["owner"], self.cases["no_timber"]
        self.assertEqual((wagons["trips"], wagons["repair_boards"]), (3, 4))
        self.assertEqual((stranded["trips"], stranded["delayed"][0]), (1, 2))
        self.assertIn("planks", stranded["daily"][1]["notice"])
        base, built, starved, war = [self.cases[k] for k in
                                     ("blockade", "expansion", "no_supports", "mobilized")]
        self.assertEqual((base["extracted"], base["buyer_swords"]), (0, 135))
        self.assertEqual((built["extracted"], built["buyer_swords"]), (30, 150))
        self.assertEqual((starved["built"], starved["extracted"]), (False, 0))
        self.assertEqual((war["mobilized"], war["buyer_swords"]), (20, 140))
        self.assertEqual(built["physical_iron"], war["physical_iron"])
        self.assertEqual(built["board_equivalents"], war["board_equivalents"])

    def test_mid_month_reload_and_corrupt_policy(self):
        run = Corridor(owned=True, expand=True, cover=True, war=True, logs=10)
        cash, iron = run.ledger.total(), run.report()["physical_iron"]
        for hour in [8, 18, 24, 32, 48, 91, 180, 720]:
            run.advance_to(hour)
            self.assertEqual(run.ledger.total(), cash)
            self.assertEqual(run.report()["physical_iron"], iron)
            self.assertEqual(run.report()["board_equivalents"], 20)
            self.assertEqual(run.ledger.balance("route_fees"), 0)
            self.assertEqual(run.ledger.total("wagon"), 1)
            run = Corridor.from_json(run.to_json())
        snap = json.loads(run.to_json())
        snap["plan"]["cover"] = False
        with self.assertRaises(ValueError):
            Corridor.from_json(json.dumps(snap))
        for bad in (dict(owned=1), dict(logs=-1), dict(owned=True, purse=39),
                    dict(underwrite=True, reserve=501)):
            with self.assertRaises(ValueError):
                Corridor(**bad)
