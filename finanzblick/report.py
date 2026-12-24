"""Darstellung der Auswertung als Konsolenbericht und HTML-Report.

Der HTML-Report ist eine einzige, in sich geschlossene Datei: CSS und
SVG-Diagramme sind eingebettet, es werden keine externen Ressourcen geladen.
"""

from __future__ import annotations

import html
import math
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Sequence

from . import __version__
from .analytics import Analysis, CategorySummary, MonthlySummary, ZERO

_MONTH_NAMES = (
    "Jan",
    "Feb",
    "Mär",
    "Apr",
    "Mai",
    "Jun",
    "Jul",
    "Aug",
    "Sep",
    "Okt",
    "Nov",
    "Dez",
)

_PALETTE = (
    "#2563eb",
    "#16a34a",
    "#f59e0b",
    "#dc2626",
    "#7c3aed",
    "#0891b2",
    "#db2777",
    "#65a30d",
    "#ea580c",
    "#4f46e5",
    "#0d9488",
    "#9333ea",
)


# ---------------------------------------------------------------------------
# Formatierung
# ---------------------------------------------------------------------------
def format_eur(value: Decimal) -> str:
    """Formatiert einen Betrag deutsch: ``-1.234,56 €``."""
    rounded = value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    raw = f"{abs(rounded):,.2f}"
    formatted = raw.replace(",", "X").replace(".", ",").replace("X", ".")
    sign = "-" if rounded < 0 else ""
    return f"{sign}{formatted} €"


def format_whole_eur(value: Decimal) -> str:
    """Formatiert einen gerundeten Betrag ohne Nachkommastellen."""
    rounded = int(value.quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    sign = "-" if rounded < 0 else ""
    raw = f"{abs(rounded):,}".replace(",", ".")
    return f"{sign}{raw} €"


def format_percent(value: float) -> str:
    """Formatiert eine Prozentzahl deutsch mit einer Nachkommastelle."""
    return f"{value:.1f}".replace(".", ",") + " %"


def format_interval(value: float) -> str:
    """Formatiert einen Abstand in Tagen (z. B. ``30,0 Tage``)."""
    return f"{value:.1f}".replace(".", ",") + " Tage"


def format_month(month: str) -> str:
    """Wandelt ``2025-01`` in ``Jan 2025`` um."""
    try:
        year, month_number = month.split("-")
        name = _MONTH_NAMES[int(month_number) - 1]
    except (ValueError, IndexError):
        return month
    return f"{name} {year}"


def format_date(value: date) -> str:
    """Formatiert ein Datum als ``TT.MM.JJJJ``."""
    return value.strftime("%d.%m.%Y")


def _esc(value: object) -> str:
    """Kürzt ``html.escape`` ab."""
    return html.escape(str(value), quote=True)


# ---------------------------------------------------------------------------
# Konsolenbericht
# ---------------------------------------------------------------------------
def _render_table(
    headers: Sequence[str],
    rows: Sequence[Sequence[str]],
    right_aligned: set[int] | None = None,
) -> list[str]:
    """Rendert eine einfache Texttabelle mit Spaltenbreiten."""
    right = right_aligned or set()
    widths = [len(header) for header in headers]
    for row in rows:
        for index, cell in enumerate(row):
            widths[index] = max(widths[index], len(cell))

    def format_row(cells: Sequence[str]) -> str:
        parts = []
        for index, cell in enumerate(cells):
            if index in right:
                parts.append(cell.rjust(widths[index]))
            else:
                parts.append(cell.ljust(widths[index]))
        return "  ".join(parts).rstrip()

    lines = [format_row(headers)]
    lines.append("  ".join("─" * width for width in widths))
    for row in rows:
        lines.append(format_row(row))
    return lines


def render_console(analysis: Analysis) -> str:
    """Erstellt den textbasierten Bericht für das Terminal."""
    lines: list[str] = []
    lines.append("FINANZBLICK – Finanzanalyse")
    lines.append("═" * 72)

    if analysis.start and analysis.end:
        lines.append(
            f"Zeitraum: {format_date(analysis.start)} – {format_date(analysis.end)}"
            f"  ·  {analysis.months_count} Monat(e)"
            f"  ·  {len(analysis.transactions)} Buchungen"
        )
    else:
        lines.append("Keine Buchungen vorhanden.")
    lines.append("")

    balance = analysis.total_income - analysis.total_expenses
    lines.append("ÜBERSICHT")
    lines.append("─" * 72)
    lines.append(f"  Einnahmen:            {format_eur(analysis.total_income):>14}")
    lines.append(f"  Ausgaben:             {format_eur(analysis.total_expenses):>14}")
    lines.append(f"  Saldo:                {format_eur(balance):>14}")
    lines.append(f"  Sparquote:            {format_percent(analysis.savings_rate):>14}")
    lines.append(
        f"  Ø Ausgaben pro Monat: {format_eur(analysis.average_monthly_expenses):>14}"
    )
    lines.append("")

    lines.append("MONATLICHE ENTWICKLUNG")
    lines.append("─" * 72)
    if analysis.monthly:
        rows = [
            [
                format_month(item.month),
                format_eur(item.income),
                format_eur(item.expenses),
                format_eur(item.net),
                format_percent(item.savings_rate),
            ]
            for item in analysis.monthly
        ]
        lines.extend(
            _render_table(
                ["Monat", "Einnahmen", "Ausgaben", "Saldo", "Sparquote"],
                rows,
                right_aligned={1, 2, 3, 4},
            )
        )
    else:
        lines.append("  Keine Monatsdaten vorhanden.")
    lines.append("")

    lines.append("AUSGABEN NACH KATEGORIE")
    lines.append("─" * 72)
    if analysis.categories:
        rows = [
            [
                item.category,
                format_eur(item.total),
                format_percent(item.share),
                str(item.count),
            ]
            for item in analysis.categories
        ]
        lines.extend(
            _render_table(
                ["Kategorie", "Betrag", "Anteil", "Buchungen"],
                rows,
                right_aligned={1, 2, 3},
            )
        )
    else:
        lines.append("  Keine Ausgaben vorhanden.")
    lines.append("")

    lines.append("TOP-HÄNDLER")
    lines.append("─" * 72)
    if analysis.top_merchants:
        rows = [
            [item.name, format_eur(item.total), str(item.count)]
            for item in analysis.top_merchants
        ]
        lines.extend(
            _render_table(
                ["Händler", "Ausgaben", "Buchungen"],
                rows,
                right_aligned={1, 2},
            )
        )
    else:
        lines.append("  Keine Ausgaben vorhanden.")
    lines.append("")

    lines.append("WIEDERKEHRENDE ZAHLUNGEN")
    lines.append("─" * 72)
    if analysis.subscriptions:
        rows = [
            [
                item.name,
                format_eur(item.average_amount),
                str(item.occurrences),
                format_interval(item.average_interval_days),
                format_eur(item.monthly_cost),
            ]
            for item in analysis.subscriptions
        ]
        lines.extend(
            _render_table(
                ["Anbieter", "Ø Betrag", "Buchungen", "Ø Abstand", "Monatskosten"],
                rows,
                right_aligned={1, 2, 3, 4},
            )
        )
    else:
        lines.append("  Keine wiederkehrenden Zahlungen erkannt.")
    lines.append("")

    lines.append("BUDGETS (Durchschnitt pro Monat)")
    lines.append("─" * 72)
    if analysis.budgets:
        rows = [
            [
                item.category,
                format_eur(item.limit),
                format_eur(item.average_monthly_spend),
                format_eur(item.remaining),
                "überschritten" if item.exceeded else "im Rahmen",
            ]
            for item in analysis.budgets
        ]
        lines.extend(
            _render_table(
                ["Kategorie", "Limit", "Ø Ausgaben", "Rest", "Status"],
                rows,
                right_aligned={1, 2, 3},
            )
        )
    else:
        lines.append("  Keine Budgets konfiguriert.")

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# SVG-Diagramme
# ---------------------------------------------------------------------------
def _svg_bar_chart(monthly: Sequence[MonthlySummary]) -> str:
    """Erstellt ein gruppiertes Balkendiagramm (Einnahmen vs. Ausgaben)."""
    if not monthly:
        return '<p class="empty">Keine Monatsdaten vorhanden.</p>'

    width, height = 880, 340
    left, right, top, bottom = 78, 24, 40, 56
    plot_width = width - left - right
    plot_height = height - top - bottom

    max_value = max(
        (float(max(item.income, item.expenses)) for item in monthly), default=0.0
    )
    if max_value <= 0:
        max_value = 1.0

    parts: list[str] = []
    tick_count = 4
    for tick in range(tick_count + 1):
        value = max_value * tick / tick_count
        y = top + plot_height * (1 - tick / tick_count)
        parts.append(
            f'<line x1="{left}" y1="{y:.2f}" x2="{width - right}" y2="{y:.2f}" '
            f'stroke="#e5e7eb" stroke-width="1"/>'
        )
        parts.append(
            f'<text x="{left - 10}" y="{y + 4:.2f}" text-anchor="end" '
            f'font-size="11" fill="#6b7280">{_esc(format_whole_eur(Decimal(str(value))))}</text>'
        )

    parts.append(
        f'<line x1="{left}" y1="{top + plot_height}" x2="{width - right}" '
        f'y2="{top + plot_height}" stroke="#cbd5e1" stroke-width="1"/>'
    )

    group_width = plot_width / len(monthly)
    bar_width = min(26.0, max(6.0, group_width * 0.3))
    label_every = 1 if len(monthly) <= 12 else 2

    for index, item in enumerate(monthly):
        center = left + group_width * (index + 0.5)
        income_height = float(item.income) / max_value * plot_height
        expense_height = float(item.expenses) / max_value * plot_height
        income_y = top + plot_height - income_height
        expense_y = top + plot_height - expense_height

        parts.append(
            f'<rect x="{center - bar_width - 1:.2f}" y="{income_y:.2f}" '
            f'width="{bar_width:.2f}" height="{max(income_height, 0):.2f}" '
            f'rx="2" fill="#16a34a">'
            f"<title>{_esc(format_month(item.month))}: Einnahmen "
            f"{_esc(format_eur(item.income))}</title></rect>"
        )
        parts.append(
            f'<rect x="{center + 1:.2f}" y="{expense_y:.2f}" '
            f'width="{bar_width:.2f}" height="{max(expense_height, 0):.2f}" '
            f'rx="2" fill="#dc2626">'
            f"<title>{_esc(format_month(item.month))}: Ausgaben "
            f"{_esc(format_eur(item.expenses))}</title></rect>"
        )
        if index % label_every == 0:
            parts.append(
                f'<text x="{center:.2f}" y="{height - 20}" text-anchor="middle" '
                f'font-size="11" fill="#374151">{_esc(format_month(item.month))}</text>'
            )

    # Legende
    legend_x = width - right - 170
    parts.append(
        f'<rect x="{legend_x}" y="10" width="10" height="10" rx="2" fill="#16a34a"/>'
        f'<text x="{legend_x + 16}" y="19" font-size="12" fill="#374151">Einnahmen</text>'
        f'<rect x="{legend_x + 90}" y="10" width="10" height="10" rx="2" fill="#dc2626"/>'
        f'<text x="{legend_x + 106}" y="19" font-size="12" fill="#374151">Ausgaben</text>'
    )

    return (
        '<svg class="chart-svg" viewBox="0 0 880 340" role="img" '
        'aria-label="Balkendiagramm: Einnahmen und Ausgaben pro Monat" '
        'xmlns="http://www.w3.org/2000/svg">'
        + '<title>Einnahmen und Ausgaben pro Monat</title>'
        + "".join(parts)
        + "</svg>"
    )


def _svg_donut(categories: Sequence[CategorySummary]) -> str:
    """Erstellt ein Donut-Diagramm der Ausgaben nach Kategorie."""
    total = sum((item.total for item in categories), ZERO)
    if not categories or total <= 0:
        return '<p class="empty">Keine Ausgaben vorhanden.</p>'

    size = 240
    center = size / 2
    radius = 78
    stroke = 30
    circumference = 2 * math.pi * radius
    offset = 0.0
    segments: list[str] = []

    for index, item in enumerate(categories):
        fraction = float(item.total / total)
        segment = fraction * circumference
        color = _PALETTE[index % len(_PALETTE)]
        segments.append(
            f'<circle cx="{center}" cy="{center}" r="{radius}" fill="none" '
            f'stroke="{color}" stroke-width="{stroke}" '
            f'stroke-dasharray="{segment:.2f} {circumference - segment:.2f}" '
            f'stroke-dashoffset="{-offset:.2f}" '
            f'transform="rotate(-90 {center} {center})">'
            f"<title>{_esc(item.category)}: {_esc(format_eur(item.total))} "
            f"({_esc(format_percent(item.share))})</title></circle>"
        )
        offset += segment

    center_total = format_whole_eur(total)
    return (
        f'<svg class="donut" viewBox="0 0 {size} {size}" role="img" '
        'aria-label="Donut-Diagramm: Ausgaben nach Kategorie" '
        'xmlns="http://www.w3.org/2000/svg">'
        "<title>Ausgaben nach Kategorie</title>"
        f'<circle cx="{center}" cy="{center}" r="{radius}" fill="none" '
        f'stroke="#e5e7eb" stroke-width="{stroke}"/>'
        + "".join(segments)
        + f'<text x="{center}" y="{center - 2}" text-anchor="middle" '
        f'font-size="17" font-weight="700" fill="#111827">{_esc(center_total)}</text>'
        f'<text x="{center}" y="{center + 18}" text-anchor="middle" '
        'font-size="11" fill="#6b7280">Ausgaben gesamt</text>'
        "</svg>"
    )


# ---------------------------------------------------------------------------
# HTML-Report
# ---------------------------------------------------------------------------
_CSS = """
:root {
  --bg: #f4f6fb;
  --surface: #ffffff;
  --text: #111827;
  --muted: #6b7280;
  --border: #e5e7eb;
  --accent: #2563eb;
  --green: #16a34a;
  --red: #dc2626;
  --amber: #d97706;
  --radius: 16px;
  --shadow: 0 10px 30px rgba(15, 23, 42, 0.06);
}
* { box-sizing: border-box; }
body {
  margin: 0;
  background: var(--bg);
  color: var(--text);
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto,
    Helvetica, Arial, sans-serif;
  line-height: 1.5;
}
.container { max-width: 1120px; margin: 0 auto; padding: 32px 20px 56px; }
.hero { margin-bottom: 24px; }
.eyebrow {
  margin: 0 0 6px;
  color: var(--accent);
  font-size: 13px;
  font-weight: 700;
  letter-spacing: 0.06em;
  text-transform: uppercase;
}
h1 { margin: 0 0 8px; font-size: clamp(28px, 4vw, 38px); line-height: 1.15; }
.period { margin: 0; color: var(--muted); font-size: 14px; }
h2 { margin: 0 0 6px; font-size: 20px; }
.section { margin-top: 24px; }
.section-intro { margin: 0 0 16px; color: var(--muted); font-size: 14px; }
.cards {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
  gap: 16px;
  margin-bottom: 16px;
}
.card, .panel {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  box-shadow: var(--shadow);
}
.card { padding: 20px; }
.card-label { display: block; color: var(--muted); font-size: 13px; font-weight: 600; }
.card strong { display: block; margin: 6px 0 2px; font-size: 26px; letter-spacing: -0.02em; }
.card-hint { color: var(--muted); font-size: 12px; }
.card-income strong { color: var(--green); }
.card-expenses strong { color: var(--red); }
.card-balance strong.pos { color: var(--green); }
.card-balance strong.neg { color: var(--red); }
.card-rate strong { color: var(--accent); }
.metrics {
  display: flex;
  flex-wrap: wrap;
  gap: 12px 32px;
  padding: 16px 20px;
  margin-bottom: 8px;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
}
.metric { display: flex; flex-direction: column; gap: 2px; }
.metric-label { color: var(--muted); font-size: 12px; }
.metric-value { font-size: 15px; font-weight: 700; }
.panel { padding: 24px; }
.grid-two {
  display: grid;
  grid-template-columns: minmax(0, 1.6fr) minmax(0, 1fr);
  gap: 20px;
  align-items: start;
}
.donut-panel { text-align: center; }
.chart-svg { width: 100%; height: auto; display: block; }
.donut { width: 100%; max-width: 240px; height: auto; display: block; margin: 0 auto 16px; }
.table-wrap { overflow-x: auto; }
table { width: 100%; border-collapse: collapse; font-size: 14px; }
th {
  padding: 10px 12px;
  border-bottom: 1px solid var(--border);
  color: var(--muted);
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.05em;
  text-align: left;
  text-transform: uppercase;
  white-space: nowrap;
}
td { padding: 11px 12px; border-bottom: 1px solid var(--border); }
tr:last-child td { border-bottom: none; }
th.num, td.num { text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }
td.neg { color: var(--red); }
td.pos { color: var(--green); }
.two-tables { display: grid; gap: 16px; margin-top: 16px; }
legend, .legend { list-style: none; margin: 0; padding: 0; }
.legend { display: grid; gap: 12px; }
.legend li { display: flex; align-items: center; gap: 10px; }
.swatch { width: 12px; height: 12px; border-radius: 3px; flex: none; }
.legend-name { flex: 1; min-width: 0; overflow-wrap: anywhere; font-size: 14px; }
.legend-name small { display: block; color: var(--muted); font-size: 12px; }
.legend-value { color: var(--muted); font-size: 13px; font-variant-numeric: tabular-nums; white-space: nowrap; }
.badge {
  display: inline-block;
  padding: 3px 10px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 700;
  white-space: nowrap;
}
.badge-ok { background: #dcfce7; color: #166534; }
.badge-over { background: #fee2e2; color: #991b1b; }
.progress {
  width: 110px;
  height: 8px;
  margin-top: 6px;
  overflow: hidden;
  border-radius: 999px;
  background: #e5e7eb;
}
.progress-fill { height: 100%; border-radius: 999px; background: var(--green); }
.progress-fill.over { background: var(--red); }
.percent-note { color: var(--muted); font-size: 12px; font-variant-numeric: tabular-nums; }
.empty { margin: 0; color: var(--muted); font-style: italic; }
footer { margin-top: 32px; color: var(--muted); font-size: 12px; text-align: center; }
@media (max-width: 820px) {
  .grid-two { grid-template-columns: 1fr; }
}
@media print {
  body { background: #fff; }
  .card, .panel { box-shadow: none; }
}
""".strip()


def _html_monthly_table(analysis: Analysis) -> str:
    if not analysis.monthly:
        return '<p class="empty">Keine Monatsdaten vorhanden.</p>'
    rows = []
    for item in analysis.monthly:
        net_class = "neg" if item.net < 0 else "pos"
        rows.append(
            "<tr>"
            f"<td>{_esc(format_month(item.month))}</td>"
            f'<td class="num">{_esc(format_eur(item.income))}</td>'
            f'<td class="num">{_esc(format_eur(item.expenses))}</td>'
            f'<td class="num {net_class}">{_esc(format_eur(item.net))}</td>'
            f'<td class="num">{_esc(format_percent(item.savings_rate))}</td>'
            "</tr>"
        )
    return (
        '<div class="table-wrap"><table>'
        "<thead><tr>"
        "<th>Monat</th><th class=\"num\">Einnahmen</th><th class=\"num\">Ausgaben</th>"
        "<th class=\"num\">Saldo</th><th class=\"num\">Sparquote</th>"
        "</tr></thead><tbody>"
        + "".join(rows)
        + "</tbody></table></div>"
    )


def _html_category_donut_panel(analysis: Analysis) -> str:
    donut = _svg_donut(analysis.categories)
    return f'<div class="panel donut-panel">{donut}</div>'


def _html_category_legend_panel(analysis: Analysis) -> str:
    if not analysis.categories:
        return '<div class="panel"><p class="empty">Keine Ausgaben vorhanden.</p></div>'
    items = []
    for index, item in enumerate(analysis.categories):
        color = _PALETTE[index % len(_PALETTE)]
        booking_word = "Buchung" if item.count == 1 else "Buchungen"
        items.append(
            "<li>"
            f'<span class="swatch" style="background:{color}"></span>'
            f'<span class="legend-name">{_esc(item.category)}'
            f"<small>{item.count} {booking_word}</small></span>"
            f'<span class="legend-value">{_esc(format_eur(item.total))}'
            f" · {_esc(format_percent(item.share))}</span>"
            "</li>"
        )
    return (
        '<div class="panel">'
        '<h2 style="font-size:16px">Kategorien im Detail</h2>'
        '<p class="section-intro">Betrag, Anteil an den Gesamtausgaben und Anzahl der Buchungen.</p>'
        f'<ul class="legend">{"".join(items)}</ul>'
        "</div>"
    )


def _html_subscriptions_table(analysis: Analysis) -> str:
    if not analysis.subscriptions:
        return '<p class="empty">Keine wiederkehrenden Zahlungen erkannt.</p>'
    rows = []
    for item in analysis.subscriptions:
        rows.append(
            "<tr>"
            f"<td>{_esc(item.name)}</td>"
            f'<td class="num">{_esc(format_eur(item.average_amount))}</td>'
            f'<td class="num">{item.occurrences}</td>'
            f'<td class="num">{_esc(format_interval(item.average_interval_days))}</td>'
            f'<td class="num">{_esc(format_eur(item.monthly_cost))}</td>'
            "</tr>"
        )
    return (
        '<div class="table-wrap"><table>'
        "<thead><tr>"
        "<th>Anbieter</th><th class=\"num\">Ø Betrag</th><th class=\"num\">Buchungen</th>"
        "<th class=\"num\">Ø Abstand</th><th class=\"num\">Monatskosten</th>"
        "</tr></thead><tbody>"
        + "".join(rows)
        + "</tbody></table></div>"
    )


def _html_budgets_table(analysis: Analysis) -> str:
    if not analysis.budgets:
        return '<p class="empty">Keine Budgets konfiguriert.</p>'
    rows = []
    for item in analysis.budgets:
        percent = float(item.average_monthly_spend / item.limit * 100) if item.limit > 0 else 0.0
        bar_width = min(max(percent, 0.0), 100.0)
        fill_class = "progress-fill over" if item.exceeded else "progress-fill"
        badge_class = "badge badge-over" if item.exceeded else "badge badge-ok"
        badge_text = "überschritten" if item.exceeded else "im Rahmen"
        remaining_class = "num neg" if item.remaining < 0 else "num"
        rows.append(
            "<tr>"
            f"<td>{_esc(item.category)}</td>"
            f'<td class="num">{_esc(format_eur(item.limit))}</td>'
            f'<td class="num">{_esc(format_eur(item.average_monthly_spend))}</td>'
            f'<td class="{remaining_class}">{_esc(format_eur(item.remaining))}</td>'
            f'<td><div class="progress"><div class="{fill_class}" '
            f'style="width:{bar_width:.1f}%"></div></div>'
            f'<span class="percent-note">{_esc(format_percent(percent))}</span></td>'
            f'<td><span class="{badge_class}">{badge_text}</span></td>'
            "</tr>"
        )
    return (
        '<div class="table-wrap"><table>'
        "<thead><tr>"
        "<th>Kategorie</th><th class=\"num\">Limit</th><th class=\"num\">Ø pro Monat</th>"
        "<th class=\"num\">Rest</th><th>Auslastung</th><th>Status</th>"
        "</tr></thead><tbody>"
        + "".join(rows)
        + "</tbody></table></div>"
    )


def _html_merchants_table(analysis: Analysis) -> str:
    if not analysis.top_merchants:
        return '<p class="empty">Keine Ausgaben vorhanden.</p>'
    rows = []
    for item in analysis.top_merchants:
        rows.append(
            "<tr>"
            f"<td>{_esc(item.name)}</td>"
            f'<td class="num">{_esc(format_eur(item.total))}</td>'
            f'<td class="num">{item.count}</td>'
            "</tr>"
        )
    return (
        '<div class="table-wrap"><table>'
        "<thead><tr>"
        "<th>Händler</th><th class=\"num\">Ausgaben</th><th class=\"num\">Buchungen</th>"
        "</tr></thead><tbody>"
        + "".join(rows)
        + "</tbody></table></div>"
    )


def render_html(analysis: Analysis) -> str:
    """Erstellt einen eigenständigen HTML-Report mit Diagrammen und Tabellen.

    Alle Texte aus den Buchungen werden HTML-escaped, sodass auch
    Sonderzeichen in Händlernamen oder Kategorien sicher dargestellt werden.
    """
    if analysis.start and analysis.end:
        period = (
            f"Zeitraum: {format_date(analysis.start)} – {format_date(analysis.end)}"
            f" · {analysis.months_count} Monat(e)"
            f" · {len(analysis.transactions)} Buchungen"
        )
    else:
        period = "Keine Buchungen vorhanden"

    balance = analysis.total_income - analysis.total_expenses
    balance_class = "neg" if balance < 0 else "pos"

    largest_category = (
        f"{analysis.categories[0].category} "
        f"({format_eur(analysis.categories[0].total)})"
        if analysis.categories
        else "–"
    )
    subscription_total = sum(
        (item.monthly_cost for item in analysis.subscriptions), ZERO
    )
    subscription_count = len(analysis.subscriptions)
    subscription_word = "Zahlung" if subscription_count == 1 else "Zahlungen"

    return f"""<!DOCTYPE html>
<html lang="de">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>FinanzBlick – Finanzanalyse</title>
<style>
{_CSS}
</style>
</head>
<body>
<main class="container">
  <header class="hero">
    <p class="eyebrow">FinanzBlick · Persönliche Finanzanalyse</p>
    <h1>Deine Finanzen auf einen Blick</h1>
    <p class="period">{_esc(period)}</p>
  </header>

  <section class="cards" aria-label="Kennzahlen">
    <div class="card card-income">
      <span class="card-label">Einnahmen</span>
      <strong>{_esc(format_eur(analysis.total_income))}</strong>
      <span class="card-hint">Gesamt im Zeitraum</span>
    </div>
    <div class="card card-expenses">
      <span class="card-label">Ausgaben</span>
      <strong>{_esc(format_eur(analysis.total_expenses))}</strong>
      <span class="card-hint">Gesamt im Zeitraum</span>
    </div>
    <div class="card card-balance">
      <span class="card-label">Saldo</span>
      <strong class="{balance_class}">{_esc(format_eur(balance))}</strong>
      <span class="card-hint">Einnahmen minus Ausgaben</span>
    </div>
    <div class="card card-rate">
      <span class="card-label">Sparquote</span>
      <strong>{_esc(format_percent(analysis.savings_rate))}</strong>
      <span class="card-hint">Anteil des Saldos an den Einnahmen</span>
    </div>
  </section>

  <section class="metrics" aria-label="Weitere Kennzahlen">
    <div class="metric">
      <span class="metric-label">Ø Ausgaben pro Monat</span>
      <span class="metric-value">{_esc(format_eur(analysis.average_monthly_expenses))}</span>
    </div>
    <div class="metric">
      <span class="metric-label">Größte Kategorie</span>
      <span class="metric-value">{_esc(largest_category)}</span>
    </div>
    <div class="metric">
      <span class="metric-label">Wiederkehrende Zahlungen ({subscription_count} {subscription_word})</span>
      <span class="metric-value">{_esc(format_eur(subscription_total))} pro Monat</span>
    </div>
  </section>

  <section class="section">
    <h2>Monatliche Entwicklung</h2>
    <p class="section-intro">Einnahmen, Ausgaben und Sparquote im Vergleich der Monate.</p>
    <div class="panel">
      {_svg_bar_chart(analysis.monthly)}
      <div style="margin-top:16px">{_html_monthly_table(analysis)}</div>
    </div>
  </section>

  <section class="section">
    <h2>Ausgaben nach Kategorie</h2>
    <p class="section-intro">Welche Bereiche den größten Anteil an deinen Ausgaben haben.</p>
    <div class="grid-two">
      {_html_category_donut_panel(analysis)}
      {_html_category_legend_panel(analysis)}
    </div>
  </section>

  <section class="section">
    <h2>Wiederkehrende Zahlungen</h2>
    <p class="section-intro">
      Erkannt als monatliche Zahlungen mit mindestens 3 Buchungen,
      ähnlichem Betrag und monatlichem Abstand (Fixkosten wie Miete und Abos).
    </p>
    <div class="panel">{_html_subscriptions_table(analysis)}</div>
  </section>

  <section class="section">
    <h2>Budgets</h2>
    <p class="section-intro">
      Durchschnittliche Ausgaben pro Monat im Vergleich zu deinen selbst gesetzten Limits.
    </p>
    <div class="panel">{_html_budgets_table(analysis)}</div>
  </section>

  <section class="section">
    <h2>Top-Händler</h2>
    <p class="section-intro">Bei welchen Händlern insgesamt am meisten Geld ausgegeben wurde.</p>
    <div class="panel">{_html_merchants_table(analysis)}</div>
  </section>

  <footer>
    FinanzBlick v{_esc(__version__)} · Lokal erstellt mit Python · Alle Angaben ohne Gewähr
  </footer>
</main>
</body>
</html>
"""
