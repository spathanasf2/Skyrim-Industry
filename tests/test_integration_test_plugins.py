"""The plugins with which Skyrim tests itself, and the check of every script attachment."""

from pathlib import Path
import re
import struct
import unittest

from integration import esp, pex
from integration.branch_plugin import BORROWED, HOLDS, check_scripts
from integration.test_plugins import (BATTERY_SCRIPTS, BRANCHES, KINDS, PROBE_SCRIPTS, STRANGERS, Workshop, battery,
                                      probe)
from tests.test_integration_esp import needed, put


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

    def test_most_of_the_branches_are_never_visited(self):
        room = self.found.cell(self.given["Marker"])
        near = [self.found.cell(row.properties["VaultBox"]) == room for row in self.branches]
        self.assertEqual(near, [True] * 4 + [False] * (len(BRANCHES) - 4))

    def test_strangers_crowd_one_branch(self):
        callers = [self.found.script(self.found.name(form)) for form in self.given["Callers"]]
        self.assertEqual(len(callers), STRANGERS)
        self.assertEqual({row.properties["Branch"] for row in callers},
                         {self.given["Branches"][BRANCHES.index("crowd")]})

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

    def test_a_plugin_beside_the_mod_knows_its_forms(self):
        """Such a plugin names the mod as a master. The check needs its contents to know what a link leads to."""
        mod = Workshop("SIMod.esp", "")
        branch = mod.quest("SIBranchQuest", esp.Script("SIBranch"))
        compiled = {"SIBranch": pex.Script("SIBranch", "quest"), "SIBeside": pex.Script(
            "SIBeside", "quest", properties={"branch": pex.Property("Branch", "sibranch", "::Branch_var")})}

        def finish(**more):
            shop = Workshop("SITest.esp", "", ("Skyrim.esm", "SIMod.esp"))
            there = esp.Form(shop.plugin.ref(f"SIMod.esp:{branch & 0xFFFFFF:08X}"))
            shop.quest("SITestQuest", esp.Script("SIBeside", {"Branch": there}))
            return shop.finish(compiled, **more)

        with self.assertRaisesRegex(ValueError, "SIBeside.Branch on .* needs a sibranch"):
            finish()
        files = finish(master=esp.load(mod.plugin.data()))
        self.assertEqual(esp.load(files["SITest.esp"]).masters, ("Skyrim.esm", "SIMod.esp"))
        self.assertEqual(files["SEQ/SITest.seq"], struct.pack("<I", 0x02000800))

    def test_unknown_script_is_refused(self):
        with self.assertRaisesRegex(ValueError, "not part of this build"):
            self.check(name="SIForgotten")


def compiled(name, parent, function=None, takes=(), **properties):
    """A script with these properties by type and one function."""
    functions = {function.lower(): pex.Function(function, params=[(f"p{i}", kind) for i, kind in enumerate(takes)])
                 } if function else {}
    return pex.Script(name, parent, states={"": functions}, properties={
        key.lower(): pex.Property(key, kind, f"::{key}_var") for key, kind in properties.items()})


class PeopleAttachmentTests(unittest.TestCase):
    """Scripts on people and packages, and the functions that answers and packages call."""

    def plugin(self, **given):
        """A clerk with a script, where she stands, what she does and what she says. Then a quest that knows them."""
        plugin = esp.Plugin("SITest.esp")

        def calls(script):
            return dict(scripts=[esp.Script(script)],
                        fragments=esp.Fragments(script, 2, [((1,), script, "Fragment_0")]))

        forms = dict(player=esp.Form(0x14), box=put(plugin, b"REFR", 0x801, "Box"),
                     clerk=plugin.add(b"NPC_", 0x803, "Clerk", needed(b"NPC_", esp.bounds((0, 0, 0), (1, 1, 1))),
                                      [esp.Script("SIClerk")]))
        room = plugin.interior(0x804, "Office")
        forms["placed"] = plugin.place(room, 0x805, forms["clerk"], (0, 0, 0), kind=b"ACHR", persistent=True)
        forms["package"] = plugin.add(b"PACK", 0x806, "Errand", needed(b"PACK"), **calls("SIErrand"))
        forms["topic"] = plugin.topic(0x807, "Hello", needed(b"DIAL")[:-1])
        forms["answer"] = plugin.answer(forms["topic"], 0x808, [], **calls("SIAnswer"))
        self.forms = forms
        plugin.quest(0x809, "Bank", [esp.Script("SIBank", {key: forms[name] for key, name in given.items()})],
                     [esp.Alias(0, "Clerk", forms["placed"], (esp.Script("SIWatch"),))])
        return plugin.data()

    def check(self, *scripts, data=None, **properties):
        """properties are (type, name of a form) by property. scripts take the place of those of the same name."""
        usual = [compiled("SIClerk", "actor"), compiled("SIWatch", "ReferenceAlias"),
                 compiled("SIErrand", "Package", "Fragment_0", ["Actor"]),
                 compiled("SIAnswer", "TopicInfo", "Fragment_0", ["ObjectReference"]),
                 compiled("SIBank", "Quest", **{key: kind for key, (kind, _) in properties.items()})]
        data = data or self.plugin(**{key: name for key, (_, name) in properties.items()})
        return check_scripts(data, {row.name: row for row in (*usual, *scripts)}, KINDS)

    def test_right_attachments_pass(self):
        self.check(Who=("Actor", "placed"), You=("Actor", "player"), There=("ObjectReference", "placed"),
                   Clerk=("SIClerk", "placed"), Kind=("ActorBase", "clerk"), Errand=("Package", "package"),
                   Hello=("Topic", "topic"), Answer=("SIAnswer", "answer"), Any=("TopicInfo", "answer"))
        self.check(compiled("SIAnswer", "SITold"), compiled("SITold", "TopicInfo", "FRAGMENT_0", ["objectreference"]))

    def test_properties_need_the_right_people(self):
        for kind, name in (("Actor", "box"), ("Actor", "clerk"), ("SIClerk", "box"), ("ActorBase", "placed"),
                           ("Package", "topic"), ("Topic", "answer"), ("TopicInfo", "topic"), ("SIAnswer", "package"),
                           ("ObjectReference", "clerk"), ("SIClerk", "player")):
            with self.subTest(kind, given=name), self.assertRaisesRegex(ValueError, f"SIBank.Who on .* needs a {kind}"):
                self.check(Who=(kind, name))

    def test_scripts_have_to_extend_what_they_are_on(self):
        for script, reason in (
                (compiled("SIClerk", "TopicInfo"), "SIClerk on NPC_ .* has to extend actor or objectreference"),
                (compiled("SIErrand", "Quest", "Fragment_0", ["Actor"]), "SIErrand on PACK .* has to extend package"),
                (compiled("SIAnswer", "SIBank", "Fragment_0", ["ObjectReference"]), "SIAnswer on INFO .* topicinfo"),
                (compiled("SIWatch", "ObjectReference"), "SIWatch on QUST .* has to extend referencealias"),
                (compiled("SIBank", "ReferenceAlias"), "SIBank on QUST .* has to extend quest")):
            with self.subTest(script.name), self.assertRaisesRegex(ValueError, reason):
                self.check(script)
        self.check(compiled("SIClerk", "ObjectReference"))

    def test_functions_that_the_game_calls_have_to_exist_and_to_take_what_they_get(self):
        for script, parent, kind, right in (("SIAnswer", "TopicInfo", "INFO", "ObjectReference"),
                                            ("SIErrand", "Package", "PACK", "Actor")):
            for function, takes in (("Fragment_1", [right]), ("Fragment_0", []), ("Fragment_0", [right, right]),
                                    ("Fragment_0", ["Quest"]), (None, [])):
                with self.subTest(script, function=function, takes=takes):
                    with self.assertRaisesRegex(ValueError, f"{kind} .* calls {script}.Fragment_0, which is missing"):
                        self.check(compiled(script, parent, function, takes))

    def test_functions_of_a_script_that_is_not_attached_are_refused(self):
        found = esp.load(self.plugin())
        row = next(row for row in found.records if row.kind == b"INFO")
        attached = esp.read_scripts(b"INFO", row.first(b"VMAD"))
        attached.scripts.clear()
        row.fields[0] = b"VMAD", esp.write_scripts(b"INFO", attached)
        with self.assertRaisesRegex(ValueError, "INFO .* calls SIAnswer.Fragment_0"):
            self.check(data=esp.dump(found))

    def test_a_value_has_exactly_the_type_of_its_property(self):
        """Read in SkyrimSE.exe: any other is dropped, even a whole number for a Float, and the property stays empty.
        All 5,903 plain values on official people, packages, answers and quests have the right type."""
        gold = esp.Form(0xF)
        for kind, right, wrong in (("Float", 2.0, (2, True, "2", gold)), ("Int", 2, (2.0, True, "2", gold)),
                                   ("Bool", True, (1, 1.0, "True")), ("String", "2", (2, 2.0, gold)),
                                   ("Float[]", [2.0, 8.5], ([2, 8], 2.0)), ("Int[]", [2], ([2.0], 2)),
                                   ("MiscObject", gold, (15, "Gold", [gold]))):
            for value in (right, *wrong):
                plugin = esp.Plugin("SITest.esp")
                plugin.quest(0x800, "Bank", [esp.Script("SIBank", {"What": value})])
                script = {"SIBank": compiled("SIBank", "Quest", What=kind)}
                with self.subTest(kind, given=value):
                    if value is right:
                        check_scripts(plugin.data(), script, KINDS)
                    else:
                        with self.assertRaisesRegex(ValueError, "SIBank.What on QUST 01000800 Bank does not take"):
                            check_scripts(plugin.data(), script, KINDS)

    def test_a_type_that_nobody_knows_is_named(self):
        with self.assertRaisesRegex(ValueError, "SIBank.Who on QUST .* has the type Race, which HOLDS does not have"):
            self.check(Who=("Race", "clerk"))

    def test_every_type_of_property_knows_its_kind_of_record(self):
        for kind, held in HOLDS.items():
            for sort in (*held, b"CLAS") if held != (b"WRLD",) else ():  # We name worlds and never make one
                plugin = esp.Plugin("SITest.esp")
                form = put(plugin, sort, 0x801, "Target")
                plugin.quest(0x800, "Bank", [esp.Script("SIBank", {"What": form})])
                script = {"SIBank": compiled("SIBank", "Quest", What=kind)}
                with self.subTest(kind, given=sort):
                    if sort in held:
                        check_scripts(plugin.data(), script, KINDS)
                    else:
                        with self.assertRaisesRegex(ValueError, f"needs a {kind}"):
                            check_scripts(plugin.data(), script, KINDS)


if __name__ == "__main__":
    unittest.main()
