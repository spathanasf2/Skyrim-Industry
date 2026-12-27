"""The land with which every game begins: one that has already lived for years, on 17 Last Seed. All players get the same one. When it joins a
game it gets a luck of its own (SIFabricClock.psc). So it has to be ordinary twice: on its first day, or everybody would begin with the same
dearth, and in its ground and its people, or one town would be dear for years whatever happens there. A dear town tells nobody anything.

   python -B start_values.py [write] [file]         the land for the plugin, {property of SIFabric: number or row}. integration/land.py asks for it
   python -B start_values.py usual [lands]          what the two towns show in the long run, for USUAL and USUAL_HOMES in integration/land.py
   python -B start_values.py search [first] [lands] which lands have an ordinary first day. After a change of the rules another one may have to be chosen
   python -B start_values.py weeks [seed luck]      its first eight weeks with six lucks: does a gold rain fill the inns, and have the farms of Whiterun hands to pay
   python -B start_values.py year [lives] [day] [seed luck]   what the first year of many lives of a start land shows, in percent of the usual.
                                                    day is the one on which it joins the calendar, as in a game that has gone on

It is seven years old, because 7 x 365 days are whole weeks. With another number every payday would fall on another day of the week as soon as the
years before count as days below nought.

HOW THIS ONE WAS FOUND. Nobody writes the paydays down since step 2, and strongrooms live from what they earn, so everything was measured anew. 140 lands gave
bread 75, ale 98 and iron 225 percent of the stock game's prices, 44 homes in Whiterun and 64 in Riften. Of the last days of about 125 lands with twelve last
years each 40 were without complaints(). Then each had 8 first years and its first eight weeks with six lucks (`weeks`): in some of them the inns brew so little at
first that their taps are dry after payday, and then no gold in the world brings a guest there. In land 102 with the luck 3 a gold rain fills the inn of
Whiterun on 96 and that of Riften on 98 of 100 evenings. In 60 first years the six middles lie between 78 and 114 percent of the usual, and between 72 and 133 if
it joins in another season. The hands of Whiterun's farms are paid on the sixth day, only Pelagia's on the second and then with the others, those of Riften on the
fifth.
"""
import json
import os
import sys
from multiprocessing import Pool
from pathlib import Path

import build_script
import model

sys.path.append(str(build_script.HERE.parent))
from integration.land import ALE, BREAD, HOMES, INN, IRON, TOWNS, USUAL, USUAL_HOMES  # noqa: E402

SEED, LUCK, YEARS = 102, 3, 7  # The dice of all years but the last, those of the last one, and how many
LAST_YEARS = 12
STAMPS = "seen away shame coat armed neat when until shut owing patrol payon".split()  # Rows of days. eta is one as well, but there 0 is no day
WORKERS = min(5, os.cpu_count() or 1)


def values(world):
    """Every property of SIFabric as this land has it."""
    script, cap = build_script.Script(), build_script.cap
    script.text()  # Finds out what the script needs
    return {**{"s" + cap(name): getattr(world, name) for name in script.numbers},
            **{"m" + cap(name): list(getattr(world, name)) for name in script.rows},
            **{build_script.table(name, row): list(row) for name, row in script.tables.items()}}


def sign(world, town, number):
    return world.sign[town * model.SIGNS + number]


def moved(world, days, seed=None):
    """The same land on another day of the calendar, as Join() in SIFabricClock.psc takes it there."""
    world = world.copy()
    world.days += days
    for name in STAMPS:
        setattr(world, name, model.Row([x + days for x in getattr(world, name)]))
    world.eta = model.Row([max(1, x + days) if x else 0 for x in world.eta])
    world.seed = world.seed if seed is None else seed
    return world


def start(seed=SEED, luck=LUCK, world=None):
    """The land on the first day of the game. world is the same one a year before that."""
    world = world.copy() if world else grown(seed)
    world.seed = luck
    for _ in range(365):
        world.day()
    return moved(world, -365 * YEARS)


def grown(seed):
    world = model.World(seed, past=0)
    for _ in range(365 * (YEARS - 1)):
        world.day()
    return world


def evenings(world, weeks=4):
    """How many guests the two inns have on each day of the week, in the middle of the next weeks. The first is the day after today."""
    world, seen = world.copy(), {town: [0] * 7 for town in TOWNS}
    for day in range(7 * weeks):
        world.day()
        for town, t in TOWNS.items():
            seen[town][day % 7] += sign(world, t, INN)
    return {town: [n / weeks for n in row] for town, row in seen.items()}


def complaints(world):
    """What is not ordinary about this day, as sentences. None if a game can begin with it. A price within a third is one step of a loaf or a
    bottle away from the usual at most, so nothing jumps to the double or to half on the first load."""
    found = []
    for town, t in TOWNS.items():
        for good, number in (("bread", BREAD), ("ale", ALE), ("iron", IRON)):
            if abs(sign(world, t, number) - USUAL[good]) * 3 > USUAL[good]:
                found.append(f"{good} in {town} stands at {sign(world, t, number)}, usual are {USUAL[good]}")
        if abs(sign(world, t, HOMES) - USUAL_HOMES[town]) * 6 > USUAL_HOMES[town]:
            found.append(f"{sign(world, t, HOMES)} homes in {town}, usual are {USUAL_HOMES[town]}")
    hungry = sum(hunger > 0 for hunger in world.hunger)
    if hungry * 20 > model.FOLKS:
        found.append(f"{hungry} homes are hungry")
    if world.kind.count(model.KEEP) < 2:
        found.append("fewer than two strongrooms")
    if not found:
        for town, row in evenings(world).items():
            best, second, third = sorted(row, reverse=True)[:3]
            if best < 12 or best < 1.25 * second or best < 2 * third:  # The evening after a payday is still a good one
                found.append(f"no clear payday at the inn of {town}")
    return found


def _look(seed):
    before, found = grown(seed), []
    for luck in range(1, LAST_YEARS + 1):
        world = start(luck=luck, world=before)
        found.append((seed, luck, complaints(world), [sign(world, t, i) for t in TOWNS.values() for i in (BREAD, ALE, IRON, HOMES)]))
    return found


def _live(seed):
    """Two years of one land, a look a week."""
    world, rows = start(1_000_000 + seed, seed), []
    for week in range(104):
        for _ in range(7):
            world.day()
        rows.append([[sign(world, t, i) for i in (BREAD, ALE, IRON, HOMES)] for t in TOWNS.values()])
    return rows


def _first_year(job):
    """What bread, ale, iron and homes show on every day of one first year, the day of joining before them."""
    world, day, seed = job
    world, rows = moved(world, day, seed), []
    for _ in range(366):
        rows.append([[sign(world, t, i) for i in (BREAD, ALE, IRON, HOMES)] for t in TOWNS.values()])
        world.day()
    return rows


def first_years(lives, day=0, seed=SEED, luck=LUCK):
    """{(town, good): percent of the usual on every day, one row for each life}. The homes are numbers, not percent."""
    before = start(seed, luck)
    with Pool(WORKERS) as pool:
        years = pool.map(_first_year, [(before, day, 7919 * life + day + 1) for life in range(lives)], 1)
    names = (*USUAL, "homes")
    return {(town, name): [[look[j][i] * 100 // USUAL.get(name, 100) for look in rows] for rows in years]
            for j, town in enumerate(TOWNS) for i, name in enumerate(names)}


def part(rows, share):
    """What so great a share of all days stays below."""
    days = sorted(value for row in rows for value in row[1:])
    return days[int(share * (len(days) - 1))]


def year(lives, day=0, *land):
    """A line for each town and good."""
    from integration.wares import GOODS, nearest  # The prices that somebody in a shop sees
    goods = {"bread": GOODS[0], "ale": GOODS[1], "iron": GOODS[3]}
    for (town, name), rows in first_years(lives, day, *land).items():
        line = f"{town:8} {name:5} middle {part(rows, 0.5):3}, one day in ten below {part(rows, 0.1):3} and one above {part(rows, 0.9):3}"
        if name in goods:
            above, below = (sum(test(value) for row in rows for value in row[1:]) / lives for test in (lambda x: x > 150, lambda x: x < 67))
            steps = [[nearest(goods[name], value) for value in row[:31]] for row in rows]
            seen = [sum(a != b for a, b in zip(row, row[1:])) for row in steps]
            line += f". Days of the year above 150: {above:.0f}, below 67: {below:.0f}. Another price on {sum(seen) / lives:.1f} of the first 30 days, in {sum(map(bool, seen))} of {lives} lives"
        print(line, flush=True)


def rain(world, town, coins=60):
    """How many homes sit at the inn of a town, tonight or tomorrow, whichever is more, if everybody there finds so many coins today."""
    world = world.copy()
    for home in range(model.P0, model.LAST):
        if world.town[home] == town:
            world.coin[model.STRANGER] += coins
            world.gift(home, coins)
    seen = []
    for _ in range(2):
        world.day()
        seen.append(sign(world, town, INN))
    return max(seen)


def weeks(seed=SEED, luck=LUCK, lucks=6, days=56):
    """{town: percent of evenings, one in three, on which such a rain brings half as many guests as the fullest evening of the week before}, and {farm of
    Whiterun: how many hands stood in line on each payday, without the master}."""
    first, filled, lines = start(seed, luck), {town: [] for town in TOWNS}, {f: [] for f in range(model.GROUND0, model.GROUND0 + 3)}
    for own in range(1, lucks + 1):
        world = moved(first, 0, own)
        for day in range(days):
            for f, row in lines.items():
                if world.payon[f] == world.days + 1:
                    row.append(sum(world.boss[i] == f and world.owner[f] != i for i in range(model.P0, model.LAST)))
            if day > 5 and day % 3 == 0:
                for town, t in TOWNS.items():
                    filled[town].append(2 * rain(world, t) >= max(world.inn[7 * t:7 * t + 7]))
            world.day()
    return {town: 100 * sum(row) // len(row) for town, row in filled.items()}, lines


def usual(lands):
    """The middle of bread, ale and iron over both towns, and of the homes in each of them."""
    with Pool(WORKERS) as pool:
        looks = [look for rows in pool.imap_unordered(_live, range(lands)) for look in rows]

    def middle(row):
        return sorted(row)[len(row) // 2]
    return ([middle([town[i] for look in looks for town in look]) for i in range(3)],
            {town: middle([look[j][3] for look in looks]) for j, town in enumerate(TOWNS)})


def search(first, lands):
    with Pool(WORKERS) as pool:
        for rows in pool.imap_unordered(_look, range(first, first + lands)):
            for seed, luck, found, signs in rows:
                if len(found) < 2:
                    print(f"seed {seed}, luck {luck}: {signs}", "; ".join(found) or "WOULD DO", flush=True)


def main():
    what, *more = sys.argv[1:] or ["write"]
    if what == "usual":
        print(*usual(int(more[0]) if more else 60))
    elif what == "search":
        search(*map(int, more or (1, 60)))
    elif what == "weeks":
        print(*weeks(*map(int, more)))
    elif what == "year":
        year(*map(int, more or (20,)))
    else:
        world = start()
        world.check()
        wrong, out = complaints(world), values(world)
        if wrong:
            print("not an ordinary land: " + "; ".join(wrong))
        target = Path(more[0]) if more else build_script.BUILD / "start.json"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(out), encoding="ascii")
        rows = [row for row in out.values() if isinstance(row, list)]
        print(f"seed {SEED}, luck {LUCK} after {YEARS} years: {len(rows)} rows and tables with {sum(map(len, rows))} numbers, coin {sum(world.coin) + sum(world.pot)}")


if __name__ == "__main__":
    main()
