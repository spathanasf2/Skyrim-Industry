"""What the crosshair holds, read from pictures that are painted here."""

from pathlib import Path
import tempfile
import unittest

from integration import crosshair, session_house
from integration.window import png


GREY = 90, 90, 90


def picture(*words):
    """A picture of a session, with stripes of a colour in the row of the verb. Each has a colour and a width."""
    width, height = crosshair.SIZE
    rows = [[GREY] * width for _ in range(height)]
    left = crosshair.WIDTH.start
    for colour, wide in words:
        for y in range(crosshair.ROW.start + 4, crosshair.ROW.start + 14):
            rows[y][left:left + wide] = [colour] * wide
        left += wide + 5
    return png(width, height, bytes(value for row in rows for pixel in row for value in pixel))


class CrosshairTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def held(self, *words):
        path = self.folder / "one.png"
        path.write_bytes(picture(*words))
        return crosshair.held(path)

    def test_the_colour_of_the_verb_tells_what_it_is(self):
        white, red = (255, 255, 255), (250, 10, 10)
        self.assertEqual(self.held(), "nothing")
        self.assertEqual(self.held((white, 5)), "nothing")  # Less than any word
        self.assertEqual(self.held((white, 25)), "white")
        self.assertEqual(self.held((red, 2)), "nothing")
        self.assertEqual(self.held((red, 30)), "red")
        self.assertEqual(self.held((white, 10), (red, 30)), "red")  # The key before the verb stays white
        self.assertEqual(self.held(((250, 200, 60), 30)), "nothing")  # A fire is not a word

    def test_a_picture_of_another_size_is_refused(self):
        path = self.folder / "small.png"
        path.write_bytes(png(2, 1, bytes(6)))
        with self.assertRaisesRegex(ValueError, "small.png is no picture of a session"):
            crosshair.held(path)

    def test_the_session_reads_its_own_pictures(self):
        for name, words in (("12-crosshair-on-the-gate.png", [((255, 255, 255), 25)]), ("13-the-office.png", []),
                            ("15-crosshair-on-the-strongbox.png", [((255, 0, 0), 30)])):
            (self.folder / name).write_bytes(picture(*words))
        self.assertEqual(list(session_house.sees(self.folder)), [
            "house,crosshair,crosshair on the gate,white", "house,crosshair,crosshair on the strongbox,red"])
        self.assertEqual(list(session_house.sees(self.folder / "none")), [])

    def test_what_a_thief_can_reach(self):
        def bars(**colours):
            held = {title: colours.get(name) for name, title in (
                ("gate", session_house.GATE), ("close", session_house.CLOSE), ("cage", session_house.CAGE),
                ("opened", session_house.OPENED))}
            return [held for _, held, _ in session_house.bars(held)]

        self.assertEqual(bars(gate="white", close="nothing", cage="white", opened="red"), [True] * 4)
        self.assertEqual(bars(gate="nothing", close="red", cage="nothing", opened="red"), [False, True, False, True])
        # If he does not even see the strongbox through the open gate, the other two say nothing
        self.assertEqual(bars(gate="white", close="nothing", cage="nothing", opened="nothing"), [True, None, None, None])
        self.assertEqual([held for _, held, _ in session_house.bars({})], [None])


if __name__ == "__main__":
    unittest.main()
