// ============================================================================
// Power Query M Scripts (Power BI Desktop)
// Supports Option A (Processed CSV files) OR Option B (Live Oracle Database)
// Update pDataFolder or pOracleServer parameters before refreshing.
// ============================================================================

// --- Shared Parameter (Edit path in Power BI Manage Parameters) ---
// pDataFolder = "C:\Users\Trijal\.gemini\antigravity\scratch\hospital-admissions-bed-occupancy\data\processed\" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]

// 1. DIM_DATE (CSV)
let
    Source = Csv.Document(File.Contents(pDataFolder & "dim_date.csv"), [Delimiter=",", Columns=15, Encoding=65001, QuoteStyle=QuoteStyle.None]),
    PromotedHeaders = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Typed = Table.TransformColumnTypes(PromotedHeaders, {
        {"date_key", Int64.Type}, {"full_date", type date}, {"year_num", Int64.Type},
        {"quarter_num", Int64.Type}, {"quarter_label", type text}, {"month_num", Int64.Type},
        {"month_name", type text}, {"month_short", type text}, {"year_month", type text},
        {"week_of_year", Int64.Type}, {"day_of_month", Int64.Type}, {"day_of_week_num", Int64.Type},
        {"day_name", type text}, {"is_weekend", Int64.Type}, {"in_reporting_year", Int64.Type}
    }),
    Filtered2025 = Table.SelectRows(Typed, each true)
in
    Filtered2025

// 2. DIM_DEPARTMENT (CSV)
let
    Source = Csv.Document(File.Contents(pDataFolder & "dim_department.csv"), [Delimiter=",", Columns=6, Encoding=65001, QuoteStyle=QuoteStyle.None]),
    PromotedHeaders = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Typed = Table.TransformColumnTypes(PromotedHeaders, {
        {"department_id", type text}, {"department_name", type text}, {"service_line", type text},
        {"total_beds", Int64.Type}, {"target_occupancy_pct", type number}, {"peak_threshold_pct", type number}
    })
in
    Typed

// 3. DIM_PATIENT (CSV)
let
    Source = Csv.Document(File.Contents(pDataFolder & "dim_patient.csv"), [Delimiter=",", Columns=4, Encoding=65001, QuoteStyle=QuoteStyle.None]),
    PromotedHeaders = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Typed = Table.TransformColumnTypes(PromotedHeaders, {
        {"patient_id", type text}, {"age_group", type text}, {"gender", type text}, {"insurance_type", type text}
    })
in
    Typed

// 4. FACT_ADMISSIONS (CSV)
let
    Source = Csv.Document(File.Contents(pDataFolder & "fact_admissions.csv"), [Delimiter=",", Columns=21, Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    PromotedHeaders = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Typed = Table.TransformColumnTypes(PromotedHeaders, {
        {"admission_id", type text}, {"patient_id", type text}, {"department_id", type text},
        {"admission_date_key", Int64.Type}, {"discharge_date_key", Int64.Type},
        {"admission_ts", type datetime}, {"discharge_ts", type datetime},
        {"admission_type", type text}, {"admission_status", type text},
        {"discharge_disposition", type text}, {"primary_diagnosis_group", type text},
        {"bed_code", type text}, {"is_discharged", Int64.Type}, {"is_active_stay", Int64.Type},
        {"is_same_day_discharge", Int64.Type}, {"has_patient_overlap_flag", Int64.Type},
        {"overlap_resolution_note", type text}, {"los_hours", type number},
        {"los_days_exact", type number}, {"los_calendar_nights", Int64.Type},
        {"los_billable_bed_days", Int64.Type}
    })
in
    Typed

// 5. FACT_DAILY_OCCUPANCY (CSV)
let
    Source = Csv.Document(File.Contents(pDataFolder & "fact_daily_occupancy.csv"), [Delimiter=",", Columns=10, Encoding=65001, QuoteStyle=QuoteStyle.None]),
    PromotedHeaders = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Typed = Table.TransformColumnTypes(PromotedHeaders, {
        {"date_key", Int64.Type}, {"department_id", type text},
        {"midnight_occupied_beds", Int64.Type}, {"available_beds", Int64.Type},
        {"occupancy_pct", type number}, {"admissions_on_day", Int64.Type},
        {"discharges_on_day", Int64.Type}, {"same_day_visits", Int64.Type},
        {"active_open_stays", Int64.Type}, {"is_peak_load_day", Int64.Type}
    })
in
    Typed

// 6. STG_ADMISSIONS_DQ_EXCEPTIONS (CSV)
let
    Source = Csv.Document(File.Contents(pDataFolder & "dq_exceptions.csv"), [Delimiter=",", Columns=11, Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    PromotedHeaders = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Typed = Table.TransformColumnTypes(PromotedHeaders, {
        {"exception_id", Int64.Type}, {"raw_admission_id", type text}, {"patient_id", type text},
        {"department_raw", type text}, {"admission_ts_raw", type text}, {"discharge_ts_raw", type text},
        {"admission_status_raw", type text}, {"dq_rule_code", type text},
        {"dq_severity", type text}, {"dq_description", type text}, {"detected_at", type datetime}
    })
in
    Typed

// ============================================================================
// Option B: Direct Oracle Database Connector Example (replace server/service)
// ============================================================================
/*
let
    Source = Oracle.Database("localhost:1521/XEPDB1", [HierarchicalNavigation=true]),
    Schema = Source{[Schema="HOSPITAL_DW"]}[Data],
    FactDailyOcc = Schema{[Name="VW_DAILY_BED_OCCUPANCY"]}[Data]
in
    FactDailyOcc
*/
