"""Synthetic route tests. Timings and container placements are invented."""

import json
import unittest

from ledger import Ledger
from stash import POTS, PURSE, report, start, walk


class StashTests(unittest.TestCase):
    def test_equal_budgets_and_funded_purse(self):
        scattered, hidden = start("scattered"), start("hidden")
        for book in (scattered, hidden):
            self.assertEqual(book.total(), 20)
            self.assertEqual(book.balance("courier"), 0)
            self.assertEqual(book.balance("player"), 0)
        self.assertEqual(sum(scattered.balance(pot) for pot in POTS), 20)
        self.assertEqual(hidden.event("dispatch")["transfers"], [["courier", PURSE, "coin", 18]])
        self.assertEqual(walk(hidden, "clue")["by_site"], {PURSE: 18})
        self.assertEqual(walk(hidden, "all")["by_site"], {"pot-2": 1, "pot-10": 1})
        self.assertEqual(hidden.balance("player"), 20)

    def test_times_empty_searches_and_sources(self):
        data = report()
        self.assertEqual(json.loads(json.dumps(data)), report())
        rows = {(r["layout"], r["route"]): r for r in data["trials"]}
        for row in rows.values():
            self.assertEqual(row["physical_coin"], 20)
            self.assertEqual(row["recovered_on_repeat"], 0)
            self.assertEqual(row["recovered"], sum(row["by_site"].values()))
        for layout in ("scattered", "hidden"):
            direct, clue, full = [rows[layout, route] for route in ("direct", "clue", "all")]
            self.assertEqual((direct["searches"], direct["recovered"], direct["total_seconds"]),
                             (0, 0, 300))
            self.assertEqual((clue["walk_seconds"], clue["read_seconds"], clue["search_seconds"],
                              clue["total_seconds"]), (330, 10, 5, 345))
            self.assertEqual((full["searches"], full["recovered"], full["total_seconds"]),
                             (13, 20, 395))
        self.assertEqual(rows["scattered", "all"]["empty_searches"], 5)
        self.assertEqual(rows["hidden", "all"]["empty_searches"], 10)
        self.assertEqual(rows["scattered", "clue"]["recovered"], 0)
        self.assertEqual(rows["hidden", "clue"]["recovered"], 18)

    def test_wait_reload_and_replenishment_require_existing_money(self):
        book = start("hidden")
        earlier = book.to_json()
        walk(book, "all")  # Independent discovery without reading the clue.
        book.advance_to(720)
        book = Ledger.from_json(book.to_json())
        for route in ("clue", "all"):
            self.assertEqual(walk(book, route)["recovered"], 0)
        with self.assertRaises(ValueError):
            book.post("refill", "hide", [("courier", PURSE, "coin", 1)])
        self.assertEqual(book.balance(PURSE), 0)
        book.post("return", "return", [("player", "courier", "coin", 4)])
        book.post("refill", "hide", [("courier", PURSE, "coin", 4)])
        self.assertEqual(walk(book, "clue")["recovered"], 4)
        self.assertEqual(book.balance("player"), 20)
        self.assertEqual(book.total(), 20)
        original = Ledger.from_json(earlier)
        self.assertEqual(original.balance("player"), 0)
        self.assertEqual(walk(original, "clue")["recovered"], 18)
        self.assertEqual(original.total(), 20)
