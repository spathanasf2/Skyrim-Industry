"""Watches every division, remainder, product and sum of the rules while worlds live. Papyrus rounds towards nought where Python rounds down, and its
whole numbers end at 2,147,483,647, so nothing below nought may be divided (except in down()) and nothing may grow beyond that. A place below nought in a row is
the last one in Python and an error in the game, so it is refused here.
   python -B dialect.py [worlds] [years] [first] [coins of a rich visitor]"""
import ast, collections, sys, types
import land
LIMIT = 2 ** 31 - 1
top, wrong = collections.defaultdict(int), collections.Counter()

def watch(a, b, op, line):
    if op in "/%":
        if a < 0 or b <= 0: wrong[line, op] += 1
        return a // b if op == "/" else a % b
    x = a * b if op == "*" else a + b if op == "+" else a - b
    if type(x) is int and abs(x) > top[line]: top[line] = abs(x)
    return x

def place(row, at):
    if at < 0: raise IndexError(f"place {at} of a row")
    return row[at]

class Watch(ast.NodeTransformer):
    ops = {ast.FloorDiv: "/", ast.Mod: "%", ast.Mult: "*", ast.Add: "+", ast.Sub: "-"}
    def visit_FunctionDef(self, node): return node if node.name == "down" else self.generic_visit(node)
    def visit_Subscript(self, node):
        self.generic_visit(node)
        if not isinstance(node.ctx, ast.Load): return node
        return ast.copy_location(ast.Call(ast.Name("place_", ast.Load()), [node.value, node.slice], []), node)
    def visit_BinOp(self, node):
        self.generic_visit(node)
        return ast.copy_location(ast.Call(ast.Name("watch_", ast.Load()), [node.left, node.right, ast.Constant(self.ops[type(node.op)]), ast.Constant(node.lineno)], []), node)

def load():
    text = open("core.py", encoding="utf-8").read()
    core = types.ModuleType("core"); core.__file__ = __file__.replace("dialect.py", "core.py"); core.watch_ = watch; core.place_ = place
    exec(compile(ast.fix_missing_locations(Watch().visit(ast.parse(text))), "core.py", "exec"), core.__dict__)
    sys.modules["core"] = core
    import model
    return model, text.splitlines()

if __name__ == "__main__":
    worlds, years, first, rich = (int(sys.argv[i]) if len(sys.argv) > i else d for i, d in ((1, 2), (2, 2), (3, 0), (4, 0)))
    model, lines = load()
    for seed in range(first, first + worlds):
        w = model.World(seed, past=0)
        for d in range(365 * years):
            w.day()
            if rich and d % 60 == 50:
                for t in model.NAMES[:5]: w.do("deposit", town=t, coin=rich); w.do("give", town=t, coin=rich // 10); w.do("found", town=t, kind=model.TRADES[d // 60 % 8], coin=rich // 20); w.do("sell", town=t, good=model.WARES[d // 60 % 8], count=20)
    print(f"{worlds} worlds of {years} years{f' with a visitor who brings {rich} coins to five towns every two months' if rich else ''}: largest number {max(top.values()):,} ({100 * max(top.values()) // LIMIT}% of what fits), divided below nought: {sum(wrong.values())}")
    for (line, op), n in wrong.most_common(12): print(f"   {n:>8} times  line {line} {op}: {lines[line - 1].strip()[:170]}")
    for k in sorted(top, key=top.get, reverse=True)[:5]: print(f"   {top[k]:>16,}  line {k}: {lines[k - 1].strip()[:150]}")
