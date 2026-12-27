"""The clock of the fabric in the simulated game, driven by the calendar as the real game would drive it.   python -B clock.py [seed]
  1 thirty evenings one after the other, and thirty days at once (jail): the same world as the model, what the street shows meanwhile, how long it takes
  2 a second and a third caller while the first is at work, and a first one that dies in the middle of a day
  3 a theft at 24 moments of a day, a third of them with a save and a load right after it: how long the thief waits, and whether the books are right
  4 a theft while days are missing is refused
  5 the land joins a game whose calendar already stands elsewhere, woken twice at once: the same people, moved to the last Sundas before today
  6 an absence of a year: whole weeks are left out, and then it is the land that has lived the rest
  7 the calendar is turned back, between two days and in the middle of one: the land goes back as well and goes on.
    And only the hour is set back over the evening, as with the console: nobody lives that day twice, and one that has begun is finished
  8 an evening falls while the street is being told, and the hour is set back while an absence is worked off: the evening after it comes in time
  9 a save holds somebody in the middle of a day, and the newer script has a newer shape of rows
 10 somebody asks the books for the day, again and again, during one missing day and during three: how long the script lock keeps them outside
 11 a save of the land before this one, from the middle of a day: its rows are renewed once, how long that takes, and the day goes on as the rules want it
"""
import copy, random, sys
from fractions import Fraction
from pathlib import Path
import same, model
from sliced import Sliced, pex, fake_game, rehearse
from start_values import moved
cap, table = same.cap, same.build_script.table
SHOWN = list(range(model.TOWNS * model.SIGNS))
WAYS = [a * 16 + b for a in range(5) for b in range(a)]

def setup(world, frame=Fraction(1, 60), day=Fraction(1, 3), wakes=("OnInit",)):
    """The land in a game whose calendar stands at this day, after everything that is due has been done. It keeps its old luck."""
    script = same.build_script.Script(); script.text()
    scripts = [pex.read((same.build_script.BUILD / "scripts" / "SIFabric.pex").read_bytes()), rehearse.compiled(("SIFabricClock",))["SIFabricClock"]]
    game = Sliced(scripts, frame=frame, hour=0); game.limit = 10 ** 12; game.jump(24 * Fraction(day))
    books = game.add(fake_game.Quest("fabric", True, True), 0x800, "fabric.esp"); clock = game.add(fake_game.Quest("clock", True, True), 0x801, "fabric.esp")
    game.attach(books, "SIFabric", **{"s" + cap(n): getattr(world, n) for n in script.numbers}, **{"m" + cap(n): list(getattr(world, n)) for n in script.rows}, **{table(n, v): list(v) for n, v in script.tables.items()})
    street = [game.add(fake_game.GlobalVariable(f"g{i}", 0.0), 0x900 + i, "fabric.esp") for i in SHOWN]; roads = [game.add(fake_game.GlobalVariable(f"r{i}", 0.0), 0xA00 + i, "fabric.esp") for i in range(len(WAYS))]
    game.attach(clock, "SIFabricClock", Books=books, Street=street, Shown=SHOWN, Roads=roads, Ways=WAYS)
    game.dice.randint = lambda low, high: world.seed
    rest(game, *(game.start(clock, name) for name in wakes))  # From here on nobody calls it: its own timer wakes it every evening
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
    # 5
    def alike(what, a):
        print(f"  {what}: {'the same world as the model' if not same.different(books, a, script) and right(a, street, roads) else 'ANOTHER WORLD'}", flush=True)
    for day in (Fraction(1, 3), Fraction("43.77"), Fraction("201.4")):
        game, books, clock, script, street, roads = setup(w, day=day, wakes=("OnInit", "Wake")); today = int(day + Fraction("0.2083"))
        a = moved(w, today // 7 * 7); [a.day() for _ in range(today % 7)]; took = float(game.clocks["real"])
        for _ in range(2): morrow(game); rest(game); a.day()
        alike(f"5 joined on day {today} in {took:.0f} s and lived two days more", a)
    # 6
    game, books, clock, script, street, roads = setup(w); morrow(game, 365); rest(game); c = clock.scripts["sifabricclock"]
    a = moved(w, 280); [a.day() for _ in range(85)]
    alike(f"6 a year away in {float(game.clocks['real']) / 60:.0f} minutes, {c['Skipped']} days never happened", a)
    # 7
    for middle in (False, True):
        game, books, clock, script, street, roads = setup(w, day=Fraction("20.7")); a = moved(w, 14); [a.day() for _ in range(6)]
        if middle:
            morrow(game); a.day()
            for _ in range(400): game.turn() or game.pass_time()
        game.day -= 10; game.clocks["game"] -= 240; rest(game, game.start(clock, "Wake")); a = moved(a, 10 - a.days + middle)
        for _ in range(3): morrow(game); rest(game); a.day()
        alike(f"7 ten days back {'in the middle of a day' if middle else 'between two days'} and three evenings on, day {books.scripts['sifabric']['sDays']}", a)
    for middle in (False, True):
        game, books, clock, script, street, roads = setup(w, day=Fraction("20.7")); a = moved(w, 14); [a.day() for _ in range(7)]
        game.jump(Fraction("3.2")); game.turn()
        if middle:
            for _ in range(400): game.turn() or game.pass_time()
        else: rest(game)
        game.game_hour.value = 17.0
        if middle: rest(game)
        else: game.jump(0); rest(game, game.start(clock, "Wake"))  # A load
        alike(f"7 seven in the evening comes again after it was set back {'in the middle of the day' if middle else 'between two days'}", a)
        game.jump(3); rest(game); alike("7 and in that evening", a); morrow(game); rest(game); a.day(); alike("7 and a day later", a)
    # 8
    game, books, clock, script, street, roads = setup(w); morrow(game); a = w.copy(); a.day(); a.day()
    while not any(f.routine.name.lower().endswith("clock.show") for t in game.threads if not t.done for f in t.frames): game.turn() or game.pass_time()
    game.jump(24); game.timers = {key: row for key, row in game.timers.items() if "Game" not in key[1]}; rest(game, game.start(clock, "CatchUp"))
    while any("Game" not in key[1] for key in game.timers): game.pass_time(); rest(game)
    alike("8 an evening while the street is told", a)
    game, books, clock, script, street, roads = setup(w, day=Fraction("20.8")); a = moved(w, 21); morrow(game, 3)
    for _ in range(400): game.turn() or game.pass_time()
    game.game_hour.value = 8.0; rest(game); a.day(); a.day(); alike("8 the hour set back during an absence", a)
    game.jump(Fraction("11.3")); rest(game); a.day(); alike("8 and that evening", a)
    # 9
    game, books, clock, script, street, roads = setup(w); morrow(game); a = w.copy(); a.day(); c = clock.scripts["sifabricclock"]
    for _ in range(400): game.turn() or game.pass_time()
    c["Version"], began = 0, game.clocks["real"]; load = game.start(clock, "Wake")
    while c["Version"] == 0 and not load.done: game.turn() or game.pass_time()
    print(f"  9 the rows are brought up to date {float(game.clocks['real'] - began):.1f} s after the load of a newer script", flush=True); rest(game)
    alike("9 and the day goes on", a)
    # 10
    for days in (1, 3):
        game, books, clock, script, street, roads = setup(w); day = morrow(game, days); waits = []
        while not day.done:
            asks, came = game.start(books, "sDays", access="get"), game.clocks["real"]
            while not asks.done: game.turn() or game.pass_time()
            waits.append(float(game.clocks["real"] - came)); later = game.clocks["real"] + 7 * game.frame
            while game.clocks["real"] < later: game.turn() or game.pass_time(("real", later))
        print(f"  10 with {days} missing: asked {len(waits)} times, the longest wait {max(waits):.2f} s", flush=True)
    # 11
    for turns in (40, 900, 2500, 5000):
        game, books, clock, script, street, roads = setup(w); morrow(game); c = clock.scripts["sifabricclock"]; s = books.scripts["sifabric"]; met = []
        for _ in range(turns): game.turn() or game.pass_time()
        def enter(thread, call, *more, real=game._enter):
            if call.name == "Renew":  # Nobody is in the books now, so they are between two parts of the day
                b = w.copy(); met.append(b)
                for n in script.numbers: setattr(b, n, s["s" + cap(n)])
                for n in script.rows: setattr(b, n, model.Row(s["m" + cap(n)]))
            return real(thread, call, *more)
        game._enter = enter; c["Version"], began = 1, game.clocks["real"]; load = game.start(clock, "Wake")
        while c["Version"] == 1 and not load.done: game.turn() or game.pass_time()
        took = float(game.clocks["real"] - began); rest(game); a = met[0]; phase = a.phase; a.renew()
        while a.phase != 4: a.part()
        same_ = not same.different(books, a, script) and right(a, street, roads)
        print(f"  11 an older save in phase {phase}: renewed {len(met)} times, {took:.1f} s after the load, then {'as the rules want it' if same_ else 'ANOTHER WORLD'}", flush=True)
