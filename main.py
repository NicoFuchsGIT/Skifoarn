"""Skiprojekt – Thema 3 „Der/die ideale Skifahrer*in“: IMU-Auswertung.

Ablauf:
  1. Datenprüfung & Bereinigung (Bitfehler, Init-Zeile, Sensortest 160644 ausgeschlossen)
  2. Orientierung aus der DOT-Sensorfusion (Euler -> Quaternion), Check am Schwerkraftvektor
  3. Synchronisation über die internen Sensoruhren (Startversatz je Lauf), Kontrolle über Schnee-Vibrationen
  4. Stillstand vor Schwung 1 -> Skirichtung (Segmentwinkel kommen direkt aus der Sensorfusion)
  5. Schwungerkennung: 6 Schwünge (1. = rechts), Bremsschwung verworfen
  6. Kennwerte pro Schwung / Lauf / Stufe + Abbildungen

Aufruf:  python main.py      -> Ergebnisse in ./results
"""
import pandas as pd

from skianalyse.config import EXCLUDED, LEVELS, RESULTS_DIR, TRIALS
from skianalyse.metrics import trial_metrics, turn_metrics
from skianalyse.pipeline import clock_offsets, process_trial
from skianalyse import plots, poster_figures

KEY_TURN = ["duration_s", "heading_shank_deg", "peak_yaw_shank", "sternum_rot_ratio", "incl_shank_deg",
            "incl_thigh_deg", "torso_side_tilt_deg", "angulation_deg", "knee_range_deg",
            "knee_mean_deg", "sternum_lat_acc_g", "incl_required_deg", "edge_ratio", "vert_damping"]
KEY_TRIAL = ["run_time_s", "speed_ms", "turn_dur_mean_s", "turn_dur_cv_pct", "cv_pair_pct", "sym_duration_pct",
             "sym_incl_shank_pct", "sternum_yaw_lag_ms", "sternum_only_turns",
             "sternum_only_hits", "sternum_only_edgechange_err_s"]


def main():
    RESULTS_DIR.mkdir(exist_ok=True)
    fig_dir = RESULTS_DIR / "figures"
    fig_dir.mkdir(exist_ok=True)

    clocks = clock_offsets(TRIALS)
    print("Uhrenversatz zum Skischuh-Sensor [s]:", {k: round(v / 1e6, 4) for k, v in clocks.items()})
    results, turn_rows, trial_rows, qc_rows, sync_rows = [], [], [], [], []
    for tr in TRIALS:
        res = process_trial(tr, clocks)
        sync_rows.append({"trial": tr.name, "stamp": tr.stamp, **res["sync"]})
        results.append(res)
        rows = turn_metrics(res)
        turn_rows += rows
        trial_rows.append({**trial_metrics(res, rows), **res["sync"]})
        qc_rows += res["qc"]
        print(f"{tr.name:12s} {tr.stamp}  {res['note']}")
    for stamp, why in EXCLUDED.items():
        print(f"ausgeschlossen {stamp}: {why}")

    turns = pd.DataFrame(turn_rows)
    trials = pd.DataFrame(trial_rows)
    qc = pd.DataFrame(qc_rows)

    # Zusammenfassung je Stufe: Mittelwert ± SD über Schwünge bzw. Läufe
    s1 = turns.groupby("level")[KEY_TURN].agg(["mean", "std"])
    s2 = trials.groupby("level")[KEY_TRIAL].agg(["mean", "std"])
    summary = pd.concat([s1, s2], axis=1).reindex(LEVELS).T.round(3)
    by_dir = turns.groupby(["level", "dir"])[KEY_TURN].mean().round(2)

    qc.round(3).to_csv(RESULTS_DIR / "qc_sensoren.csv", index=False)
    pd.DataFrame(sync_rows).round(1).to_csv(RESULTS_DIR / "synchronisation.csv", index=False)
    turns.round(3).to_csv(RESULTS_DIR / "kennwerte_schwung.csv", index=False)
    trials.round(3).to_csv(RESULTS_DIR / "kennwerte_lauf.csv", index=False)
    summary.to_csv(RESULTS_DIR / "zusammenfassung_stufen.csv")
    by_dir.to_csv(RESULTS_DIR / "zusammenfassung_richtung.csv")

    plots.fig_quality(results, fig_dir / "01_datenqualitaet.png")
    plots.fig_turns(results, fig_dir / "02_schwungerkennung.png")
    plots.fig_timeseries(results, fig_dir / "03_zeitverlauf_vergleich.png")
    plots.fig_turn_cycle(results, fig_dir / "04_mittlerer_schwung.png")
    plots.fig_metrics(turns, trials, fig_dir / "05_kennwerte.png")
    poster_figures.fig_setup(fig_dir / "poster_abb1_setup.png")
    poster_figures.fig_cycle(results, fig_dir / "poster_abb2_schwungverlauf.png")

    pd.set_option("display.width", 200)
    print("\nZusammenfassung je Stufe:\n", summary.to_string())
    print(f"\nErgebnisse in {RESULTS_DIR}")


if __name__ == "__main__":
    main()
