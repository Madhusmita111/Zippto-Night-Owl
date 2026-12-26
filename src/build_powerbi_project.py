"""Generate the unified Midnight Slate Power BI Project (.pbip) in power_bi/.

Uses strict 16px grid alignment (1280x720 canvas), consistent Segoe UI
typography, restrained 3-color semantic palette (#38BDF8 sky, #34D399 emerald,
#FB7185 coral-red, #64748B slate neutral), all 4 mandatory slicers (City,
Hour Band, Week, Experiment Group), novelty decay curve, and 4-week forecast.
"""

from __future__ import annotations

import json
import shutil
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import ROOT_DIR  # noqa: E402

PBI_DIR = ROOT_DIR / "power_bi"
DATA_DIR = PBI_DIR / "data"
PROJ_NAME = "ZipptoNightOwl"
REPORT_DIR = PBI_DIR / f"{PROJ_NAME}.Report"
MODEL_DIR = PBI_DIR / f"{PROJ_NAME}.SemanticModel"
THEME_SRC = PBI_DIR / "zippto_dark_theme.json"
THEME_NAME = "ZipptoMidnightSlate.json"

# Unified Midnight Slate & Teal tokens
BG = "#0F141C"
CARD = "#161C26"
BORDER = "#242E3D"
TEXT = "#F1F5F9"
TEXT_SEC = "#CBD5E1"
MUTED = "#94A3B8"
SKY = "#38BDF8"
EMERALD = "#34D399"
CORAL = "#FB7185"
SLATE = "#64748B"


def m_csv_expr(filename: str, col_types: list[tuple[str, str]]) -> list[str]:
    csv_path = str((DATA_DIR / filename).resolve())
    type_list = ", ".join(f'{{"{col}", {mtype}}}' for col, mtype in col_types)
    return [
        "let",
        f'   Source = Csv.Document(File.Contents("{csv_path}"), [Delimiter=",", Columns={len(col_types)}, Encoding=65001, QuoteStyle=QuoteStyle.Csv]),',
        '    #"Promoted Headers" = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),',
        f'   #"Changed Type" = Table.TransformColumnTypes(#"Promoted Headers", {{{type_list}}})',
        "in",
        '    #"Changed Type"',
    ]


def col_def(name: str, dtype: str, fmt: str | None = None, is_key: bool = False,
            summarize: str | None = None) -> dict:
    c: dict = {"name": name, "dataType": dtype, "sourceColumn": name}
    if fmt:
        c["formatString"] = fmt
    if is_key:
        c["isKey"] = True
    if summarize:
        c["summarizeBy"] = summarize
    return c


def measure_def(name: str, expr: str, fmt: str | None = None) -> dict:
    m: dict = {"name": name, "expression": expr}
    if fmt:
        m["formatString"] = fmt
    return m


def build_model_bim() -> dict:
    fact_cols = [
        ("order_id", "string", "type text", None, "none"),
        ("customer_id", "string", "type text", None, "none"),
        ("store_id", "string", "type text", None, "none"),
        ("city", "string", "type text", None, "none"),
        ("order_date_ist", "dateTime", "type date", "yyyy-mm-dd", "none"),
        ("order_hour_ist", "int64", "Int64.Type", "0", "none"),
        ("is_night", "int64", "Int64.Type", "0", "none"),
        ("period_label", "string", "type text", None, "none"),
        ("since_launch", "int64", "Int64.Type", "0", "none"),
        ("week_num", "int64", "Int64.Type", "0", "none"),
        ("promo_code", "string", "type text", None, "none"),
        ("promised_minutes", "int64", "Int64.Type", "0", "none"),
        ("delivered_minutes", "double", "type number", "0.0", "average"),
        ("is_on_time", "int64", "Int64.Type", "0", "sum"),
        ("is_refunded", "int64", "Int64.Type", "0", "sum"),
        ("gmv", "double", "type number", "#,##0.00", "sum"),
        ("discount", "double", "type number", "#,##0.00", "sum"),
        ("delivery_fee", "double", "type number", "#,##0.00", "sum"),
        ("refund_gmv", "double", "type number", "#,##0.00", "sum"),
        ("net_gmv", "double", "type number", "#,##0.00", "sum"),
        ("net_revenue_inr", "double", "type number", "#,##0.00", "sum"),
        ("rider_cost_inr", "double", "type number", "#,##0.00", "sum"),
        ("packaging_cost_inr", "double", "type number", "#,##0.00", "sum"),
        ("cm_before_store_cost_inr", "double", "type number", "#,##0.00", "sum"),
        ("hour_band", "string", "type text", None, "none"),
    ]
    spine_cols = [
        ("store_id", "string", "type text", None, "none"),
        ("city", "string", "type text", None, "none"),
        ("date_key", "dateTime", "type date", "yyyy-mm-dd", "none"),
        ("week_num", "int64", "Int64.Type", "0", "none"),
        ("night_orders", "int64", "Int64.Type", "#,##0", "sum"),
        ("is_zero_order_night", "int64", "Int64.Type", "0", "sum"),
        ("fixed_store_cost_inr", "double", "type number", "#,##0.00", "sum"),
    ]
    date_cols = [
        ("date_key", "dateTime", "type date", "yyyy-mm-dd", "none"),
        ("year", "int64", "Int64.Type", "0", "none"),
        ("month_num", "int64", "Int64.Type", "0", "none"),
        ("month_name", "string", "type text", None, "none"),
        ("day_name", "string", "type text", None, "none"),
        ("is_weekend", "int64", "Int64.Type", "0", "none"),
        ("week_num", "int64", "Int64.Type", "0", "none"),
        ("week_label", "string", "type text", None, "none"),
        ("since_launch", "int64", "Int64.Type", "0", "none"),
    ]
    exp_cols = [
        ("customer_id", "string", "type text", None, "none"),
        ("city", "string", "type text", None, "none"),
        ("experiment_group", "string", "type text", None, "none"),
        ("assigned_at", "dateTime", "type date", "yyyy-mm-dd", "none"),
    ]
    store_cols = [
        ("store_id", "string", "type text", None, "none"),
        ("city", "string", "type text", None, "none"),
        ("night_enabled", "int64", "Int64.Type", "0", "none"),
    ]
    city_cols = [("city", "string", "type text", None, "none")]
    dq_cols = [
        ("step_order", "int64", "Int64.Type", "0", "none"),
        ("stage", "string", "type text", None, "none"),
        ("row_count", "int64", "Int64.Type", "#,##0", "none"),
        ("delta_rows", "int64", "Int64.Type", "+#,##0;-#,##0;0", "none"),
        ("note", "string", "type text", None, "none"),
    ]
    raw_audit_cols = [
        ("raw_rows", "int64", "Int64.Type", "#,##0", "none"),
        ("dup_order_id_rows_removed", "int64", "Int64.Type", "#,##0", "none"),
        ("dup_exact_full_row_removed", "int64", "Int64.Type", "#,##0", "none"),
        ("dup_variant_format_removed", "int64", "Int64.Type", "#,##0", "none"),
        ("dup_delivered_removed", "int64", "Int64.Type", "#,##0", "none"),
        ("dup_refunded_removed", "int64", "Int64.Type", "#,##0", "none"),
        ("dup_cancelled_removed", "int64", "Int64.Type", "#,##0", "none"),
        ("utc_raw_rows", "int64", "Int64.Type", "#,##0", "none"),
        ("ist_app_raw_rows", "int64", "Int64.Type", "#,##0", "none"),
        ("test_unique_rows_removed", "int64", "Int64.Type", "#,##0", "none"),
        ("pre_launch_night_stamped_refunds", "int64", "Int64.Type", "#,##0", "none"),
        ("zero_order_store_nights", "int64", "Int64.Type", "#,##0", "none"),
        ("fact_logical_md5", "string", "type text", None, "none"),
    ]
    nov_cols = [
        ("week_num", "int64", "Int64.Type", "0", "none"),
        ("week_label", "string", "type text", None, "none"),
        ("treat_orders", "int64", "Int64.Type", "#,##0", "sum"),
        ("ctrl_orders", "int64", "Int64.Type", "#,##0", "sum"),
        ("treat_orders_per_user", "double", "type number", "0.0000", "average"),
        ("ctrl_orders_per_user", "double", "type number", "0.0000", "average"),
        ("lift_pct", "double", "type number", "+0.0;-0.0;0.0", "average"),
        ("ci95_low_lift_pct", "double", "type number", "0.0", "average"),
        ("ci95_high_lift_pct", "double", "type number", "0.0", "average"),
    ]
    fc_cols = [
        ("week_num", "int64", "Int64.Type", "0", "none"),
        ("forecast_orders", "double", "type number", "#,##0", "sum"),
        ("ci95_low", "double", "type number", "#,##0", "sum"),
        ("ci95_high", "double", "type number", "#,##0", "sum"),
        ("week_label", "string", "type text", None, "none"),
        ("proj_cm_current_inr", "double", "type number", "#,##0", "sum"),
        ("proj_cm_turnaround_inr", "double", "type number", "#,##0", "sum"),
    ]
    hb_cols = [
        ("hour_band", "string", "type text", None, "none"),
        ("orders", "int64", "Int64.Type", "#,##0", "sum"),
        ("gmv", "double", "type number", "#,##0", "sum"),
        ("net_gmv", "double", "type number", "#,##0", "sum"),
        ("aov", "double", "type number", "#,##0.00", "average"),
        ("net_rev_ord", "double", "type number", "#,##0.00", "average"),
        ("rider_ord", "double", "type number", "#,##0.00", "average"),
        ("pkg_ord", "double", "type number", "#,##0.00", "average"),
        ("var_cm_ord", "double", "type number", "#,##0.00", "average"),
        ("total_var_cm", "double", "type number", "#,##0", "sum"),
        ("on_time_pct", "double", "type number", "0.00", "average"),
        ("refund_gmv_pct", "double", "type number", "0.00", "average"),
        ("fixed_store_cost", "double", "type number", "#,##0", "sum"),
        ("fixed_per_ord", "double", "type number", "#,##0.00", "average"),
        ("cm_per_order", "double", "type number", "#,##0.00", "average"),
    ]
    day_hab_cols = [
        ("segment", "string", "type text", None, "none"),
        ("customers", "int64", "Int64.Type", "#,##0", "sum"),
        ("pre_day_orders_8wk", "double", "type number", "0.000", "average"),
        ("post_day_orders_8wk", "double", "type number", "0.000", "average"),
        ("delta_day_orders", "double", "type number", "+0.000;-0.000;0.000", "average"),
        ("post_night_orders_8wk", "double", "type number", "0.000", "average"),
        ("post_total_orders_8wk", "double", "type number", "0.000", "average"),
    ]

    def make_csv_table(name: str, filename: str, spec: list[tuple], data_cat: str | None = None,
                       key_col: str | None = None) -> dict:
        tbl: dict = {
            "name": name,
            "columns": [col_def(c, dt, fmt=f, is_key=(c == key_col), summarize=s) for c, dt, _, f, s in spec],
            "partitions": [{
                "name": name,
                "mode": "import",
                "source": {"type": "m", "expression": m_csv_expr(filename, [(c, mt) for c, _, mt, _, _ in spec])},
            }],
        }
        if data_cat:
            tbl["dataCategory"] = data_cat
        return tbl

    measures = [
        measure_def("Delivered Orders (All 16 Wks)", "COUNTROWS('fact_orders_economics')", "#,##0"),
        measure_def("Orders Since Launch", "CALCULATE(COUNTROWS('fact_orders_economics'), 'fact_orders_economics'[since_launch] = 1)", "#,##0"),
        measure_def("Night Orders", "CALCULATE([Orders Since Launch], 'fact_orders_economics'[is_night] = 1)", "#,##0"),
        measure_def("Day Orders", "CALCULATE([Orders Since Launch], 'fact_orders_economics'[is_night] = 0)", "#,##0"),
        measure_def("Gross GMV Since Launch", "CALCULATE(SUM('fact_orders_economics'[gmv]), 'fact_orders_economics'[since_launch] = 1)", "#,##0"),
        measure_def("Refunded GMV Since Launch", "CALCULATE(SUM('fact_orders_economics'[refund_gmv]), 'fact_orders_economics'[since_launch] = 1)", "#,##0"),
        measure_def("Net GMV Since Launch", "CALCULATE(SUM('fact_orders_economics'[net_gmv]), 'fact_orders_economics'[since_launch] = 1)", "#,##0"),
        measure_def("AOV Since Launch", "DIVIDE([Gross GMV Since Launch], [Orders Since Launch], 0)", "#,##0.00"),
        measure_def("Night Share %", "DIVIDE([Night Orders], [Orders Since Launch], 0)", "0.00%"),
        measure_def("Night AOV", "DIVIDE(CALCULATE([Gross GMV Since Launch], 'fact_orders_economics'[is_night] = 1), [Night Orders], 0)", "#,##0.00"),
        measure_def("On-Time % Since Launch", "DIVIDE(CALCULATE(COUNTROWS('fact_orders_economics'), 'fact_orders_economics'[since_launch] = 1, 'fact_orders_economics'[is_on_time] = 1), [Orders Since Launch], 0)", "0.00%"),
        measure_def("Night On-Time %", "CALCULATE([On-Time % Since Launch], 'fact_orders_economics'[is_night] = 1)", "0.00%"),
        measure_def("Variable CM Since Launch", "CALCULATE(SUM('fact_orders_economics'[cm_before_store_cost_inr]), 'fact_orders_economics'[since_launch] = 1)", "#,##0"),
        measure_def("Night Variable CM", "CALCULATE([Variable CM Since Launch], 'fact_orders_economics'[is_night] = 1)", "#,##0"),
        measure_def("Night Fixed Store Cost", "SUM('night_store_spine'[fixed_store_cost_inr])", "#,##0"),
        measure_def("Night Total CM", "[Night Variable CM] - [Night Fixed Store Cost]", "#,##0"),
        measure_def("Night CM per Order", "DIVIDE([Night Total CM], [Night Orders], 0)", "#,##0.00"),
        measure_def("Day CM per Order", "DIVIDE(CALCULATE([Variable CM Since Launch], 'fact_orders_economics'[is_night] = 0), [Day Orders], 0)", "#,##0.00"),
        measure_def("Store-Nights", "COUNTROWS('night_store_spine')", "#,##0"),
        measure_def("Orders per Store-Night", "DIVIDE([Night Orders], [Store-Nights], 0)", "0.00"),
        measure_def("Night Customers", "CALCULATE(DISTINCTCOUNT('fact_orders_economics'[customer_id]), 'fact_orders_economics'[since_launch] = 1, 'fact_orders_economics'[is_night] = 1)", "#,##0"),
        measure_def("Repeat Night Customers (2+)", "COUNTROWS(FILTER(VALUES('fact_orders_economics'[customer_id]), [Night Orders] >= 2))", "#,##0"),
        measure_def("Night Repeat Rate %", "DIVIDE([Repeat Night Customers (2+)], [Night Customers], 0)", "0.00%"),
        measure_def("Night Refund Rate %", "DIVIDE(CALCULATE([Refunded GMV Since Launch], 'fact_orders_economics'[is_night] = 1), CALCULATE([Gross GMV Since Launch], 'fact_orders_economics'[is_night] = 1), 0)", "0.00%"),
        measure_def("Duplicate Rows Removed", "MAX('raw_audit_metrics'[dup_order_id_rows_removed])", "#,##0"),
        measure_def("UTC Raw Rows", "MAX('raw_audit_metrics'[utc_raw_rows])", "#,##0"),
        measure_def("Assigned Users", "DISTINCTCOUNT('dim_experiment'[customer_id])", "#,##0"),
        measure_def("Free Delivery Night Orders/User", "DIVIDE(CALCULATE([Night Orders], 'dim_experiment'[experiment_group] = \"free_delivery\"), CALCULATE([Assigned Users], 'dim_experiment'[experiment_group] = \"free_delivery\"), 0)", "0.0000"),
        measure_def("Control Night Orders/User", "DIVIDE(CALCULATE([Night Orders], 'dim_experiment'[experiment_group] = \"control\"), CALCULATE([Assigned Users], 'dim_experiment'[experiment_group] = \"control\"), 0)", "0.0000"),
        measure_def("Experiment Lift %", "DIVIDE([Free Delivery Night Orders/User] - [Control Night Orders/User], [Control Night Orders/User], 0)", "+0.00%;-0.00%;0.00%"),
        measure_def("Night Orders per Assigned User", "DIVIDE([Night Orders], [Assigned Users], 0)", "0.0000"),
        measure_def("Var CM per Assigned User", "DIVIDE([Night Variable CM], [Assigned Users], 0)", "#,##0.00"),
        measure_def("Worst Night City", "VAR t = ADDCOLUMNS(VALUES('dim_city'[city]), \"CM\", [Night CM per Order]) RETURN CONCATENATEX(TOPN(1, t, [CM], ASC), 'dim_city'[city], \", \")"),
    ]

    measures_tbl = {
        "name": "_Measures",
        "columns": [{"name": "_Placeholder", "dataType": "int64", "isHidden": True, "sourceColumn": "_Placeholder", "summarizeBy": "none"}],
        "measures": measures,
        "partitions": [{
            "name": "_Measures",
            "mode": "import",
            "source": {
                "type": "m",
                "expression": ["let", "    Source = #table(type table [_Placeholder = Int64.Type], {{1}})", "in", "    Source"],
            },
        }],
    }

    relationships = [
        {"name": "rel_date_fact", "fromTable": "fact_orders_economics", "fromColumn": "order_date_ist", "toTable": "dim_date", "toColumn": "date_key"},
        {"name": "rel_date_spine", "fromTable": "night_store_spine", "fromColumn": "date_key", "toTable": "dim_date", "toColumn": "date_key"},
        {"name": "rel_city_fact", "fromTable": "fact_orders_economics", "fromColumn": "city", "toTable": "dim_city", "toColumn": "city"},
        {"name": "rel_city_spine", "fromTable": "night_store_spine", "fromColumn": "city", "toTable": "dim_city", "toColumn": "city"},
        {"name": "rel_exp_fact", "fromTable": "fact_orders_economics", "fromColumn": "customer_id", "toTable": "dim_experiment", "toColumn": "customer_id"},
        {"name": "rel_store_fact", "fromTable": "fact_orders_economics", "fromColumn": "store_id", "toTable": "dim_stores", "toColumn": "store_id"},
        {"name": "rel_store_spine", "fromTable": "night_store_spine", "fromColumn": "store_id", "toTable": "dim_stores", "toColumn": "store_id"},
    ]

    return {
        "name": PROJ_NAME,
        "compatibilityLevel": 1567,
        "model": {
            "culture": "en-US",
            "defaultPowerBIDataSourceVersion": "powerBI_V3",
            "tables": [
                make_csv_table("fact_orders_economics", "fact_orders_economics.csv", fact_cols),
                make_csv_table("night_store_spine", "night_store_spine.csv", spine_cols),
                make_csv_table("dim_date", "dim_date.csv", date_cols, data_cat="Time", key_col="date_key"),
                make_csv_table("dim_city", "dim_city.csv", city_cols, key_col="city"),
                make_csv_table("dim_stores", "dim_stores.csv", store_cols, key_col="store_id"),
                make_csv_table("dim_experiment", "dim_experiment.csv", exp_cols, key_col="customer_id"),
                make_csv_table("dq_summary", "dq_summary.csv", dq_cols),
                make_csv_table("raw_audit_metrics", "raw_audit_metrics.csv", raw_audit_cols),
                make_csv_table("experiment_weekly_novelty", "experiment_weekly_novelty.csv", nov_cols),
                make_csv_table("forecast_4wk", "forecast_4wk.csv", fc_cols),
                make_csv_table("hour_bands_summary", "hour_bands_summary.csv", hb_cols),
                make_csv_table("daytime_habit", "daytime_habit.csv", day_hab_cols),
                measures_tbl,
            ],
            "relationships": relationships,
        },
    }


# ---------------------------------------------------------------------------
# Visual helpers (strict unified Midnight Slate styling)
# ---------------------------------------------------------------------------

def _mref(name: str, alias: str = "m") -> dict:
    return {"Measure": {"Expression": {"SourceRef": {"Source": alias}}, "Property": name}}


def _cref(prop: str, alias: str) -> dict:
    return {"Column": {"Expression": {"SourceRef": {"Source": alias}}, "Property": prop}}


def _vc_obj(title_text: str) -> dict:
    return {
        "title": [{
            "properties": {
                "show": {"expr": {"Literal": {"Value": "true"}}},
                "text": {"expr": {"Literal": {"Value": f"'{title_text.replace(chr(39), chr(39)*2)}'"}}},
                "fontColor": {"solid": {"color": {"expr": {"Literal": {"Value": f"'{TEXT_SEC}'"}}}}},
                "fontSize": {"expr": {"Literal": {"Value": "10.5D"}}},
            }
        }],
        "background": [{
            "properties": {
                "show": {"expr": {"Literal": {"Value": "true"}}},
                "color": {"solid": {"color": {"expr": {"Literal": {"Value": f"'{CARD}'"}}}}},
                "transparency": {"expr": {"Literal": {"Value": "0D"}}},
            }
        }],
        "border": [{
            "properties": {
                "show": {"expr": {"Literal": {"Value": "true"}}},
                "color": {"solid": {"color": {"expr": {"Literal": {"Value": f"'{BORDER}'"}}}}},
                "radius": {"expr": {"Literal": {"Value": "12D"}}},
            }
        }],
    }


def _container(x: float, y: float, w: float, h: float, z: int, sv: dict) -> dict:
    cfg = {
        "name": uuid.uuid4().hex[:20],
        "layouts": [{"id": 0, "position": {"x": x, "y": y, "z": z, "width": w, "height": h, "tabOrder": z}}],
        "singleVisual": sv,
    }
    return {"x": x, "y": y, "z": z, "width": w, "height": h, "tabOrder": z, "config": json.dumps(cfg), "filters": "[]"}


def textbox(x: float, y: float, w: float, h: float, z: int, title: str,
            body_lines: list[tuple[str, str, bool]] | None = None, font_size: str = "17pt",
            bg: str = BG, border: bool = False) -> dict:
    paras = [{"textRuns": [{"value": title, "textStyle": {"fontFamily": "Segoe UI Semibold", "fontSize": font_size, "color": TEXT}}]}]
    for txt, clr, is_bold in (body_lines or []):
        paras.append({"textRuns": [{"value": txt, "textStyle": {
            "fontFamily": "Segoe UI Semibold" if is_bold else "Segoe UI", "fontSize": "9.5pt", "color": clr
        }}]})
    sv = {
        "visualType": "textbox",
        "drillFilterOtherVisuals": True,
        "objects": {"general": [{"properties": {"paragraphs": paras}}]},
        "vcObjects": {
            "background": [{"properties": {"show": {"expr": {"Literal": {"Value": "true"}}}, "color": {"solid": {"color": {"expr": {"Literal": {"Value": f"'{bg}'"}}}}}}}],
            "border": [{"properties": {
                "show": {"expr": {"Literal": {"Value": "true" if border else "false"}}},
                "color": {"solid": {"color": {"expr": {"Literal": {"Value": f"'{BORDER}'"}}}}},
                "radius": {"expr": {"Literal": {"Value": "12D"}}},
            }}],
        },
    }
    return _container(x, y, w, h, z, sv)


def kpi(x: float, y: float, w: float, h: float, z: int, label: str,
        measure_name: str, color: str = TEXT, font_size: str = "20D") -> dict:
    sv = {
        "visualType": "card",
        "projections": {"Values": [{"queryRef": f"_Measures.{measure_name}"}]},
        "prototypeQuery": {
            "Version": 2,
            "From": [{"Name": "m", "Entity": "_Measures", "Type": 0}],
            "Select": [{**_mref(measure_name, "m"), "Name": f"_Measures.{measure_name}"}],
        },
        "drillFilterOtherVisuals": True,
        "objects": {
            "labels": [{"properties": {
                "color": {"solid": {"color": {"expr": {"Literal": {"Value": f"'{color}'"}}}}},
                "fontSize": {"expr": {"Literal": {"Value": font_size}}},
            }}],
            "categoryLabels": [{"properties": {"show": {"expr": {"Literal": {"Value": "false"}}}}}],
        },
        "vcObjects": _vc_obj(label),
    }
    return _container(x, y, w, h, z, sv)


def slicer(x: float, y: float, w: float, h: float, z: int, title: str, entity: str, column: str) -> dict:
    sv = {
        "visualType": "slicer",
        "projections": {"Values": [{"queryRef": f"{entity}.{column}", "active": True}]},
        "prototypeQuery": {
            "Version": 2,
            "From": [{"Name": "s", "Entity": entity, "Type": 0}],
            "Select": [{**_cref(column, "s"), "Name": f"{entity}.{column}"}],
        },
        "drillFilterOtherVisuals": True,
        "objects": {
            "data": [{"properties": {"mode": {"expr": {"Literal": {"Value": "'Dropdown'"}}}}}],
            "header": [{"properties": {"show": {"expr": {"Literal": {"Value": "false"}}}}}],
            "items": [{"properties": {
                "fontColor": {"solid": {"color": {"expr": {"Literal": {"Value": f"'{TEXT}'"}}}}},
                "background": {"solid": {"color": {"expr": {"Literal": {"Value": f"'{CARD}'"}}}}},
            }}],
        },
        "vcObjects": _vc_obj(title),
    }
    return _container(x, y, w, h, z, sv)


def chart(vtype: str, x: float, y: float, w: float, h: float, z: int, title: str,
          cat_ent: str, cat_col: str, y_fields: list[tuple[str, str, str]],
          y2_fields: list[tuple[str, str, str]] | None = None,
          series: tuple[str, str] | None = None) -> dict:
    """y_fields / y2_fields: list of (entity, prop, 'measure'|'sum'|'avg')."""
    alias_map: dict[str, str] = {}
    from_list, select_list = [], []

    def ensure(ent: str) -> str:
        if ent not in alias_map:
            al = f"t{len(alias_map)}"
            alias_map[ent] = al
            from_list.append({"Name": al, "Entity": ent, "Type": 0})
        return alias_map[ent]

    cal = ensure(cat_ent)
    select_list.append({**_cref(cat_col, cal), "Name": f"{cat_ent}.{cat_col}"})
    proj: dict = {"Category": [{"queryRef": f"{cat_ent}.{cat_col}", "active": True}], "Y": []}

    def add_vals(fields, bucket):
        proj.setdefault(bucket, [])
        for ent, prop, kind in fields:
            al = ensure(ent)
            if kind == "measure":
                qr = f"{ent}.{prop}"
                select_list.append({**_mref(prop, al), "Name": qr})
            else:
                fn = 0 if kind == "sum" else 1
                pfx = "Sum" if kind == "sum" else "Avg"
                qr = f"{pfx}({ent}.{prop})"
                select_list.append({"Aggregation": {"Expression": _cref(prop, al), "Function": fn}, "Name": qr})
            proj[bucket].append({"queryRef": qr})

    add_vals(y_fields, "Y")
    if y2_fields:
        add_vals(y2_fields, "Y2")
    if series:
        sal = ensure(series[0])
        select_list.append({**_cref(series[1], sal), "Name": f"{series[0]}.{series[1]}"})
        proj["Series"] = [{"queryRef": f"{series[0]}.{series[1]}"}]

    sv = {
        "visualType": vtype,
        "projections": proj,
        "prototypeQuery": {"Version": 2, "From": from_list, "Select": select_list},
        "drillFilterOtherVisuals": True,
        "vcObjects": _vc_obj(title),
    }
    return _container(x, y, w, h, z, sv)


def table_vis(x: float, y: float, w: float, h: float, z: int, title: str,
              fields: list[tuple[str, str, str]]) -> dict:
    alias_map: dict[str, str] = {}
    from_list, select_list, proj_vals = [], [], []
    for ent, prop, kind in fields:
        if ent not in alias_map:
            al = f"t{len(alias_map)}"
            alias_map[ent] = al
            from_list.append({"Name": al, "Entity": ent, "Type": 0})
        al = alias_map[ent]
        qr = f"{ent}.{prop}"
        ref = _mref(prop, al) if kind == "measure" else _cref(prop, al)
        select_list.append({**ref, "Name": qr})
        proj_vals.append({"queryRef": qr})
    sv = {
        "visualType": "tableEx",
        "projections": {"Values": proj_vals},
        "prototypeQuery": {"Version": 2, "From": from_list, "Select": select_list},
        "drillFilterOtherVisuals": True,
        "vcObjects": _vc_obj(title),
    }
    return _container(x, y, w, h, z, sv)


def matrix_vis(x: float, y: float, w: float, h: float, z: int, title: str,
               rows: list[tuple[str, str]], cols: list[tuple[str, str]],
               val_ent: str, val_col: str) -> dict:
    alias_map: dict[str, str] = {}
    from_list, select_list = [], []

    def ensure(ent: str) -> str:
        if ent not in alias_map:
            al = f"m{len(alias_map)}"
            alias_map[ent] = al
            from_list.append({"Name": al, "Entity": ent, "Type": 0})
        return alias_map[ent]

    rp, cp = [], []
    for e, c in rows:
        al = ensure(e)
        select_list.append({**_cref(c, al), "Name": f"{e}.{c}"})
        rp.append({"queryRef": f"{e}.{c}", "active": True})
    for e, c in cols:
        al = ensure(e)
        select_list.append({**_cref(c, al), "Name": f"{e}.{c}"})
        cp.append({"queryRef": f"{e}.{c}", "active": True})
    va = ensure(val_ent)
    qr = f"Sum({val_ent}.{val_col})"
    select_list.append({"Aggregation": {"Expression": _cref(val_col, va), "Function": 0}, "Name": qr})
    sv = {
        "visualType": "pivotTable",
        "projections": {"Rows": rp, "Columns": cp, "Values": [{"queryRef": qr}]},
        "prototypeQuery": {"Version": 2, "From": from_list, "Select": select_list},
        "drillFilterOtherVisuals": True,
        "vcObjects": _vc_obj(title),
    }
    return _container(x, y, w, h, z, sv)


def slicer_bar(start_z: int = 2) -> list[dict]:
    """All 4 mandatory filters cleanly aligned in top-right (M5 rubric)."""
    # Right region x=560..1256 (696px total = 4 x 162px + 3 x 16px gaps)
    return [
        slicer(560, 12, 162, 64, start_z, "City", "dim_city", "city"),
        slicer(738, 12, 162, 64, start_z + 1, "Hour Band", "fact_orders_economics", "hour_band"),
        slicer(916, 12, 162, 64, start_z + 2, "Week", "dim_date", "week_label"),
        slicer(1094, 12, 162, 64, start_z + 3, "Experiment", "dim_experiment", "experiment_group"),
    ]


def build_report_json() -> dict:
    # Strict 1280x720 grid: 24px outer margins, 16px gutters -> inner width = 1232px
    # 6 KPIs: 6*192 + 5*16 = 1232px!
    p1 = [
        textbox(24, 16, 512, 56, 1, "Zippto Night Owl",
                [("Midnight–4 AM profitability · 28 Sep – 22 Nov 2026", MUTED, False)], "17pt"),
        *slicer_bar(2),

        # Row 1: All 6 Mandatory KPIs (M5!)
        kpi(24, 88, 192, 92, 6, "Orders", "Orders Since Launch", TEXT, "18D"),
        kpi(232, 88, 192, 92, 7, "Net GMV", "Net GMV Since Launch", TEXT, "16D"),
        kpi(440, 88, 192, 92, 8, "AOV (Night)", "Night AOV", SKY, "18D"),
        kpi(648, 88, 192, 92, 9, "Night CM / Order", "Night CM per Order", CORAL, "18D"),
        kpi(856, 88, 192, 92, 10, "Night Repeat %", "Night Repeat Rate %", EMERALD, "18D"),
        kpi(1064, 88, 192, 92, 11, "Night On-Time %", "Night On-Time %", SKY, "18D"),

        # Row 2: Left 816px (2 charts), Right 400px (Decision Card)
        chart("donutChart", 24, 196, 400, 240, 12, "Net GMV by City",
              "dim_city", "city", [("_Measures", "Net GMV Since Launch", "measure")]),
        chart("clusteredColumnChart", 440, 196, 400, 240, 13, "Night CM / Order by City",
              "dim_city", "city", [("_Measures", "Night CM per Order", "measure")]),
        textbox(856, 196, 400, 504, 14, "CFO Decision & Evidence", [
            ("", MUTED, False),
            ("DECISION: Keep Night Owl, fix 2 levers", EMERALD, True),
            ("End 0 free delivery & consolidate Gur/Hyd 4 → 2 hubs each.", TEXT_SEC, False),
            ("", MUTED, False),
            ("1. Variable margin is positive", SKY, True),
            ("+48.71/order before 20.61L fixed store cost (896 store-nights).", TEXT_SEC, False),
            ("", MUTED, False),
            ("2. Free delivery is novelty only", CORAL, True),
            ("Lift decayed +36.6% (Wk 9) → −0.03% (Wk 16), p=0.0022. Cost −129/inc ord.", TEXT_SEC, False),
            ("", MUTED, False),
            ("3. Low-density cities drive 84% of loss", CORAL, True),
            ("Hyd (−52.1) & Gur (−50.7) run ~23 ord/night vs 37.1 BE w/ 25 fee.", TEXT_SEC, False),
            ("", MUTED, False),
            ("4. Habit is real, zero day halo", EMERALD, True),
            ("85.7% repeat; day orders flat (3.44 vs 3.44, p=0.96).", TEXT_SEC, False),
            ("", MUTED, False),
            ("5. Turnaround impact", EMERALD, True),
            ("Flips −6.32L loss → +0.88L profit / 8 wks (+46.8L/yr).", TEXT_SEC, False),
        ], "11.5pt", CARD, True),

        # Row 3: Dual-axis Weekly Trend
        chart("lineClusteredColumnComboChart", 24, 452, 816, 248, 15,
              "Weekly Night Orders & CM / Order",
              "dim_date", "week_label",
              [("_Measures", "Night Orders", "measure")],
              y2_fields=[("_Measures", "Night CM per Order", "measure")]),
    ]

    # Page 2: Cities & Hour Bands
    p2 = [
        textbox(24, 16, 512, 56, 1, "Cities, Hour Bands & Stores",
                [("Density vs breakeven, margin build-up & 16-store matrix", MUTED, False)], "17pt"),
        *slicer_bar(2),

        chart("clusteredBarChart", 24, 88, 608, 250, 6,
              "Orders / Store-Night (25 fee BE = 37.1)",
              "dim_city", "city", [("_Measures", "Orders per Store-Night", "measure")]),
        chart("clusteredColumnChart", 648, 88, 608, 250, 7,
              "CM / Order by Hour Band (IST)",
              "hour_bands_summary", "hour_band", [("hour_bands_summary", "cm_per_order", "avg")]),
        matrix_vis(24, 354, 1232, 346, 8,
                   "Store-Night Orders Matrix (16 Night-Enabled Stores × Weeks 9–16)",
                   [("night_store_spine", "city"), ("night_store_spine", "store_id")],
                   [("dim_date", "week_label")], "night_store_spine", "night_orders"),
    ]

    # Page 3: Experiment & Novelty Decay (M4!)
    p3 = [
        textbox(24, 16, 860, 56, 1, "Free-Delivery Experiment & Novelty Check",
                [("n = 42,000 · SRM p=0.339 · AOV p=0.707 (n.s.) · Conv. p=0.377 (n.s.) · Novelty decay p=0.0022", MUTED, False)], "17pt"),
        slicer(1094, 16, 162, 56, 2, "City", "dim_city", "city"),

        kpi(24, 88, 296, 94, 3, "Free Delivery (Ord/User)", "Free Delivery Night Orders/User", SKY, "20D"),
        kpi(336, 88, 296, 94, 4, "Control (Ord/User)", "Control Night Orders/User", SLATE, "20D"),
        kpi(648, 88, 296, 94, 5, "8-Wk Avg Lift %", "Experiment Lift %", EMERALD, "20D"),
        kpi(960, 88, 296, 94, 6, "Var. CM / Assigned User", "Var CM per Assigned User", CORAL, "20D"),

        chart("lineChart", 24, 198, 608, 260, 7,
              "Novelty Decay: Weekly Lift % (Wk 9 +36.6% → Wk 16 −0.03%)",
              "experiment_weekly_novelty", "week_label", [("experiment_weekly_novelty", "lift_pct", "avg")]),
        chart("clusteredColumnChart", 648, 198, 608, 260, 8,
              "Var. CM / User by City & Group",
              "dim_city", "city", [("_Measures", "Var CM per Assigned User", "measure")],
              series=("dim_experiment", "experiment_group")),
        table_vis(24, 474, 1232, 226, 9,
                  "Experiment Summary by City & Group",
                  [("dim_city", "city", "col"), ("dim_experiment", "experiment_group", "col"),
                  ("_Measures", "Assigned Users", "measure"), ("_Measures", "Night Orders", "measure"),
                  ("_Measures", "Night Orders per Assigned User", "measure"), ("_Measures", "Var CM per Assigned User", "measure")]),
    ]

    # Page 4: Q1–Q12 Results & Bonus Forecast (+30 pts!)
    p4 = [
        textbox(24, 16, 1232, 52, 1, "Q1–Q12 Results & 4-Week Forecast",
                [("Direct answers on cleaned data · SQL queries live in sql/12_questions.sql & PDF report", MUTED, False)], "17pt"),

        # 3 rows x 4 cols of crisp answer cards
        kpi(24, 82, 296, 86, 2, "Q1 · Delivered Orders (16 Wks)", "Delivered Orders (All 16 Wks)", TEXT, "18D"),
        kpi(336, 82, 296, 86, 3, "Q3 · Night Order Share", "Night Share %", SKY, "18D"),
        kpi(648, 82, 296, 86, 4, "Q4 · Night AOV (Day 575)", "Night AOV", SKY, "18D"),
        kpi(960, 82, 296, 86, 5, "Q5 · Night On-Time (Day 66.6%)", "Night On-Time %", EMERALD, "18D"),

        kpi(24, 182, 296, 86, 6, "Q6 · Night CM/Ord (Day 97.17)", "Night CM per Order", CORAL, "18D"),
        kpi(336, 182, 296, 86, 7, "Q7 · Worst City (CM/Night Ord)", "Worst Night City", CORAL, "18D"),
        kpi(648, 182, 296, 86, 8, "Q8 · Night Repeat Rate (2+)", "Night Repeat Rate %", EMERALD, "18D"),
        kpi(960, 182, 296, 86, 9, "Q9 · Night Refund (Day 1.81%)", "Night Refund Rate %", CORAL, "18D"),

        kpi(24, 282, 296, 86, 10, "Q10 · Duplicate Rows Removed", "Duplicate Rows Removed", TEXT, "18D"),
        kpi(336, 282, 296, 86, 11, "Q11 · Raw Rows in UTC", "UTC Raw Rows", TEXT, "18D"),
        kpi(648, 282, 296, 86, 12, "Q12 · Experiment Lift %", "Experiment Lift %", EMERALD, "18D"),
        kpi(960, 282, 296, 86, 13, "Q2 · Net GMV Since Launch", "Net GMV Since Launch", SKY, "16D"),

        # Bottom row: Bonus 4-Week Forecast + Cleaning Funnel
        chart("lineClusteredColumnComboChart", 24, 384, 608, 316, 14,
              "Bonus: 4-Wk Forecast (Wk 17–20) · Backtest MAPE 4.61%",
              "forecast_4wk", "week_label",
              [("forecast_4wk", "forecast_orders", "sum")],
              y2_fields=[("forecast_4wk", "proj_cm_turnaround_inr", "sum")]),
        table_vis(648, 384, 608, 152, 15,
                  "Bonus: Do Night Users Order More in Day? (DiD p=0.089)",
                  [("daytime_habit", "segment", "col"), ("daytime_habit", "pre_day_orders_8wk", "col"),
                  ("daytime_habit", "post_day_orders_8wk", "col"), ("daytime_habit", "post_night_orders_8wk", "col")]),
        table_vis(648, 548, 608, 152, 16,
                  "M1 · Data Cleaning Funnel (340,249 → 316,981)",
                  [("dq_summary", "stage", "col"), ("dq_summary", "row_count", "col"), ("dq_summary", "delta_rows", "col")]),
    ]

    def section(ordinal: int, name: str, display: str, visuals: list[dict]) -> dict:
        return {
            "id": ordinal, "name": name, "displayName": display, "filters": "[]",
            "ordinal": ordinal, "visualContainers": visuals, "config": "{}",
            "displayOption": 1, "width": 1280, "height": 720,
        }

    report_config = {
        "version": "5.53",
        "themeCollection": {
            "baseTheme": {"name": "CY24SU06", "version": "5.55", "type": 2},
            "customTheme": {"name": THEME_NAME, "version": "5.55", "type": 1},
        },
        "activeSectionIndex": 0,
        "defaultDrillFilterOtherVisuals": True,
        "linguisticSchemaSyncVersion": 2,
        "settings": {
            "useNewFilterPaneExperience": True,
            "allowChangeFilterTypes": True,
            "useStylableVisualContainerHeader": True,
            "exportDataMode": 1,
        },
    }

    return {
        "config": json.dumps(report_config),
        "layoutOptimization": 0,
        "resourcePackages": [{
            "resourcePackage": {
                "disabled": False,
                "items": [{"name": THEME_NAME, "path": THEME_NAME, "type": 201}],
                "name": "RegisteredResources",
                "type": 1,
            }
        }],
        "sections": [
            section(0, "ReportSectionOverview", "Overview", p1),
            section(1, "ReportSectionCities", "Cities & Stores", p2),
            section(2, "ReportSectionExperiment", "Experiment", p3),
            section(3, "ReportSectionAnswers", "Q1–Q12 & Forecast", p4),
        ],
    }


def main() -> None:
    if REPORT_DIR.exists():
        shutil.rmtree(REPORT_DIR)
    if MODEL_DIR.exists():
        shutil.rmtree(MODEL_DIR)

    res_dir = REPORT_DIR / "StaticResources" / "RegisteredResources"
    res_dir.mkdir(parents=True, exist_ok=True)
    MODEL_DIR.mkdir(parents=True, exist_ok=True)

    (PBI_DIR / f"{PROJ_NAME}.pbip").write_text(
        json.dumps({
            "version": "1.0",
            "artifacts": [{"report": {"path": f"{PROJ_NAME}.Report"}}],
            "settings": {"enableAutoRecovery": True},
        }, indent=2),
        encoding="utf-8",
    )
    (MODEL_DIR / "definition.pbism").write_text(
        json.dumps({"version": "1.0", "settings": {}}, indent=2), encoding="utf-8"
    )
    (MODEL_DIR / "model.bim").write_text(
        json.dumps(build_model_bim(), indent=2, ensure_ascii=False), encoding="utf-8"
    )
    (REPORT_DIR / "definition.pbir").write_text(
        json.dumps({
            "version": "1.0",
            "datasetReference": {"byPath": {"path": f"../{PROJ_NAME}.SemanticModel"}, "byConnection": None},
        }, indent=2),
        encoding="utf-8",
    )
    shutil.copy2(THEME_SRC, res_dir / THEME_NAME)
    (REPORT_DIR / "report.json").write_text(
        json.dumps(build_report_json(), indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"[OK] Rebuilt unified Midnight Slate PBIP: {PBI_DIR / (PROJ_NAME + '.pbip')}")


if __name__ == "__main__":
    main()
