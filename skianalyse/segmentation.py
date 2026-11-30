"""Zeitliche Synchronisation, Stillstand-Erkennung und Schwung-Segmentierung."""
import numpy as np
from scipy.signal import butter, filtfilt

from .config import FS, N_TURNS


def lowpass(x, fc, order=2):
    b, a = butter(order, fc / (FS / 2))
    return filtfilt(b, a, x)


def bandpass(x, lo, hi, order=4):
    b, a = butter(order, [lo / (FS / 2), hi / (FS / 2)], "band")
    return filtfilt(b, a, x)


def xcorr_lag(x, y, max_lag):
    """Lag (Samples), um den x gegenüber y verzögert ist (+ = x später), und Korrelationskoeffizient."""
    n = min(len(x), len(y))
    x = x[:n] - x[:n].mean()
    y = y[:n] - y[:n].mean()
    lags = np.arange(-max_lag, max_lag + 1)
    c = np.array([np.dot(x[max(0, l):n + min(0, l)], y[max(0, -l):n - max(0, l)]) for l in lags])
    c /= np.sqrt(np.dot(x, x) * np.dot(y, y))
    i = int(np.argmax(c))
    return int(lags[i]), float(c[i])


def vibration_lag(d, ref, max_lag=24):
    """Zeitversatz über die Hüllkurve hochfrequenter Schnee-Vibrationen (5–20 Hz)."""
    def env(df):
        return lowpass(np.abs(bandpass(df["acc_norm"].to_numpy(), 5, 20)), 8)
    return xcorr_lag(env(d), env(ref), max_lag)


def shift(d, lag):
    """Verschiebt die Zeitachse eines Sensors um -lag Samples (Korrektur einer Verzögerung)."""
    d = d.copy()
    d["t"] = d["t"] - lag / FS
    return d


def resample_common(sensors):
    """Interpoliert alle Sensoren auf ein gemeinsames 120-Hz-Raster (Schnittmenge der Zeiten)."""
    t0 = max(d["t"].iloc[0] for d in sensors.values())
    t1 = min(d["t"].iloc[-1] for d in sensors.values())
    t = np.arange(np.ceil(t0 * FS), np.floor(t1 * FS) + 1) / FS
    out = {}
    for seg, d in sensors.items():
        cols = [c for c in d.columns if c != "t" and np.issubdtype(d[c].dtype, np.number)]
        r = {c: np.interp(t, d["t"].to_numpy(), d[c].to_numpy()) for c in cols}
        r["t"] = t
        import pandas as pd
        out[seg] = pd.DataFrame(r)
    return out


def static_mask(sensors, gyr_thresh=8.0, min_len_s=0.5):
    """Stillstand = alle Sensoren gleichzeitig ruhig (Gyro-Betrag < Schwelle) für ≥ min_len_s."""
    g = np.max([lowpass(d["gyr_norm"].to_numpy(), 2) for d in sensors.values()], axis=0)
    m = g < gyr_thresh
    out = np.zeros_like(m)
    i, n = 0, len(m)
    while i < n:
        if m[i]:
            j = i
            while j < n and m[j]:
                j += 1
            if j - i >= min_len_s * FS:
                out[i:j] = True
            i = j
        else:
            i += 1
    return out


def detect_turns(t, yaw_rate, fc=1.0, min_peak=30.0, min_heading=12.0):
    """Schwünge = Abschnitte zwischen Nulldurchgängen der tiefpassgefilterten Gierrate.

    Gierrate in °/s um die Welt-Vertikale: + = Linksschwung, − = Rechtsschwung.
    Abschnitte mit zu kleiner Spitze/Richtungsänderung werden mit dem Nachbarn
    gleichen Vorzeichens verschmolzen bzw. verworfen.
    """
    w = lowpass(yaw_rate, fc)
    s = np.sign(w)
    zc = np.where(np.diff(s) != 0)[0] + 1
    bounds = np.concatenate([[0], zc, [len(w)]])
    segs = []
    for a, b in zip(bounds[:-1], bounds[1:]):
        if b - a < 2:
            continue
        pk = w[a:b][np.argmax(np.abs(w[a:b]))]
        dpsi = np.trapezoid(w[a:b], t[a:b])
        segs.append(dict(i0=a, i1=b, peak=pk, dpsi=dpsi))
    turns = [s_ for s_ in segs if abs(s_["peak"]) >= min_peak and abs(s_["dpsi"]) >= min_heading]
    # gleiches Vorzeichen direkt hintereinander (kleine Gegenbewegung dazwischen) -> zusammenfassen
    merged = []
    for s_ in turns:
        if merged and np.sign(merged[-1]["peak"]) == np.sign(s_["peak"]):
            m = merged[-1]
            m["i1"] = s_["i1"]
            m["dpsi"] = np.trapezoid(w[m["i0"]:m["i1"]], t[m["i0"]:m["i1"]])
            m["peak"] = max(m["peak"], s_["peak"], key=abs)
        else:
            merged.append(dict(s_))
    for m in merged:
        m["dir"] = "L" if m["peak"] > 0 else "R"
        m["t0"], m["t1"] = t[m["i0"]], t[m["i1"] - 1]
    return merged, w


def _split_last(turn, t, w, target_heading):
    """Trennt den letzten (übergroßen) Schwung in Schwung 6 + Bremsschwung.

    Primär an der tiefsten Senke von |Gierrate| zwischen den ersten beiden Spitzen;
    falls nur eine Spitze: dort, wo die Richtungsänderung des Schwungs dem Median
    der übrigen Schwünge entspricht.
    """
    from scipy.signal import find_peaks
    a, b = turn["i0"], turn["i1"]
    seg = np.abs(w[a:b])
    pk, _ = find_peaks(seg, prominence=10)
    if len(pk) >= 2:
        cut = a + pk[0] + int(np.argmin(seg[pk[0]:pk[1]]))
        how = "Senke zwischen 2 Gierraten-Spitzen"
    else:
        cum = np.abs(np.cumsum(w[a:b]) / FS)
        cut = a + int(np.searchsorted(cum, target_heading))
        how = "Median-Richtungsänderung (nur 1 Spitze)"
    sign = np.sign(turn["peak"])
    def mk(i0, i1):
        ww = w[i0:i1]
        return dict(i0=i0, i1=i1, peak=ww[np.argmax(np.abs(ww))],
                    dpsi=np.trapezoid(ww, t[i0:i1]), dir=turn["dir"], t0=t[i0], t1=t[i1 - 1])
    return mk(a, cut), mk(cut, b), how


def select_run_turns(turns, t, w, min_first=40.0):
    """Wählt die 6 gewerteten Schwünge + Bremsschwung.

    - Schwung 1 = erster Rechtsschwung mit ≥ min_first° Richtungsänderung
      (kleine Anfahrbewegungen davor werden ignoriert); Bewegungen < min_first° am
      Ende (Ausrollen) ebenfalls; Beginn von Schwung 1 =
      letzter Zeitpunkt vor der Spitze mit |Gierrate| < 10 % der Spitze.
    - Folgen danach ≥ 7 Schwünge: Nr. 7 = Bremsschwung.
    - Folgen genau 6 und ist Nr. 6 > 1,3× Median(2–5): Schwung 6 geht ohne
      Kantenwechsel in den Bremsschwung über -> wird getrennt.
    Rückgabe: (Liste der 6 Schwünge, Bremsschwung, Notiz) oder (None, None, Fehler).
    """
    starts = [k for k, x in enumerate(turns) if x["dir"] == "R" and abs(x["dpsi"]) >= min_first]
    if not starts:
        return None, None, "kein Rechtsschwung gefunden"
    seq = [dict(x) for x in turns[starts[0]:]]
    n_roll = 0
    while len(seq) > N_TURNS and abs(seq[-1]["dpsi"]) < min_first:  # Ausrollen am Ende
        seq.pop()
        n_roll += 1
    first = seq[0]
    a, b = first["i0"], first["i1"]
    ipk = a + int(np.argmax(np.abs(w[a:b])))
    below = np.where(np.abs(w[a:ipk]) < 0.1 * abs(first["peak"]))[0]
    if len(below):
        first["i0"] = a + int(below[-1])
        first["t0"] = t[first["i0"]]
        first["dpsi"] = np.trapezoid(w[first["i0"]:b], t[first["i0"]:b])
    note = ""
    if len(seq) >= N_TURNS + 1:
        run, brake = seq[:N_TURNS], seq[N_TURNS]
        note = "Bremsschwung separat"
        if len(seq) > N_TURNS + 1:
            note += f" (+{len(seq) - N_TURNS - 1} weitere Bewegung ignoriert)"
    elif len(seq) == N_TURNS:
        med = np.median([abs(x["dpsi"]) for x in seq[1:5]])
        if abs(seq[-1]["dpsi"]) > 1.3 * med:
            t6, brake, how = _split_last(seq[-1], t, w, med)
            run = seq[:-1] + [t6]
            note = f"Schwung 6 -> Bremsschwung getrennt ({how})"
        else:
            return None, None, "6 Schwünge, aber kein Bremsschwung erkennbar"
    else:
        return None, None, f"nur {len(seq)} Schwünge ab 1. Rechtsschwung"
    if n_roll:
        note += f"; {n_roll} Ausrollbewegung(en) < {min_first:.0f}° ignoriert"
    dirs = "".join(x["dir"] for x in run)
    if dirs != "RLRLRL":
        return None, None, f"Richtungsfolge {dirs} != RLRLRL"
    return run, brake, note
