"""Turns core.py into SIFabric.psc, line by line, and compiles it with the project's own compile step.

    python -B build_script.py            writes build/fabric/SIFabric.psc and build/fabric/scripts/SIFabric.pex
    python -B build_script.py ship       writes integration/scripts/SIFabric.psc, the text that the mod is built from. A test
                                         says when that is no longer what core.py says

core.py uses only what has the same meaning in both languages: whole numbers, flat rows, while, if. What would differ is refused here
or caught by dialect.py: division of numbers below nought, a call inside brackets, a call beside `and`. Statements that only keep the
model's list of goods made and used are left out, the game does not need them.

A SAVE KEEPS OLD PROPERTIES FOR EVER [read in the program, next-saves.md]. So a table carries a mark of its contents in its name: a table that changes
is a new property, and an old save gets its new values from the plugin. Rows never change their name, their length or the meaning of a place.
"""
import ast
import sys
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
BUILD = HERE.parent / "build" / "fabric"  # For trials, never in version control
SHIPPED = HERE.parent / "integration" / "scripts" / "SIFabric.psc"
sys.path.insert(0, str(HERE))
import land  # noqa: E402
import core  # noqa: E402
import model  # noqa: E402

BOOKS = {"made", "used", "lost", "taken"}
# Tables of released scripts that no rule reads today. A save that was made in the middle of an evening goes on there with the instructions of its day, and
# those still look for them. So they stay, empty in a new game. Never take a name away
OLDER = "cPAYS_b3c4", "cBAD_c8ed", "cMOST_fa00"  # town-4 to town-4b
cap = lambda name: name[0].upper() + name[1:]


def table(name, values):
    """The property of a table: its name and a mark of what stands in it."""
    return f"c{cap(name)}_{zlib.crc32(','.join(map(str, values)).encode()) & 0xffff:04x}"


class Unlike(Exception):
    pass


class Script:
    def __init__(self):
        self.world = model.World(0, past=0)
        self.tree = ast.parse((HERE / "core.py").read_text(encoding="utf-8"))
        self.rows, self.numbers, self.tables = {}, {}, {}
        self.kinds = {}
        cls = next(n for n in self.tree.body if isinstance(n, ast.ClassDef))
        self.functions = [f for f in cls.body if isinstance(f, ast.FunctionDef)]
        for f in self.functions:
            values = [r.value for r in ast.walk(f) if isinstance(r, ast.Return) and r.value is not None]
            truth = [isinstance(v, (ast.Compare, ast.BoolOp)) or isinstance(v, ast.Constant) and type(v.value) is bool for v in values]
            if any(truth) and not all(truth):
                raise Unlike(f"{f.name}: sometimes a truth, sometimes a number")
            self.kinds[f.name] = "" if not values else "Bool" if all(truth) else "Int"

    # --- Expressions

    def name_of(self, attribute):
        value = getattr(self.world, attribute)
        if isinstance(value, model.Row):
            self.rows[attribute] = 1
            return "m" + cap(attribute)
        if attribute in model.NUMBERS:
            return str(model.NUMBERS[attribute])
        if type(value) is not int:
            raise Unlike(attribute)
        self.numbers[attribute] = 1
        return "s" + cap(attribute)

    def temp(self, kind="Int"):
        self.temps += 1
        name = f"{'b' if kind == 'Bool' else 't'}{self.temps}"
        self.locals[name] = kind
        return name

    def put(self, text):
        self.out.append("    " * self.depth + text)

    def side(self, node):
        """An operand that may not need any line before it."""
        n = len(self.out)
        text = self.say(node)
        if len(self.out) != n:
            raise Unlike(f"line {node.lineno}: needs a line of its own: {ast.unparse(node)}")
        return text

    def has_call(self, node):
        return any(isinstance(n, ast.Call) and not (n.func.attr == "down" if isinstance(n.func, ast.Attribute) else n.func.id == "abs") for n in ast.walk(node))

    def say(self, node):
        if isinstance(node, ast.Constant):
            return str(node.value)
        if isinstance(node, ast.Name):
            if node.id in self.args or node.id in self.locals:
                return "v" + cap(node.id)
            value = getattr(core, node.id)
            if type(value) is int:
                return str(value)
            self.tables[node.id] = value
            return table(node.id, value)
        if isinstance(node, ast.Attribute):
            return self.name_of(node.attr)
        if isinstance(node, ast.Subscript):
            row, at = self.say(node.value), self.say(node.slice)
            if self.has_call(node.slice):
                t = self.temp()
                self.put(f"{t} = {at}")
                at = t
            return f"{row}[{at}]"
        if isinstance(node, ast.BinOp):
            op = {ast.Add: "+", ast.Sub: "-", ast.Mult: "*", ast.FloorDiv: "/", ast.Mod: "%"}[type(node.op)]
            left = self.say(node.left)
            right = self.say(node.right)
            return f"({left} {op} {right})"
        if isinstance(node, ast.UnaryOp):
            if isinstance(node.op, ast.USub):
                return f"-{node.operand.value}" if isinstance(node.operand, ast.Constant) else f"(0 - {self.say(node.operand)})"
            return f"!({self.say(node.operand)})"
        if isinstance(node, ast.Compare):
            if len(node.ops) != 1:
                raise Unlike(f"line {node.lineno}: two comparisons in one")
            op = {ast.Lt: "<", ast.LtE: "<=", ast.Gt: ">", ast.GtE: ">=", ast.Eq: "==", ast.NotEq: "!="}[type(node.ops[0])]
            left = self.say(node.left)
            return f"{left} {op} {self.say(node.comparators[0])}"
        if isinstance(node, ast.BoolOp):
            op = " && " if isinstance(node.op, ast.And) else " || "
            first = self.say(node.values[0])
            parts = [first] + [self.side(v) for v in node.values[1:]]
            return op.join(f"({p})" if isinstance(v, ast.BoolOp) else p for p, v in zip(parts, node.values))
        if isinstance(node, ast.IfExp):
            t = self.temp()
            self.put(f"If {self.say(node.test)}")
            self.depth += 1
            self.put(f"{t} = {self.say(node.body)}")
            self.depth -= 1
            self.put("Else")
            self.depth += 1
            self.put(f"{t} = {self.say(node.orelse)}")
            self.depth -= 1
            self.put("EndIf")
            return t
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name) and node.func.id == "abs":
                t = self.temp()
                self.put(f"{t} = {self.say(node.args[0])}")
                self.put(f"If {t} < 0")
                self.put(f"    {t} = 0 - {t}")
                self.put("EndIf")
                return t
            if node.func.attr == "down":
                return f"({self.say(node.args[0])} / {self.say(node.args[1])})"
            if node.func.attr == "find":
                return f"{self.say(node.func.value)}.Find({', '.join(self.say(a) for a in node.args)})"
            return f"{cap(node.func.attr)}({', '.join(self.say(a) for a in node.args)})"
        raise Unlike(f"line {node.lineno}: {ast.dump(node)[:80]}")

    # --- Statements

    def block(self, body):
        self.depth += 1
        for node in body:
            self.state(node)
        self.depth -= 1

    def spot(self, target):
        """The place that is written. What stands between its brackets is worked out before, or the compiler may mix it up."""
        if isinstance(target, ast.Subscript) and not isinstance(target.slice, (ast.Name, ast.Constant)):
            t = self.temp()
            self.put(f"{t} = {self.say(target.slice)}")
            return f"{self.say(target.value)}[{t}]"
        return self.say(target)

    def bookish(self, target):
        return isinstance(target, ast.Subscript) and isinstance(target.value, ast.Attribute) and target.value.attr in BOOKS

    def state(self, node):
        if isinstance(node, ast.Expr):
            if isinstance(node.value, ast.Constant):
                return
            self.put(self.say(node.value))
        elif isinstance(node, ast.Assign):
            target = node.targets[0]
            if self.bookish(target):
                return
            if isinstance(target, ast.Subscript) and self.has_call(target):
                raise Unlike(f"line {node.lineno}: a call inside the place that is written")
            value = self.say(node.value)
            self.put(f"{self.spot(target)} = {value}")
        elif isinstance(node, ast.AugAssign):
            if self.bookish(node.target):
                if self.has_call(node.value):
                    raise Unlike(f"line {node.lineno}: a call in a line that is left out")
                return
            if self.has_call(node.value) and not isinstance(node.target, ast.Name):
                raise Unlike(f"line {node.lineno}: a call beside a place that is read before it: {ast.unparse(node)}")
            op = {ast.Add: "+", ast.Sub: "-", ast.Mult: "*", ast.FloorDiv: "/"}[type(node.op)]
            target = self.spot(node.target)
            if self.has_call(node.value) and isinstance(node.target, ast.Name):
                t = self.temp()
                self.put(f"{t} = {self.say(node.value)}")
                self.put(f"{target} = {target} {op} {t}")
            else:
                value = self.say(node.value)
                self.put(f"{target} = {target} {op} {value}")
        elif isinstance(node, ast.Return):
            self.put("Return" + (f" {self.say(node.value)}" if node.value is not None else ""))
        elif isinstance(node, ast.If):
            self.put(f"If {self.say(node.test)}")
            self.block(node.body)
            rest = node.orelse
            while len(rest) == 1 and isinstance(rest[0], ast.If):
                n = len(self.out)
                test = self.say(rest[0].test)
                if len(self.out) != n:  # The test needs a line of its own, so it cannot stand behind ElseIf
                    del self.out[n:]
                    break
                self.put(f"ElseIf {test}")
                self.block(rest[0].body)
                rest = rest[0].orelse
            if rest:
                self.put("Else")
                self.block(rest)
            self.put("EndIf")
        elif isinstance(node, ast.While):
            self.put(f"While {self.side(node.test)}")
            self.block(node.body)
            self.put("EndWhile")
        elif not isinstance(node, ast.Pass):
            raise Unlike(f"line {node.lineno}: {type(node).__name__}")

    def function(self, f):
        self.args = {a.arg: "Int[]" if a.annotation is not None else "Int" for a in f.args.args[1:]}
        self.locals = {}
        for n in ast.walk(f):
            if isinstance(n, (ast.Assign, ast.AugAssign)):
                for target in n.targets if isinstance(n, ast.Assign) else [n.target]:
                    if isinstance(target, ast.Name) and target.id not in self.args:
                        self.locals[target.id] = "Int"
        mine = list(self.locals)
        self.temps, self.depth, self.out = 0, 0, []
        self.block(f.body)
        head = [f"{self.kinds[f.name] + ' ' if self.kinds[f.name] else ''}Function {cap(f.name)}({', '.join(f'{kind} v{cap(name)}' for name, kind in self.args.items())})"]
        doc = ast.get_docstring(f)
        if doc:
            head.append("    ; " + " ".join(doc.split()))
        head += [f"    Int v{cap(name)}" for name in mine] + [f"    {kind} {name}" for name, kind in self.locals.items() if name not in mine]
        return head + self.out + ["EndFunction", ""]

    def text(self):
        body = []
        for f in self.functions:
            if f.name != "down":
                body += self.function(f)
        head = ["Scriptname SIFabric extends Quest", "{The rules of the fabric. Written by build_script.py from core.py: do not edit this file, edit that one.}", ""]
        head += [f"Int Property s{cap(n)} Auto" for n in self.numbers] + [f"Int[] Property m{cap(n)} Auto" for n in self.rows] + [f"Int[] Property {table(n, v)} Auto" for n, v in self.tables.items()]
        head += [f"Int[] Property {n} Auto" for n in OLDER if n not in {table(*row) for row in self.tables.items()}] + [""]
        return "\n".join(head + body)


def main():
    script = Script()
    text = script.text()
    print(f"SIFabric.psc: {text.count(chr(10))} lines, {len(script.functions)} functions, {len(script.rows)} rows, {len(script.numbers)} numbers, {len(script.tables)} tables")
    if "ship" in sys.argv:
        SHIPPED.write_text(text, encoding="ascii", newline="\n")
        return script
    BUILD.mkdir(parents=True, exist_ok=True)
    (BUILD / "SIFabric.psc").write_text(text, encoding="ascii", newline="\n")
    sys.path.insert(0, str(HERE.parent))
    from integration.compile import build_scripts  # noqa: E402
    build_scripts(["SIFabric"], BUILD / "scripts", sources=BUILD)
    print("compiled")
    return script


if __name__ == "__main__":
    main()
