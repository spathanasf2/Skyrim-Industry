"""Run compiled Papyrus scripts without the game, to find logic, race and save problems early.

A thread is plain data: the functions it is in, the next instruction and the registers of
each. So copy.deepcopy of a Machine is a save made at that moment, even in the middle of a
function. Where Skyrim would log an error, use an undefined value or hang, the machine
raises Fault. The rules follow the interpreter in SkyrimSE.exe 1.7.104.

Engine objects are Python objects of classes named like Papyrus types. Methods marked
@native are the engine's functions. integration/fake_game.py has the ones our scripts use.
"""

import copy
from dataclasses import dataclass
from fractions import Fraction
import functools
import inspect
import math
import operator
import random
import re
import struct

from .pex import CALLS, JUMPS, Name


BASIC = {"int": (int, 0), "float": (float, 0.0), "bool": (bool, False), "string": (str, "")}
RESULT = {"callmethod": 2, "callparent": 1, "callstatic": 2, "propget": 2}  # Operand that takes the answer
ACCESS = {"propget": "get", "propset": "set"}
STATE_EVENTS = ("onbeginstate", "onendstate")  # Every engine type has an empty one
COMPARE = {"cmp_lt": operator.lt, "cmp_lte": operator.le, "cmp_gt": operator.gt, "cmp_gte": operator.ge}


class Fault(Exception):
    """The game would log an error, use an undefined value or hang at this instruction."""

    def __init__(self, script, function, pc, reason, callers=()):
        origin = f" (called from {', '.join(callers)})" if callers else ""
        super().__init__(f"{script}.{function} at instruction {pc}: {reason}{origin}")
        self.script, self.function, self.pc, self.reason, self.callers = script, function, pc, reason, callers


def whole(number):
    """An Int as it is, or an error where the game would silently wrap around 32 bits."""
    if not -2**31 <= number < 2**31:
        raise ValueError(f"{number} does not fit in 32 bits")
    return number


def single(number):
    """Round to a 32-bit fraction, as Skyrim does after every operation."""
    try:
        return struct.unpack("<f", struct.pack("<f", number))[0]
    except OverflowError as error:
        raise ValueError(f"{float(number):g} is too large for a 32-bit fraction") from error


NEAR = single(0.0001)  # Fractions this close are equal, and a smaller one is false or a zero divisor


class Thing:
    """An engine object with the scripts attached to it, by lower-case script name."""

    gone = False  # True once deleted

    def __init__(self, name):
        self.name, self.scripts = name, {}

    def __repr__(self):
        return self.name


class Array(list):
    """A Papyrus array. Variables share it, so a change shows through all of them."""

    def __init__(self, kind, items):
        super().__init__(items)
        self.kind = kind


@dataclass
class Pause:
    """What a latent engine function returns: sleep until a clock shows this moment, then give the value."""

    clock: str
    moment: object
    value: object = None


def native(function):
    """Mark an engine function. Annotations are Papyrus types. self and game have none."""
    rows = inspect.signature(function).parameters.values()
    function.kinds = [row.annotation.lower() for row in rows if row.annotation is not row.empty]
    function.result = function.__annotations__.get("return", "None").lower()
    return function


@functools.lru_cache(maxsize=None)
def _spelling(cls):
    """Python names of a class's engine functions by lower-case name."""
    return {name.lower(): name for name in dir(cls) if hasattr(getattr(cls, name), "kinds")}


def default(kind):
    """The value of a variable that nothing has been stored in."""
    return BASIC[kind][1] if kind in BASIC else None


def truth(value):
    """A value as a condition."""
    return abs(value) >= NEAR if type(value) is float else bool(value)


def order(a, b):
    """Below zero, zero or above zero, by the game's comparison of two values."""
    if type(a) is type(b) is int:
        return whole(a - b)  # The game subtracts, so a wrapped difference would lie
    if type(a) is type(b) is float:
        return 0 if abs(single(a - b)) <= NEAR else a - b
    if type(a) is type(b) is str:
        if a != b and a.lower() == b.lower():
            raise ValueError(f"the game takes {a!r} and {b!r} as equal")
        return (a.lower() > b.lower()) - (a.lower() < b.lower())
    raise ValueError(f"cannot compare {a!r} and {b!r}")


def same(a, b):
    """The game's test for equality. Arrays are equal when their contents are."""
    if a is None or b is None or a is b:
        return a is b
    if isinstance(a, Thing) and isinstance(b, Thing):
        return False
    if isinstance(a, Array) and isinstance(b, Array):
        return len(a) == len(b) and all(map(same, a, b))
    if type(a) is type(b) and type(a) in (int, bool):
        return a == b
    return order(a, b) == 0


def arithmetic(op, a, b):
    """One of iadd, isub, imul, idiv, imod, fadd, fsub, fmul and fdiv."""
    kind = int if op[0] == "i" else float
    if type(a) is not kind or type(b) is not kind:
        raise ValueError(f"{op} cannot use {a!r} and {b!r}")
    if op[1:] == "add":
        result = a + b
    elif op[1:] == "sub":
        result = a - b
    elif op[1:] == "mul":
        result = a * b
    elif abs(b) < NEAR:
        raise ValueError("division by zero")
    elif kind is float:
        result = a / b
    else:
        result = whole(int(a / b))  # Towards zero. Exact, since a double holds 53 bits
        if op == "imod":
            result = a - b * result
    return whole(result) if kind is int else single(result)


def reachable(code):
    """Instructions that control can get to. The compiler leaves dead jumps behind a Return."""
    found, todo = set(), [0]
    while todo:
        pc = todo.pop()
        if pc in found or pc >= len(code):
            continue
        found.add(pc)
        op, args = code[pc]
        if op in JUMPS:
            todo.append(pc + args[-1])
        if op not in ("jmp", "return"):
            todo.append(pc + 1)
    return found


class Routine:
    """One compiled function, the types of its registers and the instructions that have run."""

    def __init__(self, script, name, function):
        if function.is_native:
            raise ValueError(f"{name} is an engine function, so its script cannot run here")
        self.script, self.name, self.code = script, name, function.code
        self.params = [(name.lower(), kind.lower()) for name, kind in function.params]
        self.types = dict(self.params + [(name.lower(), kind.lower()) for name, kind in function.locals])
        self.blank = {name: default(kind) for name, kind in self.types.items()}  # The registers at the beginning
        self.result, self.is_global, self.ran = function.result.lower(), function.is_global, set()

    def __deepcopy__(self, memo):
        return self


class Program:
    """Compiled scripts made ready to run, given as pex.Script objects.

    A machine shares its program with every copy of itself, so the record of what ran adds up.
    """

    def __init__(self, scripts):
        self.scripts, self.chains, self.routines, self.fields = {}, {}, {}, {}
        for script in scripts:
            if script.name.lower() in self.scripts:
                raise ValueError(f"{script.name} is given twice")
            self.scripts[script.name.lower()] = script
        for key, script in self.scripts.items():
            chain, parent = [], key
            while parent in self.scripts:
                if parent in chain:
                    raise ValueError(f"{script.name} extends itself")
                chain.append(parent)
                parent = self.scripts[parent].parent.lower()
            self.chains[key] = chain  # The script, then the scripts it extends, nearest first
            for state, functions in script.states.items():
                for name, row in functions.items():
                    label = f"{script.name}.{state}." if state else f"{script.name}."
                    self.routines[key, state, name] = Routine(key, label + row.name, row)
            for name, row in script.properties.items():
                for access, function in (("get", row.getter), ("set", row.setter)):
                    if function:
                        label = f"{script.name}.{row.name}.{access}"
                        self.routines[key, f":{access}", name] = Routine(key, label, function)
        for key, chain in self.chains.items():
            self.fields[key] = {name: (owner, row.type.lower()) for owner in reversed(chain)
                                for name, row in self.scripts[owner].variables.items()}

    def __deepcopy__(self, memo):
        return self

    def root(self, key):
        """The engine type that a script extends in the end."""
        return self.scripts[self.chains[key][-1]].parent.lower()

    def find(self, key, state, name):
        """The function a call reaches: in the current state of the script or of an ancestor, else in the
        empty state in the same order. None if there is none."""
        for label in (state.lower(), ""):
            for owner in self.chains.get(key, ()):
                if (owner, label, name) in self.routines:
                    return self.routines[owner, label, name]
        return None

    def property(self, key, name):
        """The script that declares a property, and the property. Both None if there is none."""
        for owner in self.chains[key]:
            if name in self.scripts[owner].properties:
                return owner, self.scripts[owner].properties[name]
        return None, None

    def has_property(self, key, name):
        return self.property(key, name)[1] is not None

    def states(self, key):
        return {"", *(state for owner in self.chains[key] for state in self.scripts[owner].states)}

    def handles(self, key, name):
        """Whether a script has a function in any of its states."""
        return any(self.find(key, state, name) for state in self.states(key))

    def never_reached(self):
        """Instructions that no test ran, as {"Script.Function": [numbers]}. Dead code does not count,
        nor do the two state functions that the compiler adds to every script."""
        missed = {}
        for (_, _, name), routine in self.routines.items():
            left = sorted(reachable(routine.code) - routine.ran)
            if left and name not in ("gotostate", "getstate"):
                missed[routine.name] = left
        return missed


class Instance:
    """One script on one engine object. instance["name"] is a variable or an auto property."""

    def __init__(self, program, key, thing):
        self.program, self.key, self.thing = program, key, thing
        scripts = [program.scripts[owner] for owner in program.chains[key]]
        self.state = next((script.auto_state for script in scripts if script.auto_state), "")
        self.values = {(script.name.lower(), name):
                       default(row.type.lower()) if row.initial is None else row.initial
                       for script in scripts for name, row in script.variables.items()}

    def _slot(self, name):
        name, fields = name.lower(), self.program.fields[self.key]
        if name in fields:
            return fields[name][0], name
        owner, prop = self.program.property(self.key, name)
        if not prop or not prop.variable:
            raise ValueError(f"{self.key} has no variable or auto property {name}")
        return owner, prop.variable.lower()

    def __getitem__(self, name):
        return self.values[self._slot(name)]

    def __setitem__(self, name, value):
        owner, name = self._slot(name)
        kind = self.program.scripts[owner].variables[name].type.lower()
        if kind in BASIC and type(value) is not BASIC[kind][0]:
            raise ValueError(f"{name} is of type {kind} and cannot hold {value!r}")
        self.values[owner, name] = value


@dataclass
class Call:
    """A call on its way. What it reaches is settled when it takes effect, not before."""

    name: str
    target: object  # An Instance, an engine object, or the lower-case type of a static function
    args: list
    access: str = ""  # get or set for a property
    above: str = ""  # callparent looks above this script
    is_event: bool = False  # Nobody has to handle it


class Frame:
    """A function in progress: its registers and its next instruction."""

    def __init__(self, routine, instance, args, outside):
        self.routine, self.instance, self.outside, self.pc = routine, instance, outside, 0
        self.values = {**routine.blank, **{name: value for (name, _), value in zip(routine.params, args)}}


class Thread:
    """Everything that one event or call from outside sets in motion.

    points counts the switching points passed. interrupts maps the number of a point to an action. When
    the thread gets there, the action runs once and is given the machine.
    """

    def __init__(self, machine, label, call):
        self.machine, self.label, self.frames, self.steps = machine, label, [], 0
        self.call, self.answer = call, None  # A call that has not begun, or (value,) not yet received
        self.wake = None  # (clock, moment) while asleep
        self.points, self.interrupts = 0, {}
        self.done, self.result = False, None

    def __repr__(self):
        return f"<{self.label}>"


class Machine:
    """Runs threads one at a time and lets another in only at a switching point.

    Skyrim locks a script while a thread is in it and unlocks it for every call that leaves the object:
    a function or property of another object, an engine function, a static function. Such a call has two
    switching points, one before it takes effect and one before its answer is used. For a function that
    sleeps the second is at the start of the sleep. Calls within one object and arrays have none.
    """

    def __init__(self, program, classes, seed=None, limit=100_000, careless=(), pace=0, frame=0):
        """classes are the engine types. With a seed, threads take turns at random but repeatably.
        careless names functions that make mistakes on purpose, as in "SIProbe.Arithmetic".
        pace is how many seconds a thread waits at each switching point. In Skyrim a call can take a
        frame, so timers, other waits and saves can fall into the middle of a function. At 0 they do
        so only where something moves the clock during it.

        frame charges what was measured instead: so many seconds for each engine function that waits()
        names, none for the rest, and one frame more after every sleep. 195 moments of two live sessions,
        each more than two minutes long, then agree to 0.02 seconds in the median. Many scripts at once are
        slower in Skyrim: eight busy branches took one and a half times as long."""
        self.program, self.kinds = program, {cls.__name__.lower(): cls for cls in classes}
        self.things, self.threads, self.running = [], [], None
        self.clocks = {"real": 0}  # Seconds
        self.chooser = None if seed is None else random.Random(seed)
        self.limit = limit  # Instructions without a switching point
        self.pace, self.frame = Fraction(pace), Fraction(frame)
        self.careless = set(careless)

    # Setting up

    def attach(self, thing, script, **properties):
        """Put a script on an engine object and fill its properties, checked by name and type."""
        key = script.lower()
        if key not in self.program.scripts:
            raise ValueError(f"there is no script {script}")
        if not isinstance(thing, self.kinds.get(self.program.root(key), ())):
            raise ValueError(f"{script} extends {self.program.root(key)}, which {thing} is not")
        if key in thing.scripts:
            raise ValueError(f"{thing} already has {script}")
        thing.scripts[key] = Instance(self.program, key, thing)
        if thing not in self.things:
            self.things.append(thing)
        self.fill(thing, script, **properties)
        return thing.scripts[key]

    def fill(self, thing, script, **properties):
        """Fill auto properties of a script that is already on an object."""
        if script.lower() not in thing.scripts:
            raise ValueError(f"{thing} does not have {script}")
        for name, value in properties.items():
            owner, prop = self.program.property(script.lower(), name.lower())
            if not prop or not prop.variable:
                raise ValueError(f"{script} has no auto property {name}")
            slot = owner, prop.variable.lower()
            thing.scripts[script.lower()].values[slot] = self.shape(value, prop.type.lower())

    def instance(self, thing, kind):
        """The script of this type, or of one that extends it, on an object. None if it has none."""
        rows = [row for key, row in thing.scripts.items() if kind.lower() in self.program.chains[key]]
        if len(rows) > 1:
            raise ValueError(f"{thing} has several scripts of type {kind}")
        return rows[0] if rows else None

    def is_a(self, thing, kind):
        """Whether an engine object is of an engine type or carries a script of a script type."""
        if kind in self.kinds:
            return isinstance(thing, self.kinds[kind])
        if kind not in self.program.scripts:
            raise ValueError(f"unknown type {kind}")
        return self.instance(thing, kind) is not None

    def fits(self, value, kind):
        """Whether a value can be stored under a declared type without a cast."""
        if kind in BASIC:
            return type(value) is BASIC[kind][0]
        if value is None or kind == "none":
            return value is None
        if isinstance(value, Array):
            return kind == value.kind + "[]"
        return isinstance(value, Thing) and not kind.endswith("[]") and self.is_a(value, kind)

    def shape(self, value, kind):
        """Fit a value from Python to a declared type. An int may stand for a Float, a list for an array."""
        if kind == "float" and type(value) in (int, float):
            value = single(value)
        elif kind == "int" and type(value) is int:
            whole(value)
        elif kind.endswith("[]") and type(value) is list:
            value = Array(kind[:-2], [self.shape(item, kind[:-2]) for item in value])
        if not self.fits(value, kind):
            raise ValueError(f"{value!r} is not of type {kind}")
        return value

    # Running

    def start(self, thing, name, *args, script=None, access=""):
        """Queue a call from outside and return its thread. If several scripts have the function, give the
        lower-case name of one."""
        found = self.program.has_property if access else self.program.handles
        rows = [row for key, row in thing.scripts.items()
                if script in (None, key) and found(key, name.lower())]
        if len(rows) != 1:
            raise ValueError(f"{len(rows)} scripts on {thing} have {name}")
        return self._launch(Call(name, rows[0], list(args), access))

    def send(self, thing, event, *args):
        """Send an event to every script on an object that has a handler for it. Returns the threads."""
        return [self._launch(Call(event, row, list(args), is_event=True))
                for key, row in thing.scripts.items() if self.program.handles(key, event.lower())]

    def _launch(self, call):
        if call.target.thing not in self.things:
            raise ValueError(f"{call.target.thing} belongs to another copy of this machine")
        thread = Thread(self, f"{self.program.scripts[call.target.key].name}.{call.name}", call)
        self.threads.append(thread)
        return thread

    def step(self, thread):
        """Run a thread to its next switching point or to its end."""
        before, self.running = self.running, thread
        try:
            if thread.call:
                call, thread.call = thread.call, None
                self._enter(thread, call, bool(thread.frames))
            elif thread.answer:
                (value,), thread.answer = thread.answer, None
                self._receive(thread, value)
            while thread.frames and not thread.call and not thread.answer:
                self._execute(thread)
        except ValueError as error:
            names = [frame.routine.name for frame in reversed(thread.frames)] or [thread.label]
            pc = thread.frames[-1].pc if thread.frames else 0
            self.end(thread)
            raise Fault(*names[0].split(".", 1), pc, str(error), names[1:]) from error
        finally:
            self.running = before
        if not thread.done:
            thread.points, thread.steps = thread.points + 1, 0
            if self.pace and not thread.wake:
                thread.wake = "real", self.clocks["real"] + self.pace
            action = thread.interrupts.pop(thread.points, None)
            if action:
                action(self)

    def end(self, thread, result=None):
        """Take a thread out, finished or not."""
        thread.frames, thread.call, thread.answer, thread.wake = [], None, None, None
        thread.done, thread.result = True, result
        if thread in self.threads:
            self.threads.remove(thread)

    def turn(self, favourite=None):
        """Let one thread run to its next switching point, once everything that has come due has started.
        False if all of them are asleep."""
        self.wake()
        ready = [thread for thread in self.threads if not thread.wake]
        if not ready:
            return False
        if self.chooser:
            favourite = self.chooser.choice(ready)
        self.step(favourite if favourite in ready else ready[0])
        return True

    def settle(self, turns=200_000):
        """Run every thread as far as it gets without waiting."""
        for _ in range(turns):
            if not self.turn():
                return
        raise ValueError(f"scripts are still busy after {turns} turns")

    def finish(self, thread=None, turns=200_000):
        """Run until a thread, or every thread, has ended. Time passes when all are asleep.
        Returns the result of the thread."""
        if thread and thread.machine is not self:
            raise ValueError(f"{thread} belongs to another copy of this machine, which has its own threads")
        for _ in range(turns):
            if thread and thread.done:
                return thread.result
            if not thread and not self.threads:
                return None
            if not self.turn(thread):
                self.pass_time()
        raise ValueError(f"scripts are still busy after {turns} turns")

    def call(self, thing, name, *args, script=None):
        """Call a script function, run it to its end and return its result."""
        return self.finish(self.start(thing, name, *args, script=script))

    def read(self, thing, name, script=None):
        """The value of a property, computed by the script if it has code."""
        return self.finish(self.start(thing, name, script=script, access="get"))

    # Time. A subclass can add clocks and other things to stop for.

    def stops(self):
        """The (clock, moment) pairs that something waits for."""
        return [thread.wake for thread in self.threads if thread.wake]

    def due(self, clock, moment):
        """Whether a clock has reached this moment."""
        return self.clocks[clock] >= moment

    def delay(self, clock, moment):
        """Seconds until a clock shows this moment, or None while the clock stands still."""
        return max(0, moment - self.clocks[clock])

    def advance(self, seconds):
        self.clocks["real"] += seconds

    def wake(self):
        """Rouse the threads whose moment has come. Every turn begins with this, so something can come due
        while other scripts are in the middle of their work."""
        for thread in self.threads:
            if thread.wake and self.due(*thread.wake):
                thread.wake = None

    def pass_time(self, *extra):
        """Move time to the next moment that something waits for. extra adds such moments."""
        first = {}  # On each clock
        for clock, moment in (*self.stops(), *extra):
            first[clock] = min(moment, first.get(clock, moment))
        delays = [self.delay(*stop) for stop in first.items()]
        if all(delay is None for delay in delays):
            raise ValueError("everything waits for something that will never happen")
        self.advance(min(delay for delay in delays if delay is not None))

    # Saves

    def objects(self):
        """Every engine object that this machine knows. A subclass can know more than those with scripts."""
        return self.things

    def __deepcopy__(self, memo):
        """Make a save. Every engine object gets its empty twin first, or else a long chain of objects
        that refer to each other would be too deep to follow."""
        rows = [self, *self.objects()]
        for row in rows:
            memo[id(row)] = object.__new__(type(row))
        for row in reversed(rows):
            vars(memo[id(row)]).update(copy.deepcopy(vars(row), memo))
        return memo[id(self)]

    def upgrade(self, scripts):
        """Go on with newer scripts, as the game does when a save meets changed files.

        A variable keeps its value if the new script has one of the same name and type. New ones start from
        their default, properties too, and the other values are lost. A function caught in the middle
        finishes with its old instructions, but its calls reach new ones. Threads of a missing script end.
        """
        old, new = self.program, Program(scripts)
        self.program = new
        for thing in self.things:
            for key, row in list(thing.scripts.items()):
                if key not in new.scripts:
                    del thing.scripts[key]
                    continue
                values = Instance(new, key, thing).values
                for owner, name in values.keys() & row.values.keys():
                    before, after = (program.scripts[owner].variables[name].type for program in (old, new))
                    if before.lower() == after.lower():
                        values[owner, name] = row.values[owner, name]
                row.program, row.values = new, values
        for thread in list(self.threads):
            used = [frame.routine.script for frame in thread.frames]
            used += [frame.instance.key for frame in thread.frames if frame.instance]
            if thread.call and isinstance(thread.call.target, Instance):
                used.append(thread.call.target.key)
            if any(key not in new.scripts for key in used):
                self.end(thread)

    # One instruction

    def _execute(self, thread):
        frame = thread.frames[-1]
        if frame.pc >= len(frame.routine.code):
            return self._leave(thread, None)
        op, args = frame.routine.code[frame.pc]
        frame.routine.ran.add(frame.pc)
        thread.steps += 1
        if thread.steps > self.limit:
            raise ValueError(f"{self.limit} instructions without a call that leaves the script")
        if op in CALLS or op in ACCESS:
            return self._begin(thread, frame, op, args)
        if op == "return":
            return self._leave(thread, self._load(frame, args[0]))
        if op in JUMPS:
            jump = op == "jmp" or truth(self._load(frame, args[0])) == (op == "jmpt")
            frame.pc += args[-1] if jump else 1
            return None
        if op == "array_setelement":
            array, index, value = (self._load(frame, arg) for arg in args)
            self._inside(array, index)
            if not self.fits(value, array.kind):
                raise ValueError(f"an array of {array.kind} cannot hold {value!r}")
            array[index] = value
        elif op in ("array_findelement", "array_rfindelement"):
            array, value, start = (self._load(frame, args[n]) for n in (0, 2, 3))
            self._store(frame, args[1], self._search(array, value, start, op == "array_rfindelement"))
        elif op != "nop":
            try:
                value = self._value(frame, op, args)
            except ValueError:
                if frame.routine.name not in self.careless:
                    raise
                value = self._after_mistake(op, *(self._load(frame, arg) for arg in args))
            self._store(frame, args[0], value)
        frame.pc += 1

    def _after_mistake(self, op, old, a, b=None):
        """What the game's code leaves in the destination: a number cut to 32 bits, or the old value."""
        if type(a) is type(b) is int and op in ("iadd", "isub", "imul"):
            result = {"iadd": a + b, "isub": a - b, "imul": a * b}[op]
            return (result + 2**31) % 2**32 - 2**31
        if (op in ("idiv", "imod", "fdiv") and type(a) is type(b) and abs(b) < NEAR
                or op == "array_getelement" and isinstance(a, Array)):
            return old
        raise ValueError(f"what the game does after a failed {op} is not known")

    def _value(self, frame, op, args):
        """The result of an instruction that names its destination first."""
        a, b = self._load(frame, args[1]), self._load(frame, args[2]) if len(args) > 2 else None
        if op == "assign":
            return a
        if op == "cast":
            kind = self._kind(frame, args[0])
            if kind == "string" and isinstance(a, Thing):
                return f"[{self._spelled(self._kind(frame, args[1]))} <{a}>]"
            return self._cast(a, kind)
        if op == "not":
            return not truth(a)
        if op == "cmp_eq":
            return same(a, b)
        if op in COMPARE:
            return COMPARE[op](order(a, b), 0)
        if op == "strcat":
            if type(a) is not str or type(b) is not str:
                raise ValueError(f"cannot join {a!r} and {b!r}")
            return a + b
        if op in ("ineg", "fneg"):  # Taken from zero, which also checks type and range
            return arithmetic(op[0] + "sub", 0 if op == "ineg" else -0.0, a)
        if op == "array_create":
            kind = self._kind(frame, args[0])
            if type(a) is not int or not 0 < a <= 128 or not kind.endswith("[]"):
                raise ValueError(f"cannot make an array of {a!r}")
            return Array(kind[:-2], [default(kind[:-2])] * a)
        if op == "array_length":
            if a is not None and not isinstance(a, Array):
                raise ValueError(f"{a!r} is not an array")
            return len(a or ())
        if op == "array_getelement":
            self._inside(a, b)
            return a[b]
        return arithmetic(op, a, b)

    def _inside(self, array, index):
        if not isinstance(array, Array):
            raise ValueError(f"{array!r} is not an array")
        if type(index) is not int or not 0 <= index < len(array):
            raise ValueError(f"index {index} is outside an array of {len(array)}")

    def _search(self, array, value, start, backwards):
        """Position of a value, or -1. A None array has nothing in it."""
        if array is None:
            return -1
        if backwards and start == -1:
            start = len(array) - 1
        self._inside(array, start)
        if not self.fits(value, array.kind):
            raise ValueError(f"an array of {array.kind} cannot hold {value!r}")
        places = range(start, -1, -1) if backwards else range(start, len(array))
        return next((place for place in places if same(array[place], value)), -1)

    def _spelled(self, kind):
        return self.kinds[kind].__name__ if kind in self.kinds else self.program.scripts[kind].name

    def _cast(self, value, kind):
        """Convert to the declared type of the destination."""
        if kind == "bool":
            return truth(value)
        if kind == "string" and not isinstance(value, Array):
            return f"{value:f}" if type(value) is float else str(value)
        if kind in ("int", "float") and type(value) in (int, float, bool, str):
            if type(value) is str:  # Only a leading number counts. Without one it is zero
                if kind == "float" and re.match(r"\s*[+-]?(0x|inf|nan)", value, re.IGNORECASE):
                    raise ValueError(f"the game takes {value!r} as hexadecimal, infinite or no number")
                pattern = r"\s*([+-]?\d+)" if kind == "int" else r"\s*([+-]?(\d+\.?\d*|\.\d+)(e[+-]?\d+)?)"
                number = re.match(pattern, value, re.IGNORECASE)
                value = float(number.group(1)) if number else 0.0
            return whole(int(value)) if kind == "int" else single(value)
        if self.fits(value, kind):
            return value
        if isinstance(value, Thing) and kind not in BASIC and not kind.endswith("[]"):
            return None
        raise ValueError(f"cannot turn {value!r} into {kind}")

    # Registers and variables

    def _field(self, frame, key):
        """Where the running function finds a variable of its script, and its type."""
        owner, kind = self.program.fields[frame.routine.script].get(key, (None, None))
        if owner is None or frame.instance is None:
            raise ValueError(f"there is no variable {key}")
        return (owner, key), kind

    def _load(self, frame, item):
        if type(item) is not Name:
            return item
        key = item.lower()
        if key in frame.values:
            return frame.values[key]
        if key == "self" and frame.instance:
            return frame.instance.thing
        if key == "::state" and frame.instance:
            return frame.instance.state
        slot, _ = self._field(frame, key)
        return frame.instance.values[slot]

    def _kind(self, frame, item):
        """The declared type of a register or a variable."""
        key = item.lower()
        if key in frame.routine.types:
            return frame.routine.types[key]
        if key == "self" and frame.instance:
            return frame.instance.key
        return self._field(frame, key)[1]

    def _store(self, frame, item, value):
        key = item.lower()
        if key == "::state" and frame.instance:
            # The game would accept an unknown name and go on in the empty state
            if type(value) is not str or value.lower() not in self.program.states(frame.instance.key):
                raise ValueError(f"there is no state {value!r}")
            frame.instance.state = value
            return
        table, slot, kind = frame.values, key, frame.routine.types.get(key)
        if kind is None:
            slot, kind = self._field(frame, key)
            table = frame.instance.values
        if not self.fits(value, kind):
            raise ValueError(f"{item} is of type {kind} and cannot hold {value!r}")
        table[slot] = value

    # Calls

    def _begin(self, thread, frame, op, args):
        """Start a call or a property access. One that leaves the object waits at a switching point."""
        name = args[1] if op == "callstatic" else args[0]
        if op == "callstatic":
            target = args[0].lower()
        elif op == "callparent":
            target = frame.instance
        else:
            target = self._target(frame, args[1], name)
        values = args[2:] if op in ("callparent", "propset") else args[3:]
        call = Call(name, target, [self._load(frame, value) for value in values], ACCESS.get(op, ""),
                    frame.routine.script if op == "callparent" else "")
        if self._is_inside(frame, call):
            self._enter(thread, call, False)
        else:
            thread.call = call

    def _target(self, frame, item, name):
        """The script or the engine object behind the operand that a call is made on."""
        thing = self._load(frame, item)
        if thing is None:
            raise ValueError(f"{name} is used on None")
        if item.lower() == "self":
            return frame.instance
        kind = self._kind(frame, item)
        if kind not in self.kinds:
            if not self.is_a(thing, kind):  # Only after an upgrade
                raise ValueError(f"{thing} no longer has {kind}")
            return self.instance(thing, kind)
        for key in thing.scripts:
            if self.program.handles(key, name.lower()):
                raise ValueError(f"{name} means one thing on {kind} and another on {key}. Cast it to one")
        return thing

    def _is_inside(self, frame, call):
        """Whether the script stays locked: a call or property on the same script of the same object."""
        if isinstance(call.target, str):  # Even a static function of the same script takes the lock away
            return frame.instance is None and call.target in self.program.scripts
        name = call.name.lower()
        return call.target is frame.instance and (
            name in STATE_EVENTS or self._routine(call) is not None
            or bool(call.access) and self.program.has_property(call.target.key, name))

    def _routine(self, call):
        """The script function that a call reaches now, or None."""
        name, target = call.name.lower(), call.target
        if isinstance(target, str):
            routine = self.program.find(target, "", name)
            return routine if routine and routine.is_global else None
        if not isinstance(target, Instance):
            return None
        if call.access:
            owner = self.program.property(target.key, name)[0]
            return self.program.routines.get((owner, f":{call.access}", name))
        above = self.program.scripts[call.above].parent.lower() if call.above else target.key
        return self.program.find(above, target.state, name)

    def _enter(self, thread, call, outside):
        """Let a call take effect: begin a script function, or take any other answer at once."""
        routine = self._routine(call)
        if routine:
            self._check_args(thread, call, [kind for _, kind in routine.params])
            instance = call.target if isinstance(call.target, Instance) else None
            thread.frames.append(Frame(routine, instance, call.args, outside))
        else:
            self._answer(thread, self._ask(thread, call), outside)

    def _ask(self, thread, call):
        """Use an auto property or an engine function."""
        name, target = call.name.lower(), call.target
        if isinstance(target, Instance):
            owner, prop = self.program.property(target.key, name) if call.access else (None, None)
            if prop and prop.variable:
                slot = owner, prop.variable.lower()
                if call.access == "get":
                    return target.values[slot]
                self._check_args(thread, call, [prop.type.lower()])
                target.values[slot] = call.args[0]
                return None
            if prop:
                raise ValueError(f"{call.name} has no way to {call.access} it")
            if call.is_event or name in STATE_EVENTS:
                return None
            target = target.thing
        cls = self.kinds.get(target) if isinstance(target, str) else type(target)
        spelled = cls and _spelling(cls).get(f"{call.access}_{name}" if call.access else name)
        if not spelled:
            raise ValueError(f"{cls.__name__ if cls else target} has no {call.name} here")
        for thing in (target, *call.args):
            if isinstance(thing, Thing) and thing.gone:
                raise ValueError(f"{thing} has been deleted")
        function = getattr(cls, spelled)
        self._check_args(thread, call, function.kinds)
        value = function(*([] if isinstance(target, str) else [target]), self, *call.args)
        if isinstance(value, Pause):
            clock, moment, value = value.clock, value.moment, value.value
            if self.frame and clock != "game":  # It ends with a frame, and the script goes on with the next one
                now = self.clocks[clock]
                moment = now + (math.ceil((moment - now) / self.frame) + 1) * self.frame
            thread.wake = clock, moment
        elif self.frame and self.waits(cls, spelled):
            thread.wake = "real", self.clocks["real"] + self.frame
        return self.shape(value, function.result)

    def waits(self, cls, name):
        """Whether a script waits for the next frame when it calls this function of an engine type."""
        return True

    def _check_args(self, thread, call, kinds):
        if len(kinds) != len(call.args):
            raise ValueError(f"{call.name} takes {len(kinds)} values, not {len(call.args)}")
        for n, (value, kind) in enumerate(zip(call.args, kinds)):
            if not thread.frames:  # From Python
                call.args[n] = self.shape(value, kind)
            elif not self.fits(value, kind):
                raise ValueError(f"{call.name} takes {kind}, not {value!r}")

    def _leave(self, thread, value):
        """End the running function."""
        frame = thread.frames[-1]
        if not self.fits(value, frame.routine.result):
            raise ValueError(f"returns {value!r} instead of {frame.routine.result}")
        thread.frames.pop()
        self._answer(thread, value, frame.outside)

    def _answer(self, thread, value, outside):
        """Give a result to the caller, at once or after the next switching point."""
        if outside:
            thread.answer = (value,)
        else:
            self._receive(thread, value)

    def _receive(self, thread, value):
        if not thread.frames:
            return self.end(thread, value)
        frame = thread.frames[-1]
        op, args = frame.routine.code[frame.pc]
        if op in RESULT:
            self._store(frame, args[RESULT[op]], value)
        frame.pc += 1
