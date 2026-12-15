#!/usr/bin/env python3
"""
Real token cost of the files an agent reads or writes with this skill (not characters / 3.5).

    python3 evals/measure_tokens.py                      # skill files, one example and its compiled HTML
    python3 evals/measure_tokens.py notes.md guide.html  # any other text files
    python3 evals/measure_tokens.py --model haiku FILE

Standard library only. The count comes from the `usage` that Claude Code reports for a one-word prompt with and
without the file, so it needs the `claude` CLI signed in, spends a little of your plan (about the size of the
files) and sends the files to Anthropic. Counts are for the chosen model: each one has its own tokenizer.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import List

SKILL_DIR = Path(__file__).resolve().parent.parent
DEFAULT_FILES = (
    "SKILL.md",
    "references/html-study-architecture.md",
    "references/activities-architecture.md",
    "references/source-ingestion.md",
    "examples/cs_acid_transactions.slots.txt",
    "examples/cs_acid_activities.slots.txt",
    "docs/demos/acid.html",
)
PROMPT = "Reply only: ok"


def prompt_tokens(text: str, model: str) -> int:
    """Input tokens Claude Code reports for one request with `text` as the prompt (cached or not)."""
    cmd = ["claude", "-p", "--model", model, "--output-format", "json", "--tools", "", "--strict-mcp-config",
           "--setting-sources", "", "--system-prompt", "You reply with one word.", "--no-session-persistence"]
    with tempfile.TemporaryDirectory() as cwd:  # outside any project: no CLAUDE.md in the count
        res = subprocess.run(cmd, input=text, capture_output=True, text=True, encoding="utf-8", cwd=cwd, timeout=300)
    try:
        data = json.loads(res.stdout)
        if data.get("is_error") or data.get("num_turns", 1) != 1:
            raise ValueError(str(data.get("result")))
        usage = data["usage"]
    except (ValueError, KeyError) as exc:
        raise SystemExit(f"claude -p failed (exit {res.returncode}): {exc} {res.stderr.strip()[:300]}")
    return sum(int(usage.get(k) or 0) for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Measure the real token count of text files with the claude CLI.")
    ap.add_argument("files", nargs="*", type=Path)
    ap.add_argument("--model", default="sonnet", help="model alias or id (default: sonnet)")
    args = ap.parse_args()
    if not shutil.which("claude"):
        raise SystemExit("The `claude` CLI is not installed or not on PATH.")
    files: List[Path] = args.files or [SKILL_DIR / f for f in DEFAULT_FILES]
    base = prompt_tokens(PROMPT, args.model)
    print(f"{'tokens':>8} {'chars':>8} {'chars/token':>12}  file ({args.model})")
    for path in files:
        text = path.read_text(encoding="utf-8")
        tokens = prompt_tokens(f"{PROMPT}\n\n{text}", args.model) - base
        print(f"{tokens:>8} {len(text):>8} {len(text) / max(tokens, 1):>12.2f}  {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
