"""The finished mod, as it goes into the game. Most of these tests need an installed Skyrim with its Creation Kit."""

import contextlib
import io
import json
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch

import branch
from integration import assembly, branch_plugin, esp, house, install, navmesh, pex, releases, session, wares
from integration.branch_plugin import COIN_WEIGHT, COPIED, NAME, SCRIPTS, TEXTS
from integration.build_counter import installed_game
from integration.compile import SOURCES
from integration.rehearse import compiled
from records import iter_records
from tests.test_integration_branch_plugin import shown
from tests.test_integration_compile import creation_kit
from tests.test_integration_esp import replace
from tests.test_integration_install import LIST, tree
from tests.test_integration_test_plugins import Contents


# Numbers that wait for later releases: a second market, makers and the pawn trade, a broker, a bank
# that belongs to the player, a stash and a loading screen
PROMISED = ((0x1200, 0x1288), (0x1400, 0x15FF), (0x2100, 0x21FF), (0xE60, 0xE9F), (0xF00, 0xF09), (0xF2D, 0xF2D))
HOME = assembly.plan("house.json")


class OrderTests(unittest.TestCase):
    def test_inn_and_store_belong_to_those_who_speak_for_them(self):
        """The crew's coin and Hallbera's pickaxe would lie in the pocket of somebody else."""
        plan = json.loads(branch_plugin.SITE.with_name("talk.json").read_text(encoding="utf-8"))
        placed = {row["name"]: row["placed"] for row in plan["quests"][0]["speakers"]}
        self.assertEqual([assembly.TOWN[name] for name in ("Innkeeper", "Merchant")],
                         [placed[name] for name in ("Hulda", "Belethor")])

    def test_crew_stands_in_the_order_of_the_rules(self):
        self.assertEqual([assembly.TOWN["People"][who] for who in (branch.BROKK, *branch.STAYING)],
                         ["Brokk", "Hallbera", "Asgrim", "Flavian"])


def data():
    """The Data folder of the installed game."""
    return installed_game() / "Data"


def setUpModule():
    """Makes the package once, with scripts that were compiled before if nothing has changed in them."""
    global FOLDER, BUILDER, ZIPS
    ZIPS = {}
    if not creation_kit():
        return
    FOLDER = tempfile.TemporaryDirectory()
    unittest.addModuleCleanup(FOLDER.cleanup)
    BUILDER = assembly.assemble(data())

    def from_cache(names, output, *, game):
        scripts = compiled(names)
        output.mkdir(parents=True)
        for name, script in scripts.items():
            (output / f"{name}.pex").write_bytes(pex.write(script))
        return scripts

    with patch.object(assembly, "assemble", return_value=BUILDER), patch.object(
            branch_plugin, "build_scripts", from_cache):
        ZIPS = branch_plugin.package(installed_game(), Path(FOLDER.name), COIN_WEIGHT)


def kept():
    """The packages of all earlier releases. They lie outside the repository."""
    found = list(releases.packages().values())
    if not found:
        raise unittest.SkipTest("no earlier release is kept in .local/releases")
    return found


@unittest.skipUnless(creation_kit(), "needs Skyrim SE with its Creation Kit")
class FinishedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files, cls.coin = ZIPS.values()
        cls.found = Contents(cls.files)

    def test_every_number_goes_on_meaning_the_same_thing(self):
        """Saves refer to everything by number, so nobody may take one that something else has had. When a release goes
        out, python -m integration.releases --record adds what is new to released.json."""
        released, now = json.loads(releases.NUMBERS.read_text(encoding="utf-8")), releases.numbers(BUILDER)
        self.assertEqual({number: now.get(number) for number in released}, released)
        self.assertEqual(now.keys() - released.keys(), set(), "run python -B -m integration.releases --record")
        own = [raw & 0xFFFFFF for raw in self.found.rows if raw >> 24]
        self.assertEqual({f"{number:X}" for number in own if number < COPIED} - now.keys(), set())  # All have names
        self.assertEqual([f"{number:X}" for number in own for first, last in PROMISED if first <= number <= last], [])

    def test_of_the_game_only_the_house_and_what_holds_our_things_is_touched(self):
        """Whatever a plugin replaces, other mods can no longer change. The worlds and the farm are here to hold what is
        ours. Of the house only that changes which house.json names."""
        touched = {f"{raw:06X}": row for raw, row in self.found.rows.items() if not raw >> 24}
        holders = {"01A26F": b"WRLD", "01A270": b"CELL", "0161EE": b"CELL", "00003C": b"WRLD", "000D74": b"CELL",
                   "016BB4": b"WRLD", "016BE0": b"CELL",  # Riften
                   **dict.fromkeys(("01605E", "016BDF", "0165A7", "016BD4"), b"CELL"),  # Two inns, a temple, a bunkhouse
                   "09CC98": b"GLOB", "09CC92": b"DIAL",  # What a room at an inn costs, and how one asks for it
                   "016204": b"CELL", "09CCDA": b"ACHR",  # Wilmuth and the room they are in
                   **{f"{table.room:06X}": b"CELL" for table in wares.TABLES}}
        loose = {f"{thing:06X}": b"REFR" for table in wares.TABLES for thing in table.things}
        changed = {f"{number:06X}": kind for number, kind in house.wanted(HOME).values()}
        self.assertEqual({number: row.kind for number, row in touched.items()}, {
            "012FB4": b"NAVI", house.WALK_MAP: b"NAVM", **holders, **loose, **changed})
        self.assertEqual([number for number, row in touched.items() if row.flags & esp.PARTIAL],
                         ["016BD4", "016BDF", "016BD9", "0161EE", "01605E", "016204", "0165A7", "01A26F", "01A270", "016BB4", "016BE0"])

    def test_nothing_is_lost_from_the_saves_of_earlier_releases(self):
        for package in kept():
            found = releases.compare(releases.Release(install.contents(package)), releases.Release(self.files))
            with self.subTest(package.parent.name):
                self.assertEqual(releases.refused(found), [])
                self.assertEqual({what for verdict, what, _ in found if verdict != releases.NOTE},
                                 set(releases.GIVEN_UP) if package.parent.name == "town-1" else set())

    def test_a_save_can_always_be_told_where_a_place_on_the_compass_is(self):
        """A save keeps the place of whatever a script or an alias names. A quest of the stock game can hold a place on
        the compass all the same. In some saves CR04 does, for good. So nothing of ours names those of the mine, and
        those of the bank have a mark each, to which SIKept fetches them. A release that moves the bank again needs new
        numbers for such marks, because a save keeps their places too."""
        now = releases.Release(self.files)
        remembered = now.remembered() | {
            int.from_bytes(form, "little") & 0xFFFFFF for row in self.found.rows.values() if row.kind == b"QUST"
            for form in releases.entries(row, b"ALST", b"ALFR").values()}
        numbers = {name: BUILDER.raw(name) & 0xFFFFFF for name in (
            "MinePlace", "MineArrival", "BankPlace", "BankMark", "VaultBox")}
        self.assertEqual([name for name, number in numbers.items() if number in remembered],
                         ["BankPlace", "BankMark", "VaultBox"])
        self.assertEqual([name for name, number in numbers.items() if number in now.fetched()],
                         ["BankPlace", "BankMark", "VaultBox"])

    def test_a_forgotten_property_of_the_town_is_refused(self):
        script = compiled(["SIBranch"])["SIBranch"]
        for name in assembly.TOWN:
            contents = esp.load(self.files[NAME])
            quest = next(row for row in contents.records if row.name == "SIBranchQuest")
            attached = esp.read_scripts(quest.kind, quest.first(b"VMAD"))
            del attached.scripts[0].properties[name]
            quest.fields = [(tag, esp.write_scripts(quest.kind, attached) if tag == b"VMAD" else payload)
                            for tag, payload in quest.fields]
            with self.subTest(name), self.assertRaisesRegex(ValueError, f"nobody tells SIBranch about {name}$"):
                assembly.check_town(contents, script)

    def test_no_script_of_this_project_stores_a_wrong_value(self):
        """compile.py refuses such a script. This also asks those that were compiled earlier and kept."""
        scripts = compiled([path.stem for path in SOURCES.glob("*.psc")])
        self.assertEqual({name: list(pex.spoiled(script)) for name, script in scripts.items()},
                         {name: [] for name in scripts})

    def test_every_page_is_shown_and_gets_the_figures_it_needs(self):
        self.assertEqual(shown(self.found), {name: {body.count("%.0f")} for name, (body, _) in TEXTS.items()
                                             if name != "SIOrdersText"})  # Only an old script in a save shows that one

    def test_people_find_the_street_door(self):
        """The game knows on which triangle of its own walk map they arrive before the house, and we leave it so."""
        door = self.found.rows[BUILDER.raw("FrontDoor")]
        number, triangle, _ = struct.unpack("<IHH", door.first(b"XNDP"))
        street = next(row for row in iter_records([data() / "Skyrim.esm"], {b"WRLD", b"NAVM"})
                      if row.kind == b"NAVM" and row.key.endswith(f"{number:08X}"))
        self.assertEqual(navmesh.under(navmesh.decode(street.fields[b"NVNM"][0]), *HOME["street door"]["arrive"][0]),
                         triangle)
        self.assertEqual(door.first(b"XTEL")[:4], struct.pack("<I", BUILDER.raw("HouseDoor")))

    def test_package_holds_the_mod_and_nothing_of_this_pc(self):
        self.assertEqual(set(self.files), {
            NAME, f"SEQ/{NAME[:-4]}.seq", *(f"Scripts/{name}.pex" for name in SCRIPTS),
            *(f"Source/Scripts/{name}.psc" for name in SCRIPTS),
            *(f"Textures/SkyrimIndustry/{name}.dds" for name in ("SignBank", "SignBankStairs", "SignBankBack"))})
        for home in (str(Path.home()), Path.home().as_posix()):
            self.assertEqual([name for name, content in self.files.items() if home.encode() in content], [])

    def test_a_mesh_or_a_picture_that_nobody_has_is_refused(self):
        """In the game it would be invisible, or purple."""
        for name, tag, path in (("SIIronBar", b"MODL", "Clutter\\Ingot.nif"), ("SIHandwriting", b"TX03", "Rim.dds"),
                                ("SIBankBoard", b"TX00", "SkyrimIndustry\\Sign.dds")):
            contents = esp.load(self.files[NAME])
            row = next(row for row in contents.records if row.name == name)
            replace(row, tag, esp.text(path))
            with self.subTest(name), self.assertRaisesRegex(ValueError, f"{name} shows .*, which neither"):
                assembly.check_looks(contents, self.files, data())
        few = {NAME: self.files[NAME]}  # As in a quick build without the pictures on the signs
        assembly.check_looks(esp.load(self.files[NAME]), few, data())

    def test_weight_of_coin_is_a_plugin_of_its_own(self):
        coin, = esp.load(self.coin[branch_plugin.HEAVY_COIN]).records
        self.assertEqual((coin.id, coin.first(b"DATA")), (0xF, struct.pack("<If", 1, 0.01)))
        with self.assertRaisesRegex(ValueError, "is not a package of the mod"):
            install.contents(list(ZIPS)[1])  # So nobody installs it by mistake

    def test_installation_over_the_first_release_and_removal(self):
        """Byte for byte, with the commands themselves, in a pretended game."""
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            places = session.Places(*(root / name for name in ("game", "profile", "lists", "local/sessions")))
            folders = places.game / "Data" / "Scripts", places.profile / "Saves", places.lists
            for path in folders:
                path.mkdir(parents=True)
            (places.game / "Data" / "Skyrim.esm").write_bytes(b"stock")
            (places.game / "Data" / "Scripts" / "Other.pex").write_bytes(b"another mod")
            (places.profile / "Saves" / "Save1.ess").write_bytes(b"save")
            (places.lists / "Plugins.txt").write_bytes(LIST)
            before = tree(root)

            def run(*arguments):
                """What the command tells, also if it refuses."""
                told = io.StringIO()
                with (patch("sys.argv", ["install", *arguments]), patch.object(session, "_running", return_value=[]),
                      patch.object(session, "installed", return_value=places), contextlib.redirect_stdout(told),
                      contextlib.redirect_stderr(told), contextlib.suppress(SystemExit)):
                    install.main()
                return told.getvalue()

            newest = next(iter(ZIPS))
            for package in kept():
                old, new = install.contents(package), install.contents(newest)
                if old[NAME] == new[NAME]:
                    continue  # This very release has been kept already. Going back to it would lose nothing
                self.assertIn("switched on", run("--package", str(package)))
                first = tree(root)
                self.assertEqual({name: first[f"game/Data/{name}"] for name in old}, old)
                self.assertIn("switched on", run("--package", str(newest)))
                after = tree(root)
                self.assertEqual({name: after[f"game/Data/{name}"] for name in new}, new)
                added = {name for name, content in after.items() if name.startswith("game") and content is not None}
                self.assertEqual(added - before.keys(), {f"game/Data/{name}" for name in new})
                self.assertEqual({name for name in before if after[name] != before[name]}, {"lists/Plugins.txt"})
                self.assertEqual(after["lists/Plugins.txt"], LIST + b"*SkyrimIndustry.esp\r\n")
                back = releases.compare(releases.Release(new), releases.Release(old))
                if releases.refused(back):
                    self.assertIn("would suffer, so nothing was changed", run("--package", str(package)))  # Back again
                    self.assertEqual(tree(root), after)
                self.assertIn("out of the game", run("--remove"))
                left = {name: content for name, content in tree(root).items() if not name.startswith("local")}
                self.assertEqual(left, before)


if __name__ == "__main__":
    unittest.main()
