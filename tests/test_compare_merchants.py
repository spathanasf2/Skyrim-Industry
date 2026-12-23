"""Small synthetic plugins for the two merchant lookups. No game files required."""

import unittest
from struct import pack

from compare_merchants import APOTHECARY, ARCADIA, CARAVAN, GOLD, TARGETS, compare


def field(tag, data):
    return pack("<4sH", tag, len(data)) + data


def record(tag, form, data):
    return pack("<4sIII4xH2x", tag, len(data), 0, form, 44) + data


def plugin(entries, masters=(), slot=0):
    groups = {}
    for form, payload in entries:
        tag, name = TARGETS[form]
        data = field(b"EDID", name + b"\0") + payload
        groups.setdefault(tag, []).append(record(tag, slot << 24 | form, data))
    header = field(b"HEDR", pack("<fII", 1.7, len(entries) + len(groups), 2048))
    for name in masters:
        header += field(b"MAST", name + b"\0") + field(b"DATA", bytes(8))
    result = record(b"TES4", 0, header)
    for tag, records in groups.items():
        body = b"".join(records)
        result += pack("<4sI4s12x", b"GRUP", 24 + len(body), tag) + body
    return result


def inventory(*entries):
    return field(b"COCT", pack("<I", len(entries))) + b"".join(
        field(b"CNTO", pack("<Ii", item, count)) for item, count in entries
    )


def base(chance=0, omit=None):
    purse = (
        field(b"LVLD", bytes([chance]))
        + field(b"LVLF", b"\x03")
        + field(b"LLCT", b"\x01")
        + field(b"LVLO", pack("<H2xIH2x", 1, GOLD, 37))
    )
    entries = [
        (ARCADIA, inventory((APOTHECARY, 1))),
        (CARAVAN, inventory((0x1234, 7), (GOLD, 91), (0x5678, 99))),
        (APOTHECARY, purse),
        (GOLD, b""),
    ]
    return "Skyrim.esm", plugin([entry for entry in entries if entry[0] != omit])


def override(count):
    masters = (b"Other.esm", b"Skyrim.esm")
    # Same low ID in another master is unrelated. Stock and entry order can change.
    entries = [(CARAVAN, inventory((GOLD, 88), (1 << 24 | GOLD, count)))]
    return "Patch.esp", plugin(entries, masters, slot=1)


class MerchantComparisonTests(unittest.TestCase):
    def test_direct_and_list_amounts_come_from_records(self):
        result = compare([base()])
        self.assertEqual(result[ARCADIA]["configured_coins"], 37)
        self.assertEqual(result[CARAVAN]["configured_coins"], 91)
        self.assertEqual(result[CARAVAN]["sources"], ["Skyrim.esm"])
        self.assertEqual(result[ARCADIA]["list_sources"], ["Skyrim.esm"])
        self.assertEqual(result[CARAVAN]["gold_sources"], ["Skyrim.esm"])

    def test_agreeing_override_in_second_master_slot(self):
        result = compare([base(), override(91)])
        self.assertEqual(result[CARAVAN]["configured_coins"], 91)
        self.assertEqual(result[CARAVAN]["sources"], ["Skyrim.esm", "Patch.esp"])
        self.assertEqual(result[ARCADIA]["sources"], ["Skyrim.esm"])

    def test_conflicting_override(self):
        with self.assertRaises(ValueError):
            compare([base(), override(92)])

    def test_conditional_list(self):
        with self.assertRaises(ValueError):
            compare([base(chance=50)])

    def test_ambiguous_direct_gold_is_unresolved(self):
        entries = [(CARAVAN, inventory((GOLD, 91), (GOLD, 22)))]
        with self.assertRaises(ValueError):
            compare([base(), ("Patch.esp", plugin(entries, [b"Skyrim.esm"]))])

    def test_wrong_currency_identity(self):
        name, data = base()
        _, editor = TARGETS[GOLD]
        with self.assertRaises(ValueError):
            compare([(name, data.replace(editor, b"X" * len(editor)))])

    def test_missing_records(self):
        for form in TARGETS:
            with self.subTest(form=form), self.assertRaises(ValueError):
                compare([base(omit=form)])

    def test_invalid_or_truncated_plugin(self):
        name, data = base()
        for invalid in (b"FAKE" + data[4:], data[:-1]):
            with self.subTest(size=len(invalid)), self.assertRaises(ValueError):
                compare([(name, invalid)])
