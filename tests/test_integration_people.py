"""People and their packages, from an invented plan and an invented Skyrim.esm, so that the tests run anywhere."""

from itertools import product
import json
import math
import mmap
from pathlib import Path
import struct
from struct import pack
import tempfile
import unittest
from unittest.mock import patch

from counter_plugin import _field as field, _z as z
from integration import assembly, branch_plugin, esp, people
from integration.branch_plugin import BORROWED, IDS, Builder
from integration.esp import Form
from records import DELETED, iter_records
from tests.test_integration_branch_plugin import SITE
from tests.test_integration_esp import needed, official_file, replace, u32
from tests.test_map_sources import group, plugin as master_file, record


LASTING = esp.PERSISTENT_FLAG
OPEN, FEMALE = 0x831, 0x01
RACE, VOICE, CLASS, CLOTHES, TOWN, GUILD, NIGHTS = 0x801, 0x802, 0x803, 0x804, 0x805, 0x806, 0x807
APRON, SHOES, BREAD, STOOL, KEYWORD, GATE, WAGON = 0x810, 0x811, 0x812, 0x813, 0x814, 0x815, 0x816
FACE, MASK, THIEF, CROWD, HEIR, MUTE = 0x820, 0x821, 0x822, 0x823, 0x824, 0x825
HILLS, MILL, FIGHTS, TRADE = 0x830, 0x832, 0x840, 0x841
SLEEP, ROUND, SUNDAY, DUTY, SNOW = 0x850, 0x851, 0x852, 0x853, 0x854


def donor(name, *extra, flags=0, borrows=0, voice=VOICE, job=TRADE):
    """Somebody whose face can be borrowed. borrows is what this person takes from others."""
    traits = pack("<I14xH4x", flags, borrows)
    return [(b"EDID", z(name)), (b"ACBS", traits), *([(b"VTCK", u32(voice))] if voice else []), *extra,
            (b"RNAM", u32(RACE)), (b"CNAM", u32(job)), (b"NAM6", pack("<f", 1.02)), (b"NAM7", pack("<f", 40))]


def habit(name, start=-1, minutes=0, *rows, month=-1, weekday=-1, minute=-1, flags=0, base=0x016FAA, values=(),
          notices=0xFEFF):
    """A stock package. base is its template, and values are (number, sort, payload). notices are the bits for greeting
    somebody, looking at him and so on."""
    given = [row for _, sort, data in values for row in (
        (b"ANAM", z(sort)), (b"PLDT" if sort == "Location" else b"CNAM", data))]
    return [(b"EDID", z(name)), (b"PKDT", pack("<IB3xH2x", flags, 18, notices)),
            (b"PSDT", pack("<bbBbb3xi", month, weekday, 0, start, minute, minutes)), *rows,
            (b"PKCU", u32(len(values), base, 1)), *given, *((b"UNAM", bytes([number])) for number, *_ in values)]


def template(name, version=0, change=lambda inputs: inputs):
    """What a stock template says about its values, followed by the names that come after them in the real ones."""
    base, newest, _, inputs = people.TEMPLATES[name]
    inputs = change(list(inputs))
    return base, (b"PACK", [
        (b"EDID", z(name)), (b"PKDT", pack("<IB7x", 0, 19)), (b"PSDT", pack("<bbBbb3xi", -1, -1, 0, -1, -1, 0)),
        (b"PKCU", u32(len(inputs), 0, version or newest)),
        *((b"ANAM", z(sort)) for _, _, sort, _ in inputs), *((b"UNAM", bytes([number])) for number, *_ in inputs),
        (b"ANAM", z("Procedure")), *((b"UNAM", bytes([number])) for number, *_ in inputs)], 0)


# Everything of the invented game that the plans of the tests name, by its number: kind, fields, flags
GAME = {
    RACE: (b"RACE", [], 0), VOICE: (b"VTYP", [(b"EDID", z("SoftVoice"))], 0), CLASS: (b"CLAS", [], 0),
    TRADE: (b"CLAS", [], 0), CLOTHES: (b"OTFT", [], 0), NIGHTS: (b"FLST", [], 0), APRON: (b"ARMO", [], 0),
    TOWN: (b"FACT", [(b"DATA", u32(people.TRACKS_CRIME))], 0), GUILD: (b"FACT", [(b"DATA", u32(0x8000))], 0),
    SHOES: (b"LVLI", [], 0), BREAD: (b"ALCH", [], 0), STOOL: (b"FURN", [], 0), KEYWORD: (b"KYWD", [], 0),
    GATE: (b"REFR", [], LASTING), WAGON: (b"REFR", [], 0),
    FACE: (b"NPC_", donor("Miller", flags=FEMALE), 0), MASK: (b"NPC_", donor("Mask", borrows=1), 0),
    THIEF: (b"NPC_", donor("Thief", (b"INAM", u32(SHOES))), 0),
    HEIR: (b"NPC_", donor("Heir", (b"TPLT", u32(CROWD))), 0),
    CROWD: (b"LVLN", [], 0), MUTE: (b"NPC_", donor("Mute", voice=0), 0),
    MILL: (b"CELL", [(b"EDID", z("OldMill")), (b"FULL", u32(7)), (b"DATA", b"\1\0")], 0),
    FIGHTS: (b"CSTY", [], 0),
    SLEEP: (b"PACK", habit("Sleep", 20, 480), 0), SUNDAY: (b"PACK", habit("Sunday", weekday=0), 0),
    ROUND: (b"PACK", habit("Round", -1, 0, esp.condition("HasLinkedRef")), 0),
    DUTY: (b"PACK", habit("Duty", -1, 0, (b"QNAM", u32(0x500))), 0), SNOW: (b"GLOB", [], 0),
    **dict(template(name) for name in people.TEMPLATES),
    # What the invented site of the branch names
    **{number: (kind, [], 0) for number, kind in BORROWED.values() if kind not in (b"WRLD", b"CELL")},
    0x0165B6: (b"CELL", [(b"DATA", b"\1\0"), (b"XCLL", bytes(92))], 0),
    0xA1: (b"REFR", [(b"NAME", u32(0x777)), (b"DATA", bytes(24))], 0),
    0xA2: (b"REFR", [(b"NAME", u32(0x777)), (b"DATA", bytes(24))], 0),
    **{number: (kind, [], 0) for number, kind in {
        0x777: b"STAT", 0x778: b"STAT", 0x0A0B0C: b"SNDR", 0x0D0E0F: b"SNDR", 0x00D00D: b"DOOR", 0x094192: b"STAT",
        0x00CAFE: b"REGN", 0x00BEEF: b"WEAP", 0x06175D: b"LGTM"}.items()}}
WORLDS = {  # Each with the cell that keeps its lasting things
    BORROWED["Whiterun"][0]: ("Whiterun", BORROWED["Streets"][0]), HILLS: ("Hills", OPEN)}


def game(stock):
    """The bytes of an invented Skyrim.esm. stock is like GAME."""
    def one(kind, number, fields, flags=0):
        return record(kind, number, b"".join(field(*row) for row in fields), flags)

    worlds = b"".join(
        one(b"WRLD", number, [(b"EDID", z(name)), (b"FULL", u32(8)), (b"DATA", b"\0")])
        + group(u32(number), one(b"CELL", cell, [(b"DATA", b"\2\0"), (b"XCLC", bytes(12))], LASTING), 1)
        for number, (name, cell) in WORLDS.items())
    groups = {}
    for number, (kind, fields, flags) in stock.items():
        label = {b"REFR": b"CELL", b"INFO": b"DIAL"}.get(kind, kind)  # Answers follow their topic
        groups[label] = groups.get(label, b"") + one(kind, number, fields, flags)
    return master_file(*(group(label, body) for label, body in groups.items()), group(b"WRLD", worlds))


PLAN = {
    "_": "None of these people exist anywhere else",
    "globals": [{"name": "SIRain", "id": "B00"}, {"name": "SIPrice", "id": "B01", "value": 2.5, "kind": "f"}],
    "outfits": [{"name": "SIApron", "id": "C10", "items": ["000810", "000811"]}],
    "cells": [{"name": "Hills", "cell": "000831", "world": "000830"}, {"name": "Mill", "cell": "000832"}],
    "markers": [
        {"name": "Oven", "id": "C60", "form": "000813", "cell": "Mill", "at": [10, 20, 30], "heading": 90,
         "persistent": True, "owner": "SIBankers"},
        {"name": "Crate", "id": "C61", "form": "000813", "cell": "SIWhiterunBranch", "at": [1, 2, 3]},
        {"name": "StopOne", "id": "C62", "form": "000813", "cell": "Hills", "at": [0, 0, 0], "wait": 15,
         "next": "StopTwo"},
        {"name": "StopTwo", "id": "C63", "form": "000813", "cell": "Streets", "at": [5, 5, 5], "wait": 0,
         "next": "StopOne"}],
    "packages": [
        {"name": "SIPackBake", "id": "C30", "template": "SandboxWorking", "start": 4, "hours": 10,
         "when": [["GetGlobalValue", "SIRain", "==", 0]], "values": {"place": ["near", "Oven", 200], "eat": 0}},
        {"name": "SIPackShelter", "id": "C31", "template": "Sandbox", "start": 4, "hours": 10,
         "when": [["GetGlobalValue", "SIRain", ">=", 1]], "values": {"place": ["in_cell", "SIWhiterunBranch"]}},
        {"name": "SIPackCarry", "id": "C32", "template": "Travel", "start": 14, "hours": 14, "speed": "fast walk",
         "values": {"place": ["near_link", 50, "000814"]}, "begin": "SICarry.Fragment_0", "end": "SICarry.Fragment_3",
         "scripts": {"SICarry": {"Branch": "SIBranchQuest", "Loads": 2}}},
        {"name": "SIPackWatch", "id": "C33", "template": "SandboxAndKeepEyeOn", "values": {
            "place": ["near_start", 100], "watch": ["the", "Player"], "watched": ["in_cell", "Mill"],
            "pursuit": ["near_start", 0]}, "change": "SIWatches.Fragment_12"},
        {"name": "SIPackRound", "id": "C34", "template": "Patrol", "values": {"from": ["the_link"], "radius": 90}}],
    "people": [
        {"name": "SIBaker", "id": "B09", "called": "Orla Crumb", "short": "Orla", "face": "000820", "level": 6,
         "job": "000803", "outfit": "SIApron", "sleepwear": "000804", "crime": "000805",
         "factions": ["SIBankers", "000805"], "packages": ["SIPackBake", "SIPackShelter", "SIPackCarry"],
         "carries": [["Gold", 40], ["000812", 2]], "scripts": {"SIBakes": {"Branch": "SIBranchQuest"}},
         "placed": {"name": "Orla", "id": "B0A", "cell": "Mill", "at": [7, 8, 9], "heading": 180,
                    "links": [["Oven"], ["000815", "000814"]]}},
        {"name": "SIWatcher", "id": "C01", "called": "Tam", "face": "000820", "outfit": "000804",
         "crime": "000805", "factions": [], "packages": ["000851"], "borrows": ["stats", "attacks"],
         "aggression": 1, "courage": 4, "helps": 2, "style": "000840", "protected": False,
         "placed": {"name": "Tam", "id": "C81", "cell": "Hills", "at": [0, 0, 0], "heading": 0,
                    "links": [["StopOne"]]}},
        {"name": "SIDreamer", "id": "C02", "called": "Una", "face": "000820", "job": "000803", "outfit": "000804",
         "crime": "000805", "factions": ["000806"], "packages": ["000850"], "fallback": "000807",
         "placed": {"name": "Una", "id": "C82", "cell": "SIWhiterunBranch", "at": [0, 0, 0], "heading": 0}}]}


def archive(folders):
    """An archive of the game with nothing but its list of files: {folder: [names]}."""
    names = [name.encode() + b"\0" for files in folders.values() for name in files]
    places = [bytes([len(folder) + 1]) + folder.encode() + b"\0" + bytes(16 * len(files))
              for folder, files in folders.items()]
    return b"".join([
        pack("<4s8I", b"BSA\0", 105, 36, 7, len(folders), len(names), 0, sum(map(len, names)), 16),
        *(pack("<8xI12x", len(files)) for files in folders.values()), *places, *names])


def find(plan, name):
    """The row in a plan that has this name or number, at any depth."""
    if isinstance(plan, dict):
        if name in (plan.get("name"), plan.get("id")):
            return plan
        plan = list(plan.values())
    for part in plan if isinstance(plan, list) else ():
        found = find(part, name)
        if found:
            return found


def edit(name, /, *without, **changes):
    """A change to a plan: the row of this name or number loses some keys and gets new values for others."""
    def change(plan):
        row = find(plan, name)
        for key in without:
            del row[key]
        row.update(changes)
    return change


class Village(unittest.TestCase):
    """Builds the branch with the people of a plan, as branch_plugin would, and checks it against the invented game."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = Path(folder.name)

    def build(self, change=lambda plan: None, stock=GAME, also=lambda builder: None):
        """The finished file, after a change to a copy of the plan. also does something else to the plugin."""
        plan = json.loads(json.dumps(PLAN))
        change(plan)
        skyrim = self.data / "Skyrim.esm"
        skyrim.write_bytes(game(stock))
        builder = Builder(SITE, branch_plugin.stock(self.data, SITE, people.wanted(plan)))
        crew = people.People(builder, plan)
        builder.build()
        crew.add()
        also(builder)
        data = builder.plugin.data()
        self.found = {record.id & 0xFFFFFF: record for record in people.check(data, skyrim).records}
        return data


class PlanTests(Village):
    def test_package_has_the_official_fields_in_their_order(self):
        self.build()
        ends = [(b"INAM", bytes(4)), (b"PDTO", bytes(8))]
        yes, no = [(b"ANAM", z("Bool")), (b"CNAM", b"\1")], [(b"ANAM", z("Bool")), (b"CNAM", b"\0")]
        self.assertEqual(self.found[0xC30].fields, [
            (b"EDID", z("SIPackBake")), (b"PKDT", pack("<IBBBBHH", 0, 18, 0, 2, 0, 0xFEFF, 0)),
            (b"PSDT", pack("<bbBbb3xi", -1, -1, 0, 4, -1, 600)),
            (b"CTDA", pack("<IfH2xIIIIi", 0, 0, 74, 0x01000B00, 0, 0, 0, -1)),
            (b"PKCU", u32(12, 0x0604EE, 11)), (b"ANAM", z("Location")), (b"PLDT", pack("<iIi", 0, 0x01000C60, 200)),
            *no, *no, *yes, *yes, *yes, *yes, *yes, *no, *no, *no,  # unlock, eat, sleep, talk ... ride
            (b"ANAM", z("Float")), (b"CNAM", pack("<f", 50)),
            *((b"UNAM", bytes([number])) for number in (0, 14, 1, 3, 4, 5, 6, 31, 7, 25, 27, 29)), (b"XNAM", b"\x20"),
            (b"POBA", b""), *ends, (b"POEA", b""), *ends, (b"POCA", b""), *ends])

    def test_places_and_people_in_a_package_are_named_in_every_way(self):
        self.build()

        def places(number):
            return [struct.unpack("<iIi", payload) for tag, payload in self.found[number].fields
                    if tag in (b"PLDT", b"PTDA")]

        self.assertEqual(places(0xC31), [(1, 0x01000000 | IDS["SIWhiterunBranch"], 0)])
        self.assertEqual(places(0xC32), [(6, KEYWORD, 50)])
        self.assertEqual(places(0xC33), [(3, 0, 100), (0, 0x14, 0), (1, MILL, 0), (3, 0, 0)])
        self.assertEqual(places(0xC34), [(3, 0, 0)])
        self.assertEqual(self.found[0xC33].first(b"PSDT"), pack("<bbBbb3xi", -1, -1, 0, -1, -1, 0))  # At any time
        self.assertEqual(self.found[0xC32].first(b"PKDT"), pack("<IBBBBHH", 0x2000, 18, 0, 3, 0, 0xFEFF, 0))  # In haste

    def test_package_calls_functions_of_its_script(self):
        self.build()
        attached = esp.read_scripts(b"PACK", self.found[0xC32].first(b"VMAD"))
        self.assertEqual(attached.scripts, [esp.Script("SICarry", {"Branch": Form(0x01000800), "Loads": 2})])
        self.assertEqual(attached.fragments, esp.Fragments("SICarry", 3, [
            ((1,), "SICarry", "Fragment_0"), ((1,), "SICarry", "Fragment_3")]))
        attached = esp.read_scripts(b"PACK", self.found[0xC33].first(b"VMAD"))  # When it takes over from another
        self.assertEqual((attached.scripts, attached.fragments), ([esp.Script("SIWatches")], esp.Fragments(
            "SIWatches", 4, [((1,), "SIWatches", "Fragment_12")])))

    def test_person_borrows_the_face_and_owns_the_rest(self):
        self.build()
        baker = [item for item in self.found[0xB09].fields if item[0] != b"VMAD"]
        self.assertEqual(baker, [
            (b"EDID", z("SIBaker")), (b"OBND", pack("<6h", -22, -14, 0, 22, 14, 128)),
            # Better with its level, one of a kind, protected and female, and only the traits come from the face
            (b"ACBS", pack("<IhhHHHHhHhH", 0x10 | 0x20 | 0x800 | FEMALE, 0, 0, 6, 0, 0, 100, 35, 1, 0, 0)),
            (b"SNAM", u32(0x01000801, 0)), (b"SNAM", u32(TOWN, 0)), (b"VTCK", u32(VOICE)), (b"TPLT", u32(FACE)),
            (b"RNAM", u32(RACE)), (b"COCT", u32(2)), (b"CNTO", u32(0xF, 40)), (b"CNTO", u32(BREAD, 2)),
            (b"AIDT", bytes([0, 2, 50, 3, 0, 1]) + bytes(14)), (b"PKID", u32(0x01000C30)), (b"PKID", u32(0x01000C31)),
            (b"PKID", u32(0x01000C32)), (b"CNAM", u32(CLASS)), (b"FULL", z("Orla Crumb")), (b"SHRT", z("Orla")),
            (b"DATA", b""), (b"DNAM", b"\x0f" * 18 + bytes(18) + pack("<4HfB3x", 50, 50, 50, 0, 0, 1)),
            (b"NAM5", b"\xff\0"), (b"NAM6", pack("<f", 1.02)), (b"NAM7", pack("<f", 40)), (b"NAM8", u32(1)),
            (b"DOFT", u32(0x01000C10)), (b"SOFT", u32(CLOTHES)), (b"CRIF", u32(TOWN)), (b"QNAM", bytes(12))])
        watcher = self.found[0xC01]
        self.assertEqual(struct.unpack("<IhhHHHHhHhH", watcher.first(b"ACBS")),
                         (0x10 | 0x20 | FEMALE, 0, 0, 4, 0, 0, 100, 35, 1 | 2 | 0x800, 0, 0))
        self.assertEqual(watcher.first(b"AIDT")[:6], bytes([1, 4, 50, 3, 0, 2]))
        self.assertEqual(watcher.first(b"CNAM"), u32(TRADE))  # Comes with the stats
        self.assertEqual([row for row in watcher.fields if row[0] == b"SNAM"], [(b"SNAM", u32(TOWN, 0))])
        self.assertEqual(watcher.fields[-9:-7], [(b"DNAM", watcher.first(b"DNAM")), (b"ZNAM", u32(FIGHTS))])
        self.assertEqual(self.found[0xC02].first(b"DPLT"), u32(NIGHTS))

    def test_people_and_their_markers_stand_where_the_plan_puts_them(self):
        self.build()
        orla, oven = self.found[0xB0A], self.found[0xC60]
        self.assertEqual((orla.kind, orla.flags, dict(orla.groups)[esp.CELL]), (b"ACHR", LASTING, MILL))
        self.assertEqual(orla.fields, [
            (b"NAME", u32(0x01000B09)), (b"XLKR", u32(0, 0x01000C60)), (b"XLKR", u32(KEYWORD, GATE)),
            (b"DATA", pack("<6f", 7, 8, 9, 0, 0, 3.1415927))])
        self.assertEqual(oven.fields, [(b"NAME", u32(STOOL)), (b"XOWN", u32(0x01000801)),
                                       (b"DATA", pack("<6f", 10, 20, 30, 0, 0, 1.5707964))])
        self.assertEqual(self.found[0xC62].fields[1:-1], [
            (b"XPRD", pack("<f", 15)), (b"XPPA", b""), (b"INAM", bytes(4)), (b"PDTO", bytes(8)),
            (b"XLKR", u32(0, 0x01000C63))])
        self.assertEqual([bool(self.found[number].flags & LASTING) for number in (0xC60, 0xC61, 0xC62, 0xC63)],
                         [True, False, True, True])  # Stops of a round always last
        cells = {number: dict(self.found[number].groups)[esp.CELL] for number in (0xC61, 0xC62, 0xC63)}
        self.assertEqual(cells, {0xC61: 0x01000000 | IDS["SIWhiterunBranch"], 0xC62: OPEN,
                                 0xC63: BORROWED["Streets"][0]})
        for number in (MILL, HILLS, OPEN):  # Whatever other files change there stays changed
            self.assertTrue(self.found[number].flags & esp.PARTIAL)
            self.assertFalse(self.found[number].first(b"FULL"))

    def test_directions_go_round(self):
        for given, expected in ((360, 0), (450, 90), (-90, 270)):
            self.build(lambda plan: (edit("Orla", heading=given)(plan), edit("Oven", heading=given)(plan)))
            for number in (0xB0A, 0xC60):
                self.assertAlmostEqual(struct.unpack("<6f", self.found[number].first(b"DATA"))[5],
                                       math.radians(expected), 5)

    def test_globals_and_clothes(self):
        self.build()
        self.assertEqual(self.found[0xB00].fields[1:], [(b"FNAM", b"s"), (b"FLTV", bytes(4))])
        self.assertEqual(self.found[0xB01].fields[1:], [(b"FNAM", b"f"), (b"FLTV", pack("<f", 2.5))])
        self.assertEqual(self.found[0xC10].fields[1:], [(b"INAM", u32(APRON, SHOES))])

    def test_a_plan_can_be_as_small_as_it_likes(self):
        self.build(lambda plan: plan.clear())
        self.assertNotIn(0xB09, self.found)


class MistakeTests(Village):
    """The game says nothing about any of these. The people just stand there, or do not."""

    def refuse(self, name, reason, change, stock=GAME):
        with self.subTest(name), self.assertRaisesRegex(ValueError, reason):
            self.build(change, stock)

    def test_faces_that_the_game_would_not_show(self):
        for name, reason, face in (
                ("a face that is itself borrowed", "SIBaker has to borrow the face", MASK),
                ("a face that ends in a random person", "SIBaker has a face that ends in a leveled list", HEIR),
                ("a face whose owner drops loot", "SIBaker would leave the loot", THIEF),
                ("a face without a voice", "no voice", MUTE),
                ("a face that is no person", "the installed game lacks 000804", CLOTHES),
                ("a face that nobody has", "the installed game lacks 0008FF", 0x8FF)):
            self.refuse(name, reason, edit("SIBaker", face=f"{face:06X}"))

    def test_a_finished_person_agrees_with_the_owner_of_the_face(self):
        stock = {**GAME, RACE + 0x100: (b"RACE", [], 0), VOICE + 0x100: (b"VTYP", [], 0)}
        for tag, payload, reason in (
                (b"RNAM", u32(RACE + 0x100), "has another race or voice than the face"),
                (b"VTCK", u32(VOICE + 0x100), "has another race or voice than the face"),
                (b"TPLT", u32(CROWD), "has to borrow the face"), (b"ACBS", bytes(24), "has to borrow the face")):
            found = esp.load(self.build(stock=stock))
            replace(next(record for record in found.records if record.id == 0x01000B09), tag, payload)
            with self.subTest(tag), self.assertRaisesRegex(ValueError, f"SIBaker {reason}"):
                people.check(esp.dump(found), self.data / "Skyrim.esm")

    def test_a_face_needs_its_file(self):
        """Stock people without one look black in the game as well."""
        folder = r"meshes\actors\character\facegendata\facegeom\skyrim.esm"
        archives = self.data / "Skyrim - Meshes0.bsa", self.data / "Skyrim - Meshes1.bsa"
        archives[0].write_bytes(archive({r"Meshes\Clutter": ["Oven.nif"]}))
        archives[1].write_bytes(archive({folder: [f"{FACE:08X}.NIF"]}))
        self.build()
        archives[1].write_bytes(archive({folder: [f"{MASK:08X}.nif"]}))
        self.refuse("no file", "SIBaker has a face that the game has no file for", lambda plan: None)
        archives[1].write_bytes(bytes(100))
        self.refuse("no archive", "Skyrim - Meshes1.bsa is not an archive", lambda plan: None)

    def test_crimes_that_nobody_would_hear_of(self):
        """Read in the official files: all 1,499 people with such a faction have one that takes notice of crimes."""
        for crime, form in (("000806", "00000806"), ("SIBankers", "01000801")):
            self.refuse(crime, f"SIBaker tells crimes to {form}, a faction that takes no notice",
                        edit("SIBaker", crime=crime))
        self.build(edit("SIBaker", crime=None))  # Nobody minds
        self.assertEqual([row for row in self.found[0xB09].fields if row[0] in (b"SNAM", b"CRIF")],
                         [(b"SNAM", u32(0x01000801, 0)), (b"SNAM", u32(TOWN, 0))])

    def test_a_job_and_a_level_are_ones_own_or_borrowed(self):
        """Beside borrowed stats the game ignores both without a word."""
        reason = "needs either a job, and perhaps a level, or borrowed stats"
        for name, change in {"a job beside them": edit("SIWatcher", job="000803"),
                             "a level beside them": edit("SIWatcher", level=9),
                             "neither": edit("SIDreamer", "job")}.items():
            self.refuse(name, reason, change)
        self.build(edit("SIWatcher", "borrows", job="000803"))
        watcher = self.found[0xC01]
        self.assertEqual((watcher.first(b"CNAM"), watcher.first(b"ACBS")[8:10]), (u32(CLASS), b"\4\0"))

    def test_changed_people_of_the_game_are_left_alone(self):
        def change(builder):
            stock = {row.key: row for row in iter_records([self.data / "Skyrim.esm"], {b"NPC_"})}
            builder.plugin.override(stock[f"Skyrim.esm:{THIEF:08X}"], fields=[(b"EDID", z("Thief")), *needed(b"NPC_")])

        self.build(also=change)
        self.assertIn(THIEF, self.found)

    def test_links_that_lead_to_something_else(self):
        def baker(**changes):
            return edit("SIBaker", **changes)

        def bake(*asks):
            return edit("SIPackBake", when=[list(asks)])

        def place(package, *where):
            return lambda plan: find(plan, package)["values"].update(place=list(where))

        wrong, missing, lasting = "wrong sort of record", "missing form 000008FF", "has to be persistent"
        for name, reason, change in (
                ("an outfit that is a faction", wrong, baker(outfit="000805")),
                ("a package that is not there", missing, baker(packages=["0008FF"])),
                ("a package that is a faction", wrong, baker(packages=["000805"])),
                ("a job that is an outfit", wrong, baker(job="000804")),
                ("a way to fight that is a job", wrong, baker(style="000803")),
                ("a faction that is a job", wrong, baker(factions=["000803"])),
                ("crimes that are none of a faction's business", wrong, baker(crime="000803")),
                ("something to carry that nobody can carry", wrong, baker(carries=[["000805", 1]])),
                ("a list of packages that is a package", wrong, baker(fallback="000850")),
                ("clothes that are a cell", wrong, edit("SIApron", items=["000832"])),
                ("a place around something that is not placed", wrong, place("SIPackBake", "near", "000813", 9)),
                ("a place around an unknown spot", "SIPackBake: nothing is called Nowhere",
                 place("SIPackBake", "near", "Nowhere", 9)),
                ("a cell that is a person", wrong, place("SIPackShelter", "in_cell", "000820")),
                ("a link by something that is no keyword", wrong, place("SIPackCarry", "near_link", 9, "000805")),
                ("a place that comes and goes", lasting, edit("Oven", persistent=False)),
                ("a link to a stock object that comes and goes", lasting, edit("Orla", links=[["000816"]])),
                ("a link to a person's record", wrong, edit("Orla", links=[["SIWatcher"]])),
                ("an owner that is a place", wrong, edit("Oven", owner="000832")),
                ("a condition on a missing global", "SIPackBake: nothing is called SIRains",
                 bake("GetGlobalValue", "SIRains", "==", 0)),
                ("a condition on something that is no global", wrong, bake("GetGlobalValue", "000805", "==", 0)),
                ("somebody asked who comes and goes", lasting, bake("GetDead", "==", 0, "000816"))):
            self.refuse(name, reason, change)

    def test_values_that_the_template_cannot_take(self):
        def values(*without, **changes):
            def change(plan):
                given = find(plan, "SIPackShelter")["values"]
                for key in without:
                    del given[key]
                given.update(changes)
            return change

        for name, reason, change in (
                ("a value that the template does not have", "Sandbox has no value called dance", values(dance=1)),
                ("a place where yes or no belongs", "eat needs 0 or 1", values(eat=["near_start", 5])),
                ("more than yes", "eat needs 0 or 1", values(eat=5)),
                ("a word where a number belongs", "energy needs a number", values(energy="much")),
                ("a number where a place belongs", "place needs one of near, in_cell", values(place=3)),
                ("a person where a place belongs", "place needs one of near, in_cell", values(place=["the", "Player"])),
                ("nothing to be near to", "place needs one of", values(place=["near", 200])),
                ("two radii", "place needs one of", values(place=["near", "Oven", 200, 300])),
                ("a radius below zero", "place needs one of", values(place=["near", "Oven", -200])),
                ("the open land as if it were a room", "Hills is open land", values(place=["in_cell", "Hills"])),
                ("the streets as if they were a room", "Streets is open land", values(place=["in_cell", "Streets"])),
                ("no place", "place needs one of", values("place")),
                ("an empty place", "place needs one of", values(place=[])),
                ("an unknown template", "there is no template Dance", edit("SIPackShelter", template="Dance")),
                ("an unknown speed", "there is no speed flying", edit("SIPackShelter", speed="flying"))):
            self.refuse(name, f"SIPackShelter: {reason}", change)

    def test_the_edges_of_what_is_allowed(self):
        for change in (edit("SIPackCarry", start=0, hours=24), edit("SIPackRound", start=23, hours=1),
                       edit("SIBaker", level=1, aggression=3, courage=0, helps=0)):
            self.build(change)
        for mood, value in (("aggression", 4), ("aggression", -1), ("courage", 5), ("helps", 3), ("level", 0)):
            self.refuse(mood, f"SIBaker: no person has .*{mood}={value}", edit("SIBaker", **{mood: value}))

    def test_hours_that_do_not_exist(self):
        for start, hours in ((24, 1), (-1, 5), (8, 0), (8, 25), (8.5, 2), (None, 5)):
            self.refuse((start, hours), "SIPackShelter: a package runs all day, or from a full hour",
                        edit("SIPackShelter", start=start, hours=hours))

    def test_hours_with_nothing_to_do(self):
        def shelter(*asks):
            return edit("SIPackShelter", when=list(asks))

        def rain(compare, value):
            return ["GetGlobalValue", "SIRain", compare, value]

        dead = ["GetDead", "==", 0]  # Only the game can answer this
        for name, reason, change in (
                ("a gap in the evening", "SIBaker has no package at 14:00", edit("SIPackCarry", start=15, hours=13)),
                ("a gap in the morning", "SIBaker has no package at 3:00", edit("SIPackCarry", hours=13)),
                ("nothing to do while it rains", "no package at 4:00 while SIRain is 1",
                 edit("SIBaker", packages=["SIPackBake", "SIPackCarry"])),
                ("no package at all", "no package at 0:00", edit("SIBaker", packages=[])),
                ("a round without anything to walk to", "SIWatcher has no package at 0:00", edit("Tam", "links")),
                ("a link of another sort", "SIWatcher has no package at 0:00",
                 edit("Tam", links=[["StopOne", "000814"]])),
                ("a package for one day of the week", "no package at 4:00",
                 edit("SIBaker", packages=["000852", "SIPackCarry"])),
                ("a night that ends", "no package at 4:00", lambda plan: (
                    edit("SIPackShelter", start=0, hours=4, when=[])(plan),
                    edit("SIBaker", packages=["SIPackShelter", "SIPackCarry"])(plan))),
                ("nothing to do in the sun", "no package at 4:00 while SIRain is 0", lambda plan: (
                    shelter(rain("==", 1))(plan), edit("SIBaker", packages=["SIPackShelter", "SIPackCarry"])(plan))),
                ("a question that only the game can answer", "no package at 4:00", shelter(["GetCrimeGold", ">", 0])),
                ("a global of the game", "no package at 4:00 while SIRain is 1$",
                 shelter(["GetGlobalValue", "000854", "==", 0])),
                ("two answers that have to come together", "no package at 4:00 while SIRain is 1",
                 shelter(rain("==", 1), dead)),
                ("a gap between two answers", "no package at 4:00 while SIRain is 1", shelter(rain(">", 1))),
                ("a gap below a limit", "no package at 4:00 while SIRain is 4",
                 shelter([rain("==", 1), rain(">=", 5)])),
                ("a gap above a limit", "no package at 4:00 while SIRain is 3", shelter(rain("<=", 2)))):
            self.refuse(name, reason, change)
        for name, change in {"one of two answers": shelter([dead, rain("==", 1)], [rain(">", 0), dead]),
                             "one of two at the end": shelter(rain("!=", 0), [rain("!=", 0), dead]),
                             "never below nothing": shelter(rain(">=", 0)),
                             "all day in place of a night": edit("SIPackCarry", start=None, hours=0)}.items():
            with self.subTest(name):
                self.build(change)

    def test_packages_that_never_have_their_turn(self):
        """88 of 734 people of the stock game have one. A sleeper who never sleeps is easy to overlook."""
        def rain(compare, value):
            return edit("SIPackShelter", when=[["GetGlobalValue", "SIRain", compare, value]])

        def baker(*packages):
            return edit("SIBaker", packages=list(packages))

        all_day = edit("SIPackCarry", start=None, hours=0)
        for name, form, change in (
                ("behind one that always fits", "01000C31", lambda plan: (
                    edit("SIPackBake", when=[])(plan), baker("SIPackBake", "SIPackShelter", "SIPackCarry")(plan))),
                ("behind one that runs all day", "01000C30, 01000C31", lambda plan: (
                    all_day(plan), baker("SIPackCarry", "SIPackBake", "SIPackShelter")(plan))),
                ("a second one for all day", "01000C33", lambda plan: (
                    all_day(plan), baker("SIPackCarry", "SIPackWatch")(plan))),
                ("two answers that exclude each other", "01000C31", lambda plan: (all_day(plan), edit(
                    "SIPackShelter", when=[["GetGlobalValue", "SIRain", "==", n] for n in (0, 1)])(plan))),
                ("with a place by a link that is missing", "01000C34", lambda plan: (
                    all_day(plan), edit("Orla", links=[["000815", "000814"]])(plan),
                    baker("SIPackRound", "SIPackCarry")(plan))),
                ("beside a list for all other times", "00000851", lambda plan: (
                    edit("SIDreamer", packages=["000850", "000851"])(plan)))):
            self.refuse(name, f"never comes to {form}, because", change)
        for compare, value in ((">", 3), (">=", 3), ("<", 3), ("<=", 3), ("!=", 3), ("==", 3)):
            with self.subTest(compare):  # There is an amount of rain for each of these
                self.build(lambda plan: (rain(compare, value)(plan), edit("SIPackBake", when=[])(plan),
                                         baker("SIPackShelter", "SIPackBake", "SIPackCarry")(plan)))
        self.build(lambda plan: (  # Between a drizzle and a flood
            edit("SIPackWatch", when=[["GetGlobalValue", "SIRain", "==", 1]])(plan), rain("<", 5)(plan),
            all_day(plan), baker("SIPackBake", "SIPackWatch", "SIPackShelter", "SIPackCarry")(plan)))
        self.build(baker("SIPackBake", "SIPackShelter", "SIPackCarry", "SIPackWatch"))  # A net for whatever comes
        self.build(lambda plan: (  # Only the game knows when the first one runs
            edit("SIPackShelter", when=[["GetDead", "==", 1]])(plan), edit("SIPackBake", when=[])(plan),
            baker("SIPackShelter", "SIPackBake", "SIPackCarry")(plan)))

    def test_a_package_that_goes_by_a_link_needs_the_link(self):
        """Without it there is no place to go to, and the game says nothing."""
        for name, links in (("no link", []), ("a link without the keyword", [["000815"]]),
                            ("a link with another keyword", [["000815", "000805"]])):
            stock = {**GAME, GUILD: (b"KYWD", [], 0), TOWN: (b"KYWD", [], 0)} if "another" in name else GAME
            with self.subTest(name), self.assertRaisesRegex(ValueError, "SIBaker has no package at 0:00"):
                self.build(lambda plan: (edit("Orla", links=links)(plan), plan.update(people=plan["people"][:1]), edit(
                    "SIBaker", crime=None, factions=[])(plan)), stock)
        self.build(edit("SIBaker", packages=["SIPackWatch"]))  # The places of this one need none

    def test_only_packages_for_people(self):
        for name, number in (("a template", 0x01C254), ("one that a quest gives out", DUTY)):
            self.refuse(name, f"SIBaker cannot have {number:08X}, which is a template or belongs to a quest",
                        edit("SIBaker", packages=[f"{number:06X}"]))

    def test_stock_packages_may_ask_and_wait_for_more(self):
        """One comes only in January, and one ends with an "or" that nothing follows."""
        change = edit("SIWatcher", packages=["000851"])
        asks = esp.condition("HasLinkedRef", either=True)
        self.build(change, {**GAME, ROUND: (b"PACK", habit("Round", -1, 0, asks), 0)})
        self.refuse("no link", "SIWatcher has no package at 0:00", edit("Tam", "links"),
                    {**GAME, ROUND: (b"PACK", habit("Round", -1, 0, asks), 0)})
        self.refuse("January", "SIWatcher has no package at 0:00", change,
                    {**GAME, ROUND: (b"PACK", habit("Round", month=0), 0)})

    def test_hours_of_stock_packages_count_to_the_minute(self):
        def sleeps(start, minute, minutes):
            return {**GAME, SLEEP: (b"PACK", habit("Sleep", start, minutes, minute=minute), 0)}

        change = edit("SIBaker", packages=["000850", "SIPackCarry"])
        self.build(change, sleeps(4, -1, 600))
        self.build(change, sleeps(3, 30, 630))
        self.refuse("half an hour late", "no package at 4:00", change, sleeps(4, 30, 600))
        self.refuse("half an hour short", "no package at 13:00", change, sleeps(4, 0, 540))

    def test_nobody_opens_a_door_that_a_script_has_locked(self):
        """Stock people lock up and unlock by themselves, with every door that belongs to them or their faction."""
        around, style = (0, "Location", bytes(12)), (b"CNAM", u32(FIGHTS))
        sandbox, bed = 0x01C254, 0x019717
        doors = "SIBaker would lock or unlock doors with 00000850"
        change = edit("SIBaker", packages=["000850"])
        for name, reason, stock in (
                ("at home", doors, habit("Home", base=sandbox, values=[around, (14, "Bool", b"\1")])),
                ("at home and armed", doors, habit("Home", -1, 0, style, base=sandbox, values=[
                    around, (1, "Bool", b"\0"), (14, "Bool", b"\1")])),
                ("in a bed that says nothing about it", doors, habit("Bed", base=bed, values=[around])),
                ("at the end of any package", doors, habit("Walk", flags=0x80))):
            self.refuse(name, reason, change, {**GAME, SLEEP: (b"PACK", stock, 0)})
        for stock in (habit("Home", base=sandbox, values=[around, (1, "Bool", b"\1"), (14, "Bool", b"\0")]),
                      habit("Home", -1, 0, style, base=sandbox, values=[around, (14, "Bool", b"\0")]),
                      habit("Bed", base=bed, values=[around, (15, "Bool", b"\0")]), habit("Walk", flags=0x04)):
            self.build(change, {**GAME, SLEEP: (b"PACK", stock, 0)})
        self.refuse("one of our own", "SIBaker would lock or unlock doors with 01000C31",
                    lambda plan: find(plan, "SIPackShelter")["values"].update(unlock=1))

    def test_templates_that_the_game_has_changed(self):
        def stock(version=0, change=lambda inputs: inputs):
            return {**GAME, **dict([template("Sandbox", version, change)])}

        def other(index, *item):
            return lambda inputs: [item if number == index else old for number, old in enumerate(inputs)]

        for name, reason, changed in (
                ("another version", "SIPackShelter does not fit version 11 of its template", stock(11)),
                ("another number", "does not fit version 10", stock(change=other(2, 77, "eat", "Bool", 1))),
                ("one value less", "does not fit version 10", stock(change=lambda inputs: inputs[:-1])),
                ("another sort", "a value of the wrong sort", stock(change=other(2, 1, "eat", "Float", 1)))):
            self.refuse(name, reason, lambda plan: None, changed)

    def test_rows_that_nobody_can_read(self):
        script = "SIPackCarry: expected functions of one script"
        for name, reason, change in (
                ("a misspelled key", "SIBaker: got an unexpected keyword argument 'sleepware'",
                 edit("SIBaker", sleepware="000804")),
                ("a missing key", "SIBaker: missing a required argument: 'crime'", edit("SIBaker", "crime")),
                ("nowhere to be", "SIBaker: missing a required argument: 'placed'", edit("SIBaker", "placed")),
                ("no name", "missing a required argument: 'name'", edit("SIPackRound", "name")),
                ("a misspelled list", "the plan: got an unexpected keyword argument 'package'",
                 lambda plan: plan.update(package=[])),
                ("a misspelled place", "SIBaker: Orla: got an unexpected keyword argument 'link'",
                 edit("Orla", link=[])),
                ("the same number twice", "is already used", edit("SIWatcher", id="B09")),
                ("the same name twice", "used twice: .'Oven'", edit("Crate", name="Oven")),
                ("a name of the building", "used twice: .'VaultBox'", edit("Crate", name="VaultBox")),
                ("a mood that nobody has", "SIBaker: no person has aggression=4", edit("SIBaker", aggression=4)),
                ("something that cannot be borrowed", "SIBaker: nobody can borrow shoes",
                 edit("SIBaker", borrows=["shoes"])),
                ("a sort of number that does not exist", "SIRain: SIRain is a whole number", edit("SIRain", kind="i")),
                ("half a drop of rain", "SIRain is a whole number and cannot be 0.5", edit("SIRain", value=0.5)),
                ("clothes without a piece", "SIApron: needs a piece to wear", edit("SIApron", items=[])),
                ("no bread to carry", "SIBaker: nobody carries less", edit("SIBaker", carries=[["000812", 0]])),
                ("less than none", "SIBaker: nobody carries less", edit("SIBaker", carries=[["000812", -1]])),
                ("a function without its script", script, edit("SIPackCarry", end="Fragment_3")),
                ("functions of two scripts", script, edit("SIPackCarry", end="SIOther.Fragment_3")),
                ("a function with a name of its own", script, edit("SIPackCarry", end="SICarry.Deliver")),
                ("half a condition", "SIPackBake: expected .function, what, comparison, value, who.",
                 edit("SIPackBake", when=[["GetGlobalValue", "SIRain"]]))):
            self.refuse(name, reason, change)

    def test_values_of_the_wrong_sort_name_their_row(self):
        """Such a slip ends somewhere deep in the code. Whoever wrote the plan needs to know where in the plan it is."""
        for row, change in (("SIBaker", edit("SIBaker", level="6")), ("SIWatcher", edit("SIWatcher", factions=None)),
                            ("SIBaker: Orla", edit("Orla", heading="180")),
                            ("SIBaker: Orla", edit("Orla", links=["StopOne"])),
                            ("SIPackShelter", edit("SIPackShelter", values=[["place", "near_start"]])),
                            ("Oven", edit("Oven", id=0xC60)), ("SIRain", edit("SIRain", value="much"))):
            self.refuse(row, f"^{row}: ", change)
        self.refuse("a list in place of a row", "expected a list of rows with keys, not ..SIRain., .B00..",
                    lambda plan: plan["globals"].append(["SIRain", "B00"]))

    def test_forgotten_forms_of_the_game_are_named(self):
        """stock() reads only what it is asked for, and people.wanted() knows what a plan needs."""
        self.build()
        builder = Builder(SITE, branch_plugin.stock(self.data, SITE))
        crew = people.People(builder, PLAN)
        builder.build()
        with self.assertRaisesRegex(ValueError, "Hills: 000831 was not read from the game. Give people.wanted"):
            crew.add()


# Somebody whom scripts tell what to do: Variable06 (73) by day and Variable07 (74) in the evening. His bedroll follows
# the first stop, so it goes when that one is switched off
CREW = {
    "things": [{"name": "Bedroll", "id": "C70", "form": "000813", "cell": "Hills", "at": [7, 0, 1], "turn": [0, 0.1, 3],
                "owner": "SIDigger", "follows": "StopOne"}],
    "packages": [
        {"name": "SIPackAway", "id": "C40", "template": "Travel", "when": [["GetActorValue", 73, "==", 3]],
         "values": {"place": ["in_cell", "Mill"]}},
        {"name": "SIPackSupper", "id": "C41", "template": "Eat", "start": 18, "hours": 5, "speed": "fast walk",
         "when": [["GetActorValue", 74, "==", 1]], "values": {"place": ["near", "Oven", 300], "unlock": 0}},
        {"name": "SIPackBed", "id": "C42", "template": "Sleep", "start": 23, "hours": 6, "flags": ["unarmed"],
         "values": {"place": ["near_start", 500], "lock": 0, "warn": 0}},
        {"name": "SIPackDig", "id": "C43", "template": "SandboxWorking", "start": 8, "hours": 10,
         "when": [["GetActorValue", 73, "==", 0]], "values": {"place": ["near_link", 130]}},
        {"name": "SIPackHunt", "id": "C44", "template": "Patrol", "start": 6, "hours": 2, "speed": "walk",
         "flags": ["drawn"], "when": [["GetActorValue", 73, "==", 2]], "values": {"from": ["the_link", "000814"]}},
        {"name": "SIPackSell", "id": "C45", "template": "Travel", "start": 8, "hours": 4,
         "when": [["GetActorValue", 73, "==", 2], ["GetItemCount", "000812", ">=", 1]],
         "values": {"place": ["near", "Oven", 120]}},
        {"name": "SIPackBeg", "id": "C46", "template": "SitTarget", "start": 9, "hours": 10,
         "when": [["GetActorValue", 73, ">=", 2]], "values": {"seat": ["the", "StopTwo"]}},
        {"name": "SIPackCamp", "id": "C47", "template": "Sandbox", "values": {"place": ["near_start", 350]}}],
    "people": [
        {"name": "SIDigger", "id": "C03", "called": "Ivo", "face": "000820", "job": "000803", "outfit": "000804",
         "crime": "000805", "factions": [],
         "packages": ["SIPackAway", "SIPackSupper", "SIPackBed", "SIPackDig", "SIPackHunt", "SIPackSell", "SIPackBeg",
                      "SIPackCamp"],
         "placed": {"name": "Ivo", "id": "C83", "cell": "Hills", "at": [0, 0, 0], "heading": 0,
                    "links": [["StopOne"], ["StopTwo", "000814"]]}}]}


def with_crew(change=lambda plan: None):
    """A change to a plan that adds the crew and then does something else."""
    def both(plan):
        for key, rows in json.loads(json.dumps(CREW)).items():
            plan.setdefault(key, []).extend(rows)
        change(plan)
    return both


class CrewTests(Village):
    """Days that depend on what a script has told somebody and on what he carries."""

    def refuse(self, name, reason, change):
        with self.subTest(name), self.assertRaisesRegex(ValueError, reason):
            self.build(with_crew(change))

    def test_meals_beds_and_seats_are_what_the_plan_says(self):
        self.build(with_crew())
        for number, flags, speed, base, places in (
                (0xC41, 0x2000, 3, 0x019714, [(0, 0x01000C60, 300), (2, 15, 0), (2, 27, 0)]),
                (0xC42, 0x200000, 2, 0x019717, [(3, 0, 500), (2, 26, 0)]),
                (0xC44, 0x802000, 0, 0x017723, [(3, KEYWORD, 0)]), (0xC46, 0, 2, 0x0A9277, [(0, 0x01000C63, 0)])):
            package = self.found[number]
            self.assertEqual(struct.unpack_from("<IBBB", package.first(b"PKDT")), (flags, 18, 0, speed))
            self.assertEqual(package.first(b"PKCU")[4:8], u32(base))
            self.assertEqual([struct.unpack("<iIi", data) for tag, data in package.fields
                              if tag in (b"PLDT", b"PTDA")], places)
        self.build(with_crew(self.values("SIPackBed", beds=["the", "Oven"])))  # This bed and no other
        self.assertEqual([data for tag, data in self.found[0xC42].fields if tag == b"PTDA"], [u32(0, 0x01000C60, 0)])

    def test_a_thing_belongs_to_somebody_and_comes_and_goes_with_a_marker(self):
        self.build(with_crew())
        bed = self.found[0xC70]
        self.assertEqual((bed.kind, bed.flags, dict(bed.groups)[esp.CELL]), (b"REFR", LASTING, OPEN))
        self.assertEqual(bed.fields, [
            (b"NAME", u32(STOOL)), (b"XOWN", u32(0x01000C03)), (b"XESP", u32(0x01000C62, 0)),
            (b"DATA", pack("<6f", 7, 0, 1, 0, 0.1, 3))])
        self.refuse("a bedroll without its mark", "Bedroll: nothing is called Stop", edit("Bedroll", follows="Stop"))
        self.refuse("a mark that comes and goes", "has to be persistent", edit("Bedroll", follows="Crate"))
        self.refuse("a bedroll of a room", "wrong sort of record", edit("Bedroll", owner="000832"))
        self.refuse("a bedroll of nobody", "Bedroll: missing a required argument: 'owner'", edit("Bedroll", "owner"))

    def test_every_hour_is_full_whatever_a_script_has_told_somebody(self):
        def camp(*asks):
            return edit("SIPackCamp", when=[list(ask) for ask in asks])

        told = "no package at 5:00 while Variable06 is {} and Variable07 is {} and there are {} of 00000812"
        for name, reason, change in (
                ("nothing to do in the morning", told.format(0, 0, 0),
                 lambda plan: find(plan, "SIDigger")["packages"].remove("SIPackCamp")),
                ("nothing to do with an old gift", told.format(4, 0, 0), camp(("GetActorValue", 73, "<", 4))),
                ("nothing to do before supper", told.format(0, 1, 0), camp(("GetActorValue", 74, "==", 0))),
                ("nothing to do without a tool", told.format(0, 0, 0), camp(("GetItemCount", "000812", ">=", 1))),
                ("nothing to do with a tool", told.format(0, 0, 1), camp(("GetItemCount", "000812", "<", 1))),
                ("nothing to do with many tools", told.format(0, 0, 9), camp(("GetItemCount", "000812", "<", 9))),
                ("what somebody else has", "no package at 5:00", camp(("GetItemCount", "000812", ">=", 0, "Player"))),
                ("a value that no script of ours sets", "no package at 5:00", camp(("GetActorValue", 75, "==", 0)))):
            self.refuse(name, reason, change)

    def test_every_package_has_its_turn_in_one_of_these_states(self):
        never = "SIDigger never comes to 01000C{}, because"
        for name, reason, change in (
                ("digs without wages", never.format("45"), edit("SIPackDig", when=[])),
                ("never digs", never.format("43"), edit("SIPackDig", when=[["GetActorValue", 73, "==", 7]])),
                ("away comes after the camp", never.format("40"),
                 lambda plan: find(plan, "SIDigger")["packages"].sort(key=lambda name: name == "SIPackAway")),
                ("never has supper", never.format("41"), edit("SIPackSupper", when=[["GetActorValue", 74, ">", 1]])),
                ("a hunter without a round", never.format("44"), edit("Ivo", links=[["StopOne"]])),
                ("a round without its keyword", never.format("44"), edit("Ivo", links=[["StopOne"], ["StopTwo"]]))):
            self.refuse(name, reason, change)

    @staticmethod
    def values(package, *without, **changes):
        """A change to what a package hands over to its template."""
        def change(plan):
            given = find(plan, package)["values"]
            given.update(changes)
            for key in without:
                del given[key]
        return change

    def test_mistakes_in_a_day(self):
        values, doors = self.values, "SIDigger would lock or unlock doors with 01000C{}"
        for name, reason, change in (
                ("a meal that unlocks doors", doors.format("41"), values("SIPackSupper", "unlock")),
                ("a bed that locks them", doors.format("42"), values("SIPackBed", "lock")),
                ("a value that the template lacks", "has no value called sleep", values("SIPackBeg", sleep=0)),
                ("half a loaf", "pieces needs a whole number, not 0.5", values("SIPackSupper", pieces=0.5)),
                ("a bed that is a word", "beds needs the number of a kind, or", values("SIPackBed", beds="soft")),
                ("what the game finds", "bed needs nothing from us, not 3", values("SIPackBed", bed=3)),
                ("a seat in the air", "seat needs one of the, the_link with", values("SIPackBeg", "seat")),
                ("a package of 25 hours", "a package runs all day, or", edit("SIPackHunt", hours=25)),
                ("a flag that nobody knows", "SIPackBed: there is no flag asleep", edit("SIPackBed", flags=["asleep"])),
                ("somebody who starts on the moon", "SIDigger: Ivo: nothing is called moon", edit("Ivo", cell="moon")),
                ("two things with one number", "is already used", edit("Bedroll", id="C62")),
                ("food that is a weapon", "00BEEF is a WEAP in the installed game",
                 lambda plan: plan.update(food=["000812", "00BEEF"]))):
            self.refuse(name, reason, change)
        self.build(with_crew(lambda plan: plan.update(food=["000812"], where={"SIPackCamp": ["berth", 700]})))

    @patch.object(people, "BANK", 0x01000000 | IDS["SIWhiterunBranch"])  # The people here work in the bank's first rooms
    def test_whoever_works_in_the_bank_stays_near_a_mark_there(self):
        """The bank has moved into another house. The start of a person cannot follow it, and marks can."""
        def by_the_oven(plan):
            watch(plan)
            find(plan, "SIPackWatch")["values"].update(place=["near", "Oven", 100])

        reason = "{} works in the bank and stays near the start with {}. Name a mark there"
        watch = edit("SIDreamer", packages=["SIPackWatch"])
        self.refuse("one of ours", reason.format("SIDreamer", "01000C33"), watch)
        near_start = {**GAME, SLEEP: (b"PACK", habit("Sleep", values=[(0, "Location", pack("<iIi", 3, 0, 5))]), 0)}
        with self.assertRaisesRegex(ValueError, reason.format("SIDreamer", "00000850")):
            self.build(stock=near_start)
        with self.assertRaisesRegex(ValueError, reason.format("SIGuard", "00000850")):  # Somebody without a name
            self.build(by_the_oven, near_start, self.guard(people.RESPAWNS, SLEEP, cell="SIWhiterunBranch"))
        # Whom to watch from there and how far to follow him has nothing to do with it. Elsewhere anybody may do so
        self.build(by_the_oven, near_start)
        self.build(edit("SIBaker", packages=["SIPackWatch"]))

    @staticmethod
    def guard(flags, *packages, cell=None):
        """Adds somebody who borrows everything but his days, and who can stand in a cell."""
        def add(builder):
            who = builder.plugin.add(b"NPC_", 0xC05, "SIGuard", needed(
                b"NPC_", (b"ACBS", pack("<I20x", flags)), (b"TPLT", u32(CROWD)), (b"RNAM", u32(RACE)),
                *((b"PKID", u32(package)) for package in packages), (b"CNAM", u32(CLASS))))
            if cell:
                builder.plugin.place(builder.raw(cell), 0xC06, who, (0, 0, 0), kind=b"ACHR", persistent=True)
        return add

    def test_the_game_rolls_the_face_of_somebody_without_a_name(self):
        """He needs something to do like everybody else."""
        all_day = {**GAME, SLEEP: (b"PACK", habit("Sleep"), 0)}
        self.build(also=self.guard(people.RESPAWNS, SLEEP), stock=all_day)
        for reason, also in (("SIGuard has to borrow the face", self.guard(0, SLEEP)),
                             ("SIGuard has no package at 0:00", self.guard(people.RESPAWNS))):
            with self.assertRaisesRegex(ValueError, reason):
                self.build(also=also, stock=all_day)

    def test_nobody_borrows_the_package_of_a_cart_horse(self):
        """With it the game lets him neither greet nor notice anybody."""
        mute = {**GAME, SLEEP: (b"PACK", habit("Sleep", notices=0), 0)}
        with self.assertRaisesRegex(ValueError, "SIDreamer would neither greet nor notice anybody with 00000850"):
            self.build(stock=mute)


# What the people of the mod do: from this hour on, this. The last one goes on past midnight
ALONE = {
    "SIClerk": [(0, "Sleep"), (8, "Counter"), (20, "Evening")], "SISkarde": [(0, "01A733")],
    "SISigga": [(8, "Bench"), (19, "Inn")],
    "SIKetil": [(6, "Load"), (10, "Iron"), (12, "Smithy"), (18, "Coin"), (20, "Inn")]}
# The working hours of the crew for each number from 0 to 4 that Variable06 can be. Whoever has left (3) has none
WORK = {
    "SIBrokk": [[(7, "Foreman")], *[[(7, "Wait"), (8, "Ask"), (11, "Foreman")]] * 4],
    "SIAsgrim": [[(8, "Dig")], [(8, "Strike")], [(6, "Hunt")], None, []],
    "SIFlavian": [[(8, "Dig")], [(8, "Strike")], [(7, "Field")], None, []],
    "SIHallbera": [[(8, "Dig")], [(8, "Strike")], [(8, "Sell"), (12, "Beg")], None, [(9, "Beg")]]}


def promised(who, does, supper, tool):
    """What somebody has to do in each of the 24 hours."""
    rows = ALONE.get(who)
    if not rows:
        work = [(9, "Beg")] if (who, does, tool) == ("SIHallbera", 2, 0) else WORK[who][does]
        if work is None:
            return ["Away"] * 24
        late = not supper and any(what == "Beg" for _, what in work)  # Until seven, unless there is supper at six
        rows = [(5, "Camp"), *work, (18 + late, "Supper" if supper else "Camp"), (23, "Bed")]
    return [next((what for start, what in reversed(rows) if start <= hour), rows[-1][1]) for hour in range(24)]


def planned(plan, who, does, supper, tool):
    """What a plan gives him: the first package whose hours and conditions fit."""
    rows = {row["name"]: row for row in plan["packages"]}
    asked, packages = {73: does, 74: supper, "SICrewTools": tool}, find(plan["people"], who)["packages"]

    def fits(hour, start=0, hours=24, when=(), **others):
        return (hour - start) % 24 < hours and all(
            esp.COMPARE[compare](asked[what], value) for _, what, compare, value in when)

    return [next(name.removeprefix("SIPack") for name in packages if fits(hour, **rows.get(name, {})))
            for hour in range(24)]


class PlanOfTheModTests(unittest.TestCase):
    """people.json as it is in the repository."""

    def setUp(self):
        self.plan = json.loads(Path(people.__file__).with_name("people.json").read_text(encoding="utf-8"))

    def differences(self, plan):
        """(who, Variable06, Variable07, has a pickaxe) for every state in which a plan does not keep its promise."""
        return [(who, *state) for who in (*ALONE, *WORK) for state in product(range(5), range(2), range(2))
                if planned(plan, who, *state) != promised(who, *state)]

    def test_everybody_spends_the_day_as_promised_in_every_state(self):
        self.assertEqual(self.differences(self.plan), [])
        for name, change in {
                "supper without coin": edit("SIPackSupper", when=[]),
                "supper after having left": lambda plan: find(plan, "SIFlavian")["packages"].sort(
                    key=lambda name: name == "SIPackAway"),
                "the foreman leaves town": lambda plan: find(plan, "SIBrokk")["packages"].insert(0, "SIPackAway"),
                "a pickaxe that was a gift is for sale": lambda plan: find(plan, "SIPackSell")["when"].pop(0),
                "a clerk who comes late": edit("SIPackCounter", start=9)}.items():
            plan = json.loads(json.dumps(self.plan))
            change(plan)
            self.assertTrue(self.differences(plan), name)


@unittest.skipUnless(official_file(), "Skyrim SE is not installed")
class FinishedMod(unittest.TestCase):
    """Builds the whole mod with a mistake in one of its plans. What it needs of the installed game is read once."""

    SKYRIM = official_file() and official_file().with_name("Skyrim.esm")
    MORE = {}  # What only the mistakes need, in the manner of people.wanted()

    @classmethod
    def setUpClass(cls):
        read, asked, kept = assembly.stock, dict(cls.MORE), {}

        def stock(data, site, more=()):
            if not dict(more).keys() <= asked.keys():
                kept.update(read(data, site, {**asked, **dict(more)}))
                asked.update(more)
            return kept

        patcher = patch.object(assembly, "stock", stock)
        patcher.start()
        cls.addClassCleanup(patcher.stop)
        cls.build(people)

    @classmethod
    def build(cls, module, change=lambda plan: None):
        """The finished plugin after a change to the plan of a module, which is people or talk."""
        wanted = module.wanted

        def changed(plan):  # The first thing that is asked about a plan, before anybody reads it
            change(plan)
            return wanted(plan)

        with patch.object(module, "wanted", changed):
            return assembly.assemble(cls.SKYRIM.parent).plugin.data()


class FinishedPeopleTests(FinishedMod):
    MORE = {face: (int(face, 16), b"NPC_") for face in ("10D4B6", "0F62EF", "10C456")}

    def refuse(self, name, reason, change):
        with self.subTest(name), self.assertRaisesRegex(ValueError, reason):
            people.check(self.build(people, change), self.SKYRIM)

    def test_the_plan_of_the_mod_fits_the_installed_game(self):
        people.check(self.build(people), self.SKYRIM)

    def test_mistakes_that_only_the_installed_game_shows(self):
        """crew.py looks first where the crew goes. So a wrong place is planted for somebody else."""
        def sigga(**changes):
            return edit("SISigga", **changes)

        def evening(*place):  # Only Solveig has this package
            return lambda plan: find(plan, "SIPackEvening")["values"].update(place=list(place))

        wrong, doors = "{:08X} .*wrong sort", "SIClerk would lock or unlock doors with {:08X}"
        for name, reason, change in (
                ("a face that ends in a leveled list", "SISigga has a face that ends in", sigga(face="10D4B6")),
                ("a face that is itself borrowed", "SISigga has to borrow the face", sigga(face="0F62EF")),
                ("a face whose owner drops loot", "SISigga would leave the loot", sigga(face="10C456")),
                ("clothes that are a faction", wrong.format(0x028172), sigga(outfit="028172")),
                ("a job that is an outfit", wrong.format(0x07144A), sigga(job="07144A")),
                ("a way to fight that is a job", wrong.format(0x01326B), edit("SISkarde", style="01326B")),
                ("a package that is not there", "missing form 00ABCDEF", edit("SIClerk", packages=["ABCDEF"])),
                ("a package that is a faction", wrong.format(0x028172), edit("SIClerk", packages=["028172"])),
                ("a place around something that stands nowhere", wrong.format(0x34), evening("near", "000034", 200)),
                ("a cell that is a person", wrong.format(0x013BA4), evening("in_cell", "013BA4")),
                ("a chair that only its room knows", "000C8FC0 .*persistent", evening("near", "0C8FC0", 120)),
                ("a bench that only its street knows", "0002056C .*persistent", edit("Skarde", links=[["02056C"]])),
                ("a round without anything to walk to", "SISkarde has no package at 0:00", lambda plan: (
                    edit("Skarde", links=[])(plan), edit("SISkarde", "fallback")(plan))),
                ("a clerk who opens the bank again at night", doors.format(0x031730),
                 edit("SIClerk", packages=["SIPackCounter", "0F9955", "031730"])),
                ("a clerk who locks up by herself", doors.format(0x01B210),
                 edit("SIClerk", packages=["SIPackCounter", "01B210", "SIPackEvening"])),
                ("a clerk who sleeps where she has started", "SIClerk works in the bank and stays near the start",
                 lambda plan: find(plan, "SIPackSleep")["values"].update(place=["near_start", 300]))):
            self.refuse(name, reason, change)


class StockTests(Village):
    """What the build reads in the installed game before it starts."""

    def test_forms_are_found_by_their_names_and_digits(self):
        (self.data / "Skyrim.esm").write_bytes(game(GAME))
        found = branch_plugin.stock(self.data, SITE, {"000820": (FACE, b"NPC_"), "Miller": (FACE, b"NPC_")})
        self.assertEqual({found[name].edid for name in ("000820", "Miller")}, {"Miller"})
        self.assertEqual((found["Iron"].key, found["Iron"].kind), ("Skyrim.esm:0005ACE4", b"MISC"))
        self.assertEqual((found["cell"].kind, sorted(found["shell"])), (b"CELL", ["0000A1", "0000A2"]))

    def test_a_changed_game_is_noticed(self):
        wall = GAME[0xA1][1]
        for name, reason, change in (
                ("no gold", "the installed game lacks Gold", {0xF: (b"KYWD", [], 0)}),
                ("other gold", "Gold is a WEAP in the installed game", {0xF: (b"WEAP", [], 0)}),
                ("no building", "lacks cell", {0x0165B6: (b"KYWD", [], 0)}),
                ("a wall that is a room", "lacks 0000A1", {0xA1: (b"CELL", wall, 0)}),
                ("a deleted wall", "lacks 0000A1", {0xA1: (b"REFR", wall, DELETED)}),
                ("a hidden wall", "lacks 0000A1", {0xA1: (b"REFR", wall, esp.DISABLED_FLAG)}),
                ("a wall that others ask for", "lacks 0000A1", {0xA1: (b"REFR", wall, LASTING)})):
            (self.data / "Skyrim.esm").write_bytes(game({**GAME, **change}))
            with self.subTest(name), self.assertRaisesRegex(ValueError, reason):
                branch_plugin.stock(self.data, SITE)


class ConditionPlanTests(unittest.TestCase):
    """Conditions look the same in every plan."""

    def setUp(self):
        stock = {name: None for name in BORROWED}
        self.builder = Builder(SITE, stock)
        self.builder.learn([{"name": "SIRain", "id": "B00"}])

    def test_names_become_forms(self):
        rain, gold, player = Form(0x01000B00), Form(0xF), Form(0x14)
        for given, expected in (
                (["GetGlobalValue", "SIRain", "==", 0], ("GetGlobalValue", rain, "==", 0)),
                (["GetCurrentTime", ">=", 8.5], ("GetCurrentTime", 0, ">=", 8.5)),
                (["GetItemCount", "Gold", "<", "SIRain", "Player"], ("GetItemCount", gold, "<", rain, None, player)),
                (["GetStageDone", "SIBranchQuest", 20, "!=", 1], ("GetStageDone", Form(0x01000800), "!=", 1, 20)),
                (["GetDead", "==", True, "VaultBox"], ("GetDead", 0, "==", 1, None, Form(0x01000900))),
                (["GetRelationshipRank", "Player", ">", 0], ("GetRelationshipRank", player, ">", 0)),
                (["GetInFaction", "00ABCD", "==", 1], ("GetInFaction", Form(0xABCD), "==", 1))):
            self.assertEqual(self.builder.conditions([given]), [esp.condition(*expected)])

    def test_one_of_several_in_a_list_is_enough(self):
        a, b, c = ["GetDead", "==", 0], ["GetCurrentTime", ">", 6], ["GetRandomPercent", "<", 50]
        joined = [esp.read_condition(payload)[-1] for _, payload in self.builder.conditions([a, [b, c, a], b])]
        self.assertEqual(joined, [False, True, True, False, False])
        self.assertEqual(self.builder.conditions([[a]]), self.builder.conditions([a]))

    def test_broken_conditions_are_refused(self):
        for given in ([], [[]], ["GetDead"], ["GetDead", "=="], ["==", 1], ["GetDead", "is", 1],
                      ["GetStageDone", "SIBranchQuest", 20, 30, "==", 1], ["GetDead", "==", 1, "VaultBox", "Player"],
                      ["GetInFaction", "Nobody", "==", 1], ["GetSunshine", "==", 1]):
            with self.subTest(given), self.assertRaises(ValueError):
                self.builder.conditions([given])


def top_group(path, kind):
    """One group of a large file as a small file of its own, for esp.load(), which keeps the order of the fields."""
    with path.open("rb") as stream, mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ) as data:
        def size():
            return struct.unpack_from("<4xI", data, at)[0]

        at = 0
        at = first = 24 + size()  # The header is a record, whose size leaves out its own first bytes
        while data[at + 8:at + 12] != kind:
            at += size()
        return data[:first] + data[at:at + size()]


@unittest.skipUnless(official_file(), "Skyrim SE is not installed")
class OfficialPackageTests(unittest.TestCase):
    SKYRIM = official_file() and official_file().with_name("Skyrim.esm")
    LACKING = {b"VMAD", b"QNAM", b"IDLA", b"SCHR"}  # Scripts, a quest and idle movements

    def test_templates_fit_the_installed_game(self):
        wanted = {f"Skyrim.esm:{base:08X}" for base, *_ in people.TEMPLATES.values()}
        known = {int(row.key[-8:], 16): row.fields for row in iter_records([self.SKYRIM], {b"PACK"})
                 if row.key in wanted}
        for name, (_, _, _, inputs) in people.TEMPLATES.items():
            values = {key: ["near_start"] if sort == "Location" else ["the_link"] for _, key, sort, _ in inputs
                      if sort in people.PLACES}
            fields = {}
            for tag, payload in people.package_fields(name, values):
                fields.setdefault(tag, []).append(payload)
            with self.subTest(name):
                people._check_template(fields, known)

    def rebuild(self, record, name):
        """A stock package as people.py writes it, next to the original with its values in the same order. A
        ValueError says that people.py lacks something that it uses."""
        sorts = {number: (key, sort) for number, key, sort, _ in people.TEMPLATES[name][3]}
        tags = [tag for tag, _ in record.fields]
        first, last = tags.index(b"ANAM"), tags.index(b"UNAM")
        order = [data[0] for tag, data in record.fields if tag == b"UNAM"]
        given = {number: record.fields[first + 2 * i:first + 2 * i + 2] for i, number in enumerate(order)}
        values = {}
        for number, (key, sort) in sorts.items():
            payload = given[number][1][1]
            if sort in ("Bool", "Int", "Float"):
                values[key], = struct.unpack({"Bool": "<B", "Int": "<i", "Float": "<f"}[sort], payload)
            elif sort != "ObjectList":
                how, form, radius = struct.unpack("<iIi", payload)
                ways = people.PLACES["Location" if sort == "Location" else "SingleRef"][1]
                way = {number: word for word, number in ways.items()}.get(how)
                values[key] = form if (sort, how) == ("TargetSelector", people.KIND_OF) else [
                    way, *([Form(form)] if form else []), *([radius] if radius else [])]
        flags, _, _, speed = struct.unpack_from("<IBBB", record.first(b"PKDT"))
        days, start, minute, minutes = struct.unpack("<3sbb3xi", record.first(b"PSDT"))
        gestures = any(any(data) for tag, data in record.fields if tag == b"INAM")
        if days != b"\xff\xff\0" or minute > 0 or minutes % 60 or gestures or b"CNAM" in tags[:tags.index(b"PKCU")]:
            raise ValueError("runs on certain days or not in full hours, or has gestures or a way to fight")
        made = people.package_fields(
            name, values, None if start < 0 else start, minutes // 60,
            [row for row in record.fields if row[0] in (b"CTDA", b"CIS2")],
            {number: word for word, number in people.SPEEDS.items()}[speed] if flags & people.OWN_SPEED else None,
            [flag for flag, bit in people.FLAGS.items() if flags & bit])
        return made, [*record.fields[1:first], *(row for number in sorts for row in given[number]),
                      *((b"UNAM", bytes([number])) for number in sorts), *record.fields[last + len(order):]]

    def test_stock_packages_come_out_the_same(self):
        """Every one that follows one of our templates and uses nothing that people.py lacks."""
        names, same = {base: name for name, (base, *_) in people.TEMPLATES.items()}, dict.fromkeys(people.TEMPLATES, 0)
        settled = set()  # Templates of which one also has the flags, the speed and the habits of ours

        def plain(rows):
            """Without a number that only the Creation Kit needs, and without scraps of text where nothing belongs."""
            return [(tag, data[:4] + data[8:] if tag == b"PSDT" else data) for tag, data in rows
                    if tag not in (b"PKDT", b"XNAM")]

        for record in esp.load(top_group(self.SKYRIM, b"PACK")).records:
            name = names.get(int.from_bytes((record.first(b"PKCU") or b"")[4:8], "little"))
            if name is None or record.flags & DELETED or {tag for tag, _ in record.fields} & self.LACKING:
                continue
            try:
                made, stock = self.rebuild(record, name)
            except ValueError:  # Around an alias, for example
                continue
            with self.subTest(str(record)):
                self.assertEqual(plain(made), plain(stock))
            same[name] += 1
            ours, theirs = (struct.unpack("<IBBBxHH", dict(rows)[b"PKDT"]) for rows in (made, stock))
            settled |= {name} if ours == theirs else set()
        self.assertGreater(min(same.values()), 30, same)
        self.assertEqual(settled, set(people.TEMPLATES))


if __name__ == "__main__":
    unittest.main()
