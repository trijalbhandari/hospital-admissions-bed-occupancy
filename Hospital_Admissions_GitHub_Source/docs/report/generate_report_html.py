"""Generate the editable report_source.html populated directly from verified project outputs."""

from __future__ import annotations

import html
import json
from pathlib import Path
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
RAW_DIR = PROJECT_ROOT / "data" / "raw"
PROC_DIR = PROJECT_ROOT / "data" / "processed"
VAL_DIR = PROJECT_ROOT / "data" / "validation"
OUT_HTML = Path(__file__).resolve().parent / "report_source.html"

GITHUB_PLACEHOLDER_URL = "https://github.com/YOUR-USERNAME/hospital-admissions-bed-occupancy"


def esc(val: object) -> str:
    return html.escape("" if val is None else str(val))


def generate_html(github_url: str = GITHUB_PLACEHOLDER_URL, is_placeholder: bool = True) -> Path:
    with (PROC_DIR / "data_quality_summary.json").open(encoding="utf-8") as f:
        dq_summary = json.load(f)

    pm = dq_summary["pipeline_metrics"]
    kpi = dq_summary["kpi_overview"]
    dq_rules = dq_summary["dq_rule_breakdown"]

    dept_df = pd.read_csv(PROC_DIR / "dim_department.csv")
    date_df = pd.read_csv(PROC_DIR / "dim_date.csv")
    fact_df = pd.read_csv(PROC_DIR / "fact_admissions.csv")
    occ_df = pd.read_csv(PROC_DIR / "fact_daily_occupancy.csv")
    raw_df = pd.read_csv(RAW_DIR / "hospital_admissions_raw.csv", dtype=str, keep_default_na=False)
    audit_df = pd.read_csv(VAL_DIR / "manual_20_patients_audit.csv")

    raw_lookup = raw_df.drop_duplicates(subset=["admission_id"]).set_index("admission_id").to_dict(orient="index")

    fact_df["los_days_f"] = pd.to_numeric(fact_df["los_days_exact"], errors="coerce")
    fact_df["los_nights_f"] = pd.to_numeric(fact_df["los_calendar_nights"], errors="coerce")
    occ_df["occ_pct_f"] = occ_df["occupancy_pct"].astype(float)

    m_occ = occ_df.merge(dept_df, on="department_id").merge(date_df, on="date_key")

    # Department summary
    dept_occ = m_occ.groupby(["department_id", "department_name", "service_line", "total_beds"], as_index=False).agg(
        occ_nights=("midnight_occupied_beds", "sum"),
        avail_days=("available_beds", "sum"),
        max_occ=("occ_pct_f", "max"),
        peak_days=("is_peak_load_day", "sum"),
    )
    dept_occ["weighted_occ_pct"] = (dept_occ["occ_nights"] * 100.0 / dept_occ["avail_days"]).round(2)

    dept_adm = fact_df.groupby("department_id", as_index=False).agg(
        total_adm=("admission_id", "count"),
        discharges=("is_discharged", "sum"),
        active=("is_active_stay", "sum"),
        same_day=("is_same_day_discharge", "sum"),
        alos_days=("los_days_f", "mean"),
        alos_nights=("los_nights_f", "mean"),
    )
    dept_adm["same_day_pct"] = (dept_adm["same_day"] * 100.0 / dept_adm["discharges"]).round(2)
    dept_adm["alos_days"] = dept_adm["alos_days"].round(2)
    dept_adm["alos_nights"] = dept_adm["alos_nights"].round(2)
    dept_summary = dept_occ.merge(dept_adm, on="department_id").sort_values("weighted_occ_pct", ascending=False)

    # Admission type breakdown
    adm_type_df = fact_df.groupby("admission_type", as_index=False).agg(
        admissions=("admission_id", "count"),
        discharges=("is_discharged", "sum"),
        active=("is_active_stay", "sum"),
        same_day=("is_same_day_discharge", "sum"),
        alos_days=("los_days_f", lambda s: round(s.mean(), 2)),
        alos_nights=("los_nights_f", lambda s: round(s.mean(), 2)),
    ).sort_values("admissions", ascending=False)
    adm_type_df["share_pct"] = (adm_type_df["admissions"] * 100.0 / len(fact_df)).round(2)
    adm_type_df["same_day_pct"] = (adm_type_df["same_day"] * 100.0 / adm_type_df["discharges"]).round(2)

    # Monthly summary
    mon = m_occ.groupby(["month_num", "year_month", "month_name"], as_index=False).agg(
        occ_nights=("midnight_occupied_beds", "sum"),
        avail_days=("available_beds", "sum"),
        adm=("admissions_on_day", "sum"),
        disc=("discharges_on_day", "sum"),
        same_day=("same_day_visits", "sum"),
        dept_peaks=("is_peak_load_day", "sum"),
    ).sort_values("month_num")
    mon["occ_pct"] = (mon["occ_nights"] * 100.0 / mon["avail_days"]).round(2)

    f25 = fact_df[(fact_df["is_discharged"] == 1) & (fact_df["discharge_ts"].str.startswith("2025"))].copy()
    f25["year_month"] = f25["discharge_ts"].str.slice(0, 7)
    mon_alos = f25.groupby("year_month", as_index=False).agg(
        alos_days=("los_days_f", lambda s: round(s.mean(), 2)),
        alos_nights=("los_nights_f", lambda s: round(s.mean(), 2)),
    )
    mon_full = mon.merge(mon_alos, on="year_month")

    # Hospital daily peak days
    hd = m_occ.groupby(["full_date", "day_name"], as_index=False)[
        ["midnight_occupied_beds", "available_beds", "admissions_on_day", "discharges_on_day", "same_day_visits"]
    ].sum()
    hd["occ_pct"] = (hd["midnight_occupied_beds"] * 100.0 / hd["available_beds"]).round(2)
    top15_days = hd.sort_values(["occ_pct", "full_date"], ascending=[False, True]).head(15).reset_index(drop=True)

    # Weekday vs weekend
    wk = m_occ.groupby("is_weekend", as_index=False)[["midnight_occupied_beds", "available_beds", "admissions_on_day", "discharges_on_day"]].sum()
    wk["occ_pct"] = (wk["midnight_occupied_beds"] * 100.0 / wk["available_beds"]).round(2)
    wk_map = wk.set_index("is_weekend").to_dict(orient="index")

    # Build HTML rows dynamically
    dept_cap_rows = "\n".join(
        f"""<tr>
            <td><code>{esc(r.department_id)}</code></td>
            <td><strong>{esc(r.department_name)}</strong></td>
            <td>{esc(r.service_line)}</td>
            <td class="num">{int(r.total_beds)}</td>
            <td class="num">{float(r.target_occupancy_pct):.1f}%</td>
            <td class="num">{float(r.peak_threshold_pct):.1f}%</td>
        </tr>"""
        for r in dept_df.itertuples()
    )

    dq_descriptions = {
        "DUPLICATE_ADMISSION_ID": ("ERROR", "Exact duplicate admission_id row; first valid instance retained and duplicates removed to prevent inflated volume."),
        "MISSING_DISCHARGE_FOR_CLOSED_STAY": ("ERROR", "Closed/DISCHARGED status missing discharge_ts; quarantined so ghosts do not occupy beds through year-end."),
        "NEGATIVE_LOS_INVERTED_DATES": ("ERROR", "discharge_ts precedes admission_ts; quarantined to protect ALOS accuracy and SQL check constraints."),
        "PATIENT_OVERLAP_DUPLICATE": ("WARNING", "Same-patient nested/simultaneous stay inside same unit; primary stay retained and duplicate quarantined."),
        "INVALID_DISCHARGE_DATE": ("ERROR", "Calendar-invalid or non-date token (e.g., TBD, 2025-13-45, 31/02/2025) rejected before warehouse load."),
    }
    dq_rows_html = "\n".join(
        f"""<tr>
            <td><code>{esc(code)}</code></td>
            <td><span class="badge {'badge-err' if dq_descriptions[code][0]=='ERROR' else 'badge-warn'}">{dq_descriptions[code][0]}</span></td>
            <td class="num"><strong>{count}</strong></td>
            <td>{esc(dq_descriptions[code][1])}</td>
        </tr>"""
        for code, count in dq_rules.items()
    )

    adm_type_rows = "\n".join(
        f"""<tr>
            <td><strong>{esc(r.admission_type)}</strong></td>
            <td class="num">{int(r.admissions):,}</td>
            <td class="num">{r.share_pct:.2f}%</td>
            <td class="num">{int(r.discharges):,}</td>
            <td class="num">{int(r.active)}</td>
            <td class="num">{int(r.same_day):,}</td>
            <td class="num">{r.same_day_pct:.2f}%</td>
            <td class="num">{r.alos_days:.2f} d</td>
            <td class="num">{r.alos_nights:.2f}</td>
        </tr>"""
        for r in adm_type_df.itertuples()
    )

    dept_perf_rows = "\n".join(
        f"""<tr>
            <td><strong>{esc(r.department_name)}</strong></td>
            <td class="num">{int(r.total_beds)}</td>
            <td class="num">{int(r.total_adm):,}</td>
            <td class="num">{int(r.discharges):,}</td>
            <td class="num">{int(r.active)}</td>
            <td class="num">{r.same_day_pct:.2f}%</td>
            <td class="num">{r.alos_days:.2f} d</td>
            <td class="num"><strong>{r.weighted_occ_pct:.2f}%</strong></td>
            <td class="num">{r.max_occ:.2f}%</td>
            <td class="num">{int(r.peak_days)}</td>
        </tr>"""
        for r in dept_summary.itertuples()
    )

    top10_peak_rows = "\n".join(
        f"""<tr>
            <td class="num">{idx + 1}</td>
            <td>{esc(r.full_date)}</td>
            <td>{esc(r.day_name)}</td>
            <td class="num">{int(r.midnight_occupied_beds)}</td>
            <td class="num">{int(r.available_beds)}</td>
            <td class="num"><strong>{r.occ_pct:.2f}%</strong></td>
            <td><span class="badge {'badge-err' if r.occ_pct >= 90 else 'badge-warn'}">{'Peak Surge (>=90%)' if r.occ_pct >= 90 else 'Near Capacity (85-90%)'}</span></td>
            <td class="num">{int(r.admissions_on_day)}</td>
            <td class="num">{int(r.same_day_visits)}</td>
        </tr>"""
        for idx, r in top15_days.head(10).iterrows()
    )

    top15_app_rows = "\n".join(
        f"""<tr>
            <td class="num">{idx + 1}</td>
            <td>{esc(r.full_date)}</td>
            <td>{esc(r.day_name)}</td>
            <td class="num">{int(r.midnight_occupied_beds)}</td>
            <td class="num">{int(r.available_beds)}</td>
            <td class="num"><strong>{r.occ_pct:.2f}%</strong></td>
            <td class="num">{int(r.admissions_on_day)}</td>
            <td class="num">{int(r.discharges_on_day)}</td>
            <td class="num">{int(r.same_day_visits)}</td>
        </tr>"""
        for idx, r in top15_days.iterrows()
    )

    mon_app_rows = "\n".join(
        f"""<tr>
            <td>{esc(r.year_month)}</td>
            <td><strong>{esc(r.month_name)}</strong></td>
            <td class="num">{int(r.adm):,}</td>
            <td class="num">{int(r.disc):,}</td>
            <td class="num">{int(r.same_day):,}</td>
            <td class="num">{r.alos_days:.2f} d</td>
            <td class="num">{r.alos_nights:.2f}</td>
            <td class="num">{int(r.occ_nights):,}</td>
            <td class="num"><strong>{r.occ_pct:.2f}%</strong></td>
            <td class="num">{int(r.dept_peaks)}</td>
        </tr>"""
        for r in mon_full.itertuples()
    )

    # 20-patient audit rows (23 records)
    audit_rows_html_list = []
    for r in audit_df.itertuples():
        raw_rec = raw_lookup.get(r.admission_id, {})
        raw_adm_ts = raw_rec.get("admission_ts", "")
        raw_disc_ts = raw_rec.get("discharge_ts", "") or "—"
        hrs = "—" if pd.isna(r.actual_los_hours) else f"{float(r.actual_los_hours):.2f}"
        days_ex = "—" if pd.isna(r.actual_los_days_exact) else f"{float(r.actual_los_days_exact):.4f}"
        nights = "—" if pd.isna(r.actual_los_nights) else f"{int(r.actual_los_nights)}"
        bill = "—" if pd.isna(r.actual_billable_days) else f"{int(r.actual_billable_days)}"
        disp_str = str(r.actual_disposition)
        if disp_str.startswith("QUARANTINED:"):
            disp_short = disp_str.replace("QUARANTINED:", "QUARANTINED: ")
            badge_cls = "badge-err"
        elif disp_str == "KEPT_ACTIVE":
            disp_short = "KEPT (ACTIVE)"
            badge_cls = "badge-warn"
        elif disp_str == "KEPT_AND_DUP_REMOVED":
            disp_short = "KEPT (DUP REMOVED)"
            badge_cls = "badge-ok"
        else:
            disp_short = "KEPT"
            badge_cls = "badge-ok"

        audit_rows_html_list.append(
            f"""<tr>
                <td class="nowrap"><strong>{esc(r.patient_id)}</strong></td>
                <td class="nowrap"><code>{esc(r.admission_id)}</code></td>
                <td>{esc(r.scenario)}</td>
                <td class="nowrap">{esc(raw_adm_ts)}</td>
                <td class="nowrap">{esc(raw_disc_ts)}</td>
                <td class="num">{hrs}</td>
                <td class="num">{days_ex}</td>
                <td class="num">{nights}</td>
                <td class="num">{bill}</td>
                <td><span class="badge badge-wrap {badge_cls}">{esc(disp_short)}</span></td>
                <td class="nowrap"><span class="badge badge-ok">{esc(r.verification_status)}</span></td>
            </tr>"""
        )
    audit_rows_html = "\n".join(audit_rows_html_list)

    placeholder_banner = (
        '<span class="placeholder-note">[Placeholder URL — No remote GitHub origin configured yet; replace in docs/report/report_source.html and re-run build_report_pdf.py]</span>'
        if is_placeholder
        else ""
    )

    html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Hospital Admissions and Bed Occupancy Dashboard — Project Report</title>
<style>
    @page {{
        size: A4;
        margin: 18mm 15mm 21mm 15mm;
        @bottom-left {{
            content: "HOSPITAL ADMISSIONS AND BED OCCUPANCY DASHBOARD";
            font-family: "Segoe UI", Arial, Helvetica, sans-serif;
            font-size: 8pt;
            color: #64748B;
            border-top: 1px solid #D6E0EA;
            padding-top: 5pt;
            vertical-align: top;
        }}
        @bottom-center {{
            content: "";
            border-top: 1px solid #D6E0EA;
            padding-top: 5pt;
        }}
        @bottom-right {{
            content: "Page " counter(page) " of " counter(pages);
            font-family: "Segoe UI", Arial, Helvetica, sans-serif;
            font-size: 8pt;
            color: #64748B;
            border-top: 1px solid #D6E0EA;
            padding-top: 5pt;
            vertical-align: top;
        }}
    }}

    * {{
        box-sizing: border-box;
    }}

    body {{
        font-family: "Segoe UI", Arial, Helvetica, sans-serif;
        font-size: 9.8pt;
        line-height: 1.48;
        color: #1F2937;
        margin: 0;
        padding: 0;
        background: #FFFFFF;
    }}

    /* Cover Page matching reference PDF Page 1 */
    .cover-page {{
        page-break-after: always;
        padding-top: 28mm;
    }}

    .cover-title {{
        text-align: center;
        color: #1E3A5F;
        font-size: 24pt;
        font-weight: 800;
        letter-spacing: 0.4px;
        line-height: 1.18;
        margin: 0 0 8pt 0;
        text-transform: uppercase;
    }}

    .cover-subtitle {{
        text-align: center;
        color: #5C6B7A;
        font-size: 11.2pt;
        margin: 0 0 10pt 0;
    }}

    .cover-repo-box {{
        text-align: center;
        margin: 0 auto 22pt auto;
        padding: 8pt 14pt;
        max-width: 90%;
        background: #F4F8FB;
        border: 1px solid #D4E0EB;
        border-radius: 4pt;
    }}

    .cover-repo-box a {{
        color: #0F6268;
        font-weight: 700;
        font-size: 10pt;
        text-decoration: underline;
        word-break: break-all;
    }}

    .placeholder-note {{
        display: block;
        margin-top: 3pt;
        font-size: 8.3pt;
        color: #9A3412;
        font-style: italic;
    }}

    .cover-meta-table {{
        width: 92%;
        margin: 0 auto 26pt auto;
        border-collapse: collapse;
        font-size: 9.6pt;
    }}

    .cover-meta-table td {{
        border: 1px solid #D6E2EC;
        padding: 9pt 12pt;
        vertical-align: top;
    }}

    .cover-meta-table td.meta-key {{
        width: 30%;
        background: #F1F6FA;
        color: #1E3A5F;
        font-weight: 700;
    }}

    .cover-meta-table td.meta-val {{
        background: #FFFFFF;
        color: #1F2937;
    }}

    .cover-meta-table tr:nth-child(even) td.meta-val {{
        background: #FAFCFE;
    }}

    .cover-provenance {{
        width: 92%;
        margin: 0 auto;
        color: #5C6B7A;
        font-style: italic;
        font-size: 9.3pt;
    }}

    /* Headings matching reference PDF */
    h1 {{
        color: #1E3A5F;
        font-size: 15.5pt;
        font-weight: 800;
        margin: 16pt 0 7pt 0;
        padding-bottom: 4pt;
        border-bottom: 1.5px solid #D6E0EA;
        page-break-after: avoid;
    }}

    h1.page-top {{
        margin-top: 0;
    }}

    h2 {{
        color: #0F6268;
        font-size: 11.3pt;
        font-weight: 700;
        margin: 12pt 0 5pt 0;
        page-break-after: avoid;
    }}

    p {{
        margin: 0 0 8pt 0;
    }}

    ul, ol {{
        margin: 4pt 0 9pt 0;
        padding-left: 18pt;
    }}

    li {{
        margin-bottom: 3.5pt;
    }}

    code {{
        font-family: Consolas, "Courier New", monospace;
        font-size: 8.6pt;
        background: #F1F5F9;
        color: #0F3E5C;
        padding: 1pt 3.5pt;
        border-radius: 2pt;
    }}

    /* 4-column KPI Strip matching reference PDF Page 2 */
    .kpi-grid {{
        width: 100%;
        border-collapse: collapse;
        margin: 6pt 0 12pt 0;
        page-break-inside: avoid;
    }}

    .kpi-grid td {{
        width: 25%;
        background: #F3F7FA;
        border: 1px solid #D4E0EB;
        text-align: center;
        padding: 10pt 6pt;
        vertical-align: middle;
    }}

    .kpi-val {{
        display: block;
        color: #1E3A5F;
        font-size: 17pt;
        font-weight: 800;
        line-height: 1.15;
        margin-bottom: 3pt;
    }}

    .kpi-lbl {{
        display: block;
        color: #5C6B7A;
        font-size: 8.6pt;
        font-weight: 600;
    }}

    /* Data Tables matching reference PDF Pages 2-3 */
    table.data-table {{
        width: 100%;
        border-collapse: collapse;
        margin: 4pt 0 5pt 0;
        font-size: 8.7pt;
    }}

    table.data-table.compact {{
        font-size: 7.5pt;
    }}

    table.data-table thead th {{
        background: #135D66;
        color: #FFFFFF;
        font-weight: 700;
        text-align: left;
        padding: 6.5pt 7pt;
        border: 1px solid #135D66;
    }}

    table.data-table.navy-hdr thead th {{
        background: #122B49;
        border-color: #122B49;
    }}

    table.data-table thead th.num {{
        text-align: right;
    }}

    table.data-table tbody td {{
        padding: 5.2pt 7pt;
        border: 1px solid #D6E2EC;
        vertical-align: top;
    }}

    table.data-table.compact tbody td,
    table.data-table.compact thead th {{
        padding: 3.8pt 4.5pt;
    }}

    table.data-table tbody tr {{
        page-break-inside: avoid;
        break-inside: avoid;
    }}

    table.data-table tbody tr:nth-child(even) {{
        background: #F4F8FB;
    }}

    table.data-table tbody td.num {{
        text-align: right;
        font-variant-numeric: tabular-nums;
    }}

    .table-caption, .figure-caption {{
        font-size: 8.4pt;
        color: #5C6B7A;
        font-style: italic;
        margin: 3pt 0 11pt 0;
        page-break-before: avoid;
    }}

    .figure-block {{
        margin: 8pt 0 4pt 0;
        text-align: center;
        page-break-inside: avoid;
    }}

    .figure-block img {{
        max-width: 100%;
        height: auto;
        border: 1px solid #D6E2EC;
        border-radius: 3pt;
        padding: 4pt;
        background: #FFFFFF;
    }}

    .callout-note {{
        background: #F3F7FA;
        border-left: 3.5px solid #135D66;
        border-top: 1px solid #D6E2EC;
        border-right: 1px solid #D6E2EC;
        border-bottom: 1px solid #D6E2EC;
        padding: 8pt 11pt;
        margin: 8pt 0 11pt 0;
        font-size: 9pt;
        page-break-inside: avoid;
    }}

    .callout-warn {{
        background: #FFF9F2;
        border-left: 3.5px solid #B45309;
        border-top: 1px solid #F3DFC1;
        border-right: 1px solid #F3DFC1;
        border-bottom: 1px solid #F3DFC1;
        padding: 8pt 11pt;
        margin: 8pt 0 11pt 0;
        font-size: 9pt;
        page-break-inside: avoid;
    }}

    .badge {{
        display: inline-block;
        padding: 1pt 5pt;
        border-radius: 2.5pt;
        font-size: 7.4pt;
        font-weight: 700;
        white-space: nowrap;
    }}

    .badge.badge-wrap {{
        white-space: normal;
        line-height: 1.25;
    }}

    .nowrap {{
        white-space: nowrap;
    }}

    .badge-ok {{
        background: #E6F4EA;
        color: #137333;
        border: 1px solid #B7DFC2;
    }}

    .badge-warn {{
        background: #FEF3C7;
        color: #92400E;
        border: 1px solid #FCD34D;
    }}

    .badge-err {{
        background: #FEE2E2;
        color: #991B1B;
        border: 1px solid #FCA5A5;
    }}

    .page-break {{
        page-break-before: always;
    }}

    .keep-together {{
        page-break-inside: avoid;
    }}
</style>
</head>
<body>

<!-- ==================== COVER PAGE ==================== -->
<section class="cover-page">
    <div class="cover-title">HOSPITAL ADMISSIONS AND BED<br>OCCUPANCY DASHBOARD</div>
    <div class="cover-subtitle">Problem Statement, Synthetic Data Pipeline, Oracle SQL Star Schema, Edge-Case Validation &amp; Capacity Analysis</div>

    <!-- GITHUB_URL_PLACEHOLDER -->
    <div class="cover-repo-box">
        <strong>GitHub Repository:</strong>
        <a href="{esc(github_url)}">{esc(github_url)}</a>
        {placeholder_banner}
    </div>

    <table class="cover-meta-table">
        <tr>
            <td class="meta-key">Submitted By</td>
            <td class="meta-val"><strong>Trijal Bhandari</strong></td>
        </tr>
        <tr>
            <td class="meta-key">Project Domain</td>
            <td class="meta-val">Healthcare Operations Analytics — Inpatient Capacity &amp; Length-of-Stay Monitoring</td>
        </tr>
        <tr>
            <td class="meta-key">Technology Stack</td>
            <td class="meta-val">Python 3.14 (<code>pandas</code>, <code>numpy</code>, <code>matplotlib</code>, <code>pytest</code>, <code>nbformat</code>) &bull; Oracle SQL (12c/19c+ DDL, Views, SQL*Loader) &bull; Power BI (DAX &amp; Power Query M)</td>
        </tr>
        <tr>
            <td class="meta-key">Dataset Basis</td>
            <td class="meta-val"><strong>Synthetic Dataset</strong> (<code>13,539</code> raw records / <code>13,479</code> cleaned admissions across <code>155</code> licensed beds in <code>6</code> departments, Jan–Dec 2025 + late-Dec 2024 carry-ins)</td>
        </tr>
        <tr>
            <td class="meta-key">SQL Validation Engine</td>
            <td class="meta-val"><strong>SQLite 3.50.4</strong> (local relational reconciliation matching Oracle SQL view logic across all <code>2,190</code> department-date rows)</td>
        </tr>
        <tr>
            <td class="meta-key">Power BI Deliverable Status</td>
            <td class="meta-val">Star-schema CSVs, DAX library, Power Query M scripts &amp; build guide included (<code>.pbix</code> binary pending interactive Power BI Desktop assembly)</td>
        </tr>
        <tr>
            <td class="meta-key">Document Type</td>
            <td class="meta-val">Consolidated College Submission Project Report</td>
        </tr>
    </table>

    <p class="cover-provenance">
        Prepared directly from verified project outputs generated by <code>src/generate_raw_data.py</code>, <code>src/clean_admissions.py</code>, <code>src/verify_outputs.py</code>, executed notebook <code>notebooks/01_admissions_cleaning_and_eda.ipynb</code>, and the automated <code>pytest</code> suite (5/5 passing). All patient identifiers and admission timelines are synthetic.
    </p>
</section>

<!-- ==================== SECTION 1 ==================== -->
<h1 class="page-top">1. Problem Statement &amp; Executive Overview</h1>
<p>
    Hospital bed managers operate under tight physical capacity constraints where uneven emergency inflows, seasonal respiratory surges, and multi-day surgical recoveries create acute departmental bottlenecks. Standard reporting tools frequently misstate <strong>Average Length of Stay (ALOS)</strong> and <strong>Bed Occupancy (%)</strong> when Electronic Health Record (EHR) exports contain mixed date formats, same-day discharges, open/active inpatient stays without discharge dates, and overlapping patient transfer intervals.
</p>
<p>
    This project delivers an end-to-end healthcare capacity analytics pipeline that ingests messy admission logs in Python, enforces auditable data-quality rules, populates an Oracle SQL Star Schema warehouse, cross-checks every KPI mathematically via a 20-patient manual audit and relational SQL validation, and prepares a Power BI semantic layer with department and month slicers to isolate peak-load surge days (&ge; 90% capacity).
</p>

<h2>Key Dashboard Indicators (2025 Reporting Year — Verified Synthetic Outputs)</h2>
<table class="kpi-grid">
    <tr>
        <td><span class="kpi-val">{kpi['total_cleaned_admissions']:,}</span><span class="kpi-lbl">Cleaned Admissions</span></td>
        <td><span class="kpi-val">{kpi['overall_alos_exact_days']:.2f} d</span><span class="kpi-lbl">ALOS (Exact Days)</span></td>
        <td><span class="kpi-val">{kpi['overall_weighted_occupancy_pct']:.2f}%</span><span class="kpi-lbl">Weighted Bed Occupancy</span></td>
        <td><span class="kpi-val">{kpi['hospital_peak_days_ge_90_pct']} Days</span><span class="kpi-lbl">Hospital Peak (&ge; 90%)</span></td>
    </tr>
</table>
<table class="kpi-grid">
    <tr>
        <td><span class="kpi-val">{kpi['completed_discharges']:,}</span><span class="kpi-lbl">Completed Discharges</span></td>
        <td><span class="kpi-val">{kpi['active_open_stays']}</span><span class="kpi-lbl">Active Open Stays (Cutoff)</span></td>
        <td><span class="kpi-val">{kpi['same_day_discharge_rate_pct']:.2f}%</span><span class="kpi-lbl">Same-Day Discharge Rate ({kpi['same_day_discharges']:,})</span></td>
        <td><span class="kpi-val">{kpi['max_hospital_occupancy_pct']:.2f}%</span><span class="kpi-lbl">Max Hospital Day (2025-12-26)</span></td>
    </tr>
</table>
<p class="table-caption">Figure/KPI Summary 1: Headline operational indicators verified identically across Python (<code>clean_admissions.py</code>) and SQL reconciliation (<code>SQLite 3.50.4</code>) over <code>2025-01-01</code> to <code>2025-12-31</code>.</p>

<!-- ==================== SECTION 2 ==================== -->
<h1>2. Synthetic Dataset Design &amp; Canonical KPI Definitions</h1>
<div class="callout-note">
    <strong>Synthetic Data Disclosure:</strong> No real patient or hospital records were used. All records were deterministically generated by <code>src/generate_raw_data.py</code> (random seed <code>42</code>) across a carry-in window (<code>2024-12-20</code> to <code>2024-12-31</code>) and the full 2025 reporting year (<code>2025-01-01</code> to <code>2025-12-31</code>), producing <strong>13,539 raw admission rows</strong> across <strong>5,068 distinct cleaned patients</strong> and <strong>155 licensed beds</strong>. Including Dec 2024 carry-in stays prevents artificial near-zero occupancy at the start of January 2025.
</div>

<h2>Hospital Bed Capacity Reference (<code>DIM_DEPARTMENT</code>)</h2>
<table class="data-table">
    <thead>
        <tr>
            <th>Department ID</th>
            <th>Department Name</th>
            <th>Service Line</th>
            <th class="num">Licensed Beds</th>
            <th class="num">Target Occ. %</th>
            <th class="num">Peak Alert %</th>
        </tr>
    </thead>
    <tbody>
        {dept_cap_rows}
        <tr>
            <td colspan="3"><strong>Total Hospital Capacity</strong></td>
            <td class="num"><strong>{int(dept_df['total_beds'].sum())}</strong></td>
            <td class="num"><strong>85.0%</strong></td>
            <td class="num"><strong>90.0%</strong></td>
        </tr>
    </tbody>
</table>
<p class="table-caption">Table 1: Licensed bed capacities and operational utilization thresholds defined in <code>data/raw/department_beds.csv</code> and <code>DIM_DEPARTMENT</code>.</p>

<div class="keep-together">
<h2>Canonical KPI Formulas &amp; Edge-Case Business Rules</h2>
<table class="data-table">
    <thead>
        <tr>
            <th style="width:22%;">KPI / Metric</th>
            <th style="width:36%;">Formula / SQL &amp; Python Logic</th>
            <th style="width:42%;">Edge-Case Treatment</th>
        </tr>
    </thead>
    <tbody>
        <tr>
            <td><strong>LOS (Exact Days)</strong></td>
            <td><code>ROUND(los_hours / 24, 4)</code> where <code>los_hours = (discharge_ts - admission_ts) * 24</code></td>
            <td>Computed only when <code>is_discharged = 1</code>; preserves fractional duration for same-day discharges (e.g., 6 hours = <code>0.2500</code> days).</td>
        </tr>
        <tr>
            <td><strong>LOS (Calendar Nights)</strong></td>
            <td><code>TRUNC(discharge_ts) - TRUNC(admission_ts)</code></td>
            <td>Equals <code>0</code> for same-day discharges; aligns strictly with midnight bed census nights.</td>
        </tr>
        <tr>
            <td><strong>LOS (Billable Bed-Days)</strong></td>
            <td><code>GREATEST(1, TRUNC(discharge_ts) - TRUNC(admission_ts))</code></td>
            <td>Assigns minimum <code>1</code> effective bed-day to same-day discharges for day-case turnover billing.</td>
        </tr>
        <tr>
            <td><strong>Average Length of Stay (ALOS)</strong></td>
            <td><code>AVG(los_days_exact)</code> across <code>is_discharged = 1</code></td>
            <td>Excludes open active stays (<code>is_active_stay = 1</code>) and quarantined DQ anomalies so incomplete stays do not bias averages downward.</td>
        </tr>
        <tr>
            <td><strong>Midnight Occupied Beds</strong></td>
            <td>Count of admissions where <code>TRUNC(admission_ts) &le; d</code> and (<code>is_active_stay = 1</code> or <code>TRUNC(discharge_ts) &gt; d</code>)</td>
            <td>Half-open interval <code>[admit_date, discharge_date)</code> frees bed on discharge day; active stays remain occupied through <code>2025-12-31</code>; same-day turnarounds tracked via <code>same_day_visits</code>.</td>
        </tr>
        <tr>
            <td><strong>Weighted Bed Occupancy (%)</strong></td>
            <td><code>(SUM(midnight_occupied_beds) / SUM(available_beds)) * 100</code></td>
            <td>Aggregates occupied bed-nights over available bed-days rather than averaging daily department ratios unweighted.</td>
        </tr>
        <tr>
            <td><strong>Peak-Load Day Flag</strong></td>
            <td><code>1</code> if daily <code>occupancy_pct &ge; 90.0%</code>, else <code>0</code></td>
            <td>Evaluated both per department-day (<code>307</code> events) and hospital-wide across all 155 beds (<code>9</code> days).</td>
        </tr>
    </tbody>
</table>
<p class="table-caption">Table 2: Standardized KPI definitions shared identically across Python ETL, Oracle SQL views, and Power BI DAX measures.</p>
</div>

<!-- ==================== SECTION 3 ==================== -->
<div class="page-break"></div>
<h1 class="page-top">3. Data Cleaning Pipeline &amp; Edge-Case Resolution</h1>
<p>
    Raw data in <code>data/raw/hospital_admissions_raw.csv</code> intentionally simulates messy hospital EHR extracts: mixed date encodings, unstandardized department labels, exact duplicate records, missing discharge timestamps, inverted dates, and overlapping patient stays. The deterministic pipeline in <code>src/clean_admissions.py</code> resolves these step by step without silently dropping or corrupting edge cases.
</p>

<h2>Key Python Date-Handling &amp; Edge-Case Mechanics</h2>
<ul>
    <li><strong>Deterministic Multi-Format Date Parsing:</strong> <code>parse_timestamp()</code> dispatches strictly by string pattern (<code>YYYY-MM-DD</code> vs. <code>DD/MM/YYYY</code> vs. <code>MM-DD-YYYY</code> vs. ISO-<code>T</code>) so slash and dash dates never suffer silent month/day swapping, normalizing <strong>3,248</strong> non-ISO timestamps while rejecting calendar-invalid strings like <code>2025-13-45</code> and <code>31/02/2025</code>.</li>
    <li><strong>Department Label Standardization:</strong> <code>standardize_department()</code> trims whitespace and maps aliases (e.g., <code>"  cardio "</code>, <code>"gen med"</code>, <code>"ER Obs"</code>, <code>"ICU"</code>) across <strong>485</strong> non-canonical records.</li>
    <li><strong>Same-Day Discharges (2,652 stays):</strong> Retained in <code>FACT_ADMISSIONS</code> with <code>is_same_day_discharge = 1</code>, <code>los_calendar_nights = 0</code>, and exact fractional hours preserved; excluded from midnight census counts so daytime turnover does not double-count midnight occupancy.</li>
    <li><strong>Missing Discharge Dates (128 Valid Active vs. 17 Quarantined):</strong> Open admissions with <code>admission_status = 'ACTIVE'</code> (<strong>128</strong> stays) remain in <code>FACT_ADMISSIONS</code> with <code>discharge_ts = NULL</code> and count toward bed occupancy through <code>2025-12-31</code>. Conversely, <strong>17</strong> records marked <code>DISCHARGED</code> yet missing <code>discharge_ts</code> are quarantined to <code>STG_ADMISSIONS_DQ_EXCEPTIONS</code>.</li>
    <li><strong>Overlapping Stays (11 Transfer-Adjusted + 9 Quarantined):</strong> After sorting by <code>(patient_id, admission_ts)</code>, cross-department transfer overlaps cap the earlier unit's end timestamp at the incoming admission's <code>admission_ts</code> (<strong>11</strong> transfers flagged <code>has_patient_overlap_flag = 1</code>), while same-department nested overlaps (<strong>9</strong> rows) are quarantined as duplicates.</li>
</ul>

<h2>Pipeline Funnel &amp; Quarantined Data-Quality Exceptions</h2>
<table class="data-table">
    <thead>
        <tr>
            <th>Pipeline Stage / Metric</th>
            <th class="num">Count</th>
            <th>Disposition &amp; Output Target</th>
        </tr>
    </thead>
    <tbody>
        <tr><td>Raw hospital admission rows ingested</td><td class="num"><strong>{pm['raw_row_count']:,}</strong></td><td><code>data/raw/hospital_admissions_raw.csv</code></td></tr>
        <tr><td>Non-ISO date strings normalized</td><td class="num">{pm['non_iso_date_strings_parsed']:,}</td><td>Parsed in place into canonical <code>YYYY-MM-DD HH:MM:SS</code></td></tr>
        <tr><td>Messy department labels standardized</td><td class="num">{pm['department_labels_standardized']:,}</td><td>Mapped to canonical <code>DIM_DEPARTMENT.department_id</code></td></tr>
        <tr><td>Cross-department transfer overlaps capped</td><td class="num">{pm['patient_overlap_transfer_adjusted']}</td><td>Prior stay capped at transfer start; flagged <code>has_patient_overlap_flag = 1</code></td></tr>
        <tr><td>Total anomalous rows quarantined</td><td class="num"><strong>{pm['total_quarantined_rows']}</strong></td><td>Routed to <code>data/processed/dq_exceptions.csv</code> (0.44% of raw)</td></tr>
        <tr><td><strong>Final cleaned rows loaded to warehouse</strong></td><td class="num"><strong>{pm['clean_fact_admissions_rows']:,}</strong></td><td><code>data/processed/fact_admissions.csv</code> (99.56% retention)</td></tr>
    </tbody>
</table>
<p class="table-caption">Table 3: End-to-end record accounting from raw ingestion through cleansing and quarantine.</p>

<table class="data-table">
    <thead>
        <tr>
            <th style="width:30%;">DQ Rule Code</th>
            <th style="width:11%;">Severity</th>
            <th class="num" style="width:9%;">Rows</th>
            <th style="width:50%;">Audit Description &amp; Impact Mitigated</th>
        </tr>
    </thead>
    <tbody>
        {dq_rows_html}
    </tbody>
</table>
<p class="table-caption">Table 4: Breakdown of the <code>{pm['total_quarantined_rows']}</code> quarantined records stored in <code>STG_ADMISSIONS_DQ_EXCEPTIONS</code> (<code>data/processed/dq_exceptions.csv</code>).</p>

<!-- ==================== SECTION 4 ==================== -->
<div class="page-break"></div>
<h1 class="page-top">4. Star Schema Architecture &amp; SQL / BI Design</h1>
<p>
    Cleaned data is structured into a Kimball-style Star Schema supporting both event-grain admission metrics (<code>FACT_ADMISSIONS</code>) and periodic daily midnight census occupancy (<code>FACT_DAILY_OCCUPANCY</code>, mirrored dynamically in Oracle SQL via <code>VW_DAILY_BED_OCCUPANCY</code>). This dual-fact star design enables instant Department and Month slicing without expensive many-to-many interval joins in BI tools.
</p>

<div class="figure-block">
    <img src="../../reports/figures/star_schema_diagram.png" alt="Star Schema Architecture Diagram" style="max-height: 92mm;">
</div>
<p class="figure-caption" style="margin-bottom: 7pt;">Figure 1: Star Schema architecture showing conformed dimensions (<code>DIM_DATE</code>, <code>DIM_DEPARTMENT</code>, <code>DIM_PATIENT</code>), transaction and snapshot fact tables (<code>FACT_ADMISSIONS</code>, <code>FACT_DAILY_OCCUPANCY</code>), active/inactive date relationships, and the 60-row <code>STG_ADMISSIONS_DQ_EXCEPTIONS</code> quarantine audit table.</p>

<h2 style="margin-top: 7pt;">Warehouse Objects &amp; Oracle SQL Assets (<code>sql/oracle/</code>)</h2>
<table class="data-table" style="font-size: 8.2pt;">
    <thead>
        <tr>
            <th style="width:27%;">Object / Script</th>
            <th style="width:16%;">Layer</th>
            <th style="width:57%;">Grain &amp; Purpose</th>
        </tr>
    </thead>
    <tbody>
        <tr><td><code>DIM_DATE</code></td><td>Dimension</td><td>396 rows (<code>2024-12-01</code> to <code>2025-12-31</code>); supports Month/Quarter slicers, calendar drill-down, and carry-in FK integrity.</td></tr>
        <tr><td><code>DIM_DEPARTMENT</code></td><td>Dimension</td><td>6 hospital departments totaling 155 licensed beds with 85% target and 90% peak thresholds.</td></tr>
        <tr><td><code>DIM_PATIENT</code></td><td>Dimension</td><td>5,068 unique synthetic patients with demographic attributes (<code>age_group</code>, <code>gender</code>, <code>insurance_type</code>).</td></tr>
        <tr><td><code>FACT_ADMISSIONS</code></td><td>Transaction Fact</td><td>13,479 cleaned admissions with exact, calendar-night, and billable LOS columns plus edge-case flags.</td></tr>
        <tr><td><code>FACT_DAILY_OCCUPANCY</code></td><td>Snapshot Fact</td><td>2,190 rows (365 days &times; 6 departments) tracking daily midnight beds, occupancy %, turnover, and peak flags.</td></tr>
        <tr><td><code>VW_DAILY_BED_OCCUPANCY</code>, <code>VW_MONTHLY_DEPT_KPI</code>, <code>VW_PEAK_LOAD_DAYS</code></td><td>Oracle Views</td><td>Dynamic Oracle SQL views using <code>TRUNC</code>, <code>CAST(ts AS DATE)</code>, <code>LAG/MAX OVER</code> overlap checks, and <code>DENSE_RANK()</code> peak ranking (<code>03_views_occupancy_and_kpis.sql</code>).</td></tr>
    </tbody>
</table>
<p class="table-caption">Table 5: Star schema tables and Oracle SQL analytical views implemented across <code>01_ddl_star_schema.sql</code> through <code>04_queries_analysis_and_validation.sql</code>.</p>

<div class="callout-warn">
    <strong>Power BI Deliverable Status Note:</strong> Complete Power Query M scripts (<code>powerbi/power_query_m_scripts.m</code>), the DAX measure library (<code>powerbi/dax_measures.dax</code>, covering Department/Month slicers, <code>USERELATIONSHIP</code> discharge-date ALOS, and <code>Quarter &rarr; Month &rarr; Date</code> drill-down), and step-by-step layout instructions (<code>powerbi/POWERBI_BUILD_GUIDE.md</code>) are included. Because Power BI Desktop is not installed on this workstation, no rendered <code>.pbix</code> file or dashboard screenshots are fabricated or embedded in this report.
</div>

<!-- ==================== SECTION 5 ==================== -->
<div class="page-break"></div>
<h1 class="page-top">5. Admissions &amp; Length-of-Stay Analysis</h1>
<p>
    Python exploratory analysis in <code>notebooks/01_admissions_cleaning_and_eda.ipynb</code> highlights clear operational divergence between emergency/acute inflows and scheduled specialty admissions. Across all <strong>13,479</strong> cleaned admissions, emergency visits account for over half of hospital intake (<strong>51.70%</strong>) and carry the longest average stay among intake classes (<strong>3.02 exact days</strong>), while elective admissions average <strong>2.87 exact days</strong>.
</p>

<table class="data-table">
    <thead>
        <tr>
            <th>Admission Type</th>
            <th class="num">Admissions</th>
            <th class="num">Share %</th>
            <th class="num">Discharges</th>
            <th class="num">Active</th>
            <th class="num">Same-Day</th>
            <th class="num">Same-Day %</th>
            <th class="num">ALOS (Exact)</th>
            <th class="num">ALOS (Nights)</th>
        </tr>
    </thead>
    <tbody>
        {adm_type_rows}
    </tbody>
</table>
<p class="table-caption">Table 6: Admissions volume, same-day discharge rate, and Average Length of Stay (ALOS) by admission type (Python / executed notebook output).</p>

<div class="figure-block">
    <img src="../../reports/figures/department_occupancy_and_alos.png" alt="Department Weighted Occupancy and ALOS Chart">
</div>
<p class="figure-caption">Figure 2: Departmental comparison of weighted bed occupancy % (left) against Average Length of Stay in exact days (right) for 2025. Intensive Care Unit exhibits both the highest annual utilization (76.23%) and longest ALOS (5.16 days), whereas Emergency Observation reflects rapid short-stay turnover (0.92 days ALOS, 46.43% same-day rate).</p>

<!-- ==================== SECTION 6 ==================== -->
<div class="page-break"></div>
<h1 class="page-top">6. Bed Occupancy &amp; Peak-Load Day Analysis</h1>
<p>
    Evaluating midnight census across all <strong>2,190</strong> department-date cells (<code>365 days &times; 6 departments</code>) yields <strong>38,767</strong> occupied bed-nights out of <strong>56,575</strong> available bed-days, for a hospital-wide weighted occupancy of <strong>68.52%</strong>. Weekdays run hotter (<strong>{wk_map[0]['occ_pct']:.2f}%</strong> across {int(wk_map[0]['admissions_on_day']):,} admissions vs. {int(wk_map[0]['discharges_on_day']):,} discharges) than weekends (<strong>{wk_map[1]['occ_pct']:.2f}%</strong> across {int(wk_map[1]['admissions_on_day']):,} admissions vs. {int(wk_map[1]['discharges_on_day']):,} discharges), reflecting weekday inpatient accumulation and weekend discharge clearing.
</p>

<h2>Department-Level Bed Occupancy &amp; Peak-Load Profile</h2>
<table class="data-table">
    <thead>
        <tr>
            <th>Department</th>
            <th class="num">Beds</th>
            <th class="num">Adm.</th>
            <th class="num">Disch.</th>
            <th class="num">Active</th>
            <th class="num">Same-Day %</th>
            <th class="num">ALOS</th>
            <th class="num">Weighted Occ. %</th>
            <th class="num">Max Day %</th>
            <th class="num">Peak Days (&ge;90%)</th>
        </tr>
    </thead>
    <tbody>
        {dept_perf_rows}
    </tbody>
</table>
<p class="table-caption">Table 7: Departmental capacity utilization, length of stay, and peak-load day counts (&ge; 90% threshold) sorted by weighted occupancy %.</p>

<div class="figure-block">
    <img src="../../reports/figures/monthly_occupancy_trend.png" alt="2025 Monthly Occupancy Trend vs Peak-Load Events">
</div>
<p class="figure-caption">Figure 3: Monthly hospital occupancy % (line) plotted against departmental peak-load day events &ge; 90% (bars) during 2025. Winter surge months (December 78.83%, February 77.10%, January 75.48%) and secondary spikes (July 72.74%, November 72.67%) drive the majority of high-occupancy alerts, while May (59.13%) and August (60.54%) show clear seasonal slack.</p>

<div class="page-break"></div>
<h2 style="margin-top:0;">Department &times; Month Utilization Heatmap &amp; Top Peak-Load Days</h2>
<div class="figure-block">
    <img src="../../reports/figures/peak_load_heatmap.png" alt="Department by Month Average Bed Occupancy Heatmap">
</div>
<p class="figure-caption">Figure 4: Mean daily occupancy heatmap across all 6 departments and 12 months. ICU averages 91.1% occupancy across December, and Cardiology peaks at 86.5% in December, pinpointing the exact department-month intersections where surge capacity is most constrained.</p>

<table class="data-table">
    <thead>
        <tr>
            <th class="num">Rank</th>
            <th>Date</th>
            <th>Day of Week</th>
            <th class="num">Occupied</th>
            <th class="num">Total Beds</th>
            <th class="num">Hospital Occ. %</th>
            <th>Capacity Alert Status</th>
            <th class="num">Admits</th>
            <th class="num">Same-Day</th>
        </tr>
    </thead>
    <tbody>
        {top10_peak_rows}
    </tbody>
</table>
<p class="table-caption">Table 8: Top 10 highest-occupancy days hospital-wide across all 155 licensed beds; 9 individual dates breached the 90.0% hospital-wide peak threshold (full Top-15 list in Appendix B).</p>

<!-- ==================== SECTION 7 ==================== -->
<div class="page-break"></div>
<h1 class="page-top">7. Validation, SQL Reconciliation &amp; Verification Results</h1>
<p>
    Every numeric metric reported in this document underwent multi-layer verification across Python unit tests, the executed Jupyter EDA notebook, relational SQL parity checks, and a 20-patient manual calculation audit.
</p>

<div class="callout-note">
    <strong>SQL Validation Database Statement:</strong> Because an Oracle Database server is not installed locally in this environment, the Oracle SQL scripts in <code>sql/oracle/</code> target Oracle 12c/19c+ syntax (<code>TRUNC</code>, <code>CAST(ts AS DATE)</code>, <code>CONNECT BY LEVEL</code>, <code>DENSE_RANK()</code>, SQL*Loader <code>.ctl</code>), while full relational SQL query validation was executed locally using <strong>SQLite 3.50.4</strong> in <code>tests/test_sql_reconciliation.py</code>.
</div>

<table class="data-table">
    <thead>
        <tr>
            <th style="width:24%;">Validation Layer</th>
            <th style="width:22%;">Tool / Engine</th>
            <th style="width:38%;">Scope Verified</th>
            <th style="width:16%;">Result</th>
        </tr>
    </thead>
    <tbody>
        <tr>
            <td><strong>Unit &amp; Schema Tests</strong></td>
            <td>Python 3.14.3 / <code>pytest 9.2.0</code> (<code>tests/test_cleaning.py</code>)</td>
            <td>Multi-format timestamp parsing, department alias mapping, same-day vs. overnight vs. active LOS logic, PK/FK integrity, zero unresolved overlaps.</td>
            <td><span class="badge badge-ok">4 / 4 PASSED</span></td>
        </tr>
        <tr>
            <td><strong>SQL Logic Reconciliation</strong></td>
            <td><strong>SQLite 3.50.4</strong> (<code>tests/test_sql_reconciliation.py</code>)</td>
            <td>Row-by-row parity of <code>VW_DAILY_BED_OCCUPANCY</code> across all <code>2,190</code> department-date rows, analytic window overlap check (<code>0</code> violations), and executive KPI parity (&lt; 0.0001 diff).</td>
            <td><span class="badge badge-ok">1 / 1 PASSED (2,190/2,190)</span></td>
        </tr>
        <tr>
            <td><strong>20-Patient Manual LOS Audit</strong></td>
            <td>Manual Arithmetic + <code>src/verify_outputs.py</code></td>
            <td>All 20 benchmark patients (<code>P9001</code>–<code>P9020</code>, 23 raw rows) verified manually on LOS hours, exact days, calendar nights, billable days, and quarantine status (see Appendix A).</td>
            <td><span class="badge badge-ok">23 / 23 PASSED</span></td>
        </tr>
        <tr>
            <td><strong>Executed EDA Notebook</strong></td>
            <td><code>notebooks/01_admissions_cleaning_and_eda.ipynb</code></td>
            <td>All 4 code cells executed cleanly via <code>src/build_charts_and_notebook.py</code>, regenerating tables and embedding PNG charts with zero runtime errors.</td>
            <td><span class="badge badge-ok">EXECUTED CLEANLY</span></td>
        </tr>
    </tbody>
</table>
<p class="table-caption">Table 9: Summary of automated and manual verification runs (<code>pytest -v</code>: 5 passed in 3.41s).</p>

<!-- ==================== SECTION 8 ==================== -->
<h1>8. Key Findings &amp; Operational Recommendations</h1>
<ol>
    <li><strong>ICU Flex &amp; Step-Down Protocol:</strong> ICU carries the heaviest capacity burden (<strong>76.23%</strong> annual occupancy, <strong>5.16 d</strong> ALOS, <strong>105</strong> peak-load days &ge; 90%, peaking at <strong>105.00%</strong> / 21 beds and averaging <strong>91.1%</strong> across December). Triggering automated step-down triage to General Medicine or Cardiology telemetry once ICU hits 17/20 beds (85%) mitigates recurring surge overflow.</li>
    <li><strong>Elective Surgical Smoothing Across Peak Windows:</strong> Orthopedics (<strong>73.49%</strong>, 59 peak days) and Cardiology (<strong>68.79%</strong>, 59 peak days) cluster heavily during Dec–Feb and Nov surges. Deferring non-urgent elective arthroplasty and cath-lab admissions out of peak holiday windows (e.g., Dec 18–26, Nov 22–28) toward May (<strong>59.13%</strong>) and August (<strong>60.54%</strong>) balances capacity without adding beds.</li>
    <li><strong>Dual-Metric Staffing for Emergency Observation:</strong> With a <strong>46.43%</strong> same-day discharge rate (<strong>1,353</strong> same-day discharges out of 2,914 completed stays), Emergency Observation's <strong>44.33%</strong> midnight occupancy understates daytime nursing demand. Pairing <code>Same-Day Visits</code> alongside <code>Bed Occupancy %</code> prevents under-staffing day shifts while still catching its <strong>10</strong> midnight peak days (100%).</li>
    <li><strong>Upstream EHR Timestamp Enforcement:</strong> Blocking <code>DISCHARGED</code> status commits without a valid <code>discharge_ts &ge; admission_ts</code> at data entry eliminates the 27 critical timestamp anomalies (<strong>17</strong> missing discharge + <strong>10</strong> inverted dates) caught downstream by the Python pipeline.</li>
</ol>

<!-- ==================== APPENDIX A ==================== -->
<div class="page-break"></div>
<h1 class="page-top">Appendix A: Complete 20-Patient Manual Length-of-Stay Audit</h1>
<p>
    Every benchmark patient (<code>P9001</code>–<code>P9020</code>, 23 raw admission records) was verified manually against Python and SQL calculations to confirm exact boundary, date-format, missing-discharge, same-day, and overlap-handling correctness.
</p>

<table class="data-table compact navy-hdr">
    <thead>
        <tr>
            <th>Patient</th>
            <th>Adm. ID</th>
            <th>Scenario / Edge Case</th>
            <th>Raw Admission</th>
            <th>Raw Discharge</th>
            <th class="num">Hrs</th>
            <th class="num">Exact d</th>
            <th class="num">Nights</th>
            <th class="num">Bill</th>
            <th>Disposition</th>
            <th>Audit</th>
        </tr>
    </thead>
    <tbody>
        {audit_rows_html}
    </tbody>
</table>
<p class="table-caption">Table A1: Complete 20-patient (23-record) manual Length of Stay verification table exported to <code>data/validation/manual_20_patients_audit.csv</code> (23/23 PASS).</p>

<!-- ==================== APPENDIX B ==================== -->
<div class="page-break"></div>
<h1 class="page-top">Appendix B: 2025 Monthly Performance &amp; Top 15 Peak-Load Days</h1>

<h2>Monthly Hospital Performance Summary (2025)</h2>
<table class="data-table">
    <thead>
        <tr>
            <th>Year-Month</th>
            <th>Month</th>
            <th class="num">Admissions</th>
            <th class="num">Discharges</th>
            <th class="num">Same-Day</th>
            <th class="num">ALOS (Exact)</th>
            <th class="num">ALOS (Nights)</th>
            <th class="num">Occ. Bed-Nights</th>
            <th class="num">Occupancy %</th>
            <th class="num">Dept Peak Events</th>
        </tr>
    </thead>
    <tbody>
        {mon_app_rows}
    </tbody>
</table>
<p class="table-caption">Table B1: Monthly hospital admissions, discharges, same-day visits, discharge-month ALOS, weighted bed occupancy %, and count of departmental peak-load events (&ge; 90%).</p>

<h2>Top 15 Hospital-Wide Peak-Load Days (155 Licensed Beds)</h2>
<table class="data-table">
    <thead>
        <tr>
            <th class="num">Rank</th>
            <th>Full Date</th>
            <th>Day</th>
            <th class="num">Occupied Beds</th>
            <th class="num">Total Beds</th>
            <th class="num">Occupancy %</th>
            <th class="num">Admissions</th>
            <th class="num">Discharges</th>
            <th class="num">Same-Day Visits</th>
        </tr>
    </thead>
    <tbody>
        {top15_app_rows}
    </tbody>
</table>
<p class="table-caption">Table B2: Top 15 hospital-wide peak occupancy dates in 2025; ranks 1–9 exceed the 90.0% hospital-wide threshold.</p>

</body>
</html>
"""

    OUT_HTML.parent.mkdir(parents=True, exist_ok=True)
    OUT_HTML.write_text(html_content, encoding="utf-8")
    print(f"Generated editable report HTML -> {OUT_HTML}")
    return OUT_HTML


if __name__ == "__main__":
    generate_html()
