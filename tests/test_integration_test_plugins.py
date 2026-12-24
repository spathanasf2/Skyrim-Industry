"""The two plugins with which Skyrim tests itself, and the check of every script attachment."""

from pathlib import Path
import re
import struct
import unittest

from integration import esp, pex
from integration.branch_plugin import BORROWED, check_scripts
from integration.test_plugins import (BATTERY_SCRIPTS, BRANCHES, KINDS, PROBE_SCRIPTS, STRANGERS, Workshop, battery,
                                      probe)


SOURCES = Path(__file__).resolve().parents[1] / "integration" / "scripts"


def declared(name):
    """The attachable side of a script, read from its source. Needs no Creation Kit."""
    source = (SOURCES / f"{name}.psc").read_text(encoding="ascii")
    title, parent = re.match(r"Scriptname (\w+) (?:extends (\w+)|Hidden)", source).groups("")
    rows = re.findall(r"^(\w+(?:\[\])?) Property (\w+)(?: = \S+)? Auto( Hidden)?$", source, re.MULTILINE)
    return pex.Script(title, parent.lower(), properties={
        key.lower(): pex.Property(key, kind.lower(), f"::{key}_var", flags=bool(hidden)) for kind, key, hidden in rows})


def scripts(names):
    return {name: declared(name) for name in names}


class Contents:
    """A finished plugin, looked at the way the game would find things."""

    def __init__(self, files):
        (name,) = [path for path in files if path.endswith(".esp")]
        self.rows = {row.id: row for row in esp.load(files[name]).records}
        self.names = {(row.first(b"EDID") or b"\0")[:-1].decode(): row for row in self.rows.values()}
        starts = files[f"SEQ/{name[:-4]}.seq"]
        self.starts = {self.name(raw) for raw, in struct.iter_unpack("<I", starts)}

    def name(self, raw):
        return self.rows[raw].first(b"EDID")[:-1].decode()

    def script(self, name):
        row = self.names[name]
        return esp.read_scripts(row.kind, row.first(b"VMAD")).scripts[0]

    def cell(self, form):
        return self.name(dict(self.rows[form].groups)[esp.CELL])


class ProbeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.found = Contents(probe(scripts(PROBE_SCRIPTS)))
        cls.given = cls.found.script("SIProbeQuest").properties

    def test_boxes_stand_where_the_questions_need_them(self):
        room, rows = self.given["TestRoom"], self.found.rows
        self.assertEqual({self.found.cell(self.given[name]) for name in ("Marker", "NearBox", "HiddenBox")},
                         {"SIProbeRoom"})
        self.assertEqual({self.found.cell(self.given[name]) for name in ("FarBox", "FarBoxTwo")}, {"SIProbeStore"})
        self.assertEqual(self.found.cell(self.given["FarMarker"]), "SIProbeAway")
        self.assertEqual(self.found.name(room), "SIProbeRoom")
        self.assertTrue(rows[self.given["HiddenBox"]].flags & 0x800)
        self.assertFalse(rows[self.given["NearBox"]].flags & 0x800)
        self.assertNotEqual(self.given["FarBox"], self.given["FarBoxTwo"])

    def test_loose_box_is_the_only_one_of_its_kind_and_temporary(self):
        loose = [row for row in self.found.rows.values() if row.kind == b"REFR"
                 and row.first(b"NAME") == struct.pack("<I", self.given["LooseType"])]
        self.assertEqual(len(loose), 1)
        self.assertFalse(loose[0].flags & esp.PERSISTENT_FLAG)
        self.assertEqual(loose[0].groups[-1][0], esp.TEMPORARY)

    def test_start_list_leaves_out_exactly_the_unlisted_quest(self):
        self.assertEqual(self.found.starts, {"SIProbeQuest", "SIProbeRepeating"})
        flags = {name: self.found.names[name].first(b"DNAM")[:2] for name in
                 ("SIProbeQuest", "SIProbeUnlisted", "SIProbeRepeating")}
        self.assertEqual(flags["SIProbeQuest"], flags["SIProbeUnlisted"])
        self.assertEqual(int.from_bytes(flags["SIProbeUnlisted"], "little")
                         - int.from_bytes(flags["SIProbeRepeating"], "little"),
                         esp.ONCE)

    def test_boxes_begin_empty(self):
        for row in self.found.rows.values():
            if row.kind == b"CONT":
                self.assertFalse(row.first(b"CNTO"))
                self.assertEqual(row.first(b"DATA"), bytes(5))


class BatteryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.found = Contents(battery(scripts(BATTERY_SCRIPTS)))
        cls.given = cls.found.script("SIBatteryQuest").properties
        cls.branches = [cls.found.script(cls.found.name(form)) for form in cls.given["Branches"]]

    def test_branches_come_in_the_order_the_script_expects(self):
        self.assertEqual(tuple(row.properties["Tag"] for row in self.branches), BRANCHES)
        # The script addresses them by number, so its own description has to agree
        order = re.search(r"\{(Quiet,.*?)\.\}", (SOURCES / "SIBattery.psc").read_text(encoding="ascii")).group(1)
        self.assertEqual(len(order.replace("take 800 and deposit 200", "rescue").split(", ")), len(BRANCHES))

    def test_no_two_branches_share_a_box_or_a_desk(self):
        boxes = [row.properties[name] for row in self.branches for name in ("VaultBox", "MineBox", "ForgeBox", "Desk")]
        self.assertEqual(len(set(boxes)), 4 * len(BRANCHES))
        for row in self.branches:
            cells = {self.found.cell(row.properties[name]) for name in ("VaultBox", "MineBox", "ForgeBox", "Desk")}
            self.assertEqual(len(cells), 1)

    def test_half_of_the_branches_are_never_visited(self):
        room = self.found.cell(self.given["Marker"])
        near = [self.found.cell(row.properties["VaultBox"]) == room for row in self.branches]
        self.assertEqual(near, [True] * 4 + [False] * 4)

    def test_strangers_crowd_the_last_branch(self):
        callers = [self.found.script(self.found.name(form)) for form in self.given["Callers"]]
        self.assertEqual(len(callers), STRANGERS)
        self.assertEqual({row.properties["Branch"] for row in callers}, {self.given["Branches"][-1]})

    def test_every_quest_starts_and_every_branch_hears_of_a_loaded_save(self):
        quests = [row for row in self.found.rows.values() if row.kind == b"QUST"]
        self.assertEqual(self.found.starts, {self.found.name(row.id) for row in quests})
        for form in self.given["Branches"]:
            row = self.found.rows[form]
            (alias, attached), = esp.read_scripts(row.kind, row.first(b"VMAD")).aliases
            self.assertEqual((alias.quest, alias.number, attached[0].name), (form, 0, "SIPlayer"))
            self.assertEqual(row.first(b"ALFR"), struct.pack("<I", 0x14))


class AttachmentTests(unittest.TestCase):
    """A wrong attachment loads without a word in the game and then does nothing."""

    def plugin(self, change=lambda given, shop: None, name="SIPlugTest"):
        shop = Workshop("SITest.esp", "")
        kind = shop.crate("SITestBox")
        room, marker = shop.room("SITestRoom", 1)
        branch = shop.quest("SITestBranch", esp.Script("SIBranch"))
        given = dict(Branch=esp.Form(branch), Boxes=[esp.Form(shop.put(room, kind, (x, 0, 0))) for x in (0, 50)],
                     Gold=esp.Form(shop.stock(0xF)), Room=esp.Form(room), Kind=esp.Form(kind), Count=3)
        self.forms = dict(given, marker=marker)
        change(given, shop)
        shop.quest("SITestQuest", esp.Script(name, given))
        return shop.plugin.data()

    def check(self, *args, **kwargs):
        held = {name: pex.Property(name, kind, "" if name == "Reads" else f"::{name}_var", flags=name == "Spare")
                for name, kind in dict(Branch="sibranch", Boxes="objectreference[]", Gold="miscobject", Room="cell",
                                       Kind="container", Count="int", Spare="quest", Reads="int").items()}
        compiled = {"SIPlugTest": pex.Script("SIPlugTest", "quest", properties={k.lower(): v for k, v in held.items()}),
                    "SIBranch": pex.Script("SIBranch", "quest")}
        return check_scripts(self.plugin(*args, **kwargs), compiled, KINDS)

    def test_right_attachments_pass(self):
        self.assertTrue(self.check().records)
        self.check(lambda given, _: given.pop("Count"))  # A number has a default

    def test_every_wrong_attachment_is_refused(self):
        gold, sword = (esp.Form(BORROWED[name][0]) for name in ("Gold", "Sword"))
        changes = {
            "is empty": [lambda given, _, name=name: given.pop(name)
                         for name in ("Branch", "Boxes", "Gold", "Room", "Kind")],
            "has no property": [lambda given, _: given.update(Gould=gold), lambda given, _: given.update(boxes2=1)],
            "does not take": [lambda given, _: given.update(Count=gold), lambda given, _: given.update(Gold=3),
                              lambda given, _: given.update(Gold=[gold]), lambda given, _: given.update(Reads=3),
                              lambda given, _: given.update(Boxes=given["Boxes"][0])],
            "needs a": [lambda given, _: given.update(Gold=sword), lambda given, _: given.update(Gold=given["Kind"]),
                        lambda given, _: given.update(Kind=given["Boxes"][0]),
                        lambda given, _: given.update(Room=given["Branch"]),
                        lambda given, _: given.update(Branch=given["Boxes"][0]),
                        lambda given, _: given.update(Gold=esp.Form(0)),
                        lambda given, _: given.update(Boxes=[given["Boxes"][0], given["Kind"]]),
                        lambda given, shop: given.update(Branch=esp.Form(
                            shop.quest("SIOther", esp.Script("SIPlugTest", dict(given)))))]}
        for expected, rows in changes.items():
            for i, change in enumerate(rows):
                with self.subTest(expected, number=i), self.assertRaisesRegex(ValueError, expected):
                    self.check(change)

    def test_unknown_script_is_refused(self):
        with self.assertRaisesRegex(ValueError, "not part of this build"):
            self.check(name="SIForgotten")


if __name__ == "__main__":
    unittest.main()
