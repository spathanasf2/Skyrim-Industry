"""What a new release would do to old saves. Every release in here is invented."""

import contextlib
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from integration import esp, pex, releases
from integration.branch_plugin import NAME
from integration.esp import Alias, Form, Plugin, Script, numbers, text
from integration.pex import Function, Property, Variable
from integration.releases import LOST, NOTE, STEP, Release, compare, record, refused
from tests.test_integration_esp import needed


OBJECTIVE = [(b"QOBJ", numbers("H", 5)), (b"FNAM", bytes(4)), (b"NNAM", text("Look around"))]


def script():
    """SIBank as the first release had it."""
    return pex.Script("SIBank", "Quest", variables={
        "vault": Variable("vault", "Int", 0), "prepaid": Variable("prepaid", "Bool", False),
        "::box_var": Variable("::Box_var", "ObjectReference")}, properties={
        "box": Property("Box", "ObjectReference", "::Box_var"),
        "limit": Property("Limit", "Int", getter=Function("Limit", "Int"), writable=False)}, states={
        "": {"pay": Function("Pay", "Int", [("who", "Actor"), ("amount", "Int")]), "onload": Function("OnLoad")},
        "Open": {"pay": Function("Pay", "Int", [("who", "Actor"), ("amount", "Int")])}})


class Town:
    """A small release: a bank with its box, an ingot that hangs still, some litter, a guard and a page."""

    def __init__(self, masters=("Skyrim.esm",)):
        self.plugin = plugin = Plugin(NAME, masters)
        room = plugin.interior(0x830, "Room")
        self.cellar = plugin.interior(0x831, "Cellar")
        chest = plugin.add(b"CONT", 0x810, "Chest", [esp.bounds((0, 0, 0), (1, 1, 1))], [Script("SIShelf")])
        ingot = plugin.add(b"STAT", 0x811, "Ingot", needed(b"STAT"))
        guard = plugin.add(b"NPC_", 0x812, "Guard", needed(b"NPC_", (b"OBND", bytes(12))))
        plugin.message(0x820, "Page", "Coin: %.0f", ("Take", "Leave"))
        for number, base, name, lasting in (
                (0x900, chest, "Box", True), (0x901, ingot, "Stack", True), (0x902, ingot, "Litter", False),
                (0x903, chest, "Sign", True), (0x905, ingot, "Compass", True)):
            plugin.place(room, number, base, (1, 2, 3), editor_id=name, persistent=lasting,
                         extra=[(b"XMRK", b"")] if name == "Compass" else ())
        plugin.place(room, 0x904, guard, (1, 2, 3), kind=b"ACHR", editor_id="Bjorn", persistent=True)
        player, bjorn = Alias(0, "Player", plugin.ref(esp.PLAYER)), Alias(1, "Bjorn", plugin.own(0x904))
        plugin.quest(0x800, "Bank", [Script("SIBank", {
            "Box": Form(plugin.own(0x900)), "Stacks": [Form(plugin.own(0x901))], "Rate": 5})], [player, bjorn])
        self.rows = {raw & 0xFFFFFF: row for raw, row in plugin.records.items()}
        self.rows[0x800].fields += OBJECTIVE
        self.scripts = {"SIBank": script()}

    def files(self):
        scripts = {f"Scripts/{name}.pex": pex.write(row) for name, row in self.scripts.items()}
        return {NAME: self.plugin.data(), **scripts}

    def drop(self, number):
        """Take a record out again."""
        row = self.rows[number]
        del self.plugin.records[row.id]
        for _, contents in self.plugin.cells.values():
            contents[:] = [other for other in contents if other is not row]

    def change(self, number, tag, payload):
        row = self.rows[number]
        row.fields = [(name, payload if name == tag else old) for name, old in row.fields]

    def attach(self, change):
        """Change the scripts of the quest."""
        quest = self.rows[0x800]
        attached = esp.read_scripts(quest.kind, quest.first(b"VMAD"))
        change(attached)
        self.change(0x800, b"VMAD", esp.write_scripts(quest.kind, attached))


def moved(number):
    return lambda town: town.change(number, b"DATA", numbers("6f", 1, 2, 4, 0, 0, 0))


class CompareTests(unittest.TestCase):
    """The game drops what no longer fits without a word. So each case is named before it happens to somebody."""

    def differ(self, change, masters=("Skyrim.esm",)):
        town = Town(masters)
        change(town)
        return compare(Release(Town().files()), Release(town.files()))

    def test_the_same_release_makes_no_difference(self):
        self.assertEqual(self.differ(lambda town: None), [])
        self.assertEqual(self.differ(lambda town: None, ("Skyrim.esm", "Update.esm")), [])  # The forms move up by one

    def test_records(self):
        def unnamed(town):
            town.rows[0x903].flags = 0

        def another_box(town):
            town.attach(lambda attached: attached.scripts[0].properties.update(Box=Form(town.rows[0x903].id)))

        def other_kind(town):
            town.drop(0x820)
            town.plugin.add(b"KYWD", 0x820, "Word")

        def down_the_stairs(town):
            town.drop(0x900)
            chest = town.rows[0x810].id
            town.plugin.place(town.cellar, 0x900, chest, (1, 2, 3), persistent=True)

        def fewer_aliases(town):
            fields = town.rows[0x800].fields
            start = fields.index((b"ALST", numbers("I", 1)))
            del fields[start:fields.index((b"ALED", b""), start) + 1]

        def more_aliases(town):
            town.rows[0x800].fields += [(b"ALST", numbers("I", 2)), (b"ALFR", numbers("I", town.rows[0x904].id))]

        cases = [
            (lambda town: town.drop(0x820), LOST, "MESG 820 Page", "is gone"),
            (lambda town: town.drop(0x903), LOST, "REFR 903 Sign", "is gone"),
            (lambda town: town.drop(0x902), NOTE, "REFR 902 Litter", "is gone"),  # Nothing remembers it
            (other_kind, LOST, "MESG 820 Page", "is a KYWD now"),
            (unnamed, LOST, "REFR 903 Sign", "is persistent in only one"),
            (moved(0x900), STEP, "REFR 900 Box", "needs SetPosition"),
            (down_the_stairs, STEP, "REFR 900 Box", "needs SetPosition"),
            (moved(0x901), STEP, "REFR 901 Stack", "no script can move it"),
            (moved(0x903), NOTE, "REFR 903 Sign", "has moved"),
            (moved(0x905), STEP, "REFR 905 Compass", "a quest of the stock game"),
            (lambda town: town.change(0x820, b"ITXT", text("Pay")), STEP, "MESG 820 Page", "has other buttons"),
            (moved(0x904), NOTE, "ACHR 904 Bjorn", "has moved"),  # People walk about anyway
            (lambda town: town.change(0x902, b"NAME", numbers("I", town.rows[0x810].id)), NOTE, "REFR 902 Litter",
             "shows something else"),
            (fewer_aliases, LOST, "QUST 800 Bank", "has lost alias 1"),
            (more_aliases, STEP, "QUST 800 Bank", "has a new alias 2"),
            (lambda town: town.change(0x800, b"ALFR", numbers("I", town.rows[0x904].id)), STEP, "QUST 800 Bank",
             "has somebody else in alias 0"),
            (lambda town: town.change(0x800, b"QOBJ", numbers("H", 6)), LOST, "QUST 800 Bank", "has lost objective 5"),
            (lambda town: town.attach(lambda attached: attached.scripts.clear()), LOST, "QUST 800 Bank",
             "no longer has the script sibank"),
            (lambda town: town.change(0x903, b"NAME", numbers("I", town.rows[0x811].id)), LOST, "REFR 903 Sign",
             "no longer has the script sishelf"),  # It came with the chest
            (another_box, STEP, "QUST 800 Bank", "gives sibank.box another value"),
            (lambda town: town.plugin.add(b"KYWD", 0x840, "Word"), NOTE, "KYWD 840 Word", "is new")]
        for change, verdict, what, words in cases:
            with self.subTest(what, change=words):
                (found, *others) = self.differ(change)
                self.assertEqual((found[0], found[1]), (verdict, what))
                self.assertIn(words, found[2])
                self.assertEqual([row for row in others if row[0] != NOTE], [])

    def test_scripts(self):
        def pay(**changes):
            """Another signature in the state without a name only."""
            return lambda made: made.states[""]["pay"].__dict__.update(changes)

        cases = [
            (lambda made: made.variables.pop("prepaid"), STEP, "SIBank.prepaid", "its value is thrown away"),
            (lambda made: made.variables["vault"].__dict__.update(type="Float"), LOST, "SIBank.vault", "type Float"),
            (lambda made: made.variables.update(pouch=Variable("pouch", "Int", 0)), NOTE, "SIBank.pouch", "is new"),
            (lambda made: made.properties.pop("limit"), LOST, "SIBank.Limit", "is gone"),
            (lambda made: made.properties["box"].__dict__.update(type="Actor"), LOST, "SIBank.Box", "another sort"),
            (lambda made: made.states[""].pop("pay"), LOST, "SIBank.Pay", "is gone"),
            (lambda made: made.states[""].pop("onload"), None, None, None),  # Only the game calls it
            (pay(params=[("who", "Actor"), ("amount", "Float")]), LOST, "SIBank.Pay", "takes or returns"),
            (pay(params=[("who", "Actor")]), LOST, "SIBank.Pay", "takes or returns"),
            (pay(params=[("payer", "actor"), ("Coins", "int")]), None, None, None),  # Names and letters do not matter
            (pay(result="Bool"), LOST, "SIBank.Pay", "takes or returns"),
            (lambda made: made.states.pop("Open"), LOST, "SIBank", "has lost the state open"),
            (lambda made: made.__dict__.update(parent="ObjectReference"), LOST, "SIBank", "extends ObjectReference")]
        for change, verdict, what, words in cases:
            with self.subTest(what, change=words):
                found = self.differ(lambda town: change(town.scripts["SIBank"]))
                self.assertEqual([row[:2] for row in found], [(verdict, what)] if verdict else [])
                self.assertIn(words or "", "".join(row[2] for row in found))
        found = self.differ(lambda town: town.scripts.clear())
        self.assertEqual(found, [(LOST, "SIBank", "is gone")])

    def test_only_what_was_given_up_on_purpose_may_go(self):
        rows = [(NOTE, "REFR 902 Litter", "is gone"), (STEP, "SIBranch.prepaid", "is gone"),
                (STEP, "SIBranch.vault", "is gone"), (LOST, "MESG 820 Page", "is gone")]
        self.assertEqual(refused(rows), rows[2:])


class NumberTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "released.json"
        self.path.write_text('{\n "800": "Bank",\n "Bank, alias 0": "Player"\n}\n')

    def test_new_numbers_join_the_old_ones(self):
        now = {"800": "Bank", **{f"{number:X}": f"Coin{number}" for number in range(0x900, 0x940)},
               "Bank, alias 0": "Player"}
        self.assertEqual(record(now, self.path), 64)
        self.assertEqual(json.loads(self.path.read_text()), now)
        self.assertLess(max(map(len, self.path.read_text().splitlines())), 120)
        before = self.path.read_text()
        self.assertEqual(record(now, self.path), 0)
        self.assertEqual(self.path.read_text(), before)

    def test_an_old_number_never_changes_its_meaning(self):
        before = self.path.read_text()
        for now in ({"800": "Mine", "Bank, alias 0": "Player"}, {"801": "Bank", "Bank, alias 0": "Player"},
                    {"800": "Bank", "Bank, alias 0": "Bjorn"}, {}):
            with self.subTest(now), self.assertRaisesRegex(ValueError, "numbers of an earlier release have changed"):
                record(now, self.path)
            self.assertEqual(self.path.read_text(), before)


class CommandTests(unittest.TestCase):
    def test_command_tells_what_is_lost_and_fails(self):
        def run(*arguments):
            told = io.StringIO()
            with patch("sys.argv", ["releases", *map(str, arguments)]), contextlib.redirect_stdout(told):
                return releases.main(), told.getvalue()

        with tempfile.TemporaryDirectory() as folder:
            first, second, third = (Path(folder) / name for name in ("first", "second", "third"))
            smaller, larger = Town(), Town()
            smaller.drop(0x820)
            larger.plugin.add(b"KYWD", 0x840, "Word")
            for path, town in ((first, Town()), (second, smaller), (third, larger)):
                path.mkdir()
                with zipfile.ZipFile(path / "SkyrimIndustry.zip", "w") as archive:
                    for name, content in town.files().items():
                        archive.writestr(name, content)
            old, bad, good = (path / "SkyrimIndustry.zip" for path in (first, second, third))
            self.assertEqual(run(old, bad), (1, "first: 1 lost, 0 step, 0 note\n  lost MESG 820 Page is gone\n"))
            self.assertEqual(run(old, good), (0, "first: 0 lost, 0 step, 1 note\n"))
            self.assertIn("note KYWD 840 Word is new", run("--notes", old, good)[1])
            with patch.multiple(releases, KEPT=Path(folder), WAITING=Path(folder) / "none", BUILT=bad):
                code, told = run()  # Every release that is kept
            self.assertEqual((code, [line.split(":")[0] for line in told.splitlines() if line[0] != " "]),
                             (1, ["first", "second", "third"]))
            os.utime(bad, (0, 0))  # Built long before today's sources
            with (patch.multiple(releases, KEPT=Path(folder), WAITING=Path(folder) / "none", BUILT=bad),
                  contextlib.redirect_stderr(io.StringIO()) as why):
                self.assertRaises(SystemExit, run)
            self.assertIn("is older than", why.getvalue())


if __name__ == "__main__":
    unittest.main()
