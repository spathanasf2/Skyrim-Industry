"""Build SkyrimIndustry.esp: the Whiterun branch with its boxes, books and notices.

Every form has a fixed number, because saves refer to forms by number. Give a new form a
new number and never use an old one again. The building is copied from the installed game
at build time by the numbers in site.json, so the project itself holds no game data.
"""

import argparse
from inspect import signature
import json
from pathlib import Path
import re
import struct
import zipfile

from integration.build_counter import installed_game
from integration.compile import SOURCES, build_scripts
from integration.esp import (BEGIN, CHANGE, COMPARE, END, PERSISTENT_FLAG, PLAYER, Alias, Attachment, Form, Fragments,
                             Plugin, Script, bounds, check, condition, lock, model, numbers, owner, read_scripts,
                             teleport, text)
from records import DELETED, iter_records


NAME, MASTER = "SkyrimIndustry.esp", "Skyrim.esm"
HEAVY_COIN, COIN_WEIGHT = "SIHeavyCoin.esp", 0.1  # An optional plugin that nothing else needs
SITE = Path(__file__).with_name("site.json")
SCRIPTS = ("SIBranch", "SIPlayer", "SITeller", "SINotice", "SIForgeBook", "SIShelf", "SIGate")

IDS = {
    "SIBranchQuest": 0x800, "SIBankers": 0x801,
    # Objects
    "SIStrongbox": 0x810, "SISmithStock": 0x811, "SIDesk": 0x812, "SIAccountBook": 0x813, "SIOrderBook": 0x814,
    "SINoticeSheet": 0x815, "SICashBox": 0x816, "SINoticeBoard": 0x817,
    # Texts
    "SICounterText": 0x820, "SIReportText": 0x821, "SILedgerText": 0x822, "SIOrdersText": 0x823,
    "SIOpeningText": 0x824, "SIWorkingText": 0x825, "SIAfterText": 0x826, "SIVaultShortText": 0x827,
    # Cells, and the one reference that is not in site.json
    "SIWhiterunBranch": 0x830, "SIBackOffice": 0x831, "Desk": 0x832}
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
LIGHT_FIELDS = (b"XRDS", b"XLIG", b"XEMI")

# What a script property of each plain type holds. The game drops any other value, even a whole number for a Float
VALUES = {"int": int, "float": float, "bool": bool, "string": str}
# The kinds of record that a property of each other type can hold. What is missing here has to be a script of ours
HOLDS = {name.lower(): tuple(kind.encode() for kind in kinds.split("|")) for name, kinds in (row.split("=") for row in (
    "Message=MESG MiscObject=MISC Weapon=WEAP Armor=ARMO Ammo=AMMO Book=BOOK Key=KEYM Potion=ALCH Ingredient=INGR "
    "LeveledItem=LVLI Container=CONT Activator=ACTI Door=DOOR Light=LIGH Static=STAT Faction=FACT Quest=QUST Cell=CELL "
    "Location=LCTN GlobalVariable=GLOB FormList=FLST Keyword=KYWD Outfit=OTFT Perk=PERK Spell=SPEL ActorBase=NPC_ "
    "Package=PACK Topic=DIAL TopicInfo=INFO ObjectReference=REFR|ACHR Actor=ACHR LocationRefType=LCRT").split())}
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

# Each text says what a number measures and why it matters. The scripts fill in the numbers
# in this order and act on the place of a button, so change both together. The game's box puts
# all buttons in one row, wraps the text after about 45 letters and shrinks it from 14 lines on.
TEXTS = {
    "SICounterText": ("""Whiterun Branch

You carry %.0f gold. Your account holds %.0f.

Deposits go into the strongbox behind the barred gate. The mine's wages come out of the same box, so it has to hold enough on payday.

Mornings until payday: %.0f""", (
        "Deposit 100", "Deposit 500", "Deposit all", "Withdraw 100", "Withdraw 500", "Withdraw all",
        "Read the books", "Leave")),
    "SIReportText": ("""The branch's books, day %.0f

Coin in the strongbox: %.0f
Lent out: %.0f
Owed to depositors: %.0f
The branch's own money: %.0f
Coin found missing: %.0f

Every fourth morning at eight the mine needs 600 in coin, or nobody digs. If the branch's own money falls below zero, the clerk holds back that much of your account.""", (
        "Yesterday's page", "Back")),
    "SILedgerText": ("""Yesterday in the strongbox

At midnight: %.0f
The mine's takings: %.0f
Wages for the crew: %.0f
Loans and profits: %.0f
Paid in at the counter: %.0f
Paid out at the counter: %.0f
Difference when counted: %.0f
At the next midnight: %.0f""", ()),
    "SIOrdersText": ("""The smith's order book

Ingots in the crate: %.0f. Missing: %.0f
The smith pays for one: %.0f
Swords the guard still waits for: %.0f
Swords for sale: %.0f, at %.0f each
The captain had coin for %.0f of 5 swords
Made on the last two days: %.0f, %.0f

A sword takes two ingots. Below twenty the smith pays 20, not 17, and buys from you too. The captain pays 50 for a late one.""", (
        "Sell 5 ingots", "Sell all", "Buy a sword", "Buy on account", "Deliver one", "Deliver all",
        "The mine", "Leave")),
    "SIOpeningText": ("""To the crew

The branch hands out the first wages at eight in the morning. Digging starts as soon as everyone is paid.""", ()),
    "SIWorkingText": ("""To the crew, day %.0f

Wages are paid. Everyone is digging. Iron goes to the smith at noon.

Mornings until the next payday: %.0f
The mine's account holds %.0f gold. Takings stay in the cash box until seven in the evening. Missing from it so far: %.0f gold.""", ()),
    "SIAfterText": ("""To the crew, day %.0f

Everyone is digging again. On day %.0f the branch's strongbox was %.0f gold short of our wages. We lost %.0f days. The guard captain paid %.0f of the last 600.

Swords the guard still waits for: %.0f
Mornings until the next payday: %.0f
Missing from our cash box so far: %.0f gold""", ()),
    "SIVaultShortText": ("""To the crew, day %.0f

No wages, no digging. At eight the branch's strongbox was %.0f gold short of our 600. It holds %.0f now.

We ask again every morning at eight. Anyone who deposits gold at the branch can get us digging.""", ())}


def borrowed(plugin, name):
    return plugin.ref(f"{MASTER}:{BORROWED[name][0]:08X}")


class Builder:
    """Puts the mod together from site.json and the records that stock() has read, looked up by name.

    A name means an own form, a borrowed form, or a model or reference of site.json. All have
    fixed numbers, so anything can point at anything, whatever is built first. people.py and
    talk.py bring further plans, whose names join these.
    """

    def __init__(self, site, stock):
        self.site, self.stock, self.plan = site, stock, {}
        self.learn([*site["models"], *site["inside"], *site["outside"]])
        for name, row in self.plan.items():
            if "leads_to" in row and self.plan.get(row["leads_to"], {}).get("leads_to") != name:
                raise ValueError(f"{row['leads_to']} does not lead back to {name}")
        self.plugin = Plugin(NAME, (MASTER,), "Skyrim Industry",
                             "A bank branch, a mine and a smith in Whiterun share one supply of coin.")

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

    # What the plans of people.py and talk.py have in common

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
        """Something of our own around a stock mesh: a thing to look at, a door, or a picture to put on one."""
        kind = row["kind"].encode()
        if kind == b"TXST":
            fields = [(b"OBND", bytes(12)), (b"TX00", text(row["colour"])), (b"TX01", text(row["relief"])),
                      (b"DNAM", bytes(2))]
        else:
            fields = [bounds(row["low"], row["high"]), *([(b"FULL", text(row["title"]))] if "title" in row else ()),
                      model(row["mesh"])]
            if "picture" in row:
                part, place, name = row["picture"]
                fields.append((b"MODS", numbers("II", 1, len(part)) + part.encode("ascii")
                               + numbers("Ii", self.raw(name), place)))
            fields += [(tag, numbers("I", self.plugin.ref(f"{MASTER}:00{row[key]}")))
                       for tag, key in ((b"SNAM", "opens"), (b"ANAM", "closes")) if key in row]
            fields.append({b"STAT": (b"DNAM", numbers("fII", 90, 0, 0)), b"DOOR": (b"FNAM", bytes(1))}[kind])
        self.plugin.add(kind, int(row["id"], 16), row["name"], fields)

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
            Orders="SIOrdersText"), *LEDGER)
        notice = self.script("SINotice", Branch="SIBranchQuest", Opening="SIOpeningText",
                             Working="SIWorkingText", After="SIAfterText", VaultShort="SIVaultShortText")
        self.page("SINoticeSheet", "Notice from the Mine", "NoteOpens", notice, *PLANKS)
        self.page("SINoticeBoard", "Notice from the Mine", "NoteOpens", notice, *BOARD)
        self.plugin.quest(
            IDS["SIBranchQuest"], "SIBranchQuest", start=True, once=True,
            scripts=[self.script("SIBranch", VaultBox="VaultBox", MineBox="MineBox", ForgeBox="ForgeBox", Desk="Desk",
                                 Gold="Gold", Iron="Iron", Sword="Sword")],
            aliases=[Alias(0, "Player", self.plugin.ref(PLAYER), (Script("SIPlayer"),))])

    # Places

    def put(self, cell, row):
        """Place one thing as site.json describes it."""
        extra, scripts, base = [], [], row["form"]
        if "leads_to" in row:
            at, turn = self.plan[row["leads_to"]]["arrive"]
            extra.append(teleport(self.raw(row["leads_to"]), at, turn))
        if "daylight" in row:  # The window glows with the light of this region
            extra.append((b"XEMI", numbers("I", self.plugin.ref(f"{MASTER}:00{row['daylight']}"))))
        if "follows" in row:  # Appears and disappears together with that one, so it needs no flag of its own
            extra.append((b"XESP", numbers("II", self.raw(row["follows"]), 0)))
        if "owner" in row:
            extra.append(owner(self.raw(row["owner"])))
        if "lock" in row:
            extra.append(lock(row["lock"]))
            scripts.append(self.script("SIGate"))
        flags = NO_RESPAWN * ("owner" in row) | STARTS_DISABLED * row.get("disabled", False)
        self.plugin.place(cell, int(row["id"], 16), self.raw(base), row["at"], row["turn"], scale=row.get("scale"),
                          persistent=row.get("persistent", False), scripts=scripts, extra=extra, flags=flags)

    def inside(self):
        """The bank: a bare copy of a stock building, then what site.json adds."""
        source = self.stock["cell"].fields
        cell = self.plugin.interior(IDS["SIWhiterunBranch"], "SIWhiterunBranch", "Whiterun Branch", [
            (b"DATA", numbers("H", INTERIOR | PUBLIC | SHOWS_SKY)),
            *((tag, source[tag][0]) for tag in CELL_FIELDS if tag in source), self.link(b"XEZN", "NeverResets")])
        for key in self.site["shell"]["keep"]:
            fields = self.stock["shell"][key].fields
            base, place = int.from_bytes(fields[b"NAME"][0], "little"), struct.unpack("<6f", fields[b"DATA"][0])
            scale = struct.unpack("<f", fields[b"XSCL"][0])[0] if b"XSCL" in fields else None
            self.plugin.place(cell, COPIED + int(key, 16), base, place[:3], place[3:], scale=scale,
                              extra=[(tag, fields[tag][0]) for tag in LIGHT_FIELDS if tag in fields])
        for row in self.site["inside"]:
            self.put(cell, row)

    def outside(self):
        streets = self.plugin.open(self.stock["Streets"], self.stock["Whiterun"])
        for row in self.site["outside"]:
            self.put(streets, dict(row, persistent=True))

    def build(self):
        self.objects()
        self.outside()
        self.inside()
        # Nobody ever goes there. Coin rests here only between leaving one place and being counted
        office = self.plugin.interior(IDS["SIBackOffice"], "SIBackOffice")
        self.plugin.place(office, IDS["Desk"], self.raw("SIDesk"), (0, 0, 0), persistent=True, flags=NO_RESPAWN)
        return self.plugin


def looks(title, path, low, high):
    return bounds(low, high), (b"FULL", text(title)), model(path)


def named(plan, start):
    """Names like Stack1, Stack2 and so on, in that order."""
    names = [name for name in plan if re.fullmatch(start + r"\d+", name)]
    return sorted(names, key=lambda name: int(name[len(start):]))


def stock(data, site, more=()):
    """Read what the build copies or borrows from the installed Skyrim.esm, and check its kinds.

    more has further forms in the manner of BORROWED, for example those of people.wanted().
    """
    names = {**BORROWED, **dict(more)}
    cell, keep = site["shell"]["cell"], set(site["shell"]["keep"])
    found, shell, unwanted = {}, {}, DELETED | STARTS_DISABLED | PERSISTENT_FLAG
    kinds = {kind for _, kind in names.values()} | {b"CELL", b"REFR"}
    wanted = {}
    for name, (number, kind) in names.items():
        wanted.setdefault(number, []).append((name, kind))
    for record in iter_records([data / MASTER], kinds):
        key = record.key[-6:]
        for name, kind in wanted.get(int(key, 16), ()):
            if record.kind != kind:
                raise ValueError(f"{name} is a {record.kind.decode()} in the installed game")
            found[name] = record
        if key == cell:
            found["cell"] = record
        elif key in keep and record.kind == b"REFR" and not record.flags & unwanted:
            shell[key] = record
    missing = sorted(({"cell"} | names.keys()) - found.keys()) + sorted(keep - shell.keys())
    if missing:
        raise ValueError(f"the installed game lacks {', '.join(missing[:8])}")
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
        held = records[form].kind if form in records else kinds.get(form)
        if form == int(PLAYER[-8:], 16):
            held = b"ACHR"
        return held in HOLDS[kind] if kind in HOLDS else kind in carried(form)

    for row in found.records:
        field = attached(row)
        items = [(item, EXTENDS.get(row.kind, ("objectreference",))) for item in field.scripts]
        items += [(item, ("referencealias",)) for _, rows in field.aliases for item in rows]
        for item, parents in items:
            compiled = scripts.get(item.name.lower())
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
                    if type(entry) is not sort:
                        raise ValueError(f"{where} does not take {entry!r}, because its type is {declared.type}")
                    if sort is Form and not fits(kind, entry):
                        raise ValueError(f"{where} needs a {declared.type}, not {entry:08X}")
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


def heavy_coin(gold, weight=COIN_WEIGHT):
    """An optional plugin that gives every gold coin a weight. gold is the installed record."""
    plugin = Plugin(HEAVY_COIN, (MASTER,), "Skyrim Industry", f"A gold coin weighs {weight:g}.")
    value, _ = struct.unpack("<If", gold.fields[b"DATA"][0])
    plugin.override(gold, {b"FULL": [text("Gold")], b"DATA": [numbers("If", value, weight)]})
    return plugin.files()


def package(game, output, weight):
    """Compile, build and check the mod. Returns the files in each of the two zips it writes."""
    site = json.loads(SITE.read_text(encoding="utf-8"))
    output, found = Path(output), stock(Path(game) / "Data", site)
    compiled = build_scripts(SCRIPTS, output / "scripts", game=game)
    files = build(site, found, compiled)
    check(files[NAME], Path(game) / "Data" / MASTER)  # Once more, with every link into the installed game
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
