"""
Job Agent — entry point.

Usage:
    python main.py                  # daily run: fetch, tailor, generate, log
    python main.py analyze-gaps     # detect gaps in master resume, write template
"""

from __future__ import annotations

import sys
from pathlib import Path

from dotenv import load_dotenv


def main() -> None:
    project_root = Path(__file__).resolve().parent
    load_dotenv(project_root / ".env")

    args = sys.argv[1:]

    if args and args[0] == "analyze-gaps":
        from src.gap_analyzer import analyze_gaps_cli
        analyze_gaps_cli(project_root)
        return

    if args and args[0] in ("-h", "--help", "help"):
        print(__doc__)
        return

    from src.agent import run
    run(project_root)


if __name__ == "__main__":
    main()
