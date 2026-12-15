"""F7 · quality evals: one grounded guide per language passes, and each kind of regression is caught."""

from __future__ import annotations

import importlib.util
import json
import re
import tempfile
import unittest
from pathlib import Path
from typing import Callable, List

SKILL_DIR = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("quality_eval", SKILL_DIR / "evals" / "quality_eval.py")
quality = importlib.util.module_from_spec(spec)
spec.loader.exec_module(quality)
CASE = quality.CASES / "en"


class QualityEvals(unittest.TestCase):
    def test_every_ui_language_has_a_passing_grounded_guide(self) -> None:
        langs = sorted(p.parent.name for p in quality.CASES.glob("*/guide.slots.txt"))
        self.assertEqual(langs, sorted(quality.builder.UI_DEFAULTS))
        for lang in langs:
            with self.subTest(lang=lang):
                folder = quality.CASES / lang
                self.assertEqual(quality.evaluate(folder / "guide.slots.txt", folder / "source.md"), [])

    def test_published_examples_follow_the_rules_the_skill_teaches(self) -> None:
        for path in sorted((SKILL_DIR / "examples").glob("*.slots.txt")):
            if "@slot quiz" not in path.read_text(encoding="utf-8"):
                continue  # activities sheet
            with self.subTest(path=path.name):
                self.assertEqual(quality.evaluate(path, None), [])

    def _issues(self, change: Callable[[str], str]) -> List[str]:
        src = (CASE / "guide.slots.txt").read_text(encoding="utf-8")
        bad = change(src)
        self.assertNotEqual(src, bad, "the mutation changed nothing")
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "bad.slots.txt"
            path.write_text(bad, encoding="utf-8")
            return quality.evaluate(path, CASE / "source.md")

    @staticmethod
    def _edit_question(**changes: object) -> Callable[[str], str]:
        def change(src: str) -> str:
            head, rest = src.split("<!-- @slot quiz -->")
            body, tail = rest.split("<!-- @slot cheat-sheet -->")
            quiz = json.loads(body)
            for key, value in changes.items():
                if value is None:
                    quiz[0].pop(key)
                else:
                    quiz[0][key] = value
            return f"{head}<!-- @slot quiz -->\n{json.dumps(quiz)}\n\n<!-- @slot cheat-sheet -->{tail}"
        return change

    def test_question_regressions_are_caught(self) -> None:
        other = "A backup that has never been restored in a test cannot be trusted."
        cases = {
            "not found in sources": {"quote": "The 3-2-1 rule was invented by a famous photographer."},
            "no 'quote'": {"quote": None},
            "no 'ref'": {"ref": None},
            "one sentence": {"why": "The last digit is the copy that is kept off site, far from the office."},
            "only restates": {"why": "One copy. Off site."},
            "names an option letter": {"why": "The last digit is the off site copy. Option B describes frequency instead."},
            "shares no key word": {"q": "What is 1?", "why": "It is the off site one. It is not a daily one, as it may seem.", "quote": other},
        }
        for expected, changes in cases.items():
            with self.subTest(expected=expected):
                issues = self._issues(self._edit_question(**changes))
                self.assertTrue(any(expected in i for i in issues), issues)

    def test_card_regressions_are_caught(self) -> None:
        cut = lambda pattern: lambda src: re.sub(pattern, "", src, count=1, flags=re.DOTALL)
        cases = {
            "no mechanism": cut(r'<ol class="step-trace">.*?</ol>'),
            "no contrast": cut(r'<div class="compare-grid">.*?</div>\n  </div>'),
            "no key-takeaway": cut(r'  <div class="key-takeaway">.*?</div>\n'),
            "not with the intuition": cut(r"(?<=</span>)\n  <p>.*?</p>"),
            "no exercise practises": cut(r' data-ref="t-backup"'),
        }
        for expected, change in cases.items():
            with self.subTest(expected=expected):
                issues = self._issues(change)
                self.assertTrue(any(expected in i for i in issues), issues)


class TriggerEvals(unittest.TestCase):
    def test_cases_are_well_formed_and_balanced(self) -> None:
        cases = json.loads((SKILL_DIR / "evals" / "trigger_evals.json").read_text(encoding="utf-8"))
        self.assertTrue(all(set(c) == {"query", "should_trigger"} and isinstance(c["should_trigger"], bool) for c in cases))
        self.assertEqual(len({c["query"] for c in cases}), len(cases), "duplicate query")
        positive = sum(c["should_trigger"] for c in cases)
        self.assertTrue(0.4 <= positive / len(cases) <= 0.6, f"{positive}/{len(cases)} positive")


if __name__ == "__main__":
    unittest.main()
