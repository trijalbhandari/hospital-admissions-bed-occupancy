OPTIONS (SKIP=1, DIRECT=FALSE, ERRORS=50)
LOAD DATA
CHARACTERSET UTF8
INFILE '../../data/processed/dim_date.csv'
TRUNCATE INTO TABLE DIM_DATE
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
    date_key,
    full_date DATE "YYYY-MM-DD",
    year_num,
    quarter_num,
    quarter_label,
    month_num,
    month_name,
    month_short,
    year_month,
    week_of_year,
    day_of_month,
    day_of_week_num,
    day_name,
    is_weekend,
    in_reporting_year
)
