"""The shops of Whiterun in good and bad times, played with an invented Skyrim.esm.

The records are checked anywhere. Whatever plays the scripts needs the Creation Kit's compiler and is skipped without.
"""

from concurrent.futures import ThreadPoolExecutor
import copy
from fractions import Fraction
import functools
import hashlib
import importlib
from pathlib import Path
import random
import shutil
from struct import pack
import sys
import tempfile
import unittest
from unittest.mock import patch

from counter_plugin import _field as field, _z as z
from integration import branch_plugin, esp, journal, market, pex, price_ext, rehearse, robot, shops
from integration.branch_plugin import NAME, Builder, check_scripts
from integration.compile import SOURCES, build_scripts
from integration.market import Window, linger
from integration.shops import ARROWS, GOLD, HARDWARE, INGOT, IRON_SWORD, ORE, RACKS, STEEL_INGOT, STEEL_SWORD, STEPS
from integration.vm import Fault, Instance
from records import headers
from tests.test_integration_branch_plugin import SITE, invented
from tests.test_integration_compile import creation_kit
from tests.test_integration_esp import put, u32
from tests.test_integration_test_plugins import scripts as declared
from tests.test_map_sources import group, plugin as master_file, record
from tests.whole_mod import finished


SCRIPTS = ("SIBranch", "SIPlayer", "SITeller", "SINotice", "SIForgeBook", "SIShelf", "SIGate", "SISheet",
           *shops.SCRIPTS)
PEOPLE = {"Brokk": 0xC83, "Asgrim": 0xC84, "Flavian": 0xC85, "Hallbera": 0xC86, "Ketil": 0xC87}
HERS = "SIHallberasPickaxe"

# An invented game. Its shops have the numbers of the real ones, but goods and lists of their own
WEAPON, ARMOUR, METAL, TOOL, ARROW = 0x08F958, 0x08F959, 0x0914EC, 0x0914EE, 0x0917E7  # What shops trade in
PICKAXE, BREAD, JACKET, RUNEBLADE, ROD = 0x0E3C16, 0x0B0001, 0x0B0002, 0x0B0003, 0x0B0004
SOME_SWORD, SOME_HARDWARE, WARMAIDENS, SKYFORGE, BELETHORS, HUNTSMAN = range(0x0C0001, 0x0C0007)  # Lists
THINGS = {  # kind, value, keywords, damage
    GOLD: (b"MISC", 1, (), 0), INGOT: (b"MISC", 7, (METAL,), 0), STEEL_INGOT: (b"MISC", 20, (METAL,), 0),
    ORE: (b"MISC", 2, (METAL,), 0), IRON_SWORD: (b"WEAP", 25, (shops.SWORD_WORD, WEAPON), 7),
    STEEL_SWORD: (b"WEAP", 45, (shops.SWORD_WORD, WEAPON), 8), RUNEBLADE: (b"WEAP", 300, (shops.SWORD_WORD, WEAPON), 9),
    ROD: (b"WEAP", 10, (shops.SWORD_WORD, WEAPON), 1), PICKAXE: (b"WEAP", 5, (WEAPON,), 5), BREAD: (b"ALCH", 2, (), 0),
    JACKET: (b"ARMO", 275, (ARMOUR,), 0), **{number: (b"AMMO", 1, (ARROW,), 0) for number in ARROWS},
    **{number: (b"WEAP", 10 + 5 * i, (WEAPON,), 4 + i) for i, number in enumerate(HARDWARE[:12])},
    **{number: (b"ARMO", 30 + 5 * i, (ARMOUR,), 0) for i, number in enumerate(HARDWARE[12:])}}
LISTS = {  # Chance of nothing in percent, flags, and what is on it, each with its number
    SOME_SWORD: (50, market.ALL_LEVELS | market.EACH, [(IRON_SWORD, 1), (STEEL_SWORD, 1), (RUNEBLADE, 1)]),
    SOME_HARDWARE: (30, market.ALL_LEVELS | market.EACH, [(number, 1) for number in HARDWARE]),
    WARMAIDENS: (0, market.USE_ALL, [(STEEL_SWORD, 1), (INGOT, 28), (ORE, 9), (ARROWS[0], 50)]),
    SKYFORGE: (0, market.USE_ALL, [(STEEL_SWORD, 1), (INGOT, 20)]), BELETHORS: (0, market.USE_ALL, [(INGOT, 1)]),
    HUNTSMAN: (0, market.USE_ALL, [(STEEL_SWORD, 1), (IRON_SWORD, 1), (INGOT, 10), (ARROWS[1], 30)])}
BOXES = {  # What a refill brings into each kind of chest
    0x09CAFD: ((GOLD, 1100), (WARMAIDENS, 1), (SOME_HARDWARE, 30)),
    0x10FDE6: ((GOLD, 1100), (SKYFORGE, 1), (SOME_HARDWARE, 10)),
    0x09CAF8: ((GOLD, 750), (BELETHORS, 1), (SOME_SWORD, 1), (SOME_HARDWARE, 4)),
    0x09F257: ((GOLD, 750), (HUNTSMAN, 1), (SOME_HARDWARE, 12)),
    0x07434B: ((SOME_SWORD, 1),), 0x078C0D: ((SOME_SWORD, 1),)}
SMITHS, MISC, HUNTERS = 0x066333, 0x06CB48, 0x09F256  # Kinds of goods. MISC names those that are not wanted
KINDS = {SMITHS: (WEAPON, ARMOUR, METAL, TOOL, ARROW), MISC: (shops.NO_SALE,), HUNTERS: (WEAPON, ARMOUR, TOOL, ARROW)}
ROOMS = {  # The people in each room with their factions, then the chest and the kind of chest
    0x01DB4E: ({0x0D15B0: (0x09CAFF,), 0x01A67C: (0x09CAFF, 0x0C6E40)}, 0x09CAFE, 0x09CAFD),
    0x0165B2: ({0x01A683: (0x10FDE8,)}, 0x10FDE7, 0x10FDE6), 0x0165B3: ({0x01A672: (0x09CAF5,)}, 0x09CAF9, 0x09CAF8),
    0x0165B7: ({0x01A681: (0x09F259,)}, 0x09F258, 0x09F257), 0x01605E: ({0x01A66E: ()}, 0x0B0010, 0x07434B)}
VENDORS = {  # The chest, the kinds of goods, whether those are the ones that are not wanted, and the room
    0x09CAFF: (0x09CAFE, SMITHS, 0, 0x01DB4E), 0x0C6E40: (0x09CAFE, SMITHS, 0, 0), 0x10FDE8: (0x10FDE7, SMITHS, 0, 0),
    0x09CAF5: (0x09CAF9, MISC, 1, 0x0165B3), 0x09F259: (0x09F258, HUNTERS, 0, 0x0165B7)}
WALLS = dict(zip(RACKS, (STEEL_SWORD, *HARDWARE[4:6], *HARDWARE[4:6], HARDWARE[3])))


def one(kind, number, *fields, flags=0):
    return record(kind, number, b"".join(field(*row) for row in fields), flags)


def thing(number, kind, worth, words, damage):
    """A stock record. Names and descriptions are numbers there, and zero is none."""
    data = pack("<8xfIf", 0, worth, 0) if kind == b"AMMO" else pack("<IfH", worth, 1, damage)[:10 if damage else 8]
    rest = [(tag, bytes(size)) for tag, size in ((b"DNAM", 100), (b"CRDT", 24), (b"VNAM", 4))] if damage else []
    return one(kind, number, (b"EDID", z(f"Thing{number:06X}")), (b"OBND", bytes(12)), (b"FULL", u32(7)),
               (b"KSIZ", u32(len(words))), (b"KWDA", u32(*words)), (b"DESC", u32(0)), (b"DATA", data), *rest)


def skyrim():
    """The bytes of the invented Skyrim.esm."""
    groups = {}

    def add(label, *rows):
        groups[label] = groups.get(label, b"") + b"".join(rows)

    for number, (kind, *rest) in THINGS.items():
        add(kind, thing(number, kind, *rest))
    for number, (chance, flags, rows) in LISTS.items():
        add(b"LVLI", one(b"LVLI", number, (b"LVLD", bytes([chance])), (b"LVLF", bytes([flags])),
                         *((b"LVLO", pack("<HHIHH", 1, 0, form, count, 0)) for form, count in rows)))
    for number, rows in BOXES.items():
        add(b"CONT", one(b"CONT", number, *((b"CNTO", pack("<Ii", *row)) for row in rows)))
    for number, words in KINDS.items():
        add(b"FLST", one(b"FLST", number, *((b"LNAM", u32(word)) for word in words)))
    for number, (chest, kinds, inverted, room) in VENDORS.items():
        add(b"FACT", one(b"FACT", number, (b"DATA", u32(market.TRADES)), (b"VENC", u32(chest)), (b"VEND", u32(kinds)),
                         (b"VENV", pack("<4H2B2x", 8, 20, 0, 0, 0, inverted)),
                         (b"PLVD", pack("<iIi", bool(room), room, 0))))
    add(b"KYWD", *(one(b"KYWD", number) for number in (shops.SWORD_WORD, shops.NO_SALE)))
    lasting = esp.PERSISTENT_FLAG
    for room, (people, chest, kind) in ROOMS.items():
        add(b"CELL", one(b"CELL", room, (b"DATA", b"\1\0")),
            one(b"REFR", chest, (b"NAME", u32(kind)), (b"DATA", bytes(24)), flags=lasting))
        for person, factions in people.items():
            add(b"NPC_", one(b"NPC_", 0x800000 | person, (b"ACBS", bytes(24)),
                             *((b"SNAM", pack("<Ib3x", faction, 0)) for faction in factions)))
            add(b"CELL", one(b"ACHR", person, (b"NAME", u32(0x800000 | person)), (b"DATA", bytes(24)), flags=lasting))
        for wall, weapon in WALLS.items() if room == shops.WARMAIDENS else ():
            add(b"CELL", one(b"REFR", wall, (b"NAME", u32(weapon)), (b"XOWN", u32(0x09CAFF)), (b"DATA", bytes(24)),
                             flags=lasting))
    return master_file(*(group(label, body) for label, body in groups.items()))


def small_mod(data, scripts, dearer=True):
    """The invented building with its boxes, the people whose pockets count, and the shops: {path below Data: bytes}."""
    builder = Builder(SITE, invented())
    crew = {"PitBox": 0xE03, "SICrewFood": 0x1102, "SIHallberasPickaxe": 0x1103, "SICrewTools": 0x1106, **PEOPLE}
    builder.learn([{"name": name, "id": f"{number:X}"} for name, number in crew.items()])
    part = shops.Shops(builder, data)
    plugin = builder.build()
    bank, stock = builder.raw("SIWhiterunBranch"), lambda number: plugin.ref(f"Skyrim.esm:{number:08X}")
    plugin.place(bank, crew["PitBox"], builder.raw("SIStrongbox"), (0, 0, 0), persistent=True)
    hers = put(plugin, b"WEAP", crew[HERS], HERS, (b"FULL", z("Hallbera's Pickaxe")), (b"KSIZ", u32(1)),
               (b"KWDA", u32(WEAPON)), (b"DATA", pack("<IfH", 5, 10, 5)))
    for number, (name, place) in enumerate(PEOPLE.items(), 0xC03):
        tool = {"Asgrim": stock(PICKAXE), "Flavian": stock(PICKAXE), "Hallbera": hers}.get(name)
        carried = [(b"COCT", u32(1)), (b"CNTO", pack("<Ii", tool, 1))] if tool else []
        somebody = put(plugin, b"NPC_", number, f"SI{name}", *carried)
        plugin.place(bank, place, somebody, (0, 0, 0), kind=b"ACHR", persistent=True, editor_id=name)
    price_ext.listed(plugin, crew["SICrewTools"], "SICrewTools", [stock(PICKAXE), hers])
    price_ext.listed(plugin, crew["SICrewFood"], "SICrewFood", [stock(BREAD)])
    if dearer:
        part.add()
    else:
        shops.add_shops(plugin, part.found, builder.raw("SIBranchQuest"), dearer=False)
    builder.extend("SIBranchQuest", "SIBranch", PitBox="PitBox", People=["Brokk", "Asgrim", "Flavian", "Hallbera"],
                   Porter="Ketil", Innkeeper="01A66E", Merchant="01A672", Store="09CAF9", Meals="SICrewFood",
                   Tools="SICrewTools", Pickaxe=f"{PICKAXE:06X}", HerPickaxe=HERS)
    files = plugin.files()
    named = esp.foreign(esp.load(files[NAME]).records)
    check_scripts(files[NAME], scripts, {form: kind for form, (kind, _) in headers(data / "Skyrim.esm", named).items()})
    return files


def setUpModule():
    global DATA
    folder = tempfile.TemporaryDirectory()
    unittest.addModuleCleanup(folder.cleanup)
    DATA = Path(folder.name)
    (DATA / "Skyrim.esm").write_bytes(skyrim())


class RecordTests(unittest.TestCase):
    """What the shops add to the plugin. These tests run anywhere."""

    @classmethod
    def setUpClass(cls):
        cls.files = small_mod(DATA, declared(SCRIPTS))
        cls.rows = {row.name: row for row in esp.load(cls.files[NAME]).records}
        cls.found = shops.goods(DATA)

    def given(self, name="SIShopsQuest"):
        return esp.read_scripts(b"QUST", self.rows[name].first(b"VMAD"))

    def test_a_copy_differs_from_the_stock_thing_in_name_and_value_only(self):
        for number, name, thing, title, percent in shops.copies():
            row, stock = self.rows[name], self.found.records[thing]
            self.assertEqual((row.id, row.kind, row.text(b"FULL")), (0x01000000 | number, stock.kind, title))
            self.assertEqual(price_ext.value(row.grouped()), (price_ext.value(stock.fields) * percent + 50) // 100)
            self.assertEqual([tag for tag, _ in row.fields], list(stock.fields))
            same = [tag for tag, payload in row.fields if stock.fields[tag] == [payload]]
            self.assertEqual(set(stock.fields) - set(same), {b"EDID", b"FULL", b"DESC", b"DATA"} - (
                {b"DATA"} if percent == 100 else set()))
            self.assertEqual(row.first(b"DATA")[4:], stock.fields[b"DATA"][0][4:])

    def test_the_script_finds_each_copy_where_it_looks_for_it(self):
        """The list has an iron sword for each step, then steel swords and ingots without the first step."""
        copies = [int.from_bytes(row, "little") for tag, row in self.rows["SICopies"].fields if tag == b"LNAM"]
        steps = len(STEPS)
        for i, step in enumerate(STEPS):
            self.assertEqual(copies[i], self.rows[f"SIIronSword{step}"].id)
            if i:
                self.assertEqual(copies[steps - 1 + i], self.rows[f"SISteelSword{step}"].id)
                self.assertEqual(copies[2 * (steps - 1) + i], self.rows[f"SIIronIngot{step}"].id)
        self.assertEqual(len(copies), 3 * steps - 2)

    def test_every_sword_that_the_lists_can_bring_is_known(self):
        self.assertEqual(set(self.found.sold), {IRON_SWORD, STEEL_SWORD, RUNEBLADE})  # The rod is in no list

    def test_every_plain_piece_of_iron_and_steel_gets_scarce(self):
        self.assertEqual([len(set(those)) for those in (HARDWARE, ARROWS)], [26, 2])

    def test_the_mark_is_hidden_from_everybody(self):
        self.assertTrue(self.rows["SIShelfMark"].flags & shops.NOT_PLAYABLE)

    def test_smiths_pay_a_quarter_of_what_iron_has_risen(self):
        lines = price_ext.entries(self.rows["SIPrices"])
        self.assertEqual({line.point for line in lines}, {price_ext.SELL})
        for percent in (100, 114, 115, 200, 393, 600):
            factor = 1.0
            for line in lines:
                (_, asked), = line.player
                name, what, compare, limit, *_ = esp.read_condition(asked)
                self.assertEqual((name, what, compare), ("GetGlobalValue", self.rows["SIIronAt"].id, ">="))
                factor *= line.factor if percent >= limit else 1
                shop = [esp.read_condition(payload) for _, payload in line.merchant]
                self.assertEqual([(row[1], row[-1]) for row in shop], [
                    (number, number != shops.SMITHS[-1]) for number in shops.SMITHS])  # One of the three is enough
            step = max(step for step in STEPS if step <= percent)
            self.assertAlmostEqual(factor, 1 + (step - 100) / 400, places=5)

    def test_each_merchant_has_his_chest_and_adrianne_shares_ulfberths(self):
        quest = self.rows["SIShopsQuest"].id
        for i, (alias, (script,)) in enumerate(self.given().aliases):
            keeper, given = shops.KEEPERS[i], script.properties
            self.assertEqual((alias.number, given["Chest"], given["Lag"]), (i, keeper.chest, keeper.lag))
            self.assertEqual(given.get("Partner"), esp.AliasOf(quest, 0) if keeper.name == "Adrianne" else None)
        # The game does not start a quest whose people it cannot find. In an old save one of the five may be dead
        self.assertEqual([data for tag, data in self.rows["SIShopsQuest"].fields if tag == b"FNAM"],
                         [u32(esp.ANYHOW)] * len(shops.KEEPERS))

    def test_the_whole_mod_can_use_the_names(self):
        builder = Builder(SITE, invented())
        shops.Shops(builder, DATA)
        for name in ("SIShopsQuest", "SIIronAt", "SIShelfMark", "SIIronIngot600"):
            self.assertEqual(builder.raw(name), self.rows[name].id)

    def test_a_game_without_the_things_is_refused(self):
        with self.assertRaisesRegex(ValueError, "lacks 0D0001"):
            price_ext.goods(DATA / "Skyrim.esm", {INGOT, 0x0D0001}, shops.CHESTS, shops.SWORD_WORD)


@functools.lru_cache(maxsize=None)
def busy_game():
    """The simulated game with the engine's speed limit and its script locks, in which scripts can also let nobody in.

    Else the bank works off thirty days in no time, and whoever asks it meanwhile gets an answer at once. Skyrim has shown
    something else. On 26 December 2026 the bank needed 2 to 28 seconds for each of the last 37 days of the session days.
    After three days away the smith's shelf came after 1.9 and 6.7 seconds in two sessions. In a third one it got thinner
    three to eight seconds after the window had opened."""
    folder, usual = str(Path(rehearse.__file__).parents[1] / "fabric"), rehearse.FakeGame
    if folder not in sys.path:
        sys.path.append(folder)  # Behind everything else, because its modules have everyday names
    try:
        import sliced  # Puts its own game into rehearse
    finally:
        rehearse.FakeGame = usual

    class BusyGame(sliced.Sliced):
        def __init__(self, *args, **options):
            super().__init__(*args, **options)
            self.shut = {}  # Until which real second each script lets nobody in

        def close(self, seconds, *scripts):
            self.shut = {script.lower(): self.clocks["real"] + seconds for script in scripts}

        def load(self, scripts=None, running=0):
            game = super().load(scripts, running)
            game.shut = {script: until - self.clocks["real"] + running for script, until in self.shut.items()}
            return game

        def barred(self, thread):
            target = thread.call.target if thread.call else thread.frames[-1].instance if thread.frames else None
            closed = isinstance(target, Instance) and self.clocks["real"] < self.shut.get(target.key, 0)
            return closed or super().barred(thread)

    return BusyGame


class Street:
    """The small mod in a game, and a customer who goes from shop to shop."""

    def __init__(self, files, scripts, data=None, busy=False):
        """data is the Data folder of the game that the shops belong to. A call to the engine takes a frame. busy is for a
        busy_game()."""
        skyrim = (data or DATA) / "Skyrim.esm"
        with patch.object(rehearse, "FakeGame", busy_game() if busy else rehearse.FakeGame):
            made = rehearse.world(files, scripts, skyrim, frame=Fraction(16, 1000), clamp=data is not None)
        market.open_shops(made, skyrim)
        self.game = made.game
        self.branch["Tag"] = "town"  # Write a journal
        self.game.settle()
        self.give(GOLD, 20_000)

    def copy(self, game=None):
        """Another street that goes on from here, or in a game loaded from a save of this one."""
        twin = object.__new__(Street)
        twin.game = game or self.game.save()
        return twin

    @property
    def quest(self):
        return self.game.find("SIBranchQuest")

    @property
    def branch(self):
        return self.game.instance(self.quest, "SIBranch")

    @property
    def shops(self):
        return self.game.instance(self.game.find("SIShopsQuest"), "SIShops")

    @property
    def copies(self):
        return self.game.find("SICopies").forms

    def person(self, name):
        return self.game.forms[next(keeper.person for keeper in shops.KEEPERS if keeper.name == name)]

    def chest(self, name):
        return self.game.forms[next(keeper.chest for keeper in shops.KEEPERS if keeper.name == name)]

    def place(self, name):
        """A box, by the name of the property that holds it."""
        return self.branch[name]

    def thing(self, what):
        return self.game.find(what) if isinstance(what, str) else self.game.market.thing(self.game, what)

    def held(self, what, holder=None):
        return (holder or self.game.player).items.get(self.thing(what), 0)

    def give(self, what, count):
        """The customer finds something."""
        self.game.move(self.thing(what), count, None, self.game.player)

    def rob(self, what, box):
        """He takes all of it out of a box. Returns how many it were."""
        return self.game.rob(self.place(box), self.thing(what))

    def until(self, day, hour):
        """Day 0 is the eve of the first payday. Meanwhile no call takes time, because nobody is in a hurry."""
        frame, self.game.frame = self.game.frame, 0
        self.game.play(24 * day + Fraction(hour) - self.game.clocks["game"])
        self.game.frame = frame

    def away(self, days, busy):
        """The customer comes back after so many days, and for the first seconds the bank lets nobody in."""
        self.game.leave()
        self.game.jump(24 * days)
        self.game.close(busy, "SIBranch")

    def prices(self, swords, iron):
        """Both prices for today and for all days before, as in a long shortage. The reference knows nothing of it."""
        self.branch["swordAt"], self.branch["ironAt"] = swords, iron
        self.shops["swordDays"][:], self.shops["ironDays"][:] = [swords] * 16, [iron] * 16
        self.game.find("SIIronAt").value = float(iron)

    def speak(self, name, wait=1.5):
        """He goes to a merchant and speaks to him."""
        game, person = self.game, self.person(name)
        if game.player.cell is not person.cell:
            game.player.arrive(game, person.cell, person.position)
            linger(game, 1)
        person.Activate(game, game.player)
        linger(game, wait)

    def look(self, name, wait=1):
        """He asks for the goods."""
        window = Window(self.game, self.person(name))
        linger(self.game, wait)
        return window

    def on_offer(self, title):
        """How many of these the open window has, and what one costs, or None."""
        offer = self.game.window.find(title)
        return offer and (offer.count, offer.price)

    def leave(self, wait=3):
        """He closes the window, if it is open, and says goodbye."""
        game = self.game
        if game.window and game.window.open:
            game.window.close()
            linger(game, Fraction(1, 2))
        if game.talk:
            game.talk.leave()
        linger(game, wait)

    def visit(self, name):
        """He comes, looks at the goods and goes far away. Returns what was on offer, as {title: (count, price)}."""
        self.speak(name)
        offers = {offer.title: (offer.count, offer.price) for offer in self.look(name).offers}
        self.leave()
        self.game.leave()
        return offers

    def faults(self):
        """Everything wrong once the customer has gone and all scripts have ended."""
        game, row, copies, found = self.game, self.branch, set(self.copies), []
        found += [f"{thread} goes on" for thread in game.threads]
        found += [f"{thing} keeps {held}" for thing in game.names.values()
                  if (held := copies & getattr(thing, "items", {}).keys())]
        if self.place("Desk").items:
            found.append(f"on the desk lies {self.place('Desk').items}")
        if self.held(GOLD, self.place("ForgeBox")):
            found.append("coin lies in the smith's crate")
        game.call(self.quest, "Refresh")
        for box, what, booked in (("VaultBox", GOLD, "vault"), ("MineBox", GOLD, "mine"),
                                  ("ForgeBox", INGOT, "forgeIron"), ("ForgeBox", IRON_SWORD, "forgeSword")):
            if self.held(what, self.place(box)) != max(0, row[booked]):
                found.append(f"{self.held(what, self.place(box))} in {box}, but {booked} is {row[booked]}")
        game.audit()
        return found

    def differences(self):
        """Where the journal of the town leaves the reference, up to the next evening."""
        self.until(self.game.day + 1, 21)
        rows = [*self.game.closed_logs, *self.game.logs.items()]
        log = "\n".join(line for name, lines in rows if name == "skyrimindustry" for line in lines)
        return journal.replay(journal.rows(log)).get("town", ["no journal"])


def dear(worth, step=100, speech=15):
    """What the window asks for a thing of this worth at so many percent."""
    return price_ext.shown((worth * step + 50) // 100, price_ext.factors(speech)[0])


def nearest(percent):
    return min(reversed(STEPS), key=lambda step: abs(step - percent))


def roam(town, seed, busy=False):
    """A customer who does as he likes for some days. Returns how many windows he saw, or raises what is wrong.

    He buys, sells his loot until the merchant is broke, looks at the goods several times, goes from one merchant to the
    next at once, and somebody empties the smith's crate meanwhile. One in four trades faster than anybody can. busy lets
    the bank shut its door again and again meanwhile.
    """
    dice, game, player = random.Random(seed), town.game, town.game.player
    quick, copies, windows = seed % 4 == 3, town.copies, 0
    game.clamp = quick  # The merchant can have spent the smith's coin on his loot before the script fetches it
    rack, ordinary = copies[:len(STEPS)], {town.thing(number) for number in (IRON_SWORD, STEEL_SWORD, INGOT)}
    player.values[market.MERCHANT] = float(dice.random() < 0.3)
    player.values["speechcraft"] = dice.choice((15.0, 20.0, 45.0, 100.0))
    for what, count in ((JACKET, 200), (INGOT, 60), (IRON_SWORD, 5), (HARDWARE[0], 5)):
        town.give(what, count)

    def hesitate(*seconds):
        linger(game, dice.choice((0.05, 0.12, 0.3) if quick else seconds))

    def trade(window):
        chance, offers = dice.random(), [offer for offer in window.offers if offer.thing in copies]
        if chance < 0.5 and offers:
            offer = dice.choice(offers)
            window.buy(offer, dice.randint(1, offer.count))
        elif chance < 0.7 and window.offers:
            window.buy(dice.choice(window.offers))
        elif chance < 0.9:
            for _ in range(dice.randint(1, 5)):
                if offer := window.find(town.thing(JACKET).title, window.goods):
                    window.sell(offer)
                hesitate(0.6)
        elif window.goods:
            offer = dice.choice(window.goods)
            window.sell(offer, dice.randint(1, offer.count))

    for hour in (Fraction(25, 2), 14, 16):  # Between noon and six nothing happens at the smithy by itself
        town.until(game.day + dice.choice((0, 1, 2)), hour)
        game.call(town.quest, "Refresh")
        books, deals, moves, stolen = town.branch, len(game.market.deals), len(game.journal), 0
        swords, purse = books["forgeSword"], books["forge"]
        for name in dice.choices([keeper.name for keeper in shops.KEEPERS], k=dice.choice((1, 1, 2))):
            if busy:
                game.close(dice.choice((0, 3, 9, 20)), "SIBranch")
            town.speak(name, dice.choice((1.2, 2, 4)))
            for _ in range(dice.choice((1, 1, 2))):
                window, windows = town.look(name, dice.choice((0.7, 1, 2))), windows + 1
                if dice.random() < 0.15:
                    stolen += town.rob(IRON_SWORD, "ForgeBox")
                for _ in range(dice.randint(0, 5)):
                    trade(window)
                    hesitate(0.6, 0.8, 1.5)
                window.close()
                linger(game, dice.choice((0.3, 0.6, 1.5)))
            game.talk.leave()
            linger(game, dice.choice((0.1, 0.5, 1, 1.3, 1.6, 2, 3)))
        linger(game, 40 if busy else 12)
        found = town.faults()
        deals = game.market.deals[deals:]
        sold, paid = (sum(deal[i] for deal in deals if deal.thing in rack) for i in (2, 3))
        if books["forgeSword"] != swords - sold - stolen:
            found.append(f"{sold} swords sold and {stolen} stolen, {swords} before and {books['forgeSword']} now")
        if books["forge"] != purse + paid and not quick:
            found.append(f"the smith got {books['forge'] - purse} for swords for which {paid} was paid")
        # Each ordinary thing that a script has made stands for a copy that it took
        made = sum(move.count for move in game.journal[moves:]
                   if move.source is None and move.target is player and move.item in ordinary)
        made -= sum(deal.count for deal in deals if market.loose(deal.holder) and deal.thing in ordinary)
        taken = sum(move.count for move in game.journal[moves:] if move.source is player and move.item in copies
                    and move.target in (None, town.place("Desk")))
        if made != taken:
            found.append(f"{made} ordinary things for {taken} copies")
        if found:
            raise AssertionError("; ".join(found))
        game.leave()
    return windows


# How many iron swords Ulfberth has at eleven in the morning, and what he asks for one, after the strongbox was emptied
# on the eve of the first payday. The customer has a speech of 15
CALENDAR = {
    1: (10, 78), 4: (10, 78), 5: (10, 102), 6: (10, 118), 7: (10, 155), 8: (10, 180), 9: (10, 202), 10: (5, 233),
    11: (2, 273), 12: (2, 311), 13: (2, 311), 14: (2, 388), 18: (2, 388), 22: (2, 388), 23: (2, 311), 26: (2, 311),
    28: (2, 273), 30: (2, 233), 34: (2, 202), 38: (4, 155), 42: (8, 137), 46: (10, 118), 54: (10, 78)}
INGOTS = {1: 22, 8: 50, 9: 65, 54: 22}  # What an ingot costs on some of these days
DAYS = 5, 6, 7, 10, 14, 24, 38  # Mornings on which the tests begin
SWORDS = {"Iron Sword", "Steel Sword", f"stock {RUNEBLADE:06X}"}


@functools.lru_cache(maxsize=None)
def beginnings():
    """The compiled scripts, a street on an ordinary day, and one at eleven in the morning on days after a robbery."""
    scripts = rehearse.compiled(SCRIPTS)
    quiet, mornings = Street(small_mod(DATA, scripts), scripts), {}
    quiet.until(0, 11)
    town = quiet.copy()
    town.until(0, 23)
    town.rob(GOLD, "VaultBox")
    for day in DAYS:
        town.until(day, 11)
        mornings[day] = town.copy()
    mornings["busy"] = Street(small_mod(DATA, scripts), scripts, busy=True)  # The sixth day once more
    mornings["busy"].until(0, 23)
    mornings["busy"].rob(GOLD, "VaultBox")
    mornings["busy"].until(6, 11)
    return scripts, quiet, mornings


class Played(unittest.TestCase):
    """What needs the compiled scripts. Every test begins with a copy of quiet or of one of the mornings."""

    @classmethod
    def setUpClass(cls):
        if not creation_kit():
            raise unittest.SkipTest("needs the Creation Kit's compiler and script sources")
        cls.scripts, cls.quiet, cls.mornings = beginnings()

    def right(self, town):
        """Nothing is left behind, and the books are those of the reference."""
        self.assertEqual(town.faults(), [])
        self.assertEqual(town.differences(), [])


class StoryTests(Played):
    """A robbed payroll, as a customer finds it in the shops."""

    def test_the_calendar_in_the_window(self):
        town, walls = self.quiet.copy(), [self.quiet.game.forms[rack].name for rack in RACKS]
        town.until(0, 23)
        town.rob(GOLD, "VaultBox")
        for day, expected in CALENDAR.items():
            town.until(day, 11)
            with self.subTest(day=day):
                offers = town.visit("Ulfberth")
                self.assertEqual(offers["Iron Sword"], expected)
                self.assertEqual(offers["Iron Ingot"][1], INGOTS.get(day, offers["Iron Ingot"][1]))
                # One weapon is missing on the walls from 130 percent on, and one more every twenty percent
                missing = sum(town.game.find(wall).disabled for wall in walls)
                self.assertEqual(missing, min(6, max(0, (town.branch["swordAt"] - 110) // 20)))
                self.assertEqual(town.faults(), [])
        self.assertEqual(town.differences(), [])

    def test_other_merchants_follow_later_and_run_out(self):
        """Eorlund a day later, with one sword of his own. Belethor and the Huntsman after two days, and from twice the
        usual price on they have none."""
        town = self.mornings[7].copy()
        self.assertEqual(town.visit("Eorlund")["Steel Sword"], (1, dear(45, 150)))
        self.assertEqual(town.visit("Elrindir")["Steel Sword"], (1, dear(45, 130)))
        town.until(9, 11)
        self.assertEqual(town.visit("Eorlund")["Steel Sword"], (1, 323))
        for name in ("Belethor", "Elrindir"):
            self.assertFalse(SWORDS & town.visit(name).keys())
        self.right(town)

    def test_whoever_waits_for_days_finds_the_shops_of_somebody_who_walks_about(self):
        """After a wait all clocks ring together, and the town needs a moment to catch up."""
        ends = []
        for spend in (lambda town: town.until(town.game.day + 1, 11), lambda town: (town.game.wait(24), linger(
                town.game, 60))):
            town = self.mornings[7].copy()
            for _ in range(3):
                spend(town)
            ends.append([town.visit(name) for name in ("Eorlund", "Belethor", "Elrindir")])
        self.assertEqual(ends[0], ends[1])
        self.assertEqual(ends[0][0]["Steel Sword"], (1, dear(45, 260)))

    def test_every_step_of_both_prices_reaches_the_window(self):
        for step in STEPS:
            town = self.quiet.copy()
            town.prices(step, step)
            with self.subTest(step=step):
                self.assertEqual(town.visit("Ulfberth")["Iron Sword"], (10, dear(25, step)))
                offers = town.visit("Eorlund")
                self.assertEqual(offers["Steel Sword"], (1, dear(45, step)))
                left = 20 if step == 100 else 20 * (700 - step) // (6 * step)  # Of twenty ingots
                self.assertEqual(offers.get("Iron Ingot"), (left, dear(7, step)) if left else None)
                self.assertEqual(town.faults(), [])

    def test_everything_else_of_iron_gets_fewer_and_keeps_its_price(self):
        for day in (5, 7, 10, 14, 38):
            town = self.mornings[day].copy()
            town.speak("Ulfberth")
            window = Window(town.game, town.person("Ulfberth"))
            chest, before = window.chest, dict(window.chest.items)  # What the refill has just brought
            linger(town.game, 1)
            iron = nearest(town.branch["ironAt"])
            for kinds, less in ((HARDWARE, iron // 100), (ARROWS, iron // 5)):
                for thing in map(town.thing, kinds):
                    left = max(0, before.get(thing, 0) - (less if iron >= 150 else 0))
                    self.assertEqual(chest.items.get(thing, 0), left, (day, thing))
            self.assertTrue(all(offer.price == dear(offer.thing.price) for offer in window.offers))
            town.leave()
            self.assertEqual(town.faults(), [])

    def test_hallberas_pickaxe_is_for_sale_once_and_then_gone(self):
        """She sells it after ten on the fifth day. The game hangs it on Belethor's belt when the customer comes in."""
        town = self.mornings[5].copy()
        hers, belethor = town.thing(HERS), town.person("Belethor")
        self.assertEqual((town.held(HERS, town.game.person("Hallbera")), town.held(HERS, belethor)), (0, 1))
        town.speak("Belethor", wait=0)
        self.assertEqual(belethor.worn, [hers])
        linger(town.game, 1)
        window = town.look("Belethor")
        found = [offer for offer in window.offers if offer.thing is hers]
        self.assertEqual([offer[2:] for offer in found], [(belethor, 1, 16)])
        self.assertEqual(window.buy(found[0]), 16)
        town.leave()
        self.assertEqual([thing for thing in town.game.names.values() if hers in getattr(thing, "items", {})],
                         [town.game.player])
        self.assertNotIn("Hallbera's Pickaxe", town.visit("Belethor"))
        self.right(town)

    def test_a_plain_pickaxe_comes_off_his_belt_as_well(self):
        """Hallbera sells one like that if somebody has kept her own."""
        town = self.quiet.copy()
        town.game.move(town.thing(PICKAXE), 1, None, town.person("Belethor"))
        self.assertEqual(town.visit("Belethor")[town.thing(PICKAXE).title], (1, 16))

    def test_without_dear_copies_goods_only_get_fewer(self):
        """The way out if a price ever goes wrong. The swords of our own rack stay in the crate then."""
        town = Street(small_mod(DATA, self.scripts, dearer=False), self.scripts)
        town.until(0, 23)
        town.rob(GOLD, "VaultBox")
        for day, ingots in ((1, 28), (7, 11), (14, 3)):
            town.until(day, 11)
            offers = town.visit("Ulfberth")
            self.assertEqual((offers["Steel Sword"], offers["Iron Ingot"]), ((1, 140), (ingots, 22)))
            self.assertNotIn("Iron Sword", offers)
            self.assertEqual(town.faults(), [])
        self.assertEqual(town.differences(), [])


    def test_everything_else_of_iron_can_be_left_alone(self):
        with patch.object(shops, "HARDWARE", ()), patch.object(shops, "ARROWS", ()):
            town = Street(small_mod(DATA, self.scripts), self.scripts)
        town.until(0, 11)
        town.prices(350, 350)
        town.speak("Ulfberth")
        window = Window(town.game, town.person("Ulfberth"))
        before = dict(window.chest.items)  # What the refill has just brought
        linger(town.game, 1)
        self.assertEqual(town.on_offer("Iron Sword"), (10, dear(25, 350)))
        for thing in map(town.thing, (*HARDWARE, *ARROWS)):
            self.assertEqual(window.chest.items.get(thing), before.get(thing))
        town.leave()
        self.assertEqual(town.faults(), [])


class OwnershipTests(Played):
    """Nothing that a player has bought, made or improved is taken from him, hidden or made worse."""

    def test_a_weapon_from_the_wall_that_he_has_bought_never_vanishes(self):
        """It is still the same thing, in his bag and later on a wall at home. The others come back when all is well."""
        for at_home in (False, True):
            town = self.quiet.copy()
            town.speak("Ulfberth")
            window = town.look("Ulfberth")
            walls = [town.game.forms[rack] for rack in RACKS]
            window.buy(next(offer for offer in window.offers if offer.holder is walls[0]))
            town.leave()
            town.game.leave()
            if at_home:  # He has hung it up there
                walls[0].carried, walls[0].cell = False, town.game.player.cell
            for swords, gone in ((600, [False] + [True] * 5), (100, [False] * 6)):
                town.prices(swords, 100)
                town.game.play(4)
                self.assertEqual([wall.disabled for wall in walls], gone)

    def test_nothing_on_the_walls_comes_or_goes_before_his_eyes(self):
        town = self.quiet.copy()
        walls = [town.game.forms[rack] for rack in RACKS]
        for swords, gone in ((600, True), (100, False)):
            town.speak("Ulfberth")
            town.leave()
            town.prices(swords, 100)
            town.game.play(4)
            self.assertEqual({wall.disabled for wall in walls}, {not gone})
            town.game.leave()
            town.game.play(4)
            self.assertEqual({wall.disabled for wall in walls}, {gone})

    def test_a_better_piece_that_he_sells_stays_as_good_as_it_is(self):
        """In the game the empty entry of a kind that is sold out would turn it plain. In bad times such kinds are the
        rule, so while the window is open no entry of what the script has taken may be empty."""
        swords = set(shops.goods(DATA).sold)
        for day in (7, 10, 14):
            for keeper in shops.KEEPERS:
                town = self.mornings[day].copy()
                town.speak(keeper.name)
                empty = {thing.id for thing in town.look(keeper.name).chest.empty}
                asks, iron = (nearest(town.shops[days][(day - keeper.lag) % 16]) for days in ("swordDays", "ironDays"))
                taken = (swords if asks > 100 else set()) | (set(HARDWARE) if iron >= 150 else set())
                self.assertFalse(empty & taken, (day, keeper.name))
                town.leave()


class SceneTests(Played):
    """What the random customers below hardly ever do."""

    def test_the_smith_is_paid_although_the_merchant_spends_all_his_coin_on_loot(self):
        """Once with one dear sword, and once with ten on a quiet day."""
        for town, count, price in ((self.mornings[10].copy(), 1, 233), (self.quiet.copy(), 10, 78)):
            purse, rack, chest = town.branch["forge"], town.branch["forgeSword"], town.chest("Ulfberth")
            town.give(JACKET, 60)
            town.speak("Ulfberth")
            window = town.look("Ulfberth")
            self.assertEqual(window.buy(window.find("Iron Sword"), count), count * price)
            linger(town.game, 1)
            while town.held(GOLD, chest):
                window.sell(window.find(town.thing(JACKET).title, window.goods))
                linger(town.game, 0.6)
            town.leave()
            self.assertEqual((town.branch["forge"], town.branch["forgeSword"]), (purse + count * price, rack - count))
            self.assertEqual(town.held(IRON_SWORD), count)
            self.right(town)

    def test_the_perk_merchant_does_not_show_the_mark(self):
        """With it the window shows everything that has a name. A second window in the same talk has the same shelf."""
        town = self.quiet.copy()
        town.game.player.values[market.MERCHANT] = 1.0
        town.speak("Ulfberth")
        for _ in range(2):
            window = town.look("Ulfberth")
            self.assertEqual((town.held("SIShelfMark", window.chest), town.on_offer("Mark")), (1, None))
            self.assertEqual([offer.count for offer in window.offers if offer.thing in town.copies], [10])
            window.close()
            linger(town.game, 1)
        town.leave()
        self.right(town)

    def test_he_sells_a_dear_sword_back_before_it_has_been_exchanged(self):
        """He is quicker than the script, which is at another place of its work each time. He gets no sword for it."""
        kept = 0
        for turns in range(60):
            town = self.mornings[7].copy()
            rack = town.branch["forgeSword"]
            town.speak("Ulfberth")
            window = town.look("Ulfberth")
            window.buy(window.find("Iron Sword"))
            for _ in range(turns):
                if not town.game.turn():
                    town.game.pass_time()
            offer = next((offer for offer in window.goods if offer.thing in town.copies), None)
            if offer:
                window.sell(offer)
            town.leave()
            self.assertEqual((town.held(IRON_SWORD), town.branch["forgeSword"]), (0, rack) if offer else (1, rack - 1))
            self.assertEqual(town.faults(), [])
            kept += not offer
        self.assertIn(kept, range(5, 55))

    def test_the_captain_fetches_his_swords_while_the_two_are_talking(self):
        """The customer buys all that he was shown. What the smith no longer has he owes, and makes later."""
        for town in (self.quiet.copy(), self.mornings[7].copy()):
            town.until(town.game.day, 17.95)
            town.speak("Ulfberth", wait=60)
            self.assertGreater(town.game.clocks["game"] % 24, 18)
            window = town.look("Ulfberth")
            window.buy(window.find("Iron Sword"), 10)
            town.leave()
            self.assertEqual(town.held(IRON_SWORD), 10)
            self.right(town)

    def test_somebody_empties_the_crate_during_the_talk(self):
        town = self.mornings[7].copy()
        town.speak("Ulfberth")
        self.assertEqual(town.rob(IRON_SWORD, "ForgeBox"), 10)
        window = town.look("Ulfberth")
        purse, paid = town.branch["forge"], window.buy(window.find("Iron Sword"), 10)
        town.leave()
        self.assertEqual((town.branch["forge"], town.branch["forgeSword"]), (purse + paid, -10))
        self.right(town)

    def test_the_window_comes_late_and_nobody_reports_a_talk(self):
        town = self.mornings[7].copy()
        smith = town.person("Ulfberth")
        town.game.player.arrive(town.game, smith.cell, smith.position)
        town.game.tell(smith, "OnActivate", town.game.player)
        linger(town.game, 5)
        town.look("Ulfberth")
        self.assertEqual(town.on_offer("Iron Sword"), (10, 155))
        town.leave()
        self.right(town)

    def test_he_speaks_to_the_same_merchant_again_at_once(self):
        for seconds in (0.1, 0.4, 0.8, 1, 1.2, 1.4, 1.6, 2):
            with self.subTest(seconds=seconds):
                town = self.mornings[7].copy()
                town.speak("Ulfberth")
                town.look("Ulfberth")
                town.leave(wait=seconds)
                town.speak("Ulfberth")
                town.look("Ulfberth")
                self.assertEqual(town.on_offer("Iron Sword"), (10, 155))
                town.leave()
                self.assertEqual(town.faults(), [])

    def test_two_who_share_a_chest_take_nothing_twice(self):
        """Adrianne shares Ulfberth's chest and his notes. Until the next refill it stays as it was left before."""
        town = self.mornings[6].copy()
        town.visit("Ulfberth")
        before = dict(town.chest("Ulfberth").items)
        self.assertEqual(town.visit("Adrianne")["Iron Sword"], (10, 118))
        town.visit("Ulfberth")
        self.assertEqual(town.chest("Ulfberth").items, before)
        self.right(town)

    def test_when_the_bad_times_are_over_everything_is_ordinary_again(self):
        """What was kept back in the last days of the shortage goes into the chest as an ordinary thing."""
        town = self.mornings[10].copy()
        chest = town.chest("Eorlund")

        def inside():
            return [town.held(what, chest) for what in ("SIShelfMark", STEEL_SWORD, INGOT)]

        left, _ = town.visit("Eorlund")["Iron Ingot"]
        self.assertEqual(inside(), [1, 0, 0])
        town.prices(100, 100)
        self.assertEqual(town.visit("Eorlund")["Steel Sword"], (1, 140))
        self.assertEqual(inside(), [0, 1, left])
        self.assertEqual(town.faults(), [])

    def test_a_fishing_rod_is_no_sword(self):
        """Official content puts one into a trader's chest, and it carries the same keyword."""
        for swords in (0, 1):
            town = self.mornings[7].copy()  # With the price of the fifth day, on which a trader keeps one sword
            town.speak("Belethor")
            window = Window(town.game, town.person("Belethor"))
            chest = window.chest
            for thing in [thing for thing in chest.items if shops.SWORD_WORD in thing.words]:
                town.game.move(thing, chest.items[thing], chest, None)
            town.game.move(town.thing(ROD), 1, None, chest)
            if swords:
                town.game.move(town.thing(IRON_SWORD), 1, None, chest)
            chest.rolled = frozenset()
            linger(town.game, 1)
            self.assertEqual(town.on_offer(town.thing(ROD).title), (1, dear(10)))
            self.assertEqual(town.on_offer("Steel Sword"), (1, dear(45, 130)) if swords else None)
            town.leave()
            self.assertEqual(town.faults(), [])

    def test_the_window_can_open_at_any_moment_after_the_first_word(self):
        """The refill then falls into the middle of the work, and the shelf is laid once more."""
        for wait in range(0, 60, 2):
            town = self.mornings[6].copy()
            town.speak("Ulfberth", wait=wait / 100)
            chest, before = town.chest("Ulfberth"), dict(town.look("Ulfberth", wait=0).chest.items)
            linger(town.game, 0.5)
            self.assertEqual(town.on_offer("Iron Sword"), (10, 118), wait)
            for number in HARDWARE:  # One piece of each kind is gone, or two if the refill came before that work
                self.assertGreaterEqual(town.held(number, chest), before.get(town.thing(number), 0) - 2, wait)
            town.leave()
            self.assertEqual(town.faults(), [], wait)

    def test_a_save_in_the_middle_of_a_talk(self):
        for moment in range(1, 60, 2):
            name = ("Ulfberth", "Eorlund", "Adrianne")[moment % 3]
            town = self.mornings[14].copy()
            town.speak(name, wait=moment / 30)
            town = town.copy(town.game.load())
            town.game.talk.leave()  # After loading nobody talks any more
            linger(town.game, 12)
            self.assertEqual(town.faults(), [], (moment, name))
            self.assertGreater(max(price for title, (_, price) in town.visit(name).items() if title in SWORDS), 300)
            self.assertEqual(town.faults(), [], (moment, name))

    def test_a_talk_that_was_lost_does_not_close_the_shops(self):
        """Skyrim throws running scripts away when too much is going on. After six hours the next customer is served."""
        town = self.mornings[7].copy()
        town.speak("Ulfberth")
        for thread in list(town.game.threads):
            town.game.end(thread)
        town.leave()
        town.game.leave()
        town.until(7, 18.5)
        self.assertEqual(town.visit("Ulfberth").get("Iron Sword"), (town.branch["forgeSword"], 155))
        self.right(town)

    def test_iron_sold_in_the_ordinary_window_helps_the_smith(self):
        town = self.mornings[14].copy()
        town.give(INGOT, 30)
        needed = 20 - town.branch["forgeIron"]
        town.speak("Ulfberth")
        window = town.look("Ulfberth")
        window.sell(window.find("Iron Ingot", window.goods), 30)
        town.leave()
        self.assertEqual(town.faults(), [])
        self.assertEqual((town.branch["forgeIron"], town.held(INGOT, town.chest("Ulfberth"))), (20, 30 - needed))
        self.assertEqual(town.differences(), [])

    def test_nobody_trades_who_is_no_merchant_or_not_in_his_shop(self):
        town = self.quiet.copy()
        smith, innkeeper = town.person("Ulfberth"), town.game.forms[0x01A66E]
        smith.cell = innkeeper.cell
        for person in (smith, innkeeper):
            with self.assertRaisesRegex(ValueError, "no merchant or not in his shop"):
                Window(town.game, person)

    def test_a_script_opens_the_window_and_the_customer_without_a_keyboard_does_his_errand(self):
        town = self.mornings[5].copy()
        game, belethor = town.game, town.person("Belethor")
        game.market.names = "Iron Sword", "Hallbera's Pickaxe"
        errand = town.thing(BREAD)
        errand.title = robot.ERRAND
        for pieces, bought in ((3, 0), (4, 1)):  # Only look, then buy the second one
            town.give(BREAD, pieces - town.held(BREAD))
            town.speak("Belethor")
            belethor.ShowBarterMenu(game)
            linger(game, 8)
            self.assertTrue(game.window.open)
            self.assertEqual(town.held(HERS), 0)
            linger(game, 1)
            self.assertEqual(town.held(HERS), bought)
            linger(game, 3)
            self.assertFalse(game.window.open)
            town.leave()
        self.right(town)


class BusyBankTests(Played):
    """After days away the bank works them off and answers nobody. No counter waits for it."""

    def rows(self, town):
        """What the open window shows, and what really lies in the chest."""
        window = town.game.window
        return [(offer.title, offer.count, offer.price) for offer in window.offers], dict(window.chest.items)

    def asks(self, town):
        """What an iron sword costs by the books of the bank."""
        return dear(25, nearest(town.branch["swordAt"]))

    def test_no_row_moves_once_the_window_is_open(self):
        """The first window after two days fills the chest again, so the shelf is laid once more within half a second.
        From then on everything stays where it is, whenever the bank comes back."""
        for days in (1, 2, 3, 5, 7, 14, 30, 60):
            for busy in (0, 3, 8, 16):
                with self.subTest(days=days, busy=busy):
                    town = self.mornings["busy"].copy()
                    town.away(days, busy)
                    town.speak("Ulfberth", wait=1)
                    town.look("Ulfberth", wait=Fraction(1, 2))
                    before = self.rows(town)
                    self.assertIsNotNone(town.on_offer("Iron Sword"))
                    for _ in range(40):
                        linger(town.game, Fraction(1, 2))
                        self.assertEqual(self.rows(town), before)
                    town.leave()
                    linger(town.game, 20)
                    self.assertEqual(town.faults(), [])

    def test_the_shelf_is_right_as_soon_as_the_bank_is_back(self):
        """If that is before the window opens, then in this window, and else in the next one of the same talk."""
        town = self.mornings["busy"].copy()
        old = self.asks(town)
        for busy in (2, 12):
            with self.subTest(busy=busy):
                town = self.mornings["busy"].copy()
                town.away(5, busy)
                town.speak("Ulfberth", wait=6)
                town.look("Ulfberth")
                self.assertEqual(town.on_offer("Iron Sword")[1], self.asks(town) if busy == 2 else old)
                linger(town.game, 10)
                town.game.window.close()
                linger(town.game, 5)
                self.assertGreater(self.asks(town), 1.5 * old)
                for _ in range(2):  # Once more in this talk, and then in the next one
                    town.look("Ulfberth")
                    self.assertEqual(town.on_offer("Iron Sword"), (town.branch["forgeSword"], self.asks(town)))
                    town.leave()
                    town.speak("Ulfberth")
                town.leave()
                self.assertEqual(town.faults(), [])

    def test_no_old_price_is_written_down_for_the_days_away(self):
        """Eorlund feels it a day later and Belethor two. So both ask what a sword cost while nobody was there."""
        town, other = self.mornings["busy"].copy(), self.mornings["busy"].copy()
        for day in range(7, 12):
            other.until(day, 11)
        town.away(5, 8)
        town.speak("Eorlund", wait=1)
        town.leave()
        linger(town.game, 30)
        self.assertGreater(other.visit("Eorlund")["Steel Sword"][1], dear(45, nearest(118)))
        self.assertGreaterEqual(town.visit("Eorlund")["Steel Sword"][1], other.visit("Eorlund")["Steel Sword"][1])

    def test_a_bank_that_answers_nobody_is_asked_again(self):
        """Not by threads that wait for it. The first ring of the clock asks, and after that the one timer of the shops."""
        town = self.mornings["busy"].copy()
        linger(town.game, 1)
        town.branch["busy"] = True  # Somebody has the books
        for _ in range(5):
            town.game.jump(24)
            linger(town.game, Fraction(1, 10))
        for _ in range(12):
            linger(town.game, 1)
            self.assertLessEqual(sum(str(thread).startswith("<SIShops") for thread in town.game.threads), 2)
        self.assertTrue(town.shops["looks"])
        before = town.shops["swordDays"][town.shops["lastDay"] % 16]
        town.branch["busy"] = False
        linger(town.game, 10)
        self.assertFalse(town.shops["looks"])
        self.assertEqual(town.shops["lastDay"], town.game.day)
        self.assertEqual(town.shops["swordDays"][town.shops["lastDay"] % 16], town.branch["swordAt"])
        self.assertGreater(town.branch["swordAt"], before)
        self.assertEqual(town.faults(), [])

    def test_whoever_buys_meanwhile_gets_an_ordinary_sword_at_once_and_the_smith_his_coin_later(self):
        """Not more than was paid for the sword, whatever else goes over the counter while the bank is busy."""
        town = self.mornings["busy"].copy()
        town.away(1, 25)
        town.speak("Ulfberth", wait=1)
        window = town.look("Ulfberth")
        rack, purse = town.held(IRON_SWORD, town.place("ForgeBox")), None
        paid = window.buy(window.find("Iron Sword"), 3)
        linger(town.game, 1)
        self.assertEqual((town.held(IRON_SWORD), sum(town.held(thing.id) for thing in town.copies)), (3, 0))
        window.buy(max((offer for offer in window.offers if offer.holder is window.chest and offer.thing not in
                        town.copies), key=lambda offer: offer.price))
        linger(town.game, 1)
        self.assertEqual(town.held(GOLD, town.place("ForgeBox")), paid)
        town.leave(wait=1)
        town.speak("Adrianne", wait=1)  # At once, and she sells from the same crate. The bank is still busy
        town.look("Adrianne")
        self.assertLess(town.branch["hour"], 24 * 6 + 11)
        self.assertEqual(town.on_offer("Iron Sword")[0], rack - 3)
        town.leave()
        linger(town.game, 25)
        self.assertEqual(town.held(GOLD, town.place("ForgeBox")), 0)
        self.assertEqual(town.faults(), [])
        self.assertEqual(town.differences(), [])

    def test_a_save_while_the_bank_is_hearing_of_a_sale(self):
        for moment in range(0, 24, 3):
            with self.subTest(moment=moment):
                town = self.mornings["busy"].copy()
                town.away(1, 12)
                town.speak("Ulfberth", wait=1)
                window = town.look("Ulfberth")
                window.buy(window.find("Iron Sword"), 2)
                linger(town.game, 1)
                town.leave(wait=moment / 2)
                town = town.copy(town.game.load())
                linger(town.game, 40)
                self.assertEqual(town.faults(), [])
                self.assertEqual([town.shops[name] for name in ("taken", "paid", "telling")], [0, 0, 0])
                self.assertEqual(town.branch["swordsBought"], 2)

    def test_the_first_talk_after_an_update_does_not_wait_either(self):
        """An older save knows neither the desk nor the crate of the bank. So nothing of ours lies there until it has said
        where they are, and then everything is as always."""
        town = self.mornings["busy"].copy()
        for name in ("desk", "crate", "trader", "hers", "others"):
            town.shops[name] = None
        town.away(1, 12)
        town.speak("Ulfberth", wait=1)
        town.look("Ulfberth", wait=Fraction(1, 2))
        before = self.rows(town)
        self.assertIsNone(town.on_offer("Iron Sword"))
        for _ in range(30):
            linger(town.game, Fraction(1, 2))
            self.assertEqual(self.rows(town), before)
        town.game.window.close()
        linger(town.game, 2)
        town.look("Ulfberth")
        self.assertEqual(town.on_offer("Iron Sword"), (town.branch["forgeSword"], self.asks(town)))
        town.leave()
        self.assertEqual(town.faults(), [])

    def test_a_sale_whose_thread_was_lost_is_told_once_more(self):
        """Skyrim throws running scripts away when too much is going on. If the coin still lies in the crate, the bank has
        not heard of the sale. If not, it has, and only the note is left."""
        for heard in (False, True):
            with self.subTest(heard=heard):
                town = self.mornings["busy"].copy()
                if heard:
                    town.shops["telling"] = 2
                else:
                    town.away(1, 25)
                    town.speak("Ulfberth", wait=1)
                    window = town.look("Ulfberth")
                    window.buy(window.find("Iron Sword"), 2)
                    linger(town.game, 1)
                    town.leave(wait=1)
                    self.assertEqual((town.shops["taken"], town.shops["telling"]), (0, 2))
                    for thread in [one for one in town.game.threads if str(one).startswith("<SIShops")]:
                        town.game.end(thread)
                    linger(town.game, 30)
                town.game.leave()
                town.until(town.game.day, 22)
                self.assertEqual((town.shops["telling"], town.branch["swordsBought"]), (0, 0 if heard else 2))
                self.assertEqual(town.visit("Ulfberth")["Iron Sword"][0], town.branch["forgeSword"])
                self.assertEqual(town.faults(), [])
                self.assertEqual(town.differences(), [])

    def test_twenty_customers_who_do_as_they_like_while_the_bank_comes_and_goes(self):
        for seed in range(20):
            with self.subTest(seed=seed):
                town = self.mornings["busy"].copy()
                roam(town, seed, busy=True)
                self.assertEqual(town.differences(), [])


class NeighbourTests(unittest.TestCase):
    """SIWares sells bread, ale and ingots in the same way, some of them out of a chest of SIShops. Here nobody who works at
    a counter gets an answer from the bank or from the land for as long as the player trades."""

    @classmethod
    def setUpClass(cls):
        if not creation_kit():
            raise unittest.SkipTest("needs the installed game and its Creation Kit")
        cls.wares = importlib.import_module("tests.test_integration_wares")  # Its tests would run here as well
        with patch.object(rehearse, "FakeGame", busy_game()):
            cls.land = cls.wares.Land().evening(days=0, Whiterun=cls.wares.USUAL, Riften=cls.wares.USUAL)

    def closed(self):
        town = self.land.copy()
        town.game.close(10_000, "SIBranch", "SIFabric")
        return town

    def test_no_row_moves_at_any_counter(self):
        names = {row.name for row in (*self.wares.wares.KEEPERS, *shops.KEEPERS)}
        self.assertEqual(len(names), 15)
        for name in sorted(names):
            with self.subTest(name):
                town = self.closed()
                town.speak(name, wait=1)
                window = town.look(name, wait=Fraction(6, 10))
                before = list(window.offers), dict(window.chest.items)
                self.assertGreater(len(before[0]), 0)
                for _ in range(20):
                    linger(town.game, Fraction(1, 2))
                    self.assertEqual((list(window.offers), dict(window.chest.items)), before)
                town.leave()
                self.assertEqual([row for row in town.faults() if "goes on" not in row], [])  # OnUpdate() still waits

    def test_no_piece_and_no_coin_is_lost_or_doubled(self):
        """The merchants' own gold stays what it is with each deal, and later the books get every coin and piece once."""
        town, trader = self.closed(), self.wares.BookTests()
        coins, pieces = town.coins(), town.pieces()
        with patch.object(town, "faults", lambda: []):  # The threads that wait for the bank are no fault here
            paid, got = trader.shopping(town)
        self.assertEqual((town.coins(), town.pieces()), (coins, pieces))
        town.game.close(0)
        linger(town.game, 30)
        self.assertEqual(town.faults(), [])
        noted = town.noted()
        self.assertEqual((sum(noted["Paid"]), sum(noted["Got"])), (paid, got))
        town.settle()
        self.assertEqual((town.coins() - coins, town.noted()), (paid - got, dict.fromkeys(self.wares.ROWS, [0] * 6)))
        town.game.audit()

    def test_both_scripts_at_one_window(self):
        """Elrindir has an ingot of SIShops and a bottle of SIWares in one chest, and both are bought between two looks."""
        town = self.closed()
        town.evening(days=0, Whiterun=self.wares.DEAR)
        town.shops["ironDays"][:] = [200] * 16
        town.game.player.values[market.MERCHANT] = 1.0  # Otherwise his window shows no ingots
        town.speak("Elrindir")
        window = town.look("Elrindir")
        own = town.held("gold", window.chest) + town.held("gold", window.person)
        bag, dear_things = town.held("gold"), {*town.game.find("SICopies").forms, *town.game.find("SIWaresCopies").forms}
        ingot, ale = (next(offer for offer in window.offers if offer.title == title and offer.thing in dear_things)
                      for title in ("Iron Ingot", "Ale"))
        spent = window.buy(ingot), window.buy(ale)
        linger(town.game, 1)
        self.assertEqual((town.held(INGOT), town.held(self.wares.ALE), bag - town.held("gold")), (1, 1, sum(spent)))
        town.leave()
        now = town.held("gold", window.chest) + town.held("gold", window.person)
        self.assertEqual(now - own + sum(town.noted()["Paid"]), sum(spent))  # Each coin is here or there
        self.assertGreaterEqual(sum(town.noted()["Paid"]), spent[1])


class CustomerTests(Played):
    def test_sixty_customers_who_do_as_they_like(self):
        windows, streets = 0, [self.quiet, *(self.mornings[day] for day in DAYS)]
        for seed in range(60):
            with self.subTest(seed=seed):
                town = streets[seed % len(streets)].copy()
                windows += roam(town, seed)
                self.assertEqual(town.differences(), [])
        self.assertGreater(windows, 200)


class WholeModTests(unittest.TestCase):
    """The finished mod with the merchants, goods and lists of the installed game."""

    @classmethod
    def setUpClass(cls):
        if not creation_kit():
            raise unittest.SkipTest("needs the installed game and its Creation Kit")
        cls.files = finished()
        cls.town = Street({NAME: cls.files[NAME]}, rehearse.compiled(branch_plugin.SCRIPTS), creation_kit() / "Data")
        cls.town.until(0, 23)
        cls.town.rob(GOLD, "VaultBox")
        cls.town.until(5, 11)

    def test_the_window_that_buys_by_itself_is_no_part_of_it(self):
        self.assertFalse([path for path in self.files if path.lower().startswith("interface")])

    def test_the_fifth_day(self):
        town = self.town.copy()
        self.assertEqual(town.visit("Ulfberth")["Iron Sword"], (10, 102))
        town.speak("Belethor")
        window = town.look("Belethor")
        self.assertEqual([offer[3:] for offer in window.offers if offer.title == "Hallbera's Pickaxe"], [(1, 16)])
        window.buy(window.find("Hallbera's Pickaxe"))
        town.leave()
        self.assertEqual(town.held(HERS), 1)
        self.assertNotIn("Hallbera's Pickaxe", town.visit("Belethor"))
        linger(town.game, 1)  # The player is somewhere else now, and the inns hear of that
        self.assertEqual(town.faults(), [])

    def test_no_sword_of_the_stock_game_is_left_in_the_worst_of_times(self):
        """Whatever the real lists bring, for a beginner and for a veteran."""
        for level in (1, 40):
            town = self.town.copy()
            town.game.player.level = level
            town.prices(600, 600)
            town.until(5, 15)  # The walls are bare as well by then
            for keeper in shops.KEEPERS:
                town.speak(keeper.name)
                offers = town.look(keeper.name).offers
                self.assertGreater(len(offers), 5)
                swords = {offer.title: offer.price for offer in offers if shops.SWORD_WORD in offer.thing.words}
                self.assertEqual(swords, {**({"Iron Sword": 466} if keeper.rack else {}),
                                          **({"Steel Sword": 838} if keeper.name == "Eorlund" else {})}, keeper.name)
                self.assertFalse(any(offer.thing.id == INGOT for offer in offers))
                town.leave()
            self.assertEqual(town.faults(), [])


# Mistakes in SIShops.psc: the words that change, and which of the tests above has to notice it
BROKEN = {
    "a copy stays in the chest": (
        ("            chest.RemoveItem(copy[i], laid[i], True)\n", ""),
        SceneTests, "test_the_perk_merchant_does_not_show_the_mark"),
    "the smith gets nothing": (
        ("paid += price", "paid += 0"), SceneTests, "test_somebody_empties_the_crate_during_the_talk"),
    "the coin stays in the chest until the window closes": (
        ("chest.RemoveItem(Gold, price, True, crate)", ""), ("SoldOver(crate,", "SoldOver(chest,"),
        SceneTests, "test_the_smith_is_paid_although_the_merchant_spends_all_his_coin_on_loot"),
    "an ordinary thing for a copy that he has sold again": (
        ("Int got = Pull(player, copy[i], held)",
         "Int got = held\n            player.RemoveItem(copy[i], held, True)"),
        SceneTests, "test_he_sells_a_dear_sword_back_before_it_has_been_exchanged"),
    "sold swords stay in the books": (
        ("count, coin) < 0", "0, coin) < 0"), SceneTests, "test_somebody_empties_the_crate_during_the_talk"),
    "a sale is booked twice": (
        ("    taken = 0\n    paid = 0\n", ""), SceneTests, "test_somebody_empties_the_crate_during_the_talk"),
    "swords are taken out only once": (
        ("        chest.RemoveItem(Swords, 999, True)\n" * 2, "        chest.RemoveItem(Swords, 999, True)\n"),
        OwnershipTests, "test_a_better_piece_that_he_sells_stays_as_good_as_it_is"),
    "other iron leaves empty entries behind": (
        ("    chest.RemoveItem(Hardware, 1, True) ; Nothing is left there. This only clears the entries away\n", ""),
        OwnershipTests, "test_a_better_piece_that_he_sells_stays_as_good_as_it_is"),
    "other iron never comes back from the desk": (
        ("    desk.RemoveItem(Hardware, 999, True, chest)\n", ""),
        StoryTests, "test_everything_else_of_iron_gets_fewer_and_keeps_its_price"),
    "a refill goes unnoticed": (
        ("If chest.GetItemCount(Mark) == 0\n                    Arrange", "If False\n                    Arrange"),
        SceneTests, "test_the_window_can_open_at_any_moment_after_the_first_word"),
    "the open window is not told": (
        ("person.RemoveItem(Mark, 1, True) ; First", "; First"), ("person.RemoveItem(Mark, 1, True)\n", "\n"),
        SceneTests, "test_the_window_can_open_at_any_moment_after_the_first_word"),
    "Belethor keeps the pickaxe on": (
        ("    TakeOff(person)\n    Bool works", "    Bool works"), ("            TakeOff(person)\n", ""), StoryTests, "test_hallberas_pickaxe_is_for_sale_once_and_then_gone"),
    "a weapon in his bag is put away": (
        (" && !thing.IsDeleted()", ""),
        OwnershipTests, "test_a_weapon_from_the_wall_that_he_has_bought_never_vanishes"),
    "a weapon on his own wall is put away": (
        ("thing.GetParentCell() == RackRoom && ", ""),
        OwnershipTests, "test_a_weapon_from_the_wall_that_he_has_bought_never_vanishes"),
    "weapons vanish before his eyes": (
        ("If player.GetParentCell() != RackRoom", "If True"),
        OwnershipTests, "test_nothing_on_the_walls_comes_or_goes_before_his_eyes"),
    "every merchant asks the price of today": (
        ("(lastDay - lag + 16)", "(lastDay + 16)"), StoryTests, "test_other_merchants_follow_later_and_run_out"),
    "the next lower price in place of the nearest": (
        ("2 * percent < Steps[i] + Steps[i - 1]", "percent < Steps[i]"),
        StoryTests, "test_other_merchants_follow_later_and_run_out"),
    "a trader keeps a sword whatever it costs": (
        ("(smith || sword < 200) && ", ""), StoryTests, "test_other_merchants_follow_later_and_run_out"),
    "a fishing rod counts as a sword": (
        ("Least(had - chest.GetItemCount(SwordWord), 1)", "Least(had, 1)"),
        SceneTests, "test_a_fishing_rod_is_no_sword"),
    "what was kept back is forgotten": (
        ("    keeper.MetalKept = metalKept\n", ""),
        SceneTests, "test_when_the_bad_times_are_over_everything_is_ordinary_again"),
    "each of the two at Warmaiden's has notes of his own": (
        ("        keeper = keeper.Partner\n", ""), SceneTests, "test_two_who_share_a_chest_take_nothing_twice"),
    "a lost talk closes the shops for ever": (
        ("beat == lastBeat", "False"), SceneTests, "test_a_talk_that_was_lost_does_not_close_the_shops"),
    "iron that he has sold never reaches the smith": (
        ("chest.RemoveItem(Ingot, needed, True, crate)", ""),
        SceneTests, "test_iron_sold_in_the_ordinary_window_helps_the_smith"),
    "the shelf waits for the bank's desk": (  # As it was until 27 December 2026
        ("    If !desk\n        Return ; Nobody has asked the bank yet\n    EndIf\n", "    desk = Branch.Desk\n"),
        BusyBankTests, "test_no_row_moves_once_the_window_is_open"),
    "the answer of the bank changes the shelf of an open window": (
        ("If answered && !Utility.IsInMenuMode()", "If answered"), ("While Utility.IsInMenuMode()", "While !answered"),
        BusyBankTests, "test_no_row_moves_once_the_window_is_open"),
    "the answer of the bank changes nothing": (
        ("If works && !Fits(keeper)", "If False"),
        BusyBankTests, "test_the_shelf_is_right_as_soon_as_the_bank_is_back"),
    "yesterday's price stands for all days away": (
        ("    If Branch.Behind\n        Branch.Refresh()", "    If False\n        Branch.Refresh()"),
        BusyBankTests, "test_no_old_price_is_written_down_for_the_days_away"),
    "a bank that is still busy is not asked again": (
        ("    If !Hear()\n        RegisterForSingleUpdate(2.0)\n", "    If !Hear()\n"),
        BusyBankTests, "test_a_bank_that_answers_nobody_is_asked_again"),
    "a sale is forgotten with the thread that told it": (
        ("If coin > 0 ;", "If False ;"), BusyBankTests, "test_a_sale_whose_thread_was_lost_is_told_once_more"),
    "what is sold and not yet booked is for sale once more": (
        (" - taken - telling)", ")"),
        BusyBankTests, "test_whoever_buys_meanwhile_gets_an_ordinary_sword_at_once_and_the_smith_his_coin_later")}


def compiled(changes):
    """SIShops with these changes, compiled once for each state of the scripts."""
    source = (SOURCES / "SIShops.psc").read_text(encoding="ascii")
    for old, new in changes:
        if source.count(old) != 1:
            raise ValueError(f"SIShops.psc has {source.count(old)} times: {old}")
        source = source.replace(old, new)
    needed = [source, *((SOURCES / f"{name}.psc").read_text(encoding="ascii") for name in ("SIShopkeeper", "SIBranch"))]
    output = rehearse.BUILD / f"SIShops-broken-{hashlib.sha256(''.join(needed).encode()).hexdigest()[:12]}"
    if not (output / "SIShops.pex").is_file():
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            for path in SOURCES.glob("*.psc"):
                shutil.copyfile(path, Path(folder) / path.name)
            (Path(folder) / "SIShops.psc").write_text(source, encoding="ascii")
            build_scripts(["SIShops"], output, sources=folder)
    return pex.read((output / "SIShops.pex").read_bytes())


class Updated(dict):
    """The same mornings, but then the mod is exchanged for one with other scripts."""

    def __init__(self, scripts):
        super().__init__()
        self.scripts = scripts

    def __missing__(self, day):
        _, quiet, mornings = beginnings()
        town = mornings.get(day, quiet)
        game = town.game.load(list(self.scripts.values()))
        game.logs.update(copy.deepcopy(town.game.logs))
        self[day] = town.copy(game)
        return self[day]


class BrokenTests(Played):
    def trial(self, scripts, tests, name):
        """Run one of the tests above with these scripts."""
        case, mornings = tests(name), Updated(scripts)
        case.scripts, case.mornings, case.quiet = scripts, mornings, mornings["an ordinary day"]
        getattr(case, name)()

    def test_every_mistake_is_noticed(self):
        with ThreadPoolExecutor(3) as pool:
            broken = dict(zip(BROKEN, pool.map(lambda row: compiled(row[:-2]), BROKEN.values())))
        for tests, name in {row[-2:] for row in BROKEN.values()}:
            self.trial(self.scripts, tests, name)  # Without a mistake each of them holds
        for title, (*_, tests, name) in BROKEN.items():
            with self.subTest(title), self.assertRaises((AssertionError, ValueError, Fault, AttributeError)):
                self.trial({**self.scripts, "SIShops": broken[title]}, tests, name)


if __name__ == "__main__":
    unittest.main()
