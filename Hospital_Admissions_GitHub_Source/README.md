# Hospital Admissions and Bed Occupancy Dashboard

An end-to-end **Healthcare Operations Analytics** project covering **Python date handling & ETL**, an **Oracle SQL Star Schema warehouse** (`DDL`, `load`, `views`, `queries`), **Power BI KPIs & interactive build assets**, **20-patient manual LOS verification**, and **automated SQL-to-Python reconciliation**.

---

## Business Problem & Core KPIs

Hospital bed managers need reliable daily visibility into **Length of Stay (LOS)**, **Midnight Bed Occupancy (%)**, **Same-Day Turnover**, and **Peak-Load Surge Days (>= 90% capacity)** across clinical departments while handling messy EHR timestamp edge cases:

- **Same-day discharges:** Preserved with `is_same_day_discharge = 1`, `los_calendar_nights = 0`, `los_billable_bed_days = 1`, and exact fractional duration (`los_days_exact`), while separated from midnight census counts.
- **Missing discharge dates:** Valid `ACTIVE` open stays at cutoff (`2025-12-31`) stay in `FACT_ADMISSIONS` (`is_active_stay = 1`, excluded from completed ALOS, counted in daily occupancy); closed rows missing `discharge_ts` are quarantined to `STG_ADMISSIONS_DQ_EXCEPTIONS`.
- **Overlapping stays:** Cross-department transfer overlaps cap the prior stay's end timestamp at the incoming transfer's `admission_ts` (`has_patient_overlap_flag = 1`), while same-unit nested duplicates are quarantined.

Full definitions: [`docs/01_problem_statement_and_kpi_definitions.md`](docs/01_problem_statement_and_kpi_definitions.md)

---

## Key Results (2025 Reporting Year)

- **Raw Records Ingested:** `13,539` -> **Cleaned Admissions:** `13,479` (`60` quarantined to `dq_exceptions.csv`)
- **Completed Discharges:** `13,351` | **Active Open Stays:** `128` | **Same-Day Discharges:** `2,652` (`19.86%`)
- **Average Length of Stay (ALOS):** **2.97 days** (`2.9703` exact fractional days / `2.9456` calendar nights)
- **Weighted Bed Occupancy (155 Beds):** **68.52%** (`38,767` occupied bed-nights / `56,575` available bed-days)
- **Top Hospital Peak-Load Day:** **2025-12-26 (Friday)** at **97.42%** (`151 / 155` beds); `9` hospital-wide days >= 90% and `307` departmental peak-load events (>= 90%)
- **20-Patient Manual Verification:** `23 / 23` benchmark records (`P9001`–`P9020`) **PASSED** exact arithmetic audit

See [`reports/insights_summary.md`](reports/insights_summary.md) and [`reports/data_quality_report.md`](reports/data_quality_report.md).

---

## Star Schema Architecture

Model diagram & grain documentation: [`docs/02_star_schema_diagram.md`](docs/02_star_schema_diagram.md)

- **Dimensions:** `DIM_DATE`, `DIM_DEPARTMENT` (6 units, 155 beds), `DIM_PATIENT`
- **Facts:** `FACT_ADMISSIONS` (admission grain), `FACT_DAILY_OCCUPANCY` (daily census snapshot grain, also computed dynamically in Oracle via `VW_DAILY_BED_OCCUPANCY`)
- **Quarantine:** `STG_ADMISSIONS_DQ_EXCEPTIONS`

---

## Repository Structure

```text
hospital-admissions-bed-occupancy/
├── data/
│   ├── raw/                        # Synthetic raw hospital admissions & department capacities
│   ├── processed/                  # Cleaned Star Schema CSVs + dq_exceptions.csv + summary JSON
│   └── validation/                 # 20-patient manual LOS verification audit CSV
├── docs/
│   ├── 01_problem_statement_and_kpi_definitions.md
│   ├── 02_star_schema_diagram.md
│   ├── 03_manual_los_verification_20_patients.md
│   └── report/                     # Editable HTML report source & PDF generator scripts
├── notebooks/
│   └── 01_admissions_cleaning_and_eda.ipynb
├── powerbi/
│   ├── POWERBI_BUILD_GUIDE.md      # Step-by-step .pbix assembly & slicer/drill-down guide
│   ├── dax_measures.dax            # Complete DAX KPI library
│   └── power_query_m_scripts.m     # Power Query M scripts (CSV & Oracle connectors)
├── reports/
│   ├── data_quality_report.md
│   ├── insights_summary.md
│   └── figures/                    # Generated visual charts & Star Schema PNG
├── sql/
│   └── oracle/
│       ├── 01_ddl_star_schema.sql
│       ├── 02_load_data.sql
│       ├── 02b_load_benchmark_20_patients.sql
│       ├── 03_views_occupancy_and_kpis.sql
│       ├── 04_queries_analysis_and_validation.sql
│       └── sqlldr/                 # SQL*Loader .ctl files for bulk CSV load
├── src/
│   ├── generate_raw_data.py
│   ├── clean_admissions.py
│   ├── verify_outputs.py
│   ├── build_charts_and_notebook.py
│   └── render_star_schema.py
└── tests/
    ├── test_cleaning.py
    └── test_sql_reconciliation.py
```

---

## How to Run Locally

### 1. Python Pipeline, Report Reproduction & Tests

```powershell
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt

# Generate raw data, clean Star Schema exports, verify 20 patients, and build EDA notebook/charts
.\.venv\Scripts\python.exe -m src.generate_raw_data
.\.venv\Scripts\python.exe -m src.clean_admissions
.\.venv\Scripts\python.exe -m src.verify_outputs
.\.venv\Scripts\python.exe -m src.build_charts_and_notebook
.\.venv\Scripts\python.exe -m src.render_star_schema

# Run automated unit + SQL-reconciliation test suite (uses Python + SQLite 3.50.4)
.\.venv\Scripts\pytest.exe -v

# Optional: regenerate the formatted PDF project report from the editable HTML source
.\.venv\Scripts\python.exe docs\report\generate_report_html.py
.\.venv\Scripts\python.exe docs\report\build_report_pdf.py
```

### 2. Oracle SQL Warehouse

Run the scripts in `sql/oracle/` in order against Oracle 12c/19c/21c/23ai:
1. `01_ddl_star_schema.sql` — Create Star Schema tables, constraints, and indexes.
2. `02_load_data.sql` + `sql/oracle/sqlldr/*.ctl` — Bootstrap `DIM_DEPARTMENT`/`DIM_DATE` and bulk load processed CSVs (or run `02b_load_benchmark_20_patients.sql` in Oracle Live SQL for quick 20-patient validation).
3. `03_views_occupancy_and_kpis.sql` — Create `VW_ADMISSIONS_ENRICHED`, `VW_PATIENT_OVERLAPS`, `VW_DAILY_BED_OCCUPANCY`, `VW_MONTHLY_DEPT_KPI`, and `VW_PEAK_LOAD_DAYS`.
4. `04_queries_analysis_and_validation.sql` — Execute KPI rollups, peak-load rankings, and 20-patient LOS audit queries.

### 3. Power BI Dashboard (`.pbix`)

Follow [`powerbi/POWERBI_BUILD_GUIDE.md`](powerbi/POWERBI_BUILD_GUIDE.md) using [`powerbi/power_query_m_scripts.m`](powerbi/power_query_m_scripts.m) and [`powerbi/dax_measures.dax`](powerbi/dax_measures.dax) to assemble the 3-page dashboard with Department and Month slicers, Calendar/Department drill-down hierarchies, and reconciled KPI cards, then save as `powerbi/Hospital_Admissions_Occupancy_Dashboard.pbix`.

---

## Pushing to GitHub

```bash
git status
git remote add origin https://github.com/<your-username>/hospital-admissions-bed-occupancy.git
git branch -M main
git push -u origin main
```
