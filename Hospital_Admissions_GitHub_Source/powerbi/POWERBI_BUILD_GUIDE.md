# Power BI Desktop Build Guide (`.pbix`)

> **Note:** Because `.pbix` files are proprietary binary archives authored interactively inside Power BI Desktop (which is not installed in the headless build environment), this folder provides the complete **Power Query M scripts** (`power_query_m_scripts.m`), **DAX measure library** (`dax_measures.dax`), and step-by-step layout instructions to assemble and save `powerbi/Hospital_Admissions_Occupancy_Dashboard.pbix`.

---

## Step 1: Load Tables into Power BI Desktop

1. Open **Power BI Desktop** -> **Transform data** -> **Manage Parameters** -> **New Parameter**:
   - Name: `pDataFolder`
   - Type: `Text`
   - Current Value: `<repo_path>\data\processed\` (include trailing slash)
2. Create 6 Blank Queries in Power Query Editor and paste each section from `powerbi/power_query_m_scripts.m`:
   - `DIM_DATE`
   - `DIM_DEPARTMENT`
   - `DIM_PATIENT`
   - `FACT_ADMISSIONS`
   - `FACT_DAILY_OCCUPANCY`
   - `STG_ADMISSIONS_DQ_EXCEPTIONS`
   *(Alternatively, switch to Option B in `power_query_m_scripts.m` to connect directly to Oracle `VW_DAILY_BED_OCCUPANCY` and `FACT_ADMISSIONS`.)*
3. Click **Close & Apply**.

---

## Step 2: Configure Star-Schema Relationships & Hierarchies

In **Model view**, create the following relationships (all Single-direction, `1:*`):

| From (Many) | To (One) | Status |
| :--- | :--- | :--- |
| `FACT_ADMISSIONS[department_id]` | `DIM_DEPARTMENT[department_id]` | **Active** |
| `FACT_ADMISSIONS[patient_id]` | `DIM_PATIENT[patient_id]` | **Active** |
| `FACT_ADMISSIONS[admission_date_key]` | `DIM_DATE[date_key]` | **Active** |
| `FACT_ADMISSIONS[discharge_date_key]` | `DIM_DATE[date_key]` | **Inactive** (used via `USERELATIONSHIP`) |
| `FACT_DAILY_OCCUPANCY[date_key]` | `DIM_DATE[date_key]` | **Active** |
| `FACT_DAILY_OCCUPANCY[department_id]` | `DIM_DEPARTMENT[department_id]` | **Active** |

### Sort & Hierarchy Setup
- Select `DIM_DATE[month_name]` -> **Sort by column** -> `DIM_DATE[month_num]`.
- Select `DIM_DATE[month_short]` -> **Sort by column** -> `DIM_DATE[month_num]`.
- Select `DIM_DATE[day_name]` -> **Sort by column** -> `DIM_DATE[day_of_week_num]`.
- Create **Calendar Drill-Down Hierarchy** on `DIM_DATE`:
  `quarter_label` -> `month_name` -> `full_date`
- Create **Department Drill-Down Hierarchy** on `DIM_DEPARTMENT`:
  `service_line` -> `department_name`

---

## Step 3: Add DAX Measures

1. In **Home** -> **Enter data**, create an empty table named `_Measures` (and hide its placeholder column after adding the first measure).
2. Copy and paste all measures from `powerbi/dax_measures.dax`.
3. Format percentage measures (`Bed Occupancy %`, `Same-Day Discharge Rate %`, `Target Occupancy %`) as `0.00%` and decimal ALOS measures as `0.00`.

---

## Step 4: Build Dashboard Pages (with Slicers & Drill-Down)

### Global Slicers (Top Filter Bar on Every Page — Synced via *Sync Slicers*)
- **Department Slicer:** `DIM_DEPARTMENT[department_name]` (Dropdown / Tile with Multi-select + Select All)
- **Month Slicer:** `DIM_DATE[month_short]` (Tile or Dropdown sorted by `month_num`)
- **Reporting Year Filter (Page/Report filter):** `DIM_DATE[in_reporting_year] = 1` for occupancy & daily visuals

### Page 1: Executive Occupancy & ALOS Overview
- **KPI Cards (Top Row):**
  - `Total Admissions` (13,479)
  - `ALOS (Exact Days)` (2.97 days)
  - `Bed Occupancy %` (68.52%)
  - `Same-Day Discharge Rate %` (19.86%)
  - `Hospital Peak-Load Days (>=90%)` (9 days)
  - `Active Open Stays` (128)
- **Line + Clustered Column Chart (Drill-Down Enabled):**
  - X-axis: `Calendar Drill-Down Hierarchy` (`Quarter -> Month -> Date`)
  - Column Y-axis: `Occupied Bed-Nights` or `Total Admissions`
  - Line Y-axis: `Bed Occupancy %` (with horizontal constant line at `85%` Target and `90%` Peak Threshold)
- **Clustered Bar Chart:** `Bed Occupancy %` by `DIM_DEPARTMENT[department_name]` (conditional formatting: red >= 90%, amber >= 85%, teal < 85%)
- **Scatter / Combo Chart:** `ALOS (Exact Days)` vs `Bed Occupancy %` by `Department` (shows ICU high-ALOS + high-occupancy pressure vs Emergency Obs high-turnover same-day profile)

### Page 2: Peak-Load Days & Capacity Drill-Down
- **Matrix Visual (Drill-Down):**
  - Rows: `DIM_DATE[month_name]` -> `DIM_DATE[full_date]`
  - Columns: `DIM_DEPARTMENT[department_name]`
  - Values: `Bed Occupancy %`, `Peak-Load Dept-Day Events`
  - Conditional background color scale (`<80%` light blue, `85-90%` amber, `>=90%` crimson)
- **Top-N Peak-Load Days Table:**
  - Columns: `full_date`, `day_name`, `Occupied Bed-Nights`, `Available Bed-Days`, `Bed Occupancy %`, `Admissions`, `Same-Day Visits`
  - Visual-level Top N filter: Top 15 `full_date` by `Bed Occupancy %`
- **Weekday vs Weekend Bar Chart:** `Bed Occupancy %` by `DIM_DATE[day_name]`

### Page 3: Data Quality & Edge-Case Audit
- **KPI Cards:** `Quarantined DQ Records` (60), `Active Open Stays` (128), `Same-Day Discharges` (2,652), `Overlap-Adjusted Stays`
- **Bar Chart:** `Quarantined DQ Records` by `STG_ADMISSIONS_DQ_EXCEPTIONS[dq_rule_code]`
- **Detail Audit Table (with Patient Drill-Through):**
  - Filterable to `P9001`–`P9020` to inspect the 20 manual verification benchmark patients directly inside Power BI!

---

## Step 5: Reconcile & Save

Verify your unfiltered Power BI cards match these exact audited figures before saving as `powerbi/Hospital_Admissions_Occupancy_Dashboard.pbix`:
- Total Cleaned Admissions: **13,479**
- Completed Discharges: **13,351**
- Active Open Stays: **128**
- Same-Day Discharges: **2,652** (**19.86%** of completed discharges)
- ALOS (Exact Days): **2.97** (`2.9703`)
- ALOS (Calendar Nights): **2.95** (`2.9456`)
- Weighted Bed Occupancy % (2025): **68.52%**
- Peak Hospital Day: **2025-12-26** (**97.42%**, 151/155 beds)
