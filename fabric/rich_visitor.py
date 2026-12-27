"""A visitor with ten million coins, against all 68,000 of the land. Four ways to use them, each beside a twin where nothing happens.
Counts numbers that do not fit into 32 bits as well (dialect.py).   python -B helga.py way [first] [worlds] [years] [coins]"""
import sys, collections, statistics as st
import dialect
model, lines = dialect.load(); m = model
WAY = sys.argv[1]; first, n, years, RICH = (int(sys.argv[i]) if len(sys.argv) > i else d for i, d in ((2, 9800), (3, 3), (4, 5), (5, 10_000_000)))
TOWN = "Whiterun"

def act(w, day, left):
    before = w.minted
    if WAY == "gives" and day == 0: w.do("give", town=TOWN, coin=left)
    if WAY == "stores" and w.bank[m.STRANGER] < 0 and w.saved[m.STRANGER] == 0: w.do("deposit", town=TOWN, coin=left)
    if WAY == "buys" and day % 7 == 0:
        for g in m.WARES: w.do("buy", town=TOWN, good=g, count=400)
    if WAY == "owns" and day % 7 == 0:
        for k in m.TRADES[:8]:
            for _ in range(6):
                was = w.minted; w.do("buy_place", town=TOWN, kind=k, coin=left)
                if w.minted == was: break
    return w.minted - before

def look(w):
    s = w.state(); T = s["towns"]; t = T[TOWN]; all_ = T.values()
    return dict(coin=s["coin"] / 1000, bread=t["prices"]["food"], far=st.median(x["prices"]["food"] for k, x in T.items() if k != TOWN), wage=t["wage"], people=t["people"], hungry=t["hungry"], hungry_land=sum(x["hungry"] for x in all_),
                robbers=sum(x["robbers"] for x in all_), guards=sum(x["work"]["guards"] for x in all_), rooms=sum(x["services"]["keeping"] for x in all_), firms=sum(x["firms"] for x in all_), idle=sum(x["idle"] for x in all_))

marks = [28, 91, 182, 365] + [365 * y for y in range(2, years + 1) if y in (2, 3, 5, 10)]
rows = {d: ([], []) for d in marks}; spent = []; died = 0
for seed in range(first, first + n):
    w = model.World(seed, past=3); a = w.copy(); left = RICH; used = 0
    for d in range(365 * years + 1):
        if left > 0 and WAY != "nothing":
            x = act(a, d, left); left -= x; used += x
        if d in rows: rows[d][0].append(look(a)); rows[d][1].append(look(w))
        a.day(); w.day()
        if d % 100 == 0: a.check()
    spent.append(used)
print(f"{WAY}: {n} worlds, coins that came in {sorted(spent)}; largest number {max(dialect.top.values()):,} of 2,147,483,647, too large in {sum(v > dialect.LIMIT for v in dialect.top.values())} lines, wrong divisions {sum(dialect.wrong.values())}")
for k in [k for k, v in dialect.top.items() if v > dialect.LIMIT]: print(f"   TOO LARGE {dialect.top[k]:,} line {k}: {lines[k - 1].strip()[:140]}")
for (line, op), c in dialect.wrong.most_common(5): print(f"   wrong {c} times line {line} {op}: {lines[line - 1].strip()[:140]}")
for k in sorted(dialect.top, key=dialect.top.get, reverse=True)[:14]:
    if dialect.top[k] > 150_000_000: print(f"   top {dialect.top[k]:>14,} line {k}: {lines[k - 1].strip()[:170]}")
keys = list(rows[marks[0]][0][0])
print("   day   " + " ".join(f"{k:>13}" for k in keys))
for d in marks: print(f"   {d:5} " + " ".join(f"{st.median(r[k] for r in rows[d][0]):6.0f}/{st.median(r[k] for r in rows[d][1]):<6.0f}" for k in keys))
