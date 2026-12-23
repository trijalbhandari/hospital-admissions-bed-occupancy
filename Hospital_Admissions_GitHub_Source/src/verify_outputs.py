"""Verify processed outputs, referential integrity, and the 20-patient manual LOS audit."""

from __future__ import annotations

from pathlib import Path
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parent.parent
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
VALIDATION_DIR = PROJECT_ROOT / "data" / "validation"

EXPECTED_20_PATIENT_AUDIT = [
    {"patient_id": "P9001", "admission_id": "ADM9001", "expected_disposition": "KEPT", "expected_los_hours": 78.00, "expected_los_days_exact": 3.2500, "expected_los_nights": 3, "expected_billable_days": 3, "expected_same_day": 0, "expected_active": 0, "expected_overlap_flag": 0, "scenario": "Standard multi-day stay (3d 6h)"},
    {"patient_id": "P9002", "admission_id": "ADM9002", "expected_disposition": "KEPT", "expected_los_hours": 120.00, "expected_los_days_exact": 5.0000, "expected_los_nights": 5, "expected_billable_days": 5, "expected_same_day": 0, "expected_active": 0, "expected_overlap_flag": 0, "scenario": "Exact integer multi-day stay (5.0d)"},
    {"patient_id": "P9003", "admission_id": "ADM9003", "expected_disposition": "KEPT", "expected_los_hours": 60.00, "expected_los_days_exact": 2.5000, "expected_los_nights": 3, "expected_billable_days": 3, "expected_same_day": 0, "expected_active": 0, "expected_overlap_flag": 0, "scenario": "Month-boundary stay (Feb 27 -> Mar 2)"},
    {"patient_id": "P9004", "admission_id": "ADM9004", "expected_disposition": "KEPT", "expected_los_hours": 6.00, "expected_los_days_exact": 0.2500, "expected_los_nights": 0, "expected_billable_days": 1, "expected_same_day": 1, "expected_active": 0, "expected_overlap_flag": 0, "scenario": "Same-day discharge (6 hours)"},
    {"patient_id": "P9005", "admission_id": "ADM9005", "expected_disposition": "KEPT", "expected_los_hours": 11.25, "expected_los_days_exact": 0.4688, "expected_los_nights": 0, "expected_billable_days": 1, "expected_same_day": 1, "expected_active": 0, "expected_overlap_flag": 0, "scenario": "Same-day discharge (11h 15m)"},
    {"patient_id": "P9006", "admission_id": "ADM9006", "expected_disposition": "KEPT", "expected_los_hours": 3.00, "expected_los_days_exact": 0.1250, "expected_los_nights": 0, "expected_billable_days": 1, "expected_same_day": 1, "expected_active": 0, "expected_overlap_flag": 0, "scenario": "Same-day discharge with DD/MM/YYYY format"},
    {"patient_id": "P9007", "admission_id": "ADM9007", "expected_disposition": "KEPT_ACTIVE", "expected_los_hours": None, "expected_los_days_exact": None, "expected_los_nights": None, "expected_billable_days": None, "expected_same_day": 0, "expected_active": 1, "expected_overlap_flag": 0, "scenario": "Missing discharge date (valid ACTIVE ICU stay)"},
    {"patient_id": "P9008", "admission_id": "ADM9008", "expected_disposition": "KEPT_ACTIVE", "expected_los_hours": None, "expected_los_days_exact": None, "expected_los_nights": None, "expected_billable_days": None, "expected_same_day": 0, "expected_active": 1, "expected_overlap_flag": 0, "scenario": "Missing discharge date (valid ACTIVE GenMed stay)"},
    {"patient_id": "P9009", "admission_id": "ADM9009", "expected_disposition": "QUARANTINED:MISSING_DISCHARGE_FOR_CLOSED_STAY", "expected_los_hours": None, "expected_los_days_exact": None, "expected_los_nights": None, "expected_billable_days": None, "expected_same_day": None, "expected_active": None, "expected_overlap_flag": None, "scenario": "Missing discharge date anomaly on DISCHARGED row"},
    {"patient_id": "P9010", "admission_id": "ADM9010", "expected_disposition": "KEPT", "expected_los_hours": 36.00, "expected_los_days_exact": 1.5000, "expected_los_nights": 1, "expected_billable_days": 1, "expected_same_day": 0, "expected_active": 0, "expected_overlap_flag": 1, "scenario": "Cross-dept transfer overlap source (end capped at Jul 11 20:00)"},
    {"patient_id": "P9010", "admission_id": "ADM9011", "expected_disposition": "KEPT", "expected_los_hours": 96.00, "expected_los_days_exact": 4.0000, "expected_los_nights": 4, "expected_billable_days": 4, "expected_same_day": 0, "expected_active": 0, "expected_overlap_flag": 1, "scenario": "Cross-dept transfer overlap target (ICU)"},
    {"patient_id": "P9011", "admission_id": "ADM9012", "expected_disposition": "KEPT", "expected_los_hours": 96.00, "expected_los_days_exact": 4.0000, "expected_los_nights": 4, "expected_billable_days": 4, "expected_same_day": 0, "expected_active": 0, "expected_overlap_flag": 1, "scenario": "Same-dept overlap primary stay retained"},
    {"patient_id": "P9011", "admission_id": "ADM9013", "expected_disposition": "QUARANTINED:PATIENT_OVERLAP_DUPLICATE", "expected_los_hours": None, "expected_los_days_exact": None, "expected_los_nights": None, "expected_billable_days": None, "expected_same_day": None, "expected_active": None, "expected_overlap_flag": None, "scenario": "Same-dept nested duplicate overlap quarantined"},
    {"patient_id": "P9012", "admission_id": "ADM9014", "expected_disposition": "KEPT", "expected_los_hours": 66.00, "expected_los_days_exact": 2.7500, "expected_los_nights": 3, "expected_billable_days": 3, "expected_same_day": 0, "expected_active": 0, "expected_overlap_flag": 0, "scenario": "Mixed MM-DD-YYYY date format"},
    {"patient_id": "P9013", "admission_id": "ADM9015", "expected_disposition": "KEPT", "expected_los_hours": 78.00, "expected_los_days_exact": 3.2500, "expected_los_nights": 3, "expected_billable_days": 3, "expected_same_day": 0, "expected_active": 0, "expected_overlap_flag": 0, "scenario": "Mixed DD/MM/YYYY format + messy dept casing"},
    {"patient_id": "P9014", "admission_id": "ADM9016", "expected_disposition": "KEPT_AND_DUP_REMOVED", "expected_los_hours": 60.00, "expected_los_days_exact": 2.5000, "expected_los_nights": 3, "expected_billable_days": 3, "expected_same_day": 0, "expected_active": 0, "expected_overlap_flag": 0, "scenario": "Exact duplicate admission_id deduplicated"},
    {"patient_id": "P9015", "admission_id": "ADM9017", "expected_disposition": "QUARANTINED:NEGATIVE_LOS_INVERTED_DATES", "expected_los_hours": None, "expected_los_days_exact": None, "expected_los_nights": None, "expected_billable_days": None, "expected_same_day": None, "expected_active": None, "expected_overlap_flag": None, "scenario": "Inverted dates (discharge precedes admission)"},
    {"patient_id": "P9016", "admission_id": "ADM9018", "expected_disposition": "KEPT", "expected_los_hours": 336.00, "expected_los_days_exact": 14.0000, "expected_los_nights": 14, "expected_billable_days": 14, "expected_same_day": 0, "expected_active": 0, "expected_overlap_flag": 0, "scenario": "Long ICU stay crossing Oct -> Nov boundary"},
    {"patient_id": "P9017", "admission_id": "ADM9019", "expected_disposition": "KEPT", "expected_los_hours": 12.00, "expected_los_days_exact": 0.5000, "expected_los_nights": 1, "expected_billable_days": 1, "expected_same_day": 0, "expected_active": 0, "expected_overlap_flag": 0, "scenario": "Short <24h overnight stay crossing midnight"},
    {"patient_id": "P9018", "admission_id": "ADM9020", "expected_disposition": "KEPT", "expected_los_hours": 4.00, "expected_los_days_exact": 0.1667, "expected_los_nights": 0, "expected_billable_days": 1, "expected_same_day": 1, "expected_active": 0, "expected_overlap_flag": 0, "scenario": "Non-overlapping same-day discharge before readmission"},
    {"patient_id": "P9018", "admission_id": "ADM9021", "expected_disposition": "KEPT", "expected_los_hours": 72.00, "expected_los_days_exact": 3.0000, "expected_los_nights": 3, "expected_billable_days": 3, "expected_same_day": 0, "expected_active": 0, "expected_overlap_flag": 0, "scenario": "Same-day evening readmission (6h gap, non-overlapping)"},
    {"patient_id": "P9019", "admission_id": "ADM9022", "expected_disposition": "KEPT", "expected_los_hours": 114.00, "expected_los_days_exact": 4.7500, "expected_los_nights": 5, "expected_billable_days": 5, "expected_same_day": 0, "expected_active": 0, "expected_overlap_flag": 0, "scenario": "Holiday peak-load inpatient stay"},
    {"patient_id": "P9020", "admission_id": "ADM9023", "expected_disposition": "KEPT", "expected_los_hours": 12.00, "expected_los_days_exact": 0.5000, "expected_los_nights": 0, "expected_billable_days": 1, "expected_same_day": 1, "expected_active": 0, "expected_overlap_flag": 0, "scenario": "Year-end same-day discharge on cutoff date"},
]


def verify_all() -> pd.DataFrame:
    """Run integrity checks and generate manual_20_patients_audit.csv."""
    VALIDATION_DIR.mkdir(parents=True, exist_ok=True)

    dim_date = pd.read_csv(PROCESSED_DIR / "dim_date.csv")
    dim_dept = pd.read_csv(PROCESSED_DIR / "dim_department.csv")
    dim_patient = pd.read_csv(PROCESSED_DIR / "dim_patient.csv")
    fact_adm = pd.read_csv(PROCESSED_DIR / "fact_admissions.csv")
    fact_occ = pd.read_csv(PROCESSED_DIR / "fact_daily_occupancy.csv")
    dq = pd.read_csv(PROCESSED_DIR / "dq_exceptions.csv")

    # 1. Referential integrity assertions
    assert fact_adm["admission_id"].is_unique, "FACT_ADMISSIONS admission_id must be unique"
    assert set(fact_adm["department_id"]).issubset(set(dim_dept["department_id"])), "Invalid department FK"
    assert set(fact_adm["patient_id"]).issubset(set(dim_patient["patient_id"])), "Invalid patient FK"
    assert set(fact_adm["admission_date_key"]).issubset(set(dim_date["date_key"])), "Invalid admission date FK"
    disc_keys = set(fact_adm["discharge_date_key"].dropna().astype(int))
    assert disc_keys.issubset(set(dim_date["date_key"])), "Invalid discharge date FK"
    assert set(fact_occ["date_key"]).issubset(set(dim_date["date_key"])), "Invalid occupancy date FK"
    assert set(fact_occ["department_id"]).issubset(set(dim_dept["department_id"])), "Invalid occupancy dept FK"

    # 2. Verify zero unresolved patient overlaps
    fact_sorted = fact_adm.sort_values(["patient_id", "admission_ts", "admission_id"]).copy()
    fact_sorted["adm_dt"] = pd.to_datetime(fact_sorted["admission_ts"])
    fact_sorted["eff_end"] = pd.to_datetime(fact_sorted["discharge_ts"]).fillna(pd.Timestamp("2025-12-31 23:59:59"))
    for pid, grp in fact_sorted.groupby("patient_id"):
        if len(grp) > 1:
            ends = grp["eff_end"].tolist()
            starts = grp["adm_dt"].tolist()
            for idx in range(1, len(grp)):
                assert starts[idx] >= ends[idx - 1], f"Unresolved overlap for patient {pid}"

    # 3. Verify 20 benchmark patients manually
    fact_lookup = fact_adm.set_index("admission_id").to_dict(orient="index")
    dq_lookup = dq.groupby("raw_admission_id")["dq_rule_code"].apply(list).to_dict()

    audit_rows = []
    for exp in EXPECTED_20_PATIENT_AUDIT:
        adm_id = exp["admission_id"]
        disp = exp["expected_disposition"]

        if disp.startswith("QUARANTINED:"):
            rule = disp.split(":", 1)[1]
            assert adm_id not in fact_lookup, f"{adm_id} should have been quarantined"
            assert rule in dq_lookup.get(adm_id, []), f"{adm_id} missing expected DQ rule {rule}"
            audit_rows.append(
                {
                    **exp,
                    "actual_disposition": f"QUARANTINED:{rule}",
                    "actual_los_hours": None,
                    "actual_los_days_exact": None,
                    "actual_los_nights": None,
                    "actual_billable_days": None,
                    "verification_status": "PASS",
                }
            )
            continue

        row = fact_lookup[adm_id]
        if disp == "KEPT_AND_DUP_REMOVED":
            assert "DUPLICATE_ADMISSION_ID" in dq_lookup.get(adm_id, []), f"{adm_id} duplicate should be logged"

        actual_hours = None if pd.isna(row["los_hours"]) else round(float(row["los_hours"]), 2)
        actual_days = None if pd.isna(row["los_days_exact"]) else round(float(row["los_days_exact"]), 4)
        actual_nights = None if pd.isna(row["los_calendar_nights"]) else int(row["los_calendar_nights"])
        actual_billable = None if pd.isna(row["los_billable_bed_days"]) else int(row["los_billable_bed_days"])

        assert actual_hours == exp["expected_los_hours"], f"{adm_id} hours mismatch: {actual_hours} != {exp['expected_los_hours']}"
        assert actual_days == exp["expected_los_days_exact"], f"{adm_id} days mismatch: {actual_days} != {exp['expected_los_days_exact']}"
        assert actual_nights == exp["expected_los_nights"], f"{adm_id} nights mismatch: {actual_nights} != {exp['expected_los_nights']}"
        assert actual_billable == exp["expected_billable_days"], f"{adm_id} billable mismatch: {actual_billable} != {exp['expected_billable_days']}"
        assert int(row["is_same_day_discharge"]) == exp["expected_same_day"], f"{adm_id} same-day flag mismatch"
        assert int(row["is_active_stay"]) == exp["expected_active"], f"{adm_id} active flag mismatch"
        assert int(row["has_patient_overlap_flag"]) == exp["expected_overlap_flag"], f"{adm_id} overlap flag mismatch"

        audit_rows.append(
            {
                **exp,
                "actual_disposition": disp,
                "actual_los_hours": actual_hours,
                "actual_los_days_exact": actual_days,
                "actual_los_nights": actual_nights,
                "actual_billable_days": actual_billable,
                "verification_status": "PASS",
            }
        )

    audit_df = pd.DataFrame(audit_rows)
    out_csv = VALIDATION_DIR / "manual_20_patients_audit.csv"
    audit_df.to_csv(out_csv, index=False)
    print(f"All integrity checks & 20-patient manual audit PASSED ({len(audit_df)} rows) -> {out_csv}")
    return audit_df


if __name__ == "__main__":
    verify_all()
