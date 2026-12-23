"""Build and execute the EDA & cleaning notebook and generate visual charts into reports/figures."""

from __future__ import annotations

import base64
import contextlib
import io
from pathlib import Path
import nbformat as nbf


PROJECT_ROOT = Path(__file__).resolve().parent.parent
NB_PATH = PROJECT_ROOT / "notebooks" / "01_admissions_cleaning_and_eda.ipynb"
FIG_DIR = PROJECT_ROOT / "reports" / "figures"


def build_and_run_notebook() -> None:
    NB_PATH.parent.mkdir(parents=True, exist_ok=True)
    FIG_DIR.mkdir(parents=True, exist_ok=True)

    nb = nbf.v4.new_notebook()
    cells = []

    cells.append(
        nbf.v4.new_markdown_cell(
            "# Hospital Admissions & Bed Occupancy — Cleaning, Edge-Case Audit & EDA\n\n"
            "This notebook demonstrates:\n"
            "1. Running the deterministic Python cleaning pipeline (`src/clean_admissions.py`)\n"
            "2. Python multi-format date parsing (`YYYY-MM-DD`, `DD/MM/YYYY`, `MM-DD-YYYY`, ISO-8601)\n"
            "3. Edge-case resolution: **same-day discharges**, **missing discharge dates**, and **overlapping stays**\n"
            "4. Manual verification of the **20 benchmark patients (`P9001`–`P9020`)**\n"
            "5. Exploratory analysis of **ALOS**, **Weighted Bed Occupancy %**, **monthly seasonality**, and **peak-load days**"
        )
    )

    code_1 = """from pathlib import Path
import json
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import sys

PROJECT_ROOT = Path.cwd().parent if Path.cwd().name == 'notebooks' else Path.cwd()
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.clean_admissions import run_cleaning_pipeline
from src.verify_outputs import verify_all

summary = run_cleaning_pipeline(
    raw_admissions_path=PROJECT_ROOT / 'data' / 'raw' / 'hospital_admissions_raw.csv',
    raw_departments_path=PROJECT_ROOT / 'data' / 'raw' / 'department_beds.csv',
    output_dir=PROJECT_ROOT / 'data' / 'processed',
)
audit_df = verify_all()
print(json.dumps(summary['kpi_overview'], indent=2))
"""
    cells.append(nbf.v4.new_code_cell(code_1))

    cells.append(
        nbf.v4.new_markdown_cell(
            "## 1. Data Quality Quarantine Breakdown & 20-Patient Manual LOS Audit"
        )
    )

    code_2 = """dq_df = pd.read_csv(PROJECT_ROOT / 'data' / 'processed' / 'dq_exceptions.csv')
print('Quarantined Records by Rule:')
print(dq_df['dq_rule_code'].value_counts().to_frame('count'))

print('\\n20-Patient Manual Verification Summary:')
cols = ['patient_id', 'admission_id', 'actual_disposition', 'actual_los_hours', 'actual_los_days_exact', 'actual_los_nights', 'verification_status']
print(audit_df[cols].to_string(index=False))
"""
    cells.append(nbf.v4.new_code_cell(code_2))

    cells.append(
        nbf.v4.new_markdown_cell(
            "## 2. Department Occupancy %, ALOS & Same-Day Discharge Profile"
        )
    )

    code_3 = """fact_df = pd.read_csv(PROJECT_ROOT / 'data' / 'processed' / 'fact_admissions.csv')
occ_df = pd.read_csv(PROJECT_ROOT / 'data' / 'processed' / 'fact_daily_occupancy.csv')
dept_df = pd.read_csv(PROJECT_ROOT / 'data' / 'processed' / 'dim_department.csv')
date_df = pd.read_csv(PROJECT_ROOT / 'data' / 'processed' / 'dim_date.csv')

fact_df['los_days_exact_f'] = pd.to_numeric(fact_df['los_days_exact'], errors='coerce')
occ_df['occupancy_pct_f'] = occ_df['occupancy_pct'].astype(float)

m_occ = occ_df.merge(dept_df, on='department_id').merge(date_df, on='date_key')
dept_summary = (
    m_occ.groupby(['department_id', 'department_name', 'total_beds'], as_index=False)
    .agg(
        occupied_bed_nights=('midnight_occupied_beds', 'sum'),
        available_bed_days=('available_beds', 'sum'),
        max_occupancy_pct=('occupancy_pct_f', 'max'),
        peak_load_days=('is_peak_load_day', 'sum'),
    )
)
dept_summary['weighted_occupancy_pct'] = (
    dept_summary['occupied_bed_nights'] * 100.0 / dept_summary['available_bed_days']
).round(2)

adm_dept = fact_df.groupby('department_id', as_index=False).agg(
    admissions=('admission_id', 'count'),
    discharges=('is_discharged', 'sum'),
    same_day_discharges=('is_same_day_discharge', 'sum'),
    alos_exact_days=('los_days_exact_f', 'mean'),
)
adm_dept['same_day_rate_pct'] = (adm_dept['same_day_discharges'] * 100.0 / adm_dept['discharges']).round(2)
adm_dept['alos_exact_days'] = adm_dept['alos_exact_days'].round(2)

dept_summary = dept_summary.merge(adm_dept, on='department_id').sort_values('weighted_occupancy_pct', ascending=False)
print(dept_summary[['department_name', 'total_beds', 'admissions', 'alos_exact_days', 'same_day_rate_pct', 'weighted_occupancy_pct', 'max_occupancy_pct', 'peak_load_days']].to_string(index=False))

# Chart 1: Department Occupancy % and ALOS
fig_dir = PROJECT_ROOT / 'reports' / 'figures'
fig_dir.mkdir(parents=True, exist_ok=True)

fig, axes = plt.subplots(1, 2, figsize=(13, 5))
plot_df = dept_summary.sort_values('weighted_occupancy_pct', ascending=True)
colors = ['#c0392b' if v >= 75 else '#2980b9' if v >= 60 else '#16a085' for v in plot_df['weighted_occupancy_pct']]
axes[0].barh(plot_df['department_name'], plot_df['weighted_occupancy_pct'], color=colors)
axes[0].axvline(85, color='#d35400', linestyle='--', linewidth=1.2, label='Target Cap (85%)')
axes[0].set_title('Weighted Bed Occupancy % by Department (2025)', fontsize=11, fontweight='bold')
axes[0].set_xlabel('Occupancy (%)')
axes[0].set_xlim(0, 95)
for i, v in enumerate(plot_df['weighted_occupancy_pct']):
    axes[0].text(v - 1.8, i, f'{v:.1f}%', va='center', ha='right', fontsize=9, color='white', fontweight='bold')
axes[0].legend(loc='lower right')

plot_alos = dept_summary.sort_values('alos_exact_days', ascending=True)
axes[1].barh(plot_alos['department_name'], plot_alos['alos_exact_days'], color='#34495e')
axes[1].set_title('Average Length of Stay (Exact Days) by Department', fontsize=11, fontweight='bold')
axes[1].set_xlabel('ALOS (Days)')
axes[1].set_xlim(0, 6.2)
for i, v in enumerate(plot_alos['alos_exact_days']):
    axes[1].text(v + 0.1, i, f'{v:.2f} d', va='center', fontsize=9)

plt.tight_layout()
chart1_path = fig_dir / 'department_occupancy_and_alos.png'
plt.savefig(chart1_path, dpi=150, bbox_inches='tight')
plt.close(fig)
print(f'Saved chart -> {chart1_path}')
"""
    cells.append(nbf.v4.new_code_cell(code_3))

    cells.append(
        nbf.v4.new_markdown_cell(
            "## 3. Monthly Seasonality & Peak-Load Days Identification"
        )
    )

    code_4 = """monthly = (
    m_occ.groupby(['month_num', 'month_short', 'year_month'], as_index=False)
    .agg(
        occupied_bed_nights=('midnight_occupied_beds', 'sum'),
        available_bed_days=('available_beds', 'sum'),
        admissions=('admissions_on_day', 'sum'),
        same_day_visits=('same_day_visits', 'sum'),
        dept_peak_events=('is_peak_load_day', 'sum'),
    )
    .sort_values('month_num')
)
monthly['occupancy_pct'] = (monthly['occupied_bed_nights'] * 100.0 / monthly['available_bed_days']).round(2)
print(monthly[['year_month', 'admissions', 'same_day_visits', 'occupancy_pct', 'dept_peak_events']].to_string(index=False))

# Chart 2: Monthly Occupancy Trend & Peak-Load Events
fig, ax1 = plt.subplots(figsize=(12, 5))
ax2 = ax1.twinx()
ax1.bar(monthly['month_short'], monthly['dept_peak_events'], color='#f39c12', alpha=0.45, label='Dept Peak-Load Day Events (>=90%)')
ax2.plot(monthly['month_short'], monthly['occupancy_pct'], color='#1f4e78', marker='o', linewidth=2.4, label='Hospital Occupancy %')
ax2.axhline(85, color='#c0392b', linestyle='--', linewidth=1.2, label='85% Target Ceiling')
ax1.set_title('2025 Monthly Bed Occupancy % vs Departmental Peak-Load Events', fontsize=12, fontweight='bold')
ax1.set_ylabel('Dept Peak-Load Day Events (Count)', color='#b9770e')
ax2.set_ylabel('Hospital Bed Occupancy (%)', color='#1f4e78')
ax2.set_ylim(50, 92)

for x, y in zip(range(len(monthly)), monthly['occupancy_pct']):
    ax2.text(
        x, y + 1.3, f'{y:.1f}%', ha='center', fontsize=8.5, fontweight='bold', color='#1f4e78',
        bbox=dict(boxstyle='round,pad=0.15', facecolor='white', alpha=0.82, edgecolor='none')
    )

lines1, labels1 = ax1.get_legend_handles_labels()
lines2, labels2 = ax2.get_legend_handles_labels()
ax1.legend(lines1 + lines2, labels1 + labels2, loc='upper left', framealpha=0.95)
plt.tight_layout()
chart2_path = fig_dir / 'monthly_occupancy_trend.png'
plt.savefig(chart2_path, dpi=150, bbox_inches='tight')
plt.close(fig)
print(f'Saved chart -> {chart2_path}')

# Top 10 Hospital-Wide Peak-Load Days
hosp_daily = (
    m_occ.groupby(['full_date', 'day_name'], as_index=False)[['midnight_occupied_beds', 'available_beds', 'admissions_on_day', 'same_day_visits']]
    .sum()
)
hosp_daily['occupancy_pct'] = (hosp_daily['midnight_occupied_beds'] * 100.0 / hosp_daily['available_beds']).round(2)
print('\\nTop 10 Hospital-Wide Peak-Load Days:')
print(hosp_daily.sort_values(['occupancy_pct', 'full_date'], ascending=[False, True]).head(10).to_string(index=False))

# Chart 3: Month x Department Occupancy Heatmap
pivot_occ = m_occ.pivot_table(
    index='department_name',
    columns='month_short',
    values='occupancy_pct_f',
    aggfunc='mean',
)[monthly['month_short'].tolist()]

fig, ax = plt.subplots(figsize=(12, 4.8))
im = ax.imshow(pivot_occ.values, cmap='YlOrRd', aspect='auto', vmin=35, vmax=92)
ax.set_xticks(range(len(pivot_occ.columns)))
ax.set_xticklabels(pivot_occ.columns)
ax.set_yticks(range(len(pivot_occ.index)))
ax.set_yticklabels(pivot_occ.index)
ax.set_title('Average Bed Occupancy % Heatmap (Department x Month, 2025)', fontsize=12, fontweight='bold')

for i in range(len(pivot_occ.index)):
    for j in range(len(pivot_occ.columns)):
        val = pivot_occ.values[i, j]
        txt_color = 'white' if val >= 74 else '#111111'
        ax.text(j, i, f'{val:.1f}%', ha='center', va='center', fontsize=8.5, color=txt_color, fontweight='bold')

fig.colorbar(im, ax=ax, label='Mean Daily Occupancy (%)')
plt.tight_layout()
chart3_path = fig_dir / 'peak_load_heatmap.png'
plt.savefig(chart3_path, dpi=150, bbox_inches='tight')
plt.close(fig)
print(f'Saved chart -> {chart3_path}')
"""
    cells.append(nbf.v4.new_code_cell(code_4))

    # Execute all code cells in shared namespace and capture stdout + chart images into notebook outputs
    ns: dict[str, object] = {}
    chart_mapping = {
        2: FIG_DIR / "department_occupancy_and_alos.png",
        3: [FIG_DIR / "monthly_occupancy_trend.png", FIG_DIR / "peak_load_heatmap.png"],
    }

    code_idx = 0
    for cell in cells:
        if cell.cell_type != "code":
            continue
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            exec(cell.source, ns)
        cell.execution_count = code_idx + 1
        outputs = []
        text_out = buf.getvalue()
        if text_out:
            outputs.append(nbf.v4.new_output("stream", name="stdout", text=text_out))
        if code_idx in chart_mapping:
            paths = chart_mapping[code_idx]
            if not isinstance(paths, list):
                paths = [paths]
            for p in paths:
                b64 = base64.b64encode(p.read_bytes()).decode("ascii")
                outputs.append(
                    nbf.v4.new_output(
                        "display_data",
                        data={"image/png": b64, "text/plain": f"<Figure: {p.name}>"},
                    )
                )
        cell.outputs = outputs
        code_idx += 1

    nb["cells"] = cells
    nb["metadata"] = {
        "kernelspec": {"display_name": "Python 3 (.venv)", "language": "python", "name": "python3"},
        "language_info": {"name": "python", "version": "3.14"},
    }
    with NB_PATH.open("w", encoding="utf-8") as f:
        nbf.write(nb, f)

    print(f"Built and executed notebook -> {NB_PATH}")


if __name__ == "__main__":
    build_and_run_notebook()
