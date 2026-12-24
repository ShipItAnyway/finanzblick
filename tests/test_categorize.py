"""Tests für Konfiguration und Kategorisierung."""

from __future__ import annotations

import json
import tempfile
import unittest
from datetime import date
from decimal import Decimal
from pathlib import Path

from finanzblick.categorize import categorize_transactions
from finanzblick.config import ConfigError, load_budget, load_rules
from finanzblick.models import Transaction


def _tx(amount: str, counterparty: str, purpose: str) -> Transaction:
    return Transaction(
        date=date(2025, 1, 1),
        amount=Decimal(amount),
        counterparty=counterparty,
        purpose=purpose,
    )


class ConfigTest(unittest.TestCase):
    def test_default_rules_and_budget_load(self) -> None:
        rules = load_rules()
        budget = load_budget()
        categories = [rule.category for rule in rules]
        self.assertIn("Lebensmittel", categories)
        self.assertIn("Abos & Digital", categories)
        self.assertGreater(budget.limits["Lebensmittel"], Decimal("0"))

    def test_missing_rules_file_raises(self) -> None:
        with self.assertRaises(ConfigError):
            load_rules("/tmp/missing-finanzblick-rules.json")

    def test_invalid_regex_raises_config_error(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "rules.json"
            path.write_text(
                json.dumps({"rules": [{"category": "Test", "patterns": ["("]}]}),
                encoding="utf-8",
            )
            with self.assertRaises(ConfigError) as context:
                load_rules(path)
            self.assertIn("Test", str(context.exception))

    def test_invalid_json_raises_config_error(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "rules.json"
            path.write_text("{not json", encoding="utf-8")
            with self.assertRaises(ConfigError):
                load_rules(path)

    def test_invalid_budget_limit_raises(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "budget.json"
            path.write_text(json.dumps({"limits": {"Essen": -10}}), encoding="utf-8")
            with self.assertRaises(ConfigError):
                load_budget(path)

    def test_bool_budget_limit_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "budget.json"
            path.write_text(json.dumps({"limits": {"Essen": True}}), encoding="utf-8")
            with self.assertRaises(ConfigError):
                load_budget(path)


class CategorizeTest(unittest.TestCase):
    def test_default_rules_categorize_common_merchants(self) -> None:
        rules = load_rules()
        transactions = [
            _tx("3200.00", "Acme Tech GmbH", "Gehalt Januar 2025"),
            _tx("-42.10", "REWE", "Kartenzahlung"),
            _tx("-15.99", "Netflix", "Abo Netflix Standard"),
            _tx("-12.40", "Apotheke", "Kartenzahlung"),
            _tx("-33.00", "Unbekannter Laden", "Kartenzahlung"),
            _tx("50.00", "Jemand", "Überweisung"),
        ]
        result = categorize_transactions(transactions, rules)
        self.assertEqual(
            [item.category for item in result],
            [
                "Einnahmen",
                "Lebensmittel",
                "Abos & Digital",
                "Gesundheit",
                "Sonstiges",
                "Einnahmen",
            ],
        )

    def test_original_transactions_are_not_mutated(self) -> None:
        rules = load_rules()
        original = _tx("-20.00", "REWE", "Kartenzahlung")
        result = categorize_transactions([original], rules)
        self.assertEqual(original.category, "")
        self.assertEqual(result[0].category, "Lebensmittel")
        self.assertIsNot(original, result[0])

    def test_first_matching_custom_rule_wins(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "rules.json"
            path.write_text(
                json.dumps(
                    {
                        "rules": [
                            {"category": "Speziell", "patterns": ["foo"]},
                            {"category": "Allgemein", "patterns": ["foo|bar"]},
                        ]
                    }
                ),
                encoding="utf-8",
            )
            rules = load_rules(path)
        result = categorize_transactions(
            [_tx("-5.00", "Foo GmbH", ""), _tx("-6.00", "Bar GmbH", "")], rules
        )
        self.assertEqual([item.category for item in result], ["Speziell", "Allgemein"])


if __name__ == "__main__":
    unittest.main()
