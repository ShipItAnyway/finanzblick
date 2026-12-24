"""Erzeugt deterministische Demo-Daten im Format eines Sparkassen-Exports.

Die Demo-Datei eignet sich zum Ausprobieren und für Tests, ohne echte
Bankdaten zu verwenden. Sie enthält sechs Monatsgehälter, typische Ausgaben
und mehrere wiederkehrende Zahlungen (Miete, Abos, Monatsticket, Sparplan).
"""

from __future__ import annotations

import calendar
import csv
import random
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from .analytics import CENT

_MONTH_NAMES = (
    "Januar",
    "Februar",
    "März",
    "April",
    "Mai",
    "Juni",
    "Juli",
    "August",
    "September",
    "Oktober",
    "November",
    "Dezember",
)

_SUPERMARKETS = ("REWE", "EDEKA", "ALDI SÜD", "LIDL")
_RESTAURANTS = ("Lieferando", "Café Milano", "Vapiano", "Subway")
_SHOPS = ("Amazon", "Zalando", "MediaMarkt")


def _money(value: float) -> Decimal:
    """Rundet eine Gleitkommazahl kaufmännisch auf Euro-Cent."""
    return Decimal(str(value)).quantize(CENT, rounding=ROUND_HALF_UP)


def _csv_euro(value: Decimal) -> str:
    """Formatiert einen Betrag für die CSV im deutschen Format."""
    rounded = value.quantize(CENT, rounding=ROUND_HALF_UP)
    sign = "-" if rounded < 0 else ""
    return sign + f"{abs(rounded):.2f}".replace(".", ",")


def write_demo_csv(
    output: Path | str = Path("examples/demo_umsatz.csv"),
    seed: int = 42,
) -> tuple[int, Path]:
    """Schreibt eine Demo-CSV mit realistischen Buchungen.

    Args:
        output: Zielpfad der CSV-Datei.
        seed: Zufallszahl für reproduzierbare Beträge und Tage.

    Returns:
        Tuple aus Anzahl der Buchungen und geschriebenem Pfad.
    """
    path = Path(output)
    rng = random.Random(seed)
    rows: list[tuple[date, Decimal, str, str]] = []

    def add(day: date, amount: Decimal, counterparty: str, purpose: str) -> None:
        rows.append((day, amount, counterparty, purpose))

    for month in range(1, 7):
        year = 2025
        days_in_month = calendar.monthrange(year, month)[1]
        month_name = _MONTH_NAMES[month - 1]

        def day_of(number: int) -> date:
            return date(year, month, min(number, days_in_month))

        # --- Feste monatliche Einnahmen und Fixkosten --------------------
        add(
            day_of(1),
            Decimal("3200.00"),
            "Acme Tech GmbH",
            f"Gehalt {month_name} 2025",
        )
        add(day_of(1), Decimal("-49.00"), "BVG", "Monatskarte Umweltkarte")
        add(day_of(2), Decimal("-29.90"), "Fitnessstudio", "Mitgliedsbeitrag Fitnessstudio")
        add(day_of(3), Decimal("-950.00"), "Hausverwaltung Sonnenschein GmbH", "Miete Wohnung")
        add(day_of(5), Decimal("-39.99"), "Vodafone", "Mobilfunkvertrag")
        add(day_of(6), Decimal("-85.00"), "E.ON", "Abschlag Strom")
        add(day_of(8), Decimal("-15.99"), "Netflix", "Abo Netflix Standard")
        add(day_of(10), Decimal("-400.00"), "ING-DiBa", "Sparplan ETF")
        add(day_of(12), Decimal("-10.99"), "Spotify", "Spotify Family")

        # --- Variable Ausgaben -------------------------------------------
        for _ in range(rng.randint(4, 6)):
            store = rng.choice(_SUPERMARKETS)
            amount = -_money(rng.uniform(16.0, 72.0))
            add(day_of(rng.randint(2, days_in_month)), amount, store, "Kartenzahlung")

        for _ in range(rng.randint(1, 3)):
            restaurant = rng.choice(_RESTAURANTS)
            amount = -_money(rng.uniform(9.0, 32.0))
            add(day_of(rng.randint(2, days_in_month)), amount, restaurant, "Kartenzahlung")

        for _ in range(rng.randint(1, 2)):
            shop = rng.choice(_SHOPS)
            amount = -_money(rng.uniform(18.0, 115.0))
            add(day_of(rng.randint(2, days_in_month)), amount, shop, "Online-Einkauf")

        if month in (2, 4, 6):
            add(day_of(rng.randint(5, 20)), -_money(rng.uniform(6.5, 24.0)), "Apotheke", "Kartenzahlung")
        if month == 2:
            add(day_of(22), Decimal("-24.00"), "Kino", "Kinoticket")
        if month == 5:
            add(day_of(17), Decimal("-45.00"), "Konzertkasse", "Konzertkarte")

        # --- Einmalige Einnahmen -----------------------------------------
        if month == 3:
            add(day_of(15), Decimal("500.00"), "Acme Tech GmbH", "Bonuszahlung 2025")
        if month == 5:
            add(day_of(20), Decimal("210.00"), "Finanzamt", "Steuererstattung 2024")

    rows.sort(key=lambda row: row[0])

    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        handle.write("Umsatzanzeige\n")
        handle.write("Konto;DE12 3456 7890 1234 5678 90\n")
        handle.write("Zeitraum;01.01.2025 - 30.06.2025\n")
        handle.write("\n")
        writer = csv.writer(handle, delimiter=";", lineterminator="\n")
        writer.writerow(
            ["Buchungstag", "Wertstellung", "Auftraggeber/Empfänger", "Verwendungszweck", "Betrag", "Währung"]
        )
        for booking_date, amount, counterparty, purpose in rows:
            formatted_date = booking_date.strftime("%d.%m.%Y")
            writer.writerow(
                [
                    formatted_date,
                    formatted_date,
                    counterparty,
                    purpose,
                    _csv_euro(amount),
                    "EUR",
                ]
            )

    return len(rows), path
