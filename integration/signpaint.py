"""Paint the signs of the bank: a weathered board with a name and three coins, as pictures for the game.

Everything on them is drawn here, so they hold nothing of the game. They only follow the layout of a stock mesh,
Clutter\\Signage\\Whiterun\\SignWRBanneredMare01.nif. Its front, part SignBanneredMare:8, shows the board in the left 85
percent of the picture, the iron ring in the upper right corner and the edges of the frame in the strip below the ring.
Its back, part SignBanneredMare:2, is a plain board of its own. Seen from behind it shows the picture mirrored and
repeats it at both sides, so back() draws a mirrored picture whose outer parts are bare wood.

    python -B -m integration.signpaint <folder>    writes SignBank.dds, SignBankStairs.dds and SignBankBack.dds

Takes about two seconds for each. The same words always give the same bytes.
"""

from functools import cache
import math
import random
import struct
import sys


SIZE = 512
BOARD = (54, 84, 382, 430)  # The picture inside the frame: left, top, right, bottom
ARCH = (139, 292, 29)  # From, to, height of the bows above and below it


def _bow(cx, cy, rx, ry, start, end, steps=14):
    """Points on a part of an ellipse. The angles run clockwise from the top."""
    return [(cx + rx * math.sin(a), cy - ry * math.cos(a))
            for a in (start + (end - start) * i / steps for i in range(steps + 1))]


# Capitals in a box one unit high: the width of the letter, then each stroke as (thickness, points)
LETTERS = {
    "A": (0.74, [(0.075, [(0.06, 1), (0.36, 0)]), (0.15, [(0.36, 0), (0.67, 1)]),
                 (0.07, [(0.17, 0.64), (0.55, 0.64)]),
                 (0.05, [(-0.03, 1), (0.16, 1)]), (0.05, [(0.55, 1), (0.79, 1)]),
                 (0.06, [(0.22, 0.02), (0.38, 0.02)])]),
    "B": (0.62, [(0.15, [(0.12, 0), (0.12, 1)]), (0.115, _bow(0.14, 0.25, 0.36, 0.23, 0, math.pi)),
                 (0.13, _bow(0.14, 0.735, 0.43, 0.255, 0, math.pi)), (0.05, [(0, 0.005), (0.16, 0.005)]),
                 (0.05, [(0, 0.995), (0.16, 0.995)])]),
    "D": (0.70, [(0.15, [(0.12, 0), (0.12, 1)]), (0.13, _bow(0.14, 0.5, 0.48, 0.47, 0, math.pi)),
                 (0.05, [(0, 0.005), (0.16, 0.005)]), (0.05, [(0, 0.995), (0.16, 0.995)])]),
    "E": (0.56, [(0.15, [(0.12, 0), (0.12, 1)]), (0.07, [(0.02, 0.02), (0.53, 0.02)]),
                 (0.07, [(0.12, 0.49), (0.44, 0.49)]),
                 (0.07, [(0.02, 0.98), (0.56, 0.98)]), (0.05, [(0.53, 0.0), (0.53, 0.14)]),
                 (0.05, [(0.56, 0.86), (0.56, 1.0)])]),
    "G": (0.74, [(0.12, _bow(0.38, 0.5, 0.33, 0.46, 0.30 * math.pi, -1.22 * math.pi, 22)),
                 (0.14, [(0.62, 0.56), (0.62, 0.90)]),
                 (0.05, [(0.47, 0.55), (0.76, 0.55)]), (0.05, [(0.67, 0.02), (0.67, 0.26)])]),
    "H": (0.74, [(0.15, [(0.12, 0), (0.12, 1)]), (0.15, [(0.62, 0), (0.62, 1)]), (0.07, [(0.12, 0.49), (0.62, 0.49)]),
                 (0.05, [(0, 0), (0.24, 0)]), (0.05, [(0, 1), (0.24, 1)]), (0.05, [(0.5, 0), (0.74, 0)]),
                 (0.05, [(0.5, 1), (0.74, 1)])]),
    "I": (0.26, [(0.15, [(0.13, 0), (0.13, 1)]), (0.05, [(0.01, 0), (0.25, 0)]), (0.05, [(0.01, 1), (0.25, 1)])]),
    "K": (0.70, [(0.15, [(0.12, 0), (0.12, 1)]), (0.075, [(0.60, 0), (0.17, 0.56)]),
                 (0.15, [(0.30, 0.40), (0.64, 1)]),
                 (0.05, [(0, 0), (0.24, 0)]), (0.05, [(0, 1), (0.24, 1)]), (0.05, [(0.49, 0), (0.70, 0)]),
                 (0.05, [(0.53, 1), (0.75, 1)])]),
    "L": (0.56, [(0.15, [(0.12, 0), (0.12, 1)]), (0.07, [(0.02, 0.98), (0.55, 0.98)]), (0.05, [(0, 0), (0.25, 0)]),
                 (0.05, [(0.55, 0.83), (0.55, 1.0)])]),
    "N": (0.76, [(0.08, [(0.12, 0), (0.12, 1)]), (0.15, [(0.10, 0), (0.64, 1)]), (0.08, [(0.64, 0), (0.64, 1)]),
                 (0.05, [(0, 0), (0.16, 0)]), (0.05, [(0.01, 1), (0.23, 1)]), (0.05, [(0.53, 0), (0.75, 0)])]),
    "R": (0.68, [(0.15, [(0.12, 0), (0.12, 1)]), (0.115, _bow(0.14, 0.27, 0.38, 0.25, 0, math.pi)),
                 (0.15, [(0.30, 0.52), (0.61, 1)]),
                 (0.05, [(0, 0.005), (0.16, 0.005)]), (0.05, [(0, 1), (0.24, 1)]), (0.05, [(0.52, 1), (0.72, 1)])]),
    "P": (0.60, [(0.15, [(0.12, 0), (0.12, 1)]), (0.115, _bow(0.14, 0.28, 0.38, 0.26, 0, math.pi)),
                 (0.05, [(0, 0.005), (0.16, 0.005)]), (0.05, [(0, 1), (0.24, 1)])]),
    "S": (0.54, [(0.11, [(0.48, 0.20), (0.42, 0.07), (0.27, 0.02), (0.12, 0.07), (0.05, 0.20), (0.09, 0.34),
                         (0.24, 0.45), (0.40, 0.55),
                         (0.49, 0.68), (0.47, 0.85), (0.34, 0.96), (0.19, 0.97), (0.07, 0.90), (0.03, 0.77)])]),
    "T": (0.66, [(0.15, [(0.33, 0), (0.33, 1)]), (0.07, [(0.02, 0.02), (0.64, 0.02)]),
                 (0.05, [(0.02, 0), (0.02, 0.16)]),
                 (0.05, [(0.64, 0), (0.64, 0.16)]), (0.05, [(0.21, 1), (0.45, 1)])]),
    "U": (0.72, [(0.15, [(0.12, 0), (0.12, 0.66)]),
                 (0.12, _bow(0.36, 0.66, 0.24, 0.32, math.pi / 2, 3 * math.pi / 2)[::-1]),
                 (0.08, [(0.60, 0), (0.60, 0.66)]),
                 (0.05, [(0, 0), (0.24, 0)]), (0.05, [(0.49, 0), (0.71, 0)])]),
    "W": (1.02, [(0.14, [(0.06, 0), (0.30, 1)]), (0.075, [(0.30, 1), (0.51, 0.1)]), (0.14, [(0.51, 0.1), (0.75, 1)]),
                 (0.075, [(0.75, 1), (0.96, 0)]),
                 (0.05, [(-0.04, 0), (0.17, 0)]), (0.05, [(0.85, 0), (1.06, 0)])]),
    " ": (0.35, [])}


class Canvas:
    """A square picture. window tells which part of the drawing it shows, as (x, y, dx, dy): the point under the upper
    left pixel, and the step from one pixel to the next."""

    def __init__(self, seed=7, window=(0.0, 0.0, 1.0, 1.0)):
        self.random, self.window = random.Random(seed), window
        self.pixels = [(0.0, 0.0, 0.0)] * (SIZE * SIZE)

    def streaks(self, along, across):
        """A function of a pixel: soft noise from 0 to 1 in streaks, along pixels long and across pixels wide."""
        wide, high = int(SIZE / across) + 3, int(SIZE / along) + 3
        knots = [[self.random.random() for _ in range(wide)] for _ in range(high)]

        def value(x, y):
            u, v = x / across, y / along
            i, j = int(u), int(v)
            u, v = u - i, v - j
            u, v = u * u * (3 - 2 * u), v * v * (3 - 2 * v)
            a, b = knots[j], knots[j + 1]
            return (a[i] * (1 - u) + a[i + 1] * u) * (1 - v) + (b[i] * (1 - u) + b[i + 1] * u) * v
        return value

    def each(self, box, change):
        """change(x, y, colour) gives the new colour of every pixel in a box."""
        left, top, right, bottom = (max(0, int(v)) for v in box)
        for y in range(top, min(SIZE, bottom)):
            row = y * SIZE
            for x in range(left, min(SIZE, right)):
                self.pixels[row + x] = change(x, y, self.pixels[row + x])

    def paint(self, box, distance, colour, worn=None):
        """Cover the inside of a shape. distance gives how far outside a point is. worn thins the paint."""
        ox, oy, dx, dy = self.window
        size = math.sqrt(abs(dx * dy))

        def change(x, y, old):
            a = 0.5 - distance(ox + (x + 0.5) * dx, oy + (y + 0.5) * dy) / size
            if a <= 0:
                return old
            a = min(1.0, a)
            if worn:
                a *= worn(x, y)
            return tuple(o + (c - o) * a for o, c in zip(old, colour))
        xs, ys = sorted(((box[0] - ox) / dx, (box[2] - ox) / dx)), sorted(((box[1] - oy) / dy, (box[3] - oy) / dy))
        self.each((xs[0] - 2, ys[0] - 2, xs[1] + 3, ys[1] + 3), change)

    def stroke(self, points, width, colour, worn=None):
        """A line through some points, with round ends."""
        pairs, half = list(zip(points, points[1:])), width / 2

        def distance(x, y):
            best = 1e9
            for (ax, ay), (bx, by) in pairs:
                dx, dy = bx - ax, by - ay
                t = max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy)))
                best = min(best, (x - ax - t * dx) ** 2 + (y - ay - t * dy) ** 2)
            return math.sqrt(best) - half
        xs, ys = [p[0] for p in points], [p[1] for p in points]
        self.paint((min(xs) - half, min(ys) - half, max(xs) + half, max(ys) + half), distance, colour, worn)

    def disc(self, x0, y0, radius, colour, worn=None, hole=0.0):
        """A round spot, or a ring if there is a hole."""
        self.paint((x0 - radius, y0 - radius, x0 + radius, y0 + radius),
                   lambda x, y: max(math.hypot(x - x0, y - y0) - radius, hole - math.hypot(x - x0, y - y0)),
                   colour, worn)

    def word(self, text, middle, top, height, colour, worn=None, gap=0.10, grow=0.0, narrow=1.0):
        """grow widens every stroke by so many pixels, for an outline. narrow squeezes the letters."""
        wide = height * narrow
        x = middle - (sum(LETTERS[c][0] for c in text) + gap * (len(text) - 1)) * wide / 2
        for c in text:
            for thick, points in LETTERS[c][1]:
                self.stroke([(x + px * wide, top + py * height) for px, py in points],
                            thick * wide + grow, colour, worn)
            x += (LETTERS[c][0] + gap) * wide


def beyond(x, y):
    """About how far a point lies outside the board. Less than zero on it."""
    left, top, right, bottom = BOARD
    a, b, rise = ARCH
    if a < x < b:
        bow = rise * min(1.0, 1.15 * math.sin(math.pi * (x - a) / (b - a)))
        top, bottom = top - bow, bottom + bow
    return max(left - x, x - right, top - y, y - bottom)


RED, BLACK, GOLD, DARK = (112, 30, 20), (24, 17, 12), (222, 172, 58), (128, 88, 26)
MIDDLE = (BOARD[0] + BOARD[2]) / 2


def emblem(c, words, small, worn):
    """The lettering and the three coins, in the pixels of the front."""
    if small:
        c.word(small, MIDDLE, 84, 31 if len(small) < 10 else 27, BLACK, worn, gap=0.14,
               narrow=1.0 if len(small) < 10 else 0.86)
    c.word(words, MIDDLE, 146, 116, BLACK, worn, gap=0.11, grow=7, narrow=0.83)
    c.word(words, MIDDLE, 146, 116, RED, worn, gap=0.11, narrow=0.83)
    for x, y in ((MIDDLE - 58, 352), (MIDDLE + 58, 352), (MIDDLE, 366)):  # The middle one in front
        c.disc(x, y, 55, BLACK, worn)
        c.disc(x, y, 50, GOLD, worn)
        c.disc(x, y, 41, DARK, worn, hole=37)
        for turn in range(4):  # A diamond around a dot
            a, b = math.pi / 2 * turn, math.pi / 2 * (turn + 1)
            c.stroke([(x + 24 * math.sin(a), y - 24 * math.cos(a)), (x + 24 * math.sin(b), y - 24 * math.cos(b))],
                     5, DARK, worn)
        c.disc(x, y, 7, DARK, worn)


def front(words="BANK", small="GILDERGATE"):
    """The board in its frame, with small words above the large one. Returns the colours of all pixels, row by row."""
    c = Canvas()
    long, fine, wide, blot = c.streaks(150, 5), c.streaks(45, 1.8), c.streaks(90, 40), c.streaks(26, 26)
    cross, crossfine, chips = c.streaks(5, 140), c.streaks(1.8, 40), c.streaks(9, 4)

    def frame(x, y, _):
        level = x < 50 or x > 386
        g = (0.55 * long(x, y) + 0.45 * fine(x, y) if level or x > 436
             else 0.55 * cross(x, y) + 0.45 * crossfine(x, y))
        g = 0.62 + 0.55 * g + 0.22 * (blot(x, y) - 0.5)
        return 74 * g, 60 * g, 50 * g
    c.each((0, 0, SIZE, SIZE), frame)

    def wood(x, y, old):
        d = beyond(x + 0.5, y + 0.5)
        if d > 0.5:
            return old
        g = 0.70 + 0.34 * long(x, y) + 0.24 * fine(x, y) + 0.20 * (wide(x, y) - 0.5) + 0.12 * (blot(x, y) - 0.5)
        if fine(x, y) < 0.12:  # Cracks
            g *= 0.74
        if (x - BOARD[0]) % 82 < 2:  # Four planks
            g *= 0.45
        g *= 1 - 0.45 * max(0.0, 1 + d / 16) ** 2  # Dirt and shadow along the frame
        a = min(1.0, 0.5 - d)
        return tuple(o + (n * g - o) * a for o, n in zip(old, (170, 152, 124)))
    c.each((BOARD[0] - 2, BOARD[1] - ARCH[2] - 2, BOARD[2] + 2, BOARD[3] + ARCH[2] + 2), wood)

    emblem(c, words, small, lambda x, y: min(1.0, max(0.25, 0.62 + 1.1 * (chips(x, y) - 0.15) + 0.25 * long(x, y))))
    for x, y in ((38, 70), (396, 66), (38, 446), (396, 446)):  # Nails
        c.disc(x, y, 8, (38, 34, 32))
        c.disc(x - 1.5, y - 1.5, 4.5, (92, 86, 80))
    c.each((438, 0, SIZE, 74), lambda x, y, old: tuple(v * 0.55 for v in old))  # The iron ring in its shadow
    c.disc(475.5, 36, 34, (40, 37, 35))
    c.disc(475.5, 36, 29, (96, 92, 88), hole=23)
    c.disc(475.5, 36, 19, (70, 58, 50))
    return c.pixels


def back(words="BANK", size=0.62):
    """The plain board behind. One picture covers 45.7 of its 58.3 units, so only the middle 33 show nothing twice."""
    across, down = 1 / 0.0219 * 5.62 / SIZE / size, 1 / 0.0114 * 5.85 / SIZE / size  # Drawing pixels per pixel
    c = Canvas(11, (MIDDLE + across * 0.4297 * SIZE, 257 - down * 0.499 * SIZE, -across, down))
    long, fine, blot, chips = c.streaks(150, 9), c.streaks(45, 3.2), c.streaks(26, 48), c.streaks(9, 7)

    def wood(x, y, _):
        g = 0.72 + 0.34 * long(x, y) + 0.24 * fine(x, y) + 0.12 * (blot(x, y) - 0.5)
        if fine(x, y) < 0.12:
            g *= 0.74
        if (x - 40) % 128 < 3:
            g *= 0.45
        return 170 * g, 152 * g, 124 * g
    c.each((0, 0, SIZE, SIZE), wood)
    emblem(c, words, "", lambda x, y: min(1.0, max(0.25, 0.62 + 1.1 * (chips(x, y) - 0.15) + 0.25 * long(x, y))))
    return c.pixels


def smaller(pixels, size):
    """The next picture for a greater distance: half as wide and high."""
    half = size // 2
    out = []
    for y in range(half):
        a, b = 2 * y * size, (2 * y + 1) * size
        for x in range(half):
            four = pixels[a + 2 * x], pixels[a + 2 * x + 1], pixels[b + 2 * x], pixels[b + 2 * x + 1]
            out.append(tuple(sum(p[i] for p in four) / 4 for i in range(3)))
    return out


def blocks(pixels, size):
    """BC1, the oldest compressed format of the game: two colours and sixteen two-bit steps for every 4 x 4 pixels."""
    def pack(p):
        return int(p[0] / 255 * 31 + 0.5) << 11 | int(p[1] / 255 * 63 + 0.5) << 5 | int(p[2] / 255 * 31 + 0.5)

    out = bytearray()
    for y in range(0, max(4, size), 4):
        for x in range(0, max(4, size), 4):
            four = [pixels[min(y + j, size - 1) * size + min(x + i, size - 1)] for j in range(4) for i in range(4)]
            four = [tuple(min(255.0, max(0.0, v)) for v in p) for p in four]
            light = [p[0] + 2 * p[1] + p[2] for p in four]
            low, high = four[light.index(min(light))], four[light.index(max(light))]
            a, b = pack(high), pack(low)
            if a == b:
                out += struct.pack("<HHI", a, b, 0)
                continue
            if a < b:
                a, b, high, low = b, a, low, high
            axis = [h - l for h, l in zip(high, low)]
            length = sum(v * v for v in axis) or 1.0
            code = 0
            for i, p in enumerate(four):
                t = sum((v - l) * d for v, l, d in zip(p, low, axis)) / length
                code |= (1 if t < 1 / 6 else 3 if t < 0.5 else 2 if t < 5 / 6 else 0) << (2 * i)
            out += struct.pack("<HHI", a, b, code)
    return bytes(out)


def dds(pixels):
    """The file: a head, then the picture and all smaller ones down to a single pixel."""
    levels, size = [blocks(pixels, SIZE)], SIZE
    while size > 1:
        pixels, size = smaller(pixels, size), size // 2
        levels.append(blocks(pixels, size))
    # The numbers in hexadecimal say what the head tells: height, width, format, size and smaller pictures
    head = struct.pack("<4s7I44x", b"DDS ", 124, 0xA1007, SIZE, SIZE, len(levels[0]), 0, len(levels))
    head += struct.pack("<2I4s5I", 32, 4, b"DXT1", 0, 0, 0, 0, 0) + struct.pack("<5I", 0x401008, 0, 0, 0, 0)
    return head + b"".join(levels)


@cache
def pictures():
    """{file name below Data\\Textures\\SkyrimIndustry: its bytes}, painted once for each run of Python."""
    return {"SignBank.dds": dds(front()), "SignBankStairs.dds": dds(front(small="UP THE STAIRS")),
            "SignBankBack.dds": dds(back())}


if __name__ == "__main__":
    for name, data in pictures().items():
        with open(f"{sys.argv[1]}/{name}", "wb") as file:
            file.write(data)
        print(name, len(data), "bytes")
