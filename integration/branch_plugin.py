"""Build SkyrimIndustry.esp: the town's boxes, books and pages, the smithy, and the rooms in which the bank began.

Every form has a fixed number, because saves refer to forms by number. Give a new form a
new number and never use an old one again. The building is copied from the installed game
at build time by the numbers in site.json, so the project itself holds no game data.

assembly.py adds the bank's house, the mine, the people and everything else, and checks the finished mod. build() makes
only what is in this file. Tests use it for a small town that needs no installed game.
"""

import argparse
from dataclasses import replace
from functools import lru_cache
from inspect import signature
import json
from pathlib import Path
import re
import struct
import zipfile

from integration import navmesh, signpaint, texts
from integration.build_counter import installed_game
from integration.compile import SOURCES, build_scripts
from integration.esp import (BEGIN, CHANGE, COMPARE, END, MAP_MARKER, PERSISTENT_FLAG, PLAYER, Alias, AliasOf,
                             Attachment, Form, Fragments, Plugin, Script, bounds, check, condition, lamp, lock, model,
                             numbers, on_compass, owner, pictures, portal, read_scripts, teleport, text, write_scripts)
from records import DELETED, iter_records, profile


NAME, MASTER = "SkyrimIndustry.esp", "Skyrim.esm"
HEAVY_COIN, COIN_WEIGHT = "SIHeavyCoin.esp", 0.01  # An optional plugin that nothing else needs
SITE = Path(__file__).with_name("site.json")
SCRIPTS = (  # Of the finished mod
    "SIBranch", "SIPlayer", "SITeller", "SINotice", "SIForgeBook", "SIShelf", "SIGate", "SISheet",
    "SICrew", "SIPlace", "SIStory", "SILetter", "SITalk", "SIAnswer", "SISpeaker",
    "SIWatch", "SIOwned", "SIPurse", "SIShops", "SIShopkeeper", "SIHouse", "SIKept", "SIOldOwner",
    "SIFabric", "SIFabricClock", "SIFabricPlayer", "SIStreet", "SIPart", "SIWares", "SIWaresKeeper", "SIRooms",
    "SIUsher", "SIPockets", "SIGuest", "SIPayday", "SIPayBag", "SIPayline", "SIPayer", "SICoinBag",
    "SILodging", "SILodgingPlayer", "SILodgingAnswer", "SIHeap", "SIHeapPlayer", "SIHeapMark", "SIGold")
TEXTS = {name: (body, buttons) for name, (_, body, buttons) in texts.PAGES.items()}

IDS = {
    "SIBranchQuest": 0x800, "SIBankers": 0x801,
    # Objects
    "SIStrongbox": 0x810, "SISmithStock": 0x811, "SIDesk": 0x812, "SIAccountBook": 0x813, "SIOrderBook": 0x814,
    "SINoticeSheet": 0x815, "SICashBox": 0x816, "SINoticeBoard": 0x817, "SIHoursSheet": 0x886,
    "SIMovedSheet": 0x1602,
    # Texts
    **{name: number for name, (number, *_) in texts.PAGES.items()},
    # Cells, the one reference that is not in site.json, and where people can walk in the bank
    "SIWhiterunBranch": 0x830, "SIBackOffice": 0x831, "Desk": 0x832, "WalkMap": 0x833}
COPIED = 0xA00000  # A copied reference keeps its own number, moved up by this. Numbers in site.json stay below

# What the plugin borrows from the game, with the kind of record that it has to be.
BORROWED = {
    "Gold": (0x00000F, b"MISC"), "Iron": (0x05ACE4, b"MISC"), "Sword": (0x012EB7, b"WEAP"),
    "Smiths": (0x093B22, b"FACT"), "NeverResets": (0x0F90B1, b"ECZN"),
    "BoxOpens": (0x0E3CB8, b"SNDR"), "BoxCloses": (0x0E3CB9, b"SNDR"), "BookOpens": (0x07EA3A, b"SNDR"),
    "NoteOpens": (0x0C7A55, b"SNDR"), "Whiterun": (0x01A26F, b"WRLD"), "Streets": (0x01A270, b"CELL")}

NO_RESPAWN, STARTS_DISABLED = 0x40000000, 0x800
SOUNDS = 1  # A container whose mesh moves is silent without this flag. The next bit would refill it
CAN_OWN = 0x8000  # As in every faction that owns something in the stock game
INTERIOR, PUBLIC, SHOWS_SKY = 0x01, 0x20, 0x80  # As in Breezehome. Nobody is a trespasser here
# Copied from the stock building: light, water level, music, colours, weather and echo
CELL_FIELDS = (b"XCLL", b"LTMP", b"XCLW", b"XCMO", b"XCIM", b"XCCM", b"XCAS")
LIGHT_FIELDS = {b"XRDS": 4, b"XLIG": 20, b"XEMI": 4}  # With their size. Older records leave out four empty bytes

# What a script property of each plain type holds. The game drops any other value, even a whole number for a Float
VALUES = {"int": int, "float": float, "bool": bool, "string": str}
# The kinds of record that a property of each other type can hold. What is missing here has to be a script of ours
HOLDS = {name.lower(): tuple(kind.encode() for kind in kinds.split("|")) for name, kinds in (row.split("=") for row in (
    "Message=MESG MiscObject=MISC Weapon=WEAP Armor=ARMO Ammo=AMMO Book=BOOK Key=KEYM Potion=ALCH Ingredient=INGR "
    "LeveledItem=LVLI Container=CONT Activator=ACTI Door=DOOR Light=LIGH Static=STAT Faction=FACT Quest=QUST Cell=CELL "
    "Location=LCTN GlobalVariable=GLOB FormList=FLST Keyword=KYWD Outfit=OTFT Perk=PERK Spell=SPEL ActorBase=NPC_ "
    "Package=PACK Topic=DIAL TopicInfo=INFO ObjectReference=REFR|ACHR Actor=ACHR LocationRefType=LCRT WorldSpace=WRLD "
    "Idle=IDLE").split())}
# What a script has to extend, by the kind of record that it is on, and what the game hands to its functions there
EXTENDS = {b"QUST": ("quest",), b"INFO": ("topicinfo",), b"PACK": ("package",), b"NPC_": ("actor", "objectreference"),
           b"ACHR": ("actor", "objectreference")}
CALLED = {b"QUST": [], b"INFO": ["objectreference"], b"PACK": ["actor"]}

# Model and bounding box. Notes are loose objects that fall down, so both notices are boards that stand still
STRONGBOX = r"Clutter\Common\StrongBox01.nif", (-15, -10, 0), (15, 10, 21)
CRATE = r"Clutter\Common\CrateSmall01.nif", (-26, -38, -25), (26, 40, 25)
LEDGER = r"Clutter\Quest\TGRBusinessLedger.nif", (-31, -20, -3), (31, 20, 3)
PLANKS = r"Dungeons\Mines\Clutter\MineWoodplanks03.nif", (-4, -62, -37), (4, 67, 36)
BOARD = r"Furniture\Noble\NobleChestBack.nif", (-56, 6, 63), (56, 15, 156)
LAMP = (-38, -40, -74), (38, 40, 48)
# The last field of what site.json calls a model: a thing that stands still, a door, or one that can swing
ENDS = {b"STAT": (b"DNAM", numbers("fII", 90, 0, 0)), b"DOOR": (b"FNAM", bytes(1)), b"MSTT": (b"DATA", bytes(1))}
# What a row can say about a model, by its kind, and about something that it puts somewhere
MADE = {"TXST": "name id kind colour relief rim back", "LIGH": "name id kind radius colour fade"}
THING = "name id kind title mesh low high picture pictures opens closes"
PUT = ("name id form at turn scale persistent disabled follows until owner lock key leads_to arrive daylight radius "
       "fade marker kept shuts")
MARK = "000034"  # A mark that nobody sees, with a direction


def borrowed(plugin, name):
    return plugin.ref(f"{MASTER}:{BORROWED[name][0]:08X}")


class Builder:
    """Puts the mod together from site.json and the records that stock() has read, looked up by name.

    A name means an own form, a borrowed form, or a model or reference of site.json. All have
    fixed numbers, so anything can point at anything, whatever is built first. The other modules
    bring further plans, whose names join these. Nothing in here may need one of them.
    """

    def __init__(self, site, stock):
        self.site, self.stock, self.plan = site, stock, {}
        self.portals = {}  # Door: the walk map before it and the triangle there
        self.maps, self.kept = [], []  # What the list of all walk maps says of ours, and the marks made by keep()
        self.learn([*site["models"], *site["inside"], *site["outside"]])
        for name, row in self.plan.items():
            back = self.plan.get(row.get("leads_to"), {}).get("leads_to", name)  # Other plans have doors too
            if back != name and "until" not in row:
                raise ValueError(f"{row['leads_to']} does not lead back to {name}")
        self.plugin = Plugin(NAME, (MASTER,), "Skyrim Industry",
                             "A bank branch, a mine and a smith in Whiterun share one supply of coin.", version=1.7)

    def learn(self, rows):
        """Make the names in these rows known to every plan. id is a number in our plugin, cell one in Skyrim.esm."""
        names = [*IDS, *BORROWED, *self.plan, *(row["name"] for row in rows)]
        if len(set(names)) != len(names):
            raise ValueError(f"used twice: {sorted(name for name in set(names) if names.count(name) > 1)}")
        self.plan.update((row["name"], row) for row in rows)

    def raw(self, name):
        """The form behind a name, or behind six digits, which stand for one in Skyrim.esm."""
        if name in self.plan:
            row = self.plan[name]
            if not {"id", "cell"} & row.keys():
                raise ValueError(f"{name} has no id")
            return self.plugin.own(int(row["id"], 16)) if "id" in row else self.raw(row["cell"])
        if name in IDS:
            return self.plugin.own(IDS[name])
        if name in BORROWED:
            return borrowed(self.plugin, name)
        if name == "Player":
            return self.plugin.ref(PLAYER)
        if not re.fullmatch("[0-9A-F]{6}", name):
            raise ValueError(f"nothing is called {name}")
        return self.plugin.ref(f"{MASTER}:00{name}")

    def link(self, tag, name):
        return tag, numbers("I", self.raw(name))

    def script(self, script, **properties):
        """An attachment whose properties are given by name, by a list of names or as numbers."""
        def value(item):
            if isinstance(item, list):
                return [value(one) for one in item]
            return self.raw(item) if isinstance(item, str) else item
        return Script(script, {key: value(item) for key, item in properties.items()})

    # What the plans of the other modules have in common

    def each(self, rows, make, **more):
        """Call make for every row of a plan, with the row's keys as arguments. An unknown key is refused."""
        for row in rows:
            if not isinstance(row, dict):
                raise ValueError(f"expected a list of rows with keys, not {row!r}")
            row = {key: value for key, value in row.items() if key != "_"}  # A remark
            label = row.get("name", row.get("id"))
            try:
                signature(make).bind(**row, **more)
            except TypeError as error:
                raise ValueError(f"{label or 'the plan'}: {error}") from error
            try:
                make(**row, **more)
            except (ValueError, TypeError, AttributeError) as error:  # The last two for a value of the wrong sort
                raise ValueError(f"{label}: {error}" if label else str(error)) from error

    def figure(self, name, id, value=0, kind="s"):
        """A global, which a script sets and conditions ask for. s and l are whole numbers, f is a fraction."""
        if kind not in ("s", "l", "f"):
            raise ValueError(f"{name} is a whole number (s, l) or a fraction (f), not {kind}")
        if kind != "f" and value != int(value):
            raise ValueError(f"{name} is a whole number and cannot be {value}")
        self.plugin.add(b"GLOB", int(id, 16), name, [(b"FNAM", kind.encode()), (b"FLTV", numbers("f", value))])

    def conditions(self, rows):
        """The conditions of a plan. All have to hold. Of several in a list of their own, one is enough.

        Each is [function, what it asks for, comparison, value, who is asked], for example
        ["GetItemCount", "Gold", ">=", 100, "Player"]. Leave out the second for a function that needs nothing, and
        the last for the person who speaks or acts. GetStageDone needs the number of a stage after its quest. A name
        in place of the value is that of a global.
        """
        def one(row, either):
            at = next((i for i, item in enumerate(row) if item in tuple(COMPARE)), 0)
            if not 1 <= at <= 3 or not 2 <= len(row) - at <= 3:
                raise ValueError(f"expected [function, what, comparison, value, who], not {row}")
            what, (value, *who) = ([self.raw(item) if isinstance(item, str) else item for item in part]
                                   for part in (row[1:at], row[at + 1:]))
            first, second = (*what, *(0, None)[len(what):])
            return condition(row[0], first, row[at], value, second, *who, either=either)

        groups = [row if row and isinstance(row[0], list) else [row] for row in rows]
        return [one(row, i < len(group)) for group in groups for i, row in enumerate(group, 1)]

    def attach(self, scripts, begin=None, end=None, change=None):
        """Scripts as a plan gives them, {script: {property: name}}, for Plugin.add() and Plugin.answer().

        begin, end and change are functions that the game calls at that moment, each as "Script.Fragment_0". All
        such functions in the stock game are called Fragment and a number, and nobody has tried another name. Their
        script needs an entry in scripts only if it has properties.
        """
        calls = {bit: call.split(".") for bit, call in ((BEGIN, begin), (END, end), (CHANGE, change)) if call}
        names = {name for name, *_ in calls.values()}
        if len(names) > 1 or not all(re.fullmatch(r"\w+\.Fragment_\d+", ".".join(call)) for call in calls.values()):
            raise ValueError(f"expected functions of one script as Script.Fragment_0, not {begin}, {end}, {change}")
        scripts = {**dict.fromkeys(names, {}), **dict(scripts)}
        fragments = Fragments(*names, sum(calls), [((1,), *call) for call in calls.values()]) if calls else None
        return dict(scripts=[self.script(name, **given) for name, given in scripts.items()], fragments=fragments)

    # Objects

    def box(self, name, title, *shape, scripts=()):
        """A container that starts empty. It has no list of contents, so nothing refills it."""
        self.plugin.add(b"CONT", IDS[name], name, [
            *looks(title, *shape), (b"DATA", numbers("Bf", SOUNDS, 0)),
            self.link(b"SNAM", "BoxOpens"), self.link(b"QNAM", "BoxCloses")], scripts)

    def page(self, name, title, sound, script, *shape):
        """Something to read. Its script decides what that means."""
        self.plugin.add(b"ACTI", IDS[name], name, [
            *looks(title, *shape), (b"PNAM", bytes(4)), self.link(b"VNAM", sound),
            (b"RNAM", text("Read")), (b"FNAM", bytes(2))], [script])

    def made(self, row):
        """Something of our own around a stock mesh, a lamp, or a picture that a mesh can have in place of its own.

        pictures gives parts of the mesh a picture each, as [part, its place in the file, name], and picture does the
        same for a single part. Papers and other thin things need rim and back. The game would light empty ones blue.
        """
        kind, number, name = row["kind"].encode(), int(row["id"], 16), row["name"]
        only_known(name, row, MADE.get(row["kind"], THING))
        if kind == b"TXST":
            more = (b"TX03", "rim"), (b"TX07", "back")
            self.plugin.add(kind, number, name, [
                (b"OBND", bytes(12)), (b"TX00", text(row["colour"])), (b"TX01", text(row["relief"])),
                *((tag, text(row[key])) for tag, key in more if key in row), (b"DNAM", bytes(2))])
        elif kind == b"LIGH":
            self.plugin.add(kind, number, name, [bounds(*LAMP), *lamp(row["radius"], row["colour"], row["fade"])])
        elif kind in ENDS:
            shown = [(part, place, self.raw(picture)) for part, place, picture in (
                [row["picture"]] if "picture" in row else row.get("pictures", ()))]
            sounds = (b"SNAM", "opens"), (b"ANAM", "closes")
            self.plugin.add(kind, number, name, [
                bounds(row["low"], row["high"]), *([(b"FULL", text(row["title"]))] if "title" in row else []),
                model(row["mesh"]), *([pictures(shown)] if shown else []),
                *(self.link(tag, row[key]) for tag, key in sounds if key in row), ENDS[kind]])
        else:
            raise ValueError(f"{name} cannot be of the kind {row['kind']}")

    def objects(self):
        for row in self.site["models"]:
            self.made(row)
        for name, (body, buttons) in TEXTS.items():
            self.plugin.message(IDS[name], name, body.replace("\n", "\r\n"), buttons)  # As in the stock texts
        # Owns the strongbox. It has no members. Crime and trade as in most stock factions
        self.plugin.add(b"FACT", IDS["SIBankers"], "SIBankers", [
            (b"DATA", numbers("I", CAN_OWN)), (b"CRVA", b"\1\1" + bytes(18)), (b"VENV", bytes(12))])
        self.box("SIStrongbox", "Strongbox", *STRONGBOX)
        self.box("SICashBox", "Mine's Cash Box", *STRONGBOX)
        self.box("SIDesk", "Clerk's Desk", *STRONGBOX)
        self.box("SISmithStock", "Smith's Stock", *CRATE, scripts=[self.script(
            "SIShelf", Branch="SIBranchQuest", Stacks=named(self.plan, "Stack"), Blades=named(self.plan, "Blade"))])
        self.page("SIAccountBook", "Account Book", "BookOpens", self.script(
            "SITeller", Branch="SIBranchQuest", Gold="Gold", Counter="SICounterText", Report="SIReportText",
            Ledger="SILedgerText"), *LEDGER)
        self.page("SIOrderBook", "Smith's Order Book", "BookOpens", self.script(
            "SIForgeBook", Branch="SIBranchQuest", Board="MineNotice", Iron="Iron", Sword="Sword",
            OrderBook="SIOrderBookText", Orders="SIOrdersText"), *LEDGER)
        notice = self.script("SINotice", Branch="SIBranchQuest", Opening="SIOpeningText",
                             Working="SIWorkingText", After="SIAfterText", VaultShort="SIVaultShortText")
        self.page("SINoticeSheet", "Notice from the Mine", "NoteOpens", notice, *PLANKS)
        self.page("SINoticeBoard", "Notice from the Mine", "NoteOpens", notice, *BOARD)
        self.page("SIHoursSheet", "Opening Hours", "NoteOpens", self.script("SISheet", Page="SIHoursText"), *PLANKS)
        self.page("SIMovedSheet", "Notice from the Bank", "NoteOpens", self.script("SISheet", Page="SIMovedText"),
                  *PLANKS)
        self.plugin.quest(
            IDS["SIBranchQuest"], "SIBranchQuest", start=True, once=True,
            scripts=[self.script("SIBranch", VaultBox="VaultBox", MineBox="MineBox", ForgeBox="ForgeBox", Desk="Desk",
                                 Gold="Gold", Iron="Iron", Sword="Sword")],
            aliases=[Alias(0, "Player", self.plugin.ref(PLAYER), (Script("SIPlayer"),))])

    # Places

    def keep(self, cell, number, name, at, turn):
        """An unseen mark at the place of something that an older save keeps elsewhere, because a script has named it.

        SIKept.psc fetches the thing to its mark. number is that of the mark, as in the plans.
        """
        self.learn([{"name": f"PlaceOf{name}", "id": number}])
        self.kept.append(self.plugin.place(cell, int(number, 16), self.raw(MARK), at, turn, persistent=True,
                                           scripts=[self.script("SIKept", Thing=name)]))

    def put(self, cell, row):
        """Place one thing as site.json describes it.

        follows names a thing with which this one comes and goes. until names one that takes its place: this one is
        gone while that is there, also in an older save. kept is the number of a mark for keep(). shuts is true for a
        door inside the bank that leads somewhere and has to be locked again after a visit.
        """
        extra, scripts, base = [], [], self.raw(row["form"])
        only_known(row["name"], row, PUT)
        if "marker" in row:
            if base != self.plugin.ref(MAP_MARKER):
                raise ValueError(f"{row['name']} can only be on the map as {MAP_MARKER[-6:]}")
            mark = row["marker"]
            only_known(row["name"], mark, "title type arrive radius")
            extra += on_compass(mark["title"], mark["type"], self.raw(mark["arrive"]), mark["radius"])
        if "leads_to" in row:
            extra += self.leading(row["name"])
        if "radius" in row:  # Of a stock lamp, made larger or smaller by so much
            extra += [(b"XRDS", numbers("f", row["radius"])), (b"XLIG", numbers("4fi", 0, row["fade"], 0, 1, 0))]
        if "daylight" in row:  # The window glows with the light of this region, or a lamp with that of another one
            extra.append(self.link(b"XEMI", row["daylight"]))
        if "follows" in row:  # Appears and disappears together with that one, so it needs no flag of its own
            extra.append(self.follows(row["follows"]))
        if "until" in row:
            extra.append(self.follows(row["until"], against=True))
        if "lock" in row:
            extra.append(lock(row["lock"], self.raw(row["key"]) if "key" in row else 0))
            if "leads_to" not in row or row.get("shuts"):  # The watch looks after the door to the street
                scripts.append(self.script("SIGate"))
        if "owner" in row:
            extra.append(owner(self.raw(row["owner"])))
        flags = NO_RESPAWN * ("owner" in row) | STARTS_DISABLED * row.get("disabled", False)
        self.plugin.place(cell, int(row["id"], 16), base, row["at"], row["turn"], scale=row.get("scale"),
                          persistent=row.get("persistent", False), scripts=scripts, extra=extra, flags=flags)
        if "kept" in row:
            self.keep(cell, row["kept"], row["name"], row["at"], row["turn"])

    def leading(self, name):
        """The fields that make a door of some plan lead to the other one, and to the walk map before it if that is
        ours."""
        other = self.plan[name]["leads_to"]
        if "arrive" not in self.plan.get(other, {}):
            raise ValueError(f"{name} leads to {other}, but no plan says where one arrives there")
        return [teleport(self.raw(other), *self.plan[other]["arrive"]),
                *([portal(*self.portals[name])] if name in self.portals else [])]

    def follows(self, name, against=False):
        """The field of something that is there whenever another thing is, or whenever that is not."""
        return b"XESP", numbers("II", self.raw(name), int(against))

    def inside(self):
        """The rooms in which the bank began: a bare copy of a stock building, then what site.json adds.

        It lives in a real house now, and nobody finds these rooms any more. But a game may have been saved in them.
        """
        source = self.stock["cell"].fields
        cell = self.plugin.interior(IDS["SIWhiterunBranch"], "SIWhiterunBranch", "Gildergate Bank", [
            (b"DATA", numbers("H", INTERIOR | PUBLIC | SHOWS_SKY)),
            *((tag, source[tag][0]) for tag in CELL_FIELDS if tag in source), self.link(b"XEZN", "NeverResets")])
        for key in self.site["shell"]["keep"]:
            fields = self.stock["shell"][key].fields
            base, place = int.from_bytes(fields[b"NAME"][0], "little"), struct.unpack("<6f", fields[b"DATA"][0])
            scale = struct.unpack("<f", fields[b"XSCL"][0])[0] if b"XSCL" in fields else None
            light = [(tag, fields[tag][0].ljust(size, b"\0")) for tag, size in LIGHT_FIELDS.items() if tag in fields]
            self.plugin.place(cell, COPIED + int(key, 16), base, place[:3], place[3:], scale=scale, extra=light)
        for row in self.site["inside"]:
            self.put(cell, row)

    # Where people can walk

    def walk_map(self, plan, cell, doors, number=0):
        """A walk map from its plan. Finds out for put() which triangle lies before each door, which has to be known
        before the door is placed.

        A door belongs to the triangle on which its user arrives. doors are rows of a plan, and number is the map's.
        """
        walk = navmesh.geometry(plan["corners"], plan["triangles"], cell,
                                [(*row["arrive"][0], self.raw(row["name"])) for row in doors])
        faults = navmesh.faults(walk) or ["a room that nobody can reach"] * (len(navmesh.pieces(walk)) > 1)
        if faults:
            raise ValueError(f"the walk map of the bank has {', '.join(faults)}")
        names = {self.raw(row["name"]): row["name"] for row in doors}
        self.portals |= {names[door]: (number, triangle) for triangle, door in walk.doors}
        return walk

    def join(self, cell, number, walk):
        """Put a walk map into its cell, and tell the list of all walk maps which doors lead there."""
        self.maps.append(navmesh.info(walk, self.plugin.walk_map(cell, number, navmesh.encode(walk))))
        listed = self.stock["maps"]
        fields, raw = navmesh.listing(self.maps, listed.fields[b"NVPP"][0]), self.plugin.ref(listed.key)
        if raw in self.plugin.records:
            self.plugin.records[raw].fields = fields
        else:
            self.plugin.override(listed, fields=fields)

    def outside(self):
        streets = self.plugin.open(self.stock["Streets"], self.stock["Whiterun"])
        for row in self.site["outside"]:
            self.put(streets, dict(row, persistent=True))

    def build(self):
        cell, walk = self.raw("SIWhiterunBranch"), None
        if "walk" in self.stock:
            doors = [row for row in self.site["inside"] if "leads_to" in row]
            walk = self.walk_map(self.stock["walk"], cell, doors, self.raw("WalkMap"))
        self.objects()
        self.outside()
        self.inside()
        if walk:
            self.join(cell, self.raw("WalkMap"), walk)
        # Nobody ever goes there. Coin rests here only between leaving one place and being counted
        office = self.plugin.interior(IDS["SIBackOffice"], "SIBackOffice")
        self.plugin.place(office, IDS["Desk"], self.raw("SIDesk"), (0, 0, 0), persistent=True, flags=NO_RESPAWN)
        return self.plugin

    def extend(self, name, script, **properties):
        """Give a script of a finished record more properties, when the names of all plans are known."""
        record = self.plugin.records[self.raw(name)]
        at = [tag for tag, _ in record.fields].index(b"VMAD")
        attached = read_scripts(record.kind, record.fields[at][1])
        (found,) = [row for row in attached.scripts if row.name == script]
        found.properties.update(self.script(script, **properties).properties)
        record.fields[at] = b"VMAD", write_scripts(record.kind, attached)


def only_known(name, row, keys):
    """Refuse a key that nothing reads, such as a misspelt scale. _ is a remark."""
    unknown = row.keys() - {*keys.split(), "_"}
    if unknown:
        raise ValueError(f"nothing reads what {name} says as {', '.join(sorted(unknown))}")


def looks(title, path, low, high):
    return bounds(low, high), (b"FULL", text(title)), model(path)


def named(plan, start):
    """Names like Stack1, Stack2 and so on, in that order."""
    names = [name for name in plan if re.fullmatch(start + r"\d+", name)]
    return sorted(names, key=lambda name: int(name[len(start):]))


@lru_cache(maxsize=2)
def _read(path, state, kinds, numbers):
    """The records of a master with these numbers. Reading takes seconds, so the last answers are kept.

    state is the time and the size of the file. After a change both are read again.
    """
    return [record for record in iter_records([path], kinds) if int(record.key[-6:], 16) in numbers]


def stock(data, site, more=()):
    """Read what the build copies or borrows from the installed Skyrim.esm, and check its kinds.

    more has further forms in the manner of BORROWED, for example those of people.wanted().
    """
    names = {**BORROWED, **dict(more)}
    cell, keep = site["shell"]["cell"], set(site["shell"]["keep"])
    found, shell, unwanted = {}, {}, DELETED | STARTS_DISABLED | PERSISTENT_FLAG
    kinds = {kind for _, kind in names.values()} | {b"CELL", b"REFR", b"NAVI"}
    wanted = {navmesh.NAVI: [], **{int(key, 16): [] for key in (cell, *keep)}}
    for name, (number, kind) in names.items():
        wanted.setdefault(number, []).append((name, kind))
    master, file = data / MASTER, (data / MASTER).stat()
    for record in _read(master, (file.st_mtime_ns, file.st_size), frozenset(kinds), frozenset(wanted)):
        record, key = replace(record, fields=dict(record.fields)), record.key[-6:]  # Its user may change it
        for name, kind in wanted.get(int(key, 16), ()):
            if record.kind != kind:
                raise ValueError(f"{name} is a {record.kind.decode()} in the installed game")
            found[name] = record
        if record.kind == b"NAVI":
            found["maps"] = record
        elif key == cell:
            found["cell"] = record
        elif key in keep and record.kind == b"REFR" and not record.flags & unwanted:
            shell[key] = record
    needed = {"cell", *names, *({"maps"} if "walk" in site else ())}
    missing = sorted(needed - found.keys()) + sorted(keep - shell.keys())
    if missing:
        raise ValueError(f"the installed game lacks {', '.join(missing[:8])}")
    if "walk" in site:  # Not from the game, but beside the plan
        found["walk"] = json.loads(SITE.with_name(site["walk"]).read_text(encoding="utf-8"))
    return dict(found, shell=shell)


def check_scripts(data, scripts, kinds, master=None):
    """Refuse script attachments that the game would drop or leave empty without a word.

    scripts holds the compiled scripts by name. kinds maps the raw ID of each borrowed form
    to its kind of record. master is another plugin of this project that this one adds to.
    Every visible object property needs a value of the right type. A script has to extend what
    it is attached to. A function that the game calls, for example when an answer has been
    spoken, has to exist and to take what it is given.
    """
    found = check(data)
    records = {row.id: row for contents in (master, found) if contents for row in contents.records}
    scripts = {name.lower(): compiled for name, compiled in scripts.items()}

    def attached(row):
        payload = row.first(b"VMAD")
        return read_scripts(row.kind, payload) if payload else Attachment()

    def line(name):
        """The names of a script and of everything that it extends, in lower case."""
        names = [name.lower()]
        while names[-1] in scripts:
            names.append(scripts[names[-1]].parent.lower())
        return names

    def carried(form):
        """Names of the scripts on a form, on its base and on their parents."""
        names, row = set(), records.get(form)
        while row:
            names.update(name for item in attached(row).scripts for name in line(item.name))
            base = row.first(b"NAME") if row.kind in (b"REFR", b"ACHR") else None
            row = records.get(int.from_bytes(base, "little")) if base else None
        return names

    def fits(kind, form):
        """Does a form suit a property of this script type?"""
        if isinstance(form, AliasOf):
            return kind in on_alias.get((form.quest, form.number), ())
        held = records[form].kind if form in records else kinds.get(form)
        if form == int(PLAYER[-8:], 16):
            held = b"ACHR"
        return held in HOLDS[kind] if kind in HOLDS else kind in carried(form)

    on_alias = {(alias.quest, alias.number): {name for item in rows for name in line(item.name)}
                for row in found.records for alias, rows in attached(row).aliases}
    for row in found.records:
        field = attached(row)
        items = [(item, EXTENDS.get(row.kind, ("objectreference",))) for item in field.scripts]
        items += [(item, ("referencealias",)) for _, rows in field.aliases for item in rows]
        for item, parents in items:
            compiled = scripts.get(item.name.lower())
            if compiled is None and row.id >> 24 < len(found.masters) and not item.name.lower().startswith("si"):
                continue  # Something of the game that we only change. It brings its own scripts
            if compiled is None:
                raise ValueError(f"{row} uses the script {item.name}, which is not part of this build")
            if not set(parents) & set(line(item.name)):
                raise ValueError(f"{item.name} on {row} has to extend {' or '.join(parents)}, not {compiled.parent}")
            given = {name.lower(): value for name, value in item.properties.items()}
            for key, declared in compiled.properties.items():
                where, value = f"{item.name}.{declared.name} on {row}", given.pop(key, None)
                kind, many = declared.type.lower().removesuffix("[]"), declared.type.endswith("[]")
                sort = VALUES.get(kind, Form)
                if value is None:
                    if sort is Form and declared.variable and not declared.flags & 1:
                        raise ValueError(f"{where} is empty")
                    continue
                if not declared.variable or isinstance(value, list) != many:
                    raise ValueError(f"{where} does not take {value!r}")
                if sort is Form and kind not in HOLDS and kind not in scripts:
                    raise ValueError(f"{where} has the type {declared.type}, which HOLDS does not have")
                for entry in value if many else [value]:
                    if type(entry) is not sort and not (sort is Form and isinstance(entry, AliasOf)):
                        raise ValueError(f"{where} does not take {entry!r}, because its type is {declared.type}")
                    empty = many and entry == 0  # Zero stands for an empty place in a list
                    if sort is Form and not empty and not fits(kind, entry):
                        raise ValueError(f"{where} needs a {declared.type}, not {entry}")
            if given:
                raise ValueError(f"{item.name} on {row} has no property {', '.join(given)}")
        for _, name, function in field.fragments.calls if field.fragments else ():
            made = next((scripts[one].function(function) for one in line(name)
                         if one in scripts and scripts[one].function(function)), None)
            if name.lower() not in {item.name.lower() for item in field.scripts} or made is None or [
                    kind.lower() for _, kind in made.params] != CALLED.get(row.kind):
                raise ValueError(f"{row} calls {name}.{function}, which is missing or does not take what it is given")
    return found


def build(site, found, scripts):
    """The plugin and its start list, checked. found comes from stock(), scripts are compiled."""
    files = Builder(site, found).build().files()
    check_scripts(files[NAME], scripts, {number: kind for number, kind in BORROWED.values()})
    return files


def textures():
    """The pictures on our signs, {path below Data: bytes}. The plugin only names them. Takes about ten seconds."""
    return {f"Textures/SkyrimIndustry/{name}": picture for name, picture in signpaint.pictures().items()}


def gold_coin(data):
    """The record of the gold coin in the installed Data folder. The last official file that changes it wins."""
    number = f"{MASTER}:{BORROWED['Gold'][0]:08X}"
    return [record for record in iter_records(profile(Path(data)), {b"MISC"}) if record.key == number][-1]


def heavy_coin(gold, weight=COIN_WEIGHT):
    """An optional plugin that gives every gold coin a weight. gold is the installed record.

    It holds nothing else, so it can come and go with any save. SIHeap finds out by itself what a coin weighs, also with
    a plugin of somebody else's.
    """
    plugin = Plugin(HEAVY_COIN, (MASTER,), "Skyrim Industry", f"A gold coin weighs {weight:g}.")
    value, _ = struct.unpack("<If", gold.fields[b"DATA"][0])
    plugin.override(gold, {b"FULL": [text("Gold")], b"DATA": [numbers("If", value, weight)]})
    return plugin.files()


def package(game, output, weight):
    """Compile, build and check the finished mod. Returns the files in each of the two zips it writes.

    The second zip is the weight of coin, for a mod manager. install.py --heavy makes its own.
    """
    from integration import assembly  # Imports this module, so not at the top

    data, output = Path(game) / "Data", Path(output)
    found = stock(data, json.loads(SITE.read_text(encoding="utf-8")))
    compiled = build_scripts(SCRIPTS, output / "scripts", game=game)
    files = assembly.build(data, compiled, pictures=True)
    files |= {f"Scripts/{name}.pex": (output / "scripts" / f"{name}.pex").read_bytes() for name in SCRIPTS}
    files |= {f"Source/Scripts/{name}.psc": (SOURCES / f"{name}.psc").read_bytes() for name in SCRIPTS}
    zips = {output / "SkyrimIndustry.zip": files, output / "SIHeavyCoin.zip": heavy_coin(found["Gold"], weight)}
    for target, files in zips.items():
        with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
            for path, data in sorted(files.items()):
                archive.writestr(zipfile.ZipInfo(path, (1980, 1, 1, 0, 0, 0)), data, zipfile.ZIP_DEFLATED)
    return zips


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--game", type=Path, help="Skyrim Special Edition directory, if it is not the registered one")
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parents[1] / "build" / "branch")
    parser.add_argument("--coin-weight", type=float, default=COIN_WEIGHT,
                        help="for the optional plugin (default: %(default)s)")
    args = parser.parse_args()
    try:
        zips = package(args.game or installed_game(), args.output, args.coin_weight)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    for target, files in zips.items():
        print(target)
        print("\n".join(f"{len(data):8} {path}" for path, data in sorted(files.items())))
    print("Nothing was installed.")


if __name__ == "__main__":
    main()
