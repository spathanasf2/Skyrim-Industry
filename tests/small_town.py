"""The bank with its boxes and books in the simulated game, for the tests of several modules. Needs the Creation Kit."""

from collections import namedtuple
from fractions import Fraction
import unittest

from integration import journal, live, rehearse
from integration.branch_plugin import SCRIPTS, build
from tests.test_integration_branch_plugin import SITE, invented, number
from tests.test_integration_compile import creation_kit


COIN = ("vault", "town", "mine", "crew", "forge", "buyer", "customer")
# What the numbers on each page mean, in their order
PAGES = {name: namedtuple(name, fields) for name, fields in {
    "SICounterText": "purse account days", "SIReportText": "day box lent owed own missing",
    "SILedgerText": "midnight takings wages loans paid_in paid_out difference next_midnight",
    "SIOrdersText": "iron missing bid late rack price ordered made_2 made_1", "SIOpeningText": "",
    "SIWorkingText": "day days account missing", "SIVaultShortText": "day short box",
    "SIAfterText": "day strike short lost captain late days missing"}.items()}


def setUpModule():
    if not creation_kit():
        raise unittest.SkipTest("needs the Creation Kit's compiler and script sources")
    rehearse.compiled(live.TESTS["battery"].scripts + SCRIPTS)


class Town:
    """The mod in a simulated game, with a player who carries coin, iron and swords."""

    def __init__(self, hours=0, found=(), **options):
        """found is what lies in the boxes before the branch opens, as (box, item, count)."""
        scripts = rehearse.compiled(SCRIPTS)
        self.game = rehearse.world(build(SITE, invented(), scripts), scripts, **options).game
        self.branch["Tag"] = "town"  # Write a journal
        for item, count in (("gold", 5000), ("iron", 40), ("sword", 9)):
            self.player.AddItem(self.game, self.item(item), count)
        for box, item, count in found:
            self.place(box).AddItem(self.game, self.item(item), count)
        self.game.settle()
        self.before, self.past = self.totals(), []
        self.game.play(hours)

    def copy(self, game=None):
        """Another town that goes on from here, or in a game loaded from a save of this one."""
        twin = object.__new__(Town)
        twin.game, twin.before, twin.past = game or self.game.save(), self.before, list(self.past)
        return twin

    def loaded(self):
        """The town after loading a save made at this moment. Its journal goes on without a gap."""
        twin = self.copy(self.game.load())
        twin.past = self.journal()
        twin.game.logs["skyrimindustry"] = []
        return twin

    def journal(self):
        rows = [*self.game.closed_logs, *self.game.logs.items()]
        return self.past + [line for name, lines in rows if name == "skyrimindustry" for line in lines]

    def item(self, name):
        return self.game.find({"gold": "Gold001", "iron": "stock 05ACE4", "sword": "stock 012EB7"}[name])

    def place(self, name):
        """A reference by its name in the site plan."""
        return self.game.find(f"REFR {number(name):06X}")

    @property
    def player(self):
        return self.game.player

    @property
    def quest(self):
        return self.game.find("SIBranchQuest")

    @property
    def branch(self):
        return self.game.instance(self.quest, "SIBranch")

    def held(self, name, box=None):
        return (box or self.player).items.get(self.item(name), 0)

    def carry(self, name, count, box):
        """The player moves things into a box or, below zero, out of it, as far as there are any."""
        source, target = (self.player, self.place(box)) if count > 0 else (self.place(box), self.player)
        count = min(abs(count), self.held(name, source))
        if count:
            source.RemoveItem(self.game, self.item(name), count, True, target)
        return count

    def jump(self, hours):
        """The clock moves on, as during a wait, before any script notices."""
        self.game.jump(Fraction(hours))

    def totals(self):
        """Coin, and iron with each sword as two ingots, in the player's hands and in the books."""
        row, swords = self.branch, self.held("sword")
        return (self.held("gold") + sum(row[name] for name in COIN),
                self.held("iron") + row["mineIron"] + row["forgeIron"] - row["oreIn"]
                + 2 * (swords + row["forgeSword"] + row["buyerSword"] + row["swordsOut"]))

    def faults(self):
        """Everything wrong with the town once all scripts have ended."""
        game, row, found = self.game, self.branch, []
        game.clamp = False  # At rest no script may ask for more than there is
        game.call(self.quest, "Refresh")
        if self.totals() != self.before:
            found.append(f"coin and iron went from {self.before} to {self.totals()}")
        for box, item, booked, left in (
                ("VaultBox", "gold", "vault", "vaultLeft"), ("MineBox", "gold", "mine", "mineLeft"),
                ("ForgeBox", "iron", "forgeIron", "ironLeft"), ("ForgeBox", "sword", "forgeSword", "swordLeft")):
            there = self.held(item, self.place(box))
            if not there == row[left] == max(0, row[booked]):
                found.append(f"{there} {item} in the box, {row[booked]} in the books, {row[left]} last seen")
        if game.find("REFR 000832").items:
            found.append("something was left on the desk")
        if row["busy"] or game.read(self.quest, "Behind"):
            found.append("the branch is still at work")
        game.audit()
        return found + journal.replay(journal.rows("\n".join(self.journal()))).get("town", ["no journal"])

    def use(self, name, *choices):
        """The player opens a book or a notice and presses these buttons. Returns [(text, its numbers)]
        of every page shown, then the lines in the corner of the screen."""
        game = self.game
        pages, notices = len(game.shown), len(game.notices)
        game.choices.extend(choices)
        for thread in game.activate(self.place(name)):
            game.finish(thread)
        if game.choices:
            raise AssertionError(f"{len(game.choices)} buttons were never pressed")
        shown = [(row.message.name, PAGES[row.message.name](*row.numbers)) for row in game.shown[pages:]]
        for page, numbers in shown:
            if page == "SILedgerText" and sum(numbers[:-1]) != numbers[-1]:
                raise AssertionError(f"yesterday's page does not add up: {numbers}")
        return shown, game.notices[notices:]
