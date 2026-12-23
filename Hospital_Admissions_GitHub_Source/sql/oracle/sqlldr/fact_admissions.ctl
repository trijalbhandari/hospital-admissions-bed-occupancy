OPTIONS (SKIP=1, DIRECT=FALSE, ERRORS=50)
LOAD DATA
CHARACTERSET UTF8
INFILE '../../data/processed/fact_admissions.csv'
TRUNCATE INTO TABLE FACT_ADMISSIONS
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
    admission_id,
    patient_id,
    department_id,
    admission_date_key,
    discharge_date_key      NULLIF discharge_date_key=BLANKS,
    admission_ts            TIMESTAMP "YYYY-MM-DD HH24:MI:SS",
    discharge_ts            TIMESTAMP "YYYY-MM-DD HH24:MI:SS" NULLIF discharge_ts=BLANKS,
    admission_type,
    admission_status,
    discharge_disposition,
    primary_diagnosis_group,
    bed_code,
    is_discharged,
    is_active_stay,
    is_same_day_discharge,
    has_patient_overlap_flag,
    overlap_resolution_note NULLIF overlap_resolution_note=BLANKS,
    los_hours               NULLIF los_hours=BLANKS,
    los_days_exact          NULLIF los_days_exact=BLANKS,
    los_calendar_nights     NULLIF los_calendar_nights=BLANKS,
    los_billable_bed_days   NULLIF los_billable_bed_days=BLANKS
)
