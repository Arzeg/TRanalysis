#!/usr/bin/env bash
# Frischt die TradeRepublic-Daten auf und startet die Auswertung.
#
# Aufruf:
#   ./aktualisieren.sh            -> dein Hauptkonto      (Ordner data/tr_export)
#   ./aktualisieren.sh freund     -> separates Konto      (Ordner data/tr_export_freund)
#
# Pro Name ein eigener Ordner -> Konten werden nie vermischt, deine Daten bleiben
# unberührt. Login braucht dein 2FA in der TR-App; Zugangsdaten bleiben lokal.

set -e
cd "$(dirname "$0")"

NAME="${1:-}"
if [ -n "$NAME" ]; then
    DIR="data/tr_export_$NAME"
    echo "== Konto: '$NAME'  (Ordner: $DIR) =="
    echo "ℹ Zweit-/Fremdkonto: Die Steuer-Einstellungen in config.toml sind die des"
    echo "  Hauptnutzers (1.000 € Freibetrag, keine Kirchensteuer) – ggf. --steuer ignorieren."
else
    DIR="data/tr_export"
    echo "== Hauptkonto (Ordner: $DIR) =="
fi
mkdir -p "$DIR"

# Sicherheits-Check: gespeicherte Zugangsdaten würden ein evtl. falsches Konto wählen.
if [ -f "$HOME/.pytr/credentials" ]; then
    echo "⚠ ~/.pytr/credentials existiert — pytr würde dieses gespeicherte Konto nutzen."
    echo "  Für ein anderes Konto zuerst entfernen:  rm ~/.pytr/credentials"
fi

echo
echo "== Schritt 1/3: TR-Login (2FA in der App bestätigen) =="
.venv/bin/pytr login

echo
echo "== Schritt 2/3: Daten ziehen (komplette Historie) =="
.venv/bin/pytr dl_docs "$DIR"

echo
echo "== Schritt 3/3: Auswertung =="
echo "Lies in der TR-App den aktuellen 'Brokerage'-Wert ab."
read -r -p "Brokerage-Wert in EUR (z. B. 4709.95): " DEPOT
read -r -p "Harvesting-Analyse mitlaufen lassen? (j/N): " HARVEST

ARGS=(--tr-export "$DIR" --depotwert "$DEPOT" --steuer)
case "$HARVEST" in
    j|J) ARGS+=(--harvesting) ;;
esac
.venv/bin/python main.py "${ARGS[@]}"
