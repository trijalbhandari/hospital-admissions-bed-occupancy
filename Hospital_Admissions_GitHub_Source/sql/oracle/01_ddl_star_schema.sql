-- ============================================================================
-- Oracle SQL DDL: Hospital Admissions & Bed Occupancy Star Schema
-- Compatible with Oracle Database 12c / 19c / 21c / 23ai
-- ============================================================================

-- Drop child tables before dimensions (safe idempotent teardown block)
BEGIN
    FOR t IN (
        SELECT table_name
        FROM user_tables
        WHERE table_name IN (
            'FACT_DAILY_OCCUPANCY',
            'FACT_ADMISSIONS',
            'STG_ADMISSIONS_DQ_EXCEPTIONS',
            'DIM_PATIENT',
            'DIM_DEPARTMENT',
            'DIM_DATE'
        )
    ) LOOP
        EXECUTE IMMEDIATE 'DROP TABLE ' || t.table_name || ' CASCADE CONSTRAINTS PURGE';
    END LOOP;
END;
/

-- ----------------------------------------------------------------------------
-- 1. DIM_DATE: Conformed Calendar Dimension
-- ----------------------------------------------------------------------------
CREATE TABLE DIM_DATE (
    date_key          NUMBER(8)     NOT NULL,
    full_date         DATE          NOT NULL,
    year_num          NUMBER(4)     NOT NULL,
    quarter_num       NUMBER(1)     NOT NULL,
    quarter_label     VARCHAR2(10)  NOT NULL,
    month_num         NUMBER(2)     NOT NULL,
    month_name        VARCHAR2(20)  NOT NULL,
    month_short       VARCHAR2(3)   NOT NULL,
    year_month        VARCHAR2(7)   NOT NULL,
    week_of_year      NUMBER(2)     NOT NULL,
    day_of_month      NUMBER(2)     NOT NULL,
    day_of_week_num   NUMBER(1)     NOT NULL,
    day_name          VARCHAR2(15)  NOT NULL,
    is_weekend        NUMBER(1)     NOT NULL,
    in_reporting_year NUMBER(1)     NOT NULL,
    CONSTRAINT PK_DIM_DATE PRIMARY KEY (date_key),
    CONSTRAINT UQ_DIM_DATE_FULL_DATE UNIQUE (full_date),
    CONSTRAINT CK_DIM_DATE_WEEKEND CHECK (is_weekend IN (0, 1)),
    CONSTRAINT CK_DIM_DATE_REPYR CHECK (in_reporting_year IN (0, 1))
);

-- ----------------------------------------------------------------------------
-- 2. DIM_DEPARTMENT: Hospital Department & Licensed Bed Capacity
-- ----------------------------------------------------------------------------
CREATE TABLE DIM_DEPARTMENT (
    department_id        VARCHAR2(20)  NOT NULL,
    department_name      VARCHAR2(100) NOT NULL,
    service_line         VARCHAR2(50)  NOT NULL,
    total_beds           NUMBER(5)     NOT NULL,
    target_occupancy_pct NUMBER(5,2)   NOT NULL,
    peak_threshold_pct   NUMBER(5,2)   NOT NULL,
    CONSTRAINT PK_DIM_DEPARTMENT PRIMARY KEY (department_id),
    CONSTRAINT CK_DIM_DEPT_BEDS CHECK (total_beds > 0)
);

-- ----------------------------------------------------------------------------
-- 3. DIM_PATIENT: Conformed Patient Dimension
-- ----------------------------------------------------------------------------
CREATE TABLE DIM_PATIENT (
    patient_id     VARCHAR2(20) NOT NULL,
    age_group      VARCHAR2(20) NOT NULL,
    gender         VARCHAR2(10) NOT NULL,
    insurance_type VARCHAR2(30) NOT NULL,
    CONSTRAINT PK_DIM_PATIENT PRIMARY KEY (patient_id)
);

-- ----------------------------------------------------------------------------
-- 4. FACT_ADMISSIONS: Cleaned Admission-Level Transaction Fact
-- ----------------------------------------------------------------------------
CREATE TABLE FACT_ADMISSIONS (
    admission_id             VARCHAR2(20)  NOT NULL,
    patient_id               VARCHAR2(20)  NOT NULL,
    department_id            VARCHAR2(20)  NOT NULL,
    admission_date_key       NUMBER(8)     NOT NULL,
    discharge_date_key       NUMBER(8)         NULL,
    admission_ts             TIMESTAMP(0)  NOT NULL,
    discharge_ts             TIMESTAMP(0)      NULL,
    admission_type           VARCHAR2(30)  NOT NULL,
    admission_status         VARCHAR2(30)  NOT NULL,
    discharge_disposition    VARCHAR2(40)  NOT NULL,
    primary_diagnosis_group  VARCHAR2(60)  NOT NULL,
    bed_code                 VARCHAR2(20)  NOT NULL,
    is_discharged            NUMBER(1)     NOT NULL,
    is_active_stay           NUMBER(1)     NOT NULL,
    is_same_day_discharge    NUMBER(1)     NOT NULL,
    has_patient_overlap_flag NUMBER(1)     DEFAULT 0 NOT NULL,
    overlap_resolution_note  VARCHAR2(250)     NULL,
    los_hours                NUMBER(10,2)      NULL,
    los_days_exact           NUMBER(10,4)      NULL,
    los_calendar_nights      NUMBER(6)         NULL,
    los_billable_bed_days    NUMBER(6)         NULL,
    CONSTRAINT PK_FACT_ADMISSIONS PRIMARY KEY (admission_id),
    CONSTRAINT FK_FACT_ADM_PATIENT   FOREIGN KEY (patient_id)         REFERENCES DIM_PATIENT (patient_id),
    CONSTRAINT FK_FACT_ADM_DEPT      FOREIGN KEY (department_id)      REFERENCES DIM_DEPARTMENT (department_id),
    CONSTRAINT FK_FACT_ADM_ADMIT_DT  FOREIGN KEY (admission_date_key) REFERENCES DIM_DATE (date_key),
    CONSTRAINT FK_FACT_ADM_DISC_DT   FOREIGN KEY (discharge_date_key) REFERENCES DIM_DATE (date_key),
    CONSTRAINT CK_FACT_ADM_FLAGS CHECK (
        is_discharged IN (0, 1)
        AND is_active_stay IN (0, 1)
        AND is_same_day_discharge IN (0, 1)
        AND has_patient_overlap_flag IN (0, 1)
        AND is_discharged + is_active_stay = 1
    ),
    CONSTRAINT CK_FACT_ADM_DATES CHECK (
        discharge_ts IS NULL OR discharge_ts >= admission_ts
    )
);

CREATE INDEX IX_FACT_ADM_DEPT_DATES ON FACT_ADMISSIONS (department_id, admission_date_key, discharge_date_key);
CREATE INDEX IX_FACT_ADM_PATIENT_TS ON FACT_ADMISSIONS (patient_id, admission_ts);

-- ----------------------------------------------------------------------------
-- 5. FACT_DAILY_OCCUPANCY: Daily Snapshot Census Fact (optional materialized mirror)
-- ----------------------------------------------------------------------------
CREATE TABLE FACT_DAILY_OCCUPANCY (
    date_key               NUMBER(8)    NOT NULL,
    department_id          VARCHAR2(20) NOT NULL,
    midnight_occupied_beds NUMBER(6)    NOT NULL,
    available_beds         NUMBER(5)    NOT NULL,
    occupancy_pct          NUMBER(6,2)  NOT NULL,
    admissions_on_day      NUMBER(5)    NOT NULL,
    discharges_on_day      NUMBER(5)    NOT NULL,
    same_day_visits        NUMBER(5)    NOT NULL,
    active_open_stays      NUMBER(5)    NOT NULL,
    is_peak_load_day       NUMBER(1)    NOT NULL,
    CONSTRAINT PK_FACT_DAILY_OCC PRIMARY KEY (date_key, department_id),
    CONSTRAINT FK_FACT_OCC_DATE FOREIGN KEY (date_key)      REFERENCES DIM_DATE (date_key),
    CONSTRAINT FK_FACT_OCC_DEPT FOREIGN KEY (department_id) REFERENCES DIM_DEPARTMENT (department_id),
    CONSTRAINT CK_FACT_OCC_PEAK CHECK (is_peak_load_day IN (0, 1))
);

-- ----------------------------------------------------------------------------
-- 6. STG_ADMISSIONS_DQ_EXCEPTIONS: Quarantined Raw Anomalies
-- ----------------------------------------------------------------------------
CREATE TABLE STG_ADMISSIONS_DQ_EXCEPTIONS (
    exception_id         NUMBER(10)    GENERATED BY DEFAULT AS IDENTITY NOT NULL,
    raw_admission_id     VARCHAR2(30)      NULL,
    patient_id           VARCHAR2(30)      NULL,
    department_raw       VARCHAR2(100)     NULL,
    admission_ts_raw     VARCHAR2(50)      NULL,
    discharge_ts_raw     VARCHAR2(50)      NULL,
    admission_status_raw VARCHAR2(40)      NULL,
    dq_rule_code         VARCHAR2(60)  NOT NULL,
    dq_severity          VARCHAR2(20)  NOT NULL,
    dq_description       VARCHAR2(400) NOT NULL,
    detected_at          TIMESTAMP(0)  DEFAULT SYSTIMESTAMP NOT NULL,
    CONSTRAINT PK_STG_DQ_EXCEPTIONS PRIMARY KEY (exception_id)
);
