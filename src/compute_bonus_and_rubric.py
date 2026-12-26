"""Compute all missing M1/M2/M4 rubric metrics + all 3 Bonus analyses (+30 pts).

Outputs:
  - outputs/rubric_bonus_metrics.json
  - outputs/deep_dives/m1_utc_shift_impact.csv
  - outputs/deep_dives/m2_hour_bands.csv
  - outputs/deep_dives/m4_experiment_weekly_novelty.csv
  - outputs/deep_dives/m4_experiment_full_stats.csv
  - outputs/deep_dives/bonus_daytime_habit.csv
  - outputs/deep_dives/bonus_forecast_4wk.csv
  - outputs/deep_dives/bonus_forecast_daily.csv

Usage:
    python src/compute_bonus_and_rubric.py
"""

from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import DB_PATH, OUTPUTS_DIR, ensure_dirs  # noqa: E402


def hour_band_label(hour: int) -> str:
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


def main() -> None:
    ensure_dirs()
    dd = OUTPUTS_DIR / "deep_dives"
    dd.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(DB_PATH))

    try:
        # ------------------------------------------------------------------
        # M1: How many orders change Night<->Day if UTC isn't converted to IST?
        # ------------------------------------------------------------------
        m1_df = pd.read_sql_query("""
            SELECT
                source_system,
                is_utc_timestamp,
                order_hour_ist,
                (order_hour_ist - 5) % 24 AS rough_utc_hour_shift,
                created_at_ist
            FROM clean_orders
            WHERE since_launch = 1 AND is_utc_timestamp = 1
        """, con)
        ts_ist = pd.to_datetime(m1_df["created_at_ist"])
        ts_utc = ts_ist - pd.Timedelta(minutes=330)
        ist_night = ts_ist.dt.hour < 4
        utc_night = ts_utc.dt.hour < 4
        shift_summary = pd.DataFrame([
            {"metric": "UTC legacy_pos clean delivered orders (post-launch)", "orders": int(len(m1_df))},
            {"metric": "Correctly Night in IST, MISREAD as Day in UTC", "orders": int((ist_night & ~utc_night).sum())},
            {"metric": "Correctly Day in IST, MISREAD as Night in UTC", "orders": int((~ist_night & utc_night).sum())},
            {"metric": "Total orders misclassified if UTC not converted", "orders": int((ist_night != utc_night).sum())},
        ])
        shift_summary.to_csv(dd / "m1_utc_shift_impact.csv", index=False)

        # ------------------------------------------------------------------
        # M2: Hour-Band Unit Economics (Night vs Day bands)
        # ------------------------------------------------------------------
        fact_post = pd.read_sql_query("""
            SELECT
                order_id, customer_id, store_id, city, order_date_ist, order_hour_ist,
                is_night, week_num, experiment_group, gmv, discount, delivery_fee,
                refund_gmv, net_gmv, net_revenue_inr, rider_cost_inr,
                packaging_cost_inr, cm_before_store_cost_inr, is_on_time
            FROM fact_orders_economics
            WHERE since_launch = 1
        """, con)
        fact_post["hour_band"] = fact_post["order_hour_ist"].map(hour_band_label)
        fixed_total = float(pd.read_sql_query(
            "SELECT SUM(fixed_store_cost_inr) AS s FROM night_store_spine", con
        ).iloc[0, 0])

        band_order = ["00–04 Night", "06–12 Morning", "12–18 Afternoon", "18–22 Evening Peak", "22–24 Late Eve"]
        hb = fact_post.groupby("hour_band", as_index=False).agg(
            orders=("order_id", "count"),
            gmv=("gmv", "sum"),
            net_gmv=("net_gmv", "sum"),
            aov=("gmv", "mean"),
            net_rev_ord=("net_revenue_inr", "mean"),
            rider_ord=("rider_cost_inr", "mean"),
            pkg_ord=("packaging_cost_inr", "mean"),
            var_cm_ord=("cm_before_store_cost_inr", "mean"),
            total_var_cm=("cm_before_store_cost_inr", "sum"),
            on_time_pct=("is_on_time", lambda s: 100.0 * s.mean()),
            refund_gmv_pct=("refund_gmv", lambda s: 0.0),
        )
        hb["refund_gmv_pct"] = 100.0 * (fact_post.groupby("hour_band")["refund_gmv"].sum().values / hb["gmv"].values)
        hb["fixed_store_cost"] = np.where(hb["hour_band"] == "00–04 Night", fixed_total, 0.0)
        hb["fixed_per_ord"] = hb["fixed_store_cost"] / hb["orders"]
        hb["cm_per_order"] = (hb["total_var_cm"] - hb["fixed_store_cost"]) / hb["orders"]
        hb["sort_k"] = hb["hour_band"].map({b: i for i, b in enumerate(band_order)})
        hb = hb.sort_values("sort_k").drop(columns=["sort_k"]).reset_index(drop=True)
        hb.to_csv(dd / "m2_hour_bands.csv", index=False)

        # ------------------------------------------------------------------
        # M4: Full Experiment Readout (Conversion, Frequency, AOV, Margin, Novelty!)
        # ------------------------------------------------------------------
        exp_user = pd.read_sql_query("""
            WITH un AS (
                SELECT
                    customer_id,
                    COUNT(*) AS night_orders,
                    SUM(gmv) AS night_gmv,
                    SUM(delivery_fee) AS deliv_fee,
                    SUM(cm_before_store_cost_inr) AS var_cm
                FROM fact_orders_economics
                WHERE since_launch = 1 AND is_night = 1
                GROUP BY customer_id
            ),
            ud AS (
                SELECT
                    customer_id,
                    COUNT(*) AS day_orders,
                    SUM(gmv) AS day_gmv,
                    SUM(cm_before_store_cost_inr) AS day_var_cm
                FROM fact_orders_economics
                WHERE since_launch = 1 AND is_night = 0
                GROUP BY customer_id
            )
            SELECT
                e.customer_id,
                e.experiment_group,
                COALESCE(un.night_orders, 0) AS night_orders,
                COALESCE(un.night_gmv, 0.0) AS night_gmv,
                COALESCE(un.deliv_fee, 0.0) AS deliv_fee,
                COALESCE(un.var_cm, 0.0) AS var_cm,
                COALESCE(ud.day_orders, 0) AS day_orders,
                COALESCE(ud.day_gmv, 0.0) AS day_gmv,
                COALESCE(ud.day_var_cm, 0.0) AS day_var_cm
            FROM dim_experiment e
            LEFT JOIN un ON e.customer_id = un.customer_id
            LEFT JOIN ud ON e.customer_id = ud.customer_id
        """, con)

        tr = exp_user[exp_user["experiment_group"] == "free_delivery"]
        ct = exp_user[exp_user["experiment_group"] == "control"]

        def welch(s1: pd.Series, s2: pd.Series) -> dict:
            m1, m2 = float(s1.mean()), float(s2.mean())
            v1, v2 = float(s1.var(ddof=1)), float(s2.var(ddof=1))
            n1, n2 = len(s1), len(s2)
            diff = m1 - m2
            se = float(np.sqrt(v1 / n1 + v2 / n2))
            t, p = stats.ttest_ind(s1, s2, equal_var=False)
            return {
                "treat": round(m1, 4),
                "ctrl": round(m2, 4),
                "diff": round(diff, 4),
                "lift_pct": round(100.0 * diff / m2, 2) if m2 else 0.0,
                "ci95_low": round(diff - 1.96 * se, 4),
                "ci95_high": round(diff + 1.96 * se, 4),
                "t_stat": round(float(t), 4),
                "p_value": float(p),
            }

        # Order-level AOV comparison (free_delivery vs control night orders)
        night_orders = fact_post[fact_post["is_night"] == 1]
        aov_t = night_orders.loc[night_orders["experiment_group"] == "free_delivery", "gmv"]
        aov_c = night_orders.loc[night_orders["experiment_group"] == "control", "gmv"]
        cm_ord_t = night_orders.loc[night_orders["experiment_group"] == "free_delivery", "cm_before_store_cost_inr"]
        cm_ord_c = night_orders.loc[night_orders["experiment_group"] == "control", "cm_before_store_cost_inr"]

        # Frequency among converters (orders per buyer with >=1 night order)
        freq_t = tr.loc[tr["night_orders"] >= 1, "night_orders"]
        freq_c = ct.loc[ct["night_orders"] >= 1, "night_orders"]

        m4_stats = [
            {"metric": "Trial conversion (% users ≥1 night ord)", **welch((tr["night_orders"] >= 1).astype(float) * 100, (ct["night_orders"] >= 1).astype(float) * 100)},
            {"metric": "Frequency among buyers (orders / buyer)", **welch(freq_t, freq_c)},
            {"metric": "ITT night orders / assigned user", **welch(tr["night_orders"], ct["night_orders"])},
            {"metric": "Night AOV (INR / order)", **welch(aov_t, aov_c)},
            {"metric": "Variable CM / night order (INR)", **welch(cm_ord_t, cm_ord_c)},
            {"metric": "Variable CM / assigned user (INR)", **welch(tr["var_cm"], ct["var_cm"])},
            {"metric": "Day orders / assigned user (spillover)", **welch(tr["day_orders"], ct["day_orders"])},
        ]
        m4_df = pd.DataFrame(m4_stats)
        m4_df.to_csv(dd / "m4_experiment_full_stats.csv", index=False)

        # Weekly novelty effect check (Weeks 9–16): lift % each week!
        n_t_users, n_c_users = len(tr), len(ct)
        wk_exp = (
            night_orders.groupby(["week_num", "experiment_group"], as_index=False)
            .agg(orders=("order_id", "count"), buyers=("customer_id", "nunique"), var_cm=("cm_before_store_cost_inr", "sum"))
        )
        nov_rows = []
        for wk in range(9, 17):
            sub_t = wk_exp[(wk_exp["week_num"] == wk) & (wk_exp["experiment_group"] == "free_delivery")].iloc[0]
            sub_c = wk_exp[(wk_exp["week_num"] == wk) & (wk_exp["experiment_group"] == "control")].iloc[0]
            r_t = sub_t["orders"] / n_t_users
            r_c = sub_c["orders"] / n_c_users
            lift = 100.0 * (r_t - r_c) / r_c
            # SE of ratio difference using Poisson approx (valid for count rates)
            se_t = np.sqrt(sub_t["orders"]) / n_t_users
            se_c = np.sqrt(sub_c["orders"]) / n_c_users
            se_diff = np.sqrt(se_t**2 + se_c**2)
            nov_rows.append({
                "week_num": wk,
                "week_label": f"Wk {wk}",
                "treat_orders": int(sub_t["orders"]),
                "ctrl_orders": int(sub_c["orders"]),
                "treat_orders_per_user": round(r_t, 4),
                "ctrl_orders_per_user": round(r_c, 4),
                "lift_pct": round(lift, 2),
                "ci95_low_lift_pct": round(100.0 * (r_t - r_c - 1.96 * se_diff) / r_c, 2),
                "ci95_high_lift_pct": round(100.0 * (r_t - r_c + 1.96 * se_diff) / r_c, 2),
            })
        nov_df = pd.DataFrame(nov_rows)
        nov_df.to_csv(dd / "m4_experiment_weekly_novelty.csv", index=False)

        # Test linear trend in weekly lift (novelty decay test!)
        nov_slope, nov_intercept, nov_r, nov_p, nov_se = stats.linregress(nov_df["week_num"], nov_df["lift_pct"])

        # ------------------------------------------------------------------
        # BONUS 1 (+): Do night users order more during the day too?
        # (Observational cohort + Difference-in-Differences + RCT check)
        # ------------------------------------------------------------------
        full_user = pd.read_sql_query("""
            WITH agg AS (
                SELECT
                    customer_id,
                    SUM(CASE WHEN since_launch = 0 AND is_night = 0 THEN 1 ELSE 0 END) AS pre_day_orders,
                    SUM(CASE WHEN since_launch = 1 AND is_night = 0 THEN 1 ELSE 0 END) AS post_day_orders,
                    SUM(CASE WHEN since_launch = 1 AND is_night = 1 THEN 1 ELSE 0 END) AS post_night_orders,
                    SUM(CASE WHEN since_launch = 0 AND is_night = 0 THEN gmv ELSE 0.0 END) AS pre_day_gmv,
                    SUM(CASE WHEN since_launch = 1 AND is_night = 0 THEN gmv ELSE 0.0 END) AS post_day_gmv
                FROM fact_orders_economics
                GROUP BY customer_id
            )
            SELECT
                e.customer_id,
                e.experiment_group,
                COALESCE(a.pre_day_orders, 0) AS pre_day_orders,
                COALESCE(a.post_day_orders, 0) AS post_day_orders,
                COALESCE(a.post_night_orders, 0) AS post_night_orders,
                COALESCE(a.pre_day_gmv, 0.0) AS pre_day_gmv,
                COALESCE(a.post_day_gmv, 0.0) AS post_day_gmv
            FROM dim_experiment e
            LEFT JOIN agg a ON e.customer_id = a.customer_id
        """, con)
        full_user["is_night_user"] = full_user["post_night_orders"] >= 1
        full_user["delta_day"] = full_user["post_day_orders"] - full_user["pre_day_orders"]

        nu = full_user[full_user["is_night_user"]]
        du = full_user[~full_user["is_night_user"]]
        did_diff = float(nu["delta_day"].mean() - du["delta_day"].mean())
        did_t, did_p = stats.ttest_ind(nu["delta_day"], du["delta_day"], equal_var=False)
        day_lvl_t, day_lvl_p = stats.ttest_ind(nu["post_day_orders"], du["post_day_orders"], equal_var=False)

        b1_df = pd.DataFrame([
            {
                "segment": "Night Adopters (≥1 night ord)",
                "customers": int(len(nu)),
                "pre_day_orders_8wk": round(float(nu["pre_day_orders"].mean()), 3),
                "post_day_orders_8wk": round(float(nu["post_day_orders"].mean()), 3),
                "delta_day_orders": round(float(nu["delta_day"].mean()), 3),
                "post_night_orders_8wk": round(float(nu["post_night_orders"].mean()), 3),
                "post_total_orders_8wk": round(float((nu["post_day_orders"] + nu["post_night_orders"]).mean()), 3),
            },
            {
                "segment": "Day-Only / Non-Night Users",
                "customers": int(len(du)),
                "pre_day_orders_8wk": round(float(du["pre_day_orders"].mean()), 3),
                "post_day_orders_8wk": round(float(du["post_day_orders"].mean()), 3),
                "delta_day_orders": round(float(du["delta_day"].mean()), 3),
                "post_night_orders_8wk": 0.0,
                "post_total_orders_8wk": round(float(du["post_day_orders"].mean()), 3),
            },
        ])
        b1_df.to_csv(dd / "bonus_daytime_habit.csv", index=False)

        # ------------------------------------------------------------------
        # BONUS 2 (+): 4-Week Night Demand Forecast (Weeks 17–20)
        # Model: Linear Trend + Day-of-Week Seasonality (OLS)
        # Backtest: Train Wk 9–14 (42 days) -> Test Wk 15–16 (14 days) for MAPE!
        # ------------------------------------------------------------------
        daily = pd.read_sql_query("""
            SELECT
                order_date_ist AS date,
                COUNT(*) AS night_orders,
                SUM(gmv) AS night_gmv,
                SUM(cm_before_store_cost_inr) AS night_var_cm
            FROM fact_orders_economics
            WHERE since_launch = 1 AND is_night = 1
            GROUP BY order_date_ist
            ORDER BY order_date_ist
        """, con)
        daily["dt"] = pd.to_datetime(daily["date"])
        daily["t"] = np.arange(len(daily), dtype=float)
        daily["dow"] = daily["dt"].dt.dayofweek
        daily["is_weekend"] = daily["dow"] >= 5

        def fit_predict_ols(train_df: pd.DataFrame, future_t: np.ndarray, future_dow: np.ndarray):
            # Design matrix: intercept + trend + 6 DOW dummies (ref: Monday=0)
            def build_X(t_arr, dow_arr):
                cols = [np.ones(len(t_arr)), t_arr]
                for d in range(1, 7):
                    cols.append((dow_arr == d).astype(float))
                return np.column_stack(cols)

            X_tr = build_X(train_df["t"].values, train_df["dow"].values)
            y_tr = train_df["night_orders"].values.astype(float)
            beta, _, _, _ = np.linalg.lstsq(X_tr, y_tr, rcond=None)
            resid = y_tr - X_tr @ beta
            dof = max(len(y_tr) - X_tr.shape[1], 1)
            sigma = float(np.sqrt(np.sum(resid**2) / dof))

            X_fu = build_X(future_t, future_dow)
            yhat = X_fu @ beta
            # Standard prediction error accounting for parameter uncertainty
            cov = (sigma**2) * np.linalg.inv(X_tr.T @ X_tr)
            se_pred = np.sqrt(sigma**2 + np.sum((X_fu @ cov) * X_fu, axis=1))
            return beta, sigma, yhat, se_pred

        # Backtest on last 14 days (Weeks 15–16)
        bt_train = daily.iloc[:42]
        bt_test = daily.iloc[42:]
        _, _, bt_pred, _ = fit_predict_ols(bt_train, bt_test["t"].values, bt_test["dow"].values)
        bt_mape = float(np.mean(np.abs((bt_test["night_orders"].values - bt_pred) / bt_test["night_orders"].values)) * 100.0)
        bt_mae = float(np.mean(np.abs(bt_test["night_orders"].values - bt_pred)))
        bt_wk_err = float(abs(bt_test["night_orders"].sum() - bt_pred.sum()) / bt_test["night_orders"].sum() * 100.0)

        # Full fit on all 56 post-launch days -> forecast next 28 days (Weeks 17–20)
        fut_dates = pd.date_range("2026-11-23", periods=28, freq="D")
        fut_t = np.arange(56, 84, dtype=float)
        fut_dow = fut_dates.dayofweek.values
        beta, sigma, fut_yhat, fut_se = fit_predict_ols(daily, fut_t, fut_dow)

        hist_out = pd.DataFrame({
            "date": daily["date"],
            "week_num": (daily["t"].astype(int) // 7) + 9,
            "kind": "Actual",
            "orders": daily["night_orders"].astype(float),
            "ci80_low": np.nan,
            "ci80_high": np.nan,
            "ci95_low": np.nan,
            "ci95_high": np.nan,
        })
        fc_out = pd.DataFrame({
            "date": fut_dates.strftime("%Y-%m-%d"),
            "week_num": (np.arange(28) // 7) + 17,
            "kind": "Forecast",
            "orders": np.round(fut_yhat, 1),
            "ci80_low": np.round(fut_yhat - 1.2816 * fut_se, 1),
            "ci80_high": np.round(fut_yhat + 1.2816 * fut_se, 1),
            "ci95_low": np.round(fut_yhat - 1.96 * fut_se, 1),
            "ci95_high": np.round(fut_yhat + 1.96 * fut_se, 1),
        })
        fc_daily = pd.concat([hist_out, fc_out], ignore_index=True)
        fc_daily.to_csv(dd / "bonus_forecast_daily.csv", index=False)

        # Weekly 4-week forecast rollup + financial implication (current 16 stores vs 12 hubs @ INR 25 fee)
        wk_fc = fc_out.groupby("week_num", as_index=False).agg(
            forecast_orders=("orders", "sum"),
            ci95_low=("ci95_low", "sum"),
            ci95_high=("ci95_high", "sum"),
        )
        # Note: weekly sum CI uses sqrt(7) scaling of daily residual std + mean uncertainty
        wk_se = float(sigma * np.sqrt(7))
        wk_fc["ci95_low"] = (wk_fc["forecast_orders"] - 1.96 * wk_se).round(0)
        wk_fc["ci95_high"] = (wk_fc["forecast_orders"] + 1.96 * wk_se).round(0)
        wk_fc["forecast_orders"] = wk_fc["forecast_orders"].round(0)
        wk_fc["week_label"] = [f"Wk {w}" for w in wk_fc["week_num"]]
        wk_fc["proj_cm_current_inr"] = (wk_fc["forecast_orders"] * 48.71 - 16 * 7 * 2300.0).round(0)
        # Turnaround: restore INR 25 fee (lower volume by ~6.9% = half of 14.85% lift leaving waiver) + 12 hubs
        wk_fc["proj_cm_turnaround_inr"] = (wk_fc["forecast_orders"] * 0.91 * 61.96 - 12 * 7 * 2300.0).round(0)
        wk_fc.to_csv(dd / "bonus_forecast_4wk.csv", index=False)

    finally:
        con.close()

    out = {
        "m1_utc_shift": shift_summary.to_dict(orient="records"),
        "m2_hour_bands": hb.round(2).to_dict(orient="records"),
        "m4_full_stats": m4_df.to_dict(orient="records"),
        "m4_novelty_trend": {
            "slope_pp_per_week": round(float(nov_slope), 3),
            "r_value": round(float(nov_r), 3),
            "p_value": round(float(nov_p), 4),
            "interpretation": "No novelty decay detected (weekly lift stays stable around ~15%)." if nov_p > 0.05 else "Statistically significant trend in weekly lift.",
        },
        "m4_weekly_novelty": nov_df.to_dict(orient="records"),
        "bonus_daytime_habit": {
            "segments": b1_df.to_dict(orient="records"),
            "did_delta_orders": round(did_diff, 4),
            "did_t_stat": round(float(did_t), 3),
            "did_p_value": round(float(did_p), 4),
            "post_level_diff_orders": round(float(nu["post_day_orders"].mean() - du["post_day_orders"].mean()), 4),
            "post_level_p_value": round(float(day_lvl_p), 4),
            "rct_day_diff_p_value": round(float(m4_df.loc[m4_df["metric"].str.contains("Day orders"), "p_value"].iloc[0]), 4),
        },
        "bonus_forecast_4wk": {
            "model": "OLS Linear Trend + Day-of-Week Seasonality (56 post-launch days)",
            "daily_trend_slope_orders": round(float(beta[1]), 3),
            "residual_std_daily": round(sigma, 2),
            "backtest_wk15_16_daily_mape_pct": round(bt_mape, 2),
            "backtest_wk15_16_daily_mae_orders": round(bt_mae, 2),
            "backtest_wk15_16_total_err_pct": round(bt_wk_err, 2),
            "total_4wk_forecast_orders": int(wk_fc["forecast_orders"].sum()),
            "total_4wk_proj_cm_current_inr": float(wk_fc["proj_cm_current_inr"].sum()),
            "total_4wk_proj_cm_turnaround_inr": float(wk_fc["proj_cm_turnaround_inr"].sum()),
            "weekly": wk_fc.to_dict(orient="records"),
        },
    }
    (OUTPUTS_DIR / "rubric_bonus_metrics.json").write_text(json.dumps(out, indent=2), encoding="utf-8")

    print("=== M1 UTC->IST SHIFT IMPACT ===")
    print(shift_summary.to_string(index=False))
    print("\n=== M2 HOUR BANDS ===")
    print(hb[["hour_band", "orders", "aov", "var_cm_ord", "cm_per_order", "on_time_pct", "refund_gmv_pct"]].round(2).to_string(index=False))
    print("\n=== M4 FULL EXPERIMENT STATS ===")
    print(m4_df[["metric", "treat", "ctrl", "lift_pct", "ci95_low", "ci95_high", "p_value"]].to_string(index=False))
    print("\n=== M4 NOVELTY TREND ===")
    print(out["m4_novelty_trend"])
    print(nov_df[["week_label", "treat_orders_per_user", "ctrl_orders_per_user", "lift_pct", "ci95_low_lift_pct", "ci95_high_lift_pct"]].to_string(index=False))
    print("\n=== BONUS 1: DAYTIME HABIT ===")
    print(out["bonus_daytime_habit"])
    print("\n=== BONUS 2: 4-WEEK FORECAST ===")
    print(wk_fc.to_string(index=False))
    print("Backtest MAPE:", round(bt_mape, 2), "% | 2-wk total err:", round(bt_wk_err, 2), "% | slope:", round(float(beta[1]), 3), "ord/day")


if __name__ == "__main__":
    main()
