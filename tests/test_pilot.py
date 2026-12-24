"""Check each trial against the same economic model and exercise the local report."""

import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from logistics import dispatch
from payday import Payday
from pilot import CASES, comparison, month, prepare, render, summary, write_page


def vault_change(row):
    """Net coin that the day's listed transfers moved into the vault."""
    moves = [move for _, _, transfers, _ in row.get("journal", []) for move in transfers]
    return (sum(n for _, target, asset, n in moves if (target, asset) == ("vault", "coin"))
            - sum(n for source, _, asset, n in moves if (source, asset) == ("vault", "coin")))


class PilotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = comparison()
        cls.runs = cls.data["months"]
        cls.page = render(cls.data)

    def test_all_months_balance_every_day(self):
        self.assertEqual(set(self.runs), set(CASES))
        self.assertEqual(sum(map(len, self.runs.values())), 27)
        for case, choices in self.runs.items():
            for reply, days in choices.items():
                with self.subTest(case=case, response=reply):
                    self.assertEqual(len(days), 30)
                    inventory, ordered, delivered, cash = 20, 0, 0, 1200
                    for i, row in enumerate(days, start=1):
                        self.assertEqual(row["day"], i)
                        self.assertEqual(row["physical_coin"], 10400)
                        self.assertEqual(row["equity"], row["cash"] + row["loans"] - row["claims"])
                        inventory += row["delivered"] + row["replacement"] - 2 * row["made"]
                        self.assertEqual(row["stock"], inventory)
                        self.assertEqual(row["paid"], row["prepaid"] or
                                         min(row["shift_cash"], row["shift_claim"]) >= 600)
                        ordered += row["ordered"]
                        delivered += row["sold"]
                        self.assertEqual(row["backlog"], ordered - delivered)
                        self.assertEqual(row["received"], delivered)
                        cash += vault_change(row)
                        self.assertEqual(row["cash"], cash)

    def test_midnight_freight_is_listed_on_the_day_whose_closing_cash_includes_it(self):
        for arrival, day in ((1, 1), (24, 1), (25, 2), (48, 2), (719, 30), (720, 30)):
            run = Payday(theft=800, extra_holders=("wagon",))
            dispatch(run.ledger, "relief", "thief", "wagon", "vault", "coin", 200, 200, arrival)
            with self.subTest(arrival=arrival), patch("pilot.prepare", return_value=run):
                rows = month("two", "none")
                self.assertEqual([(row["day"], hour) for row in rows
                                  for hour, kind, _, _ in row.get("journal", [])
                                  if kind == "shipment_arrival"], [(day, arrival - 24 * (day - 1))])
                cash = 1200
                for row in rows:
                    cash += vault_change(row)
                    self.assertEqual(row["cash"], cash)

    def test_responses_share_the_same_shortage_and_have_distinct_costs(self):
        cases = self.runs["two"]
        theft = cases["none"]
        legal = self.runs["withdraw"]["none"]
        for day, control in zip(theft, legal):
            for key in ("shift_cash", "paid", "delivered", "stock", "bid", "sold", "backlog"):
                self.assertEqual(day[key], control[key])
            self.assertEqual((day["equity"], control["equity"]), (200, 1000))
        self.assertEqual([day["made"] for day in theft[:4]], [5, 5, 0, 5])
        self.assertEqual(cases["deposit"][0]["rescue_claim"], 200)
        self.assertEqual(cases["iron3"][2]["courier_pay"], 400)
        self.assertEqual(cases["iron3"][-1]["backlog"], 0)
        self.assertEqual(cases["iron5"][-1]["backlog"], 5)
        self.assertEqual(cases["iron5"][-1]["stock"], 20)
        self.assertEqual(cases["short"][1]["in_transit"], 199)
        self.assertEqual(cases["short"][2]["shift_cash"], 599)
        self.assertEqual(cases["late"][2]["shift_cash"], 400)
        self.assertEqual(cases["late"][2]["cash"], 600)
        self.assertEqual(cases["ontime"][2]["shift_cash"], 600)
        self.assertEqual(cases["ontime"][-1]["received"], 150)
        for response in ("short", "late"):
            self.assertEqual(cases[response][-1]["received"], 145)
        self.assertEqual(month("two", "short"), cases["short"])
        with self.assertRaises(ValueError):
            prepare("normal", "short")
        self.assertIn("145 / 150", "\n".join(summary(self.data)))

    def test_report_has_local_data_and_preserves_unrelated_files(self):
        page = self.page
        self.assertNotIn("<!-- INSERT DATA -->", page)
        for reference in ("<script src", "http://", "https://", "fetch("):
            self.assertNotIn(reference, page)
        payload = page.split('type="application/json">')[1].split('</script>')[0]
        self.assertEqual(json.loads(payload), self.data)
        self.assertIn(r"\u003c/script>", render({"value": "</script>"}))
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "new" / "payday.html"
            for _ in range(2):
                write_page(path, self.data)
                self.assertEqual(path.read_text(encoding="utf-8"), page)
            path.write_text("keep", encoding="utf-8")
            with self.assertRaises(ValueError):
                write_page(path, self.data)
            with self.assertRaises(ValueError):
                write_page(path.with_suffix(".txt"), self.data)
            self.assertEqual(path.read_text(encoding="utf-8"), "keep")

    @unittest.skipUnless(shutil.which("node"), "optional Node.js check of offline controls")
    def test_report_controls_without_a_browser(self):
        check = Path(__file__).with_name("check_pilot.js")
        result = subprocess.run(["node", str(check)], input=self.page, encoding="utf-8",
                                capture_output=True, timeout=20)
        self.assertEqual(result.returncode, 0, result.stderr[:1200])
        self.assertEqual(result.stdout.strip(), "810 views")
