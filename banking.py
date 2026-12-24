"""Synthetic rivalry and commercial lending. Run without a game or personal saves."""

import argparse
from collections import Counter
from dataclasses import dataclass, field
import json

from ledger import Ledger, amount, name, unique_fields
from logistics import deliver, dispatch, intercept


@dataclass(frozen=True)
class House:
    fee: int
    hours: int
    loyal: str
    protected: int

    def fee_for(self, customer):
        return self.fee - int(customer == self.loyal)


# A house's preferred customer pays one coin less to send money.
HOUSES = {"bridge": House(2, 12, "mine", 15),
          "citadel": House(6, 6, "caravan", 60),
          "cave": House(4, 8, "player", 20)}
SHOPS = {"bridge": ("sawmill", "timber", 190), "citadel": ("smith", "sword", 195)}
CUSTOMERS = ("player", "mine", "caravan")
BUSINESSES = ("forge", "mill")
WAGES = (("clerk", 5), ("guard", 5))
DAILY_COST = sum(pay for _, pay in WAGES)


def _interest(principal):
    """One fixed 10% charge per loan, rounded up, recognized on collection."""
    return (principal + 9) // 10


@dataclass
class _Book:
    capital: int
    accounts: Counter = field(default_factory=Counter)
    loans: Counter = field(default_factory=Counter)
    fees: int = 0
    interest: int = 0
    expenses: int = 0
    stolen: int = 0
    bad_debt: int = 0

    def statement(self, cash):
        principal, claims = sum(self.loans.values()), sum(self.accounts.values())
        equity = cash + principal - claims
        profit = self.fees + self.interest - self.expenses - self.stolen - self.bad_debt
        if equity != self.capital + profit:
            raise ValueError("cash and principal less liabilities differ from capital and earnings")
        return dict(cash=cash, principal=principal, claims=claims, equity=equity, profit=profit,
                    capital=self.capital, fees=self.fees, interest=self.interest,
                    expenses=self.expenses, stolen=self.stolen, bad_debt=self.bad_debt,
                    accounts=dict(+self.accounts), loans=dict(+self.loans))


class Banking:
    """One physical ledger. Commercial books are derived by replaying customer decisions.

    Use decide and advance_to for all changes. Withdrawal refusals are final for
    that request ID. A customer returning after a rescue makes a new request.
    """

    def __init__(self, *, extra_stock=None):
        reserves = {"bridge": 90, "citadel": 160}
        self._books = {bank: _Book(coins) for bank, coins in reserves.items()}
        cash = dict(reserves, player=500, mine=400, caravan=200, forge=30, mill=60)
        holdings = {holder: {"coin": n} for holder, n in cash.items()}
        for holder in ("cave", "guard", "clerk", "builder", "crew", "bandit"):
            holdings[holder] = {}
        for bank in HOUSES:
            holdings[f"wagon:{bank}"] = {}
        for seller, good, _ in SHOPS.values():
            holdings[seller] = {good: 1}
        if extra_stock is not None:
            if not isinstance(extra_stock, dict) or holdings.keys() & extra_stock.keys():
                raise ValueError("extra stock needs distinct holding IDs")
            holdings.update(extra_stock)
        self.ledger = Ledger(holdings)
        self._extra_stock = (None if extra_stock is None else
                             {k: dict(stock) for k, stock in extra_stock.items()})
        self._remittances = {}
        self._payday = None

    def advance_to(self, hour):
        """At a tie, credit arrivals in ID order before the next day's wage bill."""
        amount(hour, self.ledger.hour)
        trips = self.ledger.shipments
        for due, key in sorted((t.due, k) for k, t in trips.items()
                               if not t.arrived and t.due <= hour):
            self._pay_through(due - 1)
            self.ledger.advance_to(due)
            trip = trips[key]
            deliver(self.ledger, key)
            if key in self._remittances:
                customer = self._remittances[key]["customer"]
                self._books[trip.destination].accounts[customer] += trip.remaining
        self._pay_through(hour)
        self.ledger.advance_to(hour)

    def _pay_through(self, hour):
        while self._payday is not None and self._payday <= hour:
            self.ledger.advance_to(self._payday)
            staffed = self.ledger.balance("cave") >= DAILY_COST
            moves = [("cave", staff, "coin", pay) for staff, pay in WAGES] if staffed else []
            outcome = "paid" if staffed else "unpaid"
            self.ledger.post(f"shift:{self._payday}:{outcome}", "staff", moves, note=outcome)
            if staffed:
                self._books["cave"].expenses += DAILY_COST
                self._payday += 24
            else:
                self._payday = None

    def decide(self, event_id, action, *terms, cancel=False):
        """Post a named decision once, including cancellations and refusals."""
        key = f"bank:{name(event_id)}"
        # A cancellation records the same typed request as an acceptance.
        # Only the latter checks current liquidity, staffing and inventory.
        actions = {
            "open": (self._open, amount),
            "capital": (self._capital, amount),
            "raid": (self._raid, self._books, amount),
            "deposit": (self._deposit, self._books, CUSTOMERS, amount),
            "service": (self._service, self._books, CUSTOMERS, amount),
            "withdraw": (self._withdraw, self._books, CUSTOMERS, amount),
            "buy": (self._buy, SHOPS, CUSTOMERS),
            "send": (self._send, self._books, self._books, CUSTOMERS, amount),
            "loss": (self._loss, self._remittances, amount),
            "lend": (self._lend, self._books, BUSINESSES, amount),
            "repay": (self._repay, self._books, BUSINESSES),
            "pay_crew": (self._pay_crew, BUSINESSES, amount),
            "default": (self._default, self._books, BUSINESSES),
        }
        if name(action) not in actions or type(cancel) is not bool:
            raise ValueError("unknown bank decision")
        execute, *rules = actions[action]
        if len(terms) != len(rules):
            raise ValueError("incorrect number of bank decision terms")
        for rule, term in zip(rules, terms):
            if rule is amount:
                amount(term)
            elif name(term) not in rule:
                raise ValueError("unknown bank, party or remittance")
        note = json.dumps([action, terms, cancel])
        old = self.ledger.event(key)
        if old:
            if old["note"] != note or not old["kind"].startswith("bank."):
                raise ValueError("conflicting bank decision")
            return old["kind"].removeprefix("bank.")

        def record(outcome, moves=()):
            self.ledger.post(key, f"bank.{outcome}", moves, note=note)

        if cancel:
            record("cancelled")
        else:
            execute(record, event_id, *terms)
        return self.ledger.event(key)["kind"].removeprefix("bank.")

    def _staffed(self, bank):
        return bank != "cave" or self._payday is not None

    def _open(self, record, key, capital):
        if "cave" in self._books or capital <= DAILY_COST + 10:
            raise ValueError("expected an unused site and working capital after setup")
        # The owner pays the opening invoices directly out of the subscription.
        costs = 10 + DAILY_COST
        moves = [("player", "cave", "coin", capital - costs), ("player", "builder", "coin", 10)]
        moves.extend(("player", staff, "coin", pay) for staff, pay in WAGES)
        record("opened", moves)
        self._books["cave"] = _Book(capital, expenses=costs)
        self._payday = self.ledger.hour + 24

    def _capital(self, record, key, coins):
        if "cave" not in self._books:
            raise ValueError("open the cave before contributing more capital")
        book = self._books["cave"]
        record("funded", [("player", "cave", "coin", coins)])
        book.capital += coins
        if self._payday is None and self.ledger.balance("cave") >= DAILY_COST:
            self._payday = self.ledger.hour
            self._pay_through(self.ledger.hour)

    def _raid(self, record, key, bank, attempt):
        book = self._books[bank]
        protected = HOUSES[bank].protected if self._staffed(bank) else 0
        loot = min(attempt, max(0, self.ledger.balance(bank) - protected))
        if not loot:
            return record("blocked")
        record("raided", [(bank, "bandit", "coin", loot)])
        book.stolen += loot

    def _deposit(self, record, key, bank, customer, coins):
        if not self._staffed(bank):
            return record("unstaffed")
        record("deposited", [(customer, bank, "coin", coins)])
        self._books[bank].accounts[customer] += coins

    def _service(self, record, key, bank, customer, coins):
        """Charge an agreed cash fee without creating or spending a deposit claim."""
        if not self._staffed(bank):
            return record("unstaffed")
        if self.ledger.balance(customer) < coins:
            return record("customer_short")
        record("fee_paid", [(customer, bank, "coin", coins)])
        self._books[bank].fees += coins

    def _shortage(self, bank, customer, debit, cash):
        if self._books[bank].accounts[customer] < debit:
            return "account_short"
        if self.ledger.balance(bank) < cash:
            return "vault_short"
        return None

    def _withdraw(self, record, key, bank, customer, coins):
        # The cave owner handles redemptions and loan collections personally
        # while staff are away. A cash shortage still blocks the full request.
        if reason := self._shortage(bank, customer, coins, coins):
            return record(reason)
        record("withdrawn", [(bank, customer, "coin", coins)])
        self._books[bank].accounts[customer] -= coins

    def _buy(self, record, key, bank, customer):
        seller, good, price = SHOPS[bank]
        if reason := self._shortage(bank, customer, price, price):
            return record(reason)
        if not self.ledger.balance(seller, good):
            return record("sold_out")
        record("bought", [(bank, seller, "coin", price), (seller, customer, good, 1)])
        self._books[bank].accounts[customer] -= price

    def _send(self, record, key, source, target, customer, gross):
        book = self._books[source]
        route = HOUSES[source]
        fee = route.fee_for(customer)
        if source == target or gross <= fee:
            raise ValueError("choose another bank and cover the fee")
        if not self._staffed(source) or not self._staffed(target):
            return record("unstaffed")
        load = gross - fee
        if reason := self._shortage(source, customer, gross, load):
            return record(reason)
        # The sender owns the net cargo and bears transit losses. No claim
        # against either bank exists for those coins until physical arrival.
        if key in self.ledger.shipments:
            raise ValueError("shipment ID already in use")
        dispatch(self.ledger, key, source, f"wagon:{source}", target, "coin", load, 500, route.hours)
        record("sent")
        book.accounts[customer] -= gross
        book.fees += fee
        self._remittances[key] = dict(source=source, customer=customer, fee=fee, load=load)

    def _loss(self, record, key, shipment, coins):
        if not intercept(self.ledger, shipment, f"loss:{key}", "bandit", coins):
            raise ValueError("interception ID already in use")
        record("intercepted")

    def _lend(self, record, key, bank, borrower, coins):
        book = self._books[bank]
        if book.loans[borrower]:
            raise ValueError("expected a business with no open loan here")
        if not self._staffed(bank):
            return record("unstaffed")
        if self.ledger.balance(bank) < coins:
            return record("vault_short")
        record("lent", [(bank, borrower, "coin", coins)])
        book.loans[borrower] = coins

    def _repay(self, record, key, bank, borrower):
        book = self._books[bank]
        principal = amount(book.loans[borrower])
        fee = _interest(principal)
        if self.ledger.balance(borrower) < principal + fee:
            return record("borrower_short")
        record("repaid", [(borrower, bank, "coin", principal + fee)])
        del book.loans[borrower]
        book.interest += fee

    def _pay_crew(self, record, key, borrower, coins):
        record("paid", [(borrower, "crew", "coin", coins)])

    def _default(self, record, key, bank, borrower):
        book = self._books[bank]
        principal = amount(book.loans[borrower])
        if self.ledger.balance(borrower):
            raise ValueError("write-off requires an empty business purse")
        record("written_off")
        del book.loans[borrower]
        book.bad_debt += principal

    def report(self):
        ledger = self.ledger
        banks = {k: b.statement(ledger.balance(k)) for k, b in self._books.items()}
        shipments = {}
        for key, order in self._remittances.items():
            trip = ledger.shipments[key]
            shipments[key] = dict(order, destination=trip.destination, due=trip.due,
                                  lost=order["load"] - trip.remaining,
                                  in_transit=0 if trip.arrived else trip.remaining,
                                  credited=trip.remaining if trip.arrived else 0, arrived=trip.arrived)
        return dict(evidence_type="synthetic", hour=ledger.hour, physical_coin=ledger.total(),
                    banks=banks, shipments=shipments, next_payday=self._payday,
                    player=ledger.inventory("player"), bandit=ledger.balance("bandit"))

    def to_json(self):
        data = dict(ledger=json.loads(self.ledger.to_json()), statement=self.report())
        if self._extra_stock is not None:
            data["extra_stock"] = self._extra_stock
        return json.dumps(data, sort_keys=True, separators=(",", ":"))

    @classmethod
    def from_json(cls, text):
        """Regenerate the books, postings, shipments and wages from decisions alone."""
        try:
            raw = json.loads(text, object_pairs_hook=unique_fields)
            saved = Ledger.from_json(json.dumps(raw["ledger"]))
            run = cls(extra_stock=raw.get("extra_stock"))
            for event in saved.events:
                if event["id"].startswith("bank:"):
                    run.advance_to(event["hour"])
                    action, terms, cancel = json.loads(event["note"], object_pairs_hook=unique_fields)
                    run.decide(event["id"][5:], action, *terms, cancel=cancel)
            run.advance_to(saved.hour)
            if run.to_json() != json.dumps(raw, sort_keys=True, separators=(",", ":")):
                raise ValueError("bank decisions disagree with the saved journal")
            return run
        except (KeyError, TypeError) as error:
            raise ValueError("invalid bank snapshot") from error


def rival_run(source="bridge", *, lost=0, move=True):
    """Try the opposite town's merchant with a single 200-coin deposit."""
    if name(source) not in SHOPS or type(move) is not bool or (amount(lost, 0) and not move):
        raise ValueError("choose a rival and a valid shipment")
    target = "bridge" if source == "citadel" else "citadel"
    run = Banking()
    run.decide("stake", "deposit", source, "player", 200)
    if move:
        run.decide("order", "send", source, target, "player", 200)
    run.advance_to(3)
    if lost:
        run.decide("ambush", "loss", "order", lost)
    early = run.decide("early", "buy", target, "player")
    run.advance_to(HOUSES[source].hours)
    sale = run.decide("sale", "buy", target, "player")
    seller, good, price = SHOPS[target]
    return dict(run.report(), source=source, target=target, early=early, sale=sale, good=good,
                price=price, seller_paid=run.ledger.balance(seller))


RECOVERIES = ("none", "recall", "capital", "default")


def owner_run(*, loan=300, recovery="recall", theft=0):
    """Compare a withdrawal before and after recall, recapitalization or a default."""
    if amount(loan, 0) > 510 or recovery not in RECOVERIES or amount(theft, 0) > 510:
        raise ValueError("expected a recovery choice and amounts between 0 and 510")
    run = Banking()
    run.decide("site", "open", 100)
    run.decide("payroll", "deposit", "cave", "mine", 400)
    run.decide("first", "lend", "cave", "forge", 300)
    run.advance_to(6)
    run.decide("return", "repay", "cave", "forge")
    if loan:
        run.decide("second", "lend", "cave", "mill", loan)
    if theft:
        run.decide("raid", "raid", "cave", theft)
    at_counter = run.report()["banks"]["cave"]
    shortage = max(0, 400 - at_counter["cash"])
    first = run.decide("ask", "withdraw", "cave", "mine", 400)
    run.advance_to(12)
    if recovery == "capital" and shortage:
        run.decide("topup", "capital", shortage)
    elif recovery == "recall" and loan:
        run.decide("recall", "repay", "cave", "mill")
    elif recovery == "default" and loan:
        run.decide("shift", "pay_crew", "mill", run.ledger.balance("mill"))
        run.decide("call", "repay", "cave", "mill")
        run.decide("loss", "default", "cave", "mill")
    final = first
    if first != "withdrawn":
        final = run.decide("retry", "withdraw", "cave", "mine", 400)
    return dict(run.report(), loan=loan, recovery=recovery, theft=theft, at_counter=at_counter,
                shortage=shortage, first=first, final=final, mine_paid=run.ledger.balance("mine"),
                borrower=run.ledger.balance("mill"), crew=run.ledger.balance("crew"))


def bank_report():
    """Synthetic comparison runs, all starting with the same coin supply."""
    return dict(evidence_type="synthetic",
                rivals=[rival_run(move=False), rival_run(), rival_run(lost=4), rival_run("citadel")],
                owner=[owner_run(loan=0, recovery="none"),
                       *(owner_run(recovery=choice) for choice in RECOVERIES)])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    data = bank_report()
    if parser.parse_args().json:
        print(json.dumps(data, indent=2))
        return
    print(f"Synthetic banking trial   |   {data['rivals'][0]['physical_coin']} physical coins")
    print("Move a 200 deposit to pay a merchant in the other town")
    print("Source    Fee  Hours  Lost  Credited  Order      Price  Paid")
    for row in data["rivals"]:
        trip = row["shipments"].get("order")
        fare = ((trip["fee"], trip["due"], trip["lost"], trip["credited"]) if trip
                else (0, 0, 0, 0))
        origin = row["source"] if trip else "stayed"
        print("{:9} {:3} {:6} {:5} {:9}  {good:9} {price:6} {seller_paid:5}".format(
            origin, *fare, **row))
    print("\nThe mine requests 400. The cave bank earned 30 interest and spent 20 opening.")
    print("First request             | After the owner's decision")
    print("Loan  Cash  Profit  Short | Action    Mine paid  Cash  Loans  Claims  Equity  Profit")
    for row in data["owner"]:
        before, after = row["at_counter"], row["banks"]["cave"]
        print(f"{row['loan']:4} {before['cash']:5} {before['profit']:7} {row['shortage']:6} | "
              f"{row['recovery']:9} {row['mine_paid']:9} {after['cash']:5} {after['principal']:6} "
              f"{after['claims']:7} {after['equity']:7} {after['profit']:7}")


if __name__ == "__main__":
    main()
