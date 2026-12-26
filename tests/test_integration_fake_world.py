"""People and conversations read back from a plugin's own bytes, with invented plans and an invented Skyrim.esm."""

from fractions import Fraction
import json
import math
from pathlib import Path
from struct import pack
import tempfile
from types import FunctionType, MethodType, ModuleType
import unittest
from unittest.mock import patch

from counter_plugin import _field as field, _z as z
from integration import esp, people, rehearse, talk
from integration.branch_plugin import NAME, Builder
from integration.fake_forms import Cell, FormList, Keyword, MiscObject, ObjectReference, Weapon, WICourierScript
from integration.fake_game import Shared
from integration.fake_people import CLASSES, REACH, SPEEDS, Actor, Faction
from integration.fake_talk import speak_to
from integration.pex import Property, Variable
from integration.vm import Fault, Instance, Machine, Thing, Thread
from records import DELETED, iter_records
from tests.test_integration_esp import needed, u32
from tests.test_integration_people import donor, habit
from tests.test_integration_vm import function, script
from tests.test_map_sources import group, plugin as master_file, record


LASTING = esp.PERSISTENT_FLAG
RACE, VOICE, ROUGH, CLASS, CLOTHES, GUILD, HOLD, TOOL = range(0x801, 0x809)
FACE, SMITH, BREAD, AXE, LOOT, MARK = 0x820, 0x826, 0x827, 0x828, 0x829, 0x82A
HILLS, OPEN, SQUARE, WALLS, STREETS, MILL, CAVE = 0x830, 0x831, 0x832, 0x840, 0x841, 0x842, 0x843
SACK, MILL_OUT, MILL_IN, GATE_OUT, GATE_IN, TREE, ANVIL, SMITHY, SECRET_IN, SECRET_OUT, WELL = range(0x850, 0x85B)
SLEEP, SPARE, LOITER, SUNDAY, MARCH, THIRD, NOWHERE, RAIN, WIND, YES, NO, STORY = range(0x860, 0x86C)
HABITS, BAKERY, COURIER = 0x906, 0xA02, 0x039F82


def one(kind, number, *fields, flags=0):
    return record(kind, number, b"".join(field(*row) for row in fields), flags)


def when(change, *fields):
    """These fields with other days in which the package runs: month, weekday and date."""
    return [(tag, pack("<bbB", *change) + data[3:] if tag == b"PSDT" else data) for tag, data in fields]


def thing(number, at=(0, 0, 0), *fields, kind=b"REFR", base=MARK, flags=LASTING):
    return one(kind, number, (b"NAME", u32(base)), *fields, (b"DATA", pack("<6f", *at, 0, 0, 1.5707964)), flags=flags)


def door(number, at, there, arrival, flags=LASTING):
    return thing(number, at, (b"XTEL", u32(there) + pack("<6f4x", *arrival, 0, 0, 0)), flags=flags)


def cell(number, *things, flags=0, fields=((b"DATA", b"\1\0"),)):
    """A cell and what stands in it for good."""
    return one(b"CELL", number, *fields, flags=flags) + group(u32(number), group(u32(number), b"".join(things), 8), 6)


def land(number, name, *cells, fields=()):
    return one(b"WRLD", number, (b"EDID", z(name)), (b"FULL", u32(8)), *fields, (b"DATA", b"\0")) + group(
        u32(number), b"".join(cells), 1)


OUTSIDE = dict(flags=LASTING, fields=((b"DATA", b"\2\0"), (b"XCLC", bytes(12))))


def skyrim(sleep=0, mark=0):
    """The bytes of a small Skyrim.esm. The mill lies outside the walls, and a well stands in a square of the map.
    sleep are the flags of a stock package, and mark those of what everything there is made of."""
    groups = {
        b"KYWD": one(b"KYWD", TOOL), b"FACT": one(b"FACT", GUILD) + one(b"FACT", HOLD),
        b"GLOB": one(b"GLOB", RAIN, (b"FNAM", b"s"), (b"FLTV", bytes(4))) + one(
            b"GLOB", WIND, (b"FNAM", b"s"), (b"FLTV", pack("<f", 3))) + one(
            b"GLOB", 0x38, (b"FNAM", b"f"), (b"FLTV", pack("<f", 23))),
        b"MISC": one(b"MISC", 0xF, (b"DATA", pack("<If", 1, 0))) + one(b"MISC", BREAD, (b"DATA", pack("<If", 3, .5))),
        b"WEAP": one(b"WEAP", AXE, (b"DATA", pack("<IfH", 25, 9, 7))), b"STAT": one(b"STAT", MARK, flags=mark),
        b"LVLI": one(b"LVLI", LOOT), b"VTYP": one(b"VTYP", VOICE) + one(b"VTYP", ROUGH),
        b"NPC_": one(b"NPC_", FACE, *donor("Miller", job=CLASS)) + one(
            b"NPC_", SMITH, (b"EDID", z("Smith")), (b"VMAD", pack("<hhHH4sBH", 5, 2, 1, 4, b"Town", 0, 0)),
            (b"ACBS", pack("<I4xH14x", 0x80, 1500)), (b"SNAM", u32(GUILD) + b"\3\0\0\0"),
            (b"VTCK", u32(ROUGH)), (b"CRIF", u32(HOLD)), (b"PKID", u32(SUNDAY)), (b"CNTO", u32(LOOT, 1))),
        b"INFO": one(b"INFO", YES) + one(b"INFO", NO), b"OTFT": one(b"OTFT", CLOTHES), b"CLAS": one(b"CLAS", CLASS),
        b"PACK": one(b"PACK", SLEEP, *habit("Sleep", 22, 8 * 60, values=[
            (0, "Location", pack("<iIi", 0, WELL, 50))]), flags=sleep)
        + one(b"PACK", SPARE, *habit("Spare", values=[(0, "Location", pack("<iIi", 0, TREE, 50))]))
        + one(b"PACK", SUNDAY, *when((-1, 0, 0), *habit("Sunday"))) + one(
            b"PACK", MARCH, *when((2, -1, 0), *habit("March"))) + one(
            b"PACK", THIRD, *when((-1, -1, 3), *habit("Third"))) + one(
            b"PACK", NOWHERE, *habit("Nowhere", values=[(0, "Location", pack("<iIi", 8, 0, 0))])) + one(
            b"PACK", LOITER, *habit(
                "Loiter", 12, 60, esp.condition("GetGlobalValue", esp.Form(RAIN), "==", 0),
                esp.condition("GetGlobalValue", esp.Form(WIND), "==", 3),
                minute=30, values=[(1, "Bool", b"\1"), (0, "Location", pack("<iIi", 3, 0, 900))]))
        + one(b"PACK", 0x016FAA, (b"PKDT", pack("<IB7x", 0, 19)), (b"PSDT", bytes(12)), (b"PKCU", u32(0, 0, 3))),
        b"FLST": one(b"FLST", HABITS, (b"LNAM", u32(LOITER)), (b"LNAM", u32(SPARE))),
        b"QUST": one(b"QUST", STORY, (b"DNAM", bytes(12))) + one(b"QUST", COURIER, (b"DNAM", bytes(12))),
        b"CELL": cell(MILL, thing(SACK, (300, 0, 0)), door(MILL_IN, (0, -10, 0), MILL_OUT, (5000, -90, 0)),
                      fields=((b"DATA", b"\x21\0"), (b"XOWN", u32(GUILD))))
        + cell(CAVE, door(SECRET_IN, (0, 0, 0), SECRET_OUT, (0, 0, 0))),
        b"WRLD": land(
            HILLS, "Hills", cell(
                OPEN, door(MILL_OUT, (5000, 0, 0), MILL_IN, (0, 50, 0)),
                door(GATE_OUT, (1000, 0, 0), GATE_IN, (900, 0, 0)),
                door(SECRET_OUT, (4000, 0, 0), SECRET_IN, (0, 0, 0), flags=LASTING | esp.DISABLED_FLAG),
                thing(TREE, (3000, 0, 0)), **OUTSIDE),
            cell(SQUARE, thing(WELL, (6000, 0, 0)), fields=((b"DATA", b"\0\0"),)))
        + land(WALLS, "Walls", cell(
            STREETS, door(GATE_IN, (1000, 0, 0), GATE_OUT, (1100, 0, 0)), thing(ANVIL, (0, 700, 0)),
            thing(SMITHY, (20, 700, 0), kind=b"ACHR", base=SMITH), **OUTSIDE), fields=((b"WNAM", u32(HILLS)),))}
    return master_file(*(group(label, body) for label, body in groups.items()))


CREW = {
    "globals": [{"name": "SIWork", "id": "A00", "value": 1}],
    "outfits": [{"name": "SIApron", "id": "A01", "items": ["000827"]}],
    "cells": [{"name": "Town", "cell": "000841", "world": "000840"}],
    "markers": [{"name": "Oven", "id": "A10", "form": "00082A", "cell": "Bakery", "at": [0, 1500, 0],
                 "persistent": True, "owner": "000806"},
                {"name": "Bench", "id": "A11", "form": "00082A", "cell": "Town", "at": [500, 0, 0], "heading": -90,
                 "persistent": True}],
    "packages": [
        {"name": "SIBake", "id": "A20", "template": "SandboxWorking", "start": 4, "hours": 8,
         "when": [["GetGlobalValue", "SIWork", "==", 1]], "values": {"place": ["near", "Oven", 0]}},
        {"name": "SIFetch", "id": "A21", "template": "Travel", "start": 12, "hours": 6, "speed": "fast walk",
         "values": {"place": ["near_link", 20, "000808"]}, "begin": "SICarry.Fragment_0", "end": "SICarry.Fragment_1"},
        {"name": "SIRest", "id": "A22", "template": "Sandbox", "values": {"place": ["near_start", 300]},
         "when": [["GetActorValue", 70, "==", 0], ["GetCrimeGold", "==", 0], ["GetDead", "==", 0]]},
        {"name": "SIWatch", "id": "A23", "template": "Patrol", "start": 0, "hours": 24,
         "values": {"from": ["the_link"]}}],
    "people": [
        {"name": "SIBaker", "id": "A30", "called": "Orla Crumb", "short": "Orla", "face": "000820", "job": "000804",
         "outfit": "SIApron", "crime": "000807", "factions": ["000806"],
         "packages": ["SIBake", "SIFetch", "SIRest"], "carries": [["000827", 2], ["000828", 1]],
         "scripts": {"SIHands": {"Money": "Gold", "Hold": "000807", "Tool": "000808", "Habits": "000906",
                                 "Places": ["Oven", "Bench"]}},
         "placed": {"name": "Orla", "id": "A40", "cell": "Bakery", "at": [0, 0, 0], "heading": 270,
                    "links": [["Bench"], ["000850", "000808"]]}},
        {"name": "SIPorter", "id": "A31", "called": "Tam", "face": "000820", "outfit": "SIApron",
         "crime": "000807", "factions": [], "packages": ["000860"], "fallback": "000906", "protected": False,
         "borrows": ["stats"],
         "placed": {"name": "Tam", "id": "A41", "cell": "Town", "at": [100, 0, 0], "heading": 0,
                    "links": [["000854"]]}},
        {"name": "SIGuard", "id": "A32", "called": "Una", "face": "000820", "job": "000804", "outfit": "SIApron",
         "crime": "000807", "factions": [], "packages": ["SIWatch"],
         "placed": {"name": "Una", "id": "A42", "cell": "Town", "at": [0, 0, 0], "heading": 0,
                    "links": [["Bench"]]}}]}
WORDS = {
    "globals": [{"name": "SILoaves", "id": "B10", "value": 6}],
    "lines": {"yes": f"{YES:06X}", "no": f"{NO:06X}"},
    "quests": [{
        "name": "SITalk", "id": "B20", "priority": 35, "keeper": "SIKeeper",
        "speakers": [{"name": "Orla", "placed": "Orla", "alias": 0, "voice": "SoftVoice"},
                     {"name": "Smith", "placed": "000857", "alias": 3}],
        "topics": [{"name": "SIHello", "id": "B30", "kind": "greeting", "answers": [
            {"id": "B50", "line": "yes", "who": ["Orla"], "hours": 2}]}],
        "branches": [
            {"name": "SIBread", "id": "B40", "topics": [
                {"name": "SIAskBread", "id": "B31", "says": "Do you have bread?", "priority": 70, "answers": [
                    {"id": "B51", "line": "no", "who": ["Smith"], "flags": ["goodbye"]},
                    {"id": "B52", "line": "yes", "says": "I hear you have <Global=SILoaves> loaves.",
                     "when": [["GetItemCount", "000827", ">=", 1, "Player"]], "then": ["SITakeAll"],
                     "end": "SIAnswer.Fragment_0"},
                    {"id": "B53", "words": [["None today.", 1]], "who": ["Orla"]}]},
                {"name": "SITakeAll", "id": "B32", "says": "All of them.", "answers": [
                    {"id": "B54", "line": "no", "flags": ["random"]}]}]},
            {"name": "SISecret", "id": "B41", "offer": "never", "topics": [
                {"name": "SIAskSecret", "id": "B33", "answers": [{"id": "B55", "line": "yes"}]}]}]}]}


def note(text):
    return f'callstatic Debug Notification ::NoneVar "{text}"'


HANDS = {"Money": "MiscObject", "Hold": "Faction", "Tool": "Keyword", "Habits": "FormList",
         "Places": "ObjectReference[]"}
SCRIPTS = {row.name: row for row in (
    script("SICarry", function("Function Fragment_0(Actor who)", note("sets out")),
           function("Function Fragment_1(Actor who)", note("arrives")), parent="Package"),
    script("SIAnswer", function("Function Fragment_0(ObjectReference who)", note("answered")), parent="TopicInfo"),
    script("SIKeeper", function("Function OnLoad()", note("near")), parent="ReferenceAlias"),
    script("SIErrand", function("Function Post()", """
               cast service ::Courier_var
               callmethod AddItemToContainer service ::NoneVar ::Letter_var 1""", "WICourierScript service"),
           function("Function Read()", "callmethod SetObjectiveDisplayed self ::NoneVar 5 true false"),
           fields=[Variable("::Courier_var", "Quest"), Variable("::Letter_var", "Book")],
           properties=[Property("Courier", "Quest", "::Courier_var"), Property("Letter", "Book", "::Letter_var")]),
    script("SINote", function("Function OnRead()", "callmethod Read ::Errand_var ::NoneVar"), parent="ObjectReference",
           fields=[Variable("::Errand_var", "SIErrand")], properties=[Property("Errand", "SIErrand", "::Errand_var")]),
    script("SIHands", function("Function OnLoad()", note("in sight")), parent="Actor",
           fields=[Variable(f"::{name}_var", kind) for name, kind in HANDS.items()],
           properties=[Property(name, kind, f"::{name}_var") for name, kind in HANDS.items()]))}


def errand(builder):
    """A letter that its quest sends by the stock courier. Whoever reads it finds a line in his journal."""
    plugin = builder.plugin
    letter = plugin.add(b"BOOK", 0xA70, "SILetter", needed(b"BOOK", (b"FULL", z("Letter"))), [
        esp.Script("SINote", {"Errand": plugin.own(0xA71)})])
    plugin.add(b"QUST", 0xA71, "SIErrand", [
        (b"DNAM", pack("<HBBII", esp.START, 0, 0, 0, 6)), (b"NEXT", b""),
        *((b"QOBJ", pack("<H", number)) for number in (5, 10))], [
        esp.Script("SIErrand", {"Courier": builder.raw(f"{COURIER:06X}"), "Letter": letter})])


class Hamlet(unittest.TestCase):
    """The bakery is a room of the plugin. One door leads to the streets of the stock town, and one into a cave."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "Skyrim.esm"
        self.path.write_bytes(skyrim())

    def plugin(self, change=lambda crew, words: None, lock=0xA50, also=lambda builder: None):
        """The finished plugin, after a change to copies of both plans. lock is the door that has one, and also adds
        something else. Its recordings are in self.sounds."""
        crew, words = json.loads(json.dumps([CREW, WORDS]))
        change(crew, words)
        found = {row.key[-6:]: row for row in iter_records([self.path], {b"NPC_", b"CELL", b"WRLD", b"ACHR"})}
        builder = Builder({"models": [], "inside": [], "outside": []}, found)
        builder.learn([{"name": "Bakery", "id": "A02"}])
        parts = people.People(builder, crew), talk.Talk(builder, words)
        room = builder.plugin.interior(BAKERY, "SIBakery", "Bakery")
        for part in parts:
            part.add()
        inside, outside = builder.plugin.own(0xA50), builder.plugin.own(0xA51)
        wood = builder.plugin.add(b"DOOR", 0xA03, "SIDoor", [(b"OBND", bytes(12)), (b"FNAM", b"\0")])
        for cell, number, at, there, arrival in (
                (room, 0xA50, (0, -500, 0), outside, (0, -90, 0)),
                (builder.raw("Town"), 0xA51, (0, 0, 0), inside, (0, -400, 0)),
                (room, 0xA52, (0, 2000, 0), builder.raw("000858"), (0, 0, 0))):
            builder.plugin.place(cell, number, wood, at, persistent=True, extra=[
                esp.teleport(there, arrival), *([esp.lock(25)] if number == lock else [])])
        builder.plugin.place(room, 0xA53, builder.raw("00082A"), (0, 0, 0), flags=esp.DISABLED_FLAG)
        also(builder)
        self.sounds = parts[1].recordings
        return builder.plugin.data()

    def world(self, change=lambda crew, words: None, mapped=True, known=True, lock=0xA50, also=lambda builder: None,
              **options):
        """The game of the plugin. mapped puts a walk map into the bakery."""
        contents = esp.load(self.plugin(change, lock, also))
        if mapped:
            room = next(row for row in contents.records if row.first(b"EDID") == z("SIBakery"))
            for part in self.inside(contents.groups, room.id):
                part.items.append(esp.Group(esp.TEMPORARY, room.id, [esp.Record(b"NAVM", 0x01000A60, [])]))
        made = rehearse.world({NAME: esp.dump(contents), **self.sounds}, SCRIPTS, self.path if known else None,
                              **options)
        self.game, self.forms = made.game, made.forms
        self.game.settle()
        return self.game

    def inside(self, groups, room):
        for part in groups:
            if isinstance(part, esp.Group):
                yield from [part] if (part.type, part.label) == (esp.CELL, room) else self.inside(part.items, room)

    def stock(self, number):
        return self.forms["skyrim.esm", number]


class ReadingTests(Hamlet):
    """Everything about people comes out of the file as it went in."""

    def test_a_person_has_what_the_records_say(self):
        game = self.world()
        orla = game.person("Orla")
        self.assertEqual((orla.name, orla.called, orla.level), ("ACHR 000A40", ("SIBaker", "Orla Crumb", "Orla"), 4))
        self.assertEqual((orla.cell.name, orla.position), ("SIBakery", (0.0, 0.0, 0.0)))
        self.assertAlmostEqual(orla.heading, 270, 3)
        bench = orla.links[None]
        self.assertEqual((bench.name, orla.links[self.stock(TOOL)]), ("REFR 000A11", self.stock(SACK)))
        self.assertAlmostEqual(bench.heading, 270, 3)  # Written as -90
        self.assertEqual([thing.owner for thing in (game.find("REFR 000A10"), bench)], [self.stock(GUILD), None])
        self.assertEqual([game.find(f"REFR 000A{n}").disabled for n in (10, 53)], [False, True])
        self.assertEqual(orla.items, {self.stock(BREAD): 2, self.stock(AXE): 1})
        self.assertEqual(orla.factions, {self.stock(GUILD): 0, self.stock(HOLD): 0})
        base = orla.base
        self.assertEqual((base.crime, base.voice, base.unique, base.protected, base.essential),
                         (self.stock(HOLD), self.stock(VOICE), True, True, False))
        tam = game.person("Tam")
        self.assertEqual((tam.base.protected, tam.level), (False, None))  # His skills come with the face
        self.assertEqual(game.audit()[self.stock(BREAD)], 2)

    def test_a_package_has_what_the_record_says(self):
        self.world()
        bake, fetch, rest = self.game.person("Orla").base.packages
        self.assertEqual((bake.start, bake.minutes, bake.place, bake.speed, bake.trip),
                         (240, 480, ("near", self.game.find("REFR 000A10"), 0), SPEEDS[0], False))
        self.assertEqual((fetch.place, fetch.speed, fetch.trip), (("near_link", self.stock(TOOL), 20), SPEEDS[3], True))
        self.assertEqual((rest.start, rest.place, rest.posture), (None, ("near_start", None, 300), (0, 0)))
        self.assertEqual([(ask.function, ask.what) for ask in rest.asks],
                         [("GetActorValue", 70), ("GetCrimeGold", None), ("GetDead", None)])
        ask, = bake.asks
        self.assertEqual((ask.function, ask.what, ask.compare(1, 1), ask.value, ask.of, ask.either),
                         ("GetGlobalValue", self.game.find("SIWork"), True, 1.0, None, False))
        self.assertEqual(self.game.find("SIWork").value, 1.0)
        watch = self.game.person("Una").current
        self.assertEqual((watch.start, watch.minutes, watch.place), (0, 24 * 60, ("the_link", None, 0)))

    def test_stock_forms_are_what_the_game_says(self):
        self.world()
        well, smith, streets = self.stock(WELL), self.stock(SMITHY), self.stock(STREETS)
        self.assertEqual((type(well), well.cell, well.position),
                         (ObjectReference, self.stock(OPEN), (6000.0, 0.0, 0.0)))
        self.assertEqual((type(smith), smith.cell, smith.base.called, smith.base.factions, smith.base.voice),
                         (Actor, streets, (), {self.stock(GUILD): 3}, self.stock(ROUGH)))
        self.assertEqual((smith.base.packages, smith.items, smith.scripts), ([], {}, {}))  # That is not looked up
        self.assertIsNone(smith.level)  # It grows with that of the player
        self.assertIs(self.game.person("stock 000826"), smith)
        self.assertEqual((streets.world.parent, streets.space()), (self.stock(HILLS), self.stock(HILLS)))
        bread, axe = self.stock(BREAD), self.stock(AXE)
        self.assertEqual((type(bread), bread.price, bread.weight, type(axe), axe.price, axe.weight),
                         (MiscObject, 3, 0.5, Weapon, 25, 9.0))
        self.assertEqual(self.game.gold.price, 1)
        self.assertNotIn(("skyrim.esm", SUNDAY), self.forms)
        self.assertEqual([self.stock(number).value for number in (RAIN, WIND)], [0, 3])
        self.assertEqual(self.game.game_hour.value, 8)  # Not the one in the file
        mill, bakery = self.stock(MILL), self.game.find("SIBakery")
        self.assertEqual([(room.public, room.owner) for room in (mill, bakery)],
                         [(True, self.stock(GUILD)), (False, None)])
        gate = self.game.person("Tam").links[None]  # A door whose other side nobody names
        self.assertEqual((gate, gate.locked, gate.leads_to), (self.stock(GATE_IN), False, None))

    def test_script_properties_say_what_a_stock_form_is(self):
        """So a rehearsal needs no Skyrim.esm as long as nobody goes to a stock place."""
        def stay(crew, words):
            crew["people"] = crew["people"][:1]
            crew["people"][0]["packages"] = ["SIBake", "SIRest"]
            crew["packages"][1]["values"]["place"] = ["in_cell", "000842"]
            words["quests"][0]["branches"].clear()

        for known in (True, False):
            self.world(stay, known=known)
            hands = self.game.person("Orla").scripts["sihands"]
            self.assertEqual([type(hands[name]) for name in ("Money", "Hold", "Tool", "Habits")],
                             [MiscObject, Faction, Keyword, FormList])
            self.assertIs(hands["Money"], self.game.gold)
            self.assertEqual(hands["Places"], [self.game.find(f"REFR 000A1{n}") for n in (0, 1)])
            self.assertIs(type(self.game.find("SIFetch").place[1]), Cell)
            self.assertIs(type(self.stock(SMITHY)), Actor if known else ObjectReference)

    def test_a_list_of_a_script_can_have_empty_places(self):
        def change(crew, words):
            crew["people"][0]["scripts"]["SIHands"]["Places"] = ["000000", "Oven", "000000", "Bench"]
        game = self.world(change)
        oven, bench = (game.find(f"REFR 000A1{n}") for n in (0, 1))
        self.assertEqual(game.person("Orla").scripts["sihands"]["Places"], [None, oven, None, bench])
        self.assertNotIn(("skyrim.esm", 0), self.forms)

    def test_markers_can_be_moved_and_other_statics_cannot(self):
        for flags in (0, rehearse.MARKER):
            self.path.write_bytes(skyrim(mark=flags))
            game = self.world(also=lambda builder: builder.plugin.place(
                builder.raw("Bakery"), 0xA54, builder.plugin.add(
                    b"STAT", 0xA04, "SIStone", needed(b"STAT", (b"OBND", bytes(12))), flags=flags), (0, 0, 0)))
            for name in ("REFR 000A10", "REFR 000A54"):  # Made of a stock form and of one of our own
                self.assertEqual(game.find(name).base.fixed, not flags)
        kinds = b"FURN", b"FLOR", b"TREE", b"SCOL", b"ACTI"  # The seat of a beggar has the flag and stays all the same
        self.assertEqual([rehearse._fixed(kind, rehearse.MARKER) for kind in kinds], [True, True, True, True, False])

    def test_a_letter_comes_by_courier_and_its_script_hears_that_somebody_reads_it(self):
        def alone(crew, words):
            words.clear()
            crew["packages"].clear()
            crew["people"].clear()

        for change in (lambda crew, words: None, alone):  # Skyrim.esm stays closed for the second one
            game = self.world(change, also=errand)
            quest, letter, copy = (game.find(name) for name in ("SIErrand", "SILetter", "SILetter in hand"))
            courier = self.stock(COURIER)
            self.assertEqual((type(courier), quest.objectives, letter.scripts), (WICourierScript, {5, 10}, {}))
            self.assertEqual((copy.base, copy.id >> 24), (letter, 0xFF))  # The game makes it when somebody opens it
            game.call(quest, "Post")
            self.assertEqual(courier.box.items, {letter: 1})
            courier.GiveItemsToPlayer(game)
            self.assertEqual((game.player.items, quest.goals), ({letter: 1}, {}))
            game.tell(copy, "OnRead")
            game.settle()
            self.assertEqual(quest.goals, {5: "shown"})

    def test_skyrim_esm_stays_closed_if_nobody_lives_or_speaks_in_the_plugins(self):
        plugin = esp.Plugin("One.esp")
        plugin.place(plugin.interior(0x800, "Room"), 0x801, plugin.ref("Skyrim.esm:0000082A"), (0, 0, 0))
        self.path.write_bytes(b"")
        self.assertEqual(len(rehearse.world({"One.esp": plugin.data()}, {}, self.path).game.living), 0)

    def test_a_place_of_the_stock_game_needs_its_file(self):
        with self.assertRaisesRegex(ValueError, "nobody here knows where stock 000850 .* Skyrim.esm knows it"):
            self.world(lambda crew, words: words.clear(), known=False)
            self.game.play(5)

    def test_a_property_that_the_script_lacks_is_an_error(self):
        def change(crew, words):
            crew["people"][0]["scripts"]["SIHands"]["Purse"] = "Gold"
        with self.assertRaisesRegex(ValueError, "SIHands has no .*Purse"):
            self.world(change)

    def test_what_a_leveled_list_gives_is_left_to_chance(self):
        def change(crew, words):
            crew["people"][0]["carries"] = [["000829", 1]]
        with self.assertRaisesRegex(ValueError, "what SIBaker .* gets out of stock 000829 .* is left to chance"):
            self.world(change)

    def test_a_door_and_its_partner_have_one_lock(self):
        for lock in (None, 0xA51, 0xA50):
            self.world(lock=lock)
            doors = [self.game.find(f"REFR 000A5{n}") for n in (0, 1)]
            self.assertEqual([row.locked for row in doors], [bool(lock)] * 2)
        doors[1].Lock(self.game, False)
        self.assertEqual([row.locked for row in doors], [False, False])
        doors[0].Lock(self.game)
        self.assertEqual([row.locked for row in doors], [True, True])
        self.game.player.arrive(self.game, doors[0].cell, (0.0, 0.0, 0.0))
        self.assertTrue(doors[0].Activate(self.game, self.game.player))  # Out goes everybody
        self.assertEqual((self.game.player.cell.name, self.game.player.position), ("stock 000841", (0.0, -90.0, 0.0)))
        with self.assertRaisesRegex(ValueError, "what activating REFR 000A51 .* does is not simulated"):
            doors[1].Activate(self.game, self.game.player)

    def test_a_deleted_stock_form_is_as_if_it_were_not_there(self):
        for flags, left in ((0, {SLEEP, SPARE}), (DELETED, {SPARE})):
            path = self.path.with_name(f"{flags}.esm")
            path.write_bytes(skyrim(flags))
            found, _, _ = rehearse.stock(path, {SLEEP, SPARE})
            self.assertEqual({row.id for row in found.records} & {SLEEP, SPARE}, left)

    def test_skyrim_esm_is_read_once_for_the_same_plugin(self):
        with patch.object(rehearse, "iter_records", wraps=rehearse.iter_records) as read:
            doors = [self.world().doors.behind for _ in range(3)]
        self.assertEqual((read.call_count, doors[1:]), (1, doors[:1] * 2))

    def test_a_link_to_a_form_that_the_plugin_lacks_is_an_error(self):
        plugin = esp.load(self.plugin())
        for row in plugin.records:
            row.fields = [(tag, u32(0x01000BFF) if tag == b"TCLT" else data) for tag, data in row.fields]
        with self.assertRaisesRegex(ValueError, "skyrimindustry.esp has no form 000BFF"):
            rehearse.world({NAME: esp.dump(plugin)}, SCRIPTS, self.path)

    def test_two_plugins_can_use_the_same_number(self):
        first, second = (esp.Plugin(name) for name in ("One.esp", "Two.esp"))
        for plugin in (first, second):
            room = plugin.interior(0x800, "Room" + plugin.name[:3])
            plugin.place(room, 0x801, plugin.ref("Skyrim.esm:0000082A"), (0, 0, 0))
        game = rehearse.world({plugin.name: plugin.data() for plugin in (first, second)}, {}).game
        self.assertIsNot(game.find("REFR 000801"), game.find("REFR 000801 of two.esp"))


class DayTests(Hamlet):
    """The people of the plan live as it says."""

    def day(self, name):
        """{hour: package} of the next 24 hours."""
        person, found = self.game.person(name), {}
        for _ in range(24):
            self.game.play(1)
            found[int(self.game.game_hour.value) % 24] = person.current.name
        return found

    def test_a_planned_day(self):
        self.world()
        self.assertEqual(self.day("Orla"), {hour: "SIBake" if 4 <= hour < 12 else "SIFetch" if 12 <= hour < 18
                                            else "SIRest" for hour in range(24)})
        self.game.find("SIWork").value = 0.0
        self.assertEqual(self.day("Orla")[9], "SIRest")

    def test_stock_packages_and_a_list_for_all_other_times(self):
        """Half past twelve is in the first package of the list. The night has a package of its own."""
        self.world()
        self.assertEqual(self.day("Tam"), {hour: "stock 000860" if hour >= 22 or hour < 6 else "stock 000862"
                                           if hour == 13 else "stock 000861" for hour in range(24)})
        self.game.play(2)
        self.stock(RAIN).value = 1.0
        self.assertEqual(self.day("Tam")[13], "stock 000861")

    def test_the_way_leads_through_own_and_stock_doors(self):
        self.world()
        orla, cells = self.game.person("Orla"), []
        self.game.play_until(lambda: orla.current.name == "SIFetch")
        self.assertEqual(self.game.notices, ["sets out"])
        while orla.way:
            cells += [orla.cell.name] if orla.cell.name not in cells else []
            self.game.play(Fraction(1, 360))
        self.assertEqual(cells, ["SIBakery", "stock 000841", "stock 000831", "stock 000842"])
        self.assertIs(orla.cell, self.stock(MILL))
        self.assertAlmostEqual(math.dist(orla.position, self.stock(SACK).position), REACH)
        self.assertEqual(self.game.notices, ["sets out", "arrives"])

    def test_without_a_walk_map_of_its_own_nobody_leaves_the_bakery(self):
        """As in Skyrim: the right package runs, and the baker stands behind her counter."""
        self.world(mapped=False)
        orla = self.game.person("Orla")
        for hour, expected in self.day("Orla").items():
            self.assertEqual(expected, "SIBake" if 4 <= hour < 12 else "SIFetch" if 12 <= hour < 18 else "SIRest")
        self.assertEqual((orla.cell.name, orla.position), ("SIBakery", (0.0, 0.0, 0.0)))
        self.assertTrue(self.stock(MILL).mapped)

    def test_a_door_that_is_hidden_at_first_is_not_used(self):
        self.world()
        self.assertEqual(self.game.doors.rooms(CAVE, MILL), [CAVE, OPEN, MILL])
        bakery = self.game.find("SIBakery").id
        self.assertEqual(self.game.doors.rooms(OPEN, CAVE), [OPEN, STREETS, bakery, CAVE])  # The long way round
        self.world(mapped=False)
        self.assertIsNone(self.game.doors.rooms(OPEN, CAVE))  # Nobody gets through a room without a walk map

    def test_what_nobody_here_can_follow_is_an_error_as_soon_as_somebody_might(self):
        for number, reason in ((SUNDAY, "runs on certain days only"), (MARCH, "runs on certain days only"),
                               (THIRD, "runs on certain days only"), (NOWHERE, "leads to a place of the sort 8")):
            def change(crew, words):
                crew["people"][1]["packages"] = [f"{number:06X}"]
            with self.assertRaisesRegex(ValueError, f"stock {number:06X} .* {reason}"):
                self.world(change)

    def test_a_quest_of_the_stock_game_can_be_at_any_stage(self):
        def change(crew, words):
            crew["packages"][0]["when"] = [["GetStageDone", "00086B", 20, "==", 1]]
        with self.assertRaisesRegex(ValueError, "nobody here knows how far the player has come in stock 00086B"):
            self.world(change)
        story = None

        def told(crew, words):
            change(crew, words)
            crew["people"][0]["packages"] = ["SIRest"]
        self.world(told)
        orla, bake, story = self.game.person("Orla"), self.game.find("SIBake"), self.stock(STORY)
        orla.base.packages.insert(0, bake)
        story.running, story.done = True, {20}
        self.assertEqual(self.day("Orla")[9], "SIBake")

    def test_scripts_on_people_and_on_their_aliases_hear_the_player_come(self):
        self.world()
        self.game.player.arrive(self.game, self.game.person("Orla").cell, (0.0, 0.0, 0.0))
        self.game.play(Fraction(1, 60))
        self.assertEqual(sorted(self.game.notices), ["in sight", "near"])
        self.game.notices.clear()
        self.game.player.arrive(self.game, self.stock(STREETS), (0.0, 0.0, 0.0))  # The smith has an alias only
        self.game.play(Fraction(1, 60))
        self.assertEqual(self.game.notices, ["near"])

    def test_options_reach_the_game(self):
        class Bell(Keyword):
            """An engine type that only this test knows."""

        self.world(unseen=0, frame=Fraction(1, 50), classes=(*CLASSES, Bell))
        self.assertEqual((self.game.unseen, self.game.frame, self.game.kinds["bell"]), (0, Fraction(1, 50), Bell))


class WordTests(Hamlet):
    """Conversations of a plan."""

    def talk(self, name):
        person = self.game.person(name)
        self.game.player.arrive(self.game, person.cell, person.position)
        return speak_to(self.game, person)

    def test_people_say_what_the_plan_gives_them(self):
        self.world()
        talk = self.talk("Orla")
        self.assertEqual((talk.said[0].line, talk.said[0].hours), (YES, 5461 * 24 / 65535))
        self.assertEqual(list(talk.offers), ["Do you have bread?"])
        said, = talk.say("Do you have bread?")
        self.assertEqual((said.name, said.words, said.line), ("INFO 000B53", ["None today."], None))
        self.game.player.AddItem(self.game, self.stock(BREAD), 1)
        talk.leave()
        talk = self.talk("Orla")
        self.assertEqual((talk.said, list(talk.offers)), ([None], ["I hear you have 6 loaves."]))
        self.assertEqual([answer.line for answer in talk.say("I hear you have 6 loaves.")], [YES])
        self.assertEqual((self.game.notices[-1], list(talk.offers)), ("answered", ["All of them."]))
        self.assertEqual(talk.say("All of them.")[0].flags, {"random"})

    def test_words_of_our_own_last_as_long_as_their_recordings(self):
        self.world()
        answer = self.game.find("INFO 000B53")
        self.assertEqual((answer.recorded, answer.lasts()), ({1: 1}, Fraction(3, 2)))

    def test_a_stock_person_answers_for_himself(self):
        self.world()
        talk = self.talk("stock 000826")
        self.assertEqual((talk.said, list(talk.offers)), ([None], ["Do you have bread?"]))
        self.assertEqual(talk.say("Do you have bread?")[0].line, NO)
        self.assertIsNone(self.game.talk)

    def test_quests_and_topics_have_what_the_records_say(self):
        game = self.world()
        quest, topic, secret = (game.find(name) for name in ("SITalk", "SIAskBread", "SIAskSecret"))
        self.assertEqual((quest.priority, quest.figures, quest.aliases[3].reference),
                         (35, {game.find("SILoaves"): 6.0}, self.stock(SMITHY)))
        self.assertEqual([ask.either for ask in quest.asks], [True, False])
        self.assertEqual((topic.quest, topic.kind, topic.offer, topic.priority), (quest, "subject", "list", 70.0))
        self.assertEqual((secret.offer, game.find("SITakeAll").offer, game.find("SIHello").kind),
                         ("never", None, "greeting"))
        self.assertEqual(game.find("INFO 000B52").calls, {esp.END: ("SIAnswer", "Fragment_0")})

    def test_conditions_of_aliases_are_not_those_of_the_quest(self):
        plugin = esp.load(self.plugin())
        quest = next(row for row in plugin.records if row.kind == b"QUST")
        quest.fields.append(esp.condition("GetDead", value=1))
        game = rehearse.world({NAME: esp.dump(plugin)}, SCRIPTS, self.path).game
        self.assertEqual([ask.function for ask in game.find("SITalk").asks], ["GetIsID", "GetIsID"])

    def test_conditions_can_ask_for_an_alias(self):
        def change(crew, words):
            words["quests"][0]["branches"][0]["topics"][0]["answers"][0].update(
                when=[["GetIsAliasRef", 3, "==", 1]], who=["Orla", "Smith"])
        self.world(change)
        self.assertEqual(self.talk("Orla").say("Do you have bread?")[0].line, None)
        self.game.talk.leave()
        self.assertEqual(self.talk("stock 000826").say("Do you have bread?")[0].line, NO)

        def nobody(crew, words):
            change(crew, words)
            words["quests"][0]["branches"][0]["topics"][0]["answers"][0]["when"][0][1] = 1
        with self.assertRaisesRegex(ValueError, "INFO 000B51 .* asks about alias 1, which SITalk .* does not have"):
            self.world(nobody)

    def test_somebody_asked_who_is_not_known_is_an_error(self):
        plugin = esp.load(self.plugin())
        row = next(row for row in plugin.records if row.id == 0x01000B52)
        row.fields = [(tag, data[:20] + u32(1) + data[24:] if tag == b"CTDA" else data) for tag, data in row.fields]
        with self.assertRaisesRegex(ValueError, "INFO 000B52 .* asks about somebody who is not known here"):
            rehearse.world({NAME: esp.dump(plugin)}, SCRIPTS, self.path)

    def test_a_script_that_is_missing_is_noticed(self):
        with self.assertRaisesRegex(ValueError, "there is no script SIAnswer"):
            rehearse.world({NAME: self.plugin()}, {name: row for name, row in SCRIPTS.items()
                                                           if name != "SIAnswer"}, self.path)


def reached(start):
    """Everything that a game holds, by its id. This follows functions too, which a save does not copy."""
    found, todo = {}, [start]
    while todo:
        item = todo.pop()
        if id(item) in found or isinstance(item, (str, bytes, int, float, Fraction, type, ModuleType, Shared)):
            continue
        found[id(item)] = item
        if isinstance(item, dict):
            todo += [*item, *item.values()]
        elif isinstance(item, (list, tuple, set)):
            todo += item
        elif isinstance(item, FunctionType):
            todo += [*(cell.cell_contents for cell in item.__closure__ or ()), *(item.__defaults__ or ())]
        elif isinstance(item, MethodType):
            todo += [item.__self__, item.__func__]
        todo += getattr(item, "__dict__", {}).values()
    return found


class DisturbedTests(Hamlet):
    """A save in the middle of everything goes on from there."""

    def test_a_save_has_nothing_in_common_with_its_game(self):
        """A function that the game keeps, such as a lambda, would lead back to the old one after loading."""
        def common(game):
            old, new = reached(game), reached(game.save())
            return {type(old[key]).__name__ for key in old.keys() & new.keys() if isinstance(
                old[key], (Thing, Machine, Thread, Instance))}

        game = self.world(also=errand, frame=Fraction(1, 50))
        orla, quest = game.person("Orla"), game.find("SIErrand")
        game.call(quest, "Post")
        self.stock(COURIER).GiveItemsToPlayer(game)
        game.player.arrive(game, orla.cell, orla.position)
        speak_to(game, orla).pick("Do you have bread?")
        quest.RegisterForSingleUpdate(game, 5)
        game.call(quest, "Read")
        game.step(game.start(quest, "Read"))  # And once more, but not to its end
        self.assertTrue(game.threads and game.timers and game.talk and quest.goals)
        self.assertEqual(common(game), set())
        orla.watches = lambda: game.player.cell is orla.cell
        self.assertLessEqual({"FakeGame", "Actor"}, common(game))

    def test_the_whole_hamlet_goes_on_in_a_loaded_save(self):
        self.world()
        self.game.play(4.1)
        twin = self.game.load()
        for game in (self.game, twin):
            game.play(30)
        places = [[(person.name, person.current and person.current.name, person.cell.name, person.position)
                   for person in game.living] for game in (self.game, twin)]
        self.assertEqual(places[0], places[1])
        self.assertEqual(len(places[0]), 4)
        self.assertIs(twin.doors, self.game.doors)
        twin.rob(twin.person("Orla"), twin.find("stock 000827"))
        self.assertEqual([game.person("Orla").items.get(game.find("stock 000827")) for game in (self.game, twin)],
                         [2, None])

    def test_a_fault_names_the_function(self):
        broken = script("SICarry", function("Function Fragment_0(Actor who)", """
            assign nobody none
            callmethod GetActorBase nobody base""", "Actor nobody, ActorBase base"),
                        function("Function Fragment_1(Actor who)"), parent="Package")
        made = rehearse.world({NAME: self.plugin()}, {**SCRIPTS, "SICarry": broken}, self.path)
        with self.assertRaisesRegex(Fault, "SICarry.Fragment_0 .* GetActorBase is used on None"):
            made.game.play(5)


if __name__ == "__main__":
    unittest.main()
