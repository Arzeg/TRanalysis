"""Sicht 2 (robust) — Cash-Drag-Schätzung statt instabiler Konto-XIRR.

Die money-weighted Konto-XIRR ist bei TR unbrauchbar, weil Gehalt und Konsum
einen riesigen Durchsatz erzeugen, der das eigentliche Investieren überlagert.
Stattdessen eine schlichte, stabile Schätzung der EINEN Frage, die zählt:

    "Kostet mich Geld, das uninvestiert als Cash herumliegt, Rendite –
     verglichen damit, es im MSCI World zu halten?"

Methode (bewusst grob, klar als Schätzung gelabelt):
- Zeitgewichteter Durchschnitts-Cash über den gesamten Zeitraum.
- Diesen Durchschnitt hypothetisch über den Zeitraum im ETF (EUNL.DE,
  Gesamtrendite start→heute) wachsen lassen.
- Davon die tatsächlich erhaltenen Guthabenzinsen abziehen.
- Ergebnis = geschätzte entgangene Rendite durch Cash-Haltung.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from .benchmark import KursDaten
from .modell import Cashflow


@dataclass
class CashDragErgebnis:
    durchschnitts_cash: float
    aktueller_cash: float
    zinsen_erhalten: float
    etf_gesamtrendite: float       # über den Zeitraum, z. B. 0.42 = +42 %
    hypothetischer_etf_ertrag: float
    entgangene_rendite: float      # = hypothetisch - Zinsen (positiv = Drag)
    tage: int


def schaetze_cash_drag(
    bewegungen: list[Cashflow],
    zinsen_erhalten: float,
    kurse: KursDaten,
    erstes_datum: date,
    heute: date,
) -> CashDragErgebnis:
    saldo = 0.0
    punkte: list[tuple[date, float]] = []
    for cf in sorted(bewegungen, key=lambda c: c.datum):
        saldo += cf.betrag
        punkte.append((cf.datum, saldo))

    # Zeitgewichteter Durchschnitts-Cash über die Lücken zwischen Buchungen.
    gewicht = 0.0
    tage = 0
    for i in range(len(punkte) - 1):
        dt = (punkte[i + 1][0] - punkte[i][0]).days
        if dt <= 0:
            continue
        gewicht += max(0.0, punkte[i][1]) * dt  # negative Mini-Salden ignorieren
        tage += dt
    # letzter Saldo bis heute
    if punkte:
        dt = (heute - punkte[-1][0]).days
        if dt > 0:
            gewicht += max(0.0, punkte[-1][1]) * dt
            tage += dt

    durchschnitt = gewicht / tage if tage else 0.0
    aktueller_cash = punkte[-1][1] if punkte else 0.0

    etf_rendite = kurse.aktueller_kurs() / kurse.kurs_am(erstes_datum) - 1.0
    hypothetisch = durchschnitt * etf_rendite
    entgangen = hypothetisch - zinsen_erhalten

    return CashDragErgebnis(
        durchschnitts_cash=durchschnitt,
        aktueller_cash=aktueller_cash,
        zinsen_erhalten=zinsen_erhalten,
        etf_gesamtrendite=etf_rendite,
        hypothetischer_etf_ertrag=hypothetisch,
        entgangene_rendite=entgangen,
        tage=tage,
    )
