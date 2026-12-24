"""Synthetic commercial-bank stress tests, independent of game data and custody."""

import json
import unittest

from logistics import advance_shipments, dispatch
from payday import Payday, payday_report, run_payday


def column(report, key):
    return [row[key] for row in report["daily"]]


def pay(run, source, target, coins):
    """Move any coin for a reason that the bank, mine and forge never learn."""
    if coins:
        run.ledger.post(f"outside:{len(run.ledger.events)}", "outside", [(source, target, "coin", coins)])


class PaydayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.results = payday_report()

    def test_same_opening_and_four_day_targets(self):
        start = Payday().report()
        self.assertEqual((start["cash"], start["loans"], start["claims"], start["equity"]),
                         (1200, 4800, 5000, 1000))
        self.assertEqual(start["mine_claim"], 2000)
        for case, cash, shift, stocks, output in (
            ("normal", 1200, 1, [20] * 4, [5] * 4),
            ("one_load", 800, 1, [20] * 4, [5] * 4),
            ("two_loads", 400, 4, [10, 0, 0, 0], [5, 5, 0, 5]),
            ("rescue", 600, 1, [20] * 4, [5] * 4),
        ):
            result = self.results[case]
            with self.subTest(case=case):
                self.assertEqual((result["cash_before_payroll"], result["first_paid_shift"]),
                                 (cash, shift))
                self.assertEqual(column(result, "stock"), stocks)
                self.assertEqual(column(result, "made"), output)
                self.assertEqual(column(result, "sold"), output)
                self.assertEqual(result["physical_coin"], start["physical_coin"])
                self.assertEqual((result["mine_claim"], result["loans"]), (1400, 4200))

    def test_legitimate_withdrawal_has_same_real_effect_and_different_liabilities(self):
        theft, legal = self.results["two_loads"], self.results["withdrawal"]
        self.assertEqual(legal["daily"], theft["daily"])
        self.assertEqual(legal["cash_before_payroll"], 400)
        self.assertEqual((theft["depositor_claim"], theft["equity"]), (3000, 200))
        self.assertEqual((legal["depositor_claim"], legal["equity"]), (2200, 1000))
        self.assertEqual(Payday(withdrawal=800).ledger.balance("depositor"), 800)
        self.assertEqual(Payday(theft=800).ledger.balance("thief"), 800)

    def test_rescue_is_a_claim_and_payroll_is_all_or_nothing(self):
        run = Payday(theft=800, rescue=199)
        run.advance_to(24)
        book = run.ledger
        self.assertEqual((book.balance("vault"), book.balance("crew"), book.claim("mine")),
                         (599, 0, 2000))
        self.assertEqual((book.balance("rescue"), book.claim("rescue"), book.equity), (1, 199, 200))
        self.assertIn("Bring 1 to the branch", run.report()["daily"][0]["notice"])
        rescued = self.results["rescue"]
        self.assertEqual((rescued["rescue_claim"], rescued["claims"], rescued["equity"]),
                         (200, 4600, 200))
        self.assertEqual(column(rescued, "paid"), [True] * 4)

    def test_day_four_repayment_precedes_work_and_does_not_clear_backlog(self):
        run = Payday(theft=800)
        run.advance_to(78)
        book = run.ledger
        self.assertEqual((book.balance("borrower"), book.loan("borrower"), book.balance("vault")),
                         (600, 4800, 400))
        run.advance_to(79)
        self.assertEqual((book.balance("borrower"), book.loan("borrower"), book.balance("vault")),
                         (0, 4200, 1000))
        self.assertEqual((book.balance("crew"), book.balance("mine", "iron")), (0, 0))
        run.advance_to(80)
        self.assertEqual((book.balance("crew"), book.balance("mine", "iron")), (600, 10))
        self.assertEqual(run.report()["first_paid_shift"], 4)
        run.advance_to(96)
        self.assertEqual(column(run.report(), "delivered"), [0, 0, 0, 10])
        self.assertEqual(column(run.report(), "backlog"), [0, 0, 5, 5])
        self.assertEqual((book.balance("buyer", "sword"), book.balance("buyer")), (15, 7250))

    def test_missing_repayment_keeps_the_mine_closed_without_a_timer_reset(self):
        run = Payday(theft=800)
        run.ledger.post("expense", "expense", [("borrower", "depositor", "coin", 600)])
        run.advance_to(96)
        result = run.report()
        self.assertEqual((result["loans"], result["cash"], result["first_paid_shift"]),
                         (4800, 400, None))
        self.assertEqual(column(result, "made"), [5, 5, 0, 0])
        self.assertEqual(result["backlog"], 10)

    def test_paid_mine_during_three_day_halt_and_paid_replacement(self):
        halt = self.results["halt"]
        self.assertEqual(column(halt, "paid"), [True] * 4)
        self.assertEqual(column(halt, "stock"), [10, 0, 0, 0])
        self.assertEqual(column(halt, "bid"), [20] * 4)
        self.assertEqual(column(halt, "made"), [5, 5, 0, 5])
        run = Payday(halt_days=(1, 2, 3), replacement_day=3)
        run.advance_to(96)
        self.assertEqual(column(run.report(), "made"), [5] * 4)
        self.assertEqual(column(run.report(), "replacement"), [0, 0, 20, 0])
        self.assertEqual(run.ledger.inventory("courier"), {"coin": 400})
        self.assertEqual(run.ledger.inventory("mine"), {"coin": 200, "iron": 30})
        self.assertEqual(run.ledger.balance("forge"), 400 - 400 - 200 + 20 * 50)

    def test_borrower_repays_what_it_holds_up_to_one_instalment(self):
        for held, paid, first, cash in ((0, 0, None, 400), (199, 199, None, 599), (200, 200, 4, 0),
                                        (250, 250, 4, 50), (900, 600, 4, 400)):
            with self.subTest(held=held):
                run = Payday(theft=800)
                pay(run, "borrower", "depositor", 600)
                pay(run, "buyer", "borrower", held)
                run.advance_to(96)
                book, report = run.ledger, run.report()
                self.assertEqual((book.loan("borrower"), book.balance("borrower")),
                                 (4800 - paid, held - paid))
                self.assertEqual((report["first_paid_shift"], report["cash"]), (first, cash))

    def test_borrower_is_asked_once_and_never_for_more_than_it_owes(self):
        run = Payday()
        pay(run, "buyer", "borrower", 4500)
        run.ledger.post("early", "repayment", [("borrower", "vault", "coin", 4500)],
                        loans={"borrower": -4500})
        run.advance_to(96)
        self.assertEqual((run.ledger.loan("borrower"), run.ledger.balance("borrower")), (0, 300))
        # Coin that reaches a borrower after day four stays there. This trial has a single instalment.
        run = Payday()
        pay(run, "borrower", "depositor", 350)
        run.advance_to(100)
        pay(run, "depositor", "borrower", 300)
        run.advance_to(720)
        self.assertEqual((run.ledger.loan("borrower"), run.ledger.balance("borrower")), (4550, 300))

    def test_full_vault_cannot_pay_the_crew_of_a_mine_with_too_little_on_deposit(self):
        # Closed roads leave the mine's 2,000 deposit to cover three payrolls. Day 13 needs a fourth.
        # When the vault is empty as well, the notice still names the mine's own account.
        for cash, sales, notice in ((0, 0, "Mine account short 400 for payroll."),
                                    (3000, 0, "Mine account short 400 for payroll."),
                                    (3000, 399, "Mine account short 1 for payroll."),
                                    (3000, 400, "Crew paid through day 16.")):
            with self.subTest(cash=cash, sales=sales):
                run = Payday(halt_days=range(1, 31))
                run.advance_to(240)
                pay(run, "buyer", "vault", cash)
                pay(run, "buyer", "mine", sales)
                run.advance_to(13 * 24)
                report = run.report()
                last = report["daily"][-1]
                self.assertEqual((last["shift_cash"], last["shift_claim"]), (cash + sales, 200 + sales))
                self.assertEqual(column(report, "paid"), [True] * 12 + [sales == 400])
                self.assertIn(notice, last["notice"])

    def test_smith_quotes_once_and_buys_from_the_mine_before_the_courier(self):
        # Day two opens with 10 iron at the forge, so both sellers are offered 20.
        for purse, mined, carried in ((650, 10, 20), (500, 10, 15), (219, 10, 0), (199, 9, 0), (19, 0, 0)):
            with self.subTest(purse=purse):
                run = Payday(halt_days=(1,), replacement_day=2)
                run.advance_to(24)
                book = run.ledger
                self.assertEqual(book.inventory("forge"), {"coin": 650, "iron": 10})
                pay(run, "forge", "depositor", 650 - purse)
                run.advance_to(36)
                self.assertEqual((book.balance("mine"), book.balance("courier")), (20 * mined, 20 * carried))
                self.assertEqual(book.balance("forge"), purse - 20 * (mined + carried))
                self.assertEqual(book.balance("forge", "iron"), 10 + mined + carried)

    def test_overdue_swords_are_forged_but_only_paid_ones_reach_the_buyer(self):
        # Day four opens with five swords overdue. The new shift brings enough iron for five more.
        for purse, ordered, sold in ((500, 5, 5), (350, 2, 5), (100, 0, 2), (40, 0, 0)):
            with self.subTest(purse=purse):
                run = Payday(theft=800)
                run.advance_to(73)
                book = run.ledger
                pay(run, "buyer", "depositor", book.balance("buyer") - purse)
                run.advance_to(96)
                row = run.report()["daily"][-1]
                self.assertEqual((row["ordered"], row["made"], row["sold"], row["backlog"]),
                                 (ordered, 5, sold, 5 + ordered - sold))
                self.assertEqual((book.balance("forge", "sword"), book.balance("buyer")),
                                 (5 - sold, purse - 50 * sold))
        # The last smith holds five unpaid swords and makes no more. Once coin returns the order clears.
        run.advance_to(120)
        pay(run, "depositor", "buyer", 1000)
        run.advance_to(144)
        self.assertEqual([[row[key] for key in ("ordered", "made", "sold", "backlog")]
                          for row in run.report()["daily"][4:]], [[0, 0, 0, 5], [5, 5, 10, 0]])

    def test_insufficient_forge_cash_leaves_undelivered_iron_at_mine(self):
        run = Payday()
        run.ledger.post("expense", "expense", [("forge", "depositor", "coin", 400)])
        run.advance_to(24)
        self.assertEqual(run.ledger.inventory("mine"), {"iron": 10})
        row, = run.report()["daily"]
        self.assertEqual((row["delivered"], row["stock"], row["made"]), (0, 10, 5))

    def test_buyer_can_only_order_whole_swords_with_remaining_budget(self):
        run = Payday()
        run.ledger.post("expense", "expense", [("buyer", "depositor", "coin", 7851)])
        run.advance_to(48)
        for key in ("ordered", "made", "sold"):
            self.assertEqual(column(run.report(), key), [2, 0])
        self.assertEqual(run.ledger.balance("buyer"), 49)
        self.assertEqual(run.report()["backlog"], 0)

    def test_paid_shifts_can_only_move_existing_iron(self):
        run = Payday(extra_holders=("reserve",))
        run.ledger.post("reserve", "reserve", [("seam", "reserve", "iron", 316)])
        run.advance_to(48)
        self.assertEqual(column(run.report(), "paid"), [True, True])
        self.assertEqual(column(run.report(), "delivered"), [4, 0])
        self.assertEqual(column(run.report(), "stock"), [14, 4])

    def test_early_save_reload_and_repeated_wait(self):
        run = Payday(theft=800)
        early = run.to_json()
        run.advance_to(79)
        partial = run.to_json()
        run.advance_to(96)
        final = run.to_json()
        run.advance_to(96)
        self.assertEqual(run.to_json(), final)
        for snapshot, hour in ((early, 0), (partial, 79), (final, 96)):
            branch = Payday.from_json(snapshot)
            self.assertEqual(branch.ledger.hour, hour)
            branch.advance_to(96)
            self.assertEqual(branch.to_json(), final)
            self.assertEqual(branch.report(), self.results["two_loads"])

    def test_outside_clock_moves_are_refused_and_no_event_is_lost(self):
        # A shift, noon sale, close, loan payment and whole day. Nothing is due at 31, but freight could be.
        for hour, later in ((0, 8), (11, 12), (17, 18), (78, 79), (24, 48), (30, 31)):
            with self.subTest(hour=hour, later=later):
                run = Payday(theft=800)
                if hour:
                    run.advance_to(hour)
                before = run.to_json()
                note = dict(id="note", kind="notice", transfers=[], claims={}, loans={}, note="Late",
                            craft=None, hour=later)
                for skip in (lambda: run.ledger.advance_to(later), lambda: run.ledger.replay(note),
                             lambda: advance_shipments(run.ledger, later)):
                    with self.assertRaisesRegex(ValueError, "schedule"):
                        skip()
                    self.assertEqual(run.to_json(), before)
                run.advance_to(96)
                self.assertEqual(run.report(), self.results["two_loads"])

    def test_waiting_longer_cannot_step_over_a_failed_action(self):
        def blocked():
            """Booking the crew's empty purse as a cart makes the first payroll impossible."""
            run = Payday()
            dispatch(run.ledger, "cart", "courier", "crew", "forge", "iron", 5, 5, 30)
            return run

        class Overslept(Payday):
            """A rival who waits for day four before answering on day two."""
            def _fill_backlog(self, day, backlog):
                if day == 2:
                    advance_shipments(self.ledger, 90)
                return 0

        class Refused(Payday):
            """An owner's decision fails between two scheduled hours. Town makes its decisions this way."""
            def _advance_clock(self, hour):
                if self.ledger.hour < 45 <= hour:
                    super()._advance_clock(45)
                    raise ValueError("no such account")
                super()._advance_clock(hour)

        for start, failing, cause, closed in ((blocked, 8, "in transit", []),
                                              (Overslept, 42, "schedule", [1]),
                                              (Refused, 45, "no such account", [1, 2])):
            for target in (failing, 720):
                with self.subTest(cause=cause, target=target):
                    run = start()
                    run.advance_to(failing - 1)
                    with self.assertRaisesRegex(ValueError, cause):
                        run.advance_to(target)
                    stopped = run.to_json()
                    with self.assertRaisesRegex(ValueError, "schedule"):
                        run.ledger.advance_to(failing + 1)
                    for hour in (failing, failing + 1, 720):
                        with self.assertRaisesRegex(ValueError, f"hour {failing} failed.*earlier save"):
                            run.advance_to(hour)
                    self.assertEqual(run.to_json(), stopped)
                    self.assertEqual(column(run.report(), "day"), closed)

    def test_recovered_cash_in_transit_only_counts_if_it_arrives_by_payroll(self):
        for arrival, expected in ((8, 1), (9, 2)):
            with self.subTest(arrival=arrival):
                run = Payday(theft=800, extra_holders=("wagon",))
                dispatch(run.ledger, "recovered", "thief", "wagon", "vault", "coin",
                         200, 200, arrival)
                run.advance_to(7)
                branch = Payday.from_json(run.to_json())
                self.assertEqual(branch.ledger.balance("wagon"), 200)
                branch.advance_to(96)
                self.assertEqual(branch.report()["first_paid_shift"], expected)
                self.assertEqual(branch.ledger.balance("wagon"), 0)
                self.assertEqual(Payday.from_json(branch.to_json()).report(), branch.report())

    def test_normal_and_recovering_month_conserve_cash_and_materials(self):
        for case, options, sales in (("month", {}, 150),
                                     ("disrupted_month", dict(theft=800, replacement_day=5), 145)):
            run = Payday(**options)
            book = run.ledger
            cash, iron = book.total(), book.total("iron")
            for day in range(1, 31):
                run.advance_to(day * 24)
                self.assertEqual(book.total(), cash)
                self.assertEqual(book.total("iron") + 2 * book.total("sword"), iron)
            self.assertEqual(run.report(), self.results[case])
            self.assertEqual(book.balance("buyer", "sword"), sales)
            self.assertEqual(book.balance("crew"), 8 * 600)
            self.assertEqual(book.balance("forge", "iron"), 20)
            self.assertEqual(column(run.report(), "bid")[4:], [15] * 26)
            self.assertEqual(column(run.report(), "made")[3:], [5] * 27)
            self.assertEqual(run.report()["backlog"], 150 - sales)
            self.assertEqual(Payday.from_json(run.to_json()).to_json(), run.to_json())

    def test_rejects_changed_schedule_even_when_ledger_still_balances(self):
        run = Payday(theft=800)
        run.advance_to(72)
        with self.assertRaises(ValueError):
            Payday.from_json(run.to_json().replace('"hour":72', '"hour":0,"hour":72'))
        raw = json.loads(run.to_json())
        raw["ledger"]["events"].pop()
        with self.assertRaises(ValueError):
            Payday.from_json(json.dumps(raw))
        raw = json.loads(run.to_json())
        raw["plan"]["theft"] = 799
        with self.assertRaises(ValueError):
            Payday.from_json(json.dumps(raw))

    def test_bad_inputs_and_reversed_clock(self):
        for options in (dict(days=31), dict(theft=True), dict(theft=1201), dict(withdrawal=1.5),
                        dict(rescue=201), dict(halt_days=[0]), dict(replacement_day=True),
                        dict(extra_holders=["vault"])):
            with self.subTest(options=options), self.assertRaises(ValueError):
                run_payday(**options)
        run = Payday()
        run.advance_to(48)
        before = run.to_json()
        for hour in (47, 721, 49.5):
            with self.assertRaises(ValueError):
                run.advance_to(hour)
            self.assertEqual(run.to_json(), before)
