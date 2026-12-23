OPTIONS (SKIP=1, DIRECT=FALSE, ERRORS=50)
LOAD DATA
CHARACTERSET UTF8
INFILE '../../data/processed/dim_patient.csv'
TRUNCATE INTO TABLE DIM_PATIENT
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
    patient_id,
    age_group,
    gender,
    insurance_type
)
