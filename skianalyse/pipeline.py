"""Verarbeitung eines Laufs: Laden -> Bereinigen -> Orientierung -> Sync -> Kalibrierung -> Schwünge."""
import numpy as np
from scipy.spatial.transform import Rotation

from .config import FS, SEGMENTS
from .io import load_sensor
from .orientation import add_global, gravity_check
from .segmentation import (detect_turns, lowpass, resample_common, select_run_turns,
                           shift, static_mask, vibration_lag)


def ski_frame(d_shank, idx_static):
    """Ski-Koordinatensystem aus dem Unterschenkel-Sensor.

    Alle Segmentwinkel kommen aus der Sensorfusion relativ zur Schwerkraft (Welt-Z) und
    brauchen keine aufrechte Referenzhaltung. Der Stillstand liefert nur die Skirichtung.

    Annahme: Im Stillstand neigt sich der Unterschenkel (Skischuh-Vorlage) nur nach
    vorne. Die horizontale Projektion seiner Längsachse liefert damit die Fahrt-/
    Skirichtung; dieser Vektor wird ins Sensorsystem übertragen und rotiert ab dann
    mit dem Schuh mit. -> unabhängig davon, wie der Sensor um die Längsachse
    verdreht montiert war.
    """
    L = d_shank[["L_x", "L_y", "L_z"]].to_numpy()[idx_static].mean(0)
    f_world = np.array([L[0], L[1], 0.0])
    f_world /= np.linalg.norm(f_world)
    q = d_shank[["q_x", "q_y", "q_z", "q_w"]].to_numpy()[idx_static]
    R_static = Rotation.from_quat(q).mean()
    f_sensor = R_static.inv().apply(f_world)
    R = Rotation.from_quat(d_shank[["q_x", "q_y", "q_z", "q_w"]].to_numpy())
    f = R.apply(f_sensor)
    f[:, 2] = 0
    f /= np.linalg.norm(f, axis=1, keepdims=True)
    left = np.column_stack([-f[:, 1], f[:, 0], np.zeros(len(f))])
    static_lean = float(np.degrees(np.arccos(np.clip(L[2] / np.linalg.norm(L), -1, 1))))
    return f, left, static_lean


def process_trial(trial):
    qc = []
    raw = {}
    for folder, seg in SEGMENTS.items():
        d, rep = load_sensor(folder, trial.stamp)
        raw[seg] = add_global(d)
        rep.update(stamp=trial.stamp, trial=trial.name)
        qc.append(rep)

    # --- Synchronisation: Start gemeinsam; Oberschenkel über Schnee-Vibrationen prüfen/korrigieren
    lag_th, r_th = vibration_lag(raw["thigh"], raw["shank"])
    lag_st, r_st = vibration_lag(raw["sternum"], raw["shank"])
    sync = dict(thigh_lag=lag_th, thigh_r=r_th, sternum_lag=lag_st, sternum_r=r_st)
    if r_th > 0.85 and lag_th != 0:
        raw["thigh"] = shift(raw["thigh"], lag_th)
        sync["thigh_corrected"] = True
    else:
        sync["thigh_corrected"] = False
    # Sternum: Vibrationskorrelation zu schwach (Rumpf dämpft) -> keine Korrektur, nur dokumentiert
    D = resample_common(raw)
    t = D["shank"]["t"].to_numpy()

    # --- Schwünge (Referenz: Unterschenkel = Skirichtung)
    turns, w = detect_turns(t, D["shank"]["yaw_rate"].to_numpy())
    run, brake, note = select_run_turns(turns, t, w)
    if run is None:
        raise RuntimeError(f"{trial.name}: {note}")

    # --- Stillstand vor Schwung 1 (nach dem Einstecken des Handys) -> statische Kalibrierung
    st = static_mask(D)
    cand = np.where(st[: run[0]["i0"]])[0]
    if len(cand) == 0:
        raise RuntimeError(f"{trial.name}: kein Stillstand vor Schwung 1")
    end = cand[-1]
    start = end
    while start > 0 and st[start - 1]:
        start -= 1
    start = max(start, end - int(3 * FS))  # max. die letzten 3 s des Stillstands
    idx_static = np.arange(start, end + 1)

    calib = dict(calib_t0=float(t[idx_static[0]]), calib_t1=float(t[idx_static[-1]]),
                 calib_sternum_tilt_deg=float(D["sternum"]["tilt"].to_numpy()[idx_static].mean()),
                 calib_shank_tilt_deg=float(D["shank"]["tilt"].to_numpy()[idx_static].mean()))
    for rep in qc:
        d = D[rep["segment"]]
        m = np.zeros(len(d), bool)
        m[idx_static] = True
        rep["gravity_err_med_deg"], rep["gravity_err_p95_deg"] = gravity_check(d, m)
        rep["static_gyr_sd"] = float(d["gyr_norm"].to_numpy()[idx_static].std())
        rep["covers_run"] = bool(d["t"].iloc[-1] >= brake["t1"] - 1e-9)

    # --- Ski-Koordinatensystem und abgeleitete Winkel
    f, left, static_lean = ski_frame(D["shank"], idx_static)
    for seg, d in D.items():
        L = d[["L_x", "L_y", "L_z"]].to_numpy()
        d["incl_lat"] = lowpass(np.degrees(np.arcsin(np.clip((L * left).sum(1), -1, 1))), 3)  # + = nach links
        d["incl_fwd"] = lowpass(np.degrees(np.arcsin(np.clip((L * f).sum(1), -1, 1))), 3)    # + = nach vorne
        d["side_tilt"] = lowpass(d["side_tilt_raw"].to_numpy(), 3)
        d["heading"] = np.cumsum(d["yaw_rate"].to_numpy()) / FS                             # integrierte Gierrate
        d["yaw_lp"] = lowpass(d["yaw_rate"].to_numpy(), 1.0)
        d["accv_band"] = (lambda x: x - lowpass(x, 0.3))(lowpass(d["freeacc_z"].to_numpy(), 10))
        d["acch_lp"] = lowpass(d["freeacc_h"].to_numpy(), 1.5)
    Lt = D["thigh"][["L_x", "L_y", "L_z"]].to_numpy()
    Ls = D["shank"][["L_x", "L_y", "L_z"]].to_numpy()
    knee = np.degrees(np.arccos(np.clip((Lt * Ls).sum(1), -1, 1)))
    knee_static = knee[idx_static].mean()
    # absoluter Kniewinkel (Winkel zwischen den Längsachsen, aus der schwerkraftreferenzierten
    # Sensorfusion) – unabhängig von der Haltung im Stand (Anfänger*in: auf Stöcke gestützt)
    D["shank"]["knee_angle"] = lowpass(knee, 3)

    return dict(trial=trial, data=D, t=t, turns_all=turns, yaw_ref=w, run=run, brake=brake,
                note=note, idx_static=idx_static, static_lean=static_lean,
                knee_static=float(knee_static), sync=sync, calib=calib, qc=qc)
