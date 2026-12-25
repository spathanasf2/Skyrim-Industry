"""Small invented scripts on an invented engine. No game, Creation Kit or file from either is needed."""

import copy
import re
import struct
import unittest

from integration import pex
from integration.pex import Function, Name, Property, Script, Variable
from integration.vm import Fault, Machine, Pause, Program, Thing, native


# Assembly for tests

def literal(word):
    """Quoted text, numbers, true, false and none are values. Any other word is a name."""
    if word.startswith('"'):
        return word[1:-1]
    if word in ("true", "false", "none"):
        return {"true": True, "false": False}.get(word)
    if re.fullmatch(r"-?\d+", word):
        return int(word)
    return float(word) if re.fullmatch(r"-?\d+\.\d+", word) else Name(word)


def assemble(text):
    """One instruction per line, as in 'jmpf ready end'. 'end:' marks the place to jump to."""
    rows, places = [], {}
    for line in filter(None, map(str.strip, text.splitlines())):
        if line.endswith(":"):
            places[line[:-1]] = len(rows)
        else:
            rows.append(re.findall(r'"[^"]*"|\S+', line))
    code = []
    for pc, (op, *words) in enumerate(rows):
        jump = [places[words.pop()] - pc] if op in pex.JUMPS else []
        code.append((op, [literal(word) for word in words] + jump))
    return code


def pairs(text):
    """'Int a, Quest b' as [('a', 'Int'), ('b', 'Quest')]."""
    return [tuple(reversed(row.split())) for row in text.split(",") if row.strip()]


def function(heading, text="", registers="", is_global=False):
    """heading is written as in Papyrus: 'Int Function Add(Int a, Int b)' or 'Function Stop()'."""
    result, name, params = re.fullmatch(r"(\S*) ?Function (\w+)\((.*)\)", heading).groups()
    registers = pairs(registers) + [("::NoneVar", "None")]
    return Function(name, result or "None", pairs(params), registers, assemble(text), is_global)


def table(rows):
    return {row.name.lower(): row for row in rows}


def script(name, *functions, parent="Quest", fields=(), properties=(), auto_state="", **states):
    """A script as the compiler would write it, with the two state functions that it adds."""
    added = [function("Function GotoState(String asNewState)", """
                 callmethod onEndState self ::NoneVar
                 assign ::State asNewState
                 callmethod onBeginState self ::NoneVar"""),
             function("String Function GetState()", "return ::State")]
    states = {"": [*functions, *added], **states}
    row = Script(name, parent, table(fields), table(properties),
                 {state.lower(): table(rows) for state, rows in states.items()}, auto_state)
    return pex.read(pex.write(row))


# An engine with one kind of object, a clock and a notebook

class Quest(Thing):
    @native
    def Weigh(self, game, coins: "Int", heavy: "Bool" = False) -> "Float":
        return coins * (2 if heavy else 1)

    @native
    def Partner(self, game) -> "Quest":
        return getattr(self, "partner", None)

    @native
    def Meet(self, game, other: "Quest"):
        self.partner = other

    @native
    def get_Size(self, game) -> "Int":
        return 7


class Utility:
    @native
    def Wait(game, seconds: "Float"):
        return Pause("real", game.clocks["real"] + seconds)

    @native
    def Ask(game) -> "Int":
        return Pause("real", game.clocks["real"] + 1, 3)

    @native
    def Note(game, text: "String"):
        game.notes.append(text)


def machine(*scripts, **options):
    game = Machine(Program(scripts), [Quest, Utility], **options)
    game.notes = []
    return game


def single(value):
    return struct.unpack("<f", struct.pack("<f", value))[0]


HELPER = script("Helper", function("Int Function Twice(Int a)", "iadd a a a\nreturn a", is_global=True),
                function("Int Function Thrice(Int a)", """
                    callstatic Helper Twice b a
                    iadd a a b
                    return a""", "Int b", is_global=True))

# One use of every instruction: result type, body with the answer in out, registers, answer
USES = {
    "nop": ("Int", "nop\nassign out 1", "", 1),
    "iadd": ("Int", "iadd out 2 -5", "", -3),
    "isub": ("Int", "isub out 2 5", "", -3),
    "imul": ("Int", "imul out 65536 -32768", "", -2**31),
    "idiv": ("Int", "idiv out -7 2", "", -3),
    "imod": ("Int", "imod out -7 3", "", -1),
    "ineg": ("Int", "ineg out 2147483647", "", 1 - 2**31),
    "fadd": ("Float", "fadd out 0.1 0.2", "", single(single(0.1) + single(0.2))),
    "fsub": ("Float", "fsub out 0.1 0.2", "", single(single(0.1) - single(0.2))),
    "fmul": ("Float", "fmul out 0.1 0.1", "", single(single(0.1) ** 2)),
    "fdiv": ("Float", "fdiv out 1.0 3.0", "", single(1 / 3)),
    "fneg": ("Float", "fneg out 0.5", "", -0.5),
    "not": ("Bool", "not out false", "", True),
    "assign": ("String", 'assign out "coin"', "", "coin"),
    "cast": ("Int", "cast out 2.9", "", 2),
    "cmp_eq": ("Bool", "cmp_eq out 3 3", "", True),
    "cmp_lt": ("Bool", "cmp_lt out 3 3", "", False),
    "cmp_lte": ("Bool", "cmp_lte out 3 3", "", True),
    "cmp_gt": ("Bool", "cmp_gt out 3 3", "", False),
    "cmp_gte": ("Bool", "cmp_gte out 3 3", "", True),
    "jmp": ("Int", "jmp end\nassign out 1\nend:", "", 0),
    "jmpt": ("Int", "jmpt true end\nassign out 1\nend:", "", 0),
    "jmpf": ("Int", "jmpf true end\nassign out 1\nend:", "", 1),
    "callmethod": ("Float", "callmethod Weigh self out 5 true", "", 10.0),
    "callparent": ("Float", "callparent Weigh out 5 false", "", 5.0),
    "callstatic": ("Int", "callstatic Helper Twice out 21", "", 42),
    "return": ("Int", "return 9", "", 9),
    "strcat": ("String", 'strcat out "ten " "coins"', "", "ten coins"),
    "propget": ("Int", "propget size self out", "", 7),
    "propset": ("Int", "propset Fee self 12\npropget Fee self out", "", 12),
    "array_create": ("Int", "array_create row 3\narray_getelement out row 2", "Int[] row", 0),
    "array_length": ("Int", "array_create row 3\narray_length out row", "Quest[] row", 3),
    "array_getelement": ("Bool", "array_create row 1\narray_getelement out row 0", "Bool[] row", False),
    "array_setelement": (
        "Float", "array_create row 2\narray_setelement row 1 2.5\narray_getelement out row 1",
        "Float[] row", 2.5),
    "array_findelement": ("Int", "array_create row 4\narray_findelement row out 0 1", "Int[] row", 1),
    "array_rfindelement": ("Int", "array_create row 4\narray_rfindelement row out 0 -1", "Int[] row", 3),
}


class Values(unittest.TestCase):
    def result(self, kind, body, registers="", **options):
        """Run a function body and return what it leaves in out."""
        clerk = script("Clerk", function(f"{kind} Function Run()", body + "\nreturn out",
                                         f"{kind} out, {registers}"),
                       fields=[Variable("::Fee_var", "Int"), Variable("rate", "Float", 0.25)],
                       properties=[Property("Fee", "Int", "::Fee_var")])
        game = machine(clerk, HELPER, **options)
        quest = Quest("clerk")
        game.attach(quest, "Clerk")
        return game.call(quest, "Run")

    def fault(self, body, registers="", kind="Int", **options):
        with self.assertRaises(Fault) as caught:
            self.result(kind, body, registers, **options)
        return caught.exception

    def test_every_instruction_does_its_work(self):
        self.assertEqual(set(USES), set(pex.NAMES))
        for op, (kind, body, registers, answer) in USES.items():
            with self.subTest(op=op):
                self.assertIn(op, body + "return")
                got = self.result(kind, body, registers)
                self.assertEqual((got, type(got)), (answer, type(answer)))

    def test_a_variable_that_nothing_was_stored_in_has_the_default_of_its_type(self):
        blank = {"Int": 0, "Float": 0.0, "Bool": False, "String": "", "Quest": None, "Int[]": None}
        fields = [Variable(f"v{n}", kind) for n, kind in enumerate(blank)]
        quest = Quest("blank")
        row = machine(script("Blank", fields=fields)).attach(quest, "Blank")
        for n, (kind, value) in enumerate(blank.items()):
            for got in row[f"v{n}"], self.result(kind, ""):
                self.assertEqual((got, type(got)), (value, type(value)), kind)

    def test_casts_follow_the_type_of_the_destination(self):
        for kind, value, answer in (
                ("Int", "-2.9", -2), ("Int", "true", 1), ("Int", '" 12abc"', 12), ("Int", '"abc"', 0),
                ("Int", '"3.99"', 3), ("Int", '"1e3"', 1), ("Int", '".5"', 0),
                ("Float", "3", 3.0), ("Float", "16777217", 16777216.0), ("Float", '"-1.5x"', -1.5),
                ("Float", '"none"', 0.0), ("Float", "false", 0.0), ("Float", '"1e3"', 1000.0),
                ("Bool", "0.00005", False), ("Bool", "0.0001", True), ("Bool", "-3", True),
                ("Bool", '""', False), ("Bool", '"no"', True), ("Bool", "none", False),
                ("Bool", "self", True),
                ("String", "1.25", "1.250000"), ("String", "0.1", "0.100000"), ("String", "-7", "-7"),
                ("String", "true", "True"), ("String", "false", "False"), ("String", "none", "None"),
                ("String", "self", "[Clerk <clerk>]"), ("Quest", "none", None), ("Helper", "self", None)):
            with self.subTest(kind=kind, value=value):
                got = self.result(kind, f"cast out {value}")
                self.assertEqual((got, type(got)), (answer, type(answer)))

    def test_comparisons(self):
        """The answers for a smaller first value, for equal values and for a larger first value."""
        answers = {"cmp_eq": (False, True, False), "cmp_lt": (True, False, False),
                   "cmp_lte": (True, True, False), "cmp_gt": (False, False, True),
                   "cmp_gte": (False, True, True)}
        for low, high in ("3", "4"), ("-1", "0"), ("2.5", "2.6"), ("0.0", "0.0002"), ('"coin"', '"ore"'):
            for op, expected in answers.items():
                pairs = (low, high), (high, high), (high, low)
                self.assertEqual(tuple(self.result("Bool", f"{op} out {a} {b}") for a, b in pairs), expected,
                                 (op, low, high))
        # Text that a script puts together is another object in Python
        self.assertTrue(self.result("Bool", 'strcat text "co" "in"\ncmp_eq out text "coin"', "String text"))
        for a, b, equal in (("true", "true", True), ("true", "false", False), ("2147483647", "-1", False),
                            ("self", "self", True), ("self", "none", False)):
            self.assertIs(self.result("Bool", f"cmp_eq out {a} {b}"), equal, (a, b))

    def test_fractions_that_differ_by_a_ten_thousandth_are_equal(self):
        self.assertTrue(self.result("Bool", "cmp_eq out 1.0 1.00005"))
        self.assertTrue(self.result("Bool", "cmp_eq out 0.0001 0.0"))
        self.assertEqual(self.result("Float", "fdiv out 1.0 0.0001"), 10000.0)  # Yet it can divide
        self.assertFalse(self.result("Bool", "cmp_lt out 1.0 1.00005"))
        self.assertTrue(self.result("Bool", "cmp_gte out 1.0 1.00005"))
        self.assertTrue(self.result("Bool", "cmp_lt out 1.0 1.0002"))

    def test_text_ignores_letter_case_and_names_do_too(self):
        self.assertFalse(self.result("Bool", 'cmp_eq out "coin" "ore"'))
        self.assertTrue(self.result("Bool", 'cmp_lt out "Coin" "ore"'))
        self.assertEqual(self.result("Float", "assign OUT RATE"), 0.25)

    def test_arrays_are_shared_and_a_missing_one_is_empty(self):
        shared = "array_create a 2\nassign b a\narray_setelement b 0 5\narray_getelement out a 0"
        self.assertEqual(self.result("Int", shared, "Int[] a, Int[] b"), 5)
        for change, equal in ("", True), ("array_setelement b 1 5", False), ("array_create b 3", False):
            twins = f"array_create a 2\narray_create b 2\n{change}\ncmp_eq out a b"
            self.assertIs(self.result("Bool", twins, "Int[] a, Int[] b"), equal, change)
        self.assertEqual(self.result("Int", "assign out 4\narray_length out a", "Int[] a"), 0)
        self.assertEqual(self.result("Int", "array_findelement a out 0 0", "Int[] a"), -1)

    def test_a_search_goes_forward_or_backward_from_its_start(self):
        row = "array_create row 128\narray_setelement row 1 7\narray_setelement row 127 7\n"
        for search, found in (("findelement row out 7 0", 1), ("findelement row out 7 2", 127),
                              ("findelement row out 9 0", -1), ("rfindelement row out 7 -1", 127),
                              ("rfindelement row out 7 126", 1), ("rfindelement row out 7 0", -1)):
            with self.subTest(search=search):
                self.assertEqual(self.result("Int", f"{row}array_{search}", "Int[] row"), found)

    def test_everything_undefined_is_a_fault(self):
        for body, registers, reason in (
                ("iadd out 2147483647 1", "", "32 bits"), ("isub out -2147483648 1", "", "32 bits"),
                ("imul out 65536 32768", "", "32 bits"), ("ineg out -2147483648", "", "32 bits"),
                ("idiv out -2147483648 -1", "", "32 bits"), ("imod out -2147483648 -1", "", "32 bits"),
                ("cmp_lt b -2147483648 1", "Bool b", "32 bits"), ("cast out 3000000000.0", "", "32 bits"),
                ('cast out "3000000000"', "", "32 bits"),
                ("fmul f 100000000000000000000.0 100000000000000000000.0", "Float f", "too large"),
                ("idiv out 5 0", "", "zero"), ("imod out 5 0", "", "zero"),
                ("fdiv f 1.0 0.0", "Float f", "zero"), ("fdiv f 1.0 0.00005", "Float f", "zero"),
                ("array_create row 0", "Int[] row", "array of 0"),
                ("array_create row 129", "Int[] row", "array of 129"),
                ("array_getelement out row 0", "Int[] row", "None is not an array"),
                ("array_length out 5", "", "5 is not an array"),
                ("array_create row 3\narray_getelement out row 3", "Int[] row", "index 3 "),
                ("array_create row 3\narray_getelement out row -1", "Int[] row", "index -1 "),
                ("array_create row 3\narray_setelement row 3 1", "Int[] row", "index 3 "),
                ("array_create row 3\narray_setelement row 0 1.0", "Int[] row", "cannot hold 1.0"),
                ("array_create row 3\narray_findelement row out 0 3", "Int[] row", "index 3 "),
                ("array_create row 3\narray_findelement row out 0 -1", "Int[] row", "index -1 "),
                ('array_create row 3\narray_findelement row out "0" 0', "Int[] row", "cannot hold '0'"),
                ("callmethod Weigh q f 1 true", "Quest q, Float f", "used on None"),
                ("propget Size q out", "Quest q", "used on None"),
                ("propset Fee q 1", "Clerk q", "used on None"),
                ("callmethod Wiegh self f 1 true", "Float f", "Quest has no Wiegh"),
                ("callstatic Utility Sleep ::NoneVar 1.0", "", "Utility has no Sleep"),
                ("callstatic Weather Clear ::NoneVar", "", "weather has no Clear"),
                ("callstatic Clerk Run out", "", "clerk has no Run"),
                ("propset Fee self 1.5", "", "takes int, not 1.5"),
                ("callmethod Weigh self f 1", "Float f", "takes 2 values, not 1"),
                ("callmethod Weigh self f 1.0 true", "Float f", "takes int, not 1.0"),
                ("callmethod Weigh self f none true", "Float f", "takes int, not None"),
                ("propset Size self 8", "", "Quest has no Size"),
                ("callmethod GotoState self ::NoneVar \"Lunch\"", "", "no state 'Lunch'"),
                ('cmp_eq b "Coin" "coin"', "Bool b", "as equal"),
                ("cmp_lt b true false", "Bool b", "cannot compare"),
                ("cmp_eq b 1 1.0", "Bool b", "cannot compare"),
                ("cmp_eq b self 1", "Bool b", "cannot compare"),
                ("array_create row 1\ncmp_eq b row 1", "Int[] row, Bool b", "cannot compare"),
                ('strcat s "a" 1', "String s", "cannot join"),
                ('cast f "0x10"', "Float f", "hexadecimal"), ('cast f " -Infantry"', "Float f", "infinite"),
                ("cast out none", "", "cannot turn None into int"),
                ("cast out self", "", "cannot turn clerk into int"),
                ("iadd out 1 1.0", "", "iadd cannot use"), ("assign out 1.0", "", "cannot hold 1.0"),
                ("assign out coins", "", "no variable coins"), ("assign self none", "", "no variable self")):
            with self.subTest(body=body):
                fault = self.fault(body, registers)
                self.assertIn(reason, fault.reason)
                self.assertEqual(fault.script, "Clerk")

    def test_text_that_differs_only_in_case_is_a_fault_in_a_search_too(self):
        body = 'array_create row 2\narray_setelement row 1 "Ore"\narray_findelement row out "ore" 0'
        self.assertIn("as equal", self.fault(body, "String[] row").reason)

    def test_a_fault_names_the_script_the_function_the_instruction_and_the_callers(self):
        fault = self.fault("assign out 1\ncallstatic Helper Thrice out 1500000000")
        self.assertEqual((fault.script, fault.function, fault.pc), ("Helper", "Twice", 0))
        self.assertEqual(fault.callers, ["Helper.Thrice", "Clerk.Run"])
        self.assertIn("Helper.Twice at instruction 0: 3000000000 does not fit", str(fault))
        self.assertEqual(self.fault("nop\nnop\nidiv out 1 0").pc, 2)

    def test_a_fault_names_the_state(self):
        clerk = script("Clerk", auto_state="Shut",
                       Shut=[function("Int Function Run()", "idiv out 1 0\nreturn out", "Int out")])
        game, quest = machine(clerk), Quest("clerk")
        game.attach(quest, "Clerk")
        with self.assertRaisesRegex(Fault, "Clerk.shut.Run at instruction 0: division by zero") as caught:
            game.call(quest, "Run")
        self.assertEqual(caught.exception.function, "shut.Run")

    def test_a_function_named_as_careless_goes_on_like_the_game_does(self):
        careless = {"careless": ["Clerk.Run"]}
        for body, answer in (
                ("idiv out 7 0", 41), ("imod out 7 0", 41), ("iadd out 2147483647 1", -2**31),
                ("isub out -2147483648 1", 2**31 - 1), ("imul out 65536 65536", 0),
                ("array_create row 3\narray_getelement out row 3", 41)):
            with self.subTest(body=body):
                body = "assign out 41\n" + body
                self.assertEqual(self.result("Int", body, "Int[] row", **careless), answer)
                self.fault(body, "Int[] row", careless=["Clerk.Walk"])
        for body in ("idiv out -2147483648 -1", "array_getelement out row 0", "idiv out 1 0.0",
                     "cast out self"):
            with self.subTest(body=body):
                self.assertIn("is not known", self.fault(body, "Int[] row", **careless).reason)

    def test_a_loop_that_never_leaves_the_script_is_a_fault(self):
        self.assertIn("500 instructions", self.fault("top:\njmp top", limit=500).reason)
        busy = """
            top:
            iadd out out 1
            callstatic Utility Note ::NoneVar ""
            cmp_lt more out 400
            jmpt more top"""
        self.assertEqual(self.result("Int", busy, "Bool more", limit=500), 400)

    def test_a_function_must_return_what_it_promises(self):
        clerk = script("Clerk", function("Int Function Number()"), function("Quest Function Friend()"),
                       function("Int Function Half()", "return 0.5"))
        game, quest = machine(clerk), Quest("clerk")
        game.attach(quest, "Clerk")
        self.assertIsNone(game.call(quest, "Friend"))
        for name, got in ("Number", "None"), ("Half", "0.5"):
            with self.assertRaisesRegex(Fault, f"returns {got} instead of int"):
                game.call(quest, name)


class Objects(unittest.TestCase):
    """A shop and a bakery that extends it."""

    def setUp(self):
        shop = script(
            "Shop",
            function("String Function Greet()", 'return "shop"'),
            function("String Function Welcome()", "callmethod Greet self out\nreturn out", "String out"),
            function("String Function Motto()", 'return "always"'),
            function("Function OnBeginState()", 'callstatic Utility Note ::NoneVar "begin none"'),
            fields=[Variable("::Price_var", "Int", 5), Variable("served", "Int")],
            properties=[Property("Price", "Int", "::Price_var"),
                        Property("Served", "Int", getter=function("Int Function Served()", "return served"),
                                 setter=function("Function Served(Int value)", "iadd served value 1"))],
            auto_state="Open",
            Open=[function("String Function Motto()", 'return "open"'),
                  function("Function OnEndState()", 'callstatic Utility Note ::NoneVar "end open"')],
            Closed=[function("Function OnBeginState()", 'callstatic Utility Note ::NoneVar "begin closed"')])
        bakery = script(
            "Bakery",
            function("String Function Greet()", """
                callparent Greet out
                strcat out out " with bread"
                return out""", "String out"),
            function("String Function Motto()", 'return "bread"'),
            function("Int Function Total(Int loaves)", "imul out loaves ::Price_var\nreturn out", "Int out"),
            parent="Shop", fields=[Variable("served", "Int", 40)])
        visitor = script(
            "Visitor",
            function("Int Function Ask(Quest who)", """
                cast place who
                jmpf place end
                propset Served place 20
                propget Served place served
                propget Price place price
                iadd price price served
                end:
                return price""", "Shop place, Int served, Int price"),
            function("Function Send(Shop place)", 'callmethod GotoState place ::NoneVar "Closed"'))
        self.game = machine(shop, bakery, visitor)
        self.shop, self.bakery, self.guest = Quest("shop"), Quest("bakery"), Quest("guest")
        self.game.attach(self.shop, "Shop")
        self.game.attach(self.bakery, "bakery", price=8)
        self.game.attach(self.guest, "Visitor")

    def test_a_child_overrides_calls_its_parent_and_reads_its_properties(self):
        self.assertEqual(self.game.call(self.shop, "Welcome"), "shop")
        self.assertEqual(self.game.call(self.bakery, "Welcome"), "shop with bread")
        self.assertEqual(self.game.call(self.bakery, "Total", 3), 24)

    def test_the_current_state_wins_even_when_only_the_parent_has_it(self):
        self.assertEqual(self.game.call(self.shop, "Motto"), "open")
        self.assertEqual(self.game.call(self.bakery, "Motto"), "open")
        self.game.call(self.bakery, "GotoState", "closed")
        self.assertEqual(self.game.call(self.bakery, "Motto"), "bread")
        self.assertEqual(self.game.call(self.shop, "Motto"), "open")

    def test_a_change_of_state_ends_the_old_one_and_begins_the_new_one(self):
        self.assertEqual(self.game.call(self.shop, "GetState"), "Open")
        self.game.call(self.guest, "Send", self.shop)
        self.game.call(self.shop, "GotoState", "")
        self.assertEqual(self.game.notes, ["end open", "begin closed", "begin none"])
        self.assertEqual(self.game.call(self.shop, "GetState"), "")

    def test_properties_work_from_another_script_and_from_a_test(self):
        self.assertEqual(self.game.call(self.guest, "Ask", self.shop), 26)
        self.assertEqual(self.game.call(self.guest, "Ask", self.bakery), 29)
        self.assertEqual(self.game.call(self.guest, "Ask", self.guest), 0)
        self.assertEqual(self.game.read(self.shop, "Served"), 21)
        self.assertEqual(self.game.read(self.bakery, "Price"), 8)
        self.assertEqual(self.bakery.scripts["bakery"]["Price"], 8)
        self.assertEqual(self.bakery.scripts["bakery"]["served"], 40)  # Its own, not the parent's 21

    def test_set_up_mistakes_are_refused(self):
        for action, reason in (
                (lambda: self.game.attach(self.shop, "Smithy"), "no script Smithy"),
                (lambda: self.game.attach(self.shop, "Shop"), "already has"),
                (lambda: self.game.attach(Thing("rock"), "Shop"), "rock is not"),
                (lambda: self.game.fill(self.shop, "Bakery", Price=1), "shop does not have Bakery"),
                (lambda: self.game.fill(self.shop, "Shop", Cost=1), "no auto property Cost"),
                (lambda: self.game.fill(self.shop, "Shop", Served=1), "no auto property Served"),
                (lambda: self.game.fill(self.shop, "Shop", Price="5"), "not of type int"),
                (lambda: self.game.fill(self.shop, "Shop", Price=2**31), "32 bits"),
                (lambda: self.game.start(self.shop, "Bake"), "0 scripts on shop have Bake"),
                (lambda: self.shop.scripts["shop"].__setitem__("Price", None), "cannot hold None"),
                (lambda: self.shop.scripts["shop"]["cost"], "no variable or auto property cost"),
                (lambda: self.game.is_a(self.shop, "faction"), "unknown type faction"),
                (lambda: Program([HELPER, HELPER]), "given twice"),
                (lambda: Program([script("A", parent="B"), script("B", parent="A")]), "extends itself")):
            with self.subTest(reason=reason), self.assertRaisesRegex(ValueError, reason):
                action()
        self.game.attach(self.shop, "Bakery")
        with self.assertRaisesRegex(Fault, "shop has several scripts of type shop"):
            self.game.call(self.guest, "Ask", self.shop)

    def test_two_scripts_on_one_object_keep_to_themselves_and_both_hear_an_event(self):
        self.game.attach(self.shop, "Bakery", Price=8)
        for name, welcome, price in ("shop", "shop", 5), ("bakery", "shop with bread", 8):
            self.assertEqual(self.game.call(self.shop, "Welcome", script=name), welcome)
            self.assertEqual(self.game.read(self.shop, "Price", script=name), price)
        self.assertEqual(len(self.game.send(self.shop, "OnBeginState")), 2)
        self.assertEqual(self.game.things.count(self.shop), 1)

    def test_a_script_with_engine_functions_of_its_own_is_refused(self):
        stock = script("Stock", function("Function Weigh()"))
        stock.states[""]["weigh"].is_native = True
        with self.assertRaisesRegex(ValueError, "Stock.Weigh is an engine function"):
            Program([stock])

    def test_a_list_from_a_test_becomes_an_array_of_the_declared_type(self):
        shelf = script("Shelf", function("Float Function Last(Float[] rows)", """
                           array_getelement out rows 2
                           return out""", "Float out"),
                       fields=[Variable("::Friends_var", "Quest[]")],
                       properties=[Property("Friends", "Quest[]", "::Friends_var")])
        game, quest = machine(shelf), Quest("shelf")
        values = game.attach(quest, "Shelf", Friends=[quest, None])
        self.assertEqual((values["Friends"], values["Friends"].kind), ([quest, None], "quest"))
        self.assertEqual(game.call(quest, "Last", [1, 2.5, 3]), 3.0)
        game.fill(quest, "Shelf", Friends=None)
        self.assertIsNone(values["Friends"])
        with self.assertRaisesRegex(Fault, "Shelf.Last at instruction 0: '3' is not of type float"):
            game.call(quest, "Last", [1, 2.5, "3"])

    def test_a_property_that_can_only_be_read_cannot_be_set(self):
        scale = script("Scale", function("Function Reset()", "propset Load self 0"),
                       properties=[Property("Load", "Int", getter=function("Int Function Load()", "return 3"),
                                            writable=False)])
        game, quest = machine(scale), Quest("scale")
        game.attach(quest, "Scale")
        self.assertEqual(game.read(quest, "Load"), 3)
        with self.assertRaisesRegex(Fault, "Load has no way to set it"):
            game.call(quest, "Reset")

    def test_a_call_that_means_two_things_is_a_fault(self):
        tricky = script("Tricky", function("Float Function Weigh(Int coins, Bool heavy)", "return 0.0"),
                        function("Function Run(Quest who)", "callmethod Weigh who out 1 false", "Float out"))
        game, quest = machine(tricky), Quest("scale")
        game.attach(quest, "Tricky")
        with self.assertRaisesRegex(Fault, "one thing on quest and another on tricky"):
            game.call(quest, "Run", quest)

    def test_a_deleted_object_answers_nothing(self):
        scale = script("Scale", function("Float Function Run(Quest who)",
                                         "callmethod Weigh who out 1 false\nreturn out", "Float out"))
        game, quest, stone = machine(scale), Quest("scale"), Quest("stone")
        game.attach(quest, "Scale")
        self.assertEqual(game.call(quest, "Run", stone), 1.0)
        stone.gone = True
        with self.assertRaisesRegex(Fault, "stone has been deleted"):
            game.call(quest, "Run", stone)

    def test_a_deleted_object_cannot_be_handed_to_the_engine(self):
        scale = script("Scale", function("Function Run(Quest who)", "callmethod Meet self ::NoneVar who"))
        game, quest, stone = machine(scale), Quest("scale"), Quest("stone")
        game.attach(quest, "Scale")
        game.call(quest, "Run", stone)
        self.assertIs(quest.partner, stone)
        stone.gone = True
        with self.assertRaisesRegex(Fault, "stone has been deleted"):
            game.call(quest, "Run", stone)


# Adds one to a count that it reads before a call and writes after it, so two threads can lose one.
CASHIER = script(
    "Cashier",
    function("Function Pay()", """
        iadd next coins 1
        callstatic Utility Note ::NoneVar "paid"
        assign coins next""", "Int next"),
    function("Function Safe()", """
        jmpf busy free
        return none
        free:
        assign busy true
        callmethod Pay self ::NoneVar
        assign busy false"""),
    function("Int Function Local()", """
        array_create row 5
        array_setelement row 0 1
        array_length out row
        callmethod Own self out out
        propset Rate self out
        propget Rate self out
        return out""", "Int[] row, Int out"),
    function("Int Function Own(Int a)", "iadd a a coins\nreturn a"),
    function("Int Function Abroad(Cashier other)", """
        callmethod Own other out 1
        propget Rate other out
        propset Rate other 3
        callmethod Partner self ::NoneVar
        callstatic Cashier Fixed out
        return out""", "Int out"),
    function("Int Function Fixed()", "callstatic Helper Thrice out 1\nreturn out", "Int out", is_global=True),
    function("Function Nap(Float seconds, String text)", """
        callstatic Utility Wait ::NoneVar seconds
        callstatic Utility Note ::NoneVar text"""),
    function("Int Function Question()", """
        callstatic Utility Ask out
        iadd out out coins
        return out""", "Int out"),
    fields=[Variable("coins", "Int"), Variable("busy", "Bool"), Variable("::Rate_var", "Int")],
    properties=[Property("Rate", "Int", "::Rate_var")],
    Shut=[function("Function OnBell()", 'callstatic Utility Note ::NoneVar "shut"')])


class Threads(unittest.TestCase):
    def setUp(self):
        self.game = machine(CASHIER, HELPER)
        self.desk, self.other = Quest("desk"), Quest("other")
        self.coins = self.game.attach(self.desk, "Cashier")
        self.game.attach(self.other, "Cashier", Rate=4)

    def points(self, name, *args):
        thread = self.game.start(self.desk, name, *args)
        self.game.finish(thread)
        return thread.points

    def test_only_calls_that_leave_the_object_are_switching_points(self):
        self.assertEqual(self.points("Local"), 0)
        self.assertEqual(self.points("Pay"), 2)
        # A function, two properties, an engine function on self and a static function, two points each.
        # A static function holds no lock, so its own calls to static functions add none.
        self.assertEqual(self.points("Abroad", self.other), 10)
        # A variable that happens to hold the object itself changes nothing
        self.assertEqual(self.points("Abroad", self.desk), 4)

    def test_an_action_runs_once_at_the_chosen_switching_point(self):
        for point, expected in (1, ["test", "paid"]), (2, ["paid", "test"]), (3, ["paid"]):
            self.game.notes.clear()
            thread = self.game.start(self.desk, "Pay")
            thread.interrupts[point] = lambda game: game.notes.append("test")
            self.game.finish(thread)
            self.assertEqual(self.game.notes, expected)

    def test_a_second_thread_at_either_point_loses_an_update(self):
        for point in 1, 2:
            self.coins["coins"] = 0
            thread = self.game.start(self.desk, "Pay")
            thread.interrupts[point] = lambda game: game.call(self.desk, "Pay")
            self.game.finish(thread)
            self.assertEqual(self.coins["coins"], 1)

    def test_a_flag_set_before_the_first_call_keeps_the_second_thread_out(self):
        for point in 1, 2:
            self.coins["coins"] = 0
            thread = self.game.start(self.desk, "Safe")
            thread.interrupts[point] = lambda game: game.call(self.desk, "Safe")
            self.game.finish(thread)
            self.assertEqual((self.coins["coins"], self.coins["busy"]), (1, False))
        self.game.call(self.desk, "Safe")
        self.assertEqual(self.coins["coins"], 2)

    def test_a_seed_mixes_threads_the_same_way_every_time(self):
        def total(seed):
            game = machine(CASHIER, HELPER, seed=seed)
            desk = Quest("desk")
            coins = game.attach(desk, "Cashier")
            for _ in range(5):
                game.start(desk, "Pay")
            game.finish()
            return coins["coins"]
        totals = [total(seed) for seed in range(20)]
        self.assertEqual(totals, [total(seed) for seed in range(20)])
        self.assertGreater(len(set(totals)), 1)
        self.assertLess(min(totals), 5)

    def test_time_moves_to_the_next_wake_up_when_every_thread_sleeps(self):
        self.game.start(self.desk, "Nap", 5, "late")
        early = self.game.start(self.desk, "Nap", 2, "early")
        self.game.settle()
        self.assertEqual((self.game.notes, self.game.clocks["real"]), ([], 0))
        self.game.finish(early)
        self.assertEqual((self.game.notes, self.game.clocks["real"]), (["early"], 2))
        self.game.finish()
        self.assertEqual((self.game.notes, self.game.clocks["real"]), (["early", "late"], 5))
        with self.assertRaisesRegex(ValueError, "never happen"):
            self.game.pass_time()

    def test_a_sleeper_wakes_in_the_middle_of_the_work_of_another_thread(self):
        """Something moves the clock during the work, or every call takes a second."""
        work = script("Work", function("Function Run()", """
            callstatic Utility Note ::NoneVar "one"
            callstatic Utility Note ::NoneVar "two"
            callstatic Utility Note ::NoneVar "three" """))
        for pace, action, notes in (
                (0, None, ["one", "two", "three", "awake"]),
                (0, lambda game: game.advance(5), ["one", "awake", "two", "three"]),
                (1, None, ["one", "two", "awake", "three"])):
            with self.subTest(pace=pace, action=action):
                game, quest = machine(work, CASHIER, HELPER, pace=pace), Quest("desk")
                game.attach(quest, "Work")
                game.attach(quest, "Cashier")
                game.start(quest, "Nap", 2.5, "awake")
                game.settle()
                thread = game.start(quest, "Run")
                if action:
                    thread.interrupts[2] = action
                game.finish()
                self.assertEqual(game.notes, notes)

    def test_an_engine_function_takes_a_frame_where_the_engine_says_so(self):
        """Properties and functions of other scripts take none. Whoever sleeps goes on in the frame after the last."""
        for free, name, args, seconds in (
                (None, "Abroad", (self.other,), 0.25), ("Partner", "Abroad", (self.other,), 0),
                (None, "Nap", (3, "up"), 3.5), ("Note", "Nap", (3, "up"), 3.25), ("Note", "Nap", (3.1, "up"), 3.5)):
            with self.subTest(free=free, name=name):
                self.setUp()
                self.game.frame, self.game.waits = 0.25, lambda cls, called: called != free
                self.game.call(self.desk, name, *args)
                self.assertEqual(self.game.clocks["real"], seconds)

    def test_others_run_while_a_question_is_open(self):
        thread = self.game.start(self.desk, "Question")
        self.game.settle()
        self.assertFalse(thread.done)
        self.game.call(self.desk, "Pay")
        self.assertEqual((self.game.finish(thread), thread.points), (4, 2))

    def test_an_event_nobody_handles_in_this_state_is_ignored(self):
        self.assertEqual(self.game.send(self.desk, "OnDoor"), [])
        self.assertEqual(len(self.game.send(self.desk, "OnBell")), 1)
        self.game.settle()
        self.game.call(self.desk, "GotoState", "Shut")
        self.game.send(self.desk, "OnBell")
        self.game.settle()
        self.assertEqual(self.game.notes, ["shut"])

    def test_a_fault_ends_its_thread_and_leaves_the_others(self):
        self.coins["coins"] = 2**31 - 1
        self.game.start(self.other, "Pay")
        with self.assertRaises(Fault):
            self.game.call(self.desk, "Pay")
        self.game.settle()
        self.assertEqual((self.game.notes, self.game.threads), (["paid"], []))

    def test_scripts_that_wait_for_each_other_for_ever_are_reported(self):
        poll = script("Poll",
                      function("Function Run()", "top:\ncallstatic Utility Wait ::NoneVar 0.1\njmp top"),
                      function("Function Spin()", 'top:\ncallstatic Utility Note ::NoneVar ""\njmp top'))
        for name, run in ("Run", Machine.finish), ("Spin", Machine.settle):
            game, quest = machine(poll), Quest("poll")
            game.attach(quest, "Poll")
            game.start(quest, name)
            with self.assertRaisesRegex(ValueError, "still busy after 500 turns"):
                run(game, turns=500)


class Saves(unittest.TestCase):
    LEDGER = """
        callstatic Utility Note ::NoneVar "one"
        iadd total total 1
        callstatic Utility Wait ::NoneVar 1.0
        iadd total total amount
        callmethod Step self ::NoneVar
        return total"""

    def ledger(self, step, *fields, body=None):
        return script("Ledger", function("Int Function Run(Int amount)", body or self.LEDGER),
                      function("Function Step()", f"iadd total total {step}"), fields=fields)

    def start(self):
        game, quest = machine(self.ledger(10, Variable("total", "Int"), Variable("rate", "Int", 3),
                                          Variable("gone", "Int", 4))), Quest("book")
        game.attach(quest, "Ledger")
        return game, game.start(quest, "Run", 100)

    def test_a_copy_made_at_any_switching_point_finishes_the_function(self):
        game, thread = self.start()
        game.finish(thread)
        self.assertEqual((thread.result, thread.points), (111, 4))
        for point in range(1, 5):
            copies = []
            game, thread = self.start()
            thread.interrupts[point] = lambda game: copies.append(copy.deepcopy(game))
            game.finish(thread)
            loaded, = copies
            again, = loaded.threads
            self.assertEqual((loaded.finish(again), again.points), (111, 4))
            with self.assertRaisesRegex(ValueError, "belongs to another copy"):
                loaded.finish(thread)  # This one has ended in the original
            self.assertEqual(loaded.notes, ["one"])
            self.assertEqual(loaded.things[0].scripts["ledger"]["total"], 111)
            self.assertIsNot(loaded.things[0], game.things[0])

    def test_a_long_chain_of_objects_can_be_saved(self):
        link = script("Link", fields=[Variable("next", "Quest")])
        game, quests = machine(link), [Quest(f"link {n}") for n in range(2000)]
        for quest in quests:
            game.attach(quest, "Link")
        for quest, following in zip(quests, quests[1:]):
            quest.scripts["link"]["next"] = following
        saved = copy.deepcopy(game)
        self.assertIs(saved.things[0].scripts["link"]["next"], saved.things[1])
        self.assertIsNot(saved.things[1], quests[1])

    def test_a_copy_goes_its_own_way(self):
        game, thread = self.start()
        game.step(thread)
        saved = copy.deepcopy(game)
        game.finish(thread)
        self.assertEqual((saved.notes, saved.clocks["real"], saved.threads[0].done), ([], 0, False))

    def test_a_newer_script_keeps_matching_values_and_the_old_body_finishes(self):
        newer = self.ledger(1000, Variable("total", "Int", 7), Variable("rate", "Float", 1.5),
                            Variable("extra", "Int", 8), body=self.LEDGER.replace("amount", "0"))
        game, thread = self.start()
        while thread.points < 3:
            game.step(thread)
        game.upgrade([newer])
        ledger = game.things[0].scripts["ledger"]
        self.assertEqual((ledger["total"], ledger["rate"], ledger["extra"]), (1, 1.5, 8))
        with self.assertRaisesRegex(ValueError, "no variable or auto property gone"):
            ledger["gone"]
        # The old body still adds its amount. Its call reaches the new Step.
        self.assertEqual(game.finish(thread), 1101)
        self.assertEqual(game.call(game.things[0], "Run", 100), 2102)

    def test_threads_of_a_missing_script_end_and_the_rest_stays(self):
        game, thread = self.start()
        game.step(thread)
        waiting = game.start(game.things[0], "Run", 1)
        game.upgrade([HELPER])
        self.assertEqual((thread.done, waiting.done), (True, True))
        self.assertEqual((game.threads, game.things[0].scripts), ([], {}))

    def test_a_thread_ends_when_its_script_is_gone_even_inside_a_function_of_the_parent(self):
        ledger = self.ledger(1, Variable("total", "Int"))
        game, book = machine(ledger, script("Journal", parent="Ledger")), Quest("book")
        game.attach(book, "Journal")
        thread = game.start(book, "Run", 5)
        game.step(thread)
        game.upgrade([ledger])
        self.assertEqual((thread.done, thread.result, book.scripts), (True, None, {}))

    def test_a_variable_whose_object_lost_the_type_in_an_upgrade_is_a_fault(self):
        clerk = script("Clerk", function("Function Post()", "callmethod Step book ::NoneVar"),
                       fields=[Variable("book", "Ledger")])
        ledger, desk, book = self.ledger(1, Variable("total", "Int")), Quest("desk"), Quest("book")
        game = machine(clerk, ledger, script("Journal", parent="Ledger"))
        game.attach(book, "Journal")
        game.attach(desk, "Clerk")["book"] = book
        game.call(desk, "Post")
        self.assertEqual(book.scripts["journal"]["total"], 1)
        game.upgrade([clerk, ledger, script("Journal", parent="Quest")])
        with self.assertRaisesRegex(Fault, "book no longer has ledger"):
            game.call(desk, "Post")


class Coverage(unittest.TestCase):
    def test_lists_functions_and_instructions_that_never_ran(self):
        clerk = script("Clerk", function("Int Function Run(Bool rich)", """
                           jmpf rich poor
                           return 1
                           jmp end
                           poor:
                           return 2
                           end:"""), function("Function Rest()", "nop\nnop"),
                       properties=[Property("Fee", "Int", getter=function("Int Function Fee()", "return 3"),
                                            writable=False)],
                       Shut=[function("Int Function Run(Bool rich)", "return 0")])
        game, quest = machine(clerk), Quest("clerk")
        game.attach(quest, "Clerk")
        program = copy.deepcopy(game).program
        game.call(quest, "Run", True)
        self.assertEqual(program.never_reached(), {"Clerk.Run": [3], "Clerk.Rest": [0, 1],
                                                   "Clerk.shut.Run": [0], "Clerk.Fee.get": [0]})
        game.call(quest, "Run", False)
        game.call(quest, "Rest")
        self.assertEqual(game.read(quest, "Fee"), 3)
        game.call(quest, "GotoState", "shut")
        game.call(quest, "Run", True)
        self.assertEqual(program.never_reached(), {})


if __name__ == "__main__":
    unittest.main()
