# Power BI Desktop Build Guide — Zippto Night Owl (~15 Minutes)

Everything is pre-cleaned and exported as a **star schema** in `power_bi/data/` — zero messy Power Query steps needed.

---

## Step 1: Import CSVs & Apply Dark Bento Theme (3 min)
1. Open **Power BI Desktop** → **Get Data → Text/CSV** and load all CSVs from `e:\Zippto-Night-Owl\power_bi\data\`:
   - `fact_orders_economics.csv` (316,981 rows)
   - `night_store_spine.csv` (896 rows)
   - `dim_date.csv` (112 rows) — right-click → **Mark as date table** (`date_key`)
   - `dim_city.csv` (4 rows)
   - `dim_stores.csv` (28 rows)
   - `dim_experiment.csv` (42,000 rows)
   - `dq_summary.csv` (6 rows)
   - `raw_audit_metrics.csv` (1 row)
   - `q1_q12_answers.csv` (12 rows)
2. Apply the dark bento theme: **View → Themes → Browse for themes → `power_bi/zippto_dark_theme.json`**.

---

## Step 2: Star-Schema Relationships (2 min)
Create these exact **Many-to-One (`*:1`), Single-direction** relationships in **Model View** (use `dim_city` and `dim_date` so slicers filter both `fact_orders_economics` and `night_store_spine` cleanly with zero ambiguity!):

```mermaid
flowchart TD
    D["dim_date (date_key)"] -->|"1 : *"| F["fact_orders_economics"]
    D -->|"1 : *"| S["night_store_spine"]
    C["dim_city (city)"] -->|"1 : *"| F
    C -->|"1 : *"| S
    E["dim_experiment (customer_id)"] -->|"1 : *"| F
    ST["dim_stores (store_id)"] -->|"1 : *"| F
    ST -->|"1 : *"| S
```

- `dim_date[date_key]` → `fact_orders_economics[order_date_ist]` (`1:*`, Single)
- `dim_date[date_key]` → `night_store_spine[date_key]` (`1:*`, Single)
- `dim_city[city]` → `fact_orders_economics[city]` (`1:*`, Single)
- `dim_city[city]` → `night_store_spine[city]` (`1:*`, Single)
- `dim_experiment[customer_id]` → `fact_orders_economics[customer_id]` (`1:*`, Single)
- `dim_stores[store_id]` → `fact_orders_economics[store_id]` (`1:*`, Single)
- `dim_stores[store_id]` → `night_store_spine[store_id]` (`1:*`, Single)

*(Note: Power BI only allows 1 active path between `dim_stores`/`dim_city` — keep `dim_city` active to `fact` & `spine`, and leave `dim_stores` as an attribute table if Power BI flags ambiguity!)*

---

## Step 3: Paste DAX Measures (2 min)
- **Home → Enter Data** → name the table `_Measures` (leave empty).
- Copy measures from `power_bi/DAX_Measures.dax` into `_Measures` (format `%` measures as Percentage `0.00%`, `₹` measures as Currency `₹#,##0.00`).

---

## Step 4: Build the 4 Clean Dark Bento Pages (8 min)

Canvas size: **16:9 (1280 × 720)**. Add clean left nav buttons (`Page Navigator`) + only **2 slicers**: `dim_city[city]` and `dim_date[week_label]` (filter page-level `since_launch = 1` where needed).

### Page 1 — `Overview` (inspired by Teamify + Dwison)
- **Top row (4 KPI Cards):** `Net GMV Since Launch` · `Night Orders` (+ `Night Share %`) · `Night CM per Order` · `Night Repeat Rate %`
- **Middle-left:** **Donut Chart** — `dim_city[city]` vs `Net GMV Since Launch` (center label total GMV)
- **Middle-center:** **Clustered Column Chart** — `dim_city[city]` vs `Night CM per Order` (rounded corners, coral `#F28B6D`)
- **Right panel:** Compact **Key Findings** card (5 short bullets: Keep Night Owl, End free delivery ₹−129/inc ord, Consolidate Gur/Hyd hubs, 85.7% repeat, 15m vs 10m SLA caveat)
- **Bottom full-width:** **Line and Clustered Column / Dual-axis Line Chart** — `dim_date[week_label]` vs `Night Orders` (sky `#5CC8E8`) + `Night CM per Order` (coral `#F28B6D`)

### Page 2 — `Cities & Stores`
- **Top-left:** **Clustered Bar Chart** — `dim_city[city]` vs `Orders per Store-Night` (add constant line at `37.1` = breakeven w/ ₹25 fee!)
- **Top-right:** **Column Chart** — `fact_orders_economics[order_hour_ist]` vs `Orders Since Launch` (highlight hours `0–3` in coral `#F28B6D`)
- **Bottom full-width:** **Matrix Visual (Heatmap)** — Rows: `dim_city[city]`, `store_id` | Columns: `week_label` | Values: `night_orders` (conditional background gradient: `#4B2A28` → `#262A34` → `#22543D`)

### Page 3 — `Experiment`
- **Top row (4 KPI Cards):** `Free Delivery Night Orders/User` (`0.7467`) · `Control Night Orders/User` (`0.6501`) · `Experiment Lift %` (`+14.85%`) · `Experiment Var CM per User` (`₹27.82` vs `₹40.30`)
- **Middle-left:** **Clustered Column Chart** — `experiment_group` vs `Orders per User` & `Experiment Var CM per User`
- **Middle-right:** **Clustered Column Chart** — `dim_city[city]` × `experiment_group` vs `Experiment Var CM per User`
- **Bottom:** Clean summary table by City × Experiment Group

### Page 4 — `Q1–Q12 Results`
- **12 clean Multi-Row / New Card visuals** (3×4 grid) — displaying `Q1` through `Q12` directly (**no SQL on the dashboard!** SQL lives in `sql/12_questions.sql` and `reports/cfo_memo.html` Appendix B)
- Bottom visual: **`dq_summary`** compact 6-row cleaning funnel table (`340,249 → 316,981`)

---

## Step 5: Verify Every Number Before Publishing
| Check | Expected Value |
|---|---|
| `Delivered Orders (All 16 Wks)` | `316,981` |
| `Net GMV Since Launch` | `₹95,121,024` (`BLR #1`, `MUM #2`, `GUR #3`, `HYD #4`) |
| `Night Share %` | `16.89%` (`29,343` / `173,726`) |
| `Night AOV` / `Day AOV` | `₹475.08` / `₹575.30` |
| `Night On-Time %` / `Day On-Time %` | `80.31%` / `66.58%` |
| `Night CM per Order` / `Day CM per Order` | `₹−21.52` / `₹97.17` |
| Worst City (`Night CM per Order`) | `Hyderabad` (`₹−52.14`) |
| `Night Repeat Rate %` | `85.72%` (`7,687` / `8,968`) |
| `Night Refund Rate %` / `Day Refund Rate %` | `2.72%` / `1.81%` |
| `Duplicate Rows Removed` / `UTC Raw Rows` | `3,702` / `102,224` |
| `Experiment Lift %` | `+14.85%` (`0.7467` vs `0.6501`) |

---

## Step 6: Publish & Test the No-Login Requirement!
1. **Publish** `.pbix` to **Power BI Service** → open report → **File → Embed report → Publish to web (public)** → copy public URL.
2. **CRITICAL:** Open that URL in an **Incognito / private window**. If it loads with zero sign-in prompt, you're golden!
3. *(If your org/college Microsoft tenant blocks "Publish to web", deploy the already-built `app.py` to `share.streamlit.io` in 2 minutes as your guaranteed no-login submission link.)*
