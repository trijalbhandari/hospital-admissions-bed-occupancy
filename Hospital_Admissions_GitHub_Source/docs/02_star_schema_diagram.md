# Star Schema & Data Model Design

## 1. Architecture Overview

The warehouse follows a **Kimball-style Star Schema** tailored for both **event-level admission analytics** (`FACT_ADMISSIONS`) and **daily snapshot occupancy tracking** (`FACT_DAILY_OCCUPANCY`), conforming to shared dimensions (`DIM_DATE`, `DIM_DEPARTMENT`, `DIM_PATIENT`). Data quality anomalies caught during Python ingestion are routed to `STG_ADMISSIONS_DQ_EXCEPTIONS` for auditability.

---

## 2. Star-Schema Diagram

![Star Schema Architecture Diagram](../reports/figures/star_schema_diagram.png)

```mermaid
erDiagram
    DIM_DATE {
        NUMBER date_key PK "YYYYMMDD"
        DATE full_date
        NUMBER year_num
        NUMBER quarter_num
        VARCHAR2 quarter_label
        NUMBER month_num
        VARCHAR2 month_name
        VARCHAR2 month_short
        VARCHAR2 year_month
        NUMBER week_of_year
        NUMBER day_of_month
        NUMBER day_of_week_num
        VARCHAR2 day_name
        NUMBER is_weekend
    }

    DIM_DEPARTMENT {
        VARCHAR2 department_id PK
        VARCHAR2 department_name
        VARCHAR2 service_line
        NUMBER total_beds
        NUMBER target_occupancy_pct
        NUMBER peak_threshold_pct
    }

    DIM_PATIENT {
        VARCHAR2 patient_id PK
        VARCHAR2 age_group
        VARCHAR2 gender
        VARCHAR2 insurance_type
    }

    FACT_ADMISSIONS {
        VARCHAR2 admission_id PK
        VARCHAR2 patient_id FK
        VARCHAR2 department_id FK
        NUMBER admission_date_key FK
        NUMBER discharge_date_key FK "Nullable for active stays"
        TIMESTAMP admission_ts
        TIMESTAMP discharge_ts "Nullable for active stays"
        VARCHAR2 admission_type
        VARCHAR2 admission_status
        VARCHAR2 discharge_disposition
        VARCHAR2 primary_diagnosis_group
        VARCHAR2 bed_code
        NUMBER is_discharged
        NUMBER is_active_stay
        NUMBER is_same_day_discharge
        NUMBER has_patient_overlap_flag
        VARCHAR2 overlap_resolution_note
        NUMBER los_hours
        NUMBER los_days_exact
        NUMBER los_calendar_nights
        NUMBER los_billable_bed_days
    }

    FACT_DAILY_OCCUPANCY {
        NUMBER date_key PK,FK
        VARCHAR2 department_id PK,FK
        NUMBER midnight_occupied_beds
        NUMBER available_beds
        NUMBER occupancy_pct
        NUMBER admissions_on_day
        NUMBER discharges_on_day
        NUMBER same_day_visits
        NUMBER active_open_stays
        NUMBER is_peak_load_day
    }

    STG_ADMISSIONS_DQ_EXCEPTIONS {
        NUMBER exception_id PK
        VARCHAR2 raw_admission_id
        VARCHAR2 patient_id
        VARCHAR2 department_raw
        VARCHAR2 admission_ts_raw
        VARCHAR2 discharge_ts_raw
        VARCHAR2 admission_status_raw
        VARCHAR2 dq_rule_code
        VARCHAR2 dq_severity
        VARCHAR2 dq_description
        TIMESTAMP detected_at
    }

    DIM_DATE ||--o{ FACT_ADMISSIONS : "admission_date_key (active)"
    DIM_DATE ||--o{ FACT_ADMISSIONS : "discharge_date_key (inactive)"
    DIM_DEPARTMENT ||--o{ FACT_ADMISSIONS : "department_id"
    DIM_PATIENT ||--o{ FACT_ADMISSIONS : "patient_id"

    DIM_DATE ||--o{ FACT_DAILY_OCCUPANCY : "date_key"
    DIM_DEPARTMENT ||--o{ FACT_DAILY_OCCUPANCY : "department_id"
```

---

## 3. Table Grain & Relationship Notes

| Table | Role | Grain | Key Notes |
| :--- | :--- | :--- | :--- |
| `DIM_DATE` | Conformed Dimension | 1 row per calendar day (`2025-01-01` to `2025-12-31`) | Powers Month/Quarter/Day-of-Week slicers and drill-down (`Year -> Quarter -> Month -> Date`). |
| `DIM_DEPARTMENT` | Conformed Dimension | 1 row per hospital clinical department (6 departments) | Holds licensed `total_beds` (155 total) and `peak_threshold_pct` (90%). |
| `DIM_PATIENT` | Conformed Dimension | 1 row per unique `patient_id` | Supports demographic slicing without duplicating admission facts. |
| `FACT_ADMISSIONS` | Transaction Fact | 1 row per cleaned, non-quarantined hospital admission | Active relationship on `admission_date_key`; inactive relationship on `discharge_date_key` activated via `USERELATIONSHIP` in DAX for discharge-date ALOS. |
| `FACT_DAILY_OCCUPANCY` | Periodic Snapshot Fact | 1 row per `(date_key, department_id)` (`365 x 6 = 2,190` rows) | Pre-expanded census snapshot in CSV/Power BI and dynamically mirrored in Oracle via `VW_DAILY_BED_OCCUPANCY`. Guarantees fast, additive Occupancy % and Peak-Load Day identification. |
| `STG_ADMISSIONS_DQ_EXCEPTIONS` | Audit / Quarantine Table | 1 row per rejected or quarantined raw record | Captures inverted dates, unparseable timestamps, missing discharge dates on closed stays, exact duplicate IDs, and duplicate overlapping patient stays. |
