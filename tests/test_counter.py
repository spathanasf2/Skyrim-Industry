"""Independent toy saves and a fully backed branch, separate from commercial credit."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from counter import bank_purchase, deposit, open_counter, statement, withdraw
from ledger import Ledger
from logistics import coin_limit, dispatch, receive_cash
from trade import resolve


class CounterTests(unittest.TestCase):
    def test_reject_missing_or_misdirected_claim(self):
        book = open_counter()
        deposit(book, "in", "player", 100)
        for value in ({}, {"smith": 100}):
            raw = json.loads(book.to_json())
            raw["events"][0]["claims"] = value
            with self.assertRaises(ValueError):
                Ledger.from_json(json.dumps(raw))

    def test_no_spending_or_depositing_freight_or_aliasing_vault(self):
        book = open_counter()
        before = book.to_json()
        with self.assertRaises(ValueError):
            dispatch(book, "a", "employer", "vault", "player", "coin", 100, 100, 8)
        with self.assertRaises(ValueError):
            deposit(book, "shipment:load:a", "player", 100)
        self.assertEqual(book.to_json(), before)
        dispatch(book, "a", "employer", "stash", "player", "coin", 100, 100, 8)
        loaded = book.to_json()
        book = Ledger.from_json(loaded)
        with self.assertRaises(ValueError):
            deposit(book, "d", "stash", 100)
        with self.assertRaises(ValueError):
            resolve(book, "bid", "smith", "stash", "sword", 100, decision="accept")
        self.assertEqual(book.to_json(), loaded)

    def test_real_process_exits_and_earlier_slots(self):
        cli = Path(__file__).resolve().parents[1] / "counter.py"
        with tempfile.TemporaryDirectory() as folder:
            def run(*args, success=True):
                result = subprocess.run([sys.executable, "-B", str(cli), *args], cwd=folder,
                                        capture_output=True, text=True)
                self.assertEqual(result.returncode, 0 if success else 2, result.stderr)
                if success:
                    return json.loads(result.stdout)

            start = run("new", "start.json")
            book = open_counter()
            dispatch(book, "a", "employer", "thief", "player", "coin", 100, 100, 8)
            (Path(folder) / "loaded.json").write_text(book.to_json(), encoding="utf-8")
            arrival = run("advance", "loaded.json", "arrival.json", "24")
            self.assertEqual(arrival["purse"], 200)
            paid = run("deposit", "start.json", "paid.json", "in", "100")
            late = run("advance", "paid.json", "72.json", "72")
            cash = run("withdraw", "72.json", "cash.json", "out", "100")
            retry = run("withdraw", "cash.json", "retry.json", "out", "100")
            self.assertEqual(retry, dict(cash, result="replay"))
            self.assertEqual((late["hour"], cash["hour"]), (72, 72))
            self.assertEqual([row["claim"] for row in (start, paid, late, cash)], [0, 100, 100, 0])
            for row in (start, paid, late, cash, retry):
                self.assertEqual(row["physical_coin"], 500)
                self.assertEqual(row["purse"] + row["vault"], 100)
                self.assertEqual(row["claim"], row["vault"])
            run("withdraw", "cash.json", "bad.json", "other", "100", success=False)
            self.assertFalse((Path(folder) / "bad.json").exists())
            run("new", "paid.json", success=False)
            self.assertEqual(run("show", "paid.json"), dict(paid, result="show"))
            self.assertEqual(run("show", "start.json"), dict(start, result="show"))
            fork = run("buy-sword", "paid.json", "sale.json", "s", "100")
            self.assertEqual((fork["claim"], fork["swords"], fork["smith"]), (0, 1, 100))

    def test_oversized_purchase_overflow_and_lost_strength(self):
        book = open_counter()
        deposit(book, "in", "player", 100)
        limit = coin_limit(30, 27)
        self.assertEqual(limit, 30)
        self.assertGreater(coin_limit(30, 20), limit)
        receive_cash(book, "job", "employer", "player", 200, limit, "stash")
        self.assertEqual((book.balance("player"), book.balance("stash")), (30, 170))
        earlier = book.to_json()
        with self.assertRaises(ValueError):
            withdraw(book, "out", "player", 1, limit)
        self.assertEqual(book.to_json(), earlier)
        terms = ("s", "player", "smith", "sword", 1, 100)
        self.assertTrue(bank_purchase(book, *terms))
        self.assertFalse(bank_purchase(book, *terms))
        self.assertEqual(book.inventory("player"), {"coin": 30, "sword": 1})
        self.assertEqual((book.balance("smith"), book.balance("vault")), (100, 0))
        self.assertEqual(book.total_claims, 0)
        self.assertEqual(book.total(), 500)

    def test_theft_leaves_unpaid_liability_and_insufficient_cash(self):
        book = open_counter()
        deposit(book, "in", "player", 100)
        book.post("raid", "theft", [("vault", "thief", "coin", 60)])
        impaired = book.to_json()
        self.assertEqual((book.equity, book.claim("player")), (-60, 100))
        with self.assertRaises(ValueError):
            withdraw(book, "withdraw", "player", 100, 100)
        self.assertEqual(book.to_json(), impaired)
        book.post("return", "recovery", [("thief", "vault", "coin", 60)])
        self.assertTrue(withdraw(book, "withdraw", "player", 100, 100))
        self.assertEqual(statement(book)["equity"], 0)

    def test_failed_settlement_changes_neither_party(self):
        book = open_counter()
        deposit(book, "in", "player", 100)
        start = book.to_json()
        for asset, qty, price in (("sword", 2, 100), ("coin", 1, 1), ("sword", 1, 101)):
            with self.assertRaises(ValueError):
                bank_purchase(book, "s", "player", "smith", asset, qty, price)
            self.assertEqual(book.to_json(), start)
        with self.assertRaises(ValueError):
            deposit(book, "in", "player", 50)
        self.assertEqual(book.to_json(), start)

    def test_refuse_to_mix_custody_with_loans(self):
        book = Ledger({"player": {"coin": 100}, "vault": {}}, loans={"player": 20})
        with self.assertRaises(ValueError):
            deposit(book, "in", "player", 100)
        self.assertEqual(book.total_claims, 0)
