# Zippto Night Owl — Answer Table (Q1–Q12)

All queries live in [`sql/12_questions.sql`](../sql/12_questions.sql) as portable ANSI SQL (executed locally on SQLite 3.35.5; compatible with DuckDB).

| # | Business Question | Verified Answer |
|---|---|---|
| **Q1** | Delivered orders after cleaning (all 16 weeks) | 316,981 delivered orders |
| **Q2** | Net GMV (GMV minus refunds) by city since launch, ranked | #1 Bengaluru: INR 32,123,771.74 | #2 Mumbai: INR 29,164,027.49 | #3 Gurugram: INR 17,017,372.66 | #4 Hyderabad: INR 16,815,852.52 |
| **Q3** | Share of orders since launch that are night orders (%) | 16.89% (29,343 of 173,726) |
| **Q4** | Average order value (GMV) of night and day orders since launch | Night: INR 475.08 | Day: INR 575.30 |
| **Q5** | On-time % (delivered <= promised minutes) for night and day since launch | Night: 80.31% | Day: 66.58% |
| **Q6** | Contribution margin per order for night and day since launch (incl. 0-order store-nights) | Night: -INR 21.52 | Day: INR 97.17 (0 zero-order store-nights of 896) |
| **Q7** | City with most negative contribution margin per night order | Hyderabad at -INR 52.14/order (total -INR 263,896.17 across 5,061 orders) |
| **Q8** | Night repeat rate (% of night customers placing 2+ night orders since launch) | 85.72% (7,687 of 8,968 night customers) |
| **Q9** | Refund rate (refunded GMV as % of GMV) for night and day since launch | Night: 2.72% | Day: 1.81% |
| **Q10** | Duplicate order rows removed | 3,702 duplicate order_id rows (1,133 exact full-row + 2,569 format-variant; DELIV: 3,477, REF: 123, CANC: 102) |
| **Q11** | Raw rows with timestamps stamped in UTC | 102,224 rows (30.04% of 340,249 raw rows; all legacy_pos) |
| **Q12** | Experiment: night orders per assigned user (free_delivery vs control) & % lift | Free delivery: 0.7467 (15,754 / 21,098) | Control: 0.6501 (13,589 / 20,902) | Lift: +14.85% (p=1.66e-10) |

## Queries Producing Each Answer

### Q1: Delivered orders after cleaning (all 16 weeks)
**Answer:** 316,981 delivered orders

```sql
SELECT
    COUNT(*) AS cleaned_delivered_orders
FROM clean_orders
```

### Q2: Net GMV (GMV minus refunds) by city since launch, ranked
**Answer:** #1 Bengaluru: INR 32,123,771.74 | #2 Mumbai: INR 29,164,027.49 | #3 Gurugram: INR 17,017,372.66 | #4 Hyderabad: INR 16,815,852.52

```sql
WITH city_gmv AS (
    SELECT
        o.city,
        COUNT(*) AS delivered_orders,
        SUM(o.gmv) AS gross_gmv_inr,
        SUM(COALESCE(r.refund_gmv_abs, 0.0)) AS refunded_gmv_inr,
        SUM(o.gmv - COALESCE(r.refund_gmv_abs, 0.0)) AS net_gmv_inr
    FROM clean_orders o
    LEFT JOIN clean_refunds r
        ON o.order_id = r.order_id_base
    WHERE o.since_launch = 1
    GROUP BY o.city
)
SELECT
    RANK() OVER (ORDER BY net_gmv_inr DESC) AS city_rank,
    city,
    delivered_orders,
    ROUND(gross_gmv_inr, 2) AS gross_gmv_inr,
    ROUND(refunded_gmv_inr, 2) AS refunded_gmv_inr,
    ROUND(net_gmv_inr, 2) AS net_gmv_inr,
    ROUND(100.0 * net_gmv_inr / SUM(net_gmv_inr) OVER (), 2) AS net_gmv_share_pct
FROM city_gmv
ORDER BY city_rank
```

### Q3: Share of orders since launch that are night orders (%)
**Answer:** 16.89% (29,343 of 173,726)

```sql
SELECT
    COUNT(*) AS total_orders_since_launch,
    COUNT(*) FILTER (WHERE is_night = 1) AS night_orders,
    COUNT(*) FILTER (WHERE is_night = 0) AS day_orders,
    ROUND(100.0 * COUNT(*) FILTER (WHERE is_night = 1) / COUNT(*), 2) AS night_order_share_pct
FROM clean_orders
WHERE since_launch = 1
```

### Q4: Average order value (GMV) of night and day orders since launch
**Answer:** Night: INR 475.08 | Day: INR 575.30

```sql
SELECT
    CASE WHEN is_night = 1 THEN 'Night (00-04 IST)' ELSE 'Day (04-24 IST)' END AS period,
    COUNT(*) AS delivered_orders,
    ROUND(SUM(gmv), 2) AS total_gmv_inr,
    ROUND(AVG(gmv), 2) AS aov_gmv_inr,
    ROUND(AVG(discount), 2) AS avg_discount_inr,
    ROUND(AVG(gmv - discount), 2) AS avg_post_discount_gmv_inr,
    ROUND(AVG(delivery_fee), 2) AS avg_delivery_fee_inr
FROM clean_orders
WHERE since_launch = 1
GROUP BY is_night
ORDER BY is_night DESC
```

### Q5: On-time % (delivered <= promised minutes) for night and day since launch
**Answer:** Night: 80.31% | Day: 66.58%

```sql
SELECT
    CASE WHEN is_night = 1 THEN 'Night (00-04 IST)' ELSE 'Day (04-24 IST)' END AS period,
    COUNT(*) AS delivered_orders,
    COUNT(*) FILTER (WHERE delivered_minutes <= promised_minutes) AS on_time_orders,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE delivered_minutes <= promised_minutes) / COUNT(*),
        2
    ) AS on_time_pct,
    ROUND(AVG(promised_minutes), 2) AS avg_promised_mins,
    ROUND(AVG(delivered_minutes), 2) AS avg_delivered_mins,
    ROUND(AVG(delivered_minutes - promised_minutes), 2) AS avg_delay_mins
FROM clean_orders
WHERE since_launch = 1
GROUP BY is_night
ORDER BY is_night DESC
```

### Q6: Contribution margin per order for night and day since launch (incl. 0-order store-nights)
**Answer:** Night: -INR 21.52 | Day: INR 97.17 (0 zero-order store-nights of 896)

```sql
-- Explicitly pulls total fixed night store cost from night_store_spine (ALL 896 store-nights,
-- including any store-nights with 0 orders) so zero-order nights are never dropped!
WITH order_economics AS (
    SELECT
        o.is_night,
        COUNT(*) AS orders,
        SUM(cs.gross_margin_on_goods * (o.gmv - o.discount) + o.delivery_fee) AS net_revenue_inr,
        SUM(rc.rider_cost_per_order) AS total_rider_cost_inr,
        SUM(cs.packaging_cost_per_order) AS total_packaging_cost_inr
    FROM clean_orders o
    CROSS JOIN dim_cost_sheet cs
    JOIN dim_rider_cost rc
        ON o.order_hour_ist = rc.hour
    WHERE o.since_launch = 1
    GROUP BY o.is_night
),
fixed_night_cost AS (
    SELECT
        COUNT(*) AS total_store_nights,
        SUM(CASE WHEN is_zero_order_night = 1 THEN 1 ELSE 0 END) AS zero_order_store_nights,
        SUM(fixed_store_cost_inr) AS total_fixed_store_cost_inr
    FROM night_store_spine
)
SELECT
    CASE WHEN oe.is_night = 1 THEN 'Night (00-04 IST)' ELSE 'Day (04-24 IST)' END AS period,
    oe.orders,
    ROUND(oe.net_revenue_inr / oe.orders, 2) AS net_rev_per_order_inr,
    ROUND(oe.total_rider_cost_inr / oe.orders, 2) AS rider_cost_per_order_inr,
    ROUND(oe.total_packaging_cost_inr / oe.orders, 2) AS packaging_per_order_inr,
    ROUND(
        CASE WHEN oe.is_night = 1 THEN fnc.total_fixed_store_cost_inr / oe.orders ELSE 0.0 END,
        2
    ) AS night_store_cost_per_order_inr,
    ROUND(
        (oe.net_revenue_inr - oe.total_rider_cost_inr - oe.total_packaging_cost_inr) / oe.orders,
        2
    ) AS cm_before_store_cost_per_order_inr,
    ROUND(
        (
            oe.net_revenue_inr
            - oe.total_rider_cost_inr
            - oe.total_packaging_cost_inr
            - CASE WHEN oe.is_night = 1 THEN fnc.total_fixed_store_cost_inr ELSE 0.0 END
        ) / oe.orders,
        2
    ) AS contribution_margin_per_order_inr,
    ROUND(
        oe.net_revenue_inr
        - oe.total_rider_cost_inr
        - oe.total_packaging_cost_inr
        - CASE WHEN oe.is_night = 1 THEN fnc.total_fixed_store_cost_inr ELSE 0.0 END,
        2
    ) AS total_contribution_margin_inr,
    CASE WHEN oe.is_night = 1 THEN fnc.total_store_nights ELSE 0 END AS store_nights_charged,
    CASE WHEN oe.is_night = 1 THEN fnc.zero_order_store_nights ELSE 0 END AS zero_order_store_nights
FROM order_economics oe
CROSS JOIN fixed_night_cost fnc
ORDER BY oe.is_night DESC
```

### Q7: City with most negative contribution margin per night order
**Answer:** Hyderabad at -INR 52.14/order (total -INR 263,896.17 across 5,061 orders)

```sql
WITH city_night_orders AS (
    SELECT
        o.city,
        COUNT(*) AS night_orders,
        SUM(cs.gross_margin_on_goods * (o.gmv - o.discount) + o.delivery_fee) AS net_revenue_inr,
        SUM(rc.rider_cost_per_order) AS total_rider_cost_inr,
        SUM(cs.packaging_cost_per_order) AS total_packaging_cost_inr
    FROM clean_orders o
    CROSS JOIN dim_cost_sheet cs
    JOIN dim_rider_cost rc
        ON o.order_hour_ist = rc.hour
    WHERE o.since_launch = 1
      AND o.is_night = 1
    GROUP BY o.city
),
city_store_nights AS (
    SELECT
        city,
        COUNT(*) AS store_nights,
        SUM(CASE WHEN is_zero_order_night = 1 THEN 1 ELSE 0 END) AS zero_order_store_nights,
        SUM(fixed_store_cost_inr) AS fixed_store_cost_inr
    FROM night_store_spine
    GROUP BY city
)
SELECT
    cno.city,
    cno.night_orders,
    csn.store_nights,
    csn.zero_order_store_nights,
    ROUND(CAST(cno.night_orders AS REAL) / csn.store_nights, 2) AS orders_per_store_night,
    ROUND(cno.net_revenue_inr / cno.night_orders, 2) AS net_rev_per_order_inr,
    ROUND(cno.total_rider_cost_inr / cno.night_orders, 2) AS rider_cost_per_order_inr,
    ROUND(cno.total_packaging_cost_inr / cno.night_orders, 2) AS packaging_per_order_inr,
    ROUND(csn.fixed_store_cost_inr / cno.night_orders, 2) AS store_cost_per_order_inr,
    ROUND(
        (cno.net_revenue_inr - cno.total_rider_cost_inr - cno.total_packaging_cost_inr - csn.fixed_store_cost_inr)
        / cno.night_orders,
        2
    ) AS cm_per_night_order_inr,
    ROUND(
        cno.net_revenue_inr - cno.total_rider_cost_inr - cno.total_packaging_cost_inr - csn.fixed_store_cost_inr,
        2
    ) AS total_night_cm_inr
FROM city_night_orders cno
JOIN city_store_nights csn
    ON cno.city = csn.city
ORDER BY cm_per_night_order_inr ASC
```

### Q8: Night repeat rate (% of night customers placing 2+ night orders since launch)
**Answer:** 85.72% (7,687 of 8,968 night customers)

```sql
WITH cust_night_orders AS (
    SELECT
        customer_id,
        COUNT(*) AS night_order_cnt
    FROM clean_orders
    WHERE since_launch = 1
      AND is_night = 1
    GROUP BY customer_id
)
SELECT
    COUNT(*) AS night_customers,
    COUNT(*) FILTER (WHERE night_order_cnt >= 2) AS repeat_night_customers,
    COUNT(*) FILTER (WHERE night_order_cnt >= 3) AS heavy_night_customers_3plus,
    ROUND(100.0 * COUNT(*) FILTER (WHERE night_order_cnt >= 2) / COUNT(*), 2) AS night_repeat_rate_pct,
    ROUND(AVG(night_order_cnt), 2) AS avg_night_orders_per_night_customer
FROM cust_night_orders
```

### Q9: Refund rate (refunded GMV as % of GMV) for night and day since launch
**Answer:** Night: 2.72% | Day: 1.81%

```sql
-- Refunds linked to parent order_id so they inherit parent is_night & since_launch!
SELECT
    CASE WHEN o.is_night = 1 THEN 'Night (00-04 IST)' ELSE 'Day (04-24 IST)' END AS period,
    COUNT(*) AS delivered_orders,
    COUNT(*) FILTER (WHERE r.order_id_base IS NOT NULL) AS refunded_orders,
    ROUND(100.0 * COUNT(*) FILTER (WHERE r.order_id_base IS NOT NULL) / COUNT(*), 2) AS refund_order_rate_pct,
    ROUND(SUM(o.gmv), 2) AS gross_gmv_inr,
    ROUND(SUM(COALESCE(r.refund_gmv_abs, 0.0)), 2) AS refunded_gmv_inr,
    ROUND(100.0 * SUM(COALESCE(r.refund_gmv_abs, 0.0)) / SUM(o.gmv), 2) AS refund_gmv_rate_pct
FROM clean_orders o
LEFT JOIN clean_refunds r
    ON o.order_id = r.order_id_base
WHERE o.since_launch = 1
GROUP BY o.is_night
ORDER BY o.is_night DESC
```

### Q10: Duplicate order rows removed
**Answer:** 3,702 duplicate order_id rows (1,133 exact full-row + 2,569 format-variant; DELIV: 3,477, REF: 123, CANC: 102)

```sql
SELECT
    COUNT(*) AS duplicate_order_rows_removed,
    COUNT(*) FILTER (WHERE is_exact_full_row_dup = 1) AS exact_full_row_dups,
    COUNT(*) FILTER (WHERE is_exact_full_row_dup = 0) AS variant_format_dups,
    COUNT(*) FILTER (WHERE status = 'DELIVERED') AS delivered_dups,
    COUNT(*) FILTER (WHERE status = 'REFUNDED') AS refunded_dups,
    COUNT(*) FILTER (WHERE status = 'CANCELLED') AS cancelled_dups,
    COUNT(*) FILTER (WHERE is_test = 1) AS test_dups
FROM dup_audit
```

### Q11: Raw rows with timestamps stamped in UTC
**Answer:** 102,224 rows (30.04% of 340,249 raw rows; all legacy_pos)

```sql
SELECT
    raw_rows,
    utc_raw_rows,
    ist_app_raw_rows,
    ROUND(100.0 * utc_raw_rows / raw_rows, 2) AS utc_share_pct
FROM raw_audit_metrics
```

### Q12: Experiment: night orders per assigned user (free_delivery vs control) & % lift
**Answer:** Free delivery: 0.7467 (15,754 / 21,098) | Control: 0.6501 (13,589 / 20,902) | Lift: +14.85% (p=1.66e-10)

```sql
WITH group_stats AS (
    SELECT
        e.experiment_group,
        COUNT(DISTINCT e.customer_id) AS assigned_users,
        COUNT(o.order_id) AS night_orders,
        COUNT(DISTINCT o.customer_id) AS users_with_night_order,
        SUM(COALESCE(o.delivery_fee, 0.0)) AS total_delivery_fee_inr,
        SUM(COALESCE(o.gmv, 0.0)) AS total_night_gmv_inr
    FROM dim_experiment e
    LEFT JOIN clean_orders o
        ON e.customer_id = o.customer_id
       AND o.since_launch = 1
       AND o.is_night = 1
    GROUP BY e.experiment_group
),
pivoted AS (
    SELECT
        MAX(CASE WHEN experiment_group = 'free_delivery' THEN assigned_users END) AS treat_users,
        MAX(CASE WHEN experiment_group = 'free_delivery' THEN night_orders END) AS treat_orders,
        MAX(CASE WHEN experiment_group = 'free_delivery' THEN users_with_night_order END) AS treat_converters,
        MAX(CASE WHEN experiment_group = 'free_delivery' THEN total_delivery_fee_inr END) AS treat_deliv_fee,
        MAX(CASE WHEN experiment_group = 'control' THEN assigned_users END) AS ctrl_users,
        MAX(CASE WHEN experiment_group = 'control' THEN night_orders END) AS ctrl_orders,
        MAX(CASE WHEN experiment_group = 'control' THEN users_with_night_order END) AS ctrl_converters,
        MAX(CASE WHEN experiment_group = 'control' THEN total_delivery_fee_inr END) AS ctrl_deliv_fee
    FROM group_stats
)
SELECT
    treat_users AS free_delivery_users,
    treat_orders AS free_delivery_night_orders,
    ROUND(CAST(treat_orders AS REAL) / treat_users, 4) AS free_delivery_orders_per_user,
    ROUND(100.0 * treat_converters / treat_users, 2) AS free_delivery_conversion_pct,
    ROUND(treat_deliv_fee / treat_orders, 2) AS free_delivery_avg_fee_inr,
    ctrl_users AS control_users,
    ctrl_orders AS control_night_orders,
    ROUND(CAST(ctrl_orders AS REAL) / ctrl_users, 4) AS control_orders_per_user,
    ROUND(100.0 * ctrl_converters / ctrl_users, 2) AS control_conversion_pct,
    ROUND(ctrl_deliv_fee / ctrl_orders, 2) AS control_avg_fee_inr,
    ROUND(
        100.0 * ((CAST(treat_orders AS REAL) / treat_users) - (CAST(ctrl_orders AS REAL) / ctrl_users))
        / (CAST(ctrl_orders AS REAL) / ctrl_users),
        2
    ) AS pct_lift_orders_per_user
FROM pivoted
```
