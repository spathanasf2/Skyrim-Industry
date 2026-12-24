"""Offline forecasts, day-by-day consequences and local HTML delivery."""

import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from town import ROUTES
from town_trial import comparisons, render, write_report


class TownTrialTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = comparisons()
        cls.trials = cls.data["trials"]
        cls.page = render(cls.data)

    def test_joint_case_and_no_repayment_on_a_closed_road(self):
        before, after = self.trials[0]["pairs"]["local"]
        self.assertEqual((before["swords"], after["swords"]), (15, 145))
        self.assertEqual((before["days"][4]["shift_cash"], before["days"][4]["shift_claim"]),
                         (300, 200))
        self.assertEqual(after["days"][4]["refunded"], 200)
        open_road, closed = self.trials[-1]["pairs"]["local"]
        self.assertEqual(open_road, after)
        self.assertEqual((closed["debt"], closed["purse"]), (200, 200))

    def test_prior_imports_cut_the_mines_next_sale_price(self):
        trial = self.trials[2]
        local, unused = trial["pairs"]["local"]
        self.assertEqual(local, unused)
        squeezed, covered = trial["pairs"]["wagon"]
        self.assertEqual(local["days"][3]["receipts"], 200)
        self.assertEqual(squeezed["days"][3]["receipts"], 150)
        self.assertEqual(squeezed["days"][4]["shift_claim"], 350)
        self.assertEqual((squeezed["swords"], covered["swords"]), (40, 150))
        self.assertEqual((covered["advanced"], covered["repaid"]), (50, 50))
        self.assertEqual(covered["days"][4]["refunded"], 50)

    def test_daily_totals_and_payment_sources(self):
        self.assertEqual(len(self.trials), 7)
        for trial in self.trials:
            self.assertEqual(tuple(trial["pairs"]), ROUTES)
            for route, pair in trial["pairs"].items():
                for run in pair:
                    with self.subTest(trial=trial["title"], route=route):
                        sold = debt = 0
                        for d in run["days"]:
                            sold += d["sold"] + d.get("rival_sold", 0)
                            self.assertEqual(d["total"], sold)
                            self.assertEqual(d["backlog"] + sold, 5 * d["day"])
                            self.assertLessEqual(d["refunded"], d["receipts"])
                            debt += d.get("advanced", 0) - d["refunded"]
                            self.assertEqual(d["advance_due"], debt)
                        self.assertEqual((sold, debt), (run["swords"], run["debt"]))
        waived, paid = self.trials[5]["pairs"]["local"]
        self.assertEqual((waived["equity"], paid["equity"]), (-160, 120))
        self.assertEqual(paid["days"][-1]["fees"], 280)

    def test_local_only_and_refuse_unrelated_files(self):
        raw = self.page.split('id="data">')[1].split("</script>")[0]
        self.assertEqual(json.loads(raw), self.data)
        self.assertIn(r"\u003c/script>", render({"title": "</script>"}))
        for phrase in ("http://", "https://", "<script src", "<!-- DATA -->", "fetch("):
            self.assertNotIn(phrase, self.page)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "existing.html"
            path.write_text("untouched", encoding="utf-8")
            for target in (path, root / "town.txt"):
                with self.assertRaises(ValueError):
                    write_report(target)
            self.assertEqual(path.read_text(encoding="utf-8"), "untouched")

    @unittest.skipUnless(shutil.which("node"), "optional Node.js command-line report check")
    def test_all_decisions_markets_dates_and_reset(self):
        check = Path(__file__).with_name("check_town.js")
        result = subprocess.run(["node", str(check)], input=self.page, encoding="utf-8",
                                capture_output=True, timeout=20)
        self.assertEqual(result.returncode, 0, result.stderr[:1200])
        self.assertEqual(int(result.stdout), len(self.trials) * len(ROUTES) * 30)
