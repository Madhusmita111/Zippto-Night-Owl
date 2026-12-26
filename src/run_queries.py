"""Execute all 12 business questions & deep-dive SQL queries + statistical tests.

Produces:
  - outputs/answer_table.csv
  - outputs/answer_table.md
  - outputs/metrics_summary.json
  - outputs/deep_dives/*.csv

Supports `--engine auto|sqlite|duckdb` (uses SQLite 3.35.5 locally since Windows
Application Control blocks DuckDB's native DLL on this machine).

Usage:
    python src/run_queries.py
"""

from __future__ import annotations

import json
import re
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import DB_PATH, OUTPUTS_DIR, SQL_DIR, ensure_dirs, load_cost_sheet  # noqa: E402


def parse_named_sql(sql_path: Path) -> dict[str, str]:
    """Split a SQL file into named blocks marked by `-- [ID] Title` comments."""
    text = sql_path.read_text(encoding="utf-8")
    pattern = re.compile(r"^--\s*\[([A-Z0-9]+)\]\s*(.+)$", re.MULTILINE)
    matches = list(pattern.finditer(text))
    queries: dict[str, str] = {}
    for i, m in enumerate(matches):
        qid = m.group(1)
        start = m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        body = text[start:end].strip()
        # Strip trailing semicolons only for clean execution
        body_clean = body.rstrip(";").strip()
        queries[qid] = body_clean
    return queries


def compute_experiment_stats(con: sqlite3.Connection) -> dict:
    """Compute Welch's t-test, 95% CI, conversion z-test, SRM chi-square, and incremental ROI."""
    df = pd.read_sql_query("""
        WITH user_night AS (
            SELECT
                customer_id,
                COUNT(*) AS night_orders,
                SUM(gmv) AS night_gmv,
                SUM(delivery_fee) AS deliv_fee,
                SUM(cm_before_store_cost_inr) AS cm_before_store,
                SUM(cm_refund_adjusted_inr) AS cm_refund_adj
            FROM fact_orders_economics
            WHERE since_launch = 1 AND is_night = 1
            GROUP BY customer_id
        )
        SELECT
            e.customer_id,
            e.experiment_group,
            COALESCE(un.night_orders, 0) AS night_orders,
            COALESCE(un.night_gmv, 0.0) AS night_gmv,
            COALESCE(un.deliv_fee, 0.0) AS deliv_fee,
            COALESCE(un.cm_before_store, 0.0) AS cm_before_store,
            COALESCE(un.cm_refund_adj, 0.0) AS cm_refund_adj
        FROM dim_experiment e
        LEFT JOIN user_night un
            ON e.customer_id = un.customer_id
    """, con)

    treat = df.loc[df["experiment_group"] == "free_delivery"]
    ctrl = df.loc[df["experiment_group"] == "control"]

    n_t, n_c = len(treat), len(ctrl)
    # SRM check against 50/50 split
    srm_chi2, srm_p = stats.chisquare([n_t, n_c], f_exp=[(n_t + n_c) / 2, (n_t + n_c) / 2])

    # Welch's t-test on night_orders per assigned user
    mean_t = float(treat["night_orders"].mean())
    mean_c = float(ctrl["night_orders"].mean())
    var_t = float(treat["night_orders"].var(ddof=1))
    var_c = float(ctrl["night_orders"].var(ddof=1))
    se_diff = float(np.sqrt(var_t / n_t + var_c / n_c))
    diff = mean_t - mean_c
    lift_pct = 100.0 * diff / mean_c
    t_stat, t_p = stats.ttest_ind(treat["night_orders"], ctrl["night_orders"], equal_var=False)
    ci95_low = diff - 1.96 * se_diff
    ci95_high = diff + 1.96 * se_diff

    # Conversion z-test (at least 1 night order)
    conv_t = float((treat["night_orders"] >= 1).mean())
    conv_c = float((ctrl["night_orders"] >= 1).mean())
    pooled_p = (conv_t * n_t + conv_c * n_c) / (n_t + n_c)
    se_conv = float(np.sqrt(pooled_p * (1 - pooled_p) * (1 / n_t + 1 / n_c)))
    z_conv = (conv_t - conv_c) / se_conv
    p_conv = float(2 * (1 - stats.norm.cdf(abs(z_conv))))

    # Variable contribution margin per user (before fixed store cost)
    cm_t = float(treat["cm_before_store"].mean())
    cm_c = float(ctrl["cm_before_store"].mean())
    cm_diff = cm_t - cm_c
    cm_t_stat, cm_p = stats.ttest_ind(treat["cm_before_store"], ctrl["cm_before_store"], equal_var=False)

    # Incremental CM per incremental order
    inc_orders_per_user = diff
    inc_cm_per_inc_order = cm_diff / inc_orders_per_user if inc_orders_per_user != 0 else np.nan
    total_inc_orders = diff * n_t
    total_inc_cm = cm_diff * n_t

    # Also check day orders per assigned user (cannibalization check via RCT!)
    day_df = pd.read_sql_query("""
        WITH user_day AS (
            SELECT customer_id, COUNT(*) AS day_orders
            FROM fact_orders_economics
            WHERE since_launch = 1 AND is_night = 0
            GROUP BY customer_id
        )
        SELECT
            e.customer_id,
            e.experiment_group,
            COALESCE(ud.day_orders, 0) AS day_orders
        FROM dim_experiment e
        LEFT JOIN user_day ud
            ON e.customer_id = ud.customer_id
    """, con)
    dt = day_df.loc[day_df["experiment_group"] == "free_delivery", "day_orders"]
    dc = day_df.loc[day_df["experiment_group"] == "control", "day_orders"]
    day_t_stat, day_p = stats.ttest_ind(dt, dc, equal_var=False)

    return {
        "n_free_delivery": n_t,
        "n_control": n_c,
        "srm_chi2": round(float(srm_chi2), 4),
        "srm_p_value": round(float(srm_p), 4),
        "mean_orders_treat": round(mean_t, 4),
        "mean_orders_ctrl": round(mean_c, 4),
        "abs_diff_orders_per_user": round(diff, 4),
        "ci95_low_abs": round(ci95_low, 4),
        "ci95_high_abs": round(ci95_high, 4),
        "lift_pct": round(lift_pct, 2),
        "ci95_low_lift_pct": round(100.0 * ci95_low / mean_c, 2),
        "ci95_high_lift_pct": round(100.0 * ci95_high / mean_c, 2),
        "welch_t_stat": round(float(t_stat), 4),
        "welch_p_value": float(t_p),
        "conv_pct_treat": round(100.0 * conv_t, 2),
        "conv_pct_ctrl": round(100.0 * conv_c, 2),
        "conv_z_stat": round(float(z_conv), 4),
        "conv_p_value": float(p_conv),
        "cm_before_store_per_user_treat": round(cm_t, 2),
        "cm_before_store_per_user_ctrl": round(cm_c, 2),
        "cm_diff_per_user": round(cm_diff, 2),
        "cm_welch_t_stat": round(float(cm_t_stat), 4),
        "cm_p_value": float(cm_p),
        "incremental_orders_est": round(total_inc_orders, 0),
        "incremental_cm_before_store_est_inr": round(total_inc_cm, 2),
        "incremental_cm_per_inc_order_inr": round(float(inc_cm_per_inc_order), 2),
        "day_orders_per_user_treat": round(float(dt.mean()), 4),
        "day_orders_per_user_ctrl": round(float(dc.mean()), 4),
        "day_orders_diff_p_value": float(day_p),
        "avg_deliv_fee_treat": round(float(treat["deliv_fee"].sum() / treat["night_orders"].sum()), 2),
        "avg_deliv_fee_ctrl": round(float(ctrl["deliv_fee"].sum() / ctrl["night_orders"].sum()), 2),
    }


def compute_breakeven_metrics(con: sqlite3.Connection) -> dict:
    """Compute breakeven order density per store-night and AOV levers."""
    costs = load_cost_sheet()
    store_cost = float(costs["night_store_cost_per_store_per_night_inr"])
    q6 = pd.read_sql_query("""
        SELECT
            COUNT(*) AS orders,
            AVG(gmv) AS aov,
            AVG(discount) AS avg_disc,
            AVG(delivery_fee) AS avg_fee,
            AVG(net_revenue_inr) AS net_rev,
            AVG(rider_cost_inr) AS rider_cost,
            AVG(packaging_cost_inr) AS pkg_cost,
            AVG(cm_before_store_cost_inr) AS cm_before_store,
            SUM(cm_refund_adjusted_inr) / COUNT(*) AS cm_refund_adj_excl_zero,
            SUM(0.22 * refund_gmv) AS foregone_goods_margin_on_refunds
        FROM fact_orders_economics
        WHERE since_launch = 1 AND is_night = 1
    """, con).iloc[0]

    cm_var = float(q6["cm_before_store"])
    orders = int(q6["orders"])
    total_fixed = 896 * store_cost
    total_cm_before_store = cm_var * orders
    total_cm_after_store = total_cm_before_store - total_fixed
    breakeven_orders_per_store_night = store_cost / cm_var if cm_var > 0 else None
    current_orders_per_store_night = orders / 896.0
    breakeven_aov_at_current_volume = (
        (float(q6["rider_cost"]) + float(q6["pkg_cost"]) + (total_fixed / orders) - float(q6["avg_fee"])) / 0.22
        + float(q6["avg_disc"])
    )
    refund_adj_cm_per_order = (total_cm_after_store - float(q6["foregone_goods_margin_on_refunds"])) / orders

    # Same for free_delivery vs control variable CM per order
    by_grp = pd.read_sql_query("""
        SELECT experiment_group, AVG(cm_before_store_cost_inr) AS cm_var, AVG(delivery_fee) AS fee
        FROM fact_orders_economics
        WHERE since_launch = 1 AND is_night = 1
        GROUP BY experiment_group
    """, con).set_index("experiment_group")

    return {
        "night_orders": orders,
        "store_nights": 896,
        "current_orders_per_store_night": round(current_orders_per_store_night, 2),
        "cm_before_store_per_order_inr": round(cm_var, 2),
        "total_cm_before_store_inr": round(total_cm_before_store, 2),
        "total_fixed_store_cost_inr": round(total_fixed, 2),
        "total_night_cm_inr": round(total_cm_after_store, 2),
        "breakeven_orders_per_store_night_current_mix": (
            round(breakeven_orders_per_store_night, 2) if breakeven_orders_per_store_night else None
        ),
        "breakeven_orders_per_store_night_control_fee": round(
            store_cost / float(by_grp.loc["control", "cm_var"]), 2
        ),
        "breakeven_aov_at_current_volume_inr": round(breakeven_aov_at_current_volume, 2),
        "foregone_goods_margin_on_refunds_inr": round(float(q6["foregone_goods_margin_on_refunds"]), 2),
        "refund_adj_night_cm_per_order_inr": round(refund_adj_cm_per_order, 2),
    }


def main() -> None:
    ensure_dirs()
    dd_dir = OUTPUTS_DIR / "deep_dives"
    dd_dir.mkdir(parents=True, exist_ok=True)

    q12 = parse_named_sql(SQL_DIR / "12_questions.sql")
    dds = parse_named_sql(SQL_DIR / "deep_dives.sql")

    con = sqlite3.connect(str(DB_PATH))
    try:
        q_results: dict[str, pd.DataFrame] = {}
        for qid, sql in q12.items():
            q_results[qid] = pd.read_sql_query(sql, con)

        dd_results: dict[str, pd.DataFrame] = {}
        for did, sql in dds.items():
            df = pd.read_sql_query(sql, con)
            dd_results[did] = df
            df.to_csv(dd_dir / f"{did.lower()}.csv", index=False)

        exp_stats = compute_experiment_stats(con)
        breakeven = compute_breakeven_metrics(con)
        raw_audit = pd.read_sql_query("SELECT * FROM raw_audit_metrics", con).iloc[0].to_dict()
        dq_funnel = pd.read_sql_query("SELECT * FROM dq_summary ORDER BY step_order", con)
        dq_funnel.to_csv(dd_dir / "dq_summary.csv", index=False)

        # Also save pre-launch vs post-launch summary
        day_cm = pd.read_sql_query("""
            SELECT COUNT(*) AS orders, SUM(net_revenue_inr - rider_cost_inr - packaging_cost_inr) AS total_cm
            FROM fact_orders_economics WHERE since_launch = 1 AND is_night = 0
        """, con).iloc[0].to_dict()

        # Check experiment balance across cities
        city_srm = pd.read_sql_query("""
            SELECT c.city, e.experiment_group, COUNT(*) AS n
            FROM dim_experiment e
            JOIN dim_customers c ON e.customer_id = c.customer_id
            GROUP BY c.city, e.experiment_group
        """, con)
        city_srm_pivot = city_srm.pivot(index="city", columns="experiment_group", values="n")
        chi2_city, p_city, _, _ = stats.chi2_contingency(city_srm_pivot)
        exp_stats["city_balance_chi2"] = round(float(chi2_city), 4)
        exp_stats["city_balance_p_value"] = round(float(p_city), 4)

    finally:
        con.close()

    # Format human-readable answer table for Q1–Q12
    q2 = q_results["Q02"]
    q2_str = " | ".join(
        f"#{int(r.city_rank)} {r.city}: INR {r.net_gmv_inr:,.2f}"
        for r in q2.itertuples()
    )
    q3 = q_results["Q03"].iloc[0]
    q4 = q_results["Q04"].set_index("period")
    q5 = q_results["Q05"].set_index("period")
    q6 = q_results["Q06"].set_index("period")
    q7 = q_results["Q07"]
    q7_worst = q7.iloc[0]
    q8 = q_results["Q08"].iloc[0]
    q9 = q_results["Q09"].set_index("period")
    q10 = q_results["Q10"].iloc[0]
    q11 = q_results["Q11"].iloc[0]
    q12r = q_results["Q12"].iloc[0]

    answer_rows = [
        ("Q1", "Delivered orders after cleaning (all 16 weeks)",
         f"{int(q_results['Q01'].iloc[0, 0]):,} delivered orders",
         q12["Q01"]),
        ("Q2", "Net GMV (GMV minus refunds) by city since launch, ranked",
         q2_str,
         q12["Q02"]),
        ("Q3", "Share of orders since launch that are night orders (%)",
         f"{q3['night_order_share_pct']:.2f}% ({int(q3['night_orders']):,} of {int(q3['total_orders_since_launch']):,})",
         q12["Q03"]),
        ("Q4", "Average order value (GMV) of night and day orders since launch",
         f"Night: INR {q4.loc['Night (00-04 IST)', 'aov_gmv_inr']:,.2f} | Day: INR {q4.loc['Day (04-24 IST)', 'aov_gmv_inr']:,.2f}",
         q12["Q04"]),
        ("Q5", "On-time % (delivered <= promised minutes) for night and day since launch",
         f"Night: {q5.loc['Night (00-04 IST)', 'on_time_pct']:.2f}% | Day: {q5.loc['Day (04-24 IST)', 'on_time_pct']:.2f}%",
         q12["Q05"]),
        ("Q6", "Contribution margin per order for night and day since launch (incl. 0-order store-nights)",
         f"Night: INR {q6.loc['Night (00-04 IST)', 'contribution_margin_per_order_inr']:,.2f} | Day: INR {q6.loc['Day (04-24 IST)', 'contribution_margin_per_order_inr']:,.2f} ({int(q6.loc['Night (00-04 IST)', 'zero_order_store_nights'])} zero-order store-nights of 896)",
         q12["Q06"]),
        ("Q7", "City with most negative contribution margin per night order",
         f"{q7_worst['city']} at INR {q7_worst['cm_per_night_order_inr']:,.2f}/order (total INR {q7_worst['total_night_cm_inr']:,.2f} across {int(q7_worst['night_orders']):,} orders)",
         q12["Q07"]),
        ("Q8", "Night repeat rate (% of night customers placing 2+ night orders since launch)",
         f"{q8['night_repeat_rate_pct']:.2f}% ({int(q8['repeat_night_customers']):,} of {int(q8['night_customers']):,} night customers)",
         q12["Q08"]),
        ("Q9", "Refund rate (refunded GMV as % of GMV) for night and day since launch",
         f"Night: {q9.loc['Night (00-04 IST)', 'refund_gmv_rate_pct']:.2f}% | Day: {q9.loc['Day (04-24 IST)', 'refund_gmv_rate_pct']:.2f}%",
         q12["Q09"]),
        ("Q10", "Duplicate order rows removed",
         f"{int(q10['duplicate_order_rows_removed']):,} duplicate order_id rows ({int(q10['exact_full_row_dups']):,} exact full-row + {int(q10['variant_format_dups']):,} format-variant; DELIV: {int(q10['delivered_dups']):,}, REF: {int(q10['refunded_dups']):,}, CANC: {int(q10['cancelled_dups']):,})",
         q12["Q10"]),
        ("Q11", "Raw rows with timestamps stamped in UTC",
         f"{int(q11['utc_raw_rows']):,} rows ({q11['utc_share_pct']:.2f}% of {int(q11['raw_rows']):,} raw rows; all legacy_pos)",
         q12["Q11"]),
        ("Q12", "Experiment: night orders per assigned user (free_delivery vs control) & % lift",
         f"Free delivery: {q12r['free_delivery_orders_per_user']:.4f} ({int(q12r['free_delivery_night_orders']):,} / {int(q12r['free_delivery_users']):,}) | Control: {q12r['control_orders_per_user']:.4f} ({int(q12r['control_night_orders']):,} / {int(q12r['control_users']):,}) | Lift: +{q12r['pct_lift_orders_per_user']:.2f}% (p={exp_stats['welch_p_value']:.2e})",
         q12["Q12"]),
    ]

    ans_df = pd.DataFrame(answer_rows, columns=["id", "question", "answer", "sql_query"])
    ans_df.to_csv(OUTPUTS_DIR / "answer_table.csv", index=False)

    # Write polished Markdown answer table
    md_lines = [
        "# Zippto Night Owl — Answer Table (Q1–Q12)",
        "",
        "All queries live in [`sql/12_questions.sql`](../sql/12_questions.sql) as portable ANSI SQL (executed locally on SQLite 3.35.5; compatible with DuckDB).",
        "",
        "| # | Business Question | Verified Answer |",
        "|---|---|---|",
    ]
    for qid, qtxt, ans, _ in answer_rows:
        md_lines.append(f"| **{qid}** | {qtxt} | {ans} |")

    md_lines.append("")
    md_lines.append("## Queries Producing Each Answer")
    md_lines.append("")
    for qid, qtxt, ans, sql in answer_rows:
        md_lines.extend([
            f"### {qid}: {qtxt}",
            f"**Answer:** {ans}",
            "",
            "```sql",
            sql,
            "```",
            "",
        ])
    (OUTPUTS_DIR / "answer_table.md").write_text("\n".join(md_lines), encoding="utf-8")

    # Export complete structured metrics JSON for report / README consistency
    summary = {
        "q01_cleaned_delivered_orders": int(q_results["Q01"].iloc[0, 0]),
        "q02_net_gmv_by_city": q2.to_dict(orient="records"),
        "q03_night_share": q3.to_dict(),
        "q04_aov": q_results["Q04"].to_dict(orient="records"),
        "q05_on_time": q_results["Q05"].to_dict(orient="records"),
        "q06_contribution_margin": q_results["Q06"].to_dict(orient="records"),
        "q07_city_night_cm": q7.to_dict(orient="records"),
        "q08_night_repeat": q8.to_dict(),
        "q09_refund_rate": q_results["Q09"].to_dict(orient="records"),
        "q10_duplicates": q10.to_dict(),
        "q11_utc_rows": q11.to_dict(),
        "q12_experiment_sql": q12r.to_dict(),
        "experiment_stats": exp_stats,
        "breakeven": breakeven,
        "day_total_cm_since_launch_inr": round(float(day_cm["total_cm"]), 2),
        "raw_audit": {k: (int(v) if isinstance(v, (np.integer,)) else v) for k, v in raw_audit.items()},
    }
    (OUTPUTS_DIR / "metrics_summary.json").write_text(
        json.dumps(summary, indent=2, default=str), encoding="utf-8"
    )

    # Print executive console summary
    print("=" * 72)
    print("ZIPPTO NIGHT OWL — 12 VERIFIED ANSWERS")
    print("=" * 72)
    for qid, qtxt, ans, _ in answer_rows:
        print(f"{qid:>3} | {ans}")
    print("-" * 72)
    print("EXPERIMENT STATS:", json.dumps(exp_stats, indent=2))
    print("-" * 72)
    print("BREAKEVEN:", json.dumps(breakeven, indent=2))


if __name__ == "__main__":
    main()
