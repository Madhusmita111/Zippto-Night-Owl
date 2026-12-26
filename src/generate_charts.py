"""Generate 6 publication-grade figures for the CFO Memo, README, and report."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import FIGURES_DIR, OUTPUTS_DIR, PARQUET_DIR, ensure_dirs  # noqa: E402

# Crisp executive color palette (light background, high contrast)
NAVY = "#0F172A"
SLATE = "#475569"
MUTED = "#94A3B8"
GRID = "#E2E8F0"
BLUE = "#2563EB"
TEAL = "#0D9488"
RED = "#DC2626"
AMBER = "#D97706"
BG = "#FFFFFF"

plt.rcParams.update({
    "figure.facecolor": BG,
    "axes.facecolor": BG,
    "axes.edgecolor": GRID,
    "axes.grid": True,
    "grid.color": GRID,
    "grid.linewidth": 0.7,
    "axes.axisbelow": True,
    "font.family": "DejaVu Sans",
    "axes.titlesize": 13,
    "axes.titleweight": "bold",
    "axes.titlecolor": NAVY,
    "axes.labelsize": 10.5,
    "axes.labelcolor": SLATE,
    "xtick.color": SLATE,
    "ytick.color": SLATE,
    "legend.frameon": False,
})


def save(fig: plt.Figure, name: str) -> None:
    fig.savefig(FIGURES_DIR / name, dpi=200, bbox_inches="tight", facecolor=BG)
    plt.close(fig)


def chart_1_waterfall(metrics: dict) -> None:
    """Unit Economics Waterfall: Night vs Day per-order contribution margin."""
    q6 = {r["period"]: r for r in metrics["q06_contribution_margin"]}
    night = q6["Night (00-04 IST)"]
    day = q6["Day (04-24 IST)"]

    fig, axes = plt.subplots(1, 2, figsize=(12.2, 4.8), sharey=True)
    for ax, d, title in [
        (axes[0], night, "Night Orders (00–04 IST)  •  n = 29,343"),
        (axes[1], day, "Day Orders (04–24 IST)  •  n = 144,383"),
    ]:
        labels = ["Net Rev\n(after disc.)", "Rider\nCost", "Packaging", "Night Store\nFixed*", "Contribution\nMargin"]
        vals = [
            d["net_rev_per_order_inr"],
            -d["rider_cost_per_order_inr"],
            -d["packaging_per_order_inr"],
            -d["night_store_cost_per_order_inr"],
            d["contribution_margin_per_order_inr"],
        ]
        bottoms = [
            0,
            d["net_rev_per_order_inr"] - d["rider_cost_per_order_inr"],
            d["net_rev_per_order_inr"] - d["rider_cost_per_order_inr"] - d["packaging_per_order_inr"],
            d["contribution_margin_per_order_inr"],
            min(d["contribution_margin_per_order_inr"], 0),
        ]
        heights = [abs(v) for v in vals]
        colors = [BLUE, AMBER, MUTED, RED, TEAL if d["contribution_margin_per_order_inr"] >= 0 else RED]
        bars = ax.bar(labels, heights, bottom=bottoms, color=colors, width=0.62, edgecolor="white", linewidth=0.8)
        ax.axhline(0, color=NAVY, linewidth=1.0)
        for idx, (b, v, bot) in enumerate(zip(bars, vals, bottoms)):
            if v == 0:
                y_pos, va, txt = 4, "bottom", "INR 0.0"
            elif idx == 0:
                y_pos, va, txt = bot + b.get_height() + 4, "bottom", f"INR {v:,.1f}"
            elif v > 0:
                y_pos, va, txt = bot + b.get_height() + 4, "bottom", f"+INR {v:,.1f}"
            else:
                y_pos, va, txt = bot - 4, "top", f"−INR {abs(v):,.1f}"
            ax.text(b.get_x() + b.get_width() / 2, y_pos, txt, ha="center", va=va,
                    fontsize=9.5, fontweight="bold", color=NAVY if v >= 0 else RED)
        ax.set_title(title, pad=12)
        ax.set_ylim(-50, 168)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

    axes[0].set_ylabel("INR per Delivered Order")
    fig.suptitle("Night Orders Make +INR 48.7 Variable CM — Fixed Store Cost Turns Them to −INR 21.5/Order",
                 fontsize=14, fontweight="bold", color=NAVY, y=1.03)
    fig.text(0.01, -0.04, "*Includes all 896 night store-nights (16 night-enabled stores × 56 nights × INR 2,300 = INR 20.61L).",
             fontsize=8.5, color=SLATE)
    save(fig, "01_unit_economics_waterfall.png")


def chart_2_city_density(metrics: dict) -> None:
    """City store-night order density vs breakeven thresholds."""
    df = pd.DataFrame(metrics["q07_city_night_cm"]).sort_values("cm_per_night_order_inr")
    be_curr = metrics["breakeven"]["breakeven_orders_per_store_night_current_mix"]
    be_ctrl = metrics["breakeven"]["breakeven_orders_per_store_night_control_fee"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.2, 4.7))

    # Left: CM per night order
    colors = [RED if v < -20 else AMBER for v in df["cm_per_night_order_inr"]]
    bars = ax1.barh(df["city"], df["cm_per_night_order_inr"], color=colors, height=0.58)
    ax1.axvline(0, color=NAVY, linewidth=1.0)
    for b, row in zip(bars, df.itertuples()):
        lbl = f"−INR {abs(row.cm_per_night_order_inr):.2f}/ord  (−INR {abs(row.total_night_cm_inr)/1e5:.2f}L)"
        if row.cm_per_night_order_inr < -30:
            ax1.text(b.get_width() + 1.5, b.get_y() + b.get_height() / 2,
                     lbl, va="center", ha="left", fontsize=8.6, fontweight="bold", color="white")
        else:
            ax1.text(b.get_width() - 1.5, b.get_y() + b.get_height() / 2,
                     lbl, va="center", ha="right", fontsize=8.6, fontweight="bold", color=NAVY)
    ax1.set_xlim(-60, 4)
    ax1.set_xlabel("Contribution Margin per Night Order (INR)")
    ax1.set_title("Night CM/Order by City", pad=10)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    # Right: Orders per store-night vs breakeven lines
    bars2 = ax2.barh(df["city"], df["orders_per_store_night"], color=[RED if v < 30 else BLUE for v in df["orders_per_store_night"]], height=0.58)
    ax2.axvline(be_ctrl, color=TEAL, linestyle="--", linewidth=1.8, label=f"Breakeven w/ INR 25 fee ({be_ctrl:.1f}/night)")
    ax2.axvline(be_curr, color=NAVY, linestyle=":", linewidth=1.8, label=f"Breakeven current mix ({be_curr:.1f}/night)")
    for b, v in zip(bars2, df["orders_per_store_night"]):
        ax2.text(v + 0.8, b.get_y() + b.get_height() / 2, f"{v:.1f}", va="center", fontsize=9.5, fontweight="bold", color=NAVY)
    ax2.set_xlim(0, 56)
    ax2.set_xlabel("Avg Orders per Store-Night")
    ax2.set_title("Order Density vs. Breakeven Threshold", pad=10)
    ax2.legend(loc="upper center", bbox_to_anchor=(0.5, -0.18), ncol=2, fontsize=8.4)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)

    fig.suptitle("Hyderabad & Gurugram Lose ~INR 51–52/Order Purely From Low Store-Night Density",
                 fontsize=14, fontweight="bold", color=NAVY, y=1.03)
    save(fig, "02_city_night_pnl_breakeven.png")


def chart_3_hourly_curve() -> None:
    """Hourly order volume, rider cost step-up, and CM curve (00-23 IST)."""
    d01 = pd.read_csv(OUTPUTS_DIR / "deep_dives" / "d01.csv")
    full_hours = pd.DataFrame({"order_hour_ist": range(24)})
    h = full_hours.merge(d01, on="order_hour_ist", how="left")

    fig, ax1 = plt.subplots(figsize=(12.2, 4.8))
    bar_colors = [RED if (hr < 4) else (MUTED if pd.isna(o) else "#BFDBFE")
                  for hr, o in zip(h["order_hour_ist"], h["orders"])]
    ax1.bar(h["order_hour_ist"], h["orders"].fillna(0), color=bar_colors, width=0.72, label="Orders (bars)")
    ax1.set_xlabel("Hour of Day (IST)")
    ax1.set_ylabel("Delivered Orders (8 weeks post-launch)", color=SLATE)
    ax1.set_xticks(range(24))
    ax1.set_xticklabels([f"{i:02d}" for i in range(24)])
    ax1.yaxis.set_major_formatter(mtick.StrMethodFormatter("{x:,.0f}"))

    ax2 = ax1.twinx()
    valid = h.dropna(subset=["cm_after_store_inr"])
    ax2.plot(valid["order_hour_ist"], valid["cm_after_store_inr"], color=NAVY, marker="o", linewidth=2.2,
             markersize=5, label="CM/Order after store cost (INR)")
    ax2.plot(valid["order_hour_ist"], valid["cm_before_store_inr"], color=TEAL, linestyle="--", linewidth=1.6,
             label="CM/Order before store cost (INR)")
    ax2.axhline(0, color=RED, linestyle="-", linewidth=0.9, alpha=0.7)
    ax2.set_ylabel("Contribution Margin per Order (INR)", color=NAVY)
    ax2.set_ylim(-40, 122)

    ax1.axvspan(-0.5, 3.5, color=RED, alpha=0.06)
    ax1.text(1.5, 13400, "Night Owl\n00–04 IST\n(INR 58 rider)", ha="center", va="top",
             fontsize=8.5, fontweight="bold", color=RED)
    ax1.text(4.5, 3000, "Closed\n04–06", ha="center", va="bottom", fontsize=8, color=MUTED)

    lines1, labels1 = ax1.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(lines1 + lines2, labels1 + labels2, loc="upper center", bbox_to_anchor=(0.5, -0.15), ncol=3, fontsize=8.8)
    ax1.spines["top"].set_visible(False)
    ax2.spines["top"].set_visible(False)
    ax1.set_title("Hourly Profitability Curve: Steep Midnight Drop-Off Against Flat INR 58 Rider & Store Costs",
                  fontsize=13.5, fontweight="bold", color=NAVY, pad=14)
    save(fig, "03_hourly_profitability_curve.png")


def chart_4_experiment(metrics: dict) -> None:
    """A/B Experiment: Orders/user lift vs Variable CM/user destruction."""
    es = metrics["experiment_stats"]
    fig, axes = plt.subplots(1, 3, figsize=(12.6, 4.4))

    groups = ["Control\n(INR 25 Fee)", "Free Delivery\n(INR 0 Fee)"]
    c_colors = [NAVY, BLUE]

    # Panel 1: Orders / user
    vals1 = [es["mean_orders_ctrl"], es["mean_orders_treat"]]
    b1 = axes[0].bar(groups, vals1, color=c_colors, width=0.55)
    for b, v in zip(b1, vals1):
        axes[0].text(b.get_x() + b.get_width()/2, v + 0.02, f"{v:.4f}", ha="center", fontsize=10, fontweight="bold", color=NAVY)
    axes[0].set_ylim(0, 0.94)
    axes[0].set_title(f"Night Orders / User\n+{es['lift_pct']:.2f}% Lift (p = 1.66e-10)", pad=10)
    axes[0].set_ylabel("Orders per Assigned User")

    # Panel 2: User Conversion (%)
    vals2 = [es["conv_pct_ctrl"], es["conv_pct_treat"]]
    b2 = axes[1].bar(groups, vals2, color=c_colors, width=0.55)
    for b, v in zip(b2, vals2):
        axes[1].text(b.get_x() + b.get_width()/2, v + 0.6, f"{v:.2f}%", ha="center", fontsize=10, fontweight="bold", color=NAVY)
    axes[1].set_ylim(0, 27)
    axes[1].set_title(f"Night Trial Conversion\n+0.35 pp (n.s., p = {es['conv_p_value']:.3f})", pad=10)
    axes[1].set_ylabel("% Users w/ ≥1 Night Order")

    # Panel 3: Variable CM / assigned user
    vals3 = [es["cm_before_store_per_user_ctrl"], es["cm_before_store_per_user_treat"]]
    b3 = axes[2].bar(groups, vals3, color=[TEAL, RED], width=0.55)
    for b, v in zip(b3, vals3):
        axes[2].text(b.get_x() + b.get_width()/2, v + 1.2, f"INR {v:.2f}", ha="center", fontsize=10, fontweight="bold", color=NAVY)
    axes[2].set_ylim(0, 50)
    axes[2].set_title("Variable CM / User (before store)\n−INR 12.48/user (p = 5.5e-48)", pad=10)
    axes[2].set_ylabel("INR per Assigned User")

    for ax in axes:
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

    fig.suptitle(f"Free Delivery Drove +{es['lift_pct']:.2f}% More Orders — at −INR 129.20 Margin Cost per Incremental Order",
                 fontsize=13.5, fontweight="bold", color=NAVY, y=1.04)
    fig.text(0.01, -0.05, f"Randomized n = {es['n_free_delivery']:,} Free Delivery vs {es['n_control']:,} Control  |  SRM p = {es['srm_p_value']:.3f}  |  City balance p = {es['city_balance_p_value']:.3f}  |  Day cannibalization p = {es['day_orders_diff_p_value']:.3f}",
             fontsize=8.5, color=SLATE)
    save(fig, "04_ab_experiment_verdict.png")


def chart_5_store_heatmap() -> None:
    """Weekly avg orders/night heatmap across all 16 night-enabled stores."""
    sp = pd.read_parquet(PARQUET_DIR / "night_store_spine.parquet")
    piv = (
        sp.groupby(["city", "store_id", "week_num"])["night_orders"]
        .mean()
        .unstack("week_num")
        .sort_index(ascending=[True, True])
    )
    fig, ax = plt.subplots(figsize=(11.2, 6.0))
    im = ax.imshow(piv.values, aspect="auto", cmap="RdYlGn", vmin=16, vmax=52)
    ax.set_xticks(range(len(piv.columns)))
    ax.set_xticklabels([f"Wk {w}" for w in piv.columns])
    ax.set_yticks(range(len(piv.index)))
    ax.set_yticklabels([f"{city[:3].upper()} • {sid}" for city, sid in piv.index])
    for i in range(piv.shape[0]):
        for j in range(piv.shape[1]):
            val = piv.values[i, j]
            ax.text(j, i, f"{val:.1f}", ha="center", va="center", fontsize=8.5,
                    color=NAVY if 24 <= val <= 45 else ("white" if val < 24 else NAVY), fontweight="bold")
    cbar = fig.colorbar(im, ax=ax, shrink=0.88)
    cbar.set_label("Avg Orders / Store-Night (Control Breakeven ≈ 37.1)")
    ax.set_title("Store-Night Utilization Heatmap (16 Night-Enabled Stores, Weeks 9–16)",
                 fontsize=13.5, fontweight="bold", color=NAVY, pad=12)
    ax.grid(False)
    save(fig, "05_store_utilization_heatmap.png")


def chart_6_habit_and_trend() -> None:
    """Weekly trend (left) + Night customer order frequency distribution (right)."""
    d02 = pd.read_csv(OUTPUTS_DIR / "deep_dives" / "d02.csv")
    fact = pd.read_parquet(PARQUET_DIR / "fact_orders_economics.parquet")
    night_post = fact[(fact["since_launch"]) & (fact["is_night"])]
    freq = night_post.groupby("customer_id").size()
    buckets = pd.Series({
        "1 order": (freq == 1).sum(),
        "2 orders": (freq == 2).sum(),
        "3–4 orders": ((freq >= 3) & (freq <= 4)).sum(),
        "5+ orders": (freq >= 5).sum(),
    })

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.2, 4.5))
    ax1.plot(d02["week_num"], d02["night_cm_per_order_inr"], marker="o", color=RED, linewidth=2.3, label="CM/Order (INR)")
    ax1.set_xticks(d02["week_num"])
    ax1.set_xticklabels([f"Wk {w}" for w in d02["week_num"]])
    ax1.set_ylim(-30, -10)
    ax1.set_ylabel("Night CM per Order (INR)", color=RED)
    for w, cm in zip(d02["week_num"], d02["night_cm_per_order_inr"]):
        ax1.text(w, cm + 0.8, f"−INR {abs(cm):.1f}", ha="center", fontsize=8.3, fontweight="bold", color=RED)
    ax1.set_title("Weekly Night CM/Order (Post-Launch)", pad=10)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    bars = ax2.bar(buckets.index, buckets.values, color=[MUTED, BLUE, TEAL, NAVY], width=0.58)
    total_cust = len(freq)
    for b, v in zip(bars, buckets.values):
        ax2.text(b.get_x() + b.get_width()/2, v + 80, f"{v:,}\n({100*v/total_cust:.1f}%)",
                 ha="center", va="bottom", fontsize=9, fontweight="bold", color=NAVY)
    ax2.set_ylim(0, max(buckets.values) * 1.24)
    ax2.set_ylabel("Unique Night Customers")
    ax2.set_title(f"Night Customer Repeat Distribution\n(85.7% Repeat Rate; Avg {freq.mean():.2f} Orders)", pad=10)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)

    fig.suptitle("Habit Is Real — Yet Losses Widened Slightly as Launch Spike Cooled (Wk 9 → Wk 16)",
                 fontsize=13.5, fontweight="bold", color=NAVY, y=1.03)
    save(fig, "06_weekly_trend_and_repeat.png")


def main() -> None:
    ensure_dirs()
    metrics = json.loads((OUTPUTS_DIR / "metrics_summary.json").read_text(encoding="utf-8"))
    chart_1_waterfall(metrics)
    chart_2_city_density(metrics)
    chart_3_hourly_curve()
    chart_4_experiment(metrics)
    chart_5_store_heatmap()
    chart_6_habit_and_trend()
    files = sorted(p.name for p in FIGURES_DIR.glob("*.png"))
    print(f"[OK] Generated {len(files)} figures in {FIGURES_DIR}: {files}")


if __name__ == "__main__":
    main()
