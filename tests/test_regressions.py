"""Regression tests: OCR cleanup keeps code, empty OCR never passes, verifier audits <pre>/<code>."""

from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent


def _load(name: str, rel: str):
    spec = importlib.util.spec_from_file_location(name, SKILL_DIR / rel)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ocr = _load("ocr_pdf", "scripts/ocr_pdf.py")
builder = _load("build_guide", "scripts/build_guide.py")
verifier = _load("verify_html_quiz", "scripts/verify_html_quiz.py")
EXAMPLE = SKILL_DIR / "examples" / "cs_acid_transactions.slots.txt"


class CleanTextKeepsCode(unittest.TestCase):
    def test_code_lines_survive(self) -> None:
        code = "if (a || b) {\n  x();\n}\n}\n}\nreturn;\nreturn;\nreturn;\n-- comentario SQL\ncat f | grep x\n"
        out = ocr.clean_text(code)
        self.assertIn("if (a || b) {", out)
        self.assertEqual(out.count("}"), 3)  # three standalone "}" lines kept
        self.assertEqual(out.count("return;"), 3)
        self.assertIn("-- comentario SQL", out)
        self.assertIn("cat f | grep x", out)

    def test_markdown_tables_are_flattened(self) -> None:
        out = ocr.clean_text("| Nom | Edat |\n|---|:--:|\n| Anna | 20 |\n")
        self.assertIn("Nom Edat", out)
        self.assertIn("Anna 20", out)
        self.assertNotIn("|", out)
        self.assertNotIn("---", out)


class EmptyOcrIsNotSuccess(unittest.TestCase):
    def test_page_markers_are_not_words(self) -> None:
        self.assertEqual(ocr.word_count("\n<!-- page 1 -->\n\n<!-- page 2 -->\n"), 0)

    def test_marker_only_backend_falls_through(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            pdf = Path(tmp) / "f.pdf"
            pdf.write_bytes(b"%PDF-1.4 /Type /Page")
            orig = ocr.try_markitdown, ocr.OCR_BACKENDS
            try:
                ocr.try_markitdown = lambda p: None
                ocr.OCR_BACKENDS = [("empty", lambda p, l: "\n<!-- page 1 -->\n"), ("good", lambda p, l: "text real " * 5)]
                self.assertEqual(ocr.convert(pdf, "es", False, 50)[0], "good")
            finally:
                ocr.try_markitdown, ocr.OCR_BACKENDS = orig


class VerifierAuditsCodeBlocks(unittest.TestCase):
    def _verify(self, payload: str) -> dict:
        base = EXAMPLE.read_text(encoding="utf-8")
        marker = "<!-- @slot xuleta -->\n"
        self.assertIn(marker, base)
        with tempfile.TemporaryDirectory() as tmp:
            slots, out = Path(tmp) / "x.slots.txt", Path(tmp) / "x.html"
            slots.write_text(base.replace(marker, marker + payload + "\n"), encoding="utf-8")
            builder.build(slots, out, quiet=True)
            return verifier.verify_html_file(out, min_questions=12, strict_guide=True, min_per_level=4)

    def test_escaped_code_sample_passes(self) -> None:
        rep = self._verify("<pre><code>&lt;img src=x onerror=alert(1)&gt; https://x.com/a.js</code></pre>")
        self.assertTrue(rep["ok"], rep["errors"])

    def test_live_handler_inside_code_fails(self) -> None:
        rep = self._verify('<pre><code><img src="x" onerror="alert(1)"></code></pre>')
        self.assertFalse(rep["ok"])

    def test_external_script_inside_pre_fails(self) -> None:
        rep = self._verify('<pre><script src="https://evil.example/a.js"></script></pre>')
        self.assertFalse(rep["ok"])


class LanguageAndTemplate(unittest.TestCase):
    def test_bcp47_lang_uses_base_language_ui(self) -> None:
        for tag in ("es-ES", "ca_ES", "PT-br"):
            self.assertIs(builder.ui_defaults_for(tag), builder.UI_DEFAULTS[tag[:2].lower()])
        self.assertIs(builder.ui_defaults_for("xx-YY"), builder.UI_DEFAULTS["en"])

    def test_template_has_offline_csp(self) -> None:
        tpl = (SKILL_DIR / "assets" / "template.html").read_text(encoding="utf-8")
        self.assertIn("Content-Security-Policy", tpl)
        self.assertIn("default-src 'none'", tpl)
        self.assertIn("connect-src 'none'", tpl)


class AutoBalance(unittest.TestCase):
    def _quiz(self, n: int = 12) -> list:
        return [{"id": f"q{i}", "level": i % 3 + 1, "q": f"Question {i}?",
                 "options": [f"Right {i}", f"Wrong a{i}", f"Wrong b{i}", f"Wrong c{i}"],
                 "correct": 0, "why": "Rule proving it. Why the distractor fails."} for i in range(n)]

    def test_all_a_quiz_passes_after_balance(self) -> None:
        quiz = self._quiz()
        self.assertFalse(verifier.audit_quiz(quiz, min_questions=12)["ok"])
        builder.balance_correct_positions(quiz)
        rep = verifier.audit_quiz(quiz, min_questions=12)
        self.assertTrue(rep["ok"], rep["errors"])
        for q in quiz:  # same right answer, only its position moved
            self.assertTrue(q["options"][q["correct"]].startswith("Right"))

    def test_balance_is_idempotent(self) -> None:
        quiz = self._quiz()
        builder.balance_correct_positions(quiz)
        self.assertEqual(builder.balance_correct_positions(quiz), 0)

    def test_two_and_three_option_questions(self) -> None:
        quiz = [{"id": f"q{i}", "level": 1, "q": "?", "options": ["x", "y", "z"][: 2 + i % 2],
                 "correct": 0, "why": "w"} for i in range(6)]
        builder.balance_correct_positions(quiz)
        for q in quiz:
            self.assertEqual(q["options"][q["correct"]], "x")


if __name__ == "__main__":
    unittest.main()
