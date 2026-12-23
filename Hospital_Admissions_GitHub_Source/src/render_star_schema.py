"""Render a clean, high-resolution Star Schema architecture diagram for docs and the PDF report."""

from __future__ import annotations

from pathlib import Path
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch


PROJECT_ROOT = Path(__file__).resolve().parent.parent
OUT_PATH = PROJECT_ROOT / "reports" / "figures" / "star_schema_diagram.png"


def draw_table_card(
    ax: plt.Axes,
    x: float,
    y: float,
    w: float,
    h: float,
    title: str,
    subtitle: str,
    columns: list[tuple[str, str]],
    header_color: str = "#135D66",
    border_color: str = "#B8C9D9",
    bg_color: str = "#F7FAFC",
) -> None:
    """Draw a crisp database table card with header banner and typed columns."""
    outer = FancyBboxPatch(
        (x, y), w, h,
        boxstyle="round,pad=0.0,rounding_size=0.14",
        facecolor=bg_color, edgecolor=border_color, linewidth=1.4, zorder=2
    )
    ax.add_patch(outer)

    hdr_h = 0.64
    hdr = FancyBboxPatch(
        (x, y + h - hdr_h), w, hdr_h,
        boxstyle="round,pad=0.0,rounding_size=0.12",
        facecolor=header_color, edgecolor=header_color, linewidth=1.0, zorder=3
    )
    ax.add_patch(hdr)
    ax.add_patch(plt.Rectangle((x, y + h - hdr_h), w, 0.16, facecolor=header_color, edgecolor="none", zorder=3))

    ax.text(x + w / 2, y + h - 0.24, title, color="white", fontsize=10.2, fontweight="bold", ha="center", va="center", zorder=4)
    ax.text(x + w / 2, y + h - 0.48, subtitle, color="#D5EAEB", fontsize=7.6, ha="center", va="center", zorder=4)

    top_y = y + h - hdr_h - 0.15
    row_step = (h - hdr_h - 0.22) / max(len(columns), 1)
    for idx, (col_name, col_tag) in enumerate(columns):
        cy = top_y - idx * row_step - row_step * 0.35
        if idx % 2 == 1:
            ax.add_patch(plt.Rectangle((x + 0.04, cy - row_step * 0.45), w - 0.08, row_step * 0.9, facecolor="#EDF3F8", edgecolor="none", zorder=2))
        is_key = "PK" in col_tag or "FK" in col_tag
        ax.text(x + 0.16, cy, col_name, color="#1E3A5F", fontsize=8.0, fontweight="bold" if is_key else "normal", va="center", ha="left", zorder=4)
        tag_color = "#0F6268" if "PK" in col_tag else "#2B5B84" if "FK" in col_tag else "#64748B"
        ax.text(x + w - 0.16, cy, col_tag, color=tag_color, fontsize=7.4, fontweight="bold" if is_key else "normal", va="center", ha="right", zorder=4)


def draw_connector(
    ax: plt.Axes,
    p1: tuple[float, float],
    p2: tuple[float, float],
    label: str,
    rad: float = 0.0,
    dashed: bool = False,
    color: str = "#1E3A5F",
    label_offset: tuple[float, float] = (0.0, 0.0),
) -> None:
    """Draw relationship connector with non-overlapping badge label."""
    style = "dashed" if dashed else "solid"
    arrow = FancyArrowPatch(
        p1, p2,
        arrowstyle="-|>",
        mutation_scale=13,
        linewidth=1.6,
        linestyle=style,
        color=color,
        connectionstyle=f"arc3,rad={rad}",
        zorder=1,
    )
    ax.add_patch(arrow)
    mx = (p1[0] + p2[0]) / 2 + label_offset[0]
    my = (p1[1] + p2[1]) / 2 + label_offset[1]
    ax.text(
        mx, my, label,
        fontsize=7.5, fontweight="bold", color=color, ha="center", va="center",
        bbox=dict(boxstyle="round,pad=0.22", facecolor="white", edgecolor="#CBD7E4", linewidth=0.9),
        zorder=5,
    )


def render_star_schema() -> None:
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(15.5, 8.6), dpi=200)
    ax.set_xlim(0, 16.6)
    ax.set_ylim(0, 8.6)
    ax.axis("off")
    fig.patch.set_facecolor("white")

    # Left Dimensions (x=0.30..3.85)
    draw_table_card(
        ax, 0.30, 4.60, 3.55, 3.55,
        "DIM_DATE", "Conformed Calendar (396 rows: Dec 2024–Dec 2025)",
        [
            ("date_key", "PK NUMBER(8)"),
            ("full_date", "UQ DATE"),
            ("year_num / quarter_label", "NUMBER / VARCHAR2"),
            ("month_num / month_name", "NUMBER / VARCHAR2"),
            ("year_month", "VARCHAR2(7)"),
            ("day_name / is_weekend", "VARCHAR2 / FLAG"),
            ("in_reporting_year", "FLAG (2025=1)"),
        ],
        header_color="#1E3A5F",
    )

    draw_table_card(
        ax, 0.30, 0.45, 3.55, 3.40,
        "DIM_DEPARTMENT", "Clinical Units & Licensed Beds (6 rows)",
        [
            ("department_id", "PK VARCHAR2(20)"),
            ("department_name", "VARCHAR2(100)"),
            ("service_line", "VARCHAR2(50)"),
            ("total_beds", "NUMBER(5) [155 total]"),
            ("target_occupancy_pct", "NUMBER(5,2) [85%]"),
            ("peak_threshold_pct", "NUMBER(5,2) [90%]"),
        ],
        header_color="#1E3A5F",
    )

    # Center Facts (x=6.05..10.65)
    draw_table_card(
        ax, 6.05, 3.70, 4.60, 4.50,
        "FACT_ADMISSIONS", "Transaction Fact (13,479 Cleaned Admissions)",
        [
            ("admission_id", "PK VARCHAR2(20)"),
            ("patient_id", "FK -> DIM_PATIENT"),
            ("department_id", "FK -> DIM_DEPARTMENT"),
            ("admission_date_key", "FK -> DIM_DATE (Active)"),
            ("discharge_date_key", "FK -> DIM_DATE (Inactive)"),
            ("admission_ts / discharge_ts", "TIMESTAMP(0)"),
            ("admission_type / status", "VARCHAR2(30)"),
            ("is_discharged / is_active_stay", "FLAG (0/1)"),
            ("is_same_day_discharge", "FLAG (0/1)"),
            ("has_patient_overlap_flag", "FLAG (0/1)"),
            ("los_hours / los_days_exact", "NUMBER(10,2 / 10,4)"),
            ("los_calendar_nights / billable", "NUMBER(6)"),
        ],
        header_color="#135D66",
    )

    draw_table_card(
        ax, 6.05, 0.35, 4.60, 2.85,
        "FACT_DAILY_OCCUPANCY", "Snapshot Fact (2,190 Rows = 365d x 6 Depts)",
        [
            ("date_key", "PK, FK -> DIM_DATE"),
            ("department_id", "PK, FK -> DIM_DEPARTMENT"),
            ("midnight_occupied_beds", "NUMBER(6)"),
            ("available_beds / occupancy_pct", "NUMBER(5) / NUMBER(6,2)"),
            ("admissions / discharges / same_day", "Daily Counts"),
            ("active_open_stays / is_peak_load_day", "Count / FLAG (>=90%)"),
        ],
        header_color="#135D66",
    )

    # Right Tables (x=12.75..16.30)
    draw_table_card(
        ax, 12.75, 5.20, 3.55, 2.65,
        "DIM_PATIENT", "Patient Demographics (5,068 rows)",
        [
            ("patient_id", "PK VARCHAR2(20)"),
            ("age_group", "VARCHAR2(20)"),
            ("gender", "VARCHAR2(10)"),
            ("insurance_type", "VARCHAR2(30)"),
        ],
        header_color="#1E3A5F",
    )

    draw_table_card(
        ax, 12.75, 0.65, 3.55, 3.60,
        "STG_ADMISSIONS_DQ_EXCEPTIONS", "Quarantine Audit Table (60 rows)",
        [
            ("exception_id", "PK IDENTITY"),
            ("raw_admission_id / patient_id", "VARCHAR2(30)"),
            ("department_raw", "VARCHAR2(100)"),
            ("admission_ts_raw / discharge_raw", "VARCHAR2(50)"),
            ("dq_rule_code", "VARCHAR2(60)"),
            ("dq_severity / dq_description", "ERROR / WARNING"),
            ("detected_at", "TIMESTAMP(0)"),
        ],
        header_color="#8B2635",
        border_color="#D9B8BE",
        bg_color="#FDF8F9",
    )

    # Clean non-overlapping connectors in wide gutters
    draw_connector(ax, (3.85, 7.05), (6.05, 6.70), "1:* Admit (Active)", rad=0.04, color="#1E3A5F", label_offset=(0.0, 0.16))
    draw_connector(ax, (3.85, 5.95), (6.05, 6.10), "1:* Discharge (Inactive)", rad=-0.06, dashed=True, color="#4B6A88", label_offset=(0.0, -0.22))
    draw_connector(ax, (3.45, 4.60), (6.05, 2.45), "1:* Daily Date", rad=0.10, color="#1E3A5F", label_offset=(-0.10, 0.25))

    draw_connector(ax, (3.85, 2.95), (6.05, 5.30), "1:* Department", rad=-0.08, color="#1E3A5F", label_offset=(0.15, 0.20))
    draw_connector(ax, (3.85, 1.55), (6.05, 1.55), "1:* Dept Beds", rad=0.0, color="#1E3A5F", label_offset=(0.0, 0.0))

    draw_connector(ax, (12.75, 6.65), (10.65, 7.05), "1:* Patient", rad=0.0, color="#1E3A5F", label_offset=(0.0, 0.0))
    draw_connector(ax, (10.65, 4.45), (12.75, 2.85), "DQ Quarantine\n(60 rows)", rad=0.06, dashed=True, color="#8B2635", label_offset=(0.0, 0.10))

    plt.tight_layout(pad=0.3)
    plt.savefig(OUT_PATH, dpi=200, bbox_inches="tight")
    plt.close(fig)
    print(f"Rendered Star Schema diagram -> {OUT_PATH}")


if __name__ == "__main__":
    render_star_schema()
