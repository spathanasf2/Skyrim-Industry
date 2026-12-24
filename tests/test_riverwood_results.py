"""Invented stock profile, entry and two independent endpoints. No game data."""

from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
from struct import pack
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from c2_save import inspect_save
from c2_watch import collect
from records import CORE, profile
from riverwood_plugin import PLUGINS
from riverwood_results import compare
import riverwood_sale
import riverwood_seed
from tests.test_c2_save import LIGHT, change, entry, save, sequence, text
from tests.test_compare_merchants import field
from tests.test_map_sources import group, plugin, record


CLI = Path(__file__).resolve().parents[1] / "riverwood_results.py"
FULL = (*CORE, "ToyMaster.esm")
START = 4.125
END = START + 1 / 128
STOCK = (entry(15, 237), entry(0x124, 4), entry(0x125, 5))
LEVELED = sequence(bytes([46]) + bytes(5))


def snapshot(branch=None, *, day=END, chest=STOCK, player=51, purse=7, deleted=True,
             cell=0x133C9, full=None, light=LIGHT, purse_tags=(), player_daggers=3):
    if full is None:
        full = (*FULL, PLUGINS[branch]) if branch else FULL
    clock = None if day is None else sequence(
        b"\x40\x00\x38" + pack("<f", day * 24 % 24), b"\x40\x00\x39" + pack("<f", day))
    extra = [change(0x413487, 0x20, 1, bytes(8) + sequence(entry(15, purse, *purse_tags)))]
    if chest is not None:
        extra.append(change(0x478C0B, 0x20, 0, sequence(*chest), compressed=True))
    if deleted is not None:
        location = b"\x41\x33\xc9" + bytes(24)
        extra.append(change(0x45ABE7, 3, 0, location + pack("<IH", 0x20 if deleted else 0, 0)))
    items = [entry(15, player)]
    if player_daggers is not None:
        items.append(entry(0x1397E, player_daggers))
    with patch("tests.test_c2_save.FULL", full), patch("tests.test_c2_save.LIGHT", light):
        return save(cell=cell, player_flags=0x20, extra=extra, globals_table=clock,
                    player_tail=bytes(8) + sequence(*items))


def sale_snapshot(branch=None, *, day=END, gold=747, level=1, **kwargs):
    """Invented inventories with the documented Save4 adjustments."""
    options = dict(chest=(entry(15, gold, LEVELED), entry(0x1397E, 1), STOCK[1]),
                   player=145, player_daggers=0, purse=14, purse_tags=(LEVELED,), deleted=False)
    options.update(kwargs)
    raw = snapshot(branch, day=day, **options)
    hero = text("PrivateHero")
    return raw.replace(hero + pack("<I", 13), hero + pack("<I", level), 1)


class ResultsTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=CLI.parent)
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.data = self.root / "Data"
        self.data.mkdir()
        (self.root / "Skyrim.ccc").write_text("\n".join((FULL[-1], *LIGHT)), encoding="utf-8")
        loose = (field(b"NAME", pack("<I", 0x1397E)) + field(b"XOWN", pack("<I", 0x5A665))
                 + field(b"DATA", bytes(24)))
        (self.data / "Skyrim.esm").write_bytes(plugin(group(b"CELL", record(b"REFR", 0x5ABE7, loose))))
        for name in (*FULL[1:], *LIGHT):
            (self.data / name).write_bytes(plugin())

        def slot(directory, name, data):
            folder = self.root / directory
            folder.mkdir(exist_ok=True)
            path = folder / f"{name}_1234abcd_PrivateHero.ess"
            path.write_bytes(data)
            return path

        self.purchase = slot("SI_C2", "Save5", snapshot(day=START - 2.015625))
        self.start = slot("SI_C2", "Autosave2", snapshot(day=START))
        self.control = slot("SI_RiverwoodControl", "Save8", snapshot(
            "control", chest=(entry(15, 218), STOCK[1], entry(0x126, 6))))
        self.hold = slot("SI_RiverwoodHold", "Save9", snapshot(
            "hold", chest=STOCK[::-1], day=START + 1 / 64))
        self.args = (self.data, self.start.parent, "Autosave2", self.control.parent, "Save8",
                     self.hold.parent, "Save9")

    def capture_entry(self):
        order = profile(self.data)
        data = StringIO()
        with redirect_stdout(data):
            collect(self.start.parent, "Save5", order, ["Autosave2"])
        capture = self.root / "watch.jsonl"
        capture.write_text(data.getvalue().replace('"review"', '"watch"'), encoding="utf-8")
        context = patch.object(riverwood_seed, "PRIVATE", self.root / "private")
        context.start()
        self.addCleanup(context.stop)
        return self.start.parent, order, capture

    def test_private_copy_matches_and_never_overwrites(self):
        args = self.capture_entry()
        folder = riverwood_seed.PRIVATE / "SI_C2"
        original = {file.name: file.read_bytes() for file in (self.purchase, self.start)}
        (self.start.parent / "Save7_1234abcd_other.ess").write_bytes(b"ignore")
        for _ in range(2):
            riverwood_seed.preserve(*args)
            self.assertEqual({p.name: p.read_bytes() for p in folder.iterdir()}, original)
        protected = folder / self.start.name
        self.assertFalse(protected.samefile(self.start))
        protected.write_bytes(b"prior")
        with self.assertRaisesRegex(ValueError, "does not match"):
            riverwood_seed.preserve(*args)
        self.assertEqual(protected.read_bytes(), b"prior")
        self.assertEqual(self.start.read_bytes(), original[self.start.name])

    def test_private_copy_refuses_rotated_or_changed_entry(self):
        args = self.capture_entry()
        for data in (snapshot(day=START+1), snapshot(day=START+1/128),
                     snapshot(day=START, deleted=False), snapshot(day=START, player=60),
                     snapshot(day=START, chest=STOCK[:2])):
            self.start.write_bytes(data)
            with self.assertRaises(ValueError):
                riverwood_seed.preserve(*args)
            self.assertFalse(riverwood_seed.PRIVATE.exists())

    def cli(self, code, *, sale=False):
        options = ("--sale", "--since", "Save4") if sale else ("--since", "Save5")
        proc = subprocess.run([sys.executable, "-B", CLI, *self.args, *options],
                              cwd=self.root, capture_output=True, text=True)
        self.assertEqual(proc.returncode, code, proc.stderr)
        for private in ("PrivateHero", "1234abcd", "ToyMaster", "Beta.esl", "xyz", str(self.root)):
            self.assertNotIn(private, proc.stdout + proc.stderr)
        return json.loads(proc.stdout) if proc.stdout else None

    def sale_trial(self, slot="Autosave1"):
        def write(role, slot, data):
            folder = self.root / ("SI_RiverwoodSale" + role)
            folder.mkdir(exist_ok=True)
            path = folder / f"{slot}_1234abcd_PrivateHero.ess"
            path.write_bytes(data)
            return path

        self.sale = write("Entry", "Save4", sale_snapshot(day=START - 2))
        self.start = write("Entry", slot, sale_snapshot(day=START))
        self.control = write("Control", "Save1", sale_snapshot("control", gold=750))
        self.hold = write("Hold", "Save1", sale_snapshot("hold"))
        self.args = (self.data, self.start.parent, slot, self.control.parent, "Save1",
                     self.hold.parent, "Save1")

    def sale_copies(self):
        self.sale_trial()
        self.original = self.purchase.parent / self.sale.name
        self.original.write_bytes(self.sale.read_bytes())
        self.private = self.root / "private" / self.sale.parent.name
        context = patch.object(riverwood_sale, "PRIVATE", self.private)
        context.start()
        self.addCleanup(context.stop)
        self.visit = self.sale.parent, "Autosave1"
        return self.original.parent, profile(self.data)

    def test_sale_stage_and_capture_match_without_overwriting_either_file(self):
        args = self.sale_copies()
        for _ in range(2):
            riverwood_sale.preserve(*args)
            riverwood_sale.preserve(*args, self.visit)
        for path in (self.original, self.start):
            copy = self.private / path.name
            self.assertFalse(copy.samefile(path))
            self.assertEqual(copy.read_bytes(), path.read_bytes())
        self.start.write_bytes(sale_snapshot(day=START + 1/64))
        with self.assertRaisesRegex(ValueError, "private copy"):
            riverwood_sale.preserve(*args, self.visit)
        self.assertEqual((self.private / self.start.name).read_bytes(), sale_snapshot(day=START))
        self.original.write_bytes(sale_snapshot(day=START - 2.01))
        with self.assertRaisesRegex(ValueError, "private copy"):
            riverwood_sale.preserve(*args)
        self.assertEqual((self.private / self.sale.name).read_bytes(), self.sale.read_bytes())

    def test_sale_capture_rejects_substitution_and_a_second_entry(self):
        args = self.sale_copies()
        riverwood_sale.preserve(*args)
        self.sale.write_bytes(sale_snapshot(day=START - 2.01))
        with self.assertRaisesRegex(ValueError, "starting copies"):
            riverwood_sale.preserve(*args, self.visit)
        self.sale.write_bytes(self.original.read_bytes())
        self.start.write_bytes(sale_snapshot(day=START, gold=750))
        with self.assertRaises(ValueError):
            riverwood_sale.preserve(*args, self.visit)
        self.assertEqual(list(self.private.iterdir()), [self.private / self.sale.name])
        self.start.write_bytes(sale_snapshot(day=START))
        riverwood_sale.preserve(*args, self.visit)
        other = self.start.with_name(self.start.name.replace("Autosave1", "Save5"))
        other.write_bytes(self.start.read_bytes())
        with self.assertRaisesRegex(ValueError, "different revisit"):
            riverwood_sale.preserve(*args, (other.parent, "Save5"))
        self.assertFalse((self.private / other.name).exists())

    def test_sale_cli_separates_refill_from_merchandise_and_preserves_purchase(self):
        purchase = self.args
        self.sale_trial()
        self.hold.write_bytes(sale_snapshot("hold", chest=(entry(15, 747, LEVELED), STOCK[2])))
        report = self.cli(0, sale=True)
        self.assertEqual(self.cli(0, sale=True), report)
        self.assertEqual(report["entry_hours_since_sale"], 48)
        self.assertNotIn("entry_hours_since_purchase", report)
        self.assertEqual(report["gold_result"], "control_refilled_hold_stable")
        self.assertEqual(report["result"], "both_changed")
        self.assertEqual(report["control"]["adjustment_net"]["0000000F"], 3)
        self.assertEqual(report["hold"]["dagger_net_including_placement"], -1)
        self.assertEqual(report["hold"]["loose_dagger_change"], 0)
        self.assertEqual(compare(*purchase, since="Save5")["gold_result"], "control_lost_gold_hold_stable")

    def test_sale_requires_exact_three_coin_control_and_unchanged_hold(self):
        self.sale_trial("Save5")
        for control, hold, outcome in (
                (747, 747, "no_control_refill"), (748, 747, "unexpected_control_change"),
                (746, 747, "unexpected_control_change"), (750, 750, "hold_refilled"),
                (750, 748, "unexpected_hold_change"), (750, 746, "unexpected_hold_change"),
                (750, 747, "control_refilled_hold_stable")):
            with self.subTest(control=control, hold=hold):
                self.control.write_bytes(sale_snapshot("control", gold=control))
                self.hold.write_bytes(sale_snapshot("hold", gold=hold))
                self.assertEqual(compare(*self.args, sale=True, since="Save4")["gold_result"], outcome)

    def test_sale_rejects_wrong_baseline_even_if_entry_matches(self):
        self.sale_trial("Autosave3")
        for options in (dict(gold=781), dict(level=2), dict(deleted=True), dict(deleted=None),
                        dict(purse_tags=()), dict(purse=15), dict(player=146), dict(player_daggers=None),
                        dict(player_daggers=1), dict(chest=None), dict(chest=(entry(15, 747, LEVELED),)),
                        dict(chest=(entry(15, 747), entry(0x1397E, 1))),
                        dict(chest=(entry(15, 747, LEVELED), entry(0x1397E, 1, LEVELED)))):
            with self.subTest(options=options), self.assertRaises(ValueError):
                self.sale.write_bytes(sale_snapshot(day=START - 2, **options))
                self.start.write_bytes(sale_snapshot(day=START, **options))
                compare(*self.args, sale=True, since="Save4")

    def test_sale_requires_dedicated_profiles_save4_and_unchanged_48_hour_entry(self):
        purchase = self.args
        self.sale_trial("Autosave2")
        for i in (1, 3, 5):
            args = list(self.args)
            args[i] = purchase[i]
            with self.assertRaisesRegex(ValueError, "dedicated"):
                compare(*args, sale=True, since="Save4")
        for since in (None, "Save5"):
            with self.assertRaisesRegex(ValueError, "requires"):
                compare(*self.args, sale=True, since=since)
        for slot in ("Save4", "Save04", "Autosave4", "Quicksave", "../Save5"):
            with self.assertRaisesRegex(ValueError, "sale entry"):
                compare(*self.args[:2], slot, *self.args[3:], sale=True, since="Save4")
        for options in (dict(day=START - 1/65536), dict(day=START + 1/16), dict(deleted=True),
                        dict(cell=0x3C), dict(chest=(entry(15, 747, LEVELED), entry(0x1397E, 1)))):
            with self.subTest(options=options), self.assertRaises(ValueError):
                self.start.write_bytes(sale_snapshot(**{"day": START, **options}))
                compare(*self.args, sale=True, since="Save4")

    def test_sale_endpoint_unknown_or_confounded(self):
        self.sale_trial()
        for options in (dict(player=146), dict(purse=13), dict(deleted=True), dict(deleted=None),
                        dict(chest=None), dict(chest=STOCK[1:]), dict(chest=(entry(15, 747),))):
            with self.subTest(options=options):
                self.hold.write_bytes(sale_snapshot("hold", **options))
                report = compare(*self.args, sale=True, since="Save4")
                self.assertEqual(report["gold_result"], "incomplete")
                self.assertTrue(report["hold"]["issues"])
        self.assertEqual(self.cli(1, sale=True)["result"], "incomplete")

    def test_cli_shared_entry_signed_gold_and_entry_counts(self):
        def files():
            return {p: (p.stat().st_mtime_ns, p.read_bytes()) for p in self.root.rglob("*") if p.is_file()}

        before = files()
        result = self.cli(0)
        self.assertEqual(self.cli(0), result)
        self.assertEqual(files(), before)
        self.assertEqual(result["result"], "control_changed_hold_stable")
        self.assertEqual(result["gold_result"], "control_lost_gold_hold_stable")
        self.assertEqual(result["entry_hours_since_purchase"], 48.375)
        control, hold = result["control"], result["hold"]
        self.assertEqual((control["elapsed_game_hours"], hold["elapsed_game_hours"]), (0.188, 0.375))
        self.assertEqual(control["entry_comparison"]["chest"], dict(
            before=3, after=3, changed=1, unchanged=1, only_before=1, only_after=1))
        self.assertEqual(control["adjustment_net"], {"0000000F": -19, "0001397E": 0})
        self.assertEqual(control["adjustment_differences"]["chest"]["0000000F"], -19)
        self.assertEqual(hold["dagger_net_including_placement"], 0)
        self.assertFalse(control["chest_gold_stable"])
        self.assertTrue(hold["chest_gold_stable"])
        self.assertTrue(hold["chest_stock_stable"])

    def test_gold_can_stay_constant_while_other_stock_changes(self):
        self.hold.write_bytes(snapshot("hold", chest=(*STOCK, entry(0x1397E, 2))))
        result = compare(*self.args)
        self.assertEqual(result["result"], "both_changed")
        self.assertEqual(result["gold_result"], "control_lost_gold_hold_stable")
        self.assertIsNone(result["entry_hours_since_purchase"])
        self.assertTrue(result["hold"]["chest_gold_stable"])
        self.assertFalse(result["hold"]["chest_stock_stable"])
        self.assertEqual(result["hold"]["dagger_net_including_placement"], 2)
        self.control.write_bytes(snapshot("control"))
        self.assertEqual(compare(*self.args)["result"], "no_control_change")
        self.assertEqual(compare(*self.args)["gold_result"], "no_control_loss")

    def test_gold_increase_is_not_a_persistence_success(self):
        for amount, outcome in ((236, "hold_lost_gold"), (238, "hold_gained_gold")):
            self.hold.write_bytes(snapshot("hold", chest=(entry(15, amount), *STOCK[1:])))
            self.assertEqual(compare(*self.args)["gold_result"], outcome)
        self.control.write_bytes(snapshot("control", chest=STOCK[:2]))
        self.hold.write_bytes(snapshot("hold"))
        report = compare(*self.args)
        self.assertEqual(report["result"], "control_changed_hold_stable")
        self.assertEqual(report["gold_result"], "no_control_loss")

    def test_reject_a_baseline_that_already_lost_its_revenue(self):
        self.purchase.write_bytes(snapshot(day=START - 2.01, chest=(entry(15, 250), *STOCK[1:])))
        with self.assertRaisesRegex(ValueError, "unchanged shop inventories"):
            compare(*self.args, since="Save5")

    def test_missing_unsupported_duplicate_and_leveled_inventory_cannot_pass(self):
        for items in (None, STOCK[1:], (*STOCK, STOCK[1]), (*STOCK, entry(123, 2, sequence(b"\xff"))),
                      (entry(15, 237, sequence(bytes([46]) + bytes(5))), *STOCK[1:])):
            with self.subTest(items=items):
                self.hold.write_bytes(snapshot("hold", chest=items))
                result = compare(*self.args)
                self.assertEqual(result["result"], "incomplete")
                self.assertEqual(result["gold_result"], "incomplete")
                self.assertIsNone(result["hold"]["chest_gold_stable"])
                self.assertIsNone(result["hold"]["adjustment_net"]["0000000F"])
        self.assertEqual(self.cli(1)["result"], "incomplete")

    def test_outside_changes_and_missing_placement_are_confounds(self):
        for options in (dict(player=52), dict(purse=6), dict(deleted=None), dict(deleted=False)):
            with self.subTest(options=options):
                self.hold.write_bytes(snapshot("hold", **options))
                result = compare(*self.args)
                self.assertEqual(result["result"], "incomplete")
                self.assertTrue(result["hold"]["issues"])
        self.assertEqual(result["hold"]["loose_dagger_change"], 1)
        self.assertEqual(result["hold"]["dagger_net_including_placement"], 1)

    def test_endpoints_require_their_exact_appended_full_plugin_and_unchanged_groups(self):
        name = PLUGINS["hold"]
        for options in (dict(full=FULL), dict(full=(*FULL, PLUGINS["control"])),
                        dict(full=(*FULL, name, PLUGINS["control"])),
                        dict(full=(*FULL, name), light=LIGHT[::-1]),
                        dict(full=FULL, light=(*LIGHT, name)),
                        dict(full=(*CORE, name), light=(FULL[-1], *LIGHT))):
            with self.subTest(options=options), self.assertRaises(ValueError):
                self.hold.write_bytes(snapshot("hold", **options))
                compare(*self.args)

    def test_reject_wrong_shop_times_and_purchase_age(self):
        for options in (dict(cell=0x3C), dict(day=None), dict(day=START),
                        dict(day=START - 0.25), dict(day=START + 0.125)):
            with self.subTest(options=options), self.assertRaises(ValueError):
                self.control.write_bytes(snapshot("control", **options))
                compare(*self.args)
        self.control.write_bytes(snapshot("control"))
        for days in (1.99, 2 - 1 / 65536, 2.125):
            self.purchase.write_bytes(snapshot(day=START - days))
            with self.assertRaises(ValueError):
                compare(*self.args, since="Save5")

    def test_entry_must_be_unmodified_stock_with_the_expected_placement(self):
        for bad in (snapshot("control", day=START), snapshot(day=START, cell=0x3C),
                    snapshot(day=START, full=(*FULL, "Extra.esp"))):
            self.start.write_bytes(bad)
            with self.assertRaises(ValueError):
                compare(*self.args)
        self.start.write_bytes(snapshot(day=START, deleted=False))
        self.assertEqual(compare(*self.args)["result"], "incomplete")
        self.start.write_bytes(snapshot(day=START))
        (self.data / "Skyrim.esm").write_bytes(plugin())
        self.assertIsNone(self.cli(2))

    def test_wrong_directory_slot_type_character_or_ambiguous_file(self):
        for index, value in ((1, self.hold.parent), (2, "Autosave1"), (3, self.start.parent),
                             (4, "Autosave2"), (5, self.control.parent), (6, "../Save9")):
            wrong = list(self.args)
            wrong[index] = value
            with self.assertRaises(ValueError):
                compare(*wrong)
        second = self.hold.parent / "Save9_12345678_Other.ess"
        second.write_bytes(self.hold.read_bytes())
        with self.assertRaises(ValueError):
            compare(*self.args)
        self.hold.unlink()
        with self.assertRaisesRegex(ValueError, "character"):
            compare(*self.args)
        self.assertIsNone(self.cli(2))

    def test_slot_replacement_and_truncation_rejected(self):
        def rotating(*args, **kwargs):
            row = inspect_save(*args, **kwargs)
            if PLUGINS["hold"].lower() in row["plugin_groups"][0]:
                self.start.write_bytes(b"rotated")
            return row

        with patch("riverwood_results.inspect_save", side_effect=rotating):
            with self.assertRaisesRegex(ValueError, "changed"):
                compare(*self.args)
        self.assertIsNone(self.cli(2))
