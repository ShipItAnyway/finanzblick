"""Auswertung der Buchungen: Monatsübersicht, Kategorien, Abos und Budgets."""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Mapping, Sequence

from .models import Transaction

ZERO = Decimal("0.00")
CENT = Decimal("0.01")

# Kategorien, die keine echten laufenden Kosten sind und daher nicht als
# wiederkehrende Zahlung gemeldet werden.
_SUBSCRIPTION_EXCLUDED_CATEGORIES = frozenset({"Einnahmen", "Sparen & Transfer"})

_UMLAUTS = {"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss"}


def round_money(value: Decimal) -> Decimal:
    """Rundet einen Betrag kaufmännisch auf zwei Nachkommastellen."""
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def month_key(value: date) -> str:
    """Liefert den Monatsschlüssel im Format ``YYYY-MM``."""
    return f"{value.year:04d}-{value.month:02d}"


def _normalize_name(value: str) -> str:
    """Normalisiert einen Händlernamen für die Gruppierung."""
    text = value.strip().lower()
    for source, replacement in _UMLAUTS.items():
        text = text.replace(source, replacement)
    return re.sub(r"[^a-z0-9]+", " ", text).strip()


@dataclass(frozen=True)
class MonthlySummary:
    """Einnahmen, Ausgaben und Sparquote eines Monats."""

    month: str
    income: Decimal
    expenses: Decimal
    net: Decimal
    savings_rate: float


@dataclass(frozen=True)
class CategorySummary:
    """Ausgaben einer Kategorie im gesamten Zeitraum."""

    category: str
    total: Decimal
    count: int
    share: float


@dataclass(frozen=True)
class MerchantSummary:
    """Ausgaben bei einem Händler/Auftraggeber."""

    name: str
    total: Decimal
    count: int


@dataclass(frozen=True)
class Subscription:
    """Erkannte wiederkehrende Zahlung (z. B. Abo, Miete, Monatsticket)."""

    name: str
    average_amount: Decimal
    occurrences: int
    monthly_cost: Decimal
    average_interval_days: float


@dataclass(frozen=True)
class BudgetStatus:
    """Vergleich des durchschnittlichen Monatsverbrauchs mit dem Budget."""

    category: str
    limit: Decimal
    average_monthly_spend: Decimal
    remaining: Decimal
    exceeded: bool


@dataclass(frozen=True)
class Analysis:
    """Gesamtergebnis einer Auswertung."""

    start: date | None
    end: date | None
    months_count: int
    transactions: list[Transaction]
    monthly: list[MonthlySummary]
    categories: list[CategorySummary]
    top_merchants: list[MerchantSummary]
    subscriptions: list[Subscription]
    budgets: list[BudgetStatus]
    total_income: Decimal
    total_expenses: Decimal
    average_monthly_expenses: Decimal
    savings_rate: float


def detect_subscriptions(
    transactions: Sequence[Transaction],
    excluded_categories: frozenset[str] = _SUBSCRIPTION_EXCLUDED_CATEGORIES,
) -> list[Subscription]:
    """Erkennt wiederkehrende monatliche Ausgaben.

    Kriterien für eine Gruppe gleichartiger Zahlungen:

    * mindestens 3 Buchungen in mindestens 3 verschiedenen Monaten
    * nur Ausgaben (negativer Betrag)
    * Abstand zwischen aufeinanderfolgenden Buchungen im Schnitt 25–35 Tage,
      jeder einzelne Abstand zwischen 24 und 38 Tagen
    * Beträge weichen höchstens 15 % vom Durchschnitt ab

    Args:
        transactions: Bereits kategorisierte Buchungen.
        excluded_categories: Kategorien, die nicht als wiederkehrende Zahlung
            gelten sollen.

    Returns:
        Gefundene wiederkehrende Zahlungen, absteigend nach Monatskosten.
    """
    groups: dict[str, list[Transaction]] = defaultdict(list)
    for transaction in transactions:
        if transaction.amount >= 0 or transaction.category in excluded_categories:
            continue
        source = transaction.counterparty.strip() or transaction.purpose.strip()
        key = _normalize_name(source)
        if key:
            groups[key].append(transaction)

    results: list[Subscription] = []
    for group in groups.values():
        if len(group) < 3:
            continue
        group.sort(key=lambda item: item.date)
        months = {month_key(item.date) for item in group}
        if len(months) < 3:
            continue

        intervals = [
            (later.date - earlier.date).days
            for earlier, later in zip(group, group[1:])
        ]
        if not intervals or any(not 24 <= interval <= 38 for interval in intervals):
            continue
        average_interval = sum(intervals) / len(intervals)
        if not 25 <= average_interval <= 35:
            continue

        amounts = [abs(item.amount) for item in group]
        mean = sum(amounts, ZERO) / len(amounts)
        if mean == ZERO:
            continue
        if any(abs(amount - mean) / mean > Decimal("0.15") for amount in amounts):
            continue

        display_name = Counter(item.display_name for item in group).most_common(1)[0][0]
        monthly_cost = round_money(mean)
        results.append(
            Subscription(
                name=display_name,
                average_amount=monthly_cost,
                occurrences=len(group),
                monthly_cost=monthly_cost,
                average_interval_days=round(average_interval, 1),
            )
        )

    results.sort(key=lambda item: item.monthly_cost, reverse=True)
    return results


def evaluate_budgets(
    expenses_by_category: Mapping[str, Decimal],
    months_count: int,
    limits: Mapping[str, Decimal],
) -> list[BudgetStatus]:
    """Vergleicht den durchschnittlichen Monatsverbrauch mit Budgetgrenzen.

    Der Verbrauch wird über alle Monate im Auswertungszeitraum gemittelt.
    """
    divisor = months_count if months_count > 0 else 1
    statuses: list[BudgetStatus] = []
    for category, limit in limits.items():
        spent = expenses_by_category.get(category, ZERO)
        average = round_money(spent / divisor)
        remaining = round_money(limit - average)
        statuses.append(
            BudgetStatus(
                category=category,
                limit=round_money(limit),
                average_monthly_spend=average,
                remaining=remaining,
                exceeded=average > limit,
            )
        )
    statuses.sort(key=lambda item: (not item.exceeded, item.category))
    return statuses


def analyze(
    transactions: Sequence[Transaction],
    budget_limits: Mapping[str, Decimal] | None = None,
    top_n: int = 5,
) -> Analysis:
    """Erstellt die vollständige Auswertung für eine Buchungsliste.

    Args:
        transactions: Kategorisierte Buchungen.
        budget_limits: Optionale monatliche Budgetgrenzen pro Kategorie.
        top_n: Anzahl der Top-Händler im Ergebnis.

    Returns:
        ``Analysis`` mit allen Kennzahlen und Tabellen.
    """
    sorted_transactions = sorted(transactions, key=lambda item: item.date)
    total_income = sum(
        (item.amount for item in sorted_transactions if item.amount > 0), ZERO
    )
    total_expenses = sum(
        (-item.amount for item in sorted_transactions if item.amount < 0), ZERO
    )

    # --- Monatswerte -----------------------------------------------------
    monthly_raw: dict[str, dict[str, Decimal]] = defaultdict(
        lambda: {"income": ZERO, "expenses": ZERO}
    )
    for item in sorted_transactions:
        bucket = monthly_raw[month_key(item.date)]
        if item.amount >= 0:
            bucket["income"] += item.amount
        else:
            bucket["expenses"] += -item.amount

    monthly: list[MonthlySummary] = []
    for month in sorted(monthly_raw):
        bucket = monthly_raw[month]
        income = round_money(bucket["income"])
        expenses = round_money(bucket["expenses"])
        net = round_money(income - expenses)
        savings_rate = float(net / income * 100) if income > 0 else 0.0
        monthly.append(
            MonthlySummary(
                month=month,
                income=income,
                expenses=expenses,
                net=net,
                savings_rate=savings_rate,
            )
        )

    # --- Kategorien ------------------------------------------------------
    category_totals: dict[str, Decimal] = defaultdict(lambda: ZERO)
    category_counts: Counter[str] = Counter()
    for item in sorted_transactions:
        if item.amount < 0:
            category = item.category or "Sonstiges"
            category_totals[category] += -item.amount
            category_counts[category] += 1

    categories: list[CategorySummary] = []
    for category, total in category_totals.items():
        rounded_total = round_money(total)
        share = (
            float(rounded_total / total_expenses * 100) if total_expenses > 0 else 0.0
        )
        categories.append(
            CategorySummary(
                category=category,
                total=rounded_total,
                count=category_counts[category],
                share=share,
            )
        )
    categories.sort(key=lambda item: item.total, reverse=True)

    # --- Top-Händler -----------------------------------------------------
    merchant_totals: dict[str, Decimal] = defaultdict(lambda: ZERO)
    merchant_counts: Counter[str] = Counter()
    for item in sorted_transactions:
        if item.amount < 0:
            name = item.display_name
            merchant_totals[name] += -item.amount
            merchant_counts[name] += 1
    merchants = [
        MerchantSummary(
            name=name,
            total=round_money(total),
            count=merchant_counts[name],
        )
        for name, total in merchant_totals.items()
    ]
    merchants.sort(key=lambda item: item.total, reverse=True)
    top_merchants = merchants[:top_n]

    # --- Kennzahlen ------------------------------------------------------
    months_count = len(monthly)
    divisor = months_count if months_count > 0 else 1
    average_monthly_expenses = round_money(total_expenses / divisor)
    overall_savings_rate = (
        float((total_income - total_expenses) / total_income * 100)
        if total_income > 0
        else 0.0
    )

    subscriptions = detect_subscriptions(sorted_transactions)
    budgets = evaluate_budgets(
        category_totals, months_count, budget_limits or {}
    )

    return Analysis(
        start=sorted_transactions[0].date if sorted_transactions else None,
        end=sorted_transactions[-1].date if sorted_transactions else None,
        months_count=months_count,
        transactions=list(sorted_transactions),
        monthly=monthly,
        categories=categories,
        top_merchants=top_merchants,
        subscriptions=subscriptions,
        budgets=budgets,
        total_income=round_money(total_income),
        total_expenses=round_money(total_expenses),
        average_monthly_expenses=average_monthly_expenses,
        savings_rate=overall_savings_rate,
    )
