"""Synthetic ledger invariants. No save directory or game required."""

import json
import random
import unittest

from ledger import Ledger


class LedgerTests(unittest.TestCase):
    def setUp(self):
        self.stock = {"vault": {"coin": 30}, "a": {"coin": 10, "iron": 4}, "b": {}}
        self.book = Ledger(self.stock, claims={"a": 30})

    def test_integer_physical_quantities_only(self):
        for bad in (True, -1, 1.25, "1", None):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                Ledger({"a": {"coin": bad}})
        for bad in (True, 0, -1, 1.0, "1", None):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.book.post("pay", "wages", [("a", "b", "coin", bad)])
        for bad in ("", " a", 1):
            with self.assertRaises(ValueError):
                self.book.balance(bad)
        self.assertEqual(self.book.total(), 40)

    def test_atomic_multi_leg_and_reuse(self):
        old = self.book.to_json()
        for moves in ([("a","b","coin",6), ("a","vault","coin",5)],
                      [("a","b","coin",1), ("b","a","coin",1)],
                      [("a","a","coin",1)], [("a","missing","coin",1)]):
            with self.assertRaises(ValueError):
                self.book.post("pay", "wages", moves)
            self.assertEqual(self.book.to_json(), old)
        move = [["a", "b", "coin", 10]]
        self.assertTrue(self.book.post("pay", "wages", move))
        self.book.advance_to(72)
        self.assertFalse(self.book.post("pay", "wages", move))
        move[0][-1] = 2
        with self.assertRaises(ValueError):
            self.book.post("pay", "wages", move)
        self.assertEqual(self.book.event("pay")["transfers"][0][-1], 10)
        self.assertEqual(self.book.balance("b"), 10)

    def test_inventories_and_events_do_not_alias_the_ledger(self):
        self.stock["a"]["coin"] = 1000
        self.book.craft("forge", "a", 2)
        self.book.inventory("a")["sword"] = 999
        self.book.events[0]["craft"][1] = 99
        self.book.event("forge")["craft"][0] = "b"
        self.assertEqual(self.book.inventory("a"), {"coin": 10, "sword": 2})
        self.assertEqual(self.book.total("iron"), 0)
        with self.assertRaises(ValueError):
            self.book.craft("forge-2", "a", 1)
        self.assertEqual(Ledger.from_json(self.book.to_json()).to_json(), self.book.to_json())

    def test_claims_are_not_cash_and_require_balancing_entries(self):
        self.assertEqual(self.book.equity, 0)
        old = self.book.to_json()
        for extra in (dict(claims={"a": 1}), dict(loans={"a": -10}),
                      dict(claims={"a": True}), dict(claims={"vault": 10})):
            with self.assertRaises(ValueError):
                self.book.post("d", "deposit", [("a", "vault", "coin", 10)], **extra)
            self.assertEqual(self.book.to_json(), old)
        self.book.post("d", "deposit", [("a", "vault", "coin", 10)], claims={"a": 10})
        self.assertEqual((self.book.total(), self.book.total_claims, self.book.equity), (40, 40, 0))

    def test_reject_malformed_saved_events_and_duplicate_keys(self):
        self.book.post("pay", "wages", [("a", "b", "coin", 8)])
        snap = self.book.to_json()
        variants = [snap.replace('"version":1', '"version":1,"version":1')]
        for patch in ({"hour": -1}, {"craft": ["a", 2]}, {"transfers": None},
                      {"claims": {"a": True}}, {"kind": ""}, {"extra": 0}):
            obj = json.loads(snap)
            obj["events"][0].update(patch)
            variants.append(json.dumps(obj))
        obj = json.loads(snap)
        obj["events"] *= 2
        variants.append(json.dumps(obj))
        for invalid in variants:
            with self.assertRaises(ValueError):
                Ledger.from_json(invalid)
        self.assertEqual(self.book.to_json(), snap)

    def test_replay_failure_restores_clock(self):
        original = self.book.to_json()
        with self.assertRaises(ValueError):
            self.book.replay(dict(id="x", kind="cash", hour=17, claims={}, loans={}, note="",
                                  craft=None, transfers=[["a", "b", "coin", 50]]))
        self.assertEqual(self.book.to_json(), original)
        for bad in (-1, True, 1.5):
            with self.assertRaises(ValueError):
                self.book.advance_to(bad)

    def test_reserved_hours_cannot_be_reached_by_waiting_or_replaying(self):
        book = self.book
        book.limit_clock(10)
        book.advance_to(10)
        book.post("pay", "wages", [("a", "b", "coin", 1)])
        before = book.to_json()
        later = dict(book.event("pay"), id="later", hour=11)
        for step in (lambda: book.advance_to(11), lambda: book.replay(later)):
            with self.assertRaisesRegex(ValueError, "schedule"):
                step()
            self.assertEqual(book.to_json(), before)
        for bad in (9, True, 10.5, None):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                book.limit_clock(bad)
        # A detached copy has no schedule to protect.
        copy = Ledger.from_json(before)
        copy.advance_to(11)
        book.limit_clock(11)
        book.replay(later)
        self.assertEqual((copy.hour, book.hour, book.balance("b")), (11, 11, 2))

    def test_payroll_pays_a_crew_and_never_the_account_owner(self):
        book = Ledger({"vault": {"coin": 600}, "mine": {}, "crew": {}}, claims={"mine": 600})
        before = book.to_json()
        with self.assertRaisesRegex(ValueError, "accounts disagree"):
            book.post("pay", "payroll", [("vault", "mine", "coin", 600)], claims={"mine": -600})
        self.assertEqual(book.to_json(), before)
        self.assertTrue(book.post("pay", "payroll", [("vault", "crew", "coin", 600)],
                                  claims={"mine": -600}))
        self.assertEqual((book.balance("crew"), book.claim("mine")), (600, 0))
        saved = json.loads(book.to_json())
        saved["events"][0]["transfers"][0][1] = "mine"
        with self.assertRaisesRegex(ValueError, "accounts disagree"):
            Ledger.from_json(json.dumps(saved))

    def test_seeded_transfers_across_repeated_reloads(self):
        rng = random.Random(812)
        book = self.book
        for index in range(300):
            book.advance_to(index)
            first, last = rng.sample(list(self.stock), 2)
            value = rng.randint(1, 9)
            args = (str(index), "move", [(first, last, "coin", value)])
            if book.balance(first) < value:
                with self.assertRaises(ValueError):
                    book.post(*args)
            else:
                self.assertTrue(book.post(*args))
                self.assertFalse(book.post(*args))
            if index % 20 == 0:
                book = Ledger.from_json(book.to_json())
            self.assertEqual(book.total(), 40)
            self.assertEqual(book.total_claims, 30)
            self.assertEqual(book.total("iron"), 4)
