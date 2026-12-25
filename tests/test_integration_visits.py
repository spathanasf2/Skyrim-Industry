"""Visitors who read, press buttons, steal and interrupt. Without the Creation Kit these tests are skipped."""

from fractions import Fraction
import random
import unittest
from unittest.mock import patch

from integration import journal
from integration.fake_game import FakeGame
from tests.small_town import Town, setUpModule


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
        self.assertEqual(notices, ["The strongbox is short. The branch still owes you 100."])
        self.assertEqual(town.faults(), [])

    def test_stealing_back_a_deposit_does_not_multiply_it(self):
        """The branch owns 1,000 itself. Whatever is missing beyond that stays unpaid in the account."""
        town = self.town.copy()
        town.game.play(24 * 3)  # The day before a payday, with more than 1,000 in the box
        for _ in range(5):
            town.use("AccountBook", 1, 1, 7)
            town.carry("gold", -1000, "VaultBox")
        pages, _ = town.use("AccountBook", 6, 1, 7)
        self.assertEqual((pages[1][1].own, pages[1][1].missing), (-4000, 5000))
        pages, notices = town.use("AccountBook", 5, 7)
        self.assertEqual(town.held("gold"), 5000 + 1000)  # Everything the player ever had, and the branch's own
        self.assertEqual(notices, ["The branch has lost too much coin to pay more now. It still owes you 4000."])
        self.assertEqual(town.use("OrderBook", 3, 7)[1], ["The branch cannot pay the smith for you now."])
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
        self.assertEqual((report.own, report.missing), (1000 - 250, 250))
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
            pages = town.use("AccountBook", 6, 1, 7)[0][1], *town.use("OrderBook", 7)[0], *town.use("MineNotice", 0)[0]
            return [page.missing for _, page in pages]

        for name, box in (("gold", "VaultBox"), ("gold", "MineBox"), ("iron", "ForgeBox"), ("sword", "ForgeBox")):
            town.carry(name, 9, box)
            self.assertEqual(missing(), [0, 0, 0])
            town.carry(name, -9, box)
            self.assertEqual(missing(), [0, 0, 0])
        town.carry("iron", -4, "ForgeBox")
        self.assertEqual(town.use("OrderBook", 7)[0][0][1].missing, 4)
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
        for name, leave in (("AccountBook", 7), ("OrderBook", 7), ("MineNotice", 0)):
            town = self.town.copy()
            town.game.choices.append(leave)
            for _ in range(3):
                town.game.activate(town.place(name))
            town.game.finish()
            self.assertEqual(len(town.game.shown) - len(self.town.game.shown), 1, name)
            self.assertEqual(len(town.use(name, leave)[0]), 1)  # And it opens again

    def test_order_book(self):
        town = self.town.copy()
        pages, notices = town.use("OrderBook", 1, 2, 6, 0, 7)
        self.assertEqual([name for name, _ in pages], ["SIOrdersText"] * 3 + ["SIWorkingText", "SIOrdersText"])
        self.assertEqual({(page.iron, page.bid, page.missing) for name, page in pages if name == "SIOrdersText"},
                         {(20, 17, 0)})
        self.assertEqual(notices, ["The smith has enough iron. He buys from you when he has fewer than twenty ingots."])
        self.assertEqual(town.held("sword"), 10)
        self.assertEqual(town.faults(), [])

    def test_smith_keeps_room_for_the_mine_while_it_delivers(self):
        def sold(town, button):
            town.carry("iron", -99, "ForgeBox")
            purse = town.held("gold")
            pages, notices = town.use("OrderBook", button, 7)
            self.assertEqual((pages[0][1].iron, pages[0][1].bid, notices), (0, 20, []))
            self.assertEqual(town.held("gold") - purse, 20 * pages[1][1].iron)
            self.assertEqual(town.faults(), [])
            return pages[1][1].iron

        self.assertEqual(sold(self.town.copy(), 0), 5)
        # He could pay for more, but the mine delivers at noon
        rich = self.town.copy()
        for _ in range(2):
            rich.use("OrderBook", 2, 7)
        self.assertEqual(sold(rich, 1), 20)
        rich.game.play(24 * 3 + 12)
        rich.carry("gold", -10**9, "VaultBox")
        rich.game.play(12)  # Nobody digs, so he fills his store
        pages, notices = rich.use("OrderBook", 1, 7)
        self.assertEqual([page.iron for _, page in pages], [20, 20])
        self.assertEqual(notices, ["The smith has enough iron. He buys from you when he has fewer than twenty ingots."])
        rich.carry("iron", -6, "ForgeBox")
        pages, _ = rich.use("OrderBook", 1, 7)
        self.assertEqual(pages[0][1].iron, 14)
        self.assertGreater(pages[1][1].iron, 20)

    def test_trading_every_day_does_not_stop_the_mine(self):
        """One sword bought and iron sold each evening once shut the mine within nine days."""
        town = self.town.copy()
        town.game.play(9)
        for _ in range(25):
            town.use("OrderBook", 2, 1, 7)
            town.game.play(24)
            self.assertEqual(town.use("MineNotice", 0)[0][0][0], "SIWorkingText")
        self.assertEqual(town.faults(), [])

    def test_deposit_that_saves_a_payday_comes_back_in_full(self):
        """The branch first owes more than it owns. The mine's profit makes up for it."""
        town = Town(24 * 8 + 14)  # The evening before a payday
        purse = town.held("gold")
        loot = town.carry("gold", -10**9, "VaultBox")
        town.use("AccountBook", 1, 0, 7)
        self.assertGreater(town.held("gold"), purse)
        town.game.play(12)
        for _ in range(12):
            town.game.wait(24 * 8)  # Always just after a payday, when a withdrawal hurts nobody
            town.use("AccountBook", 5, 7)
        self.assertEqual(town.held("gold") - purse, loot)
        self.assertEqual(town.branch["strikeLost"], 0)
        self.assertEqual(town.faults(), [])

    def test_sword_can_be_paid_from_the_account(self):
        """The coin goes from the strongbox to the smith. The player never carries it."""
        town = self.town.copy()
        _, notices = town.use("OrderBook", 3, 7)
        self.assertEqual(notices, ["Your account does not cover one."])
        town.use("AccountBook", 0, 7)
        purse, box, smith = town.held("gold"), town.held("gold", town.place("VaultBox")), town.branch["forge"]
        _, notices = town.use("OrderBook", 3, 3, 7)
        self.assertEqual(notices, ["Your account does not cover one."])
        self.assertEqual((town.held("sword"), town.held("gold"), town.branch["playerClaim"]), (10, purse, 40))
        self.assertEqual((town.held("gold", town.place("VaultBox")), town.branch["forge"]), (box - 60, smith + 60))
        self.assertEqual(town.faults(), [])

    def test_order_book_lists_the_last_order_and_two_days_of_work(self):
        self.assertEqual(Town(2).use("OrderBook", 7)[0][0][1][-3:], (5, 5, 5))  # Ordinary days before the first
        town = self.town.copy()
        town.game.play(3)
        town.carry("iron", -99, "ForgeBox")
        for hours in (4, 4, 5, 24, 24, 24):
            days = journal.days(journal.rows("\n".join(town.journal())))["town"]
            pages, _ = town.use("OrderBook", 7)
            self.assertEqual(list(pages[0][1][-3:]), [days[-1]["ordered"], days[-2]["made"], days[-1]["made"]])
            town.game.play(hours)
        self.assertLess(min(day["made"] for day in days), 5)

    def test_order_book_shows_that_the_captain_has_run_out_of_coin(self):
        """Such a town has no late swords and ordinary prices. Only the order gives it away."""
        town = self.town.copy()
        town.branch["town"], town.branch["buyer"] = town.branch["town"] + town.branch["buyer"] - 160, 160
        town.game.play(8)
        page = town.use("OrderBook", 7)[0][0][1]
        self.assertEqual((page.ordered, page.late), (3, 0))

    def test_late_swords_are_paid_to_whoever_brings_them(self):
        town = self.town.copy()
        town.game.play(3)
        town.carry("iron", -99, "ForgeBox")  # After the noon delivery, so nothing can be made this evening
        town.carry("sword", -99, "ForgeBox")
        town.game.play(7)
        owed = town.branch["backlog"]
        self.assertEqual(owed, 5)
        purse = town.held("gold")
        pages, _ = town.use("OrderBook", 4, 5, 7)
        self.assertEqual([page.late for _, page in pages], [5, 4, 0])
        self.assertEqual(town.held("gold") - purse, 250)
        self.assertEqual(town.faults(), [])

    def test_notice_names_the_reason(self):
        fresh = Town(1)
        self.assertEqual(fresh.use("MineNotice", 0)[0], [("SIOpeningText", ())])
        town = self.town.copy()
        self.assertEqual(town.use("MineNotice", 0)[0][0][0], "SIWorkingText")
        town.game.play(24 * 3)  # Day 8, the evening before payday at the latest
        town.carry("gold", -10**9, "VaultBox")
        town.game.play(24)
        name, page = town.use("MineNotice", 0)[0][0]
        self.assertEqual(name, "SIVaultShortText")
        self.assertEqual(page, (9, 430, 170))  # The takings of the evening arrived too late
        self.assertEqual(town.use("AccountBook", 7)[0][0][1].days, 1)  # The clerk tries again tomorrow
        town.game.play(21)
        self.assertEqual(town.use("AccountBook", 7)[0][0][1].days, 0)  # That is this morning at eight

    def test_smithy_names_the_cause_for_as_long_as_swords_are_late(self):
        town = Town(24 * 8 + 14)
        town.carry("gold", -10**9, "VaultBox")
        late, told = 0, set()
        for _ in range(100):
            town.game.play(4)
            orders, (name, page) = town.use("OrderBook", 7)[0][0][1], town.use("MineNotice", 0)[0][0]
            if orders.late:
                late += 1
                told.add((name, getattr(page, "strike", 9), page.short))
        self.assertGreater(late, 60)
        self.assertEqual(told, {("SIVaultShortText", 9, 600), ("SIAfterText", 9, 600)})
        self.assertEqual(name, "SIWorkingText")
        town.game.wait(24 * 20)
        town.carry("iron", -99, "ForgeBox")
        town.game.play(16)
        town.carry("iron", -99, "ForgeBox")
        town.game.play(8)  # Late swords again, but the old strike has nothing to do with them
        self.assertGreater(town.use("OrderBook", 7)[0][0][1].late, 0)
        self.assertEqual(town.use("MineNotice", 0)[0][0][0], "SIWorkingText")

    def test_notice_tells_who_paid_the_wages(self):
        town = Town(24 * 8 + 14)
        town.carry("gold", -10**9, "VaultBox")
        town.game.play(24 * 4 + 12)
        name, page = town.use("MineNotice", 0)[0][0]
        self.assertEqual((name, page), ("SIAfterText", (13, 9, 600, 4, 600, 10, 4, 0)))

    def test_what_is_missing_from_each_box_is_written_beside_it(self):
        town = self.town.copy()
        town.game.play(3)
        coins, ingots = town.carry("gold", -100, "MineBox"), town.carry("iron", -12, "ForgeBox")
        self.assertEqual((coins, ingots), (100, 12))
        self.assertEqual(town.use("MineNotice", 0)[0][0][1].missing, 100)
        self.assertEqual(town.use("OrderBook", 7)[0][0][1].missing, 12)
        town.carry("iron", 5, "ForgeBox")
        self.assertEqual(town.use("OrderBook", 7)[0][0][1].missing, 7)
        self.assertEqual(town.use("AccountBook", 6, 1, 7)[0][1][1].missing, 0)
        self.assertEqual(town.faults(), [])

    def test_robbing_the_takings_empties_the_strongbox(self):
        """Nobody touches the strongbox. It empties because nothing is paid in any more."""
        town, loot = Town(24 + 5), []
        while len(loot) < 16:
            loot.append(town.carry("gold", -10**9, "MineBox"))
            town.game.play(24)
            name, numbers = town.use("MineNotice", 0)[0][0]
            if name == "SIVaultShortText":
                break
        self.assertEqual(name, "SIVaultShortText")
        self.assertGreater(len(loot), 5)
        self.assertEqual(set(loot), {170})
        self.assertEqual(numbers.box, town.held("gold", town.place("VaultBox")))
        self.assertEqual(town.use("AccountBook", 6, 1, 7)[0][1][1].missing, 0)
        town.game.play(24 * 4)
        self.assertEqual(town.use("MineNotice", 0)[0][0][1].missing, sum(loot))  # Here it is on record
        self.assertEqual(town.faults(), [])

    def test_a_busy_branch_says_so_and_serves_again_afterwards(self):
        town = self.town.copy()
        town.branch["busy"] = True
        self.assertEqual(town.use("AccountBook"), ([], ["The clerk is busy. Try again in a moment."]))
        self.assertEqual(town.use("OrderBook"), ([], ["The smith is busy. Try again in a moment."]))
        self.assertEqual(town.use("MineNotice"), ([], []))
        town.branch["busy"] = False
        self.assertEqual(len(town.use("AccountBook", 7)[0]), 1)

    def test_a_branch_that_gets_busy_while_a_page_is_open_moves_nothing(self):
        town = self.town.copy()
        town.game.play(3)
        town.carry("iron", -99, "ForgeBox")
        town.game.play(7)  # Late swords, a smith without iron and an account, so that every button has work to do
        town.use("AccountBook", 1, 7)

        def busy(game):
            game.instance(game.find("SIBranchQuest"), "SIBranch")["busy"] = True

        for name, buttons, notice in (("OrderBook", range(6), "The smith is busy. Try again in a moment."),
                                      ("AccountBook", range(6), "The clerk is busy. Try again in a moment.")):
            for button in buttons:
                later = town.copy()
                before = later.totals(), later.held("gold"), later.held("iron"), later.held("sword")
                _, notices = later.use(name, (button, busy))
                self.assertEqual(notices, [notice] * 2, (name, button))  # For the button, then for the next page
                later.branch["busy"] = False
                self.assertEqual((later.totals(), later.held("gold"), later.held("iron"), later.held("sword")), before)
                self.assertEqual(later.faults(), [])

    def test_a_lost_conversation_ends_when_the_place_loads_again(self):
        town = self.town.copy()
        for name, script, leave in (("AccountBook", "SITeller", 7), ("OrderBook", "SIForgeBook", 7),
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
        orders = [(n,) for n in range(6)] + [(6, 0)]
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
                    pages, _ = town.use("OrderBook", *presses, 7)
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
