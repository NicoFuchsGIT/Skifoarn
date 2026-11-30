"""Versuchsplan, Sensor-Setup und Konstanten.

Zuordnung laut Versuchsprotokoll (Interview):
- Gruppe A = Anfänger*in, B = guter Fahrer*in, C = Profi
- 160644 war ein Sensortest (kein Lauf) -> ausgeschlossen
- Profi: Sternum-Sensor B3 (…7955) leer in 163746 -> ab 164351 Ersatzsensor B2 (…790D);
  alle 4 Läufe werden verwendet, sofern die Datenprüfung (qc) sie freigibt.
- Pro Lauf: Handy einstecken -> kurzer Stillstand -> 6 Schwünge (1. = Rechtsschwung)
  -> Bremsschwung (wird verworfen).
- Sensoren: rechtes Bein (Oberkante Skischuh, Mitte Femur) + Sternum.
"""
from dataclasses import dataclass
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
RESULTS_DIR = Path(__file__).resolve().parent.parent / "results"

FS = 120.0  # Hz, Movella DOT

# Ordnername -> Kurzname
SEGMENTS = {
    "Oberkörper": "sternum",
    "Oberschenkel": "thigh",
    "Unterschenkel Schuh": "shank",
}
SEGMENT_LABEL = {"sternum": "Sternum", "thigh": "Oberschenkel", "shank": "Unterschenkel"}

LEVELS = ["Anfänger", "Gut", "Profi"]
# Kategoriale Palette (Slots 1–3, für alle Paare CVD-validiert)
LEVEL_COLOR = {"Anfänger": "#257de0", "Gut": "#f47230", "Profi": "#00b894"}
SEG_COLOR = {"sternum": "#257de0", "thigh": "#f47230", "shank": "#00b894"}


@dataclass(frozen=True)
class Trial:
    stamp: str      # Zeitstempel im Dateinamen
    level: str
    number: int     # Lauf-Nr. innerhalb der Person

    @property
    def name(self) -> str:
        return f"{self.level} #{self.number}"


TRIALS = [
    Trial("155858", "Anfänger", 1),
    Trial("160713", "Anfänger", 2),
    Trial("161114", "Anfänger", 3),
    Trial("162013", "Gut", 1),
    Trial("162348", "Gut", 2),
    Trial("162742", "Gut", 3),
    Trial("163425", "Profi", 1),
    Trial("163746", "Profi", 2),
    Trial("164351", "Profi", 3),
    Trial("164805", "Profi", 4),
]
EXCLUDED = {"160644": "Sensortest – kein Lauf (Schuh-Gyro max. 5 °/s)"}

N_TURNS = 6            # gewertete Schwünge pro Lauf
FIRST_TURN = "R"       # erster Schwung = Rechtsschwung

# Plausibilitätsgrenzen (Movella DOT: ±16 g, ±2000 °/s)
ACC_LIMIT = 16 * 9.81 + 5
GYR_LIMIT = 2000 + 5
EULER_LIMIT = 180 + 1
