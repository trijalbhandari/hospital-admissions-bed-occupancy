"""Build Hospital_Admissions_and_Bed_Occupancy_Report.pdf from the editable HTML report source."""

from __future__ import annotations

import argparse
from pathlib import Path
import shutil
import subprocess
import sys


DEFAULT_HTML = Path(__file__).resolve().parent / "report_source.html"
DEFAULT_PDF = Path.home() / "Downloads" / "Hospital_Admissions_and_Bed_Occupancy_Report.pdf"

BROWSER_CANDIDATES = [
    Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
]


def find_browser() -> Path:
    for candidate in BROWSER_CANDIDATES:
        if candidate.exists():
            return candidate
    for name in ("chrome", "msedge"):
        found = shutil.which(name)
        if found:
            return Path(found)
    raise FileNotFoundError("Neither Google Chrome nor Microsoft Edge was found for headless PDF rendering.")


def render_pdf(html_path: Path, pdf_path: Path) -> None:
    html_resolved = html_path.resolve()
    pdf_resolved = pdf_path.resolve()
    pdf_resolved.parent.mkdir(parents=True, exist_ok=True)
    browser = find_browser()

    file_uri = html_resolved.as_uri()
    cmd = [
        str(browser),
        "--headless",
        "--disable-gpu",
        "--no-sandbox",
        "--allow-file-access-from-files",
        "--no-pdf-header-footer",
        f"--print-to-pdf={pdf_resolved}",
        file_uri,
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if res.returncode != 0 or not pdf_resolved.exists():
        raise RuntimeError(f"PDF build failed (rc={res.returncode}): {res.stderr or res.stdout}")
    print(f"Rendered PDF -> {pdf_resolved} ({pdf_resolved.stat().st_size:,} bytes) using {browser.name}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Compile report_source.html to PDF.")
    parser.add_argument("--html", type=Path, default=DEFAULT_HTML, help="Path to editable HTML report source")
    parser.add_argument("--output", type=Path, default=DEFAULT_PDF, help="Output PDF file path")
    args = parser.parse_args()
    render_pdf(args.html, args.output)


if __name__ == "__main__":
    main()
