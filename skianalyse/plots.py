"""Matplotlib-Abbildungen."""
import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from .config import FS, LEVEL_COLOR, LEVELS, SEG_COLOR, SEGMENT_LABEL  # noqa: E402

TEXT = "#191919"
TEXT2 = "#666666"
GRID = "#e6e6e6"
TURN_SHADE = {"R": "#eef4fc", "L": "#f7f7f7"}

plt.rcParams.update({
    "font.size": 9, "axes.titlesize": 10, "axes.labelsize": 9,
    "axes.edgecolor": "#bbbbbb", "axes.labelcolor": TEXT, "text.color": TEXT,
    "xtick.color": TEXT2, "ytick.color": TEXT2, "axes.grid": True, "grid.color": GRID,
    "grid.linewidth": 0.6, "axes.spines.top": False, "axes.spines.right": False,
    "legend.frameon": False, "figure.dpi": 100, "savefig.dpi": 200, "lines.linewidth": 1.4,
})


def _shade_turns(ax, res, labels=False):
    t = res["t"]
    a, b = res["idx_static"][0], res["idx_static"][-1]
    ax.axvspan(t[a], t[b], color="#d9d9d9", alpha=0.6, lw=0)
    for k, x in enumerate(res["run"], 1):
        ax.axvspan(x["t0"], x["t1"], color=TURN_SHADE[x["dir"]], lw=0, zorder=0)
        if labels:
            ax.text((x["t0"] + x["t1"]) / 2, 1.0, f"{k}{x['dir']}", transform=ax.get_xaxis_transform(),
                    ha="center", va="bottom", fontsize=7, color=TEXT2)
    br = res["brake"]
    ax.axvspan(br["t0"], br["t1"], facecolor="none", edgecolor="#999999", hatch="///", lw=0, zorder=0)


def fig_quality(results, path):
    """Gyro-Betrag aller Sensoren pro Lauf mit Stillstand / Schwüngen / Bremsschwung."""
    n = len(results)
    fig, axes = plt.subplots(n, 1, figsize=(11, 1.35 * n + 0.8), sharex=False)
    for ax, res in zip(axes, results):
        _shade_turns(ax, res, labels=True)
        for seg in ["shank", "thigh", "sternum"]:
            d = res["data"][seg]
            g = np.convolve(d["gyr_norm"], np.ones(15) / 15, mode="same")
            ax.plot(d["t"], g, color=SEG_COLOR[seg], lw=0.9, label=SEGMENT_LABEL[seg])
        ax.set_ylabel(res["trial"].name, rotation=0, ha="right", va="center")
        ax.set_ylim(0, 300)
        ax.set_xlim(res["t"][0], res["t"][-1])
        ax.tick_params(labelsize=7)
    axes[0].legend(ncol=3, loc="upper left", bbox_to_anchor=(0, 1.9), fontsize=8)
    axes[-1].set_xlabel("Zeit [s]")
    fig.suptitle("Datenqualität & Segmentierung – Gyro-Betrag [°/s] "
                 "(grau = Stillstand/Kalibrierung, blau = R-, hellgrau = L-Schwung, schraffiert = Bremsschwung)",
                 fontsize=9, x=0.01, ha="left")
    fig.tight_layout(rect=(0, 0, 1, 0.985))
    fig.savefig(path)
    plt.close(fig)


def fig_turns(results, path):
    """Gierrate des Skischuhs (Welt-Vertikale) mit erkannten Schwüngen."""
    n = len(results)
    fig, axes = plt.subplots(n, 1, figsize=(11, 1.35 * n + 0.6))
    for ax, res in zip(axes, results):
        _shade_turns(ax, res, labels=True)
        ax.axhline(0, color="#999999", lw=0.6)
        for seg in ["shank", "sternum"]:
            ax.plot(res["t"], res["data"][seg]["yaw_lp"], color=SEG_COLOR[seg], label=SEGMENT_LABEL[seg])
        a = res["idx_static"][0]
        ax.set_xlim(res["t"][a], res["brake"]["t1"] + 1.5)
        ax.set_ylabel(res["trial"].name, rotation=0, ha="right", va="center")
        ax.tick_params(labelsize=7)
    axes[0].legend(ncol=2, loc="upper left", bbox_to_anchor=(0, 1.9), fontsize=8)
    axes[-1].set_xlabel("Zeit [s]")
    fig.suptitle("Schwungerkennung – Gierrate um die Lotrechte [°/s], + = links  (1 Hz Tiefpass)",
                 fontsize=9, x=0.01, ha="left")
    fig.tight_layout(rect=(0, 0, 1, 0.985))
    fig.savefig(path)
    plt.close(fig)


def _normalize_turn(x, n=101):
    return np.interp(np.linspace(0, 1, n), np.linspace(0, 1, len(x)), x)


def turn_cycles(results):
    """Zeitnormierte Schwungverläufe (0–100 %), Vorzeichen: + = zur Kurveninnenseite."""
    out = {lv: {} for lv in LEVELS}
    for res in results:
        D, run = res["data"], res["run"]
        a0, b0 = run[0]["i0"], run[-1]["i1"]
        lat_sh = D["shank"]["incl_lat"].to_numpy()
        lat_sh = lat_sh - lat_sh[a0:b0].mean()
        side = D["sternum"]["side_tilt"].to_numpy()
        side = side - side[a0:b0].mean()
        sig = {
            "Kantwinkel Unterschenkel [°]": lat_sh,
            "Seitneigung Rumpf [°]": side,
            "Kniewinkel (Achsen OS/US) [°]": D["shank"]["knee_flex"].to_numpy() + res["knee_static"],
            "Gierrate Ski [°/s]": D["shank"]["yaw_lp"].to_numpy(),
            "Gierrate Rumpf [°/s]": D["sternum"]["yaw_lp"].to_numpy(),
        }
        for x in run:
            s = 1 if x["dir"] == "L" else -1
            for name, v in sig.items():
                seg = v[x["i0"]:x["i1"]]
                if "Knie" not in name:
                    seg = s * seg
                out[res["trial"].level].setdefault(name, []).append(_normalize_turn(seg))
    return out


def fig_turn_cycle(results, path):
    cyc = turn_cycles(results)
    names = ["Gierrate Ski [°/s]", "Gierrate Rumpf [°/s]", "Kantwinkel Unterschenkel [°]",
             "Seitneigung Rumpf [°]", "Kniewinkel (Achsen OS/US) [°]"]
    pct = np.linspace(0, 100, 101)
    fig, axes = plt.subplots(1, len(names), figsize=(16, 3.8), sharex=True)
    for ax, name in zip(axes, names):
        for lv in LEVELS:
            arr = np.array(cyc[lv][name])
            m, sd = arr.mean(0), arr.std(0)
            ax.fill_between(pct, m - sd, m + sd, color=LEVEL_COLOR[lv], alpha=0.15, lw=0)
            ax.plot(pct, m, color=LEVEL_COLOR[lv], lw=2, label=f"{lv} (n={len(arr)} Schwünge)")
        ax.set_title(name)
        ax.set_xlabel("Schwung [%]")
        ax.axhline(0, color="#999999", lw=0.6)
    axes[0].legend(loc="upper left", bbox_to_anchor=(0, -0.22), ncol=3)
    fig.suptitle("Mittlerer Schwungverlauf je Könnensstufe – 0 % / 100 % = Kantenwechsel "
                 "(Mittelwert ± SD; + = zur Kurveninnenseite)", x=0.01, ha="left")
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)


def fig_timeseries(results, path):
    """Ein repräsentativer Lauf je Stufe, Zeitachse ab Schwung 1."""
    pick = {}
    for res in results:
        pick.setdefault(res["trial"].level, res)
    rows = [("Gierrate [°/s] (+ = links)", "yaw_lp", ["shank", "thigh", "sternum"]),
            ("Querneigung Ski-System [°]", "incl_lat", ["shank", "thigh"]),
            ("Seitneigung Rumpf [°]", "side_tilt", ["sternum"]),
            ("Kniebeugung rel. Stand [°]", "knee_flex", ["shank"]),
            ("Horiz. Beschl. Rumpf [g]", "acch_lp", ["sternum"])]
    fig, axes = plt.subplots(len(rows), 3, figsize=(14, 10), sharex="col", sharey="row")
    for j, lv in enumerate(LEVELS):
        res = pick[lv]
        t0 = res["run"][0]["t0"]
        sl = slice(res["run"][0]["i0"] - int(FS), res["brake"]["i1"])
        for i, (lab, col, segs) in enumerate(rows):
            ax = axes[i, j]
            for k, x in enumerate(res["run"], 1):
                ax.axvspan(x["t0"] - t0, x["t1"] - t0, color=TURN_SHADE[x["dir"]], lw=0, zorder=0)
            br = res["brake"]
            ax.axvspan(br["t0"] - t0, br["t1"] - t0, facecolor="none", edgecolor="#999999", hatch="///", lw=0)
            for seg in segs:
                y = res["data"][seg][col].to_numpy()[sl]
                if col == "acch_lp":
                    y = y / 9.81
                label = "Knie" if col == "knee_flex" else SEGMENT_LABEL[seg]
                ax.plot(res["t"][sl] - t0, y, color=SEG_COLOR[seg], label=label)
            if j == 0:
                ax.set_ylabel(lab)
            if i == 0:
                ax.set_title(f"{res['trial'].name}  ({res['trial'].stamp})")
                for k, x in enumerate(res["run"], 1):
                    ax.text((x["t0"] + x["t1"]) / 2 - t0, 1.0, f"{k}{x['dir']}", transform=ax.get_xaxis_transform(),
                            ha="center", va="bottom", fontsize=7, color=TEXT2)
            if i in (0, 1) and j == 2:
                ax.legend(loc="upper right", fontsize=7)
    for ax in axes[-1]:
        ax.set_xlabel("Zeit ab Schwung 1 [s]")
    fig.suptitle("Zeitverläufe – je ein Lauf pro Stufe (blau hinterlegt = Rechtsschwung)", x=0.01, ha="left")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


METRICS = [
    # key, Titel, Ebene ('turn'|'trial'), Smartphone an der Brust ableitbar?
    ("run_time_s", "Laufzeit Schwung 1–6 [s]", "trial", True),
    ("duration_s", "Schwungdauer [s]", "turn", True),
    ("turn_dur_cv_pct", "Rhythmus-Variabilität CV [%]", "trial", True),
    ("heading_shank_deg", "Richtungsänderung Ski/Schwung [°]", "turn", False),
    ("sternum_rot_ratio", "Rotation Rumpf / Ski [–]", "turn", False),
    ("sternum_yaw_lag_ms", "Phase Rumpf vs. Ski [ms] (+ = Rumpf später)", "trial", False),
    ("incl_shank_deg", "Kantwinkel Unterschenkel [°]", "turn", False),
    ("torso_side_tilt_deg", "Seitneigung Rumpf [°]", "turn", True),
    ("angulation_deg", "Angulation Unterschenkel − Rumpf [°]", "turn", False),
    ("knee_range_deg", "Knie Beuge-Streck-Umfang [°]", "turn", False),
    ("sternum_lat_acc_g", "Horiz. Beschleunigung Rumpf [g]", "turn", True),
    ("sym_duration_pct", "Asymmetrie Schwungdauer L−R [%]", "trial", True),
]


def fig_metrics(turns_df, trials_df, path):
    n = len(METRICS)
    cols = 4
    rows = int(np.ceil(n / cols))
    fig, axes = plt.subplots(rows, cols, figsize=(14, 3.0 * rows))
    rng = np.random.default_rng(0)
    for ax, (key, title, level_kind, phone) in zip(axes.flat, METRICS):
        df = turns_df if level_kind == "turn" else trials_df
        for i, lv in enumerate(LEVELS):
            sub = df[df["level"] == lv]
            vals = sub[key].to_numpy()
            x = i + rng.uniform(-0.16, 0.16, len(vals))
            ax.scatter(x, vals, s=18 if level_kind == "turn" else 34, color=LEVEL_COLOR[lv], alpha=0.55,
                       edgecolor="white", linewidth=0.6, zorder=3)
            m = np.nanmean(vals)
            ax.plot([i - 0.3, i + 0.3], [m, m], color=TEXT, lw=2, zorder=4)
            if level_kind == "turn":  # Lauf-Mittelwerte als Rauten
                tm = sub.groupby("trial")[key].mean().to_numpy()
                ax.scatter(np.full(len(tm), i + 0.36), tm, marker="D", s=22, color=LEVEL_COLOR[lv],
                           edgecolor=TEXT, linewidth=0.5, zorder=4)
        ax.set_xticks(range(len(LEVELS)), LEVELS)
        ax.set_title(("[Handy] " if phone else "") + title, fontsize=9, loc="left")
        ax.grid(axis="x", visible=False)
    for ax in list(axes.flat)[n:]:
        ax.axis("off")
    fig.suptitle("Kennwerte je Könnensstufe – Punkte = einzelne Schwünge bzw. Läufe, Raute = Laufmittel, "
                 "Strich = Mittelwert.  [Handy] = allein mit Brust-Sensor (≈ Smartphone) bestimmbar",
                 x=0.01, ha="left", fontsize=9)
    fig.tight_layout(rect=(0, 0, 1, 0.97))
    fig.savefig(path)
    plt.close(fig)
