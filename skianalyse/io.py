"""Einlesen + Bereinigen der Movella-DOT-CSV-Exporte."""
import numpy as np
import pandas as pd

from .config import ACC_LIMIT, DATA_DIR, EULER_LIMIT, GYR_LIMIT, SEGMENTS

ACC = ["Acc_X", "Acc_Y", "Acc_Z"]
GYR = ["Gyr_X", "Gyr_Y", "Gyr_Z"]
EUL = ["Euler_X", "Euler_Y", "Euler_Z"]


def find_file(folder: str, stamp: str):
    files = sorted((DATA_DIR / folder).glob(f"*_{stamp}.csv"))
    if len(files) != 1:
        raise FileNotFoundError(f"{folder}/{stamp}: {len(files)} Dateien gefunden")
    return files[0]


def load_sensor(folder: str, stamp: str):
    """Liest eine Sensordatei und bereinigt sie.

    Rückgabe: (DataFrame, Bericht-dict). Bereinigung:
    - Zeile 0 (Acc/Gyr = 0, Filter noch nicht initialisiert) wird verworfen
    - physikalisch unmögliche Einzelwerte (Bitfehler ~1e28…1e35) -> NaN -> linear interpoliert
    - Euler-Ausreißer werden ebenfalls entfernt; da Euler zyklisch ist, wird über
      Quaternion-nahe Nachbarn interpoliert (hier: Vorwärtsauffüllen, nur Einzelsamples betroffen)
    """
    f = find_file(folder, stamp)
    d = pd.read_csv(f, skipinitialspace=True).dropna(axis=1, how="all")
    rep = {"file": f.name, "segment": SEGMENTS[folder], "sensor_id": f.name.split("_")[1],
           "n_raw": len(d)}
    d = d.iloc[1:].reset_index(drop=True)

    pc = np.diff(d["PacketCounter"].to_numpy())
    rep["packet_gaps"] = int((pc != 1).sum())

    bad_acc = ~np.isfinite(d[ACC]) | (d[ACC].abs() > ACC_LIMIT)
    bad_gyr = ~np.isfinite(d[GYR]) | (d[GYR].abs() > GYR_LIMIT)
    bad_eul = ~np.isfinite(d[EUL]) | (d[EUL].abs() > EULER_LIMIT)
    rep["bad_acc"] = int(bad_acc.to_numpy().sum())
    rep["bad_gyr"] = int(bad_gyr.to_numpy().sum())
    rep["bad_euler"] = int(bad_eul.to_numpy().sum())

    d[ACC] = d[ACC].mask(bad_acc).interpolate(limit_direction="both")
    d[GYR] = d[GYR].mask(bad_gyr).interpolate(limit_direction="both")
    d[EUL] = d[EUL].mask(bad_eul).ffill().bfill()

    stf = d["SampleTimeFine"].to_numpy(dtype=np.int64)
    rep["stf0"] = int(stf[0])  # interne Sensoruhr (µs) beim ersten gültigen Sample
    dt = np.diff(stf) % 2**32  # µs-Zähler läuft bei 2^32 über
    t = np.concatenate([[0], np.cumsum(dt)]) / 1e6
    d.insert(0, "t", t)
    rep["duration_s"] = float(t[-1])
    rep["n"] = len(d)
    return d, rep


def first_timestamp(folder: str, stamp: str):
    """Sensor-ID und interne Uhrzeit (SampleTimeFine, µs) des ersten gültigen Samples (Zeile 1)."""
    f = find_file(folder, stamp)
    stf = pd.read_csv(f, skipinitialspace=True, usecols=["SampleTimeFine"], nrows=2)["SampleTimeFine"]
    return f.name.split("_")[1], int(stf.iloc[1])


def wrap_us(x):
    """Differenz zweier SampleTimeFine-Werte (µs) unter Berücksichtigung des Überlaufs bei 2^32."""
    return (int(x) + 2**31) % 2**32 - 2**31
