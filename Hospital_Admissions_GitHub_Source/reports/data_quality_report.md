# Data Quality & Edge-Case Audit Report

**Source Dataset:** `data/raw/hospital_admissions_raw.csv`  
**Cleaned Star Schema Output:** `data/processed/fact_admissions.csv`  
**Quarantine Log:** `data/processed/dq_exceptions.csv`  
**Machine-Readable Metrics:** `data/processed/data_quality_summary.json`

---

## 1. Ingestion & Cleansing Funnel Summary

| Pipeline Stage | Record Count | Notes |
| :--- | :---: | :--- |
| Raw admission records ingested | **13,539** | Includes 2024-12-20..31 carry-in stays + 2025 reporting year + 20 curated benchmark patients |
| Exact duplicate `admission_id` removed | **-19** | Logged as `DUPLICATE_ADMISSION_ID` |
| Unparseable / calendar-invalid dates quarantined | **-5** | Logged as `INVALID_DISCHARGE_DATE` (e.g., `TBD`, `2025-13-45`, `31/02/2025`) |
| Missing discharge on `DISCHARGED` rows quarantined | **-17** | Logged as `MISSING_DISCHARGE_FOR_CLOSED_STAY` |
| Inverted dates (`discharge_ts < admission_ts`) quarantined | **-10** | Logged as `NEGATIVE_LOS_INVERTED_DATES` |
| Same-patient duplicate overlapping stays quarantined | **-9** | Logged as `PATIENT_OVERLAP_DUPLICATE` |
| **Total Records Quarantined to `DQ_EXCEPTIONS`** | **60** | **0.44%** raw rejection rate; isolated cleanly from KPI tables |
| **Cleaned Records Loaded to `FACT_ADMISSIONS`** | **13,479** | **99.56%** retention across **5,068** distinct patients |

---

## 2. In-Place Normalization & Edge-Case Handling

| Transformation / Edge Case | Count | Business Rule Applied |
| :--- | :---: | :--- |
| **Non-ISO timestamp strings normalized** | **3,248** | Parsed `DD/MM/YYYY HH:MM`, `MM-DD-YYYY HH:MM`, and ISO `T` variants deterministically using explicit shape dispatch (zero month/day swap ambiguity) |
| **Department labels standardized** | **485** | Trimmed whitespace and mapped aliases (`"  cardio "`, `"gen med"`, `"ER Obs"`, `"ICU"`) to canonical `DIM_DEPARTMENT` IDs |
| **Valid `ACTIVE` open stays (missing discharge)** | **128** | Preserved with `is_active_stay = 1`, `discharge_ts = NULL`; excluded from completed ALOS, counted in daily occupancy through `2025-12-31` |
| **Same-day discharges** | **2,652** | `TRUNC(admission_ts) = TRUNC(discharge_ts)` (`19.86%` of completed discharges); `los_calendar_nights = 0`, `los_billable_bed_days = 1`, exact fractional duration preserved |
| **Cross-department transfer overlaps adjusted** | **11** | Prior stay end timestamp capped at subsequent transfer `admission_ts` (`has_patient_overlap_flag = 1`), eliminating simultaneous double-bed occupancy |

---

## 3. Quarantine Breakdown by Rule Code

| DQ Rule Code | Severity | Count | Impact If Unhandled |
| :--- | :--- | :---: | :--- |
| `DUPLICATE_ADMISSION_ID` | `ERROR` | 19 | Overstates admission volume and inflates daily occupancy % |
| `MISSING_DISCHARGE_FOR_CLOSED_STAY` | `ERROR` | 17 | Ghosts occupy beds indefinitely through year-end, creating false 100%+ surges |
| `NEGATIVE_LOS_INVERTED_DATES` | `ERROR` | 10 | Pulls ALOS downward artificially and breaks SQL date constraints |
| `PATIENT_OVERLAP_DUPLICATE` | `WARNING` | 9 | Double-counts single patient in two beds within the same unit |
| `INVALID_DISCHARGE_DATE` | `ERROR` | 5 | Causes ETL/database load failures (`ORA-01843` / `ORA-01861`) |

---

## 4. Automated Reconciliation & Verification Results

- **20-Patient Manual LOS Audit (`docs/03_manual_los_verification_20_patients.md`):** **23 / 23** benchmark rows (**20 / 20** patients) **PASSED** exact comparison between manual calculation and pipeline output.
- **SQL-to-Python Reconciliation (`tests/test_sql_reconciliation.py`):** **2,190 / 2,190** daily department-date rows and all executive KPIs matched **100%** (`0` unresolved overlaps detected by analytic window checks).
- **Pytest Suite (`tests/test_cleaning.py`, `tests/test_sql_reconciliation.py`):** **5 / 5 tests PASSED**.
