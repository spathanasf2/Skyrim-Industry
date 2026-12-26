"""The Whiterun branch of the first release. Its rules no longer change.

Saves of that release are checked with them, and branch.adopt() goes on from here.

Payday stops after 30 days: its seam and its buyer run dry and nobody spends their
earnings. Here wages and profits return to the guard captain as taxes, the branch lends
to him if he runs out, and ore and worn-out swords cross a metered boundary. The same
four days can repeat for years. All quantities are synthetic test values. PAYDAY selects
the original month for comparison.

Every rule reads holdings, never causes. A theft and an equal withdrawal leave the same
coin in the vault, so the mine and the forge cannot tell them apart.
"""

import argparse
from dataclasses import dataclass


PAYROLL, BLOCK = 600, 4  # One payment covers the rest of a four-day block
BUFFER, BID_SHORT, SWORDS, PRICE = 20, 20, 5, 50
PATIENCE = 4 * SWORDS  # Overdue swords the captain still waits for. He gives older orders up
INSTALMENT, RESERVE = 600, 1200
MINE_KEEP, FORGE_KEEP, TOWN_KEEP = 2000, 400, 600
UPKEEP, CREW_SPEND, ARMORY = 100, 150, 60
RETAIL, SCARCITY, RETAIL_MAX = 60, 6, 120  # Rack price, rise per overdue sword, ceiling
PAID, ACCOUNT_SHORT, VAULT_SHORT = 0, 1, 2  # Notices posted at the mine each morning


@dataclass(frozen=True)
class Rules:
    circular: bool = True  # False stops at day 30, with a finite seam and coin that nobody spends
    bid: int = 17  # Paid for an ingot in normal times. Leaves the mine a little more than its wages
    dig: int = 10
    dig_short: int = 14  # Paid overtime while the smith holds less than the buffer
    load: int = 14
    craft: int = 6
    room: int = 30  # Iron the forge can hold
    pile: int = 40  # Iron left at the mine before digging stops
    rack: int = 2  # Finished swords kept for walk-in customers


LIVE = Rules()
PAYDAY = Rules(circular=False, bid=15, dig_short=10, load=10, craft=5, room=10**6, pile=10**6, rack=0)

# The night before a payday. An undisturbed town looks like this again every four days.
OPENING = dict(vault=1370, town=600, mine=0, crew=0, forge=400, buyer=7830, customer=0,
               mine_iron=0, forge_iron=20, forge_sword=2, buyer_sword=60,
               loan=4800, mine_claim=2170, customer_claim=3000, player_claim=0, advance=0,
               ahead=0, backlog=0, paid_day=0, ore_in=0, swords_out=0, coin_in=0, iron_in=0, sword_in=0)
# The original month opens like payday.Payday. PAYDAY starts from here.
FIRST_MONTH = dict(OPENING, vault=1200, buyer=8000, forge_sword=0, buyer_sword=0, mine_claim=2000)
COIN = ("vault", "town", "mine", "crew", "forge", "buyer", "customer")
IRON = ("mine_iron", "forge_iron")
CLAIMS = ("mine_claim", "customer_claim", "player_claim")
BALANCES = tuple(k for k in OPENING if k not in ("coin_in", "iron_in", "sword_in"))


def bid(stock, rules=LIVE):
    """What the smith offers for one ingot."""
    return BID_SHORT if stock < BUFFER else rules.bid


def retail(backlog):
    """What a walk-in customer pays for a sword on the rack."""
    return min(RETAIL_MAX, RETAIL + SCARCITY * backlog)


class Branch:
    """One flat state of whole numbers. Hour 0 is the midnight before the first shift.

    coin_in, iron_in and sword_in count what the player has brought, less what the
    player has taken or been paid. They are negative after a theft. A physical count
    can surprise the books, so vault, mine, forge_iron and forge_sword may briefly be
    below zero. Rules then treat the holding as empty until later income covers the gap.
    """

    def __init__(self, rules=LIVE, **opening):
        if set(opening) - set(OPENING) or any(type(value) is not int for value in opening.values()):
            raise ValueError("expected whole opening balances under known names")
        self.rules, self.hour, self.rows, self._row = rules, 0, [], {}
        self.__dict__.update(OPENING if rules.circular else FIRST_MONTH, **opening)
        self.notice, self.short, self.notice_day = PAID, 0, 0
        # The last strike: its first day, the coin lacking on that day and the days lost so far
        self.strike_first, self.strike_short, self.strike_lost = 0, 0, 0
        self.rescue = 0  # The captain's part of the latest payroll
        self._start = self.coin, self.iron
        self._schedule = {7: self._morning, 8: self._shift, 12: self._deliver, 18: self._close}
        if rules.circular:
            self._schedule.update({9: self._lend, 19: self._bank, 20: self._spend})

    # --- Decisions made outside the schedule

    def outside(self, holding, change):
        """The player added or removed something physically. No claim and no reason recorded."""
        counter = {"vault": "coin_in", "mine": "coin_in",
                   "forge_iron": "iron_in", "forge_sword": "sword_in"}.get(holding)
        if counter is None or type(change) is not int:
            raise ValueError("expected a physical holding and a whole change")
        setattr(self, holding, getattr(self, holding) + change)
        setattr(self, counter, getattr(self, counter) + change)

    def take(self, amount):
        """Carry off up to this much coin."""
        taken = min(_count(amount), max(0, self.vault))
        self.outside("vault", -taken)
        return taken

    def deposit(self, amount):
        self.vault += _count(amount)
        self.coin_in += amount
        self.player_claim += amount
        return amount

    @property
    def payable(self):
        """What the clerk can hand out of the player's account today.

        The player is last in line. If the branch owes more than it owns, that much stays unpaid.
        """
        short = min(0, self.equity) if self.rules.circular else 0
        return max(0, min(self.player_claim + short, self.vault))

    def withdraw(self, amount):
        paid = min(_count(amount), self.payable)
        self.vault -= paid
        self.coin_in -= paid
        self.player_claim -= paid
        return paid

    def customer_withdraws(self, amount):
        """A private depositor collects cash and keeps it at home."""
        paid = min(_count(amount), self.customer_claim, max(0, self.vault))
        self.vault -= paid
        self.customer += paid
        self.customer_claim -= paid
        return paid

    def sell_iron(self, amount):
        """Returns ingots taken and coin paid, at one bid quoted before the sale.

        The smith turns to visitors only while he is short. While the crew works he also keeps room for
        the mine, so an honest trade never starves it.
        """
        price, space = bid(self.forge_iron, self.rules), BUFFER - self.forge_iron
        if not self.rules.circular or space > 0 and self.notice != PAID:
            space = self.rules.room - self.forge_iron
        sold = max(0, min(_count(amount), space, self.forge // price))
        self.forge_iron += sold
        self.iron_in += sold
        self.forge -= sold * price
        self.coin_in -= sold * price
        return sold, sold * price

    def deliver_swords(self, amount):
        """Fill overdue orders for the guard captain at the contract price."""
        sold = min(_count(amount), self.backlog, self.buyer // PRICE)
        self.backlog -= sold
        self.buyer_sword += sold
        self.sword_in += sold
        self.buyer -= sold * PRICE
        self.coin_in -= sold * PRICE
        self.ahead = min(self.ahead, self.backlog)  # The smith owes nobody a sword that is no longer wanted
        return sold, sold * PRICE

    def buy_sword(self):
        """Sell one sword from the rack. Returns the price, or 0 if there is none."""
        if self.forge_sword < 1:
            return 0
        price = retail(self.backlog)
        self.forge_sword -= 1
        self.sword_in -= 1
        self.forge += price
        self.coin_in += price
        return price

    def buy_on_account(self):
        """The same, but the branch pays the smith from the vault and charges the player's account."""
        price = retail(self.backlog)
        if self.forge_sword < 1 or self.payable < price:
            return 0
        self.vault -= price
        self.player_claim -= price
        self.forge_sword -= 1
        self.sword_in -= 1
        self.forge += price
        return price

    # --- The daily schedule

    def advance_to(self, hour):
        """Run every due action in order, however long the wait was."""
        if type(hour) is not int or hour < self.hour:
            raise ValueError("expected a later whole hour")
        if not self.rules.circular and hour > 720:
            raise ValueError("outside the test month")
        while self.hour < hour:
            self.hour += 1
            action = self._schedule.get(self.hour % 24)
            if action:
                action(self.hour // 24 + 1)

    def _morning(self, day):
        """07:00. The captain pays ahead for overdue swords if the smith cannot afford a day's iron.

        In the original month a borrower repays 600 on day 4 instead.
        """
        if not self.rules.circular:
            if day == BLOCK:
                paid = min(INSTALMENT, self.town, self.loan)
                self.town -= paid
                self.vault += paid
                self.loan -= paid
        elif max(0, self.forge_iron) + self.forge // BID_SHORT < 2 * SWORDS:
            ahead = max(0, min(SWORDS, self.backlog - self.ahead, self.buyer // PRICE))
            self.ahead += ahead
            self.buyer -= ahead * PRICE
            self.forge += ahead * PRICE

    def _shift(self, day):
        """08:00. Pay the crew once per block, retrying each morning. Only a paid crew digs.

        The coin comes out of the vault. If the payroll before was late or missing, the captain hands
        the crew what the vault lacks. The branch lends the mine whatever its account lacks.
        """
        block, live = day - (day - 1) % BLOCK, self.rules.circular
        if not live and day == block > 1:
            self._bank(day)
        self._row = dict(day=day, shift_cash=self.vault, shift_claim=self.mine_claim,
                         prepaid=self.paid_day >= block, delivered=0)
        gap = max(0, PAYROLL - max(0, self.vault))
        rescued = live and block > 1 and self.paid_day != block - BLOCK and gap <= self.buyer
        if self.paid_day < block and (rescued or not gap) and (live or self.mine_claim >= PAYROLL):
            drawn = PAYROLL - gap
            lent = max(0, drawn - self.mine_claim)
            self.vault -= drawn
            self.mine_claim += lent - drawn
            self.loan += lent
            self.buyer -= gap
            self.advance += gap
            self.crew += PAYROLL
            self.paid_day, self.rescue = day, gap
        paid = self.paid_day >= block
        self.notice, self.short, self.notice_day = PAID, 0, day
        if paid:
            dug = self.rules.dig_short if self.forge_iron < BUFFER else self.rules.dig
            dug = max(0, min(dug, self.rules.pile - self.mine_iron))
            if not live:
                dug = min(dug, 320 - self.ore_in)
            self.mine_iron += dug
            self.ore_in += dug
        elif not live and self.mine_claim < PAYROLL:
            self.notice, self.short = ACCOUNT_SHORT, PAYROLL - self.mine_claim
        else:
            self.notice, self.short = VAULT_SHORT, PAYROLL - self.vault
        if not paid:
            if day != self.strike_first + self.strike_lost:
                self.strike_first, self.strike_short, self.strike_lost = day, self.short, 0
            self.strike_lost += 1
        self._row.update(paid=paid, notice=self.notice, short=self.short, strike_first=self.strike_first,
                         strike_short=self.strike_short, strike_lost=self.strike_lost, rescue=self.rescue)

    def _lend(self, day):
        """09:00. The mine draws its profit from the coin above the reserve, and the branch may lend.

        The profit repays the captain first. While the branch owes more than it owns, the mine leaves the
        rest to it. The branch lends that coin on to the town, so it recovers and nothing lies idle.
        Only the loan account shows it. Every coin goes the same way after a theft as after a withdrawal.
        Only a captain who cannot pay for a day's swords gets a loan himself.
        """
        profit = max(0, min(self.vault - RESERVE, self.mine_claim - MINE_KEEP))
        repaid = min(profit, self.advance)
        left = min(profit - repaid, max(0, -self.equity))
        self.mine_claim -= profit
        self.vault -= profit
        self.loan += left
        self.buyer += repaid
        self.advance -= repaid
        self.town += profit - repaid
        lent = max(0, min(self.vault - RESERVE, SWORDS * PRICE - self.buyer))
        self.vault -= lent
        self.buyer += lent
        self.loan += lent

    def _deliver(self, day):
        """12:00. The smith quotes once, then buys what is there, fits and can be paid for."""
        price = bid(self.forge_iron, self.rules)
        sold = max(0, min(self.rules.load, self.mine_iron, self.forge // price,
                          self.rules.room - self.forge_iron))
        self.mine_iron -= sold
        self.forge_iron += sold
        self.forge -= sold * price
        self.mine += sold * price
        self._row["delivered"] = sold

    def _close(self, day):
        """18:00. Orders come first. Spare capacity refills the rack, which is not used for orders."""
        funded = self.buyer // PRICE + self.ahead
        ordered = min(SWORDS, max(0, funded - self.backlog))
        due = self.backlog + ordered
        # The original month also builds swords the captain cannot pay for.
        wanted = min(due, funded) if self.rules.circular else due
        spare = max(0, self.forge_sword - self.rules.rack)
        made = min(self.rules.craft, max(0, wanted + self.rules.rack - self.forge_sword),
                   max(0, self.forge_iron) // 2)
        sold = min(due, funded, made + spare)
        self.forge_iron -= 2 * made
        self.forge_sword += made - sold
        self.buyer_sword += sold
        charged = max(0, sold - self.ahead)
        self.ahead -= sold - charged
        self.buyer -= charged * PRICE
        self.forge += charged * PRICE
        self.backlog = due - sold
        if self.rules.circular:
            lapsed = max(0, self.backlog - PATIENCE)
            self.backlog -= lapsed
            self.ahead = max(0, self.ahead - lapsed)
        self._row.update(ordered=ordered, made=made, sold=sold, backlog=self.backlog,
                         stock=self.forge_iron, bid=bid(self.forge_iron, self.rules))
        if not self.rules.circular:
            self._record()

    def _bank(self, day):
        """19:00. The mine deposits the day's takings."""
        takings = max(0, self.mine)
        self.vault += takings
        self.mine_claim += takings
        self.mine -= takings

    def _spend(self, day):
        """20:00. Wages, profit and upkeep pass through town and return as the captain's levy."""
        for payer, spent in (("buyer", min(UPKEEP, self.buyer)), ("crew", min(CREW_SPEND, self.crew)),
                             ("forge", max(0, self.forge - FORGE_KEEP))):
            setattr(self, payer, getattr(self, payer) - spent)
            self.town += spent
        levy = max(0, self.town - TOWN_KEEP)
        self.town -= levy
        self.buyer += levy
        worn = max(0, self.buyer_sword - ARMORY)
        self.buyer_sword -= worn
        self.swords_out += worn
        self._record()

    def _record(self):
        self.rows.append(dict(self._row, **{k: getattr(self, k) for k in BALANCES if k != "backlog"}))

    # --- Checks

    @property
    def coin(self):
        """All coin in the town's hands, less what came from outside. Never changes."""
        return sum(getattr(self, k) for k in COIN) - self.coin_in

    @property
    def iron(self):
        """Iron, counting two per sword, less what crossed the boundary. Never changes."""
        swords = self.forge_sword + self.buyer_sword + self.swords_out - self.sword_in
        return sum(getattr(self, k) for k in IRON) + 2 * swords - self.ore_in - self.iron_in

    @property
    def equity(self):
        return self.vault + self.loan - sum(getattr(self, k) for k in CLAIMS)

    def check(self):
        """Raise if coin or iron appeared, vanished or went to a holding below zero."""
        if (self.coin, self.iron) != self._start:
            raise ValueError("coin or iron was not conserved")
        if min(getattr(self, k) for k in BALANCES) < 0:
            raise ValueError("a holding fell below zero")
        return self


def _count(value):
    if type(value) is not int or value < 0:
        raise ValueError("expected a whole amount")
    return value


def run(days=8, *, take=0, customer=0, deposit=0, before=0, rules=LIVE):
    """Make one set of decisions at an hour, then run whole days."""
    branch = Branch(rules)
    branch.advance_to(before)
    branch.take(take)
    branch.customer_withdraws(customer)
    branch.deposit(deposit)
    branch.advance_to(days * 24)
    return branch.check()


CASES = {
    "Nothing happens": {},
    "Carry off 400": dict(take=400),
    "Carry off 800": dict(take=800),
    "A customer withdraws 800": dict(customer=800),
    "Carry off 800, deposit 200": dict(take=800, deposit=200),
    "Carry off 1200": dict(take=1200),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--days", type=int, default=12)
    parser.add_argument("--before", type=int, default=0, help="hour of the decision (default: 0)")
    args = parser.parse_args()
    print(f"Synthetic. Decisions at hour {args.before}, then {args.days} days.")
    for title, choice in CASES.items():
        branch = run(args.days, before=args.before, **choice)
        rows = branch.rows
        print(f"\n{title}\n  equity {branch.equity}, customers' claim {branch.customer_claim}")
        for label, key in (("crew paid", "paid"), ("swords made", "made"), ("iron left", "stock"),
                           ("iron bid", "bid"), ("overdue", "backlog")):
            print(f"  {label:12}" + "".join(f"{int(row[key]):4}" for row in rows))


if __name__ == "__main__":
    main()
