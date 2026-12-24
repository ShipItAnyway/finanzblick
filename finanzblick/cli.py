"""Kommandozeilenschnittstelle von FinanzBlick."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

from . import __version__
from .analytics import analyze
from .categorize import categorize_transactions
from .config import ConfigError, load_budget, load_rules
from .demo import write_demo_csv
from .parsers import ParseError, parse_csv
from .report import render_console, render_html


def build_parser() -> argparse.ArgumentParser:
    """Baut den Argumentparser für alle Unterbefehle."""
    parser = argparse.ArgumentParser(
        prog="finanzblick",
        description=(
            "FinanzBlick liest Bankumsätze aus CSV-Dateien, kategorisiert sie "
            "und erstellt eine Auswertung mit Sparquote, Abos, Budgets und HTML-Report."
        ),
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")

    subparsers = parser.add_subparsers(dest="command", required=True)

    analyze_parser = subparsers.add_parser(
        "analyze",
        help="CSV-Datei auswerten und Bericht ausgeben",
    )
    analyze_parser.add_argument("csv", type=Path, help="Pfad zur Bank-CSV")
    analyze_parser.add_argument(
        "--html",
        type=Path,
        default=None,
        metavar="DATEI",
        help="HTML-Report in diese Datei schreiben (optional)",
    )
    analyze_parser.add_argument(
        "--rules",
        type=Path,
        default=None,
        metavar="DATEI",
        help="Eigene Kategorisierungsregeln (JSON) statt der Standardregeln",
    )
    analyze_parser.add_argument(
        "--budget",
        type=Path,
        default=None,
        metavar="DATEI",
        help="Eigene Budgetgrenzen (JSON) statt der Standardbudgets",
    )

    demo_parser = subparsers.add_parser(
        "demo",
        help="Deterministische Demo-CSV erzeugen",
    )
    demo_parser.add_argument(
        "--output",
        type=Path,
        default=Path("examples/demo_umsatz.csv"),
        metavar="DATEI",
        help="Zielpfad der Demo-CSV (Standard: examples/demo_umsatz.csv)",
    )

    return parser


def _run_analyze(args: argparse.Namespace) -> int:
    result = parse_csv(args.csv)
    rules = load_rules(args.rules)
    budget = load_budget(args.budget)

    if not result.transactions:
        print("Keine gültigen Buchungen in der CSV-Datei gefunden.", file=sys.stderr)
        return 1

    categorized = categorize_transactions(result.transactions, rules)
    analysis = analyze(categorized, budget.limits)

    print(render_console(analysis))

    if result.skipped:
        print(
            f"\nHinweis: {len(result.skipped)} Zeile(n) konnten nicht gelesen werden.",
            file=sys.stderr,
        )
        for skipped in result.skipped[:5]:
            print(
                f"  Zeile {skipped.line_number}: {skipped.reason}",
                file=sys.stderr,
            )
        if len(result.skipped) > 5:
            print("  … weitere übersprungene Zeilen werden hier nicht angezeigt.", file=sys.stderr)

    if args.html is not None:
        html_report = render_html(analysis)
        try:
            args.html.parent.mkdir(parents=True, exist_ok=True)
            args.html.write_text(html_report, encoding="utf-8")
        except OSError as exc:
            print(f"HTML-Report konnte nicht geschrieben werden: {exc}", file=sys.stderr)
            return 1
        print(f"\nHTML-Report geschrieben: {args.html}")

    return 0


def _run_demo(args: argparse.Namespace) -> int:
    count, path = write_demo_csv(args.output)
    print(f"Demo-CSV mit {count} Buchungen erstellt: {path}")
    print(f"Nächster Schritt: python -m finanzblick analyze {path} --html report.html")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """Hauptfunktion der CLI.

    Returns:
        Exit-Code: 0 bei Erfolg, 1 bei leeren/falschen Daten, 2 bei
        Konfigurations- oder Parserfehlern.
    """
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if args.command == "analyze":
            return _run_analyze(args)
        if args.command == "demo":
            return _run_demo(args)
    except (ParseError, ConfigError) as exc:
        print(f"Fehler: {exc}", file=sys.stderr)
        return 2

    parser.print_help()
    return 0
