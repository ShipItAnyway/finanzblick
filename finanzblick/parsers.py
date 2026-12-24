"""Einlesen von Bankumsätzen aus CSV-Dateien.

Unterstützt werden typische deutsche Bank-Exporte (Sparkasse, ING, DKB und
ähnliche) sowie einfache englische CSVs. Die Spalten werden anhand ihrer
Kopfzeilen erkannt, sodass keine bankspezifische Konfiguration nötig ist.
"""

from __future__ import annotations

import csv
import io
import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

from .models import ParseResult, SkippedRow, Transaction

# Aliase werden normalisiert (klein, Umlaute ausgeschrieben, Sonderzeichen -> Leerzeichen).
_UMLAUTS = {
    "ä": "ae",
    "ö": "oe",
    "ü": "ue",
    "ß": "ss",
    "Ä": "ae",
    "Ö": "oe",
    "Ü": "ue",
}

# Reihenfolge = Priorität. "Buchungstag" gewinnt z. B. gegen "Wertstellung".
_COLUMN_ALIASES: dict[str, tuple[str, ...]] = {
    "date": (
        "buchungstag",
        "buchung",
        "datum",
        "date",
        "auftragsdatum",
        "wertstellung",
        "valuta",
        "transaction date",
    ),
    "amount": (
        "betrag",
        "amount",
        "umsatz",
        "wert",
        "betrag eur",
        "betrag in eur",
        "amount eur",
    ),
    "counterparty": (
        "auftraggeber empfaenger",
        "auftraggeber beguenstigter",
        "auftraggeber",
        "empfaenger",
        "beguenstigter",
        "zahlungspflichtiger",
        "name",
        "payee",
        "merchant",
        "counterparty",
    ),
    "purpose": (
        "verwendungszweck",
        "purpose",
        "beschreibung",
        "description",
        "buchungstext",
        "umsatzbeschreibung",
        "text",
        "details",
        "memo",
    ),
}

_DATE_FORMATS = ("%d.%m.%Y", "%Y-%m-%d", "%d.%m.%y", "%d/%m/%Y", "%Y/%m/%d")


class ParseError(ValueError):
    """Wird ausgelöst, wenn eine CSV-Datei nicht gelesen werden kann."""


def _normalize_header(value: str) -> str:
    """Bringt einen Spaltennamen in eine vergleichbare Form."""
    text = value.strip().lower()
    for source, replacement in _UMLAUTS.items():
        text = text.replace(source, replacement)
    return re.sub(r"[^a-z0-9]+", " ", text).strip()


def _read_text(path: Path) -> str:
    """Liest eine Datei mit gängigen Kodierungen (UTF-8, Windows-1252, Latin-1)."""
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise ParseError(f"Datei konnte nicht gelesen werden: {path} ({exc})") from exc

    for encoding in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    # latin-1 dekodiert jeden Bytewert – dieser Zweig ist nur eine Absicherung.
    raise ParseError(f"Zeichenkodierung von {path} wird nicht unterstützt.")


def parse_date(value: str) -> date | None:
    """Parst ein Datum im deutschen oder ISO-Format.

    Returns:
        Das Datum oder ``None``, falls das Format unbekannt ist.
    """
    text = value.strip()
    if not text:
        return None
    # Uhrzeiten hinter dem Datum (z. B. "01.01.2025 12:00") abschneiden.
    text = text.split(" ")[0]
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def parse_amount(value: str) -> Decimal | None:
    """Parst Beträge im deutschen ("1.234,56") oder englischen ("1,234.56") Format.

    Unterstützt außerdem Währungssymbole, ein nachgestelltes Minus
    ("12,34-") und Beträge in Klammern als Schreibweise für negative Zahlen.

    Returns:
        Betrag auf zwei Nachkommastellen oder ``None`` bei ungültigem Format.
    """
    text = value.strip().replace("\u00a0", "").replace(" ", "")
    if not text:
        return None

    negative = False
    if text.startswith("(") and text.endswith(")"):
        negative = True
        text = text[1:-1]

    for token in ("EUR", "€", "$"):
        text = text.replace(token, "")

    if text.endswith("-"):
        negative = True
        text = text[:-1]
    elif text.endswith("+"):
        text = text[:-1]

    if not re.fullmatch(r"[+-]?[\d.,]+", text):
        return None

    sign = 1
    if text[0] in "+-":
        if text[0] == "-":
            sign = -1
        text = text[1:]
    if not text:
        return None

    if "," in text and "." in text:
        if text.rfind(",") > text.rfind("."):
            # Deutsch: 1.234,56
            text = text.replace(".", "").replace(",", ".")
        else:
            # Englisch: 1,234.56
            text = text.replace(",", "")
    elif "," in text:
        text = text.replace(",", ".")
    elif "." in text:
        if text.count(".") > 1:
            # 1.234.567 -> Tausenderpunkte
            text = text.replace(".", "")
        else:
            whole, frac = text.split(".")
            if len(frac) == 3 and len(whole) <= 3 and whole != "0":
                # 1.200 -> wahrscheinlich Tausenderpunkt
                text = whole + frac

    try:
        amount = Decimal(text) * sign
    except InvalidOperation:
        return None
    if negative:
        amount = -abs(amount)
    try:
        return amount.quantize(Decimal("0.01"))
    except InvalidOperation:
        return None


def _map_columns(header: list[str]) -> dict[str, int]:
    """Ordnet den erkannten Feldern die Spaltenindizes der Kopfzeile zu."""
    normalized = [_normalize_header(cell) for cell in header]
    mapping: dict[str, int] = {}
    for field_name, aliases in _COLUMN_ALIASES.items():
        for alias in aliases:
            if alias in normalized:
                mapping[field_name] = normalized.index(alias)
                break
    return mapping


def _find_header(lines: list[str]) -> tuple[str, int, list[str], dict[str, int]]:
    """Sucht die Kopfzeile und ermittelt Trennzeichen und Spaltenzuordnung."""
    for delimiter in (";", ",", "\t"):
        for index, line in enumerate(lines[:25]):
            if not line.strip():
                continue
            try:
                cells = next(csv.reader([line], delimiter=delimiter))
            except csv.Error:
                continue
            mapping = _map_columns(cells)
            if "date" in mapping and "amount" in mapping:
                return delimiter, index, cells, mapping

    raise ParseError(
        "Keine passende Kopfzeile gefunden. Erwartet werden mindestens eine "
        "Datums- und eine Betragsspalte (z. B. 'Buchungstag' und 'Betrag')."
    )


def parse_csv(path: Path | str) -> ParseResult:
    """Liest eine Bank-CSV ein und liefert normalisierte Buchungen.

    Args:
        path: Pfad zur CSV-Datei.

    Returns:
        ``ParseResult`` mit gültigen Buchungen und übersprungenen Zeilen.

    Raises:
        ParseError: Wenn die Datei nicht existiert, nicht lesbar ist oder
            keine passende Kopfzeile enthält.
    """
    file_path = Path(path)
    if not file_path.is_file():
        raise ParseError(f"CSV-Datei nicht gefunden: {file_path}")

    text = _read_text(file_path)
    lines = text.splitlines()
    if not lines:
        raise ParseError(f"CSV-Datei ist leer: {file_path}")

    delimiter, header_index, header, mapping = _find_header(lines)
    header_cells_normalized = {_normalize_header(cell) for cell in header}

    date_idx = mapping["date"]
    amount_idx = mapping["amount"]
    counterparty_idx = mapping.get("counterparty")
    purpose_idx = mapping.get("purpose")

    remaining = "\n".join(lines[header_index + 1 :])
    reader = csv.reader(io.StringIO(remaining), delimiter=delimiter)

    transactions: list[Transaction] = []
    skipped: list[SkippedRow] = []

    def cell(row: list[str], index: int | None) -> str:
        if index is None or index >= len(row):
            return ""
        return row[index].strip()

    for row in reader:
        line_number = header_index + 1 + reader.line_num
        if not row or all(not c.strip() for c in row):
            continue
        # Wiederholte Kopfzeilen (z. B. auf Folgeseiten) überspringen.
        first_cell = _normalize_header(row[0]) if row else ""
        if first_cell and first_cell in header_cells_normalized and len(row) > amount_idx:
            # Nur überspringen, wenn auch die Datumsspalte wie eine Kopfzeile aussieht.
            if _normalize_header(cell(row, date_idx)) in _COLUMN_ALIASES["date"]:
                continue

        raw_date = cell(row, date_idx)
        raw_amount = cell(row, amount_idx)
        tx_date = parse_date(raw_date)
        amount = parse_amount(raw_amount)

        if tx_date is None:
            skipped.append(
                SkippedRow(
                    line_number=line_number,
                    reason=f"Ungültiges Datum: {raw_date!r}",
                    raw=delimiter.join(row),
                )
            )
            continue
        if amount is None:
            skipped.append(
                SkippedRow(
                    line_number=line_number,
                    reason=f"Ungültiger Betrag: {raw_amount!r}",
                    raw=delimiter.join(row),
                )
            )
            continue

        transactions.append(
            Transaction(
                date=tx_date,
                amount=amount,
                counterparty=cell(row, counterparty_idx),
                purpose=cell(row, purpose_idx),
            )
        )

    transactions.sort(key=lambda item: item.date)
    return ParseResult(transactions=transactions, skipped=skipped)
