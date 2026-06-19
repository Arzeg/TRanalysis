"""Adapter für den echten TradeRepublic-Export (via pytr).

Liest `account_transactions.csv` aus dem Export-Ordner (pytrs bereits sauber
geparstes Cash-Ledger): Trades mit ISIN/Stück/Gebühren/Steuern, Dividenden,
Zinsen, Ein-/Auszahlungen, Konsum.

Brutto-Prinzip (vorsteuerlich): Die CSV-Spalte `Wert` ist der netto
gutgeschriebene/abgebuchte Betrag. Bei Verkäufen und Dividenden wird die
einbehaltene Steuer wieder hinzugerechnet; Ordergebühren bleiben als reale
Transaktionskosten abgezogen.
"""

from __future__ import annotations

import csv
from datetime import date, datetime
from pathlib import Path

from ..modell import Cashflow, Transaktion, TransaktionsTyp
from .base import TransaktionsQuelle


class TradeRepublicExportQuelle(TransaktionsQuelle):
    def __init__(self, export_dir: str | Path, config: dict | None = None):
        self.dir = Path(export_dir)
        self.csv_pfad = self.dir / "account_transactions.csv"
        self.warnungen: list[str] = []

    # --- TransaktionsQuelle-Interface (Sicht 1: Trades) -------------------
    def lade(self) -> list[Transaktion]:
        """Käufe/Verkäufe als normalisierte Transaktionen (für Sicht 1)."""
        if not self.csv_pfad.exists():
            raise FileNotFoundError(f"account_transactions.csv fehlt in {self.dir}")

        trades: list[Transaktion] = []
        for nr, r in enumerate(self._csv_zeilen(), start=2):
            typ = r["Typ"].strip()
            if typ not in ("Kauf", "Verkauf"):
                continue
            stueck = self._f(r["Stück"])
            wert = self._f(r["Wert"])            # Kauf negativ, Verkauf positiv (netto)
            gebuehr = abs(self._f(r["Gebühren"]))
            steuer = abs(self._f(r["Steuern"]))
            if stueck == 0:
                self.warnungen.append(f"CSV Zeile {nr}: {typ} ohne Stückzahl übersprungen.")
                continue

            if typ == "Kauf":
                # Wert ist bereits -(Kosten inkl. Gebühr); keine Steuer beim Kauf.
                cashflow_brutto = wert
                anzahl = stueck
            else:  # Verkauf: Brutto = gutgeschrieben + einbehaltene Steuer.
                cashflow_brutto = wert + steuer
                anzahl = -stueck

            trades.append(
                Transaktion(
                    datum=self._d(r["Datum"]),
                    typ=TransaktionsTyp.KAUF if typ == "Kauf" else TransaktionsTyp.VERKAUF,
                    firma=r["Notiz"].strip() or r["ISIN"].strip(),
                    anzahl=anzahl,
                    preis=abs(cashflow_brutto) / stueck,
                    gebuehr=gebuehr,
                    isin=r["ISIN"].strip() or None,
                    steuer=steuer,
                    cashflow_brutto=cashflow_brutto,
                    roh_zeile=nr,
                )
            )
        return trades

    # --- Dividenden (Sicht 1: zusätzlicher Ertrag) -----------------------
    def lade_dividenden(self) -> list[Cashflow]:
        cfs: list[Cashflow] = []
        for nr, r in enumerate(self._csv_zeilen(), start=2):
            if r["Typ"].strip() != "Dividende":
                continue
            brutto = self._f(r["Wert"]) + abs(self._f(r["Steuern"]))
            cfs.append(Cashflow(self._d(r["Datum"]), brutto,
                                f"Dividende {r['Notiz'].strip()}"))
        return cfs

    # --- Cash-Ledger (Sicht 2: robuste Cash-Drag-Schätzung) --------------
    def lade_cash_bewegungen(self) -> list[Cashflow]:
        """Alle Cash-Buchungen (pytr-CSV ist das deduplizierte Cash-Ledger).

        Kumuliert ergibt das den Cash-Saldo über die Zeit; daraus leitet
        cashdrag.py den zeitgewichteten Durchschnitts-Cash ab.
        """
        bew: list[Cashflow] = []
        for nr, r in enumerate(self._csv_zeilen(), start=2):
            wert = self._f(r["Wert"])
            if wert == 0:
                continue
            bew.append(Cashflow(self._d(r["Datum"]), wert, r["Typ"].strip()))
        bew.sort(key=lambda c: c.datum)
        return bew

    def summe_zinsen(self) -> float:
        return sum(self._f(r["Wert"]) for r in self._csv_zeilen()
                   if r["Typ"].strip() == "Zinsen")

    def summe_einbehaltene_steuer(self) -> float:
        """Tatsächlich einbehaltene Steuer (Betrag, positiv) aus allen Zeilen."""
        return abs(sum(self._f(r["Steuern"]) for r in self._csv_zeilen()))

    def summe_steuerrueckerstattung(self) -> float:
        return sum(self._f(r["Wert"]) for r in self._csv_zeilen()
                   if r["Typ"].strip() == "Steuerrückerstattung")

    # --- Hilfen -----------------------------------------------------------
    def _csv_zeilen(self):
        with open(self.csv_pfad, encoding="utf-8") as f:
            yield from csv.DictReader(f, delimiter=";")

    @staticmethod
    def _f(wert: str | None) -> float:
        if wert is None or str(wert).strip() == "":
            return 0.0
        return float(str(wert).strip().replace(",", "."))

    @staticmethod
    def _d(wert: str) -> date:
        s = str(wert).strip()
        # ISO mit oder ohne Zeit/Zeitzone.
        for fmt in ("%Y-%m-%dT%H:%M:%S.%f%z", "%Y-%m-%dT%H:%M:%S%z",
                    "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d"):
            try:
                return datetime.strptime(s, fmt).date()
            except ValueError:
                continue
        # Fallback: nur das Datum vor 'T'.
        return date.fromisoformat(s[:10])
