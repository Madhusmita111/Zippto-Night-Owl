"""Generate bonus executive charts (Novelty Decay + 4-Week Forecast) for CFO PDF."""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import FIGURES_DIR, OUTPUTS_DIR, ensure_dirs  # noqa: E402

DD = OUTPUTS_DIR / "deep_dives"
INK = "#0F172A"
SLATE = "#475569"
GRID = "#E2E8F0"
SKY = "#0284C7"
EMERALD = "#059669"
CORAL = "#E11D48"

plt.rcParams.update({
    "figure.facecolor": "#FFFFFF", "axes.facecolor": "#FFFFFF",
    "axes.edgecolor": GRID, "axes.grid": True, "grid.color": GRID,
    "axes.axisbelow": True, "font.family": "DejaVu Sans",
    "axes.titlesize": 12.5, "axes.titleweight": "bold", "axes.titlecolor": INK,
    "axes.labelsize": 10, "axes.labelcolor": SLATE,
})


def main() -> None:
    ensure_dirs()

    # Chart 7: Experiment Weekly Novelty Decay (Wk 9 -> Wk 16)
    nv = pd.read_csv(DD / "m4_experiment_weekly_novelty.csv")
    fig, ax = plt.subplots(figsize=(10.8, 4.2))
    ax.fill_between(nv["week_num"], nv["ci95_low_lift_pct"], nv["ci95_high_lift_pct"],
                    color=SKY, alpha=0.14, label="95% CI")
    ax.plot(nv["week_num"], nv["lift_pct"], color=SKY, marker="o", linewidth=2.5, markersize=7, label="Weekly Lift %")
    ax.axhline(0, color=CORAL, linestyle="--", linewidth=1.3, label="Zero lift")
    for r in nv.itertuples():
        ax.text(r.week_num, r.lift_pct + 2.8, f"{r.lift_pct:+.1f}%", ha="center", fontsize=8.8, fontweight="bold", color=INK)
    ax.set_xticks(nv["week_num"])
    ax.set_xticklabels(nv["week_label"])
    ax.set_ylim(-12, 52)
    ax.set_ylabel("Night Orders/User Lift (%) — Free Deliv. vs Control")
    ax.set_title("Free-Delivery Lift Was Pure Novelty: +36.6% in Wk 9 → −0.03% in Wk 16 (p = 0.0022)")
    ax.legend(loc="upper right", frameon=False, fontsize=9)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    fig.savefig(FIGURES_DIR / "07_novelty_decay_curve.png", dpi=200, bbox_inches="tight", facecolor="#FFFFFF")
    plt.close(fig)

    # Chart 8: 4-Week Night Demand Forecast (Wk 17-20)
    fc_d = pd.read_csv(DD / "bonus_forecast_daily.csv")
    act = fc_d[fc_d["kind"] == "Actual"]
    fc = fc_d[fc_d["kind"] == "Forecast"]
    fig, ax = plt.subplots(figsize=(11.2, 4.2))
    x_act = pd.to_datetime(act["date"])
    x_fc = pd.to_datetime(fc["date"])
    ax.plot(x_act, act["orders"], color=SKY, linewidth=1.8, label="Actual (Wk 9–16)")
    ax.plot(x_fc, fc["orders"], color=EMERALD, linewidth=2.1, linestyle="--", label="Forecast (Wk 17–20)")
    ax.fill_between(x_fc, fc["ci95_low"], fc["ci95_high"], color=EMERALD, alpha=0.14, label="95% Prediction Interval")
    ax.fill_between(x_fc, fc["ci80_low"], fc["ci80_high"], color=EMERALD, alpha=0.22, label="80% Prediction Interval")
    ax.axvline(x_act.iloc[-1], color=SLATE, linestyle=":", linewidth=1.2)
    ax.set_ylabel("Daily Night Orders")
    ax.set_title("4-Week Night Demand Forecast (OLS + Day-of-Week Seasonality · Backtest MAPE = 4.61%)")
    ax.legend(loc="upper right", frameon=False, fontsize=8.8)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    fig.savefig(FIGURES_DIR / "08_forecast_4wk.png", dpi=200, bbox_inches="tight", facecolor="#FFFFFF")
    plt.close(fig)

    print("[OK] Generated 07_novelty_decay_curve.png and 08_forecast_4wk.png")


if __name__ == "__main__":
    main()
