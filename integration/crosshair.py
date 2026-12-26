"""What does the crosshair hold? Read from a picture of the running game, because no script function tells it.

    python -B -m integration.crosshair picture.png ...     says it for some pictures of a session

Skyrim writes the verb and the name of whatever the crosshair can use under the middle of the screen. The verb is white,
or pure red if using the thing is a crime. So the colours of its row tell enough: "white" for a gate, "red" for a box
that belongs to somebody else, "nothing" without a prompt.
"""

from pathlib import Path
import struct
import sys
import zlib


SIZE = 1280, 720  # Of the window in every session
ROW, WIDTH = range(436, 464), range(498, 782)  # Where the verb stands, with the key before it
# So many pixels at least, and how bright the colours have to be. The locked gate has shown 257 and 276 white ones. Of
# 330 live pictures none had more than 27 red ones. The words for a theft have about 300, but nobody has seen them yet
WHITE, RED = (60, 200), (100, 190, 90)


def pixels(path):
    """The colours of a pixel, red first, as a function of its place. Reads what window.png() has written."""
    data, at, body, head = Path(path).read_bytes(), 8, b"", None
    while at < len(data):
        length, kind = struct.unpack_from(">I4s", data, at)
        if kind == b"IHDR":
            head = struct.unpack_from(">2I2B", data, at + 8)
        elif kind == b"IDAT":
            body += data[at + 8:at + 8 + length]
        at += 12 + length
    if head != (*SIZE, 8, 2):
        raise ValueError(f"{Path(path).name} is no picture of a session")
    rows, step = zlib.decompress(body), 1 + 3 * SIZE[0]
    return lambda x, y: rows[y * step + 1 + 3 * x:y * step + 4 + 3 * x]


def held(path):
    """"white", "red" or "nothing"."""
    colour = pixels(path)
    row = [tuple(colour(x, y)) for y in ROW for x in WIDTH]
    if sum(red >= RED[1] and max(green, blue) <= RED[2] for red, green, blue in row) >= RED[0]:
        return "red"
    return "white" if sum(min(pixel) >= WHITE[1] for pixel in row) >= WHITE[0] else "nothing"


if __name__ == "__main__":
    for name in sys.argv[1:]:
        print(held(name), name)
