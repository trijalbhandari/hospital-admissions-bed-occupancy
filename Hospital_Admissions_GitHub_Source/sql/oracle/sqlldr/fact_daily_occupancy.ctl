OPTIONS (SKIP=1, DIRECT=FALSE, ERRORS=50)
LOAD DATA
CHARACTERSET UTF8
INFILE '../../data/processed/fact_daily_occupancy.csv'
TRUNCATE INTO TABLE FACT_DAILY_OCCUPANCY
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
    date_key,
    department_id,
    midnight_occupied_beds,
    available_beds,
    occupancy_pct,
    admissions_on_day,
    discharges_on_day,
    same_day_visits,
    active_open_stays,
    is_peak_load_day
)
