"""Deterministic, idempotent ETL pipeline for Zippto Night Owl.

Engine design:
- Primary OLAP storage export: ZSTD-compressed Apache Parquet (data/parquet/*.parquet)
  for columnar analytics and ultra-fast Streamlit Cloud startup.
- Embedded SQL engine: SQLite 3.35.5 (data/zippto.db) — runs with zero extra native
  binaries (note: Windows Application Control blocked DuckDB's _duckdb.pyd locally),
  while our SQL queries stay portable ANSI SQL compatible with both SQLite and DuckDB.

Guarantees:
1. Read-only raw inputs with SHA-256 checksums logged in etl_metadata.
2. Explicit VARCHAR schema on load; zero silent type coercion.
3. Strict UTC->IST conversion (+05:30 fixed, India has no DST) with 0 parse failures.
4. Explicit city canonicalization (13 raw strings -> 4 cities) cross-checked to stores.
5. Order-independent deterministic deduplication on order_id via total sort key.
6. Refunds (-R) NEVER filtered on their own timestamp; linked to parent DELIVERED order.
7. Complete 896-row night store-night spine (16 night-enabled stores x 56 nights).
8. Hard QA assertions on row conservation, PK uniqueness, referential integrity,
   domain invariants, and logical MD5 determinism hash.

Usage:
    python src/build_warehouse.py
"""

from __future__ import annotations

import hashlib
import os
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import (  # noqa: E402
    CANONICAL_CITIES,
    CITY_MAP,
    DATASET_END_DATE,
    DB_PATH,
    LAUNCH_DATE_IST,
    LAUNCH_TS_IST,
    PARQUET_DIR,
    RAW_FILES,
    ensure_dirs,
    load_cost_sheet,
)


def sha256_file(path: Path) -> str:
    """Compute SHA-256 hex digest of a file in streaming chunks."""
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_and_normalize_orders(stores: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Load raw orders.csv deterministically, parse IST timestamps, and canonicalize city."""
    raw = pd.read_csv(
        RAW_FILES["orders"],
        dtype=str,
        keep_default_na=False,
    )
    raw.insert(0, "raw_row_num", np.arange(1, len(raw) + 1, dtype=np.int64))

    # Preserve exact raw columns for audit
    df = raw.copy()
    df["order_id"] = df["order_id"].str.strip()
    df["customer_id"] = df["customer_id"].str.strip()
    df["store_id"] = df["store_id"].str.strip()
    df["rider_id"] = df["rider_id"].str.strip()
    df["city_raw"] = df["city"]
    df["city_clean"] = df["city"].str.strip().str.lower().map(CITY_MAP)
    df["created_at_raw"] = df["created_at"].str.strip()
    df["source_system"] = df["source_system"].str.strip()
    df["status"] = df["status"].str.strip().str.upper()
    df["promo_code"] = df["promo_code"].str.strip().str.upper().replace("", np.nan)
    df["is_test"] = df["is_test"].str.strip().str.upper() == "TRUE"
    df["gmv"] = pd.to_numeric(df["gmv"], errors="raise").astype(float)
    df["discount"] = pd.to_numeric(df["discount"], errors="raise").astype(float)
    df["delivery_fee"] = pd.to_numeric(df["delivery_fee"], errors="raise").astype(float)
    df["promised_minutes"] = pd.to_numeric(df["promised_minutes"], errors="raise").astype(int)
    df["delivered_minutes"] = pd.to_numeric(
        df["delivered_minutes"].replace("", np.nan), errors="raise"
    )

    # Strict city mapping check
    unmapped = int(df["city_clean"].isna().sum())
    assert unmapped == 0, f"Found {unmapped} unmapped raw city values!"

    # Strict source_system check
    bad_src = int((~df["source_system"].isin(["app", "legacy_pos"])).sum())
    assert bad_src == 0, f"Found {bad_src} unexpected source_system values!"

    # Explicit UTC vs IST parsing (India has no DST: UTC+05:30 = +330 minutes)
    df["is_utc_timestamp"] = df["created_at_raw"].str.endswith("Z")
    utc_mismatch = int(((df["source_system"] == "legacy_pos") != df["is_utc_timestamp"]).sum())
    assert utc_mismatch == 0, f"legacy_pos vs trailing-Z mismatch: {utc_mismatch}"

    ist_ts = pd.Series(pd.NaT, index=df.index, dtype="datetime64[ns]")
    utc_mask = df["is_utc_timestamp"]
    # Parse UTC ISO-8601 and shift +05:30 to naive IST wall-clock timestamp
    utc_parsed = pd.to_datetime(
        df.loc[utc_mask, "created_at_raw"],
        format="%Y-%m-%dT%H:%M:%SZ",
        errors="raise",
    )
    ist_ts.loc[utc_mask] = utc_parsed + pd.Timedelta(minutes=330)
    # Parse app IST DD-MM-YYYY HH:MM
    app_parsed = pd.to_datetime(
        df.loc[~utc_mask, "created_at_raw"],
        format="%d-%m-%Y %H:%M",
        errors="raise",
    )
    ist_ts.loc[~utc_mask] = app_parsed

    assert int(ist_ts.isna().sum()) == 0, "Timestamp parse produced nulls!"
    df["created_at_ist"] = ist_ts

    # Verify cross-store city alignment
    store_city_map = stores.set_index("store_id")["city"]
    mapped_store_city = df["store_id"].map(store_city_map)
    city_store_mismatch = int(
        (mapped_store_city.isna() | (df["city_clean"] != mapped_store_city)).sum()
    )
    assert city_store_mismatch == 0, f"Order/store city mismatch count: {city_store_mismatch}"

    # Verify duplicate order_ids NEVER conflict on business fields
    dup_ids = df.loc[df.duplicated(subset=["order_id"], keep=False), "order_id"].unique()
    dup_sub = df[df["order_id"].isin(dup_ids)].copy()
    dup_sub["ist_minute"] = dup_sub["created_at_ist"].dt.floor("min")
    conflict_counts = dup_sub.groupby("order_id").agg(
        n_min=("ist_minute", "nunique"),
        n_city=("city_clean", "nunique"),
        n_gmv=("gmv", "nunique"),
        n_disc=("discount", "nunique"),
        n_fee=("delivery_fee", "nunique"),
        n_status=("status", "nunique"),
        n_test=("is_test", "nunique"),
    )
    dup_conflicts = int((conflict_counts > 1).any(axis=1).sum())
    assert dup_conflicts == 0, f"Found {dup_conflicts} duplicate order_ids with conflicting fields!"

    stats = {"raw_rows": int(len(raw)), "dup_conflicts": dup_conflicts}
    return df, stats


def build_warehouse() -> None:
    """Execute deterministic ETL, enforce QA checks, write SQLite DB + Parquet."""
    ensure_dirs()
    costs = load_cost_sheet()
    gm_rate = float(costs["gross_margin_on_goods"])
    pkg_cost = float(costs["packaging_cost_per_order"])
    store_night_cost = float(costs["night_store_cost_per_store_per_night_inr"])

    # 1. Load dimensions
    dim_customers = pd.read_csv(RAW_FILES["customers"], dtype={"customer_id": str, "city": str})
    dim_customers["customer_id"] = dim_customers["customer_id"].str.strip()
    dim_customers["city"] = dim_customers["city"].str.strip()

    dim_stores = pd.read_csv(RAW_FILES["stores"], dtype={"store_id": str, "city": str})
    dim_stores["store_id"] = dim_stores["store_id"].str.strip()
    dim_stores["city"] = dim_stores["city"].str.strip()
    dim_stores["night_enabled"] = dim_stores["night_enabled"].astype(bool)

    dim_riders = pd.read_csv(RAW_FILES["riders"], dtype={"rider_id": str, "city": str})
    dim_riders["rider_id"] = dim_riders["rider_id"].str.strip()
    dim_riders["city"] = dim_riders["city"].str.strip()

    dim_experiment = pd.read_csv(
        RAW_FILES["experiment"], dtype={"customer_id": str, "experiment_group": str}
    )
    dim_experiment["customer_id"] = dim_experiment["customer_id"].str.strip()
    dim_experiment["experiment_group"] = dim_experiment["experiment_group"].str.strip()

    dim_rider_cost = pd.read_csv(RAW_FILES["cost_rider_by_hour"])
    dim_rider_cost["hour"] = dim_rider_cost["hour"].astype(int)
    dim_rider_cost["rider_cost_per_order"] = dim_rider_cost["rider_cost_per_order"].astype(float)

    dim_cost_sheet = pd.DataFrame([{
        "gross_margin_on_goods": gm_rate,
        "packaging_cost_per_order": pkg_cost,
        "night_store_cost_per_store_per_night_inr": store_night_cost,
    }])

    # 2. Parse & normalize raw orders
    stg, stg_stats = parse_and_normalize_orders(dim_stores)

    # 3. Tag exact full-row duplicates vs variant-format duplicates
    exact_cols = [
        "order_id", "customer_id", "store_id", "rider_id", "city_raw",
        "created_at_raw", "source_system", "status", "gmv", "discount",
        "delivery_fee", "promo_code", "promised_minutes", "delivered_minutes", "is_test",
    ]
    # Sort by raw_row_num to match deterministic file order for exact-dup flagging
    stg = stg.sort_values("raw_row_num", kind="mergesort").reset_index(drop=True)
    stg["is_exact_full_row_dup"] = stg.duplicated(subset=exact_cols, keep="first")

    # 4. Order-independent deterministic deduplication on order_id
    # Tie-break order: prefer 'app' (canonical IST), earliest timestamp, clean city spelling, raw_row_num
    stg["_src_rank"] = np.where(stg["source_system"] == "app", 0, 1)
    stg["_city_rank"] = np.where(stg["city_raw"] == stg["city_clean"], 0, 1)
    stg_sorted = stg.sort_values(
        by=["order_id", "_src_rank", "created_at_ist", "_city_rank", "raw_row_num"],
        ascending=[True, True, True, True, True],
        kind="mergesort",
    )
    is_dup_order_id = stg_sorted.duplicated(subset=["order_id"], keep="first")

    dup_audit = stg_sorted.loc[
        is_dup_order_id,
        [
            "raw_row_num", "order_id", "status", "source_system",
            "city_raw", "city_clean", "created_at_raw", "created_at_ist",
            "is_test", "is_exact_full_row_dup",
        ],
    ].copy()
    dup_audit["dup_type"] = np.where(
        dup_audit["is_exact_full_row_dup"], "exact_full_row", "variant_format"
    )

    dedup = stg_sorted.loc[~is_dup_order_id].copy()
    dedup = dedup.drop(columns=["_src_rank", "_city_rank", "is_exact_full_row_dup"])

    # 5. Separate test orders
    test_audit = dedup.loc[dedup["is_test"]].copy()
    non_test = dedup.loc[~dedup["is_test"]].copy()

    # 6. Derive IST calendar fields
    launch_ts = pd.Timestamp(LAUNCH_TS_IST)
    start_date = pd.Timestamp("2026-08-03")
    non_test["order_date_ist"] = non_test["created_at_ist"].dt.strftime("%Y-%m-%d")
    non_test["order_hour_ist"] = non_test["created_at_ist"].dt.hour.astype(int)
    non_test["is_night"] = (non_test["order_hour_ist"] >= 0) & (non_test["order_hour_ist"] < 4)
    non_test["since_launch"] = non_test["created_at_ist"] >= launch_ts
    days_since_start = (non_test["created_at_ist"].dt.normalize() - start_date).dt.days
    non_test["week_num"] = (days_since_start // 7 + 1).astype(int)
    non_test["week_start_ist"] = (
        non_test["created_at_ist"].dt.normalize()
        - pd.to_timedelta(non_test["created_at_ist"].dt.dayofweek, unit="D")
    ).dt.strftime("%Y-%m-%d")
    non_test["day_of_week"] = non_test["created_at_ist"].dt.strftime("%a")
    non_test["is_weekend"] = non_test["created_at_ist"].dt.dayofweek >= 5

    # Split domains
    clean_orders = non_test.loc[non_test["status"] == "DELIVERED"].copy()
    clean_orders["city"] = clean_orders["city_clean"]
    clean_orders["is_on_time"] = (
        clean_orders["delivered_minutes"] <= clean_orders["promised_minutes"]
    )

    clean_refunds = non_test.loc[non_test["status"] == "REFUNDED"].copy()
    clean_refunds["city"] = clean_refunds["city_clean"]
    clean_refunds["order_id_base"] = clean_refunds["order_id"].str.replace(
        r"-R$", "", regex=True
    )
    clean_refunds["refund_created_at_ist"] = clean_refunds["created_at_ist"]
    clean_refunds["refund_gmv_signed"] = clean_refunds["gmv"]
    clean_refunds["refund_gmv_abs"] = clean_refunds["gmv"].abs()

    clean_cancelled = non_test.loc[non_test["status"] == "CANCELLED", [
        "order_id", "customer_id", "store_id", "rider_id", "city_clean",
        "created_at_ist", "order_date_ist", "order_hour_ist", "is_night",
        "since_launch", "week_num", "gmv", "discount", "delivery_fee", "promo_code",
    ]].rename(columns={"city_clean": "city"}).copy()

    # 7. Complete night store-night spine (16 night-enabled stores x 56 nights = 896 rows)
    night_stores = dim_stores.loc[dim_stores["night_enabled"], ["store_id", "city"]].copy()
    night_dates = pd.date_range(LAUNCH_DATE_IST, DATASET_END_DATE, freq="D")
    spine = night_stores.merge(
        pd.DataFrame({"night_date_ist": night_dates.strftime("%Y-%m-%d")}),
        how="cross",
    )
    sno = (
        clean_orders.loc[clean_orders["since_launch"] & clean_orders["is_night"]]
        .groupby(["store_id", "order_date_ist"], as_index=False)
        .agg(night_orders=("order_id", "count"), night_gmv=("gmv", "sum"))
        .rename(columns={"order_date_ist": "night_date_ist"})
    )
    night_store_spine = spine.merge(sno, on=["store_id", "night_date_ist"], how="left")
    night_store_spine["night_orders"] = night_store_spine["night_orders"].fillna(0).astype(int)
    night_store_spine["night_gmv"] = night_store_spine["night_gmv"].fillna(0.0).astype(float)
    night_store_spine["is_zero_order_night"] = night_store_spine["night_orders"] == 0
    night_store_spine["week_num"] = (
        (pd.to_datetime(night_store_spine["night_date_ist"]) - start_date).dt.days // 7 + 1
    ).astype(int)
    night_store_spine["fixed_store_cost_inr"] = store_night_cost
    night_store_spine["allocated_cost_per_order_inr"] = np.where(
        night_store_spine["night_orders"] > 0,
        store_night_cost / night_store_spine["night_orders"],
        np.nan,
    )
    night_store_spine = night_store_spine.sort_values(
        ["city", "store_id", "night_date_ist"]
    ).reset_index(drop=True)

    # 8. Build fact_orders_economics (1 row per cleaned DELIVERED order)
    ref_join = clean_refunds[["order_id_base", "refund_gmv_abs"]].rename(
        columns={"order_id_base": "order_id", "refund_gmv_abs": "refund_gmv"}
    )
    fact = (
        clean_orders[[
            "order_id", "customer_id", "store_id", "rider_id", "city",
            "source_system", "is_utc_timestamp", "created_at_ist", "order_date_ist",
            "order_hour_ist", "is_night", "since_launch", "week_num", "week_start_ist",
            "day_of_week", "is_weekend", "gmv", "discount", "delivery_fee",
            "promo_code", "promised_minutes", "delivered_minutes", "is_on_time",
        ]]
        .merge(ref_join, on="order_id", how="left")
        .merge(
            dim_rider_cost.rename(
                columns={"hour": "order_hour_ist", "rider_cost_per_order": "rider_cost_inr"}
            ),
            on="order_hour_ist",
            how="left",
        )
        .merge(dim_stores[["store_id", "night_enabled"]], on="store_id", how="left")
        .merge(dim_customers[["customer_id", "signup_date"]], on="customer_id", how="left")
        .merge(
            dim_experiment.rename(columns={"assigned_at": "experiment_assigned_at"}),
            on="customer_id",
            how="left",
        )
        .merge(
            night_store_spine[["store_id", "night_date_ist", "allocated_cost_per_order_inr"]].rename(
                columns={"night_date_ist": "order_date_ist"}
            ),
            on=["store_id", "order_date_ist"],
            how="left",
        )
    )

    fact["period_label"] = np.where(fact["is_night"], "Night", "Day")
    fact["is_refunded"] = fact["refund_gmv"].notna()
    fact["refund_gmv"] = fact["refund_gmv"].fillna(0.0).astype(float)
    fact["net_gmv"] = fact["gmv"] - fact["refund_gmv"]
    fact["gross_margin_goods_inr"] = gm_rate * (fact["gmv"] - fact["discount"])
    fact["net_revenue_inr"] = fact["gross_margin_goods_inr"] + fact["delivery_fee"]
    fact["packaging_cost_inr"] = pkg_cost
    fact["allocated_night_store_cost_inr"] = np.where(
        fact["since_launch"] & fact["is_night"],
        fact["allocated_cost_per_order_inr"].fillna(0.0),
        0.0,
    )
    fact = fact.drop(columns=["allocated_cost_per_order_inr"])
    fact["cm_before_store_cost_inr"] = (
        fact["net_revenue_inr"] - fact["rider_cost_inr"] - fact["packaging_cost_inr"]
    )
    fact["contribution_margin_inr"] = (
        fact["cm_before_store_cost_inr"] - fact["allocated_night_store_cost_inr"]
    )
    # Sensitivity column: subtract foregone 22% goods margin on refunded GMV
    fact["cm_refund_adjusted_inr"] = (
        fact["contribution_margin_inr"] - gm_rate * fact["refund_gmv"]
    )
    fact = fact.sort_values("order_id").reset_index(drop=True)

    # 9. Hard QA Assertions
    raw_n = stg_stats["raw_rows"]
    dup_n = len(dup_audit)
    test_n = len(test_audit)
    deliv_n = len(clean_orders)
    ref_n = len(clean_refunds)
    canc_n = len(clean_cancelled)
    assert raw_n == dup_n + test_n + deliv_n + ref_n + canc_n, (
        f"Row conservation failed: {raw_n} != {dup_n}+{test_n}+{deliv_n}+{ref_n}+{canc_n}"
    )

    assert clean_orders["order_id"].is_unique, "clean_orders.order_id not unique!"
    assert clean_refunds["order_id"].is_unique, "clean_refunds.order_id not unique!"
    assert clean_refunds["order_id_base"].is_unique, "clean_refunds.order_id_base not unique!"
    assert clean_cancelled["order_id"].is_unique, "clean_cancelled.order_id not unique!"
    assert dim_customers["customer_id"].is_unique, "dim_customers.customer_id not unique!"
    assert dim_experiment["customer_id"].is_unique, "dim_experiment.customer_id not unique!"
    assert fact["order_id"].is_unique, "fact_orders_economics.order_id not unique!"

    orphan_refunds = int((~clean_refunds["order_id_base"].isin(set(clean_orders["order_id"]))).sum())
    assert orphan_refunds == 0, f"Found {orphan_refunds} orphan refunds!"
    assert int(fact["rider_cost_inr"].isna().sum()) == 0, "Missing rider cost join!"
    assert int(fact["experiment_group"].isna().sum()) == 0, "Missing experiment join!"
    assert int(fact["night_enabled"].isna().sum()) == 0, "Missing store join!"
    assert int((fact["gmv"] <= 0).sum()) == 0, "Non-positive delivered GMV!"
    assert int((clean_refunds["refund_gmv_signed"] >= 0).sum()) == 0, "Non-negative refund GMV!"
    assert int(fact["delivered_minutes"].isna().sum()) == 0, "Null delivered_minutes!"
    assert int((fact["is_night"] & ~fact["night_enabled"]).sum()) == 0, "Night order at non-night store!"
    assert int((fact["is_night"] & ~fact["since_launch"]).sum()) == 0, "Pre-launch night delivered order!"
    assert set(fact["city"].unique()) == set(CANONICAL_CITIES), "Unexpected canonical cities!"

    assert len(night_store_spine) == 896, f"Expected 896 store-nights, got {len(night_store_spine)}"
    spine_orders = int(night_store_spine["night_orders"].sum())
    fact_night_orders = int((fact["since_launch"] & fact["is_night"]).sum())
    assert spine_orders == fact_night_orders, f"Spine mismatch: {spine_orders} != {fact_night_orders}"
    total_fixed = float(night_store_spine["fixed_store_cost_inr"].sum())
    assert abs(total_fixed - 896 * store_night_cost) < 1e-6, "Total fixed night store cost mismatch!"

    zero_order_nights = int(night_store_spine["is_zero_order_night"].sum())

    # Deterministic logical content hash (independent of run timestamp or row order)
    hash_series = (
        fact["order_id"] + "|" + fact["gmv"].round(2).astype(str) + "|"
        + fact["refund_gmv"].round(2).astype(str) + "|"
        + fact["contribution_margin_inr"].round(4).astype(str) + "|" + fact["city"]
    )
    fact_hash = hashlib.md5("\n".join(hash_series.tolist()).encode("utf-8")).hexdigest()

    # 10. Audit summary tables
    dup_exact = int(dup_audit["is_exact_full_row_dup"].sum())
    dup_variant = dup_n - dup_exact
    dup_deliv = int((dup_audit["status"] == "DELIVERED").sum())
    dup_ref = int((dup_audit["status"] == "REFUNDED").sum())
    dup_canc = int((dup_audit["status"] == "CANCELLED").sum())
    test_deliv = int((test_audit["status"] == "DELIVERED").sum())
    test_canc = int((test_audit["status"] == "CANCELLED").sum())
    utc_raw_rows = int(stg["is_utc_timestamp"].sum())
    pre_launch_night_stamped_refunds = int(
        (
            (clean_refunds["refund_created_at_ist"] < launch_ts)
            & (clean_refunds["refund_created_at_ist"].dt.hour < 4)
        ).sum()
    )

    dq_summary = pd.DataFrame([
        (1, "Raw orders.csv rows", raw_n, 0, "Initial ingestion (all string schema)"),
        (2, "Remove duplicate order_id rows", raw_n - dup_n, -dup_n,
         f"Exact: {dup_exact:,} | Variant-format: {dup_variant:,} (DELIV: {dup_deliv:,}, REF: {dup_ref:,}, CANC: {dup_canc:,})"),
        (3, "Remove test orders (is_test=TRUE)", raw_n - dup_n - test_n, -test_n,
         f"DELIV: {test_deliv:,}, CANC: {test_canc:,}, REF: 0"),
        (4, "Separate CANCELLED orders", raw_n - dup_n - test_n - canc_n, -canc_n,
         "Stored in clean_cancelled for ops analysis"),
        (5, "Separate REFUNDED (-R) rows", raw_n - dup_n - test_n - canc_n - ref_n, -ref_n,
         f"Linked to parent DELIVERED order_id ({pre_launch_night_stamped_refunds:,} stamped pre-launch night!)"),
        (6, "Final clean DELIVERED orders", deliv_n, 0,
         "Basis for Q1-Q9 & Q12 metrics (100% IST)"),
    ], columns=["step_order", "stage", "row_count", "delta_rows", "note"])

    dup_audit_summary = (
        dup_audit.groupby(["status", "dup_type", "is_test"], as_index=False)
        .agg(removed_rows=("order_id", "count"))
        .sort_values(["status", "dup_type", "is_test"])
        .reset_index(drop=True)
    )

    city_spelling_audit = (
        stg.groupby(["city_raw", "city_clean"], as_index=False)
        .agg(raw_rows=("order_id", "count"))
        .sort_values(["city_clean", "raw_rows"], ascending=[True, False])
        .reset_index(drop=True)
    )

    raw_audit_metrics = pd.DataFrame([{
        "raw_rows": raw_n,
        "dup_order_id_rows_removed": dup_n,
        "dup_exact_full_row_removed": dup_exact,
        "dup_variant_format_removed": dup_variant,
        "dup_delivered_removed": dup_deliv,
        "dup_refunded_removed": dup_ref,
        "dup_cancelled_removed": dup_canc,
        "utc_raw_rows": utc_raw_rows,
        "ist_app_raw_rows": raw_n - utc_raw_rows,
        "test_unique_rows_removed": test_n,
        "pre_launch_night_stamped_refunds": pre_launch_night_stamped_refunds,
        "zero_order_store_nights": zero_order_nights,
        "fact_logical_md5": fact_hash,
    }])

    run_ts = datetime.now(timezone.utc).isoformat()
    meta_rows = []
    rc_lookup = {
        "orders": raw_n,
        "customers": len(dim_customers),
        "stores": len(dim_stores),
        "riders": len(dim_riders),
        "experiment": len(dim_experiment),
        "cost_rider_by_hour": len(dim_rider_cost),
        "cost_sheet": 1,
    }
    for name, path in RAW_FILES.items():
        meta_rows.append({
            "artifact_name": name,
            "sha256_or_hash": sha256_file(path),
            "row_count": rc_lookup.get(name),
            "built_at_utc": run_ts,
        })
    meta_rows.append({
        "artifact_name": "fact_orders_economics_logical_md5",
        "sha256_or_hash": fact_hash,
        "row_count": deliv_n,
        "built_at_utc": run_ts,
    })
    etl_metadata = pd.DataFrame(meta_rows)

    # Format timestamps cleanly as ISO-8601 strings for SQLite portability
    def to_sqlite_ready(frame: pd.DataFrame) -> pd.DataFrame:
        out = frame.copy()
        for col in out.columns:
            if pd.api.types.is_datetime64_any_dtype(out[col]):
                out[col] = out[col].dt.strftime("%Y-%m-%d %H:%M:%S")
            elif pd.api.types.is_bool_dtype(out[col]):
                out[col] = out[col].astype(int)
        return out

    # 11. Atomic SQLite warehouse build
    tmp_db = DB_PATH.with_suffix(".db.tmp")
    if tmp_db.exists():
        tmp_db.unlink()

    con = sqlite3.connect(str(tmp_db))
    try:
        tables_to_db = {
            "dim_customers": dim_customers,
            "dim_stores": dim_stores,
            "dim_riders": dim_riders,
            "dim_experiment": dim_experiment,
            "dim_rider_cost": dim_rider_cost,
            "dim_cost_sheet": dim_cost_sheet,
            "dup_audit": dup_audit,
            "test_audit": test_audit,
            "clean_orders": clean_orders[[
                "order_id", "customer_id", "store_id", "rider_id", "city", "city_raw",
                "created_at_ist", "source_system", "is_utc_timestamp", "order_date_ist",
                "order_hour_ist", "is_night", "since_launch", "week_num", "week_start_ist",
                "gmv", "discount", "delivery_fee", "promo_code", "promised_minutes",
                "delivered_minutes", "is_on_time",
            ]],
            "clean_refunds": clean_refunds[[
                "order_id", "order_id_base", "customer_id", "store_id", "rider_id",
                "city", "refund_created_at_ist", "source_system",
                "refund_gmv_signed", "refund_gmv_abs",
            ]],
            "clean_cancelled": clean_cancelled,
            "night_store_spine": night_store_spine,
            "fact_orders_economics": fact,
            "dq_summary": dq_summary,
            "dup_audit_summary": dup_audit_summary,
            "city_spelling_audit": city_spelling_audit,
            "raw_audit_metrics": raw_audit_metrics,
            "etl_metadata": etl_metadata,
        }
        for tname, frame in tables_to_db.items():
            to_sqlite_ready(frame).to_sql(tname, con, if_exists="replace", index=False)

        # Helpful indexes for snappy analytical queries
        con.executescript("""
            CREATE INDEX idx_fact_launch_night ON fact_orders_economics(since_launch, is_night);
            CREATE INDEX idx_fact_city ON fact_orders_economics(city);
            CREATE INDEX idx_fact_customer ON fact_orders_economics(customer_id);
            CREATE INDEX idx_fact_exp ON fact_orders_economics(experiment_group);
            CREATE INDEX idx_fact_store_date ON fact_orders_economics(store_id, order_date_ist);
            CREATE INDEX idx_spine_city ON night_store_spine(city);
            CREATE INDEX idx_orders_id ON clean_orders(order_id);
            CREATE INDEX idx_refunds_base ON clean_refunds(order_id_base);
            CREATE INDEX idx_exp_cust ON dim_experiment(customer_id);
            VACUUM;
        """)
        con.commit()
    finally:
        con.close()

    if DB_PATH.exists():
        DB_PATH.unlink()
    os.replace(tmp_db, DB_PATH)

    # 12. Export ZSTD Parquet columnar layer for fast OLAP / Streamlit Cloud
    parquet_tables = {
        "fact_orders_economics": fact,
        "night_store_spine": night_store_spine,
        "dim_experiment": dim_experiment,
        "dim_stores": dim_stores,
        "dim_rider_cost": dim_rider_cost,
        "dq_summary": dq_summary,
        "dup_audit_summary": dup_audit_summary,
        "city_spelling_audit": city_spelling_audit,
        "clean_cancelled": clean_cancelled,
        "raw_audit_metrics": raw_audit_metrics,
        "etl_metadata": etl_metadata,
    }
    for tname, frame in parquet_tables.items():
        frame.to_parquet(
            PARQUET_DIR / f"{tname}.parquet",
            index=False,
            compression="zstd",
        )

    db_mb = DB_PATH.stat().st_size / (1024 * 1024)
    pq_mb = sum(p.stat().st_size for p in PARQUET_DIR.glob("*.parquet")) / (1024 * 1024)
    print(f"[OK] Built {DB_PATH.name} ({db_mb:.2f} MB) + ZSTD Parquet exports ({pq_mb:.2f} MB)")
    print(f"[OK] Deterministic logical MD5: {fact_hash}")
    print(f"     - raw_rows: {raw_n:,}")
    print(f"     - dup_order_id_removed: {dup_n:,} (exact: {dup_exact:,}, variant: {dup_variant:,})")
    print(f"     - test_unique_removed: {test_n:,}")
    print(f"     - clean_delivered: {deliv_n:,}")
    print(f"     - clean_refunds: {ref_n:,} (0 orphans; {pre_launch_night_stamped_refunds:,} stamped pre-launch night!)")
    print(f"     - clean_cancelled: {canc_n:,}")
    print(f"     - utc_raw_rows: {utc_raw_rows:,}")
    print(f"     - store_nights: {len(night_store_spine)} (zero-order nights: {zero_order_nights})")
    print(f"     - post_launch_night_orders: {fact_night_orders:,}")
    print(f"     - total_fixed_store_cost_inr: {total_fixed:,.2f}")


if __name__ == "__main__":
    build_warehouse()
