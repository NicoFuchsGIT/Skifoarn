"""Kennwerte pro Schwung und pro Lauf.

Vorzeichen: Gierrate + = Linksdrehung (Welt-Z nach oben). Sensoren am RECHTEN Bein:
im Linksschwung ist das instrumentierte Bein Außenbein (Hauptlast), im
Rechtsschwung Innenbein.
"""
import numpy as np

from .config import FS
from .segmentation import detect_turns, xcorr_lag

G = 9.81


def _rms(x):
    return float(np.sqrt(np.mean(np.square(x))))


def turn_metrics(res):
    D, run = res["data"], res["run"]
    tr = res["trial"]
    a_run, b_run = run[0]["i0"], run[-1]["i1"]
    # Querneigung: Offset (Montage/Hang) über den Lauf entfernen – L- und R-Schwünge balancieren sich
    lat = {s: D[s]["incl_lat"].to_numpy() - D[s]["incl_lat"].to_numpy()[a_run:b_run].mean() for s in D}
    # Rumpf: Seitneigung im eigenen System (montage-/blickrichtungsunabhängig), ebenfalls offsetbereinigt
    side = D["sternum"]["side_tilt"].to_numpy()
    side = side - side[a_run:b_run].mean()
    rows = []
    for k, x in enumerate(run, 1):
        a, b = x["i0"], x["i1"]
        sgn = 1 if x["dir"] == "L" else -1
        inc = {s: sgn * lat[s][a:b] for s in D}
        torso = sgn * side[a:b]
        ipk = int(np.argmax(inc["shank"]))
        head = {s: abs(np.trapezoid(D[s]["yaw_lp"].to_numpy()[a:b], dx=1 / FS)) for s in D}
        knee = D["shank"]["knee_angle"].to_numpy()[a:b]
        rows.append(dict(
            level=tr.level, trial=tr.name, stamp=tr.stamp, turn=k, dir=x["dir"],
            leg_role="Außenbein" if x["dir"] == "L" else "Innenbein",
            t0=x["t0"], t1=x["t1"],
            duration_s=(b - a) / FS,
            heading_shank_deg=head["shank"],
            peak_yaw_shank=float(np.max(np.abs(D["shank"]["yaw_lp"].to_numpy()[a:b]))),
            incl_shank_deg=float(inc["shank"].max()),
            incl_thigh_deg=float(inc["thigh"].max()),
            torso_side_tilt_deg=float(torso.max()),
            torso_tilt_at_shank_peak_deg=float(torso[ipk]),
            angulation_deg=float(inc["shank"][ipk] - torso[ipk]),
            knee_range_deg=float(knee.max() - knee.min()),
            knee_mean_deg=float(knee.mean()),
            sternum_rot_ratio=head["sternum"] / head["shank"],
            sternum_lat_acc_g=float(D["sternum"]["acch_lp"].to_numpy()[a:b].max() / G),
            # Gleichgewichtsneigung arctan(a_h/g) und Ausnutzung durch den Kantwinkel
            incl_required_deg=float(np.degrees(np.arctan(D["sternum"]["acch_lp"].to_numpy()[a:b].max() / G))),
            vert_damping=_rms(D["sternum"]["accv_band"].to_numpy()[a:b]) / _rms(D["shank"]["accv_band"].to_numpy()[a:b]),
        ))
        rows[-1]["edge_ratio"] = rows[-1]["incl_shank_deg"] / rows[-1]["incl_required_deg"]
    return rows


def trial_metrics(res, turn_rows):
    D, run, t = res["data"], res["run"], res["t"]
    a, b = run[0]["i0"], run[-1]["i1"]
    dur = np.array([r["duration_s"] for r in turn_rows])
    inner = dur[1:5]  # Schwünge 2–5: beide Grenzen sind echte Kantenwechsel
    L = [r for r in turn_rows if r["dir"] == "L"]
    R = [r for r in turn_rows if r["dir"] == "R"]

    def sym(key):
        l, r = np.mean([x[key] for x in L]), np.mean([x[key] for x in R])
        return float((l - r) / ((l + r) / 2) * 100)

    # Rhythmus über Schwungpaare (1R+2L, 3R+4L, 5R+6L): unabhängig vom L/R-Wechsel,
    # der wegen der einseitigen Instrumentierung die Einzelschwungdauern verzerrt
    pairs = dur[0::2] + dur[1::2]
    # Geschwindigkeit aus der Kreisbewegung: v = a_h / ω (Sternum-Horizontalbeschl., Ski-Gierrate)
    acc_h = D["sternum"]["acch_lp"].to_numpy()[a:b]
    omega = np.radians(np.abs(D["shank"]["yaw_lp"].to_numpy()[a:b]))
    mov = omega > np.radians(40)
    speed = float(np.median(acc_h[mov] / omega[mov])) if mov.sum() > FS // 2 else np.nan

    # Phase Rumpf vs. Ski (Gierrate, Laufabschnitt), + = Rumpf dreht später als der Schuh
    lag, rr = xcorr_lag(D["sternum"]["yaw_lp"].to_numpy()[a:b], D["shank"]["yaw_lp"].to_numpy()[a:b], int(0.6 * FS))

    # Smartphone-Machbarkeit: Schwungerkennung nur mit dem Sternum-Sensor (≈ Handy in Brusttasche)
    st_turns, _ = detect_turns(t[a:b], D["sternum"]["yaw_rate"].to_numpy()[a:b], min_peak=20, min_heading=10)
    ref_bounds = np.array([x["t0"] for x in run[1:]])  # Kantenwechsel 1/2 … 5/6
    st_bounds = np.array([x["t0"] for x in st_turns[1:]]) if len(st_turns) > 1 else np.array([])
    if len(st_bounds):
        err = np.array([np.min(np.abs(st_bounds - rb)) for rb in ref_bounds])
        bound_err = float(np.median(err))
        hits = int((err < 0.5).sum())          # erkannt = Abweichung zum Skischuh < 0,5 s
    else:
        bound_err, hits = np.nan, 0

    return dict(
        level=res["trial"].level, trial=res["trial"].name, stamp=res["trial"].stamp,
        run_time_s=float(t[b - 1] - t[a]),
        turn_dur_mean_s=float(inner.mean()),
        turn_dur_cv_pct=float(inner.std(ddof=1) / inner.mean() * 100),
        cv_pair_pct=float(pairs.std(ddof=1) / pairs.mean() * 100),
        speed_ms=speed,
        sym_duration_pct=sym("duration_s"),
        sym_incl_shank_pct=sym("incl_shank_deg"),
        sternum_yaw_lag_ms=lag / FS * 1000, sternum_yaw_lag_r=rr,
        sternum_only_turns=len(st_turns), sternum_only_edgechange_err_s=bound_err,
        sternum_only_hits=hits, sternum_only_ref=len(ref_bounds),
        static_shank_lean_deg=res["static_lean"], static_knee_deg=res["knee_static"],
        **res["calib"],
        note=res["note"],
    )
