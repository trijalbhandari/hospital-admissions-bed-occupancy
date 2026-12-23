# Executive Insights Summary — Hospital Admissions & Bed Occupancy (2025)

## 1. Headline KPIs (2025 Reporting Year)

| Metric | Value | Notes |
| :--- | :---: | :--- |
| **Total Cleaned Admissions** | **13,479** | Includes 128 active open stays at `2025-12-31` cutoff |
| **Completed Discharges** | **13,351** | Basis for Average Length of Stay (ALOS) |
| **Average Length of Stay (Exact Days)** | **2.97 days** | (`2.9703` exact fractional days; `2.9456` calendar nights) |
| **Weighted Bed Occupancy (%)** | **68.52%** | `38,767` occupied bed-nights / `56,575` available bed-days (155 beds) |
| **Same-Day Discharge Rate** | **19.86%** | `2,652` same-day turnarounds across completed discharges |
| **Hospital Peak-Load Days (>= 90%)** | **9 days** | Max single-day occupancy: **97.42%** (`151 / 155` beds on `2025-12-26`) |
| **Department Peak-Load Events (>= 90%)** | **307 dept-days** | Across all 6 departments (`2,190` dept-day observations) |

---

## 2. Department Capacity & Utilization Profile

![Department Occupancy and ALOS](figures/department_occupancy_and_alos.png)

| Department | Beds | Admissions | ALOS (Exact Days) | Same-Day Rate | Weighted Occupancy % | Max Daily Occupancy % | Peak-Load Days (>=90%) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Intensive Care Unit** | 20 | 1,104 | 5.16 d | 3.40% | **76.23%** | 105.00% | **105** |
| **General Medicine** | 45 | 3,137 | 3.95 d | 9.42% | **73.57%** | 102.22% | 38 |
| **Orthopedics** | 25 | 2,001 | 3.47 d | 11.51% | **73.49%** | 104.00% | 59 |
| **Cardiology** | 30 | 2,246 | 3.46 d | 15.27% | **68.79%** | 103.33% | 59 |
| **Pediatrics** | 20 | 2,063 | 2.24 d | 19.67% | **60.99%** | 105.00% | 36 |
| **Emergency Observation** | 15 | 2,928 | 0.92 d | **46.43%** | **44.33%** | 100.00% | 10 |

### Key Departmental Findings
1. **Chronic ICU Pressure:** Despite having only 20 beds, **ICU** exhibits the highest weighted occupancy (**76.23%**), longest ALOS (**5.16 days**), and **105 peak-load days**—nearly **29%** of the entire year spent at >= 90% capacity, including temporary swing/overflow peaks at **105.00%** (21/20 beds).
2. **Surgical & Specialty Bottlenecks:** **Orthopedics** (`73.49%`, **59 peak days**) and **Cardiology** (`68.79%`, **59 peak days**) experience frequent localized surges despite moderate average occupancy, driven by clustered multi-day inpatient stays.
3. **High-Churn Observation Unit:** **Emergency Observation** handles **2,928 admissions** (second-highest volume) with **46.43%** discharged the same calendar day (`1,353` same-day discharges). Because midnight census excludes same-day turnarounds, its **44.33%** midnight occupancy understates daytime staffing load—yet surges still pushed midnight occupancy to **100.00%** on **10** days.

---

## 3. Monthly Seasonality & Peak-Load Day Analysis

![Monthly Occupancy Trend](figures/monthly_occupancy_trend.png)

![Department x Month Occupancy Heatmap](figures/peak_load_heatmap.png)

- **Winter Surge Window (Dec–Feb):** Peak occupancy occurs in **December (78.83%, 61 dept peak events)**, **February (77.10%, 44 events)**, and **January (75.48%, 49 events)**.
- **Secondary Surge Windows:** **July (72.74%, 32 events)** and **November (72.67%, 31 events)** show pronounced mid-summer and pre-holiday surges, whereas **May (59.13%)** and **August (60.54%)** provide slack capacity for maintenance or elective scheduling.
- **Weekday vs. Weekend Flow:** Weekday weighted occupancy averages **69.17%** (`9,703` admissions vs `9,354` discharges) compared with **66.90%** on weekends (`3,311` admissions vs `3,642` discharges), confirming net weekday bed accumulation and weekend discharge clearing.
- **Highest Hospital-Wide Peak-Load Days:**
  1. `2025-12-26` (Friday): **97.42%** (`151 / 155` beds occupied)
  2. `2025-11-28` (Friday): **94.84%** (`147 / 155` beds occupied)
  3. `2025-01-21` (Tuesday): **93.55%** (`145 / 155` beds occupied)
  4. `2025-12-22` (Monday) & `2025-02-13` (Thursday): **92.26%** (`143 / 155` beds occupied)

---

## 4. Operational Recommendations

1. **ICU Step-Down Protocol & Flex Capacity:** Establish fast-track step-down transfers from **ICU** to **General Medicine** / **Cardiology** telemetry beds when ICU crosses **85%** (`17/20` beds) to prevent recurring `100%–105%` overflow events.
2. **Smooth Elective Surgical Scheduling:** Shift elective **Orthopedics** and **Cardiology** procedures away from winter surge weeks (Jan 14–21, Feb 10–16, Dec 18–26) and post-holiday Fridays (`2025-11-28`, `2025-12-26`) into lower-load spring/late-summer weeks (May & August).
3. **Dual-KPI Monitoring for Emergency Observation:** Track **Daily Same-Day Visits** alongside **Midnight Occupancy %** in Power BI so daytime nursing shifts in **Emergency Observation** reflect the **46.43%** same-day turnover load.
4. **Enforce Discharge Timestamp Capture at Source:** Automated EHR validation blocking `"DISCHARGED"` status commits without a valid `discharge_ts >= admission_ts` eliminates the 27 timestamp anomalies (`17` missing discharge + `10` inverted dates) caught downstream.
