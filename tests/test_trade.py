"""Isolated C3 gem purchases with invented terms."""

import json
import unittest

from ledger import Ledger
from trade import demonstration, market, resolve, sale


class TradeTests(unittest.TestCase):
    def test_sale_overflow_is_part_of_the_same_transaction(self):
        book = Ledger({"player": {"coin": 20, "gem": 1}, "merchant": {"coin": 200}, "home": {}})
        offer = ("x", "player", "merchant", "gem", 200)
        with self.assertRaises(ValueError):
            resolve(book, *offer, decision="accept", limit=70, stash="missing")
        self.assertEqual(book.events, [])
        for expected in ("settled", "replay"):
            self.assertEqual(resolve(book, *offer, decision="accept", limit=70, stash="home"), expected)
            self.assertEqual(book.inventory("merchant"), {"gem": 1})
            self.assertEqual((book.balance("player"), book.balance("home")), (70, 150))
            self.assertEqual(book.total(), 220)
            book = Ledger.from_json(book.to_json())

    def test_missing_or_altered_offer_leg_fails_on_load(self):
        book = market()
        sale(book)
        for field, value in (("kind", "offer.refused"), ("transfers", []),
                             ("transfers", [["player", "merchant", "gem", 1]]),
                             ("note", '["accept",[]]')):
            raw = json.loads(book.to_json())
            raw["events"][0][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                Ledger.from_json(json.dumps(raw))

    def test_expected_balances_and_earlier_saves(self):
        book = market()
        early = book.to_json()
        self.assertEqual(sale(book), "settled")
        sold = book.to_json()
        self.assertEqual(book.inventory("merchant"), {"coin": 550, "gem": 1})
        self.assertEqual(book.inventory("player"), {"coin": 220})
        book.advance_to(72)
        late = Ledger.from_json(book.to_json())
        self.assertEqual(sale(late), "replay")
        self.assertEqual(late.total(), 770)
        self.assertEqual(late.total("gem"), 1)
        self.assertEqual(late.inventory("merchant"), book.inventory("merchant"))
        for expected in ("settled", "replay"):
            outcome = resolve(late, "resale", "merchant", "player", "gem", 200, decision="accept")
            self.assertEqual(outcome, expected)
        self.assertEqual(late.inventory("player"), {"coin": 20, "gem": 1})
        self.assertEqual(late.inventory("merchant"), {"coin": 750})
        self.assertEqual(Ledger.from_json(sold).balance("merchant"), 550)
        earlier = Ledger.from_json(early)
        self.assertEqual(earlier.inventory("player"), late.inventory("player"))
        self.assertEqual(sale(earlier), "settled")
        self.assertEqual(earlier.to_json(), sold)
        self.assertEqual(demonstration(), demonstration())

    def test_cannot_reopen_a_declined_or_cancelled_offer(self):
        for decision, outcome in (("cancel", "cancelled"), ("decline", "declined")):
            book = market()
            self.assertEqual(sale(book, decision), outcome)
            with self.assertRaises(ValueError):
                sale(Ledger.from_json(book.to_json()))
            self.assertEqual(book.inventory("player"), {"coin": 20, "gem": 1})
            self.assertEqual(book.inventory("merchant"), {"coin": 750})

    def test_low_cash_requires_separately_accepted_barter(self):
        book = Ledger({"player": {"coin": 20, "gem": 1}, "merchant": {"coin": 80, "iron": 2}})
        self.assertEqual(sale(book), "refused")
        self.assertEqual(book.balance("player"), 20)
        args = ("player", "merchant", "gem", 80)
        self.assertEqual(resolve(book, "b", *args, barter={"iron": 3}, decision="accept"), "refused")
        self.assertEqual(resolve(book, "c", *args, barter={"iron": 2}, decision="cancel"), "cancelled")
        self.assertEqual(book.inventory("merchant"), {"coin": 80, "iron": 2})
        self.assertEqual(resolve(book, "d", *args, barter={"iron": 2}, decision="accept"), "settled")
        self.assertEqual(book.inventory("player"), {"coin": 100, "iron": 2})
        self.assertEqual(book.inventory("merchant"), {"gem": 1})
        self.assertEqual(book.total(), 100)

    def test_missing_gem_or_bad_terms(self):
        book = market()
        sale(book)
        self.assertEqual(resolve(book, "again", "player", "merchant", "gem", 1,
                                 decision="accept"), "refused")
        for price, goods in ((True, {}), (0, {}), (5, {"coin": 1}), (5, {"gem": 1})):
            with self.assertRaises(ValueError):
                resolve(book, "bad", "player", "merchant", "gem", price,
                        barter=goods, decision="accept")
        self.assertEqual(book.total(), 770)
