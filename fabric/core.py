"""The rules of the fabric. Everything that happens by itself in the province is in this file, and nothing else.

It is written in a small part of Python that build_script.py turns into Papyrus line by line: whole numbers, flat rows, `while`,
`if`, one statement at a time. So the script in the game and the model cannot drift apart. model.py adds what only Python needs: the
first day, the yardstick's contract, the words for a visitor's deeds and the tales.

HOLDERS. Whoever can own something has one number, and land.py says which: first the halls of the towns, then the grounds, the other places
of work, people (a household each), and the visitor. -1 is nobody. Coin lies with a holder and nowhere else, except in the poor box of a
town. All rows are indexed by that number.
UNITS. Prices are coins for ten pieces, wages and all that is said "a week" for seven days, fear is in attempts for ten thousand weeks,
interest and fees in parts of ten thousand a week, danger in hundredths of a coin.
"""
from land import *

HOME, TILL, ROAD = 0, 1, 2  # Where coin and goods lie that somebody may want to take
# What people remember. The number is also the place of the sentence in model.SAYS
HIRED, FIRED, UNPAID, FOUNDED, CLOSED, ROBBED, SEIZED, MOVED, REFUSED, LENT, FLED, EMPTY, LACK, BROKE, CAME, FULL, LOST, DEED, TRIBUTE, STOLE, FROST, SOLD, WORN, FOUNDV = range(24)


class Core:

    # --- Small things

    def dice(self, sides, who, what):
        """A number from 0 to sides - 1. Everybody has dice of his own for each day and purpose, so a deed changes the world only
        through what people own and do, never through luck."""
        x = (self.base + who * 1571 + what * 6007) % 30269
        x = (x * 171 + 11213) % 30269
        x = x * (x % 997 + 3) % 30323
        x = (x * 170 + 7) % 30323
        return x * (x % 991 + 5) % 30307 * sides // 30307

    def step(self, old, new):
        """One slow step from the old figure to the new one. It always moves at least by one."""
        if new < old:
            return old - (old - new + self.slow - 1) // self.slow
        return old + (new - old + self.slow - 1) // self.slow

    def down(self, a, b):
        """a / b towards nought, as Papyrus divides."""
        if a < 0:
            return -(-a // b)
        return a // b

    def near(self, old, new):
        """A quarter of the way."""
        if new < old:
            return old - (old - new + 3) // 4
        return old + (new - old) // 4

    def link(self, first: list, after: list, row, f):
        after[f] = first[row]
        first[row] = f

    def unlink(self, first: list, after: list, row, f):
        x = first[row]
        if x == f:
            first[row] = after[f]
            return
        while x >= 0:
            if after[x] == f:
                after[x] = after[f]
                return
            x = after[x]

    def pay(self, a, b, n):
        """n coins from a to b, as far as a has them. Returns how many."""
        if n > self.coin[a]:
            n = self.coin[a]
        if n <= 0:
            return 0
        self.coin[a] -= n
        self.coin[b] += n
        return n

    def care(self, i):
        """The nature of a person, from 1 (daring) to 8 (careful). It follows from who he is and costs no memory."""
        if i < P0:
            return 4
        return 1 + i * 5 % 8

    def somebody(self, t, who, what):
        """Somebody who lives in town t."""
        x = self.town.find(t, P0 + self.dice(FOLKS, who, what))
        if x < 0:
            x = self.town.find(t, P0)
        return x

    def like(self, i, j):
        """What i expects of j, in percent: more of his own people, faith, side and home, and what his town has come to think of such people."""
        row = self.town[i] * MARKS
        if row < 0:  # The visitor lives nowhere. He goes by the talk where the other one lives
            row = self.town[j] * MARKS
        if row < 0:
            return 0
        x = self.regard[row + self.race[j]] + self.regard[row + self.faith[j]] + self.regard[row + self.side[j]]
        if self.race[i] == self.race[j]:
            x += self.kin
        if self.faith[i] == self.faith[j]:
            x += self.kin
        if self.side[i] == self.side[j]:
            x += self.kin
        if self.native[i] == self.native[j]:
            x += self.kin
        if self.shame[j] > self.days:
            x -= 25
        if x > 40:
            return 40
        if x < -40:
            return -40
        return x

    def blame(self, t, j, n):
        """The town has had good or bad dealings with somebody and thinks so of all who are like him."""
        if j < P0 or t < 0:
            return
        self.think_of(t * MARKS + self.race[j], n)
        self.think_of(t * MARKS + self.faith[j], n)
        self.think_of(t * MARKS + self.side[j], n)

    def think_of(self, x, n):
        n += self.regard[x]
        if n >= -30 and n <= 30:
            self.regard[x] = n

    def note(self, what, who, other, much):
        """Something happened to two holders. Each remembers the weightiest thing of the last sixty days, counted in coins."""
        self.keepsake(who, what, who, other, much)
        if other >= 0 and other < GOODNOTE:
            self.keepsake(other, what, who, other, much)

    def keepsake(self, x, what, who, other, much):
        age = self.days - self.when[x]
        if age < 60:
            if self.what[x] == what and self.whom[x] == who * BOTH + other + 1:  # The same again weighs more
                much += self.much[x] * (60 - age) // 60
            elif much * 60 < self.much[x] * (60 - age):
                return
        self.when[x] = self.days
        self.what[x] = what
        self.whom[x] = who * BOTH + other + 1
        self.much[x] = much

    # --- A day

    def day(self):
        self.begin()
        while self.part() > 0:
            pass

    def begin(self):
        """A new day. The game works it off in parts, so that a visitor who does something meanwhile waits for one part only."""
        self.days += 1
        self.base = self.seed * 773 + self.days * 311
        self.phase = 0
        self.turn_ = (13 - self.days % 7) % 7
        self.hand = -1
        t = 0
        while t < TOWNS:  # Yesterday's guests have gone home
            self.inn[t * 7 + (self.days + 6) % 7] = 0
            t += 1

    def part(self):
        """The next thing of this day: a town, a place with its week's work, one of its hands who comes for his pay, a cart, or somebody without
        a master. All places of a town pay on the same day of the week. Returns 0 when the day is over."""
        if self.phase == 0:
            if self.turn_ < TOWNS:
                self.council(self.turn_)
                self.turn_ += 7
            else:
                self.phase = 1
                self.here = 0
                self.turn_ = GROUND0 - 1
        elif self.phase == 1:
            if self.hand >= 0:
                if self.seen[self.hand] < self.days:
                    self.live(self.hand)
                self.hand = self.boss.find(self.turn_, self.hand + 1)
                return 1
            while self.here < TOWNS:
                n = (PAYS[self.here] + self.days) % 7
                f = -1
                if n == 0 or n == 4:
                    f = self.home.find(self.here, self.turn_ + 1)
                if f < 0:
                    self.here += 1
                    self.turn_ = GROUND0 - 1
                else:
                    self.turn_ = f
                    k = self.kind[f]
                    if n == 0 and k >= 0 and k < CART or n == 4 and k == BAND:  # Robbers have days of their own
                        self.payday(f)
                        return 1
            self.phase = 2
            self.turn_ = FREE + self.days % 3
        elif self.phase == 2:
            while self.turn_ < PLACES:
                f = self.turn_
                self.turn_ += 3
                if self.kind[f] == CART:
                    if self.eta[f] == 0:
                        self.travel(f)
                        return 1
                    elif self.eta[f] <= self.days:
                        self.arrive(f)
                        return 1
            self.phase = 3
            self.turn_ = P0 + (13 - self.days % 7) % 7
        elif self.phase == 4:
            return 0
        else:
            while self.turn_ < LAST:
                f = self.turn_
                self.turn_ += 7
                if self.seen[f] < self.days:
                    if self.boss[f] < 0:
                        self.live(f)
                        return 1
                    elif self.kind[self.boss[f]] == CART:
                        self.live(f)
                        return 1
            self.signs()
            self.phase = 4  # The day is over
            return 0
        return 1

    def payday(self, f):
        """A place does its week's work, and then all its hands come for their pay on the same day."""
        k = self.kind[f]
        if k == BAND:
            self.camp(f)
        elif k == KEEP:
            self.keep(f)
        else:
            self.work(f)
        if self.kind[f] == k:
            self.hand = self.boss.find(f, P0)

    # --- A person, once a week

    def gather(self, t):
        """Pieces of wild food that somebody without a master finds in a week. The more look for it, the less each finds."""
        n = self.idle[t]
        if n < WILD[t]:
            n = WILD[t]
        return self.croft + self.crop[t] // 25 + 3 * WILD[t] // n

    def live(self, i):
        t = self.town[i]
        f = self.boss[i]
        care = 1 + i * 5 % 8
        n = self.days - self.seen[i]
        self.seen[i] = self.days
        food = self.talk[t * GOODS + FOOD]
        bread = food * 7 // 10 + 1
        if self.away[i] > self.days:
            self.eat(i, n, 0)
            return
        # 1. His pay, or what grows wild
        got = 0
        wild = 0
        if f < 0:
            wild = self.gather(t) * n // 7
            self.made[FOOD] += wild
            self.pays[i] = self.near(self.pays[i], wild * food // 10)
        else:
            got = self.wages(i, f, t, n, food, bread)
            self.pays[i] = self.near(self.pays[i], got * 7 // n)
        self.eat(i, n, wild)
        f = self.boss[i]
        week = self.pays[i]
        if week < bread:
            week = bread
        # 2. Bread, for one to three weeks, the careful more, the rich more, and everybody more while it is cheap. A farmer eats his own
        n = (self.coin[i] + self.saved[i]) // (4 * bread)
        want = 10 + 7 * ((care + 2) // 4) + (n if n < 21 else 21)
        if food * 64 < self.wont[t * GOODS + FOOD] * 3:
            want += want // 2
        if self.food[i] > 12 and self.food[i] * 2 > want:
            want = 0
        want -= self.food[i]
        if want > 0 and f >= 0:
            if self.owner[f] == i and self.kind[f] == FARM:
                n = self.stock[f] if self.stock[f] < want else want
                self.stock[f] -= n
                self.food[i] += n
                want -= n
        if want > 0:
            purse = self.coin[i]
            if self.food[i] < 7:
                if purse < 2 * week and self.saved[i] > 0:
                    self.withdraw(i, 2 * week)
                if self.coin[i] < bread and self.pot[t] > 0:  # The poor box of the temple
                    n = bread if self.pot[t] > bread else self.pot[t]
                    self.pot[t] -= n
                    self.coin[i] += n
                    self.pious[t] += 1
                if self.coin[i] < bread:
                    self.borrow(i, t, 2 * bread, 500)
                purse = self.coin[i]
            else:
                purse = purse // 4
            n = self.buy(i, t, FOOD, want, purse, purse * 5)
            self.food[i] += n
        # 3. A fire. Wood is laid in for two weeks
        want = self.cold[t] * 2
        if want > 0 and (self.days // 7 + i) % 2 == 0:
            n = self.buy(i, t, WOOD, want, self.coin[i] // 4, self.coin[i])
            self.used[WOOD] += n
            self.chill[i] = 1 if n < want else 0
        # 4. Wishes. 5. Where his coin lies tonight. 6. What he owes. 7. Other people's boxes. 8. How others live
        self.wish(i, t, bread, week, got)
        if self.debt[i] > 0:
            self.repay(i, bread)
        self.save(i, t, HOME, week)
        if f >= 0 and self.kind[f] != BAND:
            self.tempt(i, f, t, week)
        if self.boss[i] == f:
            self.think(i, t, f, bread)
        n = 0  # How he looks to others until next week: hungry, begging, in rags
        if self.hunger[i] > 0:
            n = 1
            if self.coin[i] + self.saved[i] < bread:
                n = 3
        if self.coat[i] < self.days:
            n += 4
        self.show(i, n)

    def show(self, i, n):
        t = self.town[i] * SIGNS
        x = self.looks[i]
        self.sign[t] += n % 2 - x % 2
        self.sign[t + 19] += n // 2 % 2 - x // 2 % 2
        self.sign[t + 1] += n // 4 - x // 4
        self.looks[i] = n

    def wages(self, i, f, t, n, food, bread):
        """He has worked n days for place f and now wants to see coin."""
        self.done[f] += n * (100 + self.skill[i]) // 10
        if self.skill[i] < 50:
            self.skill[i] += 1
        due = self.wage[f] * n // 7
        if self.kind[f] == BAND and self.owner[f] < 0:
            due = self.coin[f] // self.hands[f]
        got = self.pay(f, i, due)
        if got < due:  # What the street sees of the last payday: all, some or nothing
            self.owing[f] = self.days
            if got == 0 or self.gave[f] == 0:
                self.gave[f] = 0
            else:
                self.gave[f] = 1
        if self.owner[f] == i or self.kind[f] == BAND and self.owner[f] < 0:
            return got
        if self.open[f] < 0:
            self.open[f] = 0
            self.note(FIRED, i, f, self.wage[f])
            self.leave(i)
        elif got < due:  # Whoever got too little expects the same again, and looks what else there is
            self.note(UNPAID, i, f, due - got)
            self.blame(t, self.owner[f], -1)
            if got * 10 < self.gather(t) * food or got < bread and self.coin[i] + self.saved[i] < bread:
                self.leave(i)
        elif self.hunger[i] > 1 and due * 10 < self.gather(t) * food:  # Nobody can live from that
            self.leave(i)
        elif due > self.paid[t]:
            self.paid[t] += 1
        elif due < self.paid[t]:
            self.paid[t] -= 1
        return got

    def eat(self, i, n, wild):
        n = n * MEAL
        have = self.food[i] + wild
        if have >= n:
            self.food[i] = have - n
            self.hunger[i] = 0
            self.used[FOOD] += n
        else:
            self.food[i] = 0
            self.hunger[i] += 1
            self.used[FOOD] += have

    def wish(self, i, t, bread, week, got):
        """A quarter of his pay, once there is bread, and slowly what he owns beyond some weeks of safety. The more it is, the more there is that he can wish for: ale first,
        then clothes, household iron, wood for the house, a weapon, fine things last. Of two wishes he takes the one that is cheaper than
        it used to be. A worn coat comes first."""
        n = (1 + i * 5 % 8) * week // 2
        if self.boss[i] < 0:  # Whoever does not know what the next week brings keeps more
            n = 4 * n
        elif self.owing[self.boss[i]] == self.days:
            n = 4 * n
        part = self.coin[i] + self.saved[i] - n
        part = part // self.spend if part > 0 else 0
        if self.coin[i] > bread and self.hunger[i] == 0:  # It is payday, and the larder is full
            part += got // 3
        if part < 3:
            return
        if BAD[self.what[i]] > 0 and self.when[i] > self.days - 14:  # Whoever has had trouble goes to the temple
            self.pious[t] += 1
            n = part // 8
            if n > self.coin[i]:
                n = self.coin[i]
            self.coin[i] -= n
            self.pot[t] += n
        w = 1
        n = part
        while n > bread // 2 and w < WANTS:
            n = n // 2
            w += 1
        if part > self.coin[i]:
            self.withdraw(i, part)
            if part > self.coin[i]:
                part = self.coin[i]
        j = 0
        while j * 5 < w and part > 2:
            n = self.coin[i]
            self.pick(i, t, j, w, part)
            part -= n - self.coin[i]
            j += 1
        j = 0
        while j < 4 and part > self.paid[t]:  # What he found no goods for he lets others do for him: people without work keep his house
            n = self.somebody(t, i, 57 + j)
            if self.boss[n] < 0 and n != i:
                part -= self.pay(i, n, self.paid[t])
                self.neat[i] = self.days + 14
            j += 1

    def pick(self, i, t, j, w, part):
        n = self.dice(w * w, i, 3 + j)
        a = WANT[n // w]
        b = WANT[n % w]
        if self.coat[i] < self.days and w > 1:
            a = CLOTH
            b = CLOTH
        elif j == 0 and self.free(i, t) > 0:  # Whoever has time on his hands thinks of company
            b = ALE
        x = self.dear(i, t, a)
        n = self.dear(i, t, b)
        if n < x:
            a = b
            b = x
            x = n
            n = b
        top = part * 10 // LEAST[a]
        n = 2 * self.talk[t * GOODS + a] * n // (x if x > 0 else 1)  # He gives up to twice as much for it as for the other wish
        if n < top:
            top = n
        n = self.buy(i, t, a, MOST[a], part, top)
        if n > 0:
            self.used[a] += n
            self.enjoy(i, t, a, n)

    def free(self, i, t):
        """Has he hours to fill? He has no master, or the sky keeps him from field and forest."""
        f = self.boss[i]
        if f < 0:
            return 1
        if self.kind[f] <= MILL and self.sky[t] == ROUGH:
            return 1
        return 0

    def dear(self, i, t, g):
        """How dear a wish is to him, in percent of what people are wont to pay. A seat at the inn is also a fire: worth more to somebody who is
        cold at home."""
        n = self.rise(t * GOODS + g)
        if g == ALE:
            n -= n // 10 * self.cold[t]
            if self.chill[i] > 0:
                n -= n // 4
        return n

    def rise(self, x):
        """What people talk of now, in percent of what they are wont to pay."""
        n = self.talk[x]
        w = self.wont[x]
        while n > 1000000:  # Else the number would not fit
            n = n // 16
            w = w // 16 + 1
        return n * 1600 // w

    def enjoy(self, i, t, g, n):
        """What he has of it. Only signs: who sits at the inn, who wears what."""
        if g == ALE:
            w = 0
            while w < 7 and w * 3 < n:  # Three mugs an evening
                self.inn[t * 7 + (self.days + w) % 7] += 1
                w += 1
        elif g == CLOTH:
            if self.coat[i] < self.days:
                self.coat[i] = self.days
            self.coat[i] += n * 180
        elif g == ARMS:
            self.armed[i] = self.days + 360
        elif g == FINE:
            self.gems[i] += n
        else:
            if self.neat[i] < self.days:
                self.neat[i] = self.days
            self.neat[i] += n * NEAT[g]

    # --- Danger. Whatever lies in sight can be taken

    def eyes(self, x, t):
        """Who or what stands in the way at night. Each halves the chance of a thief. At a place of work only a lock is left when the hands have
        gone home, and what the owner has built: an inner door, a cellar."""
        n = 0
        if x >= P0:
            if self.armed[x] >= self.days:
                n += 1
            if self.patrol[t] >= self.days:
                n += 1
        elif self.kind[x] == CART:
            n = self.hands[x]
            if self.patrol[t] >= self.days:
                n += 1
        else:
            n = 1 + self.safe[x]
        if self.until[x] >= self.days:
            n += 2
        if self.sky[t] == ROUGH and n > 0:  # Nobody sees far in rain and snow
            n -= 1
        return n

    def sight(self, x):
        """Coins that others can see at x. Somebody can hide a little on himself, a till and a cart cannot."""
        if x < P0:
            if self.light > 0:
                return 0
            n = self.coin[x] - self.hide * self.hands[x]  # Every hand hides a little on himself
            if n < 0:
                n = 0
            if self.kind[x] == CART:
                n += self.stock[x] * self.talk[self.town[x] * GOODS + self.good[x]] // 10
            return n
        n = self.coin[x] - self.hide
        if n < 0:
            return 0
        return n

    def loss(self, t, place, n, e):
        """Hundredths of a coin that somebody expects to lose in a week with n coins in sight and e pairs of eyes."""
        if n <= 0:
            return 0
        if n > self.bag:
            n = self.bag
        return self.fear[t * 3 + place] * n // (100 * POW[e + 1])

    def protect(self, x, t, place, weeks):
        """A place may hide its coin better: an inner door, a cellar, one step at a time. That costs three weeks' wages once, and its owner looks as
        many months ahead as he is careful. Or two more pairs of eyes for a week, if what they save is worth more than what they cost. If
        nobody offers that, the town hears what he would have paid."""
        if place == TILL and self.coin[x] > 60:
            self.bait[t * 3 + TILL] += 1
        if self.fear[t * 3 + place] < 200:
            return 0
        e = self.eyes(x, t)
        n = self.loss(t, place, self.sight(x), e)
        if place == TILL:
            price = 3 * self.paid[t]
            if self.safe[x] < 3 and self.coin[x] > 2 * price and n * 4 * self.care(self.owner[x]) > 100 * price:
                q = self.somebody(t, x, 130)
                if q >= 0:  # Somebody of the town builds it
                    self.pay(x, q, price)
                    self.safe[x] += 1
                    return 0
        n = (n - n // 4) // 10  # For ten guards, in coins
        if n < 20:
            return 0
        n = self.buy(x, t, GUARD, weeks, self.coin[x] // 2, n)
        if n > 0:
            self.used[GUARD] += n
            self.until[x] = self.days + 7 * n
            self.guard[x] = self.last_seller
        return n

    # --- Safe keeping, and what it leads to

    def save(self, x, t, place, week):
        """Coin that cannot be hidden goes to a strongroom, if that costs less than what thieves are likely to take, and if the heap in the
        box looks good enough to him. If not, he takes everything home. The same for a purse and for a till, whose master keeps the coming
        week's wages at hand."""
        k = self.bank[x]
        i = x
        free = self.coin[x] - self.hide
        if place == TILL:
            i = self.owner[x]
            free = self.coin[x] - week - self.hide * self.hands[x]
        elif free > 20:
            self.bait[t * 3 + HOME] += 1
        if k < 0 and free < 10:
            return
        care = self.care(i)
        risk = 0
        if self.fear[t * 3 + place] > 50:
            risk = self.loss(t, place, free + self.saved[x], self.eyes(x, t))
        if k >= 0:
            if self.kind[k] != KEEP or self.town[k] != t:
                return
            n = (self.saved[x] * abs(self.fee[k]) + self.dice(10000, x, 21)) // 10000  # His fee, or his interest
            if self.fee[k] < 0:
                n = -n
            if n > self.saved[x]:
                n = self.saved[x]
            self.saved[x] -= n
            self.owed[k] -= n
            n = 0
            if i >= P0:
                n = self.like(i, self.owner[k])
            if self.fee[k] * (self.saved[x] // 100) > risk or self.coin[k] * 16 < self.owed[k] * care - n or self.shut[k] > self.days - 14:
                self.withdraw(x, self.saved[x] if place == HOME else self.saved[x] + self.coin[x])
                return
            if self.coin[x] < week:
                self.withdraw(x, week)
                return
        if free < 10:
            return
        best = -1
        f = self.first[t * GOODS + KEEPING]
        while f >= 0:
            if self.hands[f] > 0 and self.owner[f] != i and self.shut[f] < self.days - 60 and self.coin[f] * 16 >= self.owed[f] * care:
                if best < 0:
                    best = f
                elif self.fee[f] < self.fee[best]:
                    best = f
            f = self.after[f]
        n = risk * 100 // (free + self.saved[x] + 1)  # What it is worth to him, in parts of ten thousand
        if n > 400:
            n = 400
        if best < 0 or self.fee[best] >= n:
            if self.saved[x] == 0:  # The town hears what he would have paid, and he looks for a guard
                self.talk[t * GOODS + KEEPING] = self.step(self.talk[t * GOODS + KEEPING], n)
                if place == HOME:
                    self.protect(x, t, HOME, 1)
            return
        if self.saved[x] > 0 and best != k:
            return
        if free > self.coin[best]:  # Nobody gives more than what he sees lying there
            free = self.coin[best]
        self.pay(x, best, free)
        self.saved[x] += free
        self.owed[best] += free
        self.bank[x] = best

    def cash(self, x):
        """He takes all his coin out of the strongroom. What the box cannot pay today it never pays."""
        if self.saved[x] > 0:
            self.withdraw(x, self.saved[x] + self.coin[x])
        if self.saved[x] > 0:
            self.owed[self.bank[x]] -= self.saved[x]
            self.note(LOST, self.bank[x], x, self.saved[x])
            self.saved[x] = 0
            self.bank[x] = -1

    def withdraw(self, i, want):
        """He wants to have so much in his purse, or all of it."""
        k = self.bank[i]
        if k < 0:
            return
        if self.town[k] != self.town[i] or self.kind[k] != KEEP:
            return
        if want < self.saved[i]:
            want -= self.coin[i]
        if want > self.saved[i]:
            want = self.saved[i]
        if want <= 0:
            return
        n = self.pay(k, i, want)
        self.saved[i] -= n
        self.owed[k] -= n
        if self.saved[i] == 0:
            self.bank[i] = -1
        if n < want:
            self.shut[k] = self.days
            self.note(REFUSED, i, k, want - n)
        elif self.saved[i] == 0 and i >= P0:
            if n > self.pays[i]:
                self.note(FLED, i, k, n)

    def keep(self, f):
        """A strongroom, once a week: its fee, its rate, how much of the coin it dares to lend, and whether it still can pay."""
        t = self.town[f]
        i = self.owner[f]
        self.done[f] = 0
        self.protect(f, t, TILL, 1)
        # He remembers the last time that his box was too small, and forgets it slowly
        if self.shut[f] > self.days - 7:
            self.back[f] = self.back[f] + (100 - self.back[f]) // 2
        elif self.back[f] > 10:
            self.back[f] -= 1 + self.back[f] // 32
        own = self.coin[f] + self.lent[f] - self.owed[f]
        spare = self.coin[f] - self.owed[f] * self.back[f] // 100
        if spare * 8 > self.owed[f]:
            self.rate[f] -= 1 + self.rate[f] // self.slow
        elif spare < 0:
            self.rate[f] += 1 + self.rate[f] // self.slow
        if self.rate[f] < 10:
            self.rate[f] = 10
        # His fee: up while more comes, down while less comes, but never below what his box costs him in thefts less half of what debtors bring.
        # His own days he wants to see paid too, as far as people say that keeping is worth it
        n = self.loss(t, TILL, self.coin[f], self.eyes(f, t)) * 100 - self.lent[f] * self.rate[f] // 2
        x = self.down(n + self.wage[f] * 10000, self.owed[f] + 100)
        n = self.down(n, self.owed[f] + 100)
        if x > self.talk[t * GOODS + KEEPING]:
            x = self.talk[t * GOODS + KEEPING]
        if n < x:
            n = x
        if self.owed[f] > self.last[f]:
            self.fee[f] += 1 + abs(self.fee[f]) // self.slow
        else:
            self.fee[f] -= 1 + abs(self.fee[f]) // self.slow
        if self.fee[f] < n:
            self.fee[f] = n
        self.last[f] = self.owed[f]
        self.talk[t * GOODS + KEEPING] = self.step(self.talk[t * GOODS + KEEPING], self.fee[f] if self.fee[f] > 1 else 1)
        self.unlink(self.first, self.after, t * GOODS + KEEPING, f)
        self.link(self.first, self.after, t * GOODS + KEEPING, f)
        self.wage[f] = self.paid[t]
        if own < 0 and (self.shut[f] > self.days - 7 or self.coin[f] == 0):  # It cannot pay and will not be able to: everybody gets his part
            self.burst(f, t)
        n = own - self.owed[f] // 4 - 200  # Only what is his own can be a gain
        if n > 0:
            x = self.owed[f] * self.back[f] // 100
            self.share(f, self.coin[f] - n if self.coin[f] - n > x else x)
        x = self.fee[f] if self.fee[f] > 0 else 0  # What it brings in a week. In two parts, because the savings of somebody very rich times a fee do not fit
        n = self.owed[f] // 10000 * x + self.lent[f] // 10000 * self.rate[f] + (self.owed[f] % 10000 * x + self.lent[f] % 10000 * self.rate[f]) // 10000
        self.shy[f] = self.shy[f] + 1 if n < self.wage[f] or self.hands[f] == 0 else 0
        if self.hands[f] == 0:
            self.offer(f, 1)
        if self.shy[f] >= self.weeks:
            self.burst(f, t)
            self.fail(f)

    def burst(self, f, t):
        """Every claim shrinks to the part that is still there."""
        owed = self.owed[f]
        own = self.coin[f] + self.lent[f]
        if owed <= own or owed == 0:
            return
        self.note(LOST, f, self.town[f], owed - own)
        self.blame(t, self.owner[f], -4)
        i = self.bank.find(f, 0)
        while i >= 0:
            n = self.saved[i] * (own * 100 // owed) // 100
            self.owed[f] -= self.saved[i] - n
            self.keepsake(i, LOST, f, i, self.saved[i] - n)
            self.saved[i] = n
            if n == 0:
                self.bank[i] = -1
            i = self.bank.find(f, i + 1)

    def borrow(self, x, t, need, most):
        """Somebody needs coin. He asks the strongrooms of the town and two people. The cheapest lends, and takes what the second cheapest
        would have asked. If there is no second one, he takes what the other can bear at most. Returns what he got."""
        if self.debt[x] > 0 or need < 5:
            return 0
        i = x
        if x < P0:
            i = self.owner[x]
        if i < P0:
            return 0
        if self.shame[i] > self.days:
            return 0
        best = -1
        low = most
        second = most
        f = self.first[t * GOODS + KEEPING]
        while f >= 0:
            if self.coin[f] - self.owed[f] * self.back[f] // 100 > need and self.coin[f] > need * 2 and self.rate[f] <= low:
                second = low
                low = self.rate[f]
                best = f
            f = self.after[f]
        n = 0
        while n < 2:
            q = self.somebody(t, x, 30 + n)
            if q >= 0 and q != i and self.coin[q] > need + 50 and self.debt[q] == 0:
                r = 150 + (1 + q * 5 % 8) * 25 - 3 * self.like(q, i)
                if r < low:
                    second = low
                    low = r
                    best = q
                elif r < second:
                    second = r
            n += 1
        if best < 0:
            return 0
        if best < P0:
            second = low
            self.lent[best] += need
        self.pay(best, x, need)
        self.debt[x] = need
        self.lender[x] = best
        self.cost_[x] = second
        self.missed[x] = 0
        self.note(LENT, best, x, need)
        return need

    def repay(self, x, keep):
        """Interest first, then a part of the debt. Whoever cannot pay the interest for four weeks loses what he owns."""
        k = self.lender[x]
        due = (self.debt[x] * self.cost_[x] + 9999) // 10000
        have = self.coin[x] - keep
        n = 0
        if have > 0:
            n = self.pay(x, k, due if due < have else have)
        if n < due:
            self.missed[x] += 1
            if self.missed[x] > 3:
                self.default(x)
            return
        self.missed[x] = 0
        n = (have - due) // 2
        if n > self.debt[x]:
            n = self.debt[x]
        if n > 0:
            self.pay(x, k, n)
            self.debt[x] -= n
            if k < P0:
                self.lent[k] -= n

    def default(self, x):
        """The pledge goes: a place, or a place of his. What is not covered is lost to the lender, and his name is spoilt for half a year."""
        k = self.lender[x]
        i = x
        f = x
        if x < P0:
            i = self.owner[x]
        else:
            f = self.owner.find(x, 0)
        n = 0
        if f >= TOWNS and f < P0:
            n = self.auction(f, k)
            if self.owner[f] == i:  # Nobody else wanted it
                self.owner[f] = k if k >= P0 else -1
        if n > self.debt[x]:
            n = self.debt[x]
        if k < P0:
            self.lent[k] -= self.debt[x]
        self.debt[x] -= n
        if self.debt[x] > 0:
            self.note(BROKE, k, x, self.debt[x])
            if i >= P0:
                self.shame[i] = self.days + 180
                self.blame(self.home[x] if x < P0 else self.town[x], i, -2)
        self.debt[x] = 0
        self.lender[x] = -1
        if x < P0 and self.shy[x] < self.weeks:
            self.fail(x)

    def value(self, f):
        """What a place is worth: half a year of what it brought its owner lately, and its gear."""
        n = self.gain[f] * 26 + self.gear[f] * self.talk[self.town[f] * GOODS + TOOL] // 20
        if n < 30:
            return 30
        return n

    def auction(self, f, to):
        """Five people of the town hear that a place is to be had. The best bid takes it, the coin goes to `to`."""
        t = self.home[f]
        value = self.value(f)
        bid = value // 4
        best = -1
        n = 0
        while n < 5:
            q = self.somebody(t, f, 40 + n)
            if q >= 0 and q != self.owner[f] and q != to:
                have = (self.coin[q] + self.saved[q]) * 2 // 3
                if have > value * (12 - self.care(q)) // 8:
                    have = value * (12 - self.care(q)) // 8
                if have > bid:
                    bid = have
                    best = q
            n += 1
        if best < 0:
            return 0
        if self.coin[best] < bid:
            self.withdraw(best, bid)
        n = self.pay(best, to, bid)
        self.owner[f] = best
        self.note(SOLD, f, best, n)
        return n

    def tempt(self, i, f, t, week):
        """Somebody has other people's coin before him: his master's till, a box that he watches, the savings in his own strongroom. He takes
        it if what he gets is worth more to him than what he would lose, times how likely it comes out, and more than his peace of mind."""
        peace = 1 + (i // 8 * 3 + i) % 8  # From 1 to 8, and most people would never do it
        if peace > 3 and self.owner[f] != i:
            return
        peace = peace * peace * peace * week
        box = f
        if self.kind[f] == WATCH:
            box = self.guard.find(f, self.dice(PLACES, i, 50))
            if box < 0 or box >= P0:
                return
            if self.until[box] < self.days:
                return
        gain = self.sight(box)
        if self.kind[f] == KEEP and self.owner[f] == i:
            if self.owed[f] < gain // 2:
                return
            odds = 95  # By morning everybody knows. But then he is far away
        elif self.owner[f] == i:
            return
        else:
            if gain > self.bag:
                gain = self.bag
            odds = 40 + 15 * self.eyes(box, t)
            if odds > 95:
                odds = 95
        if self.hunger[i] > 0 or self.debt[i] > 0:
            peace = peace // 2
        if self.kind[f] == KEEP and self.owner[f] == i:
            if gain < peace + (self.gain[f] + week) * 26 + self.lent[f] - self.owed[f] // 2:
                return
            self.note(STOLE, f, i, gain)
            self.pay(f, i, gain)
            self.shame[i] = self.days + 180
            self.fail(f)
            u = self.dice(TOWNS, i, 51)
            if u != t:
                self.move(i, t, u)
            return
        if gain * 100 < odds * (gain + week * 13 + self.coin[i]) + peace * 100:
            return
        if self.dice(100, i, 52) < odds // 2:  # Found out
            self.pay(i, box, self.coin[i] // 2)
            self.note(SEIZED, i, box, self.coin[i])
            self.shame[i] = self.days + 180
            self.leave(i)
            return
        self.pay(box, i, gain)
        self.note(STOLE, box, i, gain)

    # --- How others live

    def think(self, i, t, f, bread):
        """He looks at a notice or two, at one other person, and at what nobody does yet."""
        if f >= 0:
            if self.owner[f] == i:  # A master thinks about another place, or gives up one that does not feed him
                if self.dice(4, i, 12) == 0:
                    if self.hunger[i] > 0 and self.pays[i] * 2 < bread:
                        if self.eta[f] == 0:
                            self.fail(f)
                    else:
                        self.enterprise(i, t, 0)
                return
        luck = self.dice(FOLKS * TOWNS * 16, i, 4)  # One throw for everything that he thinks of this week
        # Better paid work here
        now = self.pays[i]
        best = now + now // 8
        place = -1
        g = self.posted[t]
        n = 0
        while g >= 0 and n < 3:
            if self.wage[g] > best and g != f:
                best = self.wage[g]
                place = g
            g = self.behind[g]
            n += 1
        # Or in another town, of which somebody tells. A bed has to be free
        if place < 0 and (f < 0 or luck % 4 == 0 or self.fear[t * 3] > 4000):
            q = P0 + luck // 16 % FOLKS
            u = self.town[q]
            if u == t or luck % 8 > 3:
                u = luck // (16 * FOLKS)
            if t != self.native[i]:  # Who is away hears from home before anything else
                u = self.native[i]
            elif f >= 0 and self.hunger[i] < 3 and self.fear[t * 3] < 3000:  # And whoever has work leaves his home only for twice as much, or in need or fear
                best = 2 * best
            if u != t and self.folk[u] < BEDS[u] and self.shutroad[t * WIDE + u] == 0:
                g = self.posted[u]
                if g >= 0 or f < 0:
                    n = 100 + self.down(self.fear[t * 3] - self.fear[u * 3], 50)  # Where there is war or robbery nobody wants to be
                    if self.hunger[i] > 1:
                        n += 10
                    if self.town[q] == u:
                        n += self.down(self.like(i, q), 4)
                    if g >= 0:
                        x = self.talk[t * GOODS + FOOD]
                        y = self.talk[u * GOODS + FOOD]
                        if x > 1000 or y > 1000:  # Where bread costs a hundred coins the products do not fit any more
                            x = x // 64 + 1
                            y = y // 64 + 1
                        if self.wage[g] * x // 100 * n > best * y:
                            place = g
                    if place < 0 and f < 0 and (self.hunger[i] > 1 or u == self.native[i] or self.fear[t * 3] > self.fear[u * 3] + 2000):
                        if u == self.native[i] or self.idle[u] < WILD[u] or self.town[q] == u and self.hunger[q] == 0:
                            self.move(i, t, u)
                            return
        if place >= 0:
            if self.suits(place, i) == 0:
                return
            self.note(HIRED, i, place, self.wage[place])
            if f >= 0:
                self.leave(i)
            if self.home[place] != t:
                self.move(i, t, self.home[place])
            self.hire(i, place)
            self.offer(place, 2)
            return
        if f < 0 or luck % 16 < 4:
            if self.enterprise(i, t, now) > 0:
                return
        n = self.gather(t) * self.talk[t * GOODS + FOOD] // 10
        if f >= 0:
            if self.kind[f] == BAND and self.pays[i] <= n:
                self.leave(i)
        elif self.hunger[i] > 1 and self.coin[i] + self.saved[i] < bread:  # An empty stomach looks at other people's boxes
            if self.dice(8, i, 13) + self.hunger[i] > self.care(i):
                if self.spoils(i, t) > n:
                    self.outlaw(i, t)

    def spoils(self, i, t):
        """What a robber may expect to bring home in a week: he looks at the strongroom, a shop and a home, and reckons what he would lose if
        he were seized."""
        best = 0
        e = 0
        n = 0
        while n < 3:
            if n == 0:
                q = self.first[t * GOODS + KEEPING]
            elif n == 1:
                q = self.first[t * GOODS + self.dice(CARRIED, i, 19)]
            else:
                q = self.somebody(t, i, 20)
            if q >= 0:
                v = self.sight(q)
                if v > self.bag:
                    v = self.bag
                g = self.eyes(q, t)
                v = v // POW[g + 1]
                if v > best:
                    best = v
                    e = g
            n += 1
        n = e * (self.coin[i] // 2 + 3 * self.pays[i]) // (e + 2)
        if best <= n:
            return 0
        return (best - n) * self.strikes

    def suits(self, f, i):
        """A master takes a stranger half of the time, somebody whom he trusts more often."""
        j = self.owner[f]
        if j >= P0:
            if self.dice(100, i, 6) >= 50 + self.like(j, i):
                return 0
        return 1

    def outlaw(self, i, t):
        if self.rob == 0:
            return
        g = self.gang[t]
        if g < 0:
            g = self.found(BAND, t, -1, 0)
            if g < 0:
                return
        self.note(HIRED, i, g, 0)
        self.hire(i, g)

    def move(self, i, t, u):
        self.cash(i)
        self.note(MOVED, i, u, 0)
        x = self.looks[i]
        self.show(i, 0)
        self.idle[t] -= 1
        self.idle[u] += 1
        self.folk[t] -= 1
        self.folk[u] += 1
        self.town[i] = u
        self.show(i, x)
        self.away[i] = self.days + DAYS[t * WIDE + u] + 1

    def leave(self, i):
        f = self.boss[i]
        self.hands[f] -= 1
        self.crowd[self.home[f] * KINDS + self.kind[f]] -= 1
        self.boss[i] = -1
        self.idle[self.town[i]] += 1

    def hire(self, i, f):
        if self.craft[i] != self.kind[f]:  # A new trade begins at nought
            self.craft[i] = self.kind[f]
            self.skill[i] = 0
        self.boss[i] = f
        self.hands[f] += 1
        self.crowd[self.home[f] * KINDS + self.kind[f]] += 1
        self.idle[self.town[i]] -= 1

    def offer(self, f, what):
        """1: a place is free and stands on the post. 2: somebody has just taken it. 0: nothing. -1: one hand too many."""
        if self.open[f] == 1 and what != 1:
            self.unlink(self.posted, self.behind, self.home[f], f)
        elif self.open[f] != 1 and what == 1:
            self.link(self.posted, self.behind, self.home[f], f)
        self.open[f] = what

    def fertile(self, k, t):
        """A piece of ground of that kind that nobody uses and nobody owns, the best one."""
        f = PLOT[t * 3 + k]
        best = -1
        while f >= 0:
            if self.owner[f] < 0:
                if best < 0:
                    best = f
                elif self.rich[f] * self.soil[f] > self.rich[best] * self.soil[best]:
                    best = f
            f = BESIDE[f]
        return best

    def expect(self, x):
        """What a thing will bring for some time to come: a price above what people are wont to pay will not last, so he takes the middle."""
        n = self.wont[x] // 16
        if self.talk[x] > n:
            return (self.talk[x] + n) // 2
        return self.talk[x]

    def room(self, x, y):
        """In percent: how much of what a hand makes in a thousand days could a newcomer sell here? What is asked for in vain, and his share of
        what the others sell."""
        n = 1
        f = self.first[x]
        while f >= 0:
            n += 1
            f = self.after[f]
        n = (self.unmet[x] + self.flow[x] // n) * 100 // 16
        y = y * 7 // 1000 + 1
        if n >= 100 * y:
            return 100
        return n // y

    def enterprise(self, i, t, now):
        """He looks at one trade, here or in another hold, and reckons what a hand would bring there. He needs bread for two weeks and what
        the trade needs. It has to bring a hand's wage and more, the more the more careful he is. The same for a farm, a strongroom, a troop
        of guards, a cart and a band of robbers."""
        have = self.coin[i] + self.saved[i]
        luck = self.dice((BAND + 1) * TOWNS * 3, i, 15)
        k = luck % (BAND + 1)
        luck = luck // (BAND + 1)
        if self.town[i] != self.native[i]:
            if luck < TOWNS:
                t = self.native[i]
        elif luck < TOWNS and self.hunger[i] > 1:
            t = luck
        wage = self.paid[t]
        row = t * GOODS
        if k < CART:  # Of three things that people talk about he takes the one that is dearer than it used to be
            luck = self.dice(GOODS * GOODS * GOODS, i, 16)
            q = 0
            while luck > 0:
                g = luck % GOODS
                f = self.rise(row + g)
                if f > q:
                    q = f
                    k = MAKER[g]
                luck = luck // GOODS
        need = 2 * (self.talk[row + FOOD] * 7 // 10)
        f = -1
        fresh = 0
        if k == CART:
            need += 2 * wage
            if have * 2 < need:
                return 0
            q = self.passer[t]
            self.way(t, i, 0, 0, 0)
            worth = self.way_day * 5
            if q >= 0:  # He asks the last carter who came by what it brings, and believes him as much as the talk
                if self.kind[q] == CART and self.gain[q] < worth:
                    worth = (worth + self.gain[q]) // 2
        elif k == KEEP:
            need += 200
            if have * 2 < need:
                return 0
            q = 0
            n = 0
            while n < 4:  # What lies about in the homes of four people
                g = self.somebody(t, i, 60 + n)
                if g >= 0:
                    if self.saved[g] == 0:
                        q += self.sight(g)
                n += 1
            f = self.first[row + self.dice(CARRIED, i, 64)]  # And in the till of a shop, of which there is one for every three homes
            n = q * self.folk[t] // 4
            if f >= 0:
                n += self.sight(f) * self.folk[t] // 3
            f = -1
            if n > 16 * have:
                n = 16 * have
            if n > 30000:
                n = 30000
            worth = n * self.talk[row + KEEPING] // 10000 + n // 200
        elif k == BAND:
            if self.dice(8, i, 18) + 2 * self.hunger[i] < 2 + self.care(i) or self.town[i] != t:
                return 0
            worth = self.spoils(i, t)
        else:
            good = self.best_good(k, t)
            price = self.expect(row + good)
            if k <= MINE:
                f = self.fertile(k, t)
                if f < 0:  # All good ground has a master
                    return 0
                n = RATE[good]
                if self.soil[f] < 500:  # Worn. He would have to look for better ground
                    fresh = 4 * wage
                    need += fresh
                else:
                    n = self.yields(f, k, good, t, 1)
                n = self.margin(k, good, t, price, n) * self.room(row + good, n) // 100
            else:
                n = self.margin(k, good, t, price, RATE[good]) * self.room(row + good, RATE[good]) // 100
            worth = n
            if k == FARM:  # Whoever tills the ground eats from it, and needs nothing else to begin
                need = fresh
            need += (OF1[good] * self.talk[row + RAW1[good]] + OF2[good] * self.talk[row + RAW2[good]]) * RATE[good] // 14286
            if have * 2 < need:
                return 0
            q = self.first[row + good]
            if q >= 0:  # Somebody does it already. If he earns nothing with it, there is no room for two
                if self.gain[q] < wage or self.stock[q] * 143 > (self.hands[q] + 1) * RATE[good]:
                    return 0
            if OF1[good] > 0:
                if self.shelves(row + RAW1[good]) == 0:
                    return 0
        lack = need + 5 - have if need > have else 0
        if self.hunger[i] == 0:  # He wants more than a hand's wage, the more the more careful he is, and something for what he puts at risk
            n = need - 2 * (self.talk[row + FOOD] * 7 // 10)
            wage += (wage + (n if n > 0 else 0) // 4) * self.care(i) // (2 * self.dare)
        if worth <= wage or worth <= now:
            return 0
        g = self.boss[i]
        if g >= 0:
            if self.owner[g] == i and self.idle[t] < 2:  # He cannot be in two places, and there is nobody to hire
                return 0
        if k == BAND:
            if self.boss[i] >= 0:
                self.leave(i)
            self.outlaw(i, t)
            return 1
        if lack > 0:
            n = (worth - wage) * 5000 // lack  # Half of what he expects beyond that may go into interest
            if self.borrow(i, self.town[i], lack, n if n < 400 else 400) == 0:
                return 0
        if need > self.coin[i]:
            self.withdraw(i, need)
        put = self.coin[i] // 2
        if put < need:
            put = need
        if put > self.coin[i]:
            return 0
        if f >= 0:
            self.wake(f, i)
            if fresh > 0:
                self.search(f, i, t, fresh)
                put -= fresh
        else:
            f = self.found(k, t, i, 0)
            if f < 0:
                return 0
        self.pay(i, f, put)
        self.fund[f] = put
        self.note(FOUNDED, i, f, put)
        g = self.boss[i]
        if g >= 0:
            if self.owner[g] == i:
                self.offer(f, 1)
                return 1
        if t != self.town[i]:
            if self.folk[t] >= BEDS[t] or self.shutroad[self.town[i] * WIDE + t] > 0:
                self.offer(f, 1)
                return 1
        if g >= 0:
            self.leave(i)
        if t != self.town[i]:
            self.move(i, self.town[i], t)
        self.hire(i, f)
        return 1

    def search(self, f, i, t, coin):
        """Somebody without work gets four weeks of wages and looks for better ground. What he finds is luck, and mostly poor."""
        q = self.somebody(t, f, 70)
        if q < 0:  # Nobody lives there. Then he looks himself
            q = i
        self.pay(i, q, coin)
        a = self.dice(141, f, 71)
        b = self.dice(141, f, 72)
        self.rich[f] = 50 + (a if a < b else b)
        self.soil[f] = 1000
        self.note(FOUNDV, i, f, coin)

    def shelves(self, row):
        """How much lies for sale."""
        n = 0
        f = self.first[row]
        while f >= 0:
            n += self.stock[f]
            f = self.after[f]
        return n

    # --- The market. A buyer meets sellers one by one

    def buy(self, b, t, g, want, coin, top):
        """b has `coin` with him and gives at most `top` for ten pieces. He asks two sellers and deals with the cheaper one, then the next
        two. Whoever goes home with coin and without goods has told what he would have paid. Returns the pieces he got."""
        if coin <= 0 or want <= 0:
            return 0
        row = t * GOODS + g
        f = self.first[row]
        got = 0
        met = 0
        best = -1
        while f >= 0 and got < want and met < 4:
            if self.stock[f] > 0 and self.ask[f] <= top and f != b:
                met += 1
                if best < 0:
                    best = f
                elif self.ask[f] < self.ask[best]:
                    best = f
                if met % 2 == 0:
                    got += self.deal(b, t, row, best, want - got, coin, top)
                    coin -= self.spent
                    best = -1
            f = self.after[f]
        if best >= 0 and got < want:
            got += self.deal(b, t, row, best, want - got, coin, top)
            coin -= self.spent
        if got < want and top > 0:
            n = self.talk[row]
            if top >= n:  # So much he would have taken at the price that people talk of
                j = coin * 10 // n
                self.asked[row] += j if j < want - got else want - got
            if top > n * self.bold // 100:
                top = n * self.bold // 100 + 1
            j = coin * 10 // (want if want < LEAST[g] else LEAST[g])
            if j < top:
                top = j
            if top > n:
                self.talk[row] = self.step(n, top)
        return got

    def deal(self, b, t, row, f, want, coin, top):
        """One buyer, one seller. One part in sixteen of the coin goes to the hall."""
        ask = self.ask[f]
        self.spent = 0
        if ask > top:
            return 0
        n = coin * 10 // ask
        if n > want:
            n = want
        if n > self.stock[f]:
            n = self.stock[f]
        cost = (n * ask + 5) // 10
        if cost > coin:
            n -= 1
            cost = (n * ask + 5) // 10
        if n <= 0:
            return 0
        if cost < 1:
            cost = 1
        self.spent = cost
        tax = cost // self.tax
        self.coin[b] -= cost
        self.coin[t] += tax
        self.coin[f] += cost - tax
        self.stock[f] -= n
        self.passed[row] += n
        self.last_seller = f
        if self.stock[f] == 0:
            self.note(EMPTY, f, b, cost)
        if cost > 5:  # Of a loaf nobody talks
            self.talk[row] = self.step(self.talk[row], ask)
        return n

    # --- A place of work

    def yields(self, f, k, good, t, more):
        """Pieces that a hand with gear makes in a thousand days. On the land that depends on how rich the ground is, how worn, on the crops
        and the sky, and on how many share it. Nobody sets it."""
        if k > MINE:
            return RATE[good]
        n = RATE[good] * self.rich[f] // 100 * self.soil[f] // 1000
        if k == FARM:  # Roots, goats and nets feed a little in every month, the rest is harvest
            n = n * (35 + self.crop[t] * 2) // 100
        h = self.hands[f] + more
        if h > ROOM[k]:
            n = n * (2 * ROOM[k] + (h - ROOM[k])) // (2 * h)
        return n

    def raws(self, good, t):
        """What the raw goods for ten pieces cost."""
        return OF1[good] * self.talk[t * GOODS + RAW1[good]] + OF2[good] * self.talk[t * GOODS + RAW2[good]]

    def margin(self, k, good, t, price, y):
        """What one more hand with gear would bring in a week at this price, before his wage."""
        n = price - self.raws(good, t)
        if n <= 0:
            return 0
        if n > 40000:
            n = 40000
        n = n * y // 1000 * 7 // 10 - self.talk[t * GOODS + TOOL] // (10 * self.lasts)
        if n < 0:
            return 0
        return n

    def best_good(self, k, t):
        """A smith makes what pays best: tools, weapons or fine things. Of what already lies about he thinks less."""
        if k != SMITHY:
            return MAKES[k]
        good = TOOL
        best = -1
        g = TOOL
        while g <= FINE:
            if g != CLOTH:
                n = self.shelves(t * GOODS + g)
                n = self.margin(k, g, t, self.talk[t * GOODS + g] * 4 // (4 + n), RATE[g])
                if n > best:
                    best = n
                    good = g
            g += 1
        return good

    def found(self, k, t, i, purse):
        """A new place of work. Its number is free again when it is closed. A few stay free for a visitor."""
        f = self.kind.find(-1, FREE)
        if f < 0 or f >= PLACES or i != STRANGER and f >= PLACES - 4:
            return -1
        self.kind[f] = k
        self.home[f] = t
        self.gear[f] = 0
        self.wear[f] = 0
        self.gain[f] = 0
        self.owed[f] = 0
        self.lent[f] = 0
        self.last[f] = 0
        self.eta[f] = 0
        self.in1[f] = 0
        self.in2[f] = 0
        self.stock[f] = 0
        self.sells[f] = 0
        self.brings[f] = 0
        self.brought[f] = 0
        self.team[f] = 0
        self.mine[f] = 0
        self.safe[f] = 0
        self.debt[f] = 0
        self.when[f] = 0
        self.until[f] = 0
        self.surety[f] = -1
        self.back[f] = 60
        self.rate[f] = 150
        self.shut[f] = -99
        self.fee[f] = self.talk[t * GOODS + KEEPING] // 2
        self.good[f] = FOOD
        if k < KEEP:
            self.good[f] = self.best_good(k, t)
        elif k == KEEP:
            self.good[f] = KEEPING
        elif k == BAND and i < 0:
            self.gang[t] = f
        self.wake(f, i)
        self.come(f, t)
        return f

    def wake(self, f, i):
        """A place begins its work, for this owner."""
        t = self.home[f]
        self.owner[f] = i
        self.shy[f] = 0
        self.fund[f] = 0
        self.gave[f] = 2
        self.owing[f] = -99
        self.done[f] = 0
        self.rest[f] = 0
        self.more[f] = 100
        self.ask[f] = self.talk[t * GOODS + self.good[f]]
        n = self.talk[t * GOODS + FOOD] * 7 // 10
        self.wage[f] = self.paid[t] if self.paid[t] > n else n

    def come(self, f, t):
        self.town[f] = t
        if self.kind[f] == CART:
            self.stalls[t] += 1
        self.link(self.first, self.after, t * GOODS + self.good[f], f)

    def go(self, f):
        if self.kind[f] == CART:
            self.stalls[self.town[f]] -= 1
        self.unlink(self.first, self.after, self.town[f] * GOODS + self.good[f], f)

    def turn(self, f, good):
        """He has something else to sell from now on."""
        self.go(f)
        self.good[f] = good
        self.come(f, self.town[f])

    def work(self, f):
        k = self.kind[f]
        t = self.home[f]
        i = self.owner[f]
        good = self.good[f]
        row = t * GOODS
        if k <= MINE:  # The ground comes back by itself. Ore never does
            n = HEAL[k]
            self.soil[f] += (n * (1000 - self.soil[f]) + 999) // 1000
        if self.shy[f] >= self.weeks:
            self.sleep(f, k, t, i, good)
            return
        self.gave[f] = 2
        care = self.care(i)
        if k == SMITHY and self.stock[f] == 0:  # A smith with an empty shelf makes what pays best
            n = self.best_good(k, t)
            if n != good:
                self.turn(f, n)
                good = n
        else:  # Whoever has fresh goods is heard first
            self.go(f)
            self.come(f, t)
        self.make(f, k, t, good)
        # What he asks: what a piece costs him and something more. How much more he learns from his own shelf
        wage = self.wage[f]
        hands = self.hands[f] if self.hands[f] > 0 else 1
        y = self.yields(f, k, good, t, 0)
        if y < 1:
            y = 1
        full = hands * y * 7 // 1000 + 1
        left = self.unsold
        sold = self.last[f] - left
        self.sells[f] = self.near(self.sells[f], sold)
        aim = full * (4 + care) // 4 if good != GUARD else full  # A guard's week cannot be kept, so what counts is how many doors he has
        if k == FARM:  # A barn has to last until the next harvest
            n = self.sells[f] * GAP[(self.days + 229) % 365 * 12 // 365]
            if n > aim:
                aim = n
            y = RATE[good] * self.rich[f] // 100 * self.soil[f] // 1000 + 1  # And a loaf costs what the whole year costs
        raws = self.raws(good, t)
        if self.saved[f] > 0:  # Out of the strongroom comes what this week needs
            self.withdraw(f, 2 * hands * wage + raws * full // 10)
        have = self.coin[f] + self.saved[f]
        more = self.more[f]
        if left <= 0 and self.fresh > 0:
            more += more // self.slow
        elif left > aim or left > 0 and left >= self.last[f] and k != FARM:
            more -= more // self.slow
            if left > 2 * aim:
                self.note(FULL, f, GOODNOTE + good, left * self.ask[f] // 10)
        if more > 2000:
            more = 2000
        if more < 30:
            more = 30
        self.more[f] = more
        talk = self.talk[row + good]
        n = (wage + self.talk[row + TOOL] // (10 * self.lasts)) * 1430 // y + raws
        if n > 400000:
            n = 400000
        ask = n * more // 100 * (2 * aim * 100 // (aim + (left if left > 0 else 0))) // 100
        if ask > talk * self.bold // 100:
            ask = talk * self.bold // 100 + 1
        if ask < n // 4:  # Rather than give it away he keeps it
            ask = n // 4
        if ask < 2:
            ask = 2
        self.ask[f] = ask
        if left > aim and ask < talk:  # What lies about unsold is known too
            self.talk[row + good] = self.step(talk, ask)
        self.last[f] = self.stock[f]
        # The next hand, and what he is offered. Nobody came: more. Somebody came at once: less
        worth = self.margin(k, good, t, ask, self.yields(f, k, good, t, 1))
        if self.open[f] == 2:
            if wage > self.paid[t]:
                wage -= wage // self.slow
        elif self.open[f] == 1 and worth > wage:
            wage += (worth - wage) // 8 + 1
        bill = hands * wage
        n = 0
        if left > 2 * aim or worth * 5 < wage * 4 or self.short > 0:  # Too much unsold, too little earned, or nothing to work with
            n = -1 if self.hands[f] > 1 else 0
            wage -= wage // self.slow
            if wage < 5:
                wage = 5
        elif left <= aim and have > bill * (4 + care) // 4 and worth > wage:
            if self.hands[f] == 0 or sold * 4 >= full * 3 or k == FARM:  # He takes another one when he sells what the present ones make
                n = 1
        self.wage[f] = wage
        self.offer(f, n)
        # Raw goods for a good week, gear, a guard for the till, debts, and the rest is for the owner
        need = bill
        if worth > wage and i >= P0 and have < bill * 2 + raws * full // 10:  # What the place lacks its master puts in, if it pays
            n = self.coin[i] + self.saved[i] - 2 * self.talk[row + FOOD]
            x = bill * 2 + raws * full // 10 + (self.talk[row + TOOL] // 10 if self.gear[f] < self.hands[f] else 0) - have
            if n > x:
                n = x
            if n > 0:
                if self.coin[i] < n:
                    self.withdraw(i, n)
                self.pay(i, f, n)
        if left <= 2 * aim and OF1[good] > 0:
            n = full * OF1[good] * 5 // 4 - self.in1[f]
            if n > 0:
                need += n * self.talk[row + RAW1[good]] // 10
                n = self.buy(f, t, RAW1[good], n, self.coin[f] - bill if self.coin[f] > bill else 0, self.bear(ask, raws, OF1[good], self.talk[row + RAW1[good]]))
                self.in1[f] += n
            n = full * OF2[good] * 5 // 4 - self.in2[f]
            if n > 0:
                need += n * self.talk[row + RAW2[good]] // 10
                n = self.buy(f, t, RAW2[good], n, self.coin[f] - bill // 2 if self.coin[f] > bill // 2 else 0, self.bear(ask, raws, OF2[good], self.talk[row + RAW2[good]]))
                self.in2[f] += n
        self.equip(f, t, worth, bill)
        self.protect(f, t, TILL, 1)
        if self.debt[f] > 0:
            self.repay(f, bill)
        elif self.coin[f] + self.saved[f] < need and worth > wage:
            self.borrow(f, t, need, 400)
        if self.kind[f] != k or self.shy[f] >= self.weeks:
            return
        self.share(f, need * (4 + care) // 4)
        have = self.coin[f] + self.saved[f]
        n = have + (self.stock[f] * ask + self.gear[f] * self.talk[row + TOOL]) // 20  # Coin that has become goods and gear is not lost
        self.shy[f] = self.shy[f] + 1 if have * 2 < wage or n * 2 < self.fund[f] or self.hands[f] == 0 else 0
        if self.shy[f] >= self.weeks:
            self.fail(f)
        elif i >= P0:
            self.save(f, t, TILL, bill)

    def bear(self, ask, raws, each, now):
        """What he can give for ten pieces of a raw good, if everything else costs what it costs."""
        n = (ask - raws + each * now) * 3 // (4 * each) if ask + each * now > raws else 0
        return n

    def make(self, f, k, t, good):
        """Hands, their skill, their gear, the ground and the sky. Without gear a hand makes two thirds, without raw goods nothing."""
        self.unsold = self.stock[f]
        n = ROT[good]
        if n > 0:
            n = (self.stock[f] * n + 999) // 1000
            self.stock[f] -= n
            self.lost[good] += n
        self.fresh = 0
        self.short = 0
        done = self.done[f]
        self.done[f] = 0
        armed = self.gear[f] * 80
        if armed > done:
            armed = done
        self.wear[f] += armed
        if self.wear[f] >= self.lasts * 70:
            self.wear[f] -= self.lasts * 70
            self.gear[f] -= 1
            self.used[TOOL] += 1
        n = (2 * done + armed) // 3
        if k <= MILL and self.sky[t] == ROUGH:  # In rain and snow half the work outdoors is lost
            n = n // 2
        n = n * self.yields(f, k, good, t, 0) + self.rest[f]
        made = n // 10000
        self.rest[f] = n % 10000
        if OF1[good] > 0:
            if self.in1[f] // OF1[good] < made:
                self.note(LACK, f, GOODNOTE + RAW1[good], (made - self.in1[f] // OF1[good]) * self.ask[f] // 10)
                made = self.in1[f] // OF1[good]
                self.rest[f] = 0
                self.short = 1
            if self.in2[f] < made * OF2[good]:
                self.note(LACK, f, GOODNOTE + RAW2[good], (made - self.in2[f] // OF2[good]) * self.ask[f] // 10)
                made = self.in2[f] // OF2[good]
                self.rest[f] = 0
                self.short = 1
            self.in1[f] -= made * OF1[good]
            self.in2[f] -= made * OF2[good]
            self.used[RAW1[good]] += made * OF1[good]
            self.used[RAW2[good]] += made * OF2[good]
        if k <= MINE:
            n = self.soil[f] - (done * WEAR[k] + self.dice(10000, f, 80)) // 10000
            if n < 0:
                n = 0
            if n < 200 and self.soil[f] >= 200:
                self.note(WORN, f, self.owner[f], made * self.ask[f] // 10)
            self.soil[f] = n
        self.stock[f] += made
        self.made[good] += made
        self.fresh = made
        self.brought[f] = made
        self.brings[f] += self.down(made * 16 - self.brings[f], 8)  # What it is wont to bring and how many work there, in sixteenths
        self.team[f] += self.down(self.hands[f] * 16 - self.team[f], 8)

    def equip(self, f, t, worth, bill):
        """One more set of gear, on credit if need be, if a third of a hand's work is worth more than what it wears off and its interest."""
        if self.gear[f] >= self.hands[f] or worth <= 0:
            return
        n = self.talk[t * GOODS + TOOL] // 10
        if worth // 3 < n // self.lasts + n // 50:
            return
        if self.coin[f] < n + bill:
            self.borrow(f, t, n + bill, 400)
        n = self.buy(f, t, TOOL, 1, self.coin[f] - bill // 2, (worth // 3) * 10 * self.lasts // 2)
        self.gear[f] += n

    def share(self, f, keep):
        """Half of what is not needed goes to the owner."""
        i = self.owner[f]
        n = 52 * self.paid[self.home[f]]
        if self.fund[f] > n:  # What he once put in stays in, but no more than a hand earns in a year. So old coin does not lie idle when times change
            self.fund[f] = n
        if keep < self.fund[f]:
            keep = self.fund[f]
        n = self.coin[f] + self.saved[f]
        n = (n - keep) // 2 if n > keep else 0
        if i < 0:
            return
        if self.debt[f] > 0:
            n = 0
        self.gain[f] = self.near(self.gain[f], n)
        if n > self.coin[f] and self.saved[f] > 0:
            self.withdraw(f, n)
        self.pay(f, i, n)
        if i >= P0:
            self.pays[i] += n // 4

    def scrap(self, f):
        """Raw goods that are no longer needed are lost."""
        g = self.good[f]
        self.lost[RAW1[g]] += self.in1[f]
        self.lost[RAW2[g]] += self.in2[f]
        self.in1[f] = 0
        self.in2[f] = 0

    def fail(self, f):
        """The place gives up. Its hands go, its debt is taken from the till, and the shelf is sold off."""
        i = self.owner[f]
        t = self.home[f]
        self.cash(f)
        self.offer(f, 0)
        self.shy[f] = self.weeks
        self.note(CLOSED, f, i, self.debt[f])
        x = self.boss.find(f, P0)
        while x >= 0:
            self.leave(x)
            x = self.boss.find(f, x + 1)
        if self.debt[f] > 0:
            k = self.lender[f]
            n = self.pay(f, k, self.debt[f])
            self.debt[f] -= n
            if k < P0:
                self.lent[k] -= n
            if self.debt[f] > 0:
                self.default(f)
        if self.kind[f] == KEEP or self.kind[f] == CART or self.kind[f] == BAND:
            self.close(f)

    def sleep(self, f, k, t, i, good):
        """What is left on the shelf is sold off. A workshop is then gone. Ground stays, and its owner may begin again, or sell it when he is
        in need."""
        if self.stock[f] > 0:
            self.ask[f] = self.ask[f] * 3 // 4
            if self.ask[f] < 2 or good == GUARD:
                self.lost[good] += self.stock[f]
                self.stock[f] = 0
            if self.stock[f] > 0:
                return
        if f >= FREE:
            self.close(f)
            return
        if i < 0:
            if self.coin[f] > 0:
                self.pay(f, t, self.coin[f])
            return
        self.pay(f, i, self.coin[f])
        wage = self.paid[t]
        n = self.margin(k, good, t, self.talk[t * GOODS + good], self.yields(f, k, good, t, 1))
        if self.soil[f] < 500 and n < wage + wage // 4:  # Worn. He pays for a search, or gives it up
            if self.coin[i] > 6 * wage:
                self.search(f, i, t, 4 * wage)
            elif self.soil[f] < 200:
                self.owner[f] = -1
            return
        here = 0  # Can he work there himself?
        if self.town[i] == t and i != STRANGER:
            here = 1
            if self.boss[i] >= 0:
                if self.owner[self.boss[i]] == i or self.pays[i] > n:
                    here = 0
        x = 2 * self.talk[t * GOODS + FOOD]
        if n > wage + wage // 4:
            if here > 0 or self.coin[i] + self.saved[i] > x + wage:
                if self.coin[i] < 3 * wage:
                    self.withdraw(i, 3 * wage)
                self.wake(f, i)
                self.pay(i, f, 3 * wage if self.coin[i] > 3 * wage + x else (self.coin[i] - x if self.coin[i] > x else 0))
                if here > 0:
                    if self.boss[i] >= 0:
                        self.leave(i)
                    self.hire(i, f)
                else:
                    self.offer(f, 1)
                return
        if self.hunger[i] > 0 or self.debt[i] > 0 or self.town[i] != t:
            self.auction(f, i)

    def close(self, f):
        """The place is empty. Whoever still works there is told. Its coin goes to the owner or the town, unsold goods are lost."""
        i = self.owner[f]
        t = self.home[f]
        self.cash(f)
        x = self.boss.find(f, P0)
        while x >= 0:
            self.leave(x)
            x = self.boss.find(f, x + 1)
        if self.debt[f] > 0:
            x = self.lender[f]
            if x < P0:
                self.lent[x] -= self.debt[f]
            self.debt[f] = 0
        if self.kind[f] == KEEP:  # First the savers, as far as the box reaches
            n = 100
            if self.owed[f] > self.coin[f]:
                n = self.coin[f] * 100 // self.owed[f]
            x = self.bank.find(f, 0)
            while x >= 0:
                j = self.pay(f, x, self.saved[x] // 100 * n + self.saved[x] % 100 * n // 100)
                if self.saved[x] > j:
                    self.keepsake(x, LOST, f, x, self.saved[x] - j)
                self.saved[x] = 0
                self.bank[x] = -1
                x = self.bank.find(f, x + 1)
            self.owed[f] = 0
        self.pay(f, i if i >= 0 else t, self.coin[f])
        if self.kind[f] < KEEP:
            self.scrap(f)
        if self.kind[f] == KEEP:  # What others still owe him they owe to the owner
            x = self.lender.find(f, 0)
            while x >= 0:
                if self.debt[x] > 0:
                    self.lender[x] = i
                    if i < 0 or i == x:  # Nobody is left who could ask for it
                        self.debt[x] = 0
                x = self.lender.find(f, x + 1)
        self.lost[self.good[f]] += self.stock[f]
        self.used[TOOL] += self.gear[f]
        self.stock[f] = 0
        self.gear[f] = 0
        self.offer(f, 0)
        if self.eta[f] == 0:  # A cart on the road stands in no market
            self.go(f)
        else:
            self.road(f, -1)
        if self.kind[f] == BAND:
            if self.gang[t] == f:
                self.gang[t] = -1
            if i >= 0:
                self.levy[i] = -1
        self.kind[f] = -1
        self.owner[f] = -1
        self.town[f] = -1

    # --- The road

    def way(self, t, who, have, good, ask):
        """Where would a day on the way bring most? With a load he thinks of every town and the far harbour. Without one he goes through the
        goods: what is for sale here he could carry to where it is said to be dearest, or to a town that he happens to hear of, and what is
        dear here he could fetch from where it is said to be cheapest. Prices elsewhere are days old, and danger is reckoned in."""
        self.way_day = 0
        self.way_to = -1
        self.way_good = 0
        self.way_empty = 0
        j = 0
        if have > 0:
            while j <= TOWNS:
                self.trip(t, j if j < TOWNS else OUT, good, have, ask, 0)
                j += 1
            return
        x = self.dice((TOWNS + 1) * (TOWNS + 1) * 100, who, 100)
        self.way_coin = self.coin[who]
        if who < P0:
            if self.owner[who] >= P0:
                self.way_coin += self.coin[self.owner[who]] // 2
        abroad = DAYS[t * WIDE + OUT]  # From some towns a road or a ship leads out of the land
        while j < CARRIED:
            f = self.first[t * GOODS + j]
            offer = 0
            if f >= 0:
                if self.stock[f] > 0:
                    offer = self.ask[f]
                elif self.after[f] >= 0:
                    offer = self.ask[self.after[f]] if self.stock[self.after[f]] > 0 else 0
            if offer > 0:
                self.trip(t, self.dearest[j], j, 0, offer, 0)
                self.trip(t, (x + j) % TOWNS, j, 0, offer, 0)
                if abroad > 0:
                    self.trip(t, OUT, j, 0, offer, 0)
            self.trip(t, self.cheapest[j], j, 0, 0, 1)
            if abroad > 0:
                self.trip(t, OUT, j, 0, 0, 1)
            j += 1

    def trip(self, t, u, g, have, offer, empty):
        """One idea: g from here to u at `offer`, or empty to u to fetch g."""
        days = DAYS[t * WIDE + u]
        if u == t or days == 0 or self.shutroad[t * WIDE + u] > 0:
            return
        n = LOAD[g]
        if have > 0:
            n = have
        elif u < TOWNS and empty == 0:  # A town takes no more than its people can carry home, and the carts that stand there already share it
            x = 3 * LEAST[g] * self.folk[u] // (1 + self.stalls[u] // 3)
            if n > x:
                n = x
        there = self.news[u * GOODS + g]
        if empty > 0:  # He can fetch what he has coin for
            if n * there // 10 > self.way_coin:
                n = self.way_coin * 10 // there
            v = self.talk[t * GOODS + g] * 7 // 8 - there * 9 // 8
            days = 3 * days + 3
        else:
            v = there * 7 // 8 - offer
            days = 2 * days + 3
        if v <= 0:
            return
        v = v * n // 10
        if self.light == 0:
            v -= (self.fear[t * 3 + ROAD] + self.fear[u * 3 + ROAD]) * self.bag // 40000
        v = v // days if v > 0 else 0
        if v > self.way_day:
            self.way_day = v
            self.way_to = u
            self.way_good = g
            self.way_empty = empty

    def road(self, f, n):
        """Carts on the way between two towns, for whoever walks that road, and what the last of them carried."""
        x = self.prior[f] * WIDE + self.town[f]
        self.going[x] += n
        if n > 0:
            self.freight[x] = self.good[f] if self.stock[f] > 0 else -1

    def arrive(self, f):
        t = self.town[f]
        self.surety[f] = -1
        if self.mine[f] == FOREIGN:
            self.moor(f)
            return
        if t == OUT:
            self.overseas(f)
            return
        self.road(f, -1)
        self.eta[f] = 0
        self.come(f, t)
        self.last[f] = self.stock[f]
        if self.mine[f] == 0:
            self.ask[f] = self.talk[t * GOODS + self.good[f]]
        if self.stock[f] > 0:
            self.note(CAME, f, t, self.stock[f] * self.ask[f] // 10)

    def overseas(self, f):
        """A harbour far away. It buys and sells everything at prices of its own, which give way under a large load. One voyage in twelve
        never comes back. Coin enters or leaves the land by itself only here and with the merchants of other lands."""
        i = self.owner[f]
        h = self.prior[f]  # The harbour from which he came
        if self.dice(12, f, 90) == 0:
            self.sea -= self.coin[f]
            self.coin[f] = 0
            self.lost[self.good[f]] += self.stock[f]
            self.stock[f] = 0
            self.note(FROST, f, i, self.gain[f])
            self.fail(f)
            return
        row = OUT * GOODS + self.good[f]
        n = self.stock[f]
        if n > 0:
            v = n * self.talk[row] // 10
            self.coin[f] += v
            self.sea += v
            self.used[self.good[f]] += n
            self.talk[row] -= self.talk[row] * n // (n + 16 * LOAD[self.good[f]])
            self.stock[f] = 0
        best = 0
        good = -1
        g = 0
        while g < CARRIED:
            here = self.talk[OUT * GOODS + g]
            n = self.coin[f] * 10 // here
            if n > LOAD[g]:
                n = LOAD[g]
            there = self.news[h * GOODS + g] * 7 // 8
            if there > here:
                v = (there - here) * n // 10
                if v > best:
                    best = v
                    good = g
            g += 1
        if good >= 0 and best > self.paid[h]:
            n = self.coin[f] * 10 // self.talk[OUT * GOODS + good]
            if n > LOAD[good]:
                n = LOAD[good]
            v = (n * self.talk[OUT * GOODS + good] + 9) // 10
            if v > self.coin[f]:
                v = self.coin[f]
            self.coin[f] -= v
            self.sea -= v
            self.made[good] += n
            self.stock[f] = n
            self.good[f] = good
            self.talk[OUT * GOODS + good] += self.talk[OUT * GOODS + good] * n // (16 * LOAD[good])
        self.road(f, -1)
        self.prior[f] = OUT
        self.town[f] = h
        self.eta[f] = self.days + DAYS[h * WIDE + OUT]
        self.road(f, 1)

    # --- Merchants of other lands. Nobody here owns their ships. They come if it pays, and what they earn they take home

    def hail(self, t):
        """What does a voyage to t bring somebody at the far harbour? He knows the prices late and only roughly. What he sells makes them give way,
        what he fetches makes them rise. He takes everything that pays its freight, and all together has to feed the crew on the way there and
        back, in the coin of his own land. As many ships sail together as that would feed. Nobody follows with the same goods while they are out."""
        row = t * GOODS
        out = 0
        f = self.mine.find(FOREIGN, FREE)
        while f >= 0:
            if self.home[f] == t:
                if out // POW[self.good[f]] % 2 == 0:
                    out += POW[self.good[f]]
            f = self.mine.find(FOREIGN, f + 1)
        cost = self.crew * self.paid[OUT] * (2 * DAYS[t * WIDE + OUT] + 6) // 7
        gain = 0
        load = 0
        g = 0
        while g < CARRIED:
            if out // POW[g] % 2 == 0:
                here = self.news[row + g] * (90 + self.dice(21, t, 210 + g)) // 100
                there = self.talk[OUT * GOODS + g]
                n = self.hold * LOAD[g]
                fee = cost * 10 // (CARRIED * n)
                x = (self.flow[row + g] + self.unmet[row + g]) // 4 + 1  # What four weeks want
                v = here * 2 // 3 if n > x else here * (100 * x // (x + n // 2)) // 100
                if v > there + fee:
                    gain += (v - there) * (n if n < x else x) // 10
                    load += POW[g]
                elif here < there - fee and self.shelf[row + g] > 0:
                    x = self.shelf[row + g]
                    if n > x:
                        n = x
                    here += here * n // (2 * x)
                    if there > here:
                        gain += (there - here) * n // 10
            g += 1
        if gain < cost:
            return
        fleet = gain // cost
        if fleet > HARBOUR:
            fleet = HARBOUR
        g = 0
        while g < CARRIED:
            if load // POW[g] % 2 == 1:
                n = fleet * self.hold * LOAD[g]
                x = (self.flow[row + g] + self.unmet[row + g]) // 4 + 1
                self.send(t, g, n if n < x else x)
            g += 1
        if load == 0:
            self.send(t, FOOD, 0)

    def send(self, t, g, n):
        """n pieces of g are on their way to t, or an empty hold."""
        if self.kind.find(-1, FREE) >= PLACES - 16:  # The last places are for the people of the land
            return
        f = self.found(CART, t, -1, 0)
        if f < 0:
            return
        self.go(f)
        self.mine[f] = FOREIGN
        self.good[f] = g
        self.stock[f] = n
        self.made[g] += n
        self.prior[f] = OUT
        self.eta[f] = self.days + DAYS[t * WIDE + OUT]
        self.road(f, 1)

    def moor(self, f):
        """They have come, if the sea has let them. Their crews keep watch."""
        t = self.town[f]
        self.road(f, -1)
        self.eta[f] = 0
        self.come(f, t)
        if self.dice(12, f, 90) == 0:
            self.lost[self.good[f]] += self.stock[f]
            self.stock[f] = 0
            self.mine[f] = 0
            self.close(f)
            return
        self.until[f] = self.days + 365
        self.last[f] = self.stock[f]
        self.ask[f] = self.talk[t * GOODS + self.good[f]]
        if self.stock[f] > 0:
            self.note(CAME, f, t, self.stock[f] // 10 * self.ask[f])
        else:
            self.sail(f)

    def trade(self, f):
        """They cry their wares and ask less if little is sold. When home pays as much, they sail."""
        t = self.town[f]
        left = self.stock[f]
        n = self.last[f]
        self.last[f] = left
        if left * 4 > n * 3:
            self.ask[f] -= self.ask[f] // 8 + 1
            n = t * GOODS + self.good[f]
            if self.ask[f] < self.talk[n]:  # What lies about unsold is known too
                self.talk[n] = self.step(self.talk[n], self.ask[f])
        if left > 0 and self.ask[f] > self.talk[OUT * GOODS + self.good[f]]:
            self.go(f)
            self.come(f, t)
        else:
            self.sail(f)

    def sail(self, f):
        """Before they go they fill their holds with whatever is cheap here, with coin from home if need be. What coin is left goes with them."""
        t = self.town[f]
        self.used[self.good[f]] += self.stock[f]
        self.stock[f] = 0
        cost = self.crew * self.paid[OUT] * (2 * DAYS[t * WIDE + OUT] + 6) // 7
        g = 0
        while g < CARRIED:
            n = self.hold * LOAD[g]
            top = self.talk[OUT * GOODS + g] - cost * 10 // (CARRIED * n)
            q = -1
            if top > self.talk[t * GOODS + g]:
                q = self.first[t * GOODS + g]
                v = n * top // 10 + 1 - self.coin[f]
                if v > 0:
                    self.coin[f] += v
                    self.sea += v
            while q >= 0 and n > 0:
                if self.kind[q] != CART and self.stock[q] > 0:
                    v = self.deal(f, t, t * GOODS + g, q, n, self.coin[f], top)
                    self.used[g] += v
                    n -= v
                q = self.after[q]
            g += 1
        self.sea -= self.coin[f]
        self.coin[f] = 0
        self.mine[f] = 0
        self.close(f)

    def tend(self, f, days):
        """A stall that the visitor has left. What it takes in goes to him. If things do not sell it lowers its price like any carter, unless he
        insists on his own, and after two weeks he gets his goods back."""
        left = self.stock[f]
        self.pay(f, STRANGER, self.coin[f])
        if self.mine[f] == 1 and left * 4 > self.last[f] * 3:
            self.ask[f] -= self.ask[f] // 10 + 1
            if self.ask[f] < 2:
                self.ask[f] = 2
        self.last[f] = left
        self.shy[f] += days
        if left == 0 or self.shy[f] >= 15:
            self.kept[self.good[f]] += left
            self.taken[self.good[f]] += left
            self.stock[f] = 0
            self.close(f)

    def travel(self, f):
        t = self.town[f]
        i = self.owner[f]
        left = self.stock[f]
        if self.mine[f] == FOREIGN:
            self.trade(f)
            return
        if self.mine[f] > 0:
            self.tend(f, 3)
            return
        if left > 0:
            self.go(f)  # He cries his wares
            self.come(f, t)
            n = self.last[f]
            self.last[f] = left
            if left * 4 <= n * 3:
                self.shy[f] = 0
                return
            self.ask[f] -= self.ask[f] // 8 + 1
            if self.ask[f] < 2:
                self.ask[f] = 2
        elif i < 0 or self.coin[f] < 5 and self.debt[f] == 0:  # Nothing left to begin with
            self.close(f)
            return
        if self.hands[f] == 0:
            self.offer(f, 1)
            if self.dice(6, f, 42) == 0:
                self.fail(f)
            return
        self.offer(f, 0)
        wage = self.paid[t]
        if wage > self.coin[f] // 4:
            wage = self.coin[f] // 4
        self.wage[f] = wage
        if left == 0 and self.debt[f] > 0 and (f + self.days) % 7 < 3:
            self.repay(f, wage)
            if self.kind[f] != CART:
                return
        n = self.shy[f]
        self.way(t, f, left, self.good[f], self.ask[f])
        u = self.way_to
        self.shy[f] = 0
        if u < 0 or self.way_day * 14 < self.paid[t]:
            self.shy[f] = n + 1
            if n > 2 * self.weeks and left == 0:  # Nothing has been worth a journey for weeks
                self.fail(f)
                return
            if n >= self.weeks // 2 and left > 0:  # What nobody wants for two weeks he leaves behind, and is free for something better
                self.lost[self.good[f]] += left
                self.stock[f] = 0
                self.last[f] = 0
            if left == 0 and self.dice(4, f, 40) == 0:
                u = self.dice(TOWNS, f, 41)
                if u != t and self.shutroad[t * WIDE + u] == 0:
                    self.drive(f, t, u)
            if left == 0:
                self.share(f, 8 * wage)
            return
        if left == 0 and self.way_empty == 0:
            g = self.way_good
            n = LOAD[g]
            if u < TOWNS and n > 3 * LEAST[g] * self.folk[u]:
                n = 3 * LEAST[g] * self.folk[u]
            v = n * self.talk[t * GOODS + g] // 10
            if self.coin[f] < v:
                self.borrow(f, t, v, 300)
            self.turn(f, g)
            top = self.news[u * GOODS + g] * 7 // 8
            v = self.coin[f] - wage
            q = self.first[t * GOODS + g]
            while q >= 0 and self.stock[f] < n:  # From one after the other, as long as it is worth the way
                if self.kind[q] != CART and self.stock[q] > 0:
                    j = self.deal(f, t, t * GOODS + g, q, n - self.stock[f], v, top)
                    self.stock[f] += j
                    v -= self.spent
                q = self.after[q]
            self.last[f] = self.stock[f]
            self.ask[f] = self.talk[t * GOODS + g]
            if self.stock[f] * 3 < n and v > 10 or self.stock[f] == 0:
                return
        if self.way_empty > 0 and i >= P0:  # What he wants to fetch has to be paid for there. His master gives him up to half of his purse
            g = self.way_good
            n = LOAD[g] * self.news[u * GOODS + g] // 8 - self.coin[f]
            if n > self.coin[i] // 2:
                n = self.coin[i] // 2
            self.pay(i, f, n)
            self.drive(f, t, u)
            return
        self.drive(f, t, u)
        if left == 0:
            self.share(f, 8 * wage)

    def drive(self, f, t, u):
        """He may take guards along, or pay a strongroom to make good what he loses."""
        days = DAYS[t * WIDE + u]
        if self.sight(f) > 100:
            self.protect(f, t, ROAD, 1 + days // 7)
            self.insure(f, t, days)
        self.go(f)
        self.prior[f] = t
        self.town[f] = u
        self.eta[f] = self.days + days + (1 if self.sky[t] == ROUGH else 0)
        self.road(f, 1)
        self.bait[t * 3 + ROAD] += 1
        self.passer[t] = f
        if u < TOWNS:
            self.bait[u * 3 + ROAD] += 1
            self.passer[u] = f

    def insure(self, f, t, days):
        v = self.sight(f)
        n = self.loss(t, ROAD, v, self.eyes(f, t)) * (days + 6) // 7
        k = self.first[t * GOODS + KEEPING]
        if k < 0 or n < 100:
            return
        price = n * (5 + self.care(self.owner[f]) // 4) // 400 + 1
        if self.coin[k] < 3 * v or price * 400 > n * (3 + self.care(self.owner[f])):
            return
        self.pay(f, k, price)
        self.surety[f] = k

    # --- Robbing is a trade like others

    def camp(self, f):
        """Each robber strikes some times a week. What a band takes it sells like everybody else. A band in the pay of a lord does the same in the
        enemy's land."""
        t = self.home[f]
        n = self.hands[f]
        self.done[f] = 0
        if n == 0:
            if self.stock[f] == 0 or self.dice(4, f, 60) == 0:
                self.close(f)
            return
        j = 0
        while j < n * self.strikes and self.hands[f] > 0:
            self.strike(f, t, j)
            j += 1
        if self.stock[f] > 0:
            self.ask[f] -= self.ask[f] // 10 + 1
            if self.ask[f] < 2:
                self.ask[f] = 2
        if self.owner[f] >= 0:
            self.share(f, 4 * n * self.wage[f])

    def prey(self, f, t, x):
        """What he may expect to get at x, before he is seen."""
        if x < 0 or x == f:
            return 0
        if x >= P0:
            if self.boss[x] == f:
                return 0
        elif self.kind[x] == BAND:
            return 0
        n = self.sight(x)
        if n > self.bag:
            n = self.bag
        if f < 0 or x < P0:
            return n // POW[self.eyes(x, t) + 1]
        i = self.boss.find(f, P0)
        return n // POW[self.eyes(x, t) + 1] * (100 - 2 * self.like(i, x)) // 100

    def strike(self, f, t, j):
        """He looks at the strongroom, a shop, the last cart on the road and two homes, and goes where most can be had. From a master he first asks for
        coin not to do it."""
        who = f + j * 131
        best = 9
        x = -1
        n = 0
        while n < 5:
            if n == 0:  # Everybody knows where the strongroom is
                q = self.first[t * GOODS + KEEPING]
            elif n == 1:
                q = self.first[t * GOODS + self.dice(CARRIED, who, 61)]
            elif n == 2:
                q = self.passer[t]
                if q >= 0:
                    if self.kind[q] != CART or self.eta[q] == 0:
                        q = -1
            else:
                q = self.somebody(t, who, 60 + n)
            v = self.prey(f, t, q)
            if v > best:
                best = v
                x = q
            n += 1
        if x < 0:
            return
        place = HOME
        if x < P0:
            place = ROAD if self.kind[x] == CART else TILL
        e = self.eyes(x, t)
        v = self.sight(x)
        if v > self.bag:
            v = self.bag
        if place == TILL:
            n = best * 3 // 4
            if n * 6 * POW[e + 1] <= v * self.care(self.owner[x]) and self.until[x] < self.days:
                n = self.pay(x, f, n)
                self.harm[t] += n
                self.note(TRIBUTE, x, f, n)
                self.blame(t, self.boss.find(f, P0), -1)
                return
        self.tries[t * 3 + place] += 1
        q = self.boss.find(f, P0)
        if self.dice(2 * POW[e], who, 70) == 0:
            n = self.coin[x] - self.hide * (1 if place == HOME else self.hands[x])
            if n < 0:
                n = 0
            if n > self.bag:
                n = self.bag
            n = self.pay(x, f, n)
            g = self.good[x] if place == ROAD else 0
            v = n
            if place == ROAD and self.stock[f] == 0 and self.stock[x] > 0 and n < self.bag:
                v = (self.bag - n) * 10 // (self.talk[t * GOODS + g] + 1)
                if v > self.stock[x]:
                    v = self.stock[x]
                if v > 0:
                    self.turn(f, g)
                    self.stock[f] = v
                    self.stock[x] -= v
                    self.ask[f] = self.talk[t * GOODS + g] * 3 // 4
                    if self.ask[f] < 2:
                        self.ask[f] = 2
                v = n + v * self.talk[t * GOODS + g] // 10
            self.harm[t] += v
            self.note(ROBBED, x, f, v)
            self.blame(t, q, -1)
            if self.owner[f] >= 0:
                self.think_of(t * MARKS + SIDE0 + LORD[self.owner[f]], -2)
            if x < P0:
                k = self.surety[x]
                if k >= 0:
                    if self.kind[k] == KEEP:
                        self.pay(k, x, v)
        elif self.dice(e + 9, who, 71) < e:
            n = self.pay(q, x, self.coin[q] // 2)
            self.note(SEIZED, q, x, n)
            self.leave(q)
            self.shame[q] = self.days + 180
            self.away[q] = self.days + 21

    # --- A town, once a week

    def council(self, t):
        self.heavens(t)
        row = t * GOODS
        # What people remember of danger
        self.fright(t, HOME)
        self.fright(t, TILL)
        self.fright(t, ROAD)
        if DAYS[t * WIDE + OUT] > 0 and self.hold > 0:
            self.hail(t)
        # What travellers tell. Prices elsewhere are known as they were up to two weeks ago
        u = self.town[P0 + self.dice(FOLKS, t, 50)]
        g = 0
        while g < CARRIED:  # And where a thing is said to be dearest or cheapest
            n = self.news[row + g]
            if self.dearest[g] == t or n > self.news[self.dearest[g] * GOODS + g]:
                self.dearest[g] = t
            if self.cheapest[g] == t or n < self.news[self.cheapest[g] * GOODS + g]:
                self.cheapest[g] = t
            g += 1
        g = 0
        while g < GOODS:
            n = self.talk[row + g]
            f = self.first[row + g]
            x = 0
            if f >= 0:
                x = self.stock[f]
            if x == 0:  # Not for sale here. So people go by what others tell, give or take an eighth for the way
                x = self.news[u * GOODS + g]
                if g == GUARD:
                    x = 10 * self.paid[t] * 143 // RATE[GUARD]
                elif x * 7 // 8 > n:
                    x = x * 7 // 8
                elif x * 9 // 8 < n:
                    x = x * 9 // 8
                else:
                    x = n
                if g < CARRIED:
                    x = self.use(t, g, x)
                self.talk[row + g] = self.step(n, x if x > 2 else 2)
            if (self.days // 7 + t) % 2 == 0:
                self.news[row + g] = n
            self.wont[row + g] += self.down(n * 16 - self.wont[row + g], 16)  # What people are wont to pay, in sixteenths of a coin
            self.unmet[row + g] += self.down(self.asked[row + g] * 16 - self.unmet[row + g], 4)  # What is asked for in vain in a week
            self.flow[row + g] += self.down(self.passed[row + g] * 16 - self.flow[row + g], 4)  # And what is sold
            self.asked[row + g] = 0
            self.passed[row + g] = 0
            g += 1
        if self.idle[t] == self.folk[t]:
            self.paid[t] = self.near(self.paid[t], self.paid[u])
        # What the town thinks of others. It fades, and travellers bring what other towns think
        g = 0
        while g < MARKS:
            self.regard[t * MARKS + g] = self.down(self.regard[t * MARKS + g] * 12 + self.regard[u * MARKS + g] * 2, 16)
            g += 1
        # What lay on the shelves, what was in the purses, and what was taken from them or given in the last two months
        g = 0
        while g < CARRIED:
            x = self.shelves(row + g)
            self.shelf[row + g] += self.down(x - self.shelf[row + g], 8)
            g += 1
        x = 0
        n = self.town.find(t, P0)
        while n >= 0:
            x += self.coin[n]
            n = self.town.find(t, n + 1)
        self.purse[t] = x
        self.wealth[t] += self.down(x - self.wealth[t], 8)
        self.drain[t] += self.harm[t] - self.down(self.drain[t], 8)
        # Patrols, as long as they cost less than half of what was taken lately
        self.ills[t] = self.near(self.ills[t], self.harm[t])
        self.harm[t] = 0
        n = self.ills[t] * 10 // 4
        if n > 20:
            if self.buy(t, t, GUARD, 2, self.coin[t] // 2, n) > 0:
                self.patrol[t] = self.days + 7
                self.used[GUARD] += 1
        # What the hall does not need, and what lies in the poor box beyond the need of the poor, goes to people for mending roads and roofs.
        # Where the other side is hated the hall keeps more and thinks of war
        n = self.coin[t] - 200
        if self.war > 0 and self.regard[t * MARKS + SIDE0 + 1 - LORD[t]] < -self.hate:
            self.quarrel(t)
            n = self.coin[t] - 40 * self.paid[t]
        if n > 1 and self.folk[t] > 0:
            self.pay(t, self.somebody(t, t, 54), n // 2)
        n = self.pot[t] - 100
        if n > 0 and self.folk[t] > 0:
            self.pot[t] -= n // 2
            q = self.somebody(t, t, 55)
            self.coin[q] += n // 2
        self.pious[t] = 0
        if t == 1:
            g = 0
            while g < CARRIED:  # The far harbour goes back to its own prices
                x = OUT * GOODS + g
                self.talk[x] = self.near(self.talk[x], ABROAD[g])
                self.news[x] = self.talk[x]
                g += 1

    def use(self, t, g, told):
        """What a thing is worth that is not for sale: what others tell, or what could be made of it."""
        k = SMITHY
        good = -1
        if g == ORE:
            good = TOOL
        elif g == FOOD:
            good = ALE
        if good < 0:
            return told
        n = self.talk[t * GOODS + good] - (self.paid[t] * 1430 // RATE[good] + self.raws(good, t)) + OF1[good] * self.talk[t * GOODS + g]
        if n > 0:
            n = n * 3 // (4 * OF1[good])
            if n > told * 2:
                return told * 2
            if n > told:
                return n
        return told

    def fright(self, t, place):
        """Attempts in ten thousand weeks on somebody who has something in sight. It rises at once with what happens and is forgotten in
        about two months."""
        x = t * 3 + place
        n = self.tries[x] * 10000 // (self.bait[x] if self.bait[x] > 0 else 1)
        self.bait[x] = 0
        if n > 99999:
            n = 99999
        self.fear[x] += self.down(n - self.fear[x], 8)
        self.tries[x] = 0

    def heavens(self, t):
        """The sky of the coming week, warmth, crops, and how much wood a hearth wants. Two slow numbers for the whole land, wet and warm,
        wander by chance, for half a year and more. So there are good and bad years."""
        if t == 0:
            self.wet = self.wet - self.down(self.wet, 20) + self.dice(31, 0, 200) - 15
            self.warm = self.warm - self.down(self.warm, 20) + self.dice(31, 0, 201) - 15
        n = ROUGHS[t] * (100 + self.wet) // 100 if self.wet > -100 else 0
        self.sky[t] = ROUGH if self.dice(100, t, 202) < n else 0
        x = SUN[(self.days + 229) % 365 * 12 // 365]
        x = x * self.season // 100 + 44 * (100 - self.season) // 100 + MILD[t] + self.warm if x >= 0 else 44 * (100 - self.season) // 100 - (0 - x) * self.season // 100 + MILD[t] + self.warm
        if self.sky[t] == ROUGH:
            x -= 30
        n = 0
        if x > -40:
            n = (x + 40) * 100 // 150
        if n > 100:
            n = 100
        if self.wet > 20 or self.wet < -20:  # Drowned or dry
            n = n * (120 - abs(self.wet)) // 100 if abs(self.wet) < 120 else 0
        self.crop[t] += self.down(n - self.crop[t], 5)
        n = (190 - x) // 75 if x < 190 else 0
        if n > 3:
            n = 3
        self.cold[t] = n

    def quarrel(self, t):
        """A hall that can pay five men for a month may send them to live in the enemy's land, if there is something to take. They are a band
        like any other, only with a lord."""
        wage = self.paid[t] * 5 // 4
        if self.coin[t] < 20 * wage or self.levy[t] >= 0:
            return
        u = self.dice(TOWNS, t, 57)
        q = self.first[u * GOODS + self.dice(CARRIED, t, 58)]
        if LORD[u] == LORD[t] or q < 0:
            return
        if self.prey(-1, u, q) * self.strikes < wage:
            return
        f = self.found(BAND, u, t, 0)
        if f < 0:
            return
        self.pay(t, f, 40 * wage)
        self.wage[f] = wage
        self.note(FOUNDED, t, f, self.coin[f])
        self.levy[t] = f
        q = self.boss.find(-1, P0)
        n = 0
        while q >= 0 and q < LAST and n < 5:
            if self.town[q] == t and self.away[q] <= self.days and self.side[q] == SIDE0 + LORD[t]:
                if self.pays[q] < wage:
                    self.move(q, t, u)
                    self.hire(q, f)
                    n += 1
            q = self.boss.find(-1, q + 1)

    def newcomer(self, i, t, coin):
        """A later version of the land may have more homes. Their numbers have been empty until now. They come from abroad with a little coin and
        are like somebody who already lives there."""
        if self.town[i] >= 0:
            return
        q = self.somebody(t, i, 120)
        if q >= 0:
            self.race[i] = self.race[q]
            self.faith[i] = self.faith[q]
            self.side[i] = self.side[q]
        self.town[i] = t
        self.native[i] = t
        self.seen[i] = self.days
        self.coat[i] = self.days + 180
        self.pays[i] = self.paid[t]
        self.food[i] = 10
        self.made[FOOD] += 10
        self.coin[i] = coin
        self.sea += coin
        self.craft[i] = -1
        self.folk[t] += 1
        self.idle[t] += 1

    # --- What the street needs to know. Packages, shop prices and speech ask these numbers, never the books

    def signs(self):
        """Every evening, for each town: 0 homes that are hungry, 1 in rags, 2 without a master, 3 robbers, 4 guards, 5 who sits at the inn tonight,
        6 who went to the temple this week, 7 to 9 who works in fields, woods and mines, 10 to 12 bread, ale and iron in percent of the stock
        game's prices, 13 fear at home, 14 rain or snow, 15 strongrooms, 16 homes that somebody lives in, 17 carts on its market,
        18 fear on the road, 19 homes that are hungry and cannot pay for bread: those beg."""
        t = 0
        while t < TOWNS:
            i = t * SIGNS
            self.sign[i + 2] = self.idle[t]
            self.sign[i + 3] = self.crowd[t * KINDS + BAND]
            self.sign[i + 4] = self.crowd[t * KINDS + WATCH]
            self.sign[i + 5] = self.inn[t * 7 + self.days % 7]
            self.sign[i + 6] = self.pious[t]
            self.sign[i + 7] = self.crowd[t * KINDS + FARM]
            self.sign[i + 8] = self.crowd[t * KINDS + MILL]
            self.sign[i + 9] = self.crowd[t * KINDS + MINE]
            self.sign[i + 10] = self.talk[t * GOODS + FOOD] * 100 // START[FOOD]
            self.sign[i + 11] = self.talk[t * GOODS + ALE] * 100 // START[ALE]
            self.sign[i + 12] = self.talk[t * GOODS + TOOL] * 100 // START[TOOL]
            self.sign[i + 13] = self.fear[t * 3 + HOME] // 100
            self.sign[i + 14] = self.sky[t]
            self.sign[i + 16] = self.folk[t]
            self.sign[i + 17] = self.stalls[t]
            self.sign[i + 18] = self.fear[t * 3 + ROAD] // 100
            n = 0
            x = self.first[t * GOODS + KEEPING]
            while x >= 0:
                n += 1
                x = self.after[x]
            self.sign[i + 15] = n
            t += 1

    # --- What somebody can find out who asks why. He follows goods and coin that really moved, and names nobody for a trifle

    def reason(self, t, g, dear):
        """Why is a thing dear (or cheap) here? There is less (or more) of it than there used to be, or there is more (or less) coin in the purses.
        Or what it is made of has become dearer (or cheaper). Returns the holder who has the largest share in it, or -1. told says which: 1 a maker,
        2 somebody who bought or brought a load, 3 whoever took or gave coin, 9 the raw goods, 0 nothing explains it."""
        row = t * GOODS + g
        self.told = 0
        lack = self.shelf[row] - self.shelves(row)
        want = self.purse[t] - self.wealth[t]
        if dear == 0:
            lack = 0 - lack
            want = 0 - want
        goods = lack * 100 // (self.shelf[row] + 1) if lack > 0 else 0
        coin = want * 100 // (self.wealth[t] + 1) if want > 0 else 0
        x = -1
        raw = 0
        if OF1[g] > 0:
            raw = self.raws(g, t) - (OF1[g] * self.wont[t * GOODS + RAW1[g]] + OF2[g] * self.wont[t * GOODS + RAW2[g]]) // 16
            if dear == 0:
                raw = 0 - raw
            raw = raw * 100 // (self.talk[row] + 1) if raw > 0 else 0
        if raw >= 10 and raw >= goods and raw >= coin:
            self.told = 9
        elif goods >= coin and goods >= 20:
            most = lack * 16 // 8
            f = self.first[row]
            while f >= 0:
                n = self.brings[f] - self.brought[f] * 16
                if dear == 0:
                    n = 0 - n
                if self.kind[f] < CART and n * 4 > most:  # A month of it
                    most = n * 4
                    x = f
                    self.told = 1
                if self.days - self.when[f] < 45 and self.whom[f] // BOTH == f:  # It happened to this place
                    n = self.much[f] * 160 // (self.talk[row] + 1)
                    if dear > 0 and self.what[f] != EMPTY or dear == 0 and self.what[f] != CAME:
                        n = 0
                    if n > most:
                        most = n
                        x = f
                        self.told = 2
                f = self.after[f]
        elif coin >= 8:
            n = self.drain[t]
            if dear > 0:
                n = 0 - n
            if n * 2 >= want:  # Enough was taken or given to explain it. By whom the hardest hit remembers best
                self.told = 3
                most = 0
                f = self.town.find(t, P0)
                while f >= 0:
                    if self.days - self.when[f] < 60 and self.much[f] > most:
                        if self.what[f] == DEED or self.what[f] == ROBBED:
                            most = self.much[f]
                            x = f
                    f = self.town.find(t, f + 1)
                if x >= 0:  # But one among many who took is not the cause
                    most = 0
                    f = self.town.find(t, P0)
                    while f >= 0:
                        if self.days - self.when[f] < 60 and self.whom[f] % BOTH == self.whom[x] % BOTH:
                            most += self.much[f]
                        f = self.town.find(t, f + 1)
                    if most * 2 < n:
                        x = -1
        return x

    def cause(self, x):
        """And why does this place bring less than it used to? Returns the next holder: who left it without its raw goods, who emptied its till so that
        its people went away, or -1. told: 4 raw goods, 5 its till, 6 hands went and nobody is to blame, 7 the sky, 8 the ground, 0 nothing."""
        self.told = 0
        if x < GROUND0 or x >= PLACES:
            return -1
        k = self.kind[x]
        if k < 0 or k >= KEEP:
            return -1
        g = self.good[x]
        if OF1[g] > 0:
            if self.in1[x] < OF1[g] * (1 + self.brings[x] // 32):
                self.told = 4
                return self.reason(self.home[x], RAW1[g], 1)
        if self.hands[x] * 16 < self.team[x] - 8:
            self.told = 6
            n = self.what[x]
            if self.days - self.when[x] < 60 and self.owing[x] >= self.when[x] and self.whom[x] >= 0 and self.much[x] * 32 >= self.team[x] * self.wage[x]:  # Half a payday was gone, and the hands felt it
                if n == DEED or n == ROBBED or n == STOLE or n == TRIBUTE:
                    self.told = 5
                    return self.whom[x] % BOTH - 1
            return -1
        if k == FARM and self.crop[self.home[x]] < 25:
            self.told = 7
        elif k <= MINE and self.soil[x] < 300:
            self.told = 8
        return -1

    # --- The visitor's hands. Whatever he does goes through these and through what everybody uses (buy, withdraw, save, found, drive, tend), never
    # past the books. His coin lies with holder STRANGER while he deals. What his own hands decide in the game, whether a lock opens and who
    # sees him, is not decided here

    def loot(self, x, n):
        """A theft: one sack of coin, as large as a robber's, as frightening, and blamed on all who are like him in the same way."""
        t = self.home[x] if x < P0 else self.town[x]
        place = HOME
        if x < P0:
            place = ROAD if self.kind[x] == CART else TILL
        if n > self.bag:
            n = self.bag
        n = self.pay(x, STRANGER, n)
        if n > 0:
            self.tries[t * 3 + place] += 1
            self.harm[t] += n
            self.note(DEED, x, STRANGER, n)
            self.blame(t, STRANGER, -1)
        return n

    def lift(self, f, n):
        """He carries goods off a shelf, for as much as a sack of coin is worth."""
        t = self.town[f]
        if n > self.stock[f]:
            n = self.stock[f]
        if n * self.ask[f] // 10 > self.bag:
            n = self.bag * 10 // self.ask[f]
        if n <= 0:
            return 0
        self.stock[f] -= n
        self.taken[self.good[f]] += n
        self.tries[t * 3 + (ROAD if self.kind[f] == CART else TILL)] += 1
        self.harm[t] += n * self.ask[f] // 10
        self.note(DEED, f, STRANGER, n * self.ask[f] // 10)
        self.blame(t, STRANGER, -1)
        return n

    def gift(self, x, n):
        n = self.pay(STRANGER, x, n)
        if n > 0:
            self.keepsake(x, DEED, x, STRANGER, n)
            t = self.home[x] if x < P0 else self.town[x]
            self.drain[t] -= n
        return n

    def shop(self, f, n):
        """He buys from one seller at what that one asks. Returns the pieces."""
        t = self.town[f]
        n = self.deal(STRANGER, t, t * GOODS + self.good[f], f, n, self.coin[STRANGER], 1000000)
        self.taken[self.good[f]] += n
        return n

    def sell(self, t, u, g, n, price):
        """He offers goods in town u, at his price or at what people talk of. He has one stall in a town: other goods that still lie there go back
        to him first. If the goods are in t they go to u by cart, past the same robbers. Returns how many were taken in."""
        if n <= 0 or DAYS[t * WIDE + u] == 0 and t != u or self.shutroad[t * WIDE + u] > 0:
            return 0
        f = FREE
        q = -1
        while f < PLACES and t == u:
            if self.kind[f] == CART and self.owner[f] == STRANGER:
                if self.town[f] == u and self.eta[f] == 0:
                    if self.good[f] == g and q < 0:
                        q = f
                    else:
                        self.tend(f, 15)
            f += 1
        f = q
        if f < 0:
            f = self.found(CART, t, STRANGER, 0)
            if f < 0:
                return 0
            self.turn(f, g)
        self.stock[f] += n
        self.taken[g] -= n
        self.last[f] = self.stock[f]
        self.shy[f] = 0
        self.mine[f] = 2 if price > 0 else 1
        self.ask[f] = price if price > 0 else self.talk[u * GOODS + g]
        if u != t:
            self.drive(f, t, u)
        return n

    def deposit(self, k, n):
        """He gives coin to a strongroom, one at a time like everybody."""
        if self.kind[k] != KEEP or self.saved[STRANGER] > 0 and self.bank[STRANGER] != k:
            return 0
        n = self.pay(STRANGER, k, n)
        self.saved[STRANGER] += n
        self.owed[k] += n
        if n > 0:
            self.bank[STRANGER] = k
        return n

    def lend(self, x, n, rate):
        """He lends to a place or to somebody who owes nobody yet, for so many parts of ten thousand a week. The books collect it like any debt."""
        if self.debt[x] > 0:
            return 0
        n = self.pay(STRANGER, x, n)
        if n > 0:
            self.debt[x] = n
            self.lender[x] = STRANGER
            self.cost_[x] = rate if rate < 400 else 400
            self.missed[x] = 0
            self.note(LENT, STRANGER, x, n)
        return n

    def settle(self, k, t, n):
        """He founds a place of work with n coins, or takes ground that nobody owns. It hires like any other. Returns its number."""
        f = -1
        if k <= MINE:
            f = self.fertile(k, t)
            if f >= 0:
                self.wake(f, STRANGER)
        else:
            f = self.found(k, t, STRANGER, 0)
        if f < 0:
            return -1
        self.fund[f] = self.pay(STRANGER, f, n)
        self.offer(f, 1)
        self.note(FOUNDED, STRANGER, f, n)
        return f

    def acquire(self, f, n):
        """He offers an owner n coins for his place. He gives it for half as much again as it is worth to him, in need for the plain worth."""
        i = self.owner[f]
        if i < P0 or i == STRANGER or self.coin[STRANGER] < n:
            return 0
        x = self.value(f)
        if self.hunger[i] == 0 and self.debt[i] == 0:
            x = x * 3 // 2
        if n < x:
            return 0
        self.pay(STRANGER, i, n)
        self.owner[f] = STRANGER
        self.note(SOLD, f, STRANGER, n)
        return n

    def watch(self, x, t, days):
        """He stands guard himself: at a door, or on the roads of a town."""
        n = self.days + days
        if x >= 0:
            if self.until[x] < n:
                self.until[x] = n
        elif self.patrol[t] < n:
            self.patrol[t] = n
        return days

    def bar(self, t, u, shut):
        """He closes or opens the road between two towns."""
        if t == u or self.shutroad[t * WIDE + u] == shut:
            return 0
        self.shutroad[t * WIDE + u] = shut
        self.shutroad[u * WIDE + t] = shut
        return 1

    def labour(self, f, n):
        """He works n days at a place, for its wage, or for nothing if it is his."""
        self.done[f] += n * 10
        if self.owner[f] == STRANGER:
            return 0
        return self.pay(f, STRANGER, self.wage[f] * n // 7)
