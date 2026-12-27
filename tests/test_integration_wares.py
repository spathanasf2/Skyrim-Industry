"""Bread, ale, mead and iron ingots in the ordinary shops: the records, and customers in the simulated game.

The land is a stand-in here, whose numbers and days a test can turn. Everything else is the finished mod with the
merchants, goods and lists of the installed game. Some tests go on with saves of the earlier releases, and the last ones
play the live test."""

from fractions import Fraction
import functools
import hashlib
from pathlib import Path
import random
import shutil
import tempfile
import unittest
from unittest.mock import patch

from integration import assembly, esp, land, market, pex, price_ext, rehearse, releases, session_wares, shops, takeover
from integration import wares
from integration.branch_plugin import NAME, SCRIPTS
from integration.build_counter import installed_game
from integration.compile import SOURCES, build_scripts
from integration.market import Window, linger
from integration.vm import Fault
from integration.wares import ALE, BREAD, INGOT, MEAD, OTHER_BREAD
from records import iter_records
from tests.test_integration_compile import creation_kit


ALL_SCRIPTS = tuple(dict.fromkeys((*SCRIPTS, *wares.SCRIPTS, *land.SCRIPTS)))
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
        builder.learn([{"name": "SIFabricBooks", "id": "1700"}, *(
            {"name": name, "id": f"{number:X}"} for name, (number, _) in self.signs.items())])

    def add(self):
        for name, (number, value) in self.signs.items():
            self.builder.figure(name, f"{number:X}", value, "l")
        self.builder.plugin.quest(0x1700, "SIFabricBooks", start=True, once=True, scripts=[esp.Script("SIFabric")])


class Together:
    """Several parts in the place of one, for as long as assembly.py does not know the wares."""

    def __init__(self, *parts):
        self.parts = parts

    def add(self):
        for part in self.parts:
            part.add()


@functools.lru_cache(maxsize=2)
def built(ground=StandIn):
    """The mod with the stand-in for the land or with the real one, and with its scripts."""
    data, scripts, last = creation_kit() / "Data", rehearse.compiled(ALL_SCRIPTS), assembly.talk.Talk
    if hasattr(assembly, "wares"):
        change = patch.object(land, "Land", ground)
    else:
        change = patch.object(assembly.talk, "Talk", lambda builder, words: Together(
            ground(builder, land.start_land()), wares.Wares(builder, data), last(builder, words)))
    with change:
        return assembly.build(data, scripts), scripts


class Town:
    """Both towns, and a customer who goes from counter to counter."""

    def __init__(self, scripts=None):
        files, known = built()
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


def package(name):
    """The folder of an earlier release, or None if nobody has kept it."""
    path = releases.packages().get(name)
    return path and path.parent


@unittest.skipUnless(creation_kit() and package("town-1"), "needs the Creation Kit and the packages of the releases")
class OldSaveTests(unittest.TestCase):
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
        ("                Exchange()\n                TakeIn()\n", "                Exchange()\n"),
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
        ("        player.AddItem(Goods.GetAt(good), held, True)", "        player.AddItem(thing, held, True)"),
        OwnershipTests, "test_what_he_buys_becomes_the_ordinary_thing_and_what_he_owns_never_changes")}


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
            case = tests(name)
            case.town = Town({**scripts, "SIWares": broken(changes)}).evening(Whiterun=USUAL, Riften=USUAL)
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
        lines = rehearse.finish(rehearse.prepared(test, made, scripts).game)[test.log.lower()]
        self.assertIn(test.sentinel, lines[-1].lower())
        return [claim for claim, held, _ in session_wares.claims("\n".join(lines)) if held is False]

    def test_every_claim_holds(self):
        self.assertEqual(self.failed(), [])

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
