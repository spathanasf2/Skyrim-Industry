"""Plugins are written record by record and read back strictly. Every example here is invented.

Expected bytes are put together with the helpers of the older one-off writers, so that a
mistake in the general writer cannot hide behind the same mistake in its own reader.
"""

import dataclasses
from decimal import Decimal
from pathlib import Path
import struct
from struct import pack
import tempfile
import unittest

import counter_plugin
from counter_plugin import _field as field, _record as record, _z as z
from integration import esp, navmesh
from integration.build_counter import installed_game
from integration.esp import (Alias, AliasOf, Attachment, Form, Fragments, Group, Plugin, Script, bounds, condition,
                             lamp, lock, model, numbers, on_compass, owner, pictures, portal, read_condition,
                             read_pictures, read_scripts, room, teleport, text, write_scripts)
from records import COMPRESSED, DELETED, iter_records
import riverwood_plugin
from tests.test_map_sources import group, plugin as master_file, record as master_record
from tests.test_riverwood_plugin import example_chest


GOLD, BOX, MARKER = "Skyrim.esm:0000000F", "Skyrim.esm:0009424C", "Skyrim.esm:00000034"
WORLD, STREETS = 0x01A26F, 0x01A270


def u32(*values):
    return pack(f"<{len(values)}I", *values)


def short(value):
    """Text as script fields store it: a 16-bit length, then the letters."""
    return pack("<H", len(value)) + value.encode()


def header(count, next_id, *masters, author="Tests"):
    body = field(b"HEDR", pack("<fII", 1.71, count, next_id)) + field(b"CNAM", z(author))
    body += b"".join(field(b"MAST", z(name)) + field(b"DATA", bytes(8)) for name in masters)
    return record(b"TES4", 0, body)


def read_files(kinds, *files):
    """Let records.py read invented files, given as (name, bytes) in load order."""
    with tempfile.TemporaryDirectory() as folder:
        paths = [Path(folder) / name for name, _ in files]
        for path, (_, data) in zip(paths, files):
            path.write_bytes(data)
        return list(iter_records(paths, kinds))


def sample():
    """Two rooms joined by doors, a filled box, a loose marker, a clerk, a quest and a menu."""
    plugin = Plugin("Sample.esp", author="Tests", description="Invented example")
    box = plugin.add(b"CONT", 0x801, "SampleBox", [
        bounds((-1, -1, 0), (1, 1, 2)), (b"FULL", text("Box")), model(r"Clutter\Box.nif"),
        (b"COCT", numbers("I", 1)), (b"CNTO", numbers("Ii", plugin.ref(GOLD), 5)), (b"DATA", bytes(5))])
    menu = plugin.message(0x802, "SampleMenu", "Coin: %.0f", ("Deposit", "Leave"), "Counter")
    shop, cellar = plugin.interior(0x810, "SampleShop", "Shop"), plugin.interior(0x829, "SampleCellar")
    door = plugin.ref("Skyrim.esm:00031897")
    for cell, number, other in (shop, 0x820, 0x821), (cellar, 0x821, 0x820):
        plugin.place(cell, number, door, (0, 0, 0), persistent=True,
                     extra=[teleport(plugin.own(other), (1, 2, 3))])
    plugin.place(shop, 0x822, plugin.ref(MARKER), (0, 64, 0))
    vault = plugin.place(shop, 0x823, box, (0, 0, 64), (0, 0, 3.14), persistent=True, scale=1.5,
                         editor_id="Vault", scripts=[Script("SampleVault", {"Menu": menu})],
                         extra=[lock(50), owner(plugin.ref(GOLD))])
    plugin.place(shop, 0x824, plugin.ref("Skyrim.esm:00013BB9"), (8, 8, 0), kind=b"ACHR", persistent=True)
    player = Alias(0, "Player", plugin.ref(esp.PLAYER), (Script("SamplePlayer"),))
    plugin.quest(0x800, "SampleQuest", [Script("SampleBank", {"Vault": vault, "Rate": .5, "Days": [1, 2]})],
                 [player], start=True, once=True)
    return plugin


def needed(kind, *fields):
    """These fields after all others that such a record cannot go without. Those hold zeros."""
    given = {tag for tag, _ in fields}
    rows = [(tag, b"\0" if tag in (b"DESC", b"CNAM") and kind in (b"MESG", b"BOOK", b"PERK", b"WEAP")
             else bytes(esp.SIZES.get((kind, tag), 12 if tag == b"OBND" else 4)))
            for tag in esp.NEEDED.get(kind, ()) if tag not in given]
    return [*rows, *fields]


def put(plugin, kind, form, name, *fields):
    """Add a record of any kind with little in it but these fields."""
    if kind == b"CELL":
        return plugin.interior(form, name, fields=[(b"DATA", b"\1\0"), *fields])
    if kind in (b"REFR", b"ACHR"):
        cell = plugin.interior(form + 0x100, name + "Room")
        return plugin.place(cell, form, plugin.ref(BOX), (0, 0, 0), kind=kind, extra=fields, persistent=True)
    if kind == b"DIAL":
        return plugin.topic(form, name, [row for row in needed(kind, *fields) if row[0] != b"TIFC"])
    if kind == b"INFO":
        return plugin.answer(put(plugin, b"DIAL", form + 0x100, name + "Topic"), form, fields)
    return plugin.add(kind, form, name, needed(kind, *fields))


def single(kind, *fields):
    """A plugin with little more than one record of this kind."""
    plugin = Plugin("Mine.esp")
    put(plugin, kind, 0x800, "Thing", *fields)
    return plugin.data()


def damaged(change, miscount=0):
    """The sample after a change to its contents. Its header counts what is left, plus miscount."""
    def count(items):
        return sum(1 + count(getattr(item, "items", ())) for item in items)

    found = esp.load(sample().data())
    change(found, {row.id & 0xFFFFFF: row for row in found.records})
    found.header.fields[0] = b"HEDR", pack("<fII", 1.71, count(found.groups) + miscount, 0x830)
    return esp.dump(found)


def replace(row, tag, payload):
    """Exchange the payload of one field, or drop the field if payload is None."""
    row.fields[:] = [(name, payload if name == tag else old) for name, old in row.fields
                     if name != tag or payload is not None]


class ExistingPluginTests(unittest.TestCase):
    """The two older writers and this one have to agree on every byte."""

    def test_counter_plugin_is_rebuilt(self):
        plugin = Plugin(counter_plugin.PLUGIN, author="Codex",
                        description="Skyrim Industry - isolated custody trial")
        plugin.add(b"CONT", 0x801, "SICounterVault", [
            bounds((-15, -10, 0), (15, 10, 15)), (b"FULL", text("Test vault")), model(counter_plugin.BOX),
            (b"DATA", numbers("Bf", 0, 0))])
        plugin.quest(0x800, "SICounter", [Script(counter_plugin.SCRIPT)], once=True, priority=10)
        plugin.message(0x802, "SICounterMenu", counter_plugin.PROMPT, counter_plugin.BUTTONS,
                       "Skyrim Industry | Test counter")
        self.assertEqual(plugin.data(), counter_plugin.plugin_bytes())
        self.assertEqual(list(plugin.files()), [counter_plugin.PLUGIN])  # Nothing starts by itself

    def test_riverwood_plugins_are_rebuilt(self):
        chest, = read_files({b"CONT"}, ("Skyrim.esm", master_file()),
                            ("Update.esm", master_file(example_chest(), masters=["Skyrim.esm"])))
        for mode, name in riverwood_plugin.PLUGINS.items():
            changes = {b"FULL": [text(riverwood_plugin.LABEL)]}
            if mode == "hold":
                changes[b"DATA"] = [bytes(5)]
            plugin = Plugin(name, ("Skyrim.esm", "Update.esm"), "Codex", "Riverwood stock test")
            self.assertEqual(plugin.override(chest, changes), 0x78C0C)
            self.assertEqual(plugin.data(), riverwood_plugin.plugin_bytes(chest, mode))


class NumberTests(unittest.TestCase):
    def test_raw_ids_follow_the_order_of_the_masters(self):
        plugin = Plugin("Mine.esp", ("Skyrim.esm", "Dragonborn.esm"))
        self.assertEqual([plugin.ref("Skyrim.esm:0009424C"), plugin.ref("dragonborn.ESM:00020a41"),
                          plugin.ref("Mine.esp:00000801"), plugin.own(0x801)],
                         [0x0009424C, 0x01020A41, 0x02000801, 0x02000801])

    def test_many_masters_keep_their_places(self):
        names = [f"Master{number}.esm" for number in range(25)]
        plugin = Plugin("Mine.esp", (name for name in names))  # Any sequence will do, even one that ends
        self.assertEqual(repr(plugin.add(b"KYWD", 0x800, "W")), "Form(0x19000800)")
        self.assertEqual(plugin.ref("Master24.esm:00000801"), 0x18000801)
        self.assertEqual(esp.load(plugin.data()).masters, tuple(names))
        crowded = Plugin("Mine.esp", [f"Master{number}.esm" for number in range(256)])
        crowded.add(b"KYWD", 0x800, "Word")
        with self.assertRaises(ValueError):  # A raw ID has one byte for the file
            crowded.data()

    def test_forms_of_unlisted_files_and_misspelled_keys_are_refused(self):
        plugin = Plugin("Mine.esp", ("Skyrim.esm", "Dragonborn.esm"))
        for key in ("Dawnguard.esm:00000801", "Skyrim.esm:9424C", "Skyrim.esm:0109424C",
                    "Skyrim.esm:0009424G", "0009424C", ""):
            with self.subTest(key), self.assertRaises(ValueError):
                plugin.ref(key)

    def test_only_free_numbers_can_be_chosen(self):
        plugin = Plugin("Mine.esp")
        for number in (0, 0x7FF, 0xFFFFFF, 0x01000800, -1, True, 2048.0, "800"):
            with self.subTest(number), self.assertRaises(ValueError):
                plugin.add(b"KYWD", number, "Word")
        self.assertEqual(plugin.add(b"KYWD", 0xFFFFFE, "Word"), 0x01FFFFFE)
        self.assertEqual(plugin.data(), header(2, 0xFFFFFF, "Skyrim.esm", author="") + group(
            b"KYWD", record(b"KYWD", 0x01FFFFFE, field(b"EDID", z("Word")))))

    def test_number_and_editor_id_are_used_once(self):
        plugin = Plugin("Mine.esp")
        cell = plugin.interior(0x800, "Room")
        plugin.place(cell, 0x801, plugin.ref(BOX), (0, 0, 0), editor_id="Vault")
        for form, name in ((0x800, "Other"), (0x801, "Other"), (0x802, "Vault"), (0x802, "rOOM")):
            with self.subTest(name, form=form), self.assertRaises(ValueError):
                plugin.add(b"KYWD", form, name)
        plugin.add(b"KYWD", 0x802, "Other")  # The failed attempts left nothing behind
        self.assertEqual(len(esp.load(plugin.data()).records), 3)

    def test_names_of_files_and_records_are_checked(self):
        for name, masters in (("Mine.esm", ()), ("Mods/Mine.esp", ()), ("Mine", ()),
                              ("Mine.esp", ("mine.ESP",)), ("Mine.esp", ("Skyrim.esm", "skyrim.esm")),
                              ("Mine.esp", ("C:\\Skyrim.esm",)), ("M\u00fcll.esp", ())):
            with self.subTest(name, masters=masters), self.assertRaises(ValueError):
                Plugin(name, masters)
        Plugin("It's Mine - 2.ESP", ("UPDATE.ESM", "ccBGSSSE001-Fish.esm", "Light.esl"))
        for name in ("", "Two words", "1st", "T\u00fcr", "A\0"):
            with self.subTest(name), self.assertRaises(ValueError):
                Plugin("Mine.esp").add(b"KYWD", 0x800, name)
        for names in ({"author": "a" * 512}, {"description": "a" * 512}):  # The game would cut these
            with self.assertRaises(ValueError):
                Plugin("Mine.esp", **names)
        data = Plugin("Mine.esp", author="a" * 511, description="b" * 511).data()
        self.assertEqual([len(payload) for _, payload in esp.load(data).header.fields[1:3]], [512, 512])


class PayloadTests(unittest.TestCase):
    def test_unfit_values_are_refused(self):
        nan, endless = float("nan"), float("inf")
        attempts = [
            lambda: text("caf\u00e9"), lambda: text("a\0b"), lambda: lock(40), lambda: teleport(1, (0, 0)),
            lambda: numbers("B", 256), lambda: numbers("I", -1), lambda: numbers("H", 1.5),
            lambda: numbers("f", nan), lambda: numbers("f", endless), lambda: numbers("f", 1e39),
            lambda: numbers("f", Decimal("nan")), lambda: teleport(1, (0, 0, 0), (0, 0, 6.284)),
            lambda: numbers("2I", 1), lambda: bounds((1, 0, 0), (0, 1, 1)), lambda: bounds((0, 0), (1, 1)),
            lambda: bounds((0, 0, 0), (40000, 1, 1)), lambda: model(r"meshes\Clutter\Box.nif"),
            lambda: model(r"Data\Clutter\Box.nif"),
            lambda: model("Clutter/Box.nif"), lambda: model(r"C:\Box.nif"), lambda: model(r"\Box.nif"),
            lambda: model(r"Clutter\Box.dds"), lambda: lamp(-1, (0, 0, 0), 1), lambda: lamp(9, (256, 0, 0), 1),
            lambda: lamp(9, (0, 0, 0), nan), lambda: pictures([("Schild:\u00fc", 0, 1)]), lambda: portal(1, 0x10000),
            lambda: on_compass("Caf\u00e9", 3, 1, 9), lambda: on_compass("Inn", 3, 1, endless)]
        for number, attempt in enumerate(attempts):
            with self.subTest(number), self.assertRaises(ValueError):
                attempt()

    def test_doors_locks_and_boxes_have_the_official_layout(self):
        self.assertEqual(teleport(0x801, (1, 2, 3)), (b"XTEL", pack("<I6fI", 0x801, 1, 2, 3, 0, 0, 0, 0)))
        self.assertEqual([lock(level) for level in (1, 25, 50, 75, 100, 255)],
                         [(b"XLOC", u32(level) + bytes(16)) for level in (1, 25, 50, 75, 100, 255)])
        self.assertEqual(lock(50, 0x801), (b"XLOC", u32(50, 0x801) + bytes(12)))
        self.assertEqual(bounds((-1, 0, 0), (1, 0, 9)), (b"OBND", pack("<6h", -1, 0, 0, 1, 0, 9)))

    def test_signs_lamps_and_places_have_the_official_layout(self):
        self.assertEqual(lamp(360, (250, 197, 118), 1.5), [
            (b"DATA", pack("<iI4BI6fIf", -1, 360, 250, 197, 118, 0, 9, 1, 90, 1, .3333, .2, 8, 0, 0)),
            (b"FNAM", pack("<f", 1.5))])
        self.assertEqual(on_compass("Inn", 3, 0x801, 500), [  # Hidden until somebody comes near
            (b"XMRK", b""), (b"FNAM", b"\0"), (b"FULL", b"Inn\0"), (b"TNAM", b"\3\0"), (b"XRDS", pack("<f", 500)),
            (b"XLKR", u32(0, 0x801))])
        self.assertEqual(portal(0x802, 7), (b"XNDP", pack("<IHH", 0x802, 7, 0)))

    def test_pictures_for_parts_of_a_mesh_come_back(self):
        rows = [("Sign:8", 1, Form(0x01000801)), ("Back", 0, Form(0x01000802))]
        tag, payload = pictures(rows)
        self.assertEqual((tag, payload), (b"MODS", b"".join((
            u32(2, 6), b"Sign:8", u32(0x01000801, 1), u32(4), b"Back", u32(0x01000802, 0)))))
        self.assertEqual(read_pictures(payload), rows)
        for damaged in (*(payload[:end] for end in range(len(payload))), payload + b"\0"):
            with self.subTest(len(damaged)), self.assertRaises(ValueError):
                read_pictures(damaged)

    def test_room_takes_its_light_from_a_template_or_glows_grey(self):
        """Fog from 0 to 0 is no fog. The Shrine of Mehrunes Dagon has the same values."""
        grey, black = b"\x80\x80\x80\0", bytes(4)
        for given, template, inherited in (((), 0, 0), ((0x6175D,), 0x6175D, 0x7FF)):
            light = b"".join((
                grey, black, black, pack("<2f2i", 0, 0, 0, 0),  # All around, sun, fog, its range, angles
                pack("<3f", 0, 0, 1), grey * 6, black, pack("<f", 1),  # Fade, clip, fog power, six sides
                black, pack("<3f", 1, 0, 0), u32(inherited)))  # Far fog, its limit, reach of lamps
            self.assertEqual(room(*given), [(b"DATA", b"\1\0"), (b"XCLL", light), (b"LTMP", u32(template)),
                                            (b"XCLW", bytes(4))])


class ScriptTests(unittest.TestCase):
    def test_every_type_of_property_has_the_official_layout(self):
        rows = {
            "Box": (Form(0x01000800), 1, pack("<HhI", 0, -1, 0x01000800)),
            "Nothing": (Form(0), 1, pack("<HhI", 0, -1, 0)),
            "Clerk": (AliasOf(0x01000801, 3), 1, pack("<HhI", 0, 3, 0x01000801)),
            "Tag": ("quiet", 2, short("quiet")), "Debt": (-2, 3, pack("<i", -2)),
            "Rate": (.5, 4, pack("<f", .5)), "Open": (True, 5, b"\1"), "Shut": (False, 5, b"\0"),
            "Boxes": ([Form(1), Form(2)], 11, pack("<IHhIHhI", 2, 0, -1, 1, 0, -1, 2)),
            "Tags": (["a", ""], 12, u32(2) + short("a") + short("")),
            "Days": ([1, -1], 13, pack("<Iii", 2, 1, -1)), "Rates": ([.5], 14, pack("<If", 1, .5)),
            "Flags": ([True, False, True], 15, u32(3) + b"\1\0\1")}
        attached = Attachment([Script("Bank", {name: value for name, (value, _, _) in rows.items()})])
        body = b"".join(short(name) + bytes([kind, 1]) + payload for name, (_, kind, payload) in rows.items())
        expected = pack("<hhH", 5, 2, 1) + short("Bank") + b"\0" + pack("<H", len(rows)) + body
        self.assertEqual(write_scripts(b"CONT", attached), expected)
        found = read_scripts(b"CONT", expected)
        self.assertEqual(found, attached)
        self.assertEqual([type(value) for value in found.scripts[0].properties.values()],
                         [type(value) for value, _, _ in rows.values()])

    def test_scripts_of_an_alias_follow_an_empty_list_of_fragments(self):
        one = pack("<hhH", 5, 2, 1)
        expected = (one + short("Bank") + bytes(3) + b"\2" + pack("<H", 0) + short("") + pack("<H", 1)
                    + pack("<HhI", 0, 4, 0x01000800) + one + short("Player") + bytes(3))
        attached = Attachment([Script("Bank")], aliases=[(AliasOf(0x01000800, 4), [Script("Player")])])
        self.assertEqual(write_scripts(b"QUST", attached), expected)
        found = read_scripts(b"QUST", expected)
        self.assertEqual((found.scripts, found.aliases), (attached.scripts, attached.aliases))
        self.assertEqual(found.fragments, Fragments())
        start = expected.rindex(one)
        for bad in (expected[:start - 6] + b"\xff\xff" + expected[start - 4:],  # No alias number
                    expected[:start] + b"\4" + expected[start + 1:]):  # Another layout inside the same field
            with self.assertRaises(ValueError):
                read_scripts(b"QUST", bad)

    def test_fragments_of_every_kind_survive(self):
        call = short("Code") + short("Fragment_0")
        rows = {
            b"INFO": (b"\2\1" + short("Code") + b"\1" + call, 1, [(1,)]),
            b"PACK": (b"\2\5" + short("Code") + b"\1" + call + b"\1" + call, 5, [(1,), (1,)]),
            b"SCEN": (b"\2\2" + short("Code") + b"\1" + call + pack("<HBBhbB", 1, 2, 7, 0, 0, 1) + call, 2,
                      [(1,), (2, 7, 0, 0, 1)]),
            b"PERK": (b"\2" + short("Code") + pack("<HHhB", 1, 3, 0, 1) + call, 0, [(3, 0, 1)]),
            b"QUST": (b"\2\1\0" + short("Code") + pack("<HhiB", 20, 0, 0, 1) + call + b"\0\0", 0,
                      [(20, 0, 0, 1)])}
        for kind, (section, events, calls) in rows.items():
            with self.subTest(kind):
                payload = pack("<hhH", 5, 2, 0) + section
                found = read_scripts(kind, payload)
                expected = Fragments("Code", events, [(numbers, "Code", "Fragment_0") for numbers in calls])
                self.assertEqual(found.fragments, expected)
                self.assertEqual(write_scripts(kind, found), payload)
                for end in range(len(payload)):
                    if end != 6:  # The field is also complete without this section
                        with self.assertRaises(ValueError):
                            read_scripts(kind, payload[:end])
                with self.assertRaises(ValueError):
                    read_scripts(kind, payload[:6] + b"\3" + payload[7:])

    def test_older_layout_and_removed_properties_survive(self):
        payload = (pack("<hhH", 4, 1, 1) + short("Old") + b"\1" + pack("<H", 1) + short("Box") + b"\1\3"
                   + pack("<IhH", 0x800, -1, 0))
        found = read_scripts(b"REFR", payload)
        self.assertEqual(found.scripts, [Script("Old", {"Box": Form(0x800)}, 1, ("Box",))])
        self.assertEqual(write_scripts(b"REFR", found), payload)

    def test_damaged_script_fields_are_refused(self):
        def one(kind, payload, status=1, name="P"):
            return short(name) + bytes([kind, status]) + payload

        def script(*rows):
            return pack("<hhH", 5, 2, 1) + short("S") + b"\0" + pack("<H", len(rows)) + b"".join(rows)

        good = script(one(3, u32(1)))
        read_scripts(b"CONT", good)
        for end in range(len(good)):
            with self.subTest(end), self.assertRaises(ValueError):
                read_scripts(b"CONT", good[:end])
        for bad in (good + b"\0", b"\6" + good[1:], good[:2] + b"\3" + good[3:], script(one(6, u32(1))),
                    script(one(0, b"")), script(one(13, u32(0))), script(one(13, u32(9, 1))),
                    script(one(5, b"\2")), script(one(3, u32(1), status=2)),
                    script(one(3, u32(1)), one(3, u32(2))),
                    script(one(4, pack("<f", float("nan")))), script(one(1, pack("<HhI", 9, -1, 1))),
                    script(one(2, b"\2\0\xc3\xa9")),
                    script(one(21, u32(1, 1) + pack("<HhI", 0, -1, 1))),  # A list of lists
                    good + b"\2\0\0"):  # Fragments on a box
            with self.subTest(bad), self.assertRaises(ValueError):
                read_scripts(b"CONT", bad)

    def test_values_that_no_property_can_hold_are_refused(self):
        for value in ([], [1, "a"], [1, True], [[1]], None, b"a", 2**31, -2**31 - 1, 1e39, float("nan"),
                      "caf\u00e9", AliasOf(0x800, -1), AliasOf(0x800, 40000)):
            with self.subTest(value), self.assertRaises(ValueError):
                write_scripts(b"CONT", Attachment([Script("S", {"P": value})]))

    def test_scripts_and_their_properties_need_names_that_the_game_can_find(self):
        for rows in ([Script("A"), Script("a")], [Script("")], [Script("Bank.psc")], [Script("My Bank")],
                     *([Script("A", row)] for row in ({"Gold": 1, "gold": 2}, {"": 1}, {"My Gold": 1}))):
            for scripts, aliases in ((rows, ()), ((), [Alias(0, "Player", 0x14, tuple(rows))])):
                with self.subTest(rows), self.assertRaises(ValueError):
                    Plugin("Mine.esp").quest(0x800, "Mine", scripts, aliases)
        with self.assertRaises(ValueError):
            Plugin("Mine.esp").add(b"CONT", 0x800, "Box", scripts=[Script("SIBank.psc")])

    def test_fragments_need_a_fitting_record(self):
        call = (1,), "Code", "Fragment_0"
        for kind, attached in ((b"CONT", Attachment(fragments=Fragments())),
                               (b"INFO", Attachment(aliases=[(AliasOf(1, 0), [])])),
                               (b"INFO", Attachment(fragments=Fragments("Code", 3, [call]))),
                               (b"INFO", Attachment(fragments=Fragments("Code", 1, [call, call]))),
                               (b"QUST", Attachment(fragments=Fragments("Code", 1, [call])))):
            with self.subTest(kind, attached=attached), self.assertRaises(ValueError):
                write_scripts(kind, attached)


class ConditionTests(unittest.TestCase):
    def test_conditions_have_the_official_layout(self):
        gold, purse, quest = Form(0xF), Form(0x01000801), Form(0x01000802)
        player = Form(0x14)
        for made, expected in (
                (condition("GetDead"), pack("<IfH2xIIIIi", 0, 1, 46, 0, 0, 0, 0, -1)),
                (condition("GetCurrentTime", compare="<", value=8.5, either=True),
                 pack("<IfH2xIIIIi", 4 << 5 | 1, 8.5, 18, 0, 0, 0, 0, -1)),
                (condition("GetItemCount", gold, ">=", purse, of=player),
                 pack("<IIH2xIIIIi", 3 << 5 | 4, 0x01000801, 47, 0xF, 0, 2, 0x14, -1)),
                (condition("GetStageDone", quest, "!=", 0, second=20),
                 pack("<IfH2xIIIIi", 1 << 5, 0, 59, 0x01000802, 20, 0, 0, -1)),
                (condition("GetIsAliasRef", 3), pack("<IfH2xIIIIi", 0, 1, 566, 3, 0, 0, 0, -1)),
                (condition("GetIsAliasRef", 0), pack("<IfH2xIIIIi", 0, 1, 566, 0, 0, 0, 0, -1)),
                (condition("GetActorValue", 73, "==", 2), pack("<IfH2xIIIIi", 0, 2, 14, 73, 0, 0, 0, -1)),
                (condition("GetCrimeGold", compare=">", value=40),
                 pack("<IfH2xIIIIi", 2 << 5, 40, 459, 0, 0, 0, 0, -1)),
                (condition("GetRelationshipRank", player, "<=", -1),
                 pack("<IfH2xIIIIi", 5 << 5, -1, 403, 0x14, 0, 0, 0, -1))):
            self.assertEqual(made, (b"CTDA", expected))

    def test_every_condition_is_read_back(self):
        for name, (_, kinds) in esp.FUNCTIONS.items():
            first = 7 if b"#" in kinds else Form(0x500) if kinds else 0
            for compare in esp.COMPARE:
                for value, of, either in ((-2.5, 0, False), (Form(0x501), Form(0x14), True)):
                    given = name, first, compare, value, 30 if name == "GetStageDone" else None, of, either
                    with self.subTest(given):
                        found = read_condition(condition(*given)[1])
                        self.assertEqual(found, given)
                        self.assertEqual([type(item) for item in found], [type(item) for item in given])
        self.assertEqual([test(1, 2) for test in esp.COMPARE.values()], [False, True, False, False, True, True])

    def test_conditions_that_ask_nothing_or_nobody_are_refused(self):
        form = Form(0x500)
        for given in (("GetWeather", form), ("getdead",), ("GetDead", 0, "="), ("GetDead", form), ("GetDead", 1),
                      ("GetInFaction",), ("GetInFaction", Form(0)), ("GetInFaction", 0x500), ("GetIsAliasRef", form),
                      ("GetIsAliasRef", -1), ("GetStageDone", form), ("GetStage", form, "==", 1, 20),
                      ("GetDead", 0, "==", float("nan")), ("GetDead", 0, "==", 1, None, 0x14)):
            with self.subTest(given), self.assertRaises(ValueError):
                condition(*given)

    def test_or_joins_neighbours(self):
        """The last one can wait for a neighbour that never comes, as in some official packages."""
        for joined, sizes in (((), []), ((0,), [1]), ((1,), [1]), ((0, 0), [1, 1]), ((1, 0, 1, 1, 0, 0), [2, 3, 1]),
                              ((0, 1), [1, 1])):
            rows = [(n, bool(either)) for n, either in enumerate(joined)]
            found = esp.blocks(iter(rows))
            self.assertEqual([len(block) for block in found], sizes)
            self.assertEqual([row for block in found for row in block], rows)

    def test_what_others_ask_is_told_apart(self):
        """The official files also ask targets and aliases, and use functions that are missing here."""
        def read(how=0, function=71, first=5, run=0, of=0):
            return read_condition(pack("<IfH2xIIIIi", how, 1, function, first, 6, run, of, -1))

        self.assertEqual(read(), ("GetInFaction", Form(5), "==", 1, None, 0, False))
        self.assertEqual(read(function=9999), (9999, 5, "==", 1, None, 0, False))
        for given in (dict(run=1), dict(run=5), dict(how=16)):  # The target, an alias, and the two exchanged
            self.assertIsNone(read(**given)[5])
        for how in (2, 8):  # The number of an alias or of a value in a package
            self.assertNotIsInstance(read(how)[1], Form)
        with self.assertRaisesRegex(ValueError, "unknown comparison"):
            read(6 << 5)

    def test_a_wrong_kind_of_record_in_a_condition_is_refused(self):
        def build(kind, target, *given, **more):
            plugin = Plugin("Mine.esp")
            form = put(plugin, target, 0x8F0, "Target") if target else Form(0x010008F0)
            row = condition(*(form if item == "it" else item for item in given),
                            **{key: form if item == "it" else item for key, item in more.items()})
            if kind == b"QUST":
                plugin.quest(0x800, "Thing", conditions=[row])
            else:
                put(plugin, kind, 0x800, "Thing", row)
            return plugin.data()

        for function, right in {
                "GetItemCount": b"MISC", "GetIsID": b"NPC_", "GetGlobalValue": b"GLOB", "GetInFaction": b"FACT",
                "GetFactionRank": b"FACT", "GetCrimeGold": b"FACT", "GetCrimeGoldViolent": b"FACT",
                "GetCrimeGoldNonviolent": b"FACT", "GetStage": b"QUST", "GetQuestRunning": b"QUST",
                "GetQuestCompleted": b"QUST", "GetInCell": b"CELL", "GetInCurrentLoc": b"LCTN",
                "GetInWorldspace": b"WRLD", "LocationHasKeyword": b"KYWD", "HasKeyword": b"KYWD",
                "HasLinkedRef": b"KYWD", "GetDeadCount": b"NPC_", "GetRelationshipRank": b"ACHR",
                "GetIsVoiceType": b"VTYP"}.items():
            for kind in (b"PACK", b"INFO", b"QUST"):
                with self.subTest(function, asked_by=kind):
                    if right != b"WRLD":  # No world can be made here
                        build(kind, right, function, "it")
                    for wrong, reason in ((b"REFR", "wrong sort of record"), (b"RACE", "wrong sort of record"),
                                          (b"", "missing form 010008F0")):
                        with self.assertRaisesRegex(ValueError, reason):
                            build(kind, wrong, function, "it")
        with self.assertRaisesRegex(ValueError, "LVLI .* wrong sort of record there. Expected ARMO, .*, FLST$"):
            build(b"INFO", b"LVLI", "GetItemCount", "it")  # Nobody holds a list, only what the game picked from it
        for more, right in (({"value": "it"}, b"GLOB"), ({"of": "it"}, b"ACHR")):
            build(b"INFO", right, "GetDead", **more)
            for wrong in (b"NPC_", b""):
                with self.subTest(more, wrong=wrong), self.assertRaisesRegex(ValueError, "wrong sort|missing"):
                    build(b"INFO", wrong, "GetDead", **more)


class QuestAndMessageTests(unittest.TestCase):
    def test_quest_that_follows_the_player_has_the_official_fields(self):
        plugin = Plugin("Mine.esp")
        player = Alias(0, "Player", plugin.ref(esp.PLAYER), (Script("MyPlayer"),))
        clerk = Alias(3, "Clerk", plugin.ref("Skyrim.esm:0001A67C"), flags=2, packages=(plugin.ref(
            "Skyrim.esm:0002C92A"),))
        quest = plugin.quest(0x800, "MyQuest", [Script("MyBank")], [player, clerk], start=True, once=True,
                             priority=60, name="The Bank")
        row, = esp.check(plugin.data()).records
        self.assertEqual((row.kind, row.id, row.flags, row.version, row.groups),
                         (b"QUST", quest, 0, 44, ((esp.TOP, b"QUST"),)))
        self.assertEqual([item for item in row.fields if item[0] != b"VMAD"], [
            (b"EDID", b"MyQuest\0"), (b"FULL", b"The Bank\0"), (b"DNAM", pack("<HBBII", 0x111, 60, 0, 0, 0)),
            (b"NEXT", b""), (b"ANAM", u32(4)),
            (b"ALST", u32(0)), (b"ALID", b"Player\0"), (b"FNAM", u32(0)), (b"ALFR", u32(0x14)),
            (b"VTCK", bytes(4)), (b"ALED", b""),
            (b"ALST", u32(3)), (b"ALID", b"Clerk\0"), (b"FNAM", u32(2)), (b"ALFR", u32(0x1A67C)),
            (b"ALPC", u32(0x2C92A)), (b"VTCK", bytes(4)), (b"ALED", b"")])
        self.assertEqual(read_scripts(b"QUST", row.first(b"VMAD")).aliases,
                         [(AliasOf(quest, 0), [Script("MyPlayer")])])

    def test_plain_quest_neither_starts_nor_runs_once(self):
        plugin = Plugin("Mine.esp")
        plugin.quest(0x800, "MyQuest")
        self.assertEqual(esp.load(plugin.data()).records[0].fields, [
            (b"EDID", b"MyQuest\0"), (b"DNAM", bytes(12)), (b"NEXT", b""), (b"ANAM", u32(0))])

    def test_scripts_of_an_alias_need_no_script_on_the_quest(self):
        plugin = Plugin("Mine.esp")
        quest = plugin.quest(0x800, "MyQuest", aliases=[Alias(0, "Player", 0x14, (Script("MyPlayer"),))])
        found = read_scripts(b"QUST", esp.load(plugin.data()).records[0].first(b"VMAD"))
        self.assertEqual((found.scripts, found.aliases), ([], [(AliasOf(quest, 0), [Script("MyPlayer")])]))

    def test_conditions_and_figures_of_a_quest_stand_ahead_of_its_aliases(self):
        plugin = Plugin("Mine.esp")
        figure, person = put(plugin, b"GLOB", 0x801, "Figure"), put(plugin, b"NPC_", 0x802, "Clerk")
        rows = [condition("GetIsID", person, either=True), condition("GetDead", value=0)]
        player = Alias(0, "Player", plugin.ref(esp.PLAYER))
        plugin.quest(0x800, "Talk", aliases=[player], conditions=rows, shows=[figure])
        found = esp.load(plugin.data()).records[-1]
        self.assertEqual(found.fields[1:7], [(b"DNAM", bytes(12)), (b"QTGL", u32(figure)), *rows, (b"NEXT", b""),
                                             (b"ANAM", u32(1))])

    def test_an_alias_needs_its_own_number_and_a_reference(self):
        for aliases in ([Alias(1, "A", 0x14), Alias(1, "B", 0x14)], [Alias(0, "Nobody", 0)]):
            with self.subTest(aliases), self.assertRaises(ValueError):
                Plugin("Mine.esp").quest(0x800, "MyQuest", aliases=aliases)

    def test_aliases_may_come_from_any_sequence(self):
        found = []
        for aliases in ([Alias(0, "A", 0x14)], (Alias(0, "A", 0x14) for _ in range(1))):
            plugin = Plugin("Mine.esp")
            plugin.quest(0x800, "MyQuest", aliases=aliases)
            found.append(plugin.data())
        self.assertEqual(*found)

    def test_list_names_only_the_own_quests_that_start_by_themselves(self):
        stock, = read_files({b"QUST"}, ("Skyrim.esm", master_file(group(b"QUST", master_record(
            b"QUST", 0x500, field(b"DNAM", pack("<HBBII", 0x11, 0, 0, 0, 0)))))))
        plugin = Plugin("Mine.esp")
        plugin.override(stock, fields=[(b"DNAM", stock.fields[b"DNAM"][0])])
        plugin.quest(0x805, "Later")
        self.assertEqual(plugin.files(), {"Mine.esp": plugin.data()})
        first = plugin.quest(0x803, "First", start=True)
        second = plugin.quest(0x801, "Second", start=True, once=True)
        self.assertEqual(plugin.files(), {"Mine.esp": plugin.data(), "SEQ/Mine.seq": u32(first, second)})
        for left in ([first], (form for form in [first])):
            self.assertEqual(plugin.start_list(leave_out=left), u32(second))
        for wrong in (0x803, plugin.own(0x805), stock.ref(0x500)):  # No raw ID, and two that are not listed
            with self.subTest(wrong), self.assertRaises(ValueError):
                plugin.start_list(leave_out=[wrong])
        plugin.add(b"QUST", 0x806, "Unfinished")  # It has no flags yet
        self.assertEqual(plugin.start_list(), u32(first, second))

    def test_box_waits_for_a_button_and_note_passes(self):
        plugin = Plugin("Mine.esp")
        plugin.message(0x800, "Menu", "Coin: %.0f", ("Pay", "Leave"), "Counter")
        plugin.message(0x801, "Note", "Paid.", seconds=5)
        menu, note = esp.check(plugin.data()).records
        self.assertEqual(menu.fields, [
            (b"EDID", b"Menu\0"), (b"DESC", b"Coin: %.0f\0"), (b"FULL", b"Counter\0"), (b"INAM", bytes(4)),
            (b"DNAM", u32(1)), (b"ITXT", b"Pay\0"), (b"ITXT", b"Leave\0")])
        self.assertEqual(note.fields, [
            (b"EDID", b"Note\0"), (b"DESC", b"Paid.\0"), (b"INAM", bytes(4)), (b"DNAM", u32(0)),
            (b"TNAM", u32(5))])

    def test_messages_that_the_game_cannot_show_are_refused(self):
        plugin = Plugin("Mine.esp")
        for body, options in (("a" * 1024, {}), ("a", {"buttons": ["b"] * 10}), ("a", {"seconds": 0}),
                              ("a", {"seconds": 2, "buttons": ["b"]}), ("a", {"buttons": "Leave"})):
            with self.subTest(options), self.assertRaises(ValueError):
                plugin.message(0x800, "Menu", body, **options)
        plugin.message(0x800, "Menu", "a" * 1023, ["b"] * 9)
        plugin.message(0x801, "Note", "a", seconds=1)


class TopicTests(unittest.TestCase):
    def test_answers_follow_their_topic_in_a_group_and_name_each_other(self):
        plugin = Plugin("Mine.esp", author="Tests")
        fields = [(b"PNAM", pack("<f", 50)), (b"QNAM", bytes(4)), (b"DATA", bytes(4)), (b"SNAM", b"CUST")]
        silent = plugin.topic(0x802, "Silence", fields)
        topic = plugin.topic(0x800, "Weather", fields)
        first = plugin.answer(topic, 0x805, [(b"DNAM", u32(0x500))], flags=4, hours=24)
        plugin.answer(topic, 0x801, [(b"DNAM", u32(0x501))], scripts=[Script("Told")],
                      fragments=Fragments("Told", 2, [((1,), "Told", "Fragment_0")]))

        def rows(name, count):
            return b"".join(field(*row) for row in ((b"EDID", z(name)), *fields, (b"TIFC", u32(count))))

        def answer(number, before, shared, enam, code=b""):
            return record(b"INFO", number, code + field(b"ENAM", enam) + field(b"PNAM", u32(before))
                          + field(b"CNAM", b"\0") + field(b"DNAM", u32(shared)))

        told = pack("<hhH", 5, 2, 1) + short("Told") + bytes(3) + b"\2\2" + short("Told") + b"\1" + short(
            "Told") + short("Fragment_0")
        answers = (answer(0x01000805, 0, 0x500, pack("<HH", 4, 65535))
                   + answer(0x01000801, first, 0x501, bytes(4), field(b"VMAD", told)))
        body = group(b"DIAL", record(b"DIAL", silent, rows("Silence", 0)) + record(b"DIAL", topic, rows("Weather", 2))
                     + group(u32(topic), answers, 7))
        self.assertEqual(plugin.data(), header(6, 0x806, "Skyrim.esm") + body)

    def test_answers_need_a_topic_of_this_plugin(self):
        plugin = Plugin("Mine.esp")
        topic = put(plugin, b"DIAL", 0x800, "Weather")
        for given, options in (((0x500, 0x801), {}), ((topic, 0x801), {"hours": 24.5}), ((topic, 0x801), {"hours": -1}),
                               ((topic, 0x800), {}), ((topic, 0x801), {"flags": 0x10000})):
            with self.subTest(given, **options), self.assertRaises(ValueError):
                plugin.answer(*given, [], **options)
        plugin.data()  # The failed attempts left nothing behind

    def test_functions_are_called_in_attached_scripts_only(self):
        for name, call in (("Other", "Code"), ("Code", "Other")):
            with self.subTest(name), self.assertRaisesRegex(ValueError, "not attached"):
                Plugin("Mine.esp").add(b"PACK", 0x800, "Errand", needed(b"PACK"), [Script("Code")],
                                       fragments=Fragments(name, 1, [((1,), call, "Fragment_0")]))


class RecordTests(unittest.TestCase):
    def test_groups_keep_the_official_order_and_records_the_order_of_the_calls(self):
        plugin = Plugin("Mine.esp")
        for kind, form in ((b"QUST", 0x803), (b"GLOB", 0x802), (b"CONT", 0x801), (b"GLOB", 0x800)):
            plugin.add(kind, form, f"Form{form}", needed(kind))
        found = esp.load(plugin.data())
        self.assertEqual([(row.kind, row.id & 0xFFFFFF) for row in found.records],
                         [(b"GLOB", 0x802), (b"GLOB", 0x800), (b"CONT", 0x801), (b"QUST", 0x803)])
        self.assertEqual([item.label for item in found.groups], [b"GLOB", b"CONT", b"QUST"])

    def test_a_build_with_a_mistake_is_never_returned(self):
        plugin = Plugin("Mine.esp")
        plugin.quest(0x800, "Mine", [Script("Bank", {"Vault": plugin.own(0x801)})], start=True)
        for build in (plugin.data, plugin.files):
            with self.assertRaisesRegex(ValueError, "missing form 01000801"):
                build()
        plugin.add(b"CONT", 0x801, "Vault")
        self.assertEqual(sorted(plugin.files()), ["Mine.esp", "SEQ/Mine.seq"])

    def test_plugin_without_masters_owns_the_first_slot(self):
        plugin = Plugin("Mine.esp", ())
        quest = plugin.quest(0x800, "Mine", [Script("Bank", {"Vault": Form(0)})])
        self.assertEqual((quest, plugin.data()[:24 + 25]), (0x800, header(2, 0x801, author="")))

    def test_kinds_with_groups_of_their_own_are_not_added_alone(self):
        for kind in (b"CELL", b"WRLD", b"DIAL", b"REFR", b"INFO", b"NONE"):
            with self.subTest(kind), self.assertRaises(ValueError):
                Plugin("Mine.esp").add(kind, 0x800, "Mine")

    def test_fields_and_flags_that_the_game_cannot_read_are_refused(self):
        for tag in (b"CNA", b"CNAME", b"cnam", b"", "CNAM"):
            with self.subTest(tag), self.assertRaises(ValueError):
                plugin = Plugin("Mine.esp")
                plugin.add(b"KYWD", 0x800, "Word", [(tag, b"rgb\0")])
                plugin.data()
        for flags in (-1, 2**32):
            with self.subTest(flags), self.assertRaises(ValueError):
                plugin = Plugin("Mine.esp")
                plugin.add(b"KYWD", 0x800, "Word", flags=flags)
                plugin.data()

    def test_long_fields_announce_their_size(self):
        for size in (0xFFFF, 0x10000, 70000):
            with self.subTest(size):
                plugin, rows = Plugin("Mine.esp"), [(b"DATA", b"a" * size), (b"CNAM", b"rgb\0")]
                plugin.add(b"KYWD", 0x800, "Long", rows)
                data = plugin.data()
                self.assertEqual(esp.load(data).records[0].fields[1:], rows)
                self.assertEqual(b"XXXX\4\0" + u32(size) + b"DATA\0\0" in data, size > 0xFFFF)
                row, = read_files({b"KYWD"}, ("Skyrim.esm", master_file()), ("Mine.esp", data))
                self.assertEqual((row.key, row.fields[b"DATA"]), ("Mine.esp:00000800", [b"a" * size]))

    def test_compressed_record_stays_compressed(self):
        plugin = Plugin("Mine.esp")
        plugin.add(b"KYWD", 0x800, "Dense", [(b"DATA", bytes(70000))], flags=COMPRESSED)
        data = plugin.data()
        self.assertLess(len(data), 500)
        self.assertEqual(esp.load(data).records[0].fields, [(b"EDID", b"Dense\0"), (b"DATA", bytes(70000))])


class OverrideTests(unittest.TestCase):
    def stock(self, kind, *rows, flags=0, file="Skyrim.esm"):
        """One record as records.py reads it from an invented master."""
        body = group(kind, master_record(kind, 0x500, b"".join(field(*row) for row in rows), flags))
        if file == "Skyrim.esm":
            return read_files({kind}, (file, master_file(body)))[0]
        data = master_file(body, masters=["Skyrim.esm"])
        return read_files({kind}, ("Skyrim.esm", master_file()), (file, data))[0]

    def test_id_flags_and_other_fields_stay(self):
        chest = self.stock(b"CONT", (b"EDID", b"Chest\0"), (b"FULL", u32(77)), (b"COCT", u32(2)),
                           (b"CNTO", u32(15, 1)), (b"CNTO", u32(16, 2)), (b"SNAM", u32(17)),
                           (b"DATA", b"\2\0\0\0\0"), flags=0x08000000 | COMPRESSED, file="Update.esm")
        plugin = Plugin("Mine.esp", ("Skyrim.esm", "Update.esm"))
        plugin.override(chest, {b"DATA": [bytes(5)], b"FULL": [text("Chest")], b"SNAM": []})
        row, = esp.check(plugin.data()).records
        self.assertEqual((row.id, row.flags), (0x500, 0x08000000 | COMPRESSED))
        self.assertEqual(row.fields, [(b"EDID", b"Chest\0"), (b"FULL", b"Chest\0"), (b"COCT", u32(2)),
                                      (b"CNTO", u32(15, 1)), (b"CNTO", u32(16, 2)), (b"DATA", bytes(5))])

    def test_override_that_would_lose_something_is_refused(self):
        name = (b"EDID", b"Mine\0")
        attempts = {
            "a name without its text": (self.stock(b"CONT", name, (b"FULL", u32(77))), {}),
            **{f"{word} without its text": (self.stock(b"GMST", (b"EDID", z(word)), (b"DATA", u32(77))), {})
               for word in ("sWord", "SWORD")},
            "a change to a missing field": (self.stock(b"GLOB", name), {"changes": {b"FLTV": [u32(1)]}}),
            "owners between the items": (self.stock(b"CONT", name, (b"COED", bytes(12))), {}),
            "fields in unknown order": (self.stock(b"FACT", name), {}),
            "a deleted record": (self.stock(b"GLOB", name, flags=DELETED), {}),
            "a master that is not listed": (self.stock(b"GLOB", name, file="Update.esm"), {}),
            "a reference without its cell": (self.stock(b"REFR", name), {"fields": [name]})}
        for reason, (row, options) in attempts.items():
            with self.subTest(reason), self.assertRaises(ValueError):
                Plugin("Mine.esp").override(row, **options)
        swapped = Plugin("Mine.esp", ("Update.esm", "Skyrim.esm"))
        with self.assertRaisesRegex(ValueError, "Skyrim.esm, Update.esm"):
            swapped.override(self.stock(b"GLOB", name, file="Update.esm"))

    def test_settings_and_records_with_given_fields_can_be_replaced(self):
        plugin = Plugin("Mine.esp")
        plugin.override(self.stock(b"GMST", (b"EDID", b"iDays\0"), (b"DATA", u32(2))), {b"DATA": [u32(30)]})
        self.assertEqual(esp.load(plugin.data()).records[0].fields,
                         [(b"EDID", b"iDays\0"), (b"DATA", u32(30))])
        plugin = Plugin("Mine.esp")
        plugin.override(self.stock(b"GMST", (b"EDID", b"iDays\0"), (b"DATA", u32(2))))
        self.assertEqual(esp.load(plugin.data()).records[0].first(b"DATA"), u32(2))
        plugin = Plugin("Mine.esp")
        rows = [(b"EDID", b"Guild\0"), *needed(b"FACT", (b"XNAM", u32(1, 0, 0)))]
        plugin.override(self.stock(b"FACT", *rows), fields=rows)
        self.assertEqual(esp.load(plugin.data()).records[0].fields, rows)

    def test_kinds_with_a_known_order_of_fields_need_no_list_of_them(self):
        for kind in (b"DOOR", b"FLST", b"GLOB", b"KEYM", b"KYWD", b"LVLI", b"MISC"):
            rows = [(b"EDID", b"Mine\0"), *needed(kind, (b"ZNAM", u32(7)), (b"ANAM", u32(8)))]
            plugin = Plugin("Mine.esp")
            plugin.override(self.stock(kind, *rows))
            with self.subTest(kind):
                self.assertEqual(esp.load(plugin.data()).records[0].fields, rows)


class RoomTests(unittest.TestCase):
    def test_new_room_matches_bytes_put_together_by_hand(self):
        plugin = Plugin("Room.esp", ("Skyrim.esm", "Update.esm"), "Tests")
        cell = plugin.interior(0x813, "TestRoom", "Test room", [(b"DATA", b"\1\0")])
        plugin.place(cell, 0x901, plugin.ref(MARKER), (1, 2, 3))
        plugin.place(cell, 0x900, plugin.ref(BOX), (4, 5, 6), (0, 0, 1.5), persistent=True, scale=2,
                     editor_id="TestBox", scripts=[Script("TestVault")], extra=[owner(plugin.ref(GOLD))],
                     flags=esp.DISABLED_FLAG)
        marker = record(b"REFR", 0x02000901, field(b"NAME", u32(0x34))
                        + field(b"DATA", pack("<6f", 1, 2, 3, 0, 0, 0)))
        box = record(b"REFR", 0x02000900, b"".join((
            field(b"EDID", z("TestBox")),
            field(b"VMAD", pack("<hhH", 5, 2, 1) + short("TestVault") + bytes(3)),
            field(b"NAME", u32(0x9424C)), field(b"XOWN", u32(0xF)), field(b"XSCL", pack("<f", 2)),
            field(b"DATA", pack("<6f", 4, 5, 6, 0, 0, 1.5)))), flags=0x400 | 0x800)
        label = u32(0x02000813)
        inside = group(label, group(label, box, 8) + group(label, marker, 9), 6)
        room = record(b"CELL", 0x02000813, field(b"EDID", z("TestRoom")) + field(b"FULL", z("Test room"))
                      + field(b"DATA", b"\1\0"))
        # 0x813 is 2067, so the room belongs in block 7 and sub-block 6
        body = group(b"CELL", group(u32(7), group(u32(6), room + inside, 3), 2))
        self.assertEqual(plugin.data(), header(9, 0x902, "Skyrim.esm", "Update.esm") + body)

    def test_empty_room_has_no_group_of_contents(self):
        plugin = Plugin("Room.esp", author="Tests")
        plugin.interior(0x813, "TestRoom", fields=[(b"DATA", b"\1\0")])
        room = record(b"CELL", 0x01000813, field(b"EDID", z("TestRoom")) + field(b"DATA", b"\1\0"))
        body = group(b"CELL", group(u32(7), group(u32(6), room, 3), 2))
        self.assertEqual(plugin.data(), header(4, 0x814, "Skyrim.esm") + body)

    def test_rooms_are_sorted_into_blocks_by_the_last_two_digits(self):
        plugin = Plugin("Mine.esp")
        for number in (2068, 2167, 2067, 2057):
            plugin.interior(number, f"Room{number}")
        self.assertEqual([(row.id & 0xFFFFFF, row.groups[1:]) for row in esp.check(plugin.data()).records], [
            (2057, ((2, 7), (3, 5))), (2167, ((2, 7), (3, 6))), (2067, ((2, 7), (3, 6))),
            (2068, ((2, 8), (3, 6)))])

    def test_room_of_a_master_can_be_furnished(self):
        body = field(b"EDID", z("Shop")) + field(b"FULL", u32(77)) + field(b"DATA", b"\1\0")
        shop, = read_files({b"CELL"}, ("Skyrim.esm", master_file(group(b"CELL", group(u32(8), group(
            u32(7), master_record(b"CELL", 2078, body), 3), 2)))))
        plugin = Plugin("Mine.esp")
        plugin.place(plugin.override(shop, {b"FULL": [text("Shop")]}), 0x800, plugin.ref(BOX), (0, 0, 0))
        rows = esp.check(plugin.data()).records
        self.assertEqual([row.id for row in rows], [2078, 0x01000800])
        self.assertEqual(rows[1].groups, ((0, b"CELL"), (2, 8), (3, 7), (6, 2078), (9, 2078)))

    def test_values_of_the_official_files_are_accepted(self):
        smallest = struct.unpack("<f", b"\x0a\xd7\x23\x3c")[0]  # How 0.01 is stored, a little less than that
        plugin = Plugin("Mine.esp")
        cell, box = plugin.interior(0x800, "Room"), plugin.ref(BOX)
        plugin.place(cell, 0x801, box, (-0.0, 0, 0), (0, 0, -6.2831855), scale=smallest)
        plugin.place(cell, 0x802, box, (0, 0, 0), scale=10)
        small, large = esp.check(plugin.data()).records[1:]
        self.assertEqual(small.fields[1:], [(b"XSCL", b"\x0a\xd7\x23\x3c"),
                                            (b"DATA", pack("<6f", -0.0, 0, 0, 0, 0, -6.2831855))])
        self.assertEqual(large.first(b"XSCL"), pack("<f", 10))

    def test_extra_fields_may_come_from_any_sequence(self):
        plugin = Plugin("Mine.esp")
        plugin.place(plugin.interior(0x800, "Room"), 0x801, plugin.ref(BOX), (0, 0, 0),
                     extra=(row for row in [lock(255, plugin.ref(GOLD)), owner(plugin.ref(GOLD))]))
        self.assertEqual(esp.load(plugin.data()).records[1].fields[1:3],
                         [(b"XLOC", b"\xff\0\0\0" + u32(0xF) + bytes(12)), (b"XOWN", u32(0xF))])

    def test_actors_and_objects_are_not_confused(self):
        for base, right, wrong in ((b"NPC_", b"ACHR", b"REFR"), (b"CONT", b"REFR", b"ACHR")):
            plugin = Plugin("Mine.esp")
            cell = plugin.interior(0x800, "Room")
            form = plugin.add(base, 0x801, "Base", needed(base, bounds((0, 0, 0), (1, 1, 1))))
            plugin.place(cell, 0x802, form, (0, 0, 0), kind=right)
            plugin.data()
            plugin.place(cell, 0x803, form, (0, 0, 0), kind=wrong)
            with self.subTest(base), self.assertRaisesRegex(ValueError, "wrong sort of record"):
                plugin.data()

    def test_unfit_placements_are_refused(self):
        plugin = Plugin("Mine.esp")
        cell, box = plugin.interior(0x800, "Room"), plugin.ref(BOX)
        attempts = {
            "no such cell": lambda: plugin.place(box, 0x801, box, (0, 0, 0)),
            "no base": lambda: plugin.place(cell, 0x801, Form(0), (0, 0, 0)),
            "wrong kind": lambda: plugin.place(cell, 0x801, box, (0, 0, 0), kind=b"CONT", editor_id="Box"),
            "flat position": lambda: plugin.place(cell, 0x801, box, (0, 0)),
            "endless position": lambda: plugin.place(cell, 0x801, box, (0, 0, float("inf"))),
            "angle in degrees": lambda: plugin.place(cell, 0x801, box, (0, 0, 0), (0, 0, 90)),
            "too small": lambda: plugin.place(cell, 0x801, box, (0, 0, 0), scale=0.0099),
            "too large": lambda: plugin.place(cell, 0x801, box, (0, 0, 0), scale=20.01),
            "two words": lambda: plugin.place(cell, 0x801, box, (0, 0, 0), editor_id="My Box"),
            **{f"{tag} as an extra": lambda tag=tag: plugin.place(
                cell, 0x801, box, (0, 0, 0), extra=[(tag, b"")])
               for tag in (b"EDID", b"VMAD", b"NAME", b"XSCL", b"DATA")}}
        for reason, attempt in attempts.items():
            with self.subTest(reason), self.assertRaises(ValueError):
                attempt()
        self.assertEqual(len(esp.load(plugin.data()).records), 1)


class StreetTests(unittest.TestCase):
    """What leads people to a door, and the door itself. In the game a mistake here shows nothing and tells nobody."""

    BOX = bounds((-1, -1, -1), (1, 1, 1))

    def street(self, change=lambda plugin, street: None):
        """A sign with two pictures, a lamp, a place on the compass, and a locked door that people can walk to."""
        plugin = Plugin("Street.esp")
        street = plugin.interior(0x800, "Street")
        shown = [plugin.add(b"TXST", number, name, [
            (b"OBND", bytes(12)), (b"TX00", text("Board.dds")), (b"TX01", text("Board_n.dds")), *more,
            (b"DNAM", bytes(2))]) for number, name, more in (
                (0x801, "Front", ()), (0x802, "Paper", [(b"TX03", text("Black.dds")), (b"TX07", text("Black.dds"))]))]
        sign = plugin.add(b"MSTT", 0x803, "Sign", [
            self.BOX, model("Sign.nif"), pictures([("Sign:8", 1, shown[0]), ("Sign:2", 0, shown[1])]),
            (b"DATA", b"\0")])
        light = plugin.add(b"LIGH", 0x804, "Light", [self.BOX, *lamp(360, (250, 197, 118), 1.5)])
        key = plugin.add(b"KEYM", 0x805, "Key", [self.BOX, (b"DATA", bytes(8))])
        door = plugin.add(b"DOOR", 0x806, "Door", [self.BOX, (b"FNAM", b"\0")])
        guild = plugin.add(b"FACT", 0x807, "Guild", needed(b"FACT"))
        plugin.place(street, 0x810, sign, (0, 0, 200), scale=17)
        plugin.place(street, 0x811, light, (0, 0, 100), scale=20)
        arrival = plugin.place(street, 0x812, plugin.ref(MARKER), (0, 100, 0), persistent=True)
        plugin.place(street, 0x813, plugin.ref(esp.MAP_MARKER), (0, 0, 0), persistent=True,
                     extra=on_compass("The Bank", 3, arrival, 500))
        walk_map = plugin.walk_map(street, 0x814, navmesh.encode(navmesh.geometry(
            [(0, 0, 0), (99, 0, 0), (0, 99, 0)], [(0, 1, 2)], street, [(9, 9, 0, plugin.own(0x815))])))
        for number, other in ((0x815, 0x816), (0x816, 0x815)):
            plugin.place(street, number, door, (0, 0, 0), persistent=True, extra=[
                teleport(plugin.own(other), (9, 9, 0)), *([portal(walk_map, 0)] if number == 0x815 else []),
                lock(50, key), owner(guild)])
        change(plugin, {row.id & 0xFFFFFF: row for row in plugin.records.values()})
        return plugin.data()

    def test_all_of_it_is_sound(self):
        found = {row.id & 0xFFFFFF: row for row in esp.load(self.street()).records}
        self.assertEqual([tag for tag, _ in found[0x815].fields], [
            b"NAME", b"XTEL", b"XNDP", b"XLOC", b"XOWN", b"DATA"])
        self.assertEqual([tag for tag, _ in found[0x813].fields], [
            b"NAME", b"XMRK", b"FNAM", b"FULL", b"TNAM", b"XRDS", b"XLKR", b"DATA"])
        self.assertEqual([found[number].first(b"XSCL") for number in (0x810, 0x811)], [pack("<f", 17), pack("<f", 20)])

    def test_each_kind_with_one_mistake_is_refused(self):
        nowhere, tool = 0x010008FF, 0x01000805

        def without(number, tag):
            return lambda plugin, rows: replace(rows[number], tag, None)

        def with_(number, tag, payload):
            return lambda plugin, rows: replace(rows[number], tag, payload)

        def walk(doors, room=0x01000800):
            return with_(0x814, b"NVNM", navmesh.encode(navmesh.geometry(
                [(0, 0, 0), (99, 0, 0), (0, 99, 0)], [(0, 1, 2)], room, [(9, 9, 0, door) for door in doors])))

        def comes_and_goes(plugin, rows):
            rows[0x812].flags = 0

        for name, reason, change in (
                ("a lamp without strength", "lacks", without(0x804, b"FNAM")),
                ("a lamp of an older layout", "44 bytes in", with_(0x804, b"DATA", bytes(44))),
                ("a sign that may not swing", "lacks", without(0x803, b"DATA")),
                ("a sign without a mesh", "lacks", without(0x803, b"MODL")),
                ("a picture without relief", "lacks", without(0x802, b"TX01")),
                ("a picture that is no picture", "wrong sort .* Expected TXST", with_(
                    0x803, *pictures([("Sign:8", 1, tool)]))),
                ("one of two pictures that is missing", "missing form 010008FF", with_(
                    0x803, *pictures([("Sign:8", 1, 0x01000801), ("Sign:2", 0, nowhere)]))),
                ("a place without an arrival", "missing form 010008FF", with_(0x813, b"XLKR", u32(0, nowhere))),
                ("an arrival that comes and goes", "has to be persistent", comes_and_goes),
                ("a place of an unknown sort", "1 bytes in", with_(0x813, b"TNAM", b"\3")),
                ("a key that is no key", "wrong sort .* Expected KEYM", with_(0x815, *lock(50, 0x01000807))),
                ("an owner that owns nothing", "wrong sort .* Expected FACT, NPC_", with_(0x815, *owner(tool))),
                ("a door before no walk map", "missing form 010008FF", with_(0x815, *portal(nowhere, 0))),
                ("a walk map with a door that is missing", "missing form 010008FF in b'NVNM'", walk([nowhere])),
                ("a walk map for a room that is missing", "missing form 010008FF in b'NVNM'", walk([], nowhere))):
            with self.subTest(name), self.assertRaisesRegex(ValueError, reason):
                self.street(change)


class WorldTests(unittest.TestCase):
    """References for the streets of a city go into one cell that its worldspace keeps for them."""

    def setUp(self):
        self.fields = [(b"EDID", b"WhiterunWorld\0"), (b"WNAM", u32(0x3C)), (b"DATA", b"\x89")]
        world = (field(b"EDID", z("WhiterunWorld")) + field(b"RNAM", bytes(24)) + field(b"FULL", u32(0x4C20))
                 + field(b"WNAM", u32(0x3C)) + field(b"DATA", b"\x89") + field(b"OFST", bytes(400)))
        cell = field(b"DATA", b"\2\0") + field(b"XCLC", bytes(12)) + field(b"LTMP", bytes(4))
        street = master_record(b"CELL", 0x01A27A, cell)
        self.master = master_file(group(b"WRLD", master_record(b"WRLD", WORLD, world) + group(
            u32(WORLD), master_record(b"CELL", STREETS, cell, 0x400 | COMPRESSED)
            + group(bytes(4), group(bytes(4), street, 5), 4), 1)))
        self.world, self.cell, self.street = read_files({b"WRLD", b"CELL"}, ("Skyrim.esm", self.master))

    def test_new_references_join_the_streets(self):
        """The game takes nothing else from the copies, so they need no name. Seen in Skyrim on 25 December 2026."""
        plugin = Plugin("Mine.esp")
        streets = plugin.open(self.cell, self.world)
        self.assertEqual(streets, STREETS)
        plugin.place(streets, 0x800, plugin.ref(BOX), (1, 2, 3), persistent=True)
        data = plugin.data()
        found = esp.check(data)
        inside = ((0, b"WRLD"), (1, WORLD))
        self.assertEqual([(row.kind, row.id, row.flags, row.groups) for row in found.records], [
            (b"WRLD", WORLD, 0x4000, inside[:1]), (b"CELL", STREETS, 0x4400 | COMPRESSED, inside),
            (b"REFR", 0x01000800, 0x400, (*inside, (6, STREETS), (8, STREETS)))])
        self.assertEqual(found.records[0].fields, self.fields)  # Without its name and its offsets
        self.assertEqual(dict(found.records[1].fields),
                         {b"DATA": b"\2\0", b"XCLC": bytes(12), b"LTMP": bytes(4)})
        self.assertEqual(data[-24 - 40:-40], record(b"REFR", 0x01000800, bytes(40), flags=0x400)[:24])
        *_, row = read_files({b"REFR"}, ("Skyrim.esm", self.master), ("Mine.esp", data))
        self.assertEqual((row.key, row.world), ("Mine.esp:00000800", f"Skyrim.esm:{WORLD:08X}"))

    def test_a_room_of_the_game_can_be_opened_too(self):
        shop = master_record(b"CELL", 0x01605E, b"".join(field(*row) for row in (
            (b"EDID", z("Shop")), (b"FULL", u32(0x4C21)), (b"DATA", b"\1\0"))))
        room, = read_files({b"CELL"}, ("Skyrim.esm", master_file(group(b"CELL", shop))))
        plugin = Plugin("Mine.esp")
        plugin.place(plugin.open(room), 0x800, plugin.ref(BOX), (1, 2, 3))
        cell, box = esp.check(plugin.data()).records
        self.assertEqual((cell.id, cell.flags), (0x01605E, 0x4000))
        self.assertEqual(cell.fields, [(b"EDID", z("Shop")), (b"DATA", b"\1\0")])
        self.assertEqual(dict(box.groups)[6], 0x01605E)

    def test_a_room_of_the_game_can_be_taken_over_with_what_stands_in_it(self):
        """Only what is named changes, and everything else keeps its fields in their order."""
        room = master_record(b"CELL", 0x036ED5, b"".join(field(*row) for row in (
            (b"EDID", z("Home")), (b"FULL", u32(0x4C21)), (b"DATA", b"\x81\0"), (b"XOWN", u32(0x13)),
            (b"XILL", u32(0x14)))))
        chair = master_record(b"REFR", 0x036EF0, b"".join(field(*row) for row in (
            (b"NAME", u32(int(BOX[-8:], 16))), (b"XOWN", u32(0x13)), (b"XSCL", pack("<f", 0.5)), (b"DATA", bytes(24)))))
        room, chair = read_files({b"CELL", b"REFR"}, ("Skyrim.esm", master_file(
            group(b"CELL", room), group(b"REFR", chair))))
        plugin = Plugin("Mine.esp")
        cell = plugin.take_over(room, {b"FULL": text("Bank"), b"XOWN": u32(0x15), b"XEZN": u32(0x16)}, drop=(b"XILL",))
        plugin.change(cell, chair, {b"XESP": bytes(8)}, drop=(b"XOWN",), persistent=True)
        found, thing = esp.load(plugin.data()).records
        self.assertEqual(found.fields, [(b"EDID", z("Home")), (b"FULL", b"Bank\0"), (b"DATA", b"\x81\0"),
                                        (b"XOWN", u32(0x15)), (b"XEZN", u32(0x16))])
        self.assertFalse(found.flags & esp.PARTIAL)  # Or the game would read none of this
        self.assertEqual([tag for tag, _ in thing.fields], [b"NAME", b"XESP", b"XSCL", b"DATA"])
        self.assertEqual((thing.id, thing.flags & esp.PERSISTENT_FLAG, dict(thing.groups)[6]), (
            0x036EF0, esp.PERSISTENT_FLAG, 0x036ED5))
        with self.assertRaisesRegex(ValueError, "a cell which this plugin replaces"):
            Plugin("Mine.esp").change(cell, chair)
        with self.assertRaisesRegex(ValueError, "expected a room"):
            plugin.take_over(self.cell, {})

    def test_world_can_be_replaced_without_its_streets(self):
        plugin = Plugin("Mine.esp")
        plugin.override(self.world, {b"FULL": [text("Whiterun")]})
        top, = esp.load(plugin.data()).groups
        self.assertEqual([row.kind for row in top.items], [b"WRLD"])  # And no empty group behind it

    def test_unfit_changes_to_a_world_are_refused(self):
        def temporary(plugin):
            streets = plugin.open(self.cell, self.world)
            plugin.place(streets, 0x800, plugin.ref(BOX), (0, 0, 0))

        def street(plugin):
            plugin.open(self.cell, self.world)
            plugin.override(self.street)

        attempts = {
            "a cell on the map": lambda plugin: plugin.open(self.street, self.world),
            "a cell of another world": lambda plugin: plugin.open(self.cell, dataclasses.replace(
                self.world, key="Skyrim.esm:0000003C")),
            "two cells": lambda plugin: plugin.open(self.cell, self.cell),
            "a reference": lambda plugin: plugin.open(dataclasses.replace(self.cell, kind=b"REFR"), self.world),
            "a cell without its world": lambda plugin: plugin.open(self.cell),
            "a cell on the map after its world": street, "a temporary reference": temporary}
        for reason, attempt in attempts.items():
            plugin = Plugin("Mine.esp")
            with self.subTest(reason):
                with self.assertRaises(ValueError):
                    attempt(plugin)
                self.assertEqual(len(plugin.records), 2 if attempt in (temporary, street) else 0)


class ReaderTests(unittest.TestCase):
    def test_everything_written_comes_back_with_its_groups(self):
        data = sample().data()
        found = esp.load(data)
        self.assertEqual(found.masters, ("Skyrim.esm",))
        self.assertEqual(found.header.fields[:3], [
            (b"HEDR", pack("<fII", 1.71, 23, 0x82A)), (b"CNAM", b"Tests\0"),
            (b"SNAM", b"Invented example\0")])
        self.assertEqual([(row.kind, row.id & 0xFFFFFF, row.flags) for row in found.records], [
            (b"CONT", 0x801, 0), (b"CELL", 0x810, 0), (b"REFR", 0x820, 0x400), (b"REFR", 0x823, 0x400),
            (b"ACHR", 0x824, 0x400), (b"REFR", 0x822, 0), (b"CELL", 0x829, 0), (b"REFR", 0x821, 0x400),
            (b"QUST", 0x800, 0), (b"MESG", 0x802, 0)])
        shop = 0x01000810  # 2064 in decimal
        self.assertEqual(found.records[3].groups, ((0, b"CELL"), (2, 4), (3, 6), (6, shop), (8, shop)))
        self.assertEqual([tag for tag, _ in found.records[3].fields],
                         [b"EDID", b"VMAD", b"NAME", b"XLOC", b"XOWN", b"XSCL", b"DATA"])
        self.assertIsNone(found.records[3].first(b"XTEL"))
        self.assertEqual(esp.dump(found), data)
        self.assertEqual(esp.check(data), found)

    def test_the_census_reader_agrees(self):
        kinds = {b"CONT", b"CELL", b"REFR", b"ACHR", b"QUST", b"MESG"}
        rows = read_files(kinds, ("Skyrim.esm", master_file()), ("Sample.esp", sample().data()))
        self.assertEqual({row.key: row.fields for row in rows}, {
            f"Sample.esp:{row.id & 0xFFFFFF:08X}": {
                tag: [payload for name, payload in row.fields if name == tag] for tag, _ in row.fields}
            for row in esp.load(sample().data()).records})

    def test_every_cut_is_refused(self):
        data = sample().data()
        for end in range(len(data)):
            with self.assertRaises(ValueError, msg=f"{end} bytes"):
                esp.check(data[:end])
        with self.assertRaises(ValueError):
            esp.check(data + b"\0")

    def test_a_damaged_byte_never_raises_anything_but_a_value_error(self):
        data, refused = sample().data(), 0
        for position in range(len(data)):
            for value in (0, 0xFF, data[position] ^ 1):
                try:
                    esp.check(data[:position] + bytes([value]) + data[position + 1:])
                except ValueError:
                    refused += 1
        self.assertGreater(refused, len(data))

    def test_damaged_records_are_refused(self):
        def keyword(body, flags=0):
            row = record(b"KYWD", 0x01000800, body, flags=flags)
            return header(2, 0x801, "Skyrim.esm") + group(b"KYWD", row)

        packed = bytes(master_record(b"KYWD", 1, field(b"DATA", b"abc"), COMPRESSED))[24:]
        long = b"XXXX\4\0" + u32(3)
        self.assertEqual(esp.check(keyword(packed, COMPRESSED)).records[0].fields, [(b"DATA", b"abc")])
        self.assertEqual(esp.check(keyword(long + b"DATA\0\0abc")).records[0].fields, [(b"DATA", b"abc")])
        for body in (packed + b"\0", packed[:-1], u32(4) + packed[4:], u32(10) + packed[4:], b"\0"):
            with self.subTest(body), self.assertRaises(ValueError):
                esp.load(keyword(body, COMPRESSED))
        for body in (b"DATA\4\0abc", b"DATA\1", long, long * 2, long * 2 + b"DATA\0\0abc",
                     long + b"DATA\3\0abc", b"XXXX\0\0", b"XXXX\2\0\3\0",
                     b"XXXX\2\0" + u32(3) + b"DATA\0\0abc"):
            with self.subTest(body), self.assertRaises(ValueError):
                esp.load(keyword(body))
        unknown, empty = header(1, 0x800) + group(b"KYWD", b"", 10), record(b"TES4", 0, b"", flags=DELETED)
        for data in (b"", b"TES3" + header(0, 0x800)[4:], group(b"KYWD", b""), unknown, empty):
            with self.subTest(data), self.assertRaises(ValueError):
                esp.check(data)
        with self.assertRaisesRegex(ValueError, "unknown group type 10"):
            esp.load(unknown)

    def test_groups_cannot_be_nested_without_end(self):
        data = b""
        for _ in range(2000):
            data = group(bytes(4), data, 1)
        with self.assertRaises(ValueError):
            esp.load(header(2000, 0x800) + data)


class CheckTests(unittest.TestCase):
    """Each of these files can be decoded, and each holds one mistake."""

    def refuse(self, reason, change, miscount=0):
        with self.subTest(reason, change=change.__name__), self.assertRaisesRegex(ValueError, reason):
            esp.check(damaged(change, miscount))

    def test_the_sample_itself_is_sound(self):
        esp.check(damaged(lambda found, rows: None))

    def test_wrong_totals_are_refused(self):
        for miscount in (1, -1):
            self.refuse("header counts", lambda found, rows: None, miscount)

    def test_misplaced_and_mislabelled_groups_are_refused(self):
        def cell_groups(found):
            return found.groups[1].items[0].items[0].items  # The shop, then the group with its contents

        def wrong_block(found, rows):
            found.groups[1].items[0].label = 5

        def wrong_subblock(found, rows):
            found.groups[1].items[0].items[0].label = 5

        def wrong_cell(found, rows):
            cell_groups(found)[1].label = rows[0x829].id

        def wrong_contents(found, rows):
            cell_groups(found)[1].items[1].label = rows[0x829].id

        def orphan(found, rows):
            del cell_groups(found)[0]

        def temporary_first(found, rows):
            cell_groups(found)[1].items.reverse()

        def repeated(found, rows):
            found.groups.append(Group(esp.TOP, b"CONT"))

        def unknown_kind(found, rows):
            found.groups.append(Group(esp.TOP, b"NONE"))

        def cell_group_on_top(found, rows):
            found.groups.append(Group(esp.BLOCK, 1))

        def contents_of_a_block(found, rows):
            found.groups[1].items[0].items[0].items.append(Group(esp.TEMPORARY, 6))

        for change in (wrong_cell, wrong_contents, orphan, temporary_first, repeated, unknown_kind,
                       cell_group_on_top, contents_of_a_block):
            self.refuse("misplaced, repeated or mislabelled", change)
        for change in (wrong_block, wrong_subblock):
            self.refuse("wrong block", change)

    def test_records_in_the_wrong_group_are_refused(self):
        def message_among_boxes(found, rows):
            found.groups[0].items.append(found.groups[-1].items.pop())

        def outside_every_group(found, rows):
            found.groups.append(rows[0x801])

        def reference_beside_its_cell(found, rows):
            found.groups[1].items[0].items[0].items.append(rows[0x822])

        def cell_outside_the_blocks(found, rows):
            found.groups[1].items.append(esp.Record(b"CELL", 0x01000900, [(b"DATA", b"\0\0")]))

        for change in (message_among_boxes, outside_every_group, reference_beside_its_cell,
                       cell_outside_the_blocks):
            self.refuse("wrong group", change)

    def test_flags_that_disagree_with_the_group_are_refused(self):
        def lost(found, rows):
            rows[0x823].flags = 0

        def added(found, rows):
            rows[0x822].flags = 0x400

        def persistent_room(found, rows):
            rows[0x810].flags = 0x400

        def outdoor_room(found, rows):
            replace(rows[0x810], b"DATA", b"\0\0")

        def room_without_flags(found, rows):
            replace(rows[0x810], b"DATA", None)

        for change in (lost, added):
            self.refuse("persistent flag", change)
        for change in (persistent_room, outdoor_room, room_without_flags):
            self.refuse("flags of CELL", change)

    def test_repeated_and_homeless_ids_are_refused(self):
        def same_number(found, rows):
            rows[0x822].id = rows[0x801].id

        def same_name(found, rows):
            replace(rows[0x802], b"EDID", b"SAMPLEBOX\0")

        def no_such_file(found, rows):
            rows[0x822].id = 0x02000822

        def no_number(found, rows):
            rows[0x822].id = 0x01000000

        for change in (same_number, same_name):
            self.refuse("repeats an ID", change)
        for change in (no_such_file, no_number):
            self.refuse("no file in the master list", change)
        again = b"MAST", b"SKYRIM.ESM\0"
        self.refuse("listed twice", lambda found, rows: found.header.fields.append(again))

    def test_references_that_lead_nowhere_are_refused(self):
        def script(value):
            payload = write_scripts(b"QUST", Attachment([Script("SampleBank", {"Vault": value})]))
            return lambda found, rows: replace(rows[0x800], b"VMAD", payload)

        def base(found, rows):
            replace(rows[0x822], b"NAME", u32(0x010008FF))

        def door(found, rows):
            replace(rows[0x820], b"XTEL", teleport(0x010008FF, (0, 0, 0))[1])

        def item(found, rows):
            replace(rows[0x801], b"CNTO", u32(0x010008FF, 1))

        for change in (base, door, item, script(Form(0x010008FF)), script(AliasOf(0x010008FF, 0)),
                       script([Form(0x01000823), Form(0x010008FF)])):
            self.refuse("missing form 010008FF", change)
        self.refuse("outside the master list", script(Form(0x02000801)))
        self.refuse("has to be persistent", script(Form(0x01000822)))
        self.refuse("alias 1, which QUST 01000800 SampleQuest does not have", script(AliasOf(0x01000800, 1)))
        stray = write_scripts(b"QUST", Attachment(aliases=[(AliasOf(0x01000800, 1), [Script("Stray")])]))
        self.refuse("alias 1, which", lambda found, rows: replace(rows[0x800], b"VMAD", stray))
        for value in (Form(0), Form(0x14), AliasOf(0x01000800, 0)):
            esp.check(damaged(script(value)))

        def location(found, rows):  # An alias for a place counts as well
            script(AliasOf(0x01000800, 1))(found, rows)
            rows[0x800].fields.append((b"ALLS", u32(1)))

        esp.check(damaged(location))

    def test_links_to_the_wrong_sort_of_record_are_refused(self):
        def link(number, tag, target, rest=b""):
            return lambda found, rows: replace(rows[number], tag, u32(rows[target].id) + rest)

        for change in (link(0x822, b"NAME", 0x823), link(0x822, b"NAME", 0x802),  # Neither is an object
                       link(0x820, b"XTEL", 0x823, bytes(28)),  # A box is no door
                       link(0x823, b"XOWN", 0x801), link(0x800, b"ALFR", 0x801)):
            self.refuse("wrong sort of record", change)
        for kind in (b"FACT", b"NPC_"):
            plugin = Plugin("Mine.esp")
            cell, keeper = plugin.interior(0x800, "Room"), plugin.add(kind, 0x801, "Keeper", needed(kind))
            plugin.place(cell, 0x802, plugin.ref(BOX), (0, 0, 0), extra=[owner(keeper)])
            plugin.data()

    # Each field with its size, the place of the form ID in it and the kind of record that belongs there
    LINKS = {
        b"REFR": "XOWN:4:0:FACT XTEL:32:0:REFR XESP:8:0:REFR XLOC:20:4:KEYM XLKR:8:0:KYWD XLKR:8:4:ACHR XLRT:4:0:LCRT "
                 "XEZN:4:0:ECZN XEMI:4:0:REGN INAM:4:0:IDLE XAPR:8:0:REFR",
        b"ACHR": "XOWN:4:0:NPC_ XESP:8:0:REFR XLKR:8:0:KYWD XLKR:8:4:REFR XLRT:4:0:LCRT XEZN:4:0:ECZN XLCN:4:0:LCTN",
        b"CELL": "LTMP:4:0:LGTM XOWN:4:0:FACT XEZN:4:0:ECZN XCMO:4:0:MUSC XCAS:4:0:ASPC XCIM:4:0:IMGS XCCM:4:0:REGN",
        b"QUST": "ALFR:4:0:ACHR ALUA:4:0:NPC_ VTCK:4:0:FLST QTGL:4:0:GLOB", b"MESG": "QNAM:4:0:QUST",
        b"FACT": "VENC:4:0:REFR VEND:4:0:FLST PLVD:12:4:REFR XNAM:12:0:FACT JAIL:4:0:REFR WAIT:4:0:REFR STOL:4:0:REFR "
                 "PLCN:4:0:REFR CRGR:4:0:FLST JOUT:4:0:OTFT",
        b"NPC_": "RNAM:4:0:RACE VTCK:4:0:VTYP TPLT:4:0:NPC_ CNAM:4:0:CLAS SNAM:8:0:FACT PKID:4:0:PACK DOFT:4:0:OTFT "
                 "SOFT:4:0:OTFT DPLT:4:0:FLST CRIF:4:0:FACT INAM:4:0:LVLI ZNAM:4:0:CSTY",
        b"PACK": "PKCU:12:4:PACK PLDT:12:4:REFR PTDA:12:4:ACHR PDTO:8:4:DIAL QNAM:4:0:QUST INAM:4:0:IDLE",
        b"DIAL": "BNAM:4:0:DLBR QNAM:4:0:QUST", b"DLBR": "QNAM:4:0:QUST SNAM:4:0:DIAL",
        b"INFO": "TCLT:4:0:DIAL DNAM:4:0:INFO ANAM:4:0:NPC_ TWAT:4:0:DIAL ONAM:4:0:SOPM TRDT:24:16:SNDR",
        b"ACTI": "SNAM:4:0:SNDR VNAM:4:0:SNDR KNAM:4:0:KYWD WNAM:4:0:WATR", b"CONT": "SNAM:4:0:SNDR QNAM:4:0:SNDR",
        b"DOOR": "SNAM:4:0:SNDR ANAM:4:0:SNDR", b"MISC": "YNAM:4:0:SNDR ZNAM:4:0:SNDR", b"OTFT": "INAM:4:0:ARMO",
        b"KEYM": "YNAM:4:0:SNDR ZNAM:4:0:SNDR", b"BOOK": "YNAM:4:0:SNDR INAM:4:0:STAT", b"LIGH": "SNAM:4:0:SNDR",
        b"PERK": "NNAM:4:0:PERK", b"FURN": "KNAM:4:0:KYWD", b"STAT": "DNAM:12:4:MATO", b"MSTT": "SNAM:4:0:SNDR",
        b"LCTN": "PNAM:4:0:LCTN FNAM:4:0:FACT NAM1:4:0:MUSC",
        b"WEAP": "ETYP:4:0:EQUP EITM:4:0:ENCH BIDS:4:0:IPDS BAMT:4:0:MATT INAM:4:0:IPDS WNAM:4:0:STAT CNAM:4:0:WEAP "
                 "SNAM:4:0:SNDR XNAM:4:0:SNDR TNAM:4:0:SNDR UNAM:4:0:SNDR NAM9:4:0:SNDR NAM8:4:0:SNDR"}

    def link(self, target, kind, tag, size, place, more=0):
        """A record of this kind with a field that leads to a new record of the target's kind, or to nothing."""
        plugin = Plugin("Mine.esp")
        doors = [teleport(plugin.own(0x8F0), (0, 0, 0))] if tag == b"XTEL" else []
        form = put(plugin, target, 0x8F0, "Target", *doors) if target else 0x010008F0
        put(plugin, kind, 0x800, "Thing", (tag, (bytes(place) + u32(form)).ljust(size + more, b"\0")))
        return plugin.data()

    def test_every_link_in_the_records_of_this_project_is_followed(self):
        """In the game a wrong one does nothing or worse, and never says a word."""
        for kind, row in self.LINKS.items():
            for tag, size, place, right in (word.split(":") for word in row.split()):
                field = kind, tag.encode(), int(size), int(place)
                with self.subTest(kind, tag=tag, place=place):
                    self.link(right.encode(), *field)
                    for wrong, more, reason in ((b"", 0, "missing form 010008F0"), (b"AVIF", 0, "wrong sort of record"),
                                                (right.encode(), 1, "bytes in|too early")):
                        with self.assertRaisesRegex(ValueError, reason):
                            self.link(wrong, *field, more)

    def test_records_of_this_project_need_their_fields_once_and_in_their_size(self):
        """Each field with its size. A star marks those that can come again."""
        for kind, row in {
                b"NPC_": "ACBS:24 AIDT:20 DATA:0 DNAM:52 NAM5:2 NAM6:4 NAM7:4 NAM8:4 QNAM:12 RNAM:4 CNAM:4 OBND:12",
                b"PACK": "PKDT:12 PSDT:12 PKCU:12 XNAM:1 POBA:0 POEA:0 POCA:0", b"DLBR": "QNAM:4 TNAM:4 DNAM:4 SNAM:4",
                b"DIAL": "PNAM:4 DATA:4 SNAM:4 TIFC:4", b"INFO": "ENAM:4 CNAM:1", b"GLOB": "FNAM:1 FLTV:4",
                b"BOOK": "OBND:12 DATA:16", b"KEYM": "OBND:12 DATA:8", b"LIGH": "OBND:12 DATA:48 FNAM:4",
                b"TXST": "OBND:12 DNAM:2", b"STAT": "OBND:12 DNAM:12", b"MSTT": "OBND:12 DATA:1",
                b"DOOR": "OBND:12 FNAM:1", b"ACTI": "OBND:12 PNAM:4 FNAM:2",
                b"FURN": "OBND:12 PNAM:4 FNAM:2 MNAM:4 WBDT:2",
                b"WEAP": "OBND:12 DATA:10 DNAM:100 CRDT:24 VNAM:4",
                b"FACT": "DATA:4 CRVA:20 VENV:12", b"PERK": "DATA:5*", b"ACHR": "NAME:4 DATA:24"}.items():
            for tag, size in (word.split(":") for word in row.split()):
                tag, many, size = tag.encode(), "*" in size, int(size.strip("*"))

                def changed(change):
                    found = esp.load(single(kind))
                    change(next(record for record in found.records if record.kind == kind))
                    return esp.dump(found)

                with self.subTest(kind, tag=tag):
                    self.assertEqual(len(next(row for row in esp.load(single(kind)).records
                                              if row.kind == kind).first(tag)), size)
                    for reason, change in (
                            ("lacks", lambda row: replace(row, tag, None)),
                            ("bytes in", lambda row: replace(row, tag, bytes(size + 1))),
                            ("twice", lambda row: row.fields.append((tag, row.first(tag))))):
                        if reason != "twice" or not many:
                            with self.assertRaisesRegex(ValueError, reason):
                                esp.check(changed(change))

    def test_a_number_ahead_of_a_form_decides_what_it_is(self):
        """A place is around something, in a cell or around a link with a keyword. A perk has parts of several sorts."""
        package = [row for row in needed(b"PACK") if row[0] != b"PKCU"]
        perk = needed(b"PERK")
        rows = {
            "a cell": (b"PACK", b"CELL", lambda form: needed(b"PACK", (b"PLDT", u32(1, form, 0)))),
            "a linked place": (b"PACK", b"KYWD", lambda form: needed(b"PACK", (b"PLDT", u32(6, form, 0)))),
            "a linked person": (b"PACK", b"KYWD", lambda form: needed(b"PACK", (b"PTDA", u32(3, form, 0)))),
            "a combat style": (b"PACK", b"CSTY", lambda form: [*package, (b"CNAM", u32(form)), (b"PKCU", bytes(12))]),
            "a merchant's cell": (b"FACT", b"CELL", lambda form: needed(b"FACT", (b"PLVD", u32(1, form, 0)))),
            "a quest": (b"PERK", b"QUST", lambda form: [*perk, (b"PRKE", bytes(3)), (b"DATA", u32(form, 20))]),
            "an ability": (b"PERK", b"SPEL", lambda form: [*perk, (b"PRKE", b"\1\0\0"), (b"DATA", u32(form))]),
            "a spell": (b"PERK", b"SPEL", lambda form: [*perk, (b"EPFT", b"\5"), (b"EPFD", u32(form))]),
            "loot": (b"PERK", b"LVLI", lambda form: [*perk, (b"EPFT", b"\3"), (b"EPFD", u32(form))]),
            "a lesson": (b"BOOK", b"SPEL", lambda form: needed(b"BOOK", (b"DATA", u32(4, form, 0, 0))))}
        for name, (kind, right, fields) in rows.items():
            for sort in {right for _, right, _ in rows.values()}:
                plugin = Plugin("Mine.esp")
                plugin.add(kind, 0x800, "Thing", fields(put(plugin, sort, 0x900, "Target")))
                with self.subTest(name, leads_to=sort):
                    if sort == right:
                        plugin.data()
                    else:
                        with self.assertRaisesRegex(ValueError, "wrong sort of record"):
                            plugin.data()
        for kind, fields in {  # These numbers only look like a form
                "a value of a package": (b"PACK", needed(b"PACK", (b"CNAM", u32(0x010008FF)))),
                "an alias": (b"PACK", needed(b"PACK", (b"PLDT", u32(8, 0x010008FF, 0)))),
                "a factor": (b"PERK", [*perk, (b"EPFT", b"\1"), (b"EPFD", u32(0x010008FF))]),
                "a skill": (b"BOOK", needed(b"BOOK", (b"DATA", u32(1, 0x010008FF, 0, 0))))}.values():
            single(kind, *fields)
        for part, size in ((0, 4), (1, 8), (2, 5), (9, 3)):  # Each sort of effect has a size of its own
            with self.subTest(part), self.assertRaisesRegex(ValueError, "bytes in"):
                single(b"PERK", *perk, (b"PRKE", bytes([part, 0, 0])), (b"DATA", bytes(size)))

    def test_lists_are_followed_to_their_end_and_counted(self):
        def keywords(*forms):
            return (b"KSIZ", u32(2)), (b"KWDA", b"".join(forms))

        def items(*forms):
            return (b"LLCT", b"\2"), *((b"LVLO", bytes(4) + form + bytes(4)) for form in forms)

        def spells(*forms):
            return (b"SPCT", u32(2)), *((b"SPLO", form) for form in forms)

        def perks(*forms):
            return (b"PRKZ", u32(2)), *((b"PRKR", form + b"\1\0\0\0") for form in forms)

        gold, missing = u32(0xF), u32(0x010008FF)
        for kind, rows in ((b"MISC", keywords), (b"LVLI", items), (b"NPC_", spells), (b"NPC_", perks)):
            single(kind, *rows(gold, gold))
            for forms, reason in (((gold, missing), "missing form"), ((gold,), "wrong count")):
                with self.subTest(kind, reason=reason), self.assertRaisesRegex(ValueError, reason):
                    single(kind, *rows(*forms))

    def test_what_the_official_files_do_differently_is_accepted(self):
        def old_record(found, rows):  # Its fields had other sizes
            rows[0x810].version = 18
            replace(rows[0x810], b"DATA", b"\1")

        def deleted(found, rows):
            rows[0x822].flags = DELETED
            rows[0x822].fields.clear()

        def items_of_an_alias(found, rows):  # Some old quests do not say how many there are
            rows[0x800].fields.append((b"CNTO", u32(0xF, 1)))

        for change in (old_record, deleted, items_of_an_alias):
            with self.subTest(change.__name__):
                esp.check(damaged(change))

    def test_wrong_sizes_counts_and_missing_fields_are_refused(self):
        def change(number, tag, payload):
            return lambda found, rows: replace(rows[number], tag, payload)

        for number, rows in {
                0x800: ((b"DNAM", 8), (b"NEXT", 1), (b"ANAM", 0), (b"ALST", 0), (b"FNAM", 1), (b"ALED", 1)),
                0x801: ((b"OBND", 6), (b"COCT", 1), (b"CNTO", 12), (b"DATA", 1)),
                0x802: ((b"INAM", 0), (b"DNAM", 1)), 0x810: ((b"DATA", 1), (b"XCLL", 64), (b"XCLW", 0)),
                0x822: ((b"NAME", 0), (b"DATA", 20)), 0x823: ((b"XSCL", 8),),
                0x824: ((b"NAME", 0), (b"DATA", 20))}.items():
            for tag, size in rows:
                self.refuse("bytes in", change(number, tag, b"\1" * size))
        self.refuse("bytes in", lambda found, rows: replace(found.header, b"DATA", bytes(4)))
        self.refuse("wrong count", lambda found, rows: rows[0x800].fields.extend(
            [(b"COCT", u32(2)), (b"CNTO", u32(0xF, 1))]))
        for number, tag in ((0x822, b"DATA"), (0x824, b"NAME"), (0x800, b"DNAM"), (0x802, b"DESC")):
            self.refuse("lacks", change(number, tag, None))
        for count in (u32(2), None):
            self.refuse("wrong count", change(0x801, b"COCT", count))
        for number, tag, payload in ((0x801, b"FULL", u32(0x4C20)), (0x801, b"FULL", u32(0x01234567)),
                                     (0x802, b"ITXT", b"Leave"), (0x801, b"EDID", b"\0\0"),
                                     (0x802, b"DESC", u32(0x4C20))):
            self.refuse("no plain text", change(number, tag, payload))

    def test_only_lists_repeat_a_field(self):
        def twice(number, tag):
            def change(found, rows):
                rows[number].fields.append((tag, rows[number].first(tag)))
            return change

        for number, tag in ((0x801, b"EDID"), (0x823, b"VMAD"), (0x810, b"LTMP"), (0x822, b"DATA"),
                            (0x802, b"FULL")):
            self.refuse("twice", twice(number, tag))
        esp.check(damaged(twice(0x802, b"ITXT")))  # Another button

    def test_localized_file_holds_numbers_in_place_of_texts(self):
        def localize(found, rows):
            found.header.flags = 0x80
            replace(rows[0x801], b"FULL", u32(0x4C20))

        def master(found, rows):
            localize(found, rows)
            found.header.flags = 1

        esp.check(damaged(localize))
        self.refuse("no plain text", master)

    def test_exterior_cells_belong_to_blocks_of_the_map(self):
        def world(block, subblock, place=(5, -2), flags=0):
            row = field(b"DATA", b"\2\0") + (field(b"XCLC", pack("<iiI", *place, 0)) if place else b"")
            cell, label = record(b"CELL", 0x0100080A, row, flags=flags), u32(0x0100080A)
            ground = record(b"LAND", 0x0100080B, b"") + record(b"NAVM", 0x0100080C, b"")
            cell += group(label, group(label, ground, 9), 6)
            inside = group(pack("<hh", *block), group(pack("<hh", *subblock), cell, 5), 4)
            home = record(b"WRLD", 0x01000809, field(b"EDID", z("Fields")))
            return header(10, 0x80D, "Skyrim.esm") + group(b"WRLD", home + group(u32(0x01000809), inside, 1))

        esp.check(world((-1, 0), (-1, 0)))  # Labels hold the row first
        esp.check(world((1, -2), (4, -5), (-40, 39)))
        for labels, options in ((((0, -1), (-1, 0)), {}), (((-1, 0), (0, -1)), {}),
                                (((-1, 0), (-1, 0)), {"place": (8, -2)}), (((-1, 0), (-1, 0)), {"place": ()}),
                                (((-1, 0), (-1, 0)), {"flags": 0x400})):
            with self.subTest(labels, **options), self.assertRaises(ValueError):
                esp.check(world(*labels, **options))


    def test_answers_follow_their_topic(self):
        def talk(label, count=1):
            topic = record(b"DIAL", 0x01000800, b"".join(field(*row) for row in needed(b"DIAL", (b"TIFC", u32(count)))))
            answer = record(b"INFO", 0x01000801, b"".join(field(*row) for row in needed(b"INFO")))
            return header(4, 0x802, "Skyrim.esm") + group(b"DIAL", topic + group(u32(label), answer, 7))

        esp.check(talk(0x01000800))
        with self.assertRaisesRegex(ValueError, "misplaced"):
            esp.check(talk(0x01000801))
        with self.assertRaisesRegex(ValueError, "counts 2 answers and has 1"):
            esp.check(talk(0x01000800, 2))


class MasterTests(unittest.TestCase):
    """With the first master at hand, links into it are followed as well."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "Skyrim.esm"
        people = [master_record(b"ACHR", 0x501, flags=esp.PERSISTENT_FLAG), master_record(b"ACHR", 0x502)]
        self.path.write_bytes(master_file(
            group(b"FACT", master_record(b"FACT", 0x503) + master_record(b"FACT", 0x504, flags=DELETED)),
            group(b"NPC_", master_record(b"NPC_", 0x500, field(b"EDID", z("Farmer")))),
            group(b"QUST", master_record(b"QUST", 0x505)), group(b"CELL", b"".join(people))))

    def test_forms_of_the_master_have_to_exist_and_to_fit(self):
        rows = {
            "the player": (condition("GetRelationshipRank", Form(0x14)), None),
            "a person": (condition("GetIsID", Form(0x500)), None),
            "somebody who is always there": (condition("GetDead", of=Form(0x501)), None),
            "somebody who comes and goes": (condition("GetDead", of=Form(0x502)), "has to be persistent"),
            "a faction": (condition("GetIsID", Form(0x503)), "wrong sort of record"),
            "a deleted faction": (condition("GetInFaction", Form(0x504)), "missing form 00000504"),
            "nothing": (condition("GetIsID", Form(0x5FF)), "missing form 000005FF"),
            "the player's base in place of the player": (condition("GetRelationshipRank", Form(0x500)), "wrong sort")}
        for name, (row, reason) in rows.items():
            plugin = Plugin("Mine.esp")
            plugin.quest(0x800, "Mine", conditions=[row])
            data = plugin.data()  # Without the master nothing is wrong
            with self.subTest(name):
                if reason:
                    with self.assertRaisesRegex(ValueError, reason):
                        esp.check(data, self.path)
                else:
                    self.assertEqual(esp.check(data, self.path), esp.check(data))

    def test_an_alias_of_a_stock_quest_counts_as_known(self):
        plugin = Plugin("Mine.esp")
        plugin.quest(0x800, "Mine", [Script("Bank", {"Steward": AliasOf(Form(0x505), 7)})])
        esp.check(plugin.data(), self.path)

    def test_damaged_master_is_refused(self):
        plugin = Plugin("Mine.esp")
        plugin.quest(0x800, "Mine")
        for cut in (1, 30):
            self.path.write_bytes(self.path.read_bytes()[:-cut])
            with self.assertRaisesRegex(ValueError, "Skyrim.esm: truncated record"):
                esp.check(plugin.data(), self.path)


def official_file():
    """A stock plugin of moderate size, or None without the game."""
    try:
        path = installed_game() / "Data" / "HearthFires.esm"
    except (OSError, ValueError):
        return None
    return path if path.is_file() else None


@unittest.skipUnless(official_file(), "Skyrim SE is not installed")
class OfficialFileTests(unittest.TestCase):
    def test_stock_plugin_passes_the_check_and_survives_a_round_trip(self):
        found = esp.check(official_file().read_bytes())
        self.assertEqual(esp.load(esp.dump(found)), found)
        attached = [(row.kind, row.first(b"VMAD")) for row in found.records if row.first(b"VMAD")]
        self.assertGreater(len(attached), 1000)
        for kind, payload in attached:
            self.assertEqual(write_scripts(kind, read_scripts(kind, payload)), payload)

    def test_every_link_into_the_game_leads_to_the_right_kind_of_record(self):
        esp.check(official_file().read_bytes(), official_file().with_name("Skyrim.esm"))


if __name__ == "__main__":
    unittest.main()
