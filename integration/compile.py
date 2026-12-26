"""Compile the scripts in integration/scripts with the installed Creation Kit.

The stock compiler asks for an old .NET runtime. Started directly, it makes Windows offer
to install one, once per attempt, so always go through this module. It selects the .NET 4
already present, for the child process only, and changes no machine setting. Before the
assembly step it replaces the compiler's record of user, computer and path.
"""

import argparse
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time

if __package__:
    from . import pex
    from .build_counter import installed_game
else:
    import pex
    from build_counter import installed_game


ROOT = Path(__file__).resolve().parents[1]
SOURCES = Path(__file__).resolve().with_name("scripts")
AUTHOR, COMPUTER = "Skyrim Industry", "local"
PATIENCE = 5  # Seconds to wait for a file that another program or build is using
TRIES, LIMIT = 3, 40  # A stock tool needs about a second. On a busy PC it sometimes hangs or writes nothing
# Enough of the language to find its numbers. Comments, documentation, text and names
# come first, so digits inside them are not numbers. As in the stock compiler, a minus
# sign belongs to a number only when it touches the first digit.
TOKEN = re.compile(r'''
    ;/.*?/; | ;[^\n]* | \{[^}]*\} | "(?:\\[^\n]|[^"\\\n])*" | [a-z_]\w*
    | (?P<hexadecimal>0x[0-9a-f]+) | (?P<fraction>-?\d+\.\d+) | (?P<whole>-?\d+)
    ''', re.VERBOSE | re.IGNORECASE | re.DOTALL)
# The folders of a path that starts at a drive or a network share, up to the file name.
FOLDER = re.compile(r'(?:\b[a-z]:|\\\\[^\\/\s]+[\\/]+[^\\/:*?"<>|\r\n]+)[\\/]+(?:[^\\/:*?"<>|\r\n]+[\\/]+)*',
                    re.IGNORECASE)


def public_assembly(raw, source):
    """Keep the compiled code and replace the private header above it."""
    header = re.match(rb"\.info\s.*?^(?=\.endInfo\s+\S)", raw, re.DOTALL | re.MULTILINE)
    if not header:
        raise ValueError("unrecognized Papyrus assembly header")
    return (f'.info\r\n  .source "{source}"\r\n  .modifyTime 0\r\n  .compileTime 0\r\n'
            f'  .user "{AUTHOR}"\r\n  .computer "{COMPUTER}"\r\n').encode("ascii") + raw[header.end():]


def check_literals(text, name):
    """Refuse a number that the compiler would change without a word.

    It cuts a whole number down to 32 bits and turns a huge fraction into infinity.
    Hexadecimal may use all 32 bits, so 0xFFFFFFFF is -1.
    """
    for match in TOKEN.finditer(text):
        number, kind = match.group(), match.lastgroup
        if kind == "whole":
            fits = -2**31 <= int(number) < 2**31
        elif kind == "hexadecimal":
            fits = int(number, 16) < 2**32
        else:
            fits = kind is None or abs(float(number)) < 2**128 - 2**103
        if not fits:
            line = text.count("\n", 0, match.start()) + 1
            raise ValueError(f"{name}:{line}: {number} does not fit in a script number")


def _run(tool, *args, makes):
    """Run one stock tool out of sight. It has to report success and write the expected file.

    If it hangs, or claims success without the file, it gets another try. A mistake that it names does not.
    """
    work = makes.parent
    env = dict(os.environ, TEMP=str(work), TMP=str(work))
    env.pop("COMPLUS_VERSION", None)  # Python's spelling of a value set outside, which would win over ours
    env["COMPLUS_Version"] = "v4.0.30319"
    for left in reversed(range(TRIES)):
        makes.unlink(missing_ok=True)
        try:
            done = subprocess.run([str(tool), *map(str, args)], cwd=work, env=env, text=True, errors="replace",
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                  creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), timeout=LIMIT)
        except subprocess.TimeoutExpired as error:
            if left:
                continue
            raise ValueError(f"{tool.stem} hung {TRIES} times without {makes.name}") from error
        except OSError as error:
            raise ValueError(f"{tool.stem} did not start: {error.strerror}") from error
        if not done.returncode and makes.is_file():
            return
        if done.returncode:
            break
    rows = done.stdout.splitlines()
    rows = [row for row in rows if ".psc(" in row or ".pas(" in row] or rows
    report = "\n".join([f"{tool.stem} could not make {makes.name} (code {done.returncode})", *rows[:20]])
    raise ValueError(FOLDER.sub("", report))


def _check(name, folder, imports):
    """Refuse a script that is missing, hides a stock one or holds something the compiler would change."""
    source = folder / f"{name}.psc"
    if not re.fullmatch(r"\w+", name, re.ASCII) or not source.is_file():
        raise ValueError(f"unknown script {FOLDER.sub('', name)}")
    if (imports / source.name).exists():
        raise ValueError(f"{name} would replace a stock script")
    try:
        check_literals(source.read_bytes().decode("ascii"), source.name)
    except UnicodeDecodeError as error:
        line = error.object.count(b"\n", 0, error.start) + 1
        raise ValueError(f"{source.name}:{line}: use plain ASCII characters only") from error


def _insist(action, *args):
    """Try for a few seconds. Windows refuses while another program or build is using the file."""
    limit = time.monotonic() + PATIENCE
    while True:
        try:
            return action(*args)
        except (FileExistsError, PermissionError):
            if time.monotonic() >= limit:
                raise
            time.sleep(0.02)


def _publish(work, output, names):
    """Replace every output file, or put the earlier ones back if one cannot be replaced.

    Only one build at a time can create the lock file, so two never leave a mixture. Windows
    deletes that file when it closes, even after a crash.
    """
    lock, undo, stuck = output / "publishing.lock", {}, []
    handle = _insist(os.open, lock, os.O_CREAT | os.O_EXCL | getattr(os, "O_TEMPORARY", 0))
    try:
        for name in names:
            target, earlier = output / f"{name}.pex", work / f"{name}.earlier"
            if target.exists():
                shutil.copy2(target, earlier)
            _insist((work / f"{name}.pex").replace, target)
            undo[target.name] = (earlier.replace, target) if earlier.exists() else (target.unlink,)
    except BaseException as error:  # Ctrl+C as well
        for file, action in undo.items():
            try:
                _insist(*action)
            except OSError:
                stuck.append(file)
        if not isinstance(error, OSError):
            raise
        rest = f". Not put back: {', '.join(stuck)}" if stuck else ""
        raise ValueError(f"could not replace {name}.pex: {error.strerror}{rest}") from error
    finally:
        os.close(handle)
        if os.name != "nt":
            lock.unlink()


def _build(names, output, sources, game):
    """Do the work of build_scripts. Errors from Windows still name folders here."""
    if game in (output, *output.parents):
        raise ValueError("refusing to write into the game folder")
    tools, imports = game / "Papyrus Compiler", game / "Data" / "Source" / "Scripts"
    compiler, assembler = tools / "PapyrusCompiler.exe", tools / "PapyrusAssembler.exe"
    flags = imports / "TESV_Papyrus_Flags.flg"
    for file in (compiler, assembler, flags, imports / "Quest.psc"):
        if not file.is_file():
            raise ValueError(f"missing installed Creation Kit file {file.name}")
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output, ignore_cleanup_errors=True) as scratch:
        work, built = Path(scratch), {}
        for file in sources.glob("*.psc"):  # All copied first, so an edit during the build cannot slip in
            shutil.copyfile(file, work / file.name)
        for name in names:
            _check(name, work, imports)
        for name in names:
            source, assembly, compiled = (work / f"{name}{end}" for end in (".psc", ".pas", ".pex"))
            _run(compiler, source, f"-i={work};{imports}", f"-f={flags}", f"-o={work}", "-asmonly",
                 makes=assembly)
            assembly.write_bytes(public_assembly(assembly.read_bytes(), source.name))
            _run(assembler, name, makes=compiled)
            try:
                script = pex.read(compiled.read_bytes())
            except ValueError as error:
                raise ValueError(f"{compiled.name}: {error}") from error
            header = (script.source, script.user, script.computer, script.compiled)
            if script.name.lower() != name.lower() or header != (source.name, AUTHOR, COMPUTER, 0):
                raise ValueError(f"unexpected name or private data in {compiled.name}")
            for function, array in pex.spoiled(script):  # The compiler says nothing about it
                raise ValueError(f"{name}.{function} would store a wrong value in {array}. Work out the place between"
                                 " the brackets in a line of its own")
            built[name] = script
        _publish(work, output, names)
    return built


def build_scripts(names, output, *, sources=SOURCES, game=None):
    """Compile, clean and check every named script before publishing any of them.

    Returns the decoded scripts by name. A failure raises ValueError with a message that names
    no folder, and leaves earlier output untouched.
    """
    try:
        # Not resolve(). While another process creates a folder, it can return a \\?\ path, which the compiler refuses
        output, sources, game = (Path(os.path.abspath(path)) for path in (output, sources, game or installed_game()))
        return _build(list({name.lower(): name for name in names}.values()), output, sources, game)
    except OSError as error:
        raise ValueError(FOLDER.sub("", str(error))) from error


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scripts", nargs="*", help="script names (default: all)")
    parser.add_argument("--output", type=Path, default=ROOT / "build" / "scripts")
    args = parser.parse_args()
    names = args.scripts or sorted(p.stem for p in SOURCES.glob("*.psc"))
    try:
        built = build_scripts(names, args.output)
    except ValueError as error:
        parser.error(str(error))
    print(f"Compiled {len(built)} scripts. No game files changed.")


if __name__ == "__main__":
    main()
