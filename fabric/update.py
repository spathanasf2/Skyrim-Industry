"""An old save meets a newer script. The save keeps every property that it knows [read in the program], and whatever is new comes from the plugin. The newer land has ten
more homes, farms that make a fifth less and one more field. Does the world go on, are the books right, and does the new table count?   python -B update.py [seed]"""
import os, shutil, subprocess, sys
from fractions import Fraction
from pathlib import Path
import same, model
from sliced import Sliced, pex, fake_game
HERE = Path(__file__).resolve().parent; ROOM = same.build_script.BUILD / "newer"; NEW = ROOM / "fabric"

if __name__ == "__main__":
    shutil.rmtree(ROOM, ignore_errors=True); NEW.mkdir(parents=True)
    for n in ("core.py", "model.py", "build_script.py", "land.py", "SIFabricClock.psc"): shutil.copy(HERE / n, NEW / n)
    text = (NEW / "land.py").read_text(encoding="utf-8")
    for a, b in (("P0, FOLKS = PLACES, 240 * BIG", "P0, FOLKS = PLACES, 250 * BIG"), ("RATE = 5500,", "RATE = 4400,"), ('("the gardens of Riverwood",)', '("the gardens of Riverwood", )'), ("for n in (33, 34,", "for n in (43, 34,")):
        assert text.count(a) == 1, a; text = text.replace(a, b)
    (NEW / "land.py").write_text(text, encoding="utf-8")
    done = subprocess.run([sys.executable, "-B", "build_script.py"], cwd=NEW, capture_output=True, text=True, env={**os.environ, "PYTHONPATH": str(HERE.parent)}); assert "compiled" in done.stdout, done.stdout + done.stderr[-600:]
    tables = subprocess.run([sys.executable, "-B", "-c", "import build_script as b, json; s = b.Script(); s.text(); print(json.dumps([s.numbers and list(s.numbers), list(s.rows), {b.table(n, v): list(v) for n, v in s.tables.items()}]))"], cwd=NEW, capture_output=True, text=True)
    import json; numbers, rows, plugin = json.loads(tables.stdout)
    script = same.build_script.Script(); script.text(); saved = {same.build_script.table(n, v): list(v) for n, v in script.tables.items()}
    w = model.World(int(sys.argv[1]) if len(sys.argv) > 1 else 34, past=5)
    game = Sliced([pex.read((ROOM / "build" / "fabric" / "scripts" / "SIFabric.pex").read_bytes())], frame=Fraction(1, 60)); game.limit = 10 ** 12
    books = game.add(fake_game.Quest("fabric", True, True), 0x800, "fabric.esp"); cap = same.cap
    print("rows and numbers that the newer script has and the save does not:", [n for n in numbers if n not in script.numbers] + [n for n in rows if n not in script.rows], "| tables that come from the new plugin:", [n for n in plugin if n not in saved])
    game.attach(books, "SIFabric", **{"s" + cap(n): getattr(w, n) for n in numbers}, **{"m" + cap(n): list(getattr(w, n)) for n in rows}, **{n: saved.get(n, v) for n, v in plugin.items()})
    s = books.scripts["sifabric"]; total = lambda: sum(s["mCoin"]) + sum(s["mPot"]) - s["sSea"]; before = total()
    for i in range(model.LAST, model.LAST + 10): game.call(books, "Newcomer", i, 0, 100)
    folk = sum(s["mFolk"])
    for d in range(60): game.call(books, "Day")
    late = sum(1 for i in range(model.P0, model.LAST + 10) if s["mSeen"][i] < s["sDays"] - 8)
    print(f"sixty days after the update: coin {before} -> {total()}, homes {folk} -> {sum(s['mFolk'])}, homes without their weekly turn {late}, the newcomers live in {sorted(set(s['mTown'][i] for i in range(model.LAST, model.LAST + 10)))} and {sum(s['mBoss'][i] >= 0 for i in range(model.LAST, model.LAST + 10))} of them have work")
    shutil.rmtree(ROOM, ignore_errors=True)
