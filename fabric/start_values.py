"""What the plugin has to hold on the first day of every new game: a land that has already lived some years, as the script's own properties.
   python -B start_values.py [seed] [years]      writes build/fabric/start.json: {"SIFabric": {property: number or row}}"""
import json, sys
from pathlib import Path
import build_script, model

if __name__ == "__main__":
    seed, years = (int(sys.argv[i]) if len(sys.argv) > i else d for i, d in ((1, 34), (2, 5)))
    script = build_script.Script(); script.text(); w = model.World(seed, past=years); w.check(); cap = build_script.cap
    out = {**{"s" + cap(n): getattr(w, n) for n in script.numbers}, **{"m" + cap(n): list(getattr(w, n)) for n in script.rows}, **{build_script.table(n, v): list(v) for n, v in script.tables.items()}}
    (build_script.BUILD / "start.json").write_text(json.dumps({"SIFabric": out}), encoding="ascii")
    rows = [v for v in out.values() if type(v) is list]
    print(f"seed {seed} after {years} years: {len(rows)} rows and tables with {sum(map(len, rows))} numbers, the longest {max(map(len, rows))}, {len(out) - len(rows)} single numbers; coin {sum(w.coin) + sum(w.pot)}, hungry {sum(h > 0 for h in w.hunger)} homes, strongrooms {w.kind.count(model.KEEP)}")
