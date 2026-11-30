"""Orientierung aus der Sensorfusion der Movella DOTs.

Die DOTs exportieren Euler-Winkel (Roll X, Pitch Y, Yaw Z) ihres onboard
Kalman-Filters. Wir wandeln sie in Quaternionen/Rotationsmatrizen
R (Sensor -> Welt, Z_Welt = oben) um. Konvention 'xyz' extrinsisch
(= ZYX intrinsisch) wurde am Schwerkraftvektor verifiziert: im Stillstand gilt
R·acc ≈ (0, 0, +9.81).

Hinweis: Oberschenkel-Pitch liegt nahe -90° (Sensor-X zeigt senkrecht) – nahe am
Gimbal-Lock. Die Rotationsmatrix bleibt korrekt, für künftige Messungen aber
direkt Quaternionen exportieren.
"""
import numpy as np
from scipy.spatial.transform import Rotation

from .io import ACC, EUL, GYR

G = 9.81


def rotations(d) -> Rotation:
    return Rotation.from_euler("xyz", d[EUL].to_numpy(), degrees=True)


def add_global(d):
    """Ergänzt Quaternion, globale Größen und Segmentlängsachse.

    Sensormontage: Sensor-X liegt entlang der Segmentlängsachse (zeigt nach oben;
    im Stand trägt X 85–99 % der Schwerkraft). Größen, die nur von X bzw. vom
    Weltkoordinatensystem abhängen, sind unabhängig von der Verdrehung des Sensors
    um die Längsachse.
    """
    R = rotations(d)
    q = R.as_quat()  # x, y, z, w
    d[["q_x", "q_y", "q_z", "q_w"]] = q
    acc_g = R.apply(d[ACC].to_numpy())
    gyr_g = R.apply(d[GYR].to_numpy())
    long_axis = R.apply(np.array([1.0, 0.0, 0.0]))
    d[["accG_x", "accG_y", "accG_z"]] = acc_g
    d["freeacc_z"] = acc_g[:, 2] - G                         # vertikale Beschleunigung
    d["freeacc_h"] = np.hypot(acc_g[:, 0], acc_g[:, 1])     # horizontale Beschleunigung
    d[["gyrG_x", "gyrG_y", "gyrG_z"]] = gyr_g
    d["yaw_rate"] = gyr_g[:, 2]                              # °/s um die Vertikale (+ = links)
    d[["L_x", "L_y", "L_z"]] = long_axis
    # Seitneigung im eigenen Frontalebene: Sensor-Y (bei X oben, Z nach vorne = nach rechts)
    # gegen die Horizontale; + = Neigung nach links. Für das Sternum robust, da der Sensor
    # flach auf dem Brustbein sitzt (im Stand < 5° Y-Anteil der Schwerkraft).
    y_axis = R.apply(np.array([0.0, 1.0, 0.0]))
    d["side_tilt_raw"] = np.degrees(np.arcsin(np.clip(y_axis[:, 2], -1, 1)))
    d["tilt"] = np.degrees(np.arccos(np.clip(long_axis[:, 2], -1, 1)))  # Neigung zur Vertikalen
    d["gyr_norm"] = np.linalg.norm(d[GYR].to_numpy(), axis=1)
    d["acc_norm"] = np.linalg.norm(d[ACC].to_numpy(), axis=1)
    return d


def gravity_check(d, static_mask):
    """Winkelfehler zwischen gemessenem Beschleunigungsvektor und Welt-Vertikale im Stillstand."""
    a = d[["accG_x", "accG_y", "accG_z"]].to_numpy()[static_mask]
    if len(a) == 0:
        return np.nan, np.nan
    ang = np.degrees(np.arccos(np.clip(a[:, 2] / np.linalg.norm(a, axis=1), -1, 1)))
    return float(np.median(ang)), float(np.percentile(ang, 95))
