OPTIONS (SKIP=1, DIRECT=FALSE, ERRORS=50)
LOAD DATA
CHARACTERSET UTF8
INFILE '../../data/processed/dq_exceptions.csv'
TRUNCATE INTO TABLE STG_ADMISSIONS_DQ_EXCEPTIONS
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
    exception_id,
    raw_admission_id     NULLIF raw_admission_id=BLANKS,
    patient_id           NULLIF patient_id=BLANKS,
    department_raw       NULLIF department_raw=BLANKS,
    admission_ts_raw     NULLIF admission_ts_raw=BLANKS,
    discharge_ts_raw     NULLIF discharge_ts_raw=BLANKS,
    admission_status_raw NULLIF admission_status_raw=BLANKS,
    dq_rule_code,
    dq_severity,
    dq_description,
    detected_at          TIMESTAMP "YYYY-MM-DD HH24:MI:SS"
)
