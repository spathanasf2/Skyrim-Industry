"""Synthetic two-market tests. No game files or live profile required."""

import json
import unittest

from markets import TwoMarkets, market_report
from payday import run_payday


class MarketTests(unittest.TestCase):
    def test_funded_imports_close_price_gap_and_stop_at_buffer(self):
        run = TwoMarkets(theft=800)
        run.advance_to(720)
        r = run.report()
        self.assertEqual([o["ask"] for o in r["orders"][:4]], [13, 14, 15, 16])
        self.assertEqual([o["bid"] for o in r["orders"][:4]], [20, 20, 20, 15])
        self.assertEqual([o["margin"] for o in r["orders"][:3]], [26, 16, 6])
        self.assertTrue(all(o["reason"] == "buffer full" for o in r["orders"][3:]))
        self.assertEqual((r["imports"], r["pit_stock"], r["player_profit"]), (30, 10, 150))
        self.assertEqual((r["buyer_swords"], r["backlog"], r["rival_sold"]), (150, 0, 0))
        self.assertEqual(run.ledger.balance("carrier"), 30)
        self.assertEqual(run.ledger.balance("pit"), 420)
        self.assertEqual(r["daily"][4]["shift_cash"], 600)
        self.assertEqual(r["daily"][-1]["stock"], 20)

    def test_no_orders_without_demand_and_shortage_independent_of_cause(self):
        clean = TwoMarkets()
        clean.advance_to(96)
        self.assertEqual(clean.report()["daily"], run_payday()["daily"])
        self.assertFalse(clean.ledger.shipments)
        trials = []
        for options in (dict(theft=800), dict(withdrawal=800), dict(halt_days=[1, 2, 3])):
            run = TwoMarkets(**options)
            run.advance_to(96)
            trials.append(run.report())
        self.assertEqual(trials[0]["orders"], trials[1]["orders"])
        self.assertEqual(trials[0]["orders"], trials[2]["orders"])
        self.assertNotEqual(trials[0]["equity"], trials[1]["equity"])

    def test_one_coin_boundary_includes_time_freight_and_risk(self):
        for fee, risk, margin in ((36, 1, 0), (37, 1, -1), (36, 2, -10)):
            with self.subTest(fee=fee, risk=risk):
                run = TwoMarkets(theft=800, freight=fee, risk=risk)
                run.advance_to(18)
                quote, = run.report()["orders"]
                self.assertEqual((quote["spread"], quote["time_cost"], quote["margin"]),
                                 (70, 24, margin))
                self.assertEqual("iron:1" in run.ledger.shipments, margin >= 0)
                if margin < 0:
                    self.assertEqual(quote["reason"], "spread below costs")
                    self.assertEqual(run.ledger.inventory("pit"), {"iron": 40})
                    self.assertEqual(run.ledger.balance("player"), 400)
                    self.assertEqual(run.ledger.balance("order_cash"), 0)

    def test_pack_profits_and_smaller_loads_stop_earlier(self):
        run = TwoMarkets(mode="pack", theft=800)
        run.advance_to(120)
        r = run.report()
        self.assertEqual([o["arrived"] for o in r["orders"]], [5, 5, 0, 0, 0])
        self.assertEqual((r["player_profit"], r["backlog"]), (66, 0))
        self.assertEqual((run.ledger.balance("outfitter"), run.ledger.balance("carrier")), (4, 0))
        self.assertEqual(r["orders"][2]["margin"], -1)

    def test_partial_loss_refunds_only_missing_goods_then_cash_is_at_risk(self):
        run = TwoMarkets(theft=800)
        run.advance_to(18)
        book = run.ledger
        self.assertEqual((book.balance("order_cash"), book.balance("player")), (200, 260))
        self.assertEqual((book.balance("iron_cart", "iron"), book.balance("forge", "iron")),
                         (10, 10))
        self.assertTrue(run.raid("iron:1", "east", 3))
        run.advance_to(32)
        self.assertEqual(book.inventory("iron_stall"), {"iron": 7})
        self.assertEqual(run.report()["imports"], 0)
        with self.assertRaises(ValueError):
            run.raid("iron:1", "late", 1)
        run.advance_to(36)
        self.assertEqual(book.balance("forge"), 510)  # 650 less 140 for seven iron
        self.assertEqual(book.balance("forge", "iron"), 17)
        self.assertEqual(book.balance("order_cash"), 0)
        self.assertEqual(run.report()["returning_coin"], 140)
        self.assertEqual(book.balance("player"), 260)
        run.raid("return:1", "west", 40)
        run.advance_to(42)
        self.assertEqual(book.inventory("raiders"), {"iron": 3, "coin": 40})
        self.assertEqual(book.balance("player"), 260 + 100 - 150)
        self.assertEqual(TwoMarkets.from_json(run.to_json()).report(), run.report())

    def test_rival_fills_only_prior_backlog_and_pays_real_costs(self):
        run = TwoMarkets(mode="idle", theft=800)
        run.advance_to(72)
        self.assertEqual(run.report()["daily"], run_payday(days=3, theft=800)["daily"])
        self.assertEqual(run.ledger.inventory("sword_cart"), {"sword": 5})
        self.assertEqual(run.ledger.inventory("pit"), {"iron": 30, "coin": 130})
        self.assertEqual(run.ledger.balance("rival"), 260)
        self.assertEqual(run.ledger.balance("carrier"), 10)
        run.advance_to(96)
        r = run.report()
        self.assertEqual((r["rival_sold"], r["buyer_swords"], r["backlog"]), (5, 20, 0))
        self.assertEqual((r["daily"][-1]["sold"], r["daily"][-1]["rival_sold"]), (5, 5))
        self.assertEqual(run.ledger.balance("sword_stall"), 250)
        self.assertEqual(run.ledger.balance("buyer"), 7000)
        self.assertIn("Rival supplied 5", r["daily"][-1]["notice"])

    def test_rival_loss_delays_recovery_and_stock_limits_it(self):
        for stock, sold, due in ((40, 5, 0), (10, 2, 3)):
            run = TwoMarkets(mode="idle", theft=800, mine_stock=stock)
            run.advance_to(72)
            run.raid("sword:3", "pass", 3)
            run = TwoMarkets.from_json(run.to_json())
            run.advance_to(96)
            self.assertEqual(run.report()["backlog"], 3)
            run.advance_to(120)
            r = run.report()
            self.assertEqual((r["rival_sold"], r["backlog"]), (sold, due))
            self.assertEqual(r["buyer_swords"] + due, 25)
            self.assertEqual(r["raiders"], {"sword": 3})
            self.assertEqual(r["physical_iron"], 360 + stock)

    def test_pit_and_working_capital_are_finite(self):
        for options, reason in ((dict(mine_stock=0), "pit empty"),
                                (dict(purse=22), "insufficient working capital")):
            run = TwoMarkets(theft=800, **options)
            run.advance_to(18)
            self.assertEqual(run.report()["orders"][0]["reason"], reason)
            self.assertFalse(run.ledger.shipments)
        run = TwoMarkets(theft=800, purse=88)
        run.advance_to(18)
        self.assertEqual(run.ledger.inventory("iron_cart"), {"iron": 6})
        self.assertEqual(run.ledger.balance("player"), 0)

    def test_separate_recipient_and_cost_per_unit_survive_reload(self):
        class TollRoute(TwoMarkets):
            def _freight(self, day, asset, mode, count):
                return 2 * count, "tollhouse"

        run = TollRoute(theft=800, purse=120, extra_stock={"tollhouse": {}})
        run.advance_to(18)
        saved = TollRoute.from_json(run.to_json())
        self.assertEqual(saved.ledger.balance("tollhouse"), 16)
        self.assertEqual(saved.ledger.balance("iron_cart", "iron"), 8)
        self.assertEqual(saved.ledger.balance("player"), 0)
        self.assertEqual(saved.report(), run.report())

    def test_retries_earlier_save_and_monthly_advances_match_byte_for_byte(self):
        run = TwoMarkets(theft=800)
        run.advance_to(24)
        early = run.to_json()
        run.raid("iron:1", "ambush", 10)
        run.advance_to(720)
        final = run.to_json()
        resumed = TwoMarkets.from_json(early)
        self.assertEqual(resumed.ledger.inventory("iron_cart"), {"iron": 10})
        self.assertEqual(resumed.ledger.inventory("raiders"), {})
        resumed.raid("iron:1", "ambush", 10)
        for hour in (30, 32, 36, 42, 57, 60, 61, 66, 222, 700, 720):
            resumed.advance_to(hour)
            resumed = TwoMarkets.from_json(resumed.to_json())
            self.assertEqual((resumed.report()["physical_coin"], resumed.report()["physical_iron"]),
                             (11200, 400))
        self.assertFalse(resumed.raid("iron:1", "ambush", 10))
        with self.assertRaises(ValueError):
            resumed.raid("iron:1", "ambush", 9)
        resumed.advance_to(720)
        self.assertEqual(resumed.to_json(), final)
        self.assertEqual(resumed.report()["player_profit"], -50)
        self.assertEqual(resumed.report()["buyer_swords"], 150)

    def test_rejects_changed_price_and_missing_settlement(self):
        run = TwoMarkets(theft=800)
        run.advance_to(36)
        raw = json.loads(run.to_json())
        raw["plan"]["freight"] = 11
        with self.assertRaises(ValueError):
            TwoMarkets.from_json(json.dumps(raw))
        raw = json.loads(run.to_json())
        raw["ledger"]["events"].pop(-2)
        with self.assertRaises(ValueError):
            TwoMarkets.from_json(json.dumps(raw))

    def test_report_is_deterministic_and_json_serializable(self):
        report = market_report()
        self.assertEqual(json.loads(json.dumps(report)), market_report())
        self.assertEqual(report["unaided"]["backlog"], 5)
        self.assertEqual(report["expensive"]["imports"], 0)
        self.assertEqual(report["loss"]["raiders"], {"iron": 10})

    def test_invalid_controls(self):
        for options in (dict(purse=True), dict(freight=-1), dict(risk=1.5), dict(mode="fly"),
                        dict(mine_stock=-1), dict(rival=0), dict(extra_stock={"pit": {}}),
                        dict(extra_stock={"forge": {}})):
            with self.subTest(options=options), self.assertRaises(ValueError):
                TwoMarkets(**options)
