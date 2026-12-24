"""Synthetic commercial banks with separate books and one physical ledger."""

import json
import random
import unittest

from banking import Banking, bank_report, owner_run, rival_run
from logistics import dispatch, intercept


def in_transit():
    run = Banking()
    run.decide("in", "deposit", "bridge", "player", 200)
    run.decide("east", "send", "bridge", "citadel", "player", 200)
    return run


class BankingTests(unittest.TestCase):
    def test_extra_holdings_are_distinct_detached_and_checked_again_on_reload(self):
        extras = {"quarry": {"coin": 40, "stone": 2}, "cart": {}}
        run = Banking(extra_stock=extras)
        extras["quarry"]["coin"] = 200
        extras.clear()
        run.decide("in", "deposit", "bridge", "player", 200)
        loaded = Banking.from_json(run.to_json())
        self.assertEqual(loaded.ledger.inventory("quarry"), {"coin": 40, "stone": 2})
        self.assertEqual(loaded.ledger.inventory("cart"), {})
        self.assertEqual(loaded.report()["physical_coin"], 1480)
        self.assertEqual(loaded.to_json(), run.to_json())
        for bad in ({"bridge": {}}, {"cave": {}}, {"wagon:bridge": {}}, {"player": {}},
                    {"cart": {"coin": -1}}, {"cart": {"stone": False}}, {"cart": []}, []):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                Banking(extra_stock=bad)
        raw = json.loads(run.to_json())
        raw["extra_stock"]["quarry"]["stone"] = 3
        with self.assertRaises(ValueError):
            Banking.from_json(json.dumps(raw))

    def test_one_clock_settles_external_freight_without_a_bank_credit(self):
        run = Banking(extra_stock={"quarry": {"stone": 9}, "cart": {}, "buyer": {}, "raiders": {}})
        dispatch(run.ledger, "stone", "quarry", "cart", "buyer", "stone", 9, 9, 12)
        run.decide("in", "deposit", "bridge", "player", 200)
        before = run.to_json()
        with self.assertRaises(ValueError):
            run.decide("stone", "send", "bridge", "citadel", "player", 200)
        with self.assertRaises(ValueError):
            run.decide("wrong", "loss", "stone", 1)
        self.assertEqual(run.to_json(), before)
        run.decide("east", "send", "bridge", "citadel", "player", 200)
        run.advance_to(11)
        intercept(run.ledger, "stone", "raid", "raiders", 3)
        run.decide("ambush", "loss", "east", 4)
        self.assertEqual(set(run.report()["shipments"]), {"east"})
        run.advance_to(12)
        run.advance_to(24)
        self.assertEqual(run.ledger.inventory("buyer"), {"stone": 6})
        self.assertEqual(run.ledger.inventory("raiders"), {"stone": 3})
        self.assertEqual(run.report()["banks"]["citadel"]["accounts"], {"player": 194})
        self.assertEqual(run.report()["shipments"]["east"]["credited"], 194)
        self.assertEqual((run.ledger.total("stone"), run.ledger.total()), (9, 1440))
        # This clock delivered both loads. Only the enclosing model can replay both orders.
        with self.assertRaises(ValueError):
            Banking.from_json(run.to_json())

    def test_malformed_cancelled_terms_cannot_consume_a_decision_id_or_survive_reload(self):
        run = Banking()
        start = run.to_json()
        for terms in (("deposit",), ("withdraw", "bridge", "player", "lots"),
                      ("send", "bridge", "citadel", "mine", -3), ("lend", "bridge", "cave", 1),
                      ("raid", "bridge", False), ("deposit", "bridge", "player", 100, 10)):
            for cancel in (True, False):
                with self.subTest(terms=terms, cancel=cancel), self.assertRaises(ValueError):
                    run.decide("request", *terms, cancel=cancel)
                self.assertEqual(run.to_json(), start)
        self.assertEqual(run.decide("request", "deposit", "bridge", "player", 501, cancel=True),
                         "cancelled")
        raw = json.loads(run.to_json())
        raw["ledger"]["events"][0]["note"] = json.dumps(["deposit", [], True])
        with self.assertRaises(ValueError):
            Banking.from_json(json.dumps(raw))

    def test_money_sent_before_a_default_arrives_after_the_cave_loses_its_staff(self):
        run = Banking()
        run.decide("open", "open", 21)
        run.decide("in", "deposit", "cave", "mine", 400)
        run.decide("loan", "lend", "cave", "mill", 401)
        run.advance_to(20)
        run.decide("cash", "deposit", "bridge", "player", 200)
        run.decide("road", "send", "bridge", "cave", "player", 200)
        run.decide("wages", "pay_crew", "mill", 461)
        run.decide("bad", "default", "cave", "mill")
        run.advance_to(24)
        self.assertIsNone(run.report()["next_payday"])
        run.decide("loss", "loss", "road", 50)
        run = Banking.from_json(run.to_json())
        self.assertEqual(run.decide("wait", "withdraw", "cave", "player", 1), "account_short")
        run.advance_to(32)
        cave = run.report()["banks"]["cave"]
        self.assertEqual((cave["cash"], cave["claims"], cave["equity"]), (148, 548, -400))
        self.assertEqual(run.decide("redeem", "withdraw", "cave", "player", 148), "withdrawn")
        self.assertEqual(run.decide("unpaid", "withdraw", "cave", "mine", 400), "vault_short")
        self.assertEqual(run.report()["banks"]["cave"]["accounts"], {"mine": 400})
        self.assertEqual((run.ledger.balance("bandit"), run.ledger.total()), (50, 1440))
        self.assertEqual(Banking.from_json(run.to_json()).to_json(), run.to_json())

    def test_repeated_remittances_reconcile_each_sender_across_losses_and_reloads(self):
        rng = random.Random(481)
        run = Banking()
        accounts = {"bridge": {"mine": 400, "player": 500}, "citadel": {"caravan": 200}}
        fees = {"bridge": 0, "citadel": 0}
        stolen = 0
        for bank, balances in accounts.items():
            for sender, coins in balances.items():
                run.decide(sender, "deposit", bank, sender, coins)
        for step in range(24):
            available = [(bank, who, balance) for bank, balances in accounts.items()
                         for who, balance in balances.items() if balance > 6]
            source, sender, balance = rng.choice(available)
            target, fee, hours = (("citadel", 1 if sender == "mine" else 2, 12)
                                  if source == "bridge" else
                                  ("bridge", 5 if sender == "caravan" else 6, 6))
            gross = rng.randint(fee + 1, balance)
            loss = rng.randint(0, min(5, gross - fee))
            key = f"send:{step}"
            request = (key, "send", source, target, sender, gross)
            run.decide(*request)
            fees[source] += fee
            accounts[source][sender] -= gross
            run.advance_to(run.ledger.hour + hours - 1)
            if loss:
                run.decide(f"theft:{step}", "loss", key, loss)
                stolen += loss
            if step % 5 == 0:
                run = Banking.from_json(run.to_json())
            received = gross - fee - loss
            self.assertEqual(run.ledger.balance(f"wagon:{source}"), received)
            run.advance_to(run.ledger.hour + 1)
            accounts[target][sender] = accounts[target].get(sender, 0) + received
            self.assertEqual(run.decide(*request), "sent")
            for bank, balances in accounts.items():
                actual = run.report()["banks"][bank]
                self.assertEqual(actual["accounts"], {k: v for k, v in balances.items() if v})
                self.assertEqual(actual["profit"], fees[bank])
            self.assertEqual((run.ledger.balance("bandit"), run.ledger.total()), (stolen, 1440))

    def test_local_order_depends_on_both_fee_and_actual_arrival(self):
        for source, fee, hours, good, price, margin in (
            ("bridge", 2, 12, "sword", 195, 3), ("citadel", 6, 6, "timber", 190, 4)
        ):
            stayed = rival_run(source, move=False)
            self.assertEqual(stayed["banks"][source]["accounts"], {"player": 200})
            self.assertEqual((stayed["sale"], stayed["seller_paid"]), ("account_short", 0))
            for loss in (0, margin, margin + 1, 200 - fee):
                with self.subTest(source=source, loss=loss):
                    result = rival_run(source, lost=loss)
                    order = result["shipments"]["order"]
                    received = 200 - fee - loss
                    paid = price if loss <= margin else 0
                    self.assertEqual(result["early"], "account_short")
                    self.assertEqual((order["fee"], order["due"], order["credited"]),
                                     (fee, hours, received))
                    self.assertEqual((result["seller_paid"], result["player"].get(good, 0)),
                                     (paid, int(bool(paid))))
                    self.assertEqual(result["banks"][result["target"]]["claims"], received - paid)
                    self.assertEqual((result["bandit"], result["physical_coin"]), (loss, 1440))

    def test_one_shared_customer_keeps_two_accounts_and_separate_loan_books(self):
        run = Banking()
        for bank in ("bridge", "citadel"):
            run.decide(f"in-{bank}", "deposit", bank, "mine", 200)
            run.decide(f"loan-{bank}", "lend", bank, "mill", 150)
        run.decide("paid", "repay", "citadel", "mill")
        self.assertEqual(run.decide("request", "withdraw", "bridge", "mine", 200), "vault_short")
        self.assertEqual(run.decide("other", "withdraw", "citadel", "mine", 200), "withdrawn")
        banks = Banking.from_json(run.to_json()).report()["banks"]
        self.assertEqual((banks["bridge"]["accounts"], banks["bridge"]["loans"]),
                         ({"mine": 200}, {"mill": 150}))
        self.assertEqual((banks["citadel"]["claims"], banks["citadel"]["principal"]), (0, 0))
        self.assertEqual((banks["bridge"]["profit"], banks["citadel"]["profit"]), (0, 15))
        self.assertEqual((run.ledger.balance("mine"), run.ledger.total()), (200, 1440))

    def test_two_funded_customers_compete_for_one_sword_without_a_second_payment(self):
        run = Banking()
        for customer in ("caravan", "player"):
            run.decide(customer, "deposit", "citadel", customer, 195)
        order = ("first", "buy", "citadel", "caravan")
        self.assertEqual(run.decide(*order), "bought")
        run = Banking.from_json(run.to_json())
        self.assertEqual(run.decide(*order), "bought")
        self.assertEqual(run.decide("next", "buy", "citadel", "player"), "sold_out")
        self.assertEqual(run.ledger.inventory("caravan"), {"coin": 5, "sword": 1})
        self.assertEqual(run.ledger.inventory("smith"), {"coin": 195})
        self.assertEqual(run.report()["banks"]["citadel"]["accounts"], {"player": 195})
        self.assertEqual((run.ledger.total(), run.ledger.total("sword")), (1440, 1))

    def test_vault_defense_and_loyalty_change_physical_outcomes(self):
        for bank, target, loyal, fee, protected in (
            ("bridge", "citadel", "mine", 1, 15), ("citadel", "bridge", "caravan", 5, 60)
        ):
            run = Banking()
            run.decide("cash", "deposit", bank, loyal, 200)
            run.decide("wagon", "send", bank, target, loyal, 100)
            run.decide("raid", "raid", bank, 500)
            self.assertEqual(run.decide("again", "raid", bank, 500), "blocked")
            self.assertEqual(run.decide("draw", "withdraw", bank, loyal, 100), "vault_short")
            run.advance_to(12)
            report = run.report()
            home, away = report["banks"][bank], report["banks"][target]
            self.assertEqual((home["fees"], home["cash"], home["claims"]), (fee, protected, 100))
            self.assertEqual((home["stolen"], away["accounts"]), (report["bandit"], {loyal: 100 - fee}))
            self.assertEqual(home["equity"], protected - 100)

    def test_same_shipment_forks_out_of_an_earlier_save_without_reusing_cash(self):
        run = in_transit()
        run.advance_to(5)
        snapshot = run.to_json()
        self.assertEqual(run.ledger.balance("wagon:bridge"), 198)
        for bank, cash in (("bridge", 92), ("citadel", 160)):
            self.assertEqual(run.ledger.balance(bank), cash)
            self.assertEqual(run.decide(bank, "withdraw", bank, "player", 1), "account_short")
        for lost in (0, 7, 198):
            fork = Banking.from_json(snapshot)
            if lost:
                fork.decide("raid", "loss", "east", lost)
            fork.advance_to(11)
            restored = Banking.from_json(fork.to_json())
            self.assertEqual(restored.report()["banks"]["citadel"]["claims"], 0)
            restored.advance_to(12)
            self.assertEqual(restored.ledger.balance("wagon:bridge"), 0)
            self.assertEqual(restored.report()["banks"]["citadel"]["claims"], 198 - lost)
            self.assertEqual(restored.ledger.balance("citadel"), 160 + 198 - lost)
            self.assertEqual(restored.ledger.total(), 1440)
            closed = restored.to_json()
            restored.advance_to(12)
            restored.decide("east", "send", "bridge", "citadel", "player", 200)
            if lost:
                restored.decide("raid", "loss", "east", lost)
            with self.assertRaises(ValueError):
                restored.decide("late", "loss", "east", 1)
            self.assertEqual(restored.to_json(), closed)
        self.assertEqual(Banking.from_json(snapshot).to_json(), snapshot)

    def test_cancel_replay_conflict_and_invalid_route_are_atomic(self):
        run = Banking()
        run.decide("in", "deposit", "bridge", "player", 400)
        terms = ("pass", "send", "bridge", "citadel", "player", 200)
        before = run.report()
        self.assertEqual(run.decide(*terms, cancel=True), "cancelled")
        run = Banking.from_json(run.to_json())
        self.assertEqual(run.decide(*terms, cancel=True), "cancelled")
        self.assertEqual(run.report(), before)
        run.decide("other", *terms[1:])
        snapshot = run.to_json()
        for request in (terms, ("second", *terms[1:]), ("other", *terms[1:-1], 100),
                        ("self", "send", "bridge", "bridge", "player", 100),
                        ("tiny", *terms[1:-1], 2), ("over", "loss", "other", 199),
                        ("cargo", "deposit", "citadel", "wagon:bridge", 100)):
            with self.subTest(request=request), self.assertRaises(ValueError):
                run.decide(*request)
            self.assertEqual(run.to_json(), snapshot)

    def test_profits_can_coexist_with_a_refused_withdrawal(self):
        safe = owner_run(loan=110, recovery="none")
        tight = owner_run(loan=111, recovery="none")
        self.assertEqual((safe["shortage"], safe["mine_paid"]), (0, 400))
        self.assertEqual((tight["shortage"], tight["mine_paid"]), (1, 0))
        for row in bank_report()["owner"][1:]:
            bank = row["banks"]["cave"]
            before = row["at_counter"]
            self.assertEqual((before["cash"], before["principal"], before["claims"]),
                             (210, 300, 400))
            self.assertEqual((before["equity"], before["profit"], row["shortage"]), (110, 10, 190))
            self.assertEqual((row["first"], row["physical_coin"]), ("vault_short", 1440))
            expected = {"none": (0, 210, 400, 300, 10), "recall": (400, 140, 0, 0, 40),
                        "capital": (400, 0, 0, 300, 10), "default": (0, 210, 400, 0, -290)}
            self.assertEqual((row["mine_paid"], bank["cash"], bank["claims"], bank["principal"],
                              bank["profit"]), expected[row["recovery"]])
            self.assertEqual(row["player"]["coin"] + bank["capital"], 500)
            self.assertEqual(bank["capital"] + bank["profit"], bank["equity"])
        failed = owner_run(recovery="default")
        self.assertEqual((failed["crew"], failed["borrower"], failed["banks"]["cave"]["bad_debt"]),
                         (360, 0, 300))
        stolen = owner_run(theft=500)
        self.assertEqual((stolen["bandit"], stolen["mine_paid"], stolen["final"]),
                         (190, 0, "vault_short"))

    def test_recall_moves_actual_principal_and_interest_once_on_an_independent_branch(self):
        run = Banking()
        run.decide("site", "open", 100)
        self.assertEqual([run.ledger.balance(k) for k in ("player", "builder", "guard", "clerk")],
                         [400, 10, 5, 5])
        run.decide("in", "deposit", "cave", "mine", 400)
        run.decide("loan", "lend", "cave", "mill", 231)
        self.assertEqual(run.ledger.balance("mill"), 291)
        terms = ("ask", "withdraw", "cave", "mine", 400)
        self.assertEqual(run.decide(*terms), "vault_short")
        branch = Banking.from_json(run.to_json())
        branch.decide("return", "repay", "cave", "mill")
        self.assertEqual(branch.decide(*terms), "vault_short")
        self.assertEqual(branch.decide("retry", *terms[1:]), "withdrawn")
        branch = Banking.from_json(branch.to_json())
        branch.decide("return", "repay", "cave", "mill")
        self.assertEqual((branch.ledger.balance("mill"), branch.ledger.balance("cave")), (36, 104))
        self.assertEqual((run.ledger.balance("mill"), run.ledger.balance("cave")), (291, 249))
        run.decide("wages", "pay_crew", "mill", 37)
        self.assertEqual(run.decide("call", "repay", "cave", "mill"), "borrower_short")
        self.assertEqual(run.report()["banks"]["cave"]["principal"], 231)

    def test_missed_payday_removes_guards_and_halts_lending_until_rehired(self):
        run = Banking()
        run.decide("site", "open", 25)
        self.assertEqual(run.decide("early", "raid", "cave", 5), "blocked")
        run.advance_to(24)
        self.assertEqual(run.decide("late", "raid", "cave", 1), "raided")
        self.assertEqual(run.decide("request", "lend", "cave", "forge", 1), "unstaffed")
        run.decide("topup", "capital", 20)
        self.assertEqual(run.decide("retry", "lend", "cave", "forge", 1), "lent")
        self.assertEqual(run.report()["next_payday"], 48)
        self.assertEqual(run.ledger.balance("guard"), 10)
        self.assertEqual(Banking.from_json(run.to_json()).report(), run.report())

    def test_owner_redeems_existing_claims_after_staff_leave_if_repayment_arrives(self):
        run = Banking()
        run.decide("site", "open", 25)
        run.decide("in", "deposit", "cave", "mine", 100)
        run.decide("credit", "lend", "cave", "mill", 100)
        run.advance_to(24)
        self.assertEqual(run.decide("new", "deposit", "cave", "mine", 1), "unstaffed")
        self.assertEqual(run.decide("east", "send", "cave", "bridge", "mine", 50), "unstaffed")
        self.assertEqual(run.decide("ask", "withdraw", "cave", "mine", 100), "vault_short")
        run = Banking.from_json(run.to_json())
        self.assertEqual(run.decide("return", "repay", "cave", "mill"), "repaid")
        self.assertEqual(run.decide("retry", "withdraw", "cave", "mine", 100), "withdrawn")
        self.assertIsNone(run.report()["next_payday"])
        self.assertEqual(run.report()["banks"]["cave"]["claims"], 0)
        self.assertEqual((run.ledger.balance("cave"), run.ledger.balance("mine")), (15, 400))

    def test_simultaneous_arrivals_fund_wages_before_closing_and_agree_after_a_month(self):
        run = Banking()
        run.decide("site", "open", 21)
        for bank, hour in (("bridge", 12), ("citadel", 18)):
            run.advance_to(hour)
            run.decide(f"in-{bank}", "deposit", bank, "player", 15)
            run.decide(bank, "send", bank, "cave", "player", 15)
        stepped = Banking.from_json(run.to_json())
        run.advance_to(720)
        for hour in (19, 23, 24, 24, 25, 48, 53, 71, 72, 91, 720):
            stepped.advance_to(hour)
            stepped = Banking.from_json(stepped.to_json())
            if hour == 24:
                self.assertEqual(stepped.report()["next_payday"], 48)
        self.assertEqual(run.to_json(), stepped.to_json())
        cave = run.report()["banks"]["cave"]
        self.assertEqual((cave["cash"], cave["claims"], cave["expenses"]), (3, 22, 40))
        self.assertEqual(run.ledger.total(), 1440)

    def test_unfunded_opening_loan_and_forged_principal_are_rejected(self):
        run = Banking()
        start = run.to_json()
        for terms in (("open", 501), ("open", 20), ("open", 21.5), ("deposit", "cave", "mine", 1),
                      ("lend", "bridge", "bridge", 1), ("lend", "bridge", "forge", True),
                      ("repay", "bridge", "mill"), ("deposit", "bridge", "player", -1)):
            with self.subTest(terms=terms), self.assertRaises(ValueError):
                run.decide("bad", *terms)
            self.assertEqual(run.to_json(), start)
        self.assertEqual(run.decide("big", "lend", "bridge", "forge", 91), "vault_short")
        run.decide("ok", "lend", "bridge", "forge", 90)
        loan = run.to_json()
        for terms in (("default", "bridge", "forge"), ("repay", "citadel", "forge"),
                      ("lend", "bridge", "forge", 1), ("capital", 1)):
            with self.subTest(terms=terms), self.assertRaises(ValueError):
                run.decide("bad", *terms)
            self.assertEqual(run.to_json(), loan)

    def test_loading_recomputes_customer_claims_schedule_and_every_payment(self):
        run = in_transit()
        run.decide("site", "open", 100)
        run.decide("loan", "lend", "cave", "mill", 20)
        run.decide("return", "repay", "cave", "mill")
        run.advance_to(24)
        snapshot = run.to_json()
        with self.assertRaises(ValueError):
            Banking.from_json(snapshot.replace('"hour":24', '"hour":0,"hour":24'))
        for corruption in ("opening", "receipt", "interest", "missed wage", "liability", "fee"):
            raw = json.loads(snapshot)
            events = raw["ledger"]["events"]
            if corruption == "opening":
                raw["ledger"]["opening"]["holdings"]["player"]["coin"] += 10
            elif corruption == "receipt":
                events[0]["transfers"][0][0] = "mine"
            elif corruption == "interest":
                next(e for e in events if e["id"] == "bank:return")["transfers"][0][3] = 20
            elif corruption == "missed wage":
                events.pop()
            elif corruption == "liability":
                raw["statement"]["banks"]["citadel"]["accounts"] = {"mine": 198}
            else:
                raw["statement"]["shipments"]["east"]["fee"] = 0
            with self.subTest(corruption=corruption), self.assertRaises(ValueError):
                Banking.from_json(json.dumps(raw))
