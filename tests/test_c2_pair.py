"""Generate synthetic observer rows in memory. No game files or actual saves."""

import json
import tempfile
import unittest
from pathlib import Path

from c2_pair import DAGGER, GOLD, SHOP, compare
from c2_watch import summary


def checkpoint(days, coins, dagger, deleted):
    state = None if deleted is None else dict(status="decoded", cell=SHOP, deleted=deleted,
                                              form_flags=32 if deleted else 0)
    inventories = {key: dict(status="decoded", entries=[]) for key in ("player", "purse", "chest")}
    inventories["chest"]["entries"] = [dict(id=GOLD, delta=coins), dict(id=DAGGER, delta=dagger)]
    return dict(same_order=True, game_days=days, world=SHOP, inventory_changes=inventories,
                placed_item=dict(ref="0005ABE7", item=DAGGER, owner="Skyrim.esm:0005A665", state=state))


class PairTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.review = Path(folder.name) / "private-review.jsonl"
        self.capture = Path(folder.name) / "private-watch.jsonl"
        self.root = checkpoint(1, 20, 1, None)
        self.entry = dict(slot="Autosave2", **summary(self.root, checkpoint(3.01, 25, 2, True)))
        self.post = dict(slot="Save8", **summary(self.root, checkpoint(3.02, 21, 1, False)))

    def check(self, *rows, captured=None, mode="review", baseline="Save5", check_entry=False):
        def write(path, header, records, encoding):
            path.write_text("\n".join(map(json.dumps, [header, *records])), encoding=encoding)

        write(self.review, dict(mode=mode, baseline=baseline), rows, "utf-16")
        if captured is not None:
            write(self.capture, dict(mode="watch", baseline="Save5"), captured, "utf-8-sig")
        return compare(self.review, "Save5", 48, self.capture if captured is not None else None,
                       check_entry=check_entry)

    def test_single_entry_preflight_avoids_inferring_an_opening(self):
        result = self.check(self.entry, captured=[self.entry], check_entry=True)
        self.assertTrue(result["captured_entry_matches"])
        self.assertEqual(result["entry_hours"], self.entry["elapsed_game_hours"])
        self.assertNotIn("post_hours", result)
        self.assertNotIn("Autosave2", json.dumps(result))
        for captured in (None, [], [self.post], [dict(self.entry, slot="Autosave1")]):
            with self.assertRaises(ValueError):
                self.check(self.entry, captured=captured, check_entry=True)
        with self.assertRaises(ValueError):
            self.check(self.entry, self.post, captured=[self.entry], check_entry=True)

    def test_pair_is_relative_to_entry_even_without_a_known_loose_baseline(self):
        result = self.check(self.entry, self.post, captured=[dict(self.entry, extra="private")])
        self.assertTrue(result["captured_entry_matches"])
        self.assertEqual(result["interval_hours"], 0.24)
        self.assertEqual(result["adjustment_differences"]["chest"], {GOLD: -4, DAGGER: -1})
        self.assertEqual(result["adjustment_net"], {GOLD: -4, DAGGER: -1})
        self.assertEqual(result["nondeleted_change"], 1)
        self.assertEqual(result["item_net_including_placement"], 0)
        for label in ("private", "Autosave2", "Save8", "Skyrim.esm"):
            self.assertNotIn(label, json.dumps(result))

    def test_missing_purse_and_uncomparable_stack_are_unknown(self):
        end = checkpoint(3.02, 21, 1, None)
        end["inventory_changes"]["purse"] = None
        end["inventory_changes"]["chest"]["entries"][0]["leveled"] = True
        result = self.check(self.entry, dict(slot="Save8", **summary(self.root, end)))
        self.assertIsNone(result["captured_entry_matches"])
        self.assertEqual(result["adjustment_differences"]["chest"], {GOLD: None, DAGGER: -1})
        self.assertEqual(result["adjustment_net"], {GOLD: None, DAGGER: None})
        self.assertIsNone(result["nondeleted_change"])
        self.assertIsNone(result["item_net_including_placement"])

    def test_reject_ambiguous_or_changed_capture(self):
        changed = dict(slot="Autosave2", **summary(self.root, checkpoint(3.01, 20, 2, True)))
        for rows in ([], [self.entry, self.post], [changed], [dict(self.entry, slot="Autosave1")]):
            with self.assertRaises(ValueError):
                self.check(self.entry, self.post, captured=rows)

    def test_reject_wrong_branch_day_slot_order_and_malformed_rows(self):
        for options in (dict(mode="watch"), dict(baseline="Save3")):
            with self.assertRaises(ValueError):
                self.check(self.entry, self.post, **options)
        for rows in ((self.entry,), (self.post, self.entry), (self.entry, self.post, self.post)):
            with self.assertRaises(ValueError):
                self.check(*rows)
        for change in (dict(status="unverified"), dict(slot="autosave2"), dict(slot="Save5"),
                       dict(slot="private-path"), dict(elapsed_game_hours=48.24),
                       dict(elapsed_game_hours=72), dict(elapsed_game_hours=float("nan")),
                       dict(adjustment_net={GOLD: 1, DAGGER: False})):
            with self.assertRaises(ValueError) as failure:
                self.check(self.entry, dict(self.post, **change))
            self.assertNotIn("private", str(failure.exception))
        for value in (False, 0.0, "0"):
            self.post["adjustment_differences"]["player"][GOLD] = value
            with self.assertRaises(ValueError):
                self.check(self.entry, self.post)
