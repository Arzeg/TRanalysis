#!/usr/bin/env python3
"""CLI-Einstieg: 'Schlage ich den Markt?' — TradeRepublic vs. MSCI World.

Liest einen echten pytr-Export und zeigt drei Sichten + optionale Steuer-Analyse:
  Sicht 1 = Investieren vs. Markt (Euro-Vergleich + XIRR)
  Sicht 2 = Cash-Drag
  Sicht 3 = Trading-Qualität
  --steuer = Nachsteuer-Layer, --harvesting = Verlustverrechnungs-Analyse

Beispiel:
    python main.py --tr-export data/tr_export --depotwert 4709.95 --steuer
"""

from __future__ import annotations

import argparse
import sys
import tomllib
from datetime import datetime
from pathlib import Path

from src.benchmark import lade_kurse
from src.cashdrag import schaetze_cash_drag
from src.risiko import analysiere_risiko
from src.importers.csv_tr import TradeRepublicExportQuelle
from src.modell import Cashflow
from src.positionen import (
    offene_etf_anteile,
    offene_positionen_uebersicht,
    werte_aus,
)
from src.harvesting import analysiere_harvesting
from src.report import baue_harvesting_report, baue_report_pfadb
from src.steuer import berechne_steuer
from src.xirr import XIRRError, xirr

WURZEL = Path(__file__).resolve().parent


def lade_config(pfad: Path) -> dict:
    with open(pfad, "rb") as f:
        return tomllib.load(f)


def _flatrate_endwert(cashflows, rate: float, heute) -> float:
    """Hypothetischer heutiger Wert, wenn der netto eingesetzte Kapitalstrom
    pauschal mit `rate` p.a. verzinst worden wäre (Kauf -, Verkauf +).
    """
    return sum(-cf.betrag * (1.0 + rate) ** ((heute - cf.datum).days / 365.0)
               for cf in cashflows)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        description="Schlage ich den MSCI World? (TradeRepublic vs. EUNL.DE)"
    )
    p.add_argument("--tr-export", metavar="DIR", required=True,
                   help="Ordner mit dem pytr-Export (account_transactions.csv)")
    p.add_argument("--depotwert", type=float, required=True,
                   help="Aktueller Gesamtwert der OFFENEN Positionen in EUR")
    p.add_argument("--config", default=str(WURZEL / "config.toml"))
    p.add_argument("--steuer", action="store_true",
                   help="Nachsteuer-Layer anzeigen (Sparerpauschbetrag + Steuerschätzung)")
    p.add_argument("--harvesting", action="store_true",
                   help="Interaktive Verlustverrechnungs-/Harvesting-Analyse")
    p.add_argument("--no-cache", action="store_true",
                   help="Kurs-Cache ignorieren und frisch von yfinance laden")
    args = p.parse_args(argv)

    cfg = lade_config(Path(args.config))
    ticker = cfg["etf"]["ticker"]
    return _pfad_b(args, cfg, ticker)


def _kurse_laden(ticker, erstes_datum, args):
    print(f"Lade Kurse für {ticker} …", file=sys.stderr)
    return lade_kurse(ticker, erstes_datum, cache_dir=WURZEL / "cache",
                      cache_nutzen=not args.no_cache)


def _pfad_b(args, cfg, ticker) -> int:
    quelle = TradeRepublicExportQuelle(args.tr_export, cfg)
    trades = quelle.lade()
    dividenden = quelle.lade_dividenden()
    if not trades:
        print("Keine Trades im Export gefunden.", file=sys.stderr)
        return 1

    bewegungen = quelle.lade_cash_bewegungen()
    erstes_datum = min([t.datum for t in trades] + [c.datum for c in bewegungen]
                       + [c.datum for c in dividenden])
    heute = datetime.now().date()
    kurse = _kurse_laden(ticker, erstes_datum, args)

    # ---- Sicht 1: FIFO + Dividenden ----
    aus = werte_aus(trades, kurse.kurs_am)
    div_summe = sum(c.betrag for c in dividenden)
    s1_etf_schluss = offene_etf_anteile(aus) * kurse.aktueller_kurs()

    # Euro-Vergleich (Hauptzahl, robust): zurückgeflossenes Geld + Wert heute,
    # bei identischer Kaufseite (Σ Käufe heben sich in der Differenz auf).
    etf_rueckfluss = sum(c.betrag for c in aus.cashflows_etf if c.betrag > 0)
    dein_endwert = aus.summe_verkaeufe + div_summe + args.depotwert
    etf_endwert = etf_rueckfluss + s1_etf_schluss
    dein_gewinn = dein_endwert - aus.summe_kaeufe
    etf_gewinn = etf_endwert - aus.summe_kaeufe
    alpha_eur = dein_endwert - etf_endwert

    # XIRR (sekundär)
    s1_eigen = list(aus.cashflows_eigen) + list(dividenden) + [
        Cashflow(heute, args.depotwert, "Depotwert heute")]
    s1_etf = list(aus.cashflows_etf) + [Cashflow(heute, s1_etf_schluss, "ETF heute")]
    try:
        s1_eigen_xirr, s1_etf_xirr = xirr(s1_eigen), xirr(s1_etf)
    except XIRRError as e:
        print(f"Fehler bei XIRR: {e}", file=sys.stderr)
        return 1

    # ---- Sicht 2: robuste Cash-Drag-Schätzung ----
    cd = schaetze_cash_drag(
        bewegungen, quelle.summe_zinsen(), kurse, erstes_datum, heute)

    # ---- Sicht 3: Trading-Qualität / Risiko ----
    risiko = analysiere_risiko(aus, trades)

    # Plausibilität
    offen = offene_positionen_uebersicht(aus)
    if offen:
        print("\nRekonstruierte offene Positionen (Kontrolle deines Depotwerts):",
              file=sys.stderr)
        for firma, stk in sorted(offen.items(), key=lambda x: -x[1]):
            print(f"  {firma:<30} {stk:>14.4f} Stk", file=sys.stderr)
        print(f"  (rekonstruierter Cash-Bestand: {cd.aktueller_cash:.2f} €)\n",
              file=sys.stderr)

    pauschal = {s: _flatrate_endwert(aus.cashflows_eigen, s, heute)
                for s in cfg["pauschal"]["saetze"]}
    steuer = None
    if args.steuer:
        st = cfg["steuer"]
        zinsen = [c for c in bewegungen if c.notiz == "Zinsen"]
        steuer = berechne_steuer(
            aus.realisierte_gewinne, dividenden, zinsen,
            st["sparerpauschbetrag_pro_jahr"],
            kapest=st.get("kapest", 0.25), soli=st.get("soli", 0.055),
            kirchensteuer=st.get("kirchensteuer", 0.0))
        steuer.einbehalten_real = quelle.summe_einbehaltene_steuer()
        steuer.erstattet_real = quelle.summe_steuerrueckerstattung()

    print(baue_report_pfadb(
        zeitraum=(erstes_datum, heute),
        etf_name=cfg["etf"]["name"],
        s1_einsatz=aus.summe_kaeufe, s1_rueckfluss=aus.summe_verkaeufe,
        s1_anz_kauf=aus.anzahl_kaeufe, s1_anz_verkauf=aus.anzahl_verkaeufe,
        s1_dividenden=div_summe, s1_depotwert=args.depotwert,
        dein_endwert=dein_endwert, etf_endwert=etf_endwert,
        dein_gewinn=dein_gewinn, etf_gewinn=etf_gewinn, alpha_eur=alpha_eur,
        s1_eigen_xirr=s1_eigen_xirr, s1_etf_xirr=s1_etf_xirr,
        cashdrag=cd, risiko=risiko, pauschal=pauschal, steuer=steuer,
        warnungen=quelle.warnungen + aus.warnungen,
    ))

    if args.harvesting:
        _harvesting_interaktiv(aus, dividenden, bewegungen, cfg, heute)
    return 0


def _harvesting_interaktiv(aus, dividenden, bewegungen, cfg, heute) -> None:
    from collections import defaultdict

    st = cfg["steuer"]
    satz = st.get("kapest", 0.25) * (1.0 + st.get("soli", 0.055)
                                     + st.get("kirchensteuer", 0.0))
    freibetrag = st["sparerpauschbetrag_pro_jahr"]

    # Freier Freibetrag im laufenden Jahr (aus den Daten).
    jahr = heute.year
    ertraege_cy = (
        sum(rg.gewinn for rg in aus.realisierte_gewinne if rg.verkauf_datum.year == jahr)
        + sum(c.betrag for c in dividenden if c.datum.year == jahr)
        + sum(c.betrag for c in bewegungen if c.notiz == "Zinsen" and c.datum.year == jahr)
    )
    freibetrag_rest = max(0.0, freibetrag - max(0.0, ertraege_cy))

    # Offene Positionen aggregieren.
    agg: dict[str, list[float]] = defaultdict(lambda: [0.0, 0.0])
    for lot in aus.offene_lots:
        if lot.stueck_offen > 1e-6:
            agg[lot.firma][0] += lot.stueck_offen
            agg[lot.firma][1] += lot.stueck_offen * lot.kauf_preis

    if not agg:
        print("\n(Keine offenen Positionen – nichts zu harvesten.)", file=sys.stderr)
        return

    print("\n── Harvesting-Eingabe: aktuelle Werte aus der TR-App ──", file=sys.stderr)
    aktuelle_werte: dict[str, float] = {}
    try:
        for firma, (stk, ek) in sorted(agg.items(), key=lambda x: -x[1][1]):
            roh = input(f"  {firma} ({stk:.4f} Stk, Einstand {ek:.2f} €) "
                        f"– aktueller Wert in €: ").strip().replace(",", ".")
            aktuelle_werte[firma] = float(roh) if roh else ek
        topf_roh = input("  Stand deines Aktien-Verlustverrechnungstopfs in € "
                         "(0 wenn leer): ").strip().replace(",", ".")
        aktientopf = float(topf_roh) if topf_roh else 0.0
    except (EOFError, ValueError):
        print("  Eingabe abgebrochen/ungültig – Harvesting übersprungen.", file=sys.stderr)
        return

    h = analysiere_harvesting(aus.offene_lots, aktuelle_werte,
                              aktientopf=aktientopf, allgemein_topf=0.0,
                              freibetrag_rest=freibetrag_rest, satz=satz)
    print("\n" + baue_harvesting_report(h, jahr))


if __name__ == "__main__":
    raise SystemExit(main())
