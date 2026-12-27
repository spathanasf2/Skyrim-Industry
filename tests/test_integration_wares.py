"""Bread, ale, mead and iron ingots in the ordinary shops: the records, and customers in the simulated game.

The land is a stand-in at first, whose numbers and days a test can turn. Everything else is the finished mod with the
merchants, goods and lists of the installed game. What goes over the counters is then followed into the books of the real
land. Some tests go on with saves of the earlier releases, and the last ones play the live test."""

from collections import Counter
from fractions import Fraction
import functools
import hashlib
from pathlib import Path
import random
import shutil
import tempfile
import unittest
from unittest.mock import patch

from integration import assembly, esp, land, market, pex, price_ext, rehearse, releases, robot, session_wares, shops
from integration import takeover, wares
from integration.branch_plugin import NAME, SCRIPTS
from integration.build_counter import installed_game
from integration.compile import SOURCES, build_scripts
from integration.market import Window, linger
from integration.session_land import rules
from integration.vm import Fault
from integration.wares import ALE, BREAD, INGOT, MEAD, OTHER_BREAD
from records import iter_records
from tests.flash import Movie
from tests.test_integration_compile import creation_kit


TITLES = [good.title for good in wares.GOODS]
FRAME = Fraction(16, 1000)  # What a call to the engine takes
# Bread, ale and iron on some days, in percent of the usual
CHEAP, USUAL, DEAR, WORST = (50, 40, 43), (100, 100, 100), (400, 260, 227), (1000, 1000, 1027)
SELLERS = [keeper.name for keeper in wares.KEEPERS if any(keeper.usual)]


def sign(what, percent):
    """The number of the land that means so many percent."""
    return -(-percent * land.USUAL[what.lower()] // 100)


class StandIn:
    """The land as the shops see it: its numbers, and books that only know which day it is."""

    def __init__(self, builder, *_):
        self.builder = builder
        self.signs = {land.NAMED(town, what): (land.SIGN(number, i), land.USUAL.get(what.lower(), 0))
                      for town, number in land.TOWNS.items() for i, what in enumerate(land.WHAT)}
        builder.learn([{"name": "SIFabricBooks", "id": "1700"}, {"name": "SIFabricClock", "id": "1701"},
                       {"name": "SIStreetQuest", "id": "1702"}, *(
            {"name": name, "id": f"{number:X}"} for name, (number, _) in self.signs.items())])

    def add(self):
        for name, (number, value) in self.signs.items():
            self.builder.figure(name, f"{number:X}", value, "l")
        self.builder.plugin.quest(0x1700, "SIFabricBooks", start=True, once=True, scripts=[esp.Script("SIFabric")])
        self.builder.plugin.quest(0x1702, "SIStreetQuest", once=True, scripts=[esp.Script("SIStreet")])  # Both asleep
        self.builder.plugin.quest(0x1701, "SIFabricClock", once=True, scripts=[self.builder.script(
            "SIFabricClock", Books="SIFabricBooks", Crier="SIStreetQuest", Street=list(self.signs), Shown=[0] * len(self.signs),
            Roads=list(self.signs)[:1], Ways=[0])])


@functools.lru_cache(maxsize=2)
def built(ground=StandIn):
    """The mod with the stand-in for the land or with the real one, and with its scripts."""
    scripts = rehearse.compiled(SCRIPTS)
    with patch.object(land, "Land", ground):
        return assembly.build(creation_kit() / "Data", scripts), scripts


class Town:
    """Both towns, and a customer who goes from counter to counter."""

    def __init__(self, scripts=None, ground=StandIn):
        files, known = built(ground)
        self.world(rehearse.world(files, scripts or known, creation_kit() / "Data" / "Skyrim.esm", frame=FRAME,
                                  clamp=True))

    def world(self, made):
        market.open_shops(made, creation_kit() / "Data" / "Skyrim.esm")
        self.game = made.game
        self.game.settle()
        self.game.player.values["carryweight"] = 9999.0
        self.give("gold", 20_000)
        return self

    def copy(self, game=None):
        twin = object.__new__(Town)
        twin.game = game or self.game.save()
        return twin

    @property
    def wares(self):
        return self.game.instance(self.game.find("SIWaresQuest"), "SIWares")

    @property
    def shops(self):
        return self.game.instance(self.game.find("SIShopsQuest"), "SIShops")

    def thing(self, what):
        return self.game.gold if what == "gold" else self.game.market.thing(self.game, what)

    def keeper(self, name):
        return next(row for row in wares.KEEPERS if row.name == name)

    def person(self, name):
        rows = (*wares.KEEPERS, *shops.KEEPERS)
        return self.game.forms[next(row.person for row in rows if row.name == name)]

    def held(self, what, holder=None):
        return (holder or self.game.player).items.get(self.thing(what), 0)

    def give(self, what, count=1, holder=None):
        self.game.move(self.thing(what), count, None, holder or self.game.player)

    def evening(self, days=1, wait=1, **numbers):
        """The land has new numbers, in percent of the usual, as Whiterun=(100, 200, 100), and tells it."""
        for town, row in numbers.items():
            for what, percent in zip(wares.NUMBERS, row):
                self.game.find(land.NAMED(town, what)).value = float(sign(what, percent))
        books = self.game.instance(self.game.find("SIFabricBooks"), "SIFabric")
        books["sDays"] += days
        self.game.call(self.game.find("SIWaresQuest"), "News")
        linger(self.game, wait)
        return self

    def speak(self, name, wait=1.5):
        game, person = self.game, self.person(name)
        if game.player.cell is not person.cell:
            game.player.arrive(game, person.cell, person.position)
            linger(game, 1)
        person.Activate(game, game.player)
        linger(game, wait)

    def look(self, name, wait=1):
        window = Window(self.game, self.person(name))
        linger(self.game, wait)
        return window

    def leave(self, wait=4):
        game = self.game
        if game.window and game.window.open:
            game.window.close()
            linger(game, Fraction(1, 2))
        if game.talk:
            game.talk.leave()
        linger(game, wait)

    def visit(self, name):
        """What the window offers of the goods, as {title: [(count, price), ...]}. More than one is a second price."""
        self.speak(name)
        rows = self.rows(self.look(name))
        self.leave()
        self.game.leave()
        return rows

    def trade(self, name, *deals):
        """One talk with one window. Each deal is a title and how many the player buys, or below zero sells. Returns by
        how much the gold in the bag and in the merchant's own purse has changed."""
        self.speak(name)
        window = self.look(name)
        merchant = lambda: self.held("gold", window.person) + self.held("gold", window.chest)  # noqa: E731
        bag, own = self.held("gold"), merchant()
        for title, count in deals:
            offer = window.find(title, window.offers if count > 0 else window.goods)
            window.buy(offer, count) if count > 0 else window.sell(offer, -count)
            linger(self.game, 1)
        self.leave()
        return self.held("gold") - bag, merchant() - own

    @staticmethod
    def rows(window):
        found = {title: [(offer.count, offer.price) for offer in window.offers if offer.title == title]
                 for title in TITLES}
        return {title: rows for title, rows in found.items() if rows}

    def expected(self, name, numbers):
        """What the rule says about this counter at so many percent of the usual, in the same form."""
        keeper, asks = self.keeper(name), price_ext.factors(15)[0]
        found = {}
        for good, usual in zip(wares.GOODS, keeper.usual):
            percent = wares.percent(sign(good.follows, numbers[wares.NUMBERS.index(good.follows)]), good.follows)
            if usual and wares.count(usual, percent):
                found[good.title] = [(wares.count(usual, percent),
                                      price_ext.shown(wares.nearest(good, percent), asks))]
        return found

    def faults(self):
        """Everything of ours that is left behind once the customer has gone."""
        game, copies = self.game, {*self.game.find("SIWaresCopies").forms, *self.game.find("SICopies").forms}
        found = [f"{thread} goes on" for thread in game.threads if "SIWares" in str(thread) or "SIShop" in str(thread)]
        found += [f"{thing} keeps {held}" for thing in game.names.values()
                  if (held := copies & getattr(thing, "items", {}).keys())]
        if self.wares["Desk"].items:
            found.append(f"on the desk lies {self.wares['Desk'].items}")
        return found


@functools.lru_cache(maxsize=1)
def beginning():
    """Both towns on an ordinary day, after the first news. Take a copy."""
    return Town().evening(Whiterun=USUAL, Riften=USUAL)


@unittest.skipUnless(creation_kit(), "needs Skyrim SE with its Creation Kit")
class RecordTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.contents = esp.load(built()[0][NAME])
        cls.rows = {row.id: row for row in cls.contents.records}
        cls.names = {row.name: row for row in cls.rows.values() if row.name}
        cls.found = wares.goods(creation_kit() / "Data")

    def test_a_copy_differs_from_the_stock_thing_in_name_and_value_only(self):
        for number, name, good, value in wares.copies():
            row, stock = self.names[name], self.found[good.form]
            self.assertEqual((row.id, row.kind, row.text(b"FULL")), (0x01000000 | number, stock.kind, good.title))
            tag = b"ENIT" if row.kind == b"ALCH" else b"DATA"
            self.assertEqual(row.first(tag), value.to_bytes(4, "little") + stock.fields[tag][0][4:])
            fields = row.grouped()
            self.assertEqual(fields.keys(), stock.fields.keys())
            for other in fields.keys() - {b"EDID", b"FULL", tag}:
                self.assertEqual(fields[other], stock.fields[other], f"{name} {other}")

    def test_all_numbers_are_those_of_the_wares(self):
        numbers = [*wares.IDS.values(), *(number for number, *_ in wares.copies())]
        self.assertEqual(len(set(numbers)), len(numbers))
        self.assertTrue(all(0x1B00 <= number < 0x1C00 for number in numbers))

    def test_no_loose_thing_is_forgotten(self):
        """Every loaf, bottle and ingot that belongs to a shop of the two towns, wherever it stands."""
        data = installed_game() / "Data" / "Skyrim.esm"
        ours = {int(row.key[-6:], 16) for row in iter_records([data], {b"FACT"})
                if "Whiterun" in row.edid or "Riften" in row.edid}
        trades = market._stock(data, data.stat().st_mtime_ns).shops.keys() & ours
        goods, loose = {form for form, _ in wares.PLAIN}, set()
        for row in iter_records([data], {b"REFR"}):
            owner, base = (int.from_bytes(row.fields.get(tag, [b""])[0], "little") for tag in (b"XOWN", b"NAME"))
            if base in goods and owner in trades:
                loose.add(int(row.key[-6:], 16))
        self.assertGreater(len(trades), 20)
        self.assertEqual(loose, {thing for table in wares.TABLES for thing in table.things})

    def test_loose_things_have_an_owner_and_a_marker(self):
        for table in wares.TABLES:
            marker = self.rows[0x01000000 | wares.IDS[f"SI{table.name}"]]
            for thing in table.things:
                row = self.rows[thing]
                self.assertEqual((row.number(b"XOWN"), row.first(b"XESP")),
                                 (table.owner, marker.id.to_bytes(4, "little") + bytes(4)))
                stock = self.found[thing].fields
                self.assertEqual(row.first(b"DATA"), stock[b"DATA"][0])

    def test_the_script_and_the_module_count_alike(self):
        game, quest = beginning().copy().game, "SIWaresQuest"
        for percent in (1, 49, 50, 77, 100, 101, 141, 150, 199, 200, 260, 333, 699, 700, 999, 1000, 5000):
            for many in (6, 8, 12, 20):
                self.assertEqual(game.call(game.find(quest), "Count", many, percent), wares.count(many, percent))
            for i, good in enumerate(wares.GOODS):
                found = game.call(game.find(quest), "Nearest", i, percent)
                values = [value for good in wares.GOODS for value in good.values]
                self.assertEqual(values[found], wares.nearest(good, percent), (good.name, percent))


class Played(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not creation_kit():
            raise unittest.SkipTest("needs the Creation Kit's compiler and script sources")

    def setUp(self):
        self.town = beginning().copy()


class ShelfTests(Played):
    def test_before_the_first_news_every_shop_is_as_in_the_stock_game(self):
        town = Town()
        town.speak("Hulda")
        window = town.look("Hulda")
        self.assertFalse({offer.thing for offer in window.offers} & set(town.game.find("SIWaresCopies").forms))
        town.leave()
        self.assertIsNone(town.shops["LandIron"])

    def test_every_counter_has_one_price_and_as_many_as_the_rule_says(self):
        for numbers in (USUAL, CHEAP, DEAR, WORST):
            self.town.evening(Whiterun=numbers, Riften=numbers)
            for name in SELLERS:
                with self.subTest(name, numbers=numbers):
                    seen, wanted = self.town.visit(name), self.town.expected(name, numbers)
                    seen.pop("Iron Ingot", None) if name == "Elrindir" else None  # Those belong to SIShops
                    self.assertEqual(seen, wanted)
        self.assertEqual(self.town.faults(), [])

    def test_the_towns_differ(self):
        self.town.evening(Whiterun=(400, 100, 100), Riften=(50, 100, 100))
        self.assertEqual(self.town.visit("Hulda")["Bread"], [(1, 25)])
        self.assertEqual(self.town.visit("Keerava")["Bread"], [(16, 3)])

    def test_goods_get_fewer_until_the_next_evening(self):
        for _ in range(2):
            self.town.speak("Marise")
            window = self.town.look("Marise")
            window.buy(window.find("Bread"), 5)
            linger(self.town.game, 1)
            self.town.leave()
        self.assertEqual((self.town.held(BREAD), self.town.visit("Marise")["Bread"]), (10, [(2, 6)]))
        self.assertEqual(self.town.wares["Dealt"][3:6], [10, 0, 0])
        self.town.evening(days=0)  # A load brings news as well, but no new day
        self.assertEqual(self.town.visit("Marise")["Bread"], [(2, 6)])
        self.town.evening()
        self.assertEqual(self.town.visit("Marise")["Bread"], [(12, 6)])

    def test_two_who_share_a_chest_share_the_shelf(self):
        self.town.speak("Vekel")
        window = self.town.look("Vekel")
        window.buy(window.find("Ale"), 4)
        linger(self.town.game, 1)
        self.town.leave()
        self.assertEqual(self.town.visit("Dirge")["Ale"], [(6, 16)])

    def test_the_price_holds_from_the_first_word_to_the_end(self):
        """In the running game an evening goes on behind an open window."""
        town = self.town
        town.speak("Hulda")
        window = town.look("Hulda")
        town.evening(Whiterun=DEAR)
        self.assertEqual(town.rows(window), town.expected("Hulda", USUAL))
        window.buy(window.find("Ale"))
        linger(town.game, 1)
        self.assertEqual((town.held(ALE), town.rows(window)["Ale"]), (1, [(9, 16)]))
        town.leave()
        self.assertEqual(town.visit("Hulda"), town.expected("Hulda", DEAR))
        self.assertEqual(town.faults(), [])

    def test_whoever_speaks_again_at_once_on_a_new_day_sees_the_new_price(self):
        town = self.town
        town.speak("Hulda")
        town.look("Hulda")
        town.game.window.close()
        town.game.talk.leave()
        town.evening(Whiterun=DEAR, wait=Fraction(3, 10))  # The thread of the first talk still looks after her
        town.speak("Hulda")
        self.assertEqual(town.rows(town.look("Hulda")), town.expected("Hulda", DEAR))
        town.leave()
        self.assertEqual(town.faults(), [])


class SecondPriceTests(Played):
    """One stock bottle at the old price lay beside the dear one, first seen in the running game."""

    def test_the_bottle_in_her_own_pocket_is_not_for_sale(self):
        town = self.town.evening(Whiterun=DEAR, Riften=DEAR)
        for name in ("Keerava", "Hulda", "Saadia", "Vekel", "Talen-Jei", "Carlotta"):
            person = town.person(name)
            for what in (ALE, MEAD, BREAD, OTHER_BREAD):
                town.give(what, 1, person)
            with self.subTest(name):
                self.assertEqual(town.visit(name), town.expected(name, DEAR))
                self.assertEqual([town.held(what, person) for what in (ALE, MEAD, BREAD, OTHER_BREAD)], [1] * 4)
        self.assertEqual(town.faults(), [])

    def test_something_that_she_picks_up_during_the_talk_is_put_away_too(self):
        town = self.town.evening(Whiterun=DEAR)
        town.speak("Hulda")
        town.give(ALE, 1, town.person("Hulda"))
        self.assertEqual(town.rows(town.look("Hulda")), town.expected("Hulda", DEAR))
        town.leave()
        self.assertEqual(town.held(ALE, town.person("Hulda")), 1)

    def test_what_the_player_sells_goes_to_the_rest(self):
        town = self.town.evening(Whiterun=DEAR)
        for what, count in ((ALE, 5), (BREAD, 2), (OTHER_BREAD, 1)):
            town.give(what, count)
        town.speak("Hulda")
        window = town.look("Hulda")
        (loaves, dear), (bottles, high) = (town.rows(window)[title][0] for title in ("Bread", "Ale"))
        for title, count in (("Ale", 5), ("Bread", 2), ("Bread", 1)):
            window.sell(window.find(title, window.goods), count)
        linger(town.game, 1)
        both = {"Bread": [(loaves + 3, dear)], "Ale": [(bottles + 5, high)]}
        self.assertEqual({title: town.rows(window)[title] for title in both}, both)
        town.leave()
        seen = town.visit("Saadia")
        self.assertEqual({title: seen[title] for title in both}, both)
        self.assertEqual(town.wares["Dealt"][:3], [0, 0, 0])
        self.assertEqual(town.faults(), [])

    def test_whoever_sells_thousands_at_once_does_not_leave_an_old_price_behind(self):
        """What was left in the chest lay beside the ingots of the next evening, at a third of their price."""
        town = self.town.evening(Riften=CHEAP)
        town.give(INGOT, 2500)
        town.speak("Balimund")
        window = town.look("Balimund")
        window.sell(window.find("Iron Ingot", window.goods), 2500)
        town.leave()
        self.assertEqual(town.faults(), [])
        town.evening(Riften=DEAR)
        self.assertEqual(town.visit("Asbjorn"), town.expected("Asbjorn", DEAR))

    def test_loose_things_are_not_for_sale(self):
        """Neither the loaves on the counter of the Mare nor those in the Pawned Prawn, whose window would have them."""
        game = self.town.game
        shops_of = {shop.faction for person in game.living for shop in getattr(person, "shops", ())}
        for table in wares.TABLES:
            for number in table.things:
                self.assertNotIn(game.forms[number].owner.id, shops_of)
        bersi = game.forms.get(0x019DD0)
        if bersi:  # Only if another part of the mod names somebody in there
            self.assertEqual(self.town.rows(Window(game, bersi)), {})

    def test_a_hundred_visits_and_never_a_second_price(self):
        dice, town = random.Random(5), self.town
        for name in SELLERS:
            for what in dice.sample((ALE, MEAD, BREAD), 2):
                town.give(what, 1, town.person(name))
        for what in (ALE, MEAD, BREAD, INGOT):
            town.give(what, 100)
        for visit in range(50):
            if visit % 4 == 0:
                numbers = [tuple(int(100 * 2 ** dice.uniform(-1.5, 3.4)) for _ in wares.NUMBERS) for _ in range(2)]
                town.evening(Whiterun=numbers[0], Riften=numbers[1])
            name = dice.choice(SELLERS)
            town.speak(name, dice.choice((0.3, 1, 2)))
            for _ in range(2):
                window = town.look(name)
                for _ in range(dice.randint(0, 4)):
                    rows = [offer for offer in window.offers if offer.title in TITLES]
                    if rows and dice.random() < 0.5:
                        offer = dice.choice(rows)
                        window.buy(offer, dice.randint(1, offer.count))
                    elif mine := [offer for offer in window.goods if offer.title in TITLES]:
                        window.sell(dice.choice(mine), dice.randint(1, 3))
                    linger(town.game, 1)
                    double = {title: rows for title, rows in town.rows(window).items() if len(rows) > 1}
                    if name == "Elrindir":  # SIShops keeps what the player sells him beside its own
                        double.pop("Iron Ingot", None)
                    self.assertEqual(double, {}, f"visit {visit}, {name}")
                window.close()
                linger(town.game, 0.6)
            town.leave()
            self.assertEqual(town.faults(), [], f"visit {visit}, {name}")


class PocketTests(Played):
    """In the running game some pockets had one bottle more after each talk. The game fills them again now and then, and
    it no longer took for its own what had been on our desk."""

    def fill(self, *names):
        """From now on the game puts a drink into these pockets, and mostly a loaf."""
        rows = [[self.town.thing(what) if what else None for what in row]
                for row in ((ALE, ALE, MEAD, None), (BREAD, OTHER_BREAD, None))]
        for name in names:
            self.town.game.stock_pocket(self.town.person(name), *rows)

    def pocket(self, name):
        return {what: self.town.held(what, self.town.person(name)) for what in (ALE, MEAD, BREAD, OTHER_BREAD)}

    def slip(self, name, what, count=1):
        self.town.give(what, count)
        self.town.game.move(self.town.thing(what), count, self.town.game.player, self.town.person(name))
        linger(self.town.game, 1)

    def test_a_hundred_talks_and_nothing_gathers_and_nothing_of_theirs_is_lost(self):
        dice, town, names = random.Random(8), self.town, ("Hulda", "Talen-Jei")
        self.fill(*names)
        theirs = {name: dict.fromkeys((ALE, MEAD, BREAD, OTHER_BREAD), 0) for name in names}
        for talk in range(100):
            name = names[talk % 2]
            person, own = town.person(name), theirs[name]
            if dice.random() < 0.6:
                town.game.fill_pocket(person)
            if dice.random() < 0.1:
                what = dice.choice(list(own))
                self.slip(name, what)
                own[what] += 1
            before = self.pocket(name)
            town.speak(name)
            if talk % 10 < 2:  # With a window, which takes longer to play
                self.assertEqual({len(rows) for rows in town.rows(town.look(name)).values()} - {1}, set())
            self.assertEqual(set(self.pocket(name).values()), {0}, f"talk {talk}, {name}")
            town.leave()
            after = self.pocket(name)
            with self.subTest(talk=talk, name=name, theirs=own, before=before, after=after):
                self.assertTrue(all(own[what] <= after[what] <= before[what] for what in own))
                self.assertLessEqual(after[ALE] + after[MEAD] - own[ALE] - own[MEAD], 1)
                self.assertLessEqual(after[BREAD] + after[OTHER_BREAD] - own[BREAD] - own[OTHER_BREAD], 1)
        self.assertEqual(town.faults(), [])
        self.assertGreater(sum(map(sum, (own.values() for own in theirs.values()))), 4)

    def test_talk_after_talk_the_pocket_stays_as_it_is(self):
        self.fill("Keerava")
        self.slip("Keerava", ALE, 3)
        before = self.pocket("Keerava")
        for _ in range(3):
            self.town.visit("Keerava")
            self.assertEqual(self.pocket("Keerava"), before)

    def test_what_a_thief_leaves_is_theirs(self):
        """Nobody can tell the game's bottle from the one that somebody else put there."""
        town = self.town
        town.game.stock_pocket(town.person("Hulda"), [town.thing(ALE)])
        self.slip("Hulda", ALE)
        town.visit("Hulda")
        self.assertEqual(town.game.rob(town.person("Hulda"), town.thing(ALE), 1), 1)
        for _ in range(3):
            town.visit("Hulda")
            self.assertLessEqual(self.pocket("Hulda")[ALE], 2)
            self.assertGreaterEqual(self.pocket("Hulda")[ALE], 1)
            town.game.fill_pocket(town.person("Hulda"))


class CustomerTests(Played):
    """Who buys without a keyboard. Between the first look and the deal the shelf can change, and then the highlight stands
    on something else. In a session on 27 December 2026 that was a shield for 800 gold in place of an ingot."""

    WARES = "Apple", "Bread", "Cabbage", "Iron Boots", "Iron Ingot", "Iron Shield"

    def bought(self, script, *changes):
        """What the script takes from a window whose rows become others at these milliseconds, and when it goes."""
        rows, state, told = list(self.WARES), {"at": 0}, []

        def step(by):
            state["at"] = min(max(state["at"] + by, 0), len(rows) - 1)

        def entry(title):
            return {"text": title, "count": 1}

        shelf = {"__get__entryList": lambda: [*map(entry, rows), {"text": robot.ERRAND, "count": 1}],
                 "__get__selectedIndex": lambda: state["at"], "moveSelectionDown": lambda: step(1),
                 "__get__selectedEntry": lambda: entry(dict(enumerate(rows)).get(state["at"])),
                 "moveSelectionUp": lambda: step(-1), "onItemPress": lambda: told.append(rows[state["at"]])}
        lists = {"__get__ItemsList": lambda: shelf, "__get__CategoriesList": dict, "ShowItemsList": dict}
        movie = Movie(script + b"\0", Menu_mc={"InventoryLists_mc": lists, "onExitButtonPress": lambda: told.append("goes"),
                                               "onQuantityMenuSelect": dict})
        for moment, now, at in (*changes, (13_000, None, None)):
            movie.play((moment - movie.now) / 1000)
            if now:
                rows[:] = now
                state["at"] = state["at"] if at is None else at
        return told

    def test_a_row_that_moves_before_the_deal(self):
        careful, plain = market.customer(("Iron Ingot",)), robot.script(("Iron Ingot",))
        fewer, more = self.WARES[1:], ("Ale", *self.WARES)
        for changes, luck in (((), "Iron Ingot"), (((5_000, fewer, None),), "Iron Shield"),
                              (((5_000, more, None),), "Iron Boots"), (((8_400, fewer, 0),), "Bread"),
                              (((5_000, fewer, None), (6_000, more, None)), "Iron Boots"),
                              (((5_000, self.WARES[2:], None),), None), (((5_000, self.WARES, -1),), None)):
            with self.subTest(changes):
                self.assertEqual(self.bought(careful, *changes), ["Iron Ingot", "goes"])
                if luck:
                    self.assertEqual(self.bought(plain, *changes), [luck, "goes"])
        gone = [title for title in self.WARES if title != "Iron Ingot"]
        self.assertEqual(self.bought(careful, (5_000, gone, None)), ["goes"])

    def test_the_stock_window_takes_him(self):
        movie, script = robot.stock(), market.customer(("Iron Ingot",))
        self.assertEqual(market.window(("Iron Ingot",)), robot.with_script(movie, script))
        self.assertIn(b"moveSelectionUp\0", movie)

    def test_the_simulated_customer_does_the_same(self):
        for careful, bought in ((False, 0), (True, 1)):
            town = self.town.copy()
            game, hulda = town.game, town.person("Hulda")
            game.market.names, game.market.careful = ("Bread",), careful
            town.thing(0x05ACE5).title = robot.ERRAND
            town.give(0x05ACE5)
            town.speak("Hulda")
            hulda.ShowBarterMenu(game)
            linger(game, 6)
            before = town.held(BREAD) + town.held(OTHER_BREAD)
            first = min((offer for offer in game.window.offers if offer.holder is game.window.chest),
                        key=lambda offer: offer.title)
            self.assertLess(first.title, "Bread")
            game.move(first.thing, first.count, first.holder, None)
            game.window.read()
            linger(game, 7)
            town.leave()
            self.assertEqual(town.held(BREAD) + town.held(OTHER_BREAD) - before, bought)


class OwnershipTests(Played):
    def test_what_he_buys_becomes_the_ordinary_thing_and_what_he_owns_never_changes(self):
        town = self.town.evening(Whiterun=DEAR, Riften=DEAR)
        for what in (ALE, BREAD, OTHER_BREAD, INGOT):
            town.give(what, 3)
        before = dict(town.game.player.items)
        bought = ("Keerava", "Ale", ALE), ("Marise", "Bread", BREAD), ("Balimund", "Iron Ingot", INGOT)
        for name, title, what in bought:
            town.speak(name)
            window = town.look(name)
            offer = window.find(title)
            window.buy(offer)
            linger(town.game, 1)
            town.leave()
            before[town.thing(what)] += 1
            before[town.game.gold] -= offer.price
        self.assertEqual({thing: count for thing, count in town.game.player.items.items() if count}, before)
        self.assertEqual(town.faults(), [])

    def test_the_dead_keep_what_they_carried(self):
        """Nobody trades with them. The bottle and the loaf went away for as long as the player searched the pockets."""
        town, person = self.town, self.town.person("Hulda")
        for what in (ALE, BREAD):
            town.give(what, 1, person)
        town.speak("Hulda")
        person.Kill(town.game)  # In the middle of the talk
        town.leave()
        self.assertEqual(([town.held(what, person) for what in (ALE, BREAD)], town.faults()), ([1, 1], []))
        town.game.tell(person, "OnActivate", town.game.player)
        for _ in range(20):
            linger(town.game, Fraction(1, 10))
            self.assertEqual([town.held(what, person) for what in (ALE, BREAD)], [1, 1])

    def test_his_own_bread_brings_the_stock_price(self):
        town = self.town.evening(Whiterun=WORST)
        town.give(BREAD, 1)
        town.speak("Hulda")
        window = town.look("Hulda")
        self.assertEqual([(offer.count, offer.price) for offer in window.goods if offer.title == "Bread"],
                         [(1, price_ext.shown(2, price_ext.factors(15)[1], False))])

    def test_the_tables_are_bare_when_bread_is_dear_but_never_before_his_eyes(self):
        town, game = self.town, self.town.game
        loaf = game.forms[wares.TABLES[0].things[0]]
        there = town.person("Hulda")
        game.player.arrive(game, there.cell, there.position)
        town.evening(Whiterun=DEAR)
        self.assertFalse(loaf.disabled)
        game.leave()
        game.play(2)
        self.assertTrue(loaf.disabled)
        self.assertFalse(game.forms[wares.TABLES[3].things[0]].disabled)  # Riften has enough
        town.evening(Whiterun=USUAL)
        self.assertFalse(loaf.disabled)


class NeighbourTests(Played):
    """What SIWares and SIShops do at the same counter and about the same ingots."""

    def ingots(self, name):
        return self.town.visit(name).get("Iron Ingot")

    def test_an_ingot_in_whiterun_costs_the_higher_of_the_two_prices(self):
        town, asks = self.town, price_ext.factors(15)[0]
        ordinary = self.ingots("Ulfberth")
        self.assertEqual([price for _, price in ordinary], [price_ext.shown(7, asks)])
        town.evening(Whiterun=(100, 100, 200))
        (count, price), = self.ingots("Ulfberth")
        self.assertEqual(price, price_ext.shown(14, asks))
        self.assertLess(count, ordinary[0][0])
        town.game.instance(town.game.find("SIBranchQuest"), "SIBranch")["ironAt"] = 300
        self.assertEqual([price for _, price in self.ingots("Adrianne")], [price_ext.shown(21, asks)])
        town.evening(Whiterun=(100, 100, 54))
        self.assertEqual([price for _, price in self.ingots("Ulfberth")], [price_ext.shown(21, asks)])

    def test_steel_and_ore_stay_as_long_as_iron_is_only_a_little_dearer(self):
        """The land's iron stands above 107 percent on one day of five, for weeks on end, and hardly ever at 140. For
        all that time no smith in Whiterun had a single ingot of steel or a piece of ore."""
        for percent, stays in ((115, True), (139, True), (150, False)):
            town = self.town.copy()
            town.evening(Whiterun=(100, 100, percent))
            town.speak("Ulfberth")
            window = Window(town.game, town.person("Ulfberth"))
            before = [town.held(what, window.chest) for what in (shops.STEEL_INGOT, shops.ORE)]  # A refill just now
            linger(town.game, 1)
            with self.subTest(percent):
                self.assertTrue(all(before))
                self.assertEqual([town.held(what, window.chest) for what in (shops.STEEL_INGOT, shops.ORE)],
                                 before if stays else [0, 0])
                self.assertEqual([len(rows) for title, rows in town.rows(window).items() if title == "Iron Ingot"], [1])
                town.leave()
                self.assertEqual(town.faults(), [])

    def test_both_scripts_work_at_the_drunken_huntsman(self):
        self.town.evening(Whiterun=(100, 50, 200))
        self.town.game.instance(self.town.game.find("SIBranchQuest"), "SIBranch")["ironAt"] = 200
        self.town.shops["ironDays"][:] = [200] * 16
        self.town.game.player.values[market.MERCHANT] = 1.0  # Otherwise his window shows no ingots
        seen = self.town.visit("Elrindir")
        asks = price_ext.shown(14, price_ext.factors(15)[0])
        self.assertEqual((seen["Ale"], seen["Nord Mead"], seen["Iron Ingot"]), ([(12, 9)], [(12, 9)], [(4, asks)]))
        self.assertEqual(self.town.faults(), [])


class SaveTests(Played):
    def test_a_save_in_the_middle_of_a_talk(self):
        town = self.town.evening(Riften=DEAR)
        town.give(ALE, 1, town.person("Keerava"))
        town.speak("Keerava")
        town = town.copy(town.game.load())
        window = town.look("Keerava")
        self.assertEqual(town.rows(window), town.expected("Keerava", DEAR))
        window.buy(window.find("Ale"))
        town.leave()
        self.assertEqual((town.held(ALE), town.held(ALE, town.person("Keerava")), town.faults()), (1, 1, []))

    def test_a_talk_that_was_lost_gives_everything_back(self):
        town = self.town.evening(Riften=DEAR)
        town.give(ALE, 1, town.person("Keerava"))
        town.speak("Keerava")
        town.look("Keerava").buy(town.game.window.find("Ale"))
        for thread in list(town.game.threads):
            town.game.end(thread)
        town.leave()
        self.assertEqual(town.held(ALE, town.person("Keerava")), 0)
        town.speak("Marise", 5)  # The first three seconds it takes to see that nobody is at work any more
        self.assertEqual(town.rows(town.look("Marise")), town.expected("Marise", DEAR))
        town.leave()
        self.assertEqual((town.held(ALE), town.held(ALE, town.person("Keerava"))), (1, 1))
        town.visit("Keerava")
        self.assertEqual(town.faults(), [])


# With the books of the real land behind the counters

ROWS = "Went", "Paid", "Came", "Got"


class Land(Town):
    """Both towns with the land that lives behind them."""

    def __init__(self, scripts=None):
        super().__init__(scripts, land.Land)
        linger(self.game, 5)

    def copy(self, game=None):
        twin = object.__new__(Land)
        twin.game = game or self.game.save()
        return twin

    @property
    def books(self):
        return self.game.instance(self.game.find("SIFabricBooks"), "SIFabric")

    def noted(self):
        """What the books have not heard of yet: {row: six numbers}."""
        return {name: list(self.wares[name]) for name in ROWS}

    def coins(self):
        return sum(self.books["mCoin"])

    def pieces(self):
        """How many pieces of each good lie at all places of work, on shelves and as raw goods."""
        found, rules = Counter(), wares.books()
        for f in range(rules.GROUND0, rules.PLACES):
            good = self.books["mGood"][f]
            for row, kind in (("mStock", good), ("mIn1", rules.RAW1[good]), ("mIn2", rules.RAW2[good])):
                found[kind] += self.books[row][f]
        return found

    def settle(self):
        """What SIStreet does before an evening."""
        return self.game.call(self.game.find("SIWaresQuest"), "Before")

    def nights(self, count=1):
        """The player waits somewhere out of sight."""
        self.game.leave()
        self.game.play(24 * count)
        return self


@functools.lru_cache(maxsize=1)
def first_day():
    """The first day of the real land, at ordinary prices whatever land a game begins with. Take a copy."""
    return Land().evening(days=0, Whiterun=USUAL, Riften=USUAL)


class BookTests(unittest.TestCase):
    """What the player buys and sells goes into the books, once, and nothing else does."""

    @classmethod
    def setUpClass(cls):
        if not creation_kit():
            raise unittest.SkipTest("needs the Creation Kit's compiler and script sources")

    def setUp(self):
        self.town = first_day().copy()
        self.assertTrue(self.town.wares["Known"])

    def shopping(self, town=None):
        """Something at eight counters. Returns what the player has paid and got, and checks the merchants' own gold."""
        town = town or self.town
        for what, count in ((ALE, 9), (BREAD, 9), (MEAD, 2), (INGOT, 9)):
            town.give(what, count)
        paid = got = 0
        for name, *deals in (("Hulda", ("Bread", 3), ("Ale", 4), ("Ale", -5)), ("Saadia", ("Nord Mead", 2)),
                             ("Carlotta", ("Bread", 2), ("Ale", -2)), ("Elrindir", ("Bread", -3), ("Ale", 1)),
                             ("Keerava", ("Ale", 6), ("Bread", -2)), ("Talen-Jei", ("Nord Mead", -1)),
                             ("Marise", ("Bread", 1)), ("Balimund", ("Iron Ingot", -4)), ("Asbjorn", ("Iron Ingot", 2))):
            for deal in deals:
                bag, own = town.trade(name, deal)
                self.assertEqual(own, 0, f"{name} {deal} at the cost of the merchant's own gold")
                self.assertEqual(bag < 0, deal[1] > 0, (name, deal, bag))
                paid, got = paid - min(0, bag), got + max(0, bag)
        self.assertEqual(town.faults(), [])
        return paid, got

    def test_every_coin_and_every_piece_reaches_the_books_once(self):
        town = self.town
        coins, pieces = town.coins(), town.pieces()
        paid, got = self.shopping()
        self.assertEqual((town.coins(), town.pieces()), (coins, pieces))  # The books hear of it in the evening
        noted = town.noted()
        self.assertEqual((sum(noted["Paid"]), sum(noted["Got"])), (paid, got))
        self.assertEqual(noted["Went"], [5, 7, 0, 1, 6, 4])  # Bread, ale with mead, and ore in Whiterun, then in Riften
        self.assertEqual(noted["Came"], [3, 7, 0, 2, 1, 8])
        self.assertGreater(town.settle(), paid + got)
        self.assertEqual(town.coins() - coins, paid - got)
        self.assertEqual({good: town.pieces()[good] - pieces[good] for good, _ in wares.stuff()}, {0: -1, 1: -5, 3: 4})
        self.assertEqual((town.noted(), town.books["mCoin"][510]), (dict.fromkeys(ROWS, [0] * 6), 0))
        self.assertEqual((town.settle(), town.coins() - coins), (0, paid - got))

    def test_the_evening_finds_what_the_rules_would_find(self):
        """The same purchases in a land by the rules, before the first evening that is missing: every row is the same
        after one day, and after an absence."""
        for days in (1, 3):
            town = self.town.copy()
            self.shopping(town)
            by_the_rules = self.twin(town)
            for row in range(6):
                (good, _), place = wares.stuff()[row % 3], list(land.TOWNS.values())[row // 3]
                went, paid, came, got = (town.noted()[name][row] for name in ROWS)
                by_the_rules.coin[510] = paid
                if went > came or paid:
                    by_the_rules.bought(place, good, max(0, went - came), paid)
                if came > went or got:
                    by_the_rules.sold(place, good, max(0, came - went), got)
                by_the_rules.coin[510] = 0
            for _ in range(days):
                by_the_rules.day()
            town.nights(days)
            with self.subTest(days=days):
                self.assertEqual(town.books["sDays"], by_the_rules.days)
                self.assertEqual([name for name in ("coin", "stock", "in1", "ask", "talk", "food", "tie", "asked", "sign")
                                  if list(town.books[f"m{name.capitalize()}"]) != list(getattr(by_the_rules, name))], [])
                self.assertEqual(town.noted(), dict.fromkeys(ROWS, [0] * 6))

    def twin(self, town):
        """The land by the rules on this very day of this game."""
        clock = town.game.instance(town.game.find("SIFabricClock"), "SIFabricClock")
        made = rules().moved(rules().start(), clock["Joined"], town.books["sSeed"])
        while made.days < town.books["sDays"]:
            made.day()
        return made

    def test_a_save_in_the_middle_of_it_and_two_who_ask_at_once(self):
        town = self.town
        coins, pieces = town.coins(), town.pieces()[1]
        paid, got = self.shopping()
        quest, places = town.game.find("SIWaresQuest"), []
        thread = town.game.start(quest, "Before")
        for point in range(1, 40):
            thread.interrupts[point] = lambda game: places.append(game.save())
        town.game.finish(thread)
        self.assertGreater(len(places), 15)
        for luck, game in enumerate(places):
            for one in game.threads:
                one.interrupts.clear()
            game = game.load()
            game.chooser = random.Random(luck)  # Now one of the two, now the other
            other = self.town.copy(game)
            game.start(other.game.find("SIWaresQuest"), "Before")  # And the clock of the new session asks as well
            game.settle()
            self.assertEqual((other.coins() - coins, other.pieces()[1] - pieces, other.books["mCoin"][510]),
                             (paid - got, -5, 0))
            self.assertEqual(other.noted(), dict.fromkeys(ROWS, [0] * 6))

    def test_an_evening_in_the_middle_of_a_talk(self):
        """In the running game time goes on while somebody talks."""
        town = self.town
        coins = town.coins()
        town.speak("Hulda")
        window = town.look("Hulda")
        first = window.buy(window.find("Ale"), 3)
        linger(town.game, 1)
        town.settle()
        second = window.buy(window.find("Ale"), 2)
        linger(town.game, 1)
        self.assertEqual((town.coins() - coins, sum(town.noted()["Paid"])), (first, second))
        town.leave()
        town.settle()
        self.assertEqual(town.coins() - coins, first + second)

    def test_a_merchant_dies_in_the_middle_of_a_deal(self):
        town = self.town
        coins = town.coins()
        town.speak("Hulda")
        window = town.look("Hulda")
        paid = window.buy(window.find("Bread"), 2)
        town.person("Hulda").Kill(town.game)
        town.leave()
        town.settle()
        self.assertEqual((town.coins() - coins, town.held(BREAD), town.faults()), (paid, 2, []))

    def test_no_till_pays_more_than_it_can_spare(self):
        """The wages of a week stay in it. The player takes home what nobody can pay for, and hears why."""
        town = self.town
        town.give(ALE, 2000)
        till = town.wares["Till"][4]
        self.assertGreater(till, town.held("gold", town.game.forms[0x0A0704]))  # Her own 100 are no limit
        self.assertEqual(town.game.notices, [])
        bag, own = town.trade("Keerava", *[("Ale", -40)] * (till // 80 + 2))
        self.assertTrue(0 <= till - bag < 2 and own == 0, (till, bag, own))
        self.assertEqual(town.held(ALE), 2000 - town.wares["Came"][4])
        self.assertEqual(town.game.notices, ["There is no coin for more of that here today."])
        self.assertEqual(town.trade("Talen-Jei", ("Ale", -50))[0], 0)  # The same till stands behind both of them
        coins = town.coins()
        town.settle()
        self.assertEqual((coins - town.coins(), sum(town.noted()["Got"])), (bag, 0))
        f = town.game.call(town.game.find("SIFabricBooks"), "Counter", 4, 1, 1)
        self.assertGreaterEqual(town.books["mCoin"][f], town.books["mHands"][f] * town.books["mWage"][f])

    def test_what_a_till_cannot_pay_in_the_evening_it_owes(self):
        """Between the news and the evening somebody has robbed it."""
        town = self.town
        coins = town.coins()
        town.give(ALE, 50)
        bag, _ = town.trade("Keerava", ("Ale", -50))
        f = town.game.call(town.game.find("SIFabricBooks"), "Counter", 4, 1, 1)
        row, gone = town.books["mCoin"], []
        for place in range(16, 224):  # Everybody in Riften who sells ale
            if town.books["mGood"][place] == 1 and town.books["mHome"][place] == 4:
                left = min(row[place], town.books["mLaid"][place] + 7)
                gone.append((place, row[place] - left))
                row[place] = left
        self.assertIn(f, [place for place, _ in gone])
        town.settle()
        self.assertEqual(town.noted()["Got"][4], bag - 7)
        self.assertEqual(town.noted()["Came"], [0] * 6)
        for place, coin in gone:  # And it gets its coin back
            row[place] += coin
        town.settle()
        self.assertEqual(town.noted(), dict.fromkeys(ROWS, [0] * 6))
        self.assertEqual(coins - town.coins(), bag)

    def test_a_counter_never_shows_more_than_lies_in_the_books(self):
        town = self.town
        for place in range(16, 224):
            if town.books["mGood"][place] == 1 and town.books["mHome"][place] == 4:
                town.books["mStock"][place] = 5
        town.evening(days=0)
        self.assertEqual(town.wares["Lying"][4], 5)
        rows = town.visit("Keerava")
        self.assertEqual(sum(count for title in ("Ale", "Nord Mead") for count, _ in rows.get(title, ())), 5)
        town.trade("Keerava", ("Ale", 4))
        rows = town.visit("Vekel")
        self.assertEqual(sum(count for title in ("Ale", "Nord Mead") for count, _ in rows.get(title, ())), 1)

    def test_nobody_gets_rich_at_one_counter(self):
        """Not even with the best tongue of the land, on a day on which everything is cheap."""
        town = self.town
        town.game.player.values["speechcraft"] = 180.0  # As good as with every perk and potion
        for name, title, what in (("Hulda", "Ale", ALE), ("Keerava", "Bread", BREAD), ("Balimund", "Iron Ingot", INGOT)):
            town.evening(days=0, Whiterun=CHEAP, Riften=CHEAP)
            before = town.held("gold")
            town.speak(name)
            window = town.look(name)
            for _ in range(5):
                count = min(6, window.find(title).count)
                window.buy(window.find(title), count)
                linger(town.game, 1)
                window.sell(window.find(title, window.goods), count)
                linger(town.game, 1)
            town.leave()
            with self.subTest(name):
                self.assertLessEqual(town.held("gold"), before)
                self.assertEqual(town.held(what), 0)
        self.assertIn("That is cheap here today. Nobody pays more than it is worth.", town.game.notices)

    def test_something_else_is_bought_in_the_same_moment(self):
        """Nobody tells a script what a thing has cost. Then a loaf counts for what a loaf can cost."""
        town = self.town
        apple = town.game.market.thing(town.game, 0x064B2E)
        town.speak("Hulda")
        window = town.look("Hulda")
        loaf = window.find("Bread")
        town.game.move(apple, 1, None, window.chest)
        window.read()
        window.buy(window.find(loaf.title))
        dear = next(offer for offer in window.offers if offer.thing is apple)
        town.game.move(town.game.gold, 400, town.game.player, window.chest)  # The rarest apple of the land
        window.buy(dear)
        linger(town.game, 1)
        town.leave()
        paid = town.noted()["Paid"][0]
        self.assertTrue(loaf.price <= paid <= loaf.price + 2, (loaf.price, paid))

    def test_a_merchant_who_has_spent_the_coin_at_once(self):
        """Somebody buys three loaves and sells a sword before the script looks. The books get what is still there."""
        town = self.town
        coins, loaves = town.coins(), town.pieces()[0]
        town.speak("Hulda")
        window = town.look("Hulda")
        paid = window.buy(window.find("Bread"), 3)
        town.game.move(town.game.gold, town.held("gold", window.chest) - 5, window.chest, None)
        linger(town.game, 1)
        self.assertGreater(paid, 5)
        self.assertEqual((town.held("gold", window.chest), town.noted()["Paid"][0]), (0, 5))
        town.leave()
        town.settle()
        self.assertEqual((town.coins() - coins, town.pieces()[0] - loaves), (5, -3))

    def test_what_the_merchants_own_bag_has_paid_comes_back_to_it(self):
        """Whoever has already sold a lot there has emptied the chest, and then the window pays out of the merchant's bag.
        In Hulda's there is coin of the town. So it must not end up in the chest, which the stock game empties."""
        town = self.town
        till = town.wares["Till"][1]
        town.give(ALE, 40)
        for there, count in ((7, 20), (1, 1), (0, 10)):
            with self.subTest(there=there):
                town.give("gold", 157 - town.held("gold", town.person("Hulda")), town.person("Hulda"))
                town.speak("Hulda")
                window = town.look("Hulda")
                town.game.move(town.game.gold, town.held("gold", window.chest) - there, window.chest, None)
                bag = town.held("gold")
                got = window.sell(window.find("Ale", window.goods), count)
                linger(town.game, 1)
                town.leave()
                self.assertGreater(got, there)
                self.assertEqual(town.held("gold") - bag, got)
                self.assertEqual((town.held("gold", window.chest), town.held("gold", window.person)), (there, 157))
        self.assertEqual(till - town.wares["Till"][1], sum(town.noted()["Got"]))
        town.wares["Till"][1] = 0  # Nobody can pay for more of it, so the player gives the coin back
        window = (town.speak("Hulda"), town.look("Hulda"))[1]
        bag = town.held("gold")
        self.assertGreater(window.sell(window.find("Ale", window.goods), 5), 0)
        linger(town.game, 1)
        town.leave()
        self.assertEqual(town.held("gold"), bag)
        self.assertEqual((town.held("gold", window.chest), town.held("gold", window.person)), (0, 157))
        apple = town.game.market.thing(town.game, 0x064B2E)
        town.game.move(apple, 5, None, town.game.player)
        town.speak("Hulda")
        window = town.look("Hulda")
        spent = window.sell(next(offer for offer in window.goods if offer.thing is apple), 5)
        linger(town.game, 1)
        paid = window.buy(max((offer for offer in window.offers if offer.title not in TITLES), key=lambda one: one.price))
        linger(town.game, 1)
        self.assertGreater(paid, window.sell(window.find("Ale", window.goods), 3))
        linger(town.game, 1)
        town.leave()
        self.assertGreater(spent, 0)  # That was her own coin, and she has five apples for it
        self.assertEqual((town.held("gold", window.chest), town.held("gold", window.person)), (paid, 157 - spent))

    def test_whoever_brings_iron_every_day_is_seen_on_the_smiths_shelf(self):
        town, seen = self.town, []
        smith = town.game.call(town.game.find("SIFabricBooks"), "Counter", 4, 3, 1)
        town.books["mBond"][smith] = 0  # Nobody else has brought him much lately
        twin = town.copy()
        for one in (town, twin):
            for _ in range(3):
                if one is town:
                    one.give(INGOT, 5)
                    one.trade("Balimund", ("Iron Ingot", -5))
                one.nights()
            (count, _), = one.visit("Balimund")["Iron Ingot"]
            smith = one.game.call(one.game.find("SIFabricBooks"), "Counter", 4, 3, 1)
            seen.append((count, one.books["mTie"][smith] == 510))
            self.assertEqual(count, one.books["mIn1"][smith] // 2)
        (more, knows), (less, not_him) = seen
        self.assertGreater(more, less + 3)
        self.assertEqual((knows, not_him), (True, False))


class PriceTests(unittest.TestCase):
    def test_nobody_earns_more_than_the_towns_differ(self):
        """Whoever buys at one counter and sells at another, or tomorrow, whatever they can talk others into: at most the
        difference between what the thing is worth here and there. That is what a carter earns, and a till ends it."""
        most = 0
        for good in wares.GOODS:
            for speech in (0, 15, 50, 100, 140, 173, 400):
                asks, pays = price_ext.factors(speech, 0.6, 1.6)
                for here in good.values:
                    for there in good.values:
                        coin = 100 * price_ext.shown(good.worth, pays, False)
                        _, got = wares.taken(100, coin, there, 10_000, 10_000)
                        gain = got - 100 * price_ext.shown(here, asks)
                        self.assertLessEqual(gain, 100 * max(0, there - here), (good.name, speech, here, there))
                        most = max(most, gain)
        self.assertGreater(most, 0)  # It pays to be a carter
        self.assertEqual(wares.taken(100, 500, 9, 120, 1000), (24, 120))
        self.assertEqual(wares.taken(100, 500, 9, 1200, 7), (7, 35))
        self.assertEqual(wares.taken(10, 0, 9, 0, 7), (7, 0))


def package(name):
    """The folder of an earlier release, or None if nobody has kept it."""
    path = releases.packages().get(name)
    return path and path.parent


@unittest.skipUnless(creation_kit() and package("town-1"), "needs the Creation Kit and the packages of the releases")
class OldSaveTests(unittest.TestCase):
    def test_a_talk_goes_on_from_a_save_of_the_first_land(self):
        """The save holds it in the middle, with the instructions of that release. What was bought in those days stays
        outside the books, and what is bought from now on goes into them."""
        skyrim, (files, scripts) = creation_kit() / "Data" / "Skyrim.esm", built(land.Land)
        for name in ("town-4", "town-4b"):
            if not package(name):
                continue
            with self.subTest(name):
                old = takeover.world_of(*takeover.release(package(name), heavy=False), skyrim=skyrim, clamp=True)
                old.game.settle()
                old.game.play(5)
                hulda = old.game.forms[wares.KEEPERS[0].person]
                old.game.player.arrive(old.game, hulda.cell, hulda.position)
                hulda.Activate(old.game, old.game.player)
                linger(old.game, 2)
                script = old.game.instance(old.game.find("SIWaresQuest"), "SIWares")
                self.assertTrue([one for one in old.game.threads if "SIWares" in str(one)])
                script["Dealt"][0] = 30
                new = rehearse.world(files, scripts, skyrim, frame=FRAME, clamp=True)
                game = takeover.take_over(old, old.game.save(), new).load()
                game.living.append(game.talk)  # The simulated update forgets that somebody is talking
                game.settle()
                new.game = game
                new.forms = {key: game.names[thing.name] for key, thing in new.forms.items() if thing.name in game.names}
                town = Town.world(object.__new__(Land), new)
                linger(game, 2)
                window = town.look("Hulda")
                loaves, bottles, coins = town.held(BREAD), town.held(ALE), town.coins()
                paid = window.buy(window.find("Bread"), 2) + window.buy(window.find("Ale"))
                linger(game, 1)
                town.leave()
                self.assertEqual((town.held(BREAD) - loaves, town.held(ALE) - bottles, town.faults()), (2, 1, []))
                self.assertEqual((sum(town.noted()["Paid"]), town.noted()["Went"][:2]), (paid, [2, 1]))
                town.settle()
                self.assertEqual((town.coins() - coins, town.wares["Dealt"][0]), (paid, 32))
                self.assertEqual(list(town.wares["Normal"]), [land.USUAL[what.lower()] for what in wares.NUMBERS])
                own = town.held("gold", town.game.forms[0x09CAFB])
                self.assertLess(town.trade("Hulda", ("Nord Mead", 1), ("Bread", -1))[0], 0)
                self.assertEqual(town.held("gold", town.game.forms[0x09CAFB]), own)

    def test_a_save_of_each_release_gets_the_wares_and_loses_nothing(self):
        skyrim, (files, scripts) = creation_kit() / "Data" / "Skyrim.esm", built()
        for name in ("town-1", "town-2", "town-3"):
            if not package(name):
                continue
            with self.subTest(name):
                old = takeover.world_of(*takeover.release(package(name), heavy=False), skyrim=skyrim, clamp=True)
                old.game.settle()
                old.game.play(5)
                for thing in [thing for thing in old.game.forms.values() if thing.id in (INGOT,)]:
                    old.game.move(thing, 7, None, old.game.player)
                saved = old.game.save()
                had = {thing.id & 0xFFFFFF: count for thing, count in saved.player.items.items() if count}
                new = rehearse.world(files, scripts, skyrim, frame=FRAME, clamp=True)
                game = takeover.take_over(old, saved, new).load()
                game.settle()
                new.game = game
                new.forms = {key: game.names[thing.name] for key, thing in new.forms.items()
                             if thing.name in game.names}
                town = Town.world(object.__new__(Town), new)
                town.game.move(town.game.gold, 20_000, town.game.player, None)
                now = {thing.id & 0xFFFFFF: count for thing, count in game.player.items.items() if count}
                self.assertEqual({number: now.get(number) for number in had}, had)
                town.give("gold", 20_000)
                town.evening(Whiterun=DEAR, Riften=USUAL)
                self.assertEqual(town.visit("Hulda"), town.expected("Hulda", DEAR))
                self.assertEqual(town.visit("Keerava"), town.expected("Keerava", USUAL))
                self.assertEqual(town.faults(), [])


# Mistakes in SIWares.psc: the words that change, and which of the tests above has to notice it
BROKEN = {
    "she sells her own bottle": (
        ("    guest.RemoveItem(Plain, 99999, True, Desk)\n" * 2, ""),
        SecondPriceTests, "test_the_bottle_in_her_own_pocket_is_not_for_sale"),
    "she never gets it back": (
        ("        Desk.RemoveItem(Plain, 99999, True, guest)\n", ""),
        SecondPriceTests, "test_the_bottle_in_her_own_pocket_is_not_for_sale"),
    "bottles gather in her pocket": (
        ("            Renew(owner.Pocket, owner.Filled)\n", ""),
        PocketTests, "test_a_hundred_talks_and_nothing_gathers_and_nothing_of_theirs_is_lost"),
    "what the player has slipped her goes with the old bottle": (
        ("            filled[k] = now[k] > pocket[k]\n", "            filled[k] = True\n"),
        PocketTests, "test_a_hundred_talks_and_nothing_gathers_and_nothing_of_theirs_is_lost"),
    "what he sells keeps the stock price": (
        ("    If held == 0 && chest.GetItemCount(sold) == 0\n", "    If held == 0\n"),
        SecondPriceTests, "test_what_the_player_sells_goes_to_the_rest"),
    "the price changes during the talk": (
        ("    While patience > 0.0 && (!next || (next == speaker && day == today))",
         "    While patience > 0.0 && (!next || next == speaker)"),
        ShelfTests, "test_whoever_speaks_again_at_once_on_a_new_day_sees_the_new_price"),
    "each news brings fresh goods": (
        ("    fresh = keeper.Day != day\n", "    fresh = True\n"),
        ShelfTests, "test_goods_get_fewer_until_the_next_evening"),
    "a refill goes unnoticed": (
        ("            If chest.GetItemCount(Mark) == 0\n                Lay()\n            EndIf\n", ""),
        ShelfTests, "test_every_counter_has_one_price_and_as_many_as_the_rule_says"),
    "loaves vanish before his eyes": (
        ("            If TableRooms[i] == here\n", "            If False\n"),
        OwnershipTests, "test_the_tables_are_bare_when_bread_is_dear_but_never_before_his_eyes"),
    "a copy stays in his bag": (
        ("            player.AddItem(Goods.GetAt(i), out[i], True)", "            player.AddItem(copy[i], out[i], True)"),
        BookTests, "test_every_coin_and_every_piece_reaches_the_books_once"),
    "the books hear it every evening anew": (
        ("    Paid[row] = Paid[row] - cost\n", ""), BookTests, "test_every_coin_and_every_piece_reaches_the_books_once"),
    "two who ask at once tell it twice": (
        ("    Paid[row] = Paid[row] - cost\n    Got[row] = 0\n",
         "    Got[row] = 0\n    Books.Counter(place, good, 1)\n    Paid[row] = 0\n"),
        BookTests, "test_a_save_in_the_middle_of_it_and_two_who_ask_at_once"),
    "the merchant keeps the coin as well": (
        ("            chest.RemoveItem(Gold, due, True)\n", ""),
        BookTests, "test_every_coin_and_every_piece_reaches_the_books_once"),
    "the chest keeps what her own bag has paid": (
        ("        chest.RemoveItem(Gold, back, True, guest)\n", ""),
        BookTests, "test_what_the_merchants_own_bag_has_paid_comes_back_to_it"),
    "she gets back what she has paid for something else": (
        ("            bag = guest.GetItemCount(Gold) ; They may have paid for something else out of it\n", ""),
        BookTests, "test_what_the_merchants_own_bag_has_paid_comes_back_to_it"),
    "the till has no bottom": (
        ("        takes = has * n / c\n", ""), BookTests, "test_no_till_pays_more_than_it_can_spare"),
    "whoever talks well gets rich at one counter": (
        ("            c = Between(c, 0, back[i] * value[i]) * takes / back[i]\n",
         "            c = c * takes / back[i]\n"), BookTests, "test_nobody_gets_rich_at_one_counter"),
    "what a till cannot pay is forgotten": (
        ("        Got[row] = Got[row] + due\n", ""),
        BookTests, "test_what_a_till_cannot_pay_in_the_evening_it_owes"),
    "a counter shows what is not there": (
        ("                If left[i] > lies || (usual[i] > 0 && Pieces[sort] > 1)\n", "                If False\n"),
        BookTests, "test_a_counter_never_shows_more_than_lies_in_the_books")}


def broken(changes):
    """SIWares with these changes, compiled once for each state of the scripts."""
    source = (SOURCES / "SIWares.psc").read_text(encoding="ascii")
    for old, new in changes:
        if source.count(old) != 1:
            raise ValueError(f"SIWares.psc has {source.count(old)} times: {old}")
        source = source.replace(old, new)
    needed = [source, *((SOURCES / f"{name}.psc").read_text(encoding="ascii") for name in ("SIWaresKeeper", "SIShops"))]
    output = rehearse.BUILD / f"SIWares-broken-{hashlib.sha256(''.join(needed).encode()).hexdigest()[:12]}"
    if not (output / "SIWares.pex").is_file():
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            for path in SOURCES.glob("*.psc"):
                shutil.copyfile(path, Path(folder) / path.name)
            (Path(folder) / "SIWares.psc").write_text(source, encoding="ascii")
            build_scripts(["SIWares"], output, sources=folder)
    return pex.read((output / "SIWares.pex").read_bytes())


class BrokenTests(Played):
    def test_every_mistake_is_noticed(self):
        _, scripts = built()
        for title, (*changes, tests, name) in BROKEN.items():
            case, spoilt = tests(name), {**scripts, "SIWares": broken(changes)}
            case.town = (Land(spoilt).evening(days=0, Whiterun=USUAL, Riften=USUAL) if tests is BookTests else
                         Town(spoilt).evening(Whiterun=USUAL, Riften=USUAL))
            with self.subTest(title), self.assertRaises((AssertionError, ValueError, Fault, AttributeError)):
                getattr(case, name)()


class SessionTests(unittest.TestCase):
    """The live test, with the simulated game in place of Skyrim and with the real land."""

    @classmethod
    def setUpClass(cls):
        if not creation_kit():
            raise unittest.SkipTest("needs the Creation Kit's compiler and script sources")

    def failed(self, *changes):
        """The claims that do not hold. Each change is one to SIWares.psc."""
        test, (files, scripts) = session_wares.TEST, built(land.Land)
        scripts = {**scripts, **rehearse.compiled(test.scripts)}
        scripts |= {"SIWares": broken(changes)} if changes else {}
        with patch.object(assembly, "build", lambda *_, **__: dict(files)):
            made = test.files(scripts, pictures=False)
        self.lines = rehearse.finish(rehearse.prepared(test, made, scripts).game)[test.log.lower()]
        self.assertIn(test.sentinel, self.lines[-1].lower())
        return [claim for claim, held, _ in session_wares.claims("\n".join(self.lines)) if held is False]

    def test_every_claim_holds(self):
        self.assertEqual(self.failed(), [])
        # The running game rolls a merchant's own purse anew when they are shown again, and here it does so too
        visits = [line.split(",") for line in self.lines if line.startswith("wares,visit,")]
        self.assertGreater(sum(row[-1] != row[-2] for row in visits), 9)
        for n in range(len(self.lines) - 1):  # The judge reads a log that ends anywhere
            self.assertIn(False, [held for _, held, _ in session_wares.claims("\n".join(self.lines[:n]))])

    def test_it_notices_coin_that_stays_in_the_chest(self):
        found = self.failed(BROKEN["the merchant keeps the coin as well"][0])
        self.assertEqual({claim.split(": ")[1] for claim in found}, {"the merchant's own gold stays what it is"})
        self.assertGreater(len(found), 7)

    def test_it_notices_coin_out_of_her_purse_that_stays_in_the_chest(self):
        self.assertEqual(self.failed(BROKEN["the chest keeps what her own bag has paid"][0])[:1],
                         ["6 Hulda: the merchant's own gold stays what it is"])

    def test_it_notices_a_bottle_out_of_the_pocket(self):
        """The fault that the running game has shown."""
        found = self.failed(BROKEN["she sells her own bottle"][0])
        self.assertTrue([claim for claim in found if "Ale for" in claim], found)
        self.assertTrue([claim for claim in found if "is put away during the talk" in claim], found)

    def test_it_notices_a_pocket_that_fills_up(self):
        """That is what the running game has shown."""
        found = self.failed(BROKEN["bottles gather in her pocket"][0])
        self.assertTrue(found)
        self.assertEqual({claim.split(": ")[1] for claim in found},
                         {"and no more of the game's own than one drink and one loaf"})


if __name__ == "__main__":
    unittest.main()
