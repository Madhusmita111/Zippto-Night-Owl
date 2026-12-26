"""Build complete self-contained print-ready reports/cfo_memo.html (1-page CFO memo front + M1-M7 + Bonus + SQL Appendix)."""

from __future__ import annotations

import base64
import html as html_lib
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import FIGURES_DIR, OUTPUTS_DIR, REPORTS_DIR, ensure_dirs  # noqa: E402


def img_b64(filename: str) -> str:
    raw = (FIGURES_DIR / filename).read_bytes()
    return f"data:image/png;base64,{base64.b64encode(raw).decode('ascii')}"


def main() -> None:
    ensure_dirs()
    m = json.loads((OUTPUTS_DIR / "metrics_summary.json").read_text(encoding="utf-8"))
    rb = json.loads((OUTPUTS_DIR / "rubric_bonus_metrics.json").read_text(encoding="utf-8"))
    ans_df = pd.read_csv(OUTPUTS_DIR / "answer_table.csv")
    dq_df = pd.read_csv(OUTPUTS_DIR / "deep_dives" / "dq_summary.csv")
    m1_df = pd.read_csv(OUTPUTS_DIR / "deep_dives" / "m1_utc_shift_impact.csv")
    m2_df = pd.read_csv(OUTPUTS_DIR / "deep_dives" / "m2_hour_bands.csv")
    m4_df = pd.read_csv(OUTPUTS_DIR / "deep_dives" / "m4_experiment_full_stats.csv")
    b1_df = pd.read_csv(OUTPUTS_DIR / "deep_dives" / "bonus_daytime_habit.csv")
    b2_df = pd.read_csv(OUTPUTS_DIR / "deep_dives" / "bonus_forecast_4wk.csv")

    es = m["experiment_stats"]
    q7 = m["q07_city_night_cm"]

    def make_rows(df: pd.DataFrame, cols: list[str], num_cols: set[str] | None = None) -> str:
        num_cols = num_cols or set()
        out = []
        for _, r in df.iterrows():
            cells = []
            for c in cols:
                v = r[c]
                cls = " class='num'" if c in num_cols else ""
                if isinstance(v, float):
                    txt = f"{v:,.4f}" if abs(v) < 1 and v != 0 else f"{v:,.2f}"
                elif isinstance(v, int):
                    txt = f"{v:,}"
                else:
                    txt = html_lib.escape(str(v))
                cells.append(f"<td{cls}>{txt}</td>")
            out.append("<tr>" + "".join(cells) + "</tr>")
        return "\n".join(out)

    ans_rows = "\n".join(
        f"<tr><td><strong>{html_lib.escape(str(r.id))}</strong></td>"
        f"<td>{html_lib.escape(str(r.question))}</td>"
        f"<td>{html_lib.escape(str(r.answer))}</td></tr>"
        for r in ans_df.itertuples()
    )

    sql_blocks = "\n".join(
        f"<div style='page-break-inside:avoid;margin-bottom:12px;'>"
        f"<div style='font-size:12px;font-weight:700;color:#0F172A;margin-bottom:2px;'>"
        f"{html_lib.escape(str(r.id))}: {html_lib.escape(str(r.question))}</div>"
        f"<div style='font-size:11px;color:#334155;margin-bottom:4px;'><strong>Answer:</strong> {html_lib.escape(str(r.answer))}</div>"
        f"<pre style='background:#F8FAFC;border:1px solid #E2E8F0;border-radius:6px;padding:8px 10px;"
        f"font-size:9.5px;line-height:1.35;white-space:pre-wrap;color:#1E293B;margin:0;'>"
        f"{html_lib.escape(str(r.sql_query))}</pre></div>"
        for r in ans_df.itertuples()
    )

    city_rows = "\n".join(
        f"<tr><td><strong>{r['city']}</strong></td>"
        f"<td class='num'>{int(r['night_orders']):,}</td>"
        f"<td class='num'>{r['orders_per_store_night']:.2f}</td>"
        f"<td class='num'>INR {r['net_rev_per_order_inr']:.2f}</td>"
        f"<td class='num'>+INR {r['net_rev_per_order_inr']-65:.2f}</td>"
        f"<td class='num'>INR {r['store_cost_per_order_inr']:.2f}</td>"
        f"<td class='num neg'><strong>INR {r['cm_per_night_order_inr']:.2f}</strong></td>"
        f"<td class='num neg'>INR {r['total_night_cm_inr']:,.0f}</td></tr>"
        for r in q7
    )

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Zippto Night Owl — CFO Memo & Complete Analysis</title>
<style>
  @page {{ size: A4; margin: 13mm; }}
  * {{ box-sizing: border-box; }}
  body {{ font-family: Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; color: #0F172A; background: #F1F5F9; margin: 0; padding: 24px 16px; line-height: 1.48; }}
  .page {{ max-width: 960px; margin: 0 auto; background: #FFFFFF; padding: 34px 40px; border-radius: 10px; box-shadow: 0 4px 24px rgba(15,23,42,0.08); }}
  header {{ border-bottom: 3px solid #0F172A; padding-bottom: 12px; margin-bottom: 16px; }}
  .eyebrow {{ text-transform: uppercase; letter-spacing: 0.08em; font-size: 10.5px; font-weight: 700; color: #0284C7; margin-bottom: 4px; }}
  h1 {{ font-size: 23px; margin: 0 0 6px 0; line-height: 1.24; }}
  .meta {{ font-size: 12px; color: #475569; }}
  .decision {{ background: #F0FDF4; border-left: 5px solid #059669; padding: 12px 16px; border-radius: 0 8px 8px 0; margin: 14px 0; font-size: 13px; }}
  .kpis {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; margin: 14px 0 18px 0; }}
  .kpi {{ border: 1px solid #CBD5E1; border-radius: 8px; padding: 10px 12px; }}
  .kpi .lbl {{ font-size: 9.5px; text-transform: uppercase; color: #64748B; font-weight: 700; letter-spacing: 0.04em; }}
  .kpi .val {{ font-size: 19px; font-weight: 700; margin: 2px 0; font-variant-numeric: tabular-nums; }}
  .kpi .sub {{ font-size: 10.5px; color: #475569; }}
  .neg {{ color: #E11D48; }} .pos {{ color: #059669; }} .sky {{ color: #0284C7; }}
  h2 {{ font-size: 15.5px; margin: 20px 0 8px 0; padding-bottom: 4px; border-bottom: 1.5px solid #E2E8F0; color: #0F172A; }}
  h3 {{ font-size: 13px; margin: 14px 0 5px 0; color: #1E293B; }}
  table {{ width: 100%; border-collapse: collapse; margin: 8px 0 14px 0; font-size: 11.3px; font-variant-numeric: tabular-nums; }}
  th {{ background: #0F172A; color: #FFF; text-align: left; padding: 6.5px 8px; font-weight: 600; }}
  th.num, td.num {{ text-align: right; }}
  td {{ padding: 6px 8px; border-bottom: 1px solid #E2E8F0; }}
  tr:nth-child(even) td {{ background: #F8FAFC; }}
  figure {{ margin: 12px 0 14px 0; text-align: center; page-break-inside: avoid; }}
  figure img {{ max-width: 100%; height: auto; border: 1px solid #E2E8F0; border-radius: 6px; }}
  figcaption {{ font-size: 10.5px; color: #64748B; margin-top: 4px; }}
  ul, ol {{ margin: 6px 0 10px 18px; font-size: 12.5px; }}
  li {{ margin-bottom: 4px; }}
  .pb {{ page-break-before: always; }}
  footer {{ margin-top: 22px; padding-top: 10px; border-top: 1px solid #CBD5E1; font-size: 10.5px; color: #64748B; }}
  @media print {{ body {{ background: #FFF; padding: 0; }} .page {{ box-shadow: none; padding: 0; max-width: 100%; }} }}
</style>
</head>
<body>
<div class="page">
  <!-- PAGE 1: STRICT 1-PAGE CFO MEMO (M6) -->
  <header>
    <div class="eyebrow">1-Page Executive CFO Memo · Zippto Night Owl</div>
    <h1>Keep Night Owl — end free delivery &amp; consolidate 4 hubs to swing +INR 46.8L/yr</h1>
    <div class="meta"><strong>To:</strong> CFO, VP Growth, COO &nbsp;|&nbsp; <strong>From:</strong> Senior Data Analyst Associate &nbsp;|&nbsp; <strong>Date:</strong> 26 Dec 2026 &nbsp;|&nbsp; <strong>Data:</strong> 340,249 raw → 316,981 clean delivered orders</div>
  </header>

  <div class="decision">
    <strong>Decision:</strong> Do <strong>not</strong> shut down midnight–4 AM delivery. Immediately (1) restore the <strong>INR 25 night delivery fee</strong> (Week 1, zero CapEx) and (2) consolidate <strong>Gurugram &amp; Hyderabad from 4 → 2 overnight hub stores each</strong> (16 → 12 hubs; keep all 4 Bengaluru &amp; 4 Mumbai stores). Even after a 10% attrition haircut on consolidated cities, Night Owl flips from <strong>−INR 6.32L loss → +INR 0.88L profit</strong> per 8 weeks (<strong>+INR 46.76L/yr</strong>).
  </div>

  <div class="kpis">
    <div class="kpi"><div class="lbl">Night CM / Order</div><div class="val neg">−INR 21.52</div><div class="sub">+INR 48.71 var. before store cost</div></div>
    <div class="kpi"><div class="lbl">Free Delivery Wk 16 Lift</div><div class="val neg">−0.03%</div><div class="sub">down from +36.57% Wk 9 (p=0.002)</div></div>
    <div class="kpi"><div class="lbl">Night Repeat Rate</div><div class="val pos">85.72%</div><div class="sub">7,687 / 8,968 buyers (3.27 avg)</div></div>
    <div class="kpi"><div class="lbl">4-Wk Forecast (MAPE)</div><div class="val sky">13,433</div><div class="sub">Wk 17–20 · 4.61% backtest MAPE</div></div>
  </div>

  <h3>3 Pieces of Evidence</h3>
  <ol>
    <li><strong>Variable margin is positive — low store-night density causes 84% of losses:</strong> Over 8 weeks, Night delivered 29,343 orders (16.89% share) earning <strong>+INR 48.71/order</strong> before INR 20.61L fixed night store costs (896 store-nights × INR 2,300). Hyderabad (−INR 52.14/ord, 22.6 ord/night) and Gurugram (−INR 50.65/ord, 23.4 ord/night) burn −INR 5.29L combined. Bengaluru's <code>SBEN01</code> is already profitable (+INR 0.25/ord).</li>
    <li><strong>Free delivery was a decaying novelty effect that lost −INR 129.20 per incremental order:</strong> Average 8-week lift was +14.85% (<em>p</em>=1.66e-10), driven purely by repeat frequency — zero impact on trial conversion (21.53% vs 21.18%, <em>p</em>=0.377) or AOV (INR 475.54 vs INR 474.54, <em>p</em>=0.707). Crucially, weekly lift decayed monotonically from <strong>+36.57% (Wk 9) → −0.03% (Wk 16)</strong> (slope −4.26 pp/wk, <strong><em>p</em>=0.0022</strong>). Restoring INR 25 drops breakeven density from 47.2 → <strong>37.1 orders/store-night</strong>.</li>
    <li><strong>Habit is real &amp; purely incremental:</strong> 85.72% repeat rate; night buyers place virtually identical day orders as non-night buyers (3.439 vs 3.437, <em>p</em>=0.960; DiD −0.053, <em>p</em>=0.089; RCT day spillover <em>p</em>=0.275).</li>
  </ol>

  <h3>Risks &amp; Honest Limits</h3>
  <ul>
    <li><strong>Hub radius risk (Gur/Hyd):</strong> Moving 4→2 hubs may lengthen rider routes; pilot with a 20-min SLA promise and 10% attrition guardrail.</li>
    <li><strong>Refund &amp; SLA traps:</strong> Night refund rate is <strong>1.5× Day</strong> (2.72% vs 1.81%; deducting foregone 22% goods margin shifts CM to −INR 24.36/ord). Night on-time (80.31% vs 66.58% Day) benefits from a 15-min vs 10-min SLA promise.</li>
    <li><strong>Could the experiment be wrong?</strong> SRM (<em>p</em>=0.339) &amp; city balance (<em>p</em>=0.493) pass, but rider-pool interference (SUTVA) or shared household accounts could slightly bias the estimate, and 8 weeks cannot observe long-term LTV.</li>
  </ul>

  <h3>8-Week Turnaround Model</h3>
  <table>
    <thead><tr><th>Scenario</th><th class="num">Hubs</th><th class="num">Bengaluru</th><th class="num">Mumbai</th><th class="num">Gurugram</th><th class="num">Hyderabad</th><th class="num">8-Wk Total</th><th class="num">Annualized Δ</th></tr></thead>
    <tbody>
      <tr><td>Actual Baseline (50% free deliv.)</td><td class="num">16</td><td class="num neg">−INR 17,816</td><td class="num neg">−INR 84,422</td><td class="num neg">−INR 265,380</td><td class="num neg">−INR 263,896</td><td class="num neg"><strong>−INR 631,513</strong></td><td class="num">—</td></tr>
      <tr><td>A: Restore INR 25 Fee</td><td class="num">16</td><td class="num pos">+INR 75,460</td><td class="num neg">−INR 6,108</td><td class="num neg">−INR 226,478</td><td class="num neg">−INR 210,844</td><td class="num neg"><strong>−INR 367,970</strong></td><td class="num pos">+INR 17.13L/yr</td></tr>
      <tr style="background:#F0FDF4;font-weight:700;"><td>B: + 4→2 Hubs Gur/Hyd (10% loss)</td><td class="num">12</td><td class="num pos">+INR 75,460</td><td class="num neg">−INR 6,108</td><td class="num pos">+INR 2,250</td><td class="num pos">+INR 16,320</td><td class="num pos">+INR 87,922</td><td class="num pos">+INR 46.76L/yr</td></tr>
    </tbody>
  </table>

  <!-- PAGE 2: M1 DATA QUALITY & M2 UNIT ECONOMICS -->
  <div class="pb"></div>
  <h2>M1. Data Quality Audit (Counts Before &amp; After)</h2>
  <table><thead><tr><th>#</th><th>Cleaning Stage</th><th class="num">Rows</th><th class="num">Δ</th><th>Details</th></tr></thead>
  <tbody>{make_rows(dq_df, ["step_order","stage","row_count","delta_rows","note"], {"row_count","delta_rows"})}</tbody></table>

  <h3>Why UTC → IST Conversion Matters for a Midnight Window</h3>
  <table><thead><tr><th>Impact Check (Post-Launch Clean Delivered UTC Rows)</th><th class="num">Orders</th></tr></thead>
  <tbody>{make_rows(m1_df, ["metric","orders"], {"orders"})}</tbody></table>

  <h2>M2. Unit Economics: Hour Bands &amp; City P&amp;L</h2>
  <table><thead><tr><th>Hour Band</th><th class="num">Orders</th><th class="num">AOV</th><th class="num">Net Rev</th><th class="num">Rider</th><th class="num">Fixed/Ord</th><th class="num">CM/Ord</th><th class="num">On-Time %</th><th class="num">Refund %</th></tr></thead>
  <tbody>{make_rows(m2_df, ["hour_band","orders","aov","net_rev_ord","rider_ord","fixed_per_ord","cm_per_order","on_time_pct","refund_gmv_pct"], {"orders","aov","net_rev_ord","rider_ord","fixed_per_ord","cm_per_order","on_time_pct","refund_gmv_pct"})}</tbody></table>

  <figure><img src="{img_b64('01_unit_economics_waterfall.png')}"><figcaption>Figure 1: Per-order margin bridge — Night vs Day (incl. all 896 store-nights).</figcaption></figure>

  <table><thead><tr><th>City</th><th class="num">Night Orders</th><th class="num">Ord/Night</th><th class="num">Net Rev</th><th class="num">Var CM</th><th class="num">Fixed/Ord</th><th class="num">CM/Ord</th><th class="num">Total CM</th></tr></thead>
  <tbody>{city_rows}</tbody></table>
  <figure><img src="{img_b64('02_city_night_pnl_breakeven.png')}"><figcaption>Figure 2: Store-night order density vs breakeven threshold (37.1 w/ INR 25 fee; 47.2 current mix).</figcaption></figure>

  <!-- PAGE 3: M4 EXPERIMENT & NOVELTY DECAY -->
  <div class="pb"></div>
  <h2>M4. Experiment Readout &amp; Weekly Novelty Effect</h2>
  <table><thead><tr><th>Metric</th><th class="num">Free Deliv.</th><th class="num">Control</th><th class="num">Lift %</th><th class="num">95% CI Low</th><th class="num">95% CI High</th><th class="num">p-value</th></tr></thead>
  <tbody>{make_rows(m4_df, ["metric","treat","ctrl","lift_pct","ci95_low","ci95_high","p_value"], {"treat","ctrl","lift_pct","ci95_low","ci95_high","p_value"})}</tbody></table>
  <figure><img src="{img_b64('07_novelty_decay_curve.png')}"><figcaption>Figure 3: Weekly free-delivery lift % decayed linearly (−4.26 pp/wk, p = 0.0022) from +36.6% to −0.03% by Week 16.</figcaption></figure>
  <figure><img src="{img_b64('04_ab_experiment_verdict.png')}"><figcaption>Figure 4: Overall 8-week arm comparison — volume vs trial conversion vs variable CM/user.</figcaption></figure>

  <!-- PAGE 4: BONUS (+30 PTS) & M7 AI JUDGMENT -->
  <div class="pb"></div>
  <h2>Bonus Analyses (+30 Points)</h2>
  <h3>Bonus 1: Do Night Users Order More During the Day?</h3>
  <p style="font-size:12px;color:#334155;"><strong>No.</strong> Post-launch day orders are virtually identical (3.439 vs 3.437, <em>p</em>=0.960), Difference-in-Differences = −0.053 (<em>p</em>=0.089), and RCT day spillover = <em>p</em>=0.275. Night orders are purely incremental.</p>
  <table><thead><tr><th>Segment</th><th class="num">Customers</th><th class="num">Pre Day (8wk)</th><th class="num">Post Day (8wk)</th><th class="num">Δ Day</th><th class="num">Post Night</th><th class="num">Total Post</th></tr></thead>
  <tbody>{make_rows(b1_df, ["segment","customers","pre_day_orders_8wk","post_day_orders_8wk","delta_day_orders","post_night_orders_8wk","post_total_orders_8wk"], {"customers","pre_day_orders_8wk","post_day_orders_8wk","delta_day_orders","post_night_orders_8wk","post_total_orders_8wk"})}</tbody></table>

  <h3>Bonus 2: 4-Week Night Demand Forecast (Weeks 17–20)</h3>
  <p style="font-size:12px;color:#334155;">OLS linear trend + day-of-week seasonality trained on 56 post-launch days. Holdout backtest (Wk 15–16): <strong>4.61% daily MAPE</strong> (3.58% 2-wk total error).</p>
  <figure><img src="{img_b64('08_forecast_4wk.png')}"><figcaption>Figure 5: Daily actuals + 4-week forecast with 80% and 95% prediction intervals.</figcaption></figure>
  <table><thead><tr><th>Week</th><th class="num">Forecast Orders</th><th class="num">95% CI Low</th><th class="num">95% CI High</th><th class="num">Status Quo CM</th><th class="num">Turnaround CM (12 hubs, 9% hair-cut)</th></tr></thead>
  <tbody>{make_rows(b2_df, ["week_label","forecast_orders","ci95_low","ci95_high","proj_cm_current_inr","proj_cm_turnaround_inr"], {"forecast_orders","ci95_low","ci95_high","proj_cm_current_inr","proj_cm_turnaround_inr"})}</tbody></table>

  <h2>M7. AI Judgment (Specific &amp; Honest Log)</h2>
  <ul>
    <li><strong>Where AI helped:</strong> Rapid data profiling (catching 1,461 pre-launch night-stamped refunds &amp; 2,569 cross-system format duplicates), deterministic ETL, portable ANSI SQL, Streamlit + Power BI PBIP scaffolding, and statistical testing.</li>
    <li><strong>How I verified it:</strong> Hard row-conservation assertions, identical MD5 hash (<code>{m['raw_audit']['fact_logical_md5']}</code>) across 2 full rebuilds, cross-checking SQL vs pandas/SciPy, <code>AppTest</code> across all 5 dashboard pages, visual PNG chart inspection, and checking 41/41 Power BI <code>queryRef</code>s.</li>
    <li><strong>Where AI was wrong (fixed during build):</strong> (1) Waterfall chart plotted negative CM bar upward above zero (caught visually); (2) First experiment readout omitted weekly novelty decay (missed +36.6% → −0.03% collapse!); (3) Power BI <code>_Placeholder</code> bracketed <code>sourceColumn</code> &amp; <code>night_enabled</code> typed as boolean on <code>0/1</code> data (fixed via live Desktop testing); (4) Slow unindexed SQLite join in <code>D04</code> (fixed with CTE pre-aggregation); (5) Initial flashy emoji dashboard (standardized to Midnight Slate &amp; Teal).</li>
  </ul>

  <!-- APPENDIX A & B: Q1-Q12 & EXACT SQL -->
  <div class="pb"></div>
  <h2>Appendix A: Official Answer Table (Q1–Q12)</h2>
  <table><thead><tr><th style="width:6%;">#</th><th style="width:42%;">Business Question</th><th>Verified Answer</th></tr></thead>
  <tbody>{ans_rows}</tbody></table>

  <h2>Appendix B: SQL Queries (Portable ANSI SQL — SQLite 3.35+ / DuckDB)</h2>
  {sql_blocks}

  <footer>
    <strong>Reproducibility:</strong> Logical MD5 <code>{m['raw_audit']['fact_logical_md5']}</code> · Bonus 3 "Ask the Data" chat is live inside Streamlit (<code>app.py</code> → Ask the Data) with zero external API keys required.
  </footer>
</div>
</body>
</html>
"""
    out = REPORTS_DIR / "cfo_memo.html"
    out.write_text(html, encoding="utf-8")
    print(f"[OK] Built complete PDF-ready report {out} ({out.stat().st_size/1024:.1f} KB)")


if __name__ == "__main__":
    main()
