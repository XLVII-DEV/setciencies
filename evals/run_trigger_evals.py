#!/usr/bin/env python3
"""
Does a model load the skill when it should, and only then? Runs evals/trigger_evals.json for real.

    python3 evals/run_trigger_evals.py                        # every case once
    python3 evals/run_trigger_evals.py --runs 3 --model haiku
    python3 evals/run_trigger_evals.py --only PDF             # cases whose query contains the text

Each query goes to `claude -p` in an empty temporary project whose only project skill is SKILL.md: user settings,
CLAUDE.md, plugins and MCP servers are left out, so the description alone decides. The process is stopped as soon
as the skill is called. Needs the `claude` CLI signed in and spends some of your plan. Exit code 1 on any miss.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Dict, List, Tuple

SKILL_DIR = Path(__file__).resolve().parent.parent
CASES = SKILL_DIR / "evals" / "trigger_evals.json"
SKILL = "setciencies"
TIMEOUT = 180


def run_case(query: str, model: str, max_turns: int) -> Tuple[str, str]:
    """Return ("yes" | "no" | "error", detail). "no" is only reported when the run finished on its own."""
    cmd = ["claude", "-p", "--model", model, "--output-format", "stream-json", "--verbose",
           "--max-turns", str(max_turns), "--setting-sources", "project", "--strict-mcp-config",
           "--tools", "Skill,Read,Glob,Grep,Write,AskUserQuestion", "--no-session-persistence"]
    with tempfile.TemporaryDirectory() as tmp:
        skill = Path(tmp) / ".claude" / "skills" / SKILL
        skill.mkdir(parents=True)
        shutil.copy(SKILL_DIR / "SKILL.md", skill / "SKILL.md")
        with tempfile.TemporaryFile("w+", encoding="utf-8") as err:
            proc = subprocess.Popen(cmd, cwd=tmp, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=err,
                                    text=True, encoding="utf-8")
            assert proc.stdin and proc.stdout
            timer = threading.Timer(TIMEOUT, proc.kill)
            timer.start()
            listed, used, result = False, [], None
            try:
                proc.stdin.write(query)
                proc.stdin.close()
                for line in proc.stdout:
                    try:
                        event = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    if event.get("type") == "system" and event.get("subtype") == "init":
                        listed = SKILL in event.get("skills", [])
                    if event.get("type") == "result":
                        result = event
                    if event.get("type") != "assistant":
                        continue
                    for block in event["message"].get("content", []):
                        if block.get("type") != "tool_use":
                            continue
                        used.append(block["name"])
                        if block["name"] == "Skill" and SKILL in str(block["input"].get("skill", "")):
                            return "yes", ""
            finally:
                timer.cancel()
                proc.kill()
                proc.wait()
                proc.stdout.close()
            err.seek(0)
            stderr = err.read().strip()[:200]
    if not listed:
        return "error", f"the skill was not offered to the model {stderr}"
    if result is None:
        return "error", f"stopped before finishing (timeout {TIMEOUT}s?) {stderr}"
    if result.get("is_error") and result.get("subtype") != "error_max_turns":
        return "error", str(result.get("result") or result.get("subtype"))[:200]
    return "no", f"tools: {', '.join(used) or 'none'}"


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Run the trigger evals against a real model through the claude CLI.")
    ap.add_argument("--model", default="sonnet", help="model alias or id (default: sonnet)")
    ap.add_argument("--runs", type=int, default=1, help="repetitions per case (default: 1)")
    ap.add_argument("--max-turns", type=int, default=3)
    ap.add_argument("--jobs", type=int, default=4, help="parallel requests (default: 4)")
    ap.add_argument("--only", help="run only the cases whose query contains this text")
    args = ap.parse_args()
    if not shutil.which("claude"):
        raise SystemExit("The `claude` CLI is not installed or not on PATH.")
    cases: List[Dict] = [c for c in json.loads(CASES.read_text(encoding="utf-8"))
                         if not args.only or args.only.lower() in c["query"].lower()]
    with ThreadPoolExecutor(args.jobs) as pool:
        futures = [[pool.submit(run_case, c["query"], args.model, args.max_turns) for _ in range(args.runs)] for c in cases]
        outcomes = [[f.result() for f in row] for row in futures]
    missed = errors = 0
    for case, row in zip(cases, outcomes):
        want = "yes" if case["should_trigger"] else "no"
        bad = [r for r in row if r[0] not in (want, "error")]
        err = [r for r in row if r[0] == "error"]
        missed += len(bad)
        errors += len(err)
        label = "ERROR" if err else "MISS" if bad else "ok"
        print(f"[{label:>5}] want={want:<3} hit={sum(r[0] == want for r in row)}/{len(row)}  {case['query'][:110]}")
        for detail in sorted({r[1] for r in bad + err if r[1]}):
            print(f"          {detail}")
    total = len(cases) * args.runs
    print(f"{total - missed - errors}/{total} as expected, {missed} missed, {errors} errors ({args.model})")
    return 1 if missed or errors else 0


if __name__ == "__main__":
    sys.exit(main())
