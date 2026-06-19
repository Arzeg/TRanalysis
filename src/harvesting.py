"""Tax-Loss-Harvesting — Entscheidungshilfe zur Verlustverrechnung.

Beantwortet: "Lohnt es sich, Verlierer-Positionen zu schließen, um Verluste in
den Topf zu buchen und damit Gewinner steuerfrei realisieren zu können?"

Deutsche Mechanik:
- Sparerpauschbetrag zuerst, dann Verlusttöpfe, dann Steuer.
- Zwei getrennte Töpfe: AKTIEN-Verlusttopf (nur Verluste aus Einzelaktien,
  verrechenbar NUR mit Aktien-Gewinnen) vs. ALLGEMEINER Topf (ETFs/Sonstiges).
- Kein US-Wash-Sale: Verlierer verkaufen + sofort zurückkaufen sichert den
  Verlust, Position bleibt (nur Spread + Gebühr als Reibung).

Einstand kommt aus dem FIFO (offene Lots); den aktuellen Wert je Position gibt
der Nutzer ein (aus der TR-App) – das umgeht das fehleranfällige ISIN→Kurs-Mapping.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

from .modell import Lot

# Heuristik zur Topf-Zuordnung: Namensbestandteile typischer ETFs/Fonds.
_ETF_HINWEISE = ("etf", "msci", "s&p", "nasdaq", "(acc)", "(dist)", "index", "ftse")


def ist_etf(firma: str) -> bool:
    f = firma.lower()
    return any(h in f for h in _ETF_HINWEISE)


@dataclass
class PositionsLage:
    firma: str
    stueck: float
    einstand: float
    aktueller_wert: float
    etf: bool = False

    @property
    def unrealisiert(self) -> float:
        return self.aktueller_wert - self.einstand


@dataclass
class HarvestingErgebnis:
    positionen: list[PositionsLage]
    aktientopf: float           # bestehender Aktien-Verlusttopf (aus App)
    allgemein_topf: float       # bestehender allgemeiner Topf (aus App)
    freibetrag_rest: float      # noch freier Sparerpauschbetrag dieses Jahr
    satz: float

    @property
    def harvestbare_verluste_aktien(self) -> float:
        return sum(-p.unrealisiert for p in self.positionen
                   if not p.etf and p.unrealisiert < 0)

    @property
    def offene_gewinne_aktien(self) -> float:
        return sum(p.unrealisiert for p in self.positionen
                   if not p.etf and p.unrealisiert > 0)

    @property
    def verlustpuffer_aktien(self) -> float:
        """Bestehender Topf + jetzt erntbare Verluste."""
        return self.aktientopf + self.harvestbare_verluste_aktien

    @property
    def steuerfrei_realisierbar_aktien(self) -> float:
        """Aktien-Gewinn, der nach Freibetrag + Puffer steuerfrei bliebe."""
        return self.freibetrag_rest + self.verlustpuffer_aktien

    @property
    def steuer_ersparnis_jetzt(self) -> float:
        """Steuer, die du sparst, wenn du JETZT offene Gewinner steuerfrei
        realisierst (gedeckt durch Freibetrag + geernteten Verlustpuffer)."""
        gedeckt = min(self.offene_gewinne_aktien, self.steuerfrei_realisierbar_aktien)
        # Ohne Harvesting wären nur Freibetrag-Rest steuerfrei -> Differenz zählt.
        ohne_harvest = min(self.offene_gewinne_aktien, self.freibetrag_rest + self.aktientopf)
        return max(0.0, (gedeckt - ohne_harvest)) * self.satz


def analysiere_harvesting(
    offene_lots: list[Lot],
    aktuelle_werte: dict[str, float],
    aktientopf: float,
    allgemein_topf: float,
    freibetrag_rest: float,
    satz: float,
) -> HarvestingErgebnis:
    einstand: dict[str, list[float]] = defaultdict(lambda: [0.0, 0.0])  # [stueck, einstand]
    for lot in offene_lots:
        if lot.stueck_offen > 1e-6:
            einstand[lot.firma][0] += lot.stueck_offen
            einstand[lot.firma][1] += lot.stueck_offen * lot.kauf_preis

    positionen = [
        PositionsLage(
            firma=firma, stueck=stk, einstand=ek,
            aktueller_wert=aktuelle_werte.get(firma, 0.0),
            etf=ist_etf(firma),
        )
        for firma, (stk, ek) in einstand.items()
    ]
    positionen.sort(key=lambda p: p.unrealisiert)  # Verlierer zuerst
    return HarvestingErgebnis(positionen, aktientopf, allgemein_topf,
                              freibetrag_rest, satz)
