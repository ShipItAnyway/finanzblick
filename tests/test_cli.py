"""End-to-End-Tests für die Kommandozeilenschnittstelle."""

from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from finanzblick.categorize import categorize_transactions
from finanzblick.cli import main
from finanzblick.config import load_rules
from finanzblick.parsers import parse_csv


class CliTest(unittest.TestCase):
    def test_demo_and_analyze_end_to_end(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            csv_path = Path(directory) / "demo.csv"
            html_path = Path(directory) / "report.html"

            demo_out = io.StringIO()
            with redirect_stdout(demo_out), redirect_stderr(io.StringIO()):
                exit_code = main(["demo", "--output", str(csv_path)])
            self.assertEqual(exit_code, 0)
            self.assertTrue(csv_path.is_file())
            self.assertIn("Demo-CSV", demo_out.getvalue())

            parsed = parse_csv(csv_path)
            self.assertGreater(len(parsed.transactions), 80)
            self.assertEqual(parsed.skipped, [])

            categorized = categorize_transactions(parsed.transactions, load_rules())
            categories = {item.category for item in categorized}
            self.assertNotIn("", categories)
            self.assertIn("Lebensmittel", categories)
            self.assertIn("Miete", categories)
            self.assertIn("Einnahmen", categories)

            analyze_out = io.StringIO()
            analyze_err = io.StringIO()
            with redirect_stdout(analyze_out), redirect_stderr(analyze_err):
                exit_code = main(
                    ["analyze", str(csv_path), "--html", str(html_path)]
                )
            self.assertEqual(exit_code, 0)
            self.assertEqual(analyze_err.getvalue(), "")
            self.assertIn("WIEDERKEHRENDE ZAHLUNGEN", analyze_out.getvalue())
            self.assertIn("Netflix", analyze_out.getvalue())
            self.assertIn("überschritten", analyze_out.getvalue())
            self.assertTrue(html_path.is_file())
            html_content = html_path.read_text(encoding="utf-8")
            self.assertIn("FinanzBlick", html_content)
            self.assertIn("Einnahmen", html_content)

    def test_missing_csv_returns_error_code(self) -> None:
        stdout = io.StringIO()
        stderr = io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            exit_code = main(["analyze", "/tmp/missing-finanzblick.csv"])
        self.assertEqual(exit_code, 2)
        self.assertIn("Fehler:", stderr.getvalue())

    def test_invalid_rules_returns_error_code(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            csv_path = Path(directory) / "demo.csv"
            rules_path = Path(directory) / "rules.json"
            rules_path.write_text("{kaputt", encoding="utf-8")
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                main(["demo", "--output", str(csv_path)])
            stderr = io.StringIO()
            with redirect_stdout(io.StringIO()), redirect_stderr(stderr):
                exit_code = main(
                    ["analyze", str(csv_path), "--rules", str(rules_path)]
                )
        self.assertEqual(exit_code, 2)
        self.assertIn("Ungültiges JSON", stderr.getvalue())

    def test_skipped_rows_warn_on_stderr(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            csv_path = Path(directory) / "mixed.csv"
            csv_path.write_text(
                "Buchungstag;Betrag;Verwendungszweck\n"
                "01.01.2025;-10,00;Gültig\n"
                "01.01.2025;kaputt;Ungültig\n",
                encoding="utf-8",
            )
            stderr = io.StringIO()
            stdout = io.StringIO()
            with redirect_stdout(stdout), redirect_stderr(stderr):
                exit_code = main(["analyze", str(csv_path)])
        self.assertEqual(exit_code, 0)
        self.assertIn("Hinweis:", stderr.getvalue())
        self.assertIn("Zeile 3", stderr.getvalue())

    def test_custom_budget_file_is_used(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            csv_path = Path(directory) / "demo.csv"
            budget_path = Path(directory) / "budget.json"
            budget_path.write_text(
                json.dumps({"limits": {"Lebensmittel": 1}}), encoding="utf-8"
            )
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                main(["demo", "--output", str(csv_path)])
            stdout = io.StringIO()
            with redirect_stdout(stdout), redirect_stderr(io.StringIO()):
                exit_code = main(
                    ["analyze", str(csv_path), "--budget", str(budget_path)]
                )
        self.assertEqual(exit_code, 0)
        self.assertIn("Lebensmittel", stdout.getvalue())
        self.assertIn("überschritten", stdout.getvalue())


if __name__ == "__main__":
    unittest.main()
