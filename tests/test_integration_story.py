"""The letter, the errand and what people say, played with the finished mod.

Skyrim and its Creation Kit are needed for that. The words themselves are checked anywhere.
"""

import functools
import json
import random
import re
import unittest
from fractions import Fraction
from unittest.mock import MagicMock, patch

from branch import FAMILY, FEE
from integration import branch_plugin, journal, story, texts
from integration.compile import SOURCES
from integration.fake_forms import listed
from integration.fake_talk import speak_to
from tests.test_integration_compile import creation_kit
from tests.whole_mod import world


PLAN = json.loads(branch_plugin.SITE.with_name("talk.json").read_text(encoding="utf-8"))
TALK = PLAN["quests"][0]
PLACES = {row["name"]: row["alias"] for row in TALK["speakers"]}
EVE, NOON = 19.5, 11.6  # Before the first midnight, and before the porter reaches the smithy

# What stands on a page for each name in texts.NUMBERS, in the reference branch.py. b is the branch there, and v the
# visitor, who knows what is missing from the boxes. The books of every evening compare that with the reference
FIGURES = {
    "purse": lambda b, v: v.held("Gold"), "PlayerAccount": lambda b, v: b.player_claim,
    "DaysToPayroll": lambda b, v: 1 if v.books["hour"] < 0 else max(b.due_day - v.day, int(b.hour % 24 >= 8)),
    "DayNumber": lambda b, v: v.day, "VaultCoin": lambda b, v: max(0, b.vault), "OwnMoney": lambda b, v: b.equity,
    "Loans": lambda b, v: b.loan + max(0, -b.player_claim),
    "Claims": lambda b, v: b.mine_claim + b.customer_claim + max(0, b.player_claim),
    "Owing": lambda b, v: max(0, -b.player_claim), "TakenHome": lambda b, v: b.customer,
    "WagesLacking": lambda b, v: b.lacking, "WagesOnTheRoad": lambda b, v: b.wages_sent,
    "OwedWages": lambda b, v: b.owed, "Pouched": lambda b, v: max(0, b.pouch), "DaysLost": lambda b, v: b.strike_lost,
    "IronStock": lambda b, v: max(0, b.forge_iron), "SwordStock": lambda b, v: max(0, b.forge_sword),
    "Overdue": lambda b, v: b.backlog, "MissingLoad": lambda b, v: b.load_gone,
    "MissingCoin": lambda b, v: v.books["missing"], "MissingTakings": lambda b, v: v.books["takingsGone"],
    "MissingPit": lambda b, v: v.books["pitGone"], "MissingGoods": lambda b, v: v.books["goodsGone"]}

# What pages claim, by their names without SI and Text. It has to be so in the reference. i is the place of a miner
CLAIMS = {
    "nobody digs": (lambda b, v, i: b.out, "ForemanStrike ForemanPicked TrailMiner Sold Robbed PorterEmpty"),
    "somebody digs": (lambda b, v, i: not b.out, "ForemanWaits ForemanLate ForemanBack TrailMinerBack RobbedBack "
                                                 "TrailSmithBack TrailRack TrailCrate Asgrim Flavian Hallbera Porter"),
    "they stood idle": (lambda b, v, i: v.books["undug"] > 0,
                        "ForemanBack TrailMinerBack RobbedBack TrailSmithBack Gift"),
    "wages are late": (lambda b, v, i: b.notice, "ForemanLate ForemanStrike ForemanLost TrailMiner Sold"),
    "wages are paid": (lambda b, v, i: not b.notice, "ForemanWaits ForemanPicked ForemanBack Robbed TrailMinerBack"),
    "she has no pickaxe": (lambda b, v, i: b.tools[3] == 0, "Sold"),
    "he is in Riverwood": (lambda b, v, i: not b.present(i), "Left"),
    "he is here": (lambda b, v, i: b.present(i), "TrailMiner Sold Robbed TrailMinerBack RobbedBack"),
    "the player owes": (lambda b, v, i: b.player_claim < 0, "ClerkOwed ForemanLost"),
    "Brokk signs": (lambda b, v, i: not v.person("Brokk").dead, "ClerkOffer ClerkRoad ClerkDone ClerkLow"),
    "Brokk is dead": (lambda b, v, i: v.person("Brokk").dead, "ClerkAlone"),
    "Brokk has it all": (lambda b, v, i: b.lacking == 0, "ClerkDone ForemanFull"),
    "the box holds the wages": (lambda b, v, i: b.vault >= b.lacking > 0, "ClerkOffer"),
    "the box is short": (lambda b, v, i: b.vault < b.lacking or b.notice, "ClerkLow"),
    "swords are late": (lambda b, v, i: b.backlog > 0, "TrailCaptain"),
    "no sword is late": (lambda b, v, i: b.backlog == 0, "QuietCaptain"),
    "swords are dear": (lambda b, v, i: b.sword_at >= 115, "TrailSmith TrailSmithBack TrailRack TrailCrate"),
    "they cost twice as much": (lambda b, v, i: b.sword_at >= 200, "GuardAgain"),
    "they are not dear": (lambda b, v, i: b.sword_at < 115, "QuietSmith"),
    "the rack is short, the iron is not": (lambda b, v, i: b.forge_sword < 10 and b.forge_iron >= 20, "TrailRack"),
    "the crew does not come": (lambda b, v, i: b.notice or b.out, "TrailInn"),
    "a pickaxe is for sale": (lambda b, v, i: v.held("Tools", "Merchant") > 0, "TrailShop"),
    "no pickaxe is for sale": (lambda b, v, i: v.held("Tools", "Merchant") == 0, "QuietShop"),
    "coin is missing": (lambda b, v, i: v.books["missing"] > 0, "ClerkGone"),
    "the cash box was robbed": (lambda b, v, i: v.books["takingsGone"] > 0, "ForemanBox"),
    "the pit was robbed": (lambda b, v, i: v.books["pitGone"] > 0, "ForemanPit"),
    "the crate was robbed": (lambda b, v, i: v.books["goodsGone"] > 0, "TrailCrate"),
    "the porter was robbed": (lambda b, v, i: b.load_gone > 0, "PorterRobbed"),
    "a family took coin home": (lambda b, v, i: b.customer > 0, "ClerkLittle")}


def answers():
    """Every answer in talk.json."""
    return [row for quest in PLAN["quests"] for owner in (quest, *quest.get("branches", ())) for topic in
            owner.get("topics", ()) for row in topic["answers"]]


def is_question(sentence):
    """Whether it only asks. The other sentences give, take or carry something."""
    return sentence.endswith(("?", "...")) or sentence in (
        "Nobody is digging up there.", "I hear you were without pay for a while.", "I still have the miners' wages.",
        "Brokk has his wages.", "You wrote that you pay whoever carries.")


class Visitor:
    """The player in the finished mod. He goes to people, asks, gives and takes, and waits where nobody is.

    Every page that he gets to see has to be true in the reference and to show its figures.
    """

    def __init__(self, game, past=()):
        self.game, self.past = game, list(past)  # past is the journal from before the last save
        self.pages, self.given = set(), set()  # The pages and the answers that he has got
        self.repeated = None, None, None  # The last answer of reference(), with what it was made of

    def copy(self, game=None):
        twin = Visitor(game or self.game.save(), self.past)
        twin.pages, twin.given = self.pages, self.given  # Whatever a copy sees counts for all
        return twin

    def loaded(self):
        """The same visitor after a new start of the program. Its clock begins at nought."""
        twin = self.copy(self.game.load())
        twin.past, twin.game.logs["skyrimindustry"] = self.journal(), []  # No line is lost before a script opens it
        return twin

    @property
    def books(self):
        return self.game.instance(self.game.find("SIBranchQuest"), "SIBranch")

    @property
    def figures(self):
        return self.game.instance(self.game.find("SITalk"), "SITalk")

    @property
    def story(self):
        return self.game.instance(self.game.find("SIStoryQuest"), "SIStory")

    @property
    def goals(self):
        return self.game.find("SIStoryQuest").goals

    @property
    def day(self):
        return self.books["hour"] // 24 + 1

    def person(self, name):
        return self.game.find("SITalk").aliases[PLACES[name]].reference

    def held(self, thing, owner=None):
        """How much of a thing the player or somebody else has. SIBranch has a property for every thing and box."""
        return sum(self.owner(owner).items.get(kind, 0) for kind in listed(self.books[thing]))

    def owner(self, name):
        return self.game.player if name is None else self.person(name) if name in PLACES else self.books[name]

    def take(self, thing, owner, count=None):
        """Out of a box or a pocket. Returns how much there was."""
        return self.game.rob(self.owner(owner), self.books[thing], count)

    def get(self, thing, count, owner=None):
        """Something that a test needs, from nowhere."""
        self.game.move(self.books[thing], count, None, self.owner(owner))

    def lose(self, thing, count=None):
        """The player spends or leaves something where it is no matter of the town."""
        self.game.move(self.books[thing], count or self.held(thing), self.game.player, None)

    def until(self, day, hour):
        """Go away from everybody and sleep until this moment. The clock jumps, but the player needs a few seconds."""
        self.game.leave()
        self.game.play(Fraction(1, 36))
        self.game.wait(Fraction(24 * day + hour).limit_denominator(1000) - self.game.clocks["game"])

    def go(self, name):
        """Stand before somebody for a few seconds. Whoever walks through a door meanwhile is followed."""
        person = self.person(name)
        for _ in range(3):
            self.game.player.arrive(self.game, person.cell, tuple(at + 60 for at in person.position))
            self.game.play(Fraction(1, 40))
            if self.game.near(person):
                break
        return person

    def speak(self, name):
        talk = speak_to(self.game, self.go(name))
        self.given.update(answer.id % 2**24 for answer in talk.said if answer)  # A greeting of our own
        return talk

    def say(self, talk, sentence, *presses):
        """Say something that is on offer and hear it out. Returns the pages that open and the lines in the corner."""
        game, pages, notices = self.game, len(self.game.shown), len(self.game.notices)
        game.choices.extend(presses or {"I'd like to see my account.": [7], "How is the bank doing?": [1],
                                        "You look hungry. Take something to eat.": [{}]}.get(sentence, [0] * 4))
        talk.pick(sentence)
        self.given.add(talk.said[-1].id % 2**24)
        game.settle()  # What the answer does begins at once
        talk.listen()
        game.choices.clear()
        shown = game.shown[pages:]
        for page in shown if not presses else ():  # Buttons can have changed what the first pages showed
            self.verify(page, talk.person)
        return [page.message.name for page in shown] + game.notices[notices:]

    def ask(self, name, *sentences):
        """What somebody says to the first of these sentences that is on offer. Without any, to all his questions."""
        talk, said = self.speak(name), []
        for sentence in sentences or [row for row in talk.offers if is_question(row)]:
            if sentence in talk.offers:
                said += self.say(talk, sentence)
                if sentences:
                    break
        talk.leave()
        return said

    def read_letter(self):
        """The courier finds the player outdoors, and he reads what he gets."""
        self.story["Courier"].GiveItemsToPlayer(self.game)
        self.game.tell(self.game.find("SILetter in hand"), "OnRead")
        self.game.settle()

    def ask_everybody(self):
        """All that anybody would say now. Whatever gives, takes or carries something is tried in a copy."""
        for name in PLACES:
            if self.person(name).dead:
                continue
            self.ask(name)
            for sentence in [row for row in self.offers(name) if not is_question(row)]:
                twin = self.copy()
                talk = twin.speak(name)
                twin.say(talk, sentence)
                for amount in talk.offers if talk.said[-1].then else ():
                    other = twin.copy()
                    other.say(other.game.talk, amount)

    def offers(self, name):
        """What the player can say to somebody now."""
        talk = self.speak(name)
        found = list(talk.offers)
        talk.leave()
        return found

    def words(self, name):
        """All that somebody's pages say when he is asked everything."""
        before = len(self.game.shown)
        self.ask(name)
        return "\n".join(page.text for page in self.game.shown[before:])

    def journal(self):
        return self.past + self.game.logs["skyrimindustry"]

    def reference(self):
        """The town in branch.py after everything that has happened, and all differences to it so far."""
        lines, hour = self.journal(), max(0, self.books["hour"])
        if self.repeated[0] != (len(lines), hour):  # The same for every page of a conversation
            branches, problems = journal.repeat(journal.rows("\n".join(lines)))
            branches["town"].advance_to(hour)
            self.repeated = (len(lines), hour), branches["town"], problems["town"]
        return self.repeated[1:]

    def verify(self, page, speaker):
        """Refuse a page that shows another figure than the reference, or claims what is not so there."""
        name, (branch, _) = page.message.name, self.reference()
        self.pages.add(name)
        wanted = [FIGURES[figure](branch, self) for figure in texts.NUMBERS.get(name, "").split()]
        if [*page.numbers] != wanted:
            raise AssertionError(f"day {self.day}: {name} shows {page.numbers}, the reference has {wanted}")
        miner = next((i for i, person in enumerate(self.books["People"]) if person is speaker), 0)
        for claim, (holds, pages) in CLAIMS.items():
            if name[2:-4] in pages.split() and not holds(branch, self, miner):
                raise AssertionError(f"day {self.day}: {name} of {speaker} claims that {claim}")


@functools.lru_cache(maxsize=None)
def mod():
    """A visitor at half past seven on the evening before the town opens. Everybody else copies this one."""
    game = world().game
    visitor = Visitor(game)
    visitor.books["Tag"] = "town"  # Write a journal
    visitor.get("Gold", 5000)
    visitor.get("Gold", 40, "Merchant")
    game.settle()
    visitor.until(0, EVE)
    return visitor


# What somebody does to the town. Each function is called on the first evening, which is day 0, and each day after noon.
# CAUSES has the number of days on which a sword is dear then, and the pages that say what has really happened

def strongbox(v, day):
    if not day:
        v.take("Gold", "VaultBox")


def wages(v, day):
    if not day:
        v.ask("Solveig", "I'll carry the wages to Brokk.")


def nothing(v, day):
    """One of the old families fetches 250 at his visit. Eight days later the other one hears of it."""


def cash_box(v, day):
    if 1 <= day <= 6:
        v.until(day, 14)
        v.take("Gold", "MineBox")


def pit(v, day):
    if 1 <= day <= 4:
        v.until(day + 1, 9)
        v.take("Iron", "PitBox")


def porter(v, day):
    if 1 <= day <= 5:
        v.take("Iron", "Ketil")


def pockets(v, day):
    if day == 1:
        for name in ("Asgrim", "Flavian", "Hallbera"):
            v.take("Gold", name)


def crate(v, day):
    if not day:
        v.take("Iron", "ForgeBox")
        v.take("Sword", "ForgeBox")


def rack(v, day):
    if not day:
        for _ in range(10):
            v.game.call(v.game.find("SIBranchQuest"), "BuySword", v.game.player)


CAUSES = {strongbox: (46, "ClerkGone"), wages: (14, "ClerkOwed"), nothing: (18, "ClerkLittle"),
          cash_box: (36, "ForemanBox"), pit: (27, "ForemanPit"), porter: (31, "PorterRobbed"),
          pockets: (18, "ForemanPicked Robbed RobbedBack"), crate: (23, "TrailCrate")}


class TextTests(unittest.TestCase):
    """The words as they are written. Whatever is wrong with them, the game would show without a complaint."""

    def test_every_page_and_the_letter_fit(self):
        self.assertEqual(list(texts.faults()), [])

    def test_no_mod_is_built_with_words_that_do_not_fit(self):
        def page(name, body, buttons=()):
            return {name: (0x87B, body, buttons)}

        for words, change in (
                ("has 14 lines", page("SIGuardText", "Aye.\n" * 13)),
                ("more buttons than fit", page("SIGuardText", "Aye.", ["Read yesterday's page"] * 6)),
                ("one %.0f for each", page("SIGuardText", "%.0f knees.")),
                ("one %.0f for each", page("SITrailCaptainText", "Some swords.")),
                ("no other %", page("SIGuardText", "100% steel.")),
                ("nine at most", page("SILedgerText", "%.0f " * 10)),
                *(("than a tired foreman", page("SIAfterText", f"We dig again. {word}.")) for word in (
                    "The Bank paid", "Gold", "No wages", "A full strongbox", "It was stolen", "A thief", "At 8"))):
            with self.subTest(change), patch.dict(texts.PAGES, change), self.assertRaisesRegex(ValueError, words):
                story.Story(MagicMock()).add()
        with patch.object(texts, "LETTER", ("Letter", texts.LETTER[1] + "\nCome soon.")):
            self.assertRaisesRegex(ValueError, "the letter has 16 lines", texts.check)

    def test_the_sheets_tell_neither_number_nor_reason(self):
        for name in ("SIOpeningText", "SIWorkingText", "SIAfterText", "SIVaultShortText"):
            self.assertNotRegex(texts.PAGES[name][1].lower(), r"\d|%|bank|gold|wage|strongbox|stolen|thief")

    def test_nobody_says_what_a_new_pickaxe_costs(self):
        """A miner pays the smith twenty, but nobody would sell one to the player for that."""
        said = [body for _, body, _ in texts.PAGES.values()] + [row.get("says", "") for row in answers()]
        for sentence in re.split(r"(?<=[.?!])\s", " ".join(said).lower()):
            if "pick" in sentence:
                self.assertNotRegex(sentence, r"\d|%|ten|teen|twenty|septim")

    def test_scripts_fill_each_page_as_the_list_says(self):
        """A figure in the wrong place would look like any other."""
        names = {page: name for page, name in TALK["scripts"]["SITalk"].items() if page.endswith("Page")}
        filled = {}
        for script in ("SITalk", "SITeller", "SIForgeBook", "SINotice"):
            source = (SOURCES / f"{script}.psc").read_text(encoding="ascii").replace("who.GetItemCount(Gold)", "purse")
            for page, given in re.findall(r"\b(\w+)\.Show\((.*)\)", source):
                filled[names.get(page, f"SI{page}Text")] = given.replace("Branch.", "").replace(",", "")
        self.assertEqual({name: given for name, given in filled.items() if given}, texts.NUMBERS)
        self.assertEqual(texts.PAGES.keys() - filled.keys(), {"SIHoursText", "SIShaftText"})  # Without a script of ours

    def test_every_answer_does_what_its_remark_says(self):
        """The game knows the functions of SIAnswer by numbers only."""
        source = (SOURCES / "SIAnswer.psc").read_text(encoding="ascii")
        does = {f"SIAnswer.{name}": what for name, what in re.findall(
            r"(Fragment_\d+)\(ObjectReference \w+\)\s+\(GetOwningQuest\(\) as SITalk\)\.(\w+)\(", source)}
        for row in answers():
            self.assertEqual(", ".join(does[row[moment]] for moment in ("begin", "end") if moment in row),
                             row.get("_", ""), row["id"])
        used = {row[moment] for row in answers() for moment in ("begin", "end") if moment in row}
        self.assertEqual(used, does.keys())


NEEDED = unittest.skipUnless(creation_kit(), "needs Skyrim and its Creation Kit")


@NEEDED
class TrailTests(unittest.TestCase):
    """Nothing in the game says what has happened. Whoever asks around finds out all the same."""

    def test_somebody_names_the_cause_at_noon_on_every_dear_day(self):
        for cause, (dear, pages) in CAUSES.items():
            with self.subTest(cause.__name__):
                v, days, wanted = mod().copy(), [], {f"SI{page}Text" for page in pages.split()}
                order = ["Ulfberth", "Ketil", "Hallbera", "Brokk", "Solveig"]
                v.go("Solveig")
                cause(v, 0)
                for day in range(1, 60):
                    v.until(day, NOON)
                    price = v.books["swordAt"]
                    if days and price == 100:
                        break
                    if price >= 115:
                        days.append(day)
                        self.assertNotIn("SIQuietSmithText", v.ask("Ulfberth"))
                        knows = next((name for name in order if wanted & {*v.ask(name)}), None)
                        self.assertIsNotNone(knows, f"nobody names the cause on day {day}")
                        order.sort(key=lambda name: name != knows)  # Tomorrow he is asked first
                    cause(v, day)
                self.assertEqual(len(days), dear)
                self.assertEqual(v.reference()[1], [])

    def test_everybody_points_at_the_next_link(self):
        """From a dear sword to the empty strongbox, in the worst week and when it is over."""
        v = mod().copy()
        v.go("Solveig")
        strongbox(v, 0)
        for day, links in (
                (11, (("Hulda", "Ask one of them"), ("Caius", "Ask at the smithy"), ("Ulfberth", "Ask Ketil"),
                      ("Ketil", "Ask Brokk"), ("Asgrim", "When Brokk holds coin again"),
                      ("Brokk", "The clerk showed me the box"), ("Solveig", "1120 septims are missing"))),
                (20, (("Sinmir", "Ask at the smithy"), ("Adrianne", "Ask the Stillhammer crew"),
                      ("Hallbera", "Ask Brokk what went wrong"), ("Brokk", "ask the clerk"),
                      ("Solveig", "1120 septims are missing")))):
            v.until(day, NOON)
            for name, words in links:
                self.assertIn(words, v.words(name), (day, name))

    def test_every_answer_and_every_page_has_its_moment(self):
        """Everybody is asked everything in every kind of trouble. say() refuses what is not true at that moment."""
        first = mod().copy()
        first.pages, first.given = set(), set()  # Shared with all copies
        for cause, *moments in ((strongbox, (1, 19.2), (4, 13.2), (8, 13.2), (13, 12.2), (14, 12.2), (16, 20.2)),
                                (wages, (2, 12.2)), (nothing, (1, 12.2)), (cash_box, (3, 12.2)), (pit, (6, 12.2)),
                                (porter, (3, 12.2)), (pockets, (3, 12.2), (6, 12.2)), (crate, (1, 12.2)),
                                (rack, (2, 12.2))):
            v, today = first.copy(), 0
            v.go("Solveig")
            cause(v, 0)
            for day, hour in moments:
                while today < day:
                    today += 1
                    v.until(today, NOON)
                    cause(v, today)
                if v.game.clocks["game"] < 24 * day + hour:
                    v.until(day, hour)
                v.ask_everybody()
        reader = first.copy()
        reader.read_letter()
        reader.ask_everybody()
        carrier = first.copy()
        carrier.ask("Solveig", "I'll carry the wages to Brokk.")
        carrier.ask_everybody()
        brokk = carrier.speak("Brokk")
        carrier.say(brokk, "The bank sends me with your wages.")
        poor = carrier.copy()
        carrier.say(brokk, "Here are 600 septims. Count it.")
        carrier.ask_everybody()
        poor.lose("Gold")
        poor.until(2, 12.2)
        poor.ask_everybody()
        thief = first.copy()
        strongbox(thief, 0)
        thief.until(5, 13.2)  # Hallbera has sold her pickaxe
        for name in ("Asgrim", "Flavian"):
            thief.take("Pickaxe", name)
        thief.ask_everybody()
        thief.ask("Belethor", "That pickaxe. Here are sixteen septims.")
        thief.ask("Hallbera", "This is yours, I think.")
        thief.until(8, 13.2)
        thief.ask_everybody()
        killer = first.copy()
        killer.person("Brokk").Kill(killer.game, killer.game.player)
        killer.until(1, 12.2)
        killer.ask_everybody()
        self.assertEqual({int(row["id"], 16) for row in answers()} - first.given, set())
        said = {name for name in texts.PAGES if name in {*TALK["scripts"]["SITalk"].values()}}
        self.assertEqual(said - first.pages, set())

    def test_a_theft_just_before_a_payday_is_not_forgotten(self):
        """On the evening before, or between seven, when the day gets its price, and eight, when wages are paid."""
        for day, hour in ((4, 21), (5, 7.5)):
            v = mod().copy()
            v.until(day, hour)
            v.take("Iron", "PitBox")
            for today in range(6, 11):
                v.until(today, NOON)
                self.assertGreater(v.books["swordAt"], 100)
                self.assertIn("SIForemanPitText", v.ask("Brokk"), (day, hour, today))

    def test_an_old_strike_explains_nothing_new(self):
        v = mod().copy()
        strongbox(v, 0)
        v.until(64, NOON)
        self.assertEqual(v.books["swordAt"], 100)
        rack(v, 0)
        v.until(66, NOON)
        self.assertGreater(v.books["swordAt"], 115)
        self.assertEqual(v.ask("Ulfberth"), ["SITrailRackText"])
        self.assertNotIn("What went wrong up at the bank?", v.offers("Brokk"))

    def test_the_innkeeper_learns_it_in_the_evening(self):
        """The strongbox is short at eight in the morning. Her corner stays empty from six on."""
        v = mod().copy()
        strongbox(v, 0)
        for day, hour, page in ((1, 7, "QuietInn"), (1, 12, "QuietInn"), (1, 19, "TrailInn"), (2, 2, "TrailInn"),
                                (2, 12, "TrailInn"), (13, 23, "TrailInn"), (14, 19, "QuietInn")):
            v.until(day, hour)
            self.assertEqual(v.ask("Hulda"), [f"SI{page}Text"], (day, hour))


@NEEDED
class ErrandTests(unittest.TestCase):
    """From the courier's letter into Brokk's hand, and what follows from what arrives there."""

    CARRY, SEND = "I'll carry the wages to Brokk.", "The bank sends me with your wages."

    def test_the_letter_shows_the_way(self):
        v = mod().copy()
        v.read_letter()
        self.assertEqual(v.goals, {5: "shown"})
        v.go("Solveig")
        self.assertEqual(v.goals, {5: "completed"})

    def test_whoever_finds_the_bank_by_himself_gets_no_letter(self):
        v = mod().copy()
        courier = v.story["Courier"]
        self.assertEqual((list(courier.box.items.values()), courier.waiting), ([1], 1))
        v.go("Solveig")
        self.assertEqual((courier.box.items, courier.waiting, v.goals), ({}, 0, {}))

    def test_all_of_it_half_of_it_or_nothing(self):
        """Only what reaches Brokk before eight counts. Then the days on which a sword costs more than ever."""
        signed = "Brokk signs. Thirty septims are on your account at the Gildergate."
        for sentence, said, account, pouch, goal, late, dearest in (
                ("Here are 600 septims. Count it.", [signed], FEE, 600, "completed", 0, (100, 1)),
                ("Three hundred for now.", ["SIForemanPartText"], -300, 300, "failed", 4, (125, 5)),
                (None, [], -600, 0, "failed", 6, (190, 7))):
            with self.subTest(sentence):
                v = mod().copy()
                self.assertEqual(v.ask("Solveig", "Is there any work here?"), ["SIClerkOfferText"])
                purse = v.held("Gold")
                v.ask("Solveig", self.CARRY)
                self.assertEqual((v.held("Gold") - purse, v.books["playerClaim"], v.goals), (600, -600, {10: "shown"}))
                if sentence:
                    brokk = v.speak("Brokk")
                    self.assertEqual(v.say(brokk, self.SEND), [])
                    self.assertEqual(list(brokk.offers), [
                        "Here are 600 septims. Count it.", "Three hundred for now.", "I don't have it with me."])
                    self.assertEqual(v.say(brokk, sentence), said)
                self.assertEqual((v.books["playerClaim"], v.books["pouch"]), (account, pouch))
                prices = {}
                for day in range(1, 13):
                    v.until(day, NOON)
                    prices.setdefault(v.books["swordAt"], day)
                self.assertEqual((max(prices.items()), v.books["strikeLost"]), (dearest, late))
                self.assertEqual((v.goals[10], v.reference()[1]), (goal, []))

    def test_whoever_carries_all_of_it_saves_the_next_three_paydays(self):
        """At whatever hour he comes, and unless the other family fetches its coin too."""
        for hours in (0, 13, 30, 62, 85):
            with self.subTest(hours):
                v = mod().copy()
                v.until(0, EVE + hours)
                self.carry_all(v)
                for day in range(v.day + 1, v.day + 13):
                    v.until(day, NOON)
                    if v.books["customer"] > FAMILY:
                        break
                    self.assertEqual((v.books["strikeLost"], v.books["swordAt"]), (0, 100))
                self.assertGreater(v.day, 8)

    def test_whoever_carries_it_every_time_makes_up_for_the_other_family(self):
        """She comes at seven in the evening and empties the box, but Brokk has the next wages by then. For those after
        them a few septims are missing, and Solveig asks him for coin."""
        v, helped = mod().copy(), []
        for payday in range(1, 26, 4):
            if self.CARRY not in v.offers("Solveig"):
                helped.append(payday)
                self.assertEqual(v.ask("Solveig", "Is there any work here?"), ["SIClerkLowText"])
                solveig = v.speak("Solveig")
                v.say(solveig, "I'd like to see my account.", 0, 7)
                solveig.leave()
            self.carry_all(v)
            v.until(payday, NOON)
            self.assertEqual((v.books["strikeLost"], v.books["swordAt"]), (0, 100))
            v.until(payday + 3, 15)
        self.assertGreater(v.books["customer"], 3 * FAMILY)
        self.assertEqual((helped, v.books["playerClaim"]), ([17], 7 * FEE + 100))

    def carry_all(self, v):
        v.ask("Solveig", self.CARRY)
        brokk = v.speak("Brokk")
        v.say(brokk, self.SEND)
        v.say(brokk, next(row for row in brokk.offers if row.startswith("Here are")))

    def test_late_wages_still_settle_the_debt(self):
        v = mod().copy()
        v.ask("Solveig", self.CARRY)
        v.until(1, 9.5)  # He stands at the counter and has heard that they left it
        self.assertEqual((v.goals, v.ask("Brokk", "Has your crew been paid?")), ({10: "failed"}, ["SIForemanLostText"]))
        self.carry_all(v)
        self.assertEqual((v.books["playerClaim"], v.books["pouch"]), (150, 750))  # They have dug for one more day
        v.until(2, 9.5)
        self.assertEqual((v.books["strikeLost"], v.books["noticeKind"]), (1, 0))

    def test_coin_in_his_pocket_counts_without_a_word(self):
        """Somebody slips the wages into Brokk's pocket. He has them, but he has signed nothing."""
        v = mod().copy()
        v.ask("Solveig", self.CARRY)
        v.game.move(v.books["Gold"], 600, v.game.player, v.person("Brokk"))
        v.until(1, 7)
        self.assertNotIn(self.SEND, v.offers("Brokk"))
        self.assertEqual(v.ask("Brokk", "When does your crew get paid?"), ["SIForemanFullText"])
        self.assertEqual(v.books["playerClaim"], -600)

    def test_wages_can_go_back_to_the_counter(self):
        v = mod().copy()
        v.ask("Solveig", self.CARRY)
        talk = v.speak("Solveig")
        v.say(talk, "I'd like to see my account.", 1, 0, 7)
        talk.leave()
        self.assertEqual((v.books["playerClaim"], v.goals), (0, {}))
        self.assertIn(self.CARRY, v.offers("Solveig"))

    def test_nobody_is_sent_to_a_dead_man(self):
        v = mod().copy()
        v.ask("Solveig", self.CARRY)
        v.person("Brokk").Kill(v.game, v.game.player)
        self.assertNotIn("I still have the miners' wages.", v.offers("Solveig"))
        v.ask("Solveig", "Here are the 600 septims I owe you.")
        self.assertEqual(v.ask("Solveig", "Is there any work here?"), ["SIClerkAloneText"])

    def test_solveig_names_the_sum_that_saves_the_payday(self):
        """The wages and the 500 that stay behind, less what is there. Then nothing is short, and the crew is paid."""
        v = mod().copy()
        v.go("Solveig")
        strongbox(v, 0)
        v.until(1, NOON)
        short = next(row for row in v.offers("Solveig") if "short" in row)
        self.assertEqual(short, "The miners' wages are 1250 septims short. Take it from me.")
        saved = v.copy()
        saved.ask("Solveig", short)
        brokk = v.speak("Brokk")
        v.say(brokk, "I'll pay your crew myself.")
        v.say(brokk, "Here are 750 septims. Count it.")
        brokk.leave()
        for one in (saved, v):
            self.assertFalse([row for row in one.offers("Solveig") if "short" in row])
            one.until(2, NOON)
            self.assertEqual((one.books["noticeKind"], one.books["strikeLost"], one.reference()[1]), (0, 1, []))

    def test_books_in_use_move_nothing(self):
        for name, sentence, notice in (("Solveig", self.CARRY, "Solveig is counting. Try again in a moment."),
                                       ("Brokk", "Three hundred for now.", "Brokk is busy. Try again in a moment.")):
            v = mod().copy()
            if name == "Brokk":
                v.ask("Solveig", self.CARRY)
            talk = v.speak(name)
            if name == "Brokk":
                v.say(talk, self.SEND)
            before = v.held("Gold"), v.books["playerClaim"], v.books["wagesSent"]
            v.books["busy"] = True
            self.assertEqual(v.say(talk, sentence), [notice])
            v.books["busy"] = False
            self.assertEqual((v.held("Gold"), v.books["playerClaim"], v.books["wagesSent"]), before)
            talk.leave()
            self.assertEqual(v.reference()[1], [])


@NEEDED
class GiftTests(unittest.TestCase):
    """What somebody gives goes from hand to hand, piece by piece. Nothing is lost on the way or comes from nowhere."""

    TAKE = "You need a pickaxe more than I do."

    def setUp(self):
        self.v = mod().copy()
        self.v.go("Solveig")
        strongbox(self.v, 0)

    def test_food_of_any_kind_keeps_them_digging(self):
        """A list of food in RemoveItem means that many of each kind, so one kind alone would prove nothing."""
        v, meals = self.v, self.v.books["Meals"].forms[:7]
        v.until(1, 19.2)
        for kind in meals:
            v.game.move(kind, 4, None, v.game.player)
        talk = v.speak("Hallbera")
        v.say(talk, "You look hungry. Take something to eat.", dict.fromkeys(meals, 4))
        talk.leave()
        self.assertEqual((v.held("Meals"), v.held("Meals", "Hallbera")), (0, 28))
        for day, left in ((2, 24), (5, 12), (8, 0), (14, 0)):
            v.until(day, NOON)
            self.assertEqual((v.held("Meals", "Hallbera"), v.books["undug"], v.books["swordAt"]), (left, 0, 100))
        self.assertEqual(v.reference()[1], [])

    def test_a_pickaxe_goes_to_whom_it_belongs(self):
        """Hallbera has sold hers, and two more have been stolen. Each gets one piece, and she gets her own."""
        v = self.v
        v.until(5, 13.2)
        for name in ("Asgrim", "Flavian"):
            v.take("Pickaxe", name)
        purse, his = v.held("Gold"), v.held("Gold", "Belethor")
        v.ask("Belethor", "That pickaxe. Here are sixteen septims.")
        self.assertEqual((purse - v.held("Gold"), v.held("Gold", "Belethor") - his), (16, 16))
        self.assertEqual((v.held("Pickaxe"), v.held("HerPickaxe"), v.held("Tools", "Belethor")), (2, 1, 0))
        made = v.game.audit()
        only_hers = v.copy()
        v.ask("Flavian", self.TAKE)
        self.assertEqual((v.held("Pickaxe", "Flavian"), v.held("HerPickaxe", "Flavian")), (1, 0))
        self.assertEqual(v.ask("Hallbera", "This is yours, I think."), ["SIGiftText"])
        self.assertEqual((v.held("Pickaxe", "Hallbera"), v.held("HerPickaxe", "Hallbera")), (0, 1))
        self.assertEqual(v.game.audit(), made)
        only_hers.lose("Pickaxe")
        only_hers.ask("Asgrim", self.TAKE)  # The player has no other
        self.assertEqual((only_hers.held("HerPickaxe", "Asgrim"), only_hers.held("Tools")), (1, 0))

    def test_a_thief_who_brings_it_back_gets_no_more_than_thanks(self):
        """She has never sold it, so she cannot tell what somebody gave her for it."""
        v = mod().copy()
        v.take("HerPickaxe", "Hallbera")
        self.assertEqual(v.ask("Hallbera", "This is yours, I think."), [])
        self.assertEqual(v.held("HerPickaxe", "Hallbera"), 1)

    def test_bread_money_is_really_his(self):
        v = self.v
        v.until(4, 13.2)
        crew = v.books["crew"]
        for name in ("Asgrim", "Flavian", "Hallbera"):
            before = v.held("Gold", name)
            v.ask(name, "Here. Buy yourself some bread.")
            self.assertEqual(v.held("Gold", name) - before, 25)
        v.until(4, 14.2)
        self.assertEqual((v.books["crew"], v.reference()[1]), (crew + 75, []))


@NEEDED
class ClockTests(unittest.TestCase):
    def test_figures_go_on_after_a_new_start_of_the_program(self):
        """An hour beside Solveig, then a save. The program counts from nought again, so the last look lies ahead."""
        v = mod().copy()
        v.go("Solveig")
        v.game.play(20)
        self.assertGreater(v.figures["lookedAt"], 3600)
        v = v.loaded()
        loot = v.take("Gold", "VaultBox")
        self.assertEqual(v.figures["Gone"].value, 0)
        v.game.play(Fraction(1, 30))  # Six seconds
        self.assertEqual(v.figures["Gone"].value, loot)

    def test_what_changes_hands_does_so_before_the_next_list(self):
        """A call to the engine waits for a frame, and a recorded line lasts two seconds."""
        v = mod().copy()
        v.game.frame = Fraction(16, 1000)
        for name, sentence, then in (
                ("Solveig", "I'll carry the wages to Brokk.", "I still have the miners' wages."),
                ("Brokk", "Three hundred for now.", "The bank sends me with your wages.")):
            talk = v.speak(name)
            if name == "Brokk":
                v.say(talk, "The bank sends me with your wages.")
            v.say(talk, sentence)
            self.assertNotIn(sentence, talk.offers)
            self.assertIn(then, talk.offers)
            talk.leave()


@NEEDED
class CrowdTests(unittest.TestCase):
    """Visitors who walk about, rob, feed, give, kill, talk and wait, in any order."""

    def test_any_visitor_leaves_books_and_reference_equal(self):
        for seed in range(8):
            with self.subTest(seed):
                self.visit(mod().copy(), random.Random(seed))

    def visit(self, v, dice):
        v.game.pace = dice.choice((0, 0, Fraction(1, 60)))
        for kind in v.books["Meals"].forms[:5]:
            v.game.move(kind, 20, None, v.game.player)
        v.get("Pickaxe", 3)
        crew = "Brokk", "Asgrim", "Flavian", "Hallbera"
        for _ in range(25):
            deed = dice.random()
            if deed < .5:
                self.chat(v, dice)
            elif deed < .62:
                v.take("Gold", dice.choice(("VaultBox", "MineBox")), dice.choice((50, 400, 2000)))
            elif deed < .68:
                v.take("Iron", dice.choice(("ForgeBox", "PitBox", "Ketil")))
            elif deed < .74:
                v.take(dice.choice(("Gold", "Pickaxe", "HerPickaxe")), dice.choice(crew[1:]))
            elif deed < .8:
                v.game.move(self.meal(v, dice), 1, v.game.player, v.person(dice.choice(crew)))
            elif deed < .83:
                v.person(dice.choice((*crew, "Ketil", "Skarde", "Solveig"))).Kill(v.game, v.game.player)
            elif deed < .9:
                v = v.loaded()
            else:
                v.game.play(Fraction(dice.randint(1, 30), 10))
            if dice.random() < .6:
                v.game.leave()
                v.game.wait(dice.choice((1, 3, 9, 24, 50)))
        v.game.pace = 0
        v.until(v.game.day + 1, NOON)
        self.assertEqual(v.reference()[1], [])
        v.game.audit()

    def meal(self, v, dice):
        return dice.choice([kind for kind in v.books["Meals"].forms if v.game.player.items.get(kind)])

    def chat(self, v, dice):
        name = dice.choice([*PLACES])
        if v.person(name).dead or v.person(name).disabled:
            return
        talk = v.speak(name)
        for _ in range(dice.randint(1, 4)):
            if talk.offers:
                sentence = dice.choice([*talk.offers])
                v.say(talk, sentence, *{
                    "I'd like to see my account.": [dice.randrange(6), dice.randrange(6), 7],
                    "You look hungry. Take something to eat.": [{self.meal(v, dice): 1}]}.get(sentence, ()))
        talk.leave()


if __name__ == "__main__":
    unittest.main()
