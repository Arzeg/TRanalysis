# CLAUDE.md — Portfolio-Benchmark-Tool

Lokales CLI: beantwortet „Schlägt mein Handeln den MSCI World, oder wäre ein ETF besser?".
Alles auf Deutsch. Reines lokales Script, kein Web/Server, keine Credentials im Repo.

## Datenquelle
- Einziger Modus: echter pytr-Export (`--tr-export DIR`). Die Auswertung liest
  `account_transactions.csv` (pytrs dedupliziertes Cash-Ledger: Trades mit ISIN/Stück/
  Gebühren/Steuern, Dividenden, Zinsen, Ein-/Auszahlungen, Konsum).
- Pfad A (Excel) wurde entfernt; `examples/dummy_export/` ist ein anonymer Demo-Export.

## Methodik (drei Sichten + Steuer)
- **Sicht 1 — Investieren vs. Markt.** Hauptzahl = **Euro-Vergleich** bei identischem
  Kaufverhalten: zurückgeflossenes Geld + Depotwert heute (du) vs. ETF-Schatten (EUNL.DE,
  Kaufzeitpunkt-FIFO). XIRR nur **sekundär** — bei High-Turnover (kleines Nettokapital,
  großer Umschlag) ist sie überempfindlich gegenüber dem Depotwert.
- **Sicht 2 — Cash-Drag.** KEINE Konto-XIRR (durch Gehalt/Konsum-Durchsatz unbrauchbar).
  Stattdessen robuste Schätzung: Ø-Cash × ETF-Gesamtrendite − erhaltene Zinsen.
- **Sicht 3 — Trading-Qualität (`risiko.py`).** Aus realisierten Trades: Trefferquote,
  Profit-Faktor, Ø-Gewinn/-Verlust, Klumpenrisiko. (Echte Volatilität/Drawdown = A2, bewusst
  nicht gebaut: bräuchte historische Einzelkurse.)
- **Nachsteuer (`--steuer`).** Sparerpauschbetrag gegen ALLE Kapitalerträge (Gewinne+
  Dividenden+Zinsen) + Steuerschätzung (KapESt+Soli+ggf. Kirche) + echte einbehaltene Steuer.
- **Harvesting (`--harvesting`, interaktiv).** Verlustverrechnung: Aktientopf vs. allgemein,
  erntbare Verluste vs. offene Gewinne, „steuerfrei realisierbar". Aktuelle Positionswerte +
  Topf-Stand tippt der Nutzer (umgeht yfinance-ISIN-Problem). Kein US-Wash-Sale-Hinweis.
- Brutto/vorsteuerlich: Verkaufs-Cashflows = gutgeschrieben + einbehaltene Steuer.
  EUNL.DE thesaurierend → Total-Return-Proxy. Konsum-Trennung über `eventType`; abgelehnte
  Kartenbuchungen raus.

## Architektur
Adapter (`importers/csv_tr.py`=TR-Export) → `Transaktion`/Cash-Ledger →
FIFO-Engine (`positionen.py`) → `cashdrag.py` / `risiko.py` / `harvesting.py` /
`xirr.py` / `benchmark.py` / `steuer.py` → `report.py`. Berechnung kennt die Datenquelle nicht.

## Befehle
```bash
.venv/bin/python main.py --tr-export data/tr_export --depotwert <EUR> [--steuer] [--harvesting]
# Demo ohne eigenes Konto:
.venv/bin/python main.py --tr-export examples/dummy_export --depotwert 1350 --steuer
# Bequem:  ./aktualisieren.sh [name]   (name -> eigener Ordner data/tr_export_<name>)
```
Datenexport (Nutzer, interaktiv): `pytr login` dann `pytr dl_docs data/tr_export`.
Setup: `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt`
(Python 3.14 getestet, Wheels ok.)

## Konventionen
- `--depotwert` = aktueller Wert der offenen Positionen (vom Nutzer aus TR abgelesen).
  Cash-Bestand wird aus dem CSV-Ledger rekonstruiert, nicht eingegeben.
- Spalten-/Event-Mapping & Annahmen in `config.toml` bzw. `csv_tr.py`-Konstanten.
- `data/` und `cache/` ge-gitignore'd. pytr ist inoffiziell, nur lokal.
