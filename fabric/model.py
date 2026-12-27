"""The fabric: one set of rules for 240 households and up to 208 grounds and places of work in ten towns. core.py holds the rules, land.py the
land. This file adds the first day, the contract of the yardstick, the deeds of a visitor and the tales that can be told afterwards.
Simulated only. Nothing here has run in Skyrim.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
for _name in ("core", "land"):  # Other models have helpers of the same names
    if _name in sys.modules and os.path.dirname(os.path.abspath(sys.modules[_name].__file__)) != os.path.dirname(os.path.abspath(__file__)):
        del sys.modules[_name]
import core  # noqa: E402
from core import *  # noqa: E402,F403

TOWNS_ = NAMES
N = STRANGER + 2  # 512 places, as many as a row in the game can have. The last one stays empty, so that a search may begin after the visitor

NUMBERS = dict(
    weight=100,   # percent. 100: ten coins weigh as much as a loaf. At 0 everybody can hide everything
    pocket=20,    # coins that somebody can hide on himself at full weight
    sack=250,     # and that a thief gets away with
    load=30000,   # and that somebody can carry in one go: 300 of weight
    trips=3,      # ways between a find and home in one evening
    bold=135,     # percent of the price that people talk of: more nobody asks and nobody offers
    slow=20,      # whatever people learn (a price, a mark-up, a wage, a fee) moves by one part in so many
    spend=4,      # of what he owns beyond his safety he spends one part in so many each week
    lasts=16,     # weeks of work in a set of gear
    weeks=8,      # after so many weeks without coin a place is given up
    tax=16,       # one part in so many of every payment goes to the hall
    croft=4,      # pieces of food a week that somebody without a master grows and gathers in winter. In a good summer four more
    dare=2,       # who founds something wants care / dare times a hand's wage on top of it
    strikes=4,    # times a week that a robber strikes
    kin=15,       # percent that two people trust each other more for each thing they have in common: people, faith, side, home
    season=40,    # percent of the seasons. 0: always the same month
    rob=1,        # 0: robbing is no trade
    hate=8,       # so little must a town think of the other side before its hall thinks of war
    hold=2,       # pack loads of each good that a foreign ship holds. 0: none comes
    crew=6,       # and how many men sail it, for the wage of the far harbour
    haul=4000,    # coins that one of several robbers, or a keeper who runs away, can carry off when it is planned
    box=8000,     # and that a strongbox holds
    war=1,        # halls may pay bands to live in the enemy's land
)
TRY = "Rift", "Whiterun", "Eastmarch", "Reach", "Haafingar"  # Not every town has a strongroom or bread to sell on every day
EXAMPLES = [("steal", dict(town=t, holder="bank", coin=1500)) for t in TRY] + [("steal", dict(town="Rift", holder="people", coin=1500))] + [
    ("haul", {"good": "food", "count": 200, "from": t, "to": "Pale"}) for t in TRY] + [(k, dict(town=t, good="food", count=300)) for k in ("buy",) for t in TRY] + [
    ("sell", dict(town="Rift", good="tools", count=10)), ("lend", dict(town="Rift", coin=500)), ("close_road", {"from": "Rift", "to": "Eastmarch"}), ("open_road", {"from": "Rift", "to": "Eastmarch"})] + [
    (k, dict(town=t, coin=600)) for k in ("deposit", "withdraw") for t in TRY] + [("work_up", dict(town=t, good=g, count=n)) for t in TRY for g, n in (("ale", 40), ("tools", 4))]


class Row(list):
    """A row of the script. find() is Papyrus' own Find."""
    __slots__ = ()

    def find(self, x, start=0):
        try:
            return self.index(x, start)
        except ValueError:
            return -1

    def copy(self):
        return Row(self)


PEOPLE_ROWS = "boss food hunger pays seen skill craft coat gems armed neat away shame saved bank chill race faith side native looks floor lodge bond early tonight".split()
PLACE_ROWS = ("kind home owner good stock in1 in2 gear wear done rest hands open wage ask more shy last eta gain rich soil owed lent rate fee back shut until guard surety "
              "after behind mine prior fund sells gave owing brought brings team safe payon late laid due given").split()
BOTH_ROWS = "town coin debt lender cost_ missed when what whom much".split()


class World(Core):
    def __init__(self, seed=0, past=2, **options):
        self.seed, self.days, self.base = seed, 0, 0
        self.minted = self.sea = 0  # Coin that the visitor and the ships brought in, or took out if it is below nought
        for name, value in {**NUMBERS, **options}.items():
            NUMBERS[name]
            setattr(self, name, value)
        self.light = int(self.weight <= 0)
        self.hide = 10 ** 7 if self.light else self.pocket * 100 // self.weight
        self.bag = 10 ** 6 if self.light else self.sack * 100 // self.weight
        self.haul = self.haul * 100 // self.weight if self.weight > 0 else self.haul
        zero = lambda n=N: Row([0] * n)
        self.carry = 10 ** 9 if self.light else self.load * 100 // self.weight
        self.each = 0
        self.lies = zero(2 * WIDE)  # Coin on the markets, then by the roads
        for name in PEOPLE_ROWS + BOTH_ROWS:
            setattr(self, name, zero())
        for name in PLACE_ROWS:
            setattr(self, name, zero(PLACES))
        self.until = zero()
        self.guard = Row([-1] * N)
        self.home = Row([-1] * PLACES)
        for name in "boss bank lender town whom native tie".split():
            setattr(self, name, Row([-1] * N))
        self.kind, self.owner, self.surety = Row([-1] * PLACES), Row([-1] * PLACES), Row([-1] * PLACES)
        self.after, self.behind, self.posted = Row([-1] * PLACES), Row([-1] * PLACES), Row([-1] * WIDE)
        self.first = Row([-1] * (WIDE * GOODS))
        self.shut, self.owing = Row([-99] * PLACES), Row([-99] * PLACES)
        self.talk = Row(list(START) * OUT + list(ABROAD) + [0, 0])
        self.news, self.wont = Row(self.talk), Row([16 * x for x in self.talk])
        self.paid = Row([60] * WIDE)
        self.fear, self.tries, self.bait = Row([200] * (WIDE * 3)), zero(WIDE * 3), zero(WIDE * 3)
        self.fear[OUT * 3 + ROAD] = 0
        self.regard = zero(WIDE * MARKS)
        self.shelf, self.asked, self.unmet, self.passed, self.flow = (zero(WIDE * GOODS) for _ in range(5))
        for name in "sky cold pot patrol harm ills idle folk purse wealth drain stalls".split():
            setattr(self, name, zero(WIDE))
        self.crop = Row([50] * WIDE)
        self.fame = Row([-1] * WIDE)
        self.passer, self.gang, self.levy = Row([-1] * WIDE), Row([-1] * WIDE), Row([-1] * WIDE)
        self.shutroad, self.inn, self.pious = zero(WIDE * WIDE), zero(WIDE * 7), zero(WIDE)
        self.beds, self.slept, self.bed, self.outside = zero(WIDE), zero(WIDE), zero(WIDE), zero(WIDE)
        self.host, self.sleeper, self.tap = Row([-1] * WIDE), Row([-1] * WIDE), Row([-1] * WIDE)
        self.crowd, self.sign, self.kept = zero(WIDE * KINDS), zero(WIDE * SIGNS), zero(CARRIED)
        self.dearest, self.cheapest = zero(CARRIED), Row([1] * CARRIED)
        self.going, self.freight = zero(WIDE * WIDE), Row([-1] * (WIDE * WIDE))
        self.wet = self.warm = self.spent = self.fresh = self.short = self.unsold = self.last_seller = 0
        self.turn_ = self.hand = self.told = self.here = 0
        self.phase = 4
        self.way_day = self.way_to = self.way_good = self.way_empty = self.way_coin = 0
        self.made, self.used, self.lost, self.taken = ([0] * GOODS for _ in range(4))
        self.before, self.leap = list(self.talk), [(0, 0, 0)] * (WIDE * GOODS)
        self.first_day()
        for _ in range(365 * past):
            self.day()
        if past:
            back = 365 * past  # The years before count as days below nought
            self.days -= back
            for name in "seen away shame coat armed neat when until shut owing patrol payon".split():
                setattr(self, name, Row([x - back for x in getattr(self, name)]))
            self.eta = Row([max(1, x - back) if x else 0 for x in self.eta])
            self.leap = [(0, 0, 0)] * (WIDE * GOODS)

    # --- The first day

    def first_day(self):
        """A plausible land to begin with. Nothing of it is left after a year."""
        i = P0
        for t in range(TOWNS):
            self.folk[t] = self.idle[t] = FOLK[t]
            for _ in range(FOLK[t]):
                self.town[i] = self.native[i] = t
                i += 1
        for i in range(P0, LAST):
            t = self.town[i]
            x = self.lot(i, 1, 100)
            while x >= CENSUS[t][self.race[i]]:
                x -= CENSUS[t][self.race[i]]
                self.race[i] += 1
            x = self.lot(i, 2, 100)
            a, b = PRAY[self.race[i]]
            self.faith[i] = FAITH0 + (0 if x < a else 1 if x < a + b else 2)
            self.side[i] = SIDE0 + (LORD[t] if self.lot(i, 3, 10) < 8 else 1 - LORD[t])
            self.food[i], self.coin[i], self.pays[i], self.skill[i] = 10, 60 + self.lot(i, 4, 120), 80, self.lot(i, 5, 30)
            self.coat[i], self.craft[i], self.seen[i] = self.lot(i, 6, 200), -1, 0
        self.race[STRANGER], self.faith[STRANGER], self.side[STRANGER] = 0, FAITH0 + 1, SIDE0
        self.made[FOOD] += 10 * FOLKS
        for i in range(P0, LAST):
            self.wealth[self.town[i]] += self.coin[i]
        for t in range(TOWNS):
            self.kind[t], self.home[t], self.town[t], self.coin[t], self.good[t] = HALL, t, t, 400, FOOD
        for t in range(TOWNS):
            folk = [i for i in range(P0, LAST) if self.town[i] == t]
            rich = folk[:max(2, len(folk) // 5)]
            for j, (u, k, _) in enumerate(SITES):
                if u == t:
                    f = GROUND0 + j
                    self.kind[f], self.home[f], self.good[f] = k, t, MAKES[k]
                    self.rich[f], self.soil[f] = SOILS[t][k] - 25 + self.lot(f, 7, 51), 700 + self.lot(f, 8, 300)
                    self.come(f, t)
                    self.wake(f, rich[self.lot(f, 9, len(rich))])
                    self.open_with(f, folk, 3)
            for k, each in ((SMITHY, 8), (INN, 8), (TAILOR, 20), (CART, 12), (SMITHY, 25), (CART, 30)):
                if len(folk) >= each and any(self.boss[i] < 0 for i in folk):
                    f = self.found(k, t, next(i for i in folk if self.boss[i] < 0), 0)
                    self.open_with(f, folk, 2)
        for f in range(GROUND0, PLACES):  # Everybody pays on a day of his own. The towns have to find together
            self.payon[f] = 1 + self.lot(f, 10, 7)

    def open_with(self, f, folk, hands):
        self.coin[f] = 150 * hands
        self.gear[f] = hands
        self.made[TOOL] += hands
        free = [i for i in folk if self.boss[i] < 0]
        own = [i for i in free if i == self.owner[f]]
        for i in (own + [i for i in free if i != self.owner[f]])[:hands]:
            self.hire(i, f)
        if self.kind[f] not in (CART, WATCH):
            self.stock[f] = self.last[f] = RATE[self.good[f]] * 14 * hands // 2000
            self.made[self.good[f]] += self.stock[f]
            g = self.good[f]
            for row, raw, n in ((self.in1, RAW1[g], OF1[g]), (self.in2, RAW2[g], OF2[g])):
                row[f] = n * (RATE[g] * 14 * hands // 2000 + 1)
                self.made[raw] += row[f]

    def lot(self, who, what, sides):
        """Dice of the first day."""
        x = (self.seed * 7919 + who * 1571 + what * 6007 + 401) % 30269
        x = x * (x % 991 + 5) % 30323
        x = (x * 173 + 11) % 30323
        return x * (x % 997 + 3) % 30307 * sides // 30307

    def day(self):
        Core.day(self)
        if self.coin[STRANGER]:
            self.minted -= self.coin[STRANGER]
            self.coin[STRANGER] = 0
        if self.days % 10 == 0:
            for r in range(TOWNS * GOODS):
                old, new = self.before[r], self.talk[r]
                if 5 * abs(new - old) > old + 5:
                    self.leap[r] = self.days, old, new
                self.before[r] = new

    # --- The contract

    def state(self):
        W = WIDE
        coin = [self.pot[t] + self.lies[t] + self.lies[W + t] for t in range(W)]
        hungry, cold, own, debts, rags, well = ([0] * W for _ in range(6))
        crew = [[0] * 10 for _ in range(W)]
        firms, saved, stocks = [0] * W, [0] * W, [[0] * CARRIED for _ in range(W)]
        for i in range(P0, LAST):
            t = self.town[i]
            coin[t] += self.coin[i]
            hungry[t] += self.hunger[i] > 0
            cold[t] += self.chill[i]
            rags[t] += self.coat[i] < self.days
            well[t] += self.neat[i] > self.days
            debts[t] += self.debt[i]
            f = self.boss[i]
            if f >= 0:
                crew[t][self.kind[f]] += 1
        away = 0
        for f, k in enumerate(self.kind):
            if k < 0:
                continue
            t = self.home[f]
            coin[t] += self.coin[f]
            debts[t] += self.debt[f]
            saved[t] += self.owed[f] if k == KEEP else 0
            if k < BAND:
                firms[t] += self.hands[f] > 0
            if k != HALL and k != KEEP and k != WATCH and self.eta[f] == 0 and self.town[f] < TOWNS:
                stocks[self.town[f]][self.good[f]] += self.stock[f]
        towns = {}
        for t, name in enumerate(NAMES):
            keepers = [f for f in range(TOWNS, PLACES) if self.kind[f] == KEEP and self.home[f] == t]
            towns[name] = dict(
                people=self.folk[t], work={HEADS[k]: crew[t][k] for k in range(9)}, idle=self.idle[t], hungry=hungry[t], coin=coin[t], deposits=saved[t], loans=debts[t],
                prices=dict(zip(WARES, self.talk[t * GOODS:t * GOODS + CARRIED])), stocks=dict(zip(WARES, stocks[t])), wage=self.paid[t], firms=firms[t], robbers=crew[t][BAND],
                inn=self.inn[t * 7 + self.days % 7], temple=self.pious[t], rags=rags[t], cold=cold[t], neat=well[t],
                services=dict(keeping=len(keepers), guarding=crew[t][WATCH], carrying=crew[t][CART], lending=sum(self.lent[f] > 0 for f in keepers),
                              insuring=len({self.surety[f] for f in range(PLACES) if self.surety[f] in keepers}),
                              keeping_fee=max(0, min([self.fee[f] for f in keepers] or [self.talk[t * GOODS + KEEPING]])), savers_interest=max(0, -min([self.fee[f] for f in keepers] or [0])), guarding_fee=self.talk[t * GOODS + GUARD],
                              lending_rate=min([self.rate[f] for f in keepers] or [0])))
        return dict(day=self.days, towns=towns, coin=sum(coin), minted=self.minted + self.sea)

    def check(self):
        """The books. Whatever is counted beside the holders has to be what lies with the holders, and nobody works at a closed place."""
        crowd, going = [0] * (WIDE * KINDS), [0] * (WIDE * WIDE)
        for i in range(P0, LAST):
            f = self.boss[i]
            if f >= 0:
                assert self.kind[f] >= 0, (self.days, "works at a closed place", i, f)
                crowd[self.home[f] * KINDS + self.kind[f]] += 1
        for t in range(TOWNS):
            rows = [i for i in range(P0, LAST) if self.town[i] == t]
            assert self.sign[t * SIGNS] == sum(self.looks[i] % 2 for i in rows) and self.sign[t * SIGNS + 1] == sum(self.looks[i] // 4 for i in rows) and self.sign[t * SIGNS + 19] == sum(self.looks[i] // 2 % 2 for i in rows), (self.days, "looks", t)
            assert self.stalls[t] == sum(self.kind[f] == CART and self.town[f] == t and self.eta[f] == 0 for f in range(FREE, PLACES)), (self.days, "stalls", t)
        assert crowd == self.crowd, (self.days, "heads at work", [(j, a, b) for j, (a, b) in enumerate(zip(crowd, self.crowd)) if a != b])
        for f in range(FREE, PLACES):
            if self.kind[f] == CART and self.eta[f] > 0:
                going[self.prior[f] * WIDE + self.town[f]] += 1
        assert going == self.going, (self.days, "carts on the road", [(j, a, b) for j, (a, b) in enumerate(zip(going, self.going)) if a != b])
        for name in "coin food saved debt lies".split() + "stock in1 in2 owed lent gear hands".split():
            assert min(getattr(self, name)) >= 0, (self.days, name, min(getattr(self, name)))
        for t in range(TOWNS):
            assert self.folk[t] == sum(self.town[i] == t for i in range(P0, LAST)), (self.days, "folk", t)
            assert self.idle[t] == sum(self.town[i] == t and self.boss[i] < 0 for i in range(P0, LAST)), (self.days, "idle", t)
        have = [0] * GOODS
        have[FOOD] = sum(self.food[P0:])
        lent, owed = [0] * PLACES, [0] * PLACES
        for x in range(N):
            if self.debt[x] and 0 <= self.lender[x] < P0:
                lent[self.lender[x]] += self.debt[x]
            if self.saved[x]:
                owed[self.bank[x]] += self.saved[x]
        for f in range(PLACES):
            assert self.hands[f] == self.boss.count(f), (self.days, "hands", f)
            k = self.kind[f]
            if k >= 0:
                have[self.good[f]] += self.stock[f]
                have[TOOL] += self.gear[f]
                have[RAW1[self.good[f]]] += self.in1[f]
                have[RAW2[self.good[f]]] += self.in2[f]
            if k == KEEP:
                assert lent[f] == self.lent[f] and owed[f] == self.owed[f], (self.days, "claims", f, lent[f], self.lent[f], owed[f], self.owed[f])
            else:
                assert not lent[f] and not owed[f], (self.days, "claims on a closed box", f, lent[f], owed[f])
        rows = [[] for _ in range(WIDE * GOODS)]
        for r in range(WIDE * GOODS):
            f, n = self.first[r], 0
            while f >= 0:
                rows[r].append(f)
                f, n = self.after[f], n + 1
                assert n < 200, (self.days, "a ring of sellers", r)
        there = [f for f in range(TOWNS, PLACES) if self.kind[f] >= 0 and not (self.kind[f] == CART and self.eta[f] > 0)]
        assert sorted(sum(rows, [])) == there, (self.days, "sellers", set(sum(rows, [])) ^ set(there))
        for g in range(CARRIED):
            assert have[g] == self.made[g] - self.used[g] - self.lost[g] - self.taken[g], (self.days, WARES[g], have[g] - (self.made[g] - self.used[g] - self.lost[g] - self.taken[g]))

    def copy(self):
        new = World.__new__(World)
        for k, v in self.__dict__.items():
            new.__dict__[k] = Row(v) if type(v) is Row else list(v) if type(v) is list else v
        return new

    # --- What a visitor can do. He uses the same sellers, strongrooms, carts and places as everybody

    def holders(self, town):
        t = NAMES.index(town)
        here = {self.kind[f] for f in range(TOWNS, PLACES) if self.kind[f] >= 0 and self.home[f] == t}
        return ["bank", "people", "market", "hall"] + [TRADES[k] for k in sorted(here) if k not in (KEEP, HALL)]

    def purses(self, t, holder):
        """Whom somebody means who says: the bank, the people, the market, the smithies of that town. The fullest purse comes first."""
        if type(holder) is int:
            return [holder]
        if holder == "hall":
            return [t]
        if holder in ("people", "folk"):
            row = [i for i in range(P0, LAST) if self.town[i] == t]
        elif holder in ("bank", "vault", "strongbox"):
            row = [f for f in range(TOWNS, PLACES) if self.kind[f] == KEEP and self.home[f] == t]
        else:
            row = [f for f in range(TOWNS, PLACES) if 0 <= self.kind[f] < BAND and self.kind[f] != KEEP and self.home[f] == t and (holder == "market" or TRADES[self.kind[f]] == holder)]
        return sorted(row, key=lambda x: (-self.coin[x], x))

    def bring(self, n):
        """Coin that the visitor carries into the land."""
        self.coin[STRANGER] += n
        self.minted += n

    def do(self, deed, town=None, holder="market", coin=0, good=None, count=0, goods=None, kind="smithy", rate=150, days=7, **how):
        """What a visitor means in words. Every deed itself is a function of the books (core.py), so the game has the very same."""
        t = NAMES.index(how["to"] if deed == "haul" else town or how.get("from") or NAMES[0])
        self.town[STRANGER], was = t, self.town[STRANGER]
        got = 0
        if deed == "steal":  # As many sacks as it takes
            for x in self.purses(t, holder):
                left = max(0, self.coin[x] - (self.hide if x >= P0 else 0)) or self.coin[x]
                while coin > got and left > 0:
                    n = self.loot(x, min(coin - got, left))
                    got, left = got + n, left - n
            for name, n in (goods or ({good: count} if count else {})).items():
                got += self.carry_off(t, holder, WARES.index(name), n)
        elif deed == "give":  # To the poorest third of the town, each the same
            row = sorted((i for i in range(P0, LAST) if self.town[i] == t), key=lambda i: (self.coin[i] + self.saved[i], i))
            row = row[:max(1, len(row) // 3)]
            self.bring(coin)
            for j, i in enumerate(row):
                got += self.gift(i, coin * (j + 1) // len(row) - got)
            self.blame(t, STRANGER, 1)
        elif deed == "buy":
            got = self.fetch(t, WARES.index(good), count)
        elif deed == "sell":
            got = self.sell(t, t, WARES.index(good), count, how.get("price", 0))
        elif deed == "supply":  # Over the counter of one master, holder is his number
            got = self.supply(holder, WARES.index(good), count, how.get("trust", 0))
        elif deed == "haul":
            a = NAMES.index(how["from"])
            if DAYS[a * WIDE + t] and not self.shutroad[a * WIDE + t]:
                got = self.sell(a, t, WARES.index(good), self.fetch(a, WARES.index(good), count), how.get("price", 0))
        elif deed == "work_up":  # At somebody's forge or kettle: raw goods from the market, by the recipe of the trade
            g = WARES.index(good) if good and OF1[WARES.index(good)] else TOOL
            count = min(count, sum(self.stock[f] for f in self.sellers(t, RAW1[g])) // OF1[g], sum(self.stock[f] for f in self.sellers(t, RAW2[g])) // OF2[g] if OF2[g] else count)
            if count > 0:
                for raw, n in ((RAW1[g], OF1[g]), (RAW2[g], OF2[g])):
                    self.fetch(t, raw, n * count)
                got = self.sell(t, t, g, count, 0)
        elif deed == "deposit":
            boxes = [f for f in self.purses(t, "bank") if self.bank[STRANGER] in (-1, f)]
            if boxes and coin > 0:
                k = min(boxes, key=lambda f: self.fee[f])
                self.bring(coin)
                got = self.deposit(k, coin)
        elif deed == "withdraw":
            had = self.saved[STRANGER]
            if had and self.bank[STRANGER] >= 0 and self.home[self.bank[STRANGER]] == t:
                self.withdraw(STRANGER, min(coin, had) if coin < had else had)
                got = had - self.saved[STRANGER]
        elif deed == "lend":  # To the place that would use it best and owes nobody
            row = [f for f in range(TOWNS, PLACES) if 0 <= self.kind[f] < WATCH and self.home[f] == t and not self.debt[f] and self.shy[f] < self.weeks and self.owner[f] >= P0]
            if row and coin > 0:
                f = max(row, key=lambda f: (self.margin(self.kind[f], self.good[f], t, self.ask[f], self.yields(f, self.kind[f], self.good[f], t, 1)) - self.wage[f], -self.coin[f], f))
                self.bring(coin)
                got = self.lend(f, coin, rate)
        elif deed == "found":
            self.bring(coin)
            f = self.settle(TRADES.index(kind), t, coin)
            got = self.fund[f] if f >= 0 else 0
        elif deed == "work":  # With his own hands, for the wage of the place, or for nothing if it is his
            row = [f for f in range(TOWNS, PLACES) if self.kind[f] == TRADES.index(kind) and self.home[f] == t and self.shy[f] < self.weeks and (self.owner[f] == STRANGER or self.coin[f] > self.wage[f])]
            if row:
                f = max(row, key=lambda f: (self.owner[f] == STRANGER, self.coin[f], -f))
                got = self.labour(f, days) or days
        elif deed == "buy_place":  # The cheapest that he can pay for
            row = [f for f in range(TOWNS, PLACES) if self.kind[f] == TRADES.index(kind) and self.home[f] == t and self.owner[f] >= P0 and self.owner[f] != STRANGER]
            for f in sorted(row, key=self.value):
                price = self.value(f) * 3 // 2
                if price <= coin and not got:
                    self.bring(price)
                    got = self.acquire(f, price)
        elif deed == "guard":
            x = -1 if how.get("road") else (self.purses(t, holder) or [-2])[0]
            if x > -2:
                got = self.watch(x, t, days)
        elif deed in ("close_road", "open_road"):
            got = self.bar(NAMES.index(how.get("from", town)), NAMES.index(how["to"]), int(deed == "close_road"))
        else:
            raise KeyError(deed)
        self.minted -= self.coin[STRANGER]  # What he has over he keeps, and it is gone from the land
        self.coin[STRANGER] = 0
        self.town[STRANGER] = was
        return got

    def sellers(self, t, g):
        f, row = self.first[t * GOODS + g], []
        while f >= 0:
            row.append(f)
            f = self.after[f]
        return sorted(row, key=lambda f: (self.ask[f], f))

    def fetch(self, t, g, count):
        """He goes from seller to seller until he has it all."""
        got = 0
        for f in self.sellers(t, g):
            if self.stock[f] and got < count and self.owner[f] != STRANGER:
                n = min(count - got, self.stock[f])
                self.bring(n * self.ask[f] // 5 + 1)
                got += self.shop(f, n)
        return got

    def carry_off(self, t, holder, g, count):
        got = 0
        for f in self.sellers(t, g):
            while got < count and self.stock[f] and (holder in ("market", "people", "bank", "hall") or TRADES[self.kind[f]] == holder):
                n = self.lift(f, count - got)
                got += n
                if not n:
                    break
        return got

    # --- What people can tell afterwards

    def name(self, x):
        if x == STRANGER:
            return "the stranger"
        if x >= GOODNOTE:
            return (WARES + ("guards", "safe keeping"))[x - GOODNOTE]
        if x >= P0:
            return f"household {x - P0}"
        if x < TOWNS:
            return "the hall of " + NAMES[x]
        if GROUND0 <= x < GROUND0 + len(SITES):
            return SITES[x - GROUND0][2]
        k = self.kind[x]
        return f"{TRADES[k] if k >= 0 else 'closed place'} {x} of {NAMES[self.home[x]]}"

    SAYS = ("{a} went to work at {b}", "{a} was let go by {b}", "{a} got {n} coins too little at {b}", "{a} put {n} coins into {b}", "{a} gave up ({b})", "{a} was robbed of {n} coins' worth by {b}",
            "{a} was seized at {b}", "{a} moved to {b}", "{a} could not get {n} coins from {b}", "{a} lent {n} coins to {b}", "{a} took {n} coins out of {b}", "{a} was bought empty by {b} for {n} coins",
            "{a} stood idle for want of {b}, {n} coins' worth", "{a} lost {n} coins through {b}", "{a} came to {b} with {n} coins' worth", "{a} sits on {n} coins' worth of {b}",
            "{a} could not pay back {n} coins of savings", "{a} had a visit from {b}: {n} coins", "{a} paid {b} {n} coins to be left alone", "{a} missed {n} coins in the box: {b}",
            "{a} was lost at sea", "{a} was sold to {b} for {n} coins", "{a} is worn out", "{a} paid {n} coins to have {b} searched for better ground", "{a} found {n} coins")

    def recall(self, x):
        if x < 0 or x >= N or self.whom[x] < 0 or self.days - self.when[x] > 90:
            return None
        a, b = self.whom[x] // BOTH, self.whom[x] % BOTH - 1
        return self.when[x], self.what[x], a, b, self.much[x]

    def trace(self, town, good):
        """Why did this price move? The market first, then from holder to holder, as far as goods and coin that really moved lead (reason and cause in
        core.py). Where they do not lead to anybody, nobody is named."""
        t, g = NAMES.index(town), WARES.index(good)
        r = t * GOODS + g
        day, old, new = self.leap[r]
        if not day or day < self.days - 30:
            day, old, new = self.days, self.before[r], self.talk[r]
        out, seen = [("the market of " + town, f"day {day}: {good} goes from {old} to {new} for ten")], set()

        def memory(x):
            m = self.recall(x)
            if m:
                when, what, a, b, n = m
                out.append((self.name(x), f"day {when}: " + self.SAYS[what].format(a=self.name(a), b=NAMES[b] if what in (MOVED, CAME) and 0 <= b < TOWNS else self.name(b) if b >= 0 else "", n=n)))
                return b if a == x else a
            return -1

        x, dear = self.reason(t, g, int(new > old)), new > old
        while self.told == 9:  # What it is made of moves it
            a, b = RAW1[g], RAW2[g]
            gap = lambda k, of: abs(self.talk[t * GOODS + k] - self.wont[t * GOODS + k] // 16) * of
            k = a if gap(a, OF1[g]) >= gap(b, OF2[g]) or not OF2[g] else b
            out.append((f"whoever makes {WARES[g]} in {town}", f"pays {self.talk[t * GOODS + k]} for ten {WARES[k]}, wont to pay {self.wont[t * GOODS + k] // 16}"))
            g = k
            x = self.reason(t, g, int(dear))
        r, good = t * GOODS + g, WARES[g]
        told, shelf = self.told, self.shelves(r)
        if told == 0:
            out.append(("the market of " + town, f"{shelf} {good} on the shelves, wont to be {self.shelf[r]}; {self.purse[t]} coins in the purses, wont to be {self.wealth[t]}"))
            return out
        if told == 3:
            out.append(("the purses of " + town, f"{self.purse[t]} coins, wont to be {self.wealth[t]}; {abs(self.drain[t])} were {'taken' if self.drain[t] > 0 else 'given'} in two months"))
        else:
            out.append(("the shelves of " + town, f"{shelf} {good}, wont to be {self.shelf[r]}"))
        while x >= 0 and x not in seen and len(out) < 9:
            seen.add(x)
            if told in (2, 3):  # Somebody bought, brought, took or gave it
                other = memory(x)
                if other >= 0 and other != x:
                    out.append((self.name(other), "had it" if told == 2 else "had the coin"))
                break
            if x >= P0 or not dear and told == 1:  # A person, or a place that simply makes more
                out.append((self.name(x), f"brings {self.brought[x]} a week, wont to be {self.brings[x] // 16}" if x < P0 else "is behind it"))
                if x < P0:
                    memory(x)
                break
            out.append((self.name(x), f"brings {self.brought[x]} a week, wont to be {self.brings[x] // 16}, with {self.hands[x]} hands, wont to be {(self.team[x] + 8) // 16}"))
            y = self.cause(x)
            how = self.told
            if how == 4:
                out.append((self.name(x), f"has not enough {WARES[RAW1[self.good[x]]]}"))
                told = 1 if y >= 0 else 0
            elif how == 5:
                memory(x)
                out.append((self.name(y) if y >= 0 else "nobody", "emptied the till"))
                break
            elif how in (6, 7, 8):
                out.append((self.name(x), {6: "its hands went elsewhere", 7: "nothing grows under this sky", 8: "the ground is worn"}[how]))
                break
            if y < 0:
                memory(x)
                break
            x = y
        return out

    # --- What nobody does yet

    def ventures(self, most=3):
        """The businesses that would bring most over a hand's wage today, by the very reckoning with which people found theirs, only with open eyes
        instead of one idea a week. Each with the sign that anybody can see before he meets the need."""
        out = []
        for t, town in enumerate(NAMES):
            r, wage = t * GOODS, self.paid[t]
            here = [i for i in range(P0, LAST) if self.town[i] == t]
            if len(here) < 4:
                continue
            for k in (FARM, MILL, MINE, SMITHY, INN, TAILOR, WATCH):
                g = self.best_good(k, t)
                f = self.fertile(k, t) if k <= MINE else -1
                if k <= MINE and f < 0 or OF1[g] and not self.shelves(r + RAW1[g]):
                    continue
                y = RATE[g] if k > MINE or self.soil[f] < 200 else self.yields(f, k, g, t, 1)
                lot = self.shelves(r + g)
                q = self.first[r + g]
                if q >= 0 and self.gain[q] < wage // 4:
                    continue
                worth = self.margin(k, g, t, self.expect(r + g), y) * self.room(r + g, y) // 100
                what = (WARES + ("guard",))[g]
                sign = f"{lot} {what} on the shelves at {self.talk[r + g]} for ten" if k != WATCH else f"{sum(self.until[f] >= self.days for f in range(PLACES) if self.kind[f] >= 0 and self.home[f] == t)} doors have a guard, a guard for ten doors is worth {self.talk[r + GUARD]}, {self.ills[t]} coins a week are taken here"
                out.append((worth - wage, dict(town=town, trade=TRADES[k], earns=worth, needs=4 * wage + self.raws(g, t) * y // 14286 + (self.talk[r + TOOL] // 10 if k < WATCH else 0), sign=sign)))
            lie = sum(max(0, self.coin[i] - self.hide) for i in here)
            if not any(self.kind[f] == KEEP and self.home[f] == t for f in range(PLACES)):
                worth = lie * self.talk[r + KEEPING] // 10000 + lie // 200
                out.append((worth - wage, dict(town=town, trade="strongroom", earns=worth, needs=400, sign=f"{lie} coins lie in {len(here)} homes, thieves try {self.fear[t * 3] / 100:.0f} of a hundred homes in a week")))
            best = (0,)
            for u in range(TOWNS):
                for g in range(CARRIED):
                    n = min(LOAD[g], 3 * self.folk[u], self.shelves(r + g))
                    v = (self.talk[u * GOODS + g] * 7 // 8 - self.talk[r + g]) * n // 10 // (2 * DAYS[t * WIDE + u] + 3) * 5 if u != t and not self.shutroad[t * WIDE + u] else 0
                    if v > best[0]:
                        best = (v, u, g, n)
            if best[0]:
                v, u, g, n = best
                out.append((v - wage, dict(town=town, trade="cart", earns=v, needs=n * self.talk[r + g] // 10 + 2 * wage, sign=f"ten {WARES[g]} cost {self.talk[r + g]} here and {self.talk[u * GOODS + g]} in {NAMES[u]}, {DAYS[t * WIDE + u]} days away")))
        out.sort(key=lambda x: (-x[0], x[1]["town"], x[1]["trade"]))
        return [v for gain, v in out if gain > 0][:most]
