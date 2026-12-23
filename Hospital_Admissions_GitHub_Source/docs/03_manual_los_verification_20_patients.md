# Manual Length of Stay (LOS) Verification — 20 Benchmark Patients

## Purpose

To guarantee that Python timestamp parsing, Oracle SQL `DATE`/`TIMESTAMP` arithmetic, and Power BI DAX measures agree with clinical reality on every edge case, **20 benchmark patients (`P9001`–`P9020`, covering 23 raw admission records)** were manually calculated by hand and cross-checked programmatically via `src/verify_outputs.py` and `tests/test_cleaning.py`.

Machine-readable audit output: [`data/validation/manual_20_patients_audit.csv`](../data/validation/manual_20_patients_audit.csv)

---

## Formulas Used for Manual Calculation

For every discharged admission (`discharge_ts IS NOT NULL` and `discharge_ts >= admission_ts`):

- **LOS Hours** = `(discharge_ts - admission_ts)` in exact hours, rounded to 2 decimals.
- **LOS Exact Days** = `ROUND(LOS Hours / 24, 4)`.
- **LOS Calendar Nights** = `TRUNC(discharge_ts) - TRUNC(admission_ts)` (0 for same-day discharges).
- **LOS Billable Bed-Days** = `MAX(1, LOS Calendar Nights)` (minimum 1 bed-day for same-day discharges).

---

## 20-Patient Manual Audit Table

| Patient ID | Admission ID | Dept | Raw Admission TS | Raw Discharge TS | Edge Case / Scenario | Manual Hours | Manual Exact Days | Manual Nights | Manual Billable Days | Pipeline Disposition | Verification |
| :--- | :--- | :--- | :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :---: |
| `P9001` | `ADM9001` | Cardiology | `2025-01-05 08:00` | `2025-01-08 14:00` | Standard multi-day stay (3d 6h) | `78.00` | `3.2500` | `3` | `3` | `KEPT` | PASS |
| `P9002` | `ADM9002` | Gen Med | `2025-02-10 10:30` | `2025-02-15 10:30` | Exact integer stay (5d 0h) | `120.00` | `5.0000` | `5` | `5` | `KEPT` | PASS |
| `P9003` | `ADM9003` | Orthopedics | `2025-02-27 18:00` | `2025-03-02 06:00` | Non-leap Feb -> Mar boundary (2d 12h) | `60.00` | `2.5000` | `3` | `3` | `KEPT` | PASS |
| `P9004` | `ADM9004` | Emergency Obs | `2025-03-14 08:00` | `2025-03-14 14:00` | **Same-day discharge** (6h) | `6.00` | `0.2500` | `0` | `1` | `KEPT` | PASS |
| `P9005` | `ADM9005` | Pediatrics | `2025-04-03 07:30` | `2025-04-03 18:45` | **Same-day discharge** (11h 15m) | `11.25` | `0.4688` | `0` | `1` | `KEPT` | PASS |
| `P9006` | `ADM9006` | Cardiology | `19/05/2025 09:00` | `19/05/2025 12:00` | **Same-day** + `DD/MM/YYYY` format (3h) | `3.00` | `0.1250` | `0` | `1` | `KEPT` | PASS |
| `P9007` | `ADM9007` | ICU | `2025-12-28 11:00` | *(blank, ACTIVE)* | **Missing discharge** (valid active stay; 4 census nights Dec 28–31) | `NULL` | `NULL` | `NULL` | `NULL` | `KEPT_ACTIVE` | PASS |
| `P9008` | `ADM9008` | Gen Med | `2025-12-30 22:00` | *(blank, ACTIVE)* | **Missing discharge** (valid active stay; 2 census nights Dec 30–31) | `NULL` | `NULL` | `NULL` | `NULL` | `KEPT_ACTIVE` | PASS |
| `P9009` | `ADM9009` | Gen Med | `2025-06-15 09:00` | *(blank, DISCHARGED)* | **Missing discharge anomaly** on closed stay | `NULL` | `NULL` | `NULL` | `NULL` | `QUARANTINED` | PASS |
| `P9010` | `ADM9010` | Emergency Obs | `2025-07-10 08:00` | `2025-07-12 14:00` *(capped `2025-07-11 20:00`)* | **Overlapping transfer source** (capped at `ADM9011` start) | `36.00` | `1.5000` | `1` | `1` | `KEPT (Overlap Flag=1)` | PASS |
| `P9010` | `ADM9011` | ICU | `2025-07-11 20:00` | `2025-07-15 20:00` | **Overlapping transfer target** (4d 0h) | `96.00` | `4.0000` | `4` | `4` | `KEPT (Overlap Flag=1)` | PASS |
| `P9011` | `ADM9012` | Cardiology | `2025-08-05 10:00` | `2025-08-09 10:00` | **Same-dept overlap** primary stay retained (4d 0h) | `96.00` | `4.0000` | `4` | `4` | `KEPT (Overlap Flag=1)` | PASS |
| `P9011` | `ADM9013` | Cardiology | `2025-08-06 09:00` | `2025-08-08 15:00` | **Same-dept nested duplicate overlap** | `NULL` | `NULL` | `NULL` | `NULL` | `QUARANTINED` | PASS |
| `P9012` | `ADM9014` | Orthopedics | `09-18-2025 14:00` | `09-21-2025 08:00` | Mixed `MM-DD-YYYY` format (2d 18h) | `66.00` | `2.7500` | `3` | `3` | `KEPT` | PASS |
| `P9013` | `ADM9015` | `  cardio ` -> Card | `25/10/2025 06:00` | `28/10/2025 12:00` | Mixed `DD/MM/YYYY` + messy dept label (3d 6h) | `78.00` | `3.2500` | `3` | `3` | `KEPT` | PASS |
| `P9014` | `ADM9016` *(x2)* | Pediatrics | `2025-05-01 12:00` | `2025-05-04 00:00` | Exact duplicate `admission_id` (2d 12h; 2nd row removed) | `60.00` | `2.5000` | `3` | `3` | `KEPT_AND_DUP_REMOVED` | PASS |
| `P9015` | `ADM9017` | Orthopedics | `2025-11-12 16:00` | `2025-11-10 09:00` | **Inverted dates / Negative LOS** (-2d 7h) | `NULL` | `NULL` | `NULL` | `NULL` | `QUARANTINED` | PASS |
| `P9016` | `ADM9018` | ICU | `2025-10-25 09:00` | `2025-11-08 09:00` | Long ICU stay crossing Oct -> Nov (14d 0h) | `336.00` | `14.0000` | `14` | `14` | `KEPT` | PASS |
| `P9017` | `ADM9019` | Emergency Obs | `2025-04-20 22:00` | `2025-04-21 10:00` | Overnight <24h stay crossing midnight (12h = 1 night, NOT same-day) | `12.00` | `0.5000` | `1` | `1` | `KEPT` | PASS |
| `P9018` | `ADM9020` | Emergency Obs | `2025-06-02 08:00` | `2025-06-02 12:00` | Same-day discharge before evening readmission (4h) | `4.00` | `0.1667` | `0` | `1` | `KEPT` | PASS |
| `P9018` | `ADM9021` | Gen Med | `2025-06-02 18:00` | `2025-06-05 18:00` | Non-overlapping evening readmission (6h gap; 3d 0h) | `72.00` | `3.0000` | `3` | `3` | `KEPT` | PASS |
| `P9019` | `ADM9022` | Gen Med | `2025-12-24 15:00` | `2025-12-29 09:00` | Holiday peak-load inpatient stay (4d 18h) | `114.00` | `4.7500` | `5` | `5` | `KEPT` | PASS |
| `P9020` | `ADM9023` | Emergency Obs | `2025-12-31 07:00` | `2025-12-31 19:00` | Year-end same-day discharge on cutoff date (12h) | `12.00` | `0.5000` | `0` | `1` | `KEPT` | PASS |

---

## Key Audit Takeaways

1. **Same-Day Discharges vs. Overnight <24h Stays (`P9004` vs `P9017`):**
   - `P9004` (`08:00 -> 14:00`, 6h) stays on one date: `los_calendar_nights = 0`, `is_same_day_discharge = 1`, `los_billable_bed_days = 1`.
   - `P9017` (`22:00 -> 10:00` next day, 12h) crosses midnight: `los_calendar_nights = 1`, `is_same_day_discharge = 0`.
2. **Overlapping Stays (`P9010` vs `P9011` vs `P9018`):**
   - `P9010` illustrates a cross-department transfer where the ER stay wasn't closed until 18 hours after ICU intake—capping ER's end at `2025-07-11 20:00` prevents double-counting bed occupancy on `2025-07-11` while preserving total hospital LOS (`1.50 + 4.00 = 5.50` days).
   - `P9011` illustrates a same-department nested duplicate stay (`ADM9013`), which is quarantined rather than capped.
   - `P9018` confirms that two same-day admissions separated by a 6-hour discharge gap are NOT flagged as overlapping.
3. **Missing Discharge Dates (`P9007`, `P9008` vs `P9009`):**
   - `P9007` and `P9008` (`ACTIVE`) remain in `FACT_ADMISSIONS` with `NULL` LOS and contribute occupied bed-nights through `2025-12-31`.
   - `P9009` (`DISCHARGED` with missing timestamp) is quarantined so it never biases ALOS or permanently inflates occupancy.
