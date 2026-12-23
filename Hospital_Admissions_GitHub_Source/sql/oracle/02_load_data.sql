-- ============================================================================
-- Oracle SQL Load Script: Populate Dimensions & Load Star Schema Facts
-- ============================================================================
-- Option A (Recommended for full CSV dataset):
--   1. Run sql/oracle/01_ddl_star_schema.sql
--   2. Run SQL*Loader from sql/oracle/sqlldr/:
--        sqlldr userid=user/pass@db control=dim_date.ctl
--        sqlldr userid=user/pass@db control=dim_department.ctl
--        sqlldr userid=user/pass@db control=dim_patient.ctl
--        sqlldr userid=user/pass@db control=fact_admissions.ctl
--        sqlldr userid=user/pass@db control=fact_daily_occupancy.ctl
--        sqlldr userid=user/pass@db control=dq_exceptions.ctl
--
-- Option B (Pure SQL Dimension Bootstrap + SQL*Loader for Facts):
--   Use the statements below to populate DIM_DEPARTMENT and DIM_DATE
--   directly in Oracle SQL without CSV files, then load DIM_PATIENT and
--   FACT_ADMISSIONS via SQL*Loader or Oracle SQL Developer CSV Import.
-- ============================================================================

-- 1. Pure SQL Bootstrap for DIM_DEPARTMENT (idempotent MERGE)
MERGE INTO DIM_DEPARTMENT tgt
USING (
    SELECT 'DEPT_ICU'  AS department_id, 'Intensive Care Unit'   AS department_name, 'Critical Care'     AS service_line, 20 AS total_beds, 85.00 AS target_occupancy_pct, 90.00 AS peak_threshold_pct FROM DUAL UNION ALL
    SELECT 'DEPT_CARD', 'Cardiology',            'Specialty Medicine', 30, 85.00, 90.00 FROM DUAL UNION ALL
    SELECT 'DEPT_ORTH', 'Orthopedics',           'Surgical',           25, 85.00, 90.00 FROM DUAL UNION ALL
    SELECT 'DEPT_GENM', 'General Medicine',      'Internal Medicine',  45, 85.00, 90.00 FROM DUAL UNION ALL
    SELECT 'DEPT_PEDS', 'Pediatrics',            'Maternal & Child',   20, 85.00, 90.00 FROM DUAL UNION ALL
    SELECT 'DEPT_EMER', 'Emergency Observation', 'Acute Care',         15, 85.00, 90.00 FROM DUAL
) src
ON (tgt.department_id = src.department_id)
WHEN MATCHED THEN
    UPDATE SET
        tgt.department_name      = src.department_name,
        tgt.service_line         = src.service_line,
        tgt.total_beds           = src.total_beds,
        tgt.target_occupancy_pct = src.target_occupancy_pct,
        tgt.peak_threshold_pct   = src.peak_threshold_pct
WHEN NOT MATCHED THEN
    INSERT (department_id, department_name, service_line, total_beds, target_occupancy_pct, peak_threshold_pct)
    VALUES (src.department_id, src.department_name, src.service_line, src.total_beds, src.target_occupancy_pct, src.peak_threshold_pct);

-- 2. Pure SQL Calendar Generation for DIM_DATE (2024-12-01 through 2025-12-31)
MERGE INTO DIM_DATE tgt
USING (
    SELECT
        TO_NUMBER(TO_CHAR(dt, 'YYYYMMDD')) AS date_key,
        dt AS full_date,
        EXTRACT(YEAR FROM dt) AS year_num,
        TO_NUMBER(TO_CHAR(dt, 'Q')) AS quarter_num,
        TO_CHAR(dt, 'YYYY') || '-Q' || TO_CHAR(dt, 'Q') AS quarter_label,
        EXTRACT(MONTH FROM dt) AS month_num,
        TRIM(TO_CHAR(dt, 'Month', 'NLS_DATE_LANGUAGE=ENGLISH')) AS month_name,
        TO_CHAR(dt, 'Mon', 'NLS_DATE_LANGUAGE=ENGLISH') AS month_short,
        TO_CHAR(dt, 'YYYY-MM') AS year_month,
        TO_NUMBER(TO_CHAR(dt, 'WW')) AS week_of_year,
        EXTRACT(DAY FROM dt) AS day_of_month,
        1 + TRUNC(dt) - TRUNC(dt, 'IW') AS day_of_week_num,
        TRIM(TO_CHAR(dt, 'Day', 'NLS_DATE_LANGUAGE=ENGLISH')) AS day_name,
        CASE WHEN (1 + TRUNC(dt) - TRUNC(dt, 'IW')) >= 6 THEN 1 ELSE 0 END AS is_weekend,
        CASE WHEN dt BETWEEN DATE '2025-01-01' AND DATE '2025-12-31' THEN 1 ELSE 0 END AS in_reporting_year
    FROM (
        SELECT DATE '2024-12-01' + LEVEL - 1 AS dt
        FROM DUAL
        CONNECT BY LEVEL <= (DATE '2025-12-31' - DATE '2024-12-01' + 1)
    )
) src
ON (tgt.date_key = src.date_key)
WHEN NOT MATCHED THEN
    INSERT (
        date_key, full_date, year_num, quarter_num, quarter_label,
        month_num, month_name, month_short, year_month, week_of_year,
        day_of_month, day_of_week_num, day_name, is_weekend, in_reporting_year
    )
    VALUES (
        src.date_key, src.full_date, src.year_num, src.quarter_num, src.quarter_label,
        src.month_num, src.month_name, src.month_short, src.year_month, src.week_of_year,
        src.day_of_month, src.day_of_week_num, src.day_name, src.is_weekend, src.in_reporting_year
    );

COMMIT;

-- 3. Post-Load: Materialize FACT_DAILY_OCCUPANCY directly inside Oracle from VW_DAILY_BED_OCCUPANCY
--    (Run AFTER loading DIM_PATIENT & FACT_ADMISSIONS and creating 03_views_occupancy_and_kpis.sql)
-- TRUNCATE TABLE FACT_DAILY_OCCUPANCY;
-- INSERT INTO FACT_DAILY_OCCUPANCY (
--     date_key, department_id, midnight_occupied_beds, available_beds,
--     occupancy_pct, admissions_on_day, discharges_on_day, same_day_visits,
--     active_open_stays, is_peak_load_day
-- )
-- SELECT
--     date_key, department_id, midnight_occupied_beds, available_beds,
--     occupancy_pct, admissions_on_day, discharges_on_day, same_day_visits,
--     active_open_stays, is_peak_load_day
-- FROM VW_DAILY_BED_OCCUPANCY;
-- COMMIT;
