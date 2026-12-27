"""One page about a version of the fabric: who starves, how nervous prices are, what danger grows, who is on the road, who lives where.
   python -B gauge.py [first seed] [worlds] [years] [option=value ...]"""
import collections, math, sys
from concurrent.futures import ProcessPoolExecutor
import model as m
P0, L, T, G = m.P0, m.LAST, m.TOWNS, m.GOODS
CAPITALS = 0, 1, 2, 3, 4

def job(x):
    seed, years, o = x; w = m.World(seed, past=1, **o); c = collections.Counter(); film = []; crops = []; pairs = collections.Counter(); wood = []
    was = list(w.town)
    for d in range(365 * years):
        w.day()
        for i in range(P0, L):
            if w.town[i] != was[i]: c["moves"] += 1; was[i] = w.town[i]
        c["road"] += sum(w.going)
        for a in range(5):
            for b in range(a): pairs[a, b] += w.going[a * m.WIDE + b] + w.going[b * m.WIDE + a] > 0
        if d % 7: continue
        c["weeks"] += 1; n = [0] * T; own = [w.coin[i] + w.saved[i] - w.debt[i] for i in range(P0, L)]; order = sorted(range(L - P0), key=own.__getitem__)
        for r, j in enumerate(order):
            i = P0 + j; q = r * 4 // (L - P0); c["n", q] += 1
            if w.hunger[i] > 0: c["h", q] += 1; n[w.town[i]] += 1; c["pays"] += w.coin[i] + w.saved[i] >= w.talk[w.town[i] * G] * 7 // 10 + 1
        h = sum(n); c["hungry"] += h; c["worst"] = max(c["worst"], h)
        have = sum(w.coin) + sum(w.pot); c["saved"] += sum(w.saved) / have; c["tills in boxes"] += sum(w.saved[:P0]) / have; c["loans"] += sum(w.debt) / have; c["lent"] += sum(w.lent) / have; c["coin"] += have
        kinds = [w.kind[f] for f in range(m.FREE, m.PLACES)]; c["keep"] += kinds.count(m.KEEP); c["nokeep"] += m.KEEP not in kinds
        for k, name in enumerate(m.HEADS): c[name] += sum(w.crowd[t * m.KINDS + k] for t in range(T))
        c["idle"] += sum(w.idle[:T]); c["wage"] += sum(w.paid[:T]) / T; c["free"] += kinds.count(-1); c["leastfree"] = min(c["leastfree"] or 999, kinds.count(-1))
        c["firms"] += sum(w.kind[f] >= 0 and w.kind[f] < m.BAND and w.hands[f] > 0 for f in range(m.GROUND0, m.PLACES))
        for g in range(8): c["p", g] += sum(w.talk[t * G + g] for t in range(T)) / T
        c["bare"] += sum(w.shelves(t * G) == 0 for t in range(T)) / T; c["low"] += sum(w.folk[t] < 3 for t in range(T)) / T
        film.append([math.log(w.talk[t * G]) for t in range(T)] + [math.log(w.talk[t * G + 4]) for t in range(T)]); crops.append(sum(w.crop[:T]) / T)
        c["patrol"] += any(w.patrol[t] >= w.days for t in range(T)); c["insured"] += any(w.surety[f] >= 0 for f in range(m.FREE, m.PLACES)); c["enemy"] += any(w.kind[f] == m.BAND and w.owner[f] >= 0 for f in range(m.FREE, m.PLACES))
    w.check(); W = len(film)
    for i in range(P0, L):
        t = w.town[i]; s = m.LORD[t]; c["sn", s] += 1; c["ss", s] += w.side[i] == m.SIDE0 + 1; c["bn"] += t == 3; c["br"] += t == 3 and w.race[i] == 2; c["home"] += t == w.native[i]
    jump = sorted(abs(film[k + 4][t] - film[k][t]) for k in range(W - 4) for t in CAPITALS); iron = sorted(abs(film[k + 4][T + t] - film[k][T + t]) for k in range(W - 4) for t in CAPITALS)
    c["jump"] = jump[len(jump) // 2]; c["iron"] = iron[len(iron) // 2]; c["quiet"] = sum(v < .18 for v in jump) / len(jump)
    for t in CAPITALS:
        v = [math.exp(r[t]) for r in film]; mu = sum(v) / W; c["swing"] += (sum((q - mu) ** 2 for q in v) / W) ** .5 / mu / 5
        lv = [r[t] for r in film]; mu = sum(lv) / W; by = collections.defaultdict(list)
        for k, q in enumerate(lv): by[k * 7 % 365 // 30].append(q)
        c["season"] += sum(len(b) * (sum(b) / len(b) - mu) ** 2 for b in by.values()) / max(1e-9, sum((q - mu) ** 2 for q in lv)) / 5
    y = [sum(crops[k:k + 52]) / 52 for k in range(0, W - 51, 52)]; c["harvest"] = min(y) / (sum(y) / len(y))
    c["pairs"] = sum(pairs.values()) / 10 / 365 / years
    return c

def show(a, n, years, o):
    with ProcessPoolExecutor(3) as p: R = list(p.map(job, [(s, years, o) for s in range(a, a + n)]))
    c = collections.Counter()
    for r in R:
        for k, v in r.items(): c[k] += v
    W = c["weeks"]; p = lambda k: 100 * c[k] / W; H = m.FOLKS / 100
    print(f"{n} worlds, {years} years {o or ''}")
    print(f"hungry {c['hungry'] / W / H:.1f}%, worst week {c['worst'] / n / H:.0f}% (most {max(r['worst'] for r in R) / H:.0f}%); by quarter of wealth, poorest first " + " ".join(f"{100 * c['h', q] / c['n', q]:.1f}" for q in range(4)) + f"; of the hungry could pay a week of bread {100 * c['pays'] / max(1, c['hungry']):.0f}%; bare bread shelves {p('bare'):.0f}%")
    print(f"bread in the five large towns moves {100 * (math.exp(c['jump'] / n) - 1):.0f}% in four weeks, less than a fifth in {100 * c['quiet'] / n:.0f}% of months, swing {100 * c['swing'] / n:.0f}%, by the month of the year {100 * c['season'] / n:.0f}%; iron {100 * (math.exp(c['iron'] / n) - 1):.0f}%; worst harvest {100 * c['harvest'] / n:.0f}% of the mean")
    print("prices " + " ".join(f"{name} {c['p', g] / W:.0f}" for g, name in enumerate(m.WARES)) + f", wage {c['wage'] / W:.0f}, coin {c['coin'] / W:.0f}")
    print("heads " + " ".join(f"{k} {c[k] / W:.1f}" for k in m.HEADS) + f", idle {c['idle'] / W:.0f}, firms {c['firms'] / W:.0f}, free numbers {c['free'] / W:.0f} (least {min(r['leastfree'] for r in R)})")
    print(f"strongrooms {c['keep'] / W:.1f}, none in {p('nokeep'):.0f}% of weeks; savings {p('saved'):.1f}% of all coin (of tills {p('tills in boxes'):.1f}), loans {p('loans'):.1f}% (of strongrooms {p('lent'):.1f}); patrols {p('patrol'):.0f}% of weeks, insured cart {p('insured'):.0f}%, enemy band {p('enemy'):.0f}%")
    print(f"carts on the road {c['road'] / W / 7:.1f}, one between two of the five capitals on {100 * c['pairs'] / n:.0f}% of days; a home moves {c['moves'] / n / years / m.FOLKS:.2f} times a year, at home {100 * c['home'] / n / m.FOLKS:.0f}%; Stormcloak homes in Stormcloak holds {100 * c['ss', 1] / max(1, c['sn', 1]):.0f}%, in the Empire's {100 * c['ss', 0] / max(1, c['sn', 0]):.0f}%, Bretons in the Reach {100 * c['br'] / max(1, c['bn']):.0f}%; towns under three homes {p('low'):.1f}%")

if __name__ == "__main__":
    v = [int(x) for x in sys.argv[1:] if "=" not in x]
    show(*(v + [100, 9, 5][len(v):]), {k: int(x) for k, x in (z.split("=") for z in sys.argv[1:] if "=" in z)})
