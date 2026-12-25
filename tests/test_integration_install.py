import contextlib
import io
from pathlib import Path
import tempfile
import unittest
from unittest import mock
import zipfile

from integration import install, session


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
        install.remove(self.places)
        self.assertEqual(self.listed.read_bytes(), LIST)
        self.assertEqual(list(self.data.iterdir()), [self.data / "Skyrim.esm"])

    def test_refuses_a_file_that_belongs_to_somebody_else(self):
        (self.data / "Scripts").mkdir()
        (self.data / "Scripts" / "sibranch.pex").write_bytes(b"another mod")
        before = tree(self.root)
        with self.assertRaisesRegex(ValueError, "SIBranch.pex .* not from this command"):
            install.install(FILES, self.places)
        self.assertEqual(tree(self.root), before)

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

    def test_waits_for_the_game_and_for_test_sessions(self):
        self.running.return_value = ["SkyrimSE.exe"]
        before = tree(self.root)
        with self.assertRaisesRegex(ValueError, "close SkyrimSE.exe first"):
            install.install(FILES, self.places)
        self.running.return_value = []
        self.places.private.mkdir(parents=True)
        (self.places.private / session.JOURNAL).write_bytes(b"")
        with self.assertRaisesRegex(ValueError, "not finished"):
            install.install(FILES, self.places)
        (self.places.private / session.JOURNAL).unlink()
        self.assertEqual({name: value for name, value in tree(self.root).items() if name in before}, before)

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

        start = self.game()
        newer = {**FILES, "Scripts/SIBranch.pex": b"newer"}
        del newer["Scripts/SIGate.pex"]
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
                            self.assertEqual({key: self.game().get(f"game/Data/{key}") for key in newer}, newer)
                            self.assertFalse((self.data / "Scripts" / "SIGate.pex").exists())
                            self.assertEqual(self.listed.read_bytes(), LIST + b"*SkyrimIndustry.esp\r\n")
                        if install.record(self.places):
                            self.assertEqual(install.remove(self.places), [])
                        self.assertEqual(self.game(), start)
                    if done:
                        break
                else:
                    self.fail("never got to the end")

    def test_package_leaves_the_script_texts_out(self):
        package = self.root / "mod.zip"
        with zipfile.ZipFile(package, "w") as archive:
            for name, data in {**FILES, "Source/Scripts/SIBranch.psc": b"text"}.items():
                archive.writestr(name, data)
        self.assertEqual(install.contents(package), FILES)

    def test_command_reports_in_plain_words(self):
        package = self.root / "mod.zip"
        with zipfile.ZipFile(package, "w") as archive:
            for name, data in FILES.items():
                archive.writestr(name, data)

        def run(*args):
            screen = io.StringIO()
            with (mock.patch("sys.argv", ["install", *args]), contextlib.redirect_stdout(screen),
                  mock.patch.object(session, "installed", return_value=self.places)):
                install.main()
            return screen.getvalue()

        self.assertIn("switched on", run("--package", str(package)))
        self.assertIn("4 files", run("--status"))
        self.assertIn("out of the game", run("--remove"))
        self.assertIn("not installed", run("--status"))


if __name__ == "__main__":
    unittest.main()
