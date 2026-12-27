"""A customer without a keyboard, for live sessions only.

While nobody sits at the PC no key reaches the game, so nobody can buy anything. window() makes a test copy of the
barter window that does one errand by itself: the window of the installed game with one more script at the end of its
first frame. The stock code still shows the goods, works out the price and tells the program what was bought. The
script only calls what a key press calls. It has bought and sold at four merchants of the running game.

    files["Interface/bartermenu.swf"] = window(names=("Iron Sword", "Hallbera's Pickaxe"))

The file is made anew for each session, because it holds the game's own window. Never put it into the repository or
into the package. stock() and with_script() do the same for every other window of the game.

A thing called ERRAND in the player's bag tells what to do, by the number of its pieces: 1 buys one piece of the first
name, 2 sells one, 3 only looks at it, 4 to 6 do the same with the second name, and so on. Without it the customer looks
at the first name. The merchant has to trade in such things, or his window does not show them. Seconds after the window
has opened: 2 the goods appear, 2.6 the highlight starts to walk down to the thing, 8.5 the deal, 11.5 the window
closes. If the thing is not there, the highlight ends on the last row and nothing is bought.

Between the first look and the deal the shelf can change, and the highlight stands on a number and not on a thing. So
customer() looks at the row once more until the deal, and everybody who asks for a window() gets this one.
"""

import struct
import zlib

from integration.build_counter import installed_game
from integration.esp import numbers
from records import archived


NAMES, ERRAND = ("Steel Sword", "Iron Sword", "Iron Ingot"), "Errand"
SHOW, WALK, DEAL, LEAVE = 2000, 2600, 8500, 11500  # Milliseconds
MANY = 5  # From one more on, a key press only opens the question how many
SHOW_FRAME, SCRIPT = 1, 12  # Sorts of parts in a Flash movie


# A small assembler for the actions of Flash 8, as the game's own menus have them

def _action(code, data=b""):
    return bytes([code]) + (numbers("H", len(data)) + data if code >= 0x80 else b"")


def _push(value):
    if isinstance(value, bool):
        data = b"\5" + bytes([value])
    elif isinstance(value, int):
        data = b"\7" + numbers("i", value)
    else:
        data = b"\0" + value.encode("ascii") + b"\0"
    return _action(0x96, data)


OPERATORS = {"+": 0x47, "-": 0x0B, "<": 0x48, "==": 0x49, ">": 0x67}


def _value(what):
    """The actions that leave one value on the stack. Tuples are expressions, and everything else stands for itself.

    ("name", x) is the variable x, ("time",) the milliseconds since the start, ("not", a), ("get", a, x) is a.x,
    ("call", a, x, ...) is a.x(...), ("object", x, a) is {x: a}, ("function", rows) is a function without arguments,
    and (operator, a, b) one of OPERATORS.
    """
    if not isinstance(what, tuple):
        return _push(what)
    kind, *rest = what
    if kind == "name":
        return _push(rest[0]) + _action(0x1C)
    if kind == "time":
        return _action(0x34)
    if kind == "not":
        return _value(rest[0]) + _action(0x12)
    if kind == "get":
        return _value(rest[0]) + _value(rest[1]) + _action(0x4E)
    if kind == "call":
        thing, name, *given = rest
        return (b"".join(map(_value, reversed(given))) + _push(len(given)) + _value(thing) + _push(name)
                + _action(0x52))
    if kind == "object":
        return _push(rest[0]) + _value(rest[1]) + _push(1) + _action(0x43)
    if kind == "function":
        body = _rows(rest[0])
        return _action(0x9B, b"\0" + numbers("HH", 0, len(body))) + body
    return _value(rest[0]) + _value(rest[1]) + _action(OPERATORS[kind])


def _rows(rows):
    """The actions of several lines: ("set", x, a) is x = a, ("put", a, x, b) is a.x = b, ("do", a) works a out for what
    it does, ("if", a, rows, other rows) and ("while", a, rows)."""
    made = b""
    for kind, *rest in rows:
        if kind == "set":
            made += _push(rest[0]) + _value(rest[1]) + _action(0x1D)
        elif kind == "put":
            made += _value(rest[0]) + _push(rest[1]) + _value(rest[2]) + _action(0x4F)
        elif kind == "do":
            made += _value(rest[0]) + _action(0x17)
        elif kind == "if":
            yes, no = (_rows(part) for part in (*rest[1:], ())[:2])
            yes += _action(0x99, numbers("h", len(no))) if no else b""
            made += _value(rest[0]) + _action(0x12) + _action(0x9D, numbers("h", len(yes))) + yes + no
        elif kind == "while":
            test, body = _value(rest[0]) + _action(0x12), _rows(rest[1])
            leave = _action(0x9D, numbers("h", len(body) + 5))  # Over the body and the jump back behind it
            made += test + leave + body + _action(0x99, numbers("h", -len(test + leave + body) - 5))
        else:
            raise ValueError(f"there is no line {kind}")
    return made


def script(names=NAMES):
    """The added script. Its variables begin with robot, because it shares them with the window's own code."""
    def name(what):
        return "name", what

    def ask(thing, what):
        return "call", thing, "__get__" + what

    def do(*call):
        return "do", ("call", *call)

    def count(what):
        return "set", what, ("+", name(what), 1)

    def step(number, after, rows, *otherwise):
        return "if", ("==", name("robotStep"), number), [("if", (">", name("robotNow"), after), rows)], *otherwise

    menu = name("Menu_mc")
    lists = "get", menu, "InventoryLists_mc"
    shelf, kinds = ask(lists, "ItemsList"), ask(lists, "CategoriesList")
    rows, here = ask(shelf, "entryList"), ask(shelf, "selectedEntry")
    row = "get", rows, name("robotCount")
    begin = [
        ("set", "robotErrand", 0), ("set", "robotCount", 0),
        ("while", ("<", name("robotCount"), ("get", rows, "length")), [
            ("if", ("==", ("get", row, "text"), ERRAND), [("set", "robotErrand", ("get", row, "count"))]),
            count("robotCount")]),
        ("if", ("<", name("robotErrand"), 1), [("set", "robotErrand", 3)]),
        ("set", "robotName", names[0]),
        *[("if", (">", name("robotErrand"), 3), [
            ("set", "robotErrand", ("-", name("robotErrand"), 3)), ("set", "robotName", other)])
          for other in names[1:]],
        # The player's own goods come behind the line in the list of kinds
        ("if", ("==", name("robotErrand"), 2), [
            ("while", ("<", ask(kinds, "selectedIndex"), ask(kinds, "dividerIndex")), [
                do(kinds, "moveSelectionDown")])]),
        do(lists, "ShowItemsList"), ("set", "robotAt", -1), ("set", "robotStep", 1)]
    # A row with every second picture of the screen, as if somebody held the key down. Ends when nothing moves any more
    walk = [count("robotTurn"), ("if", (">", name("robotTurn"), 1), [
        ("set", "robotTurn", 0),
        ("if", ("==", ("get", here, "text"), name("robotName")), [("set", "robotStep", 2)], [
            ("if", ("==", ask(shelf, "selectedIndex"), name("robotAt")), [("set", "robotStep", 3)], [
                ("set", "robotAt", ask(shelf, "selectedIndex")), do(shelf, "moveSelectionDown")])])])]
    # The answer to the question how many calls the same function as a single piece
    deal = [("if", ("<", name("robotErrand"), 3), [
        ("if", (">", ("get", here, "count"), MANY), [do(menu, "onQuantityMenuSelect", ("object", "amount", 1))], [
            do(shelf, "onItemPress")])]), ("set", "robotStep", 3)]
    leave = [("set", "robotStep", 4), do(menu, "onExitButtonPress")]
    look = [("set", "robotNow", ("-", ("time",), name("robotStart"))),
            step(0, SHOW, begin, [step(1, WALK, walk, [step(2, DEAL, deal, [step(3, LEAVE, leave)])])])]
    return _rows([("set", "robotStep", 0), ("set", "robotTurn", 0), ("set", "robotStart", ("time",)),
                  ("put", name("this"), "onEnterFrame", ("function", look))]) + b"\0"


def customer(names=NAMES):
    """The script of a customer who looks at the row once more before the deal.

    script() finds the row some three seconds after the window has opened and presses the key at 8.5. On 27 December 2026 the
    smith's shelf was laid once more in between, one row above went, and he bought an Iron Shield of Resist Shock for the
    ingot. So as soon as the row shows something else, this one goes up to the first row and looks again."""
    def name(what):
        return "name", what

    shelf = "call", ("get", name("Menu_mc"), "InventoryLists_mc"), "__get__ItemsList"
    at, here = ("call", shelf, "__get__selectedIndex"), ("call", shelf, "__get__selectedEntry")
    other = "not", ("==", ("get", here, "text"), name("robotName"))
    begin = ("set", "robotAt", -2)  # No row has this number, so the first step always counts as one
    look = [
        ("if", ("==", name("robotStep"), 2), [("if", other, [begin, ("set", "robotStep", 5)])]),
        ("if", ("==", name("robotStep"), 5), [
            ("if", ("==", at, name("robotAt")), [begin, ("set", "robotStep", 1)], [
                ("set", "robotAt", at), ("do", ("call", shelf, "moveSelectionUp"))])]),
        ("do", ("call", name("this"), "robotLook"))]
    return script(names)[:-1] + _rows([
        ("put", name("this"), "robotLook", ("get", name("this"), "onEnterFrame")),
        ("put", name("this"), "onEnterFrame", ("function", look))]) + b"\0"


# The file

def stock(name="bartermenu"):
    """A window of the installed game, unpacked."""
    path = installed_game() / "Data" / "Skyrim - Interface.bsa"
    number = archived(path).index(rf"interface\{name}.swf")
    with path.open("rb") as stream:
        flags, folders = struct.unpack("<12x2I16x", stream.read(36))
        counts = [struct.unpack("<8xI12x", stream.read(24))[0] for _ in range(folders)]
        rows = []
        for count in counts:
            stream.seek(stream.read(1)[0], 1)  # The name of the folder
            rows += [struct.unpack("<8xII", stream.read(16)) for _ in range(count)]
        size, place = rows[number]
        if flags & 0x104 or size >> 30:
            raise ValueError(f"{path.name} is packed in another way than the one of version 1.7.104")
        stream.seek(place)
        movie = stream.read(size)
    if movie[:3] == b"CWS":
        movie = b"FWS" + movie[3:8] + zlib.decompress(movie[8:])
    return movie


def _parts(movie):
    """The place and the sort of every part of a movie."""
    at = 8 + (5 + 4 * (movie[8] >> 3) + 7) // 8 + 4
    while at < len(movie):
        head, = struct.unpack_from("<H", movie, at)
        size, start = head & 63, at + 2
        if size == 63:
            size, start = struct.unpack_from("<I", movie, start)[0], start + 4
        yield at, head >> 6
        at = start + size


def with_script(movie, code):
    """A stock window with one more script at the end of its first frame. By then its own has set everything up."""
    if movie[:3] != b"FWS" or struct.unpack_from("<I", movie, 4)[0] != len(movie):
        raise ValueError("this is no unpacked Flash movie")
    parts = list(_parts(movie))
    end = next(at for at, sort in parts if sort == SHOW_FRAME)
    if [sort for at, sort in parts if at < end].count(SCRIPT) != 1:
        raise ValueError("the first frame has other scripts than the windows of version 1.7.104")
    added = numbers("HI", SCRIPT << 6 | 63, len(code)) + code
    return movie[:4] + numbers("I", len(movie) + len(added)) + movie[8:end] + added + movie[end:]


def window(movie=None, names=NAMES):
    """The stock barter window with the customer in it."""
    return with_script(movie or stock(), customer(names))
