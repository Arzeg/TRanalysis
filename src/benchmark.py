"""ETF-Schattenportfolio: lädt und cached EUNL.DE-Kurse und liefert den
Kurs-Lookup für die FIFO-Engine.

Kursquelle: yfinance. Lokaler JSON-Cache (cache/<ticker>.json), um die API
nicht bei jedem Lauf zu belasten. Annahme (dokumentiert): EUNL.DE ist
thesaurierend; wir nutzen den Kurs als Total-Return-Näherung.
"""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta
from pathlib import Path


class KursDaten:
    """Hält EUNL.DE-Schlusskurse und mappt beliebige Tage auf Handelstage."""

    def __init__(self, kurse: dict[date, float], ticker: str):
        if not kurse:
            raise ValueError("Keine Kursdaten geladen.")
        self.ticker = ticker
        # Nach Datum sortierte Liste für nächst-vorherigen Handelstag.
        self._tage = sorted(kurse.keys())
        self._kurse = kurse

    def kurs_am(self, tag: date) -> float:
        """Schlusskurs am Handelstag; an Wochenenden/Feiertagen der letzte
        vorherige Handelskurs. Liegt der Tag vor dem ersten bekannten Kurs,
        wird der erste verfügbare Kurs genutzt (mit minimalem Vorlauf selten).
        """
        if tag in self._kurse:
            return self._kurse[tag]
        # Nächster Handelstag <= tag (rückwärts suchen).
        kandidat = tag
        for _ in range(10):  # bis zu 10 Tage zurück (lange Feiertagsbrücken)
            kandidat = kandidat - timedelta(days=1)
            if kandidat in self._kurse:
                return self._kurse[kandidat]
        # Fallback: erster bekannter Kurs (Tag liegt vor dem Datenanfang).
        return self._kurse[self._tage[0]]

    def aktueller_kurs(self) -> float:
        """Jüngster bekannter Schlusskurs."""
        return self._kurse[self._tage[-1]]

    @property
    def letzter_handelstag(self) -> date:
        return self._tage[-1]


def lade_kurse(
    ticker: str,
    von: date,
    cache_dir: str | Path = "cache",
    cache_nutzen: bool = True,
) -> KursDaten:
    """Lädt EUNL.DE-Kurse ab `von` bis heute; nutzt/aktualisiert den Cache."""
    cache_dir = Path(cache_dir)
    cache_dir.mkdir(parents=True, exist_ok=True)
    cache_datei = cache_dir / f"{ticker.replace('.', '_')}.json"

    kurse: dict[date, float] = {}
    if cache_nutzen and cache_datei.exists():
        kurse = _lese_cache(cache_datei)

    heute = datetime.now().date()
    braucht_aktualisierung = (
        not kurse
        or min(kurse) > von
        or max(kurse) < heute - timedelta(days=4)  # Cache älter als ~Handelswoche
    )

    if braucht_aktualisierung:
        neu = _hole_von_yfinance(ticker, min(von, min(kurse)) if kurse else von)
        kurse.update(neu)
        _schreibe_cache(cache_datei, kurse)

    return KursDaten(kurse, ticker)


def _hole_von_yfinance(ticker: str, von: date) -> dict[date, float]:
    import yfinance as yf  # lokal importieren -> schneller Start, falls Cache reicht

    start = (von - timedelta(days=5)).isoformat()  # kleiner Vorlauf für Randtage
    t = yf.Ticker(ticker)
    hist = t.history(start=start, auto_adjust=True)
    if hist is None or hist.empty:
        raise RuntimeError(
            f"yfinance lieferte keine Kurse für {ticker}. Internet/Ticker prüfen."
        )
    ergebnis: dict[date, float] = {}
    for ts, schluss in hist["Close"].items():
        d = ts.date() if hasattr(ts, "date") else ts
        ergebnis[d] = float(schluss)
    return ergebnis


def _lese_cache(pfad: Path) -> dict[date, float]:
    try:
        roh = json.loads(pfad.read_text(encoding="utf-8"))
        return {date.fromisoformat(k): float(v) for k, v in roh.items()}
    except (json.JSONDecodeError, ValueError, OSError):
        return {}


def _schreibe_cache(pfad: Path, kurse: dict[date, float]) -> None:
    serialisiert = {d.isoformat(): v for d, v in sorted(kurse.items())}
    pfad.write_text(json.dumps(serialisiert, indent=0), encoding="utf-8")
