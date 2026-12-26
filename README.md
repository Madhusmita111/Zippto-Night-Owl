# Zippto Night Owl — Are Late-Night Orders Making or Losing Money?

> **Executive Verdict:** Late-night orders (`00:00–04:00 IST`) lose **−INR 6,31,513 (−INR 21.52/order)** over the first 8 weeks, **yet generate +INR 48.71/order variable margin** *before* fixed night store costs (`INR 20.61L` across 896 store-nights). **Do NOT shut Night Owl down.** End the INR 0 free-delivery waiver (its lift was pure novelty that decayed from **`+36.6%` in Wk 9 → `−0.03%` in Wk 16**, *p* = `0.0022`) and consolidate **Gurugram & Hyderabad from 4 → 2 overnight hubs each** to swing **−INR 6.32L → +INR 0.88L per 8 weeks (+INR 46.76L/yr annualized)**, even after a 10% attrition haircut.

[![Python 3.10+](https://img.shields.io/badge/Python-3.10+-38BDF8?style=flat-square&logo=python&logoColor=white)](https://python.org)
[![SQL](https://img.shields.io/badge/SQL-SQLite%203.35%2B%20%2F%20DuckDB-34D399?style=flat-square)](sql/12_questions.sql)
[![Streamlit](https://img.shields.io/badge/Dashboard-Streamlit%20%2B%20Plotly-FB7185?style=flat-square&logo=streamlit&logoColor=white)](app.py)
[![Power BI](https://img.shields.io/badge/BI-Power%20BI%20PBIP-F5C282?style=flat-square&logo=powerbi&logoColor=white)](power_bi/ZipptoNightOwl.pbip)

---

## 🔗 Deliverables

| Deliverable | Link / Location | Access |
|---|---|---|
| **Live Dashboard (Streamlit + Plotly)** | [https://zippto-night-owl-da.streamlit.app](https://zippto-night-owl-da.streamlit.app) | Opens without login |
| **Power BI Project (`.pbip`)** | [`power_bi/ZipptoNightOwl.pbip`](power_bi/ZipptoNightOwl.pbip) (13 tables, 4 pages, 48 visuals, Midnight Slate theme) | Local Power BI Desktop / Publish to Web |
| **1-Page CFO Memo & Complete PDF Report** | [`reports/cfo_memo.md`](reports/cfo_memo.md) · [`reports/cfo_memo.html`](reports/cfo_memo.html) *(Ctrl+P → Save as PDF)* | Self-contained (`1.0 MB`, all charts & SQL embedded) |
| **Q1–Q12 Answer Table & SQL** | [`outputs/answer_table.md`](outputs/answer_table.md) · [`sql/12_questions.sql`](sql/12_questions.sql) · [`sql/deep_dives.sql`](sql/deep_dives.sql) | Portable ANSI SQL (SQLite 3.35+ / DuckDB) |
| **Analysis Notebook** | [`notebooks/zippto_night_owl_analysis.ipynb`](notebooks/zippto_night_owl_analysis.ipynb) | All 7 code cells verified error-free |

---

## 🏗️ System Architecture

```mermaid
flowchart LR
    subgraph Raw["1. Raw Datasets (Read-Only)"]
        O["orders.csv<br/>340,249 rows"]
        D["customers · stores · riders<br/>experiment_assignment"]
        C["cost_sheet.json<br/>cost_rider_by_hour.csv"]
    end

    subgraph ETL["2. Deterministic ETL (src/build_warehouse.py)"]
        N["Normalize<br/>• Explicit string schema<br/>• UTC→IST (+05:30) fix<br/>• 13→4 city aliases"]
        DD["Deduplicate & Link<br/>• Total sort key on order_id<br/>• Drop is_test=TRUE<br/>• Parent join for -R refunds"]
        SP["Store-Night Spine<br/>16 stores × 56 nights<br/>= 896 rows (INR 20.61L)"]
        QA["Hard QA Assertions<br/>Row conservation · PK unique<br/>0 orphan refunds · MD5 hash"]
    end

    subgraph Store["3. Warehouse & Exports"]
        DB["data/zippto.db<br/>(SQLite 3.35.5 indexed)"]
        PQ["data/parquet/*.parquet<br/>(ZSTD columnar, 15.3 MB)"]
        PBI["power_bi/data/*.csv<br/>(14 star-schema CSVs)"]
    end

    subgraph Analytics["4. SQL & Stats"]
        SQL["sql/12_questions.sql<br/>sql/deep_dives.sql"]
        STAT["SciPy Stats & Forecast<br/>Welch t-test · SRM · DiD<br/>OLS 4-wk forecast (4.61% MAPE)"]
    end

    subgraph UI["5. Presentation Layer"]
        ST["Streamlit App (app.py)<br/>5 pages · 4 filters · 6 KPIs<br/>+ Ask-the-Data chat"]
        PB["Power BI (.pbip)<br/>4 pages · 48 visuals<br/>33 DAX measures"]
        REP["CFO Memo & HTML/PDF<br/>1-page front + M1–M7<br/>+ Bonus + SQL Appendix"]
    end

    O --> N
    D --> N
    C --> N
    N --> DD --> SP --> QA
    QA --> DB
    QA --> PQ
    DB --> PBI
    DB --> SQL --> STAT
    PQ --> ST
    PBI --> PB
    STAT --> REP
    STAT --> ST
```

---

## 🧹 M1. Before & After Dataset Audit

### Raw → Clean Funnel (`340,249` → `316,981` delivered orders)

```mermaid
flowchart TD
    A["Raw orders.csv<br/>340,249 rows"] -->|"-3,702 duplicate order_id rows<br/>(1,133 exact + 2,569 format-variant)"| B["Unique rows<br/>336,547"]
    B -->|"-900 unique test orders<br/>(870 DELIV · 30 CANC · 0 REF)"| C["Non-test unique<br/>335,647"]
    C -->|"-8,661 CANCELLED<br/>(stored in clean_cancelled)"| D["Delivered + Refunded<br/>326,986"]
    D -->|"-10,005 REFUNDED (-R)<br/>(joined via parent order_id)"| E["Clean DELIVERED Orders<br/>316,981 ✓"]
```

### Every Planted Data Quality Issue & Exact Fix

| Issue | Before (Raw Data) | Rows Affected | Fix Applied | After (Clean Data) |
|---|---|---:|---|---|
| **Duplicate `order_id`s** | Cross-system duplicates (`app` IST + `legacy_pos` UTC) + exact duplicates | **3,702** (`1,133` exact + `2,569` format-variant) | Canonicalize first, then deterministic total sort key (`source_system`, `created_at_ist`, `city_raw`, `raw_row_num`); logged to `dup_audit` | **0** duplicate `order_id`s (`3,477` DELIV, `123` REF, `102` CANC, `17` test removed) |
| **Mixed UTC & IST timestamps** | `legacy_pos` stamped in ISO-8601 UTC (`...Z`); `app` stamped in `DD-MM-YYYY HH:MM` IST | **102,224** raw UTC rows (`30.04%`) | Strict explicit format parse + fixed `+05:30` IST shift (India has no DST); 0 parse failures | **100% IST** (`2026-08-03 06:00` → `2026-11-22 23:59`) |
| **City spelling drift** | **13 raw strings** (`Bombay`, `mumbai`, `bengaluru `, `Bangalore`, `BLR`, `Gurgaon`, `gurugram`, `hyderabad `, `Hyd`, + 4 clean) | **102,360** non-canonical rows | Explicit trimmed lowercase mapping dictionary; cross-checked 100% against `stores.csv` | **4 canonical cities** (`Bengaluru`, `Mumbai`, `Gurugram`, `Hyderabad`) |
| **Refund timestamp trap (`-R` rows)** | Negative GMV rows linked by `-R` suffix with offset timestamps (**1,461 stamped pre-launch at 00–04 IST!**) | **10,005** unique refunds (`10,128` raw) | **Never** filter refunds by their own `created_at`; `LEFT JOIN` via `REPLACE(order_id, '-R', '')` so refunds inherit parent date, city & night flag | **0 orphan refunds**; 100% linked to parent delivered order |
| **Test orders** | Internal QA orders flagged `is_test = TRUE` | **900** unique (`917` raw: `886` DELIV, `31` CANC) | Separated to `test_audit` before metric aggregation | **0** test orders in clean tables |
| **Zero-order store-nights** | Risk of dropping quiet store-nights in fixed-cost allocation | **16 stores × 56 nights = 896** | Built complete `CROSS JOIN` `night_store_spine` (`INR 2,300/store/night`) | **896** store-nights charged (`INR 20,60,800`; `0` empty nights) |

### Why UTC → IST Conversion Matters for a Midnight Window

If you forget to convert UTC (`legacy_pos`) to IST (`+05:30`), **`12,071` post-launch delivered orders** (41% of night volume!) flip between Night and Day:

| Check (Post-Launch Clean Delivered UTC Orders) | Orders |
|---|---:|
| UTC `legacy_pos` clean delivered orders (post-launch) | **51,866** |
| Correctly **Night** in IST, misread as **Day** in UTC | **8,769** |
| Correctly **Day** in IST, misread as **Night** in UTC | **3,302** |
| **Total misclassified if UTC not converted** | **12,071** |

*Reproducibility fingerprint:* `fact_orders_economics` logical MD5 = **`1eb03d553b9c397b91510ba29e1c81df`** (verified identical across two full ETL rebuilds).

---

## ✅ Q1–Q12 Official Answer Table

All portable ANSI SQL queries live in [`sql/12_questions.sql`](sql/12_questions.sql) (and printed in full in [`reports/cfo_memo.html`](reports/cfo_memo.html) Appendix B).

| # | Business Question | Verified Answer |
|---|---|---|
| **Q1** | Delivered orders after cleaning (all 16 weeks) | **316,981** delivered orders |
| **Q2** | Net GMV (GMV − refunds) by city since launch, ranked | **#1 Bengaluru:** INR 32,123,771.74 (33.8%) · **#2 Mumbai:** INR 29,164,027.49 (30.7%) · **#3 Gurugram:** INR 17,017,372.66 (17.9%) · **#4 Hyderabad:** INR 16,815,852.52 (17.7%) |
| **Q3** | Share of orders since launch that are night orders (%) | **16.89%** (29,343 of 173,726) |
| **Q4** | Average order value (GMV) of night and day orders | **Night:** INR 475.08 · **Day:** INR 575.30 *(17.4% smaller night basket)* |
| **Q5** | On-time % (delivered ≤ promised minutes) | **Night:** 80.31% *(15-min SLA)* · **Day:** 66.58% *(10-min SLA)* |
| **Q6** | Contribution margin per order (incl. 0-order store-nights) | **Night:** −INR 21.52 *(+INR 48.71 var. − INR 70.23 store fixed)* · **Day:** INR 97.17 *(0 zero-order nights of 896)* |
| **Q7** | City with most negative CM per night order | **Hyderabad:** −INR 52.14/order *(−INR 263,896 total; Gurugram: −INR 50.65/order & −INR 265,380 total)* |
| **Q8** | Night repeat rate (% with 2+ night orders) | **85.72%** (7,687 of 8,968 night customers; avg 3.27 orders) |
| **Q9** | Refund rate (refunded GMV as % of GMV) | **Night:** 2.72% *(4.62% of orders)* · **Day:** 1.81% *(2.99% of orders)* |
| **Q10** | Duplicate order rows removed | **3,702** duplicate `order_id` rows (`1,133` exact full-row + `2,569` format-variant) |
| **Q11** | Raw rows with timestamps stamped in UTC | **102,224** rows (`30.04%` of `340,249`; 100% `legacy_pos`) |
| **Q12** | Experiment: night orders/user (free deliv. vs control) & % lift | **Free delivery:** 0.7467 (`15,754 / 21,098`) · **Control:** 0.6501 (`13,589 / 20,902`) · **Lift: +14.85%** (*p* = `1.66e-10`) |

---

## 💰 M2. Unit Economics & Turnaround Model

### Hour-Band Margin Build-Up (Post-Launch)

| Hour Band (IST) | Orders | AOV (INR) | Var. CM / Ord (INR) | Fixed Store / Ord (INR) | **CM / Order (INR)** | On-Time % | Refund GMV % |
|---|---:|---:|---:|---:|---:|---:|---:|
| **00–04 Night** | 29,343 | INR 475.08 | +INR 48.71 | INR 70.23 | **−INR 21.52** | 80.31% | 2.72% |
| 06–12 Morning | 30,545 | INR 573.51 | +INR 97.61 | INR 0.00 | **+INR 97.61** | 66.46% | 1.88% |
| 12–18 Afternoon | 49,634 | INR 577.25 | +INR 98.42 | INR 0.00 | **+INR 98.42** | 66.91% | 1.79% |
| 18–22 Evening Peak | 49,548 | INR 574.40 | +INR 97.77 | INR 0.00 | **+INR 97.77** | 66.11% | 1.78% |
| 22–24 Late Eve | 14,656 | INR 575.48 | +INR 90.02 | INR 0.00 | **+INR 90.02** | 67.34% | 1.85% |

*(Hours `04:00–05:59 IST` have zero orders.)*

### 8-Week Turnaround Scenarios

| Scenario | Night Stores | Bengaluru | Mumbai | Gurugram | Hyderabad | **8-Wk Total CM** | **Annualized Δ** |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Actual Baseline** (50% free deliv.) | 16 | −INR 17,816 | −INR 84,422 | −INR 2,65,380 | −INR 2,63,896 | **−INR 6,31,513** | — |
| **A: Restore INR 25 Fee** | 16 | **+INR 75,460** | −INR 6,108 | −INR 2,26,478 | −INR 2,10,844 | **−INR 3,67,970** | **+INR 17.13L/yr** |
| **B: + 4→2 Hubs Gur/Hyd (10% loss)** | 12 | **+INR 75,460** | −INR 6,108 | **+INR 2,250** | **+INR 16,320** | **+INR 87,922** | **+INR 46.76L/yr** |

![Unit Economics Waterfall](outputs/figures/01_unit_economics_waterfall.png)
![Store-Night Utilization Heatmap](outputs/figures/05_store_utilization_heatmap.png)

---

## 🧪 M4. Experiment Readout & Novelty Decay

Randomization passed **SRM** (`χ² = 0.915`, ***p* = `0.339`**) and **city balance** (`χ² = 2.406`, ***p* = `0.493`**).

| Metric | Free Delivery (INR 0) | Control (INR 25) | Lift % | 95% CI (Abs. Δ) | *p*-value |
|---|---:|---:|---:|---|---:|
| Trial conversion (% ≥1 night ord) | 21.53% | 21.18% | +1.67% | `[−0.43, +1.14] pp` | `0.377` *(n.s.)* |
| Frequency among buyers (ord/buyer) | 3.4685 | 3.0703 | +12.97% | `[+0.33, +0.47]` | `2.17e-29` |
| ITT night orders / assigned user | 0.7467 | 0.6501 | **+14.85%** | `[+0.067, +0.126]` | `1.66e-10` |
| Night AOV (INR / order) | INR 475.54 | INR 474.54 | +0.21% | `[−INR 4.19, +INR 6.18]` | `0.707` *(n.s.)* |
| Variable CM / night order (INR) | INR 37.26 | INR 61.99 | **−39.89%** | `[−INR 25.86, −INR 23.59]` | `< 1e-300` |
| Variable CM / assigned user (INR) | INR 27.82 | INR 40.30 | **−30.96%** | `[−INR 14.16, −INR 10.80]` | `5.50e-48` |
| Day orders / user (spillover check) | 3.4539 | 3.4213 | +0.95% | `[−0.026, +0.091]` | `0.275` *(n.s.)* |

**Key discovery — weekly novelty collapse (`−4.26 pp/wk`, *p* = `0.0022`):** Free-delivery lift decayed from **`+36.57%` (Wk 9) → `+27.19%` (Wk 10) → `+12.05%` (Wk 11) → `−0.03%` (Wk 16)**. By Week 16, waiving INR 25 yielded **zero incremental orders**.

![Weekly Novelty Decay Curve](outputs/figures/07_novelty_decay_curve.png)

---

## ⭐ Bonus Analyses (+30 Points)

1. **Do night users order more during the day?** **No.** Post-launch day orders are virtually identical (`3.439` Night Adopters vs `3.437` Day-Only, *p* = `0.960`); pre→post DiD = `−0.053` (*p* = `0.089`); RCT day spillover *p* = `0.275`. Night orders are purely incremental (`6.711` vs `3.437` total).
2. **4-Week Night Demand Forecast (Weeks 17–20):** OLS linear trend + day-of-week seasonality (`56` post-launch days). **Holdout backtest (Wk 15–16): `4.61%` daily MAPE** (`3.58%` 2-week total error). Forecasts **`13,433` orders** (`3,436 → 3,281/wk`), drifting down `−1.053` ord/day as novelty fades.
3. **"Ask the Data" Chat:** Interactive natural-language query page built right into Streamlit (`app.py` → **`Ask the Data`**) — runs offline & on Streamlit Cloud with zero external API keys needed.

![4-Week Night Demand Forecast](outputs/figures/08_forecast_4wk.png)

---

## 🤖 M7. AI Judgment (Honest Build Log)

- **Where AI helped:** Rapidly profiled 340,249 raw rows (catching the `1,461` pre-launch night-stamped refunds & `2,569` cross-system format duplicates), scaffolded deterministic ETL assertions, portable ANSI SQL, Streamlit + Power BI PBIP definitions, and SciPy statistical tests.
- **How I verified it:** Enforced hard row-conservation & zero-orphan assertions, verified identical MD5 (`1eb03d553b9c397b91510ba29e1c81df`) across two full rebuilds, cross-checked SQL vs pandas/SciPy, ran Streamlit `AppTest` on every page, visually inspected generated PNG charts, and validated 48/48 Power BI `queryRef`s against `model.bim`.
- **Where AI was wrong (fixed during build):**
  1. **Waterfall bar direction:** Plotted negative CM (`−INR 21.5`) going *upward* above zero — caught visually and fixed.
  2. **Missed novelty decay on first pass:** Initial experiment readout reported only the 8-week average (`+14.85%`); adding the weekly cut uncovered the `+36.6% → −0.03%` collapse.
  3. **Power BI schema/type bugs:** Generated bracketed `sourceColumn: "[_Placeholder]"` on a calculated partition and typed `dim_stores.night_enabled` (`0/1`) as `type logical` — caught & fixed via live Power BI Desktop testing.
  4. **Slow SQLite join (`D04`):** Initial unindexed join via `SELECT DISTINCT` hung; fixed with a pre-aggregated CTE (`<1s`).
  5. **Design clutter:** Initial dashboard used competing accent colors and small text; unified onto **Midnight Slate & Teal** with enlarged typography.

---

## 📂 Repository Structure

```text
Zippto-Night-Owl/
├── app.py                              # Unified Midnight Slate Streamlit dashboard (5 pages + chat)
├── .streamlit/config.toml              # Locked dark theme config
├── requirements.txt                    # Python dependencies for local & Streamlit Cloud
├── power_bi/
│   ├── ZipptoNightOwl.pbip             # Openable Power BI Project (13 tables, 4 pages, 48 visuals)
│   ├── ZipptoNightOwl.SemanticModel/   # TMSL model.bim (star schema + 33 DAX measures)
│   ├── ZipptoNightOwl.Report/          # PBIR-Legacy report.json + Midnight Slate theme
│   ├── zippto_dark_theme.json          # Reusable Power BI theme JSON
│   ├── DAX_Measures.dax                # Copy-paste DAX reference
│   └── data/                           # 14 clean star-schema CSV exports
├── src/
│   ├── config.py                       # Paths, launch cutover, city map, cost loader
│   ├── build_warehouse.py              # Deterministic ETL -> SQLite + ZSTD Parquet + QA checks
│   ├── run_queries.py                  # Runs sql/12_questions.sql & deep_dives.sql + SciPy tests
│   ├── compute_bonus_and_rubric.py     # M1 UTC shift, M2 hour bands, M4 novelty, Bonus 1 & 2
│   ├── generate_charts.py              # Executive figures 01–06
│   ├── generate_bonus_charts.py        # Novelty decay (07) & 4-week forecast (08)
│   ├── export_powerbi.py               # Exports power_bi/data/*.csv
│   ├── build_powerbi_project.py        # Generates ZipptoNightOwl.pbip
│   └── build_html_report.py            # Generates self-contained reports/cfo_memo.html
├── sql/
│   ├── 12_questions.sql                # Portable ANSI SQL for Q1–Q12 (SQLite 3.35+ / DuckDB)
│   └── deep_dives.sql                  # Hourly, weekly, store P&L, RCT city cuts, promos
├── data/parquet/                       # Compact ZSTD Parquet exports (~15.3 MB)
├── outputs/                            # answer_table.md/.csv, metrics JSON, deep_dives/, figures/
├── notebooks/zippto_night_owl_analysis.ipynb
├── reports/                            # 1-page cfo_memo.md + PDF-ready cfo_memo.html
└── SUBMISSION.md                       # 559-char 3-line summary + submission checklist
```

---

## 🚀 Run Locally

```bash
pip install -r requirements.txt

python src/build_warehouse.py          # 1. Deterministic ETL -> SQLite + ZSTD Parquet
python src/run_queries.py              # 2. Q1-Q12 SQL + deep dives + experiment stats
python src/compute_bonus_and_rubric.py # 3. UTC shift, hour bands, novelty decay, 4-wk forecast
python src/generate_charts.py          # 4. Charts 01-06
python src/generate_bonus_charts.py    # 5. Charts 07-08
python src/export_powerbi.py           # 6. Power BI star-schema CSVs
python src/build_powerbi_project.py    # 7. Power BI .pbip project
python src/build_html_report.py        # 8. Self-contained CFO memo PDF-ready HTML

streamlit run app.py                   # 9. Launch live dashboard
```

*Engine note:* Windows Application Control blocked DuckDB's unsigned native DLL (`_duckdb.pyd`) on the build workstation, so local execution runs deterministically on Python stdlib **SQLite 3.35.5 + ZSTD Apache Parquet** (`pyarrow`), while all SQL in `sql/12_questions.sql` and `sql/deep_dives.sql` is portable ANSI SQL compatible with **both SQLite and DuckDB**.
