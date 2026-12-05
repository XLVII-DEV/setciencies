"""Regression tests: OCR cleanup keeps code, empty OCR never passes, verifier audits <pre>/<code>."""

from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import sys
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


class SlotAudit(unittest.TestCase):
    """build() must reject slot content that would silently break the guide or --extract."""

    def _build(self, old: str, new: str, count: int = 1) -> str:
        base = EXAMPLE.read_text(encoding="utf-8")
        self.assertIn(old, base)
        with tempfile.TemporaryDirectory() as tmp:
            slots, out = Path(tmp) / "x.slots.txt", Path(tmp) / "x.html"
            slots.write_text(base.replace(old, new, count), encoding="utf-8")
            builder.build(slots, out, quiet=True)
            return out.read_text(encoding="utf-8")

    def _fails(self, old: str, new: str, needle: str) -> None:
        with self.assertRaises(SystemExit) as cm:
            self._build(old, new)
        self.assertIn(needle, str(cm.exception))

    XULETA = "<!-- @slot xuleta -->\n"

    def test_reserved_template_id_fails(self) -> None:
        self._fails('id="t-isolation"', 'id="sidebar"', "reserved")

    def test_duplicate_id_across_slots_fails(self) -> None:
        self._fails(self.XULETA, self.XULETA + '<p id="t-lifecycle">x</p>\n', "duplicate id")

    def test_unclosed_div_fails(self) -> None:
        self._fails(self.XULETA, self.XULETA + "<div><p>open\n", "never closed")

    def test_stray_closing_tag_fails(self) -> None:
        self._fails(self.XULETA, self.XULETA + "</div>\n", "closes nothing")

    def test_slot_marker_in_content_fails(self) -> None:
        self._fails(self.XULETA, self.XULETA + "<p><!-- @slot-end:xuleta --></p>\n", "@slot")

    def test_unsafe_storage_key_fails(self) -> None:
        base = EXAMPLE.read_text(encoding="utf-8")
        key = re.search(r'"storageKey"\s*:\s*"([^"]+)"', base)
        self.assertIsNotNone(key)
        self._fails(key.group(0), '"storageKey": "a b<script>"', "storageKey")

    def test_optional_end_tags_and_svg_self_closing_pass(self) -> None:
        html_out = self._build(self.XULETA, self.XULETA +
                               '<ul><li>a<li>b</ul><table><tr><td>1<td>2</table>'
                               '<svg viewBox="0 0 1 1"><rect width="1" height="1" style="fill:var(--ink)"/></svg><br>\n')
        self.assertIn("<li>a<li>b</ul>", html_out)

    def test_traceability_and_near_duplicate_warnings(self) -> None:
        slots = builder.parse_slots(EXAMPLE.read_text(encoding="utf-8"))
        quiz = json.loads(slots["quiz"])
        clean_err, clean_warn = builder.audit_slots(slots, {}, quiz)
        self.assertEqual((clean_err, clean_warn), ([], []))
        quiz[0].pop("src", None)
        quiz[1]["q"] = quiz[2]["q"] + "?"
        slots["teoria"] = slots["teoria"].replace('class="src-tag"', 'class="tag"')
        _, warns = builder.audit_slots(slots, {}, quiz)
        text = "\n".join(warns)
        self.assertIn("without 'src'", text)
        self.assertIn("near-duplicates", text)
        self.assertIn("has no <span class=\"src-tag\">", text)

    def test_extract_round_trip_still_lossless(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            a, b, s = Path(tmp) / "a.html", Path(tmp) / "b.html", Path(tmp) / "s.txt"
            builder.build(EXAMPLE, a, quiet=True)
            builder.extract_slots_from_html(a, s)
            builder.build(s, b, quiet=True)
            self.assertEqual(a.read_text(encoding="utf-8"), b.read_text(encoding="utf-8"))


class QuoteGrounding(unittest.TestCase):
    """Quotes must be literal excerpts of --sources; formatting differences must not matter."""

    SOURCE = ("# Tema 3\nUna transacció és una unitat de treball atòmica: o s'executen totes les "
              "operacions o no se n'executa cap.\nEl nivell READ COMMITTED evita les lectures brutes, "
              "però permet lectures no repetibles quan una altra transac-\nció confirma canvis.\n")

    def _audit(self, quotes: list, card_quote: str | None = None, sources: bool = True):
        slots = builder.parse_slots(EXAMPLE.read_text(encoding="utf-8"))
        quiz = json.loads(slots["quiz"])
        for q, quote in zip(quiz, quotes):
            q["quote"] = quote
        if card_quote is not None:
            slots["teoria"] = slots["teoria"].replace('class="src-tag"', f'class="src-tag" data-quote="{card_quote}"', 1)
        if not sources:
            return builder.audit_quotes(slots, quiz, None)
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "tema3.md").write_text(self.SOURCE, encoding="utf-8")
            (Path(tmp) / "ignored.pdf").write_bytes(b"%PDF")
            return builder.audit_quotes(slots, quiz, builder.load_sources([Path(tmp)]))

    def test_literal_quote_passes_despite_case_accents_punctuation(self) -> None:
        errs, _ = self._audit(["UNA TRANSACCIO es una unitat de treball atomica, o s’executen totes les operacions"])
        self.assertEqual(errs, [])

    def test_ocr_hyphenation_and_line_breaks_match(self) -> None:
        errs, _ = self._audit(["quan una altra transacció confirma canvis"])
        self.assertEqual(errs, [])

    def test_ellipsis_fragments_must_appear_in_order(self) -> None:
        ok, _ = self._audit(["El nivell READ COMMITTED evita les lectures brutes … permet lectures no repetibles"])
        self.assertEqual(ok, [])
        bad, _ = self._audit(["permet lectures no repetibles … El nivell READ COMMITTED evita"])
        self.assertTrue(bad and "not found" in bad[0])

    def test_invented_quote_fails(self) -> None:
        errs, _ = self._audit(["READ COMMITTED evita les lectures fantasma en totes les bases de dades"])
        self.assertEqual(len(errs), 1)
        self.assertIn("not found in sources", errs[0])

    def test_short_quote_fails(self) -> None:
        errs, _ = self._audit(["unitat de treball"])
        self.assertIn("too short", errs[0])

    def test_card_data_quote_is_checked(self) -> None:
        errs, _ = self._audit([], card_quote="una unitat de treball inventada per l'agent")
        self.assertIn("theory src-tag", errs[0])
        ok, _ = self._audit([], card_quote="o s'executen totes les operacions o no se n'executa cap")
        self.assertEqual(ok, [])

    def test_without_sources_only_warns(self) -> None:
        errs, warns = self._audit(["anything at all that was never in a source"], sources=False)
        self.assertEqual(errs, [])
        self.assertIn("--sources", warns[0])

    def test_missing_quotes_warn_when_sources_given(self) -> None:
        _, warns = self._audit(["una unitat de treball atòmica"])
        self.assertTrue(any("without 'quote'" in w for w in warns))

    def test_cli_build_fails_and_keeps_quote_through_extract(self) -> None:
        base = EXAMPLE.read_text(encoding="utf-8")
        slots = builder.parse_slots(base)
        quiz = json.loads(slots["quiz"])
        quiz[0]["quote"] = "una unitat de treball atòmica: o s'executen totes"
        content = base.replace(slots["quiz"], json.dumps(quiz, ensure_ascii=False))
        script = SKILL_DIR / "scripts" / "build_guide.py"
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            (t / "src.md").write_text(self.SOURCE, encoding="utf-8")
            (t / "g.slots.txt").write_text(content, encoding="utf-8")
            ok = subprocess.run([sys.executable, str(script), str(t / "g.slots.txt"), "-o", str(t / "g.html"),
                                 "--sources", str(t / "src.md")], capture_output=True, text=True)
            self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
            builder.extract_slots_from_html(t / "g.html", t / "back.txt")
            self.assertIn("una unitat de treball atòmica", (t / "back.txt").read_text(encoding="utf-8"))

            (t / "bad.slots.txt").write_text(content.replace("una unitat de treball atòmica: o s'executen totes",
                                                             "una unitat de treball que mai apareix al tema"), encoding="utf-8")
            bad = subprocess.run([sys.executable, str(script), str(t / "bad.slots.txt"), "-o", str(t / "bad.html"),
                                  "--sources", str(t)], capture_output=True, text=True)
            self.assertNotEqual(bad.returncode, 0)
            self.assertIn("not found in sources", bad.stdout + bad.stderr)
            self.assertFalse((t / "bad.html").exists())


class TheoryButtonBelowActivity(unittest.TestCase):
    def test_every_language_has_back_label(self) -> None:
        for lang, ui in builder.UI_DEFAULTS.items():
            self.assertTrue(ui.get("backToActivity"), lang)
            self.assertTrue(ui.get("goTheory"), lang)

    def test_template_renders_ref_row_below_exercise(self) -> None:
        tpl = (SKILL_DIR / "assets" / "template.html").read_text(encoding="utf-8")
        self.assertIn("ex.append(el('div', { className: 'ex-ref' }, refBtn))", tpl)
        self.assertIn("UI.backToActivity", tpl)
        self.assertRegex(tpl, r"\.ref-back, \.no-print \{ display: none")

    def test_compiled_guide_passes_strict_verifier(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "g.html"
            builder.build(EXAMPLE, out, quiet=True)
            self.assertIn('"backToActivity"', out.read_text(encoding="utf-8"))
            rep = verifier.verify_html_file(out, min_questions=12, strict_guide=True, min_per_level=4)
            self.assertTrue(rep["ok"], rep["errors"])

    def test_balance_per_level_with_interleaved_levels(self) -> None:
        for pattern in ([1, 2, 3, 3], [1, 2, 3], [1, 1, 2, 2, 3, 3]):
            quiz = AutoBalance._quiz(self, 16)
            for i, q in enumerate(quiz):
                q["level"] = pattern[i % len(pattern)]
            builder.balance_correct_positions(quiz)
            rep = verifier.audit_quiz(quiz, min_questions=12)
            self.assertTrue(rep["ok"], (pattern, rep["errors"]))


class StorageKeyAndScriptSecurity(unittest.TestCase):
    def test_accented_title_gives_ascii_storage_key(self) -> None:
        src = (SKILL_DIR / "examples" / "cs_acid_transactions.slots.txt").read_text(encoding="utf-8")
        src = re.sub(r'"storageKey"\s*:\s*"[^"]*",?', "", src)
        src = re.sub(r'"title"\s*:\s*"[^"]*"', '"title": "Guía de programación: transacción ñ"', src, count=1)
        with tempfile.TemporaryDirectory() as d:
            slots, out = Path(d) / "g.slots.txt", Path(d) / "g.html"
            slots.write_text(src, encoding="utf-8")
            builder.build(slots, out, quiet=True)
            self.assertIn("study_guia_de_programacion_transaccion", out.read_text(encoding="utf-8"))

    def _errors(self, payload: str) -> list:
        html = (SKILL_DIR / "docs" / "index.html").read_text(encoding="utf-8")
        html = html.replace("</body>", payload + "</body>", 1)
        errors, _ = verifier.audit_guide_structure(html)
        return errors

    def test_compound_mime_script_is_rejected(self) -> None:
        self.assertTrue(self._errors('<script type="text/javascript;application/json" id="quiz-data">alert(1)</script>'))

    def test_duplicate_json_id_is_rejected(self) -> None:
        self.assertTrue(any("duplicate" in e for e in self._errors('<script type="application/json" id="quiz-data">[]</script>')))

    def test_object_style_url_and_spaced_close_tag_are_rejected(self) -> None:
        for payload in ('<object data="data:text/html,x"></object>',
                        '<div style="background:url(https://evil.example/t.png)"></div>',
                        '<a href="data:text/html,x">x</a>'):
            self.assertTrue(self._errors(payload), payload)
        self.assertTrue(self._errors('<script>eval("1")</script >'))


if __name__ == "__main__":
    unittest.main()
