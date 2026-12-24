"""Laden und Validieren der Konfiguration (Regeln und Budgets)."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

_CONFIG_DIR = Path(__file__).resolve().parent / "config"
DEFAULT_RULES_PATH = _CONFIG_DIR / "rules.json"
DEFAULT_BUDGET_PATH = _CONFIG_DIR / "budget.json"


class ConfigError(ValueError):
    """Wird ausgelöst, wenn eine Regel- oder Budgetdatei ungültig ist."""


@dataclass(frozen=True)
class CategoryRule:
    """Eine Kategorie mit den zugehörigen Regex-Mustern.

    Die Muster werden mit ``re.IGNORECASE`` ausgewertet. Die erste Regel in
    der Liste, die auf eine Buchung passt, bestimmt die Kategorie.
    """

    category: str
    patterns: tuple[re.Pattern[str], ...]

    def matches(self, text: str) -> bool:
        """True, wenn mindestens ein Muster auf ``text`` passt."""
        return any(pattern.search(text) for pattern in self.patterns)


@dataclass(frozen=True)
class BudgetConfig:
    """Monatliche Budgetgrenzen pro Kategorie."""

    limits: dict[str, Decimal]
    currency: str = "EUR"


def _load_json(path: Path) -> Any:
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ConfigError(f"Datei konnte nicht gelesen werden: {path} ({exc})") from exc
    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ConfigError(f"Ungültiges JSON in {path}: {exc}") from exc


def load_rules(path: Path | str | None = None) -> list[CategoryRule]:
    """Lädt Kategorisierungsregeln aus einer JSON-Datei.

    Args:
        path: Optionaler Pfad. Ohne Angabe wird die mitgelieferte
            Standarddatei ``finanzblick/config/rules.json`` verwendet.

    Returns:
        Liste von ``CategoryRule``-Objekten in der Reihenfolge der Datei.

    Raises:
        ConfigError: Wenn die Datei fehlt, kein gültiges JSON enthält oder
            Regeln/Regex-Muster ungültig sind.
    """
    rules_path = Path(path) if path is not None else DEFAULT_RULES_PATH
    data = _load_json(rules_path)

    if not isinstance(data, dict) or not isinstance(data.get("rules"), list):
        raise ConfigError(f"{rules_path}: Es wird ein Objekt mit einer Liste 'rules' erwartet.")
    raw_rules = data["rules"]
    if not raw_rules:
        raise ConfigError(f"{rules_path}: Die Liste 'rules' ist leer.")

    rules: list[CategoryRule] = []
    for index, entry in enumerate(raw_rules, start=1):
        if not isinstance(entry, dict):
            raise ConfigError(f"{rules_path}: Regel {index} muss ein Objekt sein.")
        category = entry.get("category")
        patterns = entry.get("patterns")
        if not isinstance(category, str) or not category.strip():
            raise ConfigError(f"{rules_path}: Regel {index} hat keine gültige 'category'.")
        if not isinstance(patterns, list) or not patterns:
            raise ConfigError(
                f"{rules_path}: Regel {index} ('{category}') braucht eine nicht-leere "
                "Liste 'patterns'."
            )
        if not all(isinstance(item, str) and item for item in patterns):
            raise ConfigError(
                f"{rules_path}: Regel {index} ('{category}') enthält leere oder "
                "nicht-textuelle Muster."
            )

        compiled: list[re.Pattern[str]] = []
        for pattern in patterns:
            try:
                compiled.append(re.compile(pattern, re.IGNORECASE))
            except re.error as exc:
                raise ConfigError(
                    f"{rules_path}: Ungültiges Regex-Muster {pattern!r} in "
                    f"Regel '{category}': {exc}"
                ) from exc

        rules.append(CategoryRule(category=category.strip(), patterns=tuple(compiled)))

    return rules


def load_budget(path: Path | str | None = None) -> BudgetConfig:
    """Lädt Budgetgrenzen aus einer JSON-Datei.

    Args:
        path: Optionaler Pfad. Ohne Angabe wird die mitgelieferte
            Standarddatei ``finanzblick/config/budget.json`` verwendet.

    Returns:
        ``BudgetConfig`` mit Grenzen als ``Decimal``.

    Raises:
        ConfigError: Wenn die Datei fehlt, ungültiges JSON enthält oder
            Grenzen keine positiven Zahlen sind.
    """
    budget_path = Path(path) if path is not None else DEFAULT_BUDGET_PATH
    data = _load_json(budget_path)

    if not isinstance(data, dict) or not isinstance(data.get("limits"), dict):
        raise ConfigError(f"{budget_path}: Es wird ein Objekt mit einer Map 'limits' erwartet.")

    limits: dict[str, Decimal] = {}
    for category, raw_limit in data["limits"].items():
        if not isinstance(category, str) or not category.strip():
            raise ConfigError(f"{budget_path}: Ungültiger Kategoriename.")
        if isinstance(raw_limit, bool) or not isinstance(raw_limit, (int, float, str)):
            raise ConfigError(
                f"{budget_path}: Limit für '{category}' muss eine Zahl sein."
            )
        try:
            limit = Decimal(str(raw_limit))
        except InvalidOperation as exc:
            raise ConfigError(
                f"{budget_path}: Limit für '{category}' ist keine gültige Zahl: {raw_limit!r}"
            ) from exc
        if limit <= 0:
            raise ConfigError(
                f"{budget_path}: Limit für '{category}' muss größer als 0 sein."
            )
        limits[category.strip()] = limit.quantize(Decimal("0.01"))

    currency = data.get("currency", "EUR")
    if not isinstance(currency, str) or not currency.strip():
        currency = "EUR"

    return BudgetConfig(limits=limits, currency=currency)
