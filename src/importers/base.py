"""Adapter-Interface für Transaktionsquellen.

Jede Quelle (XLSX-Trade-Log, echter TR-CSV-Export, später pytr) implementiert
`lade()` und liefert normalisierte Transaktion-Objekte. Die Berechnungslogik
kennt nur dieses Interface, nie das konkrete Dateiformat.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from ..modell import Transaktion


class TransaktionsQuelle(ABC):
    """Abstrakte Basisklasse aller Import-Adapter."""

    @abstractmethod
    def lade(self) -> list[Transaktion]:
        """Liest die Quelle und gibt normalisierte Transaktionen zurück."""
        raise NotImplementedError
