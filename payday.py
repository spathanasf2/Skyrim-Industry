"""Synthetic 30-day commercial bank and iron trade. All prices are test values.

This is a separate loan book from the fully backed custody experiment. The
crew requires one payment for the remaining shifts in each four-day block.
The mine banks the previous block's receipts before requesting the next pay.
Daily events run in game hours. Only Payday.advance_to moves the clock, so none is skipped.
"""

from copy import deepcopy
import json

from ledger import Ledger, amount, name, unique_fields
from logistics import advance_shipments


DAYS = 30
PAYROLL = 600
IRON_LOAD = 10
BUFFER = 20
SWORDS = 5
PRICE = 50


def _day(number):
    if amount(number) > DAYS:
        raise ValueError("outside the test month")
    return number


def _bid(stock):
    return 20 if stock < BUFFER else 15


class Payday:
    """External transfers share the vault. The schedule reserves the 'payday:' ID prefix."""

    def __init__(self, *, theft=0, withdrawal=0, rescue=0, halt_days=(),
                 replacement_day=None, extra_holders=(), extra_stock=None):
        holdings = {
            "vault": {"coin": 1200}, "borrower": {"coin": 600}, "depositor": {},
            "thief": {}, "rescue": {"coin": 200}, "crew": {}, "mine": {},
            "seam": {"iron": 320}, "courier": {"iron": BUFFER},
            "forge": {"coin": 400, "iron": BUFFER}, "buyer": {"coin": 8000},
        }
        if isinstance(extra_holders, str):
            raise ValueError("supply a collection of holding IDs")
        extras = []
        for holder in extra_holders:
            if name(holder) in holdings:
                raise ValueError("duplicate holding")
            holdings[holder] = {}
            extras.append(holder)
        self._plan = dict(theft=amount(theft, 0), withdrawal=amount(withdrawal, 0),
                          rescue=amount(rescue, 0), extra_holders=sorted(extras),
                          halt_days=sorted({_day(d) for d in halt_days}),
                          replacement_day=None if replacement_day is None else _day(replacement_day))
        if extra_stock is not None:
            if not isinstance(extra_stock, dict) or holdings.keys() & extra_stock.keys():
                raise ValueError("additional stock needs separate holdings")
            self._plan["extra_stock"] = deepcopy(extra_stock)
            holdings.update(extra_stock)
        self._daily = []
        self._shift_opening = None
        self._cash_before_payroll = None
        self._first_paid_shift = None
        self.ledger = self._open_book(holdings)
        self.ledger.limit_clock(0)
        self._finished = 0  # Every action due by this hour has run
        if theft:
            self.ledger.post("payday:theft", "theft", [("vault", "thief", "coin", theft)])
        if withdrawal:
            self.ledger.post("payday:withdraw", "withdrawal",
                             [("vault", "depositor", "coin", withdrawal)],
                             claims={"depositor": -withdrawal})
        if rescue:
            self.ledger.post("payday:rescue", "deposit", [("rescue", "vault", "coin", rescue)],
                             claims={"rescue": rescue})

    def _open_book(self, holdings):
        return Ledger(holdings, claims={"mine": 2000, "depositor": 3000}, loans={"borrower": 4800})

    def _repay(self, _day):
        book = self.ledger
        paid = min(600, book.balance("borrower"), book.loan("borrower"))
        if paid:
            book.post("payday:repayment", "repayment", [("borrower", "vault", "coin", paid)],
                      loans={"borrower": -paid})

    def _fund_shift(self, day, first):
        book = self.ledger
        pay_id = f"payday:payroll:{first}"
        if day == first and first > 1:
            receipts = book.balance("mine")
            if receipts:
                book.post(f"payday:deposit:{day}", "deposit", [("mine", "vault", "coin", receipts)],
                          claims={"mine": receipts})
        cash, claim = book.balance("vault"), book.claim("mine")
        self._shift_opening = dict(shift_cash=cash, shift_claim=claim,
                                   prepaid=bool(book.event(pay_id)))
        paid = self._shift_opening["prepaid"]
        if not paid and min(cash, claim) >= PAYROLL:
            book.post(pay_id, "payroll", [("vault", "crew", "coin", PAYROLL)],
                      claims={"mine": -PAYROLL})
            paid = True
        if paid:
            return True, ""
        if claim < PAYROLL:
            return False, f"Mine account short {PAYROLL - claim} for payroll."
        return False, f"Mine has {claim} on deposit. Bring {PAYROLL - cash} to the branch for payroll."

    def _shift(self, day):
        book = self.ledger
        first = day - (day - 1) % 4
        paid, notice = self._fund_shift(day, first)
        if day == 1:
            self._cash_before_payroll = self._shift_opening["shift_cash"]
        if paid:
            if self._first_paid_shift is None:
                self._first_paid_shift = day
            extracted = min(IRON_LOAD, book.balance("seam", "iron"))
            moves = [("seam", "mine", "iron", extracted)] if extracted else []
            notice = f"Crew paid through day {min(DAYS, first + 3)}."
            if extracted < IRON_LOAD:
                notice += " Iron seam exhausted."
        else:
            moves = []
        kind = "paid_shift" if paid else "missed_shift"
        book.post(f"payday:shift:{day}", kind, moves, note=notice)

    def _deliver(self, day):
        book = self.ledger
        bid = _bid(book.balance("forge", "iron"))
        offers = []
        if day not in self._plan["halt_days"]:
            offers.append(("mine", IRON_LOAD))
        if day == self._plan["replacement_day"]:
            offers.append(("courier", BUFFER))
        for seller, load in offers:
            quantity = min(load, book.balance(seller, "iron"), book.balance("forge") // bid)
            if quantity:
                book.post(f"payday:{seller}:{day}", "iron_sale",
                          [(seller, "forge", "iron", quantity),
                           ("forge", seller, "coin", bid * quantity)])

    def _fill_backlog(self, day, backlog):
        """Optional outside suppliers can fill earlier orders before today's production."""
        return 0

    def _close(self, day):
        book = self.ledger
        backlog = self._daily[-1]["backlog"] if self._daily else 0
        held = book.balance("buyer", "sword")
        rival_sold = amount(self._fill_backlog(day, backlog), 0)
        if rival_sold > backlog or book.balance("buyer", "sword") - held != rival_sold:
            raise ValueError("outside sales must match actual deliveries against the backlog")
        backlog -= rival_sold
        funded = book.balance("buyer") // PRICE
        ordered = min(SWORDS, max(0, funded - backlog))
        due = backlog + ordered
        needed = max(0, due - book.balance("forge", "sword"))
        made = min(SWORDS, needed, book.balance("forge", "iron") // 2)
        if made:
            book.craft(f"payday:craft:{day}", "forge", made)
        sold = min(due, book.balance("forge", "sword"), funded)
        if sold:
            book.post(f"payday:sale:{day}", "sword_sale",
                      [("forge", "buyer", "sword", sold), ("buyer", "forge", "coin", PRICE * sold)])

        def received(seller):
            trade = book.event(f"payday:{seller}:{day}")
            return trade["transfers"][0][3] if trade else 0

        shift = book.event(f"payday:shift:{day}")
        stock = book.balance("forge", "iron")
        notice = shift["note"]
        if day in self._plan["halt_days"]:
            notice += " Mine deliveries suspended."
        if rival_sold:
            notice += f" Rival supplied {rival_sold} overdue swords."
        notice += f" Forge has {stock} iron and bids {_bid(stock)}. {due - sold} swords overdue."
        book.post(f"payday:close:{day}", "notice", [], note=notice)
        self._daily.append(dict(day=day, **self._shift_opening,
                                paid=shift["kind"] == "paid_shift", ordered=ordered,
                                delivered=received("mine"), replacement=received("courier"),
                                stock=stock, bid=_bid(stock), made=made, sold=sold,
                                backlog=due - sold, notice=notice))
        if rival_sold:
            self._daily[-1]["rival_sold"] = rival_sold

    def _advance_clock(self, hour):
        advance_shipments(self.ledger, hour)

    def _wait_until(self, hour):
        """Let time run to this hour, then hold the clock there or wherever something on the way failed."""
        self.ledger.limit_clock(hour)
        try:
            self._advance_clock(hour)
        finally:
            self.ledger.limit_clock(self.ledger.hour)

    def advance_to(self, hour):
        """Process every due action once, including freight arriving at the same hour."""
        if amount(hour, self.ledger.hour) > DAYS * 24:
            raise ValueError("outside the test month")
        if self.ledger.hour != self._finished:
            raise ValueError(f"work due at hour {self.ledger.hour} failed. Continue from an earlier save")
        for day in range(self.ledger.hour // 24 + 1, min(DAYS, hour // 24 + 1) + 1):
            schedule = [(8, self._shift), (12, self._deliver), (18, self._close)]
            if day == 4:
                schedule.insert(0, (7, self._repay))
            for clock, action in schedule:
                due = (day - 1) * 24 + clock
                if self.ledger.hour < due <= hour:
                    self._wait_until(due)
                    action(day)
        self._wait_until(hour)
        self._finished = hour

    def _bank_report(self):
        book = self.ledger
        return dict(cash=book.balance("vault"), loans=book.total_loans, claims=book.total_claims,
                    mine_claim=book.claim("mine"), rescue_claim=book.claim("rescue"),
                    depositor_claim=book.claim("depositor"), equity=book.equity)

    def report(self):
        """Return current bank balances and completed days, detached from the simulation."""
        book = self.ledger
        return dict(evidence_type="synthetic", hour=book.hour, daily=deepcopy(self._daily),
                    cash_before_payroll=self._cash_before_payroll, first_paid_shift=self._first_paid_shift,
                    **self._bank_report(),
                    physical_coin=book.total(), backlog=self._daily[-1]["backlog"] if self._daily else 0)

    def to_json(self):
        return json.dumps(dict(plan=self._plan, ledger=json.loads(self.ledger.to_json())),
                          sort_keys=True, separators=(",", ":"))

    @classmethod
    def from_json(cls, text):
        """Rebuild the schedule and replay only external decisions, then check the journal."""
        try:
            raw = json.loads(text, object_pairs_hook=unique_fields)
            saved = Ledger.from_json(json.dumps(raw["ledger"]))
            run = cls(**raw["plan"])
            for event in saved.events:
                if event["id"].startswith("payday:") or event["kind"] == "shipment_arrival":
                    continue
                run.advance_to(event["hour"])
                run.ledger.replay(event)
            run.advance_to(saved.hour)
            if raw != json.loads(run.to_json()):
                raise ValueError("journal does not match the payday schedule")
            return run
        except (KeyError, TypeError) as error:
            raise ValueError("malformed payday snapshot") from error


def run_payday(days=4, **options):
    run = Payday(**options)
    run.advance_to(_day(days) * 24)
    return run.report()


def payday_report():
    """Deterministic roadmap comparisons from the same synthetic opening balances."""
    halt = (1, 2, 3)
    return {
        "normal": run_payday(),
        "one_load": run_payday(theft=400),
        "two_loads": run_payday(theft=800),
        "rescue": run_payday(theft=800, rescue=200),
        "withdrawal": run_payday(withdrawal=800),
        "halt": run_payday(halt_days=halt),
        "replacement": run_payday(halt_days=halt, replacement_day=3),
        "month": run_payday(DAYS),
        "disrupted_month": run_payday(DAYS, theft=800, replacement_day=5),
    }
