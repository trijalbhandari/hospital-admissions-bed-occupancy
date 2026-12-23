"""Unit tests for date parsing, LOS edge cases, overlap resolution, and dataset verification."""

from datetime import datetime
from src.clean_admissions import compute_los_fields, parse_timestamp, standardize_department
from src.verify_outputs import verify_all


def test_parse_mixed_timestamp_formats() -> None:
    assert parse_timestamp("2025-05-19 09:00").dt == datetime(2025, 5, 19, 9, 0)
    assert parse_timestamp("19/05/2025 09:00").dt == datetime(2025, 5, 19, 9, 0)
    assert parse_timestamp("09-18-2025 14:00").dt == datetime(2025, 9, 18, 14, 0)
    assert parse_timestamp("2025-05-19T09:00:00").dt == datetime(2025, 5, 19, 9, 0)
    assert parse_timestamp("2025-13-45 10:00").dt is None
    assert parse_timestamp("TBD").dt is None
    assert parse_timestamp("").dt is None


def test_department_standardization() -> None:
    assert standardize_department("  cardio ")[0] == "DEPT_CARD"
    assert standardize_department("ICU")[0] == "DEPT_ICU"
    assert standardize_department("gen med")[0] == "DEPT_GENM"
    assert standardize_department("Unknown Dept")[0] is None


def test_los_same_day_vs_overnight_vs_active() -> None:
    # Same-day 6-hour discharge
    same_day = compute_los_fields(datetime(2025, 3, 14, 8, 0), datetime(2025, 3, 14, 14, 0))
    assert same_day["is_same_day_discharge"] == 1
    assert same_day["los_hours"] == 6.0
    assert same_day["los_days_exact"] == 0.25
    assert same_day["los_calendar_nights"] == 0
    assert same_day["los_billable_bed_days"] == 1

    # Short <24h overnight stay crossing midnight
    overnight = compute_los_fields(datetime(2025, 4, 20, 22, 0), datetime(2025, 4, 21, 10, 0))
    assert overnight["is_same_day_discharge"] == 0
    assert overnight["los_hours"] == 12.0
    assert overnight["los_days_exact"] == 0.5
    assert overnight["los_calendar_nights"] == 1
    assert overnight["los_billable_bed_days"] == 1

    # Missing discharge (active open stay)
    active = compute_los_fields(datetime(2025, 12, 28, 11, 0), None)
    assert active["is_active_stay"] == 1
    assert active["is_discharged"] == 0
    assert active["los_days_exact"] is None


def test_processed_outputs_and_20_patient_audit() -> None:
    audit_df = verify_all()
    assert len(audit_df) == 23
    assert (audit_df["verification_status"] == "PASS").all()
    assert audit_df["patient_id"].nunique() == 20
