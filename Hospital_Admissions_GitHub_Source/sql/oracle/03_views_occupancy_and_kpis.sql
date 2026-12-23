-- ============================================================================
-- Oracle SQL Views: Length of Stay, Overlap Audit, Daily Bed Occupancy & KPIs
-- ============================================================================

-- ----------------------------------------------------------------------------
-- 1. VW_ADMISSIONS_ENRICHED
--    Computes & cross-checks Oracle SQL LOS formulas against Python ETL fields
-- ----------------------------------------------------------------------------
CREATE OR REPLACE VIEW VW_ADMISSIONS_ENRICHED AS
SELECT
    fa.admission_id,
    fa.patient_id,
    dp.age_group,
    dp.gender,
    dp.insurance_type,
    fa.department_id,
    dd.department_name,
    dd.service_line,
    fa.admission_date_key,
    da.full_date           AS admission_date,
    da.year_month          AS admission_year_month,
    fa.discharge_date_key,
    dc.full_date           AS discharge_date,
    dc.year_month          AS discharge_year_month,
    fa.admission_ts,
    fa.discharge_ts,
    fa.admission_type,
    fa.admission_status,
    fa.discharge_disposition,
    fa.primary_diagnosis_group,
    fa.bed_code,
    fa.is_discharged,
    fa.is_active_stay,
    fa.is_same_day_discharge,
    fa.has_patient_overlap_flag,
    fa.overlap_resolution_note,
    CASE
        WHEN fa.is_discharged = 1
        THEN ROUND((CAST(fa.discharge_ts AS DATE) - CAST(fa.admission_ts AS DATE)) * 24, 2)
    END AS sql_los_hours,
    CASE
        WHEN fa.is_discharged = 1
        THEN ROUND(CAST(fa.discharge_ts AS DATE) - CAST(fa.admission_ts AS DATE), 4)
    END AS sql_los_days_exact,
    CASE
        WHEN fa.is_discharged = 1
        THEN TRUNC(fa.discharge_ts) - TRUNC(fa.admission_ts)
    END AS sql_los_calendar_nights,
    CASE
        WHEN fa.is_discharged = 1
        THEN GREATEST(1, TRUNC(fa.discharge_ts) - TRUNC(fa.admission_ts))
    END AS sql_los_billable_bed_days,
    fa.los_hours,
    fa.los_days_exact,
    fa.los_calendar_nights,
    fa.los_billable_bed_days
FROM FACT_ADMISSIONS fa
JOIN DIM_DEPARTMENT dd
    ON fa.department_id = dd.department_id
JOIN DIM_PATIENT dp
    ON fa.patient_id = dp.patient_id
JOIN DIM_DATE da
    ON fa.admission_date_key = da.date_key
LEFT JOIN DIM_DATE dc
    ON fa.discharge_date_key = dc.date_key;

-- ----------------------------------------------------------------------------
-- 2. VW_PATIENT_OVERLAPS
--    Analytic window verification of same-patient consecutive/overlapping stays
-- ----------------------------------------------------------------------------
CREATE OR REPLACE VIEW VW_PATIENT_OVERLAPS AS
WITH ordered_stays AS (
    SELECT
        admission_id,
        patient_id,
        department_id,
        admission_ts,
        discharge_ts,
        COALESCE(discharge_ts, TIMESTAMP '2025-12-31 23:59:59') AS effective_end_ts,
        has_patient_overlap_flag,
        overlap_resolution_note,
        LAG(admission_id) OVER (PARTITION BY patient_id ORDER BY admission_ts, admission_id) AS prev_admission_id,
        MAX(COALESCE(discharge_ts, TIMESTAMP '2025-12-31 23:59:59')) OVER (
            PARTITION BY patient_id
            ORDER BY admission_ts, admission_id
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS prev_max_end_ts
    FROM FACT_ADMISSIONS
)
SELECT
    admission_id,
    patient_id,
    department_id,
    admission_ts,
    discharge_ts,
    prev_admission_id,
    prev_max_end_ts,
    CASE
        WHEN prev_max_end_ts IS NOT NULL AND admission_ts < prev_max_end_ts THEN 1
        ELSE 0
    END AS is_unresolved_overlap,
    has_patient_overlap_flag,
    overlap_resolution_note
FROM ordered_stays;

-- ----------------------------------------------------------------------------
-- 3. VW_DAILY_BED_OCCUPANCY
--    Daily midnight census occupancy % by Date x Department (2025 reporting year)
--    Half-open interval [TRUNC(admission_ts), TRUNC(discharge_ts))
--    Active open stays remain occupied through reporting cutoff (2025-12-31)
-- ----------------------------------------------------------------------------
CREATE OR REPLACE VIEW VW_DAILY_BED_OCCUPANCY AS
SELECT
    d.date_key,
    d.full_date,
    d.year_month,
    d.month_num,
    d.month_name,
    d.day_name,
    d.is_weekend,
    dept.department_id,
    dept.department_name,
    dept.service_line,
    COUNT(CASE
        WHEN TRUNC(fa.admission_ts) <= d.full_date
         AND (fa.is_active_stay = 1 OR TRUNC(fa.discharge_ts) > d.full_date)
        THEN 1
    END) AS midnight_occupied_beds,
    dept.total_beds AS available_beds,
    ROUND(
        COUNT(CASE
            WHEN TRUNC(fa.admission_ts) <= d.full_date
             AND (fa.is_active_stay = 1 OR TRUNC(fa.discharge_ts) > d.full_date)
            THEN 1
        END) * 100.0 / dept.total_beds,
        2
    ) AS occupancy_pct,
    COUNT(CASE WHEN TRUNC(fa.admission_ts) = d.full_date THEN 1 END) AS admissions_on_day,
    COUNT(CASE WHEN fa.is_discharged = 1 AND TRUNC(fa.discharge_ts) = d.full_date THEN 1 END) AS discharges_on_day,
    COUNT(CASE WHEN fa.is_same_day_discharge = 1 AND TRUNC(fa.admission_ts) = d.full_date THEN 1 END) AS same_day_visits,
    COUNT(CASE WHEN fa.is_active_stay = 1 AND TRUNC(fa.admission_ts) <= d.full_date THEN 1 END) AS active_open_stays,
    CASE
        WHEN ROUND(
            COUNT(CASE
                WHEN TRUNC(fa.admission_ts) <= d.full_date
                 AND (fa.is_active_stay = 1 OR TRUNC(fa.discharge_ts) > d.full_date)
                THEN 1
            END) * 100.0 / dept.total_beds,
            2
        ) >= dept.peak_threshold_pct
        THEN 1
        ELSE 0
    END AS is_peak_load_day
FROM DIM_DATE d
CROSS JOIN DIM_DEPARTMENT dept
LEFT JOIN FACT_ADMISSIONS fa
    ON fa.department_id = dept.department_id
   AND TRUNC(fa.admission_ts) <= d.full_date
   AND (fa.is_active_stay = 1 OR TRUNC(fa.discharge_ts) >= d.full_date)
WHERE d.in_reporting_year = 1
GROUP BY
    d.date_key,
    d.full_date,
    d.year_month,
    d.month_num,
    d.month_name,
    d.day_name,
    d.is_weekend,
    dept.department_id,
    dept.department_name,
    dept.service_line,
    dept.total_beds,
    dept.peak_threshold_pct;

-- ----------------------------------------------------------------------------
-- 4. VW_MONTHLY_DEPT_KPI
--    Executive monthly rollup combining Occupancy %, ALOS, and Same-Day rates
-- ----------------------------------------------------------------------------
CREATE OR REPLACE VIEW VW_MONTHLY_DEPT_KPI AS
WITH occ_monthly AS (
    SELECT
        year_month,
        month_num,
        month_name,
        department_id,
        department_name,
        SUM(midnight_occupied_beds) AS total_occupied_bed_nights,
        SUM(available_beds)         AS total_available_bed_days,
        ROUND(SUM(midnight_occupied_beds) * 100.0 / SUM(available_beds), 2) AS weighted_occupancy_pct,
        MAX(occupancy_pct)          AS peak_day_occupancy_pct,
        SUM(is_peak_load_day)       AS peak_load_days_count,
        SUM(admissions_on_day)      AS monthly_admissions,
        SUM(discharges_on_day)      AS monthly_discharges,
        SUM(same_day_visits)        AS monthly_same_day_visits
    FROM VW_DAILY_BED_OCCUPANCY
    GROUP BY year_month, month_num, month_name, department_id, department_name
),
los_monthly AS (
    SELECT
        TO_CHAR(discharge_ts, 'YYYY-MM') AS year_month,
        department_id,
        COUNT(*)                         AS completed_discharges,
        ROUND(AVG(los_days_exact), 4)    AS avg_los_days_exact,
        ROUND(AVG(los_calendar_nights), 2) AS avg_los_calendar_nights,
        SUM(is_same_day_discharge)       AS same_day_discharges
    FROM FACT_ADMISSIONS
    WHERE is_discharged = 1
      AND discharge_ts BETWEEN TIMESTAMP '2025-01-01 00:00:00' AND TIMESTAMP '2025-12-31 23:59:59'
    GROUP BY TO_CHAR(discharge_ts, 'YYYY-MM'), department_id
)
SELECT
    o.year_month,
    o.month_num,
    o.month_name,
    o.department_id,
    o.department_name,
    o.monthly_admissions,
    NVL(l.completed_discharges, 0) AS completed_discharges,
    NVL(l.same_day_discharges, 0)  AS same_day_discharges,
    ROUND(NVL(l.same_day_discharges, 0) * 100.0 / NULLIF(l.completed_discharges, 0), 2) AS same_day_rate_pct,
    l.avg_los_days_exact,
    l.avg_los_calendar_nights,
    o.total_occupied_bed_nights,
    o.total_available_bed_days,
    o.weighted_occupancy_pct,
    o.peak_day_occupancy_pct,
    o.peak_load_days_count
FROM occ_monthly o
LEFT JOIN los_monthly l
    ON o.year_month = l.year_month
   AND o.department_id = l.department_id;

-- ----------------------------------------------------------------------------
-- 5. VW_PEAK_LOAD_DAYS
--    Identifies & ranks hospital-wide and departmental surge days (>= 90% occ)
-- ----------------------------------------------------------------------------
CREATE OR REPLACE VIEW VW_PEAK_LOAD_DAYS AS
SELECT
    full_date,
    year_month,
    day_name,
    SUM(midnight_occupied_beds) AS hospital_occupied_beds,
    SUM(available_beds)         AS hospital_total_beds,
    ROUND(SUM(midnight_occupied_beds) * 100.0 / SUM(available_beds), 2) AS hospital_occupancy_pct,
    SUM(admissions_on_day)      AS total_admissions,
    SUM(discharges_on_day)      AS total_discharges,
    SUM(same_day_visits)        AS total_same_day_visits,
    DENSE_RANK() OVER (
        ORDER BY ROUND(SUM(midnight_occupied_beds) * 100.0 / SUM(available_beds), 2) DESC
    ) AS occupancy_rank
FROM VW_DAILY_BED_OCCUPANCY
GROUP BY full_date, year_month, day_name;
