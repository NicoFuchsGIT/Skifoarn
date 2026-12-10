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


def _sensor(ax, xy, angle, label, text_xy, ha="left"):
    w, h = 0.11, 0.065
    box = FancyBboxPatch((xy[0] - w / 2, xy[1] - h / 2), w, h, boxstyle="round,pad=0.006,rounding_size=0.015",
                         fc=SENSOR, ec="white", lw=0.8, zorder=6)
    t = matplotlib.transforms.Affine2D().rotate_deg_around(xy[0], xy[1], angle) + ax.transData
    box.set_transform(t)
    ax.add_patch(box)
    ax.annotate(label, xy=xy, xytext=text_xy, ha=ha, va="center", fontsize=7,
                arrowprops=dict(arrowstyle="-", color=TEXT2, lw=0.6), zorder=7)


def fig_setup(path):
    """(a) Sensorplatzierung (Seitenansicht), (b) Kurs (Draufsicht)."""
    with plt.rc_context(RC):
        fig, (a, b) = plt.subplots(1, 2, figsize=(COL_W, 1.8), gridspec_kw=dict(width_ratios=[1.05, 1]))
        # ---------- (a) Skifahrer*in Seitenansicht (schematisch)
        a.set_xlim(-0.55, 1.25)
        a.set_ylim(-0.2, 1.62)
        a.set_aspect("equal")
        a.axis("off")
        ankle, knee, hip, neck, head = (0.0, 0.10), (0.24, 0.48), (0.02, 0.86), (0.22, 1.30), (0.27, 1.44)
        body = dict(color="#4d4d4d", lw=5.5, solid_capstyle="round", zorder=3)
        a.plot([-0.42, 0.62], [0.0, 0.0], color=FH_BLUE, lw=3, solid_capstyle="round")          # Ski
        a.add_patch(Polygon([(-0.10, 0.0), (0.16, 0.0), (0.12, 0.12), (0.10, 0.27), (-0.03, 0.27), (-0.07, 0.10)],
                            closed=True, fc="#8c8c8c", ec="none", zorder=2))                       # Skischuh
        a.plot(*zip(ankle, knee), **body)
        a.plot(*zip(knee, hip), **body)
        a.plot(*zip(hip, neck), **body)
        a.add_patch(plt.Circle(head, 0.085, color="#4d4d4d", zorder=3))
        a.plot([0.20, 0.42, 0.62], [1.24, 1.02, 0.98], color="#4d4d4d", lw=3.5, solid_capstyle="round")  # Arm
        a.plot([0.62, 0.42], [0.98, 0.02], color="#9a9a9a", lw=1.2)                               # Stock
        sh = ((ankle[0] + knee[0]) / 2 + 0.035, 0.26)
        th = ((knee[0] + hip[0]) / 2 + 0.05, (knee[1] + hip[1]) / 2 + 0.02)
        st = (0.30, 1.13)
        _sensor(a, sh, -58, "Skischuh-\nOberkante", (0.55, 0.36))
        _sensor(a, th, 60, "Oberschenkel\n(Mitte Femur)", (0.55, 0.70))
        _sensor(a, st, -66, "Sternum", (0.62, 1.30))
        a.text(-0.52, 1.56, "(a)", fontsize=8, weight="bold")
        a.text(-0.52, -0.17, "rechtes Bein · Movella DOT · 120 Hz", fontsize=6.5, color=TEXT2)

        # ---------- (b) Kurs Draufsicht
        b.axis("off")
        b.set_xlim(-2.5, 1.9)
        b.set_ylim(-0.2, 7.6)
        b.invert_yaxis()
        s = np.linspace(0.5, 6.5, 400)
        x = -np.sin(np.pi * (s - 0.5))   # 1. Schwung = rechts (in Fahrtrichtung, Draufsicht von oben)
        b.plot(x, s, color=FH_BLUE, lw=1.6)
        for k in range(6):
            yk = 1.0 + k
            xk = -np.sin(np.pi * (yk - 0.5)) * 1.08
            b.plot([xk], [yk], marker="v", ms=6, color="#d1495b" if k % 2 == 0 else FH_BLUE, mec="white", mew=0.5)
            b.text(xk + (0.32 if xk > 0 else -0.32), yk, f"{k + 1}{'R' if k % 2 == 0 else 'L'}",
                   ha="left" if xk > 0 else "right", va="center", fontsize=7)
        yb = np.linspace(6.5, 7.35, 60)
        b.plot(-np.sin(np.pi * 6.0) + 0.9 * np.sin((yb - 6.5) / 0.85 * np.pi / 2), yb, color=FH_BLUE, lw=1.6, ls=(0, (2, 1.4)))
        b.text(1.05, 7.3, "Brems-\nschwung", fontsize=6.5, color=TEXT2, va="center")
        b.plot([0], [0.15], marker="o", ms=5, color=TEXT)
        b.text(0.18, 0.15, "Start: Stillstand", fontsize=6.5, va="center", color=TEXT2)
        b.annotate("", xy=(-2.2, 3.2), xytext=(-2.2, 1.2),
                   arrowprops=dict(arrowstyle="-|>", color=TEXT2, lw=0.8))
        b.text(-2.32, 2.2, "Falllinie", rotation=90, fontsize=6.5, color=TEXT2, va="center", ha="right")
        b.text(-2.5, -0.1, "(b)", fontsize=8, weight="bold")
        fig.tight_layout(pad=0.3, w_pad=0.2)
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
        fig, axes = plt.subplots(2, 2, figsize=(COL_W, 2.15), sharex=True)
        for ax, (title, key, unit) in zip(axes.flat, panels):
            for lv in LEVELS:
                arr = np.array(cyc[lv][key])
                m, sd = arr.mean(0), arr.std(0)
                ax.fill_between(pct, m - sd, m + sd, color=LEVEL_COLOR[lv], alpha=0.13, lw=0)
                ax.plot(pct, m, color=LEVEL_COLOR[lv], lw=1.6, label=lv)
            ax.set_title(f"{title} [{unit}]", loc="left")
            ax.axhline(0, color="#999999", lw=0.5)
            ax.set_xticks([0, 25, 50, 75, 100])
        axes[0, 1].set_ylim(axes[0, 0].get_ylim())
        for ax in axes[1]:
            ax.set_xlabel("Schwungzeit [%]")
        axes[0, 0].legend(loc="upper right", handlelength=1.2)
        # Kernaussage direkt annotieren
        axes[0, 1].annotate("Rumpf dreht\nnach dem Ski", xy=(66, 30), xytext=(70, 78), fontsize=6.5,
                            color=TEXT, ha="center", arrowprops=dict(arrowstyle="-", lw=0.6, color=TEXT2))
        axes[0, 1].annotate("Rumpf dreht vor\n& mit dem Ski", xy=(32, 66), xytext=(22, 100), fontsize=6.5,
                            color=TEXT, ha="center", arrowprops=dict(arrowstyle="-", lw=0.6, color=TEXT2))
        fig.tight_layout(pad=0.3, h_pad=0.6, w_pad=0.8)
        fig.savefig(path)
        plt.close(fig)
