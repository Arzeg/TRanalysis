# Portfolio-Benchmark-Tool — „Schlage ich den Markt?"

Lokales Python-CLI, das deine **TradeRepublic**-Aktivität gegen einen MSCI-World-ETF
(iShares Core, `EUNL.DE`) vergleicht — mit echten historischen Kursen.
Beantwortet die Frage: **Schlägt mein aktives Handeln den Markt, oder wäre ein
ETF besser gewesen?**

Reines lokales Tool. Kein Server, keine Cloud, keine Credentials im Repo. Deine
Finanzdaten verlassen deinen Rechner nicht.

---

## Inhalt
1. [Was das Tool zeigt](#was-das-tool-zeigt)
2. [Status & getestete Versionen](#status--getestete-versionen)
3. [Installation](#installation)
4. [Beispiel-Ausgabe (Demo mit Dummy-Daten)](#beispiel-ausgabe-demo-mit-dummy-daten)
5. [Schnellstart](#schnellstart)
6. [Ein neues Konto einrichten](#ein-neues-konto-einrichten)
7. [Ein bestehendes Konto aktualisieren](#ein-bestehendes-konto-aktualisieren)
8. [Mehrere Konten / fremdes Portfolio](#mehrere-konten--fremdes-portfolio)
9. [Windows-Nutzung](#windows-nutzung)
10. [Befehlsreferenz](#befehlsreferenz)
11. [Die Ausgabe verstehen](#die-ausgabe-verstehen)
12. [Datenschutz & Sicherheit](#datenschutz--sicherheit)
13. [Annahmen & Grenzen](#annahmen--grenzen)
14. [Roadmap](#roadmap)
15. [Projektstruktur](#projektstruktur)

---

## Was das Tool zeigt

Drei Sichten plus optionale Steuer-Auswertung:

- **Sicht 1 — Investieren vs. Markt:** robuster **Euro-Vergleich** bei identischem
  Kaufverhalten (dein zurückgeflossenes Geld + Depotwert heute vs. ein ETF-Schatten,
  der jeden Kauf zeitgleich in `EUNL.DE` getätigt hätte). XIRR nur sekundär.
- **Sicht 2 — Cash-Drag:** Schätzung, wie viel Rendite dir ungenutzt herumliegendes
  Cash gekostet hat (Ø-Cash × ETF-Rendite − erhaltene Zinsen).
- **Sicht 3 — Trading-Qualität:** Trefferquote, Profit-Faktor, Ø-Gewinn/-Verlust,
  Klumpenrisiko — aus deinen realisierten Trades.
- **Nachsteuer (`--steuer`):** Sparerpauschbetrag + Steuerschätzung + echte einbehaltene Steuer.
- **Harvesting (`--harvesting`):** Verlustverrechnungs-Board (welche Verluste kannst du
  ernten, wie viel Gewinn steuerfrei realisieren).

---

## Status & getestete Versionen

| Komponente | Stand | getestet |
|---|---|:---:|
| Python | 3.14 | ✅ |
| Betriebssystem | Linux (Manjaro) | ✅ |
| Windows / macOS | sollte laufen | ⚠️ ungetestet |
| Kursdaten | `yfinance`, Ticker `EUNL.DE` | ✅ |
| Datenexport | **`pytr` 0.4.9** (inoffiziell) als Referenz | ✅ |

> **`pytr`** ist eine **inoffizielle** Bibliothek (AGB-Graubereich von TradeRepublic) und
> dient hier als Referenz für den Datenexport. Versionen werden bewusst gepinnt
> (`requirements.txt`), da sich die inoffizielle API ändern kann. Nur lokal verwenden.

---

## Installation

```bash
git clone <repo-url>
cd Trading-Performance-Tracker
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/playwright install chromium     # Browser für den pytr-Login
```
Getestet mit Python 3.14 (Wheels vorhanden). Falls auf einem System keine Wheels bauen:
venv mit Python 3.12/3.13 anlegen.

---

## Beispiel-Ausgabe (Demo mit Dummy-Daten)

Du willst sehen, wie das Tool aussieht, **ohne** eigenes TR-Konto? Im Repo liegt ein
anonymer Beispiel-Export unter `examples/dummy_export/`:

```bash
.venv/bin/python main.py --tr-export examples/dummy_export --depotwert 1350 --steuer
```

Ausgabe (erfundene Daten — hier liegt das Beispiel-Depot *hinter* dem Markt):

```
════════════════════════════════════════════════════════════════
     SCHLAGE ICH DEN MARKT?  —  TradeRepublic vs. MSCI World
════════════════════════════════════════════════════════════════
  Zeitraum:   2023-02-01 – 2026-06-19
  Benchmark:  iShares Core MSCI World (EUNL.DE)

┌─ SICHT 1: Dein Investieren vs. MSCI World ──────────────────
│  Kapitaleinsatz:           3.300,00 €  (5 Käufe)
│  Rückflüsse:               2.085,00 €  (3 Verkäufe)
│  Dividenden:                  19,00 €
│  Depotwert heute:          1.350,00 €
│
│  Bei IDENTISCHEM Kaufverhalten zurückgeflossen + Depot heute:
│    Du (deine Picks):           3.454,00 €   Gewinn 154,00 €
│    MSCI World (EUNL):          4.288,83 €   Gewinn 988,83 €
│
│  ▶ Deine Auswahl liegt 834,83 € HINTER dem MSCI World.
│
│  (Sekundär) Geldgewichtete XIRR p.a. – wegen High-Turnover
│   überempfindlich gegenüber dem Depotwert, daher nur Orientierung:
│    Deine XIRR +3,04 %  vs.  ETF +18,23 %
└───────────────────────────────────────────────────────────────

┌─ SICHT 2: Cash-Drag (kostet mich herumliegendes Cash Rendite?) ─
│  Ø ungenutztes Cash:              2.250,77 €  (über 1234 Tage)
│  Aktueller Cash-Bestand:          2.807,00 €
│  Erhaltene Guthabenzinsen:           32,00 €
│  Hypothet. im ETF gewachsen:      1.666,45 €  (ETF +74,04 % im Zeitraum)
│  ▶ Geschätzter Cash-Drag:  ~1.634,45 € entgangen ggü. ETF.
└───────────────────────────────────────────────────────────────

┌─ SICHT 3: Trading-Qualität – zocke ich oder kann ich's? ──────
│  Abgeschlossene Trades:     3   (Trefferquote 67 %)
│  Ø-Gewinn / Ø-Verlust:   92,50 € / -200,00 €
│  Profit-Faktor:          0.93   (Σ Gewinne ÷ Σ Verluste; >1 = profitabel)
│  Bester Trade:        125,00 €  (Mustermann Tech)
│  Schlechtester:      -200,00 €  (Demo Motors)
│  Klumpenrisiko:   größte Position 48 % des Einsatzes (Mustermann Tech), 3 Werte gesamt
└───────────────────────────────────────────────────────────────

  Grobe Orientierung (Pauschalrendite auf die Investment-Cashflows):
    6 % → 1.533,74 €   |   8 % → 1.651,34 €

┌─ NACHSTEUER (Freibetrag 1.000,00 €/Jahr, Satz 26,4 %) ─
│  ▶ Netto-Steuerlast gesamt:              29,00 €
│  ▶ Dein Gewinn NACH Steuer:             125,00 €
└───────────────────────────────────────────────────────────────
```
(Für die Demo werden EUNL.DE-Kurse online geladen — Internet nötig.)

---

## Schnellstart

Wenn alles eingerichtet ist und du nur das aktuelle Bild deines Hauptkontos willst:

```bash
cd Trading-Performance-Tracker
./aktualisieren.sh
```
Das Skript loggt dich ein, zieht frische Daten und fragt deinen Depotwert ab.

---

## Ein neues Konto einrichten

**1. Bei TradeRepublic einloggen** (interaktiv, dein 2FA in der TR-App):
```bash
cd Trading-Performance-Tracker
.venv/bin/pytr login
```
Telefonnummer + PIN eingeben, Push-/SMS-Anfrage in der App bestätigen. Ohne
`--store_credentials` wird **nichts** dauerhaft gespeichert.

**2. Daten ziehen** (komplette Historie — **keine** `--last_days`-Begrenzung!):
```bash
.venv/bin/pytr dl_docs data/tr_export
```
Erzeugt `account_transactions.csv` (das die Auswertung liest) und lädt deine
PDF-Belege.

**3. Depotwert ablesen.** In der TR-App den aktuellen **Brokerage**-Wert (Summe der
offenen Positionen) ansehen — *eine* Zahl. Der Cash-Bestand wird automatisch aus den
Daten rekonstruiert.

**4. Auswerten:**
```bash
.venv/bin/python main.py --tr-export data/tr_export --depotwert 4709.95 --steuer
```
`4709.95` durch deinen Brokerage-Wert ersetzen. Für die Verlustverrechnungs-Beratung
zusätzlich `--harvesting` anhängen.

---

## Ein bestehendes Konto aktualisieren

**Bequem (Hauptkonto):**
```bash
cd Trading-Performance-Tracker
./aktualisieren.sh
```

**Manuell:**
```bash
.venv/bin/pytr login
.venv/bin/pytr dl_docs data/tr_export        # frischt account_transactions.csv auf
.venv/bin/python main.py --tr-export data/tr_export --depotwert <neuer App-Wert> --steuer
```

**Nur neu rechnen ohne neue TR-Daten:** Login/Export überspringen, direkt `main.py`
mit neuem `--depotwert` aufrufen.

---

## Mehrere Konten / fremdes Portfolio

Die **Analyse vermischt nie zwei Portfolios** — sie wertet immer genau einen
Export-Ordner aus. Damit auch der **Export** sauber bleibt, bekommt jedes Konto einen
**eigenen Ordner**. Am einfachsten per Skript mit Namen:

```bash
./aktualisieren.sh freund      # -> eigener Ordner data/tr_export_freund
```
Das Skript legt automatisch `data/tr_export_<name>` an und isoliert das Konto
vollständig; dein Hauptkonto (`data/tr_export`) bleibt unberührt.

**Manuell** identisch (mit Einwilligung der Person, deren 2FA):
```bash
.venv/bin/pytr login
.venv/bin/pytr dl_docs data/tr_export_freund
.venv/bin/python main.py --tr-export data/tr_export_freund --depotwert <sein Wert>
```

Drei Dinge, die das Skript für dich absichert:
1. **Eigener Ordner pro Konto** (sonst könnte pytrs Event-Datenbank Daten vermischen).
2. **Keine gespeicherten Zugangsdaten** (nie `--store_credentials`; das Skript warnt,
   falls `~/.pytr/credentials` existiert).
3. **Steuer-Defaults sind deine** (`config.toml`: 1.000 € Freibetrag, keine Kirchensteuer)
   — für ein fremdes Konto ggf. anpassen oder `--steuer` weglassen.

---

## Windows-Nutzung

Das Tool ist plattformunabhängiger Python-Code und sollte unter Windows laufen
(**ungetestet**). Unterschiede zu Linux:

- Pfade mit Backslash, venv unter `.venv\Scripts\`:
  ```powershell
  python -m venv .venv
  .venv\Scripts\pip install -r requirements.txt
  .venv\Scripts\playwright install chromium

  .venv\Scripts\pytr login
  .venv\Scripts\pytr dl_docs data\tr_export
  .venv\Scripts\python main.py --tr-export data\tr_export --depotwert 4709.95 --steuer
  ```
- Das `aktualisieren.sh`-Skript ist ein **Bash**-Skript und läuft nicht in der nativen
  PowerShell/CMD. Optionen: die drei Befehle oben manuell ausführen, **oder** das Skript
  in **Git Bash** / **WSL** starten.

---

## Befehlsreferenz

### Auswertung — `main.py`
| Flag | Pflicht | Bedeutung |
|------|:---:|------|
| `--tr-export DIR` | ja | Ordner mit dem pytr-Export (`account_transactions.csv`) |
| `--depotwert ZAHL` | ja | aktueller Gesamtwert der offenen Positionen in EUR (aus TR-App) |
| `--steuer` | nein | Nachsteuer-Layer (Sparerpauschbetrag + Steuerschätzung + echte Steuer) |
| `--harvesting` | nein | interaktive Verlustverrechnungs-/Harvesting-Analyse |
| `--no-cache` | nein | EUNL.DE-Kurse frisch von yfinance laden statt aus dem Cache |
| `--config DATEI` | nein | abweichende Konfigurationsdatei (Standard: `config.toml`) |

### Datenexport — `pytr` (inoffiziell, nur lokal)
| Befehl | Bedeutung |
|--------|------|
| `.venv/bin/pytr login` | Login (Telefon + PIN + 2FA). Ohne `--store_credentials` wird nichts gespeichert |
| `.venv/bin/pytr dl_docs DIR` | lädt Belege + erzeugt `account_transactions.csv` in DIR |

### Komfort
| Befehl | Bedeutung |
|--------|------|
| `./aktualisieren.sh` | Login → Daten ziehen → Auswertung (Hauptkonto `data/tr_export`) |
| `./aktualisieren.sh <name>` | dasselbe für ein separates Konto → `data/tr_export_<name>` |

---

## Die Ausgabe verstehen

- **Sicht 1 (Hauptzahl):** „Deine Auswahl liegt X € vor/hinter dem MSCI World." Der
  ehrliche Vergleich bei identischem Kaufverhalten. Die XIRR daneben ist nur grobe
  Orientierung — bei hohem Umschlag mit kleinem Nettokapital reagiert sie stark auf
  den Depotwert.
- **Sicht 2 (Cash-Drag):** grobe Schätzung der entgangenen Rendite durch ungenutztes Cash.
- **Sicht 3 (Trading-Qualität):** Trefferquote > 50 % und Profit-Faktor > 1 = profitabel.
- **Nachsteuer:** Kapitalerträge (Gewinne + Dividenden + Zinsen) je Jahr gegen den
  Freibetrag, geschätzte Steuer und die tatsächlich einbehaltene Steuer.
- **Harvesting:** offene Verlierer/Gewinner, erntbare Verluste und wie viel Gewinn du
  nach Freibetrag + Verlusttopf steuerfrei realisieren könntest.

Vor dem Report listet das Tool die rekonstruierten **offenen Positionen** — zur Kontrolle
deines Depotwerts.

---

## Datenschutz & Sicherheit

- **Alles bleibt lokal.** `main.py` lädt nichts hoch; es liest nur lokale Dateien.
  `data/` und `cache/` sind ge-`.gitignore`-t und landen nie im Repo.
- **pytr ist inoffiziell**, nur lokal nutzen. Im Code geprüft: pytr spricht ausschließlich
  mit TradeRepublics eigenen Servern — Zugangsdaten/2FA gehen nur dorthin, nie an Dritte.
- **Keine gespeicherten Zugangsdaten** by default (`--store_credentials` weglassen).
- **Fremde Konten** nur mit Einwilligung der Person und deren eigenem 2FA auswerten.

---

## Annahmen & Grenzen

- **Brutto/vorsteuerlich** auf beiden Seiten (Verkauf = gutgeschrieben + einbehaltene Steuer).
- **EUNL.DE thesaurierend** → Kurs als Total-Return-Näherung.
- **Cash-Drag** und **Nachsteuer-ETF-Vergleich** sind grobe Schätzungen, klar gelabelt.
- **Sicht-3-Risiko** basiert auf realisierten Trades (echte Volatilität/Drawdown = Roadmap).
- **Gratis-/Saveback-Aktien** ohne Kauf-Cashflow werden als reiner Ertrag erfasst.
- Abgelehnte/abgebrochene Kartenbuchungen werden ignoriert.

---

## Roadmap

- **Risiko Stufe A2:** echte Volatilität + Max-Drawdown (braucht historische Einzelkurse).
- **Exakter ETF-Nachsteuer-Vergleich** mit 30 % Teilfreistellung beider Seiten.
- **pytr-Automatisierung** des Exports (bleibt inoffiziell, nur lokal).
- Größere Vision (Projektionen, „echt oder Glück", Konsum→Sparquote) — siehe Projektnotizen.

---

## Projektstruktur

```
main.py                     CLI-Einstieg
aktualisieren.sh            Komfort-Skript: Login + Export + Auswertung
config.toml                 Ticker, Pauschalsätze, Steuersätze
requirements.txt            yfinance, openpyxl, pytr
examples/dummy_export/      anonymer Beispiel-Export für die Demo
src/
  modell.py                 Transaktion, Lot, Cashflow, Auswertung
  xirr.py                   XIRR (scipy-frei: Newton + Bisektion)
  positionen.py             FIFO-Lot-Engine (eigene + ETF-Cashflows)
  benchmark.py              EUNL.DE-Kurse laden + cachen
  cashdrag.py               Cash-Drag-Schätzung (Sicht 2)
  risiko.py                 Trading-Qualität aus realisierten Trades (Sicht 3)
  steuer.py                 Sparerpauschbetrag + Nachsteuer-Schätzung
  harvesting.py             Verlustverrechnung / Tax-Loss-Harvesting
  report.py                 Konsolen-Report
  importers/
    base.py                 Adapter-Interface
    csv_tr.py               TR-Export (account_transactions.csv)
data/   cache/              lokal, .gitignore-t (Exporte / Kurscache)
```
