"""Tests für Konsolen- und HTML-Berichte."""

from __future__ import annotations

import unittest
from datetime import date
from decimal import Decimal

from finanzblick.analytics import analyze
from finanzblick.models import Transaction
from finanzblick.report import (
    format_eur,
    format_month,
    format_percent,
    render_console,
    render_html,
)


class FormattingTest(unittest.TestCase):
    def test_format_eur(self) -> None:
        self.assertEqual(format_eur(Decimal("1234.5")), "1.234,50 €")
        self.assertEqual(format_eur(Decimal("-1234.5")), "-1.234,50 €")
        self.assertEqual(format_eur(Decimal("0")), "0,00 €")

    def test_format_percent_and_month(self) -> None:
        self.assertEqual(format_percent(12.34), "12,3 %")
        self.assertEqual(format_month("2025-01"), "Jan 2025")
        self.assertEqual(format_month("2025-12"), "Dez 2025")
        self.assertEqual(format_month("ungültig"), "ungültig")


class ReportTest(unittest.TestCase):
    def _analysis(self):
        transactions = [
            Transaction(
                date=date(2025, 1, 1),
                amount=Decimal("3000.00"),
                counterparty="Arbeitgeber",
                purpose="Gehalt",
                category="Einnahmen",
            ),
            Transaction(
                date=date(2025, 1, 5),
                amount=Decimal("-40.00"),
                counterparty='<script>alert("x")</script>',
                purpose="Kartenzahlung",
                category="<b>Lebensmittel</b>",
            ),
            Transaction(
                date=date(2025, 1, 6),
                amount=Decimal("-10.00"),
                counterparty="Netflix",
                purpose="Abo",
                category="Abos & Digital",
            ),
            Transaction(
                date=date(2025, 2, 5),
                amount=Decimal("-10.00"),
                counterparty="Netflix",
                purpose="Abo",
                category="Abos & Digital",
            ),
            Transaction(
                date=date(2025, 3, 5),
                amount=Decimal("-10.00"),
                counterparty="Netflix",
                purpose="Abo",
                category="Abos & Digital",
            ),
        ]
        return analyze(transactions, {"<b>Lebensmittel</b>": Decimal("10")})

    def test_console_report_contains_sections_and_values(self) -> None:
        report = render_console(self._analysis())
        self.assertIn("FINANZBLICK", report)
        self.assertIn("ÜBERSICHT", report)
        self.assertIn("MONATLICHE ENTWICKLUNG", report)
        self.assertIn("WIEDERKEHRENDE ZAHLUNGEN", report)
        self.assertIn("Netflix", report)
        self.assertIn("überschritten", report)
        self.assertIn("3.000,00 €", report)

    def test_html_report_is_escaped_and_self_contained(self) -> None:
        report = render_html(self._analysis())
        self.assertTrue(report.startswith("<!DOCTYPE html>"))
        self.assertIn("<svg", report)
        self.assertIn("http://www.w3.org/2000/svg", report)
        self.assertNotIn('<script>alert("x")</script>', report)
        self.assertIn("&lt;script&gt;alert(&quot;x&quot;)&lt;/script&gt;", report)
        self.assertIn("&lt;b&gt;Lebensmittel&lt;/b&gt;", report)
        self.assertIn("Monatliche Entwicklung", report)
        self.assertIn("Budgets", report)
        self.assertNotIn("http://", report.replace("http://www.w3.org/2000/svg", ""))
        self.assertIn("</html>", report)

    def test_html_report_handles_empty_analysis(self) -> None:
        report = render_html(analyze([]))
        self.assertTrue(report.startswith("<!DOCTYPE html>"))
        self.assertIn("Keine Buchungen vorhanden", report)
        self.assertIn("Keine Ausgaben vorhanden", report)


if __name__ == "__main__":
    unittest.main()
