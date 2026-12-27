"""Coin that comes and goes: forty years alone, an adventurer who spends every week, ten million given away, a miser who drains a town.
   python -B tides.py [first] [worlds] [folder of the model] [option=value ...]"""
import os, sys
from concurrent.futures import ProcessPoolExecutor
from statistics import median as med
first, n = int(sys.argv[1]), int(sys.argv[2]); folder = os.path.abspath(sys.argv[3]); options = {k: int(v) for k, v in (x.split("=") for x in sys.argv[4:])}
sys.path.insert(0, folder)
import model as m
G = m.GOODS; T = m.TOWNS

def coin(w): return (sum(w.coin) + sum(w.pot)) / 1000
def mean(w, g): return sum(w.talk[t * G + g] for t in range(T)) / T
def hungry(w): return sum(h > 0 for h in w.hunger)
def firms(w, ks): return sum(w.kind[f] in ks and w.hands[f] > 0 for f in range(m.GROUND0, m.PLACES))
def heads(w, ks): return sum(w.hands[f] for f in range(m.GROUND0, m.PLACES) if w.kind[f] in ks)
def look(w): return [coin(w), w.talk[0], mean(w, 0), mean(w, 4), w.paid[0], hungry(w), firms(w, range(8)), heads(w, (3,)), sum(w.idle[:T]), w.kind[m.FREE:].count(-1)]
KEYS = "coin/1000", "bread W", "bread", "tools", "wage W", "hungry", "firms", "smiths", "idle", "free"

def alone(seed):
    w = m.World(seed, past=0, **options); out = []; s = [0] * 10; k = 0
    for d in range(365 * 40):
        w.day()
        if d % 28 == 0: s = [a + b for a, b in zip(s, look(w))]; k += 1
        if (d + 1) % 3650 == 0: out.append([a / k for a in s]); s = [0] * 10; k = 0
    w.check(); return out

def spender(x):
    seed, much = x; w = m.World(seed, past=3, **options); a = w.copy(); out = []; r = []; spent = 0
    for wk in range(156):
        left = much
        for g in ("arms", "tools", "fine", "cloth", "ale", "food"):
            c = min(left * 10 // max(1, a.talk[m.WARES.index(g)]), 40)
            if c > 0: x0 = a.minted; a.do("buy", town="Whiterun", good=g, count=c); left -= a.minted - x0
        spent += much - left
        for _ in range(7): a.day(); w.day()
        r.append((a.talk[0] / w.talk[0], a.paid[0] / w.paid[0], mean(a, 0) / mean(w, 0), mean(a, 4) / mean(w, 4), coin(a) / coin(w)))
        if wk in (25, 51, 103, 155): out.append([sum(v[j] for v in r[-8:]) / 8 for j in range(5)])
    return out + [spent / 156]

def giver(x):
    seed, years = x; w = m.World(seed, past=3, **options); a = w.copy(); out = []; a.do("give", town="Whiterun", coin=10_000_000); top = 0
    for d in range(365 * years + 1):
        if d in MARKS: out.append((look(a), look(w)))
        a.day(); w.day(); top = max(top, max(a.talk[:T * G]))
    a.check(); return out + [top]
MARKS = 91, 182, 365, 730, 1095, 1460, 1825, 2555, 3285

def miser(seed):
    w = m.World(seed, past=3, **options); a = w.copy(); out = []
    for wk in range(156):
        if wk < 26: a.do("steal", town="Haafingar", holder="people", coin=3000); a.do("steal", town="Haafingar", holder="market", coin=3000)
        for _ in range(7): a.day(); w.day()
        if wk in (25, 51, 103, 155): out.append([sum(v.coin[i] for i in range(m.P0, m.LAST) if v.town[i] == 1) for v in (a, w)] + [coin(a), coin(w), a.folk[1], w.folk[1]])
    return out

if __name__ == "__main__":
    S = range(first, first + n)
    with ProcessPoolExecutor(9) as p:
        A = p.map(alone, S); B = {c: p.map(spender, [(s, c) for s in S]) for c in (300, 1400)}; C = p.map(giver, [(s, 9) for s in S[:max(3, n // 2)]]); D = p.map(miser, S)
        A = list(A); print(folder[-6:], options, "\nalone, by decade: " + " ".join(f"{k:>9}" for k in KEYS))
        for j in range(4): print("                  " + " ".join(f"{sum(r[j][k] for r in A) / n:9.0f}" for k in range(10)))
        for c in B:
            R = list(B[c]); print(f"spends {med(r[4] for r in R):.0f} a week: bread, wage W; bread, tools, coin of the land: " + " | ".join(f"{q}: " + " ".join(f"{med(r[j][k] for r in R):.2f}" for k in range(5)) for j, q in enumerate(("1/2 y", "1 y", "2 y", "3 y"))))
        C = list(C); print(f"ten million, highest price {max(r[-1] for r in C):,}\n     day " + " ".join(f"{k:>12}" for k in KEYS))
        for j, d in enumerate(MARKS): print(f"   {d:5} " + " ".join(f"{med(r[j][0][k] for r in C):6.0f}/{med(r[j][1][k] for r in C):<5.0f}" for k in range(10)))
        D = list(D); print("miser: purses of the town, coin of the land, homes there: " + " | ".join(" ".join(f"{med(r[j][k] for r in D):.0f}/{med(r[j][k + 1] for r in D):.0f}" for k in (0, 2, 4)) for j in range(4)))
