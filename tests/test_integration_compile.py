"""Synthetic toolchain. Only the last test uses the installed Creation Kit, and it skips without one."""

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

from integration import compile as build, pex
from integration.build_counter import installed_game
from tests.test_integration_pex import SPOILED, with_names


COMPILER, ASSEMBLER = "PapyrusCompiler", "PapyrusAssembler"
INSTALLED = ("Papyrus Compiler/PapyrusCompiler.exe", "Papyrus Compiler/PapyrusAssembler.exe",
             "Data/Source/Scripts/TESV_Papyrus_Flags.flg", "Data/Source/Scripts/Quest.psc")
EARLIER = {"First.pex": b"earlier First", "Second.pex": b"earlier Second"}
HEADER = """.info
  .source "C:\\Users\\someone\\my mods\\{name}.psc"
  .modifyTime 1798137245
  .compileTime 1798137246
  .user "someone"
  .computer "WORKSHOP"
"""
CODE = """.endInfo
.objectTable
  .object {name} Quest
  .endObject
.endObjectTable
"""


def assembly(name):
    return (HEADER + CODE).format(name=name).replace("\n", "\r\n").encode("ascii")


def runtimes(env):
    """Every value of the .NET setting. Windows ignores letter case and obeys the first of several."""
    return [value for key, value in env.items() if key.upper() == "COMPLUS_VERSION"]


def creation_kit():
    """The installed game, if its script tools and sources are there."""
    try:
        game = installed_game()
    except (OSError, ValueError):
        return None
    return game if all((game / path).is_file() for path in INSTALLED) else None


class NumberTests(unittest.TestCase):
    def test_only_numbers_that_the_compiler_would_change_are_refused(self):
        largest_fraction = "340282346638528859811704183484516925440.0"
        for number in ("2147483647", "-2147483648", "0x7FFFFFFF", "0x80000000", "0xffffffff",
                       "0X0000000000FF", "007", "3000000000.0", "-1.5", "0.1", largest_fraction,
                       "-" + largest_fraction):
            with self.subTest(kept=number):
                build.check_literals(f"x = {number}\n", "X.psc")
        rounds_to_infinity = "340282356779733661637539395458142568448.0"
        for number in ("2147483648", "-2147483649", "9" * 30, "0x100000000", "0XFFFFFFFFF",
                       rounds_to_infinity, "-" + rounds_to_infinity, "9" * 400 + ".5"):
            with self.subTest(refused=number):
                with self.assertRaisesRegex(ValueError, rf"^X\.psc:1: {number} does not fit"):
                    build.check_literals(f"x = {number}\n", "X.psc")

    def test_a_number_ends_where_the_compiler_ends_it(self):
        for code in ("x = - 2147483648",  # The compiler lowers the number first, then negates it
                     "Int Property Limit = 2147483648Auto"):
            with self.subTest(code), self.assertRaisesRegex(ValueError, "^X.psc:1: 2147483648 does not"):
                build.check_literals(code, "X.psc")

    def test_digits_outside_the_code_are_ignored_and_the_code_after_them_is_not(self):
        for text in ("; sold 99999999999 of \"them\n", ";/ one\n99999999999 \" { ; /;",
                     "{Sold 99999999999\nof \"them; }", '"99999999999 ; { \\" ;/"', '"\\\\"', '""',
                     "item99999999999", "Item99999999999", "_99999999999"):
            with self.subTest(text):
                build.check_literals(text, "X.psc")
                with self.assertRaisesRegex(ValueError, "88888888888 does not fit"):
                    build.check_literals(text + " 88888888888", "X.psc")

    def test_the_line_of_a_refused_number_is_reported(self):
        for end in ("\n", "\r\n"):
            text = end.join(("Scriptname X", "{Two", "lines}", "Int a = 1", "Int b = 2147483648"))
            with self.assertRaisesRegex(ValueError, r"^X\.psc:5: "):
                build.check_literals(text, "X.psc")


class HeaderTests(unittest.TestCase):
    def test_the_private_header_is_replaced_and_the_code_kept(self):
        public = build.public_assembly(assembly("First"), "First.psc")
        self.assertTrue(public.endswith(CODE.format(name="First").replace("\n", "\r\n").encode()))
        self.assertIn(b'.source "First.psc"', public)
        for private in (b"someone", b"WORKSHOP", b"17981"):
            self.assertNotIn(private, public)
        self.assertEqual(build.public_assembly(public, "First.psc"), public)

    def test_an_account_named_like_the_end_of_the_header_does_not_leak(self):
        raw = assembly("First").replace(b"someone", b"x.endInfo someone")
        self.assertNotIn(b"someone", build.public_assembly(raw, "First.psc"))

    def test_unfamiliar_assembly_is_refused(self):
        for raw in (b"", CODE.encode(), b".info\n", b".info\n.endInfo\n", b"\n" + assembly("First"),
                    b".information\n.endInfo\n.objectTable"):
            with self.subTest(raw), self.assertRaisesRegex(ValueError, "assembly header"):
                build.public_assembly(raw, "First.psc")


class BuildTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve()
        self.game, self.sources, self.output = (self.root / name for name in ("game", "sources", "output"))
        for path in INSTALLED:
            (self.game / path).parent.mkdir(parents=True, exist_ok=True)
            (self.game / path).touch()
        self.sources.mkdir()
        self.output.mkdir()
        for name in ("First", "Second"):
            self.source(name, f"Scriptname {name} extends Quest\n")
            (self.output / f"{name}.pex").write_bytes(EARLIER[f"{name}.pex"])
        self.runs = []  # (tool, script) in order
        self.faults = {}  # (tool, script): called with the working folder in place of the tool
        self.texts = {}  # what the compiler read for each script
        for context in (patch.object(build.subprocess, "run", self.tool), patch.object(build, "PATIENCE", 0),
                        patch.object(build, "installed_game", lambda: self.game)):
            context.start()
            self.addCleanup(context.stop)

    def source(self, name, text):
        (self.sources / f"{name}.psc").write_bytes(text.encode("utf-8"))

    def tool(self, args, *, cwd, env, text, errors, stdout, stderr, stdin, creationflags, timeout):
        """Stand in for the stock tools. Like the real assembler, this one copies the header it is given."""
        tool, name = Path(args[0]).stem, Path(args[1]).stem
        self.runs.append((tool, name))
        self.assertEqual(cwd.parent, self.output)
        self.assertEqual(runtimes(env), ["v4.0.30319"])
        self.assertEqual((env["TEMP"], env["TMP"]), (str(cwd), str(cwd)))
        self.assertEqual(creationflags, getattr(subprocess, "CREATE_NO_WINDOW", 0))
        self.assertEqual((stdin, stdout, stderr), (subprocess.DEVNULL, subprocess.PIPE, subprocess.STDOUT))
        self.assertEqual((text, errors, timeout), (True, "replace", build.LIMIT))
        code, output = 0, ""
        if (tool, name) in self.faults:
            code, output = self.faults[tool, name](cwd)
        elif tool == COMPILER:
            stock = self.game / "Data" / "Source" / "Scripts"
            self.assertEqual(args[1:], [str(cwd / f"{name}.psc"), f"-i={cwd};{stock}",
                                        f"-f={stock / 'TESV_Papyrus_Flags.flg'}", f"-o={cwd}", "-asmonly"])
            self.texts[name] = (cwd / f"{name}.psc").read_text("ascii")
            (cwd / f"{name}.pas").write_bytes(assembly(name))
        else:
            header = dict(re.findall(r'\.(\w+) "?([^"\r\n]*)', (cwd / f"{name}.pas").read_text("ascii")))
            (cwd / f"{name}.pex").write_bytes(pex.write(pex.Script(
                header["object"].split()[0], "Quest", source=header["source"], user=header["user"],
                computer=header["computer"], compiled=int(header["compileTime"]),
                doc=threading.current_thread().name)))  # Tells which build a published file came from
        return subprocess.CompletedProcess(args, code, output)

    def build(self, *names):
        return build.build_scripts(names or ("First", "Second"), self.output, sources=self.sources)

    def published(self):
        """Everything in the output folder, so forgotten working folders show up too."""
        return {path.name: path.read_bytes() if path.is_file() else None for path in self.output.iterdir()}

    def test_clean_scripts_are_published_together_without_private_data(self):
        (self.output / "Other.pex").write_bytes(b"unrelated")
        built = self.build()
        self.assertEqual(self.runs, [(COMPILER, "First"), (ASSEMBLER, "First"),
                                     (COMPILER, "Second"), (ASSEMBLER, "Second")])
        files = self.published()
        self.assertEqual(files.pop("Other.pex"), b"unrelated")
        self.assertEqual({name: pex.read(data) for name, data in files.items()},
                         {"First.pex": built["First"], "Second.pex": built["Second"]})
        for name, script in built.items():
            self.assertEqual((script.name, script.source, script.user, script.computer, script.compiled),
                             (name, f"{name}.psc", build.AUTHOR, build.COMPUTER, 0))
        for data in files.values():
            for private in (b"someone", b"WORKSHOP", b"Users", b"my mods"):
                self.assertNotIn(private, data)

    def test_a_runtime_chosen_outside_never_reaches_the_tools(self):
        """With another value the compiler would ask Windows for the old .NET, which opens a window."""
        with patch.dict(os.environ, {"COMPLUS_VERSION": "v2.0.50727"}):
            self.build()  # The stand-in checks what it is given
            self.assertEqual(os.environ["COMPLUS_VERSION"], "v2.0.50727")

    def test_an_edit_during_the_build_waits_for_the_next_one(self):
        def edited(folder):
            self.source("Second", "Scriptname Second\nInt a = 2147483648\n")
            (folder / "First.pas").write_bytes(assembly("First"))
            return 0, ""

        self.faults[COMPILER, "First"] = edited
        self.build()
        self.assertEqual(self.texts["Second"], "Scriptname Second extends Quest\n")
        with self.assertRaisesRegex(ValueError, "Second.psc:2: 2147483648 does not fit"):
            self.build()

    def test_any_failed_step_leaves_the_earlier_files_alone(self):
        def says(code, output):
            return lambda folder: (code, output)

        def writes(name, data, code=0):
            def act(folder):
                (folder / name).write_bytes(data)
                return code, ""
            return act

        def hangs(folder):
            raise subprocess.TimeoutExpired(["C:\\Users\\someone\\tool.exe"], build.LIMIT)

        def blocked(folder):
            raise PermissionError(13, "Access is denied", "C:\\Users\\someone\\tool.exe")

        def script(name, user=build.AUTHOR, code=()):
            return pex.write(pex.Script(name, source="Second.psc", user=user, computer=build.COMPUTER,
                                        states=with_names(*code).states))

        misfit = "unexpected name or private data in Second.pex"
        for tool, fault, reason in (
                (COMPILER, says(1, "Second.psc(3,9): variable nothing is undefined"), "nothing is undefined"),
                (COMPILER, says(0, "Compilation succeeded."), "could not make Second.pas"),
                (COMPILER, writes("Second.pas", assembly("Second"), 1), "could not make Second.pas"),
                (COMPILER, writes("Second.pas", b"nonsense"), "assembly header"),
                (COMPILER, hangs, "hung 3 times without Second.pas"),
                (COMPILER, blocked, "^PapyrusCompiler did not start: Access is denied$"),
                (ASSEMBLER, says(1, "Second.pas(37) : fatal: Error while reading"), r"\(37\) : fatal: Error"),
                (ASSEMBLER, says(0, "Assembly succeeded"), "could not make Second.pex"),
                (ASSEMBLER, writes("Second.pex", script("Second"), 1), "could not make Second.pex"),
                (ASSEMBLER, writes("Second.pex", pex.MAGIC), "Second.pex: truncated script"),
                (ASSEMBLER, writes("Second.pex", script("Other")), misfit),
                (ASSEMBLER, writes("Second.pex", script("Second", user="someone")), misfit),
                (ASSEMBLER, writes("Second.pex", script("Second", code=SPOILED[0])), "Go would store a wrong value")):
            with self.subTest(tool=tool, reason=reason):
                self.runs, self.faults = [], {(tool, "Second"): fault}
                with self.assertRaisesRegex(ValueError, reason) as caught:
                    self.build()
                self.assertNotIn("someone", str(caught.exception))
                self.assertIn((ASSEMBLER, "First"), self.runs)  # The first script had passed by then
                self.assertEqual(self.published(), EARLIER)

    def test_a_tool_that_hangs_or_writes_nothing_gets_another_try(self):
        """Both happened to the stock tools on a busy PC."""
        for tool, file in ((COMPILER, "First.pas"), (ASSEMBLER, "First.pex")):
            for hangs in (True, False):
                with self.subTest(tool=tool, hangs=hangs):
                    self.runs = []

                    def stumbles(folder):
                        del self.faults[tool, "First"]  # Only this time
                        if hangs:
                            (folder / file).write_bytes(b"half a file")
                            raise subprocess.TimeoutExpired([tool], build.LIMIT)
                        return 0, ""

                    self.faults[tool, "First"] = stumbles
                    self.assertEqual(self.build("First")["First"].name, "First")
                    self.assertEqual(self.runs.count((tool, "First")), 2)

    def test_a_mistake_that_a_tool_names_is_final(self):
        self.faults[COMPILER, "First"] = lambda folder: (1, "First.psc(3,9): variable nothing is undefined")
        with self.assertRaisesRegex(ValueError, "nothing is undefined"):
            self.build("First")
        self.assertEqual(self.runs, [(COMPILER, "First")])

    def test_unusable_scripts_are_refused_before_any_tool_runs(self):
        (self.game / "Data" / "Source" / "Scripts" / "Stock.psc").touch()
        self.source("Stock", "Scriptname Stock\n")
        self.source("Big", "Scriptname Big\nInt a = 2147483648\n")
        self.source("Curly", "Scriptname Curly\n; the smith\u2019s iron\n")
        self.source("Caf\u00e9", "Scriptname Cafe\n")
        for name, reason in (
                ("Stock", "Stock would replace a stock script"), ("Missing", "unknown script Missing"),
                ("Caf\u00e9", "unknown script"), ("../sources/First", "unknown script"),
                ("", "unknown script"), ("C:\\Users\\someone\\First", "^unknown script First$"),
                ("Big", r"Big\.psc:2: 2147483648 does not fit"), ("Curly", r"Curly\.psc:2: use plain ASCII")):
            with self.subTest(name), self.assertRaisesRegex(ValueError, reason):
                self.build("First", name)
        self.assertEqual(self.runs, [])
        self.assertEqual(self.published(), EARLIER)

    def test_a_missing_tool_is_named_before_anything_is_written(self):
        for path in INSTALLED:
            file = self.game / path
            file.unlink()
            with self.subTest(path), self.assertRaisesRegex(ValueError, f"missing installed .* {file.name}$"):
                build.build_scripts(["First"], self.root / "new", sources=self.sources, game=self.game)
            file.touch()
        self.assertEqual(self.runs, [])
        self.assertFalse((self.root / "new").exists())

    def test_the_game_folder_is_never_an_output(self):
        for folder in (self.game, self.game / "Data" / "Scripts", self.sources / ".." / "game" / "Data"):
            with self.subTest(folder), self.assertRaisesRegex(ValueError, "game folder"):
                build.build_scripts(["First"], folder, sources=self.sources, game=self.game)
        self.assertEqual(self.runs, [])
        self.assertFalse((self.game / "Data" / "Scripts").exists())

    def blocking(self, *moves):
        """Refuse these moves, given as (file, how many times it was moved before)."""
        replace, seen = Path.replace, []

        def move(path, target):
            file = Path(target).name
            seen.append(file)
            if (file, seen.count(file) - 1) in moves:
                raise PermissionError(13, "Permission denied", str(path), None, str(target))
            return replace(path, target)
        return patch.object(Path, "replace", move)

    def test_one_file_that_cannot_be_replaced_brings_the_others_back(self):
        self.source("New", "Scriptname New\n")
        with self.blocking(("Second.pex", 0)):
            with self.assertRaisesRegex(ValueError, r"^could not replace Second\.pex: Permission denied$"):
                self.build("First", "New", "Second")
        self.assertEqual(self.published(), EARLIER)

    def test_a_file_that_cannot_be_put_back_is_named_and_does_not_stop_the_others(self):
        self.source("Third", "Scriptname Third\n")
        with self.blocking(("Third.pex", 0), ("First.pex", 1)):
            with self.assertRaisesRegex(ValueError, r"^could not replace Third.* Not put back: First\.pex$"):
                self.build("First", "Second", "Third")
        files = self.published()
        self.assertEqual(pex.read(files.pop("First.pex")).name, "First")
        self.assertEqual(files, {"Second.pex": EARLIER["Second.pex"]})

    def test_ctrl_c_during_publishing_brings_the_earlier_files_back(self):
        with self.blocking(("Second.pex", 0)), patch.object(build, "PATIENCE", 10):
            with patch.object(build.time, "sleep", side_effect=KeyboardInterrupt):
                self.assertRaises(KeyboardInterrupt, self.build)
        self.assertEqual(self.published(), EARLIER)

    def test_a_file_in_use_for_a_moment_is_replaced_after_all(self):
        with self.blocking(("First.pex", 0), ("Second.pex", 0), ("Second.pex", 1)):
            with patch.object(build, "PATIENCE", 10):
                self.build()
        self.assertEqual({pex.read(data).name for data in self.published().values()}, {"First", "Second"})

    def test_two_builds_into_one_folder_never_leave_a_mixture(self):
        replace, sleep, waiting = Path.replace, time.sleep, threading.Event()
        rival = threading.Thread(target=self.build, name="rival")

        def move(path, target):
            """Halfway through the first build, let a second one go as far as it can."""
            if threading.current_thread() is not rival and Path(target).name == "Second.pex":
                rival.start()
                while rival.is_alive() and not waiting.wait(0.01):
                    pass
            return replace(path, target)

        def pause(seconds):
            waiting.set()
            sleep(seconds)

        with (patch.object(build, "PATIENCE", 10), patch.object(Path, "replace", move),
              patch.object(build.time, "sleep", pause)):
            self.build()
            rival.join()
        self.assertEqual([pex.read(data).doc for data in self.published().values()], ["rival", "rival"])

    def test_a_build_gives_up_if_another_one_never_finishes_publishing(self):
        lock = self.output / "publishing.lock"
        lock.touch()
        with self.assertRaisesRegex(ValueError, r"File exists: '.*publishing\.lock'$"):
            self.build()
        lock.unlink()
        self.assertEqual(self.published(), EARLIER)

    def test_an_error_from_windows_names_the_file_but_no_folder(self):
        denied = PermissionError(13, "Access is denied", "C:\\Users\\someone\\my mods\\output")
        with patch.object(Path, "mkdir", side_effect=denied):
            with self.assertRaisesRegex(ValueError, r"^\[Errno 13\] Access is denied: 'output'$"):
                self.build()

    @unittest.skipUnless(os.name == "nt", "other systems let an open file be replaced")
    def test_a_file_held_open_by_another_program_changes_nothing(self):
        with open(self.output / "Second.pex", "rb"):
            with self.assertRaisesRegex(ValueError, r"^could not replace Second\.pex: "):
                self.build()
        self.assertEqual(self.published(), EARLIER)

    def test_errors_keep_the_line_and_message_but_drop_folders(self):
        local, shared = "C:\\Users\\someone\\my mods\\", "\\\\server\\people\\someone\\"
        for tool, output, expected in (
                (COMPILER, ["Starting 1 compile threads for 1 files...", 'Compiling "First"...',
                            local + "First.psc(3,9): variable nothing is undefined",
                            shared + "First.psc(4,0): no viable alternative at input '\\\\r\\\\n'",
                            f"No output generated for {local}First.psc, compilation failed."],
                 ["First.psc(3,9): variable nothing is undefined",
                  "First.psc(4,0): no viable alternative at input '\\\\r\\\\n'"]),
                (ASSEMBLER, ["Starting assembly of First",
                             "First.pas(37) : fatal: Error while reading from store", "Assembly failed"],
                 ["First.pas(37) : fatal: Error while reading from store"]),
                (COMPILER, ["Unhandled Exception: Access to the path 'C:/Users/someone/First.pas' is denied.",
                            "   at PCompiler.Main()"],
                 ["Unhandled Exception: Access to the path 'First.pas' is denied.",
                  "   at PCompiler.Main()"]),
                (COMPILER, [], [])):
            self.faults = {(tool, "First"): lambda folder: (4294967295, "\n".join(output))}
            with self.subTest(expected), self.assertRaises(ValueError) as caught:
                self.build()
            title, *rows = str(caught.exception).splitlines()
            missing = "First.pas" if tool == COMPILER else "First.pex"
            self.assertEqual(title, f"{tool} could not make {missing} (code 4294967295)")
            self.assertEqual(rows, expected)

    def test_a_long_list_of_errors_is_cut_short(self):
        rows = [f"First.psc({n},0): mistake" for n in range(500)]
        self.faults[COMPILER, "First"] = lambda folder: (1, "\n".join(rows))
        with self.assertRaises(ValueError) as caught:
            self.build()
        self.assertEqual(str(caught.exception).splitlines()[1:], rows[:20])

    def test_relative_folders_work_although_the_tools_run_elsewhere(self):
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(self.root)
        with patch.object(build, "installed_game", side_effect=OSError("not registered")):  # Nor is it needed
            build.build_scripts(["First"], "output", sources="sources", game="game")
        self.assertNotEqual(self.published()["First.pex"], EARLIER["First.pex"])

    def test_a_script_named_twice_is_built_once_and_a_new_folder_is_made(self):
        output = self.output
        self.output = output / "new" / "folder"
        self.assertEqual(list(self.build("first", "First")), ["First"])
        self.assertEqual(self.runs, [(COMPILER, "First"), (ASSEMBLER, "First")])
        self.assertEqual(list(self.published()), ["First.pex"])


class CommandTests(unittest.TestCase):
    def run_main(self, *arguments, **result):
        out, err = StringIO(), StringIO()
        with (patch.object(sys, "argv", ["compile.py", *arguments]), redirect_stdout(out),
              redirect_stderr(err), patch.object(build, "build_scripts", **result) as called):
            try:
                build.main()
            except SystemExit as stop:
                return called.call_args, stop.code, err.getvalue()
        return called.call_args, 0, out.getvalue()

    def test_all_scripts_are_built_unless_some_are_named(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(build, "SOURCES", Path(folder)):
            for name in ("Second.psc", "First.psc", "notes.txt"):
                (Path(folder) / name).touch()
            call, code, text = self.run_main(return_value={"First": None, "Second": None})
            self.assertEqual((call.args, code), ((["First", "Second"], build.ROOT / "build" / "scripts"), 0))
            self.assertIn("Compiled 2 scripts", text)
            call, _, _ = self.run_main("Second", "--output", "elsewhere", return_value={"Second": None})
            self.assertEqual(call.args, (["Second"], Path("elsewhere")))

    def test_the_scripts_of_this_repository_are_the_default(self):
        self.assertTrue((build.SOURCES / "SIBranch.psc").is_file())

    def test_a_failure_ends_with_its_message(self):
        _, code, text = self.run_main(side_effect=ValueError("unknown script Frist"))
        self.assertEqual(code, 2)
        self.assertIn("error: unknown script Frist", text)

    def test_the_module_starts_both_as_a_file_and_by_name(self):
        for start in ([str(Path(build.__file__))], ["-m", "integration.compile"]):
            done = subprocess.run([sys.executable, "-B", *start, "--help"], cwd=build.ROOT,
                                  capture_output=True, text=True)
            self.assertEqual((done.returncode, done.stderr), (0, ""))
            self.assertIn("--output", done.stdout)


@unittest.skipUnless(creation_kit(), "the Skyrim SE Creation Kit is not installed")
class InstalledCompilerTests(unittest.TestCase):
    def test_a_small_script_compiles_and_decodes(self):
        source = """Scriptname SIZCheck extends Quest
{Sold 99999999999 of them.}
Int lowest = -2147483648 ; 99999999999
;/ 99999999999
99999999999 /; Int every = 0xFFFFFFFF
Float half = -0.5
String text = "99999999999"
Int Property Fee = 7 Auto
Int Function Twice(Int n) Global
    Return n * 2
EndFunction
"""
        run = subprocess.run

        def guarded(args, **options):
            """Without this setting Windows would offer to install an old .NET, so never start the tool."""
            self.assertEqual(runtimes(options["env"]), ["v4.0.30319"])
            return run(args, **options)

        with tempfile.TemporaryDirectory() as folder, patch.object(build.subprocess, "run", guarded):
            root = Path(folder)
            (root / "SIZCheck.psc").write_text(source, encoding="ascii")
            script = build.build_scripts(["SIZCheck"], root / "output", sources=root)["SIZCheck"]
            data = (root / "output" / "SIZCheck.pex").read_bytes()
        self.assertEqual(pex.read(data), script)
        self.assertEqual((script.name, script.parent), ("SIZCheck", "Quest"))
        self.assertEqual(script.doc, "Sold 99999999999 of them.")
        self.assertEqual({key: row.initial for key, row in script.variables.items()},
                         {"lowest": -2**31, "every": -1, "half": -0.5, "text": "99999999999", "::fee_var": 7})
        self.assertEqual(script.properties["fee"].variable, "::Fee_var")
        twice = script.function("Twice")
        self.assertEqual((twice.result, twice.params, twice.is_global), ("Int", [("n", "Int")], True))
        self.assertEqual([op for op, _ in twice.code], ["imul", "return"])
        self.assertEqual((script.source, script.user, script.computer, script.compiled),
                         ("SIZCheck.psc", build.AUTHOR, build.COMPUTER, 0))


if __name__ == "__main__":
    unittest.main()
