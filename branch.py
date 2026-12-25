"""The Whiterun branch of release 2. Whole-number rules that SIBranch.psc repeats in the same order.

    wages taken > miners save, then look for food > no ore > no loads > few swords > dear swords > and slowly back

Wages are earned day by day and paid every fourth morning, in coin. The clerk keeps a cushion for her other
customers. What a robbery changes comes late, because everybody has put something aside: the crew its savings, the
pit a pile, the smith iron and ten swords. Prices follow the stock, once a day. Nothing is timed.

Every rule reads holdings, never causes. A theft and an equal withdrawal leave the same coin in the vault, so the
mine and the forge cannot tell them apart. All quantities are synthetic test values.
"""

import argparse

# Coin and time
PAYDAYS, WAGE = 4, 150  # Days between two paydays, and what the crew of four earns in a day
PAYROLL = PAYDAYS * WAGE
CUSHION = 500  # The clerk pays wages only from what lies above this
RESERVE, MINE_KEEP, FORGE_KEEP, TOWN_KEEP, UPKEEP = 1200, 2000, 600, 600, 100
OTHER, HEARD = 870, 8  # What the other family fetches, so many days after it could have heard of the first visit
GRANT = 25  # What the Jarl's steward sends the captain each evening while strangers have carried off more coin than they brought
FEE, FAMILY = 30, 250  # For whoever carries the wages. What an old family fetches on somebody's first visit
# Goods
HANDS, DIG, PILE, LOAD, ROOM, BUFFER = 4, 14, 30, 14, 40, 20
SWORDS, CRAFT, RACK, KEEP, ARMORY, PATIENCE = 5, 6, 10, 2, 60, 20
PRICE, BID, BID_SHORT, RETAIL = 50, 17, 20, 60
# A crew without wages
BREAD, STAY, TRUST = 75, 3, 1800  # A day's food for four. One leaves after so many hungry days. Most wages they wait for
ERRANDS = 3  # Days until somebody else carries the iron of a dead porter
OLD_TOOL, NEW_TOOL = 5, 20  # A pickaxe at the general store, and a new one from the smith, out of one ingot
BROKK, ASGRIM, FLAVIAN, HALLBERA = range(4)
STAYING = (HALLBERA, ASGRIM, FLAVIAN)  # Who holds out longest. The new hands after them have no names
# The captain adds what is lacking to the wages at so many coins for each percent, sooner after two weeks
COINS, ALARM, WAITS, PRESSURE = 2, 900, 14, 20
# Prices in percent of a quiet day's
FULL = PILE + ROOM - 4 * SWORDS  # Iron at the pit and the smithy on a quiet morning
CAP, UP, DOWN, DROUGHT, DESPERATE = 600, 4, 20, 20, 300
SCARCE = 150  # What a smith without any iron in sight adds to the price of a sword
PAID, SHORT, ON_THE_ROAD = 0, 2, 3

# The night before a payday. An undisturbed town looks like this again every four days
OPENING = dict(vault=1370, town=600, mine=0, crew=279, forge=600, buyer=7351, customer=0, pouch=0,
               mine_iron=20, pack=0, forge_iron=30, forge_sword=10, buyer_sword=60,
               loan=4800, mine_claim=2170, customer_claim=3000, player_claim=0, advance=0,
               ahead=0, backlog=0, paid_day=0, wages_sent=0, signed=0, owed=PAYROLL, due_day=1, hands=HANDS, hungry=0, meals=0,
               hired=0, shelf=0, dry=0, sword_at=100, iron_at=100,
               ore_in=0, swords_out=0, picks_out=0, coin_in=0, iron_in=0, sword_in=0)
COIN = ("vault", "town", "mine", "crew", "forge", "buyer", "customer", "pouch")
IRON = ("mine_iron", "pack", "forge_iron")
CLAIMS = ("mine_claim", "customer_claim", "player_claim")
BALANCES = tuple(k for k in OPENING if k not in ("coin_in", "iron_in", "sword_in"))


def part(whole, hands):
    """The share of so many hands in what the whole crew digs, earns or eats in a day."""
    return whole * hands // HANDS


def follow(price, wanted):
    """One day's step of a price: up by a quarter at most, down by a twentieth at most."""
    if wanted > price:
        return price + min(wanted - price, price // UP)
    return price - min(price - wanted, price // DOWN)


class Branch:
    """One flat state of whole numbers. Hour 0 is the midnight before the first payday.

    coin_in, iron_in and sword_in count what strangers have brought, less what they have taken or been paid. A count of
    real things can surprise the books, so a holding may be below zero for a while. Rules then treat it as empty.
    Without people nobody has a pocket, sells a pickaxe or misses one. Tests with several branches use that.
    """

    def __init__(self, people=True, **opening):
        if set(opening) - set(OPENING) or any(type(value) is not int for value in opening.values()):
            raise ValueError("expected whole opening balances under known names")
        self.hour, self.rows, self._row = 0, [], {}
        self.__dict__.update(OPENING, **opening)
        self.notice, self.short, self.notice_day = PAID, 0, 0
        self.strike_first, self.strike_short, self.strike_lost, self.rescue = 0, 0, 0, 0
        self.out, self.fed, self.inn, self.food = False, 0, 0, 0
        self.people, self.dead, self.tools = people, [False] * 4, [0, 1, 1, 1]
        self.gift = False  # Somebody has given Hallbera a pickaxe. She does not sell that one
        self.trader = people  # Somebody at the general store can pay for a pickaxe
        self.heard = 0  # From this day on the other family knows whose coin lies beside its own
        self.loaded, self.load_gone = 0, 0  # What he took at ten, and how much of it was missing at noon. Shown only
        self.porter_back = 0  # The day from which somebody carries the iron down. pack is what he has in his pockets from ten to noon
        self.granted = 0  # All that the steward has sent. For checks, not a part of the books
        self._start = self.coin, self.iron
        self._schedule = {7: self._morning, 8: self._shift, 9: self._lend, 10: self._leave, 12: self._deliver,
                          18: self._close, 19: self._bank, 20: self._spend}

    # --- What strangers do

    def outside(self, holding, change):
        """Somebody added or removed something physically. till is the part of the town's coin that the innkeeper
        carries. pouch is Brokk's pocket, crew the pockets of the other three, meals the food in all four."""
        counter = {"vault": "coin_in", "mine": "coin_in", "pouch": "coin_in", "crew": "coin_in", "town": "coin_in",
                   "mine_iron": "iron_in", "pack": "iron_in", "forge_iron": "iron_in", "forge_sword": "sword_in", "meals": None}
        if holding not in counter or type(change) is not int:
            raise ValueError("expected a physical holding and a whole change")
        setattr(self, holding, getattr(self, holding) + change)
        if counter[holding]:
            setattr(self, counter[holding], getattr(self, counter[holding]) + change)

    def take(self, amount, holding="vault"):
        taken = min(_count(amount), max(0, getattr(self, holding)))
        self.outside(holding, -taken)
        return taken

    def deposit(self, amount):
        self.vault += _count(amount)
        self.coin_in += amount
        self.player_claim += amount
        self.wages_sent = max(0, self.wages_sent - amount)
        return amount

    @property
    def payable(self):
        return max(0, min(self.player_claim + min(0, self.equity), self.vault))

    def withdraw(self, amount):
        paid = min(_count(amount), self.payable)
        self.vault -= paid
        self.coin_in -= paid
        self.player_claim -= paid
        return paid

    def customer_withdraws(self, amount):
        paid = min(_count(amount), self.customer_claim, max(0, self.vault))
        self.vault -= paid
        self.customer += paid
        self.customer_claim -= paid
        return paid

    @property
    def lacking(self):
        """What the foreman still needs for the next wages."""
        return max(0, max(PAYROLL, self.owed) - self.pouch)

    def first_visit(self):
        """One of the old families has just fetched coin, never so much that the next wages are missing."""
        if self.customer:
            return 0
        got = self.customer_withdraws(max(0, min(FAMILY, self.vault - self.lacking)))
        if got:
            self.heard = self.hour // 24 + 1 + HEARD
        return got

    def entrust(self):
        """The clerk hands what the foreman lacks to a carrier. It stays on his account until the foreman signs."""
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

        He signs for no more than one payroll until it has been paid. Whoever steals it back can bring it again, for
        nothing.
        """
        got = 0 if self.dead[BROKK] else min(_count(amount), self.lacking)
        credit = min(got, max(0, max(PAYROLL, self.owed) - self.signed))
        self.signed += credit
        credit += FEE if 0 < self.wages_sent <= got else 0
        lent = max(0, credit - self.mine_claim)
        self.pouch += got
        self.coin_in += got
        self.player_claim += credit
        self.mine_claim += lent - credit
        self.loan += lent
        self.wages_sent = max(0, self.wages_sent - got)
        return got

    def retail(self):
        return RETAIL * self.sword_at // 100

    def reward(self):
        return PRICE * min(DESPERATE, self.sword_at) // 100

    def offer(self):
        return min(PRICE // 2, BID * self.iron_at // 100)

    def sell_iron(self, amount):
        price, space = self.offer(), 0
        if self.forge_iron < BUFFER and (self.notice != PAID or self.out):  # In good times the mine brings enough
            space = ROOM - self.forge_iron
        sold = max(0, min(_count(amount), space, self.forge // price))
        self.forge_iron += sold
        self.iron_in += sold
        self.forge -= sold * price
        self.coin_in -= sold * price
        return sold, sold * price

    def deliver_swords(self, amount):
        price = self.reward()
        sold = min(_count(amount), self.backlog, self.buyer // price)
        self.backlog -= sold
        self.buyer_sword += sold
        self.sword_in += sold
        self.buyer -= sold * price
        self.coin_in -= sold * price
        self.ahead = min(self.ahead, self.backlog)
        return sold, sold * price

    def buy_sword(self, price=None):
        """From the rack. A shop's window has its own price, and all of it goes to the smith."""
        if self.forge_sword < 1:
            return 0
        price = self.retail() if price is None else _count(price)
        self.forge_sword -= 1
        self.sword_in -= 1
        self.forge += price
        self.coin_in += price
        return price

    def buy_on_account(self):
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
        """Somebody buys a miner's pickaxe at the general store."""
        self.shelf = max(0, self.shelf - 1)

    def tool(self, i, change):
        """Somebody takes a pickaxe out of a pocket or puts one in. Nobody digs without one."""
        self.tools[i] = max(0, self.tools[i] + change)
        self.gift = self.gift or i == HALLBERA and change > 0

    def kill(self, i):
        """What a dead man carried goes to the others. What Brokk held for the wages goes back to the strongbox."""
        if self.dead[i]:
            return
        self.dead[i] = True
        self.hands = min(self.hands, self.most)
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
    def most(self):
        """People that the mine has, here or away."""
        return HANDS - sum(self.dead) + self.hired

    def present(self, i):
        """Whether one of the four is still in town. Brokk is the last to go, and he never does."""
        if self.dead[i]:
            return False
        ahead = sum(not self.dead[k] for k in STAYING[:STAYING.index(i)]) if i else 0
        return i == BROKK or self.hands > (not self.dead[BROKK]) + ahead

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

    def supper(self, i):
        """Whether he goes to the inn tonight."""
        return self.present(i) and self.notice == PAID and not self.out and self.crew >= 20

    # --- The daily schedule

    def advance_to(self, hour):
        while self.hour < hour:
            self.hour += 1
            action = self._schedule.get(self.hour % 24)
            if action:
                action(self.hour // 24 + 1)

    def late_days(self, day):
        """Mornings in a row on which wages could not be paid, before this one."""
        return self.strike_lost if day == self.strike_first + self.strike_lost else 0

    def _morning(self, day):
        """07:00. The prices of the day. Then the captain pays ahead for late swords if the smith is stuck."""
        gone = max(0, FULL - max(0, self.mine_iron) - max(0, self.forge_iron))
        blades = max(0, RACK - max(0, self.forge_sword))
        self.sword_at = follow(self.sword_at, min(CAP, 100 + 100 * blades // RACK + SCARCE * gone // FULL
                                                  + 25 * self.backlog // SWORDS + 10 * self.dry))
        self.iron_at = follow(self.iron_at, min(CAP, 100 + 250 * gone // FULL + 10 * self.dry))
        if max(0, self.forge_iron) + self.forge // BID_SHORT < 2 * SWORDS:
            ahead = max(0, min(SWORDS, self.backlog - self.ahead, self.buyer // PRICE))
            self.ahead += ahead
            self.buyer -= ahead * PRICE
            self.forge += ahead * PRICE

    def _shift(self, day):
        """08:00. Pay what is owed, or try again tomorrow. Then dig, or look for food."""
        self._row = dict(day=day, shift_cash=self.vault, shift_claim=self.mine_claim, delivered=0)
        self.rescue, waiting = 0, day >= self.due_day and self.wages_sent > 0
        if day >= self.due_day and not waiting:  # Nobody goes home from a payday with less than a day's wage
            self.owed = max(self.owed, part(WAGE, self.hands))
        own = min(self.owed, max(0, self.pouch))
        if day >= self.due_day and not waiting:
            gap = max(0, self.owed - own - max(0, self.vault - CUSHION))
            alarm = 100 + min(ALARM, gap) // COINS - PRESSURE * max(0, self.late_days(day) - WAITS)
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
            self.notice, self.short = SHORT, self.owed - own + CUSHION - self.vault
            if waiting:  # The clerk does not pay them twice, but only for one morning. Then they count as lost
                self.notice, self.short, self.wages_sent = ON_THE_ROAD, self.owed - own, 0
            if not self.late_days(day):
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
                self.hands = min(self.most, self.hands + 1)
            workers = self.hands - sum(self.people and self.present(i) and self.tools[i] < 1 for i in STAYING)
            dug = max(0, min(part(DIG, workers), PILE - self.mine_iron))
            self.mine_iron += dug
            self.ore_in += dug
            self.owed += part(WAGE, max(0, workers - self.fed))
            if not late and self.people:
                self._equip()
        self._row.update(paid=not late, notice=self.notice, short=self.short, strike_first=self.strike_first,
                         strike_short=self.strike_short, strike_lost=self.strike_lost, rescue=self.rescue)

    def _equip(self):
        """Whoever is paid and has no pickaxe buys one and digs from tomorrow on: an old one at the general store, or a new
        one from the smith, who makes it out of an ingot from the pit or his own."""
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
                if self.mine_iron > 0:
                    self.mine_iron -= 1
                else:
                    self.forge_iron -= 1
                self.picks_out += 1
                self.tools[i] = 1

    def _lend(self, day):
        """09:00. The mine draws its profit and repays the captain first. No profit while wages are late."""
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

    def _sell(self, day):
        """10:00. From her second hungry day on Hallbera sells her pickaxe to the general store, for its own coin."""
        if self.out and self.hungry > 1 and self.present(HALLBERA) and self.tools[HALLBERA] > 0 and self.trader and not self.gift:
            self.tools[HALLBERA] -= 1
            self.shelf += 1
            self.crew += OLD_TOOL
            self.coin_in += OLD_TOOL

    def _leave(self, day):
        """10:00. Hallbera is at the general store. The porter takes as much iron as the smith has room for."""
        self._sell(day)
        if day >= self.porter_back:
            more = max(0, min(LOAD - self.pack, self.mine_iron, ROOM - max(0, self.forge_iron) - self.pack))
            self.mine_iron -= more
            self.pack += more
        self.loaded = self.pack

    def _deliver(self, day):
        """12:00. The smith pays for what the porter still has. He takes the rest home."""
        price = BID_SHORT if self.forge_iron < BUFFER else BID
        sold = max(0, min(self.pack, self.forge // price, ROOM - self.forge_iron))
        self.load_gone, self.loaded = max(0, self.loaded - self.pack), 0
        self.mine_iron += self.pack - sold
        self.pack = 0
        self.forge_iron += sold
        self.forge -= sold * price
        self.mine += sold * price
        self._row["delivered"] = sold

    def _close(self, day):
        """18:00. Orders come first, and the rack serves them before a sword is late. Then the rack is refilled."""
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
        lapsed = max(0, self.backlog - PATIENCE)
        self.backlog -= lapsed
        self.ahead = max(0, self.ahead - lapsed)
        self.dry = min(DROUGHT, self.dry + 1) if self.forge_iron < 2 * SWORDS else max(0, self.dry - 1)
        self._row.update(ordered=ordered, made=made, sold=sold, backlog=self.backlog, stock=self.forge_iron,
                         rack=self.forge_sword)

    def _bank(self, day):
        takings = max(0, self.mine)
        self.vault += takings
        self.mine_claim += takings
        self.mine -= takings
        if self.notice != PAID:
            self.heard = 0  # A town that has had a bad week of its own does not get this one
        elif 0 < self.heard <= day and day + 1 == self.due_day and self.sword_at == 100:
            self.heard = 0
            self.customer_withdraws(OTHER)

    def _spend(self, day):
        """20:00. A paid crew spends a quarter of its purse, two thirds of that at the inn. One that waits buys bread."""
        if self.notice == PAID and not self.out:
            spent = max(0, self.crew) // 4
            self.food = spent // 3
        else:
            spent = self.food = min(max(0, self.crew), part(BREAD, max(0, self.hands - self.fed)))  # Somebody may have died since eight
        self.inn = spent - self.food
        grant = min(GRANT, max(0, -self.coin_in))
        self.buyer += grant
        self.coin_in += grant
        self.granted += grant
        upkeep, profit = min(UPKEEP, self.buyer), max(0, self.forge - FORGE_KEEP)
        self.crew -= spent
        self.buyer -= upkeep
        self.forge -= profit
        self.town += spent + upkeep + profit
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
        return sum(getattr(self, k) for k in COIN) - self.coin_in

    @property
    def iron(self):
        swords = self.forge_sword + self.buyer_sword + self.swords_out - self.sword_in
        return sum(getattr(self, k) for k in IRON) + 2 * swords + self.picks_out - self.ore_in - self.iron_in

    @property
    def equity(self):
        return self.vault + self.loan - sum(getattr(self, k) for k in CLAIMS)

    def check(self):
        if (self.coin, self.iron) != self._start:
            raise ValueError("coin or iron was not conserved")
        low = {k: getattr(self, k) for k in BALANCES if getattr(self, k) < 0 and k != "player_claim"}
        if low or self.player_claim < -TRUST:
            raise ValueError(f"a holding fell below zero: {low} {self.player_claim}")
        return self


def adopt(old):
    """Go on with a town that has lived by the rules of release 1, in the middle of whatever happens there.

    old has the names of its balances and the hour. Savings and the smith's larger purse come from the captain. In a
    quiet town pit, crate and rack hold what they would have held by now, counted as dug. Trouble stays trouble.
    """
    town, day, clock = Branch(), old.hour // 24 + 1, old.hour % 24
    for key in (*(k for k in OPENING if hasattr(old, k)), "notice", "short", "notice_day", "strike_first", "strike_short",
                "strike_lost", "rescue", "hour"):
        setattr(town, key, getattr(old, key))
    block = day - (day - 1) % PAYDAYS
    if old.paid_day >= block:
        town.due_day, town.owed = block + PAYDAYS, WAGE * (day - old.paid_day + (clock >= 8))
    else:
        town.due_day, town.owed = block, PAYROLL
    for purse, coins in (("crew", OPENING["crew"]), ("forge", 200)):
        coins = max(0, min(coins, town.buyer))
        town.buyer -= coins
        setattr(town, purse, getattr(town, purse) + coins)
    if town.notice == PAID and not town.backlog and town.forge_iron >= BUFFER:
        town.mine_iron += 20
        town.forge_iron += 10
        town.forge_sword += 8
        town.ore_in += 46
    town._start = town.coin, town.iron
    return town


def _count(value):
    if type(value) is not int or value < 0:
        raise ValueError("expected a whole amount")
    return value


SHOW = (("wages late", "late"), ("out for food", "out"), ("hands", "hands"), ("crew's coin", "crew"), ("inn", "inn"), ("food", "food"), ("pit", "mine_iron"),
        ("load", "delivered"), ("smith's iron", "stock"), ("rack", "rack"), ("late swords", "backlog"), ("dry", "dry"),
        ("sword %", "sword_at"), ("ingot %", "iron_at"), ("strongbox", "vault"), ("owed", "owed"), ("captain", "buyer"), ("he adds", "rescue"), ("her pickaxe", "shelf"))


def show(town, first=0, days=52, keys=SHOW):
    print("  day          " + "".join(f"{row['day']:5}" for row in town.rows[first:first + days]))
    for title, key in keys:
        print(f"  {title:13}" + "".join(f"{int(not row['paid'] if key == 'late' else row[key]):5}" for row in town.rows[first:first + days]))


def summary(town):
    """Late mornings, hungry mornings, first dearer day, first day at twice, dearest percent and day, normal again, most late swords."""
    rows = town.rows
    dear = [(r["sword_at"], -r["day"]) for r in rows]
    top, day = max(dear)
    first = next((r["day"] for r in rows if r["sword_at"] > 100), 0)
    twice = next((r["day"] for r in rows if r["sword_at"] >= 200), 0)
    last = max((r["day"] for r in rows if r["sword_at"] > 100), default=-1) + 1
    return dict(late=sum(not r["paid"] for r in rows), hungry=sum(r["out"] for r in rows), first=first, twice=twice, top=top, on=-day,
                normal=last, late_swords=max(r["backlog"] for r in rows))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("take", nargs="*", type=int, default=[0, 500, 870, 1370])
    parser.add_argument("--days", type=int, default=52)
    given = parser.parse_args()
    for amount in given.take:
        town = Branch()
        town.take(amount)
        town.advance_to(24 * 70)
        town.check()
        print(f"\nSynthetic. {amount} coins are taken on the night before a payday, and nobody helps. {summary(town)}")
        show(town, 0, given.days if amount else 8)
