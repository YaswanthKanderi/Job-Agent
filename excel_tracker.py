"""
Manages the applications.xlsx spreadsheet.

Schema:
  Date Found | Company | Role | Location | Source | Job URL |
  Resume File | Cover Letter File | Cover Letter Required | Status | Notes

Each row represents one prepared application. The agent never overwrites rows
— it only appends new ones — so re-running the agent is safe.
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter


COLUMNS = [
    "Date Found",
    "Company",
    "Role",
    "Location",
    "Source",
    "Job URL",
    "Resume File",
    "Cover Letter File",
    "Cover Letter Required",
    "Status",
    "Notes",
]

COLUMN_WIDTHS = {
    "Date Found": 12,
    "Company": 24,
    "Role": 32,
    "Location": 20,
    "Source": 12,
    "Job URL": 40,
    "Resume File": 30,
    "Cover Letter File": 30,
    "Cover Letter Required": 18,
    "Status": 16,
    "Notes": 35,
}


def _create_workbook(path: Path) -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = "Applications"

    header_fill = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid")
    header_font = Font(bold=True, color="FFFFFF")

    for col_idx, name in enumerate(COLUMNS, start=1):
        cell = ws.cell(row=1, column=col_idx, value=name)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="left", vertical="center")
        ws.column_dimensions[get_column_letter(col_idx)].width = COLUMN_WIDTHS.get(name, 18)

    ws.freeze_panes = "A2"
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)


def _load_existing_keys(path: Path) -> set[tuple[str, str]]:
    """De-dupe key = (Company, Role) lower-cased."""
    if not path.exists():
        return set()
    wb = load_workbook(path)
    ws = wb.active
    keys: set[tuple[str, str]] = set()
    for row in ws.iter_rows(min_row=2, values_only=True):
        if not row or row[1] is None:
            continue
        company = str(row[1] or "").strip().lower()
        role = str(row[2] or "").strip().lower()
        if company or role:
            keys.add((company, role))
    return keys


def append_application(
    excel_path: Path,
    *,
    company: str,
    role: str,
    location: str,
    source: str,
    job_url: str,
    resume_file: str,
    cover_letter_file: str,
    cover_letter_required: bool,
    status: str = "Ready to review",
    notes: str = "",
) -> bool:
    """Append a row. Returns False if a row for (company, role) already exists."""
    if not excel_path.exists():
        _create_workbook(excel_path)

    existing = _load_existing_keys(excel_path)
    key = (company.strip().lower(), role.strip().lower())
    if key in existing:
        return False

    wb = load_workbook(excel_path)
    ws = wb.active

    ws.append([
        dt.date.today().isoformat(),
        company,
        role,
        location,
        source,
        job_url,
        resume_file,
        cover_letter_file,
        "Yes" if cover_letter_required else "No",
        status,
        notes,
    ])

    # Make the new URL cell a clickable hyperlink
    new_row_idx = ws.max_row
    url_cell = ws.cell(row=new_row_idx, column=COLUMNS.index("Job URL") + 1)
    if job_url:
        url_cell.hyperlink = job_url
        url_cell.font = Font(color="0563C1", underline="single")

    wb.save(excel_path)
    return True
