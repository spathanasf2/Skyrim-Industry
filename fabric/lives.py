"""The twelfth demand: five lives, each played for a year in the same world, against a twin of that world without the player.

    python -B lives.py <model.py> [...] [--worlds 12] [--first 0] [--days 365] [--burn 720] [--jobs 1] [--json out.json]
    python -B lives.py --show out.json [...]          the tables again, several slices of the same model are put together

digger   works with one pair of hands: every week he sells the ore of seven days and spends all of it on bread and ale
robber   takes SIZE percent of the town's coin every week, bank, shop and people in turn, and spends half of it on ale and iron
owner    founds a smithy with SHARE percent of the town's coin, and again when it is dead, takes his profit out every week
hoarder  sells what he brings from the ruins (weapons, tools) for SIZE percent of the town's coin every week. Half of what he
         gets buys bread for his cellar, the other half stays in his chest
cellar   the same hoarder with old coin: he buys bread for SIZE percent of the town's coin every week and lets it lie
miser    owns shops and land in the town: SIZE percent of its coin, from everybody in turn, go into his chest every week for ever
giver    hands SIZE percent of the town's coin to the poorest third of the town every week
trifle   leaves one coin on the first day and nothing else. What differs then is chance, and no life may be judged by less

Each life is played in the largest town and in a village. What is compared is the mean of a quarter of a year with the same
quarter of the twin. A sign holds if it points the same way over the worlds (mean over its standard error at least SURE) and
is large enough to be seen (SEEN). Everything is read from state(). What a model does not let the player do is done here by hand
where it is only a gift to a purse, and marked. Lives use only do().

A new model works without an entry in TRAITS if it speaks the contract, has the deeds "give" (town, coin) and "found" (town, coin) and
the holders "bank", "market" and "people". Better give it an entry. That says how many pieces a price is for, what a pair
of hands digs in a week, what a head eats in a week, and how the model calls its smithy.
"""
import argparse
import json
import math
import os
import sys
from concurrent.futures import ProcessPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from measure import load  # noqa: E402

SIZE, SHARE, SURE = 2, 5, 3.0
LIVES = "digger", "robber", "owner", "hoarder", "cellar", "miser", "giver", "trifle"
PARTS = ("days 1-30", 0, 30), ("days 31-90", 30, 90), ("days 91-180", 90, 180), ("days 181-365", 180, 365)
# What counts as visible: percent for prices, wages, coin and people, points of a hundred people for the rest
SEEN = dict(bread=10, iron=10, ale=10, wage=10, coin=10, people=5, hungry=3, idle=3, robbers=1, guards=1, carriers=1, firms=5, savings=5, loans=5,
            inn=2, temple=2, rags=2, keepers=1, keeping_fee=20, guarding_fee=20, lenders=1, pawned=2, bonded=2)
RATIO = "bread", "iron", "ale", "wage", "coin", "people", "guarding_fee", "keeping_fee"
TRAITS = dict(  # pieces that a price is for, ore that a hand digs in a week, pieces of food that a head eats in a week, how to found, whom to rob
    persons=dict(per=10, digs=28, eats=7, firm=dict(kind="smithy"), rob=("bank", "people", "hall")),
    cohorts=dict(per=10, digs=3, eats=1, firm=dict(holder="smithies"), rob=("bank", "market", "farmers", "smiths", "brewers", "guards")),
    credit=dict(per=10, digs=12, eats=7, firm=dict(trade="smith"), rob=("bank", "shop", "people")),
    trade=dict(per=100, digs=21, eats=14, firm=dict(), rob=("bank", "market", "people")),
    weight=dict(per=100, digs=21, eats=7, firm=dict(trade="smith"), rob=("bank", "market", "people")),
    people=dict(per=100, digs=21, eats=7, firm=dict(trade="smith"), rob=("bank", "market", "people")),
    greed=dict(per=100, digs=21, eats=7, firm=dict(trade="smith"), rob=("bank", "market", "people")),
)
ORES, IRONS, WORKS = ("ore", "iron"), ("arms", "wares", "tools"), ("tools", "wares", "arms")


class Player:
    """Somebody with a purse in a world of the contract. All coin that `minted` counts is his, so his purse follows from it."""

    def __init__(self, world, name, town, purse=0):
        self.w, self.name, self.town, self.start = world, name, town, purse + self.minted(world)
        self.traits = TRAITS.get(name, dict(per=10, digs=21, eats=7, firm={}, rob=("bank", "market", "people")))
        self.goods = list(world.state()["towns"][town]["prices"])
        self.ore = next(g for g in ORES if g in self.goods)
        self.iron = next(g for g in IRONS if g in self.goods)
        self.founded, self.by_hand, self.chest = -99, False, 0

    @staticmethod
    def minted(world):
        return world.minted if hasattr(world, "minted") else world.state()["minted"]

    @property
    def purse(self):
        return self.start - self.w.minted

    def look(self, town=None):
        return self.w.state()["towns"][town or self.town]

    def buy(self, good, coin, town=None, most=10 ** 9):
        """Buys for so much coin, in small lots, because the price climbs under his hands."""
        town, had, got = town or self.town, self.purse, 0
        for _ in range(40):
            left = coin - (had - self.purse)
            here = self.look(town)
            n = min(most - got, max(1, here["stocks"][good] // 10), left * self.traits["per"] * 4 // (5 * max(1, here["prices"][good])))
            if n <= 0:
                break
            part = self.w.do("buy", town=town, good=good, count=n)
            got += part
            if not part:
                break
        return got

    def sell(self, good, count, town=None):
        return self.w.do("sell", town=town or self.town, good=good, count=count) if count > 0 else 0

    def rob(self, coin, turn=0):
        got, row = 0, self.traits["rob"]
        row = row[turn % len(row):] + row[:turn % len(row)]
        for holder in row:
            if got < coin:
                got += self.w.do("steal", town=self.town, holder=holder, coin=coin - got)
        return got

    def give(self, coin):
        """To the poorest third of the town, each the same. A model with a deed of its own for the poor uses that."""
        w, t = self.w, list(self.w.state()["towns"]).index(self.town)
        if self.name == "people" or self.name not in TRAITS:  # A new model has to bring this deed
            return w.do("give", town=self.town, coin=coin)
        self.by_hand = True
        if self.name == "cohorts":
            rows = [(w.purse, t * 8 + j, w.heads[t * 8 + j]) for j in range(8)]
        elif self.name == "trade":
            rows = [(w.purse, t * 9 + j, w.heads[t * 9 + j]) for j in range(9)]
        else:
            rows = [(w.coin, p, 1) for p in range(len(w.town)) if w.town[p] == t and (self.name not in ("weight", "greed") or p < w.P)]
        rows = sorted((r for r in rows if r[2]), key=lambda r: r[0][r[1]] / r[2])
        heads, given = max(1, sum(r[2] for r in rows) // 3), 0
        for row, i, n in rows:
            n = min(n, heads)
            part = min(coin - given, -(-coin * n // max(1, sum(r[2] for r in rows) // 3)))
            row[i] += part
            given += part
            heads -= n
            if not heads:
                break
        w.minted += given
        return given

    def found(self, coin):
        """The deed of the model. Returns what it says that moved."""
        if self.name == "cohorts":  # There one gives five tools to a trade
            return self.w.do("found", town=self.town, count=5, **self.traits["firm"])
        return self.w.do("found", town=self.town, coin=coin, **self.traits["firm"])

    def alive(self):
        w = self.w
        if self.name == "persons":
            return any(k >= 0 and k < 5 and o == -1 for k, o in zip(w.kind, w.owner))
        if self.name == "credit":
            return any(w.trade[f] >= 0 for f in w.stake)
        if self.name in ("weight", "people", "greed"):
            return w.job[w.P] >= 0
        return self.founded >= 0

    def collect(self):
        if self.name == "credit":
            return self.w.do("collect", town=self.town)
        if self.name in ("weight", "people", "greed"):
            spare = self.w.coin[self.w.P] - 200
            return self.w.do("take_out", town=self.town, coin=spare) if spare > 0 else 0
        return 0  # The others send it by themselves, or never


def live(player, life, day, size):
    """One day of a life."""
    if life == "digger" and day % 7 == 0:
        player.sell(player.ore, player.traits["digs"])
        player.buy("food", player.purse, most=player.traits["eats"])
        player.buy("ale", player.purse)
    elif life == "robber" and day % 7 == 0:
        got = player.rob(size, day // 7)
        player.buy("ale", got // 4)
        player.buy(player.iron, got // 4)
    elif life == "owner":
        if day - player.founded >= 60 and not player.alive() and player.found(size * SHARE // SIZE):
            player.founded = day
        if day % 7 == 6:
            player.collect()
    elif life == "hoarder" and day % 7 == 0:
        price = player.look()["prices"][player.iron]
        player.sell(player.iron, max(1, size * player.traits["per"] // max(1, price)))
        got = player.purse - player.chest  # What came in since the last time. In some models a stall sells for days
        if got > 0:
            player.buy("food", got // 2)
            player.chest = player.purse
    elif life == "cellar" and day % 7 == 0:
        player.buy("food", size)
    elif life == "miser" and day % 7 == 0:
        player.rob(size, day // 7)
    elif life == "giver" and day % 7 == 0:
        player.give(size)
    elif life == "trifle" and day == 0:
        w = player.w
        if player.name in ("cohorts", "trade"):
            w.purse[list(w.state()["towns"]).index(player.town) * (8 if player.name == "cohorts" else 9)] += 1
        elif player.name not in TRAITS:
            w.do("give", town=player.town, coin=1)
            return
        else:
            w.coin[next(p for p in range(len(w.town)) if w.town[p] == list(w.state()["towns"]).index(player.town))] += 1
        w.minted += 1


def signs(row):
    """What can be seen of a town, or of the whole land, in one evening."""
    n = max(1, row["people"])
    prices, work = row["prices"], row["work"]
    iron = next(g for g in WORKS if g in prices)
    out = dict(bread=max(1, prices["food"]), iron=max(1, prices[iron]), ale=max(1, prices["ale"]), wage=max(1, row["wage"]), coin=max(1, row["coin"]) / n, people=max(1, row["people"]),
               hungry=100 * row["hungry"] / n, idle=100 * row["idle"] / n, robbers=100 * row["robbers"] / n, guards=100 * work.get("guards", work.get("guard", 0)) / n,
               carriers=100 * sum(v for k, v in work.items() if k in ("carters", "carriers", "carrier", "merchants")) / n, firms=100 * row["firms"] / n,
               savings=100 * row["deposits"] / max(1, row["coin"]), loans=100 * row["loans"] / max(1, row["coin"]))
    for key in ("inn", "temple", "rags"):
        if key in row:
            out[key] = 100 * row[key] / n
    if "services" in row:
        s = row["services"]
        out.update(keepers=100 * s["keeping"] / n, guarding_fee=max(1, s["guarding_fee"]))
    if "greed" in row:
        out.update((k, 100 * row["greed"][k] / n) for k in ("lenders", "pawned", "bonded"))
    return out


def whole_land(towns):
    rows = list(towns.values())
    out = {k: sum(r[k] for r in rows) for k in ("people", "idle", "hungry", "coin", "deposits", "loans", "firms", "robbers")}
    n = max(1, out["people"])
    out["wage"] = sum(r["wage"] * r["people"] for r in rows) // n
    out["work"] = {k: sum(r["work"].get(k, 0) for r in rows) for k in rows[0]["work"]}
    out["prices"] = {k: sum(r["prices"][k] * r["people"] for r in rows) / n for k in rows[0]["prices"]}
    for key in ("inn", "temple", "rags"):
        if key in rows[0]:
            out[key] = sum(r[key] for r in rows)
    return out


def averages(films):
    """The mean of every sign for each part of the year. Prices and other ratios as logarithms."""
    out = []
    for _, a, z in PARTS:
        part = films[a:z]
        out.append({k: sum(math.log(f[k]) if k in RATIO else f[k] for f in part) / len(part) for k in part[0]} if part else None)
    return out


def places(world):
    """The largest town, and the smallest one in which at least three of a hundred people of the land live."""
    towns = world.state()["towns"]
    land = sum(r["people"] for r in towns.values())
    row = sorted(towns, key=lambda t: (towns[t]["people"], t))
    return row[-1], next(t for t in row if towns[t]["people"] * 100 >= 3 * land)


def one_world(job):
    path, seed, burn, days, lives = job
    name = os.path.basename(os.path.dirname(os.path.abspath(path)))
    world = load(path).World(seed=seed)
    for _ in range(burn + 13 * seed % 90):
        world.day()
    out = []
    pair = places(world)
    films = {}
    twin = world.copy()
    for town in pair:
        films[town] = []
    films[""] = []
    for _ in range(days):
        twin.day()
        s = twin.state()["towns"]
        for town in pair:
            films[town].append(signs(s[town]))
        films[""].append(signs(whole_land(s)))
    base = {k: averages(v) for k, v in films.items()}
    for where, town in zip(("city", "village"), pair):
        coin, heads = world.state()["towns"][town]["coin"], world.state()["towns"][town]["people"]
        for life in lives:
            w = world.copy()
            player = Player(w, name, town)
            size, film, land, wrong = max(5, coin * SIZE // 100), [], [], ""
            for d in range(days):
                try:
                    live(player, life, d, size)
                except (KeyError, ValueError, TypeError, StopIteration, IndexError) as error:
                    wrong = f"{type(error).__name__}: {error}"[:90]
                    break
                w.day()
                s = w.state()["towns"]
                film.append(signs(s[town]))
                land.append(signs(whole_land(s)))
            if wrong:
                out.append(dict(model=name, seed=seed, where=where, town=town, life=life, wrong=wrong))
                continue
            diff = lambda a, b: [{k: (x[k] - y[k]) * (100 if k in RATIO else 1) for k in y} for x, y in zip(a, b) if x and y]
            out.append(dict(model=name, seed=seed, where=where, town=town, life=life, heads=heads, size=size, purse=player.purse, per_head=coin / max(1, heads), by_hand=player.by_hand,
                            here=diff(averages(film), base[town]), land=diff(averages(land), base[""])))
    return out


def judge(rows, part, key):
    """Mean, and mean over standard error, of each sign over the worlds."""
    out = {}
    for sign in rows[0][key][part]:
        v = [r[key][part][sign] for r in rows]
        m = sum(v) / len(v)
        sd = math.sqrt(sum((x - m) ** 2 for x in v) / max(1, len(v) - 1))
        out[sign] = m, m / (sd / math.sqrt(len(v))) if sd else (99.0 if m else 0.0)
    return out


def holds(sign, value):
    m, sure = value
    return abs(m) >= SEEN.get(sign, 5) and abs(sure) >= SURE


def show(rows, say=print):
    models = sorted({r["model"] for r in rows}, key=lambda m: [r["model"] for r in rows].index(m))
    for model in models:
        mine = [r for r in rows if r["model"] == model]
        n = len({r["seed"] for r in mine})
        say(f"\n{model}: {n} worlds. Only signs that hold (same way in the worlds, large enough). Prices, wage, coin, people, fees in percent, the rest in points of a hundred people")
        for where in ("city", "village"):
            for life in LIVES:
                here = [r for r in mine if r["where"] == where and r["life"] == life]
                if not here:
                    continue
                if any("wrong" in r for r in here):
                    say(f"  {where:8}{life:9} cannot be lived: {next(r['wrong'] for r in here if 'wrong' in r)}")
                    continue
                say(f"  {where:8}{life:9} {sum(r['heads'] for r in here) / len(here):4.0f} heads, {sum(r['size'] for r in here) / len(here):6.0f} coins a week, his purse after the year in"
                    f" heads' wealth: {sorted(r['purse'] / r['per_head'] for r in here)[len(here) // 2]:7.1f}{'  (gift by hand)' if here[0]['by_hand'] else ''}")
                for label, key in (("town", "here"), ("land", "land")):
                    for i, (title, _, _) in enumerate(PARTS):
                        if i < len(here[0][key]):
                            v = judge(here, i, key)
                            text = ", ".join(f"{s} {m:+.0f}" for s, (m, sure) in sorted(v.items(), key=lambda x: -abs(x[1][1])) if holds(s, (m, sure)))
                            if text:
                                say(f"      {label} {title:13} {text}")
    say("\nHow many signs hold in the town, by quarter, and in the land in the last half-year")
    say(f"{'':10}" + "".join(f"{life:>16}" for life in LIVES))
    for model in models:
        for where in ("city", "village"):
            cells = []
            for life in LIVES:
                here = [r for r in rows if r["model"] == model and r["where"] == where and r["life"] == life]
                if not here or any("wrong" in r for r in here):
                    cells.append("-")
                    continue
                counts = [sum(holds(s, v) for s, v in judge(here, i, "here").items()) for i in range(len(here[0]["here"]))]
                cells.append(" ".join(map(str, counts)) + " | " + str(sum(holds(s, v) for s, v in judge(here, len(counts) - 1, "land").items())))
            say(f"{model:8}{where[0]} " + "".join(f"{c:>16}" for c in cells))


def main():
    a = argparse.ArgumentParser()
    a.add_argument("models", nargs="*")
    a.add_argument("--worlds", type=int, default=12)
    a.add_argument("--first", type=int, default=0)
    a.add_argument("--days", type=int, default=365)
    a.add_argument("--burn", type=int, default=720)
    a.add_argument("--jobs", type=int, default=1)
    a.add_argument("--lives", default=",".join(LIVES))
    a.add_argument("--json")
    a.add_argument("--show", nargs="*")
    o = a.parse_args()
    rows = []
    for path in o.show or []:
        with open(path, encoding="utf-8") as file:
            rows += json.load(file)
    jobs = [(m, s, o.burn, o.days, tuple(o.lives.split(","))) for m in o.models for s in range(o.first, o.first + o.worlds)]
    if jobs:
        if o.jobs > 1:
            with ProcessPoolExecutor(o.jobs) as pool:
                rows += [r for part in pool.map(one_world, jobs) for r in part]
        else:
            rows += [r for job in jobs for r in one_world(job)]
    if o.json:
        with open(o.json, "w", encoding="utf-8") as file:
            json.dump(rows, file)
    show(rows)


if __name__ == "__main__":
    main()
