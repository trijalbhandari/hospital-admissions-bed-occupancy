-- ============================================================================
-- Oracle SQL Analysis & Validation Queries
-- ============================================================================

-- 1. Executive Hospital KPI Summary (2025 Reporting Year)
SELECT
    (SELECT COUNT(*) FROM FACT_ADMISSIONS) AS total_cleaned_admissions,
    (SELECT COUNT(*) FROM FACT_ADMISSIONS WHERE is_discharged = 1) AS completed_discharges,
    (SELECT COUNT(*) FROM FACT_ADMISSIONS WHERE is_active_stay = 1) AS active_open_stays,
    (SELECT COUNT(*) FROM FACT_ADMISSIONS WHERE is_same_day_discharge = 1) AS same_day_discharges,
    (SELECT ROUND(AVG(los_days_exact), 4) FROM FACT_ADMISSIONS WHERE is_discharged = 1) AS alos_exact_days,
    (SELECT ROUND(AVG(los_calendar_nights), 2) FROM FACT_ADMISSIONS WHERE is_discharged = 1) AS alos_calendar_nights,
    (SELECT ROUND(SUM(midnight_occupied_beds) * 100.0 / SUM(available_beds), 2) FROM VW_DAILY_BED_OCCUPANCY) AS weighted_occupancy_pct,
    (SELECT COUNT(*) FROM VW_DAILY_BED_OCCUPANCY WHERE is_peak_load_day = 1) AS dept_peak_load_day_instances
FROM DUAL;

-- 2. Department Performance Summary (Ordered by Weighted Occupancy %)
SELECT
    dd.department_id,
    dd.department_name,
    dd.total_beds,
    COUNT(fa.admission_id) AS total_admissions,
    SUM(fa.is_discharged) AS completed_discharges,
    SUM(fa.is_active_stay) AS active_open_stays,
    SUM(fa.is_same_day_discharge) AS same_day_discharges,
    ROUND(SUM(fa.is_same_day_discharge) * 100.0 / NULLIF(SUM(fa.is_discharged), 0), 2) AS same_day_pct,
    ROUND(AVG(CASE WHEN fa.is_discharged = 1 THEN fa.los_days_exact END), 4) AS avg_los_exact_days,
    ROUND(AVG(CASE WHEN fa.is_discharged = 1 THEN fa.los_calendar_nights END), 2) AS avg_los_nights,
    occ.weighted_occupancy_pct,
    occ.peak_day_occupancy_pct,
    occ.peak_load_days_count
FROM DIM_DEPARTMENT dd
LEFT JOIN FACT_ADMISSIONS fa
    ON dd.department_id = fa.department_id
JOIN (
    SELECT
        department_id,
        ROUND(SUM(midnight_occupied_beds) * 100.0 / SUM(available_beds), 2) AS weighted_occupancy_pct,
        MAX(occupancy_pct) AS peak_day_occupancy_pct,
        SUM(is_peak_load_day) AS peak_load_days_count
    FROM VW_DAILY_BED_OCCUPANCY
    GROUP BY department_id
) occ
    ON dd.department_id = occ.department_id
GROUP BY
    dd.department_id,
    dd.department_name,
    dd.total_beds,
    occ.weighted_occupancy_pct,
    occ.peak_day_occupancy_pct,
    occ.peak_load_days_count
ORDER BY occ.weighted_occupancy_pct DESC;

-- 3. Monthly Seasonality Trend (Hospital-Wide)
SELECT
    year_month,
    month_name,
    SUM(monthly_admissions) AS total_admissions,
    SUM(completed_discharges) AS total_discharges,
    SUM(same_day_discharges) AS same_day_discharges,
    ROUND(SUM(total_occupied_bed_nights) * 100.0 / SUM(total_available_bed_days), 2) AS hospital_occupancy_pct,
    MAX(peak_day_occupancy_pct) AS highest_dept_day_occ_pct,
    SUM(peak_load_days_count) AS dept_peak_load_events
FROM VW_MONTHLY_DEPT_KPI
GROUP BY year_month, month_num, month_name
ORDER BY month_num;

-- 4. Top 15 Hospital-Wide Peak-Load Days
SELECT
    occupancy_rank,
    full_date,
    year_month,
    day_name,
    hospital_occupied_beds,
    hospital_total_beds,
    hospital_occupancy_pct,
    total_admissions,
    total_discharges,
    total_same_day_visits
FROM VW_PEAK_LOAD_DAYS
ORDER BY occupancy_rank, full_date
FETCH FIRST 15 ROWS ONLY;

-- 5. Top 15 Departmental Peak-Load Surge Days (>= 90% Capacity)
SELECT
    full_date,
    year_month,
    department_name,
    midnight_occupied_beds,
    available_beds,
    occupancy_pct,
    admissions_on_day,
    discharges_on_day,
    same_day_visits
FROM VW_DAILY_BED_OCCUPANCY
WHERE is_peak_load_day = 1
ORDER BY occupancy_pct DESC, midnight_occupied_beds DESC, full_date
FETCH FIRST 15 ROWS ONLY;

-- 6. Edge-Case Verification: Verify Zero Unresolved Overlaps Remain
SELECT
    COUNT(*) AS total_flagged_overlap_rows,
    SUM(is_unresolved_overlap) AS unresolved_overlap_violations
FROM VW_PATIENT_OVERLAPS
WHERE has_patient_overlap_flag = 1 OR is_unresolved_overlap = 1;

-- 7. 20-Patient Manual LOS Audit Query (Benchmark Patients P9001..P9020)
SELECT
    v.patient_id,
    v.admission_id,
    v.department_name,
    TO_CHAR(v.admission_ts, 'YYYY-MM-DD HH24:MI') AS admission_ts,
    TO_CHAR(v.discharge_ts, 'YYYY-MM-DD HH24:MI') AS discharge_ts,
    v.admission_status,
    v.is_same_day_discharge,
    v.is_active_stay,
    v.has_patient_overlap_flag,
    v.sql_los_hours,
    v.sql_los_days_exact,
    v.sql_los_calendar_nights,
    v.sql_los_billable_bed_days,
    v.overlap_resolution_note
FROM VW_ADMISSIONS_ENRICHED v
WHERE v.patient_id BETWEEN 'P9001' AND 'P9020'
ORDER BY v.patient_id, v.admission_ts;

-- 8. Data Quality Exceptions Summary
SELECT
    dq_rule_code,
    dq_severity,
    COUNT(*) AS exception_count
FROM STG_ADMISSIONS_DQ_EXCEPTIONS
GROUP BY dq_rule_code, dq_severity
ORDER BY exception_count DESC;
