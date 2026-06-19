"""Workstream A (Stufe A1) — Trading-Qualität aus realisierten Trades.

Bewusst ohne historische Tageskurse (die wären für echte Volatilität/Drawdown
nötig = teuer/fragil). Stattdessen robuste Kennzahlen direkt aus den per FIFO
realisierten Verkäufen: Trefferquote, Ø-Gewinn vs. Ø-Verlust, Profit-Faktor,
bester/schlechtester Trade sowie Klumpenrisiko.

Beantwortet: "Zocke ich oder kann ich's?" — ergänzt die Renditezahl um die
Frage, WIE die Rendite zustande kam.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date

from .modell import Auswertung, Transaktion, TransaktionsTyp


@dataclass
class TradeErgebnis:
    firma: str
    datum: date
    gewinn: float
    einstand: float

    @property
    def rendite(self) -> float:
        return self.gewinn / self.einstand if self.einstand else 0.0


@dataclass
class RisikoErgebnis:
    n_trades: int = 0
    n_gewinner: int = 0
    n_verlierer: int = 0
    trefferquote: float = 0.0
    avg_gewinn: float = 0.0
    avg_verlust: float = 0.0
    profit_faktor: float = 0.0        # Σ Gewinne / |Σ Verluste|
    bester: TradeErgebnis | None = None
    schlechtester: TradeErgebnis | None = None
    n_positionen: int = 0             # distinct je gehandelte Firmen
    groesste_position_anteil: float = 0.0  # größter Einsatz als Anteil am Gesamteinsatz
    groesste_position_name: str = ""
    top3_gewinn_anteil: float = 0.0   # Anteil der 3 besten Trades am Bruttogewinn


def analysiere_risiko(aus: Auswertung, trades: list[Transaktion]) -> RisikoErgebnis:
    # Realisierte FIFO-Fragmente je Verkauf (firma, datum) zusammenfassen.
    pro_verkauf: dict[tuple[str, date], list[float]] = defaultdict(lambda: [0.0, 0.0])
    for rg in aus.realisierte_gewinne:
        eintrag = pro_verkauf[(rg.firma, rg.verkauf_datum)]
        eintrag[0] += rg.gewinn
        eintrag[1] += rg.einstand

    trade_ergebnisse = [
        TradeErgebnis(firma, datum, g, ek)
        for (firma, datum), (g, ek) in pro_verkauf.items()
    ]
    r = RisikoErgebnis()
    if not trade_ergebnisse:
        return r

    gewinne = [t.gewinn for t in trade_ergebnisse if t.gewinn > 0]
    verluste = [t.gewinn for t in trade_ergebnisse if t.gewinn < 0]

    r.n_trades = len(trade_ergebnisse)
    r.n_gewinner = len(gewinne)
    r.n_verlierer = len(verluste)
    r.trefferquote = r.n_gewinner / r.n_trades
    r.avg_gewinn = sum(gewinne) / len(gewinne) if gewinne else 0.0
    r.avg_verlust = sum(verluste) / len(verluste) if verluste else 0.0
    r.profit_faktor = (sum(gewinne) / abs(sum(verluste))) if verluste else float("inf")
    r.bester = max(trade_ergebnisse, key=lambda t: t.gewinn)
    r.schlechtester = min(trade_ergebnisse, key=lambda t: t.gewinn)

    # Top-3-Konzentration des Bruttogewinns (wie sehr hängt alles an wenigen Trades?)
    if gewinne:
        top3 = sorted(gewinne, reverse=True)[:3]
        r.top3_gewinn_anteil = sum(top3) / sum(gewinne)

    # Klumpenrisiko: Einsatz (Bruttokaufkosten) je Firma.
    einsatz: dict[str, float] = defaultdict(float)
    for t in trades:
        if t.typ == TransaktionsTyp.KAUF:
            einsatz[t.firma] += -t.cashflow
    if einsatz:
        gesamt = sum(einsatz.values())
        r.n_positionen = len(einsatz)
        groesste = max(einsatz.items(), key=lambda x: x[1])
        r.groesste_position_name = groesste[0]
        r.groesste_position_anteil = groesste[1] / gesamt if gesamt else 0.0

    return r
