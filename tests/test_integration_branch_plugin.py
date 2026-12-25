"""The mod's plugin, built from an invented game so that the tests run anywhere."""

import copy
import json
import math
from pathlib import Path
import re
import struct
import tempfile
import textwrap
import unittest
from unittest.mock import patch
import zipfile

import branch
from integration import branch_plugin, esp, test_plugins, tour
from integration.branch_plugin import BORROWED, COPIED, IDS, NAME, SCRIPTS, TEXTS, build, heavy_coin, named
from integration.branch_plugin import SITE as REAL
from records import Record
from tests.test_integration_test_plugins import SOURCES, Contents, scripts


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
        row("Blade1", "9A0", "00BEEF", (5410, 6000, 0), disabled=True)],
    "clerk": dict(at=[-60, 0, 0], heading=90),
    "stops": [
        dict(title="counter", near="VaultBox", at=[0, -400, 0], heading=0, pitch=10, sees=["AccountBook", "ExitDoor"]),
        dict(title="smithy", near="MineNotice", at=[5300, 5900, 0], heading=0, pitch=10,
             sees=["ForgeBox", "Stack1", "Stack2"])]}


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
        "0000A2": piece(0xA2, 0x778, (4, 5, 6), XRDS=struct.pack("<f", 256), XLKR=bytes(8))})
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
        self.assertEqual([tag for tag, _ in second.fields], [b"NAME", b"XRDS", b"DATA"])
        self.assertEqual(first.first(b"NAME"), struct.pack("<I", 0x777))
        self.assertEqual(second.first(b"DATA"), struct.pack("<6f", 4, 5, 6, 0, 0, 1.5))
        cell = self.at("SIWhiterunBranch")
        self.assertEqual(cell.first(b"FULL"), b"Whiterun Branch\0")
        self.assertEqual(cell.first(b"XEZN"), struct.pack("<I", BORROWED["NeverResets"][0]))
        self.assertFalse(cell.first(b"XOWN") or cell.first(b"XLCN"))

    def test_the_city_keeps_its_name_and_its_settings(self):
        """Other files and other languages have their own. Of these copies the game takes only what is inside."""
        for form in (0x01A26F, 0x01A270):
            self.assertTrue(self.found.rows[form].flags & esp.PARTIAL)
            self.assertFalse(self.found.rows[form].first(b"FULL"))
        self.assertEqual(esp.load(self.files[NAME]).masters, ("Skyrim.esm",))
        self.assertEqual(self.found.starts, {"SIBranchQuest"})

    def test_mistakes_in_the_plan_are_refused(self):
        def broken(change):
            site = copy.deepcopy(SITE)
            change(site)
            with self.assertRaises((ValueError, KeyError)):
                build(site, invented(), COMPILED)

        broken(lambda site: site["inside"].append(row("ForgeBox", "9F0", "SIStrongbox", (0, 0, 0))))  # A name twice
        broken(lambda site: site["inside"].append(row("Gold", "9F0", "SIStrongbox", (0, 0, 0))))
        broken(lambda site: site["inside"].append(row("Lamp", "900", "SIStrongbox", (0, 0, 0))))  # A number twice
        broken(lambda site: site["outside"].pop(1))  # No notice for the order book to read
        broken(lambda site: site["inside"][0].update(persistent=False))  # A script needs the box at any time
        broken(lambda site: site["inside"][1].update(leads_to="Nowhere"))
        broken(lambda site: site["inside"].append(row("BackDoor", "9F0", "00D00D", (0, 0, 0), leads_to="StreetDoor",
                                                      arrive=[[0, 0, 0], [0, 0, 0]])))
        broken(lambda site: site["outside"][1].update(form="SIOrderBook"))  # The wrong kind of thing
        broken(lambda site: site["shell"]["keep"].append("0000A3"))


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

    def test_released_numbers_never_move(self):
        """Every release adds its new numbers to this file, and none ever leaves it or stands for another thing. Change a
        name in it only if the same thing is called something else in the plan."""
        released = json.loads(Path(__file__).with_name("fixtures").joinpath("released.json").read_text(encoding="utf-8"))
        plans = [json.loads(path.read_text(encoding="utf-8")) for path in REAL.parent.glob("*.json")]
        now = {**{f"{number:X}": name for name, number in IDS.items()}, **numbers(plans)}
        self.assertEqual({number: now.get(number) for number in released}, released)
        self.assertEqual(COPIED, 0xA00000)

    def test_answers_and_aliases_have_numbers_too(self):
        self.assertEqual(numbers({"quests": [{
            "name": "SITalk", "id": "B20", "speakers": [{"name": "Orla", "alias": 0}, {"name": "Smith", "alias": 3}],
            "topics": [{"name": "SIHello", "id": "B30", "answers": [{"id": "B50"}, {"id": "B51"}]}]}]}), {
                "B20": "SITalk", "SITalk, alias 0": "Orla", "SITalk, alias 3": "Smith", "B30": "SIHello",
                "B50": "SIHello", "B51": "SIHello"})


class SiteTests(unittest.TestCase):
    """The plan that the mod is really built from. Its pictures and its walls need the game, its links do not."""

    @classmethod
    def setUpClass(cls):
        cls.site = json.loads(REAL.read_text(encoding="utf-8"))
        cls.rows = {row["name"]: row for row in cls.site["inside"] + cls.site["outside"]}

    def test_it_builds_with_every_object_that_a_script_needs(self):
        files = build(self.site, invented(self.site), COMPILED)
        self.assertEqual(Contents(files).starts, {"SIBranchQuest"})

    def test_tour_sees_every_object_once_from_a_place_nearby(self):
        """A script can only ask for persistent objects. Pieces that follow another are seen in the pictures."""
        lasting = [row for row in self.site["inside"] if row.get("persistent")] + self.site["outside"]
        seen = [name for stop in self.site["stops"] for name in stop["sees"]]
        self.assertEqual(sorted(seen), sorted(row["name"] for row in lasting if "follows" not in row))
        for stop in self.site["stops"]:
            self.assertNotIn("disabled", self.rows[stop["near"]])
            for name in (*stop["sees"], stop["near"]):
                self.assertLess(math.dist(self.rows[name]["at"], stop["at"]), 2000, (stop["title"], name))

    def test_stock_on_show_starts_hidden_and_follows_its_first_piece(self):
        stock = {name: row for name, row in self.rows.items() if name.startswith(("Stack", "Blade"))}
        shelf = named(self.rows, "Stack") + named(self.rows, "Blade")
        self.assertEqual([name for name, row in stock.items() if row.get("disabled")], shelf)
        self.assertEqual([name for name, row in stock.items() if "follows" not in row], shelf)
        self.assertEqual({row["follows"] for row in self.rows.values() if "follows" in row} - set(shelf), set())
        self.assertEqual(len(named(self.rows, "Stack")) * 5, branch.LIVE.room)  # Five ingots each, up to a full crate

    def test_doors_arrive_close_to_themselves(self):
        for name in ("StreetDoor", "ExitDoor"):
            self.assertLess(math.dist(self.rows[name]["at"], self.rows[name]["arrive"][0]), 250)


class PackageTests(unittest.TestCase):
    def test_scripts_and_links_belong_to_the_chosen_game(self):
        """Another copy of Skyrim may be registered on the PC, or none."""
        from tests.test_integration_people import GAME, game  # Which imports this module, so not at the top

        with tempfile.TemporaryDirectory() as folder:
            root, asked = Path(folder), []
            (root / "site.json").write_text(json.dumps(SITE))
            (root / "game" / "Data").mkdir(parents=True)
            (root / "game" / "Data" / "Skyrim.esm").write_bytes(game(GAME))

            def compiled(names, output, *, game):
                asked.append(game)
                output.mkdir(parents=True)
                for name in names:
                    (output / f"{name}.pex").write_bytes(b"")
                return COMPILED

            def assembled(data, scripts, pictures):
                return {**build(SITE, invented(), scripts), "Textures/Sign.dds": b"DDS "}

            with patch("integration.assembly.build", assembled), patch.multiple(
                    branch_plugin, SITE=root / "site.json", build_scripts=compiled,
                    stock=lambda data, site: dict(invented(), Gold=GOLD)):
                branch_plugin.package(root / "game", root / "out", 0.1)
                self.assertEqual(asked, [root / "game"])
                with zipfile.ZipFile(root / "out" / "SkyrimIndustry.zip") as made:
                    self.assertEqual({name.split("/")[0] for name in made.namelist()},
                                     {NAME, "SEQ", "Scripts", "Source", "Textures"})
                without = {number: row for number, row in GAME.items() if number != 0x00D00D}
                (root / "game" / "Data" / "Skyrim.esm").write_bytes(game(without))
                with self.assertRaisesRegex(ValueError, "missing form 0000D00D in b'NAME'"):
                    branch_plugin.package(root / "game", root / "again", 0.1)


class HeavyCoinTests(unittest.TestCase):
    def test_only_the_weight_of_the_coin_changes(self):
        """A name in a separate table has to become plain text, because this plugin has no such table."""
        found = esp.load(heavy_coin(GOLD, 0.1)["SIHeavyCoin.esp"])
        (coin,) = found.records
        self.assertEqual((found.masters, coin.id, coin.flags), (("Skyrim.esm",), 0xF, 0))
        self.assertEqual(coin.fields, [(b"EDID", b"Gold001\0"), (b"FULL", b"Gold\0"), (b"KSIZ", struct.pack("<I", 1)),
                                       (b"KWDA", struct.pack("<I", 0x0914E9)), (b"DATA", struct.pack("<If", 1, 0.1))])


class TextTests(unittest.TestCase):
    """A text with one number too many shows nonsense, and a wrong button does something else."""

    def test_every_text_gets_the_numbers_it_shows(self):
        shown = {}
        for name in ("SITeller", "SIForgeBook", "SINotice"):
            source = (SOURCES / f"{name}.psc").read_text(encoding="ascii")
            for prop, given in re.findall(r"\b(\w+)\.Show\((.*)\)", source):
                depth, count = 0, bool(given.strip(") "))
                for letter in given.split(") ==")[0]:
                    depth += (letter == "(") - (letter == ")")
                    count += letter == "," and depth == 0
                shown[f"SI{prop}Text"] = int(count)
        self.assertEqual(shown, {name: body.count("%.0f") for name, (body, _) in TEXTS.items()})

    def test_only_whole_numbers_and_plain_letters(self):
        for name, (body, buttons) in TEXTS.items():
            with self.subTest(name):
                self.assertEqual(body.count("%"), body.count("%.0f"))
                self.assertLessEqual(body.count("%.0f"), 9)
                self.assertTrue(body.isascii() and all(label.isascii() for label in buttons))

    def test_fixed_numbers_in_the_texts_are_those_of_the_rules(self):
        report, orders = TEXTS["SIReportText"][0], TEXTS["SIOrdersText"][0]
        self.assertIn(f"needs {branch.PAYROLL} in coin", report)
        self.assertEqual((branch.BLOCK, branch.BUFFER), (4, 20))  # Written out as words
        self.assertIn(f"of {branch.SWORDS} swords", orders)
        self.assertIn(f"pays {branch.bid(branch.BUFFER - 1)}, not {branch.bid(branch.BUFFER)},", orders)
        self.assertIn(f"pays {branch.PRICE} for a late one", orders)

    def test_everything_fits_on_the_screen(self):
        """Measured in the game's font, a letter takes about 8 of 1,280 units and a line about 45 letters."""
        for name, (body, buttons) in TEXTS.items():
            with self.subTest(name):
                parts = body.replace("%.0f", "1234").split("\n")
                rows = [row for part in parts for row in textwrap.wrap(part, 45) or [""]]
                self.assertLessEqual(len(rows), 13)
                self.assertLessEqual(sum(map(len, buttons)) * 8 + len(buttons) * 50, 1150)

    def test_last_button_leaves(self):
        """The scripts go on until a button at or beyond this number is chosen."""
        for name, text, last in (("SITeller", "SICounterText", 7), ("SIForgeBook", "SIOrdersText", 7)):
            self.assertIn(f"choice < {last}\n", (SOURCES / f"{name}.psc").read_text(encoding="ascii"))
            self.assertEqual((TEXTS[text][1][last], len(TEXTS[text][1])), ("Leave", last + 1))


class TourTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mod = build(SITE, invented(), COMPILED)
        cls.files = test_plugins.tour(scripts(test_plugins.TOUR_SCRIPTS), SITE, cls.mod[NAME])

    def test_tour_points_into_the_mod(self):
        found = Contents(self.files)
        given = found.script("SITourQuest").properties
        self.assertEqual(given["Titles"], ["counter", "smithy"])
        self.assertEqual(given["Anchors"], [0x01000000 | number(name) for name in ("VaultBox", "MineNotice")])
        self.assertEqual(given["Things"], [0x01000000 | number(name) for name in
                                           ("ExitDoor", "AccountBook", "ForgeBox", "Stack2", "Stack1")])
        self.assertEqual(given["ThingStops"], [0, 0, 1, 1, 1])
        self.assertEqual(given["ReadLast"], 0x01000000 | number("AccountBook"))
        other = test_plugins.tour(scripts(test_plugins.TOUR_SCRIPTS), SITE, self.mod[NAME], "OrderBook")
        self.assertEqual(Contents(other).script("SITourQuest").properties["ReadLast"], 0x01000000 | number("OrderBook"))
        self.assertEqual((given["Townsman"], given["ClerkAt"]), (test_plugins.TOWNSMAN, [-60, 0, 0, 90]))
        self.assertEqual(found.starts, {"SITourQuest", "SITourErrand"})

    LOG = """tour,branch,1,1200,20,2
tour,coin,10
tour,clerk,1,-58,3,2
tour,in,0,-500,4,1
tour,out,5100,6000,4,0
tour,gate,1,3
tour,thing,0,1,0,0,-600,0
tour,thing,1,1,0,50,0,60
tour,stop,0,0,-400,2
0|picture|counter
tour,thing,2,1,0,5350,6000,0
tour,thing,3,0,1,5400,6000,0
tour,thing,4,1,0,5390,6000,0
tour,stop,1,5300,5900,1
tour,walk,10,4000
tour,walk,20,150
tour,done,2"""

    def test_everything_in_its_place(self):
        checks = list(tour.met(SITE, self.LOG))
        self.assertEqual([title for title, held, _ in checks if not held], [])
        self.assertEqual(len(checks), 15)

    def test_people_of_a_later_release_decide_nothing(self):
        """What they do is reported either way."""
        clerk, walk = "a clerk {} behind the counter", "somebody walking from the smithy {} the bank"
        for old, new, title in (
                ("clerk,1,-58,3,2", "clerk,1,-58,3,2", clerk.format("stands still")),
                ("clerk,1,-58,3,2", "clerk,1,-58,300,2", clerk.format("does NOT stay")),
                ("tour,clerk,1,-58,3,2", "", clerk.format("does NOT stay")),
                ("walk,20,150", "walk,20,150", walk.format("reaches")),
                ("walk,20,150", "walk,20,3000", walk.format("does NOT reach"))):
            checks = {name: held for name, held, _ in tour.met(SITE, self.LOG.replace(old, new))}
            self.assertTrue(checks[f"For later: {title}"])
            self.assertTrue(all(checks.values()))

    def test_each_fault_is_named(self):
        for old, new, title in (
                ("tour,branch,1,1200,", "tour,branch,1,0,", "The branch opened"),
                ("tour,done,2", "", "The tour reached its end"),
                ("tour,coin,10", "tour,coin,0", "The optional plugin gives coin its weight"),
                ("tour,in,0,-500,4,1", "tour,in,0,-500,4,0", "The door leads in"),
                ("tour,in,0,-500,4,1", "", "The door leads in"),
                ("tour,out,5100,6000,4", "tour,out,5000,6000,4", "The door leads out"),
                ("tour,gate,1,3", "tour,gate,0,3", "The strongroom shuts and locks itself"),
                ("tour,gate,1,3", "tour,gate,1,1", "The strongroom shuts and locks itself"),
                ("tour,gate,1,3", "", "The strongroom shuts and locks itself"),
                ("tour,stop,1,5300,5900,1", "tour,stop,1,5300,5900,-900", "The player can stand at stop 1"),
                ("tour,stop,1,5300,5900,1", "", "The player can stand at stop 1"),
                ("tour,thing,1,1,0", "tour,thing,1,0,0", "AccountBook is in its place"),
                ("tour,thing,1,1,0", "tour,thing,1,1,1", "AccountBook is in its place"),
                ("tour,thing,2,1,0,5350", "tour,thing,2,1,0,5450", "ForgeBox is in its place"),
                ("tour,thing,4,1,0,5390,6000,0", "", "Stack1 is in its place")):
            with self.subTest(title, new=new):
                failed = [found for found, held, _ in tour.met(SITE, self.LOG.replace(old, new)) if not held]
                self.assertEqual(len(failed), 1)
                self.assertTrue(failed[0].startswith(title), failed)


if __name__ == "__main__":
    unittest.main()
