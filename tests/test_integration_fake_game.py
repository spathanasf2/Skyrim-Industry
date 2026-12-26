"""Invented scripts in the simulated game. One test reads the installed script sources and the last
class runs our compiled counter. Both skip where these files are missing."""

from fractions import Fraction
import inspect
import re
import unittest
from unittest.mock import patch

from integration import pex
from integration.build_counter import OUTPUT, installed_game
from integration.fake_game import (AT_ONCE, CLASSES, DYING, Activator, Actor, ActorBase, Cell, Container, Debug, Door,
                                   FakeGame, Flora, FormList, Furniture, Game, GlobalVariable, Keyword, Math, Message,
                                   MiscObject, Move, ObjectReference, Quest, ReferenceAlias, Static, Utility, Weapon,
                                   WICourierScript, WorldSpace)
from integration.pex import Property, Variable
from integration.vm import Fault, Thing, native
from tests.test_integration_vm import function, script, single


def engine_functions(cls):
    return {name: getattr(cls, name) for name in dir(cls) if hasattr(getattr(cls, name), "kinds")}


def caller(classes=CLASSES):
    """A script with one function for every engine function of every type, which passes the call on."""
    rows = []
    for cls in classes:
        for name, engine in engine_functions(cls).items():
            args = [f"a{n}" for n in range(len(engine.kinds))]
            params = [f"{kind} {arg}" for kind, arg in zip(engine.kinds, args)]
            out = "::NoneVar" if engine.result == "none" else "out"
            if issubclass(cls, Thing):
                params.insert(0, f"{cls.__name__} target")
                body = f"callmethod {name} target {out} {' '.join(args)}"
            else:
                body = f"callstatic {cls.__name__} {name} {out} {' '.join(args)}"
            if name.startswith(("get_", "set_")):
                body = f"prop{name[:3]} {name[4:]} target {'out' if name[0] == 'g' else 'a0'}"
            body += f"\nreturn {'none' if out == '::NoneVar' else 'out'}"
            rows.append(function(f"{engine.result} Function {cls.__name__}_{name}({', '.join(params)})", body,
                                 f"{engine.result} out"))
    return script("Caller", *rows)


CALLER = caller()


def defaults(engine):
    rows = inspect.signature(engine).parameters.values()
    return [row.default for row in rows if row.annotation is not row.empty]


def listener(name, parent):
    """A script that shows a notification for everything that it hears."""
    def handler(event, params="", note=""):
        return function(f"Function {event}({params})", f"""
            {note}
            strcat text "{name} {event} " text
            callstatic Debug Notification ::NoneVar text""", "String text")

    items = "Form item, Int count, ObjectReference moved, ObjectReference other"
    return script(name, handler("OnInit"), handler("OnPlayerLoadGame"), handler("OnLockStateChanged"),
                  handler("OnActivate", "ObjectReference who", "cast text who"),
                  handler("OnItemAdded", items, "cast text count"),
                  handler("OnItemRemoved", items, "cast text count"), parent=parent)


class World(unittest.TestCase):
    """A room with two boxes, a lever, and a quest that can call every engine function."""

    scripts = CALLER, listener("Ear", "ObjectReference"), listener("Pocket", "ReferenceAlias")

    def setUp(self):
        self.build()

    def build(self, **options):
        self.game = game = FakeGame(self.scripts, **options)
        self.gold, self.player = game.gold, game.player
        self.room, self.chest = game.add(Cell("Room")), game.add(Container("Chest"))
        self.lever_type = game.add(Activator("LeverType"))
        self.box = game.add(ObjectReference("Box", self.chest, self.room))
        self.other = game.add(ObjectReference("Other", self.chest, self.room))
        self.lever = game.add(ObjectReference("Lever", self.lever_type, self.room, (3.0, 4.0, 0.0)))
        self.quest = game.add(Quest("Clerk", stages=(10, 20)))
        self.alias = game.add(ReferenceAlias("PlayerAlias", self.quest, self.player))
        game.attach(self.quest, "Caller")

    def ask(self, target, name, *args):
        """Call an engine function from compiled code. Arguments left out get their default."""
        cls, target = (target, []) if inspect.isclass(target) else (type(target), [target])
        args = [*args, *defaults(getattr(cls, name))[len(args):]]
        return self.game.call(self.quest, f"{cls.__name__}_{name}", *target, *args)

    def refused(self, reason, target, name, *args):
        with self.assertRaisesRegex(Fault, reason):
            self.ask(target, name, *args)


class EngineFunctions(World):
    def test_every_transfer_is_written_down_with_both_sides(self):
        self.ask(self.box, "AddItem", self.gold, 100)
        self.ask(self.box, "RemoveItem", self.gold, 30, True, self.player)
        self.ask(self.player, "RemoveItem", self.gold)
        self.assertEqual(self.game.journal, [Move(None, self.gold, 100, self.box),
                                             Move(self.box, self.gold, 30, self.player),
                                             Move(self.player, self.gold, 1, None)])
        for holder, count in (self.box, 70), (self.player, 29), (self.other, 0):
            self.assertEqual(self.ask(holder, "GetItemCount", self.gold), count)
        self.assertEqual(self.game.audit(), {self.gold: 99})

    def test_a_box_can_be_emptied_into_another_or_deleted_with_its_contents(self):
        sword = self.game.add(Weapon("Sword"))
        self.ask(self.box, "AddItem", self.gold, 5)
        self.ask(self.box, "AddItem", sword, 2)
        self.ask(self.box, "RemoveAllItems", self.other)
        self.assertEqual((self.box.items, self.other.items), ({}, {self.gold: 5, sword: 2}))
        self.ask(self.other, "RegisterForSingleUpdate", 1.0)
        self.ask(self.other, "RegisterForSingleUpdateGameTime", 1.0)
        self.ask(self.other, "Delete")
        self.assertEqual((self.game.audit(), self.game.timers), ({self.gold: 0, sword: 0}, {}))
        self.refused("Other .* has been deleted", self.other, "GetItemCount", self.gold)
        self.refused("player cannot be deleted", self.player, "Delete")

    def test_nothing_can_be_done_with_a_deleted_box(self):
        """In the game the coins would be gone, while the journal here still counted them."""
        self.box.AddItem(self.game, self.gold, 5)
        self.ask(self.other, "Delete")
        self.refused("Other .* has been deleted", self.box, "RemoveItem", self.gold, 5, True, self.other)
        self.refused("Other .* has been deleted", self.box, "RemoveAllItems", self.other)
        for action in (lambda: self.box.RemoveItem(self.game, self.gold, 5, other=self.other),
                       lambda: self.game.tell(self.other, "OnLoad")):
            with self.assertRaisesRegex(ValueError, "Other .* has been deleted"):
                action()
        self.assertEqual(self.box.items, {self.gold: 5})

    def test_impossible_counts_are_refused_or_cut_down_on_request(self):
        self.ask(self.box, "AddItem", self.gold, 5)
        for count in 6, 0, -1:
            self.refused(f"cannot move {count} of", self.box, "RemoveItem", self.gold, count)
        for count in 0, -1:
            self.refused(f"cannot move {count} of", self.box, "AddItem", self.gold, count)
        self.assertEqual((self.box.items, len(self.game.journal)), ({self.gold: 5}, 1))

        self.build(clamp=True)
        self.ask(self.box, "AddItem", self.gold, 0)
        self.ask(self.box, "AddItem", self.gold, 5)
        for count, left in (0, 5), (-1, 5), (3, 2), (9, 0), (9, 0):
            self.ask(self.box, "RemoveItem", self.gold, count, True, self.player)
            self.assertEqual(self.ask(self.box, "GetItemCount", self.gold), left)
        self.ask(self.player, "RemoveItem", self.gold, 0)
        self.assertEqual(self.player.items, {self.gold: 5})
        self.ask(self.player, "RemoveItem", self.gold, -1)  # An actor gives everything
        self.assertEqual(self.player.items, {})
        self.assertEqual([row.count for row in self.game.journal], [5, 3, 2, 5])
        self.assertEqual(self.game.audit(), {self.gold: 0})
        self.refused("cannot move -5 of", self.box, "AddItem", self.gold, -5)

    def test_what_an_inventory_cannot_do_is_refused(self):
        self.refused("cannot move 1 of Box", self.player, "AddItem", self.box)
        self.refused("cannot move 1 of None", self.player, "AddItem", None)
        with self.assertRaisesRegex(ValueError, "cannot move 2.5 of Gold001"):
            self.box.AddItem(self.game, self.gold, 2.5)
        self.refused("cannot count Box", self.player, "GetItemCount", self.box)
        self.refused("Lever .* is not a container", self.lever, "AddItem", self.gold)
        self.ask(self.box, "AddItem", self.gold, 2**31 - 1)
        self.refused("cannot hold that much", self.box, "AddItem", self.gold, 1)
        self.refused("from Box .* to Box", self.box, "RemoveItem", self.gold, 1, True, self.box)

    def test_an_inventory_changed_without_a_move_is_found(self):
        self.ask(self.box, "AddItem", self.gold, 5)
        self.box.items[self.gold] = 6
        with self.assertRaisesRegex(ValueError, r"differ for \[\(Box, Gold001\)\]"):
            self.game.audit()

    def test_references_remember_what_was_done_to_them(self):
        for change, args, check, before, after in (
                ("Disable", (), "IsDisabled", False, True), ("Enable", (), "IsEnabled", False, True),
                ("DisableNoWait", (), "IsEnabled", True, False),
                ("EnableNoWait", (), "IsDisabled", True, False),
                ("BlockActivation", (), "IsActivationBlocked", False, True),
                ("BlockActivation", (False,), "IsActivationBlocked", True, False),
                ("Lock", (), "IsLocked", False, True), ("Lock", (False,), "IsLocked", True, False)):
            with self.subTest(change=change, args=args):
                self.assertEqual(self.ask(self.box, check), before)
                self.ask(self.box, change, *args)
                self.assertEqual(self.ask(self.box, check), after)
        self.assertFalse(self.box.opened)
        self.ask(self.box, "SetOpen")
        self.assertTrue(self.box.opened)
        self.assertEqual(self.ask(self.box, "GetBaseObject"), self.chest)

    def test_something_that_is_carried_counts_as_deleted_until_it_is_dropped(self):
        """A script has to ask before it switches off a sword that a player can have taken home."""
        sword = self.game.add(ObjectReference("Sword", self.game.add(Weapon("Sword type")), self.room))
        for carried in (False, True, False):
            sword.carried = carried
            self.assertEqual(self.ask(sword, "IsDeleted"), carried)

    def test_a_thing_appears_and_disappears_with_the_one_that_it_follows(self):
        """A bedroll is there as long as its mark is. No script can do that to the bedroll itself."""
        self.box.follows = self.lever
        for change, gone in (("Disable", True), ("EnableNoWait", False), ("DisableNoWait", True), ("Enable", False)):
            self.ask(self.lever, change)
            self.assertEqual([self.ask(thing, "IsDisabled") for thing in (self.lever, self.box, self.other)],
                             [gone, gone, False], change)
            self.refused("Box .* appears and disappears with Lever", self.box, change)
        self.box.against = True  # Now it is something old in whose place the lever has come
        for change, gone in (("Disable", False), ("Enable", True)):
            self.ask(self.lever, change)
            self.assertEqual(self.ask(self.box, "IsDisabled"), gone, change)

    def test_a_place_on_the_map_is_found_from_nearby_and_then_one_can_travel_to_it(self):
        spot = self.game.add(Static("Spot"))
        place, arrival = (self.game.add(ObjectReference(name, spot, self.room, (east, 0.0, 0.0)))
                          for name, east in (("Place", 0.0), ("Arrival", 900.0)))
        place.marker, place.links[None] = 500, arrival
        for there, found in ((arrival, False), (self.lever, True), (arrival, True)):  # Whoever leaves it still knows it
            self.ask(self.player, "MoveTo", there)
            self.assertEqual([self.ask(place, name) for name in ("IsMapMarkerVisible", "CanFastTravelToMarker")],
                             [found, found])
        self.ask(self.player, "MoveTo", self.box)
        hours = self.game.clocks["game"]
        self.ask(Game, "FastTravel", place)
        self.assertEqual(self.player.position, arrival.position)
        self.assertAlmostEqual(float(self.game.clocks["game"] - hours), 900 / 370 * 20 / 3600, places=3)

    def test_places_and_distances(self):
        self.assertEqual(self.ask(self.box, "GetDistance", self.lever), 5.0)
        self.assertFalse(self.ask(self.box, "Is3DLoaded"))
        self.assertIsNone(self.ask(self.player, "GetParentCell"))
        self.refused("not in the same cell", self.player, "GetDistance", self.box)
        self.ask(self.player, "MoveTo", self.lever, 0.0, 0.0, 1.5)
        self.assertEqual([self.ask(self.player, f"GetPosition{axis}") for axis in "XYZ"], [3.0, 4.0, 1.5])
        self.assertEqual(self.ask(self.player, "GetParentCell"), self.room)
        self.assertTrue(self.ask(self.box, "Is3DLoaded"))
        self.ask(self.box, "Disable")
        self.assertFalse(self.ask(self.box, "Is3DLoaded"))
        self.refused("nowhere to go", self.player, "MoveTo", None)
        self.ask(self.player, "SetPosition", 1.0, 2.0, 3.0)
        self.ask(self.player, "SetAngle", 0.0, 0.0, 90.0)
        self.assertEqual((self.player.position, self.player.cell), ((1.0, 2.0, 3.0), self.room))

    def test_the_closest_thing_of_a_kind_is_found_around_the_player(self):
        find = "FindClosestReferenceOfTypeFromRef"
        far = self.game.add(ObjectReference("Far lever", self.lever_type, self.room, (30.0, 40.0, 0.0)))
        self.refused("not where the player is", Game, find, self.lever_type, far, 9.0)
        self.player.cell = self.room
        for center, radius, found in (far, 0.0, far), (self.box, 100.0, self.lever), (self.box, 4.9, None):
            self.assertEqual(self.ask(Game, find, self.lever_type, center, radius), found)
        far.disabled = True
        self.refused("disabled or deleted LeverType", Game, find, self.lever_type, self.box, 100.0)

    def test_a_placed_copy_is_new_empty_and_disabled_on_request(self):
        first = self.ask(self.lever, "PlaceAtMe", self.chest, 1, True, True)
        last = self.ask(self.lever, "PlaceAtMe", self.chest, 2, True, True)
        self.assertEqual((first.base, first.cell, first.position, first.items, first.disabled),
                         (self.chest, self.room, (3.0, 4.0, 0.0), {}, True))
        between = next(row for row in self.game.names.values() if getattr(row, "id", 0) == first.id + 1)
        self.assertEqual((between.disabled, last.disabled, last.id), (False, True, first.id + 2))
        self.assertLess(self.ask(first, "GetFormID"), 0)  # 0xFF000800 as a signed number
        self.refused("placing 1 of Gold001", self.lever, "PlaceAtMe", self.gold)
        self.refused("placing 0 of Chest", self.lever, "PlaceAtMe", self.chest, 0)

    def test_the_players_death_loads_the_save_made_last(self):
        """Read in SkyrimSE.exe: some seconds after the death the game loads what it saved or loaded last."""
        self.game.clocks["real"] = 50
        self.game.saves.append(self.game.save())
        self.game.clocks["real"] = 70
        self.game.safe = True
        self.refused("in god mode", self.game.player, "Kill")
        self.game.safe = False
        self.ask(self.game.player, "Kill")
        self.assertTrue(self.game.over and self.game.dead)
        again = self.game.revive()
        self.assertEqual((again.over, again.dead, again.clocks["real"]), (False, False, 70 + DYING))
        self.refused("the death of", self.ask(self.lever, "PlaceAtMe", self.game.add(ActorBase("Guard"))), "Kill")

    def test_a_person_can_be_placed_and_sent_somewhere(self):
        person = self.ask(self.lever, "PlaceAtMe", self.game.add(ActorBase("Townsman")))
        self.assertEqual((type(person), person.position), (Actor, (3.0, 4.0, 0.0)))
        walk = person.PathToReference(self.game, self.box, 0.5)  # The script waits, then hears of the arrival
        self.assertEqual((walk.clock, walk.moment, walk.value), ("real", self.game.clocks["real"] + 25, True))
        self.assertEqual((person.cell, person.position), (self.box.cell, self.box.position))

    def test_scripts_around_the_player_hear_of_coming_and_going(self):
        other = self.game.add(Cell("Other room"))
        near, far, off = (self.game.add(ObjectReference(name, self.chest, cell)) for name, cell in (
            ("Near", self.room), ("Far", other), ("Off", other)))
        off.disabled = True
        heard = []
        with patch.object(self.game, "tell", lambda thing, event, *more: heard.append((thing.name, event))):
            self.game.things += [near, far, off]
            self.game.player.cell = self.room
            self.game.player.MoveTo(self.game, far)
            self.box.MoveTo(self.game, near)  # Only the player's own journeys load anything
            self.game.player.MoveTo(self.game, off)
        self.assertIn(("Near", "OnCellDetach"), heard)
        self.assertEqual([row for row in heard if row[0] in ("Far", "Off")], [
            ("Far", "OnCellAttach"), ("Far", "OnLoad"), ("Off", "OnCellAttach")])
        self.assertEqual(heard.count(("Near", "OnCellDetach")), 1)

    def test_a_thing_is_turned_only_where_somebody_is(self):
        """Read in SkyrimSE.exe, and seen when a strongbox went from room to room: it stood right, but looked away."""
        self.box.cell, self.box.heading, self.lever.heading = self.room, 270.0, 180.0
        other = self.game.add(Cell("Elsewhere"))
        self.lever.cell = other
        self.ask(self.box, "MoveTo", self.lever)
        self.ask(self.box, "SetAngle", 0.0, 0.0, 90.0)
        self.assertEqual((self.box.cell, self.box.position, self.box.heading), (other, self.lever.position, 270.0))
        self.game.player.cell = other
        self.ask(self.box, "MoveTo", self.lever, 0.0, 0.0, 0.0, False)
        self.assertEqual(self.box.heading, 270.0)
        self.ask(self.box, "MoveTo", self.lever)
        self.assertEqual(self.box.heading, 180.0)

    def test_only_two_doors_that_lead_to_each_other_have_one_lock(self):
        inner, outer, old = (self.game.add(ObjectReference(name, cell=self.room)) for name in ("In", "Out", "Old"))
        inner.leads_to, outer.leads_to, old.leads_to = (outer, (0, 0, 0)), (inner, (0, 0, 0)), (outer, (0, 0, 0))
        self.ask(inner, "Lock")
        self.assertEqual([door.locked for door in (inner, outer, old)], [True, True, False])
        self.ask(old, "Lock")
        self.ask(inner, "Lock", False)
        self.assertEqual([door.locked for door in (inner, outer, old)], [False, False, True])

    def test_fixed_things_stay_where_a_plugin_has_put_them(self):
        """As a floor did in Skyrim. A script that is to move something one day needs another kind of thing."""
        self.game.player.cell = self.room
        for kind in (Static, Furniture, Flora, Container):
            base = self.game.add(kind(f"{kind.__name__} type"))
            ours = self.game.add(ObjectReference(f"Our {kind.__name__}", base, self.room, (1.0, 2.0, 3.0)))
            for name, args in (("SetPosition", (5.0, 6.0, 7.0)), ("SetAngle", (0.0, 0.0, 90.0)),
                               ("MoveTo", (self.lever,))):
                before = ours.position, ours.heading
                if kind is Container:
                    self.ask(ours, name, *args)
                    self.assertNotEqual((ours.position, ours.heading), before)
                else:
                    self.refused(f"Our {kind.__name__} .* is fixed and cannot be moved", ours, name, *args)
                    self.assertEqual((ours.position, ours.heading), before)
        self.refused("what activating Our Furniture .* does", self.game.find("Our Furniture"), "Activate", self.player)
        seat = self.ask(self.lever, "PlaceAtMe", self.game.find("Furniture type"))  # What a script has placed is free
        self.ask(seat, "SetPosition", 5.0, 6.0, 7.0)
        self.assertEqual(seat.position, (5.0, 6.0, 7.0))
        marker = self.game.add(Static("Marker type"))
        marker.fixed = False  # rehearse.py knows them by a flag of their record
        marker = self.game.add(ObjectReference("Marker", marker, self.room))
        self.ask(marker, "MoveTo", self.lever)
        self.assertEqual(marker.position, self.lever.position)

    def test_quests_start_once_and_count_their_stages(self):
        other = self.game.add(Quest("Other quest", running=False, stages=(5,)))
        self.game.attach(self.game.add(ReferenceAlias("Hand", other)), "Pocket")
        self.game.attach(self.box, "Ear")  # Of no quest
        self.refused("is not running", other, "SetStage", 5)
        self.assertFalse(self.ask(other, "IsRunning"))
        self.assertTrue(self.ask(other, "Start"))
        self.game.settle()
        self.assertEqual((self.ask(other, "IsRunning"), self.game.notices), (True, ["Pocket OnInit "]))
        for stage, exists in (20, True), (10, True), (30, False):
            self.assertEqual(self.ask(self.quest, "SetStage", stage), exists)
        self.assertEqual((self.ask(self.quest, "GetStage"), self.ask(other, "GetStage")), (20, 0))
        self.refused("has done stage 10 before", self.quest, "SetStage", 10)
        self.ask(other, "Stop")
        self.assertFalse(self.ask(other, "IsRunning"))
        self.refused("has been started before", other, "Start")
        self.refused("has been started before", self.quest, "Start")

    def test_globals_hold_a_32_bit_fraction(self):
        price = self.game.add(GlobalVariable("Price", 1.5))
        self.assertEqual((self.ask(price, "GetValue"), self.ask(price, "GetValueInt")), (1.5, 1))
        self.ask(price, "SetValueInt", 2**24 + 1)
        self.assertEqual((self.ask(price, "GetValueInt"), self.ask(price, "get_Value")), (2**24, 2.0**24))
        self.ask(price, "SetValue", -0.5)
        self.assertEqual((self.ask(price, "Mod", 0.1), self.ask(price, "GetValue")), (single(-0.4),) * 2)
        self.ask(price, "set_Value", 3)
        self.assertEqual(self.ask(price, "GetValue"), 3.0)

    def test_an_alias_finds_its_quest_and_what_it_holds(self):
        self.assertEqual(self.ask(self.alias, "GetOwningQuest"), self.quest)
        self.assertEqual(self.ask(self.alias, "GetActorReference"), self.player)
        self.ask(self.alias, "ForceRefTo", self.box)
        self.assertEqual(self.ask(self.alias, "GetReference"), self.box)
        self.assertIsNone(self.ask(self.alias, "GetActorReference"))
        self.refused("cannot be filled with None", self.alias, "ForceRefTo", None)
        self.quest.running = False
        self.refused("not running", self.alias, "GetReference")

    def test_forms_are_found_by_number_and_file(self):
        self.assertEqual(self.ask(Game, "GetPlayer"), self.player)
        self.assertEqual(self.ask(Game, "GetForm", 0xF), self.gold)
        self.assertIsNone(self.ask(Game, "GetForm", 0x123456))
        ingot = self.game.add(Weapon("Ingot"), 0x801, "Mine.esp")
        self.assertEqual(self.ask(ingot, "GetFormID"), 0x02000801)
        self.assertEqual(self.ask(Game, "GetFormFromFile", 0x801, "mine.ESP"), ingot)
        self.assertEqual(self.ask(Game, "GetFormFromFile", 0x05000801, "Mine.esp"), ingot)
        self.assertIsNone(self.ask(Game, "GetFormFromFile", 0x802, "Mine.esp"))
        self.refused("no file Missing.esp", Game, "GetFormFromFile", 0x801, "Missing.esp")
        placed = self.game.add(ObjectReference("Placed", self.chest), file=None)
        self.assertEqual(self.ask(Game, "GetForm", self.ask(placed, "GetFormID")), placed)
        with self.assertRaisesRegex(ValueError, "already has the ID"):
            self.game.add(Weapon("Ore"), 0x801, "Mine.esp")
        with self.assertRaisesRegex(ValueError, "already something called Ingot"):
            self.game.add(Weapon("Ingot"))

    def test_actor_values_have_to_be_set_first_but_carried_weight_is_added_up(self):
        smith = self.game.add(Actor("Smith", values={"CarryWeight": 350}, level=6))
        self.assertEqual(self.ask(smith, "GetLevel"), 6)
        self.assertEqual(self.ask(smith, "GetActorValue", "carryweight"), 350.0)
        self.refused("no value Health", smith, "GetActorValue", "Health")
        smith.AddItem(self.game, self.gold, 500)
        smith.AddItem(self.game, self.game.add(MiscObject("Strip", weight=0.1)), 3)
        self.assertEqual(self.ask(smith, "GetActorValue", "InventoryWeight"), single(0.1 * 3))
        smith.AddItem(self.game, self.game.add(MiscObject("Odd thing")))
        self.refused("holds something of unknown weight", smith, "GetActorValue", "InventoryWeight")

    def test_logs_take_lines_only_while_open(self):
        self.assertFalse(self.ask(Debug, "TraceUser", "Mine", "lost"))
        self.assertFalse(self.ask(Debug, "OpenUserLog", "mine/log"))
        self.assertTrue(self.ask(Debug, "OpenUserLog", "Mine"))
        self.assertFalse(self.ask(Debug, "OpenUserLog", "mine"))
        self.assertTrue(self.ask(Debug, "TraceUser", "MINE", "kept"))
        self.assertEqual(self.game.logs, {"mine": ["kept"]})
        for _ in range(2):
            self.ask(Debug, "CloseUserLog", "Mine")
        self.assertEqual((self.game.logs, self.game.closed_logs), ({}, [("mine", ["kept"])]))
        self.assertFalse(self.ask(Debug, "TraceUser", "Mine", "late"))
        for severity in 0, 1, 2:
            self.ask(Debug, "Trace", "seen", severity)
        self.assertTrue(self.ask(Debug, "OpenUserLog", "Mine"))
        self.assertTrue(self.ask(Debug, "TraceUser", "Mine", "worst", 2))
        self.assertEqual((self.game.traces, self.game.logs), (["seen"] * 3, {"mine": ["worst"]}))
        for severity in -1, 3:
            self.refused(f"no severity {severity}", Debug, "Trace", "lost", severity)
            self.refused(f"no severity {severity}", Debug, "TraceUser", "Mine", "lost", severity)

    def test_numbers(self):
        for name, result in ("Floor", -2), ("Ceiling", -1), ("abs", 1.5):
            self.assertEqual(self.ask(Math, name, -1.5), result)
        for limits in (1, 3), (3, 1):
            self.assertEqual({self.ask(Utility, "RandomInt", *limits) for _ in range(40)}, {1, 2, 3})
            self.assertTrue(all(1.0 <= self.ask(Utility, "RandomFloat", *limits) <= 3.0 for _ in range(9)))

    def test_an_engine_function_that_is_missing_here_is_a_fault(self):
        eager = script("Eager",
                       function("Function Rouse(Actor who)", "callmethod EvaluatePackage who ::NoneVar"),
                       function("Function Fade()", "callstatic Game FadeOutGame ::NoneVar"))
        game = FakeGame([eager])
        quest = game.add(Quest("Eager quest"))
        game.attach(quest, "Eager")
        with self.assertRaisesRegex(Fault, "Eager.Rouse at instruction 0: Actor has no EvaluatePackage here"):
            game.call(quest, "Rouse", game.player)
        with self.assertRaisesRegex(Fault, "Game has no FadeOutGame here"):
            game.call(quest, "Fade")

    def test_properties_need_a_value_of_their_type_from_the_same_game(self):
        shop = script("Shop",
                      fields=[Variable("::Box_var", "ObjectReference"), Variable("::Clerk_var", "Caller")],
                      properties=[Property("Box", "ObjectReference", "::Box_var"),
                                  Property("Clerk", "Caller", "::Clerk_var")])
        self.scripts = *self.scripts, shop
        self.build()
        quest = self.game.add(Quest("Shop quest"))
        self.game.attach(quest, "Shop", Box=self.box, Clerk=self.quest)
        for values, reason in (({"Box": self.gold}, "Gold001 is not of type objectreference"),
                               ({"Clerk": quest}, "Shop quest is not of type caller"),
                               ({"Box": ObjectReference("Loose")}, "Loose .* is not in this game"),
                               ({"Box": self.game.save().find("Box")}, "use find after loading")):
            with self.subTest(reason=reason), self.assertRaisesRegex(ValueError, reason):
                self.game.fill(quest, "Shop", **values)
        with self.assertRaisesRegex(ValueError, "is not in this game"):
            self.game.attach(Quest("Loose quest"), "Shop")
        with self.assertRaisesRegex(ValueError, "is not in this game"):
            self.box.AddItem(self.game.save(), self.gold)
        with self.assertRaisesRegex(ValueError, "another copy"):
            self.game.save().start(self.quest, "Quest_IsRunning", self.quest)


class ListsAndLinks(World):
    def setUp(self):
        super().setUp()
        self.bread, self.cheese, self.apple, self.sword = (
            self.game.add(MiscObject(name)) for name in ("Bread", "Cheese", "Apple", "Sword"))
        self.food = self.game.add(FormList("Food", [self.bread, self.cheese, self.apple]))

    def held(self, box):
        """How many of each kind of food are in a box."""
        return tuple(box.items.get(item, 0) for item in self.food.forms)

    def test_a_list_knows_its_forms(self):
        self.assertEqual(self.ask(self.food, "GetSize"), 3)
        self.assertEqual([self.ask(self.food, "GetAt", n) for n in (-1, 0, 1, 2, 3)],
                         [None, self.bread, self.cheese, self.apple, None])

    def test_everything_on_a_list_is_counted_together(self):
        for item, count in (self.bread, 2), (self.cheese, 3), (self.sword, 1):
            self.box.AddItem(self.game, item, count)
        self.assertEqual([self.ask(box, "GetItemCount", self.food) for box in (self.box, self.other)], [5, 0])

    def test_a_keyword_counts_whatever_bears_it(self):
        blade = self.game.add(Keyword("Blade"))
        self.sword.words = {blade.id}  # market.py knows this of every thing that somebody sells
        for item, count in (self.bread, 2), (self.sword, 3):
            self.box.AddItem(self.game, item, count)
        self.assertEqual([self.ask(box, "GetItemCount", blade) for box in (self.box, self.other)], [3, 0])

    def test_of_a_list_the_game_takes_so_many_of_every_kind(self):
        """Whoever wants to take one meal out of a pocket has to look for one kind first."""
        for held, count, left in (((2, 3, 1), 1, (1, 2, 0)), ((2, 3, 9), 2, (0, 1, 7)), ((1, 1, 1), 1, (0, 0, 0)),
                                  ((0, 4, 0), 3, (0, 1, 0)), ((5, 1, 0), 9, (0, 0, 0)), ((4, 1, 2), 4, (0, 0, 0)),
                                  ((0, 0, 0), 1, (0, 0, 0))):
            self.setUp()
            for item, some in zip(self.food.forms, held):
                if some:
                    self.box.AddItem(self.game, item, some)
            self.ask(self.box, "RemoveItem", self.food, count, True, self.other)
            self.assertEqual((self.held(self.box), self.held(self.other)),
                             (left, tuple(a - b for a, b in zip(held, left))), (held, count))
            self.game.audit()
        self.box.AddItem(self.game, self.bread, 1)
        self.refused("cannot move 0 of Bread", self.box, "RemoveItem", self.food, 0)

    def test_of_a_list_the_game_adds_so_many_of_every_kind(self):
        for count, held in ((1, (1, 1, 1)), (4, (5, 5, 5))):
            self.ask(self.box, "AddItem", self.food, count)
            self.assertEqual(self.held(self.box), held)
        self.assertEqual(self.game.audit(), dict.fromkeys(self.food.forms, 5))
        self.ask(self.box, "AddItem", self.game.add(FormList("Nothing")), 3)
        self.assertEqual(self.held(self.box), (5, 5, 5))
        self.food.forms.append(self.room)
        self.refused("cannot move 1 of Room", self.box, "AddItem", self.food)

    def test_the_courier_brings_what_lies_in_his_box(self):
        """As in the stock script. While waiting is above zero he sets out, and he hands over all at once."""
        courier, letter = self.game.add(WICourierScript("Courier", running=None)), self.game.add(MiscObject("Letter"))
        box = self.ask(courier, "get_pCourierContainer")
        self.assertEqual((self.ask(courier, "get_pCourierContainer"), box.items, courier.waiting), (box, {}, 0))
        self.ask(courier, "AddItemToContainer", letter)
        self.ask(courier, "AddItemToContainer", self.gold, 300)
        self.assertEqual((box.items, courier.waiting), ({letter: 1, self.gold: 300}, 2))
        self.ask(box, "RemoveItem", letter)  # A script takes back what is not needed any more
        self.ask(courier, "decrementItemCount")
        self.assertEqual((box.items, courier.waiting), ({self.gold: 300}, 1))
        self.ask(courier, "GiveItemsToPlayer")
        self.assertEqual((box.items, courier.waiting, self.player.items), ({}, 0, {self.gold: 300}))
        self.assertEqual(self.game.audit(), {letter: 0, self.gold: 300})

    def test_headings_prices_and_angles(self):
        self.game.player.cell = self.box.cell
        for angle, heading in (90.0, 90.0), (-90.0, 270.0), (370.0, 10.0):
            self.ask(self.box, "SetAngle", 5.0, 0.0, angle)
            self.assertEqual(self.ask(self.box, "GetAngleZ"), heading)
        self.refused("the price of Bread .* is not known here", self.bread, "GetGoldValue")
        self.bread.price = 7
        self.assertEqual(self.ask(self.bread, "GetGoldValue"), 7)
        self.assertEqual([round(self.ask(Math, name, 30.0), 4) for name in ("sin", "cos", "sqrt")],
                         [0.5, 0.866, 5.4772])

    def test_nobody_knows_how_far_a_stock_quest_has_come(self):
        story = self.game.add(Quest("Story", running=None))
        for name, args in ("IsRunning", ()), ("GetStage", ()), ("Start", ()), ("SetStage", (10,)):
            self.refused("nobody here knows how far .* Story|Story .* is not running", story, name, *args)
        story.running, story.done = False, {10}
        self.assertEqual([self.ask(story, name) for name in ("IsRunning", "GetStage")], [False, 10])

    def test_a_quest_finds_its_aliases_by_number(self):
        self.quest.aliases[4] = self.alias
        self.assertEqual([self.ask(self.quest, "GetAlias", number) for number in (4, 0)], [self.alias, None])

    def test_a_thing_without_an_owner_can_be_stolen_in_peace(self):
        self.ask(self.box, "SendStealAlarm", self.player)
        self.assertEqual([self.ask(self.box, name) for name in ("IsFurnitureInUse", "IsInDialogueWithPlayer")],
                         [False, False])


class Journal(World):
    """The lines of the player's journal, as SkyrimSE.exe keeps them."""

    def setUp(self):
        super().setUp()
        self.errand = self.game.add(Quest("Errand", objectives=(5, 10)))

    def test_every_change_of_an_objective(self):
        """The columns are what has become of it before, from one that nothing has happened to yet."""
        before = None, "shown", "completed", "failed", "completed unseen", "failed unseen"
        gone = (None,) * 6
        for name, args, after in (
                ("Displayed", (), ("shown", "shown", "completed", "failed", "shown", "shown")),
                ("Displayed", (True, True), ("shown",) * 6), ("Displayed", (False,), gone),
                ("Completed", (), ("completed unseen", "completed", *before[2:])), ("Completed", (False,), gone),
                ("Failed", (), ("failed unseen", "failed", *before[2:])), ("Failed", (False,), gone)):
            for was, expected in zip(before, after):
                self.errand.goals = {10: was} if was else {}
                self.ask(self.errand, f"SetObjective{name}", 10, *args)
                self.assertEqual(self.errand.goals.get(10), expected, (name, args, was))
        for state, answers in zip(before, ("000", "100", "110", "101", "010", "001")):
            self.errand.goals = {10: state} if state else {}
            asked = [self.ask(self.errand, f"IsObjective{name}", 10) for name in ("Displayed", "Completed", "Failed")]
            self.assertEqual(asked, [answer == "1" for answer in answers], state)

    def test_an_errand_that_has_failed_can_come_back(self):
        for name, args in (("Displayed", ()), ("Failed", ()), ("Failed", (False,)), ("Completed", (False,)),
                           ("Displayed", (True, True)), ("Completed", ())):
            self.ask(self.errand, f"SetObjective{name}", 10, *args)
        self.assertEqual(self.errand.goals, {10: "completed"})
        self.assertFalse(self.ask(self.errand, "IsObjectiveDisplayed", 5))  # Nothing has happened to the other one

    def test_what_the_game_would_only_log_or_pass_over_is_refused(self):
        for name in ("IsObjectiveDisplayed", "SetObjectiveDisplayed", "SetObjectiveCompleted", "SetObjectiveFailed"):
            self.refused("Errand .* has no objective 7", self.errand, name, 7)
        self.errand.running = False
        self.refused("Errand .* is not running", self.errand, "SetObjectiveDisplayed", 5)
        self.refused("nobody here knows how far .* Story", self.game.add(Quest("Story", None, objectives=(5,))),
                     "IsObjectiveDisplayed", 5)


class Events(World):
    scripts = *World.scripts, listener("Second", "ReferenceAlias")

    def setUp(self):
        super().setUp()
        for thing in self.box, self.lever, self.player:
            self.game.attach(thing, "Ear")
        self.game.attach(self.alias, "Pocket")

    def heard(self):
        self.game.settle()
        heard, self.game.notices[:] = list(self.game.notices), []
        return heard

    def test_a_transfer_tells_both_sides_and_the_alias(self):
        self.box.AddItem(self.game, self.gold, 9)
        self.box.RemoveItem(self.game, self.gold, 4, other=self.player)
        self.assertEqual(self.heard(), ["Ear OnItemAdded 9", "Ear OnItemRemoved 4", "Ear OnItemAdded 4",
                                        "Pocket OnItemAdded 4"])

    def test_every_script_on_an_alias_hears_an_event_once(self):
        self.game.attach(self.alias, "Second")
        self.player.AddItem(self.game, self.gold, 3)
        self.assertEqual(self.heard(), ["Ear OnItemAdded 3", "Pocket OnItemAdded 3", "Second OnItemAdded 3"])

    def test_a_door_leads_to_another_cell_unless_it_is_blocked_or_locked(self):
        inside = self.game.add(Cell("Inside"))
        front, back = (self.game.add(ObjectReference(name, self.game.add(Door(f"{name} type")), cell))
                       for name, cell in (("Front", self.room), ("Back", inside)))
        self.game.attach(front, "Ear")
        front.leads_to = back, (1.0, 2.0, 3.0)
        self.player.cell = self.room
        self.ask(front, "BlockActivation")
        self.assertFalse(self.ask(front, "Activate", self.player))
        self.assertEqual((self.player.cell, len(self.heard())), (self.room, 1))
        self.assertTrue(self.ask(front, "Activate", self.player, True))
        self.assertEqual((self.player.cell, self.player.position), (inside, (1.0, 2.0, 3.0)))
        self.assertEqual(self.heard(), [])
        self.refused("what activating Back .* does", back, "Activate", self.player)  # It leads nowhere
        self.ask(front, "Lock")
        self.refused("what activating Front .* does", front, "Activate", self.player)
        self.ask(front, "Lock", False)
        self.ask(front, "Disable")
        self.refused("what activating Front .* does", front, "Activate", self.player)

    def test_activation_reaches_the_script_also_when_it_is_blocked(self):
        who = "[ObjectReference <Player (00000014)>]"
        threads = self.game.activate(self.lever)
        self.assertEqual((len(threads), self.heard()), (1, [f"Ear OnActivate {who}"]))
        self.assertTrue(self.ask(self.lever, "Activate", self.player))
        self.ask(self.lever, "BlockActivation")
        self.assertFalse(self.ask(self.lever, "Activate", self.player))
        self.assertEqual(self.heard(), [f"Ear OnActivate {who}"] * 2)
        self.assertTrue(self.ask(self.lever, "Activate", self.player, True))
        self.assertEqual(self.heard(), [])
        coin = self.game.add(ObjectReference("Coin", self.gold, self.room))
        self.refused("what activating Coin .* does is not simulated", coin, "Activate", self.player)
        self.refused("nobody activates Lever", self.lever, "Activate", None)

    def test_a_box_shows_the_player_what_is_in_it_unless_it_is_blocked(self):
        for who, blocked, by_script, opens in (
                (self.other, False, False, False), (self.player, True, False, False), (self.player, True, True, True),
                (self.player, False, False, True)):
            with self.subTest(who, blocked=blocked, by_script=by_script):
                self.ask(self.box, "BlockActivation", blocked)
                self.ask(self.box, "Activate", who, by_script)
                self.assertEqual(self.game.in_menu(), opens)
                self.game.menu_until = self.game.clocks["real"]

    def test_filters_let_only_their_items_through(self):
        bread, cheese, sword = (self.game.add(MiscObject(name)) for name in ("Bread", "Cheese", "Sword"))
        self.ask(self.box, "AddInventoryEventFilter", self.game.add(FormList("Food", [bread, cheese])))
        for item in bread, sword, cheese, self.gold:
            self.box.AddItem(self.game, item, 1)
        self.assertEqual(self.heard(), ["Ear OnItemAdded 1"] * 2)
        self.ask(self.box, "AddInventoryEventFilter", self.gold)
        self.ask(self.alias, "AddInventoryEventFilter", sword)
        for item in self.gold, sword:
            self.box.RemoveItem(self.game, item, 1, True, self.player)
        self.assertEqual(self.heard(), ["Ear OnItemRemoved 1", "Ear OnItemAdded 1", "Ear OnItemAdded 1",
                                        "Pocket OnItemAdded 1"])  # The player's own script has no filter

    def test_two_doors_that_lead_to_each_other_have_one_lock(self):
        inside, land = self.game.add(Cell("Inside")), self.game.add(Cell("Land", self.game.add(WorldSpace("World"))))
        front, back = (self.game.add(ObjectReference(name, self.game.add(Door(f"{name} type")), cell))
                       for name, cell in (("Front", land), ("Back", inside)))
        front.leads_to, back.leads_to = (back, (1.0, 0.0, 0.0)), (front, (2.0, 0.0, 0.0))
        self.game.attach(front, "Ear")
        self.ask(back, "Lock")
        self.assertEqual((front.locked, back.locked, self.heard()), (True, True, ["Ear OnLockStateChanged "]))
        self.refused("what activating Front .* does", front, "Activate", self.player)
        self.assertTrue(self.ask(back, "Activate", self.player))  # From inside it opens for everybody
        self.assertEqual((self.player.cell, back.locked), (land, True))

    def test_a_lock_reports_only_a_change(self):
        for locked in True, True, False:
            self.ask(self.box, "Lock", locked)
        self.assertEqual(self.heard(), ["Ear OnLockStateChanged "] * 2)

    def test_a_new_game_initialises_a_start_enabled_quest_twice_unless_it_runs_once(self):
        self.game.new_game()
        self.assertEqual(sorted(self.heard()), ["Ear OnInit "] * 3 + ["Pocket OnInit "] * 2)
        self.quest.run_once = True
        self.game.new_game()
        self.assertEqual(self.heard().count("Pocket OnInit "), 1)
        self.quest.running = False
        self.game.new_game()
        self.assertEqual(self.heard(), ["Ear OnInit "] * 3)


class Menus(World):
    """The guard asks one question and notes the answer."""

    guard = script(
        "Guard",
        function("Function Ask(Float carried)", """
            callmethod Show ::Question_var choice carried 2.5 0.0 0.0 0.0 0.0 0.0 0.0 0.0
            assign answer choice""", "Int choice"),
        function("Function Tell()", """
            callmethod Show ::Line_var answer 0.0 0.0 0.0 0.0 0.0 0.0 0.0 0.0 0.0"""),
        function("Function Warn()", """
            callstatic Debug MessageBox ::NoneVar "Halt"
            callstatic Utility IsInMenuMode menu"""),
        function("Function Nap(Bool real)", """
            jmpf real play
            callstatic Utility WaitMenuMode ::NoneVar 0.5
            jmp end
            play:
            callstatic Utility Wait ::NoneVar 0.5
            end:
            callstatic Utility IsInMenuMode menu"""),
        fields=[Variable("answer", "Int", 99), Variable("menu", "Bool"),
                Variable("::Question_var", "Message"), Variable("::Line_var", "Message")],
        properties=[Property("Question", "Message", "::Question_var"),
                    Property("Line", "Message", "::Line_var")])

    def setUp(self):
        self.scripts = CALLER, self.guard
        super().setUp()
        self.question = self.game.add(Message("Question", "You carry %.0f, 100%% of %.2f.", ("Yes", "No")))
        self.line = self.game.add(Message("Line", "Move along.", box=False))
        self.values = self.game.attach(self.quest, "Guard", Question=self.question, Line=self.line)

    def test_a_box_takes_the_planned_choice_and_records_what_it_showed(self):
        self.game.choices = [1, -1]
        self.game.call(self.quest, "Ask", 7)
        self.assertEqual(self.values["answer"], 1)
        self.assertEqual(self.game.shown[0], (self.question, (7.0, 2.5), "You carry 7, 100% of 2.50.", 1))
        self.game.call(self.quest, "Ask", 7)
        self.assertEqual((self.values["answer"], self.game.choices), (-1, []))

    def test_a_line_in_the_corner_does_not_wait_and_needs_no_choice(self):
        self.game.call(self.quest, "Tell")
        self.assertEqual((self.values["answer"], self.game.shown[0].text), (-1, "Move along."))
        self.assertEqual(self.game.clocks["real"], 0)

    def test_an_unplanned_or_impossible_choice_is_a_fault(self):
        for choices, reason in (([], "no choice is planned"), ([2], "has no button 2"),
                                ([-2], "has no button -2")):
            self.game.choices = choices
            with self.assertRaisesRegex(Fault, reason):
                self.game.call(self.quest, "Ask", 7)
        self.game.choices = [1]
        self.game.fill(self.quest, "Guard", Line=self.game.add(Message("Plain", "Well?")))
        with self.assertRaisesRegex(Fault, "has no button 1"):
            self.game.call(self.quest, "Tell")

    def test_a_message_can_be_as_long_as_the_game_allows(self):
        most = Message("Most", "%.0f" * 9 + "x" * 987, ("a",) * 9)
        self.assertEqual((len(most.text), most.count), (1023, 9))

    def test_the_text_needs_a_place_for_every_number_and_no_more(self):
        for text, count in ("Only %.0f.", 1), ("%.0f of %.0f and %.0f", 3), ("Nothing", 0):
            with self.subTest(text=text):
                self.game.fill(self.quest, "Guard", Question=self.game.add(Message(text, text, ("Yes",))))
                with self.assertRaisesRegex(Fault, f"places for {count} numbers, but the script gives 2"):
                    self.game.call(self.quest, "Ask", 7)
        for text, buttons, reason in (
                ("%d coins", (), "needs %.0f"), ("50% off", (), "needs %.0f"), ("5%", (), "%%"),
                ("x" * 1024, (), "1,023"), ("x", ("a",) * 10, "nine buttons"),
                ("%.0f" * 10, (), "nine numbers")):
            with self.subTest(text=text[:20]), self.assertRaisesRegex(ValueError, reason):
                Message("Bad", text, buttons)

    def test_other_scripts_and_the_player_act_while_a_box_is_open(self):
        def meanwhile(game):
            self.assertTrue(game.in_menu())
            game.call(self.quest, "Tell")
            self.player.AddItem(game, self.gold, 5)
        self.game.choices = [(1, meanwhile)]
        thread = self.game.start(self.quest, "Ask", 7)
        thread.interrupts[2] = lambda game: game.notices.append("also")
        self.game.finish(thread)
        self.assertEqual((self.values["answer"], self.player.items), (1, {self.gold: 5}))
        self.assertEqual(self.game.notices, ["also"])
        self.assertEqual([row.message for row in self.game.shown], [self.question, self.line])

    def test_only_real_time_passes_in_a_menu(self):
        self.game.choices = [0]
        day = self.game.days_passed.value
        thread = self.game.start(self.quest, "Ask", 7)
        self.game.settle()
        self.game.call(self.quest, "Nap", True)
        self.assertEqual((self.values["menu"], thread.done, self.game.clocks["real"]), (True, False, 0.5))
        self.game.call(self.quest, "Nap", False)
        self.assertEqual((self.values["menu"], thread.done, self.game.clocks["real"]), (False, True, 1.5))
        self.assertEqual(self.game.clocks["play"], 0.5)
        self.assertGreater(self.game.days_passed.value, day)

    def test_a_debug_box_lets_its_script_go_on_and_boxes_follow_each_other(self):
        self.game.choices = [0]
        self.game.call(self.quest, "Warn")
        self.assertEqual((self.game.boxes, self.values["menu"]), (["Halt"], True))
        self.assertEqual(self.game.clocks["real"], 0)
        self.game.call(self.quest, "Ask", 7)
        self.assertEqual(self.game.clocks["real"], 2)

    def test_a_timer_that_comes_due_while_a_box_is_open_waits_for_it_to_close(self):
        self.quest.RegisterForSingleUpdateGameTime(self.game, 1)
        self.ask(Debug, "MessageBox", "Halt")
        self.game.jump(5)
        self.game.settle()
        self.assertEqual(len(self.game.timers), 1)
        self.game.play(0)
        self.assertEqual((self.game.timers, self.game.clocks["real"]), ({}, 1))

    def test_only_a_script_can_show_a_message(self):
        self.game.call(self.quest, "Tell")  # The last script to run does not count
        with self.assertRaisesRegex(ValueError, "only a script can show"):
            self.question.Show(self.game, 1.0)


# Notes the game time of every event. Registers itself again while more is above zero.
WATCH = script(
    "Watch",
    function("Function OnUpdateGameTime()", """
        callstatic Utility GetCurrentGameTime now
        cast text now
        callstatic Debug Notification ::NoneVar text
        cmp_gt again more 0
        jmpf again end
        isub more more 1
        callmethod RegisterForSingleUpdateGameTime self ::NoneVar hours
        end:""", "Float now, String text, Bool again"),
    function("Function OnUpdate()", """
        callstatic Utility GetCurrentRealTime now
        cast text now
        strcat text "real " text
        callstatic Debug Notification ::NoneVar text""", "Float now, String text"),
    function("Function Doze(Float time)", """
        callstatic Utility WaitGameTime ::NoneVar time
        callmethod OnUpdateGameTime self ::NoneVar"""),
    function("Function Leave()", """
        callstatic Debug QuitGame ::NoneVar
        callstatic Debug Notification ::NoneVar "never"
        """),
    function("Function Work()", """
        callstatic Debug Notification ::NoneVar "begin"
        callstatic Game RequestSave ::NoneVar
        callstatic Debug Notification ::NoneVar "middle"
        callstatic Debug Notification ::NoneVar "end" """),
    fields=[Variable("more", "Int"), Variable("hours", "Float", 1.0)])


class Clock(World):
    scripts = CALLER, WATCH

    def setUp(self):
        super().setUp()
        self.watch = self.game.attach(self.quest, "Watch")

    def now(self):
        return self.ask(Utility, "GetCurrentGameTime")

    def noted(self):
        found, self.game.notices[:] = list(self.game.notices), []
        return found

    def test_time_is_a_32_bit_count_of_days(self):
        self.build(day=100, hour=7)
        self.assertEqual(self.now(), single(100 + 7 / 24))
        self.game.play(1)
        self.assertEqual((self.now(), self.game.game_hour.value), (single(100 + 8 / 24), 8.0))
        self.assertEqual(self.game.clocks["real"], 180)  # An hour at TimeScale 20

    def test_midnight_is_passed_only_after_24(self):
        self.game.play(16)
        self.assertEqual((self.game.day, self.game.game_hour.value, self.now()), (0, 24.0, 1.0))
        self.game.play(0.5)
        self.assertEqual((self.game.day, self.game.game_hour.value), (1, 0.5))
        self.assertEqual(self.now(), single(1 + 0.5 / 24))
        self.game.wait(72)
        self.assertEqual((self.game.day, self.game.game_hour.value), (4, 0.5))

    def test_a_written_hour_counts_from_the_next_moment_and_adds_one_day_at_most(self):
        for hour, day, left in ((20, 0, 20), (24, 0, 24), (24.5, 1, 0.5), (47.5, 1, 23.5), (48, 1, 24),
                                (56, 1, 8), (6, 0, 6)):
            with self.subTest(hour=hour):
                self.build()
                before = self.now()
                self.ask(self.game.game_hour, "SetValue", float(hour))
                self.assertEqual((self.now(), self.game.game_hour.value), (before, hour))
                self.game.play(0)
                self.assertEqual((self.game.day, self.game.game_hour.value), (day, left))
                self.assertEqual(self.now(), single(day + single(left / 24)))

    def test_written_days_are_lost(self):
        before = self.now()
        self.ask(self.game.days_passed, "SetValue", 9.0)
        self.assertEqual(self.now(), 9.0)
        self.game.play(0)
        self.assertEqual(self.now(), before)

    def test_a_written_hour_beyond_a_timer_fires_it_once_and_at_once(self):
        self.ask(self.quest, "RegisterForSingleUpdateGameTime", 2.0)
        self.ask(self.game.game_hour, "SetValue", 23.0)
        self.assertEqual(self.noted(), [])
        self.game.play(0)
        self.assertEqual((self.noted(), self.game.timers), ([f"{single(23 / 24):f}"], {}))

    def test_many_short_steps_add_up_to_exact_hours(self):
        for _ in range(300):
            self.game.play(Fraction(1, 7))
        self.assertEqual(self.game.clocks["game"], 8 + Fraction(300, 7))

    def test_time_scale_sets_the_pace_and_zero_stops_the_clock(self):
        self.ask(self.game.time_scale, "SetValue", 1.0)
        self.game.play(1)
        self.assertEqual(self.game.clocks["real"], 3600)
        self.ask(self.game.time_scale, "SetValue", 0.0)
        with self.assertRaisesRegex(ValueError, "never happen"):
            self.game.play(1)

    def test_timers_fire_in_order_while_playing(self):
        self.watch["more"] = 2
        self.ask(self.quest, "RegisterForSingleUpdateGameTime", 1.0)
        self.ask(self.quest, "RegisterForSingleUpdate", 200.0)
        self.game.play(2.5)
        self.assertEqual(self.noted(), ["0.374000", "real 200.000000", "0.415000"])
        self.game.play(24)
        self.assertEqual(self.noted(), ["0.456000"])
        self.assertEqual(self.game.timers, {})

    def test_a_timer_of_one_hour_always_comes_a_little_early(self):
        """The game counts in thousandths of a day, 86.4 seconds, and drops the rest of 41.67 of them."""
        for minutes in range(0, 48 * 60, 7):
            self.build(hour=minutes / 60 % 24, day=100 + minutes // 1440)
            before = self.game.clocks["game"]
            for hours, earliest, latest in (1.0, 0.959, 0.985), (6.0, 5.975, 6.001), (24.0, 23.975, 24.001):
                self.ask(self.quest, "RegisterForSingleUpdateGameTime", hours)
                (_, moment), = self.game.timers.values()
                self.assertTrue(earliest < moment - before < latest, (minutes, float(moment - before)))

    def test_a_timer_fires_no_sooner_than_the_32_bit_clock_shows_its_time(self):
        for day in 0, 100, 1000, 8000:
            self.build(day=day, hour=0.5)
            now = self.game.thousandths()
            for count in range(now + 1, now + 1000, 7):
                self.assertGreaterEqual(self.game.thousandths(self.game.when(count)), count)

    def test_a_timer_that_is_due_at_once_fires_soon_and_time_still_goes_on(self):
        self.watch["more"], self.watch["hours"] = 3, -1.0
        self.ask(self.quest, "RegisterForSingleUpdateGameTime", 0.02)
        self.game.play(0.01)
        self.assertEqual((len(self.noted()), self.game.timers), (4, {}))
        self.assertAlmostEqual(self.game.clocks["real"], 1.8)  # Seconds

    def test_a_call_takes_a_frame_only_if_the_game_makes_it_wait(self):
        """As the probe has measured it: a hundred counts in 1.6 seconds, and a line in a log in no time."""
        self.build(frame=Fraction(16, 1000))
        for target, name, args, frames in (
                (self.box, "GetItemCount", (self.gold,), 1), (self.box, "AddItem", (self.gold, 5), 1),
                (self.quest, "IsRunning", (), 1), (self.quest, "RegisterForSingleUpdate", (1.0,), 1),
                (self.alias, "RegisterForSingleUpdate", (1.0,), 0), (self.alias, "GetReference", (), 0),
                (self.game.time_scale, "GetValueInt", (), 0), (Debug, "TraceUser", ("Log", "line"), 0),
                (Math, "Floor", (1.5,), 0), (Game, "GetPlayer", (), 1), (Utility, "GetCurrentRealTime", (), 1),
                (Utility, "Wait", (0.5,), 33)):  # It ends in the 32nd
            before = self.game.clocks["real"]
            self.ask(target, name, *args)
            self.assertEqual((self.game.clocks["real"] - before) / Fraction(16, 1000), frames, name)

    def test_every_function_that_needs_no_frame_exists(self):
        names = {f"{kind.__name__}.{name}" for cls in CLASSES for name in engine_functions(cls)
                 for kind in (cls.__mro__ if issubclass(cls, Thing) else [cls])}
        self.assertEqual(AT_ONCE - names, set())

    def test_the_game_runs_until_something_comes_about(self):
        start = self.game.clocks["game"]
        self.assertTrue(self.game.play_until(lambda: self.game.game_hour.value >= 9.5))
        self.assertEqual(self.game.clocks["game"] - start, Fraction(3, 2))
        self.assertFalse(self.game.play_until(lambda: False, 2))
        self.assertEqual(self.game.clocks["game"] - start, Fraction(7, 2))
        self.assertTrue(self.game.play_until(lambda: True))
        self.game.player.Kill(self.game)
        self.assertFalse(self.game.play_until(lambda: False))
        self.assertEqual(self.game.clocks["game"] - start, Fraction(7, 2))

    def test_the_player_can_go_far_away(self):
        self.player.arrive(self.game, self.room, (0.0, 0.0, 0.0))
        for _ in range(2):
            self.game.leave()
            self.assertEqual((self.player.cell.name, self.ask(self.box, "Is3DLoaded")), ("Far away", False))

    def test_a_long_wait_fires_each_due_timer_once_at_its_end(self):
        self.watch["more"] = 9
        self.ask(self.quest, "RegisterForSingleUpdateGameTime", 1.0)
        self.ask(self.quest, "RegisterForSingleUpdate", 1.0)
        dozing = self.game.start(self.quest, "Doze", 3)
        self.game.wait(24)
        # One for the timer and one from the sleeping function. Real-time updates wait for play.
        self.assertEqual((self.noted(), dozing.done), ([f"{single(1 + single(8 / 24)):f}"] * 2, True))
        self.game.play(1.5)
        self.assertEqual(self.noted(), ["real 1.000000", "1.374000"])

    def test_due_timers_of_several_objects_fire_in_the_order_they_came_due(self):
        for n, hours in enumerate((5, 2, 9, 3)):
            quest = self.game.add(Quest(f"Quest {n}"))
            self.game.attach(quest, "Watch")
            quest.RegisterForSingleUpdateGameTime(self.game, hours)
        fired = []
        with patch.object(FakeGame, "send", lambda game, thing, event, *args: fired.append(thing.name)):
            self.game.wait(6)
        self.assertEqual(fired, ["Quest 1", "Quest 3", "Quest 0"])
        self.assertEqual([thing.name for thing, _ in self.game.timers], ["Quest 2"])

    def test_a_timer_in_seconds_goes_first_when_both_kinds_are_due(self):
        self.game.play(1)  # So that the seconds are the larger number
        self.ask(self.quest, "RegisterForSingleUpdateGameTime", 0.0)  # Due in a tenth of a second
        self.ask(self.quest, "RegisterForSingleUpdate", 0.1)
        self.game.play(0.01)
        self.assertEqual([line[:5] for line in self.noted()], ["real ", "0.375"])

    def work(self, **options):
        """Start a function that shows three lines, in a new game with the quest's timer script."""
        self.build(**options)
        self.game.attach(self.quest, "Watch")
        return self.game.start(self.quest, "Work")

    def test_a_timer_goes_off_in_the_middle_of_a_function_when_calls_take_time(self):
        for pace, order in ((0, ["begin", "middle", "end", "real 0.250000"]),
                            (0.1, ["begin", "middle", "real 0.350000", "end"])):
            self.work(pace=pace)
            self.quest.RegisterForSingleUpdate(self.game, 0.25)
            self.game.play(0.01)  # 1.8 seconds
            self.assertEqual(self.noted(), order)

    def test_a_timer_goes_off_in_the_middle_of_a_function_after_a_jump_of_the_clock(self):
        orders = set()
        for seed in range(20):
            thread = self.work(seed=seed)
            self.quest.RegisterForSingleUpdateGameTime(self.game, 1)
            thread.interrupts[2] = lambda game: game.jump(3)
            self.game.finish()
            orders.add(self.noted().index(f"{single(11 / 24):f}"))
        self.assertEqual(orders, {1, 2, 3})

    def test_a_save_that_was_asked_for_catches_a_function_at_work(self):
        thread = self.work(pace=0.1)
        self.game.finish(thread)
        save, = self.game.saves
        self.assertEqual(self.noted(), ["begin", "middle", "end"])
        self.assertEqual(save.notices, ["begin"])
        again = save.load()
        again.finish()
        self.assertEqual(again.notices, ["begin", "middle", "end"])

    def test_an_object_has_one_timer_of_each_kind(self):
        for hours in 5.0, 1.0:
            self.ask(self.quest, "RegisterForSingleUpdateGameTime", hours)
        self.ask(self.quest, "RegisterForSingleUpdate", 1.0)
        self.assertEqual(len(self.game.timers), 2)
        self.game.wait(1)
        self.assertEqual(len(self.noted()), 1)
        self.ask(self.quest, "RegisterForSingleUpdateGameTime", 1.0)
        self.ask(self.quest, "UnregisterForUpdate")
        self.ask(self.quest, "UnregisterForUpdateGameTime")
        self.game.play(6)
        self.assertEqual(self.noted(), [])

    def test_a_stopped_quest_loses_its_timers_and_cannot_set_new_ones(self):
        for thing in self.quest, self.alias, self.box:
            self.ask(thing, "RegisterForSingleUpdate", 1.0)
        self.ask(self.quest, "Stop")
        self.assertEqual([thing for thing, _ in self.game.timers], [self.box])
        for thing in self.quest, self.alias:
            self.refused("while the quest is not running", thing, "RegisterForSingleUpdate", 1.0)

    def test_a_timer_in_seconds_takes_33_milliseconds_to_one_day(self):
        for seconds, delay in (-1.0, 0.033), (0.0, 0.033), (0.5, 0.5), (1.0009, 1.0), (1e6, 86400):
            self.ask(self.quest, "RegisterForSingleUpdate", seconds)
            self.assertAlmostEqual(self.game.timers[self.quest, "OnUpdate"][1], delay)

    def test_a_wait_of_zero_or_less_goes_straight_on(self):
        for name in "Utility_Wait", "Utility_WaitMenuMode", "Utility_WaitGameTime":
            for time in 0, -1:
                thread = self.game.start(self.quest, name, time)
                self.game.settle()
                self.assertTrue(thread.done)

    def test_quitting_ends_every_thread_and_timer(self):
        self.ask(self.quest, "RegisterForSingleUpdateGameTime", 1.0)
        dozing = self.game.start(self.quest, "Doze", 3)
        self.game.call(self.quest, "Leave")
        self.game.play(5)
        self.assertEqual((self.noted(), self.game.over, dozing.done, self.game.timers), ([], True, True, {}))


class Saves(World):
    scripts = CALLER, WATCH, listener("Ear", "Actor"), listener("Pocket", "ReferenceAlias")

    def setUp(self):
        super().setUp()
        self.game.attach(self.quest, "Watch")
        self.game.attach(self.player, "Ear")
        self.game.attach(self.alias, "Pocket")

    def test_a_loaded_save_goes_its_own_way_and_tells_the_player(self):
        self.box.AddItem(self.game, self.gold, 5)
        other = self.game.add(ReferenceAlias("BoxAlias", self.quest, self.box))
        self.game.attach(other, "Pocket")
        save = self.game.save()
        self.box.RemoveItem(self.game, self.gold, 5)
        first, second = save.load(), save.load()
        first.find("Box").RemoveItem(first, first.gold, 1)
        first.settle()
        self.assertEqual(first.notices, ["Ear OnPlayerLoadGame ", "Pocket OnPlayerLoadGame ",
                                         "Pocket OnItemRemoved 1"])
        for game, left in (self.game, 0), (first, 4), (second, 5), (save, 5):
            self.assertEqual(game.find("Box").items.get(game.gold, 0), left)
        self.assertEqual((first.audit()[first.gold], save.audit()[save.gold]), (4, 5))
        self.assertEqual((save.notices, save.threads), ([], []))

    def test_a_long_row_of_things_that_lead_to_each_other_can_be_saved(self):
        before = self.box
        for n in range(3000):
            before.links[None] = before = self.game.add(ObjectReference(f"Stone {n}", cell=self.room))
        game, stone = self.game.save(), None
        stone = game.find("Box")
        while stone.links:
            stone = stone.links[None]
        self.assertIs(stone, game.find("Stone 2999"))
        self.assertIsNot(stone, before)

    def test_an_alias_of_a_stopped_quest_hears_nothing(self):
        self.quest.Stop(self.game)
        game = self.game.load()
        game.settle()
        self.assertEqual(game.notices, ["Ear OnPlayerLoadGame "])

    def test_a_new_session_starts_its_own_clock_and_logs_but_keeps_what_was_under_way(self):
        self.ask(Debug, "OpenUserLog", "Mine")
        self.game.play(1)
        self.quest.RegisterForSingleUpdateGameTime(self.game, 2)
        self.game.start(self.quest, "Utility_WaitMenuMode", 5)
        self.game.start(self.quest, "Doze", 1)
        self.game.settle()
        game = self.game.load()
        self.assertEqual((game.clocks["real"], game.logs, self.game.clocks["real"]), (0, {}, 180))
        waiting, dozing = game.threads[:2]
        game.finish(waiting)
        self.assertEqual((game.clocks["real"], dozing.done), (5, False))
        game.play(3)
        self.assertTrue(dozing.done)
        self.assertEqual(game.notices[2:], ["0.416000", "0.458000"])

    def test_a_save_made_while_a_box_is_open_is_loaded_with_the_box(self):
        self.game.play(1)
        self.ask(Debug, "MessageBox", "Halt")
        game = self.game.load()
        self.assertEqual((game.clocks["real"], game.in_menu()), (0, True))
        game.play(0)
        self.assertEqual((game.clocks["real"], game.in_menu()), (1, False))

    def test_a_requested_save_is_made_when_time_goes_on_outside_menus(self):
        self.ask(Game, "RequestAutoSave")
        self.ask(Debug, "MessageBox", "Wait")
        self.assertEqual(self.game.saves, [])
        self.game.play(1)
        save, = self.game.saves
        self.assertEqual((save.clocks["real"], save.in_menu(), save.game_hour.value), (1, False, 8.0))
        loaded = save.load()
        Game.RequestSave(loaded)
        loaded.play(1)
        self.assertEqual(len(self.game.saves), 2)  # Every session writes to the same list

    def test_a_save_can_be_loaded_into_newer_scripts(self):
        body = 'callstatic Debug Notification ::NoneVar "new"'
        newer = script("Watch", function("Function OnUpdateGameTime()", body),
                       fields=[Variable("more", "Int", 5), Variable("hours", "Int", 7)])
        self.quest.scripts["watch"]["more"] = 3
        self.quest.RegisterForSingleUpdateGameTime(self.game, 2)
        game = self.game.load([CALLER, newer, *self.scripts[2:]])
        watch = game.find("Clerk").scripts["watch"]
        self.assertEqual((watch["more"], watch["hours"]), (3, 7))
        game.play(2)
        self.assertEqual(game.notices[-1], "new")
        self.assertEqual(self.quest.scripts["watch"]["hours"], 1.0)


def papyrus_type(name, sources):
    """Parent and functions of a stock script, in lower case: {name: (result, [(type, default)])}."""
    text = (sources / f"{name}.psc").read_bytes().decode("cp1252").lower()
    text = re.sub(r";/.*?/;|\{[^}]*\}|;[^\n]*", "", text, flags=re.DOTALL).replace("\\\r\n", " ")
    parent = re.search(r"scriptname\s+\w+(?:\s+extends\s+(\w+))?", text).group(1)
    found, kind = {}, r"\w+(?:\[\])?"
    for result, name, params in re.findall(
            rf"^[ \t]*({kind}[ \t]+)?function[ \t]+(\w+)[ \t]*\(([^)]*)\)", text, re.MULTILINE):
        found[name] = result.strip() or "none", [
            re.fullmatch(rf"({kind})\s+\w+\s*(?:=\s*(.+))?", row.strip()).groups()
            for row in params.split(",") if row.strip()]
    for result, name in re.findall(r"^[ \t]*(\w+)[ \t]+property[ \t]+(\w+)", text, re.MULTILINE):
        found[f"get_{name}"], found[f"set_{name}"] = (result, []), ("none", [(result, None)])
    return parent, found


def check_signatures(test, classes):
    """Compare the engine functions of these types with the stock scripts. Returns how many there are."""
    try:
        sources = installed_game() / "Data" / "Source" / "Scripts"
    except (OSError, ValueError):
        sources = None
    if not sources or not (sources / "Quest.psc").is_file():
        test.skipTest("installed Creation Kit script sources required")
    constants = {None: inspect.Parameter.empty, "true": True, "false": False, "none": None}
    checked = 0
    for cls in classes:
        declared, name = {}, cls.__name__
        while name:
            name, found = papyrus_type(name, sources)
            declared = {**found, **declared}
        for name, engine in engine_functions(cls).items():
            with test.subTest(type=cls.__name__, function=name):
                result, params = declared[name.lower()]
                test.assertEqual((engine.result, engine.kinds), (result, [kind for kind, _ in params]))
                test.assertEqual(defaults(engine), [
                    constants[start] if start in constants else float(start) for _, start in params])
                checked += 1
    return checked


class InstalledSources(unittest.TestCase):
    def test_every_signature_and_default_matches_the_stock_script(self):
        self.assertGreater(check_signatures(self, CLASSES), 100)


@unittest.skipUnless(OUTPUT.is_file(), "optional local counter build required")
class CompiledCounter(unittest.TestCase):
    """The outcomes of tests/test_integration_counter.py, with the compiled script in this game."""

    def setUp(self):
        self.game = game = FakeGame([pex.read(OUTPUT.read_bytes())], day=1, hour=6)
        self.box = game.add(Container("SICounterVault"), 0x801, "SICounter.esp")
        menu = Message("SICounterMenu", "Purse %.0f, vault %.0f, account %.0f, day %.3f",
                       ("Deposit 100", "Withdraw 100", "Cancel"))
        game.add(menu, 0x802, "SICounter.esp")
        self.quest = game.add(Quest("SICounter"), 0x800, "SICounter.esp")
        self.fields = game.attach(self.quest, "SICounterScript")
        game.player.AddItem(game, game.gold, 251)

    def held(self, holder, game=None):
        return holder.items.get((game or self.game).gold, 0) if holder else 0

    def put(self, holder, count):
        """Change what somebody holds from outside, as a thief or the console would."""
        change = count - self.held(holder)
        holder.AddItem(self.game, self.game.gold, change) if change > 0 else holder.RemoveItem(
            self.game, self.game.gold, -change)

    def activate(self, choice, meanwhile=None, game=None):
        """Use the counter once. Returns the purse, the vault, the claim and the day of the last transfer."""
        game = game or self.game
        game.choices.append((choice, meanwhile) if meanwhile else choice)
        quest = game.find("SICounter")
        game.call(quest, "OpenCounter")
        game.choices.clear()
        fields = quest.scripts["sicounterscript"]
        vault = next((row for row in game.names.values() if getattr(row, "base", None) and
                      row.base.name == "SICounterVault"), None)
        return self.held(game.player, game), self.held(vault, game), fields["claim"], fields["postedDay"]

    def vault(self):
        return next(row for row in self.game.names.values() if getattr(row, "base", None) is self.box)

    def transfers(self):
        """Moves between the player and the vault, without what the test itself added or removed."""
        return [(row.source.name[:6], row.target.name[:6]) for row in self.game.journal
                if row.source and row.target]

    IN, OUT = ("Player", "SICoun"), ("SICoun", "Player")

    def test_cancel_duplicate_withdrawal_and_earlier_state(self):
        self.assertEqual(self.activate(2), (251, 0, 0, -1))
        self.assertEqual(self.activate(0), (151, 100, 100, 1.25))
        paid = self.game.save()
        self.game.wait(72)
        self.assertEqual(self.activate(0), (151, 100, 100, 1.25))
        self.assertEqual(self.activate(1), (251, 0, 0, 4.25))
        withdrawn = self.game.save()
        self.assertEqual(self.activate(-1, game=paid.load()), (151, 100, 100, 1.25))
        self.assertEqual(self.activate(1, game=withdrawn.load()), (251, 0, 0, 4.25))
        self.assertEqual(self.activate(-1, game=paid.load()), (151, 100, 100, 1.25))
        self.assertEqual(self.transfers(), [self.IN, self.OUT])
        self.assertEqual(self.game.audit(), {self.game.gold: 251})

    def test_refuse_short_purse_and_halt_on_failed_postcondition(self):
        self.put(self.game.player, 99)
        self.assertEqual(self.activate(0), (99, 0, 0, -1))
        self.assertEqual(self.transfers(), [])
        self.put(self.game.player, 100)
        attempts = []

        @native
        def nothing(holder, game, item: "Form", count: "Int" = 1, silent: "Bool" = False,
                    other: "ObjectReference" = None):
            attempts.append((holder, count, other))

        with patch.object(ObjectReference, "RemoveItem", nothing):
            self.assertEqual(self.activate(0), (100, 0, 0, -1))
            self.assertTrue(self.fields["halted"])
            self.activate(0)
        self.assertEqual(attempts, [(self.game.player, 100, self.vault())])

    def test_reject_damaged_object_even_with_valid_header(self):
        data = OUTPUT.read_bytes()
        with self.assertRaises(ValueError):
            pex.read(data[:-1500] + bytes(1500))

    def test_damaged_vault_cannot_clear_claim_or_create_coins(self):
        self.activate(0)
        self.put(self.vault(), 40)
        self.assertEqual(self.activate(1), (151, 40, 100, 1.25))
        self.assertTrue(self.fields["halted"])
        self.assertEqual(self.transfers(), [self.IN])

    def test_inventory_changes_during_menu_cancel_each_direction(self):
        self.assertEqual(self.activate(0, lambda game: self.put(game.player, 250)), (250, 0, 0, -1))
        self.assertEqual(self.transfers(), [])
        self.assertEqual(self.activate(0), (150, 100, 100, 1.25))
        self.assertEqual(self.activate(1, lambda game: self.put(self.vault(), 99)), (150, 99, 100, 1.25))
        self.assertEqual(self.transfers(), [self.IN])

    def test_withdrawal_at_signed_integer_boundary(self):
        self.activate(0)
        maximum = 2**31 - 1
        self.put(self.game.player, maximum - 99)
        self.game.wait(24)
        self.assertEqual(self.activate(1), (maximum - 99, 100, 100, 1.25))
        self.put(self.game.player, maximum - 100)
        self.assertEqual(self.activate(1), (maximum, 0, 0, 2.25))
        self.assertEqual(self.transfers(), [self.IN, self.OUT])

    def test_stopped_quest_and_missing_vault_cannot_start_or_replace_custody(self):
        self.quest.running = False
        self.assertEqual(self.activate(0), (251, 0, 0, -1))
        self.assertFalse(self.fields["vaultCreated"])
        self.quest.running = True
        self.activate(0)
        self.fields["vault"] = None
        self.assertEqual(self.activate(1), (151, 100, 100, 1.25))
        self.assertIsNone(self.fields["vault"])
        self.assertEqual((self.fields["halted"], self.fields["busy"]), (True, False))
        self.assertEqual(self.transfers(), [self.IN])

    def test_quest_and_vault_must_still_be_valid_when_menu_returns(self):
        self.activate(0)
        paid = self.game.save()
        for name, value in (("running", False), ("disabled", False), ("base", "Other"), ("vault", None),
                            ("vault", "Another")):
            with self.subTest(name=name, value=value):
                game = paid.load()
                game.add(Container("Other"))
                game.add(ObjectReference("Another", game.find("Other")))
                quest = game.find("SICounter")
                fields = quest.scripts["sicounterscript"]
                vault = fields["vault"]

                def change(game):
                    new = game.find(value) if type(value) is str else value
                    if name == "vault":
                        fields["vault"] = new
                    else:
                        setattr(quest if name == "running" else vault, name, new)

                game.choices.append((1, change))
                game.call(quest, "OpenCounter")
                self.assertEqual((self.held(game.player, game), self.held(vault, game), fields["claim"]),
                                 (151, 100, 100))
                self.assertEqual((fields["postedDay"], fields["busy"], fields["halted"]), (1.25, False, True))
                self.assertEqual(len(game.journal), 2)

    def test_nested_request_sees_busy_and_cannot_post(self):
        again = lambda game: game.call(self.quest, "OpenCounter")
        self.assertEqual(self.activate(2, again), (251, 0, 0, -1))
        self.assertEqual(self.game.notices, ["The counter is busy."])
        self.assertEqual((self.transfers(), self.fields["busy"]), ([], False))
        self.assertEqual(self.activate(0), (151, 100, 100, 1.25))

    def test_one_sided_withdrawal_halts_and_never_retries(self):
        self.activate(0)
        self.game.wait(24)
        vault, taken = self.vault(), []

        @native
        def debit(holder, game, item: "Form", count: "Int" = 1, silent: "Bool" = False,
                  other: "ObjectReference" = None):
            taken.append((holder, other))
            game.move(item, count, holder, None)  # Nobody receives it

        with patch.object(ObjectReference, "RemoveItem", debit):
            self.assertEqual(self.activate(1), (151, 0, 100, 1.25))
        self.assertTrue(self.fields["halted"])
        self.put(vault, 100)  # Even restored backing must not clear the fault
        self.assertEqual(self.activate(1), (151, 100, 100, 1.25))
        self.assertEqual((taken, self.transfers()), ([(vault, self.game.player)], [self.IN]))


if __name__ == "__main__":
    unittest.main()
