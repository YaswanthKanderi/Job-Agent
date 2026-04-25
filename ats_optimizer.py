"""
ATS (Applicant Tracking System) optimization.

Two responsibilities:
  1. Extract the keywords/skills/tools from a job description that the ATS will
     score against — we'll feed these into the resume tailor so they appear
     wherever the candidate genuinely has matching experience.
  2. Provide ATS format rules that get injected into the tailoring prompt.

The format rules below reflect what actually trips up real ATS parsers
(Greenhouse, Lever, Workday, Taleo, iCIMS): tables, multi-column layouts,
text in headers/footers, non-standard section names, fancy bullet glyphs,
and embedded images all degrade parsing. The .docx generator already
respects most of this; the prompt tells Claude to keep the content
parser-friendly too.
"""

from __future__ import annotations

import json

from .claude_client import ClaudeClient


KEYWORD_SYSTEM = """You are an ATS keyword extractor.

Read the job description and return the words and short phrases an Applicant
Tracking System would score against. Focus on:
  - Hard skills, technologies, tools, languages, frameworks
  - Methodologies and certifications (e.g., Scrum, AWS Solutions Architect)
  - Domain terms specific to the role (e.g., "multi-tenant", "SOC 2", "FedRAMP")
  - Job-title-relevant nouns (e.g., "data pipelines", "incident response")

Skip:
  - Generic adjectives ("strong", "passionate", "fast-paced")
  - Filler ("team player", "self-starter")
  - Company benefits or culture text

Return a JSON object only:
{
  "must_have": ["..."],   // appear repeatedly or under "requirements"
  "nice_to_have": ["..."] // appear once or under "preferred"
}

Cap each list at 15 entries. Return clean JSON only — no preamble, no markdown."""


# These rules are appended to the resume-tailoring system prompt so Claude
# produces output that ATS parsers can read cleanly.
ATS_FORMAT_RULES = """ATS FORMATTING RULES (follow strictly):
- Use these exact section headers in ALL CAPS, on their own line:
    SUMMARY, SKILLS, EXPERIENCE, PROJECTS, EDUCATION, CERTIFICATIONS
  Use only the sections that apply. Don't invent new section names.
- Dates use the format "Mon YYYY" (e.g., "Jan 2023") or "YYYY". Be consistent.
- Each role entry uses this layout, on consecutive lines:
    Job Title — Company, Location
    Start Date - End Date  (use "Present" for current role)
    - bullet
    - bullet
- Bullets begin with "- " and start with a strong action verb.
- Quantify results where the candidate's resume gives numbers; never invent numbers.
- Spell out acronyms on first use, with the acronym in parens, e.g.
  "Search Engine Optimization (SEO)". Then use the acronym freely.
- No tables, columns, text boxes, images, emojis, or fancy unicode glyphs.
- No information in headers or footers — keep everything in the body."""


def extract_keywords(job_description: str, claude: ClaudeClient) -> dict:
    """Return {'must_have': [...], 'nice_to_have': [...]}. Empty lists on failure."""
    if not job_description.strip():
        return {"must_have": [], "nice_to_have": []}

    raw = claude.complete(
        job_description[:8000],
        system=KEYWORD_SYSTEM,
        max_tokens=600,
        temperature=0.0,
    )
    raw = raw.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    try:
        data = json.loads(raw)
        return {
            "must_have": list(data.get("must_have", []))[:15],
            "nice_to_have": list(data.get("nice_to_have", []))[:15],
        }
    except json.JSONDecodeError:
        return {"must_have": [], "nice_to_have": []}


def format_keywords_for_prompt(keywords: dict) -> str:
    """Render the keyword dict into a text block for injection into prompts."""
    must = keywords.get("must_have", [])
    nice = keywords.get("nice_to_have", [])
    if not must and not nice:
        return ""

    lines = ["ATS KEYWORDS FROM THIS JOB DESCRIPTION:"]
    if must:
        lines.append("Must-have (work these in if the candidate genuinely has them):")
        lines.extend(f"  - {k}" for k in must)
    if nice:
        lines.append("Nice-to-have (use only if genuinely applicable):")
        lines.extend(f"  - {k}" for k in nice)
    lines.append(
        "Use the EXACT wording from this list (not synonyms) where the candidate "
        "has matching experience — ATS scoring is literal. NEVER add a keyword "
        "the candidate doesn't actually have."
    )
    return "\n".join(lines)
