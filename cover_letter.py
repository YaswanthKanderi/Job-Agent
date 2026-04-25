"""
Cover letter generation. Two responsibilities:
  1. Decide whether a cover letter is genuinely needed for this job.
  2. If yes, generate a tailored one and save it as .docx.
"""

from __future__ import annotations

import json
from pathlib import Path

from docx import Document
from docx.shared import Pt

from .claude_client import ClaudeClient


CHECK_SYSTEM = """You decide whether a job application requires a cover letter.

Reply with a JSON object only, no preamble or markdown:
  {"required": true, "reason": "..."}  or
  {"required": false, "reason": "..."}

Mark it required if any of these are true:
  - The posting explicitly asks for a cover letter / motivation letter / "tell us why"
  - The posting asks the candidate to explain fit, motivation, or interest
  - It's a smaller company or startup where personalisation matters
  - The role is non-technical or relationship-driven (sales, BD, comms, exec)

Mark it not required if:
  - The posting is a quick-apply / "one-click apply" style listing
  - The posting only asks for a resume
  - It's a large-volume technical role posted to a job board with no ask"""


WRITE_SYSTEM = """You are a senior technical recruiter who has reviewed thousands
of cover letters. You know which ones get read past the first paragraph and
which ones get skipped.

Write a tailored cover letter for the candidate based on their resume and the
job description. Constraints:
  - 250-350 words. Three to four short paragraphs.
  - Open with genuine, specific interest in this role at this company. Never
    generic ("I am writing to apply for the position of..."). Reference
    something concrete about the company or the role.
  - Middle paragraph(s): connect 2-3 concrete experiences from the resume to
    the job's actual requirements. Be specific about what was built / shipped /
    measured. Quantify where the resume gives numbers.
  - If the candidate has provided gap-period activities and the gap is recent,
    you MAY briefly and confidently address the gap by referencing real
    activities (e.g., "During a career break I shipped X and earned Y
    certification"). Don't dwell on it. Don't apologise.
  - Close with a brief, confident sign-off and call to action.
  - Professional but warm. No buzzwords ("synergy", "rockstar", "ninja",
    "passionate"). No fluff adjectives.
  - NEVER fabricate experience, employers, certifications, or numbers. Only
    what's in the resume and the gap activities provided.
  - Address it to the hiring team if no name is given.

Return ONLY the cover letter text — no preamble, no markdown, no headers like
"Cover Letter:". Begin with "Dear ..." and end with the candidate's name."""


def is_cover_letter_required(job: dict, claude: ClaudeClient) -> tuple[bool, str]:
    """Return (required, reason)."""
    prompt = (
        f"Title: {job.get('title', '')}\n"
        f"Company: {job.get('company', '')}\n\n"
        f"Description:\n{job.get('description', '')[:6000]}"
    )
    raw = claude.complete(prompt, system=CHECK_SYSTEM, max_tokens=200, temperature=0.0)
    raw = raw.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    try:
        data = json.loads(raw)
        return bool(data.get("required", False)), str(data.get("reason", ""))
    except json.JSONDecodeError:
        return True, "could not parse decision; defaulting to required"


def write_cover_letter(
    master_resume: str,
    job: dict,
    candidate_name: str,
    claude: ClaudeClient,
    *,
    gap_context: str = "",
) -> str:
    prompt = (
        f"=== CANDIDATE NAME ===\n{candidate_name}\n\n"
        f"=== CANDIDATE RESUME ===\n{master_resume}\n\n"
        f"{gap_context}\n\n" if gap_context else ""
    )
    prompt += (
        f"=== JOB ===\n"
        f"Title: {job.get('title', '')}\n"
        f"Company: {job.get('company', '')}\n"
        f"Location: {job.get('location', '')}\n\n"
        f"{job.get('description', '')[:6000]}\n\n"
        f"Write the cover letter now."
    )
    return claude.complete(prompt, system=WRITE_SYSTEM, max_tokens=1200, temperature=0.5)


def save_cover_letter_docx(text: str, path: Path) -> None:
    doc = Document()
    style = doc.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(11)

    for paragraph in text.split("\n\n"):
        cleaned = paragraph.strip()
        if cleaned:
            doc.add_paragraph(cleaned)

    path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(path)
