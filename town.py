"""A player's bank, the mine and the regional market on one synthetic timeline."""

import argparse
import json

from banking import Banking, DAILY_COST, HOUSES
from corridor import Corridor
from ledger import amount, name
from payday import DAYS


WAGES = 400
ACTIONS = ("none", "recall", "capital", "bridge", "citadel", "default")
ROUTES = ("local", "rival", "wagon", "owned")


class Town(Corridor):
    """A single shared ledger. Every bank movement goes through the commercial books.

    The 400 payroll uses the bank ownership trial's existing mine deposit. The
    original 600 payroll with a different opening loan book remains in Payday.
    """

    def __init__(self, *, loan=300, action="none", hour=7, loss=0, route="local",
                 theft=0, logs=8, expand=False, war=False, escort=False, cover=False,
                 halt_days=(), service=0, advance=False):
        if name(action) not in ACTIONS or name(route) not in ROUTES:
            raise ValueError("choose a response and a trade route")
        if amount(loan, 0) > 510 or amount(theft, 0) > 510:
            raise ValueError("opening loan and attempted theft must be between 0 and 510")
        sending = action in ("bridge", "citadel")
        transit = HOUSES[action].hours if sending else 0
        if amount(hour, 6) + transit > DAYS * 24:
            raise ValueError("choose a response that can finish within the month")
        if amount(loss, 0) and (not sending or loss > 200 - HOUSES[action].fee_for("caravan")):
            raise ValueError("transit loss must fit an actual route")
        if (cover or escort) and route not in ("wagon", "owned"):
            raise ValueError("hire or own a wagon before protecting it")
        if amount(service, 0) > WAGES or type(advance) is not bool:
            raise ValueError("choose an affordable service fee and whether to advance wages")
        self._inputs = dict(loan=loan, action=action, hour=hour, loss=loss, route=route, theft=theft,
                            logs=logs, expand=expand, war=war, escort=escort, cover=cover,
                            service=service, advance=advance)
        super().__init__(theft=0, owned=route == "owned", logs=logs, expand=expand, war=war,
                         escort=escort, cover=cover, rival=route != "local", halt_days=halt_days)
        self._inputs["halt_days"] = self._plan["halt_days"]
        if route in ("local", "rival"):
            self._plan["mode"] = "idle"
        self._result = None
        self._advanced = self._repaid = 0
        self.bank.decide("site", "open", 100)
        self.bank.decide("payroll", "deposit", "cave", "mine", WAGES)
        self.bank.decide("first", "lend", "cave", "forge", 300)

    def _open_book(self, holdings):
        # Banking already funds the owner, mill, mine and bank houses. Supply
        # the forge's market assets explicitly and omit Payday's example bank.
        excluded = {"vault", "depositor", "borrower", "rescue", "thief",
                    "mine", "crew", "forge", "player", "mill"}
        extra = {holder: stock for holder, stock in holdings.items() if holder not in excluded}
        extra.update(miners={}, foundry=holdings["forge"])
        self.bank = Banking(extra_stock=extra)
        book = self.bank.ledger
        book.post("town:foundry", "opening_stock",
                  [("foundry", "forge", item, n) for item, n in holdings["forge"].items()])
        return book

    def _repay(self, _day):
        """This branch has no second, automatic repayment on day four."""

    def raid(self, shipment_id, event_id, count):
        if shipment_id == "relief":
            raise ValueError("set cash losses on the remittance, separately from freight")
        return super().raid(shipment_id, event_id, count)

    def _opening_loans(self):
        options = self._inputs
        self.bank.decide("return", "repay", "cave", "forge")
        if options["loan"]:
            self.bank.decide("second", "lend", "cave", "mill", options["loan"])
        if options["theft"]:
            self.bank.decide("raid", "raid", "cave", options["theft"])

    def _respond(self):
        action = self._inputs["action"]
        report = self.bank.report()
        house = report["banks"]["cave"]
        if action == "none":
            return "no intervention"
        if action in ("bridge", "citadel"):
            self.bank.decide("caravan", "deposit", action, "caravan", 200)
            return self.bank.decide("relief", "send", action, "cave", "caravan", 200)
        if action == "capital":
            # Keep the next withdrawal liquid through the next shift. A
            # dormant branch pays staff immediately when it reopens.
            due = min(WAGES, house["accounts"].get("mine", 0))
            now = self.ledger.hour
            shift = now + (8 - now) % 24
            bill = report["next_payday"]
            staff = DAILY_COST if bill is None or bill <= shift else 0
            short = max(0, due + staff - house["cash"])
            if not short:
                return "no shortfall"
            funds = min(short, self.ledger.balance("player"))
            if funds:
                self.bank.decide("rescue", "capital", funds)
            return "covered" if funds == short else "owner short"
        if not house["loans"].get("mill"):
            return "no outstanding loan"
        if action == "recall":
            return self.bank.decide("recall", "repay", "cave", "mill")
        cash = self.ledger.balance("mill")
        if cash:
            self.bank.decide("work", "pay_crew", "mill", cash)
        return self.bank.decide("default", "default", "cave", "mill")

    def _advance_clock(self, hour):
        # At the same hour arrivals precede bank wages, then owner decisions,
        # then the mine's shift. An order placed at hour 6 follows the loan.
        response = self._inputs["hour"]
        due = {6, response}
        if self._inputs["loss"]:
            due.add(response + 1)
        for when in sorted(due):
            if self.ledger.hour < when <= hour:
                self.bank.advance_to(when)
                if when == 6:
                    self._opening_loans()
                if when == response:
                    self._result = self._respond()
                if when == response + 1 and self._result == "sent":
                    self.bank.decide("ambush", "loss", "relief", self._inputs["loss"])
        self.bank.advance_to(hour)

    def _fund_shift(self, day, first):
        book = self.ledger
        payroll = f"town:payroll:{first}"
        if day == first and day > 1 and book.balance("mine"):
            fee = self._inputs["service"]
            # Charge only out of the previous block's surplus. An unstaffed
            # branch collects no fee and the mine keeps its receipts on site.
            if fee and book.balance("mine") >= WAGES + fee:
                self.bank.decide(f"service:{day}", "service", "cave", "mine", fee)
            self.bank.decide(f"receipts:{day}", "deposit", "cave", "mine", book.balance("mine"))
        cave = self.bank.report()["banks"]["cave"]
        cash, claim = cave["cash"], cave["accounts"].get("mine", 0)
        on_site = book.balance("mine")
        due = max(0, WAGES - on_site)
        prepaid = bool(book.event(payroll))
        self._shift_opening = dict(shift_cash=cash, shift_claim=claim, prepaid=prepaid,
                                   mine_cash=on_site, payroll_due=0 if prepaid else WAGES,
                                   staff_expense=cave["expenses"], shift_equity=cave["equity"])
        if prepaid:
            return True, ""
        # A one-time interest-free advance covers missing sales receipts only
        # if the mine can actually draw the rest. The owner pays from a purse.
        missing = due - claim
        if (self._inputs["advance"] and not self._advanced and cash >= claim
                and 0 < missing <= book.balance("player")):
            book.post("town:advance", "wage_advance", [("player", "mine", "coin", missing)])
            self._advanced = missing
            self._shift_opening["advanced"] = missing
            due -= missing
        if due:
            status = self.bank.decide(f"draw:{day}", "withdraw", "cave", "mine", due)
            if status == "account_short":
                return False, f"Mine needs {due - claim} more in receipts to meet payroll."
            if status == "vault_short":
                return False, f"Mine has {claim} on deposit. The branch lacks {due - cash} in cash."
            if status != "withdrawn":
                raise ValueError("unrecognized payroll decision")
        book.post(payroll, "mine_wages", [("mine", "miners", "coin", WAGES)])
        return True, ""

    def _deliver(self, day):
        super()._deliver(day)
        proceeds = self.ledger.event(f"payday:mine:{day}")
        if proceeds and self._advanced > self._repaid:
            paid = min(self._advanced - self._repaid, proceeds["transfers"][1][3])
            self.ledger.post(f"town:refund:{day}", "advance_repayment",
                             [("mine", "player", "coin", paid)])
            self._repaid += paid

    def _close(self, day):
        super()._close(day)
        bank = self.bank.report()
        house = bank["banks"]["cave"]
        row = self._daily[-1]
        row.update(closing_cash=house["cash"], closing_equity=house["equity"],
                   closing_claims=house["claims"], staffed=bank["next_payday"] is not None,
                   advance_due=self._advanced - self._repaid)

    def _bank_report(self):
        banking = self.bank.report()
        cave = banking["banks"]["cave"]
        return dict(banks=banking["banks"], remittances=banking["shipments"], cash=cave["cash"],
                    loans=cave["principal"], claims=cave["claims"], equity=cave["equity"],
                    mine_claim=cave["accounts"].get("mine", 0), staff_due=banking["next_payday"])

    def report(self):
        result = super().report()
        # Daily summaries close at 18:00. Include today's live 08:00 shift too.
        current = self.ledger.event(f"payday:shift:{len(self._daily) + 1}")
        paid = sum(row["paid"] for row in self._daily)
        if current and current["kind"] == "paid_shift":
            paid += 1
        result.update(payroll=WAGES, response=self._result, mine_wages=self.ledger.balance("miners"),
                      advanced=self._advanced, repaid=self._repaid,
                      advance_due=self._advanced - self._repaid,
                      crew_paid_days=paid,
                      player_cash=self.ledger.balance("player"), bandit=self.ledger.balance("bandit"))
        return result

    def to_json(self):
        # Banking statements, policies and production notices regenerate from
        # the same decisions. There is only one copy of any transfer in the save.
        return json.dumps(dict(plan=self._inputs, ledger=json.loads(self.ledger.to_json())),
                          sort_keys=True, separators=(",", ":"))


def town_report():
    results = {}
    for label, options in (
        ("cautious", dict(loan=110)), ("overextended", dict(loan=111)),
        ("no_action", {}), ("recall", dict(action="recall")),
        ("rescue", dict(action="capital")), ("late_recall", dict(action="recall", hour=57)),
        ("backed", dict(action="recall", hour=57, advance=True)),
        ("service", dict(action="recall", service=40)),
        ("bridge", dict(action="bridge", loan=280, hour=22)),
        ("citadel", dict(action="citadel", loan=280, hour=22)),
        ("last_coin", dict(action="citadel", loan=280, hour=22, loss=15)),
        ("loss", dict(action="citadel", loan=280, hour=22, loss=16)),
        ("imports", dict(route="wagon")), ("both", dict(action="recall", hour=57, route="wagon")),
        ("default", dict(action="default")),
    ):
        run = Town(**options)
        run.advance_to(DAYS * 24)
        results[label] = run.report()
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    results = town_report()
    if parser.parse_args().json:
        print(json.dumps(results, sort_keys=True, indent=2))
    else:
        print("Synthetic month     First pay   Shifts    Imports   Swords   Overdue   Equity at h720")
        for label, data in results.items():
            print(f"{label:18} {str(data['first_paid_shift'] or '-'):>10} {data['crew_paid_days']:8}"
                  f" {data['imports']:10} {data['buyer_swords']:8} {data['backlog']:9} {data['equity']:16}")
