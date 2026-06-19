"""XIRR (geldgewichtete, annualisierte Rendite) – bewusst scipy-frei.

Newton-Raphson als Hauptverfahren, robuster Bisektions-Fallback bei
Nicht-Konvergenz. Eine Abhängigkeit weniger und unkritisch auf bleeding-edge
Python-Versionen.
"""

from __future__ import annotations

from datetime import date

from .modell import Cashflow

# Tag-Konvention: actual/365 (Standard für XIRR).
_TAGE_PRO_JAHR = 365.0


class XIRRError(ValueError):
    """Wird geworfen, wenn keine sinnvolle XIRR ermittelbar ist."""


def _barwert(rate: float, betraege: list[float], jahre: list[float]) -> float:
    """Summe der auf t0 abgezinsten Cashflows bei gegebener Jahresrate."""
    return sum(b / (1.0 + rate) ** t for b, t in zip(betraege, jahre))


def _barwert_ableitung(rate: float, betraege: list[float], jahre: list[float]) -> float:
    return sum(
        -t * b / (1.0 + rate) ** (t + 1.0) for b, t in zip(betraege, jahre)
    )


def xirr(cashflows: list[Cashflow]) -> float:
    """Berechnet die XIRR (als Dezimalrate p.a., z. B. 0.087 = 8,7 %).

    Erwartet mind. einen negativen und einen positiven Cashflow. Wirft
    XIRRError, wenn die Vorzeichen-Bedingung verletzt ist oder kein Vorzeichen-
    wechsel der Barwertfunktion gefunden wird.
    """
    if len(cashflows) < 2:
        raise XIRRError("XIRR braucht mindestens zwei Cashflows.")

    betraege = [cf.betrag for cf in cashflows]
    if not (any(b < 0 for b in betraege) and any(b > 0 for b in betraege)):
        raise XIRRError(
            "XIRR braucht mindestens einen negativen und einen positiven Cashflow."
        )

    t0: date = min(cf.datum for cf in cashflows)
    jahre = [(cf.datum - t0).days / _TAGE_PRO_JAHR for cf in cashflows]

    # --- Newton-Raphson ---------------------------------------------------
    rate = 0.1
    for _ in range(100):
        wert = _barwert(rate, betraege, jahre)
        if abs(wert) < 1e-7:
            return rate
        ableitung = _barwert_ableitung(rate, betraege, jahre)
        if ableitung == 0:
            break
        neu = rate - wert / ableitung
        if neu <= -0.999999:  # Rate <= -100 % ist undefiniert -> Newton bricht aus
            break
        if abs(neu - rate) < 1e-9:
            return neu
        rate = neu

    # --- Bisektions-Fallback ---------------------------------------------
    return _bisektion(betraege, jahre)


def _bisektion(betraege: list[float], jahre: list[float]) -> float:
    """Sucht eine Nullstelle des Barwerts im Intervall (-0.999, hoch)."""
    untere, obere = -0.999999, 0.0
    f_unten = _barwert(untere, betraege, jahre)

    # Obere Grenze hochziehen, bis ein Vorzeichenwechsel vorliegt.
    obere = 1.0
    f_oben = _barwert(obere, betraege, jahre)
    versuche = 0
    while f_unten * f_oben > 0 and versuche < 200:
        obere *= 1.5
        f_oben = _barwert(obere, betraege, jahre)
        versuche += 1

    if f_unten * f_oben > 0:
        raise XIRRError(
            "Keine XIRR gefunden (kein Vorzeichenwechsel) – Cashflows prüfen."
        )

    for _ in range(200):
        mitte = (untere + obere) / 2.0
        f_mitte = _barwert(mitte, betraege, jahre)
        if abs(f_mitte) < 1e-9 or (obere - untere) < 1e-12:
            return mitte
        if f_unten * f_mitte < 0:
            obere = mitte
        else:
            untere = mitte
            f_unten = f_mitte
    return (untere + obere) / 2.0
