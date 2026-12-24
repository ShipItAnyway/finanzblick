"""Kategorisierung von Buchungen anhand konfigurierbarer Regeln."""

from __future__ import annotations

from dataclasses import replace
from typing import Sequence

from .config import CategoryRule
from .models import Transaction


def categorize_transactions(
    transactions: Sequence[Transaction],
    rules: Sequence[CategoryRule],
) -> list[Transaction]:
    """Weist jeder Buchung eine Kategorie zu.

    Der Text aus Auftraggeber/Empfänger und Verwendungszweck wird gegen die
    Regeln geprüft; die erste passende Regel gewinnt. Ohne Treffer gilt:

    * positive Beträge -> ``"Einnahmen"``
    * negative Beträge -> ``"Sonstiges"``

    Die Eingabe bleibt unverändert; zurückgegeben werden neue Objekte.
    """
    categorized: list[Transaction] = []
    for transaction in transactions:
        search_text = f"{transaction.counterparty} {transaction.purpose}".strip()
        category = next(
            (rule.category for rule in rules if rule.matches(search_text)),
            None,
        )
        if category is None:
            category = "Einnahmen" if transaction.amount > 0 else "Sonstiges"
        categorized.append(replace(transaction, category=category))
    return categorized
