"""
Main agent. Orchestrates per-job:
  1. Extract ATS keywords from the job description
  2. Tailor resume (recruiter persona + ATS keywords + gap reframing)
  3. Decide whether a cover letter is needed; generate if so
  4. Append a row to the Excel tracker
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import yaml

from .ats_optimizer import extract_keywords, format_keywords_for_prompt
from .claude_client import ClaudeClient
from .cover_letter import (
    is_cover_letter_required,
    save_cover_letter_docx,
    write_cover_letter,
)
from .excel_tracker import append_application
from .gap_analyzer import format_gap_context, load_gap_activities
from .job_fetcher import fetch_all
from .resume_tailor import save_resume_docx, tailor_resume


def _safe_filename(s: str) -> str:
    s = re.sub(r"[^\w\s-]", "", s).strip()
    s = re.sub(r"[\s-]+", "_", s)
    return s[:60] or "untitled"


def _load_yaml(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def _load_text(path: Path) -> str:
    with path.open("r", encoding="utf-8") as f:
        return f.read()


def _load_json(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def run(project_root: Path) -> None:
    # --------------------------------------------------- load configuration
    config = _load_yaml(project_root / "config.yaml")
    master_resume = _load_text(project_root / "data" / "master_resume.txt")
    personal = _load_json(project_root / "data" / "personal_info.json")
    candidate_name = personal.get("name", "Candidate")

    output_dir = project_root / config.get("output", {}).get("directory", "outputs")
    excel_path = output_dir / config.get("output", {}).get("excel_filename", "applications.xlsx")

    cover_mode = config.get("cover_letter", {}).get("mode", "when_required")
    model = config.get("claude_model", "claude-sonnet-4-6")

    ats_cfg = config.get("ats", {})
    ats_keywords_enabled = ats_cfg.get("keyword_extraction", True)

    gap_cfg = config.get("gaps", {})
    gap_context = ""
    if gap_cfg.get("enabled", True):
        gap_path = project_root / gap_cfg.get("activities_file", "data/gap_activities.json")
        gap_activities = load_gap_activities(gap_path)
        if gap_activities:
            gap_context = format_gap_context(gap_activities)
            print(f"Loaded {len(gap_activities)} gap period(s) from {gap_path.name}")

    claude = ClaudeClient(model=model)

    # ----------------------------------------------------- fetch & filter
    print(f"\n=== Job Agent — {model} ===")
    print("Fetching jobs...")
    jobs = fetch_all(config)
    print(f"Found {len(jobs)} jobs after filtering.\n")

    if not jobs:
        print("Nothing to do today. Exiting.")
        return

    # ----------------------------------------------------- process each job
    prepared = 0
    skipped = 0

    for idx, job in enumerate(jobs, start=1):
        company = job["company"] or "Unknown"
        role = job["title"] or "Unknown role"
        print(f"[{idx}/{len(jobs)}] {company} — {role}")

        # 1. Extract ATS keywords from the JD
        keyword_block = ""
        if ats_keywords_enabled:
            try:
                keywords = extract_keywords(job.get("description", ""), claude)
                keyword_block = format_keywords_for_prompt(keywords)
                kw_count = len(keywords.get("must_have", [])) + len(keywords.get("nice_to_have", []))
                print(f"    ✓ ATS keywords: {kw_count} extracted")
            except Exception as exc:
                print(f"    ! ATS keyword extraction failed: {exc}")

        # 2. Tailor resume (recruiter persona + ATS keywords + gap reframing)
        try:
            tailored = tailor_resume(
                master_resume,
                job,
                claude,
                gap_context=gap_context,
                keyword_block=keyword_block,
            )
        except Exception as exc:
            print(f"    ! resume tailoring failed: {exc}")
            continue

        slug = f"{_safe_filename(company)}__{_safe_filename(role)}"
        resume_path = output_dir / "resumes" / f"{slug}.docx"
        save_resume_docx(tailored, resume_path)
        print(f"    ✓ resume      -> {resume_path.relative_to(project_root)}")

        # 3. Cover letter decision + generation
        cover_required = False
        cover_reason = ""
        if cover_mode == "always":
            cover_required, cover_reason = True, "config: always"
        elif cover_mode == "never":
            cover_required, cover_reason = False, "config: never"
        else:  # when_required
            try:
                cover_required, cover_reason = is_cover_letter_required(job, claude)
            except Exception as exc:
                print(f"    ! cover-letter decision failed: {exc}; defaulting to True")
                cover_required, cover_reason = True, "decision call failed"

        cover_path_str = ""
        if cover_required:
            try:
                letter = write_cover_letter(
                    master_resume, job, candidate_name, claude,
                    gap_context=gap_context,
                )
                cover_path = output_dir / "cover_letters" / f"{slug}.docx"
                save_cover_letter_docx(letter, cover_path)
                cover_path_str = str(cover_path.relative_to(project_root))
                print(f"    ✓ cover letter -> {cover_path_str}  ({cover_reason})")
            except Exception as exc:
                print(f"    ! cover-letter generation failed: {exc}")
        else:
            print(f"    – cover letter skipped ({cover_reason})")

        # 4. Append to tracker
        added = append_application(
            excel_path,
            company=company,
            role=role,
            location=job.get("location", ""),
            source=job.get("source", ""),
            job_url=job.get("url", ""),
            resume_file=str(resume_path.relative_to(project_root)),
            cover_letter_file=cover_path_str,
            cover_letter_required=cover_required,
            status="Ready to review",
            notes=cover_reason if cover_required else "",
        )
        if added:
            prepared += 1
            print("    ✓ logged to Excel\n")
        else:
            skipped += 1
            print("    – already in Excel (skipped)\n")

    # --------------------------------------------------------------- summary
    print("=" * 50)
    print(f"Prepared:  {prepared}")
    print(f"Skipped:   {skipped} (already in tracker)")
    print(f"Tracker:   {excel_path}")
    print(f"Outputs:   {output_dir}")
    print("\nReview each application and submit manually when ready.")
