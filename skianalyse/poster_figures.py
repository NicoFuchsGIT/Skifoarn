"""Abbildungen für das Poster (Spaltenbreite der Vorlage: 122 mm bei A3, gedruckt auf A1)."""
import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyBboxPatch, Polygon  # noqa: E402

from .config import LEVEL_COLOR, LEVELS  # noqa: E402
from .plots import turn_cycles  # noqa: E402

COL_W = 4.8  # inch, eine Spalte der Vorlage
TEXT, TEXT2, GRID = "#191919", "#666666", "#e6e6e6"
FH_BLUE = "#00659C"
SENSOR = "#f47230"

RC = {
    "font.family": "DejaVu Sans", "font.size": 7.5, "axes.titlesize": 8, "axes.labelsize": 7.5,
    "xtick.labelsize": 7, "ytick.labelsize": 7, "legend.fontsize": 7,
    "axes.edgecolor": "#bbbbbb", "axes.labelcolor": TEXT, "text.color": TEXT,
    "xtick.color": TEXT2, "ytick.color": TEXT2, "axes.grid": True, "grid.color": GRID,
    "grid.linewidth": 0.5, "axes.spines.top": False, "axes.spines.right": False,
    "legend.frameon": False, "savefig.dpi": 400, "lines.linewidth": 1.4,
}


def _unit(deg_from_vertical):
    """Einheitsvektor, um `deg` aus der Senkrechten nach vorne (+x) gekippt."""
    r = np.radians(deg_from_vertical)
    return np.array([np.sin(r), np.cos(r)])


def _capsule(ax, p, q, w, color, z=3):
    """Körpersegment als Kapsel mit Breite w (Dateneinheiten) zwischen p und q."""
    p, q = np.asarray(p, float), np.asarray(q, float)
    u = (q - p) / np.linalg.norm(q - p)
    n = np.array([-u[1], u[0]]) * w / 2
    ax.add_patch(Polygon([p + n, q + n, q - n, p - n], closed=True, fc=color, ec="none", zorder=z))
    for c in (p, q):
        ax.add_patch(plt.Circle(c, w / 2, fc=color, ec="none", zorder=z))


def _sensor(ax, center, u, label, text_xy, ha="left", length=0.10, thick=0.05):
    """Sensor als Quader in Seitenansicht: Längsachse entlang des Segments (u)."""
    ang = np.degrees(np.arctan2(u[1], u[0]))
    box = FancyBboxPatch((center[0] - length / 2, center[1] - thick / 2), length, thick,
                         boxstyle="round,pad=0,rounding_size=0.012", fc=SENSOR, ec="white", lw=0.7, zorder=6)
    box.set_transform(matplotlib.transforms.Affine2D().rotate_deg_around(center[0], center[1], ang) + ax.transData)
    ax.add_patch(box)
    ax.annotate(label, xy=center, xytext=text_xy, ha=ha, va="center", fontsize=6.6, linespacing=1.05,
                arrowprops=dict(arrowstyle="-", color=TEXT2, lw=0.6, shrinkA=1, shrinkB=2), zorder=7)


def fig_setup(path):
    """(a) Sensorplatzierung (Seitenansicht von rechts), (b) Kurs (Draufsicht, 1. Schwung = rechts)."""
    with plt.rc_context(RC):
        fig, (a, b) = plt.subplots(1, 2, figsize=(COL_W, 1.75), gridspec_kw=dict(width_ratios=[1.12, 1]))
        # ---------- (a) Seitenansicht von rechts, Blick nach rechts (rechtes Bein vorne = instrumentiert)
        a.set_xlim(-0.98, 1.22)
        a.set_ylim(-0.17, 1.66)
        a.set_aspect("equal")
        a.axis("off")
        body = "#4d4d4d"
        w_tr, w_th, w_sh, w_arm = 0.21, 0.15, 0.11, 0.07
        ankle = np.array([0.0, 0.10])
        u_sh, u_th, u_tr = _unit(22), _unit(-23), _unit(30)          # Unterschenkel, Oberschenkel, Rumpf
        knee = ankle + 0.44 * u_sh
        hip = knee + 0.44 * u_th
        shoulder = hip + 0.52 * u_tr
        elbow = shoulder + 0.27 * np.array([0.87, -0.50])
        hand = elbow + 0.24 * np.array([0.94, -0.34])
        n_sh_post = np.array([-u_sh[1], u_sh[0]])                       # hinten (Wade)
        n_th_ant = np.array([u_th[1], -u_th[0]])                        # vorne (Oberschenkel)
        n_tr_ant = np.array([u_tr[1], -u_tr[0]])                        # vorne (Brust)

        a.plot([-0.62, 0.82], [0.0, 0.0], color=FH_BLUE, lw=3, solid_capstyle="round", zorder=1)   # Ski
        _capsule(a, ankle, knee, w_sh, body)
        _capsule(a, knee, hip, w_th, body)
        _capsule(a, hip, shoulder, w_tr, body)
        _capsule(a, shoulder, elbow, w_arm, body, z=4)
        _capsule(a, elbow, hand, w_arm * 0.9, body, z=4)
        a.add_patch(plt.Circle(shoulder + 0.13 * u_tr + np.array([0.02, 0.03]), 0.085, fc=body, ec="none", zorder=3))  # Kopf
        # Skischuh: Schaft folgt der Vorlage des Unterschenkels, Oberkante bei 0,24 über dem Sprunggelenk
        cuff = ankle + 0.24 * u_sh
        hw = 0.085
        boot = [(-0.13, 0.0), (-0.125, 0.06), tuple(ankle + hw * n_sh_post + np.array([0.0, 0.02])),
                tuple(cuff + hw * n_sh_post), tuple(cuff - hw * n_sh_post),
                tuple(ankle + 0.05 * u_sh - hw * n_sh_post), (0.20, 0.085), (0.22, 0.0)]
        a.add_patch(Polygon(boot, closed=True, fc="#8c8c8c", ec="white", lw=0.6, zorder=5))

        th, sz = 0.05, 0.10
        st_c = hip + 0.74 * 0.52 * u_tr + (w_tr / 2 + th / 2) * n_tr_ant
        th_c = (hip + knee) / 2 + (w_th / 2 + th / 2) * n_th_ant
        sh_c = ankle + (0.24 + 0.065) * u_sh + (w_sh / 2 + th / 2) * n_sh_post
        _sensor(a, st_c, u_tr, "Sternum", (0.66, 0.96))
        _sensor(a, th_c, u_th, "Oberschenkel\nvorne, Mitte Femur", (0.56, 0.66))
        _sensor(a, sh_c, u_sh, "Skischuh-Oberkante,\nhinten (Wade)", (-0.24, 0.64), ha="right")
        a.text(-0.96, 1.58, "(a)", fontsize=8, weight="bold", va="top")
        a.text(-0.96, -0.14, "Ansicht von rechts · Movella DOT · 120 Hz", fontsize=6.2, color=TEXT2)

        # ---------- (b) Kurs in Draufsicht (oben = Start, Fahrt nach unten)
        # Blick von oben, Fahrt nach unten: rechts der fahrenden Person = links im Bild. Ein Rechts-
        # schwung dreht im Uhrzeigersinn und weicht deshalb zuerst nach rechts im Bild aus.
        b.axis("off")
        b.set_xlim(-2.55, 2.05)
        b.set_ylim(-0.35, 7.7)
        b.invert_yaxis()
        sv = np.linspace(0.5, 6.5, 400)
        b.plot(np.sin(np.pi * (sv - 0.5)), sv, color=FH_BLUE, lw=1.6, zorder=2)
        for k in range(1, 7):
            side = 1 if k % 2 else -1                                    # 1R rechts im Bild, 2L links …
            col = "#d1495b" if side > 0 else FH_BLUE
            b.plot([0.78 * side], [k], marker="o", ms=4.2, color=col, mec="white", mew=0.5, zorder=3)  # Tor
            b.text(side * 1.28, k, f"{k}{'R' if side > 0 else 'L'}", ha="left" if side > 0 else "right",
                   va="center", fontsize=7)
        # Legende Tore (Torabstand laut Aufbau ≈ 4 m)
        b.plot([-2.42], [7.02], marker="o", ms=4.2, color="#d1495b", mec="white", mew=0.5)
        b.plot([-2.18], [7.02], marker="o", ms=4.2, color=FH_BLUE, mec="white", mew=0.5)
        b.text(-1.98, 7.02, "Tore,\nAbstand ≈ 4 m", fontsize=6.2, color=TEXT2, va="center", linespacing=1.0)
        # Bremsschwung: Linksschwung 6 läuft ohne Kantenwechsel bis zum Stillstand weiter
        p0 = np.array([0.0, 6.5])
        d0 = np.array([np.pi, 1.0]) / np.hypot(np.pi, 1.0)
        p3 = np.array([1.30, 6.86])
        d3 = np.array([0.97, -0.24])
        p1, p2 = p0 + 0.42 * d0, p3 - 0.45 * d3
        tt = np.linspace(0, 1, 60)[:, None]
        bez = (1 - tt) ** 3 * p0 + 3 * (1 - tt) ** 2 * tt * p1 + 3 * (1 - tt) * tt ** 2 * p2 + tt ** 3 * p3
        b.plot(bez[:, 0], bez[:, 1], color=FH_BLUE, lw=1.6, ls=(0, (2, 1.4)), zorder=2)
        b.text(0.55, 7.42, "Bremsschwung\n(nicht gewertet)", fontsize=6.2, color=TEXT2, va="center", linespacing=1.0)
        b.plot([0], [0.5], marker="o", ms=4.5, color=TEXT, zorder=4)
        b.text(-0.22, 0.42, "Start (Stillstand)", fontsize=6.2, va="center", ha="right", color=TEXT2)
        b.annotate("", xy=(-2.25, 3.4), xytext=(-2.25, 1.4), arrowprops=dict(arrowstyle="-|>", color=TEXT2, lw=0.8))
        b.text(-2.37, 2.4, "Falllinie", rotation=90, fontsize=6.2, color=TEXT2, va="center", ha="right")
        b.text(-2.53, -0.25, "(b)", fontsize=8, weight="bold", va="top")
        fig.tight_layout(pad=0.25, w_pad=0.1)
        fig.savefig(path)
        plt.close(fig)


def fig_cycle(results, path):
    """Mittlerer Schwungverlauf, 2×2."""
    cyc = turn_cycles(results)
    panels = [("Gierrate Ski", "Gierrate Ski [°/s]", "°/s"), ("Gierrate Rumpf", "Gierrate Rumpf [°/s]", "°/s"),
              ("Kantwinkel Unterschenkel", "Kantwinkel Unterschenkel [°]", "°"),
              ("Kniewinkel", "Kniewinkel [°]", "°")]
    pct = np.linspace(0, 100, 101)
    with plt.rc_context(RC):
        fig, axes = plt.subplots(2, 2, figsize=(COL_W, 1.9), sharex=True)
        for ax, (title, key, unit) in zip(axes.flat, panels):
            for lv in LEVELS:
                arr = np.array(cyc[lv][key])
                m, sd = arr.mean(0), arr.std(0)
                ax.fill_between(pct, m - sd, m + sd, color=LEVEL_COLOR[lv], alpha=0.13, lw=0)
                ax.plot(pct, m, color=LEVEL_COLOR[lv], lw=1.6, label=lv)
            ax.set_title(f"{title} [{unit}]", loc="left")
            ax.axhline(0, color="#999999", lw=0.5)
            ax.set_xticks([0, 25, 50, 75, 100])
        lo, hi = axes[0, 0].get_ylim()
        for ax in axes[0]:
            ax.set_ylim(lo, hi * 1.2)                       # Platz für die Beschriftung über den Kurven
        for ax in axes[1]:
            ax.set_xlabel("Schwungzeit [%]")
        axes[1, 1].set_ylim(-4, 56)
        axes[1, 1].legend(loc="lower center", ncol=3, handlelength=1.2, columnspacing=1.0, borderaxespad=0.2)
        # Kernaussage direkt annotieren
        axes[0, 1].annotate("Rumpf dreht\nnach dem Ski", xy=(66, 30), xytext=(0.74, 0.97), textcoords="axes fraction",
                            fontsize=6.5, color=TEXT, ha="center", va="top",
                            arrowprops=dict(arrowstyle="-", lw=0.6, color=TEXT2))
        axes[0, 1].annotate("Rumpf dreht vor\n& mit dem Ski", xy=(32, 66), xytext=(0.25, 0.97), textcoords="axes fraction",
                            fontsize=6.5, color=TEXT, ha="center", va="top",
                            arrowprops=dict(arrowstyle="-", lw=0.6, color=TEXT2))
        fig.tight_layout(pad=0.3, h_pad=0.6, w_pad=0.8)
        fig.savefig(path)
        plt.close(fig)
