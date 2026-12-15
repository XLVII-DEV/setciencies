#!/usr/bin/env python3
"""
Quality eval for study guides: what the build does not enforce but a good guide must have.

    python3 evals/quality_eval.py                                   # every case in evals/quality/
    python3 evals/quality_eval.py guide.slots.txt --sources src/    # any other guide (e.g. fresh model output)

Compiles with build_guide.py + --strict-guide (and --sources), then checks that questions are grounded and
linked to theory, that each `why` teaches something, and that theory cards follow the 4-move structure.
The checks are lexical: they catch regressions, not a subtly wrong explanation. Exit code 1 on any issue.
"""

from __future__ import annotations

import argparse
import difflib
import importlib.util
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional

SKILL_DIR = Path(__file__).resolve().parent.parent
CASES = SKILL_DIR / "evals" / "quality"


def _load_builder() -> Any:
    spec = importlib.util.spec_from_file_location("build_guide_eval", SKILL_DIR / "scripts" / "build_guide.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


builder = _load_builder()

_LETTER_RE = re.compile(
    r"\b(?:option|answer|opci[oó]n?|respuesta|resposta|r[ée]ponse|antwort|op[cç][aã]o|opzione|risposta)\s+[A-D]\b",
    re.IGNORECASE)
_MECHANISM_RE = re.compile(r'<(?:svg|table|pre|math)\b|class="[^"]*\bstep-trace\b', re.IGNORECASE)
_CONTRAST_RE = re.compile(r'class="[^"]*\b(?:compare-grid|trap)\b', re.IGNORECASE)


def _stems(text: str) -> set:
    """Crude language-agnostic stems: first 5 letters of every word of 5+ letters."""
    return {w[:5] for w in builder.normalize_for_match(text).split() if len(w) >= 5}


def audit_questions(quiz: List[Dict[str, Any]], grounded: bool) -> List[str]:
    issues: List[str] = []
    for q in quiz:
        qid, why = q["id"], str(q["why"])
        right = str(q["options"][q["correct"]])
        for field in ("ref", "src") + (("quote",) if grounded else ()):
            if not str(q.get(field) or "").strip():
                issues.append(f"{qid}: no '{field}'")
        if len(re.findall(r"[.!?…](?:\s|$)", why)) < 2:
            issues.append(f"{qid}: 'why' has one sentence (needs the rule and why the distractor misleads)")
        norm_why, norm_right = builder.normalize_for_match(why), builder.normalize_for_match(right)
        if difflib.SequenceMatcher(None, norm_why, norm_right).ratio() >= 0.75:
            issues.append(f"{qid}: 'why' only restates the correct option")
        if _LETTER_RE.search(why):
            issues.append(f"{qid}: 'why' names an option letter (letters are shuffled)")
        if q.get("quote") and not _stems(q["quote"]) & _stems(f"{q['q']} {right} {why}"):
            issues.append(f"{qid}: the quote shares no key word with the question, so it does not support it")
    quotes = [builder.normalize_for_match(q["quote"]) for q in quiz if q.get("quote")]
    for quote in sorted(set(quotes)):
        if len(quotes) >= 4 and quotes.count(quote) > len(quotes) / 2:
            issues.append(f"one quote backs {quotes.count(quote)} of {len(quotes)} questions: \"{quote[:50]}\"")
    return issues


def audit_cards(theory: str, practice: str, quiz: List[Dict[str, Any]]) -> List[str]:
    issues: List[str] = []
    for m in re.finditer(r'<section\b[^>]*\bid="([^"]+)"[^>]*>(.*?)</section>', theory, re.DOTALL | re.IGNORECASE):
        cid, body = m.groups()
        mech = _MECHANISM_RE.search(body)
        if not mech:
            issues.append(f"{cid}: no mechanism (diagram, step-trace, table, code or formula)")
        elif not re.search(r"<p\b", body[:mech.start()], re.IGNORECASE):
            issues.append(f"{cid}: starts with the mechanism, not with the intuition")
        if not _CONTRAST_RE.search(body):
            issues.append(f"{cid}: no contrast (compare-grid or callout trap)")
        if "key-takeaway" not in body:
            issues.append(f"{cid}: no key-takeaway")
        if not any(q.get("ref") == cid for q in quiz):
            issues.append(f"{cid}: no question tests this card")
        if not re.search(rf'data-ref="{re.escape(cid)}"', practice):
            issues.append(f"{cid}: no exercise practises this card")
    return issues


def evaluate(slots_path: Path, sources: Optional[Path], min_questions: int = 6) -> List[str]:
    """Return the list of issues ([] = the guide is good)."""
    slots = builder.parse_slots(slots_path.read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory() as tmp:
        cmd = [sys.executable, str(SKILL_DIR / "scripts" / "build_guide.py"), str(slots_path),
               "-o", str(Path(tmp) / "guide.html"), "--min-questions", str(min_questions)]
        if sources:
            cmd += ["--sources", str(sources)]
        res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
    if res.returncode != 0:
        return [f"build: {ln.strip()}" for ln in (res.stdout + res.stderr).splitlines() if ln.strip()]
    quiz = json.loads(slots["quiz"])
    return audit_questions(quiz, grounded=sources is not None) + audit_cards(slots["teoria"], slots["practica"], quiz)


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Quality eval for study guides (grounding, whys, card structure).")
    ap.add_argument("slots", nargs="*", type=Path, help="slots files (default: every case in evals/quality/)")
    ap.add_argument("--sources", type=Path, help="converted course material for the given slots files")
    ap.add_argument("--min-questions", type=int, default=6)
    args = ap.parse_args()
    jobs = [(p, args.sources) for p in args.slots] or [(p, p.parent / "source.md") for p in sorted(CASES.glob("*/guide.slots.txt"))]
    failed = 0
    for path, src in jobs:
        issues = evaluate(path, src, args.min_questions)
        failed += bool(issues)
        print(f"[{'FAIL' if issues else 'PASS'}] {path}")
        for issue in issues:
            print(f"    - {issue}")
    print(f"{len(jobs) - failed}/{len(jobs)} guides pass")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
