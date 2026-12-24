# FinanzBlick

**Bankumsätze aus CSV-Dateien verstehen – ohne Excel-Chaos, ohne Cloud, ohne externe Abhängigkeiten.**

FinanzBlick ist ein Kommandozeilen-Tool in Python, das exportierte Bankumsätze einliest, automatisch kategorisiert und daraus einen verständlichen Finanzbericht erstellt. Der Bericht liegt als Text in der Konsole und optional als einzelne HTML-Datei mit Diagrammen und Tabellen vor.

![Vorschau des HTML-Reports](docs/report-preview.png)

> Eine klickbare Beispiel-Ausgabe liegt im Repository unter [`docs/beispiel-report.html`](docs/beispiel-report.html).

---

## Inhaltsverzeichnis

1. [Was kann das Projekt?](#was-kann-das-projekt)
2. [Schnellstart](#schnellstart)
3. [Beispielausgabe](#beispielausgabe)
4. [Installation](#installation)
5. [Eigene Bankdaten verwenden](#eigene-bankdaten-verwenden)
6. [Kategorien anpassen](#kategorien-anpassen)
7. [Budgets anpassen](#budgets-anpassen)
8. [Wie die Auswertung funktioniert](#wie-die-auswertung-funktioniert)
9. [Architektur und Projektstruktur](#architektur-und-projektstruktur)
10. [Tests](#tests)
11. [Technische Entscheidungen](#technische-entscheidungen)
12. [Grenzen und Erweiterungsideen](#grenzen-und-erweiterungsideen)
13. [Lizenz](#lizenz)

---

## Was kann das Projekt?

- **Bank-CSVs einlesen:** erkennt typische deutsche Exporte (z. B. Sparkasse, ING, DKB) und englische Standard-CSVs automatisch anhand der Kopfzeile. Unterstützt `;`, `,` und Tabulator als Trennzeichen sowie UTF-8, Windows-1252 und Latin-1.
- **Beträge und Datumsangaben verstehen:** deutsche Formate (`1.234,56 €`, `01.01.2025`) und internationale Formate (`1,234.56`, `2025-01-01`) werden zuverlässig geparst – mit `Decimal` statt floats, damit keine Rundungsfehler entstehen.
- **Automatisch kategorisieren:** konfigurierbare Regex-Regeln ordnen Buchungen Kategorien wie *Lebensmittel*, *Miete*, *Mobilität* oder *Abos & Digital* zu.
- **Monatsübersicht:** Einnahmen, Ausgaben, Saldo und Sparquote pro Monat sowie über den gesamten Zeitraum.
- **Kategorien und Top-Händler:** zeigt, wohin das Geld fließt und wo die größten Ausgabenposten liegen.
- **Wiederkehrende Zahlungen erkennen:** findet monatliche Fixkosten und Abos (z. B. Miete, Netflix, Monatsticket) anhand von Abstand, Häufigkeit und Betragshöhe.
- **Budgets prüfen:** vergleicht die durchschnittlichen Monatsausgaben pro Kategorie mit selbst gesetzten Limits und markiert Überschreitungen.
- **HTML-Report:** eine einzelne, eigenständige HTML-Datei mit eingebettetem CSS und SVG-Diagrammen – funktioniert offline, ohne CDN oder JavaScript.
- **Demo-Modus:** erzeugt reproduzierbare Beispieldaten, sodass kein echter Bankexport zum Ausprobieren nötig ist.
- **Robuste Fehlerbehandlung:** ungültige CSV-Zeilen werden übersprungen und mit Zeilennummer und Grund gemeldet, statt den gesamten Lauf abzubrechen.

---

## Schnellstart

Voraussetzung ist lediglich **Python 3.10 oder neuer**. Es müssen keine Pakete installiert werden.

Im Projektordner:

```bash
# 1. Demo-Daten erzeugen (6 Monate, 116 fiktive Buchungen)
python3 -m finanzblick demo --output examples/demo_umsatz.csv

# 2. Auswertung in der Konsole ausgeben und HTML-Report erzeugen
python3 -m finanzblick analyze examples/demo_umsatz.csv --html docs/beispiel-report.html

# 3. HTML-Report im Browser öffnen (Linux)
xdg-open docs/beispiel-report.html
```

Unter Windows heißen die Befehle analog `python -m finanzblick ...` statt `python3 -m finanzblick ...`.

---

## Beispielausgabe

Auszug aus `python3 -m finanzblick analyze examples/demo_umsatz.csv`:

```text
FINANZBLICK – Finanzanalyse
════════════════════════════════════════════════════════════════════════
Zeitraum: 01.01.2025 – 29.06.2025  ·  6 Monat(e)  ·  116 Buchungen

ÜBERSICHT
────────────────────────────────────────────────────────────────────────
  Einnahmen:               19.910,00 €
  Ausgaben:                11.789,89 €
  Saldo:                    8.120,11 €
  Sparquote:                    40,8 %
  Ø Ausgaben pro Monat:     1.964,98 €

MONATLICHE ENTWICKLUNG
────────────────────────────────────────────────────────────────────────
Monat      Einnahmen    Ausgaben       Saldo  Sparquote
────────  ──────────  ──────────  ──────────  ─────────
Jan 2025  3.200,00 €  1.931,97 €  1.268,03 €     39,6 %
Feb 2025  3.200,00 €  1.940,77 €  1.259,23 €     39,4 %
...
WIEDERKEHRENDE ZAHLUNGEN
────────────────────────────────────────────────────────────────────────
Anbieter                          Ø Betrag  Buchungen  Ø Abstand  Monatskosten
────────────────────────────────  ────────  ─────────  ─────────  ────────────
Hausverwaltung Sonnenschein GmbH  950,00 €          6  30,2 Tage      950,00 €
E.ON                               85,00 €          6  30,2 Tage       85,00 €
BVG                                49,00 €          6  30,2 Tage       49,00 €
Vodafone                           39,99 €          6  30,2 Tage       39,99 €
Fitnessstudio                      29,90 €          6  30,2 Tage       29,90 €
Netflix                            15,99 €          6  30,2 Tage       15,99 €
Spotify                            10,99 €          6  30,2 Tage       10,99 €

BUDGETS (Durchschnitt pro Monat)
────────────────────────────────────────────────────────────────────────
Kategorie               Limit  Ø Ausgaben      Rest  Status
───────────────────  ────────  ──────────  ────────  ─────────────
Abos & Digital        60,00 €     66,97 €   -6,97 €  überschritten
Freizeit             150,00 €     37,40 €  112,60 €  im Rahmen
...
```

Der HTML-Report enthält zusätzlich ein Balkendiagramm zur Monatsentwicklung, ein Donut-Diagramm der Ausgabenkategorien, Fortschrittsbalken für Budgets und Übersichtstabellen.

---

## Installation

### Variante A: Direkt aus dem Projektordner starten

```bash
cd finanzblick
python3 -m finanzblick --help
```

Das funktioniert ohne Installation, weil das Paket `finanzblick/` im aktuellen Verzeichnis liegt.

### Variante B: Als Befehl installieren (optional)

```bash
python3 -m pip install -e .
finanzblick --help
```

Danach steht der Befehl `finanzblick` überall zur Verfügung. Die Standard-Konfigurationsdateien (Regeln und Budgets) werden als Paketdaten mitinstalliert.

### Alle Befehle im Überblick

```text
python3 -m finanzblick --help
python3 -m finanzblick --version
python3 -m finanzblick demo [--output DATEI]
python3 -m finanzblick analyze CSV [--html DATEI] [--rules DATEI] [--budget DATEI]
```

`analyze` gibt die Auswertung immer als Text aus. Mit `--html` wird zusätzlich ein HTML-Report geschrieben. Exit-Codes: `0` = Erfolg, `1` = keine gültigen Buchungen oder Schreibfehler, `2` = CSV- oder Konfigurationsfehler.

---

## Eigene Bankdaten verwenden

### 1. CSV bei der Bank exportieren

Die meisten Banken bieten einen CSV-Export der Umsätze an. FinanzBlick benötigt **mindestens zwei Spalten**:

- ein Datum (z. B. `Buchungstag`, `Datum`, `Date`)
- einen Betrag (z. B. `Betrag`, `Amount`)

Optional werden erkannt:

- Auftraggeber/Empfänger (z. B. `Auftraggeber/Empfänger`, `Empfänger`, `Payee`, `Counterparty`)
- Verwendungszweck (z. B. `Verwendungszweck`, `Beschreibung`, `Buchungstext`, `Description`, `Purpose`)

Die Zuordnung erfolgt über Spaltennamen. Metadatenzeilen oberhalb der Kopfzeile (typisch bei Sparkasse, ING und DKB) werden automatisch übersprungen. Die Kopfzeile darf innerhalb der ersten 25 Zeilen stehen.

### 2. Beispiel für eine unterstützte CSV

Sparkassen-ähnliches Format mit Semikolon und deutschen Zahlen:

```csv
Umsatzanzeige
Konto;DE12 3456 7890 1234 5678 90
Zeitraum;01.01.2025 - 30.06.2025

Buchungstag;Wertstellung;Auftraggeber/Empfänger;Verwendungszweck;Betrag;Währung
01.01.2025;01.01.2025;Acme Tech GmbH;Gehalt Januar 2025;3.200,00;EUR
05.01.2025;06.01.2025;REWE;Kartenzahlung;-42,10;EUR
```

Einfaches englisches Format mit Komma:

```csv
date,amount,description,counterparty
2025-02-01,-12.50,Coffee shop,Bean There
2025-02-02,1200.00,Salary,Employer Inc
```

**Vorzeichen-Konvention:** negative Beträge sind Ausgaben, positive Beträge sind Einnahmen.

### 3. Analyse starten

```bash
python3 -m finanzblick analyze mein_export.csv --html mein_report.html
```

### Was passiert bei fehlerhaften Zeilen?

Zeilen mit unlesbarem Datum oder Betrag werden nicht still verworfen. FinanzBlick sammelt sie mit Zeilennummer und Grund, gibt am Ende einen Hinweis auf `stderr` aus und zeigt die ersten fünf Probleme an. Der Rest der Datei wird trotzdem ausgewertet.

---

## Kategorien anpassen

Die Standardregeln liegen in [`finanzblick/config/rules.json`](finanzblick/config/rules.json). Eine Regel besteht aus einer Kategorie und einer Liste von regulären Ausdrücken:

```json
{
  "rules": [
    {
      "category": "Lebensmittel",
      "patterns": ["rewe", "edeka", "aldi", "lidl", "penny", "supermarkt"]
    },
    {
      "category": "Abos & Digital",
      "patterns": ["netflix", "spotify", "vodafone", "mobilfunk"]
    }
  ]
}
```

So funktioniert die Zuordnung:

1. FinanzBlick bildet aus **Auftraggeber/Empfänger** und **Verwendungszweck** einen Suchtext.
2. Die Regeln werden **von oben nach unten** geprüft; die **erste passende Regel gewinnt**.
3. Alle Muster werden als Regex mit `IGNORECASE` ausgewertet. Grundlegende Regex-Kenntnisse sind hilfreich (z. B. `cafe|café`, `disney\+?`).
4. Passt keine Regel, gilt: positive Beträge → `Einnahmen`, negative Beträge → `Sonstiges`.

Eigene Regeln verwendest du über:

```bash
python3 -m finanzblick analyze mein_export.csv --rules meine_regeln.json
```

Die Datei muss ein JSON-Objekt mit dem Schlüssel `rules` enthalten. Jeder Eintrag braucht `category` (nicht leer) und `patterns` (nicht leere Liste von Regex-Strings). Tipp: Spezifischere Regeln oben platzieren, allgemeinere unten. Ungültige Regex-Muster melden sich mit einer klaren Fehlermeldung inklusive Kategorie und Muster.

---

## Budgets anpassen

Die Standardbudgets stehen in [`finanzblick/config/budget.json`](finanzblick/config/budget.json):

```json
{
  "currency": "EUR",
  "limits": {
    "Lebensmittel": 350,
    "Restaurants & Cafés": 120,
    "Mobilität": 150,
    "Abos & Digital": 60,
    "Shopping": 200,
    "Freizeit": 150,
    "Gesundheit": 80
  }
}
```

Eigenes Budget verwenden:

```bash
python3 -m finanzblick analyze mein_export.csv --budget mein_budget.json
```

Die Grenzen gelten **pro Monat**. Verglichen wird der durchschnittliche Monatsverbrauch über den gesamten Auswertungszeitraum:

```text
Ø Monatsausgaben pro Kategorie = Gesamtausgaben der Kategorie / Anzahl Monate im Zeitraum
```

Kategorien mit Limit, aber ohne Ausgaben in den Daten, erscheinen mit `0,00 €` und Status „im Rahmen“. Kategorien ohne Limit werden nicht budgetiert.

---

## Wie die Auswertung funktioniert

### Datenfluss

```text
CSV-Datei
   │  parsers.parse_csv()
   │  → Encoding/Trennzeichen/Kopfzeile erkennen
   │  → Datum & Betrag parsen, Fehlerzeilen sammeln
   ▼
Transaction-Objekte (date, amount, counterparty, purpose)
   │  categorize.categorize_transactions()
   │  → Regex-Regeln anwenden, Standardkategorie setzen
   ▼
kategorisierte Transaction-Objekte
   │  analytics.analyze()
   │  → Monats-, Kategorie-, Händler-, Abo- und Budgetauswertung
   ▼
Analysis-Objekt
   ├─ report.render_console()  → Textbericht fürs Terminal
   └─ report.render_html()     → eigenständiger HTML-Report
```

### Kennzahlen

- **Saldo** = Einnahmen − Ausgaben
- **Sparquote** = Saldo / Einnahmen × 100 (in %; bei Einnahmen = 0 wird 0 % ausgegeben)
- **Ø Ausgaben pro Monat** = Gesamtausgaben / Anzahl Monate mit Buchungen
- **Kategorie-Anteil** = Ausgaben der Kategorie / Gesamtausgaben × 100

Alle Geldbeträge werden mit `decimal.Decimal` gespeichert und kaufmännisch auf zwei Nachkommastellen gerundet (`ROUND_HALF_UP`). So entstehen keine Gleitkommafehler, wie sie bei `float` typisch wären.

### Erkennung wiederkehrender Zahlungen

Die Abo-/Fixkosten-Erkennung (`analytics.detect_subscriptions`) gruppiert Ausgaben nach normalisiertem Auftraggeber (Fallback: Verwendungszweck) und akzeptiert eine Gruppe nur, wenn **alle** Kriterien erfüllt sind:

- mindestens **3 Buchungen** in mindestens **3 verschiedenen Monaten**
- nur negative Beträge (Ausgaben)
- jeder Abstand zwischen aufeinanderfolgenden Buchungen liegt zwischen **24 und 38 Tagen**, der durchschnittliche Abstand zwischen **25 und 35 Tagen** (monatlicher Rhythmus, inkl. Wochenend-Verschiebungen)
- die Beträge weichen höchstens **15 %** vom Durchschnitt der Gruppe ab (keine stark schwankenden Einkäufe)

Kategorien `Einnahmen` und `Sparen & Transfer` werden außerhalb der Erkennung gelassen, weil sie keine laufenden Kosten darstellen. Dafür werden typische Fixkosten wie Miete, Strom, Monatsticket und Abos erkannt. In der Demo-Ausgabe sind das sieben Posten mit insgesamt 1.180,87 € pro Monat.

### Kategorisierung

Die Standardregeln decken zwölf Kategorien ab: `Einnahmen`, `Miete`, `Energie & Nebenkosten`, `Lebensmittel`, `Restaurants & Cafés`, `Mobilität`, `Abos & Digital`, `Shopping`, `Gesundheit`, `Freizeit`, `Versicherungen` und `Sparen & Transfer`. Fällt eine Buchung durch alle Regeln, landet sie bei `Sonstiges` (Ausgabe) bzw. `Einnahmen` (Einnahme).

---

## Architektur und Projektstruktur

```text
finanzblick/
├── README.md
├── LICENSE
├── pyproject.toml
├── .gitignore
├── .github/
│   └── workflows/tests.yml          # CI: Tests auf Python 3.10–3.13
├── docs/
│   ├── beispiel-report.html         # generierter Demo-Report
│   └── report-preview.png           # Screenshot fürs README
├── examples/
│   └── demo_umsatz.csv              # erzeugte Demo-Buchungen
├── finanzblick/
│   ├── __init__.py                  # Version
│   ├── __main__.py                  # python -m finanzblick
│   ├── cli.py                       # Argumente, Ablaufsteuerung, Exit-Codes
│   ├── models.py                    # Transaction, ParseResult, SkippedRow
│   ├── parsers.py                   # CSV-Erkennung, Datum-/Betragsparser
│   ├── config.py                    # Regeln & Budgets laden/validieren
│   ├── categorize.py                # Regelbasierte Kategorisierung
│   ├── analytics.py                 # Kennzahlen, Abos, Budgets
│   ├── report.py                    # Konsolenbericht, SVG, HTML
│   ├── demo.py                      # deterministische Demo-Daten
│   └── config/
│       ├── rules.json               # Standard-Kategorisierungsregeln
│       └── budget.json              # Standard-Budgetgrenzen
└── tests/
    ├── test_parsers.py              # Parsing, Encoding, Fehlerzeilen
    ├── test_categorize.py           # Regeln, Konfiguration, Validierung
    ├── test_analytics.py            # Kennzahlen, Abos, Budgets
    ├── test_report.py               # Formatierung, HTML-Escaping, Diagramme
    └── test_cli.py                  # End-to-End über die CLI
```

### Verantwortlichkeiten der Module

| Modul | Aufgabe | Wichtigste Einstiegspunkte |
|---|---|---|
| `parsers.py` | CSV-Dekodierung, Kopfzeilen-/Trennzeichenerkennung, Parsen von Datum und Betrag | `parse_csv`, `parse_date`, `parse_amount` |
| `config.py` | JSON-Dateien laden, Regexe kompilieren, Budgets validieren | `load_rules`, `load_budget` |
| `categorize.py` | Buchungen anhand von Regeln kategorisieren, ohne Eingabe zu verändern | `categorize_transactions` |
| `analytics.py` | Alle fachlichen Berechnungen und Auswertungen | `analyze`, `detect_subscriptions`, `evaluate_budgets` |
| `report.py` | Text- und HTML-Darstellung, SVG-Diagramme, Formatierung | `render_console`, `render_html` |
| `demo.py` | Reproduzierbare Beispieldaten erzeugen | `write_demo_csv` |
| `cli.py` | Benutzereingaben, Fehlermeldungen, Exit-Codes | `main`, `build_parser` |

Die Module sind über einfache, typisierte Funktionen und `dataclass`-Modelle entkoppelt. Die Analyse- und Report-Schicht weiß nichts über CSV-Details; der Parser weiß nichts über Budgets. Dadurch lässt sich z. B. ein anderer Parser oder eine Datenbank-Quelle ergänzen, ohne die Auswertung zu ändern.

---

## Tests

Die Tests nutzen ausschließlich `unittest` aus der Standardbibliothek und benötigen keine Zusatzpakete:

```bash
python3 -m unittest discover -s tests -v
```

Getestet werden unter anderem:

- **Parser:** deutsches und englisches Datums-/Betragsformat, Sparkassen-CSV mit Metadaten, englische Komma-CSV, Windows-1252-Encoding, wiederholte Kopfzeilen, ungültige Zeilen mit Zeilennummer, fehlende Dateien, fehlende Pflichtspalten.
- **Konfiguration & Kategorisierung:** Standardregeln und -budgets, Reihenfolge der Regeln, Fallback-Kategorien, unveränderliche Eingabeobjekte, ungültige Regexe, kaputtes JSON, ungültige Budgetwerte inkl. `bool`.
- **Auswertung:** Monatssummen und Sparquote, Kategorieanteile, Top-Händler-Limit, Abo-Erkennung (positives und negatives Verhalten: zu selten, zu großer Betragsunterschied, wöchentlicher Rhythmus, ausgeschlossene Kategorie), Budgetstatus und Sortierung, leere Datenmengen.
- **Report:** deutsche Zahlen-/Prozentformatierung, Konsolenabschnitte, HTML-Selbstständigkeit, korrektes Escaping von HTML-Sonderzeichen, leere Auswertung.
- **CLI:** End-to-End von `demo` zu `analyze` inklusive HTML-Datei, Fehlercodes bei fehlender CSV/kaputter Konfiguration, Hinweise auf übersprungene Zeilen, eigenes Budget.

Der GitHub-Actions-Workflow `.github/workflows/tests.yml` führt die Testsuite bei jedem Push und Pull Request auf Python 3.10, 3.11, 3.12 und 3.13 aus.

---

## Technische Entscheidungen

- **Keine externen Laufzeit-Abhängigkeiten:** Alles nutzt die Python-Standardbibliothek (`csv`, `json`, `decimal`, `datetime`, `dataclasses`, `argparse`, `html`, `math`, `re`, `pathlib`). Das Projekt läuft dadurch sofort in jeder Python-3.10+-Umgebung und in CI ohne Netzwerkzugriff.
- **`Decimal` statt `float`:** Geldbeträge werden exakt als Dezimalzahlen verarbeitet und kaufmännisch gerundet.
- **Trennung von Fachlogik und Darstellung:** Analysefunktionen liefern Daten, das Report-Modul formatiert sie für Konsole oder HTML.
- **Konfiguration statt Codeänderung:** Kategorien und Budgets sind JSON-Dateien und können pro Nutzer bzw. per CLI-Flag ausgetauscht werden.
- **Fehlertoleranter Parser:** Eine kaputte Zeile stoppt nicht die gesamte Auswertung; Probleme werden sichtbar gesammelt und gemeldet.
- **Eigenständiger HTML-Report:** Eingebettetes CSS und SVG, kein JavaScript, keine externen Schriften oder CDNs – der Report funktioniert auch offline und lässt sich als E-Mail-Anhang weitergeben.
- **Sicherheit im Report:** Alle dynamischen Texte aus Buchungen/Kategorien werden mit `html.escape` escaped, damit Händlernamen mit `<` oder `&` das HTML nicht zerstören.
- **Deterministische Demo-Daten:** Der Demo-Generator nutzt einen festen Zufallsseed. Die Ausgabe ist reproduzierbar und eignet sich für Screenshots und Tests.
- **Typisierung und dokumentierte Schnittstellen:** Alle öffentlichen Funktionen haben Type Hints und Docstrings. Das erleichtert Erweiterungen und zeigt sauberen, wartbaren Code.

---

## Grenzen und Erweiterungsideen

FinanzBlick ist bewusst als lokal laufendes CLI-Tool geschnitten. Aktuell nicht enthalten:

- kein direkter Bank-API-Abgleich (Datei-Export über die Bank nötig)
- keine PDF-Kontoauszüge (nur CSV)
- keine dauerhafte Datenbank/Speicherung über mehrere Exporte hinweg
- keine manuelle Korrektur einzelner Kategorien in der Oberfläche (Regeln anpassen genügt)
- nur eine Währung (`EUR`) in der Auswertung

Naheliegende Erweiterungen:

1. **PDF-Import** über optionale Zusatzpakete wie `pypdf`.
2. **SQLite-Speicherung** für mehrere Konten und Zeiträume mit Trendvergleichen.
3. **Interaktive TUI** oder schlankes Web-Frontend auf Basis derselben Analysefunktionen.
4. **Maschinelle Kategorisierung** als Ergänzung zu Regeln (z. B. naives Bayes mit manuell gelabelten Buchungen).
5. **Export nach JSON/CSV** der kategorisierten Daten für andere Tools.

---

## Lizenz

MIT-Lizenz – siehe [`LICENSE`](LICENSE).

**Autor:** David Tretow · Entstanden als Portfolio-Projekt für den Einstieg als Junior Python Developer.
