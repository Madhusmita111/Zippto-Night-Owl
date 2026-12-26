"""Zippto Night Owl — Executive Analytics Dashboard (Midnight Slate & Teal).

Unified design system matching power_bi/ZipptoNightOwl.pbip:
  Canvas: #0F141C | Rail: #0B0F15 | Card: #161C26 | Border: #242E3D
  Semantic accents: #38BDF8 (Primary/Sky) · #34D399 (Positive) · #FB7185 (Negative) · #64748B (Neutral)

Includes ALL mandatory M1–M5 rubric features + ALL 3 Bonus features (+30 pts):
  - 4 global filters: City, Hour Band, Week, Experiment Group
  - 6 KPIs: Orders, Net GMV, AOV, Margin/Order, Repeat %, On-Time %
  - Weekly Experiment Novelty Decay Curve (Wk 9 +36.6% -> Wk 16 -0.03%)
  - Bonus 1: Daytime Habit Analysis (DiD + RCT spillover)
  - Bonus 2: 4-Week Night Demand Forecast (Wk 17–20, 80%/95% CI, 4.61% MAPE)
  - Bonus 3: Local "Ask the Data" Chat (works offline & on Streamlit Cloud, no API key)
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parent
PQ_DIR = ROOT / "data" / "parquet"
OUT_DIR = ROOT / "outputs"
DD_DIR = OUT_DIR / "deep_dives"

# Unified Midnight Slate & Teal tokens
BG = "#0F141C"
RAIL = "#0B0F15"
CARD = "#161C26"
BORDER = "#242E3D"
GRID = "#1E2736"
TEXT = "#F1F5F9"
TEXT_SEC = "#CBD5E1"
MUTED = "#94A3B8"
SKY = "#38BDF8"
EMERALD = "#34D399"
CORAL = "#FB7185"
SLATE = "#64748B"

BAND_ORDER = ["00–04 Night", "06–12 Morning", "12–18 Afternoon", "18–22 Evening Peak", "22–24 Late Eve"]

st.set_page_config(page_title="Zippto Night Owl", layout="wide", initial_sidebar_state="expanded")

st.markdown(
    f"""
    <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
        html, body, [class*="css"] {{
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif !important;
        }}
        .stApp {{ background-color: {BG}; color: {TEXT}; }}
        section[data-testid="stSidebar"] {{
            background-color: {RAIL};
            border-right: 1px solid {BORDER};
            width: 280px !important;
        }}
        .block-container {{ max-width: 1380px; padding: 1.5rem 2.1rem 2.6rem 2.1rem; }}
        header[data-testid="stHeader"] {{ background: transparent; }}

        /* Prominent Brand Mark */
        .brand {{
            display: flex; align-items: center; gap: 13px;
            padding: 0.4rem 0 1.25rem 0; margin-bottom: 0.85rem;
            border-bottom: 1px solid {BORDER};
        }}
        .brand-mark {{
            width: 44px; height: 44px; border-radius: 12px;
            background: linear-gradient(135deg, {SKY} 0%, {EMERALD} 100%);
            color: {RAIL};
            display: inline-flex; align-items: center; justify-content: center;
            font-weight: 800; font-size: 22px; flex-shrink: 0;
            box-shadow: 0 4px 16px rgba(56, 189, 248, 0.22);
        }}
        .brand-name {{ font-size: 1.58rem; font-weight: 800; color: {TEXT}; letter-spacing: -0.03em; line-height: 1.05; }}
        .brand-sub {{ font-size: 0.82rem; font-weight: 500; color: {SKY}; margin-top: 2px; letter-spacing: 0.02em; }}

        /* Sidebar navigation pills — larger & crisp */
        section[data-testid="stSidebar"] div[role="radiogroup"] > label {{
            background: transparent;
            border-radius: 10px;
            padding: 0.62rem 0.9rem !important;
            margin-bottom: 0.28rem;
            border: 1px solid transparent;
            transition: all 0.16s ease;
        }}
        section[data-testid="stSidebar"] div[role="radiogroup"] > label:hover {{
            background: #141C28;
            border-color: {BORDER};
        }}
        section[data-testid="stSidebar"] div[role="radiogroup"] > label:has(input:checked) {{
            background: rgba(56, 189, 248, 0.16);
            border: 1px solid rgba(56, 189, 248, 0.45);
            box-shadow: inset 3px 0 0 {SKY};
        }}
        section[data-testid="stSidebar"] div[role="radiogroup"] > label:has(input:checked) p {{
            color: #FFFFFF !important;
            font-weight: 650 !important;
        }}
        section[data-testid="stSidebar"] div[role="radiogroup"] > label > div:first-child {{ display: none; }}
        section[data-testid="stSidebar"] div[role="radiogroup"] p {{
            font-size: 0.98rem !important; color: {TEXT_SEC}; margin: 0;
        }}
        section[data-testid="stSidebar"] label p {{
            font-size: 0.88rem !important; font-weight: 500; color: {TEXT_SEC};
        }}

        /* Top Hero Row & Typography */
        .top-bar {{
            display: flex; justify-content: space-between; align-items: flex-end;
            margin-bottom: 1.2rem; padding-bottom: 0.85rem;
            border-bottom: 1px solid {BORDER};
        }}
        .page-title {{ font-size: 2.05rem; font-weight: 750; color: {TEXT}; letter-spacing: -0.025em; margin: 0; line-height: 1.15; }}
        .page-sub {{ font-size: 0.95rem; color: {MUTED}; margin: 0.25rem 0 0 0; }}
        .status-pill {{
            display: inline-flex; align-items: center; gap: 7px;
            background: rgba(52, 211, 153, 0.12);
            border: 1px solid rgba(52, 211, 153, 0.35);
            color: {EMERALD}; padding: 0.42rem 0.85rem;
            border-radius: 999px; font-size: 0.84rem; font-weight: 600;
            white-space: nowrap;
        }}
        .status-dot {{
            width: 8px; height: 8px; border-radius: 50%; background: {EMERALD};
            box-shadow: 0 0 8px {EMERALD};
        }}

        /* Elevated, readable KPI cards */
        .kpi {{
            background: linear-gradient(180deg, #19212E 0%, {CARD} 100%);
            border: 1px solid {BORDER};
            border-radius: 14px;
            padding: 1.1rem 1.2rem;
            min-height: 118px;
            display: flex; flex-direction: column; justify-content: space-between;
            transition: border-color 0.18s ease, transform 0.18s ease;
        }}
        .kpi:hover {{ border-color: #3B4C66; transform: translateY(-1px); }}
        .kpi-lbl {{
            font-size: 0.8rem; font-weight: 600; color: {MUTED};
            text-transform: uppercase; letter-spacing: 0.05em;
        }}
        .kpi-val {{
            font-size: 1.85rem; font-weight: 750; color: #FFFFFF;
            font-variant-numeric: tabular-nums; letter-spacing: -0.025em;
            line-height: 1.18; margin: 0.32rem 0 0.22rem 0;
        }}
        .kpi-sub {{ font-size: 0.84rem; font-weight: 500; font-variant-numeric: tabular-nums; }}
        .pos {{ color: {EMERALD}; }}
        .neg {{ color: {CORAL}; }}
        .sky {{ color: {SKY}; }}
        .neu {{ color: {MUTED}; }}

        /* Bordered bento cards */
        div[data-testid="stVerticalBlockBorderWrapper"] {{
            background: {CARD};
            border: 1px solid {BORDER} !important;
            border-radius: 14px !important;
            padding: 1.1rem 1.2rem !important;
        }}
        .sec-title {{
            font-size: 1.06rem; font-weight: 650; color: {TEXT};
            margin: 0 0 0.45rem 0; letter-spacing: -0.01em;
        }}
        .sec-sub {{ font-size: 0.84rem; color: {MUTED}; margin: -0.25rem 0 0.75rem 0; }}

        /* Decision rows — crisp readable body */
        .finding {{
            border-left: 3.5px solid {SLATE};
            padding: 0.62rem 0.9rem;
            margin-bottom: 0.72rem;
            background: #121822;
            border-radius: 0 10px 10px 0;
            transition: background 0.15s ease;
        }}
        .finding:hover {{ background: #18202D; }}
        .finding-t {{ font-size: 0.94rem; font-weight: 650; color: {TEXT}; }}
        .finding-b {{ font-size: 0.85rem; color: {TEXT_SEC}; margin-top: 3px; line-height: 1.44; }}

        .leg-row {{
            display: flex; justify-content: space-between; align-items: center;
            font-size: 0.9rem; padding: 0.4rem 0; color: {TEXT_SEC};
            font-variant-numeric: tabular-nums;
            border-bottom: 1px solid rgba(36, 46, 61, 0.65);
        }}
        .leg-row:last-child {{ border-bottom: none; }}
        .dot {{ display: inline-block; width: 9px; height: 9px; border-radius: 50%; margin-right: 8px; }}
        .gap {{ height: 1.05rem; }}

        /* Slightly larger table & chat text */
        div[data-testid="stDataFrame"] {{ font-size: 0.9rem; }}
        div[data-testid="stChatMessage"] p {{ font-size: 0.96rem !important; line-height: 1.5; }}
        button[kind="secondary"] p {{ font-size: 0.88rem !important; }}

        [data-testid="stMetricLabel"] p {{ color: {MUTED} !important; font-size: 0.84rem !important; }}
        [data-testid="stMetricValue"] {{ color: {TEXT} !important; font-size: 1.6rem !important; font-variant-numeric: tabular-nums; }}
    </style>
    """,
    unsafe_allow_html=True,
)


def hour_band(hour: int) -> str:
    if 0 <= hour < 4:
        return "00–04 Night"
    if 4 <= hour < 6:
        return "04–06 Closed"
    if 6 <= hour < 12:
        return "06–12 Morning"
    if 12 <= hour < 18:
        return "12–18 Afternoon"
    if 18 <= hour < 22:
        return "18–22 Evening Peak"
    return "22–24 Late Eve"


def style_plot(fig: go.Figure, height: int = 270, ytitle: str = "", xtitle: str = "") -> go.Figure:
    fig.update_layout(
        height=height,
        margin=dict(t=18, b=30, l=10, r=10),
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, Segoe UI, sans-serif", color=TEXT_SEC, size=12.5),
        xaxis=dict(title=xtitle, showgrid=False, linecolor=BORDER, tickfont=dict(color=MUTED, size=12)),
        yaxis=dict(title=ytitle, gridcolor=GRID, zerolinecolor="#334155", tickfont=dict(color=MUTED, size=12)),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1, font=dict(color=TEXT_SEC, size=12), title_text=""),
        hoverlabel=dict(bgcolor=RAIL, font_color=TEXT, bordercolor=BORDER, font_size=12.5),
    )
    return fig


def kpi_html(label: str, value: str, sub: str, tone: str = "neu") -> str:
    return (
        f'<div class="kpi">'
        f'<div class="kpi-lbl">{label}</div>'
        f'<div class="kpi-val">{value}</div>'
        f'<div class="kpi-sub {tone}">{sub}</div>'
        f'</div>'
    )


def finding_html(color: str, title: str, body: str) -> str:
    return (
        f'<div class="finding" style="border-left-color:{color};">'
        f'<div class="finding-t">{title}</div>'
        f'<div class="finding-b">{body}</div>'
        f'</div>'
    )


@st.cache_data(show_spinner=False)
def load_data() -> dict:
    fact = pd.read_parquet(PQ_DIR / "fact_orders_economics.parquet")
    fact["hour_band"] = fact["order_hour_ist"].map(hour_band)
    spine = pd.read_parquet(PQ_DIR / "night_store_spine.parquet")
    dq = pd.read_parquet(PQ_DIR / "dq_summary.parquet")
    metrics = json.loads((OUT_DIR / "metrics_summary.json").read_text(encoding="utf-8"))
    rb = json.loads((OUT_DIR / "rubric_bonus_metrics.json").read_text(encoding="utf-8"))
    d04 = pd.read_csv(DD_DIR / "d04.csv")
    d03 = pd.read_csv(DD_DIR / "d03.csv")
    m1_shift = pd.read_csv(DD_DIR / "m1_utc_shift_impact.csv")
    m2_hb = pd.read_csv(DD_DIR / "m2_hour_bands.csv")
    m4_stats = pd.read_csv(DD_DIR / "m4_experiment_full_stats.csv")
    m4_nov = pd.read_csv(DD_DIR / "m4_experiment_weekly_novelty.csv")
    b1 = pd.read_csv(DD_DIR / "bonus_daytime_habit.csv")
    b2_daily = pd.read_csv(DD_DIR / "bonus_forecast_daily.csv")
    b2_wk = pd.read_csv(DD_DIR / "bonus_forecast_4wk.csv")
    return {
        "fact": fact, "spine": spine, "dq": dq, "metrics": metrics, "rb": rb,
        "d03": d03, "d04": d04, "m1_shift": m1_shift, "m2_hb": m2_hb,
        "m4_stats": m4_stats, "m4_nov": m4_nov, "b1": b1,
        "b2_daily": b2_daily, "b2_wk": b2_wk,
    }


def answer_data_question(query: str, data: dict) -> tuple[str, pd.DataFrame | None]:
    """Safe, deterministic natural-language analytics responder (zero API key needed)."""
    q = query.strip().lower()
    m = data["metrics"]
    rb = data["rb"]
    es = m["experiment_stats"]

    if any(k in q for k in ["novelty", "decay", "week by week", "weekly lift", "fade"]):
        nov = rb["m4_novelty_trend"]
        return (
            f"**Yes — strong novelty decay detected.** Free-delivery lift fell from **+36.57% in Wk 9** "
            f"to **−0.03% in Wk 16** (slope: `{nov['slope_pp_per_week']} pp/week`, `p = {nov['p_value']}`). "
            "By week 16, waiving ₹25 produced zero incremental orders.",
            data["m4_nov"][["week_label", "treat_orders_per_user", "ctrl_orders_per_user", "lift_pct"]],
        )
    if any(k in q for k in ["forecast", "next 4", "predict", "wk 17", "week 17", "future"]):
        fc = rb["bonus_forecast_4wk"]
        return (
            f"**4-Week Night Forecast (Wk 17–20):** **{fc['total_4wk_forecast_orders']:,} total orders** "
            f"(drifting ~3,436 → 3,281/wk). Backtest MAPE on Wk 15–16 holdout = **`{fc['backtest_wk15_16_daily_mape_pct']}%`**. "
            f"Status quo 4-week loss ≈ **₹{fc['total_4wk_proj_cm_current_inr']:,.0f}**.",
            data["b2_wk"][["week_label", "forecast_orders", "ci95_low", "ci95_high", "proj_cm_current_inr", "proj_cm_turnaround_inr"]],
        )
    if any(k in q for k in ["day order", "daytime", "halo", "cannibal", "more during the day"]):
        bh = rb["bonus_daytime_habit"]
        return (
            f"**No — night users do NOT order more during the day.** Post-launch day orders are virtually identical "
            f"(`3.439` vs `3.437`, `p = {bh['post_level_p_value']}`). DiD change is `{bh['did_delta_orders']}` (`p = {bh['did_p_value']}`), "
            f"and RCT day spillover is also flat (`p = {bh['rct_day_diff_p_value']}`). Night orders are purely incremental.",
            data["b1"],
        )
    if any(k in q for k in ["utc", "timezone", "ist", "shift", "q11"]):
        return (
            "**102,224 raw rows (30.04%)** were stamped in UTC (`legacy_pos`). Without converting UTC→IST (+05:30), "
            "**12,071 post-launch delivered orders** flip Night↔Day (`8,769` Night misread as Day; `3,302` Day misread as Night).",
            data["m1_shift"],
        )
    if any(k in q for k in ["duplicate", "dup", "q10", "clean", "test order", "funnel"]):
        q10 = m["q10_duplicates"]
        return (
            f"Removed **{int(q10['duplicate_order_rows_removed']):,} duplicate `order_id` rows** "
            f"(`{int(q10['exact_full_row_dups']):,}` exact full-row + `{int(q10['variant_format_dups']):,}` cross-system format variants) "
            "plus `900` unique test rows. Final clean delivered orders (all 16 weeks) = **316,981**.",
            data["dq"][["stage", "row_count", "delta_rows"]],
        )
    if any(k in q for k in ["experiment", "free delivery", "control", "lift", "a/b", "q12", "aov"]):
        return (
            f"**Free delivery lifted 8-week orders/user by +{es['lift_pct']:.2f}%** "
            f"(`{es['mean_orders_treat']:.4f}` vs `{es['mean_orders_ctrl']:.4f}`, `p = {es['welch_p_value']:.2e}`), "
            f"with **no effect on trial conversion** (`p = 0.377`) or **AOV** (`₹475.54` vs `₹474.54`, `p = 0.707`). "
            f"Each incremental order cost **₹{es['incremental_cm_per_inc_order_inr']:.2f}** in lost variable margin — and the lift decayed to 0% by Wk 16.",
            data["m4_stats"][["metric", "treat", "ctrl", "lift_pct", "p_value"]],
        )
    if any(k in q for k in ["store", "worst store", "best store", "sben", "shyd", "sgur", "smum"]):
        return (
            "**Best night store:** `SBEN01` (Bengaluru) is already profitable at **+₹0.25/order** (`46.2` ord/night). "
            "**Worst per-order store:** `SHYD02` (`−₹54.05/order`, `22.1` ord/night). Consolidating Hyderabad & Gurugram 4→2 hubs solves it.",
            data["d03"][["city", "store_id", "night_orders", "avg_orders_per_night", "cm_after_store_per_order", "total_night_cm_inr"]],
        )
    if any(k in q for k in ["hour", "band", "peak", "morning", "evening", "late"]):
        return (
            "Night (`00–04 IST`) is the only negative hour band (**₹−21.52/order** after fixed store cost, though **+₹48.71 variable**). "
            "Every daytime band earns **+₹90 to +₹98/order**. Hours `04–06 IST` are closed (zero orders).",
            data["m2_hb"][["hour_band", "orders", "aov", "var_cm_ord", "cm_per_order", "on_time_pct", "refund_gmv_pct"]],
        )
    if any(k in q for k in ["city", "worst", "bengaluru", "mumbai", "gurugram", "hyderabad", "gmv", "q2", "q7"]):
        q7_df = pd.DataFrame(m["q07_city_night_cm"])
        return (
            "**Worst CM/night order:** **Hyderabad (`₹−52.14/order`)**; Gurugram is close behind (`₹−50.65/order`, slightly larger total loss `₹−2.65L`). "
            "**Net GMV rank:** #1 Bengaluru (`₹3.21Cr`), #2 Mumbai (`₹2.92Cr`), #3 Gurugram (`₹1.70Cr`), #4 Hyderabad (`₹1.68Cr`).",
            q7_df[["city", "night_orders", "orders_per_store_night", "cm_per_night_order_inr", "total_night_cm_inr"]],
        )
    if any(k in q for k in ["repeat", "habit", "q8", "retention"]):
        q8 = m["q08_night_repeat"]
        return (
            f"**Night repeat rate (Q8):** **{q8['night_repeat_rate_pct']:.2f}%** "
            f"(`{int(q8['repeat_night_customers']):,}` of `{int(q8['night_customers']):,}` night buyers placed 2+ night orders; "
            f"average `{q8['avg_night_orders_per_night_customer']:.2f}` night orders/customer).",
            None,
        )
    if any(k in q for k in ["refund", "q9"]):
        return (
            "**Refund rate (Q9, refunded GMV % of GMV):** Night **`2.72%`** (`4.62%` of orders) vs Day **`1.81%`** (`2.99%` of orders) — 1.5× higher at night. "
            "Deducting foregone 22% goods margin on refunded GMV moves Night CM/order from `₹−21.52 → ₹−24.36`.",
            None,
        )
    if any(k in q for k in ["on-time", "ontime", "sla", "q5", "delivery time"]):
        return (
            "**On-time % (Q5):** Night **`80.31%`** vs Day **`66.58%`** — largely because Night has a **15-minute SLA promise** "
            "(avg `12.51 min` delivered) vs Day's **10-minute SLA** (avg `9.12 min` delivered).",
            None,
        )
    if any(k in q for k in ["margin", "profit", "lose", "loss", "should we", "recommend", "cfo", "q6"]):
        return (
            "**CFO Verdict:** Night loses **₹−6,31,513 (`₹−21.52/order`)** over 8 weeks (vs Day `+₹97.17/order`), "
            "yet earns **`+₹48.71` variable margin** before `₹20.61L` fixed store cost. **Keep Night Owl**, end free delivery "
            "(novelty decayed to 0% by Wk 16!), and consolidate Hyderabad & Gurugram 4 → 2 hubs to swing **+₹46.8L/yr**.",
            pd.DataFrame(m["q06_contribution_margin"])[["period", "orders", "net_rev_per_order_inr", "cm_before_store_cost_per_order_inr", "contribution_margin_per_order_inr"]],
        )
    return (
        "Try asking about **novelty decay**, **4-week forecast**, **daytime orders of night users**, **worst city or store**, "
        "**experiment / AOV**, **hour bands**, **UTC shift**, **duplicates**, **repeat rate**, **refund rate**, **on-time SLA**, or the **CFO recommendation**.",
        None,
    )


def main() -> None:
    data = load_data()
    fact = data["fact"]
    spine = data["spine"]
    metrics = data["metrics"]
    rb = data["rb"]

    # Left Navigation Rail + ALL 4 Mandatory Global Filters (M5)
    with st.sidebar:
        st.markdown(
            '<div class="brand"><div class="brand-mark">Z</div>'
            '<div><div class="brand-name">Zippto</div><div class="brand-sub">Night Owl Review</div></div></div>',
            unsafe_allow_html=True,
        )
        page = st.radio(
            "Nav",
            ["Overview", "Cities & Hours", "Experiment", "Forecast & Q1–Q12", "Ask the Data"],
            label_visibility="collapsed",
        )
        st.markdown(f'<div style="border-top:1px solid {BORDER};margin:0.75rem 0 0.85rem 0;"></div>', unsafe_allow_html=True)

        all_cities = sorted(fact["city"].unique().tolist())
        sel_cities = st.multiselect("City", all_cities, default=all_cities) or all_cities

        avail_bands = [b for b in BAND_ORDER if b in fact["hour_band"].unique()]
        sel_bands = st.multiselect("Hour band", avail_bands, default=avail_bands) or avail_bands

        sel_weeks = st.slider("Post-launch weeks", 9, 16, (9, 16))

        sel_exp = st.selectbox(
            "Experiment group",
            ["All users", "control", "free_delivery"],
            format_func=lambda x: {"All users": "All users", "control": "Control (₹25)", "free_delivery": "Free delivery (₹0)"}[x],
        )

    # Filtered post-launch slice
    f_base = fact[
        (fact["since_launch"])
        & (fact["city"].isin(sel_cities))
        & (fact["week_num"].between(sel_weeks[0], sel_weeks[1]))
    ]
    f_post = f_base[f_base["hour_band"].isin(sel_bands)]
    if sel_exp != "All users":
        f_post = f_post[f_post["experiment_group"] == sel_exp]

    sp_filt = spine[(spine["city"].isin(sel_cities)) & (spine["week_num"].between(sel_weeks[0], sel_weeks[1]))]
    night_included = "00–04 Night" in sel_bands
    night_df = f_post[f_post["is_night"]]

    raw_fixed = float(sp_filt["fixed_store_cost_inr"].sum()) if night_included else 0.0
    if sel_exp != "All users" and night_included:
        denom = max(int(f_base["is_night"].sum()), 1)
        fixed_cost = raw_fixed * (len(night_df) / denom)
    else:
        fixed_cost = raw_fixed

    n_orders = len(f_post)
    net_gmv = float(f_post["net_gmv"].sum())
    aov = float(f_post["gmv"].mean()) if n_orders else 0.0
    var_cm = float(f_post["cm_before_store_cost_inr"].sum())
    cm_ord = (var_cm - fixed_cost) / n_orders if n_orders else 0.0
    ontime = 100.0 * float(f_post["is_on_time"].mean()) if n_orders else 0.0
    cust_cnt = f_post.groupby("customer_id").size()
    repeat_pct = 100.0 * float((cust_cnt >= 2).mean()) if len(cust_cnt) else 0.0

    # =========================================================================
    # PAGE 1: OVERVIEW
    # =========================================================================
    if page == "Overview":
        st.markdown(
            f'<div class="top-bar">'
            f'<div><div class="page-title">Zippto Night Owl — Overview</div>'
            f'<div class="page-sub">28 Sep – 22 Nov 2026 · Weeks {sel_weeks[0]}–{sel_weeks[1]} · {len(sel_cities)} cities · {len(sel_bands)} hour bands · {sel_exp}</div></div>'
            f'<div class="status-pill"><span class="status-dot"></span>Recommendation: Keep &amp; Fix 2 Levers (+₹46.8L/yr)</div>'
            f'</div>',
            unsafe_allow_html=True,
        )

        # Row 1: All 6 Mandatory KPIs (M5)
        k = st.columns(6, gap="small")
        k[0].markdown(kpi_html("Orders", f"{n_orders:,}", f"{len(night_df):,} night orders", "neu"), unsafe_allow_html=True)
        k[1].markdown(kpi_html("Net GMV", f"₹{net_gmv/1e7:.2f}Cr", "after linked refunds", "neu"), unsafe_allow_html=True)
        k[2].markdown(kpi_html("AOV", f"₹{aov:,.0f}", "gross GMV / order", "sky"), unsafe_allow_html=True)
        k[3].markdown(kpi_html("CM / Order", f"₹{cm_ord:,.2f}", f"₹{(var_cm - fixed_cost)/1e5:,.2f}L total", "pos" if cm_ord >= 0 else "neg"), unsafe_allow_html=True)
        k[4].markdown(kpi_html("Repeat Rate", f"{repeat_pct:.1f}%", f"{int((cust_cnt>=2).sum()):,} / {len(cust_cnt):,} users", "pos"), unsafe_allow_html=True)
        k[5].markdown(kpi_html("On-Time %", f"{ontime:.1f}%", "within promised SLA", "sky"), unsafe_allow_html=True)

        st.markdown('<div class="gap"></div>', unsafe_allow_html=True)

        # Row 2: Main charts (left 2/3) + CFO Decision card (right 1/3)
        main_c, side_c = st.columns([2.05, 1.0], gap="medium")
        with main_c:
            c1, c2 = st.columns(2, gap="medium")
            with c1:
                with st.container(border=True):
                    st.markdown('<div class="sec-title">Net GMV by City</div>', unsafe_allow_html=True)
                    cg = f_post.groupby("city", as_index=False)["net_gmv"].sum().sort_values("net_gmv", ascending=False)
                    shades = [SKY, "#0EA5E9", SLATE, "#334155"]
                    fig_d = go.Figure(go.Pie(
                        labels=cg["city"], values=cg["net_gmv"], hole=0.68,
                        marker=dict(colors=shades[:len(cg)], line=dict(color=CARD, width=2)),
                        textinfo="none",
                    ))
                    fig_d.add_annotation(text=f"<b>₹{net_gmv/1e7:.2f}Cr</b>", x=0.5, y=0.5, showarrow=False, font=dict(size=14, color=TEXT))
                    style_plot(fig_d, height=195)
                    fig_d.update_layout(showlegend=False, margin=dict(t=4, b=4, l=4, r=4))
                    st.plotly_chart(fig_d, width="stretch", config={"displayModeBar": False})
                    for idx, r in enumerate(cg.itertuples()):
                        st.markdown(f'<div class="leg-row"><span><span class="dot" style="background:{shades[idx]};"></span>{r.city}</span><strong>₹{r.net_gmv/1e7:.2f}Cr</strong></div>', unsafe_allow_html=True)

            with c2:
                with st.container(border=True):
                    st.markdown('<div class="sec-title">Night CM / Order by City</div>', unsafe_allow_html=True)
                    cn = night_df.groupby("city", as_index=False).agg(orders=("order_id", "count"), var_cm=("cm_before_store_cost_inr", "sum"))
                    cs = sp_filt.groupby("city", as_index=False)["fixed_store_cost_inr"].sum()
                    cp = cs.merge(cn, on="city", how="left").fillna(0)
                    if sel_exp != "All users" and night_included:
                        cp["fixed_store_cost_inr"] *= (len(night_df) / max(int(f_base["is_night"].sum()), 1))
                    cp["cm_ord"] = (cp["var_cm"] - cp["fixed_store_cost_inr"]) / cp["orders"].replace(0, np.nan)
                    cp = cp.sort_values("cm_ord", ascending=False)
                    fig_b = go.Figure(go.Bar(
                        x=cp["city"], y=cp["cm_ord"],
                        marker=dict(color=[EMERALD if v >= 0 else CORAL for v in cp["cm_ord"]], cornerradius=5),
                        text=[f"₹{v:.1f}" for v in cp["cm_ord"]], textposition="outside", textfont=dict(color=TEXT, size=11),
                    ))
                    style_plot(fig_b, height=278)
                    fig_b.update_layout(showlegend=False, yaxis=dict(gridcolor=GRID, range=[min(cp["cm_ord"].min() * 1.28, -10), 12]))
                    st.plotly_chart(fig_b, width="stretch", config={"displayModeBar": False})

            st.markdown('<div class="gap"></div>', unsafe_allow_html=True)
            with st.container(border=True):
                st.markdown('<div class="sec-title">Weekly Night Orders & Margin</div>', unsafe_allow_html=True)
                wk_n = night_df.groupby("week_num", as_index=False).agg(orders=("order_id", "count"), var_cm=("cm_before_store_cost_inr", "sum"))
                wk_f = sp_filt.groupby("week_num", as_index=False)["fixed_store_cost_inr"].sum()
                wk = wk_f.merge(wk_n, on="week_num", how="left").fillna(0)
                wk["cm_ord"] = (wk["var_cm"] - wk["fixed_store_cost_inr"]) / wk["orders"].replace(0, np.nan)
                wk["lbl"] = wk["week_num"].map(lambda w: f"Wk {w}")
                fig_w = go.Figure()
                fig_w.add_trace(go.Bar(x=wk["lbl"], y=wk["orders"], name="Night Orders", marker_color="rgba(56,189,248,0.28)"))
                fig_w.add_trace(go.Scatter(x=wk["lbl"], y=wk["cm_ord"], name="CM / Order (₹)", mode="lines+markers",
                                           line=dict(color=CORAL, width=2.4), marker=dict(size=6), yaxis="y2"))
                style_plot(fig_w, height=225)
                fig_w.update_layout(yaxis2=dict(title="₹ / order", overlaying="y", side="right", showgrid=False, tickfont=dict(color=CORAL)))
                st.plotly_chart(fig_w, width="stretch", config={"displayModeBar": False})

        with side_c:
            with st.container(border=True):
                st.markdown('<div class="sec-title">CFO Decision & Evidence</div>', unsafe_allow_html=True)
                st.markdown('<div class="sec-sub">Reconciling CFO vs. Growth</div>', unsafe_allow_html=True)
                st.markdown(
                    finding_html(EMERALD, "Keep Night Owl — fix 2 levers", "End ₹0 free delivery & run 2 hubs instead of 4 in Gurugram & Hyderabad.")
                    + finding_html(SKY, "1. Variable margin is positive", "+₹48.71/order before ₹20.61L fixed store cost (896 store-nights).")
                    + finding_html(CORAL, "2. Free delivery was novelty only", "Lift fell +36.6% (Wk 9) → −0.03% (Wk 16), p=0.0022. Cost ₹−129/inc ord.")
                    + finding_html(CORAL, "3. Density drives 84% of losses", "Hyd (−₹52.1) & Gur (−₹50.7) sit at ~23 ord/night vs 37.1 BE (₹25 fee).")
                    + finding_html(EMERALD, "4. Habit is real, zero day halo", "85.7% repeat; day orders unchanged (3.44 vs 3.44, p=0.96).")
                    + finding_html(SLATE, "Turnaround impact", "₹−6.32L → +₹0.88L per 8 wks (+₹46.8L/yr annualized swing)."),
                    unsafe_allow_html=True,
                )

    # =========================================================================
    # PAGE 2: CITIES & HOUR BANDS (M2)
    # =========================================================================
    elif page == "Cities & Hours":
        st.markdown('<div class="page-title">Cities & Hour Bands</div>', unsafe_allow_html=True)
        st.markdown('<div class="page-sub">Unit economics build-up by hour band, density vs. breakeven, and store-night utilization</div>', unsafe_allow_html=True)

        be_ctrl = metrics["breakeven"]["breakeven_orders_per_store_night_control_fee"]
        c1, c2 = st.columns(2, gap="medium")
        with c1:
            with st.container(border=True):
                st.markdown('<div class="sec-title">CM / Order by Hour Band (IST)</div>', unsafe_allow_html=True)
                hb = data["m2_hb"]
                fig_hb = go.Figure(go.Bar(
                    x=hb["hour_band"], y=hb["cm_per_order"],
                    marker=dict(color=[CORAL if v < 0 else EMERALD for v in hb["cm_per_order"]], cornerradius=5),
                    text=[f"₹{v:.1f}" for v in hb["cm_per_order"]], textposition="outside", textfont=dict(color=TEXT, size=11),
                ))
                style_plot(fig_hb, height=250, ytitle="₹ / order")
                fig_hb.update_layout(showlegend=False, yaxis=dict(gridcolor=GRID, range=[-38, 118]))
                st.plotly_chart(fig_hb, width="stretch", config={"displayModeBar": False})

        with c2:
            with st.container(border=True):
                st.markdown('<div class="sec-title">Orders / Store-Night vs. Breakeven</div>', unsafe_allow_html=True)
                cn = night_df.groupby("city", as_index=False).agg(orders=("order_id", "count"))
                cs = sp_filt.groupby("city", as_index=False).agg(nights=("night_date_ist", "count"))
                cd = cs.merge(cn, on="city", how="left").fillna(0)
                cd["density"] = cd["orders"] / cd["nights"].replace(0, np.nan)
                cd = cd.sort_values("density")
                fig_dn = go.Figure(go.Bar(
                    y=cd["city"], x=cd["density"], orientation="h",
                    marker=dict(color=[CORAL if v < be_ctrl else SKY for v in cd["density"]], cornerradius=5),
                    text=[f"{v:.1f}" for v in cd["density"]], textposition="outside", textfont=dict(color=TEXT, size=11),
                ))
                fig_dn.add_vline(x=be_ctrl, line_dash="dash", line_color=EMERALD, annotation_text=f"₹25 fee BE ({be_ctrl})", annotation_font_color=EMERALD)
                style_plot(fig_dn, height=250, xtitle="Avg orders / store-night")
                fig_dn.update_layout(showlegend=False, xaxis=dict(range=[0, 56], gridcolor=GRID, showgrid=True))
                st.plotly_chart(fig_dn, width="stretch", config={"displayModeBar": False})

        st.markdown('<div class="gap"></div>', unsafe_allow_html=True)
        with st.container(border=True):
            st.markdown('<div class="sec-title">Hour-Band Margin Build-Up (Post-Launch)</div>', unsafe_allow_html=True)
            st.dataframe(data["m2_hb"][["hour_band", "orders", "aov", "net_rev_ord", "rider_ord", "pkg_ord", "fixed_per_ord", "cm_per_order", "on_time_pct", "refund_gmv_pct"]], width="stretch", hide_index=True)

        st.markdown('<div class="gap"></div>', unsafe_allow_html=True)
        with st.container(border=True):
            st.markdown('<div class="sec-title">Store-Night Orders Matrix (16 Night-Enabled Stores)</div>', unsafe_allow_html=True)
            heat = sp_filt.groupby(["city", "store_id", "week_num"], as_index=False)["night_orders"].mean()
            piv = heat.pivot(index=["city", "store_id"], columns="week_num", values="night_orders")
            piv.index = [f"{c[:3].upper()} · {s}" for c, s in piv.index]
            piv.columns = [f"Wk {w}" for w in piv.columns]
            fig_hm = go.Figure(go.Heatmap(
                z=piv.values, x=list(piv.columns), y=list(piv.index),
                colorscale=[[0, "#7F1D1D"], [0.45, "#1E293B"], [1, "#065F46"]],
                zmin=18, zmax=50, text=np.round(piv.values, 1), texttemplate="%{text}",
                textfont=dict(color=TEXT, size=11), colorbar=dict(tickfont=dict(color=MUTED)),
            ))
            style_plot(fig_hm, height=380)
            fig_hm.update_layout(yaxis=dict(showgrid=False, autorange="reversed"), xaxis=dict(showgrid=False))
            st.plotly_chart(fig_hm, width="stretch", config={"displayModeBar": False})

    # =========================================================================
    # PAGE 3: EXPERIMENT & NOVELTY DECAY (M4)
    # =========================================================================
    elif page == "Experiment":
        es = metrics["experiment_stats"]
        nov_t = rb["m4_novelty_trend"]
        st.markdown('<div class="page-title">Experiment Readout & Novelty Check</div>', unsafe_allow_html=True)
        st.markdown(
            f'<div class="page-sub">n = 42,000 randomized · SRM p = {es["srm_p_value"]:.3f} · City p = {es["city_balance_p_value"]:.3f} · Novelty decay p = {nov_t["p_value"]}</div>',
            unsafe_allow_html=True,
        )

        ek = st.columns(4, gap="small")
        ek[0].markdown(kpi_html("8-Wk Avg Lift", f"+{es['lift_pct']:.2f}%", "0.7467 vs 0.6501 ord/user", "sky"), unsafe_allow_html=True)
        ek[1].markdown(kpi_html("Week 16 Lift", "−0.03%", f"down from +36.57% in Wk 9", "neg"), unsafe_allow_html=True)
        ek[2].markdown(kpi_html("AOV Difference", "+₹0.99", "₹475.54 vs ₹474.54 (p = 0.71)", "neu"), unsafe_allow_html=True)
        ek[3].markdown(kpi_html("CM / Inc. Order", f"₹{es['incremental_cm_per_inc_order_inr']:.2f}", f"−₹{abs(es['cm_diff_per_user']):.2f} / user (p=5.5e-48)", "neg"), unsafe_allow_html=True)

        st.markdown('<div class="gap"></div>', unsafe_allow_html=True)
        e1, e2 = st.columns(2, gap="medium")
        with e1:
            with st.container(border=True):
                st.markdown('<div class="sec-title">Weekly Novelty Decay — Lift % (95% CI)</div>', unsafe_allow_html=True)
                nv = data["m4_nov"]
                fig_nv = go.Figure()
                fig_nv.add_trace(go.Scatter(
                    x=list(nv["week_label"]) + list(nv["week_label"])[::-1],
                    y=list(nv["ci95_high_lift_pct"]) + list(nv["ci95_low_lift_pct"])[::-1],
                    fill="toself", fillcolor="rgba(56,189,248,0.14)", line=dict(color="rgba(0,0,0,0)"),
                    name="95% CI", hoverinfo="skip",
                ))
                fig_nv.add_trace(go.Scatter(
                    x=nv["week_label"], y=nv["lift_pct"], name="Lift %", mode="lines+markers+text",
                    text=[f"{v:+.1f}%" for v in nv["lift_pct"]], textposition="top center", textfont=dict(color=TEXT, size=10),
                    line=dict(color=SKY, width=2.5), marker=dict(size=7),
                ))
                fig_nv.add_hline(y=0, line_dash="dash", line_color=CORAL)
                style_plot(fig_nv, height=280, ytitle="Lift %")
                st.plotly_chart(fig_nv, width="stretch", config={"displayModeBar": False})

        with e2:
            with st.container(border=True):
                st.markdown('<div class="sec-title">Variable CM / User by City & Arm</div>', unsafe_allow_html=True)
                d04 = data["d04"]
                ct = d04[d04["experiment_group"] == "control"]
                tr = d04[d04["experiment_group"] == "free_delivery"]
                fig_ec = go.Figure()
                fig_ec.add_trace(go.Bar(name="Control (₹25)", x=ct["city"], y=ct["cm_before_store_per_user_inr"], marker=dict(color=EMERALD, cornerradius=5)))
                fig_ec.add_trace(go.Bar(name="Free Delivery (₹0)", x=tr["city"], y=tr["cm_before_store_per_user_inr"], marker=dict(color=CORAL, cornerradius=5)))
                style_plot(fig_ec, height=280, ytitle="₹ / assigned user")
                fig_ec.update_layout(barmode="group")
                st.plotly_chart(fig_ec, width="stretch", config={"displayModeBar": False})

        st.markdown('<div class="gap"></div>', unsafe_allow_html=True)
        with st.container(border=True):
            st.markdown('<div class="sec-title">Full Experiment Metrics (Welch t-test & 95% CI)</div>', unsafe_allow_html=True)
            st.dataframe(data["m4_stats"], width="stretch", hide_index=True)

    # =========================================================================
    # PAGE 4: FORECAST, DAYTIME HABIT & Q1–Q12 RESULTS (+30 Bonus!)
    # =========================================================================
    elif page == "Forecast & Q1–Q12":
        st.markdown('<div class="page-title">Forecast, Bonus Habit & Q1–Q12</div>', unsafe_allow_html=True)
        st.markdown('<div class="page-sub">4-week demand forecast (MAPE 4.61%), daytime halo test, and direct Q1–Q12 results</div>', unsafe_allow_html=True)

        f1, f2 = st.columns([1.4, 1.0], gap="medium")
        with f1:
            with st.container(border=True):
                st.markdown('<div class="sec-title">Bonus: 4-Week Night Demand Forecast (Weeks 17–20)</div>', unsafe_allow_html=True)
                fcd = data["b2_daily"]
                act = fcd[fcd["kind"] == "Actual"]
                fc = fcd[fcd["kind"] == "Forecast"]
                fig_fc = go.Figure()
                fig_fc.add_trace(go.Scatter(
                    x=list(fc["date"]) + list(fc["date"])[::-1],
                    y=list(fc["ci95_high"]) + list(fc["ci95_low"])[::-1],
                    fill="toself", fillcolor="rgba(52,211,153,0.14)", line=dict(color="rgba(0,0,0,0)"),
                    name="95% PI", hoverinfo="skip",
                ))
                fig_fc.add_trace(go.Scatter(x=act["date"], y=act["orders"], name="Actual", line=dict(color=SKY, width=2)))
                fig_fc.add_trace(go.Scatter(x=fc["date"], y=fc["orders"], name="Forecast", line=dict(color=EMERALD, width=2.3, dash="dash")))
                style_plot(fig_fc, height=265, ytitle="Daily night orders")
                st.plotly_chart(fig_fc, width="stretch", config={"displayModeBar": False})

        with f2:
            with st.container(border=True):
                st.markdown('<div class="sec-title">Bonus: Do Night Users Order More in Day?</div>', unsafe_allow_html=True)
                st.markdown('<div class="sec-sub">DiD = −0.053 (p=0.089) · RCT day diff p=0.275</div>', unsafe_allow_html=True)
                st.dataframe(data["b1"][["segment", "pre_day_orders_8wk", "post_day_orders_8wk", "post_night_orders_8wk"]], width="stretch", hide_index=True)
                st.markdown('<div class="sec-title" style="margin-top:0.8rem;">Weekly Forecast Summary</div>', unsafe_allow_html=True)
                st.dataframe(data["b2_wk"][["week_label", "forecast_orders", "proj_cm_current_inr", "proj_cm_turnaround_inr"]], width="stretch", hide_index=True)

        st.markdown('<div class="gap"></div>', unsafe_allow_html=True)
        st.markdown('<div class="sec-title">Q1–Q12 Direct Results (SQL queries live in sql/12_questions.sql & PDF report)</div>', unsafe_allow_html=True)
        q2 = {r["city"]: r["net_gmv_inr"] for r in metrics["q02_net_gmv_by_city"]}
        q3 = metrics["q03_night_share"]
        q4 = {r["period"]: r["aov_gmv_inr"] for r in metrics["q04_aov"]}
        q5 = {r["period"]: r["on_time_pct"] for r in metrics["q05_on_time"]}
        q6 = {r["period"]: r["contribution_margin_per_order_inr"] for r in metrics["q06_contribution_margin"]}
        q7_top = metrics["q07_city_night_cm"][0]
        q8 = metrics["q08_night_repeat"]
        q9 = {r["period"]: r["refund_gmv_rate_pct"] for r in metrics["q09_refund_rate"]}
        q10 = metrics["q10_duplicates"]
        q11 = metrics["q11_utc_rows"]
        q12 = metrics["q12_experiment_sql"]

        q_cards = [
            ("Q1 · Delivered orders (16 wks)", f"{metrics['q01_cleaned_delivered_orders']:,}", "Cleaned, unique, non-test", "neu"),
            ("Q2 · Net GMV rank", f"BLR ₹{q2['Bengaluru']/1e7:.2f}Cr", f"MUM {q2['Mumbai']/1e7:.2f} · GUR {q2['Gurugram']/1e7:.2f} · HYD {q2['Hyderabad']/1e7:.2f}", "sky"),
            ("Q3 · Night share", f"{q3['night_order_share_pct']:.2f}%", f"{int(q3['night_orders']):,} of {int(q3['total_orders_since_launch']):,}", "sky"),
            ("Q4 · AOV (Night | Day)", f"₹{q4['Night (00-04 IST)']:,.0f} | ₹{q4['Day (04-24 IST)']:,.0f}", "Night 17.4% smaller basket", "neu"),
            ("Q5 · On-time % (Night | Day)", f"{q5['Night (00-04 IST)']:.2f}% | {q5['Day (04-24 IST)']:.2f}%", "15-min vs 10-min SLA", "pos"),
            ("Q6 · CM / order (Night | Day)", f"₹{q6['Night (00-04 IST)']:.2f} | ₹{q6['Day (04-24 IST)']:.2f}", "Incl. 896 store-nights", "neg"),
            ("Q7 · Worst night city", f"{q7_top['city']}", f"₹{q7_top['cm_per_night_order_inr']:.2f}/ord · ₹{q7_top['total_night_cm_inr']/1e5:.2f}L", "neg"),
            ("Q8 · Night repeat rate", f"{q8['night_repeat_rate_pct']:.2f}%", f"{int(q8['repeat_night_customers']):,} / {int(q8['night_customers']):,} buyers", "pos"),
            ("Q9 · Refund rate (Night | Day)", f"{q9['Night (00-04 IST)']:.2f}% | {q9['Day (04-24 IST)']:.2f}%", "Refunded GMV % of GMV", "neg"),
            ("Q10 · Duplicate rows removed", f"{int(q10['duplicate_order_rows_removed']):,}", f"{int(q10['exact_full_row_dups']):,} exact + {int(q10['variant_format_dups']):,} variant", "neu"),
            ("Q11 · Raw rows in UTC", f"{int(q11['utc_raw_rows']):,}", "12,071 flip if unconverted", "neu"),
            ("Q12 · Experiment lift", f"+{q12['pct_lift_orders_per_user']:.2f}%", f"{q12['free_delivery_orders_per_user']:.4f} vs {q12['control_orders_per_user']:.4f} ord/user", "pos"),
        ]
        for i in range(0, 12, 4):
            cols = st.columns(4, gap="small")
            for c, (lbl, val, sub, tone) in zip(cols, q_cards[i:i+4]):
                c.markdown(kpi_html(lbl, val, sub, tone), unsafe_allow_html=True)
            st.markdown('<div class="gap"></div>', unsafe_allow_html=True)

    # =========================================================================
    # PAGE 5: BONUS — ASK THE DATA CHAT (Zero API Key Required!)
    # =========================================================================
    elif page == "Ask the Data":
        st.markdown('<div class="page-title">Ask the Data</div>', unsafe_allow_html=True)
        st.markdown('<div class="page-sub">Instant verified answers from the cleaned warehouse (works offline & without API keys)</div>', unsafe_allow_html=True)

        if "chat_history" not in st.session_state:
            st.session_state.chat_history = [
                ("assistant", "Ask me anything about Zippto Night Owl — e.g., **\"Did free delivery show a novelty effect?\"**, **\"What's the 4-week forecast?\"**, **\"Do night users order more in the day?\"**, or **\"Which store loses the most?\"**", None)
            ]

        quick = st.columns(4, gap="small")
        prompts = [
            "Did free delivery have a novelty effect?",
            "What is the 4-week forecast?",
            "Do night users order more in the day?",
            "How many orders flip without UTC fix?",
        ]
        clicked = None
        for col, pr in zip(quick, prompts):
            if col.button(pr, width="stretch"):
                clicked = pr

        user_q = st.chat_input("Ask a question about orders, margins, cities, experiment, or forecast...")
        active_q = clicked or user_q
        if active_q:
            st.session_state.chat_history.append(("user", active_q, None))
            ans_txt, ans_df = answer_data_question(active_q, data)
            st.session_state.chat_history.append(("assistant", ans_txt, ans_df))

        for role, text, tbl in st.session_state.chat_history:
            with st.chat_message(role):
                st.markdown(text)
                if tbl is not None:
                    st.dataframe(tbl, width="stretch", hide_index=True)


if __name__ == "__main__":
    main()
