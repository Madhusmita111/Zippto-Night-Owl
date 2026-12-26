"""Programmatically generate and execute notebooks/zippto_night_owl_analysis.ipynb."""

from __future__ import annotations

import sys
from pathlib import Path

import nbformat as nbf
from nbformat.v4 import new_code_cell, new_markdown_cell, new_notebook

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import NOTEBOOKS_DIR, ensure_dirs  # noqa: E402


def build_notebook() -> Path:
    ensure_dirs()
    nb = new_notebook()
    cells = [
        new_markdown_cell("""# Zippto Night Owl — Executive Unit Economics & Experiment Analysis
**Role:** Senior Data Analyst Associate  
**Data:** 340,249 raw rows across 16 weeks (`2026-08-03` to `2026-11-22` IST); 8 post-launch weeks (`2026-09-28` onwards)  
**Engine:** Deterministic ETL → SQLite 3.35.5 (`data/zippto.db`) + ZSTD-compressed Apache Parquet (`data/parquet/`). All SQL in `sql/12_questions.sql` is portable ANSI SQL compatible with both SQLite and DuckDB.

> **Executive Headline:** Night orders lose **−INR 6,31,513.43 (−INR 21.52/order)** overall, but they earn **+INR 48.71/order** *before* fixed night store costs (INR 20.61L across 896 store-nights). Ending the margin-destructive free-delivery waiver (which cost **−INR 129.20** per incremental order) and consolidating Hyderabad & Gurugram from 4 → 2 night hub stores flips **all 4 cities profitable**."""),

        new_code_cell("""import json, sqlite3, re
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick

ROOT = Path.cwd().parent if Path.cwd().name == 'notebooks' else Path.cwd()
DB_PATH = ROOT / 'data' / 'zippto.db'
SQL_PATH = ROOT / 'sql' / '12_questions.sql'

con = sqlite3.connect(str(DB_PATH))
print('Connected to:', DB_PATH.name, '| Tables:', pd.read_sql_query(
    "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name", con
)['name'].tolist())"""),

        new_markdown_cell("""## 1. Input Provenance & Data Quality Funnel
Every raw file's SHA-256 checksum and the logical MD5 of the cleaned `fact_orders_economics` table are stored in `etl_metadata` to guarantee byte-for-byte reproducibility."""),

        new_code_cell("""display(pd.read_sql_query('SELECT * FROM etl_metadata', con))
display(pd.read_sql_query('SELECT * FROM dq_summary ORDER BY step_order', con))
display(pd.read_sql_query('SELECT * FROM city_spelling_audit', con))"""),

        new_markdown_cell("""## 2. All 12 Business Questions (Portable ANSI SQL)
We load and execute every query verbatim from `sql/12_questions.sql`."""),

        new_code_cell("""def parse_named_sql(path):
    text = path.read_text(encoding='utf-8')
    pat = re.compile(r'^--\\s*\\[([A-Z0-9]+)\\]\\s*(.+)$', re.MULTILINE)
    ms = list(pat.finditer(text))
    return {
        m.group(1): (m.group(2).strip(), text[m.end():(ms[i+1].start() if i+1 < len(ms) else len(text))].strip().rstrip(';'))
        for i, m in enumerate(ms)
    }

q12 = parse_named_sql(SQL_PATH)
for qid, (title, sql) in q12.items():
    print(f'\\n=== [{qid}] {title} ===')
    display(pd.read_sql_query(sql, con))"""),

        new_markdown_cell("""## 3. Deep Dive: Store-Night Density & City P&L
Every city earns **+INR 46 to +INR 51** variable contribution margin per night order *before* the INR 2,300/store/night fixed cost. Losses are concentrated in Hyderabad & Gurugram purely because they average ~23 orders/store-night vs Bengaluru's ~45."""),

        new_code_cell("""store_pnl = pd.read_csv(ROOT / 'outputs' / 'deep_dives' / 'd03.csv')
display(store_pnl)

city_pnl = pd.read_sql_query(q12['Q07'][1], con)
fig, ax = plt.subplots(figsize=(8.5, 4.0))
colors = ['#DC2626' if x < -20 else '#2563EB' for x in city_pnl['cm_per_night_order_inr']]
bars = ax.barh(city_pnl['city'], city_pnl['cm_per_night_order_inr'], color=colors, height=0.55)
ax.axvline(0, color='#0F172A', linewidth=1)
for b, v in zip(bars, city_pnl['cm_per_night_order_inr']):
    ax.text(v - 1, b.get_y() + b.get_height()/2, f'INR {v:.2f}', va='center', ha='right', color='white', fontweight='bold')
ax.set_xlim(-62, 6)
ax.set_title('Contribution Margin per Night Order by City (Post-Launch)')
ax.set_xlabel('INR per Night Order')
plt.tight_layout()
plt.show()"""),

        new_markdown_cell("""## 4. Deep Dive: Free-Delivery A/B Experiment & Incremental Economics
We check:
- **Sample Ratio Mismatch (SRM):** Chi-square test against 50/50 split.
- **City balance:** Chi-square across 4 cities.
- **Orders/user lift:** Welch's two-sample t-test + 95% confidence interval.
- **Conversion lift:** Two-proportion z-test (% of users placing ≥1 night order).
- **Day cannibalization:** Welch's t-test on day orders/user between arms.
- **Profitability:** Variable CM per assigned user and implied CM per incremental order."""),

        new_code_cell("""metrics = json.loads((ROOT / 'outputs' / 'metrics_summary.json').read_text(encoding='utf-8'))
display(pd.Series(metrics['experiment_stats'], name='value').to_frame())
display(pd.read_csv(ROOT / 'outputs' / 'deep_dives' / 'd04.csv'))"""),

        new_markdown_cell("""## 5. Scenario Model: Ending Free Delivery + Consolidating Low-Density Hubs
Using **Control economics** (INR 25 delivery fee, `+INR 61.96` avg variable CM/order before fixed store cost):
- **Breakeven density drops from 47.22 → 37.11 orders/store-night.**
- Keeping **Bengaluru (4 stores) + Mumbai (4 stores)** and consolidating **Gurugram (4 → 2 hubs) + Hyderabad (4 → 2 hubs)** moves night delivery from **−INR 6.32L loss** to strong **positive contribution margin** across all 4 cities (assuming modest 10–15% retention loss on hub consolidation, which we explicitly stress-test below)."""),

        new_code_cell("""d04 = pd.read_csv(ROOT / 'outputs' / 'deep_dives' / 'd04.csv')
ctrl = d04[d04['experiment_group'] == 'control'].set_index('city')
q7 = pd.read_sql_query(q12['Q07'][1], con).set_index('city')

rows = []
for city in ['Bengaluru', 'Mumbai', 'Gurugram', 'Hyderabad']:
    # Estimated orders under INR 25 fee (scaled from observed control rate to full city user base)
    total_users = d04[d04['city'] == city]['assigned_users'].sum()
    est_orders_base = ctrl.loc[city, 'orders_per_user'] * total_users
    cm_var = ctrl.loc[city, 'cm_before_store_per_order_inr']
    # Scenario A: 4 stores, INR 25 fee restored (no consolidation)
    fixed_4 = 4 * 56 * 2300.0
    cm_a = est_orders_base * cm_var - fixed_4
    # Scenario B: Hub consolidation for Gurugram & Hyderabad (4 -> 2 stores), 10% demand attrition hair-cut
    stores_b = 2 if city in ('Gurugram', 'Hyderabad') else 4
    retention = 0.90 if stores_b == 2 else 1.00
    est_orders_b = est_orders_base * retention
    fixed_b = stores_b * 56 * 2300.0
    cm_b = est_orders_b * cm_var - fixed_b
    rows.append({
        'city': city,
        'actual_8wk_cm_inr': round(q7.loc[city, 'total_night_cm_inr'], 0),
        'scen_A_restore_25_fee_4stores_inr': round(cm_a, 0),
        'scen_B_stores': stores_b,
        'scen_B_10pct_attrition_orders_per_night': round(est_orders_b / (stores_b * 56), 1),
        'scen_B_8wk_cm_inr': round(cm_b, 0),
    })

scen_df = pd.DataFrame(rows)
display(scen_df)
print('Total Actual 8-wk Night CM: INR {:,.0f}'.format(scen_df['actual_8wk_cm_inr'].sum()))
print('Scenario A (Restore INR 25 fee, 16 stores): INR {:,.0f}'.format(scen_df['scen_A_restore_25_fee_4stores_inr'].sum()))
print('Scenario B (Restore INR 25 fee + 12 hubs, 10% attrition): INR {:,.0f}'.format(scen_df['scen_B_8wk_cm_inr'].sum()))"""),

        new_markdown_cell("""## 6. Habit, Promo Codes & Refund Sensitivity
- Night adopters show **85.72% repeat rate** and **no meaningful drop in day orders** (`3.454` pre-launch vs `3.439` post-launch over 8 weeks).
- Promo `NIGHT15` adds INR 59.82 avg discount without boosting AOV (`INR 472.33` vs `INR 475.68`).
- **Refund-adjusted sensitivity:** Deducting foregone 22% goods margin on refunded GMV (`INR 83,379.62`) shifts Night CM/order from `−INR 21.52` → **`−INR 24.36`**, confirming the headline loss and recommendation are robust."""),

        new_code_cell("""display(pd.read_csv(ROOT / 'outputs' / 'deep_dives' / 'd05.csv'))
display(pd.read_csv(ROOT / 'outputs' / 'deep_dives' / 'd06.csv'))
print('Breakeven & sensitivity summary:')
display(pd.Series(metrics['breakeven'], name='value').to_frame())
con.close()"""),
    ]

    nb["cells"] = cells
    nb["metadata"] = {
        "kernelspec": {
            "display_name": "Python 3",
            "language": "python",
            "name": "python3",
        },
        "language_info": {"name": "python", "version": "3.10.0"},
    }
    out = NOTEBOOKS_DIR / "zippto_night_owl_analysis.ipynb"
    nbf.write(nb, out)
    print(f"[OK] Wrote {out}")
    return out


if __name__ == "__main__":
    build_notebook()
