"""Zippto Night Owl — Analytics Dashboard.

Light, airy card design inspired by modern editorial SaaS dashboards:
  Canvas: #F4F4F2 | Sidebar Rail: #141824 | Cards: #FFFFFF (radius 18px)
  Accents: Warm Coral-Orange (#FF7E5F -> #FEB47B), Amber (#F5B041), Ink (#141824),
           Emerald (#10B981), Rose (#F43F5E)

Balanced, compact typography + all 5 pages, 4 filters, 6 KPIs, novelty decay,
4-week forecast, Q1–Q12 visual cards, and local "Ask the Data" chat.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parent
PQ_DIR = ROOT / "data" / "parquet"
OUT_DIR = ROOT / "outputs"
DD_DIR = OUT_DIR / "deep_dives"

# Palette matching attached reference dashboards
CANVAS = "#F4F4F2"
RAIL = "#141824"
CARD = "#FFFFFF"
BORDER = "#EAEAE6"
GRID = "#F1F1EE"
INK = "#18181B"
MUTED = "#6B7280"
LIGHT_GRAY = "#D6D3CD"

CORAL = "#FF7E5F"
ROSE = "#F43F5E"
AMBER = "#F5A65B"
EMERALD = "#10B981"
YELLOW = "#FACC15"

BAND_ORDER = ["00–04 Night", "06–12 Morning", "12–18 Afternoon", "18–22 Evening Peak", "22–24 Late Eve"]

st.set_page_config(page_title="Zippto Night Owl", layout="wide", initial_sidebar_state="expanded")

st.markdown(
    f"""
    <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
        html, body, [class*="css"] {{
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif !important;
            font-size: 14px;
        }}
        .stApp {{ background-color: {CANVAS}; color: {INK}; }}
        header[data-testid="stHeader"] {{ background: transparent; }}
        .block-container {{ max-width: 100%; padding: 1.3rem 1.5rem 2.2rem 1.5rem; }}

        /* Slim dark navy sidebar rail contrasting clean light canvas */
        section[data-testid="stSidebar"] {{
            background-color: {RAIL} !important;
            border-right: none;
            width: 264px !important;
        }}
        section[data-testid="stSidebar"] > div:first-child,
        section[data-testid="stSidebar"] [data-testid="stSidebarContent"],
        section[data-testid="stSidebar"] [data-testid="stSidebarUserContent"] {{
            padding-top: 0.65rem !important;
        }}
        section[data-testid="stSidebar"] [data-testid="stSidebarHeader"] {{
            min-height: 1.4rem !important;
            padding: 0.3rem 0.6rem 0 0.6rem !important;
            height: 1.8rem !important;
        }}
        section[data-testid="stSidebar"] label p {{
            color: #CBD5E1 !important; font-size: 0.82rem !important; font-weight: 500;
        }}
        section[data-testid="stSidebar"] div[data-baseweb="select"] > div {{
            background-color: #1E2538 !important;
            border: 1px solid #2F3852 !important;
            color: #F8FAFC !important;
            border-radius: 10px !important;
            font-size: 0.82rem !important;
        }}
        section[data-testid="stSidebar"] div[data-baseweb="select"] span,
        section[data-testid="stSidebar"] div[data-baseweb="select"] svg {{
            color: #F8FAFC !important; fill: #CBD5E1 !important;
        }}
        section[data-testid="stSidebar"] span[data-baseweb="tag"] {{
            background-color: #FF7E5F !important; color: #FFFFFF !important;
            font-size: 0.72rem !important; font-weight: 600 !important;
            border-radius: 6px !important;
        }}

        /* Prominent Zippto brand wordmark moved up cleanly */
        .brand {{
            display: flex; align-items: center; gap: 11px;
            padding: 0 0 0.9rem 0; margin: 0 0 0.8rem 0;
            border-bottom: 1px solid #262E44;
        }}
        .brand-mark {{
            width: 40px; height: 40px; border-radius: 11px;
            background: linear-gradient(135deg, #FF9966 0%, #FF5E62 100%);
            color: #FFFFFF; display: inline-flex; align-items: center;
            justify-content: center; font-weight: 800; font-size: 20px; flex-shrink: 0;
            box-shadow: 0 4px 12px rgba(255, 94, 98, 0.28);
        }}
        .brand-name {{ font-size: 1.72rem; font-weight: 800; color: #FFFFFF; letter-spacing: -0.03em; line-height: 1.02; }}
        .brand-sub {{ font-size: 0.73rem; color: #94A3B8; margin-top: 2px; letter-spacing: 0.05em; text-transform: uppercase; }}

        /* Full-width crisp pill nav items — hide default orange radio dot! */
        section[data-testid="stSidebar"] div[role="radiogroup"] {{
            gap: 4px !important;
            width: 100% !important;
        }}
        section[data-testid="stSidebar"] div[role="radiogroup"] > label,
        section[data-testid="stSidebar"] label[data-baseweb="radio"] {{
            background: transparent !important;
            border-radius: 10px !important;
            padding: 0.56rem 0.95rem !important;
            margin: 0 !important;
            width: 100% !important;
            display: flex !important;
            align-items: center !important;
            cursor: pointer !important;
            transition: background 0.15s ease !important;
        }}
        section[data-testid="stSidebar"] div[role="radiogroup"] > label > div:first-child,
        section[data-testid="stSidebar"] label[data-baseweb="radio"] > div:first-child,
        section[data-testid="stSidebar"] input[type="radio"] {{
            display: none !important;
            width: 0 !important;
            margin: 0 !important;
        }}
        section[data-testid="stSidebar"] div[role="radiogroup"] > label:hover,
        section[data-testid="stSidebar"] label[data-baseweb="radio"]:hover {{
            background: #1E2538 !important;
        }}
        section[data-testid="stSidebar"] div[role="radiogroup"] > label:has(input:checked),
        section[data-testid="stSidebar"] label[data-baseweb="radio"]:has(input:checked) {{
            background: #FFFFFF !important;
        }}
        section[data-testid="stSidebar"] div[role="radiogroup"] p,
        section[data-testid="stSidebar"] label[data-baseweb="radio"] p {{
            font-size: 0.98rem !important;
            font-weight: 500 !important;
            color: #E2E8F0 !important;
            margin: 0 !important;
            line-height: 1.3 !important;
        }}
        section[data-testid="stSidebar"] div[role="radiogroup"] > label:has(input:checked) p,
        section[data-testid="stSidebar"] label[data-baseweb="radio"]:has(input:checked) p {{
            color: {RAIL} !important;
            font-weight: 700 !important;
        }}

        /* Force Ask-the-Data chat input box to crisp WHITE with dark readable text! */
        [data-testid="stBottom"],
        [data-testid="stBottom"] > div,
        [data-testid="stBottomBlockContainer"] {{
            background-color: {CANVAS} !important;
        }}
        [data-testid="stChatInput"],
        [data-testid="stChatInput"] > div,
        [data-testid="stChatInput"] form {{
            background-color: #FFFFFF !important;
            border-color: #D6D3CD !important;
            border-radius: 14px !important;
        }}
        [data-testid="stChatInput"] {{
            border: 1.5px solid #D6D3CD !important;
            box-shadow: 0 2px 10px rgba(20, 24, 36, 0.05) !important;
        }}
        [data-testid="stChatInput"]:focus-within {{
            border-color: #FF7E5F !important;
            box-shadow: 0 0 0 3px rgba(255, 126, 95, 0.16) !important;
        }}
        [data-testid="stChatInput"] textarea,
        [data-testid="stChatInputTextArea"] {{
            background-color: #FFFFFF !important;
            color: #18181B !important;
            caret-color: #18181B !important;
            font-size: 0.94rem !important;
        }}
        [data-testid="stChatInput"] textarea::placeholder,
        [data-testid="stChatInputTextArea"]::placeholder {{
            color: #6B7280 !important;
            opacity: 1 !important;
        }}
        [data-testid="stChatInput"] button {{
            background-color: #141824 !important;
            color: #FFFFFF !important;
            border-radius: 9px !important;
        }}
        [data-testid="stChatInput"] button svg {{
            fill: #FFFFFF !important;
            stroke: #FFFFFF !important;
        }}

        /* Top bar — crisp & balanced (not oversized!) */
        .top-row {{
            display: flex; justify-content: space-between; align-items: center;
            margin-bottom: 1.05rem;
        }}
        .page-title {{ font-size: 1.55rem; font-weight: 700; color: {INK}; letter-spacing: -0.025em; margin: 0; line-height: 1.2; }}
        .page-sub {{ font-size: 0.8rem; color: {MUTED}; margin-top: 2px; }}
        .top-pill {{
            background: {RAIL}; color: #FFFFFF; border-radius: 999px;
            padding: 0.4rem 0.9rem; font-size: 0.76rem; font-weight: 500;
            white-space: nowrap;
        }}

        /* Hero warm coral-orange gradient card (inspired by attached Sample #2) */
        .hero-card {{
            background: linear-gradient(135deg, #FF9966 0%, #FF5E62 100%);
            border-radius: 20px; padding: 1.15rem 1.3rem;
            color: #FFFFFF; height: 100%;
            box-shadow: 0 8px 22px rgba(255, 94, 98, 0.22);
            display: flex; flex-direction: column; justify-content: space-between;
            min-height: 196px;
        }}
        .hero-lbl {{ font-size: 0.78rem; opacity: 0.92; font-weight: 500; }}
        .hero-val {{ font-size: 1.85rem; font-weight: 700; letter-spacing: -0.025em; margin: 0.2rem 0 0.75rem 0; font-variant-numeric: tabular-nums; }}
        .hero-stats {{
            display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px;
            border-top: 1px solid rgba(255,255,255,0.28); padding-top: 0.7rem;
        }}
        .hero-sl {{ font-size: 0.68rem; opacity: 0.85; }}
        .hero-sv {{ font-size: 0.95rem; font-weight: 650; margin-top: 1px; font-variant-numeric: tabular-nums; }}

        /* Crisp white rounded KPI pills (Sample #1 style) */
        .kpi {{
            background: {CARD}; border: 1px solid {BORDER}; border-radius: 18px;
            padding: 0.85rem 1rem; min-height: 92px;
            box-shadow: 0 2px 10px rgba(20, 24, 36, 0.03);
            display: flex; align-items: center; gap: 12px;
        }}
        .kpi-icon {{
            width: 38px; height: 38px; border-radius: 50%;
            background: {RAIL}; color: #FFFFFF;
            display: inline-flex; align-items: center; justify-content: center;
            font-size: 0.8rem; font-weight: 700; flex-shrink: 0;
        }}
        .kpi-icon-amber {{ background: #FFF1E0; color: #C2410C; }}
        .kpi-icon-green {{ background: #E6F9F0; color: #047857; }}
        .kpi-icon-rose {{ background: #FEECEE; color: #BE123C; }}
        .kpi-lbl {{ font-size: 0.72rem; color: {MUTED}; font-weight: 500; line-height: 1.2; }}
        .kpi-val {{ font-size: 1.25rem; font-weight: 700; color: {INK}; letter-spacing: -0.02em; font-variant-numeric: tabular-nums; margin-top: 2px; line-height: 1.2; }}
        .pill-pos {{ display: inline-block; background: #ECFDF5; color: #047857; font-size: 0.68rem; font-weight: 600; padding: 1px 7px; border-radius: 999px; margin-top: 3px; }}
        .pill-neg {{ display: inline-block; background: #FFF1F2; color: #BE123C; font-size: 0.68rem; font-weight: 600; padding: 1px 7px; border-radius: 999px; margin-top: 3px; }}
        .pill-neu {{ display: inline-block; background: #F4F4F5; color: #52525B; font-size: 0.68rem; font-weight: 600; padding: 1px 7px; border-radius: 999px; margin-top: 3px; }}

        /* Compact Q1-Q12 white tile */
        .qtile {{
            background: {CARD}; border: 1px solid {BORDER}; border-radius: 16px;
            padding: 0.8rem 0.95rem; min-height: 92px;
            box-shadow: 0 2px 10px rgba(20, 24, 36, 0.03);
            display: flex; flex-direction: column; justify-content: space-between;
        }}
        .qtile-lbl {{ font-size: 0.71rem; color: {MUTED}; font-weight: 500; }}
        .qtile-val {{ font-size: 1.22rem; font-weight: 700; color: {INK}; font-variant-numeric: tabular-nums; margin: 3px 0; }}

        /* Native bordered containers = matching crisp white bento cards */
        div[data-testid="stVerticalBlockBorderWrapper"] {{
            background: {CARD} !important;
            border: 1px solid {BORDER} !important;
            border-radius: 18px !important;
            padding: 0.95rem 1.05rem !important;
            box-shadow: 0 2px 10px rgba(20, 24, 36, 0.03);
        }}
        .sec-title {{ font-size: 0.9rem; font-weight: 650; color: {INK}; margin: 0 0 0.35rem 0; }}
        .sec-sub {{ font-size: 0.73rem; color: {MUTED}; margin: -0.2rem 0 0.55rem 0; }}

        /* Activity / Findings list rows (exact Sample #2 bottom rows!) */
        .act-row {{
            display: flex; justify-content: space-between; align-items: center;
            background: #FAFAF9; border: 1px solid {BORDER}; border-radius: 12px;
            padding: 0.52rem 0.78rem; margin-bottom: 0.45rem;
        }}
        .act-left {{ display: flex; align-items: center; gap: 9px; }}
        .act-badge {{
            width: 24px; height: 24px; border-radius: 7px; font-size: 0.7rem; font-weight: 700;
            display: inline-flex; align-items: center; justify-content: center; flex-shrink: 0;
        }}
        .act-t {{ font-size: 0.8rem; font-weight: 600; color: {INK}; line-height: 1.2; }}
        .act-s {{ font-size: 0.7rem; color: {MUTED}; margin-top: 1px; }}

        /* Progress bars (Sample #1 & #2) */
        .prog-wrap {{ margin-bottom: 0.55rem; }}
        .prog-head {{ display: flex; justify-content: space-between; font-size: 0.76rem; color: {INK}; font-weight: 500; margin-bottom: 3px; font-variant-numeric: tabular-nums; }}
        .prog-bg {{ background: #EFEFEB; border-radius: 999px; height: 7px; overflow: hidden; }}
        .prog-fill {{ height: 7px; border-radius: 999px; }}

        .gap {{ height: 0.75rem; }}
        div[data-testid="stDataFrame"] {{ font-size: 0.8rem; }}
        div[data-testid="stChatMessage"] p {{ font-size: 0.86rem !important; line-height: 1.48; }}
        button[kind="secondary"] p {{ font-size: 0.78rem !important; }}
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


def style_plot(fig: go.Figure, height: int = 230, ytitle: str = "", xtitle: str = "") -> go.Figure:
    fig.update_layout(
        height=height,
        margin=dict(t=12, b=24, l=6, r=6),
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, Segoe UI, sans-serif", color=MUTED, size=11),
        xaxis=dict(title=xtitle, showgrid=False, linecolor=BORDER, tickfont=dict(color=MUTED, size=10.5)),
        yaxis=dict(title=ytitle, gridcolor=GRID, zerolinecolor="#CBD5E1", tickfont=dict(color=MUTED, size=10.5)),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1, font=dict(color=INK, size=10.5), title_text=""),
        hoverlabel=dict(bgcolor=RAIL, font_color="#FFFFFF", bordercolor=RAIL, font_size=11),
    )
    return fig


def kpi_pill(tag: str, label: str, val: str, badge: str, badge_cls: str = "pill-neu", icon_cls: str = "") -> str:
    return (
        f'<div class="kpi">'
        f'<div class="kpi-icon {icon_cls}">{tag}</div>'
        f'<div><div class="kpi-lbl">{label}</div>'
        f'<div class="kpi-val">{val}</div>'
        f'<span class="{badge_cls}">{badge}</span></div>'
        f'</div>'
    )


def q_tile(label: str, val: str, sub: str, badge_cls: str = "pill-neu") -> str:
    return (
        f'<div class="qtile">'
        f'<div class="qtile-lbl">{label}</div>'
        f'<div class="qtile-val">{val}</div>'
        f'<div><span class="{badge_cls}">{sub}</span></div>'
        f'</div>'
    )


def act_row(bg: str, fg: str, tag: str, title: str, sub: str, pill: str, pill_cls: str) -> str:
    return (
        f'<div class="act-row">'
        f'<div class="act-left">'
        f'<div class="act-badge" style="background:{bg};color:{fg};">{tag}</div>'
        f'<div><div class="act-t">{title}</div><div class="act-s">{sub}</div></div>'
        f'</div>'
        f'<span class="{pill_cls}">{pill}</span>'
        f'</div>'
    )


def prog_bar(label: str, right: str, pct: float, fill: str) -> str:
    w = max(min(pct, 100.0), 4.0)
    return (
        f'<div class="prog-wrap">'
        f'<div class="prog-head"><span>{label}</span><span style="color:{MUTED};">{right}</span></div>'
        f'<div class="prog-bg"><div class="prog-fill" style="width:{w:.1f}%;background:{fill};"></div></div>'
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
    return {
        "fact": fact, "spine": spine, "dq": dq, "metrics": metrics, "rb": rb,
        "d03": pd.read_csv(DD_DIR / "d03.csv"),
        "d04": pd.read_csv(DD_DIR / "d04.csv"),
        "m1_shift": pd.read_csv(DD_DIR / "m1_utc_shift_impact.csv"),
        "m2_hb": pd.read_csv(DD_DIR / "m2_hour_bands.csv"),
        "m4_stats": pd.read_csv(DD_DIR / "m4_experiment_full_stats.csv"),
        "m4_nov": pd.read_csv(DD_DIR / "m4_experiment_weekly_novelty.csv"),
        "b1": pd.read_csv(DD_DIR / "bonus_daytime_habit.csv"),
        "b2_daily": pd.read_csv(DD_DIR / "bonus_forecast_daily.csv"),
        "b2_wk": pd.read_csv(DD_DIR / "bonus_forecast_4wk.csv"),
    }


def answer_data_question(query: str, data: dict) -> tuple[str, pd.DataFrame | None]:
    q = query.strip().lower()
    m, rb = data["metrics"], data["rb"]
    es = m["experiment_stats"]

    if any(k in q for k in ["novelty", "decay", "week by week", "weekly lift", "fade"]):
        nov = rb["m4_novelty_trend"]
        return (
            f"**Yes — strong novelty decay.** Free-delivery lift fell from **+36.57% (Wk 9)** to **−0.03% (Wk 16)** "
            f"(slope `{nov['slope_pp_per_week']} pp/wk`, `p = {nov['p_value']}`).",
            data["m4_nov"][["week_label", "treat_orders_per_user", "ctrl_orders_per_user", "lift_pct"]],
        )
    if any(k in q for k in ["forecast", "next 4", "predict", "wk 17", "future"]):
        fc = rb["bonus_forecast_4wk"]
        return (
            f"**4-Week Forecast (Wk 17–20):** **{fc['total_4wk_forecast_orders']:,} night orders** "
            f"(holdout MAPE = `{fc['backtest_wk15_16_daily_mape_pct']}%`). Status quo 4-wk loss ≈ **INR {fc['total_4wk_proj_cm_current_inr']:,.0f}**.",
            data["b2_wk"][["week_label", "forecast_orders", "ci95_low", "ci95_high", "proj_cm_current_inr", "proj_cm_turnaround_inr"]],
        )
    if any(k in q for k in ["day order", "daytime", "halo", "cannibal"]):
        bh = rb["bonus_daytime_habit"]
        return (
            f"**No daytime uplift.** Post-launch day orders: `3.439` vs `3.437` (`p = {bh['post_level_p_value']}`); "
            f"DiD = `{bh['did_delta_orders']}` (`p = {bh['did_p_value']}`); RCT spillover `p = {bh['rct_day_diff_p_value']}`.",
            data["b1"],
        )
    if any(k in q for k in ["utc", "timezone", "ist", "shift", "q11"]):
        return (
            "**102,224 raw rows (30.04%)** were in UTC (`legacy_pos`). Without conversion, "
            "**12,071 post-launch delivered orders** flip Night↔Day (`8,769` Night→Day, `3,302` Day→Night).",
            data["m1_shift"],
        )
    if any(k in q for k in ["duplicate", "dup", "q10", "clean", "test", "funnel"]):
        q10 = m["q10_duplicates"]
        return (
            f"Removed **{int(q10['duplicate_order_rows_removed']):,} duplicates** "
            f"(`{int(q10['exact_full_row_dups']):,}` exact + `{int(q10['variant_format_dups']):,}` format-variant) "
            "plus `900` unique test rows → **316,981** clean delivered orders.",
            data["dq"][["stage", "row_count", "delta_rows"]],
        )
    if any(k in q for k in ["experiment", "free delivery", "control", "lift", "a/b", "q12", "aov"]):
        return (
            f"**Free delivery lift:** **+{es['lift_pct']:.2f}%** (`0.7467` vs `0.6501`, `p = {es['welch_p_value']:.2e}`). "
            f"No effect on trial conversion (`p = 0.377`) or AOV (`p = 0.707`). Cost: **INR {es['incremental_cm_per_inc_order_inr']:.2f}/inc. order**.",
            data["m4_stats"][["metric", "treat", "ctrl", "lift_pct", "p_value"]],
        )
    if any(k in q for k in ["store", "sben", "shyd", "sgur", "smum"]):
        return (
            "**Best store:** `SBEN01` (+INR 0.25/ord, 46.2 ord/night). **Worst per-order:** `SHYD02` (−INR 54.05/ord, 22.1 ord/night).",
            data["d03"][["city", "store_id", "night_orders", "avg_orders_per_night", "cm_after_store_per_order", "total_night_cm_inr"]],
        )
    if any(k in q for k in ["hour", "band", "peak", "morning", "evening"]):
        return (
            "Night (`00–04 IST`) is the only negative band (−INR 21.52/ord after store cost; +INR 48.71 variable). Daytime earns +INR 90 to +INR 98/ord.",
            data["m2_hb"][["hour_band", "orders", "aov", "var_cm_ord", "cm_per_order", "on_time_pct", "refund_gmv_pct"]],
        )
    if any(k in q for k in ["city", "worst", "bengaluru", "mumbai", "gurugram", "hyderabad", "gmv", "q2", "q7"]):
        return (
            "**Worst CM/night order:** **Hyderabad (`−INR 52.14/ord`)**; Gurugram is `−INR 50.65/ord` (`−INR 2.65L` total). "
            "**GMV rank:** #1 Bengaluru · #2 Mumbai · #3 Gurugram · #4 Hyderabad.",
            pd.DataFrame(m["q07_city_night_cm"])[["city", "night_orders", "orders_per_store_night", "cm_per_night_order_inr", "total_night_cm_inr"]],
        )
    if any(k in q for k in ["repeat", "habit", "q8"]):
        q8 = m["q08_night_repeat"]
        return f"**Night repeat rate:** **{q8['night_repeat_rate_pct']:.2f}%** (`{int(q8['repeat_night_customers']):,}` / `{int(q8['night_customers']):,}`, avg `3.27` orders).", None
    if any(k in q for k in ["refund", "q9"]):
        return "**Refund rate (Q9):** Night **`2.72%`** (`4.62%` of orders) vs Day **`1.81%`** (`2.99%`) — 1.5× higher.", None
    if any(k in q for k in ["on-time", "ontime", "sla", "q5"]):
        return "**On-time % (Q5):** Night **`80.31%`** (15-min SLA) vs Day **`66.58%`** (10-min SLA).", None
    if any(k in q for k in ["margin", "profit", "lose", "recommend", "cfo", "q6"]):
        return (
            "**Recommendation:** Keep Night Owl, restore the INR 25 fee (novelty faded to 0% by Wk 16), and consolidate Gur & Hyd 4→2 hubs to swing **+INR 46.8L/yr**.",
            pd.DataFrame(m["q06_contribution_margin"])[["period", "orders", "net_rev_per_order_inr", "cm_before_store_cost_per_order_inr", "contribution_margin_per_order_inr"]],
        )
    return "Ask about **novelty decay**, **4-week forecast**, **daytime orders**, **worst city/store**, **experiment**, **UTC shift**, **duplicates**, **repeat**, or **refund rate**.", None


def main() -> None:
    data = load_data()
    fact, spine, metrics, rb = data["fact"], data["spine"], data["metrics"], data["rb"]

    # Slim dark navy sidebar rail
    with st.sidebar:
        st.markdown(
            '<div class="brand"><div class="brand-mark">Z</div>'
            '<div><div class="brand-name">Zippto</div><div class="brand-sub">Night Owl</div></div></div>',
            unsafe_allow_html=True,
        )
        page = st.radio(
            "Nav",
            ["Overview", "Cities & Hours", "Experiment", "Forecast & Q1–Q12", "Ask the Data"],
            label_visibility="collapsed",
        )
        st.markdown('<div style="border-top:1px solid #262E44;margin:0.8rem 0 0.75rem 0;"></div>', unsafe_allow_html=True)

        all_cities = sorted(fact["city"].unique().tolist())
        sel_cities = st.multiselect("City", all_cities, default=all_cities) or all_cities
        avail_bands = [b for b in BAND_ORDER if b in fact["hour_band"].unique()]
        sel_bands = st.multiselect("Hour band", avail_bands, default=avail_bands) or avail_bands
        sel_weeks = st.slider("Weeks", 9, 16, (9, 16))
        sel_exp = st.selectbox(
            "Experiment",
            ["All users", "control", "free_delivery"],
            format_func=lambda x: {"All users": "All users", "control": "Control (INR 25)", "free_delivery": "Free delivery (INR 0)"}[x],
        )

    # Filtered slices
    f_base = fact[(fact["since_launch"]) & (fact["city"].isin(sel_cities)) & (fact["week_num"].between(sel_weeks[0], sel_weeks[1]))]
    f_post = f_base[f_base["hour_band"].isin(sel_bands)]
    if sel_exp != "All users":
        f_post = f_post[f_post["experiment_group"] == sel_exp]

    sp_filt = spine[(spine["city"].isin(sel_cities)) & (spine["week_num"].between(sel_weeks[0], sel_weeks[1]))]
    night_included = "00–04 Night" in sel_bands
    night_df = f_post[f_post["is_night"]]

    raw_fixed = float(sp_filt["fixed_store_cost_inr"].sum()) if night_included else 0.0
    fixed_cost = raw_fixed * (len(night_df) / max(int(f_base["is_night"].sum()), 1)) if (sel_exp != "All users" and night_included) else raw_fixed

    n_orders = len(f_post)
    net_gmv = float(f_post["net_gmv"].sum())
    aov = float(f_post["gmv"].mean()) if n_orders else 0.0
    var_cm = float(f_post["cm_before_store_cost_inr"].sum())
    cm_ord = (var_cm - fixed_cost) / n_orders if n_orders else 0.0
    ontime = 100.0 * float(f_post["is_on_time"].mean()) if n_orders else 0.0
    night_cust = night_df.groupby("customer_id").size()
    repeat_pct = 100.0 * float((night_cust >= 2).mean()) if len(night_cust) else 0.0
    night_share = 100.0 * len(night_df) / n_orders if n_orders else 0.0

    # =========================================================================
    # PAGE 1: OVERVIEW (Inspired directly by Sample #1 & #2)
    # =========================================================================
    if page == "Overview":
        st.markdown(
            f'<div class="top-row">'
            f'<div><div class="page-title">Analytics</div>'
            f'<div class="page-sub">28 Sep – 22 Nov 2026 · Wk {sel_weeks[0]}–{sel_weeks[1]} · {len(sel_cities)} cities · {sel_exp}</div></div>'
            f'<div class="top-pill">Action: Keep &amp; Fix 2 Levers (+INR 46.8L/yr)</div>'
            f'</div>',
            unsafe_allow_html=True,
        )

        # Row 1: 4 crisp white KPI pill cards (Sample #1)
        k1, k2, k3, k4 = st.columns(4, gap="medium")
        k1.markdown(kpi_pill("Ord", "Delivered Orders", f"{n_orders:,}", f"{len(night_df):,} night", "pill-neu", ""), unsafe_allow_html=True)
        k2.markdown(kpi_pill("AOV", "Average Order Value", f"INR {aov:,.0f}", "gross GMV / order", "pill-neu", "kpi-icon-amber"), unsafe_allow_html=True)
        k3.markdown(kpi_pill("CM", "Margin / Order", f"INR {cm_ord:,.2f}", f"INR {(var_cm - fixed_cost)/1e5:,.2f}L total", "pill-pos" if cm_ord >= 0 else "pill-neg", "kpi-icon-green" if cm_ord >= 0 else "kpi-icon-rose"), unsafe_allow_html=True)
        k4.markdown(kpi_pill("%", "On-Time SLA", f"{ontime:.1f}%", "within promised mins", "pill-pos", "kpi-icon-green"), unsafe_allow_html=True)

        st.markdown('<div class="gap"></div>', unsafe_allow_html=True)

        # Row 2: Hero coral card + City Donut + Store Density Progress Card (Sample #2 layout!)
        r2_a, r2_b, r2_c = st.columns([1.08, 1.04, 1.0], gap="small")
        with r2_a:
            st.markdown(
                f'<div class="hero-card">'
                f'<div><div class="hero-lbl">Net GMV (Since Launch)</div>'
                f'<div class="hero-val">INR {net_gmv/1e7:.2f} Cr</div></div>'
                f'<div class="hero-stats">'
                f'<div><div class="hero-sl">Night Share</div><div class="hero-sv">{night_share:.1f}%</div></div>'
                f'<div><div class="hero-sl">Repeat Rate</div><div class="hero-sv">{repeat_pct:.1f}%</div></div>'
                f'<div><div class="hero-sl">Night Var CM</div><div class="hero-sv">+INR {night_df["cm_before_store_cost_inr"].mean() if len(night_df) else 0:.1f}</div></div>'
                f'</div></div>',
                unsafe_allow_html=True,
            )

        with r2_b:
            with st.container(border=True):
                st.markdown('<div class="sec-title">Net GMV by City</div>', unsafe_allow_html=True)
                cg = f_post.groupby("city", as_index=False)["net_gmv"].sum().sort_values("net_gmv", ascending=False)
                ring_colors = [RAIL, ROSE, AMBER, YELLOW]
                d_l, d_r = st.columns([1.0, 1.15])
                with d_l:
                    for idx, r in enumerate(cg.itertuples()):
                        pct = 100.0 * r.net_gmv / max(net_gmv, 1)
                        st.markdown(
                            f'<div style="font-size:0.74rem;margin:0.3rem 0;color:{INK};">'
                            f'<span style="display:inline-block;width:7px;height:7px;border-radius:50%;background:{ring_colors[idx]};margin-right:6px;"></span>'
                            f'{r.city} <strong>{pct:.0f}%</strong></div>',
                            unsafe_allow_html=True,
                        )
                with d_r:
                    fig_d = go.Figure(go.Pie(
                        labels=cg["city"], values=cg["net_gmv"], hole=0.72,
                        marker=dict(colors=ring_colors[:len(cg)], line=dict(color=CARD, width=2)),
                        textinfo="none",
                    ))
                    fig_d.add_annotation(text=f"<b>INR {net_gmv/1e7:.1f}Cr</b>", x=0.5, y=0.5, showarrow=False, font=dict(size=12, color=INK))
                    style_plot(fig_d, height=138)
                    fig_d.update_layout(showlegend=False, margin=dict(t=2, b=2, l=2, r=2))
                    st.plotly_chart(fig_d, width="stretch", config={"displayModeBar": False})

        with r2_c:
            with st.container(border=True):
                st.markdown('<div class="sec-title">Store-Night Density</div>', unsafe_allow_html=True)
                st.markdown('<div class="sec-sub">vs. 37.1 BE (INR 25 fee)</div>', unsafe_allow_html=True)
                cn = night_df.groupby("city", as_index=False).agg(orders=("order_id", "count"))
                cs = sp_filt.groupby("city", as_index=False).agg(nights=("night_date_ist", "count"))
                cd = cs.merge(cn, on="city", how="left").fillna(0)
                cd["d"] = cd["orders"] / cd["nights"].replace(0, np.nan)
                cd = cd.sort_values("d", ascending=False)
                for r in cd.itertuples():
                    clr = EMERALD if r.d >= 37.1 else (AMBER if r.d >= 30 else ROSE)
                    st.markdown(prog_bar(r.city, f"{r.d:.1f} / night", 100.0 * r.d / 50.0, clr), unsafe_allow_html=True)

        st.markdown('<div class="gap"></div>', unsafe_allow_html=True)

        # Row 3: Key Findings list (left) + Warm rounded-bar Weekly chart (right, Sample #1/#2 vibe!)
        r3_l, r3_r = st.columns([1.15, 1.0], gap="medium")
        with r3_l:
            with st.container(border=True):
                st.markdown('<div class="sec-title">Decision Highlights</div>', unsafe_allow_html=True)
                st.markdown(
                    act_row("#E6F9F0", "#047857", "01", "Variable margin is positive", "Before INR 20.61L fixed store cost (896 store-nights)", "+INR 48.7/ord", "pill-pos")
                    + act_row("#FFF1F2", "#BE123C", "02", "Free delivery was novelty only", "Lift faded +36.6% (Wk 9) → −0.03% (Wk 16), p=0.002", "−INR 129 inc.", "pill-neg")
                    + act_row("#FFF1E0", "#C2410C", "03", "Consolidate Gur & Hyd (4 → 2 hubs)", "84% of night losses come from ~23 ord/night density", "+INR 46.8L/yr", "pill-pos")
                    + act_row("#F4F4F5", "#18181B", "04", "Habit is real, zero day halo", "85.7% repeat; day orders unchanged (p=0.96)", "85.7% rep.", "pill-neu"),
                    unsafe_allow_html=True,
                )

        with r3_r:
            with st.container(border=True):
                st.markdown('<div class="sec-title">Weekly Night Orders</div>', unsafe_allow_html=True)
                wk_n = night_df.groupby("week_num", as_index=False).agg(orders=("order_id", "count"))
                wk_f = sp_filt.groupby("week_num", as_index=False)["fixed_store_cost_inr"].sum()
                wk = wk_f.merge(wk_n, on="week_num", how="left").fillna(0)
                wk["lbl"] = wk["week_num"].map(lambda w: f"W{w}")
                peak_idx = int(wk["orders"].idxmax()) if len(wk) else -1
                bar_clrs = [ROSE if i == peak_idx else AMBER for i in range(len(wk))]
                fig_w = go.Figure(go.Bar(
                    x=wk["lbl"], y=wk["orders"],
                    marker=dict(color=bar_clrs, cornerradius=10),
                    text=[f"{int(v):,}" for v in wk["orders"]], textposition="outside",
                    textfont=dict(color=INK, size=10),
                ))
                style_plot(fig_w, height=218)
                fig_w.update_layout(showlegend=False, yaxis=dict(range=[0, max(wk["orders"].max() * 1.22, 100)], gridcolor=GRID))
                st.plotly_chart(fig_w, width="stretch", config={"displayModeBar": False})

    # =========================================================================
    # PAGE 2: CITIES & HOURS
    # =========================================================================
    elif page == "Cities & Hours":
        st.markdown('<div class="top-row"><div><div class="page-title">Cities &amp; Hour Bands</div><div class="page-sub">Unit economics build-up, store-night density, and 16-store utilization</div></div></div>', unsafe_allow_html=True)
        be_ctrl = metrics["breakeven"]["breakeven_orders_per_store_night_control_fee"]
        c1, c2 = st.columns(2, gap="medium")
        with c1:
            with st.container(border=True):
                st.markdown('<div class="sec-title">CM / Order by Hour Band (IST)</div>', unsafe_allow_html=True)
                hb = data["m2_hb"]
                fig_hb = go.Figure(go.Bar(
                    x=hb["hour_band"], y=hb["cm_per_order"],
                    marker=dict(color=[ROSE if v < 0 else AMBER for v in hb["cm_per_order"]], cornerradius=8),
                    text=[f"INR {v:.1f}" for v in hb["cm_per_order"]], textposition="outside", textfont=dict(color=INK, size=10.5),
                ))
                style_plot(fig_hb, height=235, ytitle="INR / order")
                fig_hb.update_layout(showlegend=False, yaxis=dict(range=[-38, 120], gridcolor=GRID))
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
                    marker=dict(color=[ROSE if v < be_ctrl else RAIL for v in cd["density"]], cornerradius=8),
                    text=[f"{v:.1f}" for v in cd["density"]], textposition="outside", textfont=dict(color=INK, size=10.5),
                ))
                fig_dn.add_vline(x=be_ctrl, line_dash="dash", line_color=EMERALD, annotation_text=f"INR 25 BE ({be_ctrl})", annotation_font_color="#047857")
                style_plot(fig_dn, height=235, xtitle="Avg orders / store-night")
                fig_dn.update_layout(showlegend=False, xaxis=dict(range=[0, 56], gridcolor=GRID, showgrid=True))
                st.plotly_chart(fig_dn, width="stretch", config={"displayModeBar": False})

        st.markdown('<div class="gap"></div>', unsafe_allow_html=True)
        with st.container(border=True):
            st.markdown('<div class="sec-title">Hour-Band Margin Build-Up</div>', unsafe_allow_html=True)
            st.dataframe(data["m2_hb"][["hour_band", "orders", "aov", "net_rev_ord", "rider_ord", "pkg_ord", "fixed_per_ord", "cm_per_order", "on_time_pct", "refund_gmv_pct"]], width="stretch", hide_index=True)

        st.markdown('<div class="gap"></div>', unsafe_allow_html=True)
        with st.container(border=True):
            st.markdown('<div class="sec-title">16-Store Utilization Heatmap (Avg Orders / Night)</div>', unsafe_allow_html=True)
            heat = sp_filt.groupby(["city", "store_id", "week_num"], as_index=False)["night_orders"].mean()
            piv = heat.pivot(index=["city", "store_id"], columns="week_num", values="night_orders")
            piv.index = [f"{c[:3].upper()} · {s}" for c, s in piv.index]
            piv.columns = [f"Wk {w}" for w in piv.columns]
            fig_hm = go.Figure(go.Heatmap(
                z=piv.values, x=list(piv.columns), y=list(piv.index),
                colorscale=[[0, "#FFE4E6"], [0.48, "#FEF3C7"], [1, "#D1FAE5"]],
                zmin=18, zmax=50, text=np.round(piv.values, 1), texttemplate="%{text}",
                textfont=dict(color=INK, size=10.5), colorbar=dict(tickfont=dict(color=MUTED, size=10)),
            ))
            style_plot(fig_hm, height=350)
            fig_hm.update_layout(yaxis=dict(showgrid=False, autorange="reversed"), xaxis=dict(showgrid=False))
            st.plotly_chart(fig_hm, width="stretch", config={"displayModeBar": False})

    # =========================================================================
    # PAGE 3: EXPERIMENT & NOVELTY DECAY
    # =========================================================================
    elif page == "Experiment":
        es = metrics["experiment_stats"]
        nov_t = rb["m4_novelty_trend"]
        st.markdown(f'<div class="top-row"><div><div class="page-title">Experiment Readout</div><div class="page-sub">n = 42,000 · SRM p={es["srm_p_value"]:.3f} · City p={es["city_balance_p_value"]:.3f} · Novelty decay p={nov_t["p_value"]}</div></div></div>', unsafe_allow_html=True)

        ek1, ek2, ek3, ek4 = st.columns(4, gap="medium")
        ek1.markdown(kpi_pill("8W", "8-Wk Avg Lift", f"+{es['lift_pct']:.2f}%", "0.7467 vs 0.6501", "pill-pos", "kpi-icon-green"), unsafe_allow_html=True)
        ek2.markdown(kpi_pill("W16", "Week 16 Lift", "−0.03%", "was +36.57% Wk 9", "pill-neg", "kpi-icon-rose"), unsafe_allow_html=True)
        ek3.markdown(kpi_pill("AOV", "AOV Diff", "+INR 0.99", "p = 0.707 (n.s.)", "pill-neu", "kpi-icon-amber"), unsafe_allow_html=True)
        ek4.markdown(kpi_pill("CM", "CM / Inc. Order", f"INR {es['incremental_cm_per_inc_order_inr']:.2f}", f"−INR {abs(es['cm_diff_per_user']):.2f}/user", "pill-neg", "kpi-icon-rose"), unsafe_allow_html=True)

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
                    fill="toself", fillcolor="rgba(255,126,95,0.14)", line=dict(color="rgba(0,0,0,0)"), name="95% CI", hoverinfo="skip",
                ))
                fig_nv.add_trace(go.Scatter(
                    x=nv["week_label"], y=nv["lift_pct"], name="Lift %", mode="lines+markers+text",
                    text=[f"{v:+.1f}%" for v in nv["lift_pct"]], textposition="top center", textfont=dict(color=INK, size=9.5),
                    line=dict(color=CORAL, width=2.4), marker=dict(size=6),
                ))
                fig_nv.add_hline(y=0, line_dash="dash", line_color=RAIL)
                style_plot(fig_nv, height=255, ytitle="Lift %")
                st.plotly_chart(fig_nv, width="stretch", config={"displayModeBar": False})

        with e2:
            with st.container(border=True):
                st.markdown('<div class="sec-title">Variable CM / User by City & Arm</div>', unsafe_allow_html=True)
                d04 = data["d04"]
                ct = d04[d04["experiment_group"] == "control"]
                tr = d04[d04["experiment_group"] == "free_delivery"]
                fig_ec = go.Figure()
                fig_ec.add_trace(go.Bar(name="Control (INR 25)", x=ct["city"], y=ct["cm_before_store_per_user_inr"], marker=dict(color=RAIL, cornerradius=7)))
                fig_ec.add_trace(go.Bar(name="Free Delivery (INR 0)", x=tr["city"], y=tr["cm_before_store_per_user_inr"], marker=dict(color=CORAL, cornerradius=7)))
                style_plot(fig_ec, height=255, ytitle="INR / assigned user")
                fig_ec.update_layout(barmode="group")
                st.plotly_chart(fig_ec, width="stretch", config={"displayModeBar": False})

        st.markdown('<div class="gap"></div>', unsafe_allow_html=True)
        with st.container(border=True):
            st.markdown('<div class="sec-title">Full Experiment Metrics (Welch t-test &amp; 95% CI)</div>', unsafe_allow_html=True)
            st.dataframe(data["m4_stats"], width="stretch", hide_index=True)

    # =========================================================================
    # PAGE 4: FORECAST & Q1–Q12
    # =========================================================================
    elif page == "Forecast & Q1–Q12":
        st.markdown('<div class="top-row"><div><div class="page-title">Forecast &amp; Q1–Q12</div><div class="page-sub">4-week demand forecast (4.61% MAPE), daytime halo check, and direct answers</div></div></div>', unsafe_allow_html=True)

        f1, f2 = st.columns([1.35, 1.0], gap="medium")
        with f1:
            with st.container(border=True):
                st.markdown('<div class="sec-title">4-Week Night Demand Forecast (Wk 17–20)</div>', unsafe_allow_html=True)
                fcd = data["b2_daily"]
                act, fc = fcd[fcd["kind"] == "Actual"], fcd[fcd["kind"] == "Forecast"]
                fig_fc = go.Figure()
                fig_fc.add_trace(go.Scatter(
                    x=list(fc["date"]) + list(fc["date"])[::-1],
                    y=list(fc["ci95_high"]) + list(fc["ci95_low"])[::-1],
                    fill="toself", fillcolor="rgba(16,185,129,0.14)", line=dict(color="rgba(0,0,0,0)"), name="95% PI", hoverinfo="skip",
                ))
                fig_fc.add_trace(go.Scatter(x=act["date"], y=act["orders"], name="Actual", line=dict(color=RAIL, width=1.8)))
                fig_fc.add_trace(go.Scatter(x=fc["date"], y=fc["orders"], name="Forecast", line=dict(color=EMERALD, width=2.2, dash="dash")))
                style_plot(fig_fc, height=235, ytitle="Daily night orders")
                st.plotly_chart(fig_fc, width="stretch", config={"displayModeBar": False})

        with f2:
            with st.container(border=True):
                st.markdown('<div class="sec-title">Do Night Users Order More in Day?</div>', unsafe_allow_html=True)
                st.markdown('<div class="sec-sub">DiD = −0.053 (p=0.089) · RCT spillover p=0.275</div>', unsafe_allow_html=True)
                st.dataframe(data["b1"][["segment", "pre_day_orders_8wk", "post_day_orders_8wk", "post_night_orders_8wk"]], width="stretch", hide_index=True)
                st.markdown('<div class="sec-title" style="margin-top:0.65rem;">Weekly Forecast</div>', unsafe_allow_html=True)
                st.dataframe(data["b2_wk"][["week_label", "forecast_orders", "proj_cm_current_inr", "proj_cm_turnaround_inr"]], width="stretch", hide_index=True)

        st.markdown('<div class="gap"></div>', unsafe_allow_html=True)
        st.markdown('<div class="sec-title">Q1–Q12 Direct Results</div>', unsafe_allow_html=True)
        q2 = {r["city"]: r["net_gmv_inr"] for r in metrics["q02_net_gmv_by_city"]}
        q3 = metrics["q03_night_share"]
        q4 = {r["period"]: r["aov_gmv_inr"] for r in metrics["q04_aov"]}
        q5 = {r["period"]: r["on_time_pct"] for r in metrics["q05_on_time"]}
        q6 = {r["period"]: r["contribution_margin_per_order_inr"] for r in metrics["q06_contribution_margin"]}
        q7_top = metrics["q07_city_night_cm"][0]
        q8 = metrics["q08_night_repeat"]
        q9 = {r["period"]: r["refund_gmv_rate_pct"] for r in metrics["q09_refund_rate"]}
        q10, q11, q12 = metrics["q10_duplicates"], metrics["q11_utc_rows"], metrics["q12_experiment_sql"]

        q_cards = [
            ("Q1 · Delivered (16 wks)", f"{metrics['q01_cleaned_delivered_orders']:,}", "Cleaned unique", "pill-neu"),
            ("Q2 · Net GMV rank", f"BLR INR {q2['Bengaluru']/1e7:.2f}Cr", f"MUM {q2['Mumbai']/1e7:.2f} · GUR {q2['Gurugram']/1e7:.2f} · HYD {q2['Hyderabad']/1e7:.2f}", "pill-neu"),
            ("Q3 · Night share", f"{q3['night_order_share_pct']:.2f}%", f"{int(q3['night_orders']):,} of {int(q3['total_orders_since_launch']):,}", "pill-neu"),
            ("Q4 · AOV (Night | Day)", f"INR {q4['Night (00-04 IST)']:,.0f} | INR {q4['Day (04-24 IST)']:,.0f}", "−17.4% night", "pill-neu"),
            ("Q5 · On-time %", f"{q5['Night (00-04 IST)']:.1f}% | {q5['Day (04-24 IST)']:.1f}%", "15m vs 10m SLA", "pill-pos"),
            ("Q6 · CM / order", f"INR {q6['Night (00-04 IST)']:.2f} | INR {q6['Day (04-24 IST)']:.2f}", "Incl. 896 nights", "pill-neg"),
            ("Q7 · Worst city", f"{q7_top['city']}", f"INR {q7_top['cm_per_night_order_inr']:.2f}/ord", "pill-neg"),
            ("Q8 · Repeat rate (2+)", f"{q8['night_repeat_rate_pct']:.2f}%", f"{int(q8['repeat_night_customers']):,} / {int(q8['night_customers']):,}", "pill-pos"),
            ("Q9 · Refund rate", f"{q9['Night (00-04 IST)']:.2f}% | {q9['Day (04-24 IST)']:.2f}%", "1.5× at night", "pill-neg"),
            ("Q10 · Duplicates removed", f"{int(q10['duplicate_order_rows_removed']):,}", f"{int(q10['exact_full_row_dups']):,} exact + {int(q10['variant_format_dups']):,} var.", "pill-neu"),
            ("Q11 · UTC raw rows", f"{int(q11['utc_raw_rows']):,}", "12,071 flip if unfixed", "pill-neu"),
            ("Q12 · Experiment lift", f"+{q12['pct_lift_orders_per_user']:.2f}%", f"{q12['free_delivery_orders_per_user']:.4f} vs {q12['control_orders_per_user']:.4f}", "pill-pos"),
        ]
        for i in range(0, 12, 4):
            cols = st.columns(4, gap="medium")
            for c, (lbl, val, sub, cls) in zip(cols, q_cards[i:i+4]):
                c.markdown(q_tile(lbl, val, sub, cls), unsafe_allow_html=True)
            st.markdown('<div class="gap"></div>', unsafe_allow_html=True)

    # =========================================================================
    # PAGE 5: ASK THE DATA CHAT
    # =========================================================================
    elif page == "Ask the Data":
        st.markdown('<div class="top-row"><div><div class="page-title">Ask the Data</div><div class="page-sub">Instant verified answers from the cleaned warehouse (no API key needed)</div></div></div>', unsafe_allow_html=True)

        if "chat_history" not in st.session_state:
            st.session_state.chat_history = [
                ("assistant", "Ask about **novelty decay**, **4-week forecast**, **daytime orders**, **worst city/store**, **UTC shift**, **duplicates**, **repeat rate**, or **recommendation**.", None)
            ]

        quick = st.columns(4, gap="small")
        clicked = None
        for col, pr in zip(quick, ["Did free delivery have a novelty effect?", "What is the 4-week forecast?", "Do night users order more in the day?", "How many orders flip without UTC fix?"]):
            if col.button(pr, width="stretch"):
                clicked = pr

        user_q = st.chat_input("Ask a question...")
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
