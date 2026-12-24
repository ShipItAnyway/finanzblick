"""Datenmodelle für FinanzBlick.

Die Modelle sind bewusst klein und unabhängig von CSV-Details, damit Parser,
Kategorisierung, Analyse und Berichte sauber getrennt bleiben.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal


@dataclass
class Transaction:
    """Eine einzelne Bankbuchung.

    Attributes:
        date: Buchungstag.
        amount: Betrag in Euro. Negativ = Ausgabe, positiv = Einnahme.
        counterparty: Auftraggeber bzw. Empfänger (z. B. "REWE").
        purpose: Verwendungszweck (z. B. "Kartenzahlung").
        category: Kategorie, die nach der Kategorisierung gesetzt wird.
    """

    date: date
    amount: Decimal
    counterparty: str
    purpose: str
    category: str = ""

    @property
    def is_expense(self) -> bool:
        """True, wenn die Buchung Geld abfließen lässt."""
        return self.amount < 0

    @property
    def display_name(self) -> str:
        """Anzeigename für Tabellen und Auswertungen."""
        name = self.counterparty.strip() or self.purpose.strip()
        return name or "Unbekannt"


@dataclass(frozen=True)
class SkippedRow:
    """Eine Zeile aus der CSV, die nicht gelesen werden konnte."""

    line_number: int
    reason: str
    raw: str = ""


@dataclass
class ParseResult:
    """Ergebnis des Einlesens einer CSV-Datei."""

    transactions: list[Transaction]
    skipped: list[SkippedRow] = field(default_factory=list)
