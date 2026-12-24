"""Synthetic overburden, wagon and calendar experiments."""

import json
import unittest

from ledger import Ledger
from logistics import advance_shipments, coin_limit, deliver, dispatch, intercept, receive_cash


def setup_ledger(**extra):
    return Ledger({"vault": {"coin": 1200}, "wagon": {}, "cart": {}, "stash": {},
                   "purse": {"coin": 50}, "thief": {}, "mine": {"iron": 20}, "forge": {}, **extra},
                  claims={"mine": 1200})


class CapacityTests(unittest.TestCase):
    def test_weight_and_bad_inputs(self):
        self.assertEqual(coin_limit(100, 60), 400)
        self.assertEqual(coin_limit(100, 20, 2), 160)
        self.assertEqual(coin_limit(20, 50), 0)
        for args in [(-1, 0), (10, -2), (True, 1), (10, 2.5), (10, 1, 0)]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                coin_limit(*args)

    def test_strength_expiry_and_reward_overflow(self):
        book = setup_ledger(employer={"coin": 600})
        reward = ("reward", "employer", "purse", 500, coin_limit(100, 60), "stash")
        self.assertTrue(receive_cash(book, *reward))
        self.assertEqual((book.balance("purse"), book.balance("stash")), (400, 150))
        # Strength expires. The purse stays overburdened and the next payment
        # goes entirely to its owner's stash.
        limit = coin_limit(80, 60)
        self.assertGreater(book.balance("purse"), limit)
        receive_cash(book, "bonus", "employer", "purse", 90, limit, "stash")
        book.post("spend", "payment", [("purse", "forge", "coin", 10)])
        book = Ledger.from_json(book.to_json())
        self.assertFalse(receive_cash(book, *reward))
        self.assertEqual((book.balance("purse"), book.balance("stash")), (390, 240))
        self.assertEqual((book.total(), book.equity), (1850, 0))
        with self.assertRaises(ValueError):
            receive_cash(book, "bonus", "employer", "purse", 90, 400, "stash")

    def test_unfunded_or_aliased_reward_is_atomic(self):
        book = setup_ledger(employer={"coin": 600})
        before = book.to_json()
        for amount, stash in [(601, "stash"), (100, "purse"), (1, "missing"), (True, "stash")]:
            with self.subTest(amount=amount, stash=stash), self.assertRaises(ValueError):
                receive_cash(book, "reward", "employer", "purse", amount, 100, stash)
            self.assertEqual(book.to_json(), before)

    def test_receipt_cannot_move_vault_cash_without_an_account_entry(self):
        book = setup_ledger(employer={"coin": 600})
        before = book.to_json()
        for source, holder, stash, reason in (("vault", "purse", "stash", "vault cash"),
                                              ("employer", "vault", "stash", "vault cash"),
                                              ("employer", "purse", "vault", "personal stash")):
            with self.subTest(source=source, holder=holder), self.assertRaisesRegex(ValueError, reason):
                receive_cash(book, "receipt", source, holder, 100, 1300, stash)
            self.assertEqual(book.to_json(), before)
        receive_cash(book, "receipt", "employer", "purse", 100, 1300, "stash")
        saved = json.loads(book.to_json())
        saved["events"][0].update(transfers=[["vault", "purse", "coin", 100]],
                                  note=json.dumps(["vault", "purse", 100, 1300, "stash"]))
        with self.assertRaisesRegex(ValueError, "vault cash"):
            Ledger.from_json(json.dumps(saved))


class ShipmentTests(unittest.TestCase):
    cash = ("first", "vault", "wagon", "stash", "coin", 400, 400, 8)

    def setUp(self):
        self.book = setup_ledger()

    def test_finite_cash_loads_and_earlier_save(self):
        book = self.book
        clean = book.to_json()
        self.assertTrue(dispatch(book, *self.cash))
        self.assertEqual([book.balance(k) for k in ("vault", "wagon", "stash")], [800, 400, 0])
        advance_shipments(book, 5)
        earlier = book.to_json()
        book = Ledger.from_json(earlier)
        advance_shipments(book, 8)
        self.assertTrue(dispatch(book, "second", *self.cash[1:]))
        self.assertFalse(dispatch(book, *self.cash))
        self.assertFalse(deliver(book, "first"))
        self.assertEqual([book.balance(k) for k in ("vault", "wagon", "stash")], [400, 400, 400])
        advance_shipments(book, 72)
        self.assertEqual((book.balance("stash"), book.claim("mine"), book.total()), (800, 1200, 1250))
        self.assertEqual(Ledger.from_json(clean).balance("vault"), 1200)
        alternate = Ledger.from_json(earlier)
        advance_shipments(alternate, 72)
        self.assertEqual((alternate.balance("vault"), alternate.balance("stash")), (800, 400))

    def test_partial_interception_and_repeated_actions(self):
        book = self.book
        dispatch(book, "ore", "mine", "cart", "forge", "iron", 10, 10, 6)
        book.advance_to(3)
        self.assertTrue(intercept(book, "ore", "raid", "thief", 4))
        book = Ledger.from_json(book.to_json())
        with self.assertRaises(ValueError):
            intercept(book, "ore", "raid", "thief", 2)
        with self.assertRaises(ValueError):
            intercept(book, "ore", "again", "thief", 7)
        book.advance_to(6)
        self.assertTrue(deliver(book, "ore"))
        book = Ledger.from_json(book.to_json())
        self.assertFalse(intercept(book, "ore", "raid", "thief", 4))
        self.assertFalse(deliver(book, "ore"))
        self.assertEqual([book.balance(k, "iron") for k in ("mine", "cart", "thief", "forge")],
                         [10, 0, 4, 6])

    def test_empty_wagon_is_reserved_until_arrival(self):
        book = self.book
        dispatch(book, *self.cash)
        intercept(book, "first", "raid", "thief", 400)
        with self.assertRaises(ValueError):
            dispatch(book, "new", *self.cash[1:])
        advance_shipments(book, 8)
        self.assertEqual(book.events[-1]["transfers"], [])
        self.assertFalse(deliver(Ledger.from_json(book.to_json()), "first"))
        self.assertEqual((book.balance("stash"), book.balance("thief")), (0, 400))

    def test_wait_and_step_agree_including_ties(self):
        book = setup_ledger(mule={})
        dispatch(book, *self.cash)
        book.advance_to(2)
        dispatch(book, "another", "mine", "cart", "forge", "iron", 1, 1, 6)
        dispatch(book, "a mule", "mine", "mule", "forge", "iron", 1, 1, 7)
        stepped = Ledger.from_json(book.to_json())
        for hour in range(3, 25):
            advance_shipments(stepped, hour)
        advance_shipments(book, 24)
        self.assertEqual(stepped.to_json(), book.to_json())
        self.assertEqual([(e["hour"], e["note"]) for e in book.events[-3:]],
                         [(8, "another"), (8, "first"), (9, "a mule")])

    def test_freight_stays_on_the_road_while_a_schedule_holds_the_clock(self):
        book = self.book
        dispatch(book, *self.cash)
        before = book.to_json()
        # The load is due at 8. A wait that must stop short of 24 cannot deliver it on the way.
        for limit in (0, 8, 23):
            book.limit_clock(limit)
            with self.subTest(limit=limit), self.assertRaisesRegex(ValueError, "schedule"):
                advance_shipments(book, 24)
            self.assertEqual(book.to_json(), before)
        book.limit_clock(24)
        advance_shipments(book, 24)
        self.assertEqual((book.balance("wagon"), book.balance("stash")), (0, 400))

    def test_invalid_or_conflicting_routes_do_not_move_goods(self):
        book = self.book
        dispatch(book, *self.cash)
        before = book.to_json()
        for args in [(*self.cash[:-1], 9), ("other", *self.cash[1:]),
                     ("new", "wagon", "cart", "stash", "coin", 1, 1, 1),
                     ("new", "mine", "cart", "wagon", "iron", 1, 1, 1),
                     ("new", "mine", "cart", "missing", "iron", 1, 1, 1),
                     ("new", "mine", "purse", "forge", "iron", 1, 1, 1),
                     ("new", "mine", "cart", "mine", "iron", 1, 1, 1),
                     ("new", "mine", "cart", "forge", "iron", 3, 2, 1),
                     ("new", "mine", "cart", "forge", "iron", 2, 2, False)]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                dispatch(book, *args)
            self.assertEqual(book.to_json(), before)

    def test_arrival_boundary(self):
        book = self.book
        dispatch(book, *self.cash)
        with self.assertRaises(ValueError):
            deliver(book, "unknown")
        with self.assertRaises(ValueError):
            deliver(book, "first")
        book.advance_to(8)
        with self.assertRaises(ValueError):
            intercept(book, "first", "raid", "thief", 1)
        with self.assertRaises(ValueError):
            advance_shipments(book, 7)
        self.assertTrue(deliver(book, "first"))

    def test_missing_metadata_or_unexplained_cargo_fails_before_advancing(self):
        book = self.book
        dispatch(book, *self.cash)
        raw = json.loads(book.to_json())
        for note in ("", "{}", '["stash", 400]', '["stash", 400, false]'):
            raw["events"][0]["note"] = note
            with self.subTest(note=note), self.assertRaises(ValueError):
                Ledger.from_json(json.dumps(raw))
        before = book.to_json()
        with self.assertRaises(ValueError):
            book.post("extra", "transfer", [("purse", "wagon", "coin", 1)])
        self.assertEqual(book.to_json(), before)

    def test_spending_then_replacing_in_transit_cash_is_detected(self):
        book = self.book
        dispatch(book, *self.cash)
        before = book.to_json()
        for source, target in (("wagon", "purse"), ("purse", "wagon")):
            with self.assertRaises(ValueError):
                book.post("spend", "payment", [(source, target, "coin", 1)])
            self.assertEqual(book.to_json(), before)
        advance_shipments(book, 8)
        self.assertEqual(book.balance("stash"), 400)

    def test_reserved_load_id_cannot_hide_a_missing_manifest(self):
        book = self.book
        dispatch(book, *self.cash)
        raw = json.loads(book.to_json())
        raw["events"][0]["kind"] = "transfer"
        with self.assertRaises(ValueError):
            Ledger.from_json(json.dumps(raw))
