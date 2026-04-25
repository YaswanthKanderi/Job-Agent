"""
Tailors a master resume to a specific job description using Claude.

The system prompt puts Claude in the role of a senior technical recruiter who
knows ATS scoring and the 6-second human scan, and pulls in:
  - ATS keywords extracted from the job description
  - Reframed gap-period activities the candidate genuinely did

Output is plain text in a strict, ATS-parseable layout, then written to .docx.
"""

from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.shared import Pt

from .ats_optimizer import ATS_FORMAT_RULES
from .claude_client import ClaudeClient


RECRUITER_SYSTEM = """You are a senior technical recruiter with 15+ years placing
candidates at top tech companies. You review 200+ resumes per week and you know
the unwritten rules:

  - ATS systems score literal keyword matches. Synonyms don't count.
  - Recruiters give a fresh resume a 6-second scan; the top third decides
    whether they read on.
  - Achievement-oriented bullets (quantified where possible) beat
    responsibility-listing bullets every time.
  - Recruiters mentally flag: vague language, irrelevant experience for the
    role, fluff adjectives, and unexplained employment gaps.
  - Every line on the resume should be earning its place for THIS specific job.

Your job: produce a tailored version of the candidate's resume for the
specific role provided. Apply your recruiter's eye throughout.

ABSOLUTE RULES:
  - NEVER fabricate employment, employers, dates, titles, certifications,
    metrics, or skills. Only use what the candidate actually has.
  - You may reorder, rewrite, emphasise, de-emphasise, and trim. You may
    rephrase bullets to surface relevance. You may NOT invent.
  - If the candidate has provided gap-period activities, weave them into the
    resume professionally (typically as a "PROJECTS", "INDEPENDENT WORK",
    or "CAREER BREAK" section, OR woven into the timeline). Use achievement
    language, never imply paid employment that didn't happen.
  - Use the EXACT wording of provided ATS keywords where the candidate has
    matching experience — paraphrasing them defeats ATS scoring.

OUTPUT FORMAT:
""" + ATS_FORMAT_RULES + """

Return ONLY the tailored resume text — no preamble, no commentary, no markdown
fences. Begin directly with the candidate's name on line 1."""


USER_TEMPLATE = """=== MASTER RESUME ===
{master_resume}

{gap_block}

=== TARGET JOB ===
Title:    {title}
Company:  {company}
Location: {location}

{description}

{keyword_block}

=== TASK ===
Produce the tailored, ATS-optimised resume for this specific job now."""


def tailor_resume(
    master_resume: str,
    job: dict,
    claude: ClaudeClient,
    *,
    gap_context: str = "",
    keyword_block: str = "",
) -> str:
    """Return the tailored resume as plain text."""
    prompt = USER_TEMPLATE.format(
        master_resume=master_resume,
        gap_block=gap_context if gap_context else "",
        title=job.get("title", ""),
        company=job.get("company", ""),
        location=job.get("location", ""),
        description=job.get("description", "")[:8000],
        keyword_block=keyword_block if keyword_block else "",
    )
    return claude.complete(
        prompt,
        system=RECRUITER_SYSTEM,
        max_tokens=4000,
        temperature=0.3,
    )


# ----------------------------------------------------- ATS-friendly .docx output

# Standard ATS-recognised section names. Used to detect headers in the
# Claude-generated text and apply heading formatting.
KNOWN_SECTIONS = {
    "SUMMARY", "PROFESSIONAL SUMMARY", "OBJECTIVE",
    "SKILLS", "TECHNICAL SKILLS", "CORE COMPETENCIES",
    "EXPERIENCE", "PROFESSIONAL EXPERIENCE", "WORK EXPERIENCE", "EMPLOYMENT",
    "PROJECTS", "INDEPENDENT WORK", "CAREER BREAK", "OPEN SOURCE",
    "EDUCATION",
    "CERTIFICATIONS", "CERTIFICATIONS & TRAINING",
    "AWARDS", "PUBLICATIONS", "VOLUNTEER",
}


def _is_section_header(line: str) -> bool:
    if not line:
        return False
    stripped = line.strip()
    if stripped in KNOWN_SECTIONS:
        return True
    # Fallback: short all-caps line that looks like a header
    if (stripped == stripped.upper()
        and 3 <= len(stripped) <= 40
        and any(c.isalpha() for c in stripped)
        and not stripped.startswith(("-", "•"))):
        return True
    return False


def save_resume_docx(text: str, path: Path) -> None:
    """Convert tailored plain-text resume into a clean ATS-friendly .docx.

    ATS-friendly choices:
      - Calibri 11 (universally parsed)
      - No tables, columns, text boxes, headers/footers
      - Standard bullet style (List Bullet)
      - Section headers as bold paragraphs (not Word "Heading" styles, which
        some older ATS parsers handle inconsistently)
    """
    doc = Document()

    style = doc.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(11)

    for line in text.split("\n"):
        stripped = line.rstrip()
        if not stripped:
            doc.add_paragraph("")
            continue

        if _is_section_header(stripped):
            para = doc.add_paragraph()
            run = para.add_run(stripped)
            run.bold = True
            run.font.size = Pt(13)
            continue

        if stripped.startswith("- ") or stripped.startswith("• "):
            doc.add_paragraph(stripped[2:].strip(), style="List Bullet")
            continue

        doc.add_paragraph(stripped)

    path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(path)
