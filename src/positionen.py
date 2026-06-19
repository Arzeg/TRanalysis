"""FIFO-Lot-Engine – erzeugt aus dem Trade-Log:

1. deine eigenen Trade-Cashflows (Kauf -, Verkauf +),
2. die spiegelbildlichen ETF-Schatten-Cashflows (Kaufzeitpunkt-Matching),
3. die noch offenen Positionen,
4. die realisierten Gewinne (FIFO) für den optionalen Steuer-Layer.

Kern der Methodik (Pfad A): Jeder Kauf legt ein Lot an und "kauft" zugleich
EUNL.DE-Anteile zum Schlusskurs des Kauftags. Jeder Verkauf schließt per FIFO
die ältesten offenen Lots derselben Firma und "verkauft" deren ETF-Anteile zum
Schlusskurs des Verkaufstags. So ist die Kaufseite bei dir und beim ETF
identisch – die Differenz misst reine Aktienauswahl gegen den Markt.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date
from typing import Callable, Iterable

from .modell import (
    Auswertung,
    Cashflow,
    Lot,
    RealisierterGewinn,
    Transaktion,
    TransaktionsTyp,
)

# Toleranz für Float-Restmengen beim FIFO-Matching (Bruchstück-Anteile).
_EPS = 1e-6

# Signatur eines Kurs-Lookups: (ticker_datum) -> Schlusskurs.
KursLookup = Callable[[date], float]


def werte_aus(
    transaktionen: Iterable[Transaktion],
    etf_kurs_am: KursLookup,
) -> Auswertung:
    """Verarbeitet alle Transaktionen chronologisch und liefert die Auswertung.

    `etf_kurs_am(d)` muss den EUNL.DE-Schlusskurs am (Handels-)Tag d liefern;
    Wochenenden/Feiertage werden vom Kurs-Provider auf den nächstliegenden
    Handelstag abgebildet (Aufgabe von benchmark.py).
    """
    aus = Auswertung()
    # Offene Lots je Firma, in Kaufreihenfolge (FIFO = vorne entnehmen).
    offen: dict[str, list[Lot]] = defaultdict(list)

    trans = sorted(transaktionen, key=lambda t: (t.datum, t.roh_zeile or 0))

    for t in trans:
        if t.typ == TransaktionsTyp.KAUF:
            _verarbeite_kauf(t, offen, aus, etf_kurs_am)
        elif t.typ == TransaktionsTyp.VERKAUF:
            _verarbeite_verkauf(t, offen, aus, etf_kurs_am)
        else:
            aus.warnungen.append(
                f"Zeile {t.roh_zeile}: Typ {t.typ.value} im MVP (Pfad A) ignoriert."
            )

    # Übrig gebliebene offene Lots einsammeln.
    for lots in offen.values():
        aus.offene_lots.extend(lots)

    return aus


def _verarbeite_kauf(
    t: Transaktion,
    offen: dict[str, list[Lot]],
    aus: Auswertung,
    etf_kurs_am: KursLookup,
) -> None:
    kosten = -t.cashflow  # Brutto-Kaufkosten inkl. Gebühr (Cashflow ist negativ)

    # Deine Seite: Kapitalabfluss.
    aus.cashflows_eigen.append(
        Cashflow(t.datum, -kosten, f"Kauf {t.firma} ({abs(t.anzahl):.4f} Stk)")
    )

    # ETF-Schatten: gleicher Euro-Betrag in EUNL.DE am selben Tag.
    etf_kurs = etf_kurs_am(t.datum)
    etf_anteile = kosten / etf_kurs
    aus.cashflows_etf.append(
        Cashflow(t.datum, -kosten, f"ETF-Kauf statt {t.firma}")
    )

    offen[t.firma].append(
        Lot(
            firma=t.firma,
            kauf_datum=t.datum,
            stueck_offen=abs(t.anzahl),
            kauf_preis=t.preis,
            etf_anteile=etf_anteile,
            stueck_ursprung=abs(t.anzahl),
        )
    )

    aus.summe_kaeufe += kosten
    aus.anzahl_kaeufe += 1


def _verarbeite_verkauf(
    t: Transaktion,
    offen: dict[str, list[Lot]],
    aus: Auswertung,
    etf_kurs_am: KursLookup,
) -> None:
    zu_verkaufen = abs(t.anzahl)
    erloes_gesamt = t.cashflow  # Brutto-Erlös (vorsteuerlich, nach Gebühr)
    erloes_pro_stueck_netto = erloes_gesamt / zu_verkaufen if zu_verkaufen else 0.0

    # Deine Seite: Kapitalrückfluss.
    aus.cashflows_eigen.append(
        Cashflow(t.datum, erloes_gesamt, f"Verkauf {t.firma} ({zu_verkaufen:.4f} Stk)")
    )

    lots = offen[t.firma]
    if not lots:
        aus.warnungen.append(
            f"Zeile {t.roh_zeile}: Verkauf {t.firma} ohne offenes Kauf-Lot – "
            f"ETF-Schatten für diesen Verkauf nicht abbildbar."
        )

    etf_kurs = etf_kurs_am(t.datum)
    rest = zu_verkaufen
    etf_anteile_verkauft = 0.0

    # FIFO: älteste Lots zuerst schließen.
    while rest > _EPS and lots:
        lot = lots[0]
        entnommen = min(rest, lot.stueck_offen)
        anteil = entnommen / lot.stueck_ursprung  # Bruchteil dieses Lots

        # ETF-Anteile dieses Lot-Teils "verkaufen".
        etf_teil = lot.etf_anteile * anteil
        etf_anteile_verkauft += etf_teil

        # Realisierter Gewinn (FIFO) für den Steuer-Layer.
        einstand = entnommen * lot.kauf_preis
        erloes_teil = entnommen * erloes_pro_stueck_netto
        aus.realisierte_gewinne.append(
            RealisierterGewinn(
                firma=t.firma,
                verkauf_datum=t.datum,
                erloes=erloes_teil,
                einstand=einstand,
            )
        )

        # Lot reduzieren bzw. schließen.
        lot.stueck_offen -= entnommen
        lot.etf_anteile -= etf_teil
        rest -= entnommen
        if lot.stueck_offen <= _EPS:
            lots.pop(0)

    if rest > _EPS:
        aus.warnungen.append(
            f"Zeile {t.roh_zeile}: {rest:.4f} Stk {t.firma} verkauft ohne "
            f"passendes Kauf-Lot (Datenlücke?)."
        )

    # ETF-Schatten-Rückfluss zum Verkaufstag-Kurs.
    if etf_anteile_verkauft > 0:
        aus.cashflows_etf.append(
            Cashflow(
                t.datum,
                etf_anteile_verkauft * etf_kurs,
                f"ETF-Verkauf (statt {t.firma})",
            )
        )

    aus.summe_verkaeufe += erloes_gesamt
    aus.anzahl_verkaeufe += 1


def offene_etf_anteile(aus: Auswertung) -> float:
    """Summe der noch offenen ETF-Schatten-Anteile (für Schlussbewertung)."""
    return sum(lot.etf_anteile for lot in aus.offene_lots)


def offene_positionen_uebersicht(aus: Auswertung) -> dict[str, float]:
    """Offene Stückzahlen je Firma – zur Plausibilitätskontrolle des Depotwerts."""
    summe: dict[str, float] = defaultdict(float)
    for lot in aus.offene_lots:
        summe[lot.firma] += lot.stueck_offen
    return {f: s for f, s in summe.items() if s > _EPS}
