"""The customer without a keyboard: the script that a test copy of the barter window gets."""

from struct import pack
import unittest

from integration import robot
from integration.build_counter import installed_game
from tests.flash import Movie
from tests.test_integration_esp import u32


LINE = 2  # The list of kinds: two of the merchant, a line that nobody can choose, and two of the player


def play(errand, names=robot.NAMES, wares=(), bag=(), script=robot.customer, changes=()):
    """The added script in a window with these goods, each as (name, count). Returns [(second, what followed)]. At each
    second in changes the window gets other goods, as (second, goods), and the highlight stays on its row."""
    told = []
    goods = []

    def lay(those):
        goods[:] = [dict(text=name, count=count, own=False) for name, count in those]
        goods.extend(dict(text=name, count=count, own=True) for name, count in (*bag, (robot.ERRAND, errand)) if count)

    lay(wares)
    state = dict(kind=0, row=-1)

    def tell(*what):
        told.append((movie.now / 1000, *what))

    def visible():
        return [row for row in goods if row["own"] == (state["kind"] > LINE)]

    def next_kind():
        state["kind"] += 2 if state["kind"] + 1 == LINE else 1

    def down():
        state["row"] = min(state["row"] + 1, len(visible()) - 1)

    def up():
        state["row"] = max(state["row"] - 1, 0)

    def here():
        return dict(enumerate(visible())).get(state["row"], dict(text=None))

    shelf = {"__get__entryList": lambda: goods, "__get__selectedIndex": lambda: state["row"],
             "__get__selectedEntry": here, "moveSelectionDown": down, "moveSelectionUp": up,
             "onItemPress": lambda: tell("pressed", here())}
    kinds = {"__get__selectedIndex": lambda: state["kind"], "__get__dividerIndex": lambda: LINE,
             "moveSelectionDown": next_kind}
    lists = {"__get__ItemsList": lambda: shelf, "__get__CategoriesList": lambda: kinds,
             "ShowItemsList": lambda: (state.update(row=0), tell("shown"))}
    movie = Movie(script(names) + b"\0", Menu_mc={
        "InventoryLists_mc": lists, "onExitButtonPress": lambda: tell("closed"),
        "onQuantityMenuSelect": lambda answer: tell(answer["amount"], here())})
    for second, others in changes:
        movie.play(second - movie.now / 1000)
        lay(others)
    movie.play(13 - movie.now / 1000)
    return told


class RobotTests(unittest.TestCase):
    """The customer without a keyboard. That the stock window understands him was seen in the running game."""

    WARES = ("Hide Boots", 2), ("Iron Ingot", 9), ("Iron Sword", 2), ("Steel Sword", 3), ("Wood", 1)
    BAG = ("Apple", 1), ("Iron Ingot", 5), ("Steel Sword", 1)

    def told(self, errand, *deal, **more):
        """He looks at the goods, makes this deal or none, and closes the window, each at its time."""
        told = play(errand, **{"wares": self.WARES, "bag": self.BAG, **more})
        plan = [(robot.SHOW, "shown"), *([(robot.DEAL, *deal)] if deal else []), (robot.LEAVE, "closed")]
        self.assertEqual([row[1:] for row in told], [row[1:] for row in plan], errand)
        for (second, *_), (planned, *_) in zip(told, plan):
            self.assertAlmostEqual(second, planned / 1000, delta=0.05)

    def test_the_errand_is_told_by_the_number_of_things_in_the_bag(self):
        self.told(1, "pressed", dict(text="Steel Sword", count=3, own=False))
        self.told(2, "pressed", dict(text="Steel Sword", count=1, own=True))
        self.told(4, "pressed", dict(text="Iron Sword", count=2, own=False))
        self.told(7, 1, dict(text="Iron Ingot", count=9, own=False))  # The window asks how many, and he answers
        self.told(8, "pressed", dict(text="Iron Ingot", count=5, own=True))
        for only_look in (0, 3, 6, 9, 12):
            self.told(only_look)

    def test_nothing_is_bought_in_place_of_what_is_not_there(self):
        self.told(1, wares=self.WARES[:3])

    def test_a_row_that_moves_before_the_deal_does_not_mislead_him(self):
        """The first customer kept the number of the row only. So he bought a shield for the ingot."""
        ingot, fewer = self.WARES[1], [row for row in self.WARES if row[0] != "Hide Boots"]
        self.told(7, "pressed", dict(text="Iron Sword", count=2, own=False), script=robot.script, changes=[(6, fewer)])
        for changes in ([(6, fewer)], [(4, [("Ale", 1), *self.WARES])], [(3, fewer), (5, self.WARES), (7, fewer)],
                        [(8, [("Ale", 1), *self.WARES])]):
            self.told(7, 1, dict(text=ingot[0], count=ingot[1], own=False), changes=changes)
        self.told(7, changes=[(6, [row for row in self.WARES if row != ingot])])  # Somebody else has bought it

    def test_other_names_can_be_given(self):
        self.told(4, "pressed", dict(text="Hallbera's Pickaxe", count=1, own=False),
                  names=("Iron Sword", "Hallbera's Pickaxe"), wares=(("Hallbera's Pickaxe", 1), ("Iron Sword", 10)))

    def movie(self, *parts):
        """An unpacked Flash file of 100 pixels with these parts as (sort, bytes)."""
        body = b"\x08\0" + b"\0\x1e\1\0" + b"".join(  # The size of the picture, then its speed and number
            pack("<HI", sort << 6 | 63, len(data)) + data for sort, data in parts)
        return b"FWS\x0f" + u32(8 + len(body)) + body

    def test_the_script_comes_behind_the_windows_own_at_the_end_of_the_first_frame(self):
        own, rest = (robot.SCRIPT, b"\x07\0"), [(robot.SHOW_FRAME, b""), (robot.SCRIPT, b"\x06\0"), (0, b"")]
        made = robot.window(self.movie((9, b"rgb"), own, *rest), ("Iron Sword",))
        self.assertEqual(made, self.movie((9, b"rgb"), own, (robot.SCRIPT, robot.customer(("Iron Sword",))), *rest))

    def test_a_window_that_we_do_not_know_is_refused(self):
        own, frame = (robot.SCRIPT, b"\x07\0"), (robot.SHOW_FRAME, b"")
        for parts in ([frame], [own, own, frame]):
            with self.assertRaisesRegex(ValueError, "other scripts"):
                robot.window(self.movie(*parts))
        with self.assertRaisesRegex(ValueError, "no unpacked"):
            robot.window(self.movie(own, frame) + b"more")

    def test_the_installed_windows_can_be_used(self):
        try:
            installed_game()
        except (OSError, ValueError):
            self.skipTest("needs the installed game")
        for name in ("bartermenu", "dialoguemenu", "messagebox"):  # Of the shops, and of the first errand
            movie = robot.stock(name)
            self.assertEqual(len(robot.with_script(movie, robot.script())), len(movie) + len(robot.script()) + 6)
        self.assertEqual(robot.window(), robot.with_script(robot.stock(), robot.customer()))


if __name__ == "__main__":
    unittest.main()
