# CFO Decision Memo — Zippto Night Owl (1 Page)

**To:** CFO, VP Growth, COO · **From:** Senior Data Analyst Associate · **Date:** 26 Dec 2026  
**Scope:** 16 weeks (`340,249` raw → **`316,981` clean delivered orders**); post-launch = `28 Sep – 22 Nov 2026 IST` (`173,726` orders)

## Decision
**Keep Night Owl live — do NOT shut it down.** Immediately:
1. **End the INR 0 free-delivery waiver** and restore the **INR 25 night fee** (Week 1, zero CapEx).
2. **Consolidate Gurugram & Hyderabad from 4 → 2 overnight hub stores each** (16 → 12 hubs; keep all 4 Bengaluru & 4 Mumbai stores).

Projected impact: flips Night Owl from **−INR 6,31,513 loss** to **+INR 87,922 profit** per 8 weeks even with a conservative 10% attrition haircut (**+INR 46.76L/yr annualized swing**).

## 3 Pieces of Evidence
1. **Variable margin is positive — fixed store density causes 84% of the loss.** Night orders lose **−INR 21.52/order** (`−INR 6.32L` total), but earn **+INR 48.71/order** *before* `INR 20,60,800` fixed store cost (`896` store-nights × `INR 2,300`). Hyderabad (`−INR 52.14/ord`, `22.6` ord/night) and Gurugram (`−INR 50.65/ord`, `23.4` ord/night) drive `−INR 5.29L` of the loss, while Bengaluru (`45.0` ord/night) is near breakeven (`SBEN01` is already profitable at `+INR 0.25/ord`).
2. **The free-delivery lift was a dying novelty effect that burned −INR 129.20 per incremental order.** Over 8 weeks it lifted orders/user **+14.85%** (`0.7467` vs `0.6501`, *p* = `1.66e-10`) with **no lift in trial conversion** (`21.53%` vs `21.18%`, *p* = `0.377`) or **AOV** (`INR 475.54` vs `INR 474.54`, *p* = `0.707`). Crucially, **weekly lift decayed from `+36.57%` in Wk 9 to `−0.03%` in Wk 16** (slope `−4.26 pp/wk`, ***p* = `0.0022`**). Removing the waiver loses near-zero steady-state demand while restoring `INR 24.73` variable CM/order.
3. **Habit is real and incremental — zero cannibalization.** **85.72%** of night buyers (`7,687 / 8,968`) placed 2+ night orders (`3.27` avg). Night orders do **not** cannibalize — or boost — day orders (RCT day diff *p* = `0.275`; DiD *p* = `0.089`; post day orders `3.439` vs `3.437`, *p* = `0.960`).

## Key Risks & Mitigations
- **Longer hub radius in Gur/Hyd:** Consolidating 4→2 stores may stretch delivery time past 15 min or increase rider cost; pilot for 2 weeks with a 10% order-loss guardrail and 20-min SLA promise.
- **High night refund rate (`2.72%` vs `1.81%` Day, 1.5×):** Deducting foregone 22% goods margin moves Night CM/order `−INR 21.52 → −INR 24.36`; audit late-night pick errors.
- **Could the experiment result be wrong?** Although SRM (*p* = `0.339`) and city balance (*p* = `0.493`) pass, **network/rider interference** (treated users consuming rider supply at 00–02 IST) or **shared household accounts** could slightly distort the point estimate, and 8 weeks cannot observe long-term LTV beyond Week 16.
- **SLA comparison trap:** Night on-time (`80.31%`) beats Day (`66.58%`) because Night carries a **15-min** promise (avg `12.51` min) vs Day's **10-min** promise (avg `9.12` min).

---

## M7 — AI Judgment (Honest Engineering Log)
- **Where AI helped:** Rapidly profiled all 340,249 raw rows (surfacing the `1,461` pre-launch night-stamped refund trap and `2,569` cross-system format-variant duplicates), scaffolded deterministic ETL assertions, portable ANSI SQL (`sql/12_questions.sql`), Plotly/Streamlit code, and TMSL/PBIR Power BI project generation.
- **How I verified it:** Enforced hard row-conservation & zero-orphan assertions, verified identical MD5 hash (`1eb03d553b9c397b91510ba29e1c81df`) across two full ETL rebuilds, cross-checked SQL answers against independent pandas/SciPy calculations, ran Streamlit `AppTest` across every page, visually inspected generated PNG charts with `read_file`, and validated all 41 Power BI `queryRef`s against `model.bim`.
- **Where AI was wrong (real catches fixed during this build):**
  1. **Waterfall bar direction bug:** AI plotted Night's final negative CM bar (`−INR 21.5`) going *upward* above zero — caught by visual inspection and fixed by anchoring `bottom = min(v, 0)`.
  2. **Missed novelty decay on first pass:** Initial experiment readout only reported the 8-week average lift (`+14.85%`); adding the mandatory weekly cut exposed the collapse from **`+36.6%` (Wk 9) → `−0.03%` (Wk 16)**, completely strengthening the CFO decision.
  3. **Power BI schema & type errors:** AI initially generated `_Measures._Placeholder` with a bracketed `sourceColumn` (`[_Placeholder]`) on a calculated partition (rejected by Power BI Desktop) and typed `dim_stores.night_enabled` (`0/1` integers) as `type logical` (causing 28 row errors) — both fixed after testing directly in Power BI Desktop.
  4. **Slow unindexed SQLite join (`D04`):** AI's first deep-dive query joined `dim_experiment` directly to `fact_orders_economics` through `SELECT DISTINCT` and timed out; rewriting it with a pre-aggregated CTE cut execution to `< 1 second`.
  5. **Design clutter:** First dashboard draft used excessive emojis and competing accent colors; standardized both Streamlit & Power BI onto one calm **Midnight Slate & Teal** system.

---

## Bonus Analyses Summary (+30 pts)
- **Bonus 1 — Do night users order more during the day?** **No.** Post-launch day orders: `3.439` (Night Adopters) vs `3.437` (Day-Only), *p* = `0.960`; pre→post DiD = `−0.053` (*p* = `0.089`); RCT day spillover *p* = `0.275`. Night orders are purely incremental (`6.711` vs `3.437` total 8-week orders).
- **Bonus 2 — 4-Week Night Demand Forecast (Weeks 17–20):** OLS linear trend + day-of-week seasonality (`56` post-launch days). **Holdout backtest (Wk 15–16): `4.61%` daily MAPE, `3.58%` 2-week total error.** Forecasts **`13,433` orders** (`3,436 → 3,281/wk`), drifting downward at `−1.053` ord/day as novelty fades — implying **`−INR 3.76L` 4-week loss** under status quo vs near-breakeven with hub consolidation + INR 25 fee.
- **Bonus 3 — "Ask the Data" Chat:** Built directly into Streamlit ([app.py](app.py) → `Ask the Data` tab) — works offline & on Streamlit Cloud with zero external API keys required.

*Supporting deep-dives, charts, Q1–Q12 Answer Table, and exact SQL live in `reports/cfo_memo.html` (PDF-ready) and `sql/12_questions.sql`.*
