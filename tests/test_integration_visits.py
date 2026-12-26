"""Visitors who read the books and the sheet, press buttons, steal and interrupt. Needs the Creation Kit.

What people say about the same things is tested in test_integration_story.py."""

from fractions import Fraction
import random
import unittest
from unittest.mock import patch

from integration import journal
from integration.branch_plugin import NAME
from integration.compile import SOURCES
from integration.fake_game import FakeGame
from integration.texts import PAGES
from tests.small_town import Town, setUpModule
from tests.whole_mod import world as finished_world


class VisitTests(unittest.TestCase):
    """What the player sees and does with the books, the notice and the smithy's shelf."""

    @classmethod
    def setUpClass(cls):
        cls.town = Town(24 * 5 + 2)

    def test_account_book(self):
        town = self.town.copy()
        pages, notices = town.use("AccountBook", 0, 1, 2, 3, 3, 4, 5, 7)
        self.assertEqual([numbers for _, numbers in pages], [
            (5000, 0, 4), (4900, 100, 4), (4400, 600, 4), (0, 5000, 4), (100, 4900, 4), (200, 4800, 4), (700, 4300, 4),
            (5000, 0, 4)])
        self.assertEqual(notices, [])
        self.assertEqual(town.faults(), [])

    def test_account_book_explains_what_it_cannot_do(self):
        town = self.town.copy()
        town.use("AccountBook", 2, 7)
        _, notices = town.use("AccountBook", 0, 2, 7)
        self.assertEqual(notices, ["You do not carry that much coin."] * 2)
        _, notices = town.use("AccountBook", 5, 3, 5, 7)
        self.assertEqual(notices, ["Your account does not hold that much."] * 2)

    def test_short_strongbox_pays_what_it_has(self):
        town = self.town.copy()
        town.use("AccountBook", 1, 7)
        town.carry("gold", 400 - town.held("gold", town.place("VaultBox")), "VaultBox")
        pages, notices = town.use("AccountBook", 4, 7)
        self.assertEqual(pages[1][1][1], 100)
        self.assertEqual(notices, ["The strongbox is short. The bank still owes you 100."])
        self.assertEqual(town.faults(), [])

    def test_stealing_back_a_deposit_does_not_multiply_it(self):
        """The bank owns 1,000 itself. Whatever is missing beyond that stays unpaid in the account."""
        town = self.town.copy()
        town.game.play(24 * 3)  # The day before a payday, with more than 1,000 in the box
        for _ in range(5):
            town.use("AccountBook", 1, 1, 7)
            town.carry("gold", -1000, "VaultBox")
        pages, _ = town.use("AccountBook", 6, 1, 7)
        self.assertEqual((pages[1][1].own, pages[1][1].missing), (-4000, 5000))
        pages, notices = town.use("AccountBook", 5, 7)
        self.assertEqual(town.held("gold"), 5000 + 1000)  # Everything the player ever had, and the bank's own
        self.assertEqual(notices, ["The bank has lost too much coin to pay more now. It still owes you 4000."])
        self.assertEqual(town.use("OrderBook", 2, 6)[1], ["The bank cannot pay the smith for you now."])
        self.assertEqual(town.faults(), [])

    def test_ledger_adds_up_and_the_report_matches_the_box(self):
        town = self.town.copy()
        town.use("AccountBook", 1, 3, 7)
        town.carry("gold", -250, "VaultBox")
        town.game.play(24)
        pages, _ = town.use("AccountBook", 6, 0, 0, 6, 1, 7)
        self.assertEqual([name for name, _ in pages], [
            "SICounterText", "SIReportText", "SILedgerText", "SICounterText", "SIReportText", "SICounterText"])
        report, ledger = pages[1][1], pages[2][1]
        self.assertEqual((ledger.paid_in, ledger.paid_out, ledger.difference), (500, -100, -250))
        self.assertEqual((report.day, report.box), (6, town.held("gold", town.place("VaultBox"))))
        self.assertEqual((report.own, report.missing, report.wages), (1000 - 250, 250, town.branch["owed"]))
        self.assertEqual(report.box + report.lent - report.owed, report.own)

    def test_ledger_adds_up_on_the_first_day_too(self):
        pages, _ = Town(1).use("AccountBook", 6, 0, 0, 7)
        self.assertEqual(pages[2], ("SILedgerText", (1370, 0, 0, 0, 0, 0, 0, 1370)))

    def test_hour_that_passes_while_the_branch_wakes_is_not_skipped(self):
        """The clock moves between two calls of one waking, by seconds past noon or by whole hours."""
        for seconds, hours in ((4, 0), (0, 1), (0, 3), (0, 9)):
            start = self.town.copy()
            start.jump(Fraction(2) - Fraction(38, 3600))  # Two seconds before the branch would call it noon
            for at in range(1, 24):
                town = start.copy()
                thread = town.game.start(town.quest, "Wake")
                thread.interrupts[at] = lambda game, town=town: town.jump(hours + Fraction(seconds, 3600))
                town.game.finish(thread)
                town.game.play(Fraction(1, 5))
                self.assertFalse(town.game.read(town.quest, "Behind"), (at, seconds, hours))
                self.assertEqual(town.faults(), [])

    def test_branch_that_was_kept_busy_tries_again_soon(self):
        town = self.town.copy()
        town.branch["busy"] = True  # A customer is served while noon passes
        town.game.wait(3)
        town.game.play(Fraction(1, 25))
        town.branch["busy"] = False
        town.game.play(Fraction(1, 60))  # Three seconds. The timer of the clock would take 45
        self.assertEqual(town.branch["hour"] % 24, 13)
        self.assertEqual(town.faults(), [])

    def test_theft_on_the_first_evening_is_on_the_next_page(self):
        town = Town(1)
        self.assertEqual(town.use("AccountBook", 6, 1, 7)[0][1][1].day, 0)
        town.game.play(13)
        town.carry("gold", -10**9, "VaultBox")
        town.game.play(12)
        (_, report), (_, ledger) = town.use("AccountBook", 6, 0, 0, 7)[0][1:3]
        self.assertEqual((report.day, ledger.midnight, ledger.difference, ledger.next_midnight), (1, 1370, -1370, 0))

    def test_taking_your_own_things_back_is_no_theft(self):
        town = self.town.copy()
        town.game.play(3)

        def missing():
            """From the strongbox, from the crate and from the mine's cash box, of which only Brokk speaks."""
            return [town.use("AccountBook", 6, 1, 7)[0][1][1].missing, town.use("OrderBook", 6)[0][0][1].missing,
                    town.game.read(town.quest, "MissingTakings")]

        for name, box in (("gold", "VaultBox"), ("gold", "MineBox"), ("iron", "ForgeBox"), ("sword", "ForgeBox")):
            town.carry(name, 9, box)
            self.assertEqual(missing(), [0, 0, 0])
            town.carry(name, -9, box)
            self.assertEqual(missing(), [0, 0, 0])
        town.carry("iron", -4, "ForgeBox")
        self.assertEqual(missing(), [0, 4, 0])
        self.assertEqual(town.faults(), [])

    def test_old_gift_does_not_hide_a_theft(self):
        for town in (Town(3), self.town.copy()):  # On the opening evening and on an ordinary day
            town.carry("gold", 500, "VaultBox")
            self.assertEqual(town.use("AccountBook", 6, 1, 7)[0][1][1].missing, 0)
            town.game.play(24)
            town.carry("gold", -300, "VaultBox")
            self.assertEqual(town.use("AccountBook", 6, 1, 7)[0][1][1].missing, 300)
            town.game.play(24)
            self.assertEqual(town.faults(), [])

    def test_quick_presses_open_one_page(self):
        for name, leave in (("AccountBook", 7), ("OrderBook", 6), ("MineNotice", 0)):
            town = self.town.copy()
            town.game.choices.append(leave)
            for _ in range(3):
                town.game.activate(town.place(name))
            town.game.finish()
            self.assertEqual(len(town.game.shown) - len(self.town.game.shown), 1, name)
            self.assertEqual(len(town.use(name, leave)[0]), 1)  # And it opens again

    def test_each_button_does_what_it_says(self):
        """All visits in these tests press buttons by their numbers."""
        does = {"Deposit 100": "Deposit(who, 100)", "Deposit 500": "Deposit(who, 500)", "Read the books": "Books()",
                "Deposit all": "Deposit(who, who.GetItemCount(Gold))", "Withdraw 100": "Withdraw(who, 100)",
                "Withdraw 500": "Withdraw(who, 500)", "Withdraw all": "Withdraw(who, Branch.PlayerAccount)",
                "Sell 5 ingots": "Sell(who, 5)", "Sell all": "Sell(who, who.GetItemCount(Iron))",
                "Buy on account": "Bought(Branch.BuyOnAccount(who), WhyNotOnAccount())", "Deliver one": "Fill(who, 1)",
                "Deliver all": "Fill(who, who.GetItemCount(Sword))", "The mine": "Board.Read()"}
        for script, page in (("SITeller", "SICounterText"), ("SIForgeBook", "SIOrderBookText")):
            code = (SOURCES / f"{script}.psc").read_text(encoding="ascii")
            for i, label in enumerate(PAGES[page][2][:-1]):  # The last one leaves
                self.assertIn(f"choice == {i}\n            {does[label]}\n", code, label)

    def test_each_figure_stands_behind_its_name(self):
        town, row = self.town.copy(), self.town.branch
        town.use("AccountBook", 0, 6, 0, 0, 7)
        town.use("OrderBook", 6)
        text = "\n".join(page.text for page in town.game.shown[len(self.town.game.shown):]).replace("\r", "") + "\n"
        for line in ("You carry 4900 gold. Your account stands at 100.",
                     f"Coin in the strongbox: {row['vault'] + 100}\n", f"Lent out: {row['loan']}\n",
                     f"Owed to depositors: {row['mineClaim'] + 3000 + 100}\n", "The bank's own money: 1000\n",
                     "Coin found missing: 0\n", f"at Stillhammer: {row['owed']}\n", "The mine's takings: 170\n",
                     "Wages for the crew: 0\n", "Ingots in the crate: 30. Missing: 0\n", "a stranger for one: 17\n",
                     "still waits for: 0\n", "gives for a late one: 50\n", "for sale: 10. From an account: 60 each"):
            self.assertIn(line, text)

    def test_a_sheet_opens_once_and_again(self):
        """The opening hours at the door of the bank and the barred door of the mine."""
        made = finished_world()
        made.game.settle()
        for number in (0x98C, 0xE01):
            sheet = made.forms[NAME.lower(), number]
            for _ in range(2):
                before = len(made.game.shown)
                made.game.choices.append(0)
                for thread in [one for _ in range(3) for one in made.game.activate(sheet)]:
                    made.game.finish(thread)
                self.assertEqual(len(made.game.shown) - before, 1)

    def test_order_book_says_why_nothing_happens(self):
        town = self.town.copy()
        town.use("AccountBook", 0, 7)
        for item in ("iron", "sword"):
            town.carry(item, -99, "ForgeBox")
        self.assertEqual(town.use("OrderBook", 2, 6)[1], ["The rack is empty."])
        town.branch["noticeKind"], town.branch["forge"], town.branch["backlog"], town.branch["buyer"] = 2, 5, 3, 40
        self.assertEqual(town.use("OrderBook", 0, 3, 6)[1], [
            "The smith has no coin for more iron today.", "The guard captain has no coin left for swords."])
        town.carry("iron", 999, "ForgeBox")
        self.assertEqual(town.use("OrderBook", 0, 6)[1], ["You carry no iron ingots."])

    def test_order_book(self):
        town = self.town.copy()
        pages, notices = town.use("OrderBook", 1, 2, 3, 5, 0, 6)
        self.assertEqual([name for name, _ in pages], ["SIOrderBookText"] * 4 + ["SIWorkingText", "SIOrderBookText"])
        self.assertEqual({page for name, page in pages if name == "SIOrderBookText"},
                         {(30, 0, 17, 0, 50, 10, 60, 5, 5)})
        self.assertEqual(notices, ["The mine brings enough. The smith buys from strangers only in bad times.",
                                   "Your account does not cover one.", "The guard has no overdue orders."])
        self.assertEqual((town.held("sword"), town.held("iron")), (9, 40))
        self.assertEqual(town.faults(), [])

    def test_smith_buys_from_strangers_only_in_bad_times(self):
        """He pays what iron costs that day, and fills his crate once he has fewer than twenty ingots."""
        town = self.town.copy()
        town.carry("iron", -99, "ForgeBox")
        self.assertEqual(town.use("OrderBook", 1, 6)[1], [
            "The mine brings enough. The smith buys from strangers only in bad times."])
        town = Town(24 * 8 + 14)
        town.carry("gold", -10**9, "VaultBox")
        town.game.play(24 * 6)  # Day 14. Nobody digs, and he still has some iron
        self.assertEqual(town.use("OrderBook", 1, 6)[1], [
            "The smith has enough iron. He buys from you when he has fewer than twenty ingots."])
        town.game.play(24 * 2)
        before, purse = town.use("OrderBook", 6)[0][0][1], town.held("gold")
        self.assertLess(before.iron, 20)
        self.assertEqual(before.bid, 25)  # Never more than half of what a sword brings
        pages, notices = town.use("OrderBook", 0, 1, 1, 6)
        self.assertEqual([page.iron for _, page in pages[:2]], [before.iron, before.iron + 5])
        self.assertEqual((pages[2][1].iron, notices), (24, ["The smith has enough iron. He buys from you when he has "
                                                            "fewer than twenty ingots."]))
        self.assertEqual(town.held("gold") - purse, 25 * (24 - before.iron))
        self.assertEqual(town.faults(), [])

    def test_trading_every_day_does_not_stop_the_mine(self):
        """One sword bought and iron sold each evening once shut the mine within nine days."""
        town = self.town.copy()
        town.use("AccountBook", 1, 1, 1, 1, 7)
        town.game.play(9)
        for _ in range(25):
            town.use("OrderBook", 2, 1, 6)
            town.game.play(24)
            self.assertEqual(town.use("MineNotice", 0)[0][0][0], "SIWorkingText")
        self.assertEqual(town.held("sword"), 9 + 25)
        self.assertEqual(town.faults(), [])

    def test_deposit_that_saves_a_payday_comes_back_in_full(self):
        """It takes the wages and the 500 that always stay behind. The bank first owes more than it owns, but the mine's
        profit makes up for it."""
        town = Town(24 * 8 + 14)  # The evening before a payday
        purse = town.held("gold")
        loot = town.carry("gold", -10**9, "VaultBox")
        town.use("AccountBook", 1, 1, 0, 7)
        town.game.play(24 * 21)
        self.assertEqual((town.branch["strikeLost"], town.branch["swordAt"]), (0, 100))
        for _ in range(8):  # Whoever takes it out again has robbed the town after all
            town.use("AccountBook", 5, 7)
            town.game.wait(24 * 8)
        self.assertEqual((town.held("gold") - purse, town.branch["playerClaim"]), (loot, 0))
        self.assertGreater(town.branch["strikeLost"], 0)
        self.assertEqual(town.faults(), [])

    def test_sword_can_be_paid_from_the_account(self):
        """The coin goes from the strongbox to the smith. The player never carries it."""
        town = self.town.copy()
        town.use("AccountBook", 0, 7)
        purse, box, smith = town.held("gold"), town.held("gold", town.place("VaultBox")), town.branch["forge"]
        _, notices = town.use("OrderBook", 2, 2, 6)
        self.assertEqual(notices, ["Your account does not cover one."])
        self.assertEqual((town.held("sword"), town.held("gold"), town.branch["playerClaim"]), (10, purse, 40))
        self.assertEqual((town.held("gold", town.place("VaultBox")), town.branch["forge"]), (box - 60, smith + 60))
        self.assertEqual(town.faults(), [])

    def test_order_book_lists_two_days_of_work(self):
        self.assertEqual(Town(2).use("OrderBook", 6)[0][0][1][-2:], (5, 5))  # Ordinary days before the first
        town = self.town.copy()
        town.game.play(3)
        town.carry("iron", -99, "ForgeBox")
        for hours in (8, 24, 24, 24):
            town.game.play(hours)
            days = journal.days(journal.rows("\n".join(town.journal())))["town"]
            self.assertEqual(list(town.use("OrderBook", 6)[0][0][1][-2:]), [day["made"] for day in days[-2:]])
        self.assertLess(min(day["made"] for day in days), 5)

    def test_late_swords_are_paid_to_whoever_brings_them(self):
        """At the captain's price of the day. The sword in the player's hand is his own."""
        town = self.town.copy()
        town.game.play(3)
        town.carry("iron", -99, "ForgeBox")  # After the noon delivery, so nothing can be made this evening
        town.carry("sword", -99, "ForgeBox")
        town.game.play(7)
        later = town.copy()
        later.game.play(12)
        for day, price in ((town, 50), (later, 62)):  # The next morning everybody asks for more
            purse = day.held("gold")
            day.player.EquipItem(day.game, day.item("sword"))
            pages, _ = day.use("OrderBook", 3, 4, 6)
            self.assertEqual([(page.late, page.reward) for _, page in pages], [(5, price), (4, price), (0, price)])
            self.assertEqual(day.held("gold") - purse, 5 * price)
            self.assertEqual(day.faults(), [])
        town.carry("sword", town.held("sword") - 1, "ForgeBox")
        town.player.EquipItem(town.game, town.item("sword"))
        self.assertEqual(town.use("OrderBook", 4, 6)[1], ["You carry no spare iron swords."])

    def test_sheet_says_only_whether_they_dig(self):
        """Three mornings without pay change nothing on it. After ten without digging it has news for four days."""
        self.assertEqual(Town(1).use("MineNotice", 0)[0], [("SIOpeningText", ())])
        town, sheets = Town(24 * 8 + 14), {}
        town.carry("gold", -10**9, "VaultBox")
        town.game.play(11)
        for day in range(9, 32):
            sheets.setdefault(town.use("MineNotice", 0)[0][0][0], []).append(day)
            town.game.play(24)
        self.assertEqual(sheets, {"SIWorkingText": [9, 10, 11, *range(26, 32)], "SIVaultShortText": [*range(12, 22)],
                                  "SIAfterText": [22, 23, 24, 25]})
        self.assertGreater(town.branch["backlog"], 0)
        town.game.wait(24 * 40)
        town.carry("iron", -99, "ForgeBox")
        town.game.play(24 * 3)  # Swords are dear again, but the old strike has nothing to do with it
        self.assertGreater(town.branch["swordAt"], 100)
        self.assertEqual(town.use("MineNotice", 0)[0][0][0], "SIWorkingText")

    def test_clerk_tries_again_every_morning(self):
        """Mornings until the wages leave the box, as the account book counts them. 0 is this morning at eight."""
        town = Town(24 * 8 + 14)
        town.carry("gold", -10**9, "VaultBox")
        for hours, mornings in ((0, 1), (5, 0), (8, 1), (15, 0), (9, 1)):  # At 22, 3, 11, 2 and 11 o'clock
            town.game.play(hours)
            self.assertEqual(town.use("AccountBook", 7)[0][0][1].days, mornings)

    def test_robbing_the_takings_empties_the_strongbox(self):
        """Nobody touches the strongbox. It empties because nothing is paid in any more."""
        town, loot = Town(24 + 5), []
        while town.use("MineNotice", 0)[0][0][0] != "SIVaultShortText":
            loot.append(town.carry("gold", -10**9, "MineBox"))
            town.game.play(24)
            self.assertLess(len(loot), 16)
        self.assertEqual(loot, [170] * 7)
        self.assertEqual(town.use("AccountBook", 6, 1, 7)[0][1][1].missing, 0)
        # Brokk has it on record, at least what has gone since the last quiet payday
        self.assertGreaterEqual(town.game.read(town.quest, "MissingTakings"), sum(loot[-3:]))
        self.assertEqual(town.faults(), [])

    def test_a_busy_branch_says_so_and_serves_again_afterwards(self):
        town = self.town.copy()
        town.branch["busy"] = True
        self.assertEqual(town.use("AccountBook"), ([], ["Solveig is counting. Try again in a moment."]))
        self.assertEqual(town.use("OrderBook"), ([], ["The smith is busy. Try again in a moment."]))
        self.assertEqual(town.use("MineNotice"), ([], []))
        town.branch["busy"] = False
        self.assertEqual(len(town.use("AccountBook", 7)[0]), 1)

    def test_a_branch_that_gets_busy_while_a_page_is_open_moves_nothing(self):
        town = Town(24 * 8 + 14)
        town.carry("gold", -10**9, "VaultBox")
        town.game.play(24 * 12)  # Late swords, no iron, nobody who digs and an account, so every button has work to do
        town.use("AccountBook", 1, 1, 7)

        def busy(game):
            game.instance(game.find("SIBranchQuest"), "SIBranch")["busy"] = True

        def holdings(town):
            return town.totals(), town.branch["playerClaim"], *(town.held(name) for name in ("gold", "iron", "sword"))

        for name, buttons, leave, notice in (
                ("OrderBook", range(5), 6, "The smith is busy. Try again in a moment."),
                ("AccountBook", range(6), 7, "Solveig is counting. Try again in a moment.")):
            for button in buttons:
                free, later = town.copy(), town.copy()
                free.use(name, button, leave)
                self.assertNotEqual(holdings(free), holdings(town), (name, button))
                _, notices = later.use(name, (button, busy))
                self.assertEqual(notices, [notice] * 2, (name, button))  # For the button, then for the next page
                later.branch["busy"] = False
                self.assertEqual(holdings(later), holdings(town))
                self.assertEqual(later.faults(), [])

    def test_a_lost_conversation_ends_when_the_place_loads_again(self):
        town = self.town.copy()
        for name, script, leave in (("AccountBook", "SITeller", 7), ("OrderBook", "SIForgeBook", 6),
                                    ("MineNotice", "SINotice", 0)):
            town.game.instance(town.place(name), script).state = "Open"  # As after an error in the middle
            self.assertEqual(town.use(name), ([], []))
            town.game.tell(town.place(name), "OnLoad")
            town.game.settle()
            self.assertEqual(len(town.use(name, leave)[0]), 1)

    def test_first_visitor_opens_a_branch_that_did_not_start_by_itself(self):
        """The game may leave a quest of a new plugin asleep in an old save."""
        new_game = FakeGame.new_game

        def asleep(game):
            game.find("SIBranchQuest").running = False
            new_game(game)

        with patch.object(FakeGame, "new_game", asleep):
            town = Town()
        self.assertEqual((town.quest.running, town.held("gold", town.place("VaultBox"))), (False, 0))
        self.assertEqual(town.use("AccountBook", 7)[0][0][1].days, 1)
        self.assertEqual((town.quest.running, town.held("gold", town.place("VaultBox"))), (True, 1370))
        town.game.play(48)
        self.assertEqual(town.branch["paidDay"], 1)

    def test_only_the_player_is_served(self):
        town = self.town.copy()
        for name in ("AccountBook", "OrderBook", "MineNotice"):
            town.game.activate(town.place(name), town.place("VaultBox"))
            town.game.finish()
        self.assertEqual(len(town.game.shown), len(self.town.game.shown))

    def test_any_visits_agree_with_the_reference(self):
        """Random customers, honest and otherwise, over about three weeks each."""
        rolls = random.Random(11)
        book = [(n,) for n in range(6)] + [(6, 1), (6, 0, 0)]
        orders = [(n,) for n in range(5)] + [(5, 0)]
        for customer in range(25):
            town = self.town.copy()
            for _ in range(20):
                deed = rolls.randrange(6)
                if deed == 0:
                    presses = [button for _ in range(rolls.randrange(4)) for button in rolls.choice(book)]
                    pages, _ = town.use("AccountBook", *presses, 7)
                    self.assertEqual(pages[-1][1][:2], (town.held("gold"), town.branch["playerClaim"]))
                elif deed == 1:
                    presses = [button for _ in range(rolls.randrange(4)) for button in rolls.choice(orders)]
                    pages, _ = town.use("OrderBook", *presses, 6)
                    self.assertEqual(pages[-1][1][0], town.held("iron", town.place("ForgeBox")))
                elif deed == 2:
                    town.carry("gold", rolls.choice((-900, -300, 200)), rolls.choice(("VaultBox", "MineBox")))
                elif deed == 3:
                    town.carry(rolls.choice(("iron", "sword")), rolls.choice((-8, -2, 3)), "ForgeBox")
                elif deed == 4:
                    town.game.play(rolls.choice((0.3, 2, 9)))
                else:
                    town.game.wait(rolls.choice((1, 8, 24, 60)))
            self.assertEqual(town.faults(), [], f"customer {customer}")

    def test_strongroom_is_locked_again_after_a_visit(self):
        town = self.town.copy()
        gate = town.place("VaultDoor")
        self.assertTrue(gate.locked)
        for _ in range(2):
            town.game.activate(town.place("StreetDoor"))
            town.game.settle()
            gate.Lock(town.game, False)  # The visitor picks it, looks around and leaves
            gate.SetOpen(town.game, True)
            town.game.play(1)
            self.assertFalse(gate.locked)
            town.game.activate(town.place("ExitDoor"))
            town.game.settle()
            self.assertEqual((gate.locked, gate.opened), (True, False))

    def test_shelf_shows_the_stock_while_someone_is_near(self):
        town = self.town.copy()
        box, stacks = town.place("ForgeBox"), [town.place(name) for name in ("Stack1", "Stack2")]
        self.assertTrue(all(row.disabled for row in stacks))
        town.player.MoveTo(town.game, box)
        town.game.settle()
        self.assertEqual([row.disabled for row in stacks], [False, False])
        self.assertEqual(town.place("Blade1").disabled, town.branch["forgeSword"] < 1)
        town.carry("iron", 4 - town.held("iron", box), "ForgeBox")
        town.game.play(0.05)  # Nobody opened a book
        self.assertEqual([row.disabled for row in stacks], [False, True])
        town.player.cell = None
        town.game.play(0.05)
        self.assertNotIn((box, "OnUpdate"), town.game.timers)


if __name__ == "__main__":
    unittest.main()
