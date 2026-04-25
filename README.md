# Job Agent

A daily job-application assistant powered by Claude. Each run it:

1. **Fetches new postings** from job boards (RemoteOK by default; Adzuna optional).
2. **Filters** by your keywords, location, and recency.
3. **Extracts ATS keywords** from each job description so the resume scores against the right terms.
4. **Acts as a senior technical recruiter** — Claude rewrites your resume for the role using the recruiter's playbook (achievement-oriented bullets, ATS-safe layout, top-third optimised for the 6-second scan).
5. **Reframes employment gaps** using *real* activities you provide (freelance, certifications, projects, study, sabbatical, caregiving). Never fabricates employment.
6. **Decides whether a cover letter** is needed and generates one if so.
7. **Logs everything to Excel** with company, role, source, links, and file paths.

The agent prepares applications. It does **not** auto-submit — every major job site forbids that, and AI-spammed applications damage your reputation. You review each tailored resume + cover letter (~30 sec each) and submit yourself. Same volume win, none of the downside.

---

## Project layout

```
job-agent/
├── main.py                       # entry point
├── config.yaml                   # search keywords, model, sources, ATS, gaps
├── requirements.txt
├── .env.example                  # copy to .env and add your API key
├── setup_mac.sh                  # one-command Mac setup
├── com.jobagent.daily.plist.template  # launchd template (filled in by setup)
├── MAC_SETUP.md                  # detailed Mac setup & scheduling
├── data/
│   ├── master_resume.txt         # YOUR resume — edit this
│   ├── personal_info.json        # YOUR name, email, links — edit this
│   └── gap_activities.json       # YOUR real activities during gaps — edit this
├── outputs/                      # generated files land here
│   ├── applications.xlsx         # the tracker
│   ├── resumes/                  # tailored resumes per job (.docx)
│   └── cover_letters/            # cover letters per job (.docx)
└── src/
    ├── claude_client.py          # Anthropic SDK wrapper
    ├── job_fetcher.py            # RemoteOK + Adzuna fetchers and filters
    ├── ats_optimizer.py          # ATS keyword extraction + format rules
    ├── gap_analyzer.py           # gap detection + reframing
    ├── resume_tailor.py          # recruiter-persona resume rewriting
    ├── cover_letter.py           # cover letter decision + generation
    ├── excel_tracker.py          # appends rows to applications.xlsx
    └── agent.py                  # orchestrator
```

---

## Setup on Mac (recommended path)

```bash
cd job-agent
chmod +x setup_mac.sh
./setup_mac.sh
```

The script installs everything, sets up the venv, and offers to schedule a daily run via `launchd`. See [MAC_SETUP.md](MAC_SETUP.md) for full Mac-specific details and troubleshooting.

After setup:

1. Edit `.env` and paste your Anthropic API key (https://console.anthropic.com)
2. Replace `data/master_resume.txt` with your real resume in plain text
3. Replace `data/personal_info.json` with your real details
4. Run `python main.py analyze-gaps` to detect any gaps in your timeline → fill in `data/gap_activities.json` with **real** activities from those periods
5. Tune `config.yaml` (keywords, locations, model)

Then run it:

```bash
source venv/bin/activate
python main.py
```

## Setup on Linux/Windows

Same as Mac, just skip the script and do it manually:

```bash
python3 -m venv venv
source venv/bin/activate         # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # Windows: copy .env.example .env
# edit .env, data/, config.yaml
python main.py
```

---

## Commands

```bash
python main.py                    # daily run
python main.py analyze-gaps       # detect gaps in master_resume.txt and
                                  # write data/gap_activities.suggested.json
python main.py --help
```

---

## How the AI parts work

### Recruiter persona

The system prompt for resume tailoring puts Claude in the role of a senior technical recruiter with 15+ years placing candidates. It's primed on the rules that actually matter — ATS literal matching, the 6-second scan, achievement bullets over responsibility bullets, and the things recruiters mentally flag (vague language, irrelevant experience, fluff adjectives, unexplained gaps).

### ATS optimisation

For each job, Claude first extracts a structured keyword list from the description — must-haves and nice-to-haves, hard skills and tools rather than fluff like "passionate". The tailoring prompt then tells Claude to use those exact keywords (not synonyms — ATS scoring is literal) wherever the candidate genuinely has matching experience.

The output also follows ATS-safe formatting rules: standard section headers, no tables/columns/text-boxes, simple bullets, consistent dates, acronyms spelled out on first use. The `.docx` generator avoids Word's auto-styled headings (some older parsers handle them inconsistently) and uses Calibri 11.

### Employment-gap reframing

You maintain `data/gap_activities.json` with the real things you did during each gap — courses, freelance, projects, sabbatical, caregiving, study, etc. The tailoring prompt asks Claude to weave these into the resume professionally so a recruiter sees a productive period rather than a blank stretch.

To find your gaps: `python main.py analyze-gaps`. It reads your master resume, finds gaps of 3+ months, and writes a starter `gap_activities.suggested.json` for you to fill in and save as `gap_activities.json`.

**Important — what the agent will NOT do:** invent fake employment, employers, certifications, or dates. Background checks and reference calls catch fabrications and cost you the offer or the job. The agent only reframes truth.

### Cover letter

Two-step: a cheap classification call decides whether the posting actually warrants a letter (explicit request, smaller company, non-technical role, etc.). If yes, a second call writes a 250–350 word tailored letter that draws on your resume and may briefly address a recent gap using your real activities. Set `cover_letter.mode` in `config.yaml` to `always`, `when_required`, or `never`.

---

## Cost

Per job processed, with `claude-sonnet-4-6`:

- ATS keyword extraction: 1 small call
- Resume tailor: 1 call (~3-4k input, 1-2k output)
- Cover letter check: 1 small call
- Cover letter write (if needed): 1 call (similar to tailor)

A typical run of 10 jobs is well under US$1 at Sonnet pricing. Switch to `claude-haiku-4-5-20251001` in `config.yaml` for ~5× cheaper at slightly lower quality, or `claude-opus-4-7` for top quality at ~5× the cost.

---

## Adding more job sources

Each fetcher in `src/job_fetcher.py` returns a list of dicts with this shape:

```python
{
    "source": "...", "id": "...", "title": "...", "company": "...",
    "location": "...", "url": "...", "description": "...", "posted_at": "..."
}
```

To add a source: write a `fetch_<source>()` function returning that shape, add a section under `sources:` in `config.yaml`, and wire it into `fetch_all()`.

Free options: Adzuna (already wired), The Muse API (no auth), Greenhouse / Lever public boards (many companies expose JSON endpoints).

---

## Notes on responsible use

- **The agent does not auto-submit.** Always review.
- **Truthfulness is non-negotiable.** The recruiter-persona system prompt explicitly forbids fabricating experience, dates, employers, certifications, or metrics. The gap-reframing module reframes real activities only. Skim each generated resume and check the gap content matches what you actually told it.
- **Respect ToS** of any job board you fetch from. RemoteOK's public endpoint is fine for personal use; commercial use or high-frequency polling may need permission.
- **Apply thoughtfully, not more.** The point of the agent is to apply to *more relevant* jobs with *more tailored* applications — not to mass-blast companies you don't care about.
