"""The bank with its boxes and books in the simulated game, for the tests of several modules. Needs the Creation Kit.

Town() is a town of figures, like those of the battery. Town(people=True) also has the pit and everybody whose pockets
SIBranch looks into: the four miners, the porter, the innkeeper and the merchant. They only stand there. What people
do all day is a matter for the tests of the crew.
"""

from collections import namedtuple
import copy
from fractions import Fraction
import unittest

from branch import ASGRIM, COIN, FLAVIAN, HALLBERA, OPENING, Branch
from integration import journal, rehearse
from integration.branch_plugin import build
from integration.fake_game import Container, FormList, ObjectReference, Weapon
from integration.fake_people import CARRIED, Actor, ActorBase
from tests.test_integration_branch_plugin import SITE, invented
from tests.test_integration_compile import creation_kit


SCRIPTS = ("SIBranch", "SIPlayer", "SITeller", "SINotice", "SIForgeBook", "SIShelf", "SIGate", "SISheet")
# What the numbers on each page mean, in their order
PAGES = {name: namedtuple(name, fields) for name, fields in {
    "SICounterText": "purse account days", "SIReportText": "day box lent owed own missing wages",
    "SILedgerText": "midnight takings wages loans paid_in paid_out difference next_midnight",
    "SIOrderBookText": "iron missing bid late reward rack price made_2 made_1",
    "SIOpeningText": "", "SIWorkingText": "", "SIAfterText": "", "SIVaultShortText": ""}.items()}
CREW = ("Brokk", "Asgrim", "Flavian", "Hallbera")
FOOD = ("Bread", "Apple", "Cabbage", "Cheese", "Potato")
# The balances that have another name in SIBranch than theirs without the underscores
RENAMED = {"signed": "signedFor", "meals": "rations"}


def setUpModule():
    if not creation_kit():
        raise unittest.SkipTest("needs the Creation Kit's compiler and script sources")
    rehearse.compiled(SCRIPTS)


def variable(balance):
    """What SIBranch calls a balance of branch.py."""
    first, *rest = balance.split("_")
    return RENAMED.get(balance) or first + "".join(word.title() for word in rest)


def world(people=False, site=SITE, **options):
    """The finished plugin and its scripts in a simulated game in which nothing has happened yet."""
    scripts = rehearse.compiled(SCRIPTS)
    made = rehearse.world(build(site, invented(site), scripts), scripts, **options)
    if people:
        _move_in(made.game)
    return made


def _move_in(game):
    """Bring in the people with what they carry, and show them to SIBranch before it looks for the first time."""
    body, crate = game.add(ActorBase("somebody")), game.add(Container("Crate"))
    food = [game.add(CARRIED[b"ALCH"](name)) for name in FOOD]
    tools = [game.add(Weapon(name)) for name in ("Pickaxe", "Hallbera's Pickaxe")]
    pit, store = (game.add(ObjectReference(name, crate)) for name in ("PitBox", "Store"))
    crew = [game.add(Actor(name, body), 0xC83 + i, "SkyrimIndustry.esp") for i, name in enumerate(CREW)]
    ketil, hulda, belethor = (game.add(Actor(name, body)) for name in ("Ketil", "Hulda", "Belethor"))
    game.living.clear()  # Nobody here does anything by himself
    for who, item, count in ((crew[ASGRIM], tools[0], 1), (crew[FLAVIAN], tools[0], 1), (crew[HALLBERA], tools[1], 1),
                             (hulda, game.gold, 7), (belethor, game.gold, 3), (store, game.gold, 700),
                             *((game.player, item, 100) for item in (*food, tools[0]))):
        who.AddItem(game, item, count)
    game.fill(game.find("SIBranchQuest"), "SIBranch", PitBox=pit, People=crew, Meals=game.add(FormList("food", food)),
              Tools=game.add(FormList("tools", tools)), Pickaxe=tools[0], HerPickaxe=tools[1], Porter=ketil,
              Innkeeper=hulda, Merchant=belethor, Store=store)


class Town:
    """The mod in a simulated game, with a player who carries coin, iron and swords."""

    site = SITE
    opening = None  # The branch that this town goes on from, if it has not opened in this game

    def __init__(self, hours=0, found=(), people=False, **options):
        """found is what lies in the boxes before the branch opens, as (box, item, count)."""
        self.game = world(people, **options).game
        self.branch["Tag"] = "town"  # Write a journal
        for item, count in (("gold", 5000), ("iron", 40), ("sword", 9)):
            self.player.AddItem(self.game, self.item(item), count)
        for box, item, count in found:
            self.place(box).AddItem(self.game, self.item(item), count)
        self.game.settle()
        self.before, self.past = self.totals(), []
        self.game.play(hours)

    @classmethod
    def found_in(cls, game, opening=None, site=SITE):
        """The town in a game that a test has made, for example out of an old save. No script has run in it yet.
        opening is the branch that goes on there, if it does not open now."""
        town = object.__new__(cls)
        town.game, town.opening, town.site = game, opening, site
        town.branch["Tag"], town.game.logs["skyrimindustry"] = "town", []
        town.before, town.past = town.totals(), []
        return town

    def copy(self, game=None):
        """Another town that goes on from here, or in a game loaded from a save of this one."""
        twin = object.__new__(Town)
        vars(twin).update(vars(self), game=game or self.game.save(), past=list(self.past))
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
        """A thing by a short name, by the name of a food or as "pickaxe" or "hers"."""
        return self.game.find({"gold": "Gold001", "iron": "stock 05ACE4", "sword": "stock 012EB7", "pickaxe": "Pickaxe",
                               "hers": "Hallbera's Pickaxe"}.get(name, name))

    def place(self, name):
        """A reference by its name in the site plan, or somebody who has moved in."""
        if name in self.game.names:
            return self.game.names[name]
        row = next(row for row in (*self.site["inside"], *self.site["outside"]) if row["name"] == name)
        return self.game.find(f"REFR {int(row['id'], 16):06X}")

    @property
    def people(self):
        return "Brokk" in self.game.names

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
        """The player moves things into a box or a pocket or, below zero, out of it, as far as there are any."""
        source, target = (self.player, self.place(box)) if count > 0 else (self.place(box), self.player)
        count = min(abs(count), self.held(name, source))
        if count:
            source.RemoveItem(self.game, self.item(name), count, True, target)
        return count

    def ask(self, name, *args):
        """What a function of SIBranch answers. The player is named as "me"."""
        return self.game.call(self.quest, name, *(self.player if arg == "me" else arg for arg in args))

    def jump(self, hours):
        """The clock moves on, as during a wait, before any script notices."""
        self.game.jump(Fraction(hours))

    def totals(self):
        """Coin, and iron with each sword as two ingots, in the player's hands and in the books."""
        row, swords = self.branch, self.held("sword")
        coin = self.held("gold") + sum(row[variable(name)] for name in COIN)
        iron = (self.held("iron") + row["mineIron"] + row["pack"] + row["forgeIron"] + row["picksOut"] - row["oreIn"]
                + 2 * (swords + row["forgeSword"] + row["buyerSword"] + row["swordsOut"]))
        if self.people:  # Coin and iron that somebody has beside what the books know of
            hulda, ketil = self.place("Hulda"), self.place("Ketil")
            coin += sum(self.held("gold", self.place(name)) for name in ("Belethor", "Store"))
            coin += self.held("gold", hulda) - row["till"]
            iron += self.held("iron", ketil) if row["porterDead"] else 0
        return coin, iron

    def reference(self):
        """The branch of branch.py after everything that the journal tells, and all that differed on the way."""
        branches, problems = journal.repeat(journal.rows("\n".join(self.journal())),
                                            self.opening and {"town": copy.deepcopy(self.opening)})
        model = branches.get("town") or Branch(people=False)  # Before anything was written down
        model.advance_to(max(model.hour, self.branch["hour"]))
        return model, problems.get("town", [])

    def faults(self):
        """Everything wrong with the town once all scripts have ended. Pockets are counted only when a full hour has
        passed, so give them one after the last theft."""
        game, row, found = self.game, self.branch, []
        game.clamp = False  # At rest no script may ask for more than there is
        game.call(self.quest, "Refresh")
        model, problems = self.reference()
        coin, iron = self.totals()
        if (coin - model.granted, iron) != self.before:  # What the Jarl's steward sends comes from nobody here
            found.append(f"coin and iron went from {self.before} to {coin - model.granted}, {iron}")
        rows = [("VaultBox", "gold", row["vault"], row["vaultLeft"]), ("MineBox", "gold", row["mine"], row["mineLeft"]),
                ("ForgeBox", "iron", row["forgeIron"], row["ironLeft"]),
                ("ForgeBox", "sword", row["forgeSword"], row["swordLeft"])]
        if row["livesHere"]:
            rows += self.pockets(model)
        for place, item, booked, left in rows:
            there = self.held(item, self.place(place))
            if not there == left == max(0, booked):
                found.append(f"{there} {item} in {place}, {booked} in the books, {left} last seen")
        if game.find("REFR 000832").items:
            found.append("something was left on the desk")
        if row["busy"] or game.read(self.quest, "Behind"):
            found.append("the branch is still at work")
        game.audit()
        return found + problems + self.differences(model)

    def pockets(self, model):
        """What people should have on them, in the manner of the boxes."""
        row = self.branch
        rows = [(name, "gold", coins, left) for name, coins, left in zip(CREW, model.purses(), row["pocketLeft"])]
        rows.append(("PitBox", "iron", row["mineIron"], row["pitLeft"]))
        if not row["porterDead"]:
            rows.append(("Ketil", "iron", row["pack"], row["packLeft"]))
        if row["Innkeeper"]:
            rows.append(("Hulda", "gold", row["tillLeft"] - row["till"] + model.inn, row["tillLeft"]))
        return rows

    def differences(self, model):
        """What the script and the reference disagree about at this moment, beside the pages of every evening."""
        row, pairs = self.branch, []
        for key in OPENING:
            pairs.append((key, row[variable(key)], getattr(model, key)))
        pairs += [("out", row["out"], model.out), ("fed", row["fed"], model.fed), ("inn", row["inn"], model.inn),
                  ("loaded", row["loaded"], model.loaded), ("load_gone", row["loadGone"], model.load_gone),
                  ("heard", row["heardFrom"], model.heard), ("porter_back", row["carriesFrom"], model.porter_back)]
        if row["livesHere"]:
            crew = [self.place(name) for name in CREW]
            food = sum(self.held(name, one) for one in crew if not one.dead for name in FOOD)
            tools = [self.held("pickaxe", one) + self.held("hers", one) for one in crew]
            pairs += [("dead", [one.dead for one in crew], model.dead), ("gift", row["gift"], model.gift),
                      ("food", food, model.meals), ("tools", tools[1:], model.tools[1:])]
            for i, name in enumerate(CREW):
                pairs += [(f"day of {name}", self.ask("DayOf", i), model.day_of(i) if row["hour"] >= 0 else 0),
                          (f"supper of {name}", self.ask("HasSupper", i), model.supper(i))]
        return [f"{key} is {ours!r} in the script, {theirs!r} in the reference" for key, ours, theirs in pairs
                if ours != theirs]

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
