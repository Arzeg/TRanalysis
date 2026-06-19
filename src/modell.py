"""Datenmodell: normalisierte Transaktionen, FIFO-Lots und Cashflows.

Bewusst quellenunabhängig – die Berechnungslogik sieht ausschließlich diese
Objekte, nie eine XLSX-Zeile oder CSV-Spalte. Dadurch lässt sich später ein
zweiter Import-Adapter (echter TR-Export, pytr) einhängen, ohne die Rechnung
anzufassen.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from enum import Enum


class TransaktionsTyp(str, Enum):
    """Transaktionsarten. Pfad A (XLSX) nutzt nur KAUF/VERKAUF; Pfad B (echter
    TR-Export) nutzt zusätzlich die Konto-Events für die Cash-Drag-Sicht.
    """

    KAUF = "Kauf"
    VERKAUF = "Verkauf"
    DIVIDENDE = "Dividende"
    EINZAHLUNG = "Einzahlung"      # Geld in TR (Sparrate, Überweisung)
    AUSZAHLUNG = "Auszahlung"      # Geld aufs Bankkonto zurück
    KONSUM = "Konsum"             # Kartenzahlung (Lebensmittel, Tanken, …)
    ZINSEN = "Zinsen"            # Guthabenzins auf Cash
    SPARPLAN = "Sparplan"
    GEBUEHR = "Gebühr"
    STEUER = "Steuer"


@dataclass
class Transaktion:
    """Eine einzelne, normalisierte Transaktion aus dem Trade-Log.

    `anzahl` ist vorzeichenbehaftet wie in der Quelle (Kauf positiv, Verkauf
    negativ). `preis` ist der Stückpreis in EUR (immer positiv). `roh` hält
    die Originalzeilennummer für Nachverfolgung/Fehlermeldungen.
    """

    datum: date
    typ: TransaktionsTyp
    firma: str
    anzahl: float
    preis: float
    gebuehr: float = 0.0
    isin: str | None = None
    steuer: float = 0.0                 # bei Verkauf einbehaltene Kapitalertragsteuer
    cashflow_brutto: float | None = None  # falls gesetzt (TR): direkter Brutto-Cashflow
    roh_zeile: int | None = None

    @property
    def cashflow(self) -> float:
        """Externer Brutto-Geldfluss dieses Trades (vorsteuerlich).

        Bei TR-Daten ist `cashflow_brutto` bereits fertig berechnet (Verkauf =
        gutgeschriebener Betrag + einbehaltene Steuer). Bei XLSX-Daten wird er
        aus anzahl*preis ± Gebühr abgeleitet.
        Kauf  -> negativ (Kapital raus); Verkauf -> positiv (Kapital rein).
        """
        if self.cashflow_brutto is not None:
            return self.cashflow_brutto
        brutto = abs(self.anzahl) * self.preis
        if self.typ == TransaktionsTyp.KAUF:
            return -(brutto + self.gebuehr)
        if self.typ == TransaktionsTyp.VERKAUF:
            return brutto - self.gebuehr
        raise ValueError(
            f"cashflow() ist nur für Kauf/Verkauf definiert, nicht für {self.typ}"
        )


@dataclass
class Lot:
    """Ein offenes oder (teils) geschlossenes Kauf-Los einer Firma (FIFO).

    Trägt sowohl die echten Trade-Daten als auch – für das ETF-Schattenkonto –
    die zum Kauftag erworbenen EUNL.DE-Anteile.
    """

    firma: str
    kauf_datum: date
    stueck_offen: float          # noch nicht verkaufte Stücke dieses Lots
    kauf_preis: float            # Stückpreis der Aktie beim Kauf
    etf_anteile: float           # ETF-Anteile, die für dieses Lot "gekauft" wurden
    stueck_ursprung: float       # ursprüngliche Lotgröße (für Anteils-Aufteilung)


@dataclass
class Cashflow:
    """Ein datierter Geldfluss für die XIRR-Berechnung."""

    datum: date
    betrag: float
    notiz: str = ""


@dataclass
class RealisierterGewinn:
    """Ergebnis eines (anteiligen) Verkaufs gegen FIFO-Lots – für Steuer-Layer."""

    firma: str
    verkauf_datum: date
    erloes: float                # Netto-Verkaufserlös des gematchten Teils
    einstand: float              # Anschaffungskosten des gematchten Teils
    gebuehren: float = 0.0

    @property
    def gewinn(self) -> float:
        return self.erloes - self.einstand


@dataclass
class Auswertung:
    """Gesammeltes Ergebnis der Positions-/FIFO-Analyse."""

    cashflows_eigen: list[Cashflow] = field(default_factory=list)
    cashflows_etf: list[Cashflow] = field(default_factory=list)
    offene_lots: list[Lot] = field(default_factory=list)
    realisierte_gewinne: list[RealisierterGewinn] = field(default_factory=list)
    warnungen: list[str] = field(default_factory=list)

    summe_kaeufe: float = 0.0    # Bruttokapitaleinsatz (positiv dargestellt)
    summe_verkaeufe: float = 0.0 # Bruttorückflüsse (positiv dargestellt)
    anzahl_kaeufe: int = 0
    anzahl_verkaeufe: int = 0
