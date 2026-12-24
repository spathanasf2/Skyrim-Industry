"""Synthetic shelf, till and supplier checks. No game files required."""

import json
import unittest

from merchant_trade import DAGGER, Shop, demonstration, story


class MerchantTests(unittest.TestCase):
    def test_last_loose_dagger_goes_to_player_and_price_goes_to_chest(self):
        shop = Shop()
        self.assertEqual(shop.budget, 7)
        self.assertEqual(shop.decide("sale", "buy"), "settled")
        self.assertEqual(shop.ledger.event("sale")["transfers"],
                         [["shelf", "player", DAGGER, 1], ["player", "chest", "coin", 31]])
        self.assertEqual(shop.ledger.inventory("player"), {"coin": 31, DAGGER: 1})
        self.assertEqual(shop.ledger.inventory("shelf"), {})
        self.assertEqual(shop.ledger.inventory("chest"), {"coin": 34})
        self.assertEqual(shop.ledger.inventory("purse"), {"coin": 4})
        self.assertEqual(shop.budget, 38)
        with self.assertRaises(ValueError):
            shop.ledger.balance("budget")

    def test_a_month_and_retries_never_restock_or_recharge(self):
        shop = Shop()
        opening = shop.to_json()
        shop.decide("buy", "buy")
        first = shop.report()
        for hour in (24, 48, 72, 720):
            shop.ledger.advance_to(hour)
            shop = Shop.from_json(shop.to_json())
            self.assertEqual(shop.decide("buy", "buy"), "replay")
            self.assertEqual(shop.report(), dict(first, hour=hour))
        self.assertEqual(shop.decide("empty", "buy"), "sold_out")
        self.assertEqual(shop.decide("supply", "order"), "settled")
        self.assertEqual(shop.ledger.inventory("supplier"), {"coin": 19, DAGGER: 1})
        self.assertEqual(shop.ledger.inventory("shelf"), {DAGGER: 1})
        supplied = shop.to_json()
        for key, action in (("empty", "buy"), ("supply", "order")):
            self.assertEqual(shop.decide(key, action), "replay")
            self.assertEqual(shop.to_json(), supplied)
        earlier = Shop.from_json(opening)
        self.assertEqual(earlier.report(), Shop().report())
        self.assertEqual(earlier.decide("buy", "buy"), "settled")
        self.assertEqual(earlier.report(), first)

    def test_merchant_spends_only_existing_coins_and_can_resell_returned_stock(self):
        shop = Shop()
        self.assertEqual(shop.decide("early", "order"), "short_budget")
        self.assertEqual(shop.report(), Shop().report())
        for action in ("buy", "order", "sell"):
            self.assertEqual(shop.decide(action, action), "settled")
        self.assertEqual(shop.ledger.event("sell")["transfers"],
                         [["player", "chest", DAGGER, 1], ["chest", "player", "coin", 15],
                          ["purse", "player", "coin", 4]])
        shop = Shop.from_json(shop.to_json())
        self.assertEqual((shop.budget, shop.ledger.balance("player")), (0, 50))
        empty = shop.report()
        self.assertEqual(shop.decide("extra", "order"), "short_budget")
        self.assertEqual(shop.report(), empty)
        self.assertEqual(shop.decide("again", "buy"), "settled")
        self.assertEqual(shop.decide("no cash", "buy"), "short_purse")
        self.assertEqual(shop.ledger.inventory("chest"), {"coin": 31, DAGGER: 1})
        # On a separate branch the returned dagger is the only stock.
        other = Shop()
        for action in ("buy", "sell"):
            other.decide(action, action)
        self.assertEqual(other.decide("resell", "buy"), "settled")
        self.assertEqual(other.ledger.event("resell")["transfers"][0], ["chest", "player", DAGGER, 1])

    def test_no_supplier_stock_despite_funded_order(self):
        shop = Shop()
        for key, action in (("a", "buy"), ("b", "order"), ("c", "order"), ("d", "buy")):
            self.assertEqual(shop.decide(key, action), "settled")
        self.assertEqual((shop.budget, shop.ledger.balance("supplier", DAGGER)), (31, 0))
        before = shop.report()
        self.assertEqual(shop.decide("last", "order"), "sold_out")
        self.assertEqual(shop.report(), before)

    def test_cancellation_and_conflicting_decisions_survive_reload(self):
        shop = Shop()
        self.assertEqual(shop.decide("one", "buy", cancel=True), "cancelled")
        shop = Shop.from_json(shop.to_json())
        self.assertEqual(shop.report(), Shop().report())
        self.assertEqual(shop.decide("one", "buy", cancel=True), "replay")
        before = shop.to_json()
        for key, action, cancel in (("one", "buy", False), ("one", "sell", True),
                                    ("new", "mint", False), ("new", "buy", 1)):
            with self.assertRaises(ValueError):
                shop.decide(key, action, cancel=cancel)
            self.assertEqual(shop.to_json(), before)

    def test_saved_journal_must_match_each_leg_and_the_opening_supply(self):
        shop = Shop()
        shop.decide("first", "buy")
        for change in ("free", "wrong till", "extra stock"):
            raw = json.loads(shop.to_json())
            moves = raw["events"][0]["transfers"]
            if change == "free":
                moves.pop()
            elif change == "wrong till":
                moves[1][1] = "purse"
            else:
                raw["opening"]["holdings"]["supplier"][DAGGER] += 1
            with self.subTest(change=change), self.assertRaises(ValueError):
                Shop.from_json(json.dumps(raw))

    def test_repeatable_report_reconciles_every_holding(self):
        rows = demonstration()
        self.assertEqual(story(rows), story(demonstration()))
        self.assertIn("Synthetic", story(rows))
        for row in rows.values():
            self.assertEqual(row["budget"], row["purse"] + row["chest"])
            self.assertEqual(row["budget"] + row["player"] + row["supplier"], 69)
            self.assertEqual((row["physical_coin"], sum(row["daggers"].values())), (69, 3))
