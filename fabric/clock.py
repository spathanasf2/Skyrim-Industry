"""The clock of the fabric in the simulated game, driven by the calendar as the real game would drive it.   python -B clock.py [seed]
  1 thirty evenings one after the other, and thirty days at once (jail): the same world as the model, what the street shows meanwhile, how long it takes
  2 a second and a third caller while the first is at work, and a first one that dies in the middle of a day
  3 a theft at 24 moments of a day, a third of them with a save and a load right after it: how long the thief waits, and whether the books are right
  4 a theft while days are missing is refused
"""
import copy, random, sys
from fractions import Fraction
from pathlib import Path
import same, model
from sliced import Sliced, pex, fake_game
HERE = Path(__file__).resolve().parent
cap, table = same.cap, same.build_script.table
SHOWN = list(range(model.TOWNS * model.SIGNS))
WAYS = [a * 16 + b for a in range(5) for b in range(a)]

def setup(world, frame=Fraction(1, 60)):
    script = same.build_script.Script(); script.text()
    game = Sliced([pex.read((same.build_script.BUILD / "scripts" / f"{n}.pex").read_bytes()) for n in ("SIFabric", "SIFabricClock")], frame=frame); game.limit = 10 ** 12
    books = game.add(fake_game.Quest("fabric", True, True), 0x800, "fabric.esp"); clock = game.add(fake_game.Quest("clock", True, True), 0x801, "fabric.esp")
    game.attach(books, "SIFabric", **{"s" + cap(n): getattr(world, n) for n in script.numbers}, **{"m" + cap(n): list(getattr(world, n)) for n in script.rows}, **{table(n, v): list(v) for n, v in script.tables.items()})
    street = [game.add(fake_game.GlobalVariable(f"g{i}", 0.0), 0x900 + i, "fabric.esp") for i in SHOWN]; roads = [game.add(fake_game.GlobalVariable(f"r{i}", 0.0), 0xA00 + i, "fabric.esp") for i in range(len(WAYS))]
    game.attach(clock, "SIFabricClock", Books=books, Street=street, Shown=SHOWN, Roads=roads, Ways=WAYS)
    rest(game, game.start(clock, "OnInit"))  # From here on nobody calls it: its own timer wakes it every evening
    return game, books, clock, script, street, roads

def rest(game, *more):
    """Until nobody has anything left to do."""
    game.turn()
    while any(not t.done for t in (*game.threads, *more)):
        if not game.turn(): game.pass_time()

def morrow(game, days=1):
    """The calendar jumps, as in a bed or a jail, and what is due wakes."""
    game.jump(24 * days); game.turn()
    return next(t for t in game.threads if not t.done)

def right(world, street, roads): return all(int(g.value) == world.sign[i] for g, i in zip(street, SHOWN)) and all(int(g.value) == world.going[w] + world.going[w % 16 * 16 + w // 16] for g, w in zip(roads, WAYS))
total = lambda s: sum(s["mCoin"]) + sum(s["mPot"]) - s["sSea"]

if __name__ == "__main__":
    seed = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    w = model.World(seed, past=5)
    # 1
    a = w.copy(); game, books, clock, script, street, roads = setup(w); times = []; good = 0
    for d in range(1, 31):
        day = morrow(game); t0 = game.clocks["real"]; rest(game); times.append(float(game.clocks["real"] - t0)); a.day(); good += right(a, street, roads)
    print(f"1 thirty evenings, woken by its own timer: {'the same world as the model' if not same.different(books, a, script) else same.different(books, a, script)}, the street right on {good} of 30, {sum(times) / 30:.1f} s each at 60 frames, the longest {max(times):.1f} s", flush=True)
    for fps in (60, 30):
        game, books, clock, script, street, roads = setup(w, Fraction(1, fps)); before = [g.value for g in street]; day = morrow(game, 30); t0 = game.clocks["real"]; film = 0
        while not day.done:
            if not game.turn(): game.pass_time()
            film += [g.value for g in street] != before and books.scripts["sifabric"]["sDays"] < 30
        rest(game); print(f"  thirty days at once at {fps} frames: {float(game.clocks['real'] - t0):.0f} s, {'the same world' if not same.different(books, a, script) else 'ANOTHER WORLD'}, the street right: {right(a, street, roads)}, it showed days between: {film > 0}", flush=True)
    # 2
    b = w.copy(); b.day(); b.day(); ok = n = 0
    for later in (0, 40, 900, 3000, 12000):
        for dies in (False, True):
            game, books, clock, script, street, roads = setup(w); first = morrow(game, 2)
            for _ in range(later):
                if not first.done and not game.turn(first): game.pass_time()
            while dies and not first.done and not (first.wake and first.wake[0] == "play"):  # Between two parts, where a save may hold him
                if not game.turn(first): game.pass_time()
            if dies and not first.done: game.end(first); game.holds.clear()
            rest(game, game.start(clock, "Wake"), game.start(clock, "CatchUp")); n += 1; ok += not same.different(books, b, script) and right(b, street, roads)
    print(f"2 three callers at once, in half of the tries the first one dies between two parts: the right world in {ok} of {n}", flush=True)
    # 3
    r = random.Random(seed); waits, wrong = [], 0; x = max(range(16, model.PLACES), key=lambda f: w.coin[f]); before = sum(w.coin) + sum(w.pot) - w.sea
    for trial in range(24):
        game, books, clock, script, street, roads = setup(w); day = morrow(game)
        for _ in range(r.randrange(5, 900)):
            if not day.done and not game.turn(day): game.pass_time()
        came = game.clocks["real"]; theft = game.start(clock, "Steal", x, 250)
        while not theft.done:
            if not game.turn(): game.pass_time()
        waits.append(float(game.clocks["real"] - came))
        if trial % 3 == 0:
            i, j = game.things.index(books), game.things.index(clock); game.holds = {}; game = copy.deepcopy(game); books, clock = game.things[i], game.things[j]; game.start(clock, "Wake")
        rest(game); s = books.scripts["sifabric"]; wrong += total(s) != before or min(s["mCoin"]) < 0 or s["sPhase"] != 4 or s["sDays"] != 1
    waits.sort(); print(f"3 a theft at 24 moments of a day, 8 with a save and a load after it: the thief waits {waits[12]:.2f} s in the middle, {waits[-1]:.2f} s at most; books wrong {wrong} times", flush=True)
    # 4
    game, books, clock, script, street, roads = setup(w); day = morrow(game, 10)
    for _ in range(500):
        if not game.turn(day): game.pass_time()
    theft = game.start(clock, "Steal", x, 250)
    while not theft.done:
        if not game.turn(): game.pass_time()
    early = clock.scripts["sifabricclock"]["Got"]; rest(game); game.call(clock, "Steal", x, 250)
    print(f"4 a theft while ten days are missing: {early} (-1 is refused), afterwards {clock.scripts['sifabricclock']['Got']} coins")
