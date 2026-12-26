"""The optional plugin that makes enchanted gear rare, with invented lists and with those of the installed game."""

import contextlib
import copy
import io
import json
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from integration import esp, rare
from integration.build_counter import installed_game
from integration.esp import numbers
from records import Record, iter_records, profile


CHEST, SHOP, POCKET = 0x100, 0x101, 0x102  # Stock lists
SWORD, RING, BLADE = 0x200, 0x201, 0x202  # What they lead to
PLAN = {"dials": {"boxes": 90, "shops": 75}, "lists": {
    "000100": {"dial": "boxes", "of": 3, "rows": [1, 2]}, "000101": {"dial": "shops", "of": 2}}}


def stock(number, *goals, source="Skyrim.esm"):
    """A list of the stock game. Its rows have different levels, and one of them brings several pieces."""
    rows = [numbers(rare.ROW, 1 + 5 * i, 0, goal, 1 + (goal == SWORD), 0) for i, goal in enumerate(goals)]
    masters = () if source == "Skyrim.esm" else ("Skyrim.esm",)
    return Record(f"Skyrim.esm:{number:08X}", b"LVLI", source, masters, {
        b"EDID": [b"List%X\0" % number], b"OBND": [bytes(12)], b"LVLD": [b"\x19"], b"LVLF": [b"\1"],
        b"LLCT": [bytes([len(rows)])], b"LVLO": rows})


LISTS = {CHEST: stock(CHEST, SWORD, RING, BLADE), SHOP: stock(SHOP, RING, RING), POCKET: stock(POCKET, RING)}


def rows(record):
    return [struct.unpack("<" + rare.ROW, payload) for tag, payload in record.fields if tag == b"LVLO"]


def halves(contents):
    """The records of a finished plugin by number: its own, then the stock lists that it changes."""
    return ({row.id: row for row in contents.records if row.id >> 24},
            {row.id: row for row in contents.records if not row.id >> 24})


def with_dials_at_zero(contents):
    """The fields of every changed list as if each gate were its goal. Raises AssertionError if a gate does more."""
    own, changed = halves(contents)
    for record in changed.values():
        for i, (tag, payload) in enumerate(record.fields):
            level, _, form, count, _ = struct.unpack("<" + rare.ROW, payload) if tag == b"LVLO" else (0,) * 5
            if form in own:
                ((least, _, goal, one, _),) = rows(own[form])
                # A gate counts each piece by itself. A row with several would differ from the stock game even at 0
                if (least, one, count, own[form].first(b"LVLF")) != (1, 1, 1, b"\3"):
                    raise AssertionError(f"{own[form]} is no plain gate in {record}")
                record.fields[i] = tag, numbers(rare.ROW, level, 0, goal, count, 0)
    return {number: record.grouped() for number, record in changed.items()}


class MakeTests(unittest.TestCase):
    def made(self, plan=PLAN, lists=LISTS):
        return esp.load(rare.make(plan, lists).files()["SIRare.esp"])

    def test_every_gate_asks_the_dial_of_its_outlet(self):
        contents = self.made()
        own, changed = halves(contents)
        self.assertEqual({row.id & 0xFFFFFF: (row.name, row.first(b"FLTV"), row.first(b"FNAM"))
                          for row in own.values() if row.kind == b"GLOB"},
                         {0x800: ("SIRareBoxes", numbers("f", 90), b"s"),
                          0x801: ("SIRareShops", numbers("f", 75), b"s")})
        gates = {row.id & 0xFFFFFF: (row.number(b"LVLG") & 0xFFFFFF, row.number(b"LVLD"), rows(row)[0][2])
                 for row in own.values() if row.kind == b"LVLI"}
        self.assertEqual(gates, {0x810: (0x800, 90, RING), 0x811: (0x800, 90, BLADE), 0x812: (0x801, 75, RING)})
        self.assertEqual({number: [row[2] & 0xFFFFFF for row in rows(record)] for number, record in changed.items()},
                         {CHEST: [SWORD, 0x810, 0x811], SHOP: [0x812, 0x812]})

    def test_at_zero_the_stock_game_is_back(self):
        self.assertEqual(with_dials_at_zero(self.made()), {number: LISTS[number].fields for number in (CHEST, SHOP)})

    def test_needs_nothing_but_skyrim_and_no_script(self):
        self.assertEqual(self.made().masters, ("Skyrim.esm",))
        self.assertEqual(list(rare.make(PLAN, LISTS).files()), ["SIRare.esp"])  # No start list either

    def test_a_new_list_at_the_end_moves_no_number(self):
        longer = copy.deepcopy(PLAN)
        longer["dials"]["pockets"], longer["lists"]["000102"] = 95, {"dial": "pockets", "of": 1}
        before, after = ({row.id: row.name for row in self.made(plan).records} for plan in (PLAN, longer))
        self.assertEqual(before.items() - after.items(), set())
        self.assertEqual(sorted(after.keys() - before.keys()), [POCKET, 0x1000802, 0x1000813])

    def test_a_list_that_is_not_the_known_one_is_refused(self):
        for title, lists in (("longer", {SHOP: stock(SHOP, RING, RING, SWORD)}), ("gone", {}),
                             ("changed by another file", {SHOP: stock(SHOP, RING, RING, source="Update.esm")})):
            with self.subTest(title), self.assertRaisesRegex(ValueError, "another list 000101 than rare.json"):
                self.made(lists={CHEST: LISTS[CHEST], **lists})

    def test_the_command_packs_what_it_has_built(self):
        with tempfile.TemporaryDirectory() as folder:
            target, screen = Path(folder) / "new" / "SIRare.zip", io.StringIO()
            with patch.object(rare, "build", return_value={"SIRare.esp": b"rare"}) as build, patch(
                    "sys.argv", ["rare", "--game", folder, "--output", str(target)]), \
                    contextlib.redirect_stdout(screen):
                rare.main()
            build.assert_called_once_with(Path(folder) / "Data")
            with zipfile.ZipFile(target) as archive:
                self.assertEqual({name: archive.read(name) for name in archive.namelist()}, {"SIRare.esp": b"rare"})
            self.assertIn("Nothing was installed", screen.getvalue())


class InstalledGameTests(unittest.TestCase):
    """rare.json against the lists of the installed game."""

    @classmethod
    def setUpClass(cls):
        try:
            data = installed_game() / "Data"
            files = profile(data)
        except (OSError, ValueError) as error:
            raise unittest.SkipTest(f"needs the installed game: {error}")
        cls.plan = json.loads(rare.PLAN.read_text(encoding="utf-8"))
        cls.stock = {record.key: record for record in iter_records(files, {b"LVLI", b"WEAP", b"ARMO"})}
        cls.contents = esp.check(rare.build(data)["SIRare.esp"], data / "Skyrim.esm")

    def test_at_zero_the_stock_game_is_back(self):
        self.assertEqual(with_dials_at_zero(self.contents), {
            int(number, 16): self.stock[f"Skyrim.esm:00{number}"].fields for number in self.plan["lists"]})

    def test_nothing_but_enchanted_gear_lies_behind_a_gate(self):
        own, _ = halves(self.contents)
        for gate in (row for row in own.values() if row.kind == b"LVLI"):
            todo, seen = [f"Skyrim.esm:{rows(gate)[0][2]:08X}"], set()
            while todo:
                record = self.stock[todo.pop()]
                if record.key not in seen and record.kind == b"LVLI":
                    todo += [record.ref(int.from_bytes(row[4:8], "little")) for row in record.fields.get(b"LVLO", ())]
                elif record.kind != b"LVLI":
                    self.assertIn(b"EITM", record.fields, f"{record.key} behind {gate}")  # Its enchantment
                seen.add(record.key)


if __name__ == "__main__":
    unittest.main()
