"""Invented compiled scripts. No game, Creation Kit or file from either is needed."""

from struct import pack
import tracemalloc
import unittest
from unittest.mock import patch

from integration import pex
from integration.pex import Function, Name, Property, Script, Variable


WORDS = ["Keeper", "Quest", "Counts coin.", "", "Busy", "coins", "Int", "Float", "Bool", "None", "Fee",
         "::Fee_var", "Purse", "value", "Pay", "Hands it over.", "amount", "enough", "::NoneVar", "Debug",
         "Trace", "Paid", "Audit", "hidden", "conditional"]


# Each helper returns (kind, bytes) pairs, so a test can find and damage one kind of field.
def length(number, width=2):
    return [("length", number.to_bytes(width, "big"))]


def word(text):
    return [("word", pack(">H", WORDS.index(text)))]


def plain(layout, *values):
    return [("plain", pack(">" + layout, *values))]


def text(value):
    return length(len(value)) + [("letters", value)]


def name(value):
    return plain("B", 1) + word(value)


def joined(rows):
    return b"".join(block for _, block in rows)


def flips(block):
    """Every version of these bytes with a single bit changed."""
    number = int.from_bytes(block, "big")
    return [(number ^ 1 << bit).to_bytes(len(block), "big") for bit in range(8 * len(block))]


def by_hand():
    """One script laid out field by field. It checks the reader against the format, not against pex.write."""
    getter = (word("Int") + word("") + plain("IB", 0, 0) + length(0) + length(0)
              + length(1) + plain("B", 26) + name("coins"))
    setter = (word("None") + word("") + plain("IB", 0, 0)
              + length(1) + word("value") + word("Int") + length(0)
              + length(1) + plain("B", 13) + name("coins") + name("value"))
    every_kind = (plain("B", 0) + name("coins") + plain("B", 2) + word("Paid") + plain("Bi", 3, -2)
                  + plain("Bf", 4, 1.5) + plain("BB", 5, 1))
    pay = (word("None") + word("Hands it over.") + plain("IB", 0, 0)
           + length(1) + word("amount") + word("Int")
           + length(2) + word("enough") + word("Bool") + word("::NoneVar") + word("None")
           + length(4)
           + plain("B", 19) + name("enough") + name("coins") + name("amount")
           + plain("B", 22) + name("enough") + plain("Bi", 3, 3)
           + plain("B", 25) + name("Debug") + name("Trace") + name("::NoneVar")
           + plain("B", 3) + length(6, 4) + every_kind
           + plain("B", 3) + name("coins") + name("coins") + name("amount"))
    audit = word("Int") + word("") + plain("IB", 0, 3) + length(0) + length(0) + length(0)
    refuse = (word("None") + word("") + plain("IB", 0, 0)
              + length(1) + word("amount") + word("Int") + length(0) + length(0))
    body = (word("Quest") + word("Counts coin.") + plain("I", 2) + word("Busy")
            + length(2) + word("coins") + word("Int") + plain("I", 0) + plain("Bi", 3, 5)
            + word("::Fee_var") + word("Float") + plain("I", 0) + plain("Bf", 4, 0.5)
            + length(2) + word("Fee") + word("Float") + word("") + plain("IB", 0, 7) + word("::Fee_var")
            + word("Purse") + word("Int") + word("") + plain("IB", 1, 3) + getter + setter
            + length(2) + word("") + length(2) + word("Pay") + pay + word("Audit") + audit
            + word("Busy") + length(1) + word("Pay") + refuse)
    debug = (plain("BQ", 1, 99) + length(1) + word("Keeper") + word("") + word("Pay") + plain("B", 0)
             + length(4) + plain("4H", 8, 8, 9, 11))
    flags = length(2) + word("hidden") + plain("B", 0) + word("conditional") + plain("B", 1)
    return (plain("IBBHQ", 0xFA57C0DE, 3, 2, 1, 7) + text(b"Keeper.psc") + text(b"someone") + text(b"machine")
            + length(len(WORDS)) + [row for item in WORDS for row in text(item.encode())]
            + debug + flags + length(1) + word("Keeper") + length(4 + len(joined(body)), 4) + body)


KEEPER = Script(
    "Keeper", "Quest",
    variables={"coins": Variable("coins", "Int", 5), "::fee_var": Variable("::Fee_var", "Float", 0.5)},
    properties={
        "fee": Property("Fee", "Float", "::Fee_var"),
        "purse": Property(
            "Purse", "Int", flags=1, getter=Function("Purse", "Int", code=[("return", [Name("coins")])]),
            setter=Function("Purse", params=[("value", "Int")],
                            code=[("assign", [Name("coins"), Name("value")])]))},
    states={
        "": {
            "pay": Function(
                "Pay", params=[("amount", "Int")], locals=[("enough", "Bool"), ("::NoneVar", "None")],
                code=[("cmp_gte", [Name("enough"), Name("coins"), Name("amount")]),
                      ("jmpf", [Name("enough"), 3]),
                      ("callstatic", [Name("Debug"), Name("Trace"), Name("::NoneVar"),
                                      None, Name("coins"), "Paid", -2, 1.5, True]),
                      ("isub", [Name("coins"), Name("coins"), Name("amount")])],
                doc="Hands it over."),
            "audit": Function("Audit", "Int", is_global=True, is_native=True)},
        "busy": {"pay": Function("Pay", params=[("amount", "Int")])}},
    auto_state="Busy", doc="Counts coin.", flags=2,
    source="Keeper.psc", user="someone", computer="machine", compiled=7)


def every_shape():
    """Each instruction, operand kind, property shape and kind of function at least once."""
    kinds = [Name("x"), None, "x", -2**31, 2**31 - 1, 1.5, True, False]
    code = []
    for op in pex.NAMES:
        operands = kinds[:pex.ARITY[op]]
        if op in pex.JUMPS:
            operands[-1] = 1
        code.append((op, operands))
        if op in pex.CALLS:
            code.append((op, operands + kinds))  # The same call with arguments
    code.append(("jmp", [-len(code)]))
    body = dict(params=[("a", "Int"), ("B", "Form")], locals=[("x", "Int[]")], code=code,
                doc="Two\nlines.", flags=1)
    properties = [
        Property("Auto", "Int", "::Auto_var", doc="Kept in a variable.", flags=3),
        Property("Fixed", "Int", "::Fixed_var", writable=False),
        Property("Shown", "Int", writable=False, getter=Function("Shown", "Int", **body)),
        Property("Stored", "Int", readable=False, setter=Function("Stored", params=[("value", "Int")])),
        Property("Both", "Int", getter=Function("Both", "Int"), setter=Function("Both", **body)),
        Property("Neither", "Int", readable=False, writable=False)]
    functions = [Function(f"F{n}", is_global=bool(n & 1), is_native=bool(n & 2)) for n in range(4)]
    return Script(
        "Shapes", "Form",
        variables={f"v{n}": Variable(f"V{n}", "Int", value, n) for n, value in enumerate(kinds)},
        properties={row.name.lower(): row for row in properties},
        states={"": {row.name.lower(): row for row in functions}, "empty": {},
                "busy": {"f0": Function("F0", "Int", **body)}},
        auto_state="Busy", doc="About shapes.", flags=2**32 - 1,
        source="Shapes.psc", user="u", computer="c", compiled=2**64 - 1)


def with_code(*code):
    return Script("Example", states={"": {"go": Function("Go", code=list(code))}})


def with_names(*steps):
    """The same with less to write. Every word in it is a name."""
    return with_code(*((name, [Name(item) if isinstance(item, str) else item for item in operands])
                       for name, *operands in steps))


# What the stock compiler has made of these lines. In the first two it stores a part of the index in place of the value
SPOILED = (
    # Int c = a * b - a * 2
    # days[(last + 16) % 16] = price
    [("imul", "::temp6", "a", "b"), ("imul", "::temp7", "a", 2), ("isub", "::temp6", "::temp6", "::temp7"),
     ("assign", "c", "::temp6"), ("assign", "::temp7", "price"), ("iadd", "::temp7", "last", 16),
     ("imod", "::temp6", "::temp7", 16), ("array_setelement", "days", "::temp6", "::temp7")],
    # days[(Twice(a) - Twice(b)) % 8] = price
    [("assign", "::temp3", "price"), ("callmethod", "Twice", "self", "::temp3", "a"),
     ("callmethod", "Twice", "self", "::temp4", "b"), ("isub", "::temp3", "::temp3", "::temp4"),
     ("imod", "::temp4", "::temp3", 8), ("array_setelement", "days", "::temp4", "::temp3")])
SOUND = (
    # days[(last + 16) % 16] = price * a - b * 2
    [("imul", "::temp0", "price", "a"), ("imul", "::temp2", "b", 2), ("isub", "::temp0", "::temp0", "::temp2"),
     ("assign", "::temp1", "::temp0"), ("iadd", "::temp0", "last", 16), ("imod", "::temp0", "::temp0", 16),
     ("array_setelement", "days", "::temp0", "::temp1")],
    # Int at = (last + 16) % 16
    # days[at] = price
    [("iadd", "::temp14", "last", 16), ("imod", "::temp14", "::temp14", 16), ("assign", "at", "::temp14"),
     ("assign", "::temp14", "price"), ("array_setelement", "days", "at", "::temp14")],
    [("array_setelement", "days", 0, 5)], [("array_setelement", "days", 0, None)])


class PexCase(unittest.TestCase):
    def assertSame(self, first, second):
        """Plain equality would accept 1 for True, and a name for text with the same letters."""
        self.assertEqual(repr(first), repr(second))

    def assertRefused(self, data, reason=""):
        with self.assertRaisesRegex(ValueError, reason):
            pex.read(data)


class ReadTests(PexCase):
    def setUp(self):
        self.rows = by_hand()
        self.data = joined(self.rows)

    def replaced(self, at, block):
        return joined(self.rows[:at] + [("damaged", block)] + self.rows[at + 1:])

    def damaged(self, kind, replacements):
        """Replace each field of one kind in turn. Yields a description and the damaged file."""
        for at, (label, block) in enumerate(self.rows):
            for new in replacements(block) if label == kind else ():
                if new != block:
                    yield f"{kind} {at}: {block.hex()} to {new.hex()}", self.replaced(at, new)

    def size_field(self):
        """Position of the field that counts every byte from itself to the end of the file."""
        return next(at for at in range(len(self.rows))
                    if self.rows[at][1] == pack(">I", len(joined(self.rows[at:]))))

    def test_file_laid_out_by_hand_gives_the_expected_script(self):
        for kind in (bytes, bytearray, memoryview):
            self.assertSame(pex.read(kind(self.data)), KEEPER)

    def test_a_file_cut_short_at_any_byte_is_refused(self):
        for data in (self.data, pex.write(every_shape())):
            for end in range(len(data)):
                self.assertRefused(data[:end])
        at = self.size_field()
        before, body = joined(self.rows[:at]), joined(self.rows[at + 1:])
        for end in range(len(body)):  # The size agrees with the shorter file
            self.assertRefused(before + pack(">I", end + 4) + body[:end])

    def test_a_wrong_length_anywhere_is_refused(self):
        def wrong(block):
            return *flips(block), bytes(len(block)), b"\xff" * len(block)

        for label, data in self.damaged("length", wrong):
            with self.subTest(label):
                self.assertRefused(data)

    def test_a_reference_past_the_string_table_is_refused_everywhere(self):
        for label, data in self.damaged("word", lambda _: (pack(">H", len(WORDS)), b"\xff\xff")):
            with self.subTest(label):
                self.assertRefused(data, "string reference")

    def test_other_formats_and_versions_are_refused(self):
        for at in range(len(pex.MAGIC)):
            changed = bytearray(self.data)
            changed[at] ^= 1
            self.assertRefused(changed, "not a Skyrim script")

    def test_bytes_after_the_script_are_refused_even_when_the_size_covers_them(self):
        self.assertRefused(self.data + b"\0", "script size")
        at = self.size_field()
        larger = pack(">I", len(joined(self.rows[at:])) + 1)
        self.assertRefused(self.replaced(at, larger) + b"\0", "trailing")

    def test_a_file_must_hold_exactly_one_script(self):
        at = self.size_field() - 2  # The number of scripts comes before the name and size of the first
        self.assertEqual(self.rows[at], ("length", b"\0\1"))
        for number in (b"\0\0", b"\0\2"):
            self.assertRefused(self.replaced(at, number), "one script")

    def test_any_single_damaged_bit_is_refused_or_gives_a_script_that_can_be_written_again(self):
        accepted = 0
        for kind in ("word", "length", "plain"):
            for label, data in self.damaged(kind, flips):
                try:
                    script = pex.read(data)
                except ValueError:
                    continue
                accepted += 1
                with self.subTest(label):
                    self.assertSame(pex.read(pex.write(script)), script)
        self.assertTrue(accepted)  # A changed number or name can be just another number or name

    def test_unknown_instructions_values_and_flags_are_refused(self):
        data = pex.write(with_code(("return", [None])))  # Ends with the instruction and an empty operand
        for number in (len(pex.NAMES), 255):
            self.assertRefused(data[:-2] + bytes([number, 0]), "instruction")
        for kind in (6, 255):
            self.assertRefused(data[:-1] + bytes([kind]), "value type")
        self.assertRefused(pex.write(with_code(("return", [True])))[:-1] + b"\2", "true or false")
        native = pex.write(Script("Example", states={"": {"go": Function("Go", is_native=True)}}))
        self.assertRefused(native[:-7] + b"\4" + native[-6:], "function flags")
        no_access = Property("P", "Int", readable=False, writable=False)
        mode = pex.write(Script("Example", properties={"p": no_access}, states={}))
        self.assertRefused(mode[:-3] + b"\x08" + mode[-2:], "property flags")

    def test_a_call_needs_a_whole_number_of_arguments_that_is_not_negative(self):
        data = pex.write(with_code(("callparent", [Name("Reset"), Name("x")])))
        self.assertEqual(data[-5:], b"\3\0\0\0\0")
        self.assertRefused(data[:-4] + b"\xff\xff\xff\xff", "argument count")
        self.assertRefused(data[:-5] + b"\4\0\0\0\0", "argument count")

    def test_jumps_must_land_inside_the_function_or_at_its_end(self):
        x = Name("x")
        for op, before in (("jmp", []), ("jmpt", [x]), ("jmpf", [x])):
            def jump(offset):
                return with_code(("nop", []), (op, [*before, offset]), ("nop", []))

            for offset in (-1, 0, 1, 2):
                self.assertSame(pex.read(pex.write(jump(offset))), jump(offset))
            for offset in (-2, 3, 2**31 - 1, -2**31, 1.0, True, "1", x, None):
                with self.subTest(op=op, offset=offset):
                    self.assertRefused(pex.write(jump(offset)), "jump")

    def test_two_spellings_of_one_name_are_refused_in_every_table(self):
        def function(**registers):
            return dict(states={"": {"go": Function("Go", **registers)}})

        lower, upper = ("coins", "Int"), ("COINS", "Int")
        for label, tables in {
                "variables": dict(variables={"a": Variable(*lower), "b": Variable(*upper)}),
                "properties": dict(properties={"a": Property(*lower, "x"), "b": Property(*upper, "x")}),
                "states": dict(states={"": {}, "Busy": {}, "BUSY": {}}),
                "functions": dict(states={"": {"a": Function("Go"), "b": Function("GO")}}),
                "parameters": function(params=[lower, upper]),
                "locals": function(locals=[lower, upper]),
                "a parameter and a local": function(params=[lower], locals=[upper])}.items():
            with self.subTest(label):
                self.assertRefused(pex.write(Script("Example", **tables)), "duplicate name")

    def test_a_property_without_its_variable_name_is_refused(self):
        script = Script("Example", properties={"p": Property("P", "Int", "::P_var")}, states={})
        data = pex.write(script).replace(b"\0\7::P_var", b"\0\0")
        self.assertRefused(data, "names no variable")

    def test_huge_lengths_take_no_more_steps_or_memory_than_the_file_justifies(self):
        take = pex._Reader.take
        steps = 0

        def counted(reader, size):
            nonlocal steps
            steps += 1
            return take(reader, size)

        def largest(block):
            return b"\xff" * len(block), b"\x7f" + b"\xff" * (len(block) - 1)

        for label, data in self.damaged("length", largest):
            with self.subTest(label), patch.object(pex._Reader, "take", counted):
                steps = 0
                tracemalloc.start()
                try:
                    self.assertRefused(data)
                    peak = tracemalloc.get_traced_memory()[1]
                finally:
                    tracemalloc.stop()
                self.assertLess(steps, len(data))
                self.assertLess(peak, 1_000_000)

    def test_a_long_name_used_many_times_is_kept_once(self):
        long = "a" * 60_000
        calls = with_code(*[("return", [Name(long)])] * 500)
        states = Script("Example", states={"": {}, **{f"s{n}": {"f": Function(long)} for n in range(500)}})
        for script in (calls, states):
            data = pex.write(script)
            tracemalloc.start()
            try:
                pex.read(data)
                peak = tracemalloc.get_traced_memory()[1]
            finally:
                tracemalloc.stop()
            self.assertLess(peak, 5_000_000)  # A copy for each use would need 30 million

    def test_instructions_have_their_published_numbers_and_operand_counts(self):
        """The other tests take the counts from the module, so a wrong one would escape them."""
        published = """nop iadd fadd isub fsub imul fmul idiv fdiv imod not ineg fneg assign cast
            cmp_eq cmp_lt cmp_lte cmp_gt cmp_gte jmp jmpt jmpf callmethod callparent callstatic return
            strcat propget propset array_create array_length array_getelement array_setelement
            array_findelement array_rfindelement"""
        self.assertEqual(pex.NAMES, tuple(published.split()))
        few = {0: "nop", 1: "jmp return", 4: "array_findelement array_rfindelement",
               2: "not ineg fneg assign cast jmpt jmpf callparent array_create array_length"}
        counts = dict.fromkeys(pex.NAMES, 3) | {name: count for count in few for name in few[count].split()}
        self.assertEqual(pex.ARITY, counts)
        self.assertEqual(pex.CALLS, {"callmethod", "callparent", "callstatic"})
        self.assertEqual(pex.JUMPS, {"jmp", "jmpt", "jmpf"})


class WriteTests(PexCase):
    def test_every_shape_comes_back_unchanged(self):
        script = every_shape()
        used = [op for state in script.states.values() for f in state.values() for op, _ in f.code]
        self.assertEqual(set(used), set(pex.NAMES))
        for original in (script, KEEPER, Script("Example"), Script("")):
            again = pex.read(pex.write(original))
            self.assertSame(again, original)
            self.assertEqual(again, original)
        self.assertSame(pex.read(pex.write(Script("Example", states={}))), Script("Example"))

    def test_a_name_and_equal_text_stay_different(self):
        script = pex.read(pex.write(with_code(("cmp_eq", [Name("x"), "x", Name("x")]))))
        [(_, operands)] = script.function("Go").code
        self.assertEqual([type(value) for value in operands], [Name, str, Name])

    def test_fractions_are_rounded_to_what_the_game_stores(self):
        script = pex.read(pex.write(with_code(("assign", [Name("x"), 0.1]))))
        [(_, [_, stored])] = script.function("Go").code
        self.assertEqual(stored, 0.10000000149011612)

    def test_letters_outside_utf8_survive(self):
        data = pex.write(Script("Example", doc="cafe")).replace(b"cafe", b"caf\xe9")
        self.assertEqual(pex.write(pex.read(data)), data)
        script = Script("Example", doc="caf\u00e9 \u2013 \U0001f600")
        self.assertSame(pex.read(pex.write(script)), script)

    def test_what_the_format_cannot_hold_is_refused(self):
        x, handler = Name("x"), Function("P", "Int")

        def with_property(**shape):
            return Script("Example", properties={"p": Property("P", "Int", **shape)})

        for label, script in {
                "whole number": with_code(("assign", [x, 2**31])),
                "negative whole number": with_code(("assign", [x, -2**31 - 1])),
                "fraction": with_code(("assign", [x, 1e39])),
                "long text": with_code(("assign", [x, "a" * 65_536])),
                "long header": Script("Example", source="a" * 65_536),
                "too many instructions": with_code(*[("nop", [])] * 65_536),
                "too many texts": with_code(("callstatic", [x, x, x, *map(str, range(65_536))])),
                "negative flags": Script("Example", flags=-1),
                "time": Script("Example", compiled=2**64),
                "operand": with_code(("assign", [x, [1]])),
                "missing operand": with_code(("assign", [x])),
                "extra operand": with_code(("assign", [x, 1, 2])),
                "short call": with_code(("callstatic", [x, x])),
                "instruction": with_code(("jump", [1])),
                "neither variable nor functions": with_property(),
                "missing setter": with_property(getter=handler),
                "setter in place of a getter": with_property(writable=False, setter=handler),
                "getter without permission": with_property(readable=False, writable=False, getter=handler),
                "variable and getter": with_property(variable="::P_var", getter=handler)}.items():
            with self.subTest(label), self.assertRaises(ValueError):
                pex.write(script)


class LookupTests(PexCase):
    def test_calls_ignore_letter_case_and_fall_back_to_the_empty_state(self):
        script = pex.read(joined(by_hand()))
        self.assertEqual(script.function("PAY").doc, "Hands it over.")
        self.assertEqual(script.function("pay", "BUSY").code, [])
        self.assertIs(script.function("Audit", "Busy"), script.states[""]["audit"])
        self.assertIs(script.function("Pay", "Unknown"), script.states[""]["pay"])
        self.assertIsNone(script.function("Missing", "Busy"))


class CodeTests(PexCase):
    def test_an_assignment_that_the_compiler_has_spoiled_is_found(self):
        for steps in SPOILED:
            self.assertEqual(list(pex.spoiled(with_names(*steps))), [("Go", "days")])
        for steps in SOUND:
            self.assertEqual(list(pex.spoiled(with_names(*steps))), [])


if __name__ == "__main__":
    unittest.main()
