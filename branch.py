"""The Whiterun branch in whole numbers. SIBranch.psc repeats the rules of the day, by the same names in the same order.

    wages taken > miners save, then look for food > no ore > no loads > few swords > dear swords > and slowly back

Wages are earned day by day and paid every fourth morning, in coin. The clerk keeps a cushion for her other
customers. What a robbery changes comes late, because everybody has put something aside: the crew its savings, the
pit a pile, the smith iron and ten swords. Prices follow the stock, once a day. Nothing is timed.

Every rule reads holdings, never causes. A theft and an equal withdrawal leave the same coin in the vault, so the
mine and the forge cannot tell them apart. All quantities are synthetic test values. branch_one.py has the rules of
the first release, and adopt() goes on with a town that has lived by them.
"""

import argparse


# Coin and time
PAYDAYS, WAGE = 4, 150  # Days between two paydays, and what a crew of four earns in a day
PAYROLL = PAYDAYS * WAGE
CUSHION = 500  # The clerk pays wages only from what lies above this
RESERVE, MINE_KEEP, FORGE_KEEP, TOWN_KEEP, UPKEEP = 1200, 2000, 600, 600, 100
FEE, FAMILY = 30, 250  # For whoever carries the wages. What an old family fetches at somebody's first visit
OTHER, HEARD = 870, 8  # What the other family fetches, and how many days it takes until it has heard of that visit
GRANT = 25  # What the Jarl's steward sends the captain each evening, until all that strangers took has been made good
# Goods
HANDS, DIG, PILE, LOAD, ROOM, BUFFER = 4, 14, 30, 14, 40, 20
SWORDS, CRAFT, RACK, KEEP, ARMORY, PATIENCE = 5, 6, 10, 2, 60, 20
PRICE, BID, BID_SHORT, RETAIL = 50, 17, 20, 60
# A crew without wages: a day's food for four, days until somebody leaves, and the most wages that it waits for
BREAD, STAY, TRUST = 75, 3, 1800
ERRANDS = 3  # Days until somebody else carries the iron of a dead porter
OLD_TOOL, NEW_TOOL = 5, 20  # A pickaxe at the general store, and a new one from the smith, out of one ingot
BROKK, ASGRIM, FLAVIAN, HALLBERA = range(4)
STAYING = (HALLBERA, ASGRIM, FLAVIAN)  # Who holds out longest. New hands leave before them and have no names
# The captain adds what the wages lack once a sword is a percent dearer for every two coins. After two weeks he asks
# for twenty percent less each day
COINS, ALARM, WAITS, PRESSURE = 2, 900, 14, 20
# Prices in percent of a quiet day's
FULL = PILE + ROOM - 4 * SWORDS  # Iron at the pit and at the smithy on a quiet morning
CAP, UP, DOWN, DROUGHT, DESPERATE = 600, 4, 20, 20, 300
SCARCE = 150  # What a smith without any iron in sight adds to the price of a sword
PAID, SHORT, ON_THE_ROAD = 0, 2, 3

# The night before a payday. An undisturbed town looks like this again every four days
OPENING = dict(vault=1370, town=600, mine=0, crew=279, forge=600, buyer=7351, customer=0, pouch=0,
               mine_iron=20, pack=0, forge_iron=30, forge_sword=10, buyer_sword=60,
               loan=4800, mine_claim=2170, customer_claim=3000, player_claim=0, advance=0,
               ahead=0, backlog=0, paid_day=0, wages_sent=0, signed=0, owed=PAYROLL, due_day=1,
               hands=HANDS, hungry=0, meals=0, hired=0, shelf=0, dry=0, sword_at=100, iron_at=100,
               ore_in=0, swords_out=0, picks_out=0, coin_in=0, iron_in=0, sword_in=0)
COIN = ("vault", "town", "mine", "crew", "forge", "buyer", "customer", "pouch")
IRON = ("mine_iron", "pack", "forge_iron")
CLAIMS = ("mine_claim", "customer_claim", "player_claim")
BALANCES = tuple(k for k in OPENING if k not in ("coin_in", "iron_in", "sword_in"))


def part(whole, hands):
    """The share of so many hands in what the whole crew digs, earns or eats in a day."""
    return whole * hands // HANDS


def follow(price, wanted):
    """One day's step of a price toward what the stock calls for: up by a quarter at most, down by a twentieth."""
    if wanted > price:
        return price + min(wanted - price, price // UP)
    return price - min(price - wanted, price // DOWN)


class Branch:
    """One flat state of whole numbers. Hour 0 is the midnight before the first payday.

    coin_in, iron_in and sword_in count what strangers have brought, less what they have taken or been paid. A count
    of real things can surprise the books, so a holding may be below zero for a while. Rules then treat it as empty.

    crew is the purse of Asgrim, Flavian and Hallbera together, pouch what Brokk holds for the next wages, and pack
    what the porter carries from ten to noon. Without people nobody has a pocket or a pickaxe to lose. The battery
    plays such towns of figures.
    """

    def __init__(self, people=True, **opening):
        if set(opening) - set(OPENING) or any(type(value) is not int for value in opening.values()):
            raise ValueError("expected whole opening balances under known names")
        self.hour, self.rows, self._row = 0, [], {}
        self.__dict__.update(OPENING, **opening)
        self.notice, self.short, self.notice_day = PAID, 0, 0
        # The last strike: its first day, the coin lacking on that day and the days lost so far
        self.strike_first, self.strike_short, self.strike_lost = 0, 0, 0
        self.rescue = 0  # The captain's part of the latest payroll
        self.out, self.fed, self.inn, self.food = False, 0, 0, 0
        self.people, self.dead, self.tools = people, [False] * 4, [0, 1, 1, 1]
        self.gift = False  # Somebody has given Hallbera a pickaxe. She does not sell that one
        self.trader = people  # Somebody at the general store can pay for a pickaxe
        self.heard = 0  # From this day on the other family knows whose coin lies beside its own
        self.porter_back = 0  # From this day on somebody carries the iron down again
        # What he took at ten, and how much was missing at noon since a sword last had its usual price. Only shown
        self.loaded, self.load_gone = 0, 0
        self.granted = 0  # All that the steward has sent. Only for checks
        self._start = self.coin, self.iron
        self._schedule = {7: self._morning, 8: self._shift, 9: self._lend, 10: self._leave, 12: self._deliver,
                          18: self._close, 19: self._bank, 20: self._spend}

    # --- What strangers do

    def outside(self, holding, change):
        """Somebody added or removed something physically. No claim and no reason recorded.

        For the town that is the innkeeper's pocket, which nobody fills up before the crew comes again. For meals it is
        the food in all four pockets.
        """
        counter = {"vault": "coin_in", "mine": "coin_in", "pouch": "coin_in", "crew": "coin_in", "town": "coin_in",
                   "mine_iron": "iron_in", "pack": "iron_in", "forge_iron": "iron_in", "forge_sword": "sword_in",
                   "meals": None}
        if holding not in counter or type(change) is not int:
            raise ValueError("expected a physical holding and a whole change")
        setattr(self, holding, getattr(self, holding) + change)
        if holding == "town":
            self.inn += min(0, change)
        if counter[holding]:
            setattr(self, counter[holding], getattr(self, counter[holding]) + change)

    def take(self, amount, holding="vault"):
        """Carry off up to this much."""
        taken = min(_count(amount), max(0, getattr(self, holding)))
        self.outside(holding, -taken)
        return taken

    def deposit(self, amount):
        self.vault += _count(amount)
        self.coin_in += amount
        self.player_claim += amount
        self.wages_sent = max(0, self.wages_sent - amount)  # Wages brought back are no longer on the road
        return amount

    @property
    def payable(self):
        """What the clerk can hand out of the player's account today.

        The player is last in line. If the branch owes more than it owns, that much stays unpaid.
        """
        return max(0, min(self.player_claim + min(0, self.equity), self.vault))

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

    @property
    def lacking(self):
        """What the foreman still needs for the next wages."""
        return max(0, max(PAYROLL, self.owed) - max(0, self.pouch))

    def first_visit(self):
        """At a visitor's first call one of the old families has just fetched coin, never so much that the next
        wages are missing. A week later the other one has heard of it. While the crew waits for its wages nobody
        fetches any, or a rescuer who has brought the sum that was missing would be asked for more."""
        if self.customer or self.notice != PAID:
            return 0
        got = self.customer_withdraws(max(0, min(FAMILY, self.vault - self.lacking)))
        if got:
            self.heard = self.hour // 24 + 1 + HEARD
        return got

    def entrust(self):
        """The clerk hands what the foreman lacks to a carrier. It stays on his account until the foreman signs.

        Nobody who owes the bank gets any, and nobody gets the same wages twice."""
        due = self.lacking
        if self.player_claim < 0 or self.wages_sent or self.vault < due or self.dead[BROKK]:
            return 0
        self.vault -= due
        self.coin_in -= due
        self.player_claim -= due
        self.wages_sent = due
        return due

    def hand_over(self, amount):
        """The foreman takes coin for the wages, whoever's it is, and signs. The mine's account pays it to the giver's.

        He signs for no more than one payroll until it has been paid, so whoever steals it back can bring it again,
        but for nothing, not even the fee. That goes to whoever brings the last of what the clerk has sent.
        """
        got = 0 if self.dead[BROKK] else min(_count(amount), self.lacking)
        credit = min(got, max(0, max(PAYROLL, self.owed) - self.signed))
        self.signed += credit
        credit += FEE if credit and 0 < self.wages_sent <= got else 0
        lent = max(0, credit - self.mine_claim)
        self.pouch += got
        self.coin_in += got
        self.player_claim += credit
        self.mine_claim += lent - credit
        self.loan += lent
        self.wages_sent = max(0, self.wages_sent - got)
        return got

    def retail(self):
        """What a sword from the rack costs an account."""
        return RETAIL * self.sword_at // 100

    def reward(self):
        """What the captain pays a stranger for a late sword. The smith gets what his contract says."""
        return PRICE * min(DESPERATE, self.sword_at) // 100

    def offer(self):
        """What the smith pays a stranger for one ingot. More than half a sword's price would be a loss."""
        return min(PRICE // 2, BID * self.iron_at // 100)

    def sell_iron(self, amount):
        """Returns ingots taken and coin paid, at one bid quoted before the sale.

        The smith turns to visitors only while he is short and wages are late or nobody digs. In good times the mine
        brings enough, so a trade never starves it and nobody sells him his own iron.
        """
        price, space = self.offer(), 0
        if self.forge_iron < BUFFER and (self.notice != PAID or self.out):
            space = ROOM - self.forge_iron
        sold = max(0, min(_count(amount), space, self.forge // price))
        self.forge_iron += sold
        self.iron_in += sold
        self.forge -= sold * price
        self.coin_in -= sold * price
        return sold, sold * price

    def deliver_swords(self, amount):
        """Fill overdue orders for the guard captain at his price of the day."""
        price = self.reward()
        sold = min(_count(amount), self.backlog, self.buyer // price)
        self.backlog -= sold
        self.ahead = min(self.ahead, self.backlog)  # The smith owes no sword that is no longer wanted
        self.buyer_sword += sold
        self.sword_in += sold
        self.buyer -= sold * price
        self.coin_in -= sold * price
        return sold, sold * price

    def buy_sword(self, price=None):
        """One from the rack. A shop's window has a price of its own, and all of it goes to the smith."""
        if self.forge_sword < 1:
            return 0
        price = self.retail() if price is None else _count(price)
        self.forge_sword -= 1
        self.sword_in -= 1
        self.forge += price
        self.coin_in += price
        return price

    def buy_on_account(self):
        """The branch pays the smith from the vault and charges the player's account."""
        price = self.retail()
        if self.forge_sword < 1 or self.payable < price:
            return 0
        self.vault -= price
        self.player_claim -= price
        self.forge_sword -= 1
        self.sword_in -= 1
        self.forge += price
        return price

    def buy_tool(self):
        """Somebody buys a miner's pickaxe at the general store. Its coin is not a part of the books."""
        self.shelf = max(0, self.shelf - 1)

    def tool(self, i, change):
        """Somebody takes a pickaxe out of a pocket or puts one in. Nobody digs without one."""
        self.tools[i] = max(0, self.tools[i] + change)
        self.gift = self.gift or i == HALLBERA and change > 0

    def kill(self, i):
        """What a dead miner carried goes to the others. What Brokk held for the wages goes back to the vault."""
        if self.dead[i]:
            return
        self.dead[i] = True
        self.hands = min(self.hands, self.members)
        if i == BROKK:
            self.vault += self.pouch
            self.mine_claim += self.pouch
            self.pouch = 0

    def kill_porter(self):
        """His load lies on his body and is out of the books. After three days Brokk has found another back."""
        self.iron_in -= self.pack
        self.pack, self.loaded, self.porter_back = 0, 0, self.hour // 24 + 1 + ERRANDS

    # --- Who is there

    @property
    def members(self):
        """People that the mine has, here or away."""
        return HANDS - sum(self.dead) + self.hired

    def present(self, i):
        """Whether one of the four is still in town. Brokk never leaves."""
        if not self.people or self.dead[i]:
            return False
        if i == BROKK:
            return True
        stay = (BROKK, *STAYING[:STAYING.index(i)])  # Whoever would leave after him
        return self.hands > sum(not self.dead[k] for k in stay)

    def day_of(self, i):
        """What each does by day: 0 works, 1 waits, 2 looks for food, 3 has left town, 4 begs and keeps the gift."""
        if i == BROKK:  # He asks at the bank as long as wages are due that he does not hold
            return int(self.hour // 24 + 1 >= self.due_day and self.pouch < self.owed)
        if not self.present(i):
            return 3
        if not self.out:
            return int(self.tools[i] < 1)
        if self.hungry == 1:
            return 1
        return 4 if i == HALLBERA and self.gift and self.tools[i] > 0 else 2

    def purses(self):
        """The coin that each of the four carries. Brokk has what he holds for the next wages. The crew's purse lies in
        equal parts with those of the others who are in town, and the first of them gets the odd coin."""
        here, rest, coins = [i for i in range(HANDS) if i != BROKK and self.present(i)], max(0, self.crew), [0] * HANDS
        coins[BROKK] = max(0, self.pouch)
        for sharers, i in zip(range(len(here), 0, -1), here):
            coins[i] = -(-rest // sharers)
            rest -= coins[i]
        return coins

    def supper(self, i):
        """Whether he goes to the inn tonight."""
        return self.present(i) and self.notice == PAID and not self.out and self.crew >= 20

    # --- The daily schedule

    def advance_to(self, hour):
        """Run every due action in order, however long the wait was."""
        while self.hour < hour:
            self.hour += 1
            action = self._schedule.get(self.hour % 24)
            if action:
                action(self.hour // 24 + 1)

    def _morning(self, day):
        """07:00. The prices of the day follow the stock. Then the captain pays ahead for overdue swords if the smith
        cannot afford a day's iron."""
        gone = max(0, FULL - max(0, self.mine_iron) - max(0, self.forge_iron))
        blades = max(0, RACK - max(0, self.forge_sword))
        self.sword_at = follow(self.sword_at, min(CAP, 100 + 100 * blades // RACK + SCARCE * gone // FULL
                                                  + 25 * self.backlog // SWORDS + 10 * self.dry))
        self.iron_at = follow(self.iron_at, min(CAP, 100 + 250 * gone // FULL + 10 * self.dry))
        if self.sword_at == 100 and not self.out:
            self.load_gone = 0
        if max(0, self.forge_iron) + self.forge // BID_SHORT < 2 * SWORDS:
            more = max(0, min(SWORDS, self.backlog - self.ahead, self.buyer // PRICE))
            self.ahead += more
            self.buyer -= more * PRICE
            self.forge += more * PRICE

    def late_days(self, day):
        """Mornings in a row on which the wages could not be paid, before this one."""
        return self.strike_lost if day == self.strike_first + self.strike_lost else 0

    def _shift(self, day):
        """08:00. Pay what is owed, or try again tomorrow. Then dig, or look for food.

        Brokk's pocket pays first, then the clerk, who keeps the cushion. The captain adds what is lacking once swords
        are dear enough. It is all or nothing. Wages that a carrier has are not paid twice, but only for one morning.
        Then they count as lost. A crew that cannot buy bread looks for food, and people leave. A meal is as good as a
        day's pay.
        """
        self._row = dict(day=day, shift_cash=self.vault, shift_claim=self.mine_claim, delivered=0)
        self.rescue, late_days = 0, self.late_days(day)
        waiting = day >= self.due_day and self.wages_sent > 0
        if day >= self.due_day and not waiting:  # Nobody goes home from a payday with less than a day's wage
            self.owed = max(self.owed, part(WAGE, self.hands))
        own = min(self.owed, max(0, self.pouch))
        if day >= self.due_day and not waiting:
            gap = max(0, self.owed - own - max(0, self.vault - CUSHION))
            alarm = 100 + min(ALARM, gap) // COINS - PRESSURE * max(0, late_days - WAITS)
            if not gap or gap <= self.buyer and self.sword_at >= alarm:
                drawn = self.owed - own - gap
                lent = max(0, drawn - self.mine_claim)
                self.pouch -= own
                self.vault -= drawn
                self.mine_claim += lent - drawn
                self.loan += lent
                self.buyer -= gap
                self.advance += gap
                self.crew += self.owed
                self.owed, self.signed, self.due_day, self.paid_day, self.rescue = 0, 0, day + PAYDAYS, day, gap
                self.hired = min(sum(self.dead), self.hired + 1)  # Somebody new takes a dead miner's place
        late = day >= self.due_day
        self.notice, self.short, self.notice_day = PAID, 0, day
        if late:
            if waiting:
                self.notice, self.short, self.wages_sent = ON_THE_ROAD, self.owed - own, 0
            else:
                self.notice, self.short = SHORT, self.owed - own + CUSHION - self.vault
            if not late_days:
                self.strike_first, self.strike_short, self.strike_lost = day, self.short, 0
            self.strike_lost += 1
        self.fed = min(self.hands, max(0, self.meals)) if late or self.crew < part(BREAD, self.hands) else 0
        self.out = self.hands > 0 and (self.crew < part(BREAD, self.hands - self.fed) or late and self.owed >= TRUST)
        if self.out:
            self.fed = 0
            self.hungry += 1
            if self.hungry > STAY and self.hungry % STAY == 1 and self.hands > 1:
                self.hands -= 1
        else:
            self.meals -= self.fed
            if not late:
                self.hungry = 0
                self.hands = min(self.members, self.hands + 1)
            workers = self.hands - sum(self.present(i) and self.tools[i] < 1 for i in STAYING)
            dug = max(0, min(part(DIG, workers), PILE - self.mine_iron))
            self.mine_iron += dug
            self.ore_in += dug
            self.owed += part(WAGE, max(0, workers - self.fed))
            if not late:
                self._equip()
        self._row.update(paid=not late, notice=self.notice, short=self.short, strike_first=self.strike_first,
                         strike_short=self.strike_short, strike_lost=self.strike_lost, rescue=self.rescue)

    def _equip(self):
        """Whoever is paid and has no pickaxe buys one and digs from tomorrow on: an old one at the general store, or a
        new one from the smith, who makes it out of an ingot from the pit or his own."""
        for i in (ASGRIM, FLAVIAN, HALLBERA):
            if not self.present(i) or self.tools[i] > 0:
                continue
            if self.shelf > 0 and self.crew >= OLD_TOOL:
                self.shelf -= 1
                self.crew -= OLD_TOOL
                self.coin_in -= OLD_TOOL
                self.tools[i] = 1
            elif self.crew >= NEW_TOOL and max(self.mine_iron, self.forge_iron) > 0:
                self.crew -= NEW_TOOL
                self.forge += NEW_TOOL
                self.picks_out += 1
                if self.mine_iron > 0:
                    self.mine_iron -= 1
                else:
                    self.forge_iron -= 1
                self.tools[i] = 1

    def _lend(self, day):
        """09:00. The mine draws its profit from the coin above the reserve, and the branch may lend. No profit while
        wages are late.

        The profit repays the captain first. While the branch owes more than it owns, the mine leaves the rest to it.
        The branch lends that coin on to the town, so it recovers and nothing lies idle. Only a captain who cannot pay
        for a day's swords gets a loan himself.
        """
        if self.notice != PAID:
            return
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

    def _leave(self, day):
        """10:00. Hallbera is at the general store. The porter takes as much iron as the smith has room for."""
        self._sell_pickaxe()
        if day >= self.porter_back:
            more = max(0, min(LOAD - self.pack, self.mine_iron, ROOM - max(0, self.forge_iron) - self.pack))
            self.mine_iron -= more
            self.pack += more
        self.loaded = self.pack

    def _sell_pickaxe(self):
        """From her second hungry day on Hallbera sells her pickaxe, unless somebody has given it to her. The general
        store pays with coin of its own, which is not a part of the books."""
        if (self.out and self.hungry > 1 and self.present(HALLBERA) and self.tools[HALLBERA] > 0
                and self.trader and not self.gift):
            self.tools[HALLBERA] -= 1
            self.shelf += 1
            self.crew += OLD_TOOL
            self.coin_in += OLD_TOOL

    def _deliver(self, day):
        """12:00. The smith pays for what the porter still has. He takes the rest home."""
        price = BID_SHORT if self.forge_iron < BUFFER else BID
        count = max(0, min(self.pack, self.forge // price, ROOM - self.forge_iron))
        self.load_gone, self.loaded = self.load_gone + max(0, self.loaded - self.pack), 0
        self.mine_iron += self.pack - count
        self.pack = 0
        self.forge_iron += count
        self.forge -= count * price
        self.mine += count * price
        self._row["delivered"] = count

    def _close(self, day):
        """18:00. Orders come first, and the rack serves them before a sword is late. Spare capacity refills it."""
        funded = self.buyer // PRICE + self.ahead
        ordered = min(SWORDS, max(0, funded - self.backlog))
        due = self.backlog + ordered
        wanted = min(due, funded)
        spare = max(0, self.forge_sword - KEEP)
        made = min(CRAFT, max(0, wanted + RACK - self.forge_sword), max(0, self.forge_iron) // 2)
        sold = min(wanted, made + spare)
        self.forge_iron -= 2 * made
        self.forge_sword += made - sold
        self.buyer_sword += sold
        charged = max(0, sold - self.ahead)
        self.ahead -= sold - charged
        self.buyer -= charged * PRICE
        self.forge += charged * PRICE
        self.backlog = due - sold
        lapsed = max(0, self.backlog - PATIENCE)  # The captain gives up on orders beyond four days' worth
        self.backlog -= lapsed
        self.ahead = max(0, self.ahead - lapsed)
        self.dry = min(DROUGHT, self.dry + 1) if self.forge_iron < 2 * SWORDS else max(0, self.dry - 1)
        self._row.update(ordered=ordered, made=made, sold=sold, backlog=self.backlog, stock=self.forge_iron,
                         rack=self.forge_sword)

    def _bank(self, day):
        """19:00. The mine deposits the day's takings. On the evening before a payday, when the strongbox is full, the
        other old family fetches its coin, unless the town has bad days of its own."""
        takings = max(0, self.mine)
        self.vault += takings
        self.mine_claim += takings
        self.mine -= takings
        if self.notice != PAID:
            self.heard = 0
        elif 0 < self.heard <= day and day + 1 == self.due_day and self.sword_at == 100:
            self.heard = 0
            self.customer_withdraws(OTHER)

    def _spend(self, day):
        """20:00. Wages, profit and upkeep pass through town and return as the captain's levy.

        A paid crew spends a quarter of its purse, two thirds of that at the inn. One that waits for its pay, or has
        nothing, buys only bread. The Jarl's steward sends the captain a little while strangers have carried off more
        coin than they brought, so what is stolen comes back into the town one day, and never more than that.
        """
        if self.notice == PAID and not self.out:
            spent = max(0, self.crew) // 4
            self.food = spent // 3
        else:  # Somebody may have died since eight
            spent = self.food = min(max(0, self.crew), part(BREAD, max(0, self.hands - self.fed)))
        self.inn = spent - self.food
        self.crew -= spent
        self.town += spent
        grant = min(GRANT, max(0, -self.coin_in))
        self.buyer += grant
        self.coin_in += grant
        self.granted += grant
        upkeep = min(UPKEEP, self.buyer)
        self.buyer -= upkeep
        self.town += upkeep
        profit = max(0, self.forge - FORGE_KEEP)
        self.forge -= profit
        self.town += profit
        levy = max(0, self.town - TOWN_KEEP)
        self.town -= levy
        self.buyer += levy
        worn = max(0, self.buyer_sword - ARMORY)
        self.buyer_sword -= worn
        self.swords_out += worn
        self.rows.append(dict(self._row, **{k: getattr(self, k) for k in BALANCES if k != "backlog"}, out=self.out,
                              inn=self.inn, food=self.food, fed=self.fed))

    # --- Checks

    @property
    def coin(self):
        """All coin in the town's hands, less what came from outside. Never changes."""
        return sum(getattr(self, k) for k in COIN) - self.coin_in

    @property
    def iron(self):
        """Iron, counting two for a sword and one for a new pickaxe, less what crossed the boundary. Never changes."""
        swords = self.forge_sword + self.buyer_sword + self.swords_out - self.sword_in
        return sum(getattr(self, k) for k in IRON) + 2 * swords + self.picks_out - self.ore_in - self.iron_in

    @property
    def equity(self):
        """What is left for the branch itself once everybody is paid."""
        return self.vault + self.loan - sum(getattr(self, k) for k in CLAIMS)

    def check(self):
        """Raise if coin or iron appeared, vanished or went to a holding below zero.

        Only the player may owe the bank something, and never more than the wages that the crew waits for."""
        if (self.coin, self.iron) != self._start:
            raise ValueError("coin or iron was not conserved")
        low = {k: getattr(self, k) for k in BALANCES if getattr(self, k) < 0 and k != "player_claim"}
        if low or self.player_claim < -TRUST:
            raise ValueError(f"a holding fell below zero: {low} {self.player_claim}")
        return self


def adopt(old):
    """Go on with a town that has lived by the rules of the first release, in the middle of whatever happens there.

    old is a Branch of branch_one.py, or anything with the names of its balances and its hour. Savings and the smith's
    larger purse come from the captain. In a quiet town pit, crate and rack hold what they would have held by now,
    counted as dug. Whoever has only bought swords there leaves at least eighteen ingots, and less than a day's load
    means trouble. Trouble stays trouble.
    """
    town, day, clock = Branch(), old.hour // 24 + 1, old.hour % 24
    for key in (*(k for k in OPENING if hasattr(old, k)), "notice", "short", "notice_day", "strike_first",
                "strike_short", "strike_lost", "rescue", "hour"):
        setattr(town, key, getattr(old, key))
    town._row = dict(getattr(old, "_row", ()))  # What is known of the day so far
    block = day - (day - 1) % PAYDAYS
    if old.paid_day >= block:
        town.due_day, town.owed = block + PAYDAYS, WAGE * (day - old.paid_day + (clock >= 8))
    else:
        town.due_day, town.owed = block, PAYROLL
    for purse, coins in (("crew", OPENING["crew"]), ("forge", 200)):
        coins = max(0, min(coins, town.buyer))
        town.buyer -= coins
        setattr(town, purse, getattr(town, purse) + coins)
    if town.notice == PAID and not town.backlog and town.forge_iron >= LOAD:
        town.mine_iron += 20
        town.forge_iron += 10
        town.forge_sword += 8
        town.ore_in += 46
    if clock in (10, 11):  # The porter is on his way already
        town._leave(day)
    town._start = town.coin, town.iron
    return town


def _count(value):
    if type(value) is not int or value < 0:
        raise ValueError("expected a whole amount")
    return value


# --- A look at some towns

SHOW = (("out for food", "out"), ("hands", "hands"), ("crew's coin", "crew"), ("inn", "inn"), ("food", "food"),
        ("pit", "mine_iron"), ("load", "delivered"), ("smith's iron", "stock"), ("rack", "rack"),
        ("late swords", "backlog"), ("dry", "dry"), ("sword %", "sword_at"), ("ingot %", "iron_at"),
        ("strongbox", "vault"), ("owed", "owed"), ("captain", "buyer"), ("he adds", "rescue"), ("her pickaxe", "shelf"))


def show(town, days):
    """Print the evenings of so many days."""
    rows = town.rows[:days]
    for title, values in (("day", [row["day"] for row in rows]), ("wages late", [not row["paid"] for row in rows]),
                          *((title, [row[key] for row in rows]) for title, key in SHOW)):
        print(f"  {title:13}" + "".join(f"{int(value):5}" for value in values))


def summary(town):
    """What a town went through: late and hungry mornings, the first dearer day, the first one at twice the usual price,
    the dearest day, the first ordinary day after all that, and the most late swords."""
    rows = town.rows
    dear = [row["day"] for row in rows if row["sword_at"] > 100] or [0]
    top = max(row["sword_at"] for row in rows)
    return dict(late=sum(not row["paid"] for row in rows), hungry=sum(row["out"] for row in rows), first=dear[0],
                twice=next((row["day"] for row in rows if row["sword_at"] >= 200), 0), top=top,
                on=next(row["day"] for row in rows if row["sword_at"] == top), normal=dear[-1] + (dear[0] > 0),
                late_swords=max(row["backlog"] for row in rows))


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("take", nargs="*", type=int, default=[0, 500, 870, 1370], help="coins to carry off")
    parser.add_argument("--days", type=int, default=52)
    args = parser.parse_args()
    for amount in args.take:
        town = Branch()
        town.take(amount)
        town.advance_to(24 * 70)
        town.check()
        print(f"\nSynthetic. {amount} coins are taken on the night before a payday, and nobody helps.\n  "
              + ", ".join(f"{key.replace('_', ' ')} {value}" for key, value in summary(town).items()))
        show(town, args.days if amount else 8)


if __name__ == "__main__":
    main()
