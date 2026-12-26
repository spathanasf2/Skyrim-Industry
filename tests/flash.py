"""As much of a Flash player as the scripts of integration/robot.py need, for the tests of every window that has one."""

import functools
import struct


class Movie:
    """Plays an added script. It knows the actions that robot.py writes, and no others. The things of the window are
    dictionaries, and time passes by hand."""

    TWO = {0x47: lambda a, b: a + b, 0x0B: lambda a, b: a - b, 0x48: lambda a, b: a < b, 0x49: lambda a, b: a == b,
           0x67: lambda a, b: a > b}

    def __init__(self, code, **names):
        self.names, self.now = {"this": {}, **names}, 0
        self.run(code)

    def play(self, seconds):
        """Thirty pictures a second."""
        for self.now in range(self.now + 33, self.now + int(1000 * seconds), 33):
            self.names["this"]["onEnterFrame"]()

    def ask(self, thing, name):
        return len(thing) if name == "length" else thing[name]

    def call(self, thing, name, given):
        return thing.find(*given) if (type(thing), name) == (str, "indexOf") else thing[name](*given)

    def run(self, code):
        at, stack = 0, []
        while code[at]:
            action, data, at = code[at], b"", at + 1
            if action >= 0x80:
                size, = struct.unpack_from("<H", code, at)
                data, at = code[at + 2:at + 2 + size], at + 2 + size
            if action == 0x96:  # A text, a truth or a number
                stack.append({0: lambda: data[1:-1].decode(), 5: lambda: bool(data[1]),
                              7: lambda: struct.unpack("<i", data[1:])[0]}[data[0]]())
            elif action == 0x17:  # Forget it
                stack.pop()
            elif action == 0x1C:  # A variable
                stack.append(self.names[stack.pop()])
            elif action == 0x1D:
                value, name = stack.pop(), stack.pop()
                self.names[name] = value
            elif action == 0x34:  # The time
                stack.append(self.now)
            elif action == 0x12:  # Not
                stack.append(not stack.pop())
            elif action == 0x4E:  # A part of a thing
                name, thing = stack.pop(), stack.pop()
                stack.append(self.ask(thing, name))
            elif action == 0x4F:
                value, name, thing = stack.pop(), stack.pop(), stack.pop()
                thing[name] = value
            elif action == 0x52:  # A call
                name, thing, count = stack.pop(), stack.pop(), stack.pop()
                stack.append(self.call(thing, name, [stack.pop() for _ in range(count)]))
            elif action == 0x43:  # A new thing with one part
                _, value, name = stack.pop(), stack.pop(), stack.pop()
                stack.append({name: value})
            elif action == 0x9B:  # A function
                size, = struct.unpack("<H", data[-2:])
                stack.append(functools.partial(self.run, code[at:at + size] + b"\0"))
                at += size
            elif action in (0x99, 0x9D):  # Go on elsewhere, always or if
                at += struct.unpack("<h", data)[0] if action == 0x99 or stack.pop() else 0
            else:
                second, first = stack.pop(), stack.pop()
                stack.append(self.TWO[action](first, second))
        if stack:
            raise ValueError(f"left behind: {stack}")
