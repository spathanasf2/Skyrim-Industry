"""Dear copies, price lines and the sums of the barter window."""

import mmap
from pathlib import Path
import struct
from struct import pack
import tempfile
import unittest

from integration import esp
from integration.build_counter import installed_game
from integration.esp import Form, Plugin, condition
from integration.price_ext import BUY, SELL, Entry, dear, entries, factors, goods, price_perk, shown, value
from records import Record
from tests.test_integration_esp import u32
from tests.test_map_sources import group, plugin as master_file, record


SHOP, THIRST = Form(0x000A01), Form(0x000A02)  # A faction and a global of an invented Skyrim.esm
MULTIPLIES_BY_A_SKILL = b"\x0e"


def stock(kind, number, **fields):
    """A record as records.py reads it from an invented Skyrim.esm."""
    fields = {tag.encode(): rows if isinstance(rows, list) else [rows] for tag, rows in fields.items()}
    return Record(f"Skyrim.esm:{number:08X}", kind, "Skyrim.esm", (), fields)


def hammer(**more):
    return stock(b"WEAP", 0x500, **{
        "EDID": b"Hammer\0", "OBND": bytes(12), "FULL": u32(77), "KWDA": u32(1, 2), "DESC": bytes(4),
        "DATA": pack("<IfH", 45, 9, 8), "DNAM": bytes(100), "CRDT": bytes(24), "VNAM": bytes(4), **more})


class CopyTests(unittest.TestCase):
    def test_a_copy_has_our_name_and_another_value(self):
        plugin = Plugin("Test.esp")
        for number, (percent, worth) in enumerate(((100, 45), (115, 52), (130, 59), (600, 270)), 0x800):
            row = plugin.records[dear(plugin, number, f"SIHammer{percent}", hammer(), "War Hammer", percent)]
            self.assertEqual((row.first(b"DATA"), row.first(b"FULL")), (pack("<IfH", worth, 9, 8), b"War Hammer\0"))
            self.assertEqual(row.first(b"DESC"), b"\0")
            self.assertEqual([tag for tag, _ in row.fields], list(hammer().fields))
            self.assertEqual(value(row.grouped()), worth)

    def test_what_a_copy_would_lose_is_refused(self):
        for more, message in (({"EITM": u32(9)}, "enchanted"), ({"VMAD": bytes(6)}, "scripted"),
                              ({"DESC": u32(5)}, "description"), ({"KWDA": [u32(1), u32(2)]}, "order")):
            with self.assertRaisesRegex(ValueError, message):
                dear(Plugin("Test.esp"), 0x800, "SIHammer", hammer(**more), "War Hammer", 115)

    def test_swords_are_found_through_all_lists_of_these_chests(self):
        def one(kind, number, *fields):
            return record(kind, number, b"".join(pack("<4sH", tag, len(row)) + row for tag, row in fields))

        def leads(number, *forms):
            return one(b"LVLI", number, *((b"LVLO", pack("<HHIHH", 1, 0, form, 1, 0)) for form in forms))

        data = master_file(
            group(b"WEAP", b"".join(one(b"WEAP", number, (b"KWDA", u32(3, word)), (b"DATA", pack("<IfH", 5, 1, 1)))
                                    for number, word in ((0x501, 7), (0x502, 7), (0x503, 7), (0x504, 8)))),
            group(b"LVLI", leads(0x601, 0x502, 0x602) + leads(0x602, 0x504, 0x601)),  # Each leads to the other
            group(b"CONT", one(b"CONT", 0x701, (b"CNTO", pack("<Ii", 0x601, 1)), (b"CNTO", pack("<Ii", 0x501, 2)))
                  + one(b"CONT", 0x702, (b"CNTO", pack("<Ii", 0x503, 1)))))
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "Skyrim.esm"
            path.write_bytes(data)
            found = goods(path, {0x504}, {0x701}, 7)
        self.assertEqual((list(found.records), found.sold), ([0x504], [0x501, 0x502]))


class PerkTests(unittest.TestCase):
    def test_a_line_has_the_bytes_of_the_official_files(self):
        plugin = Plugin("Test.esp")
        thirsty, here = condition("GetGlobalValue", THIRST, ">=", 150), condition("GetInFaction", SHOP)
        raw = price_perk(plugin, 0x800, "SIPrices", [Entry(SELL, 1.5, [thirsty], [here]), Entry(BUY, 0.5)])
        self.assertEqual(plugin.records[raw].fields[1:], [
            (b"DESC", b"\0"), (b"DATA", b"\0\0\1\1\1"),
            (b"PRKE", b"\2\0\0"), (b"DATA", b"\x3c\3\2"), (b"PRKC", b"\0"), thirsty, (b"PRKC", b"\1"), here,
            (b"EPFT", b"\1"), (b"EPFD", pack("<f", 1.5)), (b"PRKF", b""),
            (b"PRKE", b"\2\0\0"), (b"DATA", b"\x08\3\2"), (b"EPFT", b"\1"), (b"EPFD", pack("<f", 0.5)), (b"PRKF", b"")])
        self.assertEqual(entries(plugin.records[raw]), [Entry(SELL, 1.5, [thirsty], [here]), Entry(BUY, 0.5)])

    def test_what_the_window_could_not_use_is_refused(self):
        for line in (Entry(7, 1.5), Entry(SELL, 0), Entry(BUY, -1)):
            with self.assertRaisesRegex(ValueError, "SIPrices: a price is multiplied"):
                price_perk(Plugin("Test.esp"), 0x800, "SIPrices", [line])
        plugin = Plugin("Test.esp")
        row = plugin.records[price_perk(plugin, 0x800, "SIPrices", [Entry(SELL, 1.5)])]
        row.fields = [(tag, data[:1] + MULTIPLIES_BY_A_SKILL + data[2:] if data[:1] == b"\x3c" else data)
                      for tag, data in row.fields]
        with self.assertRaisesRegex(ValueError, "no plain price line"):
            entries(row)

    def test_perks_of_the_stock_game_are_written_the_same_way(self):
        try:
            path = installed_game() / "Data" / "Skyrim.esm"
        except (OSError, ValueError):
            self.skipTest("needs the installed game")
        # A trader who has prices of his own, a faction, and the perk that asks both people for their sex
        found = {}
        for row in lasting(path, b"PERK"):
            if row.id in (0x06BC37, 0x10F9DB, 0x058F75):
                raw = price_perk(plugin := Plugin("Test.esp"), 0x800, "SIAgain", entries(row))
                first = next(i for i, (tag, _) in enumerate(row.fields) if tag == b"PRKE")
                self.assertEqual(plugin.records[raw].fields[3:], row.fields[first:])
                found[row.id] = len(entries(row))
        self.assertEqual(found, {0x06BC37: 2, 0x10F9DB: 2, 0x058F75: 4})


def lasting(path, label):
    """The records of one kind in the stock master with their fields in file order, which records.py does not keep."""
    with path.open("rb") as stream, mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ) as data:
        start = at = 24 + struct.unpack_from("<I", data, 4)[0]
        while data[at + 8:at + 12] != label:
            at += struct.unpack_from("<I", data, at + 4)[0]
        return esp.load(data[:start] + data[at:at + struct.unpack_from("<I", data, at + 4)[0]]).records


class SumTests(unittest.TestCase):
    def test_what_was_asked_and_paid_in_the_running_game(self):
        for speech, worth, asked, paid in ((20, 25, 76, None), (20, 45, 137, 15), (15, 25, 78, 8), (15, 45, 140, 14),
                                           (15, 7, 22, 2), (15, 5, 16, 2)):
            buying, selling = factors(speech)
            self.assertEqual(shown(worth, buying), asked)
            self.assertEqual(shown(worth, selling, False) if paid else None, paid)

    def test_nobody_asks_less_or_pays_more_than_the_limits(self):
        self.assertEqual(factors(300), (1.05, 0.95))
        self.assertEqual(factors(15, buying=0.1, selling=10), (1.05, 1.0))
        self.assertAlmostEqual(factors(15, buying=4)[0], 12.42)  # Asking has no upper limit
        self.assertEqual((shown(0, 3), shown(0, 0.3, False)), (1, 0))  # Nothing is given away


if __name__ == "__main__":
    unittest.main()
