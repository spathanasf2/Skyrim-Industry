"""The yardstick for the fabric. It lets any world of the contract live and measures the eight demands with numbers.

    python -B measure.py <model.py> [<model.py> ...] [--quick] [--jobs 3] [--seeds 6] [--years 10] [--json out.json]
    python -B measure.py <model.py> --only films          the unscripted things of one life, day by day

A model is a file with a class World as the contract of the team says (state(), day(), do(), trace(), copy()). Everything
here is read from state() and from what do() and trace() return. Only the hints at the end look into the source.

A model may help the yardstick with two names, both optional:
    EXAMPLES = [("steal", dict(town="A", holder="bank", coin=500)), ...]   how its deeds want to be called
    world.holders(town) -> names that can be robbed there
Without them the yardstick tries the usual names (see `forms`) and says which one worked.

What is a matter of taste stands in LIMITS and nowhere else. All of these limits are guesses of the author.
"""

import argparse
import array
import ast
import hashlib
import importlib.util
import json
import math
import os
import random
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from operator import mul

LIMITS = dict(
    # 1. never still, never dead
    still=60,          # days in a row in which no price (no head at work) moves by more than 2 percent of its usual size
    waves=6,           # swings of a tenth or more, up and down again, in ten years
    uneven=0.25,       # spread of the wave lengths, and of the wave sizes, over their mean. A clock has 0
    clock=0.35,        # share of the movement that is still in step after five periods. A clock has 1, a wave of chance 0
    alike=0.5,         # how much the waves of two worlds with different seeds agree. A written calendar has 1
    fading=0.33,       # movement in the last third of the ten years against the first third
    explode=30,        # highest price of all years over the usual one
    alive=0.9,         # share of the worlds that are alive after all years
    skill=0.6,         # how much of a price in 90 days somebody can tell who has watched the years before
    # 2. the same deed
    distinct=0.8,      # different outcomes for each time that the same deed changes anything
    little=0.25,       # share of deeds whose dearest effect stays under a tenth ("mostly little happens")
    tail=2.5,          # the largest effect over the usual one ("sometimes a lot")
    sign=0.1,          # share of the rarer sign: deeds that make life dearer once and cheaper another time
    echo=1.5,          # effect of the deed over the effect of a trifle: one coin stolen, one piece sold
    trifle=0.5,        # share of the trifles that stay trifles for a month, or nothing can be traced
    links=3,           # holders in a chain that trace() tells
    # 3. macro and the many
    link=0.5,          # share of towns and lives in which one thing foretells another better than all three doubles do. Chance is
                       # 0.25, and with few cases more is asked
    gain=0.03,         # and how much of the change it foretells beyond what the thing itself says
    heads=2,           # people who do something else because of a deed on the market
    percent=5,         # and prices that move because of a deed on people
    # 4. unscripted things
    kinds=6,           # of the ten kinds that are recognised, how many turn up in at least a third of the lives
    # 6. deeds
    deeds=8,           # of the ten deeds of the contract, how many move something
    # 7. cost. The project's own figures: about 3,000 instructions a game day for everything new, 3,200 a second
    instructions=3000,
    values=4000,       # whole numbers in a save
    # 8. to be seen after 30 days away, in one town, of the eight things a visitor can see
    seen=3,
)
DEEDS = ("steal", "haul", "buy", "sell", "lend", "deposit", "withdraw", "close_road", "open_road", "work_up")
BANKS = ("bank", "vault", "strongbox")
FOLK = ("households", "people", "folk", "crew", "workers", "families", "miners", "farmers")
SHOPS = ("merchant", "merchants", "shop", "market", "trader", "traders", "store", "smith", "firm", "firms", "mine")
HEADS = ("people", "idle", "hungry", "robbers")
BLOCK, SHORT = 10, 5  # Days that are averaged for waves and influence, and for the recognisers
HORIZON = 120  # Days for which a deed is followed
# Python opcodes that stand for one instruction in the game's script language. calibrate.py finds 1.6 for the one-town rules
# and 2.8 for the two-town rules, so an estimate can be wrong by a half. sum(), sorted() and the like count too little
OPCODES_EACH = 2.0


# --- Loading a world and calling its deeds

def load(path):
    """The module at that path. Its own folder comes first, so it may import what lies beside it."""
    path = os.path.abspath(path)
    folder = os.path.dirname(path)
    if folder not in sys.path:
        sys.path.insert(0, folder)
    name = "fabric_model_" + hashlib.md5(path.encode()).hexdigest()[:8]
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def moved(result):
    """How much a deed says that it moved, whatever form it answers in."""
    if result is None or isinstance(result, bool):
        return int(bool(result))
    if isinstance(result, (int, float)):
        return abs(int(result))
    if isinstance(result, dict):
        return max([moved(v) for v in result.values()] or [0])
    if isinstance(result, (tuple, list)):
        return max([moved(v) for v in result] or [0])
    return 0


def holders(world, town):
    names = getattr(world, "holders", None)
    if callable(names):
        try:
            names = names(town)
        except TypeError:
            names = names()
    if isinstance(names, dict):
        names = list(names.get(town, names))
    return list(names) if names else list(BANKS + FOLK + SHOPS)


def forms(kind, town, other, good, count, coin, names, goods, others=()):
    """Ways to call one deed. The first one is what the contract says."""
    if kind == "steal":
        for name in names:
            for key in ("coin", "amount"):
                yield {"town": town, "holder": name, key: coin}
            yield {"town": town, "holder": name, "goods": {good: count}}
            yield {"town": town, "holder": name, "good": good, "count": count}
    elif kind == "haul":
        yield {"good": good, "count": count, "from": other, "to": town}
        yield {"good": good, "count": count, "from_": other, "to": town}
    elif kind in ("buy", "sell"):
        yield {"town": town, "good": good, "count": count}
    elif kind in ("lend", "deposit", "withdraw"):
        for key in ("coin", "amount", "count"):
            yield {"town": town, key: coin}
        for name in names:
            yield {"town": town, "holder": name, "coin": coin}
    elif kind in ("close_road", "open_road"):
        for end in (other, *others):  # Not every pair of towns has a road
            yield {"from": town, "to": end}
            yield {"a": town, "b": end}
            yield {"from_": town, "to": end}
            yield {"road": (town, end)}
            yield {"road": (end, town)}
            yield {"town": town, "to": end}
            yield {"town": town, "other": end}
        yield {"road": 0}
        yield {}
    elif kind == "work_up":
        for raw in (good, *goods):
            yield {"town": town, "good": raw, "count": count}
            yield {"town": town, "raw": raw, "count": count}
        yield {"town": town, "count": count}


def plan_deeds(module, options, burn):
    """Look at one world after its first year and decide on deeds that are then the same for all times and worlds."""
    world = module.World(seed=0, **options)
    for _ in range(burn):
        world.day()
    towns = world.state()["towns"]
    order = sorted(towns, key=lambda name: (-towns[name].get("people", 0), name))
    town, other = order[0], order[1 % len(order)]
    here = towns[town]
    prices, stocks = here.get("prices", {}), here.get("stocks", {})
    goods = sorted(prices, key=lambda g: (-prices[g] * stocks.get(g, 0), str(g)))
    good = goods[0] if goods else ""
    count = max(2, stocks.get(good, 0))
    coin = max(2, here.get("coin", 0) // 2)
    given = {}
    for kind, how in getattr(module, "EXAMPLES", ()):
        given.setdefault(kind, []).append(dict(how))
    plan, notes = {}, {}
    names = holders(world, town)
    for kind in DEEDS:
        tries = given.get(kind) or forms(kind, town, other, good, count, coin, names, goods, order[2:])
        found, last = [], ""
        for how in tries:
            trial = world.copy()
            try:
                if kind == "withdraw" and "deposit" in plan:
                    trial.do("deposit", **plan["deposit"])
                if kind == "open_road" and "close_road" in plan:
                    trial.do("close_road", **plan["close_road"])
                result = trial.do(kind, **how)
            except Exception as error:  # The next form may fit
                last = last or f"{type(error).__name__}: {error}"[:80]
                continue
            last = last or "nothing moved"
            if moved(result) or kind.endswith("road") and result is None:
                found.append((how, moved(result)))
                if kind != "steal":
                    break
        if found:
            plan[kind] = max(found, key=lambda f: f[1] if "coin" in f[0] or "amount" in f[0] else 0)[0]
            notes[kind] = f"{moved_text(found[0][1])} with {plan[kind]}"
            if kind == "steal":  # One bank and one purse of the many, if there are such
                for title, group in (("steal from the bank", BANKS), ("steal from the people", FOLK)):
                    fits = [f for f in found if str(f[0].get("holder", "")).lower() in group]
                    if fits:
                        plan[title] = max(fits, key=lambda f: f[1])[0]
        else:
            notes[kind] = last
    return plan, notes, dict(town=town, other=other, good=good, goods=goods, towns=order)


def moved_text(count):
    return f"moves {count}" if count else "answers nothing"


# --- Films: every number of state(), day by day

def flatten(state):
    row = {}
    for name, town in state["towns"].items():
        for field, value in town.items():
            if type(value) is int:
                row[name, field, ""] = value
            elif isinstance(value, dict):
                for key, item in value.items():
                    row[name, field, key] = item if type(item) is int else _size(item)
            else:
                row[name, field, ""] = _size(value)
    row["", "coin", ""] = state["coin"]
    row["", "minted", ""] = state.get("minted", 0)
    return row


def _size(value):
    if value is None:
        return 0
    if isinstance(value, (bool, int, float)):
        return int(value) if math.isfinite(value) else 0
    return len(value)


class Film:
    def __init__(self):
        self.parts = []

    def add(self, state):
        row = flatten(state)
        keys = tuple(row)
        if not self.parts or self.parts[-1][0] != keys:
            self.parts.append((keys, []))
        values = tuple(row.values())
        self.parts[-1][1].append(values)
        return values

    def columns(self):
        """Every number as a list of days. A price that is not there keeps its last value, anything else is 0."""
        out, length = {}, 0
        for keys, rows in self.parts:
            table = dict(zip(keys, zip(*rows)))
            for key in set(out) | set(table):
                line = out.setdefault(key, array.array("q", bytes(8 * length)))
                if key in table:
                    if key[1] in ("prices", "wage") and length and not any(line):
                        line = out[key] = array.array("q", [table[key][0]] * length)
                    line.extend(table[key])
                else:
                    line.extend([line[-1] if key[1] in ("prices", "wage") and length else 0] * len(rows))
            length += len(rows)
        return out


class Faults:
    """What a world may never do: broken numbers, holdings below zero, coin from nowhere."""

    def __init__(self):
        self.found, self.base = {}, None

    def note(self, what, day):
        self.found.setdefault(what, day)

    def look(self, state, values, day):
        total = state["coin"] - state.get("minted", 0)
        if self.base is None:
            self.base = total
        if total != self.base:
            self.note("coin appeared or vanished", day)
            self.base = total
        if min(values[:-1]) < 0:
            self.note("a number fell below zero", day)
        if day % 25 == 1:
            if not whole(state):
                self.note("not everything is a whole number", day)
            if sum(_size(t.get("coin", 0)) for t in state["towns"].values()) > state["coin"]:
                self.note("the towns hold more coin than there is", day)


def whole(value):
    if isinstance(value, dict):
        return all(whole(v) for v in value.values())
    if isinstance(value, (list, tuple, set, frozenset)):
        return all(whole(v) for v in value)
    return value is None or isinstance(value, (int, str))


# --- Arithmetic without a library

def blocks(line, size):
    return [sum(line[i:i + size]) / size for i in range(0, len(line) - size + 1, size)]


def quantile(values, share):
    if not values:
        return 0
    values = sorted(values)
    return values[min(len(values) - 1, int(share * len(values)))]


def median(values):
    return quantile(values, 0.5)


def spread(values):
    """Standard deviation over mean."""
    if len(values) < 2:
        return 0.0
    mean = sum(values) / len(values)
    return math.sqrt(sum((v - mean) ** 2 for v in values) / len(values)) / abs(mean) if mean else 0.0


_TWIST = {}


def fourier(values):
    """Radix two. The length has to be a power of two."""
    size = len(values)
    if size == 1:
        return values
    even, odd = fourier(values[0::2]), fourier(values[1::2])
    if size not in _TWIST:
        _TWIST[size] = [complex(math.cos(2 * math.pi * k / size), -math.sin(2 * math.pi * k / size)) for k in range(size // 2)]
    turned = list(map(mul, _TWIST[size], odd))
    return [a + b for a, b in zip(even, turned)] + [a - b for a, b in zip(even, turned)]


def beat(line):
    """Look for a fixed period. Returns the period in days, the share of all movement that it and its overtones carry,
    and how much of the movement is still in step after five periods. Only periods that fit eight times count."""
    n = len(line)
    if n < 64 or min(line) == max(line):
        return 0, 0.0, 0.0
    middle, mean = (n - 1) / 2, sum(line) / n
    slope = sum((i - middle) * v for i, v in enumerate(line)) / sum((i - middle) ** 2 for i in range(n))
    flat = [v - mean - slope * (i - middle) for i, v in enumerate(line)]
    power = sum(v * v for v in flat)
    if power < 1e-9 * n:
        return 0, 0.0, 0.0
    size = 1 << (n - 1).bit_length()
    window = [v * (0.5 - 0.5 * math.cos(2 * math.pi * (i + 0.5) / n)) for i, v in enumerate(flat)] + [0.0] * (size - n)
    amount = [abs(c) ** 2 for c in fourier(window)[:size // 2 + 1]]
    first, wide = math.ceil(8 * size / n), math.ceil(2 * size / n)
    top = max(range(first, len(amount)), key=amount.__getitem__)
    line_bins = {b for k in range(1, 7) for b in range(k * top - wide, k * top + wide + 1) if 0 < b < len(amount)}
    share = sum(amount[b] for b in line_bins) / (sum(amount[1:]) or 1)
    period = size / top
    step = 0.0
    for lag in range(max(1, int(4.9 * period)), min(n // 2 + n // 5, int(5.1 * period) + 2), max(1, int(period / 40))):
        step = max(step, sum(map(mul, flat, flat[lag:])) / (n - lag) / (power / n))
    return period, share, min(1.0, step)


def turns(line, step):
    """Indexes of peaks and troughs in turn, where the line has turned by at least `step`."""
    out, low, high, way = [], 0, 0, 0
    for i, value in enumerate(line):
        if value > line[high]:
            high = i
        if value < line[low]:
            low = i
        if way >= 0 and line[high] - value >= step:
            out.append(high)
            way, low, high = -1, i, i
        elif way <= 0 and value - line[low] >= step:
            out.append(low)
            way, low, high = 1, i, i
    return out


def waves(line, least=1):
    """Lengths in days from peak to peak and sizes in shares of the usual value. `line` holds means of BLOCK days."""
    usual = abs(median(line)) or sum(map(abs, line)) / max(1, len(line))
    at = turns(line, max(0.1 * usual, least))
    sizes = [abs(line[b] - line[a]) / (usual or 1) for a, b in zip(at, at[1:])]
    return [(b - a) * BLOCK for a, b in zip(at[0::2], at[2::2])], sizes


def forecast(line, ahead=9, back=6):
    """How much of the value `ahead` blocks later somebody can tell who has learned from the first half of the years.
    1 is everything. 0 or less is no better than the mean of the years before."""
    line = list(line)
    points = range(back, len(line) - ahead)
    if len(points) < 60 or min(line) == max(line):
        return None
    rows = [[1.0] + [line[t - k] for k in range(0, back, 1)] for t in points]
    goal = [line[t + ahead] for t in points]
    half = len(rows) // 2
    learned = solve(rows[:half - ahead], goal[:half - ahead])
    if learned is None:
        return None
    mean = sum(goal[:half - ahead]) / (half - ahead)
    tests = list(zip(rows[half:], goal[half:]))
    missed = sum((g - sum(map(mul, learned, r))) ** 2 for r, g in tests)
    naive = sum((g - mean) ** 2 for _, g in tests)
    return 1 - missed / naive if naive > 1e-9 else None


def solve(rows, goal):
    """Least squares with a very light damping."""
    k = len(rows[0])
    columns = list(zip(*rows))
    table = [[sum(map(mul, a, b)) for b in columns] + [sum(map(mul, a, goal))] for a in columns]
    for i in range(k):
        table[i][i] += 1e-7 * (table[i][i] or 1)
    for i in range(k):
        pivot = max(range(i, k), key=lambda r: abs(table[r][i]))
        table[i], table[pivot] = table[pivot], table[i]
        if abs(table[i][i]) < 1e-12:
            return None
        for r in range(k):
            if r != i:
                f = table[r][i] / table[i][i]
                table[r] = [a - f * b for a, b in zip(table[r], table[i])]
    return [table[i][k] / table[i][i] for i in range(k)]


# --- Things that nobody wrote down. They look at a film only

def usual(line, year=72, gap=2):
    """The median of the year before, for every block."""
    out = []
    for i in range(len(line)):
        past = line[max(0, i - year):max(1, i - gap)]
        out.append(quantile(past, 0.5))
    return out


def spells(flags, least, join=12):
    """First and last block of every spell of at least `least` flagged blocks. Spells closer than `join` are one."""
    out, start = [], None
    for i, flag in enumerate(list(flags) + [False]):
        if flag and start is None:
            start = i
        elif not flag and start is not None:
            if out and start - out[-1][1] <= join:
                out[-1] = out[-1][0], i - 1
            else:
                out.append((start, i - 1))
            start = None
    return [(a, b) for a, b in out if b - a + 1 >= least]


def recognise(columns, skip=0):
    """All unscripted things of one life. Returns a dict from kind to a list of (day, last day, place, words, fits), and
    under "_base" how often the company of that kind is there on any day.

    Dice make shapes too: a town of dice "booms" and "empties". So every kind has a company that it needs if it is real,
    for example hunger before a wave of robbers. `judge` counts a kind only if the company is there clearly more often
    than on any other day."""
    year = 73
    towns = sorted({k[0] for k in columns if k[0]})
    goods = sorted({k[2] for k in columns if k[1] == "prices"}, key=str)
    short = {k: blocks(v, SHORT) for k, v in columns.items()}
    count = len(next(iter(short.values())))
    begin = max(year, skip // SHORT)
    zero = [0.0] * count
    found = {kind: [] for kind in KINDS}
    base = found["_base"] = {}

    def tell(kind, place, spans, words, company, look):
        """`company` says for each block whether the company is there, `look` where to look for it around a spell."""
        there = base.setdefault(kind, [0, 0])
        there[0] += sum(company[i] if i < len(company) else 0 for i in range(begin, count))
        there[1] += max(0, count - begin)
        for a, b in spans:
            if b >= begin:
                at = [i for i in look(a, b) if 0 <= i < count]
                fits = bool(at) and any(company[i] for i in at)
                found[kind].append((max(a, begin) * SHORT, (b + 1) * SHORT, place, words(a, b), fits))

    def before(line, normal, length, higher=True):
        """Whether the mean of so many blocks up to now lies above (below) the usual value."""
        out = []
        for i in range(count):
            part = line[max(0, i - length):i + 1]
            mean = sum(part) / len(part)
            out.append(mean > 1.1 * normal[i] + 0.1 if higher else mean < 0.95 * normal[i])
        return out

    everyone = [sum(short.get((t, "people", ""), zero)[i] for t in towns) for i in range(count)]
    onsets = {}
    now = lambda a, b: (a,)
    for town in towns:
        people = short.get((town, "people", ""), zero)
        hungry = [h / p if p else 0 for h, p in zip(short.get((town, "hungry", ""), zero), people)]
        wage = short.get((town, "wage", ""), zero)
        hunger, good_wages, bad_wages = before(hungry, usual(hungry), 12), before(wage, usual(wage), 24), before(wage, usual(wage), 24, False)

        line = short.get((town, "deposits", ""), zero)
        normal, steps = usual(line), sorted(abs(line[i] - line[i - 2]) for i in range(2, count))
        quiet = steps[len(steps) // 2] if steps else 0
        flags = [i >= begin and line[i] <= 0.6 * line[i - 2] and line[i - 2] >= max(20, 0.5 * normal[i])
                 and line[i - 2] - line[i] > 3 * quiet for i in range(count)]
        lent = [l / d if d > 1 else 0 for l, d in zip(short.get((town, "loans", ""), zero), line)]
        stretched = before(lent, usual(lent), 6) if any(lent) else hunger
        tell("run on a bank", town, spells(flags, 1), lambda a, b: f"deposits {line[a - 2]:.0f} to {min(line[a:b + 1]):.0f}", stretched, lambda a, b: (a - 3,))

        near_glut, level = [False] * count, [0.0] * count
        for good in goods:
            price, stock = short.get((town, "prices", good), zero), short.get((town, "stocks", good), zero)
            p0, s0 = usual(price), usual(stock)
            low, empty = [p <= 0.8 * q for p, q in zip(price, p0)], [x <= 0.6 * y for x, y in zip(stock, s0)]
            spans = spells([i >= begin and stock[i] >= 2 * s0[i] + 2 for i in range(count)], 2)
            tell("glut", f"{town}, {good}", spans, lambda a, b: f"stock {s0[a]:.0f} to {max(stock[a:b + 1]):.0f}, price {p0[a]:.0f} to {min(price[a:b + 1]):.0f}", low, lambda a, b: ((a + b) // 2,))
            for a, b in spans:
                if any(low[a:b + 1]):
                    near_glut[a:a + 19] = [True] * len(near_glut[a:a + 19])
            level = [x + p / q / len(goods) if q else x for x, p, q in zip(level, price, p0)]
            flags = [i >= begin and p0[i] > 0 and price[i] >= 1.75 * p0[i] for i in range(count)]
            tell("dearth", f"{town}, {good}", spells(flags, 2), lambda a, b: f"price {p0[a]:.0f} to {max(price[a:b + 1]):.0f}, stock {s0[a]:.0f} to {min(stock[a:b + 1]):.0f}", empty, now)
            flags = [i >= begin and price[i] >= 1.2 * max(price[i - 6], p0[i]) and price[i - 6] > 0
                     and stock[i] >= 1.2 * stock[i - 6] + 2 for i in range(count)]
            dumped = [min(stock[i:i + 13]) <= 0.6 * stock[i] and min(price[i:i + 13]) <= 0.85 * price[i] for i in range(count)]
            tell("hoarding", f"{town}, {good}", spells(flags, 1), lambda a, b: f"price {price[a - 6]:.0f} to {price[b]:.0f} while the stock grows from {stock[a - 6]:.0f} to {stock[b]:.0f}",
                 dumped, lambda a, b: (b,))
            onsets[town, good] = [a for a, _ in spells([p0[i] > 0 and price[i] >= 1.3 * p0[i] for i in range(count)], 1) if a >= begin]

        flags = [i >= max(begin, 36) and people[i] >= 1.25 * people[i - 36] and people[i] - people[i - 36] >= 5
                 and everyone[i] <= 1.1 * everyone[i - 36] for i in range(count)]
        tell("boom town", town, spells(flags, 2), lambda a, b: f"people {people[a - 36]:.0f} to {max(people[a:b + 1]):.0f}", good_wages, lambda a, b: (a - 6,))
        most = [max(people[max(0, i - 2 * year):i + 1]) for i in range(count)]
        flags = [i >= begin and most[i] >= 5 and people[i] <= 0.6 * most[i] for i in range(count)]
        bad = [x or y for x, y in zip(hunger, bad_wages)]
        tell("empty village", town, spells(flags, 12), lambda a, b: f"people {most[a]:.0f} to {min(people[a:b + 1]):.0f}", bad, lambda a, b: (a - 6,))

        line = short.get((town, "robbers", ""), zero)
        normal = usual(line)
        flags = [i >= begin and line[i] >= 2 * normal[i] + 3 for i in range(count)]
        tell("wave of robbers", town, spells(flags, 2), lambda a, b: f"robbers {normal[a]:.0f} to {max(line[a:b + 1]):.0f}", hunger, now)

        line = columns.get((town, "firms", ""), [0] * count * SHORT)[SHORT - 1::SHORT]  # A mean would halve the step
        fell = {i for i in range(max(begin, 6), count) if line[i] <= min(line[i - 6:i]) - 1}
        falls = spells([i in fell for i in range(count)], 1, 1)
        tell("failed firm", town, falls, lambda a, b: f"firms {line[a - 1]:.0f} to {line[b]:.0f}", before(level, [1.0] * count, 12, False), now)
        tell("ruined by a glut", town, [f for f in falls if near_glut[f[0]]], lambda a, b: f"firms {line[a - 1]:.0f} to {line[b]:.0f} within 90 days of a glut", near_glut, now)
        base["ruined by a glut"][:] = base["ruined by a glut"][0], base["ruined by a glut"][1]
        found["_falls"].append(len(falls))

    if len(towns) > 1:
        need = min(3, len(towns))
        for good in goods:
            lines = {t: onsets.get((t, good), []) for t in towns}
            for a, b, path in travel(lines, need):
                found["wave along a road"].append((a * SHORT, (b + 1) * SHORT, str(good), " > ".join(path), True))
            for shift in (1, 2, 3):  # The same onsets, but every town at another time
                moved_on = {t: sorted((x - begin + i * shift * (count - begin) // (3 * len(towns))) % (count - begin) + begin for x in line)
                            for i, (t, line) in enumerate(lines.items())}
                found["_chance"].append(len(travel(moved_on, need)) / 3)
    return found


KINDS = ("run on a bank", "glut", "dearth", "hoarding", "boom town", "empty village", "wave along a road", "failed firm",
         "wave of robbers", "ruined by a glut", "_chance", "_falls")
SHAPES = KINDS[:-2]


def travel(lines, need, reach=12):
    """A price that gets dear in one town and then, five to sixty days later each, in others."""
    events = sorted((day, town) for town, days in lines.items() for day in days)
    out, i = [], 0
    while i < len(events):
        day, town = events[i]
        path, last = {town: day}, day
        for later, name in events[i + 1:]:
            if later - last > reach:
                break
            if name not in path:
                path[name], last = later, later
        if len(path) >= need and last > day:
            out.append((day, last, list(path)))
            while i < len(events) and events[i][0] <= last:
                i += 1
        else:
            i += 1
    return out


# --- One life

CHANNELS = {"prices": ("prices",), "wages": ("wage",), "work": ("work",), "want": ("idle", "hungry"),
            "credit": ("deposits", "loans"), "people": ("people",)}


def live(job):
    """One world lives for all its days, and at some of them its copies meet the deeds. Runs in a process of its own."""
    path, options, seed, days, burn, plan, times, until = (job[k] for k in ("path", "options", "seed", "days", "burn", "plan", "times", "until"))
    if time.time() > until:
        return None
    world = load(path).World(seed=seed, **options)
    film, faults, marks, waiting, deeds, dead = Film(), Faults(), [], [], [], None
    began = time.time()
    for day in range(1, days + 1):
        world.day()
        state = world.state()
        values = film.add(state)
        faults.look(state, values, day)
        marks.append(hash(values[:-1]))
        if day in times:
            waiting.append((day, world.copy()))
        if waiting and waiting[0][0] + HORIZON == day:
            start, saved = waiting.pop(0)
            if time.time() < began + 0.75 * (until - began):
                deeds += meet(saved, plan, film, start, faults, seed)
        if time.time() > until:
            break
    columns = film.columns()
    lived = len(marks)
    late = {k: v[min(burn, lived // 3):] for k, v in columns.items()}
    out = dict(seed=seed, days=lived, seconds=time.time() - began, faults=faults.found, deeds=deeds, last=marks[-1],
               cycle=cycle(marks), blocks={k: blocks(v, BLOCK) for k, v in late.items()})
    out["survival"] = survival(columns, burn)
    out["motion"] = motion(late, out["blocks"])
    out["things"] = {k: v for k, v in recognise(columns, burn).items()}
    out["seen"] = seen(late)
    return out


def cycle(marks):
    """The world is exactly what it was so many days ago, and was so all the time before. 0 if it never is."""
    n = len(marks)
    for period in range(1, min(800, n // 3)):
        long = max(60, 2 * period)
        if marks[-1] == marks[-1 - period] and long + period <= n and marks[n - long:] == marks[n - long - period:n - period]:
            return period
    return 0


def survival(columns, burn):
    """Whether the world is alive at the end, and between which bounds it lived."""
    n = len(next(iter(columns.values())))
    towns = sorted({k[0] for k in columns if k[0]})
    zero = array.array("q", bytes(8 * n))

    def total(field):
        lines = [v for k, v in columns.items() if k[0] and k[1] == field]
        return list(map(sum, zip(*lines))) if lines else zero

    people, work, hungry, robbers = total("people"), total("work"), total("hungry"), total("robbers")
    year = min(365, max(1, n // 4))
    prices = [v for k, v in columns.items() if k[1] == "prices"]
    peak = max([max(p[burn:] or [0]) / (median(p[burn:]) or 1) for p in prices] or [0])
    drift = [(sum(p[-year:]) / year) / ((sum(p[burn:burn + year]) / year) or 1) for p in prices]
    ends = sum(people[-year:]) / year / (sum(people[burn:burn + year]) / year or 1)
    alive = people[-1] > 0 and (max(work[-year:]) > 0 or not any(work)) and ends >= 0.3
    alive = alive and sum(hungry[-year:]) < 0.8 * max(1, sum(people[-year:]))
    standing = sum(sum(columns[t, "people", ""][-year:]) >= 0.25 * year * (median(columns[t, "people", ""][burn:]) or 1)
                   and columns[t, "people", ""][-1] > 0 for t in towns if (t, "people", "") in columns)
    return dict(alive=bool(alive), people=(people[burn if burn < n else 0], min(people), max(people), people[-1]), peak=peak,
                drift=(min(drift or [1]), max(drift or [1])), standing=standing, towns=len(towns), end=ends,
                hungry=sum(hungry) / max(1, sum(people)), robbers=sum(robbers) / max(1, sum(people)))


def motion(late, slow):
    """Waves of every channel, from means of ten days, and the search for a fixed period on single days."""
    out = {}
    for channel, fields in CHANNELS.items():
        keys = [k for k in slow if k[0] and k[1] in fields]
        lines = [slow[k] for k in keys]
        if not lines or len(lines[0]) < 12:
            continue
        least = 1 if channel in ("prices", "wages") else 2
        size, rows = len(lines[0]), []
        still = longest_still(lines, least)
        for key, line in zip(keys, lines):
            usual_size = abs(median(line)) or 1
            swing = (quantile(line, 0.95) - quantile(line, 0.05)) / usual_size
            lengths, sizes = waves(line, least)
            third = size // 3
            first, last = (quantile(part, 0.9) - quantile(part, 0.1) for part in (line[:third], line[-third:]))
            rows.append(dict(key=key, swing=swing, lengths=lengths, sizes=sizes, fading=last / first if first > 1e-9 else (1.0 if last < 1e-9 else 9.0),
                             values=len(set(late[key])), weight=spread_abs(line) / usual_size))
        rows.sort(key=lambda r: -r["weight"])
        for row in rows[:2]:
            row["beat"] = beat(late[row["key"]])
        best = rows[:max(1, len(rows) // 2)]  # The livelier half speaks for the channel
        lengths = [x for r in best for x in r["lengths"]]
        out[channel] = dict(still=still, swing=median([r["swing"] for r in best]), waves=median([len(r["lengths"]) for r in best]) * 3650 / (size * BLOCK),
                            length=median(lengths), ranges=(quantile(lengths, 0.1), quantile(lengths, 0.9)),
                            uneven_length=median([spread(r["lengths"]) for r in best if len(r["lengths"]) > 3] or [0]),
                            uneven_size=median([spread(r["sizes"]) for r in best if len(r["sizes"]) > 3] or [0]),
                            fading=median([r["fading"] for r in best]), values=max(r["values"] for r in rows),
                            beat=max((r["beat"] for r in rows[:2]), key=lambda b: min(b[1:])),
                            skill=median([s for s in (forecast(slow[r["key"]]) for r in rows[:4]) if s is not None] or [1.0]))
    return out


def spread_abs(values):
    mean = sum(values) / max(1, len(values))
    return math.sqrt(sum((v - mean) ** 2 for v in values) / max(1, len(values)))


def longest_still(lines, least):
    """Longest time in days in which none of these lines moved by 2 percent of its usual size from one ten days to the next."""
    steps = [max(0.02 * abs(median(line)), 0.02 * least) for line in lines]
    longest = run = 0
    for i in range(1, len(lines[0])):
        if any(abs(line[i] - line[i - 1]) > step for line, step in zip(lines, steps)):
            run = 0
        else:
            run += 1
            longest = max(longest, run)
    return longest * BLOCK


def seen(late, away=30):
    """What a visitor notices who comes back to a town after thirty days: kinds of change, of the eight that he could see."""
    towns = sorted({k[0] for k in late if k[0]})
    n, out = len(next(iter(late.values()))), {}
    kinds = {"a price": ("prices", 0.15, 1), "shelves": ("stocks", 0.4, 2), "people at work": ("work", 0.2, 2), "idle people": ("idle", 0.3, 2),
             "hungry people": ("hungry", 0.3, 2), "robbers": ("robbers", 0.3, 2), "how many live there": ("people", 0.1, 2), "a firm": ("firms", 0, 1)}
    looks = [(t, d) for t in towns for d in range(away, n, 97)]
    for name, (field, share, least) in kinds.items():
        keys = {t: [late[k] for k in late if k[0] == t and k[1] == field] for t in towns}
        out[name] = sum(any(abs(v[d] - v[d - away]) >= max(least, share * abs(v[d - away])) for v in keys[t]) for t, d in looks) / max(1, len(looks))
    return out


# --- The same deed at many times

def meet(saved, plan, film, start, faults, seed):
    """Follow every deed of the plan from the same evening on, and a trifle as the measure of mere chance."""
    keys, rows = film.parts[-1]
    if len(film.parts) > 1:  # The world has got new things since. Go through columns, which is slower
        columns = film.columns()
        keys = tuple(columns)
        rows = list(zip(*columns.values()))
    base = rows[start:start + HORIZON]
    before = rows[start - 1]
    prices = [(i, k) for i, k in enumerate(keys) if k[1] == "prices"]
    out = []
    items = [(title, plan[title]) for title in ("steal from the bank", "steal from the people", "steal", "sell", "buy", "haul", "close_road")
             if title in plan and not (title == "steal" and ("steal from the bank" in plan or "steal from the people" in plan))]
    for title in ("steal from the bank", "steal from the people", "steal", "sell"):
        if title in plan:
            how = {k: 1 if type(v) is int else v for k, v in plan[title].items()}
            items.append(("a trifle", {k: {g: 1 for g in v} if isinstance(v, dict) else v for k, v in how.items()}))
    for title, how in items:
        world = saved.copy()
        kind = "steal" if title.startswith("steal") or "holder" in how else "sell" if title == "a trifle" else title
        try:
            total = _balance(world)
            got = moved(world.do(kind, **how))
            if _balance(world) != total:
                faults.note(f"coin appeared or vanished in the deed {kind}", start)
        except Exception as error:
            out.append(dict(title=title, day=start, seed=seed, error=f"{type(error).__name__}: {error}"[:80]))
            continue
        lines, story = [], None
        for ahead in range(HORIZON):
            if title == "close_road" and ahead == 30 and "open_road" in plan:
                world.do("open_road", **plan["open_road"])
            world.day()
            row = flatten(world.state())
            values = tuple(row.values()) if tuple(row) == keys else tuple(row.get(k, 0) for k in keys)
            lines.append(values)
            if story is None and ahead % 5 == 4:
                far = max(((abs(values[i] - base[ahead][i]) / base[ahead][i], k) for i, k in prices if base[ahead][i] > 0), default=(0, None))
                if far[0] >= 0.15:
                    story = tell_story(world, far[1][0], far[1][2], start + ahead + 1)
        out.append(dict(compare(keys, base, lines), title=title, day=start, seed=seed, moved=got, story=story,
                        before=before[prices[0][0]] if prices else 0))
    return out


def _balance(world):
    state = world.state()
    return state["coin"] - state.get("minted", 0)


def tell_story(world, town, good, day):
    try:
        told = world.trace(town, good)
    except Exception as error:
        return dict(day=day, town=town, good=good, links=0, names=0, text=f"{type(error).__name__}: {error}"[:80])
    steps = list(told.values()) if isinstance(told, dict) else told.splitlines() if isinstance(told, str) else list(told or ())
    names = set()
    for step in steps:
        holder = step.get("holder", step.get("who")) if isinstance(step, dict) else step[0] if isinstance(step, (tuple, list)) and step else step
        names.add(str(holder))
    return dict(day=day, town=str(town), good=str(good), links=len(steps), names=len(names), text=[str(s)[:160] for s in steps[:8]])


def compare(keys, base, lines):
    """What a deed changed, against the same world without it."""
    days = len(lines)
    pairs = list(zip(keys, zip(*base), zip(*lines)))
    # Logarithms, or 2 to 400 would weigh more than 400 to 2, and every deed would seem to make life dearer
    price = [(k, [100 * math.log(b / a) if a > 0 and b > 0 else 0.0 for a, b in zip(old, new)]) for k, old, new in pairs if k[1] == "prices"]
    slow = {k: blocks(v, BLOCK) for k, v in price}
    size = 100 * (math.exp(max([abs(x) for v in slow.values() for x in v] or [0]) / 100) - 1)
    swing = sum(sum(v) for _, v in price) / max(1, len(price) * days)
    level = [sum(abs(v[i]) for v in slow.values()) / max(1, len(slow)) for i in range(days // BLOCK)]
    heads = {}
    for field in ("work", "idle", "hungry", "people", "robbers", "wage", "deposits", "loans", "firms"):
        worst = 0
        for k, old, new in pairs:
            if k[1] == field:
                gap = blocks([b - a for a, b in zip(old, new)], BLOCK)
                part = max(map(abs, gap))
                worst = max(worst, 100 * part / (sum(old) / days or 1) if field in ("wage", "deposits", "loans") else part)
        heads[field] = worst
    hungry = sum(sum(new) - sum(old) for k, old, new in pairs if k[1] == "hungry")
    early = 100 * (math.exp(max([abs(x) for v in slow.values() for x in v[:3]] or [0]) / 100) - 1)
    return dict(size=round(size, 2), early=round(early, 2), swing=round(swing, 3), length=BLOCK * max([i + 1 for i, v in enumerate(level) if v > 3] or [0]),
                reach=len({k[0] for k, v in slow.items() if max(map(abs, v), default=0) >= 10}), hungry=hungry, heads=heads)


# --- Does one thing foretell another?

PAIRS = (("prices", "work"), ("wage", "work"), ("prices", "hungry"), ("prices", "people"), ("wage", "people"), ("prices", "robbers"), ("hungry", "robbers"),
         ("work", "prices"), ("hungry", "prices"), ("wage", "prices"), ("prices", "wage"), ("prices", "deposits"), ("loans", "prices"),
         ("people", "prices"), ("idle", "wage"), ("deposits", "prices"), ("robbers", "prices"), ("loans", "work"))
MACRO = ("prices", "wage", "deposits", "loans")


def alike(lives):
    """How much the waves of one world are those of another, from 0 to 1. A calendar that somebody wrote is the same in all
    of them, and so is a season. The middle one of all prices and all heads at work."""
    found = []
    for one, two in zip(lives, lives[1:]):
        for key, a in one["blocks"].items():
            b = two["blocks"].get(key)
            if key[1] in ("prices", "work") and b and min(a) != max(a) and min(b) != max(b):
                n = min(len(a), len(b))
                ma, mb = sum(a[:n]) / n, sum(b[:n]) / n
                da, db = [x - ma for x in a[:n]], [x - mb for x in b[:n]]
                found.append(abs(sum(map(mul, da, db))) / (math.sqrt(sum(map(mul, da, da)) * sum(map(mul, db, db))) or 1))
    return median(found) if found else 1.0


def influence(lives, most_towns=3, most_lives=4, most_keys=3):
    """For every pair: in how many towns and lives does the first thing foretell the change of the second in the next thirty
    days, beyond what the second says about itself, and better than three doubles do? The doubles are the same line from
    other lives, or the line itself moved by a third, a half and two thirds of the time."""
    lives = [l for l in lives if l["blocks"]][:most_lives]
    if not lives:
        return {}
    towns = sorted({k[0] for k in lives[0]["blocks"] if k[0]}, key=lambda t: -sum(lives[0]["blocks"].get((t, "people", ""), [0])))[:most_towns]
    out = {}
    twins = len({l["last"] for l in lives}) == 1

    def lively(life, town, field):
        lines = [(spread(v), str(k), v) for k, v in life["blocks"].items() if k[0] == town and k[1] == field and min(v) != max(v)]
        return [v for _, _, v in sorted(lines, key=lambda x: (-x[0], x[1]))[:most_keys]]

    for cause, effect in PAIRS:
        wins = cases = 0
        gains = []
        for index, life in enumerate(lives):
            for town in towns:
                goals, own = lively(life, town, effect), lively(life, town, cause)
                if not goals or not own:
                    continue
                doubles = [] if twins else [d for other in lives[index + 1:] + lives[:index] for d in [lively(other, town, cause)] if d]
                n = len(own[0])
                for share in (3, 2, 1.5):
                    if len(doubles) < 3:
                        cut = int(n / share)
                        doubles.append([line[cut:] + line[:cut] for line in own])
                ready = [prepare(goal) for goal in goals]
                truth = max(tells(line, goal) for line in own for goal in ready)
                chance = [max(tells(line, goal) for line in double for goal in ready) for double in doubles[:3]]
                cases += 1
                wins += truth > max(chance) + 0.005
                gains.append(truth - sum(chance) / len(chance))
        if cases:
            out[f"{cause} > {effect}"] = dict(share=wins / cases, gain=median(gains), cases=cases)
    return out


def prepare(goal, ahead=3):
    """The change of a line in thirty days, freed from what the line itself tells about it."""
    n = len(goal)
    points = range(ahead, n - ahead)
    change = [goal[t + ahead] - goal[t] for t in points]
    base = []
    for line in ([1.0] * len(change), [goal[t] for t in points], [goal[t] - goal[t - ahead] for t in points]):
        base = _join(base, line)
    rest = _free(change, base)
    return base, rest, sum(map(mul, rest, rest)), ahead


def tells(line, ready):
    base, rest, power, ahead = ready
    if power < 1e-9:
        return 0.0
    points = range(ahead, min(len(line), len(rest) + 2 * ahead) - ahead)
    wide = list(base)
    for extra in ([line[t] for t in points], [line[t] - line[t - ahead] for t in points]):
        wide = _join(wide, extra + [0.0] * (len(rest) - len(extra)))
    return sum(sum(map(mul, rest, v)) ** 2 for v in wide[len(base):]) / power


def _free(line, base):
    for v in base:
        part = sum(map(mul, line, v))
        line = [a - part * b for a, b in zip(line, v)]
    return line


def _join(base, line):
    before = sum(map(mul, line, line))
    line = _free(line, base)
    length = math.sqrt(sum(map(mul, line, line)))
    return base + [[a / length for a in line]] if length > 1e-6 * math.sqrt(before or 1) else base


# --- Replay, copies, cost, round trips

def digest(path, options, days, plan, seed=3):
    """A fingerprint of one life with deeds in it, the same in every process if the model is honest."""
    world = load(path).World(seed=seed, **options)
    sha = hashlib.sha256()
    kinds = [k for k in DEEDS if k in plan]
    for day in range(1, days + 1):
        world.day()
        if day % 37 == 0 and kinds:
            kind = kinds[day // 37 % len(kinds)]
            try:
                world.do(kind, **plan[kind])
            except Exception as error:
                sha.update(type(error).__name__.encode())
        if day % 20 == 0:
            sha.update(repr(sorted((str(k), v) for k, v in flatten(world.state()).items())).encode())
    return sha.hexdigest()[:16]


def replay(path, options, plan, days):
    """The same life here and in two other processes that sort their names in another order, and a copy that goes its own way."""
    here = [digest(path, options, days, plan), digest(path, options, days, plan)]
    task = json.dumps(dict(path=path, options=options, days=days, plan=plan))
    for salt in ("1", "2"):
        done = subprocess.run([sys.executable, "-B", os.path.abspath(__file__), "--digest"], input=task, capture_output=True, text=True,
                              env=dict(os.environ, PYTHONHASHSEED=salt), timeout=100)
        here.append(done.stdout.strip() or done.stderr.strip()[-80:])
    world = load(path).World(seed=5, **options)
    for _ in range(100):
        world.day()
    twin, wild = world.copy(), world.copy()
    if plan:
        kind = next(iter(k for k in DEEDS if k in plan))
        for _ in range(30):
            wild.do(kind, **plan[kind])
            wild.day()
    alone = load(path).World(seed=5, **options)  # Never copied. Copies that share something with their original differ from it
    for _ in range(100):
        world.day()
        twin.day()
    for _ in range(200):
        alone.day()
    return dict(same=len(set(here)) == 1, prints=here, copy=flatten(world.state()) == flatten(twin.state()) == flatten(alone.state()))


def cost(path, options, burn, plan):
    """Opcodes of a day, whole numbers that a save has to keep, and whether they grow with the years."""
    world = load(path).World(seed=1, **options)
    for _ in range(burn):
        world.day()
    before = weigh(world)
    counted = [0]

    def trace(frame, event, _):
        frame.f_trace_opcodes, frame.f_trace_lines = True, False
        if event == "opcode":
            counted[0] += 1
        return trace

    days, worst, clock = 0, 0, time.time()
    old = sys.gettrace()
    while days < 12 and (counted[0] < 3_000_000 or not days):
        was = counted[0]
        sys.settrace(trace)
        world.day()
        sys.settrace(old)
        days += 1
        worst = max(worst, counted[0] - was)
        if time.time() - clock > 12:
            break
    clock = time.perf_counter()
    for _ in range(100):
        world.day()
    each = (time.perf_counter() - clock) / 100
    clock = time.perf_counter()
    for _ in range(20):
        world.state()
    look = (time.perf_counter() - clock) / 20
    for _ in range(3 * burn):
        world.day()
    after = weigh(world)
    return dict(opcodes=counted[0] // days, worst=worst, seconds=each, state_seconds=look, values=before[0], longest=before[1], later=after[0], dice=before[2])


def weigh(world):
    """Whole numbers and names that hang on a world, the longest row of them, and foreign generators of chance."""
    seen_ids, total, longest, dice, todo = set(), 0, 0, 0, [vars(world)] if hasattr(world, "__dict__") else [world]
    while todo:
        thing = todo.pop()
        if isinstance(thing, (int, float, str, type(None))):
            total += 1
            continue
        if id(thing) in seen_ids or callable(thing) or isinstance(thing, type(sys)):
            continue
        seen_ids.add(id(thing))
        if isinstance(thing, random.Random):
            dice += 1
        elif isinstance(thing, dict):
            longest = max(longest, len(thing))
            todo += thing.values()
        elif isinstance(thing, (list, tuple, set, frozenset, array.array)) or type(thing).__name__ == "deque":
            longest = max(longest, len(thing))
            todo += thing
        elif hasattr(thing, "__dict__"):
            todo.append(vars(thing))
        elif hasattr(type(thing), "__slots__"):
            todo += [getattr(thing, s) for s in type(thing).__slots__ if hasattr(thing, s)]
    return total, longest, dice


def pumps(module, options, plan, burn):
    """Round trips on the spot. Whoever gains by one can milk the world for ever. Returns the gain in coin for a hundred of
    them, counted by what the world says has left it."""
    out = {}
    for name, there, back in (("buy and sell", "buy", "sell"), ("sell and buy", "sell", "buy"), ("deposit and withdraw", "deposit", "withdraw")):
        if there not in plan or back not in plan:
            continue
        world = module.World(seed=2, **options)
        for _ in range(burn):
            world.day()
        minted = world.state().get("minted", 0)
        small = {k: max(1, v // 10) if type(v) is int else v for k, v in plan[there].items()}
        try:
            for _ in range(100):
                world.do(there, **small)
                world.do(back, **{k: small.get(k, v) for k, v in plan[back].items()})
        except Exception as error:
            out[name] = f"{type(error).__name__}: {error}"[:60]
            continue
        out[name] = minted - world.state().get("minted", 0)
    return out


# --- Hints from the source. A reader has to judge them

WORDS = ("event", "crisis", "famine", "panic", "disaster", "boom", "scenario", "script", "shock")


def sources(module):
    """The file of a model and those that it imports from the project's own .local folder."""
    files = [os.path.abspath(module.__file__)]
    for thing in list(vars(module).values()):
        other = thing if isinstance(thing, type(sys)) else sys.modules.get(getattr(thing, "__module__", None) or "")
        name = os.path.abspath(getattr(other, "__file__", None) or "")
        if name.endswith(".py") and ".local" in name.split(os.sep) and name not in files and name != os.path.abspath(__file__):
            files.append(name)
    return files


def hints(path):
    """Places in the source that may name an event, a date, a place or the player. Only hints."""
    with open(path, encoding="utf-8") as file:
        tree = ast.parse(file.read())
    out = []
    deeds = {id(n) for f in ast.walk(tree) if isinstance(f, ast.FunctionDef) and f.name == "do" for n in ast.walk(f)}  # Deeds have names
    for node in ast.walk(tree):
        if isinstance(node, ast.Compare) and id(node) not in deeds:
            sides = [node.left, *node.comparators]
            names = {n.id if isinstance(n, ast.Name) else n.attr for side in sides for n in ast.walk(side) if isinstance(n, (ast.Name, ast.Attribute))}
            fixed = [s.value for s in sides if isinstance(s, ast.Constant)]
            if any("day" in n.lower() for n in names) and any(type(v) is int and v > 1 for v in fixed):
                out.append((node.lineno, "a rule asks for a date: " + ast.unparse(node)[:70]))
            if any(isinstance(v, str) and len(v) > 2 and v != "__main__" for v in fixed):
                out.append((node.lineno, "a rule asks for a name: " + ast.unparse(node)[:70]))
            if any("player" in n.lower() for n in names):
                out.append((node.lineno, "a rule asks for the player: " + ast.unparse(node)[:70]))
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and any(w in node.name.lower() for w in WORDS):
            out.append((node.lineno, "a name sounds like an event: " + node.name))
    return sorted(set(out))


# --- The whole measurement

def measure(path, options=None, seeds=6, years=10, times=6, jobs=1, limit=100, first=0, say=print):
    """Everything about one model, as a dict. `checks` holds the verdicts."""
    options, started = dict(options or {}), time.time()
    module = load(path)
    days, burn = 365 * years, min(365, 365 * years // 5)
    result = dict(model=path, options=options, days=days, seeds=seeds, notes=[])
    plan, notes, places = plan_deeds(module, options, burn)
    result.update(plan={k: str(v) for k, v in plan.items()}, deed_notes=notes, places=places)
    span = days - burn - HORIZON - 5
    when = sorted({burn + round((i + 0.5) * span / times) + i * 5 % 7 for i in range(times)}) if span > times else []
    until = started + limit
    todo = [dict(path=path, options=options, seed=first + s, days=days, burn=burn, plan=plan, times=set(when), until=until) for s in range(seeds)]
    if jobs > 1:
        with ProcessPoolExecutor(min(3, jobs)) as pool:
            lives = [life for life in pool.map(live, todo) if life]
    else:
        lives = [life for life in map(live, todo) if life]
    if len(lives) < seeds or any(life["days"] < days for life in lives):
        result["notes"].append(f"Time ran out after {limit} seconds: {len(lives)} of {seeds} worlds, {min(l['days'] for l in lives) if lives else 0} days at least.")
    result["replay"] = replay(path, options, plan, min(400, days))
    result["cost"] = cost(path, options, min(burn, 200), plan)
    result["pumps"] = pumps(module, options, plan, burn)
    result["hints"] = [f"{os.path.basename(name)}, line {n}: {text}" for name in sources(module) for n, text in hints(name)]
    result["influence"], result["alike"] = influence(lives), alike(lives)
    result["lives"] = [{k: v for k, v in life.items() if k != "blocks"} for life in lives]
    result["same_everywhere"] = len(lives) > 1 and len({life["last"] for life in lives}) == 1
    result["seconds"] = time.time() - started
    result["checks"] = judge(result)
    return result


def judge(r):
    """The eight demands as single checks: (number of the demand, what, value, wanted, holds)."""
    L, lives, checks = LIMITS, r["lives"], []

    def check(number, what, value, wanted, holds, key=False):
        checks.append(dict(demand=number, what=what, value=value, wanted=wanted, holds=bool(holds), key=key))

    def over(channel, name):
        values = [life["motion"][channel][name] for life in lives if channel in life["motion"]]
        return median(values) if values else 0

    # 1
    cycles = [life["cycle"] for life in lives]
    check(1, "the world repeats itself exactly", f"every {max(cycles)} days" if any(cycles) else "never", "never", not any(cycles), True)
    for channel, name in (("prices", "prices"), ("work", "heads at work")):
        check(1, f"longest standstill of {name}", f"{over(channel, 'still'):.0f} days", f"at most {L['still']}", channel in lives[0]["motion"] and over(channel, "still") <= L["still"])
    moving = [c for c in CHANNELS if over(c, "waves") >= L["waves"]]
    check(1, "channels with waves", ", ".join(moving) or "none", "prices, wages, work, credit and people", len(set(moving) & {"prices", "wages", "work", "credit", "people"}) >= 5)
    uneven = min(over("prices", "uneven_length"), over("prices", "uneven_size"))
    check(1, "price waves differ in length and size", f"{over('prices', 'uneven_length'):.2f} and {over('prices', 'uneven_size'):.2f}", f"at least {L['uneven']}", uneven >= L["uneven"])
    beats = [max((life["motion"][c]["beat"] for c in life["motion"]), key=lambda b: min(b[1:]), default=(0, 0, 0)) for life in lives]
    worst = sorted(beats, key=lambda b: min(b[1:]))[len(beats) // 2]
    check(1, "a fixed period", f"{worst[0]:.0f} days carry {100 * worst[1]:.0f}%, {100 * worst[2]:.0f}% in step after five" if worst[0] else "nothing moves", f"under {100 * L['clock']:.0f}% in step",
          worst[0] and min(worst[1:]) < L["clock"])
    check(1, "waves that are the same in every world", f"{100 * r['alike']:.0f}%", f"under {100 * L['alike']:.0f}%", r["alike"] < L["alike"])
    skill = over("prices", "skill")
    check(1, "a price in 90 days can be told", f"{100 * max(0, skill):.0f}%", f"under {100 * L['skill']:.0f}%", skill < L["skill"])
    check(1, "movement at the end against the start", f"{over('prices', 'fading'):.2f}", f"{L['fading']} to {1 / L['fading']:.0f}", over("prices", "swing") > 0.02 and L["fading"] <= over("prices", "fading") <= 1 / L["fading"])
    alive = sum(life["survival"]["alive"] for life in lives) / len(lives)
    check(1, "worlds alive after all years", f"{100 * alive:.0f}% of {len(lives)}", f"at least {100 * L['alive']:.0f}%", alive >= L["alive"], True)
    peak = max(life["survival"]["peak"] for life in lives)
    drift = min(life["survival"]["drift"][0] for life in lives), max(life["survival"]["drift"][1] for life in lives)
    check(1, "highest price over the usual one, last year over first", f"{peak:.1f}, {drift[0]:.2f} to {drift[1]:.2f}", f"under {L['explode']}, no drift beyond 5 times", peak < L["explode"] and drift[0] > 0.2 and drift[1] < 5)

    # 2
    kinds = {}
    for life in lives:
        for deed in life["deeds"]:
            if "error" not in deed:
                kinds.setdefault(deed["title"], []).append(deed)
    r["same_deed"] = table = {}
    # Later than a month even a single coin may have changed the world, if it is a lively one. So a month is what counts here
    echo = median([d["early"] for d in kinds.get("a trifle", [])]) if kinds.get("a trifle") else 0
    for title, deeds in kinds.items():
        sizes = sorted(d["size"] for d in deeds)
        swings = [d["swing"] for d in deeds]
        up, down = sum(s > 0.5 for s in swings) / len(deeds), sum(s < -0.5 for s in swings) / len(deeds)
        table[title] = dict(times=len(deeds), distinct=fresh(deeds),
                            little=sum(s < 10 for s in sizes) / len(deeds), early=median([d["early"] for d in deeds]), calm=sum(d["early"] < 10 for d in deeds) / len(deeds), usual=median(sizes), tenth=quantile(sizes, 0.9), most=sizes[-1], dearer=up, cheaper=down,
                            length=(quantile([d["length"] for d in deeds], 0.1), median([d["length"] for d in deeds]), quantile([d["length"] for d in deeds], 0.9)),
                            reach=median([d["reach"] for d in deeds]), moved=(min(d["moved"] for d in deeds), max(d["moved"] for d in deeds)),
                            heads={f: median([d["heads"][f] for d in deeds]) for f in deeds[0]["heads"]},
                            swing=(min(swings), median(swings), max(swings)))
    real = {t: v for t, v in table.items() if t != "a trifle"}
    r["real_deeds"] = bool(real)
    if real:
        middle = lambda name: median([v[name] for v in real.values()])
        check(2, "different outcomes of the same deed", f"{100 * middle('distinct'):.0f}%", f"at least {100 * L['distinct']:.0f}%", middle("distinct") >= L["distinct"], True)
        rare = max(min(v["dearer"], v["cheaper"]) for v in real.values())
        check(2, "the same deed makes life dearer once and cheaper another time", f"rarer sign in {100 * rare:.0f}% of the times", f"at least {100 * L['sign']:.0f}% for some deed", rare >= L["sign"])
        title, both = max(real.items(), key=lambda v: (v[1]["little"] >= L["little"] and v[1]["most"] > 20, v[1]["most"] / max(1, v[1]["usual"])))
        tail = both["most"] / max(1, both["usual"])
        check(2, "often little happens, sometimes a lot", f"{title}: {100 * both['little']:.0f}% under a tenth, the largest {both['most']:.0f}% of a price, {tail:.1f} times the usual",
              f"{100 * L['little']:.0f}%, over 20%, {L['tail']} times", both["little"] >= L["little"] and both["most"] > 20 and tail >= L["tail"])
        loud = max(v["early"] for v in real.values())
        check(2, "in the first month a deed weighs more than a trifle", f"{loud:.0f}% of a price against {echo:.0f}%", f"{L['echo']} times", loud >= L["echo"] * echo and loud >= 2)
        still = table["a trifle"]["calm"] if "a trifle" in table else 1
        check(2, "a trifle stays a trifle for a month", f"{100 * still:.0f}% of the trifles", f"at least {100 * L['trifle']:.0f}%", still >= L["trifle"])
        stories = [d["story"] for v in kinds.values() for d in v if d.get("story") and d["title"] != "a trifle"]
        good = [s for s in stories if s["links"] >= L["links"] and s["names"] >= 2]
        r["story"] = max(stories, key=lambda s: (s["links"], s["names"]), default=None)
        check(2, "the chain can be told afterwards", f"{len(good)} of {len(stories)} have {L['links']} links or more", "most of them", stories and len(good) > len(stories) / 2)
    else:
        check(2, "the same deed at other times", "no deed works", "several", False, True)

    # 3
    linked = [name for name, v in r["influence"].items() if v["share"] >= max(L["link"], 0.25 + 1 / math.sqrt(v["cases"])) and v["gain"] >= L["gain"]]
    r["linked"] = linked
    down = [n for n in linked if n.split(" > ")[0] in MACRO and n.split(" > ")[1] not in MACRO]
    up = [n for n in linked if n.split(" > ")[0] not in MACRO and n.split(" > ")[1] in MACRO]
    check(3, "macro foretells what the many do", ", ".join(down) or "nothing", "at least two links", len(down) >= 2)
    check(3, "the many foretell macro", ", ".join(up) or "nothing", "at least two links", len(up) >= 2)
    among = [n for n in linked if n.split(" > ")[0] in MACRO and n.split(" > ")[1] in MACRO]
    check(3, "macro trends shape one another", ", ".join(among) or "nothing", "at least one link", among)
    coin = table.get("a trifle", {}).get("heads", {})
    market = [(t, max(v["heads"][f] - coin.get(f, 0) for f in ("work", "idle", "people", "robbers"))) for t, v in real.items() if t in ("sell", "buy", "haul", "close_road")]
    top = max(market, key=lambda m: m[1], default=("nothing", 0))
    theft = max([v["early"] - echo for t, v in real.items() if t.startswith("steal")] or [0])
    check(3, "a deed on the market moves people", f"{top[0]}: {top[1]:.1f} heads more than a trifle does", f"at least {L['heads']}", top[1] >= L["heads"], top[1] < L["heads"] and theft < L["percent"])
    check(3, "a deed on a purse moves prices", f"{theft:.0f}% more than a trifle does", f"at least {L['percent']}%", theft >= L["percent"])
    fixed = [c for c in ("prices", "wages") if over(c, "values") <= 3]
    check(3, "prices or wages that never change", ", ".join(fixed) or "none", "none", not fixed)

    # 4
    r["things"] = things = {}
    for kind in SHAPES:
        events = [life["things"][kind] for life in lives]
        gaps = [b[0] - a[0] for e in events for a, b in zip(e, e[1:]) if b[2] == a[2]]
        number, fits = sum(map(len, events)), sum(e[4] for one in events for e in one)
        there, looked = (sum(life["things"]["_base"].get(kind, (0, 0))[i] for life in lives) for i in (0, 1))
        rate = there / looked if looked else 0
        things[kind] = v = dict(lives=sum(any(e[4] for e in one) for one in events), each=number / len(lives), fits=fits / number if number else 0, base=rate,
                                uneven=spread(gaps) if len(gaps) > 3 else None, same=_same_dates(events),
                                example=next((f"day {e[0]} to {e[1]}, {e[2]}: {e[3]}" for one in events for e in one if e[4]), ""))
        v["real"] = number >= 3 and v["fits"] > rate + 1.64 * math.sqrt(rate * (1 - rate) / number)
    falls = sum(sum(life["things"]["_falls"]) for life in lives)
    wave, ruin = things["wave along a road"], things["ruined by a glut"]
    if falls:  # Of all failed firms, how many had a glut before them, against any other day
        ruin["fits"] = ruin["each"] * len(lives) / falls
        ruin["real"] = falls >= 3 and ruin["fits"] > ruin["base"] + 1.64 * math.sqrt(ruin["base"] * (1 - ruin["base"]) / falls)
    chance = sum(sum(life["things"]["_chance"]) for life in lives)
    wave.update(chance=chance / len(lives), fits=1.0, base=min(1.0, chance / (wave["each"] * len(lives) or 1)), real=wave["each"] * len(lives) >= 3 and wave["each"] * len(lives) > chance + 1.64 * math.sqrt(chance + 1))
    turned_up = [k for k, v in things.items() if v["real"] and v["lives"] >= max(1, len(lives) / 3)]
    r["turned_up"] = turned_up
    check(4, "kinds of unscripted things", f"{len(turned_up)}: " + (", ".join(turned_up) or "none"), f"at least {L['kinds']} of 10", len(turned_up) >= L["kinds"], len(turned_up) < 2)
    dated = [k for k, v in things.items() if v["lives"] and (v["same"] > 0.8 or v["uneven"] is not None and v["uneven"] < 0.15)]
    check(4, "things that come by the calendar", ", ".join(dated) or ("none" if turned_up else "nothing comes at all"), "none", not dated and turned_up, bool(dated))

    # 5
    faults = {}
    for life in lives:
        for what, day in life["faults"].items():
            faults.setdefault(what, (life["seed"], day))
    r["faults"] = {k: f"seed {s}, day {d}" for k, (s, d) in faults.items()}
    check(5, "whole numbers, nothing below zero, no coin from nowhere", "; ".join(f"{k} ({v})" for k, v in r["faults"].items()) or "no fault", "no fault", not faults, True)
    check(5, "the same life in four runs and three processes", "the same" if r["replay"]["same"] else "differs", "the same", r["replay"]["same"], True)
    check(5, "a copy lives the same life", "yes" if r["replay"]["copy"] else "no", "yes", r["replay"]["copy"])
    check(5, "other seeds are other worlds", "no" if r["same_everywhere"] else "yes", "yes", not r["same_everywhere"])

    # 6
    works = [k for k in DEEDS if k in r["plan"]]
    check(6, "deeds that move something", f"{len(works)}, not: " + (", ".join(k for k in DEEDS if k not in works) or "none"), f"at least {L['deeds']} of 10", len(works) >= L["deeds"])
    gained = {k: v for k, v in r["pumps"].items() if not isinstance(v, int) or v > 0}
    check(6, "coin gained by a hundred round trips on the spot", str(gained or "none"), "none", not gained and r["pumps"])
    special = [h for h in r["hints"] if "player" in h]
    check(6, "rules that ask for the player", "; ".join(special[:2]) or "none found", "none", not special)

    # 7
    c = r["cost"]
    each = c["opcodes"] / OPCODES_EACH
    check(7, "instructions a day in the game, estimated", f"{each:.0f} (a month away: {30 * each / 3200:.0f} s)", f"at most {L['instructions']}", each <= L["instructions"])
    check(7, "values that a save keeps", f"{c['values']}, longest row {c['longest']}", f"at most {L['values']}", c["values"] <= L["values"])
    check(7, "values after four times the days", f"{c['later']}", "no steady growth", c["later"] <= 1.3 * c["values"] + 50)
    check(7, "chance that a script can repeat", "uses random.Random" if c["dice"] else "own generator or none", "own generator", not c["dice"])

    # 8
    r["seen"] = view = {k: sum(life["seen"][k] for life in lives) / len(lives) for k in lives[0]["seen"]}
    check(8, "kinds of change in a town after 30 days away", f"{sum(view.values()):.1f} of 8", f"at least {L['seen']}", sum(view.values()) >= L["seen"])
    check(8, "a visitor finds the town just as he left it", f"{100 * min(1 - v for v in view.values()):.0f}% of the times at best", "under 50%", max(view.values()) > 0.5)
    return checks


def fresh(deeds):
    """Share of different outcomes among the times at which the deed changed anything. 0 if that were fewer than three."""
    marks = [(d["size"], d["swing"], d["length"], d["hungry"]) for d in deeds if d["size"] or d["hungry"]]
    return len(set(marks)) / len(marks) if len(marks) > 2 else 0.0


def _same_dates(events):
    """How many things of the first life happen on the same days in the second one, if they are rare enough to tell."""
    if len(events) < 2 or not events[0] or not events[1]:
        return 0.0
    share = sum(any(a[2] == b[2] and abs(a[0] - b[0]) <= SHORT for b in events[1]) for a in events[0]) / len(events[0])
    return share if len(events[0]) >= 3 or share == 1 else 0.0


DEMANDS = {1: "Never still, never dead", 2: "The same deed ends differently", 3: "Macro and the many move each other", 4: "Things that nobody wrote down",
           5: "Whole numbers, two sides, replay", 6: "The player is one of many", 7: "Fits into Papyrus and a save", 8: "Can be seen"}


def verdicts(result):
    """One mark for each demand: + all checks hold, o at least half of them and every one marked as key, - otherwise."""
    out = {}
    for number in DEMANDS:
        own = [c for c in result["checks"] if c["demand"] == number]
        good = sum(c["holds"] for c in own)
        out[number] = "+" if good == len(own) else "-" if good * 2 < len(own) or any(c["key"] and not c["holds"] for c in own) else "o"
    return out


def show(r):
    marks = verdicts(r)
    line = "=" * 118
    print(f"{line}\n{r['model']} {r['options'] or ''}\n{len(r['lives'])} worlds, {r['days']} days each, measured in {r['seconds']:.0f} seconds\n{line}")
    for note in r["notes"]:
        print("NOTE", note)
    for number, title in DEMANDS.items():
        print(f"\n{marks[number]}  {number}. {title}")
        for c in r["checks"]:
            if c["demand"] == number:
                print(f"   {'ok ' if c['holds'] else 'NO!' if c['key'] else 'NO '} {c['what']}: {c['value']}   (wanted: {c['wanted']})")
    print("\nWaves, usual world" + " " * 14 + "swing  waves/10y  days(10%-90%)      uneven length,size  period: share, in step   told ahead")
    for channel in CHANNELS:
        rows = [life["motion"][channel] for life in r["lives"] if channel in life["motion"]]
        if rows:
            m = sorted(rows, key=lambda x: x["swing"])[len(rows) // 2]
            print(f"   {channel:26} {100 * m['swing']:5.0f}%  {m['waves']:8.0f}  {m['length']:5.0f} ({m['ranges'][0]:.0f}-{m['ranges'][1]:.0f})".ljust(66)
                  + f"{m['uneven_length']:5.2f} {m['uneven_size']:5.2f}       {m['beat'][0]:4.0f}d {100 * m['beat'][1]:3.0f}% {100 * m['beat'][2]:3.0f}%       {100 * max(0, m['skill']):4.0f}%")
    ends = [life["survival"] for life in r["lives"]]
    print(f"   people at the start, least, most, end: {ends[0]['people']}; hungry {100 * ends[0]['hungry']:.0f}%, robbers {100 * ends[0]['robbers']:.1f}% of all days; towns that stand: {ends[0]['standing']} of {ends[0]['towns']}")
    if r.get("same_deed"):
        print(f"\nThe same deed{' ' * 14}times  new   under10%  usual  9 in 10   most   dearer cheaper   days (10%,50%,90%)  towns  work idle hungry people robbers")
        for title, v in r["same_deed"].items():
            h = v["heads"]
            print(f"   {title:24} {v['times']:4} {100 * v['distinct']:4.0f}%  {100 * v['little']:5.0f}%  {v['usual']:6.0f}% {v['tenth']:6.0f}% {v['most']:6.0f}%  {100 * v['dearer']:4.0f}%  {100 * v['cheaper']:4.0f}%"
                  f"    {v['length'][0]:4}{v['length'][1]:5}{v['length'][2]:5}      {v['reach']:3}   {h['work']:5.1f}{h['idle']:5.1f}{h['hungry']:6.1f}{h['people']:7.1f}{h['robbers']:7.1f}")
        if r.get("story"):
            s = r["story"]
            print(f"   One chain, {s['good']} in {s['town']} on day {s['day']}:")
            for text in s["text"] if isinstance(s["text"], list) else [s["text"]]:
                print("      " + text)
    print("\nDeeds: " + "; ".join(f"{k} {v}" for k, v in r["deed_notes"].items()))
    print("\nForetells, share of cases better than three doubles (chance 25%), and gain")
    print("   " + ("\n   ".join(f"{name:22} {100 * v['share']:4.0f}%  {v['gain']:+.3f}{'  <' if name in r['linked'] else ''}" for name, v in r["influence"].items()) or "nothing to compare"))
    print("\nThings nobody wrote down      lives  in ten years  uneven  with their company, and that company on any day")
    for kind, v in r["things"].items():
        print(f"   {kind:26} {v['lives']:3}  {v['each'] * 3650 / max(1, r['days']):8.1f}      {'' if v['uneven'] is None else format(v['uneven'], '.2f'):5}"
              f" {100 * v['fits']:5.0f}% {100 * v['base']:4.0f}% {'<' if kind in r['turned_up'] else ' '} {v['example']}")
    c = r["cost"]
    print(f"\nCost: {c['opcodes']} Python opcodes a day (worst {c['worst']}), {1e3 * c['seconds']:.2f} ms a day, state() {1e3 * c['state_seconds']:.2f} ms, {c['values']} values, later {c['later']}")
    print("Seen after 30 days away: " + ", ".join(f"{k} {100 * v:.0f}%" for k, v in r["seen"].items()))
    if r["hints"]:
        print(f"Hints from the source, {len(r['hints'])}, for a reader to judge:\n   " + "\n   ".join(r["hints"][:8]))


def films(path, options, seed, days):
    """All recognised things of one life, in order."""
    world, film = load(path).World(seed=seed, **options), Film()
    for _ in range(days):
        world.day()
        film.add(world.state())
    found = recognise(film.columns())
    for day, last, place, words, fits, kind in sorted((*e, kind) for kind in SHAPES for e in found[kind]):
        print(f"day {day:5} to {last:5}  {kind:18} {place}: {words}{'' if fits else '   (without its company)'}")


def main():
    if "--digest" in sys.argv:
        task = json.loads(sys.stdin.read())
        plan = {k: {a: tuple(b) if isinstance(b, list) else b for a, b in v.items()} for k, v in task["plan"].items()}
        print(digest(task["path"], task["options"], task["days"], plan))
        return
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("models", nargs="+")
    parser.add_argument("--quick", action="store_true", help="three worlds, five years, four times for each deed")
    parser.add_argument("--seeds", type=int, default=6)
    parser.add_argument("--first", type=int, default=0, help="first seed, for long sweeps in slices")
    parser.add_argument("--years", type=int, default=10)
    parser.add_argument("--times", type=int, default=6, help="days on which each world meets the deeds")
    parser.add_argument("--jobs", type=int, default=1, help="processes, three at most")
    parser.add_argument("--limit", type=int, default=100, help="seconds for each model")
    parser.add_argument("--option", action="append", default=[], help="name=number for World()")
    parser.add_argument("--json", help="write everything here")
    parser.add_argument("--only", choices=["films"], help="list the things of one life")
    parser.add_argument("--short", action="store_true", help="only the marks")
    args = parser.parse_args()
    options = {k: int(v) if v.lstrip("-").isdigit() else v for k, v in (o.split("=", 1) for o in args.option)}
    if args.quick:
        args.seeds, args.years, args.times = 3, 5, 4
    results = []
    for path in args.models:
        if args.only:
            films(path, options, args.first, 365 * args.years)
            continue
        result = measure(path, options, args.seeds, args.years, args.times, args.jobs, args.limit, args.first)
        results.append(result)
        if not args.short:
            show(result)
            print()
    if results:
        print("".ljust(34) + "".join(f"{n:>3}" for n in DEMANDS) + "   + all checks hold, o half of them, - fewer or a key one fails (NO!)")
        for r in results:
            name = os.path.join(os.path.basename(os.path.dirname(r["model"])), os.path.basename(r["model"]))
            print(name[-33:].ljust(34) + "".join(f"{m:>3}" for m in verdicts(r).values()) + f"   {sum(c['holds'] for c in r['checks'])} of {len(r['checks'])} checks, {r['seconds']:.0f} s")
    if args.json:
        with open(args.json, "w", encoding="utf-8") as file:
            json.dump(results, file, default=str, indent=1)


if __name__ == "__main__":
    main()
