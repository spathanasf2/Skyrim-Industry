"""Lets the compiled script live beside the model in the simulated game and compares every number every day. Counts what it costs.
    python -B same.py [days] [seed] [years lived before] [deeds] [old]
deeds: the visitor does something on every second day. old: a save of the first land goes on, from the middle of a day, with the numbers of strangers in every row
that it does not know. renew() has to put that right in both."""
import collections, random, sys, time
from fractions import Fraction
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from sliced import Sliced, pex, fake_game  # noqa: E402
import build_script, model  # noqa: E402

cap = build_script.cap

def start(world, frame=Fraction(1, 60)):
    script = build_script.Script()
    script.text()
    game = Sliced([pex.read((build_script.BUILD / "scripts" / "SIFabric.pex").read_bytes())], frame=frame)
    game.limit = 10 ** 12
    quest = game.add(fake_game.Quest("fabric", True, True), 0x800, "fabric.esp")
    game.attach(quest, "SIFabric", **{"s" + cap(n): getattr(world, n) for n in script.numbers}, **{"m" + cap(n): list(getattr(world, n)) for n in script.rows},
                **{build_script.table(n, v): list(v) for n, v in script.tables.items()})
    return game, quest, script

def different(quest, world, script):
    mine = quest.scripts["sifabric"]
    for n in script.numbers:
        if mine["s" + cap(n)] != getattr(world, n):
            return n, mine["s" + cap(n)], getattr(world, n)
    for n in script.rows:
        a, b = list(mine["m" + cap(n)]), list(getattr(world, n))
        if a != b:
            return n, [(i, x, y) for i, (x, y) in enumerate(zip(a, b)) if x != y][:6]

DEEDS = "loot loot lift gift shop sell sell haul deposit withdraw lend settle acquire watch bar labour snatch snatch absent absent room room drop drop pick handed handed handed refill bought bought sold sold".split()

# Every row that a save of the first breathing land (town-4 to town-4b) knows. What is newer an old save gets from the plugin, with the numbers of other people. So
# renew() has to set it. Never add a name here
KNOWN = set("""boss food hunger pays seen skill craft coat gems armed neat away shame saved bank chill race faith side native looks kind home owner good stock in1 in2 gear
    wear done rest hands open wage ask more shy last eta gain rich soil owed lent rate fee back shut until guard surety after behind mine prior fund sells gave owing brought
    brings team safe town coin debt lender cost_ missed when what whom much posted first talk news wont paid fear tries bait regard shelf asked unmet passed flow sky cold pot
    patrol harm ills idle folk purse wealth drain stalls crop passer gang levy shutroad inn pious crowd sign kept dearest cheapest going freight""".split())

def older(world, parts, rows, junk=7):
    """The same people in a save of the first land: in the middle of a day, and with numbers in the newer rows (of all that the script has) that mean nothing. Returns the
    names of those rows."""
    fresh = sorted(set(rows) - KNOWN)
    world.begin()
    for _ in range(parts):
        world.part()
    if world.phase == 5:  # In the first land people asked their purses once a week, so its days had no evening
        world.phase, world.turn_ = 3, model.P0
    for name in fresh:
        setattr(world, name, model.Row([junk] * len(getattr(world, name))))
    return fresh

def deed(world, game, quest, r):
    """The same deed of the visitor on both sides, through the same function of the books."""
    m = model; what = r.choice(DEEDS); mine = quest.scripts["sifabric"]; places = [f for f in range(m.GROUND0, m.PLACES) if world.kind[f] >= 0]; stands = [f for f in places if world.town[f] < m.OUT]
    anyone = lambda: r.choice([*range(m.TOWNS), *stands, *range(m.P0, m.LAST)]); t, u, g, n = r.randrange(m.TOWNS), r.randrange(m.TOWNS), r.randrange(8), r.randrange(1, 400)
    keeps = [f for f in places if world.kind[f] == m.KEEP] or places; full = [f for f in stands if world.stock[f] > 3 and world.good[f] < 8] or stands
    name, args = {"loot": ("loot", (anyone(), n)), "lift": ("lift", (r.choice(full), n // 20 + 1)), "gift": ("gift", (anyone(), n)), "shop": ("shop", (r.choice(full), 1 + n // 20)), "sell": ("sell", (t, t, g, 1 + n // 20, r.choice((0, 0, 50)))),
                  "haul": ("sell", (t, u, g, 1 + n // 4, 0)), "deposit": ("deposit", (r.choice(keeps), n)), "withdraw": ("withdraw", (m.STRANGER, n)), "lend": ("lend", (r.choice([x for x in places if world.kind[x] < 6] + [r.randrange(m.P0, m.LAST)]), n, 150)),
                  "settle": ("settle", (r.choice((0, 1, 2, 3, 4, 5, 6, 7)), t, n + 200)), "acquire": ("acquire", (r.choice(places), 3000)), "watch": ("watch", (r.choice([-1, *stands]), t, 9)), "bar": ("bar", (t, u, r.randrange(2))), "labour": ("labour", (r.choice(places), 7)), "snatch": ("snatch", (r.choice([f for f in places if world.laid[f] > 0] or places), n)), "absent": ("absent", (r.randrange(m.P0, m.LAST), 1 + n % 9)), "room": ("room_for", (t, n)), "drop": ("drop", (r.choice((t, model.WIDE + t)), r.choice((n, 30 * n, 3000 * n, 10002412)))), "pick": ("pick_up", (r.choice((t, model.WIDE + t)), n)),
                  "handed": ("handed", (r.choice([i for i in range(m.P0, m.LAST) if world.boss[i] >= 0 and world.laid[world.boss[i]] > 0] or [m.P0]), n // 9)), "refill": ("refill", (r.choice([f for f in places if world.laid[f] > 0] or places), n)),
                  "bought": ("bought", (t, g, 1 + n // 9, n)), "sold": ("sold", (t, g, 1 + n // 9, n))}[what]
    for row in (world.town, mine["mTown"]): row[m.STRANGER] = world.town[world.bank[m.STRANGER]] if what == "withdraw" and world.bank[m.STRANGER] >= 0 else t
    for row in (world.coin, mine["mCoin"]): row[m.STRANGER] = 5000 if what != "drop" else 20000000
    a, b = getattr(world, name)(*args), game.call(quest, cap(name), *args)
    assert a == b, (what, args, a, b)
    for row in (world.town, mine["mTown"]): row[m.STRANGER] = -1
    return what

def main():
    days, seed, years = (int(sys.argv[i]) if len(sys.argv) > i else d for i, d in ((1, 60), (2, 0), (3, 1)))
    w = model.World(seed, past=years)
    if "old" in sys.argv:
        script = build_script.Script(); script.text(); older(w, 5 + seed % 60, script.rows)
    game, quest, script = start(w)
    if "old" in sys.argv:
        w.renew(); game.call(quest, "Renew")
        while w.part() > 0: pass
        while game.call(quest, "Part") > 0: pass
    began, worst, last, clock = time.time(), 0, 0, float(game.clocks["real"])
    luck, done = random.Random(seed), collections.Counter()
    for d in range(days):
        if "deeds" in sys.argv and d % 2 == 0:
            done[deed(w, game, quest, luck)] += 1
        w.day()  # The very day with which everything else was measured
        game.call(quest, "Day")
        quest.scripts["sifabric"]["mCoin"][model.STRANGER] = 0  # What he took in is his
        n = game.count["instructions"]
        worst, last = max(worst, n - last), n
        bad = different(quest, w, script)
        if bad:
            print(f"DIFFERENT on day {w.days} of seed {seed}:", bad)
            return 1
    print(f"{dict(done) if done else ''} seed {seed}, {days} days after {years} years: every number the same every day. {last / days:.0f} instructions a day, {worst} on the busiest, "
          f"{(float(game.clocks['real']) - clock) / days:.2f} s a day in one thread at 60 frames ({time.time() - began:.0f} s here)", flush=True)

if __name__ == "__main__":
    sys.exit(main())
