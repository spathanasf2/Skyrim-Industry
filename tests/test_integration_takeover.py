"""A save of one release goes on with the files of another.

First the rules of an update, on two small invented releases. The running game has given the same answers. Then saves of
the first release of this mod go on with the scripts of today. They need the private copy of that release and the
Creation Kit."""

import copy
import json
import random
from types import SimpleNamespace
import unittest

import branch
from branch_one import COIN
from integration import takeover, texts
from integration.branch_plugin import SITE as REAL
from integration.esp import Alias, Form, Plugin, Script, bounds, model, numbers
from integration.fake_people import DISTURBANCES
from integration.pex import Property, Variable
from integration.rehearse import World
from integration.session import PRIVATE
from integration.vm import Thing
from tests import small_town
from tests.test_integration_branch_plugin import SITE
from tests.test_integration_compile import creation_kit
from tests.test_integration_fake_world import Hamlet
from tests.test_integration_vm import function, script


def trace(text):
    return f'callstatic Debug Trace ::NoneVar "{text}" 0'


def shape(which, *functions, fields=(), objects=("Linked",)):
    """One version of a script that remembers things. It says which one it is."""
    properties = [("Known", "Int"), *((name, "ObjectReference") for name in objects)]
    properties += [("Given", "Int")] if which == "two" else []
    return script("Shape", function("String Function Which()", f'return "{which}"'),
                  function("Function OnUpdateGameTime()", trace(f"the timer rings in {which}")), *functions,
                  fields=[*fields, *(Variable(f"::{name}_var", kind) for name, kind in properties)],
                  properties=[Property(name, kind, f"::{name}_var") for name, kind in properties], Working=[])


def begins(name, parent="ObjectReference"):
    return script(name, function("Function OnInit()", trace(f"{name} begins")), parent=parent)


OLDER = [begins("Gone"), shape(
    "one", function("Function Work()", """
        assign kept 5
        assign retyped 6
        assign ::Known_var 13
        array_create row 3
        array_setelement row 0 9
        callmethod GotoState self ::NoneVar "Working"
        callstatic Utility Wait ::NoneVar 12.0
        callmethod Which self word
        callstatic Debug Trace ::NoneVar word 0
        callmethod Later self ::NoneVar""", "String word"),
    function("Function Later()", trace("later in one")),
    fields=[Variable("kept", "Int", 1), Variable("retyped", "Int", 3), Variable("dropped", "Int", 4),
            Variable("row", "Int[]")])]
NEWER = [begins("Second", "Quest"), begins("Tag"), shape(
    "two", function("Function Later()", trace("later in two")), objects=("Linked", "Plain", "Newcomer"),
    fields=[Variable("kept", "Int", 1), Variable("retyped", "Float", 2.5), Variable("fresh", "Int", 7),
            Variable("fresh_row", "Int[]"), Variable("row", "Int[]")])]


def small(newer=False):
    """Two versions of a plugin with a room, a few boxes and a quest. The newer one has moved the boxes."""
    plugin = Plugin("SIShape.esp", ("Skyrim.esm",))
    room = plugin.interior(0x800, "SIRoom")
    crate = plugin.add(b"CONT", 0x801, "SICrate", [
        bounds((-9, -9, 0), (9, 9, 9)), model("Crate.nif"), (b"DATA", numbers("Bf", 0, 0))])

    def box(number, x, scripts=()):
        return Form(plugin.place(room, number, crate, (x, -100 if newer else 100, 0), persistent=True, scripts=scripts))

    linked, plain = box(0x810, 1, [Script("Tag")] if newer else ()), box(0x811, 2)
    given = dict(Known=12 if newer else 11, Linked=linked)
    aliases = [Alias(0, "Linked", linked)]
    if newer:
        given.update(Given=42, Plain=plain, Newcomer=box(0x813, 4))
        aliases.append(Alias(1, "Plain", plain))
        plugin.quest(0x821, "SISecond", start=True, once=True, scripts=[Script("Second")])
    else:
        box(0x812, 3, [Script("Gone")])
    plugin.quest(0x820, "SIFirst", start=True, once=True, scripts=[Script("Shape", given)], aliases=aliases)
    return World({"SIShape.esp": plugin.data()}, {row.name: row for row in (NEWER if newer else OLDER)})


class RuleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old = small()
        game = cls.old.game
        game.settle()
        quest = game.find("SIFirst")
        game.start(quest, "Work")
        game.settle()  # The function waits
        quest.RegisterForSingleUpdateGameTime(game, 3.0)
        crate = game.find("REFR 000810")
        crate.AddItem(game, game.gold, 50)
        cls.game = takeover.take_over(cls.old, game.save(), small(newer=True)).load()
        cls.row = cls.game.instance(cls.game.find("SIFirst"), "Shape")
        cls.game.finish()

    def test_variables_and_properties(self):
        expected = dict(kept=5, retyped=2.5, fresh=7, fresh_row=None, Known=13, Given=42)
        self.assertEqual({name: self.row[name] for name in expected}, expected)
        self.assertEqual(list(self.row["row"]), [9, 0, 0])
        self.assertEqual(self.row.state, "Working")
        self.assertIs(self.row["Newcomer"], self.game.find("REFR 000813"))

    def test_a_waiting_function_and_a_timer_reach_the_new_script(self):
        self.assertEqual(sorted(self.game.traces[:3]), ["Gone begins", "Second begins", "Tag begins"])
        self.assertEqual(self.game.traces[3:], ["two", "later in two"])
        later = self.game.save()
        later.play(4)
        self.assertEqual(later.traces[5:], ["the timer rings in two"])

    def test_what_a_script_has_named_stays_and_the_rest_follows_the_plugin(self):
        places = {name: self.game.find(f"REFR 000{name}").position[1] for name in (810, 811, 813)}
        self.assertEqual(places, {810: 100, 811: -100, 813: -100})
        self.assertEqual(self.game.find("REFR 000810").items, {self.game.gold: 50})
        self.assertNotIn("REFR 000812", self.game.names)
        held = [alias.reference for alias in self.game.find("SIFirst").aliases.values()]
        self.assertEqual(held, [self.game.find("REFR 000810"), None])  # A new alias of a running quest is empty
        self.game.audit()


class SameFilesTests(Hamlet):
    def test_nothing_changes_if_the_files_are_the_same(self):
        """Whatever a save has to keep of people and things is kept. What takeover.STATE forgets shows up here."""
        game, forms = self.world(), self.forms
        game.play(9)
        DISTURBANCES["is robbed"](game, "Orla")
        DISTURBANCES["dies"](game, "Tam")
        game.person("Orla").SetActorValue(game, "Variable06", 2.0)
        game.person("Orla").MoveTo(game, game.find("REFR 000A11"))
        game.find("SIWork").value = 0.0
        game.play(5)
        saved = game.save()
        self.world()
        on = takeover.take_over(SimpleNamespace(game=game, forms=forms), saved,
                                SimpleNamespace(game=self.game, forms=self.forms))
        self.maxDiff = None
        self.assertEqual(self.told(on), self.told(saved))
        for one in (on, saved):
            one.play(30)
            one.audit()
        self.assertEqual(self.told(on), self.told(saved))

    def told(self, game):
        """Everything that can be said about the things of a game, in words."""
        def words(value):
            if isinstance(value, Thing):
                return value.name
            if isinstance(value, dict):
                return {str(words(key)): words(item) for key, item in value.items()}
            if isinstance(value, (list, tuple)):
                return [words(item) for item in value]
            if isinstance(value, (set, frozenset)):
                return sorted(map(str, map(words, value)))
            return round(value, 3) if type(value) is float else str(value)

        return {thing.name: {name: words(value) for name, value in vars(thing).items() if name != "scripts"}
                for thing in game.names.values()} | {"clock": round(float(game.clocks["game"]), 2)}


def with_real_numbers():
    """The invented site of the small town, with the numbers that its boxes, books and doors have in the real one."""
    plan, home = (json.loads(REAL.with_name(name).read_text(encoding="utf-8")) for name in ("site.json", "house.json"))
    site = copy.deepcopy(SITE)
    known = {row["name"]: row["id"] for row in (*plan["inside"], *plan["outside"], *home["inside"])}
    for n, row in enumerate((*site["inside"], *site["outside"])):
        row["id"] = known.get(row["name"], f"{0xF00 + n:X}")
    return site


RELEASE = PRIVATE.parent / "releases" / "town-1"


@unittest.skipUnless(RELEASE.is_dir() and creation_kit(), "needs the first release and the Creation Kit")
class FirstReleaseTests(unittest.TestCase):
    """Saves of the first release go on in a town with people."""

    @classmethod
    def setUpClass(cls):
        cls.files, cls.site = takeover.release(RELEASE), with_real_numbers()

    def old(self, hours=0):
        """The first release after so many hours of play, which begin at eight. The player has 3,000 septims."""
        world = takeover.world_of(*self.files)
        world.game.settle()
        world.game.move(world.game.gold, 3000, None, world.game.player)
        world.game.play(hours)
        return world

    def thing(self, game, end):
        return next(thing for thing in game.names.values() if thing.name.endswith(end))

    def rob(self, game):
        vault = self.thing(game, "000908")
        if vault.items.get(game.gold):
            game.move(game.gold, vault.items[game.gold], vault, game.player)

    def going_on(self, world, saved, listed=True, presses=()):
        """The town of this save with the scripts of today, as soon as its books have the new shape. The player presses
        these buttons in the pages that open.

        That can be in the middle of what the old script was doing. The reference goes on from the books of that moment.
        """
        new = small_town.world(people=True, site=self.site)
        if not listed:  # A save may not take over a list that is new in the plugin
            new.game.instance(new.game.find("SIBranchQuest"), "SIBranch")["People"] = None
        game = takeover.take_over(world, saved, new).load()
        game.choices[:] = presses
        town = small_town.Town.found_in(game, site=self.site)
        log = game.logs["skyrimindustry"]
        while not town.branch["version"]:
            before, written = takeover.first_release(game), len(log)
            if not game.turn():
                game.pass_time()
        self.assertEqual(town.branch["version"], 2)
        town.opening = branch.adopt(before)
        del log[:written]
        game.finish()
        return town

    def wealth(self, game):
        """Coin and iron in the old books, the boxes and the player's hands, once all scripts have ended."""
        game.finish()
        row, bag = takeover.books(game), game.player.items
        iron, sword = (bag.get(self.thing(game, end), 0) for end in ("05ACE4", "012EB7"))
        return (bag.get(game.gold, 0) + sum(row[name] for name in COIN),
                iron + row["mineiron"] + row["forgeiron"] - row["orein"]
                + 2 * (sword + row["forgesword"] + row["buyersword"] + row["swordsout"]))

    def goes_on(self, world, saved, days=(1, 5, 24, 60), listed=True):
        """Play on from this save and compare the town with the reference several times. Returns the town."""
        town = self.going_on(world, saved, listed)
        coin, iron = self.wealth(saved.load())
        coin -= town.branch["till"]  # Hulda's own coin came with today's release, like that of the general store
        coin += sum(town.held("gold", town.place(name)) for name in ("Hulda", "Belethor", "Store"))
        town.before = coin, iron
        for hours in days:
            self.assertEqual(town.faults(), [])
            town.game.play(hours)
        self.assertEqual(town.faults(), [])
        return town

    def test_twenty_random_saves(self):
        for seed in range(20):
            rng, world = random.Random(seed), self.old()
            game, quest = world.game, takeover.branch_of(world.game)
            for _ in range(rng.choice((0, 0, 2, 6, 15))):
                game.play(rng.randrange(1, 40))
                if rng.random() < 0.4:
                    self.rob(game)
                else:
                    game.call(quest, rng.choice(("Deposit", "Withdraw")), game.player, rng.choice((5, 100, 700)))
            game.play(rng.randrange(1, 120))
            with self.subTest(seed=seed):
                self.goes_on(world, game.save(), [rng.choice((1, 5, 24, 60)) for _ in range(8)], listed=seed % 4 > 0)

    def test_a_quiet_town_notices_nothing_at_any_hour(self):
        for hour in (6, 7, 8, 9, 10, 11, 12, 17, 18, 19, 20, 23):  # Of a payday
            world = self.old(24 * 5 - 8 + hour + 0.5)
            world.game.call(takeover.branch_of(world.game), "Refresh")  # Somebody stands beside the smith's shelf
            town = self.goes_on(world, world.game.save(), (24, 72))
            row = town.branch
            self.assertEqual((row["swordAt"], row["strikeLost"], row["dry"]), (100, 0, 0), hour)
            self.assertGreater(row["forgeIron"] + row["mineIron"] + row["pack"], 40, hour)

    def test_a_strike_goes_on_with_its_account(self):
        world = self.old(3)
        game, quest = world.game, takeover.branch_of(world.game)
        self.rob(game)
        game.call(quest, "Deposit", game.player, 400)
        game.play(24 * 2)
        town = self.goes_on(world, game.save(), ())
        row = town.branch
        self.assertEqual((row["playerClaim"], row["strikeFirst"], row["strikeLost"], row["noticeKind"]), (400, 1, 2, 2))
        self.assertEqual((row["owed"], row["dueDay"], row["swordAt"]), (600, 1, 100))
        self.assertEqual([town.held("gold", town.place(name)) for name in small_town.CREW], [0, 93, 93, 93])
        town.game.play(24 * 3)
        self.assertGreater(town.branch["swordAt"], 100)
        self.assertEqual(town.faults(), [])

    def test_a_save_of_the_first_evening(self):
        world = self.old(2)
        self.assertEqual(takeover.books(world.game)["hour"], -1)
        town = self.goes_on(world, world.game.save(), (12, 24, 24 * 9))
        self.assertEqual(town.branch["swordAt"], 100)

    def test_a_visit_to_the_old_order_book_goes_on_and_ends(self):
        """Whoever saves before the page opens gets it from the old script, which counts the buttons that it knows."""
        world, kept = self.old(2), []
        thread, = world.game.activate(self.thing(world.game, "000982"))
        thread.interrupts[8] = lambda game: kept.append(game.save())
        world.game.choices.append(7)
        world.game.finish(thread)
        buttons = texts.PAGES["SIOrdersText"][2]
        town = self.going_on(world, kept[0], presses=[buttons.index("Buy a sword"), buttons.index("The mine"), 0,
                                                      buttons.index("Leave")])
        self.assertEqual([page.message.name for page in town.game.shown],
                         ["SIOrdersText", "SIOrdersText", "SIOpeningText", "SIOrdersText"])
        self.assertEqual((town.game.choices, town.held("sword"), town.held("gold")), ([], 1, 3000 - 60))
        town.game.choices.append(6)
        for thread in town.game.activate(town.place("OrderBook")):
            town.game.finish(thread)
        self.assertEqual(town.game.shown[-1].message.name, "SIOrderBookText")  # The next visit has the page of today

    def test_a_save_in_the_middle_of_any_business(self):
        """The old script goes on with its old lines, which call the new ones. So the new shape of the books can begin
        in the middle of a transfer or of a long wait."""
        world = self.old(14)
        self.rob(world.game)
        world.game.play(24 * 3 + 6)
        for end, count in (("05ACE4", 30), ("012EB7", 5)):
            world.game.move(self.thing(world.game, end), count, None, world.game.player)
        for name, args in dict(Deposit=(400,), SellIron=(5,), CustomerWithdraws=(50,), Refresh=(), Loaded=()).items():
            def begin(hours):
                game = world.game.save()
                game.jump(hours)  # Seven in the evening has come and nobody has noticed, or three days have
                who = [game.player] if name in ("Deposit", "SellIron") else []
                return game, game.start(takeover.branch_of(game), name, *who, *args)

            for hours, every in ((7, 1), (72, 3)):  # A long wait contains many moments that are alike
                game, thread = begin(hours)
                game.finish(thread)
                for point in range(1, thread.points + 1, every):
                    kept, (game, thread) = [], begin(hours)
                    thread.interrupts[point] = lambda game: kept.append(game.save())
                    game.settle()
                    for saved in kept:
                        with self.subTest(name, hours=hours, point=point):
                            self.goes_on(world, saved, (24,))


if __name__ == "__main__":
    unittest.main()
