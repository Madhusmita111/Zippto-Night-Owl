-- ============================================================================
-- Zippto Night Owl — Deep-Dive Analytical Queries (Portable ANSI SQL)
-- Supports CFO Memo, Habit Analysis, Experiment Economics & Store Diagnostics
-- ============================================================================

-- [D01] Hourly Profitability & Operations Curve (since launch)
SELECT
    order_hour_ist,
    CASE WHEN is_night = 1 THEN 'Night' ELSE 'Day' END AS period,
    COUNT(*) AS orders,
    ROUND(AVG(gmv), 2) AS aov_inr,
    ROUND(AVG(rider_cost_inr), 2) AS rider_cost_inr,
    ROUND(AVG(net_revenue_inr), 2) AS net_rev_per_order_inr,
    ROUND(AVG(cm_before_store_cost_inr), 2) AS cm_before_store_inr,
    ROUND(AVG(contribution_margin_inr), 2) AS cm_after_store_inr,
    ROUND(100.0 * COUNT(*) FILTER (WHERE is_on_time = 1) / COUNT(*), 2) AS on_time_pct,
    ROUND(100.0 * SUM(refund_gmv) / SUM(gmv), 2) AS refund_gmv_pct
FROM fact_orders_economics
WHERE since_launch = 1
GROUP BY order_hour_ist, is_night
ORDER BY order_hour_ist;

-- [D02] Weekly Trend Post-Launch (Weeks 9–16): Night Volume, Share, Margin & SLA
WITH weekly_orders AS (
    SELECT
        week_num,
        week_start_ist,
        COUNT(*) AS total_orders,
        COUNT(*) FILTER (WHERE is_night = 1) AS night_orders,
        COUNT(*) FILTER (WHERE is_night = 0) AS day_orders,
        ROUND(SUM(net_revenue_inr) FILTER (WHERE is_night = 1), 2) AS night_net_rev,
        ROUND(SUM(rider_cost_inr + packaging_cost_inr) FILTER (WHERE is_night = 1), 2) AS night_var_cost,
        ROUND(100.0 * COUNT(*) FILTER (WHERE is_night = 1 AND is_on_time = 1)
            / NULLIF(COUNT(*) FILTER (WHERE is_night = 1), 0), 2) AS night_on_time_pct,
        ROUND(AVG(gmv) FILTER (WHERE is_night = 1), 2) AS night_aov
    FROM fact_orders_economics
    WHERE since_launch = 1
    GROUP BY week_num, week_start_ist
),
weekly_fixed AS (
    SELECT
        week_num,
        SUM(fixed_store_cost_inr) AS fixed_store_cost_inr,
        SUM(CASE WHEN is_zero_order_night = 1 THEN 1 ELSE 0 END) AS zero_order_nights
    FROM night_store_spine
    GROUP BY week_num
)
SELECT
    wo.week_num,
    wo.week_start_ist,
    wo.total_orders,
    wo.night_orders,
    ROUND(100.0 * wo.night_orders / wo.total_orders, 2) AS night_share_pct,
    wo.night_aov,
    wo.night_on_time_pct,
    wf.zero_order_nights,
    ROUND((wo.night_net_rev - wo.night_var_cost - wf.fixed_store_cost_inr) / wo.night_orders, 2) AS night_cm_per_order_inr,
    ROUND(wo.night_net_rev - wo.night_var_cost - wf.fixed_store_cost_inr, 2) AS night_total_cm_inr
FROM weekly_orders wo
JOIN weekly_fixed wf ON wo.week_num = wf.week_num
ORDER BY wo.week_num;

-- [D03] Store-Level Night P&L & Utilization (16 night-enabled stores)
WITH store_orders AS (
    SELECT
        store_id,
        COUNT(*) AS night_orders,
        SUM(gmv) AS night_gmv,
        SUM(net_revenue_inr) AS net_rev,
        SUM(rider_cost_inr + packaging_cost_inr) AS var_cost,
        SUM(cm_before_store_cost_inr) AS cm_before_store,
        AVG(CASE WHEN is_on_time = 1 THEN 100.0 ELSE 0.0 END) AS on_time_pct
    FROM fact_orders_economics
    WHERE since_launch = 1 AND is_night = 1
    GROUP BY store_id
),
store_spine AS (
    SELECT
        store_id,
        city,
        COUNT(*) AS store_nights,
        SUM(CASE WHEN is_zero_order_night = 1 THEN 1 ELSE 0 END) AS zero_order_nights,
        SUM(fixed_store_cost_inr) AS fixed_cost
    FROM night_store_spine
    GROUP BY store_id, city
)
SELECT
    sp.city,
    sp.store_id,
    sp.store_nights,
    sp.zero_order_nights,
    COALESCE(so.night_orders, 0) AS night_orders,
    ROUND(CAST(COALESCE(so.night_orders, 0) AS REAL) / sp.store_nights, 2) AS avg_orders_per_night,
    ROUND(COALESCE(so.cm_before_store, 0.0) / NULLIF(so.night_orders, 0), 2) AS cm_before_store_per_order,
    ROUND((COALESCE(so.cm_before_store, 0.0) - sp.fixed_cost) / NULLIF(so.night_orders, 0), 2) AS cm_after_store_per_order,
    ROUND(COALESCE(so.cm_before_store, 0.0) - sp.fixed_cost, 2) AS total_night_cm_inr,
    ROUND(COALESCE(so.on_time_pct, 0.0), 2) AS on_time_pct
FROM store_spine sp
LEFT JOIN store_orders so ON sp.store_id = so.store_id
ORDER BY total_night_cm_inr ASC;

-- [D04] Experiment Economics by City (Free Delivery vs Control)
WITH user_night AS (
    SELECT
        customer_id,
        COUNT(*) AS night_orders,
        SUM(gmv) AS night_gmv,
        SUM(delivery_fee) AS deliv_fee_inr,
        SUM(cm_before_store_cost_inr) AS cm_before_store_inr
    FROM fact_orders_economics
    WHERE since_launch = 1 AND is_night = 1
    GROUP BY customer_id
),
city_exp AS (
    SELECT
        c.city,
        e.experiment_group,
        COUNT(*) AS assigned_users,
        COALESCE(SUM(un.night_orders), 0) AS night_orders,
        COALESCE(SUM(un.night_gmv), 0.0) AS night_gmv,
        COALESCE(SUM(un.deliv_fee_inr), 0.0) AS deliv_fee_inr,
        COALESCE(SUM(un.cm_before_store_inr), 0.0) AS cm_before_store_inr
    FROM dim_experiment e
    JOIN dim_customers c
        ON e.customer_id = c.customer_id
    LEFT JOIN user_night un
        ON e.customer_id = un.customer_id
    GROUP BY c.city, e.experiment_group
)
SELECT
    city,
    experiment_group,
    assigned_users,
    night_orders,
    ROUND(CAST(night_orders AS REAL) / assigned_users, 4) AS orders_per_user,
    ROUND(deliv_fee_inr / NULLIF(night_orders, 0), 2) AS avg_deliv_fee_inr,
    ROUND(cm_before_store_inr / NULLIF(night_orders, 0), 2) AS cm_before_store_per_order_inr,
    ROUND(cm_before_store_inr / assigned_users, 2) AS cm_before_store_per_user_inr
FROM city_exp
ORDER BY city, experiment_group;

-- [D05] Promo Code & Refund Rate Breakdown (since launch)
SELECT
    CASE WHEN is_night = 1 THEN 'Night' ELSE 'Day' END AS period,
    COALESCE(promo_code, 'NO_PROMO') AS promo_code,
    COUNT(*) AS orders,
    ROUND(AVG(gmv), 2) AS aov_inr,
    ROUND(AVG(discount), 2) AS avg_discount_inr,
    ROUND(AVG(cm_before_store_cost_inr), 2) AS cm_before_store_inr,
    ROUND(100.0 * SUM(refund_gmv) / SUM(gmv), 2) AS refund_gmv_pct
FROM fact_orders_economics
WHERE since_launch = 1
GROUP BY is_night, COALESCE(promo_code, 'NO_PROMO')
ORDER BY is_night DESC, orders DESC;

-- [D06] Habit / Cannibalization Check: Pre-launch vs Post-launch Day Orders for Night Adopters
WITH user_flags AS (
    SELECT
        customer_id,
        MAX(CASE WHEN since_launch = 1 AND is_night = 1 THEN 1 ELSE 0 END) AS is_night_user,
        COUNT(*) FILTER (WHERE since_launch = 0 AND is_night = 0) AS pre_day_orders,
        COUNT(*) FILTER (WHERE since_launch = 1 AND is_night = 0) AS post_day_orders,
        COUNT(*) FILTER (WHERE since_launch = 1 AND is_night = 1) AS post_night_orders
    FROM fact_orders_economics
    GROUP BY customer_id
)
SELECT
    CASE WHEN is_night_user = 1 THEN 'Night Adopter' ELSE 'Day-Only Customer' END AS segment,
    COUNT(*) AS customers,
    ROUND(AVG(pre_day_orders), 3) AS avg_pre_day_orders_8wk,
    ROUND(AVG(post_day_orders), 3) AS avg_post_day_orders_8wk,
    ROUND(AVG(post_day_orders - pre_day_orders), 3) AS delta_day_orders_8wk,
    ROUND(AVG(post_night_orders), 3) AS avg_post_night_orders_8wk,
    ROUND(AVG(post_day_orders + post_night_orders - pre_day_orders), 3) AS net_total_order_delta_8wk
FROM user_flags
GROUP BY is_night_user
ORDER BY is_night_user DESC;
