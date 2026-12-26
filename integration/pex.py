"""Read and write Skyrim's compiled Papyrus scripts (PEX 3.2, big-endian).

The reader accepts one script per file and insists on consuming every byte. The
writer lets shared tests build small scripts without the Creation Kit.
Papyrus ignores letter case, so states and tables have lower-case keys. The
items in them keep their own spelling, but the name of a state does not.
"""

from dataclasses import dataclass, field
import struct


MAGIC = bytes.fromhex("fa57c0de 0302 0001")
# Opcode names in file order, each with its number of fixed operands. The three
# calls are followed by a typed integer count and that many arguments.
OPCODES = tuple(row.split(":") for row in (
    "nop:0 iadd:3 fadd:3 isub:3 fsub:3 imul:3 fmul:3 idiv:3 fdiv:3 imod:3 not:2 ineg:2 fneg:2 "
    "assign:2 cast:2 cmp_eq:3 cmp_lt:3 cmp_lte:3 cmp_gt:3 cmp_gte:3 jmp:1 jmpt:2 jmpf:2 "
    "callmethod:3 callparent:2 callstatic:3 return:1 strcat:3 propget:3 propset:3 "
    "array_create:2 array_length:2 array_getelement:3 array_setelement:3 "
    "array_findelement:4 array_rfindelement:4").split())
NAMES = tuple(name for name, _ in OPCODES)
ARITY = {name: int(count) for name, count in OPCODES}
CALLS = {"callmethod", "callparent", "callstatic"}
JUMPS = {"jmp", "jmpt", "jmpf"}
# The instructions that put their result somewhere else than into their first operand, and those without a result
RESULT = {"propget": 2, "callmethod": 2, "callstatic": 2, "callparent": 1, "array_findelement": 1,
          "array_rfindelement": 1}
NO_RESULT = JUMPS | {"nop", "return", "propset", "array_setelement"}


class Name(str):
    """A variable, function or type name, as opposed to literal text."""

    def __repr__(self):
        return f"<{self}>"


@dataclass
class Variable:
    name: str
    type: str
    initial: object = None
    flags: int = 0


@dataclass
class Function:
    name: str
    result: str = "None"
    params: list = field(default_factory=list)  # (name, type)
    locals: list = field(default_factory=list)  # (name, type)
    code: list = field(default_factory=list)  # (opcode name, operands)
    is_global: bool = False
    is_native: bool = False
    doc: str = ""
    flags: int = 0


@dataclass
class Property:
    name: str
    type: str
    variable: str = ""  # backing variable of an auto property
    getter: Function | None = None  # getter and setter carry the property's name
    setter: Function | None = None
    readable: bool = True
    writable: bool = True
    doc: str = ""
    flags: int = 0


@dataclass
class Script:
    name: str
    parent: str = ""
    variables: dict = field(default_factory=dict)
    properties: dict = field(default_factory=dict)
    states: dict = field(default_factory=lambda: {"": {}})
    auto_state: str = ""
    doc: str = ""
    flags: int = 0
    source: str = ""
    user: str = ""
    computer: str = ""
    compiled: int = 0

    def function(self, name, state=""):
        """The function a call reaches in this state, falling back to the empty state."""
        name, state = name.lower(), state.lower()
        return self.states.get(state, {}).get(name) or self.states.get("", {}).get(name)


def spoiled(script):
    """Yields the function and the array of each assignment that the stock compiler has spoiled.

    For days[(a * 2 - b * 3) % 8] = price it copies the price, works out the place and stores the copy. If that takes
    more than one temporary, it also uses the one with the copy, and then stores a part of the place without a word. So
    whatever is stored has to have been filled by a copy at last.
    """
    for function in (function for functions in script.states.values() for function in functions.values()):
        wrote = {}  # Temporary: the instruction that has filled it last
        for name, operands in function.code:
            if name == "array_setelement" and wrote.get(operands[2], "assign") != "assign":
                yield function.name, operands[0]
            if name not in NO_RESULT:
                wrote[operands[RESULT.get(name, 0)]] = name


class _Reader:
    """A position in the file. Strings are shared, so many references to a long one stay cheap."""

    def __init__(self, data):
        self.data, self.pos = data, 0

    def take(self, size):
        end = self.pos + size
        if end > len(self.data):
            raise ValueError("truncated script")
        block, self.pos = self.data[self.pos:end], end
        return block

    def number(self, size=2):
        return int.from_bytes(self.take(size), "big")

    def flag(self):
        byte = self.number(1)
        if byte > 1:
            raise ValueError("invalid true or false byte")
        return byte == 1

    def text(self):
        return self.take(self.number()).decode("utf-8", "surrogateescape")

    def load_strings(self):
        self.strings = [self.text() for _ in range(self.number())]
        self.names = [Name(text) for text in self.strings]
        self.keys = {text: text.lower() for text in self.strings}

    def index(self):
        index = self.number()
        if index >= len(self.strings):
            raise ValueError("invalid string reference")
        return index

    def name(self):
        return self.strings[self.index()]

    def add(self, table, name, item):
        """File an item under its lower-case name, which must be new."""
        key = self.keys[name]
        if key in table:
            raise ValueError(f"duplicate name {name[:60]!r}")
        table[key] = item
        return item

    def value(self):
        kind = self.number(1)
        if kind == 0:
            return None
        if kind == 1:
            return self.names[self.index()]
        if kind == 2:
            return self.name()
        if kind == 3:
            return struct.unpack(">i", self.take(4))[0]
        if kind == 4:
            return struct.unpack(">f", self.take(4))[0]
        if kind == 5:
            return self.flag()
        raise ValueError("invalid value type")

    def pairs(self):
        return [(self.name(), self.name()) for _ in range(self.number())]

    def function(self, name):
        result, doc, flags, mode = self.name(), self.name(), self.number(4), self.number(1)
        if mode & ~3:
            raise ValueError("invalid function flags")
        params, local = self.pairs(), self.pairs()
        registers = {}
        for label, _ in params + local:
            self.add(registers, label, label)
        code = []
        for _ in range(self.number()):
            op = self.number(1)
            if op >= len(NAMES):
                raise ValueError("invalid instruction")
            op = NAMES[op]
            args = [self.value() for _ in range(ARITY[op])]
            if op in CALLS:
                count = self.value()
                if type(count) is not int or count < 0:
                    raise ValueError("invalid argument count")
                args.extend(self.value() for _ in range(count))
            code.append((op, args))
        for pc, (op, args) in enumerate(code):
            if op in JUMPS and (type(args[-1]) is not int or not 0 <= pc + args[-1] <= len(code)):
                raise ValueError("invalid jump")
        return Function(name, result, params, local, code, bool(mode & 1), bool(mode & 2), doc, flags)


def read(data):
    """Decode one compiled script. Reject damage, trailing bytes and duplicate names."""
    data = bytes(data)
    stream = _Reader(data)
    if stream.take(len(MAGIC)) != MAGIC:
        raise ValueError("not a Skyrim script")
    compiled = stream.number(8)
    source, user, computer = stream.text(), stream.text(), stream.text()
    stream.load_strings()
    if stream.flag():  # Debug information: line numbers only, not needed to run
        stream.take(8)
        for _ in range(stream.number()):
            for _ in range(3):  # Script, state and function names
                stream.name()
            stream.take(1)
            stream.take(2 * stream.number())
    for _ in range(stream.number()):  # User flag names and bit numbers
        stream.name()
        stream.take(1)
    if stream.number() != 1:
        raise ValueError("expected one script in the file")
    script = Script(stream.name(), source=source, user=user, computer=computer, compiled=compiled)
    if stream.number(4) != len(data) - stream.pos + 4:  # The size counts its own field
        raise ValueError("unexpected script size")
    script.parent, script.doc = stream.name(), stream.name()
    script.flags, script.auto_state = stream.number(4), stream.name()
    for _ in range(stream.number()):
        name, kind, flags = stream.name(), stream.name(), stream.number(4)
        stream.add(script.variables, name, Variable(name, kind, stream.value(), flags))
    for _ in range(stream.number()):
        row = Property(stream.name(), stream.name(), doc=stream.name(), flags=stream.number(4))
        mode = stream.number(1)
        if mode & ~7:
            raise ValueError("invalid property flags")
        row.readable, row.writable = bool(mode & 1), bool(mode & 2)
        if mode & 4:
            row.variable = stream.name()
            if not row.variable:
                raise ValueError("an automatic property names no variable")
        else:
            row.getter = stream.function(row.name) if mode & 1 else None
            row.setter = stream.function(row.name) if mode & 2 else None
        stream.add(script.properties, row.name, row)
    script.states = {}
    for _ in range(stream.number()):
        functions = stream.add(script.states, stream.name(), {})
        for _ in range(stream.number()):
            name = stream.name()
            stream.add(functions, name, stream.function(name))
    script.states.setdefault("", {})
    if stream.pos != len(data):
        raise ValueError("trailing script data")
    return script


def write(script):
    """Encode a script without debug information or user flag names.

    read(write(s)) returns the same script, except that fractions are rounded to 32 bits
    and a missing empty state is added. Anything the format cannot hold raises ValueError.
    Jumps and duplicate names are left to read, so a test can write a damaged script.
    """
    strings = {}

    def pack(layout, *numbers):
        try:
            return struct.pack(layout, *numbers)
        except (struct.error, OverflowError) as error:
            raise ValueError(f"{script.name}: the format cannot hold a number or length: {error}") from error

    def text(value):
        raw = value.encode("utf-8", "surrogateescape")
        return pack(">H", len(raw)) + raw

    def name(value):
        return pack(">H", strings.setdefault(str(value), len(strings)))

    def value(item):
        if item is None:
            return b"\0"
        if isinstance(item, Name):
            return b"\1" + name(item)
        if isinstance(item, str):
            return b"\2" + name(item)
        if isinstance(item, bool):
            return b"\5" + bytes([item])
        if isinstance(item, int):
            return b"\3" + pack(">i", item)
        if isinstance(item, float):
            return b"\4" + pack(">f", item)
        raise ValueError("unsupported operand")

    def many(rows, encode):
        return pack(">H", len(rows)) + b"".join(map(encode, rows))

    def pair(row):
        return name(row[0]) + name(row[1])

    def step(row):
        op, args = row
        if op not in ARITY:
            raise ValueError(f"unknown instruction {op}")
        fixed = ARITY[op]
        if len(args) < fixed or (len(args) > fixed and op not in CALLS):
            raise ValueError(f"wrong operands for {op}")
        if op in CALLS:
            args = [*args[:fixed], len(args) - fixed, *args[fixed:]]
        return bytes([NAMES.index(op)]) + b"".join(map(value, args))

    def function(row):
        mode = row.is_global | row.is_native << 1
        return (name(row.result) + name(row.doc) + pack(">IB", row.flags, mode)
                + many(row.params, pair) + many(row.locals, pair) + many(row.code, step))

    def variable(row):
        return name(row.name) + name(row.type) + pack(">I", row.flags) + value(row.initial)

    def prop(row):
        needed = (False, False) if row.variable else (row.readable, row.writable)
        if (row.getter is not None, row.setter is not None) != needed:
            raise ValueError(f"property {row.name} needs a variable or one function for each access")
        mode = row.readable | row.writable << 1 | bool(row.variable) << 2
        body = name(row.name) + name(row.type) + name(row.doc) + pack(">IB", row.flags, mode)
        if row.variable:
            return body + name(row.variable)
        return body + b"".join(function(f) for f in (row.getter, row.setter) if f)

    def state(row):
        label, functions = row
        return name(label) + many(functions.values(), lambda f: name(f.name) + function(f))

    title = name(script.name)
    body = (name(script.parent) + name(script.doc) + pack(">I", script.flags)
            + name(script.auto_state) + many(script.variables.values(), variable)
            + many(script.properties.values(), prop) + many(script.states.items(), state))
    table = pack(">H", len(strings)) + b"".join(map(text, strings))
    return (MAGIC + pack(">Q", script.compiled) + text(script.source) + text(script.user)
            + text(script.computer) + table + b"\0" + pack(">HH", 0, 1) + title
            + pack(">I", len(body) + 4) + body)
