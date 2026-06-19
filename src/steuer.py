"""Steuer-Layer.

`berechne_steuer`: Sparerpauschbetrag korrekt gegen ALLE Kapitalerträge
(Kursgewinne + Dividenden + Zinsen), plus geschätzte Steuerlast (KapESt + Soli +
optional Kirchensteuer) und Abgleich mit der tatsächlich vom Broker einbehaltenen
Steuer aus dem Export.

Der Sparerpauschbetrag (Steuerfreibetrag, 1.000 €/Jahr ledig) gilt pro
Kalenderjahr für alle Kapitalerträge zusammen und verfällt (kein Übertrag).
Hinweis: Die Kirchensteuer wird vereinfacht als Aufschlag auf die KapESt
modelliert (in der Realität mindert sie die KapESt geringfügig).
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

from .modell import Cashflow, RealisierterGewinn


@dataclass
class JahresSteuer:
    jahr: int
    realisierter_gewinn: float       # netto (Gewinne minus Verluste) des Jahres
    genutzter_freibetrag: float
    steuerpflichtige_basis: float
    dividenden: float = 0.0
    zinsen: float = 0.0
    kapitalertraege: float = 0.0     # Gewinn + Dividenden + Zinsen
    geschaetzte_steuer: float = 0.0


@dataclass
class SteuerErgebnis:
    pro_jahr: list[JahresSteuer]
    freibetrag_pro_jahr: float
    satz: float = 0.0                # effektiver Steuersatz auf die Basis
    einbehalten_real: float = 0.0    # tatsächlich vom Broker einbehalten (Betrag)
    erstattet_real: float = 0.0      # tatsächliche Steuerrückerstattungen

    @property
    def summe_gewinn(self) -> float:
        return sum(j.realisierter_gewinn for j in self.pro_jahr)

    @property
    def summe_steuerpflichtig(self) -> float:
        return sum(j.steuerpflichtige_basis for j in self.pro_jahr)

    @property
    def summe_freibetrag_genutzt(self) -> float:
        return sum(j.genutzter_freibetrag for j in self.pro_jahr)

    @property
    def summe_geschaetzte_steuer(self) -> float:
        return sum(j.geschaetzte_steuer for j in self.pro_jahr)

    @property
    def netto_steuer_real(self) -> float:
        return self.einbehalten_real - self.erstattet_real


def _gewinne_pro_jahr(realisierte_gewinne: list[RealisierterGewinn]) -> dict[int, float]:
    pro_jahr: dict[int, float] = defaultdict(float)
    for rg in realisierte_gewinne:
        pro_jahr[rg.verkauf_datum.year] += rg.gewinn
    return pro_jahr


def berechne_steuer(
    realisierte_gewinne: list[RealisierterGewinn],
    dividenden: list[Cashflow],
    zinsen: list[Cashflow],
    freibetrag_pro_jahr: float,
    kapest: float = 0.25,
    soli: float = 0.055,
    kirchensteuer: float = 0.0,
) -> SteuerErgebnis:
    """Pfad B: alle Kapitalerträge je Jahr gegen den Freibetrag + Steuerschätzung.

    `dividenden`/`zinsen` sind datierte Cashflows (brutto); sie zählen mit zum
    Freibetragsverbrauch. `kapest`/`soli`/`kirchensteuer` ergeben den effektiven
    Satz auf die steuerpflichtige Basis.
    """
    satz = kapest * (1.0 + soli + kirchensteuer)

    g = _gewinne_pro_jahr(realisierte_gewinne)
    d: dict[int, float] = defaultdict(float)
    for cf in dividenden:
        d[cf.datum.year] += cf.betrag
    z: dict[int, float] = defaultdict(float)
    for cf in zinsen:
        z[cf.datum.year] += cf.betrag

    jahre = sorted(set(g) | set(d) | set(z))
    ergebnisse: list[JahresSteuer] = []
    for jahr in jahre:
        gewinn = g.get(jahr, 0.0)
        div = d.get(jahr, 0.0)
        zins = z.get(jahr, 0.0)
        ertraege = gewinn + div + zins  # Verlustjahre ziehen den Gewinn-Teil runter
        if ertraege > 0:
            genutzt = min(ertraege, freibetrag_pro_jahr)
            basis = max(0.0, ertraege - freibetrag_pro_jahr)
        else:
            genutzt, basis = 0.0, 0.0
        ergebnisse.append(JahresSteuer(
            jahr=jahr, realisierter_gewinn=gewinn, genutzter_freibetrag=genutzt,
            steuerpflichtige_basis=basis, dividenden=div, zinsen=zins,
            kapitalertraege=ertraege, geschaetzte_steuer=basis * satz,
        ))
    return SteuerErgebnis(ergebnisse, freibetrag_pro_jahr, satz=satz)
