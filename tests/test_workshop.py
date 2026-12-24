"""Cross-check the standalone decision tables against the accounting experiments."""

import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from workshop import decisions, render, write_report


class WorkshopTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = decisions()
        cls.page = render(cls.data)

    def test_boundary_cases_and_tradeoffs(self):
        owner = self.data["owner"]
        self.assertEqual((owner["none"][110]["paid"], owner["none"][111]["paid"]), (400, 0))
        self.assertEqual(owner["recall"][300]["paid"], 400)
        self.assertEqual(owner["capital"][300]["capital"], 290)
        self.assertEqual(owner["default"][300]["equity"], -190)
        transit = self.data["transfer"]["bridge"]
        self.assertEqual((transit[3]["seller"], transit[4]["seller"]), (195, 0))
        self.assertEqual(self.data["trades"]["wagon"]["change"], 150)
        self.assertEqual(self.data["spot"]["outcompeted"]["player_profit"], -5)
        self.assertEqual(self.data["freight"]["00thin"][10]["due"], 100)
        self.assertEqual(self.data["freight"]["01full"][10]["lost"], 5)
        rows = self.data["timber"]
        self.assertEqual([rows[k][8]["swords"] for k in ("00", "10", "11")], [135, 150, 140])
        self.assertEqual(rows["10"][0]["supports"], 0)

    def test_standalone_page_and_escaped_payload(self):
        raw = self.page.split('id="data">')[1].split("</script>")[0]
        self.assertEqual(json.loads(raw), self.data)
        for ref in ("http://", "https://", "<script src", "fetch(", "<!-- DATA -->"):
            self.assertNotIn(ref, self.page)
        self.assertIn(r"\u003c/script>", render({"test": "</script>"}))
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "unrelated.html"
            file.write_text("preserve", encoding="utf-8")
            with self.assertRaises(ValueError):
                write_report(file)
            self.assertEqual(file.read_text(encoding="utf-8"), "preserve")

    @unittest.skipUnless(shutil.which("node"), "optional Node.js command-line report check")
    def test_controls_and_resets(self):
        check = Path(__file__).with_name("check_workshop.js")
        result = subprocess.run(["node", str(check)], input=self.page, encoding="utf-8",
                                capture_output=True, timeout=20)
        self.assertEqual(result.returncode, 0, result.stderr[:1200])
        self.assertEqual(int(result.stdout), 4*511 + 2*195 + 6*3 + 2*2*3*11 + 4*9)
