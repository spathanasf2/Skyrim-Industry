"""All parts of the street on the same days, with the real land. Each part has tests of its own. Here one player has to do
with all of them at once, and in the end every coin has to be where it went, once: in the player's bag, on the ground or in
the books. Needs Skyrim and its Creation Kit."""

import functools
import random
import unittest

from integration import fake_inns, market, rehearse
from integration.branch_plugin import SCRIPTS
from integration.fake_talk import speak_to
from integration.market import linger
from tests import whole_mod
from tests.test_integration_compile import creation_kit
from tests.test_integration_heap import Market
from tests.test_integration_payday import CHILL, Farm, broken
from tests.test_integration_wares import Town


PURSE, PLAYER = 20_000, 510
MARE, INSIDE = "stock 01605E", (-128.0, -1060.0, 74.0)
RENT = "I'd like to rent a room. ({})"


@functools.lru_cache(maxsize=1)
def beginning():
    """A new game two days before both farms of Whiterun pay, with the player far away."""
    made = whole_mod.world()
    fake_inns.open_inns(made)
    market.open_shops(made, creation_kit() / "Data" / "Skyrim.esm")
    Market().take(made, PURSE)
    made.game.leave()
    one = Farm(CHILL, made.game)
    while one.books["mPayon"][CHILL] != one.books["sDays"] + 2:
        one.evening()
    return made.game


class Visitor:
    """Somebody who drops gold, buys, rents, steals and gives, wherever they are."""

    def __init__(self, game, seed):
        self.dice = random.Random(seed)
        self.take(game)
        self.did, self.start, self.worth = [], self.purse, self.land()

    def take(self, game):
        """The same visitor in another game, for example one that has been loaded."""
        self.game, self.farm = game, Farm(CHILL, game)
        self.market, self.town = Market.of(game), object.__new__(Town)
        self.town.game = game

    @property
    def purse(self):
        return self.game.player.items.get(self.game.gold, 0)

    def land(self):
        """All coin in the books that is not the player's."""
        books = self.farm.books
        return sum(books["mCoin"]) - books["mCoin"][PLAYER] + sum(books["mPot"]) + sum(books["mLies"]) - books["sSea"]

    def lost(self):
        """Coins that have left the player's bag and are nowhere else, or are there twice, if it is below nought. What
        the payer gets without a bag is a gift to somebody of the stock game, and stays in that pocket."""
        own = self.farm.gold(self.farm.payer) - self.farm.purse["Lies"]
        return self.start - self.purse - own - (self.land() - self.worth)

    def at(self, hour):
        """Time goes by, and now and then the player saves and loads on the way."""
        if self.dice.random() < 0.3:
            self.take(self.game.load())
        self.farm.at(hour)

    def move(self, who, coins):
        """Out of somebody's pocket, or into it if it is below nought. Returns the coins."""
        game = self.game
        coins = min(coins, who.items.get(game.gold, 0)) if coins > 0 else coins
        if coins:
            game.move(game.gold, abs(coins), *((who, game.player) if coins > 0 else (game.player, who)))
            linger(game, 1)
        return coins

    def drop(self):
        self.market.go("market", self.dice.uniform(24700, 25200), self.dice.uniform(-7900, -7600))
        self.market.drop(n := self.dice.choice((60, 700, 1300)))
        self.did.append(f"dropped {n}")

    def lift(self):
        self.market.go("market")
        self.did.append(f"took up {self.market.lift(2)}")

    def buy(self):
        self.town.speak("Hulda")
        window = self.town.look("Hulda")
        for title in ("Ale", "Bread"):
            offer = next((row for row in window.offers if row.title == title), None)
            if offer:
                self.did.append(f"bought {title} for {window.buy(offer)}")
                linger(self.game, 1)
        self.town.leave()

    def rent(self):
        self.game.player.arrive(self.game, self.game.find(MARE), INSIDE)
        linger(self.game, 2)
        talk, before = speak_to(self.game, self.town.person("Hulda")), self.purse
        sentence = next((row for row in talk.offers if row.startswith(RENT[:24])), None)
        if sentence and "none" not in sentence:
            talk.say(sentence)
        talk.leave()
        linger(self.game, 3)
        self.did.append(f"a room for {before - self.purse}")

    def payer(self):
        self.farm.go()
        linger(self.game, 1)
        took, gave = self.move(self.farm.payer, 80), self.move(self.farm.payer, -self.dice.choice((15, 40)))
        self.did.append(f"{took} out of the bag, {-gave} into it")

    def guests(self, where):
        """Somebody loses coin and somebody gets some, out of those who are there."""
        here = [who for who in self.farm.people[:19] if who.cell is self.game.player.cell and not who.disabled]
        rich = [who for who in here if self.farm.gold(who)]
        took = self.move(self.dice.choice(rich), self.dice.choice((3, 12, 100))) if rich else 0
        gave = self.move(self.dice.choice(here), -25) if here else 0
        self.did.append(f"{where}: {took} from one of {len(here)}, {-gave} to one")

    def day(self):
        """Hours that every part has something to do with, each with a chance."""
        def perhaps(what, *more, chance=0.75):
            if self.dice.random() < chance:
                what(*more)

        self.at(8.5)
        perhaps(self.lift, chance=0.5)
        self.at(10.8)
        perhaps(self.payer)
        self.at(12.2)
        perhaps(self.buy)
        perhaps(self.rent, chance=0.4)
        self.at(16)
        perhaps(self.drop)
        self.at(17.2)
        self.farm.go()
        self.at(18.4)
        self.guests("at the desk")
        if self.dice.random() < 0.5:  # Others are elsewhere when the evening comes, and the books pay the rest
            self.market.go("market")
            self.drop()
        self.at(19.21)  # In the middle of the evening
        perhaps(self.drop, chance=0.3)
        self.at(21.3)
        self.game.player.arrive(self.game, self.game.find(MARE), INSIDE)
        linger(self.game, 4)
        self.guests("at the Mare")
        perhaps(self.rent, chance=0.4)
        perhaps(self.buy, chance=0.5)

    def live(self, days):
        """So many busy days and two quiet ones."""
        for _ in range(days):
            self.day()
        for _ in range(2):
            self.game.leave()
            self.farm.evening()
        return self


@unittest.skipUnless(creation_kit(), "needs Skyrim SE with its Creation Kit")
class TogetherTests(unittest.TestCase):
    def test_every_coin_of_four_busy_days_is_there_once(self):
        """Two days before a payday until the day after it, with saves in between. Two quiet evenings later nobody has
        anything left to tell the books."""
        did = set()
        for seed in range(4):
            visitor = Visitor(beginning().save(), seed).live(4)
            with self.subTest(seed=seed, did=visitor.did):
                self.assertEqual(visitor.lost(), 0)
                self.assertEqual(visitor.farm.books["mCoin"][PLAYER], 0)
                visitor.game.audit()
            did |= {" ".join(word for word in row.split() if not word.isdigit()) for row in visitor.did}
        self.assertGreater(len(did), 8, did)

    def at_the_desk(self):
        """A visitor among the hands of Chillfurrow on payday, one of whom has the pay by now."""
        visitor = Visitor(beginning().save(), 0)
        visitor.farm.evening()
        visitor.farm.at(17.4)
        visitor.farm.go()
        visitor.farm.at(18.5)
        return visitor, next(who for who in visitor.farm.crew() if visitor.farm.gold(who))

    def told(self, visitor):
        """The books after the pockets have told what the visitor did: (robberies, harm, all holdings)."""
        game, books = visitor.game, visitor.farm.books
        game.call(game.find("SIPocketsQuest"), "Before")
        return books["mTries"][0], books["mHarm"][0], [list(books[name]) for name in ("mCoin", "mTie", "mBond", "mDrain")]

    def test_what_he_slips_to_somebody_and_takes_back_is_neither_a_gift_nor_a_robbery(self):
        """Nor does it keep the books busy, whatever a fortune it is."""
        visitor, who = self.at_the_desk()
        before = self.told(visitor)
        self.assertEqual(visitor.move(who, -9000), -9000)
        self.assertEqual(visitor.move(who, 9000), 9000)
        self.assertEqual(self.told(visitor), before)
        self.assertEqual(visitor.lost(), 0)

    def test_a_fortune_out_of_one_pocket_is_one_robbery(self):
        visitor, who = self.at_the_desk()
        visitor.move(who, -9000)
        tries, harm, _ = self.told(visitor)
        took = visitor.move(who, 10 ** 9)
        self.assertGreater(took, 9000)
        self.assertEqual(self.told(visitor)[:2], (tries + 1, harm + took))
        self.assertEqual(visitor.lost(), 0)

    def test_who_is_out_tonight_is_robbed_and_not_who_shares_the_face(self):
        visitor = Visitor(beginning().save(), 0)
        game, books = visitor.game, visitor.farm.books
        pockets = game.instance(game.find("SIPocketsQuest"), "SIPockets")
        homes = {}
        for i, face in enumerate(pockets["Face"]):
            if face >= 0:
                homes.setdefault(face, []).append(224 + i)
        face, (first, *_, last) = next(row for row in homes.items() if len(row[1]) > 1)
        for home in homes[face]:
            books["mTonight"][home], books["mCoin"][home] = 40 * (home == last), 500
        visitor.start, visitor.worth = visitor.purse, visitor.land()
        who = visitor.farm.people[face]
        game.move(game.gold, max(0, 30 - visitor.farm.gold(who)), None, who)  # Whatever tonight brought, it is enough
        visitor.move(who, 30)
        self.told(visitor)
        self.assertGreaterEqual(books["mCoin"][first], 500)
        self.assertLess(books["mCoin"][last], 500)
        self.assertEqual(visitor.lost(), 0)

    def test_what_one_part_forgets_or_two_parts_book_is_noticed(self):
        for script, old, new in (
                ("SIStreet", "k == 2 && Pockets", "k == 9 && Pockets"),
                ("SIGuest", "    Else\n        Pay += aiItemCount", "    Else\n        Slipped += aiItemCount\n        "
                 "Pockets.Told = True\n        Pay += aiItemCount")):
            scripts = {**rehearse.compiled(SCRIPTS), script: broken(script, old, new)}
            game = beginning().load(scripts.values())
            with self.subTest(script):
                self.assertNotEqual(Visitor(game, 0).live(2).lost(), 0)


if __name__ == "__main__":
    unittest.main()
