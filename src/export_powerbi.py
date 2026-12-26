"""Export clean star-schema CSVs for Power BI Desktop (incl. hour_band, novelty & forecast)."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import DB_PATH, OUTPUTS_DIR, ROOT_DIR  # noqa: E402

PBI_DATA = ROOT_DIR / "power_bi" / "data"
DD_DIR = OUTPUTS_DIR / "deep_dives"


def hour_band_label(hour: int) -> str:
    if 0 <= hour < 4:
        return "00-04 Night"
    if 4 <= hour < 6:
        return "04-06 Closed"
    if 6 <= hour < 12:
        return "06-12 Morning"
    if 12 <= hour < 18:
        return "12-18 Afternoon"
    if 18 <= hour < 22:
        return "18-22 Evening Peak"
    return "22-24 Late Eve"


def main() -> None:
    PBI_DATA.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(DB_PATH))
    try:
        fact = pd.read_sql_query("""
            SELECT
                order_id,
                customer_id,
                store_id,
                city,
                order_date_ist,
                order_hour_ist,
                is_night,
                period_label,
                since_launch,
                week_num,
                promo_code,
                promised_minutes,
                delivered_minutes,
                is_on_time,
                is_refunded,
                ROUND(gmv, 2) AS gmv,
                ROUND(discount, 2) AS discount,
                ROUND(delivery_fee, 2) AS delivery_fee,
                ROUND(refund_gmv, 2) AS refund_gmv,
                ROUND(net_gmv, 2) AS net_gmv,
                ROUND(net_revenue_inr, 2) AS net_revenue_inr,
                ROUND(rider_cost_inr, 2) AS rider_cost_inr,
                ROUND(packaging_cost_inr, 2) AS packaging_cost_inr,
                ROUND(cm_before_store_cost_inr, 4) AS cm_before_store_cost_inr
            FROM fact_orders_economics
            ORDER BY order_id
        """, con)
        fact["promo_code"] = fact["promo_code"].fillna("NO_PROMO")
        fact["hour_band"] = fact["order_hour_ist"].map(hour_band_label)
        fact.to_csv(PBI_DATA / "fact_orders_economics.csv", index=False)

        spine = pd.read_sql_query("""
            SELECT
                store_id,
                city,
                night_date_ist AS date_key,
                week_num,
                night_orders,
                is_zero_order_night,
                fixed_store_cost_inr
            FROM night_store_spine
            ORDER BY city, store_id, night_date_ist
        """, con)
        spine.to_csv(PBI_DATA / "night_store_spine.csv", index=False)

        dates = pd.date_range("2026-08-03", "2026-11-22", freq="D")
        week_nums = (dates - pd.Timestamp("2026-08-03")).days // 7 + 1
        dim_date = pd.DataFrame({
            "date_key": dates.strftime("%Y-%m-%d"),
            "year": dates.year,
            "month_num": dates.month,
            "month_name": dates.strftime("%b %Y"),
            "day_name": dates.strftime("%a"),
            "is_weekend": (dates.dayofweek >= 5).astype(int),
            "week_num": week_nums,
            "week_label": [f"Wk {w:02d}" for w in week_nums],
            "since_launch": (dates >= pd.Timestamp("2026-09-28")).astype(int),
        })
        dim_date.to_csv(PBI_DATA / "dim_date.csv", index=False)

        pd.read_sql_query("SELECT store_id, city, night_enabled FROM dim_stores ORDER BY store_id", con).to_csv(
            PBI_DATA / "dim_stores.csv", index=False
        )
        pd.DataFrame({"city": ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]}).to_csv(
            PBI_DATA / "dim_city.csv", index=False
        )
        pd.read_sql_query("""
            SELECT e.customer_id, c.city, e.experiment_group, e.assigned_at
            FROM dim_experiment e
            JOIN dim_customers c ON e.customer_id = c.customer_id
            ORDER BY e.customer_id
        """, con).to_csv(PBI_DATA / "dim_experiment.csv", index=False)
        pd.read_sql_query("SELECT hour, rider_cost_per_order FROM dim_rider_cost ORDER BY hour", con).to_csv(
            PBI_DATA / "dim_rider_cost.csv", index=False
        )
        pd.read_sql_query("SELECT * FROM dq_summary ORDER BY step_order", con).to_csv(
            PBI_DATA / "dq_summary.csv", index=False
        )
        pd.read_sql_query("SELECT * FROM raw_audit_metrics", con).to_csv(
            PBI_DATA / "raw_audit_metrics.csv", index=False
        )
    finally:
        con.close()

    pd.read_csv(OUTPUTS_DIR / "answer_table.csv")[["id", "question", "answer"]].to_csv(
        PBI_DATA / "q1_q12_answers.csv", index=False
    )
    # Bonus & rubric tables for Power BI visuals
    pd.read_csv(DD_DIR / "m4_experiment_weekly_novelty.csv").to_csv(
        PBI_DATA / "experiment_weekly_novelty.csv", index=False
    )
    pd.read_csv(DD_DIR / "bonus_forecast_4wk.csv").to_csv(
        PBI_DATA / "forecast_4wk.csv", index=False
    )
    pd.read_csv(DD_DIR / "m2_hour_bands.csv").to_csv(
        PBI_DATA / "hour_bands_summary.csv", index=False
    )
    pd.read_csv(DD_DIR / "bonus_daytime_habit.csv").to_csv(
        PBI_DATA / "daytime_habit.csv", index=False
    )

    print(f"[OK] Exported {len(list(PBI_DATA.glob('*.csv')))} Power BI CSVs to {PBI_DATA}")


if __name__ == "__main__":
    main()
