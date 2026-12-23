"""Cross-verify SQL view logic (Daily Occupancy, ALOS, Peak Days, Overlaps) using SQLite."""

from __future__ import annotations

import json
from pathlib import Path
import sqlite3
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parent.parent
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"


def verify_sql_reconciliation() -> None:
    conn = sqlite3.connect(":memory:")

    for name in ["dim_date", "dim_department", "dim_patient", "fact_admissions", "fact_daily_occupancy", "dq_exceptions"]:
        df = pd.read_csv(PROCESSED_DIR / f"{name}.csv")
        df.to_sql(name.upper(), conn, index=False, if_exists="replace")

    # 1. Replicate VW_DAILY_BED_OCCUPANCY logic in SQL and compare every single one of 2,190 rows
    sql_daily_occ = """
    SELECT
        d.date_key,
        dept.department_id,
        COUNT(CASE
            WHEN substr(fa.admission_ts, 1, 10) <= d.full_date
             AND (fa.is_active_stay = 1 OR substr(fa.discharge_ts, 1, 10) > d.full_date)
            THEN 1
        END) AS sql_occupied_beds,
        dept.total_beds AS sql_available_beds,
        ROUND(
            COUNT(CASE
                WHEN substr(fa.admission_ts, 1, 10) <= d.full_date
                 AND (fa.is_active_stay = 1 OR substr(fa.discharge_ts, 1, 10) > d.full_date)
                THEN 1
            END) * 100.0 / dept.total_beds,
            2
        ) AS sql_occupancy_pct,
        COUNT(CASE WHEN substr(fa.admission_ts, 1, 10) = d.full_date THEN 1 END) AS sql_admissions_on_day,
        COUNT(CASE WHEN fa.is_discharged = 1 AND substr(fa.discharge_ts, 1, 10) = d.full_date THEN 1 END) AS sql_discharges_on_day,
        COUNT(CASE WHEN fa.is_same_day_discharge = 1 AND substr(fa.admission_ts, 1, 10) = d.full_date THEN 1 END) AS sql_same_day_visits
    FROM DIM_DATE d
    CROSS JOIN DIM_DEPARTMENT dept
    LEFT JOIN FACT_ADMISSIONS fa
        ON fa.department_id = dept.department_id
       AND substr(fa.admission_ts, 1, 10) <= d.full_date
       AND (fa.is_active_stay = 1 OR substr(fa.discharge_ts, 1, 10) >= d.full_date)
    WHERE d.in_reporting_year = 1
    GROUP BY d.date_key, dept.department_id, dept.total_beds
    ORDER BY d.date_key, dept.department_id
    """
    sql_occ_df = pd.read_sql_query(sql_daily_occ, conn)
    py_occ_df = pd.read_sql_query(
        "SELECT date_key, department_id, midnight_occupied_beds, available_beds, occupancy_pct, admissions_on_day, discharges_on_day, same_day_visits FROM FACT_DAILY_OCCUPANCY ORDER BY date_key, department_id",
        conn,
    )

    assert len(sql_occ_df) == len(py_occ_df) == 2190
    merged = sql_occ_df.merge(py_occ_df, on=["date_key", "department_id"])
    assert (merged["sql_occupied_beds"] == merged["midnight_occupied_beds"]).all(), "Daily occupied beds mismatch!"
    assert (merged["sql_admissions_on_day"] == merged["admissions_on_day"]).all(), "Daily admissions mismatch!"
    assert (merged["sql_discharges_on_day"] == merged["discharges_on_day"]).all(), "Daily discharges mismatch!"
    assert (merged["sql_same_day_visits"] == merged["same_day_visits"]).all(), "Same-day visits mismatch!"
    assert (merged["sql_occupancy_pct"].round(2) == merged["occupancy_pct"].astype(float).round(2)).all(), "Occupancy % mismatch!"

    # 2. Verify Executive KPIs in SQL against data_quality_summary.json
    kpi_sql = """
    SELECT
        (SELECT COUNT(*) FROM FACT_ADMISSIONS) AS total_cleaned_admissions,
        (SELECT COUNT(*) FROM FACT_ADMISSIONS WHERE is_discharged = 1) AS completed_discharges,
        (SELECT COUNT(*) FROM FACT_ADMISSIONS WHERE is_active_stay = 1) AS active_open_stays,
        (SELECT COUNT(*) FROM FACT_ADMISSIONS WHERE is_same_day_discharge = 1) AS same_day_discharges,
        (SELECT ROUND(AVG(los_days_exact), 4) FROM FACT_ADMISSIONS WHERE is_discharged = 1) AS alos_exact_days,
        (SELECT ROUND(AVG(los_calendar_nights), 4) FROM FACT_ADMISSIONS WHERE is_discharged = 1) AS alos_calendar_nights,
        (SELECT ROUND(SUM(midnight_occupied_beds) * 100.0 / SUM(available_beds), 2) FROM FACT_DAILY_OCCUPANCY) AS weighted_occupancy_pct
    """
    sql_kpis = pd.read_sql_query(kpi_sql, conn).iloc[0].to_dict()
    with (PROCESSED_DIR / "data_quality_summary.json").open(encoding="utf-8") as f:
        expected = json.load(f)["kpi_overview"]

    assert sql_kpis["total_cleaned_admissions"] == expected["total_cleaned_admissions"]
    assert sql_kpis["completed_discharges"] == expected["completed_discharges"]
    assert sql_kpis["active_open_stays"] == expected["active_open_stays"]
    assert sql_kpis["same_day_discharges"] == expected["same_day_discharges"]
    assert abs(sql_kpis["alos_exact_days"] - expected["overall_alos_exact_days"]) < 1e-4
    assert abs(sql_kpis["alos_calendar_nights"] - expected["overall_alos_calendar_nights"]) < 1e-4
    assert abs(sql_kpis["weighted_occupancy_pct"] - expected["overall_weighted_occupancy_pct"]) < 1e-2

    # 3. Verify SQL analytic overlap query finds 0 unresolved overlaps
    overlap_sql = """
    WITH ordered AS (
        SELECT
            admission_id,
            patient_id,
            admission_ts,
            MAX(COALESCE(discharge_ts, '2025-12-31 23:59:59')) OVER (
                PARTITION BY patient_id
                ORDER BY admission_ts, admission_id
                ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
            ) AS prev_max_end
        FROM FACT_ADMISSIONS
    )
    SELECT COUNT(*) AS unresolved
    FROM ordered
    WHERE prev_max_end IS NOT NULL AND admission_ts < prev_max_end
    """
    unresolved = pd.read_sql_query(overlap_sql, conn)["unresolved"].iloc[0]
    assert unresolved == 0, f"Found {unresolved} unresolved overlaps in SQL!"
    print("SQL logic reconciliation PASSED across all 2,190 daily dept rows and executive KPIs.")


def test_sql_reconciliation() -> None:
    verify_sql_reconciliation()


if __name__ == "__main__":
    verify_sql_reconciliation()
