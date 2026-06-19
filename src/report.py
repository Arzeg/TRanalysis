"""Konsolen-Report: klar lesbares Verdikt 'schlage ich den Markt?'."""

from __future__ import annotations

from datetime import date

from .steuer import SteuerErgebnis


def _eur(betrag: float) -> str:
    """Formatiert als deutscher EUR-Betrag: 1.234.567,89 €."""
    s = f"{betrag:,.2f}"
    s = s.replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{s} €"


def _proz(rate: float) -> str:
    return f"{rate * 100:+.2f} %".replace(".", ",")


def _pp(rate: float) -> str:
    return f"{rate * 100:+.2f} %-Punkte".replace(".", ",")


def _verdikt(diff: float, was: str = "Deine Auswahl") -> str:
    if diff >= 0:
        return f"▶ {was} SCHLÄGT den MSCI World um {_pp(diff)} p.a."
    return f"▶ Der MSCI World schlägt {was.lower()} um {_pp(-diff)} p.a."


def baue_report_pfadb(
    *,
    zeitraum: tuple[date, date],
    etf_name: str,
    # Sicht 1 – Mengengerüst
    s1_einsatz: float,
    s1_rueckfluss: float,
    s1_anz_kauf: int,
    s1_anz_verkauf: int,
    s1_dividenden: float,
    s1_depotwert: float,
    # Sicht 1 – Euro-Vergleich (Hauptzahl)
    dein_endwert: float,
    etf_endwert: float,
    dein_gewinn: float,
    etf_gewinn: float,
    alpha_eur: float,
    # Sicht 1 – XIRR (sekundär)
    s1_eigen_xirr: float,
    s1_etf_xirr: float,
    # Cash-Drag
    cashdrag,
    risiko=None,
    pauschal: dict[float, float] | None = None,
    steuer: SteuerErgebnis | None = None,
    warnungen: list[str] | None = None,
) -> str:
    z: list[str] = []
    b = 64
    z.append("═" * b)
    z.append("  SCHLAGE ICH DEN MARKT?  —  TradeRepublic vs. MSCI World".center(b))
    z.append("═" * b)
    z.append(f"  Zeitraum:   {zeitraum[0].isoformat()} – {zeitraum[1].isoformat()}")
    z.append(f"  Benchmark:  {etf_name}")
    z.append("")

    # ===== HAUPTZAHL: Euro-Vergleich bei identischem Kaufverhalten =====
    z.append("┌─ SICHT 1: Dein Investieren vs. MSCI World ──────────────────")
    z.append(f"│  Kapitaleinsatz:   {_eur(s1_einsatz):>18}  ({s1_anz_kauf} Käufe)")
    z.append(f"│  Rückflüsse:       {_eur(s1_rueckfluss):>18}  ({s1_anz_verkauf} Verkäufe)")
    z.append(f"│  Dividenden:       {_eur(s1_dividenden):>18}")
    z.append(f"│  Depotwert heute:  {_eur(s1_depotwert):>18}")
    z.append("│")
    z.append("│  Bei IDENTISCHEM Kaufverhalten zurückgeflossen + Depot heute:")
    z.append(f"│    Du (deine Picks):   {_eur(dein_endwert):>18}   Gewinn {_eur(dein_gewinn)}")
    z.append(f"│    MSCI World (EUNL):  {_eur(etf_endwert):>18}   Gewinn {_eur(etf_gewinn)}")
    z.append("│")
    if alpha_eur >= 0:
        z.append(f"│  ▶ Deine Auswahl liegt {_eur(alpha_eur)} VOR dem MSCI World.")
    else:
        z.append(f"│  ▶ Deine Auswahl liegt {_eur(-alpha_eur)} HINTER dem MSCI World.")
    z.append("│")
    z.append("│  (Sekundär) Geldgewichtete XIRR p.a. – wegen High-Turnover")
    z.append("│   überempfindlich gegenüber dem Depotwert, daher nur Orientierung:")
    z.append(f"│    Deine XIRR {_proz(s1_eigen_xirr)}  vs.  ETF {_proz(s1_etf_xirr)}")
    z.append("└" + "─" * (b - 1))
    z.append("")

    # ===== Cash-Drag (robuste Schätzung statt Konto-XIRR) =====
    cd = cashdrag
    z.append("┌─ SICHT 2: Cash-Drag (kostet mich herumliegendes Cash Rendite?) ─")
    z.append(f"│  Ø ungenutztes Cash:        {_eur(cd.durchschnitts_cash):>16}  (über {cd.tage} Tage)")
    z.append(f"│  Aktueller Cash-Bestand:    {_eur(cd.aktueller_cash):>16}")
    z.append(f"│  Erhaltene Guthabenzinsen:  {_eur(cd.zinsen_erhalten):>16}")
    z.append(f"│  Hypothet. im ETF gewachsen:{_eur(cd.hypothetischer_etf_ertrag):>16}  "
             f"(ETF {_proz(cd.etf_gesamtrendite)} im Zeitraum)")
    if cd.entgangene_rendite >= 0:
        z.append(f"│  ▶ Geschätzter Cash-Drag:  ~{_eur(cd.entgangene_rendite)} entgangen ggü. ETF.")
    else:
        z.append(f"│  ▶ Cash hat sich gelohnt: ~{_eur(-cd.entgangene_rendite)} mehr als ETF-Alternative.")
    z.append("│  (Grobe Schätzung: Ø-Cash × ETF-Gesamtrendite − erhaltene Zinsen.)")
    z.append("└" + "─" * (b - 1))
    z.append("")

    # ===== Sicht 3: Risiko / Trading-Qualität =====
    if risiko is not None and risiko.n_trades > 0:
        r = risiko
        pf = "∞" if r.profit_faktor == float("inf") else f"{r.profit_faktor:.2f}"
        z.append("┌─ SICHT 3: Trading-Qualität – zocke ich oder kann ich's? ──────")
        z.append(f"│  Abgeschlossene Trades:  {r.n_trades:>4}   "
                 f"(Trefferquote {r.trefferquote * 100:.0f} %)")
        z.append(f"│  Ø-Gewinn / Ø-Verlust:   {_eur(r.avg_gewinn)} / {_eur(r.avg_verlust)}")
        z.append(f"│  Profit-Faktor:          {pf}   "
                 f"(Σ Gewinne ÷ Σ Verluste; >1 = profitabel)")
        if r.bester and r.schlechtester:
            z.append(f"│  Bester Trade:    {_eur(r.bester.gewinn):>12}  ({r.bester.firma})")
            z.append(f"│  Schlechtester:   {_eur(r.schlechtester.gewinn):>12}  ({r.schlechtester.firma})")
        z.append(f"│  Klumpenrisiko:   größte Position {r.groesste_position_anteil * 100:.0f} % "
                 f"des Einsatzes ({r.groesste_position_name}), {r.n_positionen} Werte gesamt")
        z.append(f"│  Konzentration:   {r.top3_gewinn_anteil * 100:.0f} % des Bruttogewinns "
                 f"aus den 3 besten Trades")
        z.append("│  ⚠ Einzelaktien schwanken stärker als ein breiter ETF – ein knapper")
        z.append("│    Vorsprung ist risikoadjustiert weniger wert als er aussieht.")
        z.append("└" + "─" * (b - 1))
        z.append("")

    if not pauschal:
        pauschal = {}
    z.append("  Grobe Orientierung (Pauschalrendite auf die Investment-Cashflows):")
    teile = [f"{int(s * 100)} % → {_eur(w)}" for s, w in sorted(pauschal.items())]
    z.append("    " + "   |   ".join(teile))

    if steuer is not None:
        z.append("")
        satz_txt = f"{steuer.satz * 100:.1f} %".replace(".", ",")
        z.append(f"┌─ NACHSTEUER (Freibetrag {_eur(steuer.freibetrag_pro_jahr)}/Jahr, "
                 f"Satz {satz_txt}) ─")
        z.append("│  Jahr   Kapitalerträge   Freibetr.genutzt   steuerpfl.   ~Steuer")
        for j in steuer.pro_jahr:
            z.append(
                f"│  {j.jahr}  {_eur(j.kapitalertraege):>13}  {_eur(j.genutzter_freibetrag):>14}"
                f"  {_eur(j.steuerpflichtige_basis):>11}  {_eur(j.geschaetzte_steuer):>9}"
            )
        z.append("│")
        z.append(f"│  Tatsächlich einbehalten (Export):  {_eur(steuer.einbehalten_real):>12}")
        z.append(f"│  Steuerrückerstattungen:            {_eur(steuer.erstattet_real):>12}")
        z.append(f"│  ▶ Netto-Steuerlast gesamt:         {_eur(steuer.netto_steuer_real):>12}")
        nach_steuer = dein_gewinn - steuer.netto_steuer_real
        z.append(f"│  ▶ Dein Gewinn NACH Steuer:         {_eur(nach_steuer):>12}")
        z.append("│  ℹ Ein ETF würde dank 30 % Teilfreistellung etwas weniger besteuert –")
        z.append("│    bei deiner geringen Steuerlast ändert das am Vergleich kaum etwas.")
        z.append("└" + "─" * (b - 1))

    if warnungen:
        z.append("")
        z.append("  ⚠ Hinweise:")
        for w in warnungen[:12]:
            z.append(f"    - {w}")
        if len(warnungen) > 12:
            z.append(f"    … und {len(warnungen) - 12} weitere.")

    z.append("═" * b)
    return "\n".join(z)


def baue_harvesting_report(h, jahr: int) -> str:
    """Eigenständiges Entscheidungs-Board für Tax-Loss-Harvesting."""
    b = 64
    z: list[str] = []
    z.append("═" * b)
    z.append("  STEUER-OPTIMIERUNG: Verlustverrechnung & Harvesting".center(b))
    z.append("═" * b)
    z.append(f"  Freier Sparerpauschbetrag {jahr}:   {_eur(h.freibetrag_rest)}")
    z.append(f"  Aktien-Verlusttopf (aus App):     {_eur(h.aktientopf)}")
    z.append("")
    z.append("  Offene Positionen:        Einstand     akt. Wert    unrealis.")
    for p in h.positionen:
        ampel = "🔴" if p.unrealisiert < 0 else ("🟢" if p.unrealisiert > 0 else "⚪")
        typ = " [ETF]" if p.etf else ""
        z.append(f"    {p.firma[:16]:<16}{typ:<6} {_eur(p.einstand):>10}  "
                 f"{_eur(p.aktueller_wert):>11}  {_eur(p.unrealisiert):>11} {ampel}")
    z.append("  " + "─" * (b - 4))
    z.append(f"  Erntbare Verluste (Aktien):   {_eur(h.harvestbare_verluste_aktien):>12}")
    z.append(f"  Offene Gewinne (Aktien):      {_eur(h.offene_gewinne_aktien):>12}")
    z.append(f"  Steuerfrei realisierbar:      {_eur(h.steuerfrei_realisierbar_aktien):>12}"
             "   (Freibetrag + Topf + Ernte)")
    z.append("")

    hv, gw = h.harvestbare_verluste_aktien, h.offene_gewinne_aktien
    if hv <= 0:
        z.append("  ▶ Keine Verlierer offen — aktuell nichts zu ernten.")
    elif gw > 0:
        gedeckt = min(gw, h.steuerfrei_realisierbar_aktien)
        z.append(f"  ▶ Du könntest ~{_eur(gedeckt)} Gewinn steuerfrei mitnehmen, wenn du")
        z.append(f"    deine Verlierer erntest — spart jetzt ~{_eur(h.steuer_ersparnis_jetzt)} Steuer.")
    else:
        spaeter = hv * h.satz
        satz_txt = f"{h.satz * 100:.1f}".replace(".", ",")
        z.append(f"  ▶ Du hast nur Verlierer offen (~{_eur(hv)} erntbar), keine Gewinner.")
        z.append("    Ernten baut den Verlusttopf auf → spart bei künftigen Aktien-")
        z.append(f"    gewinnen bis ~{_eur(spaeter)} Steuer (bei {satz_txt} %).")
    z.append("  ℹ Kein US-Wash-Sale in DE: Verlierer verkaufen + sofort zurückkaufen")
    z.append("    sichert den Verlust, die Position bleibt (nur Spread + Gebühr).")
    z.append("  ⚠ Verkauf nur aus Steuergründen kann teuer werden, wenn du nicht")
    z.append("    zurückkaufst und die Position wieder steigt.")
    z.append("═" * b)
    return "\n".join(z)
