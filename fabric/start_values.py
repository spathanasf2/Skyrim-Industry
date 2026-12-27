"""The land with which every game begins: one that has already lived for years, on 17 Last Seed. All players get the same one. When it joins a
game it gets a luck of its own (SIFabricClock.psc), so it has to be an ordinary land, or everybody would begin with the same dearth.

   python -B start_values.py [write] [file]         the land for the plugin, {property of SIFabric: number or row}. integration/land.py asks for it
   python -B start_values.py usual [lands]          what the two towns show in the long run, for USUAL and USUAL_HOMES in integration/land.py
   python -B start_values.py search [first] [lands] which lands would do. After a change of the rules another one may have to be chosen

It is seven years old, because 7 x 365 days are whole weeks. With another number the paydays would fall on another day of the week as soon as the
years before count as days below nought, and the first week would have two or none. Only one land in a thousand is ordinary in everything
at once, so the search gives each land several last years, with other dice.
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

SEED, LUCK, YEARS = 149, 9, 7  # The dice of all years but the last, those of the last one, and how many
LAST_YEARS = 12
STAMPS = "seen away shame coat armed neat when until shut owing patrol".split()  # Rows of days. eta is one as well, but there 0 is no day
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
    """What is not ordinary about this land, as sentences. None if a game can begin with it."""
    found = []
    for town, t in TOWNS.items():
        for good, number in (("bread", BREAD), ("ale", ALE), ("iron", IRON)):
            if abs(sign(world, t, number) - USUAL[good]) * 5 > USUAL[good]:
                found.append(f"{good} in {town} stands at {sign(world, t, number)}, usual are {USUAL[good]}")
        if abs(sign(world, t, HOMES) - USUAL_HOMES[town]) * 10 > USUAL_HOMES[town]:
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
