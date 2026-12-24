"""Synthetic toolchain failures. No game, binaries or game data required."""

import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from integration import build_counter as builder


class BuildTests(unittest.TestCase):
    def test_normalize_private_metadata_without_changing_assembly(self):
        body = b'.endInfo\r\n.objectTable\r\n  .object Example Quest\r\n'
        raw = b'.info\r\n  .source "private/path"\r\n  .computer "machine"\r\n' + body
        public = builder.public_assembly(raw)
        self.assertTrue(public.endswith(body))
        self.assertNotIn(b"private", public)
        self.assertNotIn(b"machine", public)
        self.assertEqual(public, builder.public_assembly(public))
        for invalid in (b"", body, b".info\n", b".info\n.endInfo"):
            with self.assertRaises(ValueError):
                builder.public_assembly(invalid)

    def test_missing_tools_and_failed_assembly_preserve_previous_build(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            game = root / "game"
            output = root / "build" / "counter_game" / "Data" / "Scripts" / builder.OUTPUT.name
            output.parent.mkdir(parents=True)
            output.write_bytes(b"previous")
            with patch.object(builder, "OUTPUT", output), patch.object(builder.subprocess, "run") as run:
                with self.assertRaisesRegex(ValueError, "missing installed"):
                    builder.build(game)
                run.assert_not_called()
                for path in ("Papyrus Compiler/PapyrusCompiler.exe", "Papyrus Compiler/PapyrusAssembler.exe",
                             "Data/Source/Scripts/TESV_Papyrus_Flags.flg", "Data/Source/Scripts/Quest.psc"):
                    file = game / path
                    file.parent.mkdir(parents=True, exist_ok=True)
                    file.touch()

                def fake_tool(args, *, cwd, env, check):
                    self.assertEqual(cwd.parent, root / "build" / "counter_game")
                    self.assertIsNot(env, os.environ)
                    self.assertEqual((env["TEMP"], env["TMP"]), (str(cwd), str(cwd)))
                    self.assertTrue(check)
                    assembly = cwd / "SICounterScript.pas"
                    if args[0].name == "PapyrusCompiler.exe":
                        self.assertIn("-asmonly", args)
                        assembly.write_bytes(b".info\n.user private\n.endInfo\n.objectTable")
                    else:
                        self.assertNotIn(b"private", assembly.read_bytes())
                        (cwd / output.name).write_bytes(bytes.fromhex("fa57c0de 0302 0001"))

                run.side_effect = fake_tool
                with self.assertRaisesRegex(ValueError, "truncated"):
                    builder.build(game)
                self.assertEqual(run.call_count, 2)
                self.assertEqual(output.read_bytes(), b"previous")
                self.assertEqual(list(output.parents[2].iterdir()), [output.parents[1]])
