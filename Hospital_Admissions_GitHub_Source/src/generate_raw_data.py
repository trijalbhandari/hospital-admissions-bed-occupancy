"""Generate a deterministic, realistic raw hospital admissions dataset with documented edge cases."""

from __future__ import annotations

import csv
from datetime import datetime, timedelta
from pathlib import Path
import random
import numpy as np


PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "data" / "raw"

DEPARTMENTS = [
    {
        "department_id": "DEPT_ICU",
        "department_name": "Intensive Care Unit",
        "service_line": "Critical Care",
        "total_beds": 20,
        "target_occupancy_pct": 85.0,
        "peak_threshold_pct": 90.0,
        "daily_rate": 2.9,
        "mean_los_days": 5.2,
        "same_day_prob": 0.03,
        "aliases": ["Intensive Care Unit", "ICU", "  icu ", "Intensive Care"],
        "diagnoses": ["Sepsis", "Respiratory Failure", "Post-Op Monitoring", "Shock", "Cardiac Arrest"],
    },
    {
        "department_id": "DEPT_CARD",
        "department_name": "Cardiology",
        "service_line": "Specialty Medicine",
        "total_beds": 30,
        "target_occupancy_pct": 85.0,
        "peak_threshold_pct": 90.0,
        "daily_rate": 5.8,
        "mean_los_days": 3.9,
        "same_day_prob": 0.14,
        "aliases": ["Cardiology", "cardio", "CARDIOLOGY ", "Cardio"],
        "diagnoses": ["Acute Coronary Syndrome", "Heart Failure", "Arrhythmia", "Cath Lab Observation", "Hypertensive Crisis"],
    },
    {
        "department_id": "DEPT_ORTH",
        "department_name": "Orthopedics",
        "service_line": "Surgical",
        "total_beds": 25,
        "target_occupancy_pct": 85.0,
        "peak_threshold_pct": 90.0,
        "daily_rate": 4.9,
        "mean_los_days": 3.8,
        "same_day_prob": 0.10,
        "aliases": ["Orthopedics", "Ortho", "orthopedics ", "ORTHO"],
        "diagnoses": ["Hip Arthroplasty", "Knee Replacement", "Femur Fracture", "Spinal Fusion", "Arthroscopy"],
    },
    {
        "department_id": "DEPT_GENM",
        "department_name": "General Medicine",
        "service_line": "Internal Medicine",
        "total_beds": 45,
        "target_occupancy_pct": 85.0,
        "peak_threshold_pct": 90.0,
        "daily_rate": 8.2,
        "mean_los_days": 4.2,
        "same_day_prob": 0.08,
        "aliases": ["General Medicine", "gen med", "General Med ", "INTERNAL MEDICINE"],
        "diagnoses": ["Pneumonia", "COPD Exacerbation", "Diabetic Ketoacidosis", "UTI / Pyelonephritis", "Cellulitis"],
    },
    {
        "department_id": "DEPT_PEDS",
        "department_name": "Pediatrics",
        "service_line": "Maternal & Child",
        "total_beds": 20,
        "target_occupancy_pct": 85.0,
        "peak_threshold_pct": 90.0,
        "daily_rate": 5.2,
        "mean_los_days": 2.7,
        "same_day_prob": 0.18,
        "aliases": ["Pediatrics", "peds", "PEDIATRICS ", "Paediatrics"],
        "diagnoses": ["Bronchiolitis", "Febrile Seizure", "Asthma Exacerbation", "Dehydration", "Pediatric Observation"],
    },
    {
        "department_id": "DEPT_EMER",
        "department_name": "Emergency Observation",
        "service_line": "Acute Care",
        "total_beds": 15,
        "target_occupancy_pct": 85.0,
        "peak_threshold_pct": 90.0,
        "daily_rate": 7.5,
        "mean_los_days": 1.35,
        "same_day_prob": 0.42,
        "aliases": ["Emergency Observation", "ER Obs", "emergency obs", "ED OBS"],
        "diagnoses": ["Chest Pain Rule-Out", "Syncope", "Mild Trauma", "Abdominal Pain", "Toxicology Observation"],
    },
]

AGE_GROUPS = ["0-17", "18-34", "35-49", "50-64", "65-79", "80+"]
GENDERS = ["Female", "Male", "Other"]
INSURANCE_TYPES = ["Commercial", "Medicare", "Medicaid", "Self-Pay"]
ADMISSION_TYPES = ["Emergency", "Elective", "Urgent", "Transfer"]
DISPOSITIONS = ["Home", "Home", "Home", "Home", "Rehab", "Transfer", "AMA", "Deceased"]

REPORT_START = datetime(2025, 1, 1, 0, 0)
SIM_START = datetime(2024, 12, 20, 0, 0)  # Carry-in window so Jan 1 occupancy is realistic
REPORT_END = datetime(2025, 12, 31, 23, 59)


def seasonal_multiplier(dt: datetime) -> float:
    """Return realistic seasonal admission intensity multiplier for a date."""
    mult = 1.0
    if dt.month in (1, 2, 12):
        mult *= 1.14
    elif dt.month in (7, 11):
        mult *= 1.08
    elif dt.month in (5, 9):
        mult *= 0.93

    # Weekday vs weekend pattern
    if dt.weekday() < 5:
        mult *= 1.04
    else:
        mult *= 0.88

    # Targeted peak-load surge windows across the year
    surge_windows = [
        (datetime(2025, 1, 14), datetime(2025, 1, 21), 1.32),
        (datetime(2025, 2, 10), datetime(2025, 2, 16), 1.30),
        (datetime(2025, 7, 14), datetime(2025, 7, 19), 1.28),
        (datetime(2025, 11, 22), datetime(2025, 11, 28), 1.28),
        (datetime(2025, 12, 18), datetime(2025, 12, 26), 1.35),
    ]
    for start_w, end_w, boost in surge_windows:
        if start_w <= dt <= end_w:
            mult *= boost
            break
    return mult


def format_mixed_timestamp(dt: datetime | None, rng: random.Random, force_iso: bool = False) -> str:
    """Format timestamp with controlled raw format variation for Python date-parsing tests."""
    if dt is None:
        return ""
    if force_iso:
        return dt.strftime("%Y-%m-%d %H:%M")
    roll = rng.random()
    if roll < 0.88:
        return dt.strftime("%Y-%m-%d %H:%M")
    if roll < 0.93:
        return dt.strftime("%d/%m/%Y %H:%M")
    if roll < 0.97:
        return dt.strftime("%m-%d-%Y %H:%M")
    return dt.strftime("%Y-%m-%dT%H:%M:00")


def build_benchmark_rows() -> list[dict[str, str]]:
    """Create 20 curated benchmark patients (23 raw rows incl. overlap/duplicate cases) for manual LOS verification."""
    return [
        # 1. P9001 - Standard multi-day stay (3d 6h = 3.2500 days, 3 nights)
        {
            "admission_id": "ADM9001", "patient_id": "P9001", "age_group": "50-64", "gender": "Male",
            "insurance_type": "Commercial", "department": "Cardiology", "admission_ts": "2025-01-05 08:00",
            "discharge_ts": "2025-01-08 14:00", "admission_type": "Emergency", "admission_status": "DISCHARGED",
            "discharge_disposition": "Home", "primary_diagnosis_group": "Acute Coronary Syndrome", "bed_code": "CARD-B04",
        },
        # 2. P9002 - Exact integer multi-day stay (5.0000 days, 5 nights)
        {
            "admission_id": "ADM9002", "patient_id": "P9002", "age_group": "65-79", "gender": "Female",
            "insurance_type": "Medicare", "department": "General Medicine", "admission_ts": "2025-02-10 10:30",
            "discharge_ts": "2025-02-15 10:30", "admission_type": "Urgent", "admission_status": "DISCHARGED",
            "discharge_disposition": "Home", "primary_diagnosis_group": "Pneumonia", "bed_code": "GENM-B12",
        },
        # 3. P9003 - Month-boundary stay Feb -> Mar (2.5000 days, 3 calendar nights)
        {
            "admission_id": "ADM9003", "patient_id": "P9003", "age_group": "35-49", "gender": "Female",
            "insurance_type": "Commercial", "department": "Orthopedics", "admission_ts": "2025-02-27 18:00",
            "discharge_ts": "2025-03-02 06:00", "admission_type": "Elective", "admission_status": "DISCHARGED",
            "discharge_disposition": "Rehab", "primary_diagnosis_group": "Knee Replacement", "bed_code": "ORTH-B07",
        },
        # 4. P9004 - Same-day discharge (6h = 0.2500 days, 0 nights, 1 billable day)
        {
            "admission_id": "ADM9004", "patient_id": "P9004", "age_group": "18-34", "gender": "Male",
            "insurance_type": "Commercial", "department": "Emergency Observation", "admission_ts": "2025-03-14 08:00",
            "discharge_ts": "2025-03-14 14:00", "admission_type": "Emergency", "admission_status": "DISCHARGED",
            "discharge_disposition": "Home", "primary_diagnosis_group": "Chest Pain Rule-Out", "bed_code": "EMER-B02",
        },
        # 5. P9005 - Same-day discharge (11h15m = 0.4688 days, 0 nights, 1 billable day)
        {
            "admission_id": "ADM9005", "patient_id": "P9005", "age_group": "0-17", "gender": "Female",
            "insurance_type": "Medicaid", "department": "Pediatrics", "admission_ts": "2025-04-03 07:30",
            "discharge_ts": "2025-04-03 18:45", "admission_type": "Emergency", "admission_status": "DISCHARGED",
            "discharge_disposition": "Home", "primary_diagnosis_group": "Dehydration", "bed_code": "PEDS-B05",
        },
        # 6. P9006 - Same-day discharge with DD/MM/YYYY format (3h = 0.1250 days, 0 nights)
        {
            "admission_id": "ADM9006", "patient_id": "P9006", "age_group": "35-49", "gender": "Male",
            "insurance_type": "Commercial", "department": "Cardiology", "admission_ts": "19/05/2025 09:00",
            "discharge_ts": "19/05/2025 12:00", "admission_type": "Elective", "admission_status": "DISCHARGED",
            "discharge_disposition": "Home", "primary_diagnosis_group": "Cath Lab Observation", "bed_code": "CARD-B11",
        },
        # 7. P9007 - Missing discharge date (legitimate ACTIVE open stay in ICU)
        {
            "admission_id": "ADM9007", "patient_id": "P9007", "age_group": "65-79", "gender": "Male",
            "insurance_type": "Medicare", "department": "Intensive Care Unit", "admission_ts": "2025-12-28 11:00",
            "discharge_ts": "", "admission_type": "Emergency", "admission_status": "ACTIVE",
            "discharge_disposition": "Ongoing", "primary_diagnosis_group": "Respiratory Failure", "bed_code": "ICU-B03",
        },
        # 8. P9008 - Missing discharge date (legitimate ACTIVE open stay in General Medicine)
        {
            "admission_id": "ADM9008", "patient_id": "P9008", "age_group": "80+", "gender": "Female",
            "insurance_type": "Medicare", "department": "General Medicine", "admission_ts": "2025-12-30 22:00",
            "discharge_ts": "", "admission_type": "Urgent", "admission_status": "ACTIVE",
            "discharge_disposition": "Ongoing", "primary_diagnosis_group": "COPD Exacerbation", "bed_code": "GENM-B19",
        },
        # 9. P9009 - Missing discharge date ANOMALY (marked DISCHARGED -> DQ quarantine)
        {
            "admission_id": "ADM9009", "patient_id": "P9009", "age_group": "50-64", "gender": "Female",
            "insurance_type": "Commercial", "department": "General Medicine", "admission_ts": "2025-06-15 09:00",
            "discharge_ts": "", "admission_type": "Urgent", "admission_status": "DISCHARGED",
            "discharge_disposition": "Home", "primary_diagnosis_group": "Cellulitis", "bed_code": "GENM-B08",
        },
        # 10. P9010 - Overlapping stay: Cross-department transfer (EMER -> ICU overlap capped)
        {
            "admission_id": "ADM9010", "patient_id": "P9010", "age_group": "50-64", "gender": "Male",
            "insurance_type": "Commercial", "department": "Emergency Observation", "admission_ts": "2025-07-10 08:00",
            "discharge_ts": "2025-07-12 14:00", "admission_type": "Emergency", "admission_status": "DISCHARGED",
            "discharge_disposition": "Transfer", "primary_diagnosis_group": "Chest Pain Rule-Out", "bed_code": "EMER-B05",
        },
        {
            "admission_id": "ADM9011", "patient_id": "P9010", "age_group": "50-64", "gender": "Male",
            "insurance_type": "Commercial", "department": "Intensive Care Unit", "admission_ts": "2025-07-11 20:00",
            "discharge_ts": "2025-07-15 20:00", "admission_type": "Transfer", "admission_status": "DISCHARGED",
            "discharge_disposition": "Home", "primary_diagnosis_group": "Sepsis", "bed_code": "ICU-B09",
        },
        # 11. P9011 - Overlapping stay: Same-department nested duplicate (ADM9013 quarantined)
        {
            "admission_id": "ADM9012", "patient_id": "P9011", "age_group": "65-79", "gender": "Female",
            "insurance_type": "Medicare", "department": "Cardiology", "admission_ts": "2025-08-05 10:00",
            "discharge_ts": "2025-08-09 10:00", "admission_type": "Urgent", "admission_status": "DISCHARGED",
            "discharge_disposition": "Home", "primary_diagnosis_group": "Heart Failure", "bed_code": "CARD-B14",
        },
        {
            "admission_id": "ADM9013", "patient_id": "P9011", "age_group": "65-79", "gender": "Female",
            "insurance_type": "Medicare", "department": "Cardiology", "admission_ts": "2025-08-06 09:00",
            "discharge_ts": "2025-08-08 15:00", "admission_type": "Urgent", "admission_status": "DISCHARGED",
            "discharge_disposition": "Home", "primary_diagnosis_group": "Heart Failure", "bed_code": "CARD-B14",
        },
        # 12. P9012 - Mixed MM-DD-YYYY date format (2.7500 days, 3 nights)
        {
            "admission_id": "ADM9014", "patient_id": "P9012", "age_group": "35-49", "gender": "Male",
            "insurance_type": "Commercial", "department": "Orthopedics", "admission_ts": "09-18-2025 14:00",
            "discharge_ts": "09-21-2025 08:00", "admission_type": "Elective", "admission_status": "DISCHARGED",
            "discharge_disposition": "Home", "primary_diagnosis_group": "Spinal Fusion", "bed_code": "ORTH-B03",
        },
        # 13. P9013 - Mixed DD/MM/YYYY format + messy dept casing/spaces (3.2500 days, 3 nights)
        {
            "admission_id": "ADM9015", "patient_id": "P9013", "age_group": "50-64", "gender": "Female",
            "insurance_type": "Medicaid", "department": "  cardio ", "admission_ts": "25/10/2025 06:00",
            "discharge_ts": "28/10/2025 12:00", "admission_type": "Urgent", "admission_status": "DISCHARGED",
            "discharge_disposition": "Home", "primary_diagnosis_group": "Arrhythmia", "bed_code": "CARD-B06",
        },
        # 14. P9014 - Exact duplicate admission_id row (2.5000 days, 3 nights; duplicate quarantined)
        {
            "admission_id": "ADM9016", "patient_id": "P9014", "age_group": "18-34", "gender": "Female",
            "insurance_type": "Commercial", "department": "Pediatrics", "admission_ts": "2025-05-01 12:00",
            "discharge_ts": "2025-05-04 00:00", "admission_type": "Emergency", "admission_status": "DISCHARGED",
            "discharge_disposition": "Home", "primary_diagnosis_group": "Asthma Exacerbation", "bed_code": "PEDS-B01",
        },
        {
            "admission_id": "ADM9016", "patient_id": "P9014", "age_group": "18-34", "gender": "Female",
            "insurance_type": "Commercial", "department": "Pediatrics", "admission_ts": "2025-05-01 12:00",
            "discharge_ts": "2025-05-04 00:00", "admission_type": "Emergency", "admission_status": "DISCHARGED",
            "discharge_disposition": "Home", "primary_diagnosis_group": "Asthma Exacerbation", "bed_code": "PEDS-B01",
        },
        # 15. P9015 - Inverted dates / Negative LOS (quarantined)
        {
            "admission_id": "ADM9017", "patient_id": "P9015", "age_group": "65-79", "gender": "Male",
            "insurance_type": "Medicare", "department": "Orthopedics", "admission_ts": "2025-11-12 16:00",
            "discharge_ts": "2025-11-10 09:00", "admission_type": "Elective", "admission_status": "DISCHARGED",
            "discharge_disposition": "Home", "primary_diagnosis_group": "Hip Arthroplasty", "bed_code": "ORTH-B11",
        },
        # 16. P9016 - Long ICU stay crossing Oct -> Nov boundary (14.0000 days, 14 nights)
        {
            "admission_id": "ADM9018", "patient_id": "P9016", "age_group": "80+", "gender": "Male",
            "insurance_type": "Medicare", "department": "Intensive Care Unit", "admission_ts": "2025-10-25 09:00",
            "discharge_ts": "2025-11-08 09:00", "admission_type": "Emergency", "admission_status": "DISCHARGED",
            "discharge_disposition": "Rehab", "primary_diagnosis_group": "Sepsis", "bed_code": "ICU-B15",
        },
        # 17. P9017 - Short overnight stay (<24h crossing midnight: 0.5000 days, 1 night, NOT same-day)
        {
            "admission_id": "ADM9019", "patient_id": "P9017", "age_group": "35-49", "gender": "Female",
            "insurance_type": "Self-Pay", "department": "Emergency Observation", "admission_ts": "2025-04-20 22:00",
            "discharge_ts": "2025-04-21 10:00", "admission_type": "Emergency", "admission_status": "DISCHARGED",
            "discharge_disposition": "Home", "primary_diagnosis_group": "Syncope", "bed_code": "EMER-B08",
        },
        # 18. P9018 - Non-overlapping same-day discharge + evening readmission (0.1667d & 3.0000d)
        {
            "admission_id": "ADM9020", "patient_id": "P9018", "age_group": "50-64", "gender": "Male",
            "insurance_type": "Commercial", "department": "Emergency Observation", "admission_ts": "2025-06-02 08:00",
            "discharge_ts": "2025-06-02 12:00", "admission_type": "Emergency", "admission_status": "DISCHARGED",
            "discharge_disposition": "Home", "primary_diagnosis_group": "Abdominal Pain", "bed_code": "EMER-B03",
        },
        {
            "admission_id": "ADM9021", "patient_id": "P9018", "age_group": "50-64", "gender": "Male",
            "insurance_type": "Commercial", "department": "General Medicine", "admission_ts": "2025-06-02 18:00",
            "discharge_ts": "2025-06-05 18:00", "admission_type": "Emergency", "admission_status": "DISCHARGED",
            "discharge_disposition": "Home", "primary_diagnosis_group": "UTI / Pyelonephritis", "bed_code": "GENM-B22",
        },
        # 19. P9019 - Holiday peak-load admission (4.7500 days, 5 nights)
        {
            "admission_id": "ADM9022", "patient_id": "P9019", "age_group": "65-79", "gender": "Female",
            "insurance_type": "Medicare", "department": "General Medicine", "admission_ts": "2025-12-24 15:00",
            "discharge_ts": "2025-12-29 09:00", "admission_type": "Urgent", "admission_status": "DISCHARGED",
            "discharge_disposition": "Home", "primary_diagnosis_group": "Pneumonia", "bed_code": "GENM-B30",
        },
        # 20. P9020 - Year-end same-day discharge (0.5000 days, 0 nights, 1 billable day)
        {
            "admission_id": "ADM9023", "patient_id": "P9020", "age_group": "18-34", "gender": "Other",
            "insurance_type": "Commercial", "department": "Emergency Observation", "admission_ts": "2025-12-31 07:00",
            "discharge_ts": "2025-12-31 19:00", "admission_type": "Emergency", "admission_status": "DISCHARGED",
            "discharge_disposition": "Home", "primary_diagnosis_group": "Mild Trauma", "bed_code": "EMER-B10",
        },
    ]


def generate_dataset() -> None:
    """Generate department_beds.csv and hospital_admissions_raw.csv deterministically."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    rng = random.Random(42)
    np_rng = np.random.default_rng(42)

    # 1. Write department reference table
    dept_path = RAW_DIR / "department_beds.csv"
    with dept_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "department_id",
                "department_name",
                "service_line",
                "total_beds",
                "target_occupancy_pct",
                "peak_threshold_pct",
            ],
        )
        writer.writeheader()
        for d in DEPARTMENTS:
            writer.writerow({k: d[k] for k in writer.fieldnames})

    # 2. Simulate base admissions over carry-in + 2025 window
    rows: list[dict[str, str]] = []
    adm_seq = 1
    patient_pool = [f"P{idx:04d}" for idx in range(1, 5501)]
    patient_profile = {
        pid: {
            "age_group": rng.choice(AGE_GROUPS),
            "gender": rng.choices(GENDERS, weights=[0.51, 0.47, 0.02])[0],
            "insurance_type": rng.choices(INSURANCE_TYPES, weights=[0.42, 0.34, 0.17, 0.07])[0],
        }
        for pid in patient_pool
    }

    # Track occupied bed count per dept per day so synthetic baseline stays realistic
    # while allowing targeted surge peaks up to ~95-102%
    total_days = (REPORT_END.date() - SIM_START.date()).days + 1
    dept_daily_load = {d["department_id"]: {} for d in DEPARTMENTS}
    patient_busy_until: dict[str, datetime] = {}

    for day_offset in range(total_days):
        curr_date = (SIM_START + timedelta(days=day_offset)).date()
        curr_dt = datetime(curr_date.year, curr_date.month, curr_date.day)
        mult = seasonal_multiplier(curr_dt)

        for dept in DEPARTMENTS:
            dept_id = dept["department_id"]
            existing_today = dept_daily_load[dept_id].get(curr_date, 0)
            cap = dept["total_beds"]
            if existing_today >= cap * (1.02 if mult > 1.2 else 0.90):
                continue

            expected_arrivals = dept["daily_rate"] * mult
            n_arrivals = int(np_rng.poisson(expected_arrivals))

            for _ in range(n_arrivals):
                if dept_daily_load[dept_id].get(curr_date, 0) >= round(cap * (1.03 if mult > 1.2 else 0.94)):
                    break

                admit_hour = rng.choices(range(24), weights=[2, 2, 2, 2, 2, 3, 4, 6, 8, 9, 9, 8, 7, 7, 6, 6, 5, 5, 4, 4, 3, 3, 2, 2])[0]
                admit_min = rng.choice([0, 15, 30, 45])
                admit_ts = datetime(curr_date.year, curr_date.month, curr_date.day, admit_hour, admit_min)

                # Pick a patient not currently occupying a bed so accidental overlaps don't pollute controlled edge cases
                pid = rng.choice(patient_pool)
                for _attempt in range(10):
                    if patient_busy_until.get(pid, SIM_START) <= admit_ts:
                        break
                    pid = rng.choice(patient_pool)
                if patient_busy_until.get(pid, SIM_START) > admit_ts:
                    continue

                prof = patient_profile[pid]
                if dept_id == "DEPT_PEDS":
                    age_group = "0-17"
                else:
                    age_group = prof["age_group"]

                # Decide if open active stay at cutoff (last 8 days of 2025)
                is_active = False
                if curr_date >= datetime(2025, 12, 24).date() and rng.random() < 0.22:
                    is_active = True

                if is_active:
                    discharge_ts = None
                    status = "ACTIVE"
                    disposition = "Ongoing"
                    occ_end_date = datetime(2026, 1, 1).date()
                    patient_busy_until[pid] = REPORT_END + timedelta(days=1)
                else:
                    status = "DISCHARGED"
                    disposition = rng.choice(DISPOSITIONS)
                    if admit_hour <= 20 and rng.random() < dept["same_day_prob"]:
                        # Same-day discharge: 2 to 9 hours later, guaranteed strictly after admit_ts on same calendar date
                        avail_mins = (23 - admit_hour) * 60 + (45 - admit_min)
                        stay_mins = min(avail_mins, rng.choice([120, 180, 240, 300, 360, 480, 540]))
                        discharge_ts = admit_ts + timedelta(minutes=stay_mins)
                        occ_end_date = curr_date
                        patient_busy_until[pid] = discharge_ts + timedelta(hours=1)
                    else:
                        # Overnight multi-day stay (gamma-like duration)
                        raw_days = float(np_rng.gamma(shape=2.1, scale=dept["mean_los_days"] / 2.1))
                        stay_hours = max(14, min(21 * 24, int(round(raw_days * 24))))
                        discharge_ts = admit_ts + timedelta(hours=stay_hours)
                        if discharge_ts > REPORT_END:
                            is_active = True
                            discharge_ts = None
                            status = "ACTIVE"
                            disposition = "Ongoing"
                            occ_end_date = datetime(2026, 1, 1).date()
                            patient_busy_until[pid] = REPORT_END + timedelta(days=1)
                        else:
                            occ_end_date = discharge_ts.date()
                            patient_busy_until[pid] = discharge_ts + timedelta(hours=1)

                # Update simulated load counter for midnight census days [curr_date, occ_end_date)
                d_ptr = curr_date
                while d_ptr < occ_end_date:
                    dept_daily_load[dept_id][d_ptr] = dept_daily_load[dept_id].get(d_ptr, 0) + 1
                    d_ptr += timedelta(days=1)

                dept_raw = dept["department_name"] if rng.random() > 0.05 else rng.choice(dept["aliases"])
                bed_num = rng.randint(1, dept["total_beds"])

                rows.append(
                    {
                        "admission_id": f"ADM{adm_seq:05d}",
                        "patient_id": pid,
                        "age_group": age_group,
                        "gender": prof["gender"],
                        "insurance_type": prof["insurance_type"],
                        "department": dept_raw,
                        "admission_ts": format_mixed_timestamp(admit_ts, rng),
                        "discharge_ts": format_mixed_timestamp(discharge_ts, rng),
                        "admission_type": rng.choices(ADMISSION_TYPES, weights=[0.52, 0.24, 0.18, 0.06])[0],
                        "admission_status": status,
                        "discharge_disposition": disposition,
                        "primary_diagnosis_group": rng.choice(dept["diagnoses"]),
                        "bed_code": f"{dept_id.replace('DEPT_', '')}-B{bed_num:02d}",
                    }
                )
                adm_seq += 1

    # 3. Inject realistic synthetic DQ anomalies outside the 20 benchmark patients
    discharged_indices = [
        i for i, r in enumerate(rows)
        if r["admission_status"] == "DISCHARGED" and r["discharge_ts"] != ""
        and r["admission_ts"][:4] == "2025"
    ]
    rng.shuffle(discharged_indices)

    # 3a. Missing discharge date anomaly (16 closed rows missing discharge_ts)
    for idx in discharged_indices[:16]:
        rows[idx]["discharge_ts"] = ""

    # 3b. Inverted dates / negative LOS (9 rows)
    for idx in discharged_indices[16:25]:
        # Swap admission and discharge strings
        rows[idx]["admission_ts"], rows[idx]["discharge_ts"] = rows[idx]["discharge_ts"], rows[idx]["admission_ts"]

    # 3c. Invalid unparseable date strings (5 rows)
    bad_dates = ["TBD", "2025-13-45 10:00", "not_a_date", "31/02/2025 08:00", "N/A"]
    for idx, bad_val in zip(discharged_indices[25:30], bad_dates):
        rows[idx]["discharge_ts"] = bad_val

    # 3d. Exact duplicate admission_id rows (18 rows)
    for idx in discharged_indices[30:48]:
        rows.append(dict(rows[idx]))

    # 3e. Synthetic same-patient overlapping stays (10 cross-dept transfers + 8 nested same-dept duplicates)
    for k in range(10):
        base = rows[discharged_indices[50 + k]]
        admit_str = base["admission_ts"]
        # Use clean ISO base for synthetic overlap injection
        base_dt = datetime(2025, rng.randint(2, 11), rng.randint(5, 20), 9, 0)
        rows.append({
            "admission_id": f"ADM{adm_seq:05d}",
            "patient_id": f"P8{k:03d}",
            "age_group": "50-64",
            "gender": "Male",
            "insurance_type": "Commercial",
            "department": "Emergency Observation",
            "admission_ts": base_dt.strftime("%Y-%m-%d %H:%M"),
            "discharge_ts": (base_dt + timedelta(days=2, hours=4)).strftime("%Y-%m-%d %H:%M"),
            "admission_type": "Emergency",
            "admission_status": "DISCHARGED",
            "discharge_disposition": "Transfer",
            "primary_diagnosis_group": "Chest Pain Rule-Out",
            "bed_code": "EMER-B01",
        })
        adm_seq += 1
        rows.append({
            "admission_id": f"ADM{adm_seq:05d}",
            "patient_id": f"P8{k:03d}",
            "age_group": "50-64",
            "gender": "Male",
            "insurance_type": "Commercial",
            "department": "Intensive Care Unit",
            "admission_ts": (base_dt + timedelta(days=1, hours=6)).strftime("%Y-%m-%d %H:%M"),
            "discharge_ts": (base_dt + timedelta(days=4, hours=6)).strftime("%Y-%m-%d %H:%M"),
            "admission_type": "Transfer",
            "admission_status": "DISCHARGED",
            "discharge_disposition": "Home",
            "primary_diagnosis_group": "Sepsis",
            "bed_code": "ICU-B04",
        })
        adm_seq += 1

    for k in range(8):
        base_dt = datetime(2025, rng.randint(2, 11), rng.randint(5, 20), 11, 0)
        rows.append({
            "admission_id": f"ADM{adm_seq:05d}",
            "patient_id": f"P85{k:02d}",
            "age_group": "65-79",
            "gender": "Female",
            "insurance_type": "Medicare",
            "department": "General Medicine",
            "admission_ts": base_dt.strftime("%Y-%m-%d %H:%M"),
            "discharge_ts": (base_dt + timedelta(days=4)).strftime("%Y-%m-%d %H:%M"),
            "admission_type": "Urgent",
            "admission_status": "DISCHARGED",
            "discharge_disposition": "Home",
            "primary_diagnosis_group": "Pneumonia",
            "bed_code": "GENM-B05",
        })
        adm_seq += 1
        rows.append({
            "admission_id": f"ADM{adm_seq:05d}",
            "patient_id": f"P85{k:02d}",
            "age_group": "65-79",
            "gender": "Female",
            "insurance_type": "Medicare",
            "department": "General Medicine",
            "admission_ts": (base_dt + timedelta(days=1)).strftime("%Y-%m-%d %H:%M"),
            "discharge_ts": (base_dt + timedelta(days=3)).strftime("%Y-%m-%d %H:%M"),
            "admission_type": "Urgent",
            "admission_status": "DISCHARGED",
            "discharge_disposition": "Home",
            "primary_diagnosis_group": "Pneumonia",
            "bed_code": "GENM-B05",
        })
        adm_seq += 1

    # 4. Append curated 20-patient benchmark rows and shuffle row order
    rows.extend(build_benchmark_rows())
    rng.shuffle(rows)

    raw_path = RAW_DIR / "hospital_admissions_raw.csv"
    fieldnames = [
        "admission_id",
        "patient_id",
        "age_group",
        "gender",
        "insurance_type",
        "department",
        "admission_ts",
        "discharge_ts",
        "admission_type",
        "admission_status",
        "discharge_disposition",
        "primary_diagnosis_group",
        "bed_code",
    ]
    with raw_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"Generated {len(rows)} raw admission rows -> {raw_path}")
    print(f"Generated {len(DEPARTMENTS)} departments -> {dept_path}")


if __name__ == "__main__":
    generate_dataset()
