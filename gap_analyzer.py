"""
Employment gap detection and reframing.

IMPORTANT — what this module does and does not do:

  DOES: Given a list of REAL activities the candidate did during a gap
        period (freelance work, certifications, open-source projects,
        caregiving, sabbatical, study, side businesses, etc.) — reframes
        them into professional resume bullets so the gap reads as a
        productive period.

  DOES NOT: Invent fake employment, fake employers, fake projects,
            fake certifications, or fake dates. Resume fraud will be
            caught in background checks and references, and will cost
            the candidate the offer or the job.

The user maintains data/gap_activities.json with truthful entries.
This module turns those into resume-quality language.
"""

from __future__ import annotations

import json
from pathlib import Path

from .claude_client import ClaudeClient


# ------------------------------------------------------------ Detection

DETECT_SYSTEM = """You analyze a candidate's resume to find employment gaps.

A gap is a period of 3+ months between two listed roles where no employment
is shown. Sabbaticals, career breaks, and education-only periods all count
as gaps a recruiter would notice.

Return a JSON array only — no preamble, no markdown:
[
  {
    "from": "Mon YYYY",     // start of gap
    "to":   "Mon YYYY",     // end of gap (or "Present" if ongoing)
    "length_months": 7,
    "between": "Job A at Company X" -> "Job B at Company Y"  // human-readable
  }
]

If the resume has no gaps, return []. Be conservative: only flag clear gaps,
not transitions of a few weeks."""


def detect_gaps(master_resume: str, claude: ClaudeClient) -> list[dict]:
    """Use Claude to spot employment gaps in the master resume."""
    raw = claude.complete(
        master_resume,
        system=DETECT_SYSTEM,
        max_tokens=1200,
        temperature=0.0,
    )
    raw = raw.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    try:
        data = json.loads(raw)
        return data if isinstance(data, list) else []
    except json.JSONDecodeError:
        return []


# ------------------------------------------------------------ Reframing

def load_gap_activities(path: Path) -> list[dict]:
    """Read user-maintained gap_activities.json, or return [] if missing/empty."""
    if not path.exists():
        return []
    try:
        with path.open("r", encoding="utf-8") as f:
            data = json.load(f)
    except json.JSONDecodeError:
        print(f"[gap_analyzer] {path} is not valid JSON — ignoring.")
        return []

    gaps = data.get("gaps", [])
    return [g for g in gaps if g.get("activities")]


def format_gap_context(gap_activities: list[dict]) -> str:
    """Render the user's gap activities into a prompt block for the resume tailor."""
    if not gap_activities:
        return ""

    lines = [
        "CANDIDATE'S GAP-PERIOD ACTIVITIES (reframe these into resume content):",
        "",
        "These are REAL things the candidate did during gaps in their employment.",
        "Weave them into the resume as professional bullets — typically under a",
        '"PROJECTS", "INDEPENDENT WORK", or "CAREER BREAK" section, OR woven into',
        "the timeline so gaps don't appear as blank periods. Use achievement-",
        "oriented language. NEVER imply paid employment that didn't happen — but",
        "DO present these activities professionally so a recruiter sees a",
        "productive period rather than nothing.",
        "",
    ]
    for gap in gap_activities:
        from_date = gap.get("from", "?")
        to_date = gap.get("to", "?")
        label = gap.get("label", "").strip()
        lines.append(f"Gap: {from_date} → {to_date}" + (f"  ({label})" if label else ""))
        for activity in gap.get("activities", []):
            lines.append(f"  - {activity}")
        lines.append("")
    return "\n".join(lines).rstrip()


# ------------------------------------------------------------ CLI helper

def analyze_gaps_cli(project_root: Path) -> None:
    """Detect gaps and print a starter gap_activities.json the user can edit."""
    from dotenv import load_dotenv
    import yaml

    load_dotenv(project_root / ".env")

    config_path = project_root / "config.yaml"
    config = {}
    if config_path.exists():
        with config_path.open("r", encoding="utf-8") as f:
            config = yaml.safe_load(f) or {}
    model = config.get("claude_model", "claude-sonnet-4-6")

    resume_path = project_root / "data" / "master_resume.txt"
    if not resume_path.exists():
        print(f"Cannot find {resume_path}. Edit it first, then re-run.")
        return

    with resume_path.open("r", encoding="utf-8") as f:
        master = f.read()

    print(f"Analyzing master resume for employment gaps (model: {model})...\n")
    claude = ClaudeClient(model=model)
    gaps = detect_gaps(master, claude)

    if not gaps:
        print("No notable gaps found. Nothing to do.")
        return

    print(f"Found {len(gaps)} gap(s):\n")
    for i, gap in enumerate(gaps, 1):
        print(f"  {i}. {gap.get('from')} → {gap.get('to')} "
              f"({gap.get('length_months', '?')} months)")
        if gap.get("between"):
            print(f"     between: {gap['between']}")
    print()

    template = {
        "gaps": [
            {
                "from": gap.get("from", ""),
                "to": gap.get("to", ""),
                "label": "",
                "activities": [
                    "(replace with real activity, e.g., "
                    "'Completed AWS Solutions Architect certification')",
                    "(another real activity from this period)"
                ]
            }
            for gap in gaps
        ]
    }

    out = project_root / "data" / "gap_activities.suggested.json"
    with out.open("w", encoding="utf-8") as f:
        json.dump(template, f, indent=2)

    print(f"Wrote a template to: {out.relative_to(project_root)}\n")
    print("Next steps:")
    print(f"  1. Open {out.name} and replace the placeholder activities with REAL")
    print("     things you did during each gap (freelance, courses, projects,")
    print("     caregiving, sabbatical, study, side businesses, etc.).")
    print(f"  2. Save it as data/gap_activities.json (drop the .suggested).")
    print( "  3. The next daily run will weave them into your tailored resumes.\n")
    print("REMINDER: only put real activities here. The agent reframes truth")
    print("professionally — it does not (and should not) fabricate employment.")
