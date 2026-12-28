"""Gold on the ground and the weight of coin: the records, and the finished mod in the simulated game with the real land.

fake_ground.py knows how things fall, where a place belongs and how spells work. The last tests plant faults in the
scripts, and each has to be noticed."""

import functools
import hashlib
import math
from pathlib import Path
import random
import shutil
import struct
import tempfile
import unittest
from unittest.mock import patch

from integration import (assembly, branch_plugin, esp, fake_forms, fake_ground, heap, land, lodging, navmesh, pex,
                         rehearse, releases, session, session_heap, takeover)
from integration.branch_plugin import NAME, SCRIPTS
from integration.build_counter import installed_game
from integration.market import linger
from integration.vm import Fault
from records import archived, headers, iter_records
from tests import whole_mod
from tests.test_integration_compile import creation_kit


MIDDLE, GROUND = (25000.0, -7720.0), -3392.0  # Of the market of Whiterun
FORTUNE = 10_002_412  # Helga's
MOST = 128
MARE = lodging.INNS[0]  # Its room for rent is upstairs, over the hall
UPSTAIRS, HALL = 320.0, 64.0


def built():
    """The whole mod without its scripts, and those by name."""
    return whole_mod.finished(), rehearse.compiled(SCRIPTS)


@functools.lru_cache(maxsize=1)
def heavy():
    """The optional plugin that gives a coin its weight."""
    gold = next(record for record in iter_records([creation_kit() / "Data" / "Skyrim.esm"], {b"MISC"})
                if record.key.endswith("0000000F"))
    return branch_plugin.heavy_coin(gold)


def world(scripts=None, weighs=True):
    files, known = built()
    return rehearse.world({**files, **(heavy() if weighs else {})}, scripts or known,
                          creation_kit() / "Data" / "Skyrim.esm", clamp=True)


class Market:
    """The market of Whiterun, a road, a wood, the bank, the Bannered Mare and a house of the player's, with somebody who
    has gold."""

    def __init__(self, scripts=None, weighs=True, gold=0):
        self.take(world(scripts, weighs), gold)

    def take(self, made, gold=0):
        self.game = game = made.game
        form = lambda number: made.forms["skyrim.esm", number]
        city = form(0x01A26F)
        self.cells = {"market": form(0x01A270), "bank": game.find("SIWhiterunBranch"), "inn": form(int(MARE.room, 16))}
        for name in ("road", "wood"):
            around = game.add(fake_forms.WorldSpace(f"{name} world"))
            self.cells[name] = game.add(fake_forms.Cell(name, around), file=None)
        for name in ("house", "cave"):
            self.cells[name] = game.add(fake_forms.Cell(name), file=None)
        game.add(fake_ground.Location("a house of the player's"), 0x099999, "Skyrim.esm")
        assert self.cells["market"].world is city
        names = {key: cell.name for key, cell in self.cells.items()}
        game.floors = {name: GROUND for name in names.values()}
        game.areas = {**dict.fromkeys((names["market"], names["bank"], names["inn"]), 0x018A56), names["house"]: 0x099999}
        game.houses, game.roads = (0x099999,), {"road": [(24000, -30000)]}
        game.settle()
        self.start = {}
        self.go("market")
        game.player.values["carryweight"] = 300.0
        if gold:
            self.give(gold)
        return self

    @classmethod
    def of(cls, game):
        """The same market in another game, for example one that has been loaded."""
        twin = object.__new__(cls)
        twin.game, twin.cells = game, None
        return twin

    def cell(self, name):
        if self.cells is None:
            named = {"market": "stock 01A270", "bank": "SIWhiterunBranch", "inn": f"stock {MARE.room}"}
            return next(row for key, row in self.game.names.items() if key in (name, named.get(name)))
        return self.cells[name]

    @property
    def player(self):
        return self.game.player

    @property
    def quest(self):
        return self.game.find("SIHeapQuest")

    @property
    def keeper(self):
        return self.game.instance(self.quest, "SIHeap")

    @property
    def books(self):
        return self.game.instance(self.game.find("SIFabricBooks"), "SIFabric")

    @property
    def held(self):
        alias = next(thing for thing in self.game.things if "siheapplayer" in thing.scripts)
        return self.game.instance(alias, "SIHeapPlayer")["Held"]

    @property
    def purse(self):
        return self.player.items.get(self.game.gold, 0)

    def give(self, n):
        self.game.move(self.game.gold, n, None, self.player)
        linger(self.game, 2)

    def go(self, name, x=MIDDLE[0], y=MIDDLE[1], turn=300.0, wait=2, z=GROUND):
        self.player.arrive(self.game, self.cell(name), (x, y, z))
        self.player.heading = turn
        linger(self.game, wait)
        return self

    def visit(self, x=-150.0, y=450.0, z=UPSTAIRS, turn=90.0):
        """The Bannered Mare. Without a place it is the room for rent, and what he drops falls to the east of him."""
        self.game.floors[self.cell("inn").name] = z  # The simulated game knows one floor for each room
        return self.go("inn", x, y, turn, z=z)

    def rent(self, his=True):
        """The bed for rent at the Mare becomes the player's, or the keeper's again, as RentRoomScript does it."""
        keeper = self.game.find(f"stock {MARE.keeper}")
        self.game.find(f"stock {MARE.bed}").owner = self.player.base if his else keeper
        return self

    def turn(self, heading, wait=8):
        self.player.heading = heading
        linger(self.game, wait)

    def drop(self, n, wait=8):
        """The player lets so much fall, and it becomes what it is."""
        self.player.DropObject(self.game, self.game.gold, n)
        linger(self.game, wait)
        return self

    def places(self):
        """[(whose it is, coins, things that stand there, what they hold together)] of each place with gold."""
        keeper, game = self.keeper, self.game
        return [(keeper["Where"][k], n, game.call(self.quest, "Count", k), game.call(self.quest, "Held", k))
                for k, n in enumerate(keeper["Lies"]) if n]

    def things(self):
        """What stands there now, as [(shape, position)]."""
        names = {game_name for game_name, *_ in heap.SHAPES}
        return [(row.base.name, row.position) for row in self.game.names.values()
                if isinstance(row, fake_forms.ObjectReference) and row.base and row.base.name in names and not row.gone]

    def loose(self):
        """Coins of the stock game that lie about."""
        return [row.stack for row in self.game.names.values() if isinstance(row, fake_forms.ObjectReference)
                and row.base is self.game.gold and not row.gone and not row.carried]

    def lift(self, times=1, wait=1):
        """The player takes the uppermost thing of the last place. Returns the coins."""
        before = self.purse
        for _ in range(times):
            things = [row for row in self.game.names.values() if isinstance(row, fake_forms.ObjectReference)
                      and row.base and row.base.name.startswith("SIGold") and not row.gone]
            if not things:
                break
            things[-1].Activate(self.game, self.player)
            linger(self.game, wait)
        return self.purse - before

    def evening(self, days=1):
        """The clock turns the day, between the two calls that SIStreet makes."""
        for _ in range(days):
            self.game.call(self.quest, "Before")
            day = self.books["sDays"]
            self.game.wait((19.3 - self.game.clocks["game"]) % 24)
            linger(self.game, 60)
            if self.books["sPhase"] != 4 or self.books["sDays"] == day and day:
                raise AssertionError("the land has not turned the day")
            self.game.call(self.quest, "News")
            linger(self.game, 8)

    def known(self, w=None):
        """Coins on the ground by the books, in all places or at one."""
        return sum(self.books["mLies"]) if w is None else self.books["mLies"][w]

    def land(self):
        """All coin of the people and places of the land, without the player's."""
        coin = list(self.books["mCoin"])
        coin[heap.VISITOR] = 0
        return sum(coin) + sum(self.books["mPot"])

    def wrong(self):
        """What does not add up."""
        rows, found = self.places(), []
        total = sum(n for _, n, *_ in rows)
        if sum(count for *_, count, _ in rows) > MOST or len(self.things()) > MOST:
            found.append(f"{len(self.things())} things stand there")
        fresh = sum(self.keeper["Fresh"])
        nobody = sum(n for w, n, *_ in rows if w < 0)
        if total != self.known() + fresh + nobody:
            found.append(f"{total} on the ground, {self.known()} in the books, {fresh} fresh, {nobody} nobody's")
        if self.books["mCoin"][heap.VISITOR]:
            found.append(f"the player has {self.books['mCoin'][heap.VISITOR]} in the books")
        for w, n, count, holds in rows:
            if count and holds != n:
                found.append(f"{count} things hold {holds} of {n}")
        return found


@unittest.skipUnless(creation_kit(), "needs Skyrim SE with its Creation Kit")
class Played(unittest.TestCase):
    weighs, gold = True, 0

    def setUp(self):
        self.market = Market(weighs=self.weighs, gold=self.gold)

    def sound(self):
        self.assertEqual(self.market.wrong(), [])


@unittest.skipUnless(creation_kit(), "needs Skyrim SE with its Creation Kit")
class RecordTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.found = esp.load(built()[0][NAME])
        cls.rows = {row.id & 0xFFFFFF: row for row in cls.found.records}

    def test_every_number_lies_in_the_block_of_the_heap(self):
        self.assertEqual({number for number in self.rows if 0x2000 <= number < 0x2100}, set(heap.IDS.values()))

    def test_the_spell_is_built_like_the_one_of_the_stock_game(self):
        """The sap of the Sleeping Tree slows whoever drinks it."""
        sap = next(record for record in iter_records([installed_game() / "Data" / "Skyrim.esm"], {b"MGEF"})
                   if record.key.endswith("0E3CBA")).fields[b"DATA"][0]
        ours = self.rows[heap.IDS["SIHeapSlow"]].first(b"DATA")
        self.assertEqual(len(ours), len(sap))
        differ = {i for i in range(0, len(sap), 4) if sap[i:i + 4] != ours[i:i + 4]}
        # Its flags, its resistance, and three values that only cooking and learning use
        self.assertLessEqual(differ, {0x00, 0x10, 0x38})
        flags, = struct.unpack_from("<I", ours)
        self.assertFalse(flags & 1, "a hostile effect would call the guards")
        self.assertEqual(flags & 6, 6)

    def test_nobody_is_slowed_who_rides_sits_swims_acts_or_is_a_beast(self):
        fields = self.rows[heap.IDS["SIHeapBurden"]].fields
        effects = [data for tag, data in fields if tag == b"EFIT"]
        self.assertEqual([struct.unpack("<fII", data) for data in effects], [(95, 0, 5), (1, 0, 6)])
        asked = [esp.read_condition(data) for tag, data in fields if tag == b"CTDA"]
        self.assertEqual(len(asked), 10)
        self.assertEqual({(row[0], row[2], row[3]) for row in asked}, {
            *((name, "==", 0) for name in heap.ONLY), ("HasKeyword", "==", 1)})

    def test_the_game_has_every_model_and_the_stock_purses_have_none(self):
        known = {path for archive in (installed_game() / "Data").glob("Skyrim - *.bsa") for path in archived(archive)}
        for _, _, path, *_ in heap.SHAPES:
            self.assertIn(f"meshes\\{path.lower()}", known)
        self.assertNotIn("meshes\\clutter\\coinbaglarge.nif", known)

    def test_the_books_give_the_player_this_number(self):
        lines = (Path(land.ROOT) / "fabric" / "model.py").read_text(encoding="utf-8")
        self.assertIn("N = STRANGER + 2  # 512", lines)
        self.assertEqual(heap.VISITOR, 510)
        self.assertEqual(len(land.start_land()["mCoin"]), 512)

    def test_roads_and_towns(self):
        roads = esp.numbers and [data for tag, data in self.rows[heap.IDS["SIHeapRoads"]].fields if tag == b"LNAM"]
        self.assertGreater(len(roads), 100)
        kinds = headers(installed_game() / "Data" / "Skyrim.esm", {int(number, 16) for number, *_ in heap.TOWNS})
        self.assertEqual({kind for kind, _ in kinds.values()}, {b"LCTN"})
        self.assertEqual(len(heap.TOWNS), 10)

    def test_the_rooms_are_those_of_the_stock_game(self):
        """Every bed that a keeper in one of the ten towns lets, and the walls of its room: whoever stands beside the bed
        leaves the room at one place only."""
        skyrim = [installed_game() / "Data" / "Skyrim.esm"]
        number = lambda data: int.from_bytes(data[:4], "little")
        beds, within, floors, cell = {}, {}, {}, None
        for row in iter_records(skyrim, {b"NPC_", b"LCTN"}):
            if row.kind == b"LCTN":
                within[int(row.key[-6:], 16)] = number(row.fields.get(b"PNAM", [b""])[0])
            elif b"VMAD" in row.fields:
                beds.update((script.properties["Bed"], None) for script in esp.read_scripts(b"NPC_", row.fields[b"VMAD"][0])
                            .scripts if script.name.lower() == "rentroomscript")
        for row in iter_records(skyrim, {b"CELL", b"REFR", b"NAVM"}):
            if row.kind == b"CELL":
                cell = row
            elif row.kind == b"REFR" and int(row.key[-6:], 16) in beds:
                self.assertTrue(row.flags & esp.PERSISTENT_FLAG, "no script could name it")
                beds[int(row.key[-6:], 16)] = cell.key, number(cell.fields[b"XLCN"][0]), struct.unpack_from(
                    "<3f", row.fields[b"DATA"][0])
            elif row.kind == b"NAVM" and cell.fields.get(b"XLCN"):
                floors.setdefault(cell.key, []).append(row.fields[b"NVNM"][0])
        towns, inns = [int(town, 16) for town, *_ in heap.TOWNS], {}
        for bed, (_, place, _) in beds.items():
            while place and place not in towns:
                place = within[place]
            if place:
                inns[bed] = towns.index(place)
        self.assertEqual({int(bed, 16): town for bed, town, _ in heap.ROOMS}, inns)
        self.assertEqual(len(heap.ROOMS), len(inns))
        for bed, _, (west, south, east, north) in heap.ROOMS:
            with self.subTest(bed):
                room, _, at = beds[int(bed, 16)]
                holds = lambda x, y, z: west < x < east and south < y < north and abs(z - at[2]) < 100
                self.assertTrue(holds(*at))
                walk = max(map(navmesh.decode, floors[room]), key=lambda walk: len(walk.tris))
                corners = [[walk.verts[i] for i in tri[:3]] for tri in walk.tris]
                inside = {i for i, tri in enumerate(corners) if holds(*(sum(axis) / 3 for axis in zip(*tri)))}
                ways = [[(a + b) / 2 for a, b in zip(corners[i][k], corners[i][(k + 1) % 3])] for i in inside
                        for k in range(3) if walk.tris[i][3 + k] >= 0 and walk.tris[i][3 + k] not in inside]
                self.assertGreater(len(inside), 10)
                self.assertTrue(ways and all(math.dist(ways[0], way) < 100 for way in ways), ways)


class LookTests(Played):
    gold = 11_500_000
    weighs = False

    def test_each_sum_lies_there_as_what_it_is(self):
        for n, many, shapes in (
                (500, 1, {"SIGoldPurse"}), (4_000, 8, {"SIGoldPurse"}), (20_000, 40, {"SIGoldPurse"}),
                (120_000, 40, {"SIGoldPurse"}), (300_000, 40, {"SIGoldSack"}), (1_000_000, 40, {"SIGoldLargeSack"}),
                (FORTUNE, 94, {"SIGoldHeap1", "SIGoldHeap2"})):
            with self.subTest(n):
                market = Market(weighs=False, gold=n)
                market.drop(n, 12)
                self.assertEqual(market.places(), [(0, n, many, n)])
                self.assertEqual({shape for shape, _ in market.things()}, shapes)
                self.assertEqual((market.loose(), market.wrong()), ([], []))

    def test_what_lies_there_stands_on_the_ground_and_not_on_his_feet(self):
        self.market.drop(1_000_000)
        far = [math.dist(at[:2], MIDDLE) for _, at in self.market.things()]
        self.assertGreater(min(far), 30)
        self.assertLess(max(far), 400)
        self.assertTrue(all(0 < at[2] - GROUND < 50 for _, at in self.market.things()))

    def test_a_few_coins_stay_coins(self):
        self.market.drop(49)
        self.assertEqual((self.market.things(), self.market.loose()), ([], [49]))

    def test_a_second_stack_joins_the_first(self):
        self.market.drop(3_000, 1).drop(1_000)
        self.assertEqual(self.market.places(), [(0, 4_000, 8, 4_000)])
        self.sound()

    def test_it_stands_on_one_place_with_a_wall_before_him(self):
        x, y = MIDDLE
        self.market.game.walls = {self.market.cell("market").name: [(x - 900, y - 900, x - 60, y + 900, GROUND + 400)]}
        self.market.go("market", turn=270.0).drop(1_000_000)
        self.assertGreater(min(at[0] for _, at in self.market.things()), x - 160)
        self.sound()

    def test_in_a_small_room_nobody_is_walled_in(self):
        """A heap of ten million is six and a half metres wide. Here it is forty purses, which can be pushed aside."""
        x, y = MIDDLE
        name = self.market.cell("house").name
        self.market.game.walls = {name: [(x - 2000, y - 2000, x - 220, y + 2000, GROUND + 400),
                                         (x + 220, y - 2000, x + 2000, y + 2000, GROUND + 400),
                                         (x - 2000, y - 2000, x + 2000, y - 220, GROUND + 400),
                                         (x - 2000, y + 220, x + 2000, y + 2000, GROUND + 400)]}
        self.market.go("house").drop(FORTUNE, 14)
        self.assertEqual(self.market.places(), [(-1, FORTUNE, 40, FORTUNE)])
        self.assertEqual({shape for shape, _ in self.market.things()}, {"SIGoldPurse"})
        self.assertTrue(all(abs(at[0] - x) < 220 and abs(at[1] - y) < 220 for _, at in self.market.things()))
        self.market.drop(1_000_000, 14)  # For forty sacks there is just room enough
        self.assertGreater(min(math.dist(at[:2], (x, y)) for shape, at in self.market.things() if "Sack" in shape), 40)
        self.assertEqual(sum(n for _, n, *_ in self.market.places()), FORTUNE + 1_000_000)
        self.sound()

    def test_nobody_comes_back_into_the_middle_of_a_heap(self):
        self.market.drop(FORTUNE, 14)
        there = [sum(at[i] for _, at in self.market.things()) / len(self.market.things()) for i in (0, 1)]
        self.market.go("cave").go("market", *there, wait=10)
        self.assertEqual({shape for shape, _ in self.market.things()}, {"SIGoldPurse"})
        self.assertEqual(self.market.places(), [(0, FORTUNE, 40, FORTUNE)])
        self.market.go("cave").go("market", wait=10)
        self.assertEqual({shape for shape, _ in self.market.things()}, {"SIGoldHeap1", "SIGoldHeap2"})
        self.sound()

    def test_a_heap_that_grows_needs_more_room(self):
        self.market.drop(1_000_000)
        self.market.go("market", MIDDLE[0] + 80, MIDDLE[1] - 40, wait=2)
        self.market.drop(1_000_000, 12)
        self.assertEqual(sum(n for _, n, *_ in self.market.places()), 2_000_000)
        self.sound()

    def test_nothing_that_falls_can_be_picked_up_twice(self):
        """Coins feel out the ground, and the dropped one waits. Nobody gets any of them."""
        had = self.market.purse
        self.market.drop(20_000, 0.2)
        for _ in range(40):
            for thing in [row for row in self.market.game.names.values()
                          if isinstance(row, fake_forms.ObjectReference) and row.base is self.market.game.gold
                          and not row.gone]:
                thing.Activate(self.market.game, self.market.player)
            linger(self.market.game, 0.1)
        self.assertEqual(self.market.purse, had - 20_000)
        linger(self.market.game, 8)
        self.assertEqual(self.market.places()[0][1], 20_000)
        self.sound()

    def finder(self, number, thing):
        """A quest of the stock game in which somebody has seen what the player has dropped."""
        game = self.market.game
        quest = game.find(f"stock {number}")
        quest.running, quest.stopped = True, False
        quest.aliases[0] = game.add(fake_forms.ReferenceAlias(f"thing {len(game.names)}", quest, thing), file=None)
        return quest

    def test_nobody_brings_back_what_has_become_purses(self):
        """In the stock game somebody walks up some seconds later, and a script puts the dropped thing itself into the
        player's bag (QF_WIRemoveItem02_00018965). It would be there twice."""
        market, game = self.market, self.market.game
        had = market.purse
        for number in heap.FINDERS:
            coin = market.player.DropObject(game, game.gold, 5_000)
            quest = self.finder(number, coin)
            linger(game, 8)
            if quest.running:  # "You dropped this."
                game.move(game.gold, coin.stack, None, market.player)
            with self.subTest(number):
                self.assertEqual((quest.running, coin.gone), (False, True))
        self.assertEqual((market.purse, sum(n for _, n, *_ in market.places())), (had - 15_000, 15_000))
        sword = self.finder(heap.FINDERS[0], market.player)  # They are busy with something else that he has dropped
        few = market.player.DropObject(game, game.gold, 20)
        other = self.finder(heap.FINDERS[1], few)  # And a few coins stay what they are
        market.drop(5_000)
        self.assertTrue(sword.running and other.running)
        self.sound()

    def test_never_more_than_128_things_and_every_place_shows_what_it_has(self):
        """Ten million, then as many places as there may be, all on one market, saved in between."""
        self.market.drop(FORTUNE, 12)
        self.sound()
        for i in range(1, 18):
            self.market.go("market", MIDDLE[0] + 700 * (i % 4), MIDDLE[1] + 700 * (i // 4))
            self.market.drop(60_000)
            rows = self.market.places()
            self.assertEqual(len(rows), min(i + 1, 16))
            self.assertTrue(all(count for *_, count, _ in rows), rows)
            self.assertLessEqual(len(self.market.things()), MOST)
            self.sound()
        self.assertEqual(self.market.loose(), [])
        self.assertEqual(sum(n for _, n, *_ in rows), FORTUNE + 15 * 60_000)

    def test_with_gold_in_sixteen_places_nobody_loses_any(self):
        """Skyrim counts what lies there in 16 bits. A small stack stays the coin of the stock game. A large one comes
        back, with the words that the stock game has for that."""
        market, words = self.market, fake_ground.SETTINGS["sNotEnoughRoomWarning"]
        for i in range(heap.PLACES):
            market.go("wood", MIDDLE[0] + 700 * (i % 4), MIDDLE[1] + 700 * (i // 4)).drop(50, 4)
        market.go("wood", MIDDLE[0] - 2_000)
        had = market.purse
        market.drop(32_767)
        self.assertEqual((market.loose(), market.purse, market.game.notices), ([32_767], had - 32_767, []))
        for thing in [row for row in market.game.names.values() if isinstance(row, fake_forms.ObjectReference)
                      and row.base is market.game.gold and not row.gone]:
            self.assertTrue(thing.Activate(market.game, market.player))
        self.assertEqual((market.loose(), market.purse), ([], had))
        for n in (32_768, 65_536, 10_000_000):
            with self.subTest(n):
                market.game.notices.clear()
                market.drop(n)
                self.assertEqual((market.loose(), market.purse, market.game.notices), ([], had, [words]))
        market.lift(wait=4)  # One of the sixteen places is free again
        market.drop(1_000_000)
        self.assertEqual(sorted(n for _, n, *_ in market.places()), [50] * 15 + [1_000_000])
        self.sound()

    def test_whoever_drops_too_many_at_once_keeps_the_rest(self):
        """All of it while the list of things is open, before our script has laid down the first."""
        market, had = self.market, self.market.purse
        for _ in range(20):
            market.player.DropObject(market.game, market.game.gold, 40_000)
        linger(market.game, 60)
        there = sum(n for _, n, *_ in market.places())
        self.assertEqual((market.loose(), market.purse + there), ([], had))
        self.assertGreaterEqual(there, heap.PLACES * 40_000)
        self.sound()

    def test_a_fortune_of_a_hundred_million_is_no_ring(self):
        market = Market(weighs=False, gold=100_000_000)
        market.drop(100_000_000, 12)
        (_, n, count, _), = market.places()
        self.assertEqual(n, 100_000_000)
        self.assertLessEqual(count, MOST)
        middle = [sum(at[i] for _, at in market.things()) / count for i in (0, 1)]
        self.assertLess(min(math.dist(at[:2], middle) for _, at in market.things()), 60)


class PlaceTests(Played):
    gold = 200_000

    def test_whose_it_is(self):
        for name, w in (("market", 0), ("road", 25), ("wood", -1), ("cave", -1), ("house", -1), ("bank", -1)):
            with self.subTest(name):
                self.market.go(name, *((24000, -30200) if name == "road" else MIDDLE)).drop(5_000)
                self.assertEqual(self.market.places()[-1][:2], (w, 5_000))
        self.market.evening(2)
        self.assertEqual({w: n for w, n, *_ in self.market.places() if w < 0}, {-1: 5_000})
        self.assertEqual(sum(n for w, n, *_ in self.market.places() if w < 0), 20_000)
        self.sound()

    def test_nothing_stands_there_while_he_is_away_and_all_does_when_he_is_back(self):
        self.market.drop(20_000)
        self.market.go("cave")
        self.assertEqual((self.market.things(), self.market.places()), ([], [(0, 20_000, 0, 0)]))
        self.market.go("market", wait=8)
        self.assertEqual(self.market.places(), [(0, 20_000, 40, 20_000)])

    def test_a_month_away_takes_nothing_from_a_house(self):
        self.market.go("house").drop(20_000)
        self.market.go("market")
        self.market.game.wait(24 * 32)
        linger(self.market.game, 200)
        self.market.go("house", wait=8)
        self.assertEqual(self.market.places(), [(-1, 20_000, 40, 20_000)])
        self.sound()

    def test_a_save_and_a_load_change_nothing(self):
        self.market.drop(20_000, 1.5)  # In the middle of it
        twin = Market.of(self.market.game.save().load())
        linger(twin.game, 12)
        self.assertEqual(twin.places(), [(0, 20_000, 40, 20_000)])
        self.assertEqual((twin.purse, twin.loose(), twin.wrong()), (180_000, [], []))


class RoomTests(Played):
    """Gold in a room at an inn is safe for as long as the player has rented it."""

    gold = 10_000_000
    ALL = 9_000_000  # So much that some of it is left after an evening

    def lies(self, w):
        return sum(n for where, n, *_ in self.market.places() if where == w)

    def test_nobody_takes_gold_out_of_a_room_that_he_has_rented(self):
        market = self.market.rent().visit().drop(self.ALL, 12)
        before = market.land()
        market.evening()
        self.assertEqual((self.lies(-2), market.known()), (self.ALL, 0))
        self.sound()
        market.rent(False)  # A day is over, and from the next evening on people help themselves
        self.assertEqual(self.lies(-2), self.ALL)
        market.evening()
        (w, left, _, seen), = market.places()
        self.assertEqual((w, left, seen), (0, market.known(0), left))
        self.assertTrue(0 < left < self.ALL * 3 / 4, left)
        self.assertGreater(market.land() - before, self.ALL / 4 - 10_000)
        self.sound()

    def test_nothing_goes_before_his_eyes_there_either(self):
        market = self.market.rent().visit().drop(1_000_000)
        market.rent(False).evening()
        self.assertEqual((market.known(0), market.places(), len(market.things())), (0, [], 40))
        market.turn(270)
        self.assertEqual(market.things(), [])

    def test_nothing_is_safe_but_in_that_room(self):
        market = self.market
        for name, place, his, w in (
                ("in the room of somebody else", {}, False, 0), ("in his own", {}, True, -2),
                ("on the balcony behind it", dict(x=-100.0, y=-60.0), True, -2),
                ("at the top of the stairs, before its door", dict(x=-330.0, y=450.0, turn=0.0), True, 0),
                ("in the hall under it", dict(z=HALL), True, 0)):
            with self.subTest(name):
                before = self.lies(w)
                market.rent(his).visit(**place).drop(5_000)
                self.assertEqual(self.lies(w) - before, 5_000)
                self.sound()
        market.game.areas = {}  # An inn in none of the ten towns
        market.visit().drop(5_000)
        self.assertEqual(self.lies(-1), 5_000)

    def test_gold_in_the_room_does_not_join_gold_before_its_door(self):
        market = self.market.rent().visit(-240.0, 420.0, turn=0.0).drop(3_000)
        market.visit(-275.0, 420.0, turn=0.0).drop(4_000)
        self.assertEqual([row[:2] for row in market.places()], [(-2, 3_000), (0, 4_000)])
        market.visit(-240.0, 380.0, turn=0.0).drop(2_000)
        self.assertEqual([row[:2] for row in market.places()], [(-2, 5_000), (0, 4_000)])
        market.evening()
        self.assertEqual((self.lies(-2), self.lies(0)), (5_000, 0))
        self.sound()

    def test_whoever_rents_the_room_again_keeps_what_nobody_has_found(self):
        """Before the next evening it is still theirs. After it the gold on the floor stays the town's, and only what
        falls from now on is safe."""
        market = self.market.rent().visit().drop(self.ALL, 12).rent(False)
        market.drop(1_000)  # Meanwhile the room is anybody's
        self.assertEqual((self.lies(-2), self.lies(0)), (self.ALL, 1_000))
        market.rent().evening()
        self.assertEqual((self.lies(-2), self.lies(0)), (self.ALL, 0))
        market.rent(False).evening()
        left = self.lies(0)
        self.assertTrue(0 < left < self.ALL, left)
        market.rent().drop(50_000)
        self.assertEqual((self.lies(-2), self.lies(0)), (50_000, left))
        self.sound()
        market.evening()
        self.assertEqual(self.lies(-2), 50_000)
        self.assertLess(self.lies(0), left)
        self.sound()

    def test_after_some_days_at_once_the_rent_is_over_whatever_the_bed_says(self):
        """RentRoomScript gives the bed back when Skyrim gets round to it, which may be after our evening."""
        market = self.market.rent().visit().drop(self.ALL, 12)
        market.go("market").game.wait(3 * 24)
        linger(market.game, 60)
        self.assertEqual(self.lies(-2), 0)
        self.assertLess(self.lies(0), self.ALL / 4)
        self.sound()

    def test_he_takes_his_gold_up_in_the_room_and_after_the_rent(self):
        self.market = market = Market(gold=20_000).rent().visit().drop(20_000)
        self.assertEqual((market.lift(10), self.lies(-2)), (5_000, 15_000))
        market.rent(False)
        self.assertEqual(market.game.call(market.quest, "Before"), 15_000)
        self.assertEqual((market.lift(40), market.places(), market.known()), (15_000, [], 0))
        self.sound()

    def test_two_who_ask_at_once_and_a_save_at_any_moment_lose_no_coin(self):
        """SIStreet asks once more if nobody answers in time, and he may drop something in the same moment."""
        market = self.market.rent().visit().drop(1_000_000)
        market.visit(-240.0, 0.0).drop(60_000).rent(False)
        for seed in range(8):
            game = market.game.save()
            game.chooser = luck = random.Random(seed)
            twin = Market.of(game)
            threads = [game.start(twin.quest, "Before") for _ in range(2)]
            twin.player.DropObject(game, game.gold, 7_000)
            for _ in range(luck.randrange(60)):
                if not game.turn():
                    game.pass_time()
            for one in (game, game.save().load()):
                with self.subTest(seed, loaded=one is not game):
                    self.market = twin = Market.of(one)
                    linger(one, 12)
                    self.assertFalse(any(thread in one.threads for thread in threads))
                    self.assertEqual((self.lies(0), self.lies(-2), twin.purse), (1_067_000, 0, 8_933_000))
                    self.sound()

    def test_all_sixteen_places_in_rented_rooms(self):
        market = self.market.rent()
        for i in range(heap.PLACES):  # In the fields first, because no room is large enough for so many
            market.go("wood", MIDDLE[0] + 700 * (i % 4), MIDDLE[1] + 700 * (i // 4)).drop(60_000)
        market.keeper["Where"][:] = [-2] * heap.PLACES
        market.visit().drop(40_000)  # No place is left, so it goes back into the bag
        self.assertEqual((market.purse, self.lies(-2)), (self.gold - 960_000, 960_000))
        self.assertEqual(market.game.call(market.quest, "Before"), 0)
        market.rent(False)
        self.assertEqual(market.game.call(market.quest, "Before"), 960_000)
        self.sound()

    def test_an_older_save_of_this_step_gets_the_rooms(self):
        """Its script has the rows, but neither beds nor walls. The new plugin brings those, and what lies in the room
        of an inn already stays the town's."""
        files, scripts = built()
        contents, new = esp.load(files[NAME]), ("Beds", "Inns", "Walls")
        quest = next(row for row in contents.records if row.name == "SIHeapQuest")
        found = esp.read_scripts(b"QUST", quest.first(b"VMAD"))
        for name in new:
            del found.scripts[0].properties[name]
        quest.fields = [(tag, esp.write_scripts(b"QUST", found) if tag == b"VMAD" else data) for tag, data in quest.fields]
        skyrim = creation_kit() / "Data" / "Skyrim.esm"
        old = rehearse.world({**files, NAME: esp.dump(contents)}, scripts, skyrim, clamp=True)
        self.market = market = Market.__new__(Market).take(old, 500_000).rent().visit().drop(100_000)
        self.assertEqual(self.lies(0), 100_000)
        for name in new:  # The older script does not have them at all
            del market.keeper.values[market.keeper._slot(name)]
        self.market = market = Market.of(takeover.take_over(
            old, old.game.save(), rehearse.world(files, scripts, skyrim, clamp=True)).load())
        market.game.settle()
        market.rent().visit(-150.0, 0.0).drop(50_000)
        self.assertEqual((self.lies(0), self.lies(-2)), (100_000, 50_000))
        market.evening()
        self.assertEqual((self.lies(0), self.lies(-2)), (0, 50_000))
        self.sound()


class LiftTests(Played):
    gold = 20_000

    def test_he_takes_purse_by_purse_what_he_can_carry(self):
        self.market.give(50_000)
        self.market.drop(self.market.purse)
        self.assertEqual(self.market.places(), [(0, 70_000, 40, 70_000)])
        self.assertEqual(self.market.lift(), 1_750)
        self.assertAlmostEqual(self.market.keeper["Weight"], 0.01, 5)
        self.assertEqual(self.market.lift(30), 28_250)  # 300 at 0.01
        self.assertEqual(self.market.lift(), 0)
        self.assertIn("You cannot carry more. 40000 gold lies here.", self.market.game.notices)
        self.assertFalse(self.market.held)
        self.sound()

    def test_all_of_it_comes_back(self):
        self.market.drop(20_000)
        self.assertEqual(self.market.lift(40), 20_000)
        linger(self.market.game, 8)
        self.assertEqual((self.market.places(), self.market.things(), self.market.purse), ([], [], 20_000))
        self.sound()

    def test_somebody_else_takes_nothing(self):
        self.market.drop(5_000)
        thing = next(row for row in self.market.game.names.values() if isinstance(row, fake_forms.ObjectReference)
                     and row.base and row.base.name == "SIGoldPurse")
        thing.Activate(self.market.game, self.market.game.person("Brokk"))
        linger(self.market.game, 5)
        self.assertEqual(self.market.places(), [(0, 5_000, 10, 5_000)])


class LightTests(Played):
    weighs, gold = False, 3_000_000

    def test_a_coin_without_weight(self):
        """One grip takes the heap. A purse is a purse."""
        self.market.drop(3_000_000, 12)
        self.assertEqual((self.market.lift(), self.market.keeper["Weight"]), (3_000_000, 0.0))
        linger(self.market.game, 5)
        self.assertEqual((self.market.places(), self.market.things()), ([], []))


class BookTests(Played):
    gold = 1_500_000

    def test_the_town_finds_a_million_and_every_coin_adds_up(self):
        market = self.market
        market.drop(1_000_000)
        before = market.land()
        market.evening()
        left = market.known(0)
        self.assertLess(left, 400_000)
        self.assertEqual(sum(n for _, n, *_ in market.places()), left)
        self.assertGreater(market.land() - before, 550_000)
        self.sound()
        market.turn(120)
        self.assertEqual(sum(holds for *_, holds in market.places()), left)
        self.sound()

    def test_nothing_goes_before_anybodys_eyes(self):
        """The books have given it away, and one still sees it."""
        market = self.market
        market.drop(1_000_000)
        market.evening()
        self.assertLess(market.keeper["Lies"][0], 400_000)
        self.assertEqual([market.game.call(market.quest, name, 0) for name in ("Count", "Held")], [40, 1_000_000])
        self.assertEqual(len(market.things()), 40)
        market.turn(120)
        self.assertEqual(market.game.call(market.quest, "Held", 0), market.keeper["Lies"][0])
        self.assertLess(len(market.things()), 40)

    def test_nothing_goes_while_somebody_walks_past_in_front_of_it(self):
        """In a session on 27 December 2026 a sack went away before the player's eyes."""
        market = self.market
        market.drop(1_000_000)
        market.game.passing = 0.7
        market.evening()
        self.assertGreater(market.game.clocks["play"], market.game.passed)  # Somebody was in the way
        self.assertEqual([market.game.call(market.quest, name, 0) for name in ("Count", "Held")], [40, 1_000_000])

    def test_who_lifts_what_the_books_know_asks_them(self):
        market = self.market
        market.game.move(market.game.gold, 500_000, market.player, None)
        market.drop(1_000_000)
        self.assertEqual(market.game.call(market.quest, "Before"), 1_000_000)
        self.assertEqual((market.known(0), market.keeper["Fresh"][0]), (1_000_000, 0))
        market.books["mLies"][0] = 700  # Others have been there in this very evening, and nobody has told yet
        self.assertEqual(market.lift(), 700)
        self.assertEqual((market.known(0), market.books["mCoin"][heap.VISITOR]), (0, 0))
        self.assertEqual(market.lift(), 0)
        self.assertIn("Others have been here before you.", market.game.notices)
        market.game.call(market.quest, "News")
        market.turn(120)
        self.assertEqual((market.places(), market.things()), ([], []))

    def test_what_he_drops_in_the_middle_of_an_evening_waits_for_the_next(self):
        market = self.market
        market.drop(500_000)
        market.game.call(market.quest, "Before")
        market.drop(100_000)
        self.assertEqual((market.known(0), market.keeper["Fresh"][0]), (500_000, 100_000))
        market.game.call(market.quest, "News")
        linger(market.game, 5)
        self.assertEqual(sum(n for _, n, *_ in market.places()), 600_000)
        self.sound()

    def test_two_weeks_of_dropping_and_lifting(self):
        market = self.market
        for day in range(6):
            market.go("market")
            market.drop(min(market.purse, 90_000 * (1 + day % 3)))
            market.lift(day % 3)
            before = market.land() + market.purse + sum(n for _, n, *_ in market.places())
            market.evening()
            self.sound()
            made = market.land() + market.purse + sum(n for _, n, *_ in market.places()) - before
            self.assertLess(abs(made), 5_000)  # What the land's own trade with abroad moves in an evening


class BurdenTests(Played):
    """Whoever carries far too much coin."""

    def walks(self):
        return fake_ground.walks(self.market.player, self.market.game)

    def test_a_fortune_holds_him_until_he_has_dropped_enough(self):
        market = self.market
        self.assertEqual((market.held, self.walks()), (False, 100))
        market.give(FORTUNE)
        self.assertEqual((market.held, self.walks()), (True, 5))
        self.assertIn("You cannot walk away with so much gold. Drop some of it.", market.game.notices)
        for _ in range(30):  # And it goes on
            linger(market.game, 1.7)
            self.assertEqual(self.walks(), 5)
        self.assertEqual(sum(note.startswith("You cannot walk") for note in market.game.notices), 1)
        self.assertEqual(market.purse, FORTUNE)
        market.drop(FORTUNE - 95_000, 0)
        linger(market.game, 1)
        self.assertEqual(self.walks(), 5)  # 95,000 are more than three times 300
        market.drop(10_000, 0)
        linger(market.game, 1)
        self.assertEqual((market.held, self.walks()), (False, 100))
        self.assertEqual(market.player.values["carryweight"], 300)
        linger(market.game, 12)
        self.sound()

    def test_not_whom_coin_does_not_weigh_on(self):
        market = Market(weighs=False, gold=FORTUNE)
        linger(market.game, 20)
        self.assertEqual((market.held, fake_ground.walks(market.player, market.game)), (False, 100))
        iron = next(form for form in market.game.forms.values() if form.id == 0x05ACE4)
        market.game.move(iron, 2_000, None, market.player)  # A smith with too much iron and much light coin
        market.give(1_000)
        linger(market.game, 5)
        self.assertEqual((market.held, fake_ground.walks(market.player, market.game)), (False, 100))
        self.assertEqual(market.purse, FORTUNE + 1_000)

    def test_not_whom_other_things_weigh_down(self):
        iron = next(form for form in self.market.game.forms.values() if form.id == 0x05ACE4)
        self.market.game.move(iron, 2_000, None, self.market.player)
        self.market.give(29_000)
        self.assertEqual((self.market.held, self.walks()), (False, 100))
        self.market.give(2_000)
        self.assertEqual((self.market.held, self.walks()), (True, 5))

    def test_not_the_sick_with_an_ordinary_purse(self):
        self.market.player.values["carryweight"] = 5.0
        self.market.give(9_000)
        self.assertEqual((self.market.held, self.walks()), (False, 100))

    def test_riders_beasts_swimmers_and_people_in_a_story_go_free(self):
        market, player = self.market, self.market.player
        market.give(1_000_000)
        self.assertEqual(self.walks(), 5)
        scene = market.game.add(fake_ground.Scene("a story"), file=None)
        for name, value in (("rides", True), ("swims", True), ("beast", True), ("sits", True), ("scene", scene)):
            with self.subTest(name):
                setattr(player, name, value)
                linger(market.game, 7)
                self.assertEqual(self.walks(), 100)
                setattr(player, name, None)
                linger(market.game, 5)
                self.assertEqual(self.walks(), 5)
        market.game.bound = True
        linger(market.game, 3)
        self.assertEqual(self.walks(), 100)
        market.game.bound, market.game.safe = False, True
        linger(market.game, 3)
        self.assertEqual(self.walks(), 100)
        market.game.safe = False
        linger(market.game, 3)
        self.assertEqual(self.walks(), 5)
        self.assertEqual(market.purse, 1_000_000)

    def test_it_ends_by_itself_if_nobody_renews_it(self):
        self.market.give(1_000_000)
        for thing in self.market.game.things:
            if "siheapplayer" in thing.scripts:
                self.market.game.timers = {key: row for key, row in self.market.game.timers.items() if key[0] is not thing}
        linger(self.market.game, 8)
        self.assertEqual(self.walks(), 100)

    def test_a_save_keeps_it_and_the_plugin_that_goes_takes_it_along(self):
        self.market.give(1_000_000)
        saved = self.market.game.save()
        twin = saved.load()
        linger(twin, 5)
        self.assertEqual(fake_ground.walks(twin.player, twin), 5)
        saved.gold.weight = 0.0  # install.py --no-heavy
        game = saved.load()
        linger(game, 8)
        self.assertEqual((fake_ground.walks(game.player, game), Market.of(game).held), (100, False))
        other = Market(weighs=False, gold=1_000_000).drop(1_000)
        self.assertEqual((other.lift(2), other.keeper["Weight"]), (1_000, 0.0))
        other.game.gold.weight = 0.01  # And --heavy
        game = other.game.save().load()
        linger(game, 5)
        self.assertEqual((fake_ground.walks(game.player, game), Market.of(game).held), (5, True))
        self.assertEqual(game.player.items[game.gold], 1_000_000)


def package(name):
    """The folder of an earlier release, or None if nobody has kept it."""
    path = releases.packages().get(name)
    return path and path.parent


@unittest.skipUnless(creation_kit() and package("town-1"), "needs the Creation Kit and the packages of the releases")
class OldSaveTests(unittest.TestCase):
    def test_a_save_of_each_release_gets_the_heap_and_loses_nothing(self):
        skyrim, (files, scripts) = creation_kit() / "Data" / "Skyrim.esm", built()
        for name in sorted(releases.packages()):
            with self.subTest(name):
                old = takeover.world_of(*takeover.release(package(name), heavy=False), skyrim=skyrim, clamp=True)
                old.game.settle()
                old.game.play(5)
                old.game.move(old.game.gold, 1_000_000, None, old.game.player)
                saved = old.game.save()
                had = {thing.id & 0xFFFFFF: count for thing, count in saved.player.items.items() if count}
                new = rehearse.world({**files, **heavy()}, scripts, skyrim, clamp=True)
                game = takeover.take_over(old, saved, new).load()
                game.gold.weight = 0.01
                game.settle()
                new.game = game
                new.forms = {key: game.names[thing.name] for key, thing in new.forms.items() if thing.name in game.names}
                now = {thing.id & 0xFFFFFF: count for thing, count in game.player.items.items() if count}
                self.assertEqual({number: now.get(number) for number in had}, had)
                market = Market.__new__(Market).take(new)
                linger(game, 4)
                self.assertTrue(market.held)
                all_ = market.purse
                market.drop(all_)
                self.assertFalse(market.held)
                self.assertEqual(market.places(), [(0, all_, 40, all_)])
                market.evening()
                self.assertLess(market.known(0), all_)
                self.assertEqual(market.wrong(), [])


# Mistakes in the scripts: which one, the words that change, and which of the tests above has to notice it
BROKEN = {
    "a coin is lost whenever somebody lifts something": (
        "SIHeap", "        who.AddItem(Gold, n)\n", "        who.AddItem(Gold, n - 1)\n",
        LiftTests, "test_all_of_it_comes_back"),
    "the books do not hear who has lifted something": (
        "SIHeap", "            more = Fetch(w, more)\n", "", BookTests, "test_who_lifts_what_the_books_know_asks_them"),
    "the player gets richer in the books": (
        "SIHeap", "    coin[player] = coin[player] - n ;", "    ;",
        BookTests, "test_who_lifts_what_the_books_know_asks_them"),
    "sacks vanish before their eyes": (
        "SIHeap", "        If Seen(k, player, first)\n", "        If False\n",
        BookTests, "test_nothing_goes_before_anybodys_eyes"),
    "whoever walks past takes a sack along": (
        "SIHeap", "    If !sees && twice\n", "    If False\n",
        BookTests, "test_nothing_goes_while_somebody_walks_past_in_front_of_it"),
    "more than Skyrim can count stays there as one coin": (
        "SIHeap", "    If n < 32768\n", "    If True\n",
        LookTests, "test_with_gold_in_sixteen_places_nobody_loses_any"),
    "what is dropped too fast stays there as one coin": (
        "SIHeap", "    ElseIf n >= Few\n        Stays(coin, n)\n", "",
        LookTests, "test_whoever_drops_too_many_at_once_keeps_the_rest"),
    "each place takes forty things, however many places there are": (
        "SIHeap", "    If purses > 40\n        purses = 40\n    EndIf\n", "    purses = 40\n",
        LookTests, "test_never_more_than_128_things_and_every_place_shows_what_it_has"),
    "the bank counts as the town": (
        "SIHeap", "    If room && Closed.Find(room) >= 0\n", "    If False\n", PlaceTests, "test_whose_it_is"),
    "a rented room is like the market": (
        "SIHeap", "            Return Rented(it, room, t)\n", "            Return t\n",
        RoomTests, "test_nobody_takes_gold_out_of_a_room_that_he_has_rented"),
    "the hall under the room is as safe as the room": (
        "SIHeap", " < 100.0 ; Not in the hall below\n", " < 1000.0\n",
        RoomTests, "test_nothing_is_safe_but_in_that_room"),
    "gold in a room is safe for ever": (
        "SIHeap", "            If over || Beds[-2 - w].GetActorOwner() != player\n", "            If over\n",
        RoomTests, "test_nobody_takes_gold_out_of_a_room_that_he_has_rented"),
    "nobody comes while the stock script is late": (
        "SIHeap", "            If over || Beds", "            If Beds",
        RoomTests, "test_after_some_days_at_once_the_rent_is_over_whatever_the_bed_says"),
    "the books do not hear what has lain in a room": (
        "SIHeap", "                    Fresh[w] = Fresh[w] + Lies[k]\n", "",
        RoomTests, "test_nobody_takes_gold_out_of_a_room_that_he_has_rented"),
    "two who ask at once tell the books twice": (
        "SIHeap", "                If Where[k] == w ; Nobody else has asked meanwhile\n", "                If True\n",
        RoomTests, "test_two_who_ask_at_once_and_a_save_at_any_moment_lose_no_coin"),
    "a heap walls somebody in": (
        "SIHeap", "    Bool tight = free[k] == 0.0 || ", "    Bool tight = False && ",
        LookTests, "test_in_a_small_room_nobody_is_walled_in"),
    "a coin that waits can be picked up": (
        "SIHeap", "        coin.BlockActivation()\n        Wake(0.1)\n", "        Wake(0.1)\n",
        LookTests, "test_nothing_that_falls_can_be_picked_up_twice"),
    "somebody brings back what lies there as purses": (
        "SIHeap", "            Finders[i].Stop()\n", "", LookTests, "test_nobody_brings_back_what_has_become_purses"),
    "nobody looks again whether it is still too much": (
        "SIHeapPlayer", "        player.DispelSpell(Burden)\n        Step(player)\n", "",
        BurdenTests, "test_a_fortune_holds_him_until_he_has_dropped_enough"),
    "whoever is let go goes on creeping": (
        "SIHeapPlayer", "        player.DispelSpell(Burden)\n        Step(player)\n",
        "        player.DispelSpell(Burden)\n",
        BurdenTests, "test_a_fortune_holds_him_until_he_has_dropped_enough"),
    "whoever carries too much iron is held as well": (
        "SIHeapPlayer", "    If n * Keeper.Weight <= most\n", "    If False\n",
        BurdenTests, "test_not_whom_other_things_weigh_down"),
    "the weight is never asked for again": (
        "SIHeapPlayer", "    Keeper.Loaded()\n", "", BurdenTests,
        "test_a_save_keeps_it_and_the_plugin_that_goes_takes_it_along")}


def broken(name, old, new):
    """A script with this change, compiled once for each state of the scripts."""
    folder_of = rehearse.SOURCES
    source = (folder_of / f"{name}.psc").read_text(encoding="ascii")
    if source.count(old) != 1:
        raise ValueError(f"{name}.psc has {source.count(old)} times: {old}")
    source = source.replace(old, new)
    needed = "".join([source, *((folder_of / f"{one}.psc").read_text(encoding="ascii") for one in heap.SCRIPTS)])
    output = rehearse.BUILD / f"{name}-broken-{hashlib.sha256(needed.encode()).hexdigest()[:12]}"
    if not (output / f"{name}.pex").is_file():
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            for path in folder_of.glob("*.psc"):
                shutil.copyfile(path, Path(folder) / path.name)
            (Path(folder) / f"{name}.psc").write_text(source, encoding="ascii")
            rehearse.build_scripts([name], output, sources=folder)
    return pex.read((output / f"{name}.pex").read_bytes())


class BrokenTests(Played):
    def test_every_mistake_is_noticed(self):
        _, scripts = built()
        for title, (script, old, new, tests, name) in BROKEN.items():
            changed, make = {**scripts, script: broken(script, old, new)}, Market.__init__

            def begin(self, _=None, weighs=True, gold=0, changed=changed):
                make(self, changed, weighs, gold)

            with self.subTest(title), patch.object(Market, "__init__", begin):
                case = tests(name)
                case.setUp()
                with self.assertRaises((AssertionError, ValueError, Fault, AttributeError)):
                    getattr(case, name)()


@unittest.skipUnless(creation_kit(), "needs Skyrim SE with its Creation Kit")
class SessionTests(unittest.TestCase):
    """The live test, with the simulated game in place of Skyrim."""

    # Skyrim took 140 seconds for the evenings 2 to 13 of a new land, the simulated game 35 (27 December 2026). They come
    # all at once here, so silence.py, which goes by the calendar, would count them as one pause
    SLOWER = 4

    def lines(self, game, log):
        """All lines of this log through all lives, and the longest time that passed between two of them in one life."""
        told, longest = [], 0
        while True:
            heard, since = 0, None
            while not game.over:
                if not game.turn():
                    game.pass_time()
                if len(game.logs.get(log, ())) != heard:
                    heard, now = len(game.logs.get(log, ())), game.clocks["real"]
                    longest, since = max(longest, now - since if since else 0), now
            told += [line for title, lines in game.closed_logs if title == log for line in lines]
            if not game.dead:
                return told, float(longest)
            game = game.revive()

    def failed(self, **changed):
        test, (files, scripts) = session_heap.TEST, built()
        scripts = {**scripts, **rehearse.compiled(test.scripts), **changed}
        with patch.object(assembly, "build", lambda *_, **__: dict(files)):
            made = test.files(scripts, pictures=False)
        lines, longest = self.lines(rehearse.prepared(test, made, scripts).game, test.log.lower())
        self.assertIn(test.sentinel, lines[-1].lower())
        self.assertLess(longest * self.SLOWER, session.Session.silence, "session.py would end the game")
        self.assertEqual(sum("|picture|" in line for line in lines), session_heap.PICTURES)
        return [f"{claim} [{detail}]" for claim, held, detail in session_heap.claims("\n".join(lines)) if held is False]

    def test_every_claim_holds(self):
        self.assertEqual(self.failed(), [])

    def test_the_judge_reads_a_log_that_ends_anywhere(self):
        """The lines of the session of 27 December 2026 at 13:58, and after each of them it may be over."""
        said = '''event,2000,1|lies,2000,2000,2000,4,2.6,-0.0,0.1,1|inside,House,2000,0|frame,empty,0.016
            event,3000,1|lies,4000,4000,4000,8,2.6,0.2,6.0,1|frame,8 things,0.016|picked,4000,4000,0,0,8
            lies,1000000,1000000,1000000,40,5.3,6.0,42.8,1|lift,20210,20210,300.0,300.0,0.01|before,40,979790,979790
            life,1,40,979790,979790|days,million,1,1,7.5|evening,looks,40,39,975000,0,0|evening,turns,40,0,0,0,0
            road,0,20000,4000|room,rented,-2,6000000,6000000,0,0|room,over,0,1590000,1590000,1590000,1590000
            left,0,0|turned,absence,2|again,House,4000,4,2000|walk,light,0.0,100.0,300.0,5.0
            free,0.3|place,60000,40,60000|saved|end,0,10302412,4000'''.replace("\n", "|").split("|")
        for n in range(len(said) + 1):
            for held in (said[:n], said[n:]):
                found = [held for _, held, _ in session_heap.claims("\n".join(f"heap,{row.strip()}" for row in held))]
                self.assertIn(False, found)

    def test_it_notices_sacks_that_vanish_before_his_eyes(self):
        script, old, new, *_ = BROKEN["sacks vanish before their eyes"]
        found = self.failed(**{script: broken(script, old, new)})
        self.assertTrue(any("none of them goes" in claim for claim in found), found)


if __name__ == "__main__":
    unittest.main()
