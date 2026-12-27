"""The bank and the smithy, built from an invented game so that the tests run anywhere.

test_integration_assembly.py looks at the finished mod, for which Skyrim has to be installed.
"""

import copy
import json
import math
from pathlib import Path
import re
import struct
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import branch
from integration import branch_plugin, esp, releases
from integration.branch_plugin import (BORROWED, COIN_WEIGHT, COPIED, IDS, NAME, SCRIPTS, TEXTS, build, heavy_coin,
                                       named)
from integration.branch_plugin import SITE as REAL
from records import Record
from tests.test_integration_test_plugins import SOURCES, Contents, compiled, scripts


def row(name, number, form, at, turn=(0, 0, 0), **more):
    return dict(name=name, id=number, form=form, at=list(at), turn=list(turn), **more)


SITE = {
    "shell": {"cell": "0165B6", "keep": ["0000A1", "0000A2"]},
    "models": [
        dict(name="SIIngotStack", id="840", kind="STAT", mesh=r"Clutter\Ingot.nif", low=[-12, -5, -2], high=[12, 5, 2]),
        dict(name="SIVaultDoor", id="841", kind="DOOR", title="Strongroom", mesh=r"Bars.nif", low=[-64, -8, -87],
             high=[82, 8, 89], opens="0A0B0C", closes="0D0E0F"),
        dict(name="SIPage", id="842", kind="STAT", mesh=r"Sheet.nif", low=[-25, -25, 0], high=[25, 24, 0],
             picture=["Sheet:0", 3, "SIWriting"]),
        dict(name="SIWriting", id="843", kind="TXST", colour=r"Page.dds", relief=r"Page_n.dds")],
    "inside": [
        row("VaultBox", "900", "SIStrongbox", (10, 20, 30), persistent=True, owner="SIBankers"),
        row("ExitDoor", "901", "00D00D", (0, -600, 0), persistent=True, leads_to="StreetDoor",
            arrive=[[0, -500, 0], [0, 0, 0]]),
        row("VaultDoor", "902", "SIVaultDoor", (0, 100, 0), persistent=True, owner="SIBankers", lock=25),
        row("Page", "904", "SIPage", (0, 90, 0)), row("Table", "905", "094192", (0, 80, 0), daylight="00CAFE"),
        row("AccountBook", "903", "SIAccountBook", (50, 0, 60), scale=0.8, persistent=True)],
    "outside": [
        row("StreetDoor", "980", "00D00D", (5000, 6000, 0), (0, 0, 3), leads_to="ExitDoor",
            arrive=[[5100, 6000, 0], [0, 0, 1.5]]),
        row("MineNotice", "981", "SINoticeSheet", (5200, 6000, 90)),
        row("OrderBook", "982", "SIOrderBook", (5300, 6000, 50)),
        row("ForgeBox", "983", "SISmithStock", (5350, 6000, 0), owner="Smiths"),
        row("MineBox", "984", "SICashBox", (5200, 6000, 0), owner="Smiths"),
        row("Stack2", "991", "SIIngotStack", (5400, 6000, 0), disabled=True),
        row("Stack1", "990", "SIIngotStack", (5390, 6000, 0), disabled=True),
        row("Stack1b", "9B0", "SIIngotStack", (5392, 6000, 0), follows="Stack1"),
        row("Blade1", "9A0", "00BEEF", (5410, 6000, 0), disabled=True)]}


def record(key, kind, fields, flags=0, world=0):
    return Record(f"Skyrim.esm:{key:08X}", kind, "Skyrim.esm", (), fields, flags, b"", world)


def piece(key, base, at, **more):
    fields = {b"NAME": [struct.pack("<I", base)], **{tag.encode(): [data] for tag, data in more.items()}}
    return record(key, b"REFR", {**fields, b"DATA": [struct.pack("<6f", *at, 0, 0, 1.5)]})


def invented(site=SITE):
    """What stock() would return: a world, its persistent cell, a shop and the pieces of its walls."""
    grid, light = struct.pack("<iiI", 0, 0, 0), bytes(92)
    found = {name: record(number, kind, {b"EDID": [name.encode() + b"\0"]})
             for name, (number, kind) in BORROWED.items()}
    found["Whiterun"] = record(0x01A26F, b"WRLD", {
        b"EDID": [b"WhiterunWorld\0"], b"FULL": [b"\x20\x4c\0\0"], b"OFST": [b"far"], b"DATA": [b"\x89"]})
    found["Streets"] = record(0x01A270, b"CELL", {b"DATA": [b"\2\0"], b"XCLC": [grid]},
                              esp.PERSISTENT_FLAG, 0x01A26F)
    found["cell"] = record(0x0165B6, b"CELL", {
        b"EDID": [b"Shop\0"], b"FULL": [b"\1\0\0\0"], b"DATA": [b"\x81\0"], b"XCLL": [light],
        b"LTMP": [b"\x5d\x17\x06\0"], b"XOWN": [b"\1\2\3\0"], b"XLCN": [b"\1\2\3\0"]})
    found["shell"] = {key: piece(int(key, 16), 0x779, (7, 8, 9)) for key in site["shell"]["keep"]}
    found["shell"].update({
        "0000A1": piece(0xA1, 0x777, (1, 2, 3), XSCL=struct.pack("<f", 1.5), XOWN=b"\1\2\3\0"),
        "0000A2": piece(0xA2, 0x778, (4, 5, 6), XRDS=struct.pack("<f", 256), XLIG=b"\1" * 16, XLKR=bytes(8))})
    return found


COMPILED = scripts(SCRIPTS)
GOLD = record(0xF, b"MISC", {b"EDID": [b"Gold001\0"], b"FULL": [b"\2\xd5\0\0"], b"KSIZ": [struct.pack("<I", 1)],
                             b"KWDA": [struct.pack("<I", 0x0914E9)], b"DATA": [struct.pack("<If", 1, 0)]})


def number(name):
    return int(next(row["id"] for row in SITE["inside"] + SITE["outside"] if row["name"] == name), 16)


class PluginTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = build(SITE, invented(), COMPILED)
        cls.found = Contents(cls.files)

    def at(self, name):
        return self.found.rows[0x01000000 | (IDS[name] if name in IDS else number(name))]

    def test_each_door_arrives_beside_the_other(self):
        for name, partner in (("StreetDoor", "ExitDoor"), ("ExitDoor", "StreetDoor")):
            door, *place, _ = struct.unpack("<I6fI", self.at(name).first(b"XTEL"))
            self.assertEqual(door, self.at(partner).id)
            arrive = next(row["arrive"] for row in SITE["inside"] + SITE["outside"] if row["name"] == partner)
            self.assertEqual(place, arrive[0] + arrive[1])
            self.assertTrue(self.at(name).flags & esp.PERSISTENT_FLAG)

    def test_boxes_are_owned_persistent_and_never_refill(self):
        smiths = BORROWED["Smiths"][0]
        for name, faction in (("VaultBox", 0x01000801), ("ForgeBox", smiths), ("MineBox", smiths)):
            box = self.at(name)
            self.assertEqual(box.first(b"XOWN"), struct.pack("<I", faction))
            self.assertEqual(box.flags, 0x40000000 | esp.PERSISTENT_FLAG)
        for name in ("SIStrongbox", "SISmithStock", "SICashBox", "SIDesk"):
            self.assertEqual(self.at(name).first(b"DATA"), b"\1" + bytes(4))  # Bit 1 would refill it
            self.assertFalse(self.at(name).first(b"CNTO"))

    def test_branch_uses_the_boxes_that_the_player_can_open(self):
        given = self.found.script("SIBranchQuest").properties
        for name in ("VaultBox", "MineBox", "ForgeBox"):
            self.assertEqual(given[name], self.at(name).id)
        self.assertNotIn("Tag", given)  # Only test branches write a journal
        cells = {name: self.found.cell(given[name]) for name in ("VaultBox", "Desk")}
        self.assertEqual(cells, {"VaultBox": "SIWhiterunBranch", "Desk": "SIBackOffice"})
        office = [row for row in self.found.rows.values()
                  if row.kind == b"REFR" and dict(row.groups)[esp.CELL] == self.at("SIBackOffice").id]
        self.assertEqual(len(office), 1)  # No door leads to the desk

    def test_order_book_reads_the_notice_and_the_shelf_shows_the_stock_in_order(self):
        self.assertEqual(self.found.script("SIOrderBook").properties["Board"], self.at("MineNotice").id)
        shelf = self.found.script("SISmithStock").properties
        self.assertEqual(shelf["Stacks"], [self.at("Stack1").id, self.at("Stack2").id])
        self.assertEqual(shelf["Blades"], [self.at("Blade1").id])
        self.assertTrue(all(self.at(name).flags & 0x800 for name in ("Stack1", "Stack2", "Blade1")))
        follower = self.at("Stack1b")
        self.assertEqual(follower.first(b"XESP"), struct.pack("<II", self.at("Stack1").id, 0))
        self.assertFalse(follower.flags & 0x800)
        self.assertEqual(named(["Stack10", "Stack9", "Stacked", "Stack1"], "Stack"), ["Stack1", "Stack9", "Stack10"])

    def test_models_of_the_plan_become_things_that_nobody_can_take(self):
        made = self.found.names["SIIngotStack"]
        self.assertEqual((made.kind, made.first(b"MODL")), (b"STAT", b"Clutter\\Ingot.nif\0"))
        self.assertEqual(self.at("Stack1").first(b"NAME"), struct.pack("<I", made.id))
        page, writing = self.found.names["SIPage"], self.found.names["SIWriting"]
        self.assertEqual(page.first(b"MODS"), struct.pack("<II7sIi", 1, 7, b"Sheet:0", writing.id, 3))
        self.assertEqual((writing.kind, writing.first(b"TX00")), (b"TXST", b"Page.dds\0"))

    def test_strongroom_is_locked_and_named(self):
        door, base = self.at("VaultDoor"), self.found.names["SIVaultDoor"]
        self.assertEqual((base.kind, base.first(b"FULL")), (b"DOOR", b"Strongroom\0"))
        self.assertEqual((base.first(b"SNAM"), base.first(b"ANAM")), (b"\x0c\x0b\x0a\0", b"\x0f\x0e\x0d\0"))
        self.assertEqual(door.first(b"NAME"), struct.pack("<I", base.id))
        (gate,) = esp.read_scripts(door.kind, door.first(b"VMAD")).scripts  # Locks itself after a visit
        self.assertEqual(gate.name, "SIGate")
        self.assertEqual((door.first(b"XLOC")[0], door.first(b"XOWN")), (25, struct.pack("<I", 0x01000801)))
        self.assertEqual(self.at("Table").first(b"NAME"), struct.pack("<I", 0x094192))
        self.assertEqual(self.at("Table").first(b"XEMI"), struct.pack("<I", 0x00CAFE))

    def test_building_is_copied_without_its_shop(self):
        first, second = (self.found.rows[0x01000000 | COPIED | key] for key in (0xA1, 0xA2))
        self.assertEqual([tag for tag, _ in first.fields], [b"NAME", b"XSCL", b"DATA"])
        self.assertEqual([tag for tag, _ in second.fields], [b"NAME", b"XRDS", b"XLIG", b"DATA"])
        self.assertEqual(second.first(b"XLIG"), b"\1" * 16 + bytes(4))  # Longer in records of today
        self.assertEqual(first.first(b"NAME"), struct.pack("<I", 0x777))
        self.assertEqual(second.first(b"DATA"), struct.pack("<6f", 4, 5, 6, 0, 0, 1.5))
        cell = self.at("SIWhiterunBranch")
        self.assertEqual(cell.first(b"FULL"), b"Gildergate Bank\0")
        self.assertEqual(cell.first(b"XEZN"), struct.pack("<I", BORROWED["NeverResets"][0]))
        self.assertFalse(cell.first(b"XOWN") or cell.first(b"XLCN"))

    def test_the_city_keeps_its_name_and_its_settings(self):
        """Other files and other languages have their own. Of these copies the game takes only what is inside."""
        for form in (0x01A26F, 0x01A270):
            self.assertTrue(self.found.rows[form].flags & esp.PARTIAL)
            self.assertFalse(self.found.rows[form].first(b"FULL"))
        self.assertEqual(esp.load(self.files[NAME]).masters, ("Skyrim.esm",))
        self.assertEqual(self.found.starts, {"SIBranchQuest"})

    def test_a_finished_record_can_be_told_more(self):
        """The assembly does this for SIBranch, once the names of all plans are known."""
        builder = branch_plugin.Builder(SITE, invented())
        builder.build()
        builder.extend("SIBranchQuest", "SIBranch", Pickaxe="0E3C16", People=["Stack1", "Blade1"])
        quest = builder.plugin.records[builder.raw("SIBranchQuest")]
        attached = esp.read_scripts(quest.kind, quest.first(b"VMAD"))
        before = self.found.script("SIBranchQuest").properties
        self.assertEqual(attached.scripts[0].properties, {
            **before, "Pickaxe": 0x0E3C16, "People": [self.at("Stack1").id, self.at("Blade1").id]})
        self.assertEqual([alias.number for alias, _ in attached.aliases], [0])
        for name, script, given in (("SIBranchQuest", "SIBranch", "Nobody"), ("SIBranchQuest", "SITalk", "Gold"),
                                    ("Stack1", "SIBranch", "Gold")):
            with self.subTest(name, script=script, given=given), self.assertRaises(ValueError):
                builder.extend(name, script, Porter=given)

    def test_mistakes_in_the_plan_are_refused(self):
        def broken(change, reason=""):
            site = copy.deepcopy(SITE)
            change(site)
            with self.subTest(reason), self.assertRaisesRegex((ValueError, KeyError), reason):
                build(site, invented(), COMPILED)

        def more(where, *made, **changes):
            return lambda site: site[where].append(row(*made, **changes))

        broken(more("inside", "ForgeBox", "9F0", "SIStrongbox", (0, 0, 0)), "used twice")  # A name
        broken(more("inside", "Gold", "9F0", "SIStrongbox", (0, 0, 0)), "used twice")
        broken(more("inside", "Lamp", "900", "SIStrongbox", (0, 0, 0)), "already used")  # A number
        broken(lambda site: site["outside"].pop(1), "MineNotice")  # Nothing for the order book to read
        broken(lambda site: site["inside"][0].update(persistent=False), "persistent")  # A script needs it at any time
        broken(lambda site: site["inside"][1].update(leads_to="Nowhere"), "does not lead back")  # The street door
        broken(more("inside", "BackDoor", "9F0", "00D00D", (0, 0, 0), leads_to="Nowhere",
                    arrive=[[0, 0, 0], [0, 0, 0]]), "BackDoor leads to Nowhere, but no plan")
        broken(more("inside", "BackDoor", "9F0", "00D00D", (0, 0, 0), leads_to="StreetDoor",
                    arrive=[[0, 0, 0], [0, 0, 0]]), "does not lead back")
        broken(lambda site: site["outside"][1].update(form="SIOrderBook"), "Board .* needs a")  # The wrong kind
        broken(lambda site: site["shell"]["keep"].append("0000A3"), "0000A3")
        broken(lambda site: site["models"][0].update(kind="TREE"), "SIIngotStack cannot be of the kind TREE")
        broken(lambda site: site["models"][2].update(picture=["Sheet:0", 3, "SIIngotStack"]), "Expected TXST")
        broken(lambda site: site["inside"][2].update(key="SIBankers"), "Expected KEYM")
        broken(lambda site: site["inside"][2].update(owner="SIPage"), "Expected FACT, NPC_")
        broken(lambda site: site["inside"][2].update(lock=30), "unknown lock level")
        broken(more("outside", "Septim", "9F0", "SIPage", (0, 0, 0), scale=20.5), "scale runs")
        place = dict(title="Bank", type=3, radius=500, arrive="StreetDoor")
        broken(more("outside", "Place", "9F0", "SIPage", (0, 0, 0), marker=place), "only be on the map as 000010")
        broken(more("outside", "Place", "9F0", "000010", (0, 0, 0), marker=dict(place, arrive="Mark")), "called Mark")
        # A key that nothing reads, for example a misspelt one
        broken(more("outside", "Place", "9F0", "000010", (0, 0, 0), marker=dict(place, icon=3)), "Place says as icon")
        broken(more("inside", "Lamp", "9F0", "SIPage", (0, 0, 0), scal=2, _="a remark"), "what Lamp says as scal$")
        broken(lambda site: site["models"][0].update(meshes=2), "what SIIngotStack says as meshes")
        broken(lambda site: site["models"][3].update(rimm="Rim.dds"), "what SIWriting says as rimm")


class StreetTests(unittest.TestCase):
    """What leads people to the bank: a sign that swings, a lamp, a place on the compass, and a door with a key."""

    @classmethod
    def setUpClass(cls):
        site = copy.deepcopy(SITE)
        site["models"] += [
            dict(name="SIPaper", id="8A0", kind="TXST", colour="Paper.dds", relief="Paper_n.dds", rim="Rim.dds",
                 back="Back.dds"),
            dict(name="SISign", id="8A1", kind="MSTT", mesh="Sign.nif", low=[-1, -2, -3], high=[1, 2, 3],
                 pictures=[["Sign:8", 1, "SIPaper"], ["Sign:2", 0, "SIWriting"]]),
            dict(name="SILamp", id="8A2", kind="LIGH", radius=360, colour=[250, 197, 118], fade=1.5)]
        site["outside"] += [
            row("Sign", "9D0", "SISign", (5000, 6000, 200), scale=17),
            row("Lamp", "9D1", "SILamp", (5000, 6000, 300)), row("Mark", "9D2", "000034", (5100, 6000, 0)),
            row("Place", "9D3", "000010", (5000, 6000, 0),
                marker=dict(title="The Bank", type=3, radius=500, arrive="Mark")),
            row("OldLamp", "9D4", "SILamp", (5000, 6000, 300), until="Lamp", radius=-252, fade=-0.2, kept="9D5")]
        next(row for row in site["inside"] if row["name"] == "ExitDoor").update(
            lock=50, key="0A0B0D", owner="SIBankers")
        cls.found = Contents(build(site, invented(site), COMPILED))

    def test_a_place_stays_hidden_until_somebody_comes_near(self):
        """The game shows it on the compass, opens it for travel within the radius, and sends travellers to the mark."""
        place = self.found.rows[0x010009D3]
        self.assertTrue(place.flags & esp.PERSISTENT_FLAG)
        self.assertEqual(place.fields[:-1], [
            (b"NAME", struct.pack("<I", 0x10)), (b"XMRK", b""), (b"FNAM", b"\0"), (b"FULL", b"The Bank\0"),
            (b"TNAM", b"\3\0"), (b"XRDS", struct.pack("<f", 500)), (b"XLKR", struct.pack("<II", 0, 0x010009D2))])

    def test_each_part_of_a_sign_gets_its_own_picture(self):
        sign, paper = self.found.names["SISign"], self.found.names["SIPaper"]
        self.assertEqual([tag for tag, _ in sign.fields], [b"EDID", b"OBND", b"MODL", b"MODS", b"DATA"])
        self.assertEqual(esp.read_pictures(sign.first(b"MODS")), [
            ("Sign:8", 1, paper.id), ("Sign:2", 0, self.found.names["SIWriting"].id)])
        self.assertEqual([tag for tag, _ in paper.fields], [
            b"EDID", b"OBND", b"TX00", b"TX01", b"TX03", b"TX07", b"DNAM"])
        self.assertEqual((paper.first(b"TX03"), paper.first(b"TX07")), (b"Rim.dds\0", b"Back.dds\0"))
        self.assertEqual(self.found.rows[0x010009D0].first(b"XSCL"), struct.pack("<f", 17))

    def test_lamp_shines_as_the_plan_says(self):
        light, smaller = self.found.names["SILamp"], self.found.rows[0x010009D4]
        self.assertEqual(light.fields[2:], esp.lamp(360, (250, 197, 118), 1.5))
        self.assertEqual((smaller.first(b"XRDS"), smaller.first(b"XLIG")), (
            struct.pack("<f", -252), struct.pack("<4fi", 0, -0.2, 0, 1, 0)))

    def test_something_old_is_gone_while_its_successor_is_there(self):
        self.assertEqual(self.found.rows[0x010009D4].first(b"XESP"), struct.pack("<II", 0x010009D1, 1))

    def test_a_mark_stands_where_a_script_has_to_fetch_something_to(self):
        """A save keeps the place of whatever a script has named."""
        lamp, mark = self.found.rows[0x010009D4], self.found.rows[0x010009D5]
        self.assertEqual((mark.first(b"NAME"), mark.first(b"DATA")), (struct.pack("<I", 0x34), lamp.first(b"DATA")))
        script, = esp.read_scripts(mark.kind, mark.first(b"VMAD")).scripts
        self.assertEqual((script.name, script.properties), ("SIKept", {"Thing": lamp.id}))

    def test_a_door_that_leads_away_is_locked_by_the_watch_and_no_gate(self):
        door = self.found.rows[0x01000000 | number("ExitDoor")]
        self.assertEqual([tag for tag, _ in door.fields], [b"NAME", b"XTEL", b"XLOC", b"XOWN", b"DATA"])
        self.assertEqual((door.first(b"XLOC")[:8], door.first(b"XOWN")), (
            struct.pack("<II", 50, 0x0A0B0D), struct.pack("<I", 0x01000801)))


class PropertyTests(unittest.TestCase):
    """Two values that a shopkeeper needs: another alias of his quest, and an empty place in a list. test_plugins.py has
    the tests of all others."""

    def check(self, kind, value):
        """A quest with somebody in alias 0 who has a script, nobody special in alias 1, and one property."""
        plugin = esp.Plugin(NAME)
        player = plugin.ref(esp.PLAYER)
        plugin.quest(0x800, "Shops", [esp.Script("SIShop", {"What": value})], [
            esp.Alias(0, "Keeper", player, (esp.Script("SIKeeper"),)), esp.Alias(1, "Guest", player)])
        made = [compiled("SIShop", "Quest", What=kind), compiled("SIKeeper", "ReferenceAlias"),
                compiled("SIBank", "Quest")]
        branch_plugin.check_scripts(plugin.data(), {script.name: script for script in made}, {})

    def test_an_alias_has_to_carry_the_script(self):
        keeper, guest = esp.AliasOf(0x01000800, 0), esp.AliasOf(0x01000800, 1)
        for kind, value in (("SIKeeper", keeper), ("SIKeeper[]", [keeper])):
            self.check(kind, value)
        for kind, value in (("SIKeeper", guest), ("SIBank", keeper), ("Actor", keeper), ("Quest", keeper)):
            with self.subTest(kind, given=value), self.assertRaisesRegex(ValueError, f"needs a {kind}, not AliasOf"):
                self.check(kind, value)

    def test_only_a_list_can_have_an_empty_place(self):
        nobody, player = esp.Form(0), esp.Form(0x14)
        self.check("Actor[]", [player, nobody, player])
        for kind, value in (("Actor", nobody), ("Actor[]", [player, esp.Form(0x01000800)])):
            with self.subTest(kind), self.assertRaisesRegex(ValueError, "needs a Actor"):
                self.check(kind, value)


def numbers(part, above=""):
    """{number: name} of every row in a plan. An answer has the name of its topic, and an alias counts by its quest."""
    if isinstance(part, list):
        return {number: name for row in part for number, name in numbers(row, above).items()}
    if not isinstance(part, dict):
        return {}
    name = part.get("name", above)
    found = numbers(list(part.values()), name)
    found.update({part["id"]: name} if "id" in part else {})
    found.update({f"{above}, alias {part['alias']}": name} if "alias" in part else {})
    return found


class NumberTests(unittest.TestCase):
    """Saves refer to everything by number. If two people exchange theirs, each wakes up with the purse of the other."""

    def test_no_plan_gives_a_released_number_to_something_else(self):
        """Whether one is gone can only be seen in the finished mod. releases.py adds those of a new release. Change
        a name in the file only if the same thing is called something else in the plan."""
        released = json.loads(releases.NUMBERS.read_text(encoding="utf-8"))
        plans = [json.loads(path.read_text(encoding="utf-8")) for path in REAL.parent.glob("*.json")]
        now = {**{f"{number:X}": name for name, number in IDS.items()}, **numbers(plans)}
        moved = {number: name for number, name in now.items() if released.get(number, name) != name}
        rooms = {number: name for number, name in moved.items() if number.startswith("1C")}  # rooms.py names each piece
        self.assertEqual({number for number, name in rooms.items() if not released[number].startswith(name)}, set())
        self.assertEqual(moved.keys() - rooms.keys(), set())
        self.assertGreater(len(released.keys() & now.keys()), 400)
        self.assertEqual(COPIED, 0xA00000)

    def test_answers_and_aliases_have_numbers_too(self):
        self.assertEqual(numbers({"quests": [{
            "name": "SITalk", "id": "B20", "speakers": [{"name": "Orla", "alias": 0}, {"name": "Smith", "alias": 3}],
            "topics": [{"name": "SIHello", "id": "B30", "answers": [{"id": "B50"}, {"id": "B51"}]}]}]}), {
                "B20": "SITalk", "SITalk, alias 0": "Orla", "SITalk, alias 3": "Smith", "B30": "SIHello",
                "B50": "SIHello", "B51": "SIHello"})


class SiteTests(unittest.TestCase):
    """The plan that the mod is really built from, without the game."""

    @classmethod
    def setUpClass(cls):
        cls.site, home, folk = (json.loads(REAL.with_name(name).read_text(encoding="utf-8"))
                                for name in ("site.json", "house.json", "people.json"))
        cls.rows = {row["name"]: row for row in cls.site["inside"] + cls.site["outside"]}
        cls.stops = home["stops"] + cls.site["stops"]
        cls.lasting = [row for row in home["inside"] if row.get("persistent")] + home["street"] + cls.site["outside"]
        cls.known = {row["name"]: row for row in (*cls.lasting, *folk["markers"])}

    def test_tour_looks_for_every_object_once_and_from_a_place_nearby(self):
        """A script can only ask for persistent objects. Pieces that follow another are seen in the pictures, and marks
        for the map and for arrivals have no body."""
        seen = [name for stop in self.stops for name in stop["sees"]]
        self.assertEqual(sorted(seen), sorted(
            row["name"] for row in self.lasting if "follows" not in row and row["form"] not in ("000010", "000034")))
        for stop in self.stops:
            self.assertFalse({"disabled", "until"} & self.known[stop["near"]].keys())
            for name in (*stop["sees"], stop["near"]):
                self.assertLess(math.dist(self.known[name]["at"], stop["at"]), 2000, (stop["title"], name))

    def test_stock_on_show_starts_hidden_and_follows_its_first_piece(self):
        stock = {name: row for name, row in self.rows.items() if name.startswith(("Stack", "Blade"))}
        shelf = named(self.rows, "Stack") + named(self.rows, "Blade")
        self.assertEqual([name for name, row in stock.items() if row.get("disabled")], shelf)
        self.assertEqual([name for name, row in stock.items() if "follows" not in row], shelf)
        self.assertEqual({row["follows"] for row in self.rows.values() if "follows" in row} - set(shelf), set())
        # Each stands for five, and all of them together for an ordinary day
        self.assertEqual(len(named(self.rows, "Stack")) * 5, branch.OPENING["forge_iron"])
        self.assertEqual(len(named(self.rows, "Blade")) * 5, branch.RACK)

    def test_gate_and_sign_of_the_first_release_stay_but_are_hidden(self):
        """Saves remember both, so their numbers have to go on meaning the same things."""
        for name, digits, form in (("VaultDoor", "906", "SIVaultDoor"), ("BankSign", "985", "0EA629")):
            there = self.rows[name]
            self.assertEqual((there["id"], there["form"], there.get("disabled")), (digits, form, True))

    def test_nothing_of_the_bank_is_left_in_the_arch(self):
        """The door, its posts, the lights and the signs that led there are gone once the bank has moved. What belongs
        to the smithy stays."""
        left = {name for name, row in self.rows.items() if row in self.site["outside"] and "until" not in row}
        self.assertEqual({name for name in left if not name.startswith(("Stack", "Blade"))}, {
            "MineNotice", "StreetNoticePage", "OrderBook", "ForgeBox", "MineBox", "BankSign"})  # The last is hidden

    def test_doors_arrive_close_to_themselves(self):
        for name in ("StreetDoor", "ExitDoor"):
            self.assertLess(math.dist(self.rows[name]["at"], self.rows[name]["arrive"][0]), 250)


class PackageTests(unittest.TestCase):
    def test_everything_comes_from_the_chosen_game(self):
        """Another copy of Skyrim may be registered on the PC, or none."""
        asked = []

        def compiled(names, output, *, game):
            asked.append(game)
            output.mkdir(parents=True)
            for name in names:
                (output / f"{name}.pex").write_bytes(b"")
            return COMPILED

        def assembled(data, scripts, pictures):
            asked.append(data)
            self.assertTrue(pictures)  # Without them the signs would be blank
            return {**build(SITE, invented(), scripts), "Textures/Sign.dds": b"DDS "}

        def stock(data, site):
            asked.append(data)
            return dict(invented(), Gold=GOLD)

        with tempfile.TemporaryDirectory() as folder, patch("integration.assembly.build", assembled), patch.multiple(
                branch_plugin, build_scripts=compiled, stock=stock):
            game, output = Path(folder) / "game", Path(folder) / "out"
            zips = branch_plugin.package(game, output, 0.1)
            self.assertEqual(set(asked), {game, game / "Data"})
            self.assertEqual([path.name for path in zips], ["SkyrimIndustry.zip", "SIHeavyCoin.zip"])
            for path, files in zips.items():
                with zipfile.ZipFile(path) as made:
                    self.assertEqual({name: made.read(name) for name in made.namelist()}, files)
            mod, coin = zips.values()
            self.assertEqual({name.split("/")[0] for name in mod}, {NAME, "SEQ", "Scripts", "Source", "Textures"})
            self.assertEqual(set(coin), {"SIHeavyCoin.esp"})  # install.py takes only the first zip


class HeavyCoinTests(unittest.TestCase):
    def test_only_the_weight_of_the_coin_changes(self):
        """A name in a separate table has to become plain text, because this plugin has no such table."""
        found = esp.load(heavy_coin(GOLD, 0.1)["SIHeavyCoin.esp"])
        (coin,) = found.records
        self.assertEqual((found.masters, coin.id, coin.flags), (("Skyrim.esm",), 0xF, 0))
        self.assertEqual(coin.fields, [(b"EDID", b"Gold001\0"), (b"FULL", b"Gold\0"), (b"KSIZ", struct.pack("<I", 1)),
                                       (b"KWDA", struct.pack("<I", 0x0914E9)), (b"DATA", struct.pack("<If", 1, 0.1))])

    def test_a_hundred_coins_weigh_one(self):
        """What is in the strongbox weighs as much as a sword and a half. Nobody feels an ordinary purse."""
        self.assertEqual(COIN_WEIGHT, 0.01)
        coin, = esp.load(heavy_coin(GOLD)["SIHeavyCoin.esp"]).records
        self.assertEqual(coin.first(b"DATA"), struct.pack("<If", 1, 0.01))


def shown(contents):
    """{page: how many figures it is given, as a set}, for everything that the scripts of a finished plugin show."""
    found = {}
    for thing in contents.rows.values():
        payload = thing.first(b"VMAD")
        for script in esp.read_scripts(thing.kind, payload).scripts if payload else ():
            pages = {name.lower(): form for name, form in script.properties.items()}
            if not (SOURCES / f"{script.name}.psc").is_file():  # Of the game, on something that we only change
                continue
            source = (SOURCES / f"{script.name}.psc").read_text(encoding="ascii")
            for name, given in re.findall(r"\b(\w+)\.Show\((.*)\)", source):
                depth, count = 0, bool(given.strip(") "))
                for letter in given.split(") ==")[0]:
                    depth += (letter == "(") - (letter == ")")
                    count += letter == "," and depth == 0
                found.setdefault(contents.name(pages[name.lower()]), set()).add(int(count))
    return found


class TextTests(unittest.TestCase):
    """A text with one number too many shows nonsense, and a wrong button does something else."""

    def test_books_and_notices_get_the_numbers_they_show(self):
        found = shown(Contents(build(SITE, invented(), COMPILED)))
        self.assertEqual(found, {name: {TEXTS[name][0].count("%.0f")} for name in found})
        self.assertGreaterEqual(found.keys(), {"SICounterText", "SIReportText", "SILedgerText", "SIOrderBookText"})

    def test_only_whole_numbers_and_plain_letters(self):
        for name, (body, buttons) in TEXTS.items():
            with self.subTest(name):
                self.assertEqual(body.count("%"), body.count("%.0f"))
                self.assertLessEqual(body.count("%.0f"), 9)
                self.assertTrue(body.isascii() and all(label.isascii() for label in buttons))

    def test_fixed_numbers_in_the_texts_are_those_of_the_rules(self):
        """Most are written out as words, so nobody would find them after a change of the rules."""
        words = {4: "fourth", 5: "five", 6: "six", 30: "thirty", 600: "Six hundred"}
        for name, sentence in (
                ("SIReportText", f"every {words[branch.PAYDAYS]} morning at eight. {branch.CUSHION} always stay"),
                ("SIForemanWaitsText", f"{words[branch.PAYROLL]} before eight"),
                ("SIClerkOfferText", f"{words[branch.FEE]} are yours"),
                ("SITrailRackText", f"finish {words[branch.CRAFT]} a day, and {words[branch.SWORDS]} of those"),
                ("SITrailShopText", f"gave her {words[branch.OLD_TOOL]}.")):
            self.assertIn(sentence, TEXTS[name][0])

    def test_last_button_leaves(self):
        """The scripts go on until a button at or beyond this number is chosen."""
        for name, text, last in (("SITeller", "SICounterText", 7), ("SIForgeBook", "SIOrderBookText", 6)):
            self.assertIn(f"choice < {last}\n", (SOURCES / f"{name}.psc").read_text(encoding="ascii"))
            self.assertEqual((TEXTS[text][1][last], len(TEXTS[text][1])), ("Leave", last + 1))


if __name__ == "__main__":
    unittest.main()
