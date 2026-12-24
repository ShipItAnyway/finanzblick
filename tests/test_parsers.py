"""Tests für das Einlesen und Parsen von CSV-Dateien."""

from __future__ import annotations

import tempfile
import unittest
from datetime import date
from decimal import Decimal
from pathlib import Path

from finanzblick.parsers import ParseError, parse_amount, parse_csv, parse_date


class ParseHelpersTest(unittest.TestCase):
    def test_parse_date_german_iso_and_short(self) -> None:
        self.assertEqual(parse_date("01.01.2025"), date(2025, 1, 1))
        self.assertEqual(parse_date("2025-01-31"), date(2025, 1, 31))
        self.assertEqual(parse_date("31.01.25"), date(2025, 1, 31))
        self.assertEqual(parse_date("01.01.2025 12:30"), date(2025, 1, 1))
        self.assertIsNone(parse_date("99.99.2025"))
        self.assertIsNone(parse_date(""))

    def test_parse_amount_german_and_english(self) -> None:
        self.assertEqual(parse_amount("1.234,56"), Decimal("1234.56"))
        self.assertEqual(parse_amount("12,34"), Decimal("12.34"))
        self.assertEqual(parse_amount("-12,34"), Decimal("-12.34"))
        self.assertEqual(parse_amount("12,34-"), Decimal("-12.34"))
        self.assertEqual(parse_amount("1,234.56"), Decimal("1234.56"))
        self.assertEqual(parse_amount("85.00"), Decimal("85.00"))
        self.assertEqual(parse_amount("€ 1.234,56"), Decimal("1234.56"))
        self.assertEqual(parse_amount("(25,50)"), Decimal("-25.50"))
        self.assertEqual(parse_amount("1.200"), Decimal("1200.00"))
        self.assertIsNone(parse_amount("abc"))
        self.assertIsNone(parse_amount(""))


class ParseCsvTest(unittest.TestCase):
    def _write(self, directory: str, name: str, content: str, encoding: str = "utf-8") -> Path:
        path = Path(directory) / name
        path.write_text(content, encoding=encoding)
        return path

    def test_sparkasse_format_with_metadata(self) -> None:
        content = (
            "Umsatzanzeige\n"
            "Konto;DE12 3456 7890 1234 5678 90\n"
            "Zeitraum;01.01.2025 - 31.01.2025\n"
            "\n"
            "Buchungstag;Wertstellung;Auftraggeber/Empfänger;Verwendungszweck;Betrag;Währung\n"
            "05.01.2025;06.01.2025;Acme GmbH;Gehalt Januar;1.234,56;EUR\n"
            "07.01.2025;07.01.2025;REWE;Kartenzahlung;-45,90;EUR\n"
        )
        with tempfile.TemporaryDirectory() as directory:
            result = parse_csv(self._write(directory, "umsatz.csv", content))

        self.assertEqual(len(result.transactions), 2)
        self.assertEqual(result.skipped, [])
        salary, groceries = result.transactions
        self.assertEqual(salary.date, date(2025, 1, 5))
        self.assertEqual(salary.amount, Decimal("1234.56"))
        self.assertEqual(salary.counterparty, "Acme GmbH")
        self.assertEqual(salary.purpose, "Gehalt Januar")
        # Buchungen werden nach Datum sortiert.
        self.assertEqual(groceries.date, date(2025, 1, 7))
        self.assertEqual(groceries.amount, Decimal("-45.90"))
        self.assertEqual(groceries.counterparty, "REWE")
        self.assertEqual(groceries.purpose, "Kartenzahlung")

    def test_generic_english_comma_csv(self) -> None:
        content = (
            "date,amount,description,counterparty\n"
            "2025-02-01,-12.50,Coffee shop,Bean There\n"
            "2025-02-02,1200.00,Salary,Employer Inc\n"
        )
        with tempfile.TemporaryDirectory() as directory:
            result = parse_csv(self._write(directory, "english.csv", content))

        self.assertEqual(len(result.transactions), 2)
        self.assertEqual(result.transactions[0].amount, Decimal("-12.50"))
        self.assertEqual(result.transactions[0].counterparty, "Bean There")
        self.assertEqual(result.transactions[1].date, date(2025, 2, 2))

    def test_cp1252_encoding(self) -> None:
        content = (
            "Buchungstag;Empfänger;Verwendungszweck;Betrag\n"
            "03.03.2025;Müller GmbH;Rechnung;10,00\n"
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "cp1252.csv"
            path.write_bytes(content.encode("cp1252"))
            result = parse_csv(path)

        self.assertEqual(len(result.transactions), 1)
        self.assertEqual(result.transactions[0].counterparty, "Müller GmbH")

    def test_invalid_rows_are_reported_as_skipped(self) -> None:
        content = (
            "Buchungstag;Betrag;Verwendungszweck\n"
            "01.01.2025;-10,00;Gültig\n"
            "99.99.2025;-5,00;Schlechtes Datum\n"
            "02.01.2025;abc;Schlechter Betrag\n"
            "\n"
            "03.01.2025;20,00;Zweite gültige\n"
        )
        with tempfile.TemporaryDirectory() as directory:
            result = parse_csv(self._write(directory, "mixed.csv", content))

        self.assertEqual(len(result.transactions), 2)
        self.assertEqual(len(result.skipped), 2)
        self.assertEqual(result.skipped[0].line_number, 3)
        self.assertIn("Datum", result.skipped[0].reason)
        self.assertEqual(result.skipped[1].line_number, 4)
        self.assertIn("Betrag", result.skipped[1].reason)

    def test_repeated_header_rows_are_skipped(self) -> None:
        content = (
            "Buchungstag;Betrag;Verwendungszweck\n"
            "01.01.2025;-10,00;Erste\n"
            "Buchungstag;Betrag;Verwendungszweck\n"
            "02.01.2025;-20,00;Zweite\n"
        )
        with tempfile.TemporaryDirectory() as directory:
            result = parse_csv(self._write(directory, "repeat.csv", content))

        self.assertEqual(len(result.transactions), 2)
        self.assertEqual(result.skipped, [])

    def test_missing_required_column_raises(self) -> None:
        content = "Buchungstag;Verwendungszweck\n01.01.2025;Text\n"
        with tempfile.TemporaryDirectory() as directory:
            path = self._write(directory, "broken.csv", content)
            with self.assertRaises(ParseError):
                parse_csv(path)

    def test_missing_file_raises(self) -> None:
        with self.assertRaises(ParseError):
            parse_csv("/tmp/does-not-exist-finanzblick.csv")


if __name__ == "__main__":
    unittest.main()
