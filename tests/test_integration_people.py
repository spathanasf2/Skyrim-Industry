"""People and their packages, from an invented plan and an invented Skyrim.esm, so that the tests run anywhere."""

import json
import math
from pathlib import Path
import struct
from struct import pack
import tempfile
import unittest

from counter_plugin import _field as field, _z as z
from integration import branch_plugin, esp, people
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


def habit(name, start=-1, minutes=0, *rows, month=-1, weekday=-1, minute=-1, flags=0, base=0x016FAA, values=()):
    """A stock package. base is its template, and values are (number, sort, payload)."""
    given = [row for _, sort, data in values for row in (
        (b"ANAM", z(sort)), (b"PLDT" if sort == "Location" else b"CNAM", data))]
    return [(b"EDID", z(name)), (b"PKDT", pack("<IB7x", flags, 18)),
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


@unittest.skipUnless(official_file(), "Skyrim SE is not installed")
class OfficialPackageTests(unittest.TestCase):
    def test_templates_fit_the_installed_game(self):
        wanted = {f"Skyrim.esm:{base:08X}" for base, *_ in people.TEMPLATES.values()}
        path = official_file().with_name("Skyrim.esm")
        known = {int(row.key[-8:], 16): row.fields for row in iter_records([path], {b"PACK"}) if row.key in wanted}
        for name, (_, _, _, inputs) in people.TEMPLATES.items():
            values = {key: ["near_start"] if sort == "Location" else ["the_link"] for _, key, sort, _ in inputs
                      if sort in people.PLACES}
            fields = {}
            for tag, payload in people.package_fields(name, values):
                fields.setdefault(tag, []).append(payload)
            with self.subTest(name):
                people._check_template(fields, known)

    def test_stock_packages_come_out_the_same(self):
        """Those that follow one of our templates and use nothing that people.py lacks."""
        names, same = {base: name for name, (base, *_) in people.TEMPLATES.items()}, 0
        for record in esp.load(official_file().read_bytes()).records:
            if record.kind != b"PACK" or record.flags & DELETED:
                continue
            name = names.get(struct.unpack("<III", record.first(b"PKCU"))[1])
            extras = {tag for tag, _ in record.fields} & {b"VMAD", b"QNAM", b"IDLA"}
            if name is None or extras:
                continue
            sorts = {number: (key, sort) for number, key, sort, _ in people.TEMPLATES[name][3]}
            order = [payload[0] for tag, payload in record.fields if tag == b"UNAM"]
            given, values = [payload for tag, payload in record.fields if tag in (b"PLDT", b"PTDA", b"CNAM")], {}
            if order != list(sorts) or len(given) != len(order):
                continue
            for number, payload in zip(order, given):
                key, sort = sorts[number]
                if sort in people.PLACES:
                    how, form, radius = struct.unpack("<iIi", payload)
                    way = {way: word for word, way in people.PLACES[sort][1].items()}.get(how)
                    values[key] = [way, *([Form(form)] if form else []), radius]
                else:
                    values[key], = struct.unpack("<f" if sort == "Float" else "<B", payload)
            *_, start, minute, minutes = struct.unpack("<bbBbb3xi", record.first(b"PSDT"))
            if minute > 0:
                continue
            conditions = [row for row in record.fields if row[0] in (b"CTDA", b"CIS2")]
            try:
                made = people.package_fields(name, values, None if start < 0 else start, minutes // 60, conditions)
            except ValueError:  # Around an alias, for example
                continue
            settings = b"PKDT", b"XNAM"  # Habits of a person, and a number that only the Creation Kit needs
            with self.subTest(str(record)):
                self.assertEqual([row for row in made if row[0] not in settings],
                                 [row for row in record.fields[1:] if row[0] not in settings])
            same += 1
        self.assertGreater(same, 5)


if __name__ == "__main__":
    unittest.main()
