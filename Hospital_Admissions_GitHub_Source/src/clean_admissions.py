"""Clean raw hospital admissions data, resolve edge cases, and build Star Schema CSV exports."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta
import json
from pathlib import Path
import re
from typing import Any

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "data" / "raw"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"

REPORT_START_DATE = date(2025, 1, 1)
REPORT_END_DATE = date(2025, 12, 31)
REPORT_CUTOFF_TS = datetime(2025, 12, 31, 23, 59, 59)
DIM_DATE_START = date(2024, 12, 1)

DEPARTMENT_ALIAS_MAP = {
    "intensive care unit": "DEPT_ICU",
    "intensive care": "DEPT_ICU",
    "icu": "DEPT_ICU",
    "cardiology": "DEPT_CARD",
    "cardio": "DEPT_CARD",
    "orthopedics": "DEPT_ORTH",
    "ortho": "DEPT_ORTH",
    "general medicine": "DEPT_GENM",
    "general med": "DEPT_GENM",
    "gen med": "DEPT_GENM",
    "internal medicine": "DEPT_GENM",
    "pediatrics": "DEPT_PEDS",
    "paediatrics": "DEPT_PEDS",
    "peds": "DEPT_PEDS",
    "emergency observation": "DEPT_EMER",
    "emergency obs": "DEPT_EMER",
    "er obs": "DEPT_EMER",
    "ed obs": "DEPT_EMER",
}


@dataclass
class ParseResult:
    dt: datetime | None
    fmt_used: str | None
    error: str | None


def parse_timestamp(raw_value: Any) -> ParseResult:
    """Parse mixed raw timestamp formats deterministically without silent month/day ambiguity."""
    if raw_value is None or (isinstance(raw_value, float) and pd.isna(raw_value)):
        return ParseResult(None, None, None)

    text = str(raw_value).strip()
    if text == "" or text.lower() in {"nan", "none", "null"}:
        return ParseResult(None, None, None)

    # Dispatch strictly by string shape so DD/MM/YYYY and MM-DD-YYYY are never swapped silently
    if re.match(r"^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(:\d{2})?$", text):
        formats = ["%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S"]
    elif re.match(r"^\d{2}/\d{2}/\d{4}\s+\d{2}:\d{2}(:\d{2})?$", text):
        formats = ["%d/%m/%Y %H:%M", "%d/%m/%Y %H:%M:%S"]
    elif re.match(r"^\d{2}-\d{2}-\d{4}\s+\d{2}:\d{2}(:\d{2})?$", text):
        formats = ["%m-%d-%Y %H:%M", "%m-%d-%Y %H:%M:%S"]
    else:
        return ParseResult(None, None, f"Unrecognized date format: '{text}'")

    for fmt in formats:
        try:
            return ParseResult(datetime.strptime(text, fmt), fmt, None)
        except ValueError:
            continue

    return ParseResult(None, None, f"Calendar-invalid date value: '{text}'")


def standardize_department(raw_dept: Any) -> tuple[str | None, bool]:
    """Map raw department label to canonical department_id and indicate whether normalization ran."""
    if raw_dept is None or (isinstance(raw_dept, float) and pd.isna(raw_dept)):
        return None, False
    cleaned = re.sub(r"\s+", " ", str(raw_dept).strip()).lower()
    dept_id = DEPARTMENT_ALIAS_MAP.get(cleaned)
    return dept_id, dept_id is not None


def compute_los_fields(admit_ts: datetime, discharge_ts: datetime | None) -> dict[str, Any]:
    """Compute exact, calendar-night, and billable-bed-day LOS metrics consistently."""
    if discharge_ts is None:
        return {
            "is_discharged": 0,
            "is_active_stay": 1,
            "is_same_day_discharge": 0,
            "los_hours": None,
            "los_days_exact": None,
            "los_calendar_nights": None,
            "los_billable_bed_days": None,
        }

    los_hours = round((discharge_ts - admit_ts).total_seconds() / 3600.0, 2)
    los_days_exact = round(los_hours / 24.0, 4)
    los_nights = (discharge_ts.date() - admit_ts.date()).days
    same_day = 1 if admit_ts.date() == discharge_ts.date() else 0
    billable_days = max(1, los_nights)

    return {
        "is_discharged": 1,
        "is_active_stay": 0,
        "is_same_day_discharge": same_day,
        "los_hours": los_hours,
        "los_days_exact": los_days_exact,
        "los_calendar_nights": los_nights,
        "los_billable_bed_days": billable_days,
    }


def build_dim_date(start_d: date, end_d: date) -> pd.DataFrame:
    """Create conformed date dimension covering carry-in dates through report cutoff."""
    records = []
    curr = start_d
    while curr <= end_d:
        # Sunday=1 .. Saturday=7 style or ISO Monday=1 .. Sunday=7; use ISO Mon=1..Sun=7
        dow = curr.isoweekday()
        records.append(
            {
                "date_key": int(curr.strftime("%Y%m%d")),
                "full_date": curr.strftime("%Y-%m-%d"),
                "year_num": curr.year,
                "quarter_num": (curr.month - 1) // 3 + 1,
                "quarter_label": f"{curr.year}-Q{(curr.month - 1) // 3 + 1}",
                "month_num": curr.month,
                "month_name": curr.strftime("%B"),
                "month_short": curr.strftime("%b"),
                "year_month": curr.strftime("%Y-%m"),
                "week_of_year": int(curr.strftime("%W")) + 1,
                "day_of_month": curr.day,
                "day_of_week_num": dow,
                "day_name": curr.strftime("%A"),
                "is_weekend": 1 if dow >= 6 else 0,
                "in_reporting_year": 1 if REPORT_START_DATE <= curr <= REPORT_END_DATE else 0,
            }
        )
        curr += timedelta(days=1)
    return pd.DataFrame(records)


def run_cleaning_pipeline(
    raw_admissions_path: Path = RAW_DIR / "hospital_admissions_raw.csv",
    raw_departments_path: Path = RAW_DIR / "department_beds.csv",
    output_dir: Path = PROCESSED_DIR,
) -> dict[str, Any]:
    """Execute end-to-end cleaning, edge-case resolution, star schema build, and DQ reporting."""
    output_dir.mkdir(parents=True, exist_ok=True)

    raw_df = pd.read_csv(raw_admissions_path, dtype=str, keep_default_na=False)
    dept_df = pd.read_csv(raw_departments_path)
    canonical_dept_names = dict(zip(dept_df["department_id"], dept_df["department_name"]))

    dq_exceptions: list[dict[str, Any]] = []
    detected_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    exc_counter = 1

    def log_dq(row: dict[str, Any], rule_code: str, severity: str, description: str) -> None:
        nonlocal exc_counter
        dq_exceptions.append(
            {
                "exception_id": exc_counter,
                "raw_admission_id": row.get("admission_id", ""),
                "patient_id": row.get("patient_id", ""),
                "department_raw": row.get("department", ""),
                "admission_ts_raw": row.get("admission_ts", ""),
                "discharge_ts_raw": row.get("discharge_ts", ""),
                "admission_status_raw": row.get("admission_status", ""),
                "dq_rule_code": rule_code,
                "dq_severity": severity,
                "dq_description": description,
                "detected_at": detected_at,
            }
        )
        exc_counter += 1

    metrics: dict[str, int] = {
        "raw_row_count": len(raw_df),
        "exact_duplicate_admission_ids_removed": 0,
        "non_iso_date_strings_parsed": 0,
        "department_labels_standardized": 0,
        "invalid_date_rows_quarantined": 0,
        "inverted_negative_los_quarantined": 0,
        "missing_discharge_anomaly_quarantined": 0,
        "valid_active_open_stays": 0,
        "same_day_discharges": 0,
        "patient_overlap_transfer_adjusted": 0,
        "patient_overlap_duplicates_quarantined": 0,
    }

    seen_admission_ids: set[str] = set()
    stage_valid: list[dict[str, Any]] = []

    # Sort deterministically by admission_id first only when deduplicating? Keep raw order,
    # deduplicate first occurrence of admission_id.
    for row in raw_df.to_dict(orient="records"):
        adm_id = row["admission_id"].strip()
        if adm_id in seen_admission_ids:
            metrics["exact_duplicate_admission_ids_removed"] += 1
            log_dq(row, "DUPLICATE_ADMISSION_ID", "ERROR", f"Duplicate admission_id '{adm_id}' removed.")
            continue
        seen_admission_ids.add(adm_id)

        dept_id, mapped = standardize_department(row["department"])
        if not mapped or dept_id is None:
            log_dq(row, "UNKNOWN_DEPARTMENT", "ERROR", f"Unmapped department '{row['department']}'.")
            continue
        if row["department"] != canonical_dept_names[dept_id]:
            metrics["department_labels_standardized"] += 1

        admit_res = parse_timestamp(row["admission_ts"])
        if admit_res.dt is None:
            metrics["invalid_date_rows_quarantined"] += 1
            log_dq(
                row,
                "INVALID_ADMISSION_DATE",
                "ERROR",
                admit_res.error or "Missing admission timestamp.",
            )
            continue
        if admit_res.fmt_used and not admit_res.fmt_used.startswith("%Y-%m-%d "):
            metrics["non_iso_date_strings_parsed"] += 1

        raw_disc = row["discharge_ts"].strip()
        status = row["admission_status"].strip().upper()
        disc_dt: datetime | None = None

        if raw_disc == "":
            if status == "ACTIVE":
                disc_dt = None
            else:
                metrics["missing_discharge_anomaly_quarantined"] += 1
                log_dq(
                    row,
                    "MISSING_DISCHARGE_FOR_CLOSED_STAY",
                    "ERROR",
                    f"Status '{status}' requires discharge_ts; quarantined from ALOS/occupancy.",
                )
                continue
        else:
            disc_res = parse_timestamp(raw_disc)
            if disc_res.dt is None:
                metrics["invalid_date_rows_quarantined"] += 1
                log_dq(
                    row,
                    "INVALID_DISCHARGE_DATE",
                    "ERROR",
                    disc_res.error or "Invalid discharge timestamp.",
                )
                continue
            disc_dt = disc_res.dt
            if disc_res.fmt_used and not disc_res.fmt_used.startswith("%Y-%m-%d "):
                metrics["non_iso_date_strings_parsed"] += 1

            if disc_dt < admit_res.dt:
                metrics["inverted_negative_los_quarantined"] += 1
                log_dq(
                    row,
                    "NEGATIVE_LOS_INVERTED_DATES",
                    "ERROR",
                    f"discharge_ts ({disc_dt}) precedes admission_ts ({admit_res.dt}).",
                )
                continue

        stage_valid.append(
            {
                "admission_id": adm_id,
                "patient_id": row["patient_id"].strip(),
                "age_group": row["age_group"].strip(),
                "gender": row["gender"].strip(),
                "insurance_type": row["insurance_type"].strip(),
                "department_id": dept_id,
                "admission_ts": admit_res.dt,
                "discharge_ts": disc_dt,
                "admission_type": row["admission_type"].strip(),
                "admission_status": status,
                "discharge_disposition": row["discharge_disposition"].strip(),
                "primary_diagnosis_group": row["primary_diagnosis_group"].strip(),
                "bed_code": row["bed_code"].strip(),
                "raw_snapshot": row,
                "has_patient_overlap_flag": 0,
                "overlap_resolution_note": "",
            }
        )

    # Resolve overlapping stays per patient
    stage_valid.sort(
        key=lambda r: (
            r["patient_id"],
            r["admission_ts"],
            r["discharge_ts"] or REPORT_CUTOFF_TS,
            r["admission_id"],
        )
    )

    cleaned_records: list[dict[str, Any]] = []
    last_kept_by_patient: dict[str, dict[str, Any]] = {}

    for curr in stage_valid:
        pid = curr["patient_id"]
        prev = last_kept_by_patient.get(pid)
        if prev is not None:
            prev_end = prev["discharge_ts"] or REPORT_CUTOFF_TS
            if curr["admission_ts"] < prev_end:
                if curr["department_id"] == prev["department_id"] or curr["admission_ts"] == prev["admission_ts"]:
                    metrics["patient_overlap_duplicates_quarantined"] += 1
                    prev["has_patient_overlap_flag"] = 1
                    if not prev["overlap_resolution_note"]:
                        prev["overlap_resolution_note"] = (
                            f"Primary stay retained; overlapping duplicate {curr['admission_id']} quarantined"
                        )
                    log_dq(
                        curr["raw_snapshot"],
                        "PATIENT_OVERLAP_DUPLICATE",
                        "WARNING",
                        f"Patient {pid} overlaps {prev['admission_id']} ({prev['admission_ts']}..{prev_end}) in same unit/start.",
                    )
                    continue
                else:
                    # Cross-department transfer overlap: cap previous stay at new admission timestamp
                    metrics["patient_overlap_transfer_adjusted"] += 1
                    old_end_str = prev_end.strftime("%Y-%m-%d %H:%M")
                    prev["discharge_ts"] = curr["admission_ts"]
                    prev["admission_status"] = "DISCHARGED"
                    prev["discharge_disposition"] = "Transfer"
                    prev["has_patient_overlap_flag"] = 1
                    prev["overlap_resolution_note"] = (
                        f"Transfer overlap resolved: end capped from {old_end_str} to {curr['admission_ts'].strftime('%Y-%m-%d %H:%M')}"
                    )
                    curr["has_patient_overlap_flag"] = 1
                    curr["overlap_resolution_note"] = (
                        f"Transfer overlap target: prior stay {prev['admission_id']} capped"
                    )

        cleaned_records.append(curr)
        last_kept_by_patient[pid] = curr

    # Compute final LOS & Star Schema columns
    fact_rows: list[dict[str, Any]] = []
    patient_dim_map: dict[str, dict[str, str]] = {}

    for rec in cleaned_records:
        admit_ts: datetime = rec["admission_ts"]
        disc_ts: datetime | None = rec["discharge_ts"]
        los_info = compute_los_fields(admit_ts, disc_ts)

        if los_info["is_active_stay"] == 1:
            metrics["valid_active_open_stays"] += 1
        if los_info["is_same_day_discharge"] == 1:
            metrics["same_day_discharges"] += 1

        patient_dim_map[rec["patient_id"]] = {
            "patient_id": rec["patient_id"],
            "age_group": rec["age_group"],
            "gender": rec["gender"],
            "insurance_type": rec["insurance_type"],
        }

        fact_rows.append(
            {
                "admission_id": rec["admission_id"],
                "patient_id": rec["patient_id"],
                "department_id": rec["department_id"],
                "admission_date_key": int(admit_ts.strftime("%Y%m%d")),
                "discharge_date_key": int(disc_ts.strftime("%Y%m%d")) if disc_ts else "",
                "admission_ts": admit_ts.strftime("%Y-%m-%d %H:%M:%S"),
                "discharge_ts": disc_ts.strftime("%Y-%m-%d %H:%M:%S") if disc_ts else "",
                "admission_type": rec["admission_type"],
                "admission_status": rec["admission_status"],
                "discharge_disposition": rec["discharge_disposition"],
                "primary_diagnosis_group": rec["primary_diagnosis_group"],
                "bed_code": rec["bed_code"],
                "is_discharged": los_info["is_discharged"],
                "is_active_stay": los_info["is_active_stay"],
                "is_same_day_discharge": los_info["is_same_day_discharge"],
                "has_patient_overlap_flag": rec["has_patient_overlap_flag"],
                "overlap_resolution_note": rec["overlap_resolution_note"],
                "los_hours": los_info["los_hours"] if los_info["los_hours"] is not None else "",
                "los_days_exact": f"{los_info['los_days_exact']:.4f}" if los_info["los_days_exact"] is not None else "",
                "los_calendar_nights": los_info["los_calendar_nights"] if los_info["los_calendar_nights"] is not None else "",
                "los_billable_bed_days": los_info["los_billable_bed_days"] if los_info["los_billable_bed_days"] is not None else "",
            }
        )

    fact_df = pd.DataFrame(fact_rows).sort_values(["admission_ts", "admission_id"]).reset_index(drop=True)
    dim_date_df = build_dim_date(DIM_DATE_START, REPORT_END_DATE)
    dim_patient_df = pd.DataFrame(patient_dim_map.values()).sort_values("patient_id").reset_index(drop=True)
    dq_df = pd.DataFrame(dq_exceptions)

    # Build FACT_DAILY_OCCUPANCY for 2025-01-01 .. 2025-12-31 across all 6 departments
    dept_meta = dept_df.set_index("department_id").to_dict(orient="index")
    occ_counts: dict[tuple[date, str], dict[str, int]] = {}

    curr_d = REPORT_START_DATE
    while curr_d <= REPORT_END_DATE:
        for dept_id in dept_meta:
            occ_counts[(curr_d, dept_id)] = {
                "midnight_occupied_beds": 0,
                "admissions_on_day": 0,
                "discharges_on_day": 0,
                "same_day_visits": 0,
                "active_open_stays": 0,
            }
        curr_d += timedelta(days=1)

    for rec in cleaned_records:
        admit_d = rec["admission_ts"].date()
        disc_d = rec["discharge_ts"].date() if rec["discharge_ts"] is not None else None
        dept_id = rec["department_id"]

        if REPORT_START_DATE <= admit_d <= REPORT_END_DATE:
            occ_counts[(admit_d, dept_id)]["admissions_on_day"] += 1
            if disc_d is not None and admit_d == disc_d:
                occ_counts[(admit_d, dept_id)]["same_day_visits"] += 1

        if disc_d is not None and REPORT_START_DATE <= disc_d <= REPORT_END_DATE:
            occ_counts[(disc_d, dept_id)]["discharges_on_day"] += 1

        # Midnight census half-open interval [admit_d, disc_d) or [admit_d, 2026-01-01) if active
        occ_start = max(REPORT_START_DATE, admit_d)
        occ_end = (REPORT_END_DATE + timedelta(days=1)) if disc_d is None else min(REPORT_END_DATE + timedelta(days=1), disc_d)
        d_ptr = occ_start
        while d_ptr < occ_end:
            occ_counts[(d_ptr, dept_id)]["midnight_occupied_beds"] += 1
            if disc_d is None:
                occ_counts[(d_ptr, dept_id)]["active_open_stays"] += 1
            d_ptr += timedelta(days=1)

    daily_rows: list[dict[str, Any]] = []
    curr_d = REPORT_START_DATE
    while curr_d <= REPORT_END_DATE:
        date_key = int(curr_d.strftime("%Y%m%d"))
        for dept_id, info in dept_meta.items():
            counts = occ_counts[(curr_d, dept_id)]
            avail = int(info["total_beds"])
            occ_pct = round(counts["midnight_occupied_beds"] * 100.0 / avail, 2)
            peak_flag = 1 if occ_pct >= float(info["peak_threshold_pct"]) else 0
            daily_rows.append(
                {
                    "date_key": date_key,
                    "department_id": dept_id,
                    "midnight_occupied_beds": counts["midnight_occupied_beds"],
                    "available_beds": avail,
                    "occupancy_pct": f"{occ_pct:.2f}",
                    "admissions_on_day": counts["admissions_on_day"],
                    "discharges_on_day": counts["discharges_on_day"],
                    "same_day_visits": counts["same_day_visits"],
                    "active_open_stays": counts["active_open_stays"],
                    "is_peak_load_day": peak_flag,
                }
            )
        curr_d += timedelta(days=1)

    daily_df = pd.DataFrame(daily_rows)

    # Export all processed artifacts
    dim_date_df.to_csv(output_dir / "dim_date.csv", index=False)
    dept_df.to_csv(output_dir / "dim_department.csv", index=False)
    dim_patient_df.to_csv(output_dir / "dim_patient.csv", index=False)
    fact_df.to_csv(output_dir / "fact_admissions.csv", index=False)
    daily_df.to_csv(output_dir / "fact_daily_occupancy.csv", index=False)
    dq_df.to_csv(output_dir / "dq_exceptions.csv", index=False)

    # Summary JSON for DQ report & insights
    discharged_subset = fact_df[fact_df["is_discharged"] == 1].copy()
    discharged_subset["los_days_exact_f"] = discharged_subset["los_days_exact"].astype(float)
    discharged_subset["los_calendar_nights_f"] = discharged_subset["los_calendar_nights"].astype(float)

    daily_num = daily_df.copy()
    daily_num["occupancy_pct_f"] = daily_num["occupancy_pct"].astype(float)
    hospital_daily = (
        daily_num.groupby("date_key", as_index=False)[["midnight_occupied_beds", "available_beds", "same_day_visits"]]
        .sum()
    )
    hospital_daily["hospital_occ_pct"] = (
        hospital_daily["midnight_occupied_beds"] * 100.0 / hospital_daily["available_beds"]
    ).round(2)

    summary = {
        "pipeline_metrics": {
            **metrics,
            "clean_fact_admissions_rows": len(fact_df),
            "total_quarantined_rows": len(dq_df),
            "distinct_patients": len(dim_patient_df),
            "daily_occupancy_rows": len(daily_df),
        },
        "dq_rule_breakdown": dq_df["dq_rule_code"].value_counts().to_dict() if not dq_df.empty else {},
        "kpi_overview": {
            "total_cleaned_admissions": int(len(fact_df)),
            "completed_discharges": int(len(discharged_subset)),
            "active_open_stays": int(metrics["valid_active_open_stays"]),
            "same_day_discharges": int(metrics["same_day_discharges"]),
            "same_day_discharge_rate_pct": round(metrics["same_day_discharges"] * 100.0 / len(discharged_subset), 2),
            "overall_alos_exact_days": round(float(discharged_subset["los_days_exact_f"].mean()), 4),
            "overall_alos_calendar_nights": round(float(discharged_subset["los_calendar_nights_f"].mean()), 4),
            "overall_weighted_occupancy_pct": round(
                float(daily_num["midnight_occupied_beds"].sum() * 100.0 / daily_num["available_beds"].sum()), 2
            ),
            "dept_peak_load_day_instances": int(daily_num["is_peak_load_day"].sum()),
            "hospital_peak_days_ge_90_pct": int((hospital_daily["hospital_occ_pct"] >= 90.0).sum()),
            "max_hospital_occupancy_pct": float(hospital_daily["hospital_occ_pct"].max()),
        },
    }
    with (output_dir / "data_quality_summary.json").open("w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    print(f"Cleaned {len(fact_df)} admissions, quarantined {len(dq_df)} DQ exceptions -> {output_dir}")
    return summary


if __name__ == "__main__":
    run_cleaning_pipeline()
