"""The law around the bank: its records with invented data, then thieves in the whole mod in the simulated game."""

from collections import Counter
import copy
from fractions import Fraction
import functools
import math
from pathlib import Path
import random
import re
import struct
import tempfile
import unittest

from branch import COIN
from integration import assembly, esp, journal, law, rehearse, session, takeover
from integration.branch_plugin import IDS, NAME, SCRIPTS, Builder
from integration.compile import SOURCES, build_scripts
from integration.esp import numbers
from integration.people import UNIQUE
from tests.test_integration_branch_plugin import SITE, invented, row
from tests.test_integration_compile import creation_kit
from tests.test_integration_esp import needed
from tests.test_integration_test_plugins import Contents
from tests.whole_mod import finished, floor, world


def plan(change=lambda guard, clerk, site: None):
    """The law on top of the invented building, with two people and all that it needs from other plans."""
    guard = dict(factions=list(law.GUARDS), flags=UNIQUE, crime=law.HOLD)
    clerk = dict(factions=["SIBankers", law.HOLD], flags=UNIQUE, crime=law.HOLD)
    site = copy.deepcopy(SITE)
    for box in site["outside"]:
        box.update({"owner": "SIBankers"} if "owner" in box else {})
    site["inside"] += [row("CageGate", "906", "SIVaultDoor", (0, 140, 0), persistent=True, owner="SIBankers")]
    site["outside"] += [row("PitBox", "985", "SISmithStock", (5500, 6000, 0), owner="SIBankers"),
                        row("BankSign", "986", "00BEEF", (5600, 6000, 0), disabled=True)]
    change(guard, clerk, site)
    builder = Builder(site, invented(site))
    people = {"Skarde": (0xC01, 0xC81, guard), "Solveig": (0xB09, 0xB0A, clerk)}
    builder.learn([{"name": name, "id": f"{place:X}"} for name, (_, place, _) in people.items()])
    door = next(one["id"] for one in site["inside"] if one["name"] == "ExitDoor")
    builder.learn([{"name": "Room", "id": f"{IDS['SIWhiterunBranch']:X}"}, {"name": "HouseDoor", "id": door}])
    rules = law.Law(builder)
    builder.build()
    for name, (number, place, who) in people.items():
        builder.plugin.add(b"NPC_", number, f"SI{name}Person", needed(
            b"NPC_", (b"ACBS", numbers("I20x", who["flags"])), builder.link(b"CRIF", who["crime"]),
            (b"AIDT", numbers("6B14x", *who.get("fights", (1, 4, 50, 3, 0, 2)))),
            *((b"SNAM", numbers("I4x", builder.raw(faction))) for faction in who["factions"])))
        builder.plugin.place(builder.raw("SIWhiterunBranch"), place, builder.plugin.own(number), (0, 0, 0),
                             kind=b"ACHR", persistent=True)
    rules.add()
    return builder, Contents(builder.plugin.files())


class RecordTests(unittest.TestCase):
    """What the law adds to the plugin. These tests run anywhere."""

    @classmethod
    def setUpClass(cls):
        cls.builder, cls.found = plan()

    def at(self, name):
        return self.found.rows[self.builder.raw(name)]

    def test_everything_in_the_bank_belongs_to_somebody(self):
        cell, owners = self.at("SIWhiterunBranch"), self.builder.raw("SIBankers")
        tags = [tag for tag, _ in cell.fields]
        self.assertEqual((cell.number(b"XOWN"), cell.number(b"XLCN")), (owners, self.builder.raw("SIBranchLocation")))
        self.assertTrue(tags.index(b"LTMP") < tags.index(b"XLCN") < tags.index(b"XOWN") < tags.index(b"XEZN"))
        self.assertEqual(self.at("SIBankers").number(b"DATA"), 0)  # A friend of a member gets nothing for free
        for name in ("Token", *law.BOXES):
            self.assertEqual(self.at(name).number(b"XOWN"), owners, name)
        price, _ = struct.unpack("<If", self.at("SIBranchToken").first(b"DATA"))
        self.assertGreater(price, 1)  # The game asks for half of it

    def test_every_box_tells_the_watch_under_its_own_number(self):
        watch = self.found.script("SIWatchQuest").properties
        self.assertEqual(watch["Boxes"], [
            self.builder.raw(name) for name in ("VaultBox", "MineBox", "ForgeBox", "PitBox")])
        for slot, form in enumerate(watch["Boxes"]):
            (script,) = esp.read_scripts(b"REFR", self.found.rows[form].first(b"VMAD")).scripts
            gate = {} if slot else {"Gate": self.builder.raw("CageGate")}  # Only one of them stands behind bars
            self.assertEqual((script.name, script.properties),
                             ("SIOwned", {"Watch": self.builder.raw("SIWatchQuest"), "Slot": slot, **gate}))
        self.assertIn("SIWatchQuest", self.found.starts)

    def test_a_watchman_with_a_key_waits_out_of_sight(self):
        place = self.at("Deputy")
        self.assertEqual(place.flags, esp.PERSISTENT_FLAG | esp.DISABLED_FLAG)
        person = self.found.rows[place.number(b"NAME")]
        self.assertEqual({int.from_bytes(data[:4], "little") for tag, data in person.fields if tag == b"SNAM"},
                         {self.builder.raw(name) for name in law.GUARDS})
        self.assertIn((b"CNTO", numbers("Ii", self.builder.raw("SIStrongroomKey"), 1)), person.fields)
        self.assertFalse(person.number(b"ACBS") & UNIQUE)  # So another one can take his place
        self.assertEqual(place.first(b"XLKR"), numbers("II", 0, self.builder.raw("DeputyPost")))  # And moves with it
        self.assertEqual(self.at("DeputyPost").first(b"DATA"), place.first(b"DATA"))
        stays = self.at("SIPackWatch")
        self.assertEqual((person.number(b"PKID"), stays.first(b"PLDT")), (stays.id, numbers("iIi", 6, 0, 5)))
        self.assertEqual(stays.first(b"PKDT")[8:10], b"\xff\xfe")  # He greets, so he can say what other guards say

    def test_plans_under_which_a_theft_is_no_crime_are_refused(self):
        """The game would say nothing, and anybody could empty the boxes before the eyes of the guard."""
        def box(site, name):
            return next(one for one in site["outside"] if one["name"] == name)

        for change in (lambda guard, clerk, site: clerk.update(flags=0),
                       lambda guard, clerk, site: clerk.update(crime="093B22"),
                       lambda guard, clerk, site: clerk["factions"].remove("SIBankers"),
                       lambda guard, clerk, site: guard["factions"].append("SIBankers"),  # He would only warn a thief
                       lambda guard, clerk, site: guard["factions"].remove("086EEE"),
                       lambda guard, clerk, site: guard.update(fights=(0, 4, 50, 3, 0, 2)),  # He starts no fight
                       lambda guard, clerk, site: guard.update(fights=(1, 2, 50, 3, 0, 2)),  # He runs from it
                       lambda guard, clerk, site: guard.update(fights=(1, 4, 50, 3, 0, 0)),  # He helps nobody
                       lambda guard, clerk, site: box(site, "MineBox").update(owner="Smiths"),
                       lambda guard, clerk, site: box(site, "PitBox").pop("owner")):
            with self.assertRaises(ValueError):
                plan(change)

    def test_the_town_and_the_law_know_nothing_of_each_other(self):
        """What happens in the town follows from coin that is there or not. Nobody asks whether it was stolen."""
        def names(script):
            source = (SOURCES / f"{script}.psc").read_text(encoding="ascii")
            return set(re.findall(r"\bSI\w+", re.sub(r"\{[^}]*\}|;.*", "", source)))

        ours = set(law.SCRIPTS)
        for script in SCRIPTS:
            if script != "SIHouse":  # It moves the bank, and tells the watch once where that is now
                self.assertFalse(names(script) - ours if script in ours else names(script) & ours, script)


# The whole mod

MOMENT = Fraction(1, 25)  # Hours. In these seven seconds the watch has looked and settled
PEOPLE = {"Skarde": 0xC81, "Solveig": 0xB0A, "Sigga": 0xC82, "Ketil": 0xC87, "Brokk": 0xC83, "Asgrim": 0xC84,
          "Flavian": 0xC85, "Hallbera": 0xC86, "Deputy": 0xD13}
PLACES = {"VaultBox": 0x908, "MineBox": 0x984, "ForgeBox": 0x983, "PitBox": 0xE03, "HouseDoor": 0x1604,
          "Gate": 0x1627, "OldGate": 0x906, "OldSign": 0x985}
FRONT_DOOR = "stock 01A6F6"
THINGS = {"iron": "stock 05ACE4", "sword": "stock 012EB7", "room key": "SIStrongroomKey", "street key": "SIBranchKey"}
FIRST_RELEASE = session.PRIVATE.parent / "releases" / "town-1"  # Its package, kept outside the repository


@functools.lru_cache(maxsize=1)
def opening():
    """A new game, of which each test takes a copy."""
    return world().game


class Bank:
    """The whole mod and a visitor who helps himself. Beside them runs a small reference: what he should have in his
    purse, what is still missing from each box, and what the hold wants from him."""

    def __init__(self, hours=0, before=lambda bank: None, game=None):
        self.game = game or opening().save()
        before(self)
        self.game.settle()
        self.branch["Tag"], self.game.logs["skyrimindustry"] = "town", []  # Write a journal
        self.game.move(self.game.gold, 5000, None, self.player)
        self.game.play(hours)
        self.purse, self.loot, self.bounty = 5000, Counter(), 0
        self.moved = Counter()  # Coin that the town has to find in each box or, below zero, to miss there
        self.kept = 0  # Coin of fines that nobody in the town has a right to
        self.chest = None  # What he had with him when he went to jail, by the names of the things

    # What is there

    def place(self, name):
        return self.game.find(FRONT_DOOR if name == "FrontDoor" else f"REFR {PLACES[name]:06X}")

    def person(self, name):
        return self.game.find(f"ACHR {PEOPLE[name]:06X}")

    def item(self, name):
        return self.game.gold if name == "gold" else self.game.find(THINGS[name])

    def held(self, name, who=None):
        return (who or self.player).items.get(self.item(name), 0)

    @property
    def player(self):
        return self.game.player

    @property
    def quest(self):
        return self.game.find("SIBranchQuest")

    @property
    def branch(self):
        return self.game.instance(self.quest, "SIBranch")

    @property
    def watch(self):
        return self.game.instance(self.game.find("SIWatchQuest"), "SIWatch")

    @property
    def hold(self):
        return self.game.find(f"stock {law.HOLD}")

    @property
    def clock(self):
        return float(self.game.clocks["game"]) % 24

    def witnesses(self):
        """Everybody there who would tell the hold."""
        return [one.name for one in self.game.living if self.game.near(one) and one.watches and not one.dead
                and not one.disabled and one.base.crime is self.hold]

    # What the visitor does

    def until(self, clock):
        """He sleeps or waits, so the clock jumps there."""
        self.game.wait((Fraction(clock) - self.game.clocks["game"]) % 24)
        self.game.play(MOMENT)

    def go(self, name):
        there = self.place(name)
        self.player.arrive(self.game, there.cell, there.position)
        self.game.settle()

    def rob(self, box, item="gold", count=10**9, unseen=False):
        """He takes things out of a box and stays there until the watch has asked who saw it. It does so after a tenth
        of a second, or after one more if it is just looking. Returns how many there were."""
        self.go(box)
        there = self.place(box)
        count = min(count, self.held(item, there))
        for one in self.game.living:
            one.watches = not unseen
        if count:
            there.RemoveItem(self.game, self.item(item), count, False, self.player)
            value = count if item == "gold" else count * self.item(item).price
            if item == "gold":
                self.purse += count
                self.loot[box] += count
                self.moved[box] -= count
            seen = self.witnesses()
            self.game.play(Fraction(1, 120))
            if seen != self.witnesses():  # One is just coming or going, and only the game knows what he saw
                seen = sum(self.hold.bounty.values()) > self.bounty
            self.bounty += max(1, value // 2) if seen else 0
        return count

    def bring(self, box, count):
        """He puts coin into a box by hand."""
        count = min(count, self.purse)
        self.give(count, self.place(box))
        self.purse -= count
        self.moved[box] += count
        self.loot[box] = max(0, self.loot[box] - count)

    def give(self, count, to):
        """Coin goes out of his hand into a box or a pocket."""
        if count:
            self.player.RemoveItem(self.game, self.game.gold, count, False, to)

    def crime(self, bounty):
        """Something else that the hold minds."""
        self.hold.bounty[False] += bounty
        self.bounty += bounty

    def settled(self, fine=0):
        """The bounty is gone. What is still missing comes back out of the fine and, for the rest, out of the purse."""
        self.bounty = self.hold.bounty[False] = 0
        for box in law.BOXES:
            owing = min(self.loot.pop(box, 0), fine + self.purse)
            made = min(owing, fine)
            fine -= made
            self.purse -= owing - made
            self.moved[box] += owing
        self.kept += fine
        self.game.play(MOMENT)

    def pay(self):
        """A guard takes the fine. In Skyrim that coin is gone."""
        self.game.play(MOMENT)
        fine = self.bounty
        if 0 < fine <= self.purse:
            self.game.move(self.game.gold, fine, self.player, None)
            self.purse -= fine
            self.settled(fine)

    def pardon(self):
        """The bounty goes without a fine, as after a word from the Jarl's Thane."""
        self.game.play(MOMENT)
        if self.bounty:
            self.settled()

    def jail(self):
        self.game.play(MOMENT)
        if self.bounty:
            self.chest = {item.name: count for item, count in self.player.items.items()}
            for name, count in self.chest.items():
                self.game.move(self.game.find(name), count, self.player, None)

    def release(self, hours=0):
        """The time is served. The bounty is gone some moments before he has his things back."""
        self.hold.bounty[False] = 0
        self.game.play(hours)
        for name, count in self.chest.items():
            self.game.move(self.game.find(name), count, None, self.player)
        self.chest = None
        self.settled()

    def business(self, name, *amount):
        """Something at the counter or with the foreman."""
        done = max(0, self.game.call(self.quest, name, self.player, *amount))
        self.purse += done if name in ("Withdraw", "Entrust") else -done

    def load(self):
        """He goes on from a save made at this moment."""
        written, self.game = self.game.logs["skyrimindustry"], self.game.load()
        self.game.logs["skyrimindustry"] = written

    # What is wrong

    def coin(self):
        """All the coin that he, the guard and the town have."""
        self.game.call(self.quest, "Refresh")
        return self.held("gold") + self.held("gold", self.person("Skarde")) + sum(self.branch[key] for key in COIN)

    def faults(self):
        """Coin and bounty that differ from the reference."""
        purse = self.held("gold") if self.chest is None else self.chest.get(self.game.gold.name, 0)
        rows = [("in his purse", purse, self.purse), ("bounty", sum(self.hold.bounty.values()), self.bounty)]
        rows += [(f"missing from {box}", self.watch["lost"][slot], self.loot[box])
                 for slot, box in enumerate(law.BOXES)]
        return [f"{title}: {there} and not {expected}" for title, there, expected in rows if there != expected]

    def hours(self):
        """Doors and people that do not fit the hour. The visitor was away when the bank opened or closed last."""
        found, closed = [], not 7.9 <= self.clock < 20.2
        for name in ("HouseDoor", "FrontDoor"):
            if self.place(name).locked != closed:
                found.append(f"{name} is {'open' if closed else 'locked'} at {self.clock:.2f}")
        if self.place("HouseDoor").cell.public == closed:
            found.append(f"a guest is {'welcome' if closed else 'a trespasser'} at {self.clock:.2f}")
        guard, deputy, clerk = map(self.person, ("Skarde", "Deputy", "Solveig"))
        stands = not deputy.dead and not deputy.disabled and self.held("room key", deputy) == 1
        if stands != guard.dead:
            found.append(f"guard {'dead' if guard.dead else 'alive'}, deputy {'there' if stands else 'not there'}")
        if not closed and not clerk.dead and self.held("room key", clerk) != 1:
            found.append(f"the clerk has {self.held('room key', clerk)} keys")
        return found

    def books(self):
        """What the town says in the end: every difference to branch.py, and coin that nobody has moved."""
        self.game.call(self.quest, "Refresh")
        self.game.audit()
        log = journal.rows("\n".join(self.game.logs["skyrimindustry"]))
        found = journal.replay(log).get("town", ["no journal"])
        for box, what in (("VaultBox", "vault"), ("MineBox", "mine")):
            noticed = sum(int(entry[3]) for entry in log if entry[2] == what)
            if noticed != self.moved[box]:
                found.append(f"{box}: the town noticed {noticed} and not {self.moved[box]}")
        return found


@unittest.skipUnless(creation_kit(), "needs the installed game and its Creation Kit")
class DoorTests(unittest.TestCase):
    """Who can come and go, and who stands there."""

    def test_locks_and_the_keys_to_them(self):
        rows = {row.id: row for row in esp.load(finished()[NAME]).records}
        for door, key, keepers in (("HouseDoor", 0x01000D01, {"SIClerk", "SIKetil"}),
                                   ("Gate", 0x01000D02, {"SIClerk", "SISkarde", "SIWatchman"})):
            lock = rows[0x01000000 | PLACES[door]]
            self.assertEqual((*struct.unpack("<B3xI12x", lock.first(b"XLOC")), lock.number(b"XOWN")),
                             (50, key, 0x01000801))
            self.assertEqual({row.name for row in rows.values() if row.kind == b"NPC_"
                              and (b"CNTO", numbers("Ii", key, 1)) in row.fields}, keepers)

    def test_nobody_stands_before_a_locked_door(self):
        """The strongbox was emptied on the eve, so the foreman comes to the counter. All others live their days."""
        for unseen in (1, math.inf):  # People walk while nobody looks, or are at the goal at once
            bank = Bank(11)
            bank.rob("VaultBox", unseen=True)
            bank.game.unseen = unseen
            bank.game.leave()  # Far away, where he sees nobody
            bank.game.play(12)
            door, street = bank.place("HouseDoor"), bank.place("FrontDoor")
            people = {name: bank.person(name) for name in PEOPLE if name != "Deputy"}
            changes, inside = [], []
            for _ in range(2 * 24 * 60):
                before = door.locked
                bank.game.play(Fraction(1, 60))
                changes += [bank.clock] if door.locked != before else []
                self.assertEqual((street.locked, door.cell.public), (door.locked, not door.locked))
                inside.append({name for name, one in people.items() if one.cell is door.cell})
                for name, one in people.items():
                    goal = one.current.goal(one)
                    if door.locked and goal and (goal[0] is door.cell) != (name in inside[-1]):
                        self.assertTrue(bank.held("street key", one), f"{name} at {bank.clock:.2f}")
            self.assertEqual(len(changes), 4)
            for clock, planned in zip(changes, (7.9, 20.2, 7.9, 20.2)):
                self.assertAlmostEqual(clock, planned, delta=0.06)
            for day in (inside[:24 * 60], inside[24 * 60:]):  # Each from seven to seven
                self.assertEqual(day[2 * 60], {"Solveig", "Skarde", "Sigga", "Brokk"})
                self.assertIn("Ketil", day[12 * 60])
                self.assertEqual(day[14 * 60], {"Solveig", "Skarde"})

    def test_a_visit_leaves_the_doors_as_the_hour_wants_them(self):
        for hours, closed in ((2, False), (14, True)):
            bank = Bank(hours)
            door, gate = bank.place("HouseDoor"), bank.place("Gate")
            for _ in range(2):  # The next visitor finds the same
                door.Lock(bank.game, False)  # At night with a pick or a stolen key
                bank.go("HouseDoor")
                gate.locked, gate.opened = False, True
                bank.go("FrontDoor")
                self.assertEqual((door.locked, gate.locked, gate.opened), (closed, True, False))

    def test_doors_keep_their_hours_after_any_wait(self):
        """Also in a very old save, whose clock of 32 bits is off by up to half a minute."""
        dice = random.Random(3)
        for day in (0, 8000):
            bank = Bank(game=world(day=day).game)
            for hours in (0, 12.4, 0.1, 11.6, *(dice.uniform(0, 40) for _ in range(40))):
                bank.game.wait(hours)
                bank.game.play(Fraction(1, 10))
                self.assertEqual(bank.hours(), [], day)

    def test_the_last_word_belongs_to_the_later_hour(self):
        """He leaves a moment before the bank opens or closes, and the call of the new hour is faster than that of his
        visit. The older one must not undo what the newer one has done, or the door would be wrong for half a day."""
        for clock in (7.85, 20.15):
            start = Bank(3)
            start.game.leave()
            start.until(Fraction(clock) - MOMENT)
            for point in range(1, 100):
                bank, faster = Bank(game=start.game.save()), []

                def overtake(game):
                    faster.append(True)
                    game.jump(Fraction(1, 10))
                    game.finish(game.start(game.find("SIWatchQuest"), "Round", True))

                thread = bank.game.start(bank.game.find("SIWatchQuest"), "Round", False)
                thread.interrupts[point] = overtake
                bank.game.finish(thread)
                bank.game.play(Fraction(1, 10))
                self.assertEqual(bank.hours(), [], point)
                if not faster:  # It was over before that moment
                    break
            self.assertGreater(point, 12)

    def test_a_dead_guard_is_replaced_at_the_next_change(self):
        bank = Bank(3)
        guard, deputy = bank.person("Skarde"), bank.person("Deputy")

        def returns():
            """He leaves the bank and comes back a moment later."""
            bank.go("FrontDoor")
            bank.game.play(MOMENT)
            bank.go("VaultBox")

        bank.go("VaultBox")
        guard.Kill(bank.game, bank.player)
        returns()
        self.assertEqual((guard.disabled, deputy.disabled), (False, True))  # Nobody stands there until the evening
        bank.until(21)
        self.assertTrue(deputy.disabled)  # Nor does somebody appear before his eyes
        for change in (8.5, 21, 8.5):
            returns()
            self.assertEqual((deputy.dead, deputy.disabled, bank.held("room key", deputy)), (False, False, 1))
            bank.game.rob(deputy, bank.item("room key"))
            deputy.Kill(bank.game, bank.player)
            returns()
            self.assertEqual((deputy.dead, deputy.disabled), (True, False))  # He too lies there until the next change
            bank.game.leave()
            bank.until(change)
        self.assertEqual((guard.dead, guard.disabled), (True, True))  # Whoever has a name stays dead, and is buried
        self.assertEqual(bank.hours(), [])

    def test_the_clerk_has_her_key_again_in_the_morning(self):
        bank = Bank(3)
        clerk, key = bank.person("Solveig"), bank.item("room key")
        bank.go("VaultBox")
        self.assertEqual(bank.game.rob(clerk, key), 1)
        bank.game.leave()
        for clock, keys in ((12, 0), (21, 0), (8, 1), (21, 1)):
            bank.until(clock)
            self.assertEqual(bank.held("room key", clerk), keys, clock)
        bank.game.rob(clerk, key)
        clerk.Kill(bank.game, bank.player)
        bank.until(9)
        self.assertEqual(bank.held("room key", clerk), 0)  # Nobody puts one on her body

    def test_gate_and_sign_of_the_first_release_go(self):
        for there in (True, False):  # In an old save, and in a new game
            def before(bank):
                for name in ("OldGate", "OldSign"):
                    bank.place(name).disabled = not there

            bank = Bank(before=before)
            self.assertEqual([bank.place(name).disabled for name in ("OldGate", "OldSign", "Gate")],
                             [True, True, False])

    @unittest.skipUnless(FIRST_RELEASE.is_dir(), "needs the package of the first release")
    def test_a_save_of_the_first_release_gets_the_law(self):
        """Its gate and its sign go, its doors keep hours, and what was free until now is a theft."""
        old = takeover.world_of(*takeover.release(FIRST_RELEASE, heavy=False), clamp=True)
        old.game.play(38)
        bank = Bank(game=takeover.take_over(old, old.game, world()).load())
        self.assertFalse(old.game.find("REFR 000906").disabled)
        self.assertEqual([bank.place(name).disabled for name in ("OldGate", "OldSign", "Gate")], [True, True, False])
        gate = bank.place("Gate")
        self.assertEqual((gate.locked, gate.opened), (True, False))
        for clock in (22.5, 9, 21):
            bank.until(clock)
            self.assertEqual(bank.hours(), [])
        bank.rob("VaultBox")
        bank.pay()
        self.assertEqual((bank.held("gold"), bank.kept, bank.faults()), (5000, 0, []))

    @unittest.skipUnless(FIRST_RELEASE.is_dir(), "needs the package of the first release")
    def test_nobody_is_locked_in_by_a_gate_that_has_moved(self):
        """He had picked the one of the first release, and saved in its strongroom. That is an empty room now."""
        old = takeover.world_of(*takeover.release(FIRST_RELEASE, heavy=False), clamp=True)
        old.game.play(38)
        bank = Bank(game=old.game)
        bank.go("OldGate")
        bank = Bank(game=takeover.take_over(old, old.game, world()).load())
        gate = bank.place("Gate")
        self.assertIs(bank.player.cell, bank.place("FrontDoor").cell)
        self.assertEqual((gate.locked, gate.opened), (True, False))


@unittest.skipUnless(creation_kit(), "needs the installed game and its Creation Kit")
class TheftTests(unittest.TestCase):
    """What a theft costs, and what comes back. How much lies in a box is the business of the town."""

    def test_every_box_costs_half_of_what_was_in_it_if_somebody_sees_it(self):
        for box, item, hours in (("VaultBox", "gold", 3), ("MineBox", "gold", 30), ("ForgeBox", "iron", 6),
                                 ("ForgeBox", "sword", 6), ("PitBox", "iron", 3)):
            for unseen in (True, False):
                with self.subTest(box, item=item, unseen=unseen):
                    bank = Bank(hours)
                    self.assertGreater(bank.rob(box, item, unseen=unseen), 1)
                    self.assertEqual(bank.bounty > 0, not unseen)
                    self.assertEqual(bank.faults(), [])
                    self.assertEqual(bank.game.notices, [] if unseen else [  # The game itself has told of one
                        f"{bank.bounty - 1} bounty added to Whiterun"])

    def test_the_strongbox_opens_only_for_somebody_in_the_strongroom(self):
        """The crosshair of the running game went through the bars. Tried from every place on the floor around it,
        standing or crouching, in a jump, and from the top of the cage, whether the gate is shut or open."""
        bank = Bank(3)
        box, gate, helper = bank.place("VaultBox"), bank.place("Gate"), bank.person("Hallbera")
        home = {row["name"]: row["at"] for row in assembly.plan("house.json")["inside"]}
        west, east, south = home["CageWest"][0], home["CageEast"][0], home["CageFront"][1]
        around = [(x, y, floor(x, y)) for x in range(-560, 180, 20) for y in range(300, 640, 20)
                  if floor(x, y) is not None]
        tried = Counter()
        for opened in (False, True):
            gate.opened, gate.locked = opened, not opened
            for x, y, ground in around:
                for up in (0, 40, 80, 260):
                    inside = west < x < east and y > south and up < 260
                    bank.player.arrive(bank.game, box.cell, (x, y, ground + up))
                    told = len(bank.game.notices)
                    box.Activate(bank.game, bank.player)
                    bank.game.settle()
                    self.assertEqual((bank.game.in_menu(), len(bank.game.notices) - told), (inside, not inside),
                                     (x, y, up, opened))
                    bank.game.menu_until = bank.game.clocks["real"]  # He closes the window
                    tried[inside] += 1
        self.assertGreater(min(tried.values()), 100)
        bank.game.notices.clear()
        helper.arrive(bank.game, box.cell, (-192, 420, 68))
        box.Activate(bank.game, helper)
        bank.game.settle()
        self.assertEqual(bank.game.notices, [])  # The words are for the player only

    def test_owners_take_what_is_theirs(self):
        bank = Bank(3)
        bank.go("VaultBox")
        bank.player.AddToFaction(bank.game, bank.game.find("SIBankers"))
        bank.game.move(bank.game.gold, 100, bank.place("VaultBox"), bank.player)
        bank.game.play(MOMENT)
        self.assertEqual((bank.hold.GetCrimeGold(bank.game), sum(bank.watch["lost"])), (0, 0))

    def test_a_follower_steals_for_the_player(self):
        bank = Bank(3)
        helper = bank.person("Hallbera")
        bank.go("VaultBox")
        for follows in (False, True):
            helper.follower = follows
            bank.game.move(bank.game.gold, 100, bank.place("VaultBox"), helper)
            bank.game.play(MOMENT)
            self.assertEqual(bank.hold.GetCrimeGold(bank.game), 50 * follows)

    def test_all_coin_comes_back_and_nothing_else(self):
        """The guards look for stolen things themselves. Whatever else he has, he may have made or improved it."""
        def jail(bank):
            bank.jail()
            bank.game.wait(24 * 4)
            bank.release(Fraction(1, 200))

        for title, end in (("fine", Bank.pay), ("jail", jail), ("pardon", Bank.pardon)):
            for visited in (False, True):
                with self.subTest(title, visited=visited):
                    bank = Bank(11)
                    if visited:  # Then an old family has just fetched some of it
                        bank.game.call(bank.game.find("SIStoryQuest"), "Welcome")
                        self.assertEqual(bank.held("gold", bank.place("VaultBox")), 1120)
                    bank.rob("ForgeBox", "sword", 2)
                    loot = bank.rob("VaultBox")
                    things = {**bank.player.items, bank.game.gold: 5000}
                    bank.game.call(bank.quest, "Refresh")
                    self.assertEqual(bank.game.read(bank.quest, "MissingCoin"), loot)
                    end(bank)
                    self.assertEqual((bank.player.items, bank.kept), (things, 0))
                    self.assertEqual(bank.faults() + bank.books(), [])
                    self.assertEqual(bank.game.read(bank.quest, "MissingCoin"), 0)

    def test_whoever_has_spent_it_gives_back_what_he_has(self):
        for left in (0, 100, 900):
            bank = Bank(11)
            loot = bank.rob("VaultBox")
            bank.game.move(bank.game.gold, bank.purse - left, bank.player, None)
            bank.purse = left
            bank.pay() if left >= bank.bounty else bank.pardon()
            self.assertEqual((bank.held("gold"), bank.moved["VaultBox"]), (0, left - loot))
            self.assertEqual(bank.faults() + bank.books(), [])

    # What can happen at any moment between the guard's word and the last coin in its box

    MEANWHILE = {
        "he takes more": lambda bank: bank.game.rob(bank.place("VaultBox"), count=30),
        "he brings some": lambda bank: bank.give(100, bank.place("VaultBox")),
        "he gives all away": lambda bank: bank.give(bank.held("gold"), bank.person("Skarde")),
        "the watch looks again": lambda bank: bank.game.start(bank.game.find("SIWatchQuest"), "OnUpdate"),
        "the town counts": lambda bank: bank.game.start(bank.quest, "Refresh"),
        "a save is loaded": lambda bank: bank.game.load()}

    def test_no_coin_is_made_or_lost_whatever_happens_while_it_comes_back(self):
        start = Bank(30)
        self.assertTrue(start.rob("VaultBox") and start.rob("MineBox"))
        start.game.play(MOMENT)
        fine, before = start.bounty, copy.deepcopy(start).coin()
        for title, act in self.MEANWHILE.items():
            for point in range(1, 100):
                bank, done = copy.deepcopy(start), []
                bank.game.move(bank.game.gold, fine, bank.player, None)
                bank.hold.bounty[False] = 0
                thread = bank.game.start(bank.game.find("SIWatchQuest"), "OnUpdate")
                thread.interrupts[point] = lambda game: done.append(act(bank))
                bank.game.finish(thread)
                if not done:
                    break
                bank.game = done[0] if title == "a save is loaded" else bank.game
                bank.game.play(MOMENT)
                self.assertEqual(bank.coin(), before, f"{title}, moment {point}")
                self.assertGreaterEqual(min(bank.watch["lost"]), 0)
            self.assertGreater(point, 12)


# What a robber may do next: how often, and what it is

BOXES, GOODS = ("VaultBox", "MineBox"), (("ForgeBox", "iron"), ("ForgeBox", "sword"), ("PitBox", "iron"))
FREE = {
    "takes coin": (6, lambda bank, dice: bank.rob(
        dice.choice(BOXES), count=dice.choice((1, 40, 600, 10**9)), unseen=dice.random() < .4)),
    "takes goods": (2, lambda bank, dice: bank.rob(*dice.choice(GOODS), dice.randint(1, 9), dice.random() < .4)),
    "puts coin back": (2, lambda bank, dice: bank.bring(dice.choice(BOXES), dice.choice((10, 300)))),
    "does something else": (2, lambda bank, dice: bank.crime(dice.choice((5, 40)))),
    "pays": (2, lambda bank, dice: bank.pay()),
    "is pardoned": (1, lambda bank, dice: bank.pardon()),
    "goes to jail": (2, lambda bank, dice: bank.jail()),
    "deposits": (1, lambda bank, dice: bank.business("Deposit", dice.choice((5, 100, 700)))),
    "withdraws": (1, lambda bank, dice: bank.business("Withdraw", dice.choice((5, 100, 700)))),
    "carries wages": (1, lambda bank, dice: bank.business("Entrust")),
    "brings wages": (1, lambda bank, dice: bank.business("HandOver", dice.choice((5, 300, 700)))),
    "steals a key": (1, lambda bank, dice: bank.game.rob(bank.person("Solveig"), bank.item("room key"))),
    "kills": (2, lambda bank, dice: bank.person(dice.choice(("Skarde", "Deputy", "Solveig"))).Kill(
        bank.game, bank.player)),
    "goes away": (1, lambda bank, dice: bank.go("FrontDoor")),
    "waits": (3, lambda bank, dice: bank.game.wait(dice.choice((1, 5, 12, 24, 60)))),
    "loads a save": (1, lambda bank, dice: bank.load())}
JAILED = {
    "is released": (2, lambda bank, dice: bank.release(Fraction(dice.randint(0, 9), 1000))),
    **{title: FREE[title] for title in ("waits", "loads a save")}}


def life(seed, before=lambda bank: None):
    """A robber who does whatever comes to his mind. Returns the first faults, and what he did before them."""
    dice, did = random.Random(seed), []
    bank = Bank(dice.randint(1, 12), before)  # What lies in a box before the town has opened becomes its own
    bank.game.chooser = random.Random(seed)  # Scripts take turns in any order,
    bank.game.pace = 0 if seed % 10 else Fraction(1, 60)  # and in some games every call takes a frame
    for _ in range(25):
        deeds = FREE if bank.chest is None else JAILED
        did += dice.choices(list(deeds), [often for often, _ in deeds.values()])
        deeds[did[-1]][1](bank, dice)
        bank.game.play(Fraction(dice.randint(1, 40), 1000))
        if bank.faults():
            return bank.faults(), did
    if bank.chest is not None:
        bank.release()
    bank.game.leave()
    bank.game.wait(13)
    bank.until(dice.choice((12, 23)))
    return bank.faults() + bank.hours() + bank.books(), did


@unittest.skipUnless(creation_kit(), "needs the installed game and its Creation Kit")
class RobberTests(unittest.TestCase):
    ALL = range(40)  # Each further one takes a third of a second. Before a release a hundred have to hold
    BROKEN = {  # What the watch has, what it would have instead, and a robber who notices
        "nobody waits until a prisoner has his things back": ("Utility.Wait(2.0)", "", 17),
        "a fine is never recognised": ("fine = count", "fine = 0", 0),
        "an old bounty counts for new loot": ("bounty = 0 ; Nobody", "; Nobody", 18),
        "coin put back by hand does not count": ("Most(0, lost[slot] - count)", "lost[slot]", 0),
        "the door stays open at night": ("BankDoor.Lock(!open)", "BankDoor.Lock(False)", 1),
        "nobody replaces the dead": ("person.Reset()", "", 26),
        "several calls at once each bring a key": (
            "Game.GetPlayer().GetParentCell() != Bank && due", "due && Game.GetPlayer().GetParentCell() != Bank", 0)}

    def test_robbers_neither_lose_nor_make_a_coin(self):
        done = set()
        for seed in self.ALL:
            faults, did = life(seed)
            self.assertEqual(faults, [], f"robber {seed}: {', '.join(did)}")
            done.update(did)
        self.assertEqual(done, FREE.keys() | JAILED.keys())

    def test_they_notice_a_broken_law(self):
        for title, (old, new, first) in self.BROKEN.items():
            with self.subTest(title), tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
                source = (SOURCES / "SIWatch.psc").read_text(encoding="ascii")
                self.assertEqual(source.count(old), 1)
                (Path(folder) / "SIWatch.psc").write_text(source.replace(old, new), encoding="ascii")
                scripts = {**rehearse.compiled(SCRIPTS),
                           **build_scripts(["SIWatch"], Path(folder) / "out", sources=folder)}
                self.assertTrue(any(life(seed, lambda bank: bank.game.upgrade(scripts.values()))[0]
                                    for seed in (*self.ALL[first:], *self.ALL[:first])))


if __name__ == "__main__":
    unittest.main()
