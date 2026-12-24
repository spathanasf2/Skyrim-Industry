"""Build the local SICounter Papyrus script with the installed Skyrim SE Creation Kit."""

import argparse
from io import BytesIO
import os
from pathlib import Path
import struct
import subprocess
import tempfile


SOURCE = Path(__file__).resolve().with_name("SICounterScript.psc")
ROOT = SOURCE.parents[1]
OUTPUT = ROOT / "build" / "counter_game" / "Data" / "Scripts" / SOURCE.with_suffix(".pex").name


def installed_game():
    if os.name != "nt":
        raise ValueError("the Creation Kit command-line tools require Windows")
    import winreg
    key = r"SOFTWARE\Bethesda Softworks\Skyrim Special Edition"
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key, 0,
                            winreg.KEY_READ | winreg.KEY_WOW64_32KEY) as handle:
            return Path(winreg.QueryValueEx(handle, "Installed Path")[0])
    except FileNotFoundError as error:
        raise ValueError("Skyrim Special Edition is not registered on this PC") from error


def public_assembly(raw):
    """Replace the compiler's path, user, machine and timestamps before assembly."""
    header, marker, code = raw.partition(b".endInfo")
    if not marker or not header.startswith(b".info") or not code.strip():
        raise ValueError("unrecognized Papyrus assembly header")
    return (b'.info\r\n  .source "SICounterScript.psc"\r\n  .modifyTime 0\r\n'
            b'  .compileTime 0\r\n  .user "Codex"\r\n  .computer "local"\r\n'
            + marker + code)


def validate_pex(data):
    """Check this build's Skyrim PEX header, symbols, debug entries and object extent."""
    stream = BytesIO(data)

    def read(size):
        block = stream.read(size)
        if len(block) != size:
            raise ValueError("truncated counter bytecode")
        return block

    def number(size=2):
        return int.from_bytes(read(size), "big")

    def string():
        return read(number())

    if (read(8) != bytes.fromhex("fa57c0de 0302 0001") or number(8) != 0
            or (string(), string(), string()) != (b"SICounterScript.psc", b"Codex", b"local")):
        raise ValueError("unexpected PEX version or private compiler metadata")
    symbols = [string() for _ in range(number())]

    def symbol():
        index = number()
        if index >= len(symbols):
            raise ValueError("invalid counter symbol")
        return symbols[index]

    if number(1) != 1 or number(8) != 0:
        raise ValueError("expected normalized debug information")
    found = False
    for _ in range(number()):
        name, state, method, kind, lines = symbol(), symbol(), symbol(), number(1), number()
        if (name, state, method, kind) == (b"SICounterScript", b"", b"OpenCounter", 0) and lines:
            found = True
        read(2 * lines)
    read(3 * number())  # User flag definitions
    if not found or number() != 1 or symbol() != b"SICounterScript":
        raise ValueError("missing counter entry point or incorrect PEX object")
    # The object size includes the four-byte size field itself.
    expected_size = len(data) - stream.tell()
    if number(4) != expected_size or symbol() != b"Quest":
        raise ValueError("missing counter entry point or incorrect PEX object")
    required = {b"RemoveItem", b"GetItemCount", b"GetCurrentGameTime", b"SICounter.esp",
                b"vault", b"claim", b"postedDay", b"PlaceAtMe", b"GetFormFromFile"}
    if not required.issubset(symbols) or b"AddItem" in symbols:
        raise ValueError("unexpected inventory or clock symbols")
    try:
        return _decode_counter(symbols, stream.read())
    except (IndexError, TypeError, struct.error) as error:
        raise ValueError("invalid counter instructions") from error


class Identifier(str):
    """Distinguish a register or method name from literal text."""


def _decode_counter(symbols, body):
    stream = BytesIO(body)

    def number(size=2):
        raw = stream.read(size)
        if len(raw) != size:
            raise ValueError("truncated counter code")
        return int.from_bytes(raw, "big")

    def symbol():
        return symbols[number()].decode()

    def value():
        readers = (lambda: None, lambda: Identifier(symbol()), symbol,
                   lambda: struct.unpack(">i", stream.read(4))[0],
                   lambda: struct.unpack(">f", stream.read(4))[0], lambda: bool(number(1)))
        return readers[number(1)]()

    stream.read(8)  # doc string, flags, initial state
    fields = {}
    for _ in range(number()):
        name = symbol()
        stream.read(6)  # type, flags
        fields[name] = value()
    if number() != 0 or number() != 1 or symbol() != "":
        raise ValueError("expected a quest with no properties and one default state")
    for _ in range(number()):
        name = symbol()
        stream.read(9)  # result type, doc string, flags
        stream.read(4 * number())  # parameters
        stream.read(4 * number())  # locals
        code = []
        for _ in range(number()):
            op = number(1)
            if op not in (1, 3, 10, 13, 14, 15, 16, 18, 19, 20, 21, 22, 23, 25, 26, 27):
                raise ValueError("unexpected instruction in counter script")
            arity = {10: 2, 13: 2, 14: 2, 20: 1, 21: 2, 22: 2, 26: 1}.get(op, 3)
            args = [value() for _ in range(arity)]
            if op in (23, 25):  # method and static calls have trailing arguments
                args.extend(value() for _ in range(value()))
            code.append((op, args))
        if name == "OpenCounter":
            calls = [args[0] if op == 23 else args[1] for op, args in code if op in (23, 25)]
            if (set(fields) != {"vault", "claim", "postedDay", "halted", "busy", "vaultCreated"}
                    or calls.count("RemoveItem") != 2 or calls.count("PlaceAtMe") != 1
                    or calls.count("Show") != 1 or calls.count("GetItemCount") < 4):
                raise ValueError("unexpected counter code")
            for pc, (opcode, operands) in enumerate(code):
                if opcode in (20, 21, 22) and not 0 <= pc + operands[-1] <= len(code):
                    raise ValueError("invalid jump in counter code")
            return fields, code
    raise ValueError("no compiled OpenCounter")


def build(game):
    tools = game / "Papyrus Compiler"
    imports = game / "Data" / "Source" / "Scripts"
    flags = imports / "TESV_Papyrus_Flags.flg"
    compiler, assembler = tools / "PapyrusCompiler.exe", tools / "PapyrusAssembler.exe"
    for file in (compiler, assembler, flags, imports / "Quest.psc"):
        if not file.is_file():
            raise ValueError(f"missing installed Creation Kit file {file.name}")
    if OUTPUT.resolve() != OUTPUT:
        raise ValueError("refusing a redirected build path")
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=OUTPUT.parents[2]) as scratch:
        work = Path(scratch)
        # The stock compiler targets an older CLR. Select installed .NET 4 only
        # in the child process. No machine settings or game files are changed.
        env = dict(os.environ, TEMP=scratch, TMP=scratch)
        env.pop("COMPLUS_VERSION", None)  # Python's spelling of an outside value, which would win
        env["COMPLUS_Version"] = "v4.0.30319"
        subprocess.run([compiler, SOURCE, f"-i={SOURCE.parent};{imports}", f"-f={flags}",
                        f"-o={work}", "-asmonly"], cwd=work, env=env, check=True)
        assembly = work / SOURCE.with_suffix(".pas").name
        assembly.write_bytes(public_assembly(assembly.read_bytes()))
        subprocess.run([assembler, SOURCE.stem], cwd=work, env=env, check=True)
        bytecode = work / OUTPUT.name
        validate_pex(bytecode.read_bytes())
        bytecode.replace(OUTPUT)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, help="Skyrim SE directory (default: installed path)")
    args = parser.parse_args()
    try:
        build((args.game or installed_game()).resolve())
    except (OSError, subprocess.CalledProcessError, ValueError) as error:
        parser.error(str(error))
    print(f"Checked {OUTPUT.relative_to(ROOT)}. No game files changed.")


if __name__ == "__main__":
    main()
