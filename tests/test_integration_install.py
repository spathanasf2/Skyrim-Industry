import contextlib
import io
from pathlib import Path
import stat
import sys
import tempfile
import threading
import unittest
from unittest import mock
import zipfile

from integration import branch_plugin, install, rare, session
from tests.test_integration_releases import Town


FILES = {"SkyrimIndustry.esp": b"plugin", "SEQ/SkyrimIndustry.seq": b"\0\1\2\3", "Scripts/SIBranch.pex": b"script",
         "Scripts/SIGate.pex": b"gate"}
LIST = b"# This file is used by Skyrim.\r\n*Other.esp\r\nOff.esp\r\n"
SHORT = b"# This file is used by Skyrim.\r\n*Other.esp\r\nOff.esp"  # The last line is not finished


def tree(folder):
    """Every file with its bytes and every folder with None."""
    return {path.relative_to(folder).as_posix(): path.read_bytes() if path.is_file() else None
            for path in folder.rglob("*")}


class InstallTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.places = session.Places(*(self.root / name for name in ("game", "profile", "lists", "local/sessions")))
        self.data, self.listed = self.places.game / "Data", self.places.lists / "Plugins.txt"
        for folder in (self.data, self.places.profile / "Saves", self.places.lists):
            folder.mkdir(parents=True)
        (self.data / "Skyrim.esm").write_bytes(b"stock")
        (self.places.profile / "Saves" / "Save1.ess").write_bytes(b"save")
        self.listed.write_bytes(LIST)
        running = mock.patch.object(session, "_running", return_value=[])
        self.running = running.start()
        self.addCleanup(running.stop)

    def game(self):
        return {name: value for name, value in tree(self.root).items() if not name.startswith("local")}

    def test_adds_the_files_and_switches_the_plugin_on_last(self):
        before = self.game()
        install.install(FILES, self.places)
        after = self.game()
        self.assertEqual({name: after[f"game/Data/{name}"] for name in FILES}, FILES)
        self.assertEqual(self.listed.read_bytes(), LIST + b"*SkyrimIndustry.esp\r\n")
        added = {f"game/Data/{name}" for name in (*FILES, "SEQ", "Scripts")}
        self.assertEqual(after.keys() - before.keys(), added)
        self.assertEqual({name for name in before if after[name] != before[name]}, {"lists/Plugins.txt"})
        self.assertEqual(install.status(self.places)[1:], ["  SkyrimIndustry.esp is switched on"])

    def test_removing_puts_everything_back(self):
        for listed in (LIST, SHORT + b"\r\n", b""):
            with self.subTest(listed=listed):
                self.listed.write_bytes(listed)
                before = tree(self.root)
                install.install(FILES, self.places)
                self.assertEqual(install.remove(self.places), [])
                self.assertEqual({name: value for name, value in tree(self.root).items() if name in before}, before)
                self.assertEqual({name for name in self.game() if name not in before}, set())
        self.assertEqual(install.status(self.places), ["The mod is not installed."])
        with self.assertRaisesRegex(ValueError, "installed nothing"):
            install.remove(self.places)

    def test_works_without_a_plugin_list(self):
        self.listed.unlink()
        install.install(FILES, self.places)
        self.assertEqual(self.listed.read_bytes(), b"*SkyrimIndustry.esp\r\n")
        self.listed.unlink()
        self.assertEqual(install.remove(self.places), [])

    def test_folders_that_were_there_stay(self):
        (self.data / "Scripts").mkdir()
        (self.data / "SEQ").mkdir()
        (self.data / "SEQ" / "Other.seq").write_bytes(b"other")
        before = self.game()
        install.install(FILES, self.places)
        install.remove(self.places)
        self.assertEqual(self.game(), before)

    def test_changes_that_others_make_later_survive(self):
        install.install(FILES, self.places)
        (self.data / "Scripts" / "Other.pex").write_bytes(b"other")
        self.listed.write_bytes(b"*First.esp\r\n*SKYRIMINDUSTRY.ESP\r\n*Last.esp\r\n")
        self.assertEqual(install.remove(self.places), [])
        self.assertEqual(self.listed.read_bytes(), b"*First.esp\r\n*Last.esp\r\n")
        self.assertEqual((self.data / "Scripts" / "Other.pex").read_bytes(), b"other")
        self.assertFalse((self.data / "Scripts" / "SIBranch.pex").exists())

    def test_update_replaces_only_what_it_installed(self):
        install.install(FILES, self.places)
        newer = {**FILES, "Scripts/SIBranch.pex": b"newer", "Scripts/SIClerk.pex": b"clerk"}
        del newer["Scripts/SIGate.pex"]
        install.install(newer, self.places)
        self.assertEqual({name: self.game().get(f"game/Data/{name}") for name in newer}, newer)
        self.assertFalse((self.data / "Scripts" / "SIGate.pex").exists())
        self.assertEqual(self.listed.read_bytes(), LIST + b"*SkyrimIndustry.esp\r\n")
        install.install({"SITown.esp": b"renamed"}, self.places)
        self.assertEqual(self.listed.read_bytes(), LIST + b"*SITown.esp\r\n")
        install.remove(self.places)
        self.assertEqual(self.listed.read_bytes(), LIST)
        self.assertEqual(list(self.data.iterdir()), [self.data / "Skyrim.esm"])

    def test_an_update_leaves_a_plugin_that_is_on_in_its_place(self):
        install.install(FILES, self.places)
        first, last = b"*SKYRIMINDUSTRY.esp\r\n*Other.esp\r\n", b"*Other.esp\r\n*SkyrimIndustry.esp\r\n"
        for listed, after in ((first, first), (first.replace(b"*SKY", b"SKY"), last)):
            self.listed.write_bytes(listed)
            install.install({**FILES, "Scripts/SIBranch.pex": b"newer"}, self.places)
            self.assertEqual(self.listed.read_bytes(), after)

    def test_a_lost_record_is_made_again(self):
        install.install(FILES, self.places)
        before = self.game()
        session._record_path(self.places).unlink()
        install.install(FILES, self.places)
        self.assertEqual(self.game(), before)
        self.assertEqual(install.remove(self.places), [])
        self.assertEqual(self.listed.read_bytes(), LIST)

    def test_refuses_files_that_belong_to_somebody_else(self):
        (self.data / "Scripts").mkdir()
        for name in ("sibranch.pex", "SIGate.pex"):
            (self.data / "Scripts" / name).write_bytes(b"another mod")
        before = self.game()
        with self.assertRaisesRegex(ValueError, "not from this command: Scripts/SIBranch.pex, Scripts/SIGate.pex in"):
            install.install(FILES, self.places)
        self.assertEqual(self.game(), before)
        self.assertEqual(install.status(self.places), ["The mod is not installed."])

    def test_a_file_that_was_changed_is_neither_replaced_nor_deleted(self):
        install.install(FILES, self.places)
        changed = self.data / "Scripts" / "SIBranch.pex"
        changed.write_bytes(b"edited by hand")
        self.assertIn("  Scripts/SIBranch.pex is changed", install.status(self.places))
        before = tree(self.root)
        with self.assertRaisesRegex(ValueError, "not from this command"):
            install.install({**FILES, "Scripts/SIBranch.pex": b"newer"}, self.places)
        self.assertEqual(tree(self.root), before)
        self.assertEqual(install.remove(self.places), ["Scripts/SIBranch.pex"])
        self.assertEqual(changed.read_bytes(), b"edited by hand")
        self.assertFalse((self.data / "SkyrimIndustry.esp").exists())

    @unittest.skipUnless(sys.platform == "win32", "only Windows refuses to replace what is read-only")
    def test_a_write_protected_file_stops_the_command_before_it_begins(self):
        install.install(FILES, self.places)
        for path in (self.data / "Scripts" / "SIGate.pex", self.listed):
            path.chmod(stat.S_IREAD)
            self.addCleanup(path.chmod, stat.S_IWRITE)
            before = tree(self.root)
            with self.subTest(path=path.name), self.assertRaisesRegex(ValueError, f"{path.name} is write-protected"):
                install.install({name: b"newer" for name in FILES}, self.places)
            self.assertEqual(tree(self.root), before)
        with self.assertRaisesRegex(ValueError, "Plugins.txt is write-protected"):
            install.remove(self.places)
        self.assertEqual(tree(self.root), before)

    def test_a_file_that_somebody_is_reading_is_waited_for(self):
        install.install(FILES, self.places)
        with open(self.data / "Scripts" / "SIGate.pex", "rb") as reader:
            threading.Timer(0.3, reader.close).start()
            self.assertEqual(install.remove(self.places), [])
        self.assertEqual(self.listed.read_bytes(), LIST)

    def test_waits_for_the_game_and_for_test_sessions(self):
        self.running.return_value = ["SkyrimSE.exe"]
        before = tree(self.root)
        with self.assertRaisesRegex(ValueError, "close SkyrimSE.exe first"):
            install.install(FILES, self.places)
        self.places.private.mkdir(parents=True)
        (self.places.private / session.JOURNAL).write_bytes(b"")
        for running in (["SkyrimSE.exe"], []):  # Nobody should close the game that a test has started
            self.running.return_value = running
            with self.assertRaisesRegex(ValueError, "not finished"):
                install.install(FILES, self.places)
        (self.places.private / session.JOURNAL).unlink()
        self.assertEqual({name: value for name, value in tree(self.root).items() if name in before}, before)

    def test_status_tells_that_a_test_session_may_have_taken_the_mod_out(self):
        install.install(FILES, self.places)
        self.places.private.mkdir(parents=True)
        (self.places.private / session.JOURNAL).write_bytes(b"")
        (self.data / "SkyrimIndustry.esp").unlink()
        self.assertRegex("\n".join(install.status(self.places)),
                         f"test session is not finished.*{session.RECOVER}\n  SkyrimIndustry.esp is missing")

    def test_status_tells_of_an_update_that_was_cut_short(self):
        install.install(FILES, self.places)
        left = iter((session._write, session._write))  # The record and the plugin. Then the power goes
        with mock.patch.object(session, "_write", lambda *args: next(left)(*args)):
            self.assertRaises(StopIteration, install.install, {**FILES, "SkyrimIndustry.esp": b"newer"}, self.places)
        self.assertEqual(install.status(self.places)[1:], ["  SkyrimIndustry.esp is half updated",
                                                           "  SkyrimIndustry.esp is switched on"])

    def test_a_damaged_record_is_explained_and_nothing_changes(self):
        install.install(FILES, self.places)
        session._record_path(self.places).write_bytes(b'{"when": "today"')
        before = tree(self.root)
        for action in (lambda: install.install(FILES, self.places), lambda: install.remove(self.places),
                       lambda: install.status(self.places)):
            with self.assertRaisesRegex(ValueError, "installed.json is damaged. Delete it and"):
                action()
        self.assertEqual(tree(self.root), before)

    def test_an_interruption_at_any_step_can_be_finished_or_undone(self):
        """Every write, deletion and new folder may be the last thing that happens."""
        class PowerCut(Exception):
            pass

        def cut_after(steps):
            left = [steps]

            def guarded(real):
                def step(*args, **kwargs):
                    if not left[0]:
                        raise PowerCut
                    left[0] -= 1
                    return real(*args, **kwargs)
                return step
            # A cut at os.replace leaves a finished copy beside the file
            places = (session, "_write"), (session, "_delete"), (session.os, "replace"), (Path, "mkdir")
            return [mock.patch.object(owner, name, guarded(getattr(owner, name))) for owner, name in places]

        def plain(files):
            """Windows takes names in other letter case for the same."""
            return {name.casefold(): content for name, content in files.items() if content is not None}

        start = self.game()
        newer = {"SkyrimIndustry.esp": b"plugin", "SEQ/skyrimindustry.SEQ": b"\0\1", "Scripts/SIbranch.pex": b"newer"}
        for name, first, action in (("a first install", None, lambda: install.install(FILES, self.places)),
                                    ("an update", FILES, lambda: install.install(newer, self.places)),
                                    ("a removal", FILES, lambda: install.remove(self.places))):
            for then in ("finish", "undo"):
                for steps in range(40):
                    if first:
                        install.install(first, self.places)
                    with contextlib.ExitStack() as stack:
                        for patch in cut_after(steps):
                            stack.enter_context(patch)
                        try:
                            action()
                            done = True
                        except PowerCut:
                            done = False
                    with self.subTest(what=name, then=then, steps=steps):
                        if then == "finish":
                            install.install(newer, self.places)
                            self.assertEqual([key for key in tree(self.root) if key.endswith(".si-new")], [])
                            self.assertEqual(plain(tree(self.data)), plain({**newer, "Skyrim.esm": b"stock"}))
                            self.assertEqual(self.listed.read_bytes(), LIST + b"*SkyrimIndustry.esp\r\n")
                        if session.record(self.places):
                            self.assertEqual(install.remove(self.places), [])
                        self.assertEqual(self.game(), start)
                    if done:
                        break
                else:
                    self.fail("never got to the end")

    def package(self, files):
        with zipfile.ZipFile(self.root / "mod.zip", "w") as archive:
            for name, data in files.items():
                archive.writestr(name, data)
        return self.root / "mod.zip"

    def test_package_leaves_script_texts_and_folders_out(self):
        package = self.package({"Scripts/": b"", **FILES, "Source/Scripts/SIBranch.psc": b"text"})
        self.assertEqual(install.contents(package), FILES)

    def test_refuses_a_package_without_the_mod_at_its_top(self):
        for files in ({"SIHeavyCoin.esp": b"coin"}, {f"SkyrimIndustry/{name}": data for name, data in FILES.items()}):
            with self.subTest(files=list(files)), self.assertRaisesRegex(ValueError, "mod.zip is not a package of"):
                install.contents(self.package(files))

    def run_command(self, *args):
        """What the command tells, also if it refuses."""
        screen = io.StringIO()
        with (mock.patch("sys.argv", ["install", *map(str, args)]), contextlib.redirect_stdout(screen),
              contextlib.redirect_stderr(screen), contextlib.suppress(SystemExit),
              mock.patch.object(session, "installed", return_value=self.places)):
            install.main()
        return screen.getvalue()

    def test_command_reports_in_plain_words(self):
        self.assertIn("switched on", self.run_command("--package", self.package(FILES)))
        self.assertIn("4 files", self.run_command("--status"))
        self.assertIn("out of the game", self.run_command("--remove"))
        self.assertIn("not installed", self.run_command("--status"))

    def test_rare_gear_comes_and_goes_without_touching_the_mod(self):
        files = Town().files()
        package = self.package(files)
        with mock.patch.object(rare, "build", return_value={rare.NAME: b"rare"}) as build:
            for option, there in ((None, False), ("--rare", True), (None, True), ("--no-rare", False), (None, False)):
                with self.subTest(option=option, there=there):
                    self.run_command("--package", package, *[option] * bool(option))
                    self.assertEqual({name: data for name, data in tree(self.data).items() if data is not None},
                                     {"Skyrim.esm": b"stock", **files, **({rare.NAME: b"rare"} if there else {})})
                    self.assertEqual(self.listed.read_bytes(), LIST + b"*SkyrimIndustry.esp\r\n"
                                     + b"*SIRare.esp\r\n" * there)
            build.assert_called_with(self.data)
            self.run_command("--package", package, "--rare")
        before = self.game()
        for option in ("--remove", "--status"):  # It must not take out more than somebody has asked for
            self.assertIn("belong to an installation", self.run_command(option, "--rare"))
        self.assertEqual(self.game(), before)
        self.run_command("--remove")
        self.assertEqual((list(self.data.iterdir()), self.listed.read_bytes()), ([self.data / "Skyrim.esm"], LIST))

    def test_coin_weighs_only_if_asked_for_and_that_can_be_taken_back(self):
        files, coin, gear = Town().files(), {"SIHeavyCoin.esp": b"coin"}, {rare.NAME: b"rare"}
        package = self.package(files)
        with (mock.patch.object(rare, "build", return_value=gear),
              mock.patch.object(branch_plugin, "gold_coin", return_value="the record") as record,
              mock.patch.object(branch_plugin, "heavy_coin", return_value=coin) as made):
            for options, there in ((), {}), (("--heavy",), coin), ((), coin), (("--rare",), {**coin, **gear}), (
                    ("--no-heavy",), gear), ((), gear), (("--no-rare",), {}):
                with self.subTest(options=options):
                    self.run_command("--package", package, *options)
                    self.assertEqual({name: data for name, data in tree(self.data).items() if data is not None},
                                     {"Skyrim.esm": b"stock", **files, **there})
                    self.assertEqual({line for line in self.listed.read_bytes().splitlines() if line.startswith(b"*SI")},
                                     {b"*" + name.encode() for name in there})
            record.assert_called_with(self.data)
            made.assert_called_with("the record")
        self.assertIn("--heavy and --no-heavy belong to an installation", self.run_command("--remove", "--no-heavy"))

    def test_command_refuses_what_would_harm_the_saves_of_the_installed_version(self):
        first, smaller, larger = Town(), Town(), Town()
        smaller.drop(0x820)
        larger.plugin.add(b"KYWD", 0x840, "Word")
        self.assertIn("switched on", self.run_command("--package", self.package(first.files())))
        before = self.game()
        self.assertRegex(self.run_command("--package", self.package(smaller.files())),
                         r"(?s)would suffer, so nothing was changed.*--remove first.*lost MESG 820 Page is gone")
        self.assertEqual(self.game(), before | {"mod.zip": self.game()["mod.zip"]})
        self.assertIn("switched on", self.run_command("--package", self.package(larger.files())))
        self.assertIn("out of the game", self.run_command("--remove"))  # Whoever really wants to go back can do it so
        self.assertIn("switched on", self.run_command("--package", self.package(smaller.files())))


if __name__ == "__main__":
    unittest.main()
