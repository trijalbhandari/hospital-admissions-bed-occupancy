OPTIONS (SKIP=1, DIRECT=FALSE, ERRORS=10)
LOAD DATA
CHARACTERSET UTF8
INFILE '../../data/processed/dim_department.csv'
TRUNCATE INTO TABLE DIM_DEPARTMENT
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
    department_id,
    department_name,
    service_line,
    total_beds,
    target_occupancy_pct,
    peak_threshold_pct
)
