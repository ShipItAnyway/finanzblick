"""Tests für Auswertung, Abo-Erkennung und Budgets."""

from __future__ import annotations

import unittest
from datetime import date
from decimal import Decimal

from finanzblick.analytics import analyze, detect_subscriptions, evaluate_budgets
from finanzblick.models import Transaction


def _tx(
    day: int,
    amount: str,
    counterparty: str,
    category: str,
    month: int = 1,
) -> Transaction:
    return Transaction(
        date=date(2025, month, day),
        amount=Decimal(amount),
        counterparty=counterparty,
        purpose="Test",
        category=category,
    )


class AnalyticsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.transactions = [
            # Januar
            _tx(1, "3000.00", "Arbeitgeber", "Einnahmen", 1),
            _tx(3, "-900.00", "Vermieter", "Miete", 1),
            _tx(8, "-15.99", "Netflix", "Abos & Digital", 1),
            _tx(5, "-200.00", "REWE", "Lebensmittel", 1),
            _tx(15, "-100.00", "Amazon", "Shopping", 1),
            # Februar
            _tx(1, "3000.00", "Arbeitgeber", "Einnahmen", 2),
            _tx(3, "-900.00", "Vermieter", "Miete", 2),
            _tx(8, "-15.99", "Netflix", "Abos & Digital", 2),
            _tx(5, "-150.00", "REWE", "Lebensmittel", 2),
            # März
            _tx(1, "3000.00", "Arbeitgeber", "Einnahmen", 3),
            _tx(3, "-900.00", "Vermieter", "Miete", 3),
            _tx(8, "-15.99", "Netflix", "Abos & Digital", 3),
            _tx(5, "-100.00", "REWE", "Lebensmittel", 3),
        ]

    def test_monthly_and_overall_totals(self) -> None:
        analysis = analyze(self.transactions, {"Lebensmittel": Decimal("150")})
        self.assertEqual(analysis.start, date(2025, 1, 1))
        self.assertEqual(analysis.end, date(2025, 3, 8))
        self.assertEqual(analysis.months_count, 3)
        self.assertEqual(analysis.total_income, Decimal("9000.00"))
        expected_expenses = Decimal("3297.97")
        self.assertEqual(analysis.total_expenses, expected_expenses)
        self.assertEqual(analysis.average_monthly_expenses, Decimal("1099.32"))

        self.assertEqual(len(analysis.monthly), 3)
        january = analysis.monthly[0]
        self.assertEqual(january.month, "2025-01")
        self.assertEqual(january.income, Decimal("3000.00"))
        self.assertEqual(january.expenses, Decimal("1215.99"))
        self.assertEqual(january.net, Decimal("1784.01"))
        self.assertAlmostEqual(january.savings_rate, 59.467, places=3)

        expected_rate = float(
            (Decimal("9000.00") - expected_expenses) / Decimal("9000.00") * 100
        )
        self.assertAlmostEqual(analysis.savings_rate, expected_rate, places=6)

    def test_categories_and_shares(self) -> None:
        analysis = analyze(self.transactions)
        category_names = [item.category for item in analysis.categories]
        self.assertEqual(
            category_names, ["Miete", "Lebensmittel", "Shopping", "Abos & Digital"]
        )
        self.assertEqual(analysis.categories[0].total, Decimal("2700.00"))
        self.assertEqual(analysis.categories[1].total, Decimal("450.00"))
        self.assertEqual(analysis.categories[1].count, 3)
        total_share = sum(item.share for item in analysis.categories)
        self.assertAlmostEqual(total_share, 100.0, places=1)

    def test_top_merchants_respects_limit(self) -> None:
        analysis = analyze(self.transactions, top_n=2)
        self.assertEqual(len(analysis.top_merchants), 2)
        self.assertEqual(analysis.top_merchants[0].name, "Vermieter")
        self.assertEqual(analysis.top_merchants[0].total, Decimal("2700.00"))
        self.assertEqual(analysis.top_merchants[1].name, "REWE")

    def test_subscriptions_are_detected_and_recurring(self) -> None:
        analysis = analyze(self.transactions)
        names = {item.name for item in analysis.subscriptions}
        self.assertIn("Netflix", names)
        self.assertIn("Vermieter", names)
        # REWE schwankt zu stark im Betrag und ist kein Abo.
        self.assertNotIn("REWE", names)

        netflix = next(item for item in analysis.subscriptions if item.name == "Netflix")
        self.assertEqual(netflix.occurrences, 3)
        self.assertEqual(netflix.average_amount, Decimal("15.99"))
        self.assertEqual(netflix.monthly_cost, Decimal("15.99"))
        self.assertAlmostEqual(netflix.average_interval_days, 29.5, places=1)

    def test_budgets(self) -> None:
        analysis = analyze(
            self.transactions,
            {"Lebensmittel": Decimal("150"), "Miete": Decimal("900"), "Essen": Decimal("50")},
        )
        by_category = {item.category: item for item in analysis.budgets}
        self.assertFalse(by_category["Lebensmittel"].exceeded)
        self.assertEqual(by_category["Lebensmittel"].average_monthly_spend, Decimal("150.00"))
        self.assertEqual(by_category["Lebensmittel"].remaining, Decimal("0.00"))
        self.assertFalse(by_category["Miete"].exceeded)
        self.assertEqual(by_category["Miete"].remaining, Decimal("0.00"))
        self.assertFalse(by_category["Essen"].exceeded)
        self.assertEqual(by_category["Essen"].average_monthly_spend, Decimal("0.00"))

    def test_empty_transactions(self) -> None:
        analysis = analyze([], {"Lebensmittel": Decimal("100")})
        self.assertIsNone(analysis.start)
        self.assertIsNone(analysis.end)
        self.assertEqual(analysis.months_count, 0)
        self.assertEqual(analysis.monthly, [])
        self.assertEqual(analysis.categories, [])
        self.assertEqual(analysis.total_income, Decimal("0.00"))
        self.assertEqual(analysis.total_expenses, Decimal("0.00"))
        self.assertEqual(analysis.savings_rate, 0.0)
        self.assertEqual(len(analysis.budgets), 1)
        self.assertFalse(analysis.budgets[0].exceeded)


class SubscriptionRulesTest(unittest.TestCase):
    def test_weekly_payments_are_not_monthly_subscriptions(self) -> None:
        transactions = [
            _tx(day, "-20.00", "Bäcker", "Lebensmittel", month)
            for month in (1,)
            for day in (1, 8, 15, 22)
        ]
        transactions += [
            _tx(day, "-20.00", "Bäcker", "Lebensmittel", month)
            for month in (2, 3)
            for day in (1, 8, 15, 22)
        ]
        self.assertEqual(detect_subscriptions(transactions), [])

    def test_large_amount_deviation_prevents_detection(self) -> None:
        transactions = [
            _tx(1, "-10.00", "Anbieter", "Abos & Digital", 1),
            _tx(1, "-10.00", "Anbieter", "Abos & Digital", 2),
            _tx(1, "-25.00", "Anbieter", "Abos & Digital", 3),
        ]
        self.assertEqual(detect_subscriptions(transactions), [])

    def test_savings_transfer_is_excluded(self) -> None:
        transactions = [
            _tx(10, "-400.00", "ING-DiBa", "Sparen & Transfer", month)
            for month in (1, 2, 3)
        ]
        self.assertEqual(detect_subscriptions(transactions), [])

    def test_two_occurrences_are_not_enough(self) -> None:
        transactions = [
            _tx(1, "-9.99", "Streaming", "Abos & Digital", 1),
            _tx(1, "-9.99", "Streaming", "Abos & Digital", 2),
        ]
        self.assertEqual(detect_subscriptions(transactions), [])

    def test_exceeded_budget_is_sorted_first(self) -> None:
        statuses = evaluate_budgets(
            {"Lebensmittel": Decimal("400.00"), "Miete": Decimal("800.00")},
            months_count=2,
            limits={"Lebensmittel": Decimal("150.00"), "Miete": Decimal("500.00")},
        )
        self.assertTrue(statuses[0].exceeded)
        self.assertEqual(statuses[0].category, "Lebensmittel")
        self.assertEqual(statuses[0].average_monthly_spend, Decimal("200.00"))
        self.assertEqual(statuses[0].remaining, Decimal("-50.00"))
        self.assertFalse(statuses[1].exceeded)


if __name__ == "__main__":
    unittest.main()
