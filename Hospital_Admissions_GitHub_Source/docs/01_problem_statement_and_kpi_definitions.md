# Problem Statement and KPI Definitions

## 1. Business Context & Problem Statement

Hospitals operate under tight capacity constraints where uneven patient inflows, seasonal surges, and delayed discharges create bottlenecks across clinical departments. Without accurate visibility into **Length of Stay (LOS)** and **Daily Bed Occupancy**, hospital operations teams struggle to:

- Detect when departments approach or exceed safe capacity thresholds (e.g., >= 85% target utilization or >= 90% peak-load alert).
- Distinguish genuine inpatient bed-days from same-day turnarounds, open/ongoing admissions, and overlapping or duplicated administrative records.
- Forecast staffing needs and discharge planning around recurring peak-load days and monthly seasonality.

This project builds an end-to-end healthcare analytics pipeline—spanning **Python** data cleaning and validation, an **Oracle SQL** star-schema warehouse (`DDL`, `load`, `views`, `queries`), and a **Power BI** interactive occupancy dashboard—to deliver audited, reconciled KPIs across all departments and months.

---

## 2. Scope & Reporting Period

- **Reporting Window:** `2025-01-01` through `2025-12-31` (365 calendar days)
- **Report Cutoff Timestamp:** `2025-12-31 23:59:59`
- **Hospital Capacity:** 6 clinical departments totaling **155 licensed beds**:
  - **Intensive Care Unit (`DEPT_ICU`):** 20 beds
  - **Cardiology (`DEPT_CARD`):** 30 beds
  - **Orthopedics (`DEPT_ORTH`):** 25 beds
  - **General Medicine (`DEPT_GENM`):** 45 beds
  - **Pediatrics (`DEPT_PEDS`):** 20 beds
  - **Emergency Observation (`DEPT_EMER`):** 15 beds

---

## 3. Canonical KPI Definitions

All KPIs below are defined identically across **Python (`src/clean_admissions.py`)**, **Oracle SQL (`sql/oracle/03_views_occupancy_and_kpis.sql`)**, and **Power BI DAX (`powerbi/dax_measures.dax`)**.

| KPI | Formula / Rule | Edge-Case Treatment | Grain / Slicers |
| :--- | :--- | :--- | :--- |
| **Total Admissions** | Count of distinct valid `admission_id` records in `FACT_ADMISSIONS` | Exact raw duplicates and corrupted/unparseable date records are removed to `DQ_EXCEPTIONS` | Department, Month, Admission Type |
| **Completed Discharges** | Count of records where `is_discharged = 1` (`discharge_ts IS NOT NULL`) | Excludes active open stays (`is_active_stay = 1`) | Department, Month |
| **Active Open Stays** | Count of records where `is_active_stay = 1` (`admission_status = 'ACTIVE'` and `discharge_ts IS NULL`) | Included in daily bed occupancy from `admission_date` through cutoff date; excluded from completed ALOS | Department, Cutoff Snapshot |
| **Same-Day Discharges** | Count of records where `TRUNC(admission_ts) = TRUNC(discharge_ts)` (`is_same_day_discharge = 1`) | Tracked separately as day-turnover volume; `los_calendar_nights = 0`, `los_billable_bed_days = 1`, `los_days_exact = (discharge_ts - admission_ts)` | Department, Month |
| **Same-Day Discharge Rate (%)** | `(Same-Day Discharges / Completed Discharges) * 100` | Denominator uses completed discharges only | Department, Month |
| **LOS (Exact Days)** | `ROUND((discharge_ts - admission_ts) in hours / 24, 4)` | Only computed for `is_discharged = 1`; same-day stays retain fractional day duration (e.g., 6 hrs = `0.2500` days) | Admission, Patient |
| **LOS (Calendar Nights)** | `TRUNC(discharge_ts) - TRUNC(admission_ts)` | `0` for same-day discharges; aligns with midnight census bed-nights | Admission, Patient |
| **LOS (Billable Bed-Days)** | `GREATEST(1, TRUNC(discharge_ts) - TRUNC(admission_ts))` | Assigns minimum `1` bed-day to same-day discharges | Admission, Patient |
| **Average Length of Stay (ALOS — Exact Days)** | `AVG(los_days_exact)` across completed discharges (`is_discharged = 1`) | Excludes open stays and quarantined DQ anomalies so averages are not artificially truncated or inflated | Department, Discharge Month |
| **Average Length of Stay (ALOS — Calendar Nights)** | `AVG(los_calendar_nights)` across completed discharges (`is_discharged = 1`) | Secondary clinical benchmark reflecting overnight inpatient stays | Department, Discharge Month |
| **Midnight Occupied Beds (Daily)** | Count of `FACT_ADMISSIONS` on calendar date `d` where `TRUNC(admission_ts) <= d` AND (`is_active_stay = 1` OR `TRUNC(discharge_ts) > d`) | Uses half-open interval `[admit_date, discharge_date)` so discharge day frees the bed for incoming midnight census; active stays remain occupied through `2025-12-31` | Date, Department |
| **Available Bed-Days** | `SUM(DIM_DEPARTMENT.total_beds)` across selected dates and departments | Constant per department per calendar day (`155` beds/day hospital-wide) | Date, Month, Department |
| **Bed Occupancy (%)** | `(SUM(midnight_occupied_beds) / SUM(available_beds)) * 100` | Aggregating across days/departments uses total occupied bed-days divided by total available bed-days (weighted occupancy, not unweighted average of ratios) | Date, Month, Department |
| **Peak-Load Day Flag** | `1` when department or hospital `Bed Occupancy (%) >= 90.0%` (`peak_threshold_pct`) | Ranked via `DENSE_RANK()` to isolate top surge dates overall and per department | Date, Department |

---

## 4. Edge-Case Business Rules

1. **Same-Day Discharge (`TRUNC(admission_ts) = TRUNC(discharge_ts)`):**
   - Valid clinical event (common in Emergency Observation, Cardiology day procedures, and short Pediatrics stays).
   - Retained in `FACT_ADMISSIONS` with `is_same_day_discharge = 1`, `los_calendar_nights = 0`, `los_billable_bed_days = 1`, and exact `los_days_exact` derived from timestamps.
   - Excluded from midnight census (`admit_date <= d < discharge_date`) to prevent double-counting same-day bed turnover against the 24:00 census, while surfaced via the **Same-Day Visits** and **Same-Day Discharge %** KPIs.

2. **Missing Discharge Date (`discharge_ts IS NULL`):**
   - **Rule A — Legitimate Open Stay:** If `admission_status = 'ACTIVE'` and admission occurred near the reporting cutoff (or within a plausible active stay window), the stay is flagged `is_active_stay = 1`, `is_discharged = 0`. It is **excluded from completed ALOS** and **included in Daily Bed Occupancy %** up to `2025-12-31`.
   - **Rule B — Missing Discharge Anomaly:** If `admission_status = 'DISCHARGED'` (or status is inconsistent / blank) yet `discharge_ts` is missing, the record is quarantined to `DQ_EXCEPTIONS` (`rule_code = 'MISSING_DISCHARGE_FOR_CLOSED_STAY'`) and reported in the **Data Quality Report** so it never distorts ALOS or inflates occupancy indefinitely.

3. **Overlapping Stays:**
   - **Rule A — Exact Duplicate Records (`same admission_id`):** Deduplicated on `admission_id` (keeping the most complete/latest record) and logged to `DQ_EXCEPTIONS` (`DUPLICATE_ADMISSION_ID`).
   - **Rule B — Same-Patient Overlapping Admission Intervals (`patient_id` overlap):** Detected by sorting admissions per `patient_id` by `admission_ts` and checking if `current.admission_ts < previous.effective_discharge_ts`.
     - *Exact/near-identical duplicate admission window* (same patient, same department, overlapping start/end): quarantined as `DQ_PATIENT_OVERLAP_DUPLICATE`.
     - *Legitimate cross-department transfer or sequential overlap* (same patient overlapping across two departments): resolved by capping the earlier department stay's effective end timestamp at the new admission's `admission_ts` (`overlap_adjusted_flag = 1`) or flagging `has_patient_overlap_flag = 1` in `FACT_ADMISSIONS` so a single patient never occupies two hospital beds simultaneously in occupancy counts.

4. **Other Data Quality Guards:**
   - **Inverted Dates (`discharge_ts < admission_ts`):** Quarantined as `NEGATIVE_LOS_INVERTED_DATES`.
   - **Mixed Date Formats:** Normalized in Python (`YYYY-MM-DD HH:MM`, `DD/MM/YYYY HH:MM`, `MM-DD-YYYY HH:MM`, ISO-8601) before loading to Oracle `TIMESTAMP`.
   - **Department Name Standardization:** Whitespace trimming and canonical mapping (`"cardio"`, `"CARDIOLOGY "` -> `DEPT_CARD`).
