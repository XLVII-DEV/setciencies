"""Regression tests: OCR cleanup keeps code, empty OCR never passes, verifier audits <pre>/<code>."""

from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import sys
import tempfile
import unittest
from html.parser import HTMLParser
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

    def test_indentation_and_paragraphs_survive(self) -> None:  # R8
        src = "def f(x):\n    if x:\n        return 1\n\n\n\nSegon paràgraf.\n```\nfor i in  range(3):\n\tprint(i)\n```\n"
        out = ocr.clean_text(src)
        self.assertIn("def f(x):\n    if x:\n        return 1\n\nSegon paràgraf.", out)  # 3 blanks -> 1
        self.assertIn("```\nfor i in  range(3):\n\tprint(i)\n```", out)  # fenced block verbatim

    def test_tilde_and_long_fences_are_verbatim(self) -> None:  # C11
        noisy = "Pàgina 1\n" * 3
        src = (f"~~~\n  x  =  1\n{noisy}~~~\n"
               f"````md\n```\n{noisy}```\n````\n"
               f"Text amb ```inline``` codi.\n{noisy}")
        out = ocr.clean_text(src)
        self.assertIn(f"~~~\n  x  =  1\n{noisy}~~~", out)              # ~~~ block untouched (spaces, repeats)
        self.assertIn(f"````md\n```\n{noisy}```\n````", out)          # inner ``` does not close a ```` fence
        self.assertEqual(out.split("Text amb ```inline``` codi.")[1].count("Pàgina 1"), 1)  # inline ``` is no fence

    def test_repeated_code_lines_are_not_deduplicated(self) -> None:  # C11
        src = ("for x in xs:\n    if x:\n        pass\n    else:\n        pass\n" * 3) + "try:\n    f()\nfinally:\n    g()\n" * 3
        out = ocr.clean_text(src)
        self.assertEqual(out.count("        pass"), 6)
        self.assertEqual(out.count("    else:"), 3)
        self.assertEqual(out.count("finally:"), 3)
        self.assertEqual(ocr.clean_text("Capçalera del tema\nA\nCapçalera del tema\nB\nCapçalera del tema\n").count("Capçalera"), 1)
        centred = " " * 30 + "Tema 3 · Fils\n"
        self.assertEqual(ocr.clean_text(f"{centred}A\n{centred}B\n{centred}C\n").count("Tema 3"), 1)  # centred header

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
        marker = "<!-- @slot cheat-sheet -->\n"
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


    def test_balance_per_level_with_interleaved_levels(self) -> None:
        for pattern in ([1, 2, 3, 3], [1, 2, 3], [1, 1, 2, 2, 3, 3]):
            quiz = self._quiz(16)
            for i, q in enumerate(quiz):
                q["level"] = pattern[i % len(pattern)]
            builder.balance_correct_positions(quiz)
            rep = verifier.audit_quiz(quiz, min_questions=12)
            self.assertTrue(rep["ok"], (pattern, rep["errors"]))


    def test_no_global_streak_with_shuffled_levels(self) -> None:
        levels = [1, 3, 2, 2, 1, 1, 3, 1, 2, 3, 3, 3, 2, 2, 2, 3, 1, 1]  # Antigravity N3 repro
        quiz = self._quiz(len(levels))
        for q, lvl in zip(quiz, levels):
            q["level"] = lvl
        builder.balance_correct_positions(quiz)
        rep = verifier.audit_quiz(quiz, min_questions=12)
        self.assertTrue(rep["ok"], rep["errors"])
        self.assertEqual(builder.balance_correct_positions(quiz), 0)

    def test_random_level_orders_always_pass(self) -> None:
        import random
        rng = random.Random(7)
        for _ in range(300):
            per = rng.choice([4, 5, 6, 8])
            levels = [1] * per + [2] * per + [3] * per
            rng.shuffle(levels)
            quiz = self._quiz(len(levels))
            for q, lvl in zip(quiz, levels):
                q["level"], q["correct"] = lvl, 0
            builder.balance_correct_positions(quiz)
            rep = verifier.audit_quiz(quiz, min_questions=12)
            self.assertTrue(rep["ok"], (levels, rep["errors"]))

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

    XULETA = "<!-- @slot cheat-sheet -->\n"

    def test_reserved_template_id_fails(self) -> None:
        self._fails('id="t-isolation"', 'id="sidebar"', "reserved")

    def test_catalan_legacy_slot_aliases_compile_identically(self) -> None:
        base = EXAMPLE.read_text(encoding="utf-8")
        aliased = (
            base.replace("<!-- @slot theory -->", "<!-- @slot teoria -->", 1)
            .replace("<!-- @slot practice -->", "<!-- @slot practica -->", 1)
            .replace("<!-- @slot cheat-sheet -->", "<!-- @slot xuleta -->", 1)
        )
        with tempfile.TemporaryDirectory() as tmp:
            canon_out, alias_out = Path(tmp) / "canon.html", Path(tmp) / "alias.html"
            alias_slots = Path(tmp) / "alias.slots.txt"
            alias_slots.write_text(aliased, encoding="utf-8")
            builder.build(EXAMPLE, canon_out, quiet=True)
            builder.build(alias_slots, alias_out, quiet=True)
            self.assertEqual(canon_out.read_text(encoding="utf-8"), alias_out.read_text(encoding="utf-8"))
        self._fails("<!-- @slot hero -->", "<!-- @slot hero -->\n<!-- @slot teoria -->\n<p>dup</p>", "Duplicate slots")

    def test_duplicate_id_across_slots_fails(self) -> None:
        self._fails(self.XULETA, self.XULETA + '<p id="t-lifecycle">x</p>\n', "duplicate id")

    def test_unclosed_div_fails(self) -> None:
        self._fails(self.XULETA, self.XULETA + "<div><p>open\n", "never closed")

    def test_stray_closing_tag_fails(self) -> None:
        self._fails(self.XULETA, self.XULETA + "</div>\n", "closes nothing")

    def test_slot_marker_in_content_fails(self) -> None:
        self._fails(self.XULETA, self.XULETA + "<p><!-- @slot-end:xuleta --></p>\n", "@slot")
        self._fails(self.XULETA, self.XULETA + "<p><!--@SLOT-begin:teoria--></p>\n", "@slot")

    def test_exercise_data_id_must_be_unique_and_safe(self) -> None:  # F4
        ex = '<div class="exercise" data-ref="t-lifecycle"'
        self._fails(ex, '<div class="exercise" data-id="bad id!" data-ref="t-lifecycle"', "unsafe")
        dup = '<div class="exercise" data-id="e1"><span class="slot" data-ans="x"></span><span class="chip" data-val="x">x</span>' \
              '<button class="btn primary check" type="button">c</button><div class="feedback"></div></div>\n'
        self._fails(ex, dup + dup + '<div class="exercise" data-id="e1" data-ref="t-lifecycle"', "used 3 times")
        self.assertIn('data-id="ok.id-1"', self._build(ex, '<div class="exercise" data-id="ok.id-1" data-ref="t-lifecycle"'))

    def test_nested_section_in_theory_fails(self) -> None:  # C12
        self._fails('id="t-isolation"', 'id="t-isolation"><section><p>part</p></section><div hidden', "nested")

    def test_slot_word_in_prose_and_code_passes(self) -> None:  # C4 (O1): Vue / Web Components guides
        prose = "<p>Vue uses <code>@slot name</code> and the @slot-scope attribute.</p>\n"
        html = self._build(self.XULETA, self.XULETA + prose)
        self.assertIn("<code>@slot name</code>", html)
        with tempfile.TemporaryDirectory() as tmp:
            guide, back = Path(tmp) / "g.html", Path(tmp) / "back.slots.txt"
            guide.write_text(html, encoding="utf-8")
            builder.extract_slots_from_html(guide, back, quiet=True)
            self.assertIn(prose.strip(), back.read_text(encoding="utf-8"))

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
        self.assertIn("return el('div', { className: 'ex-ref' }, refBtn);", tpl)
        self.assertIn("theoryLink(ex.dataset.ref)", tpl)
        self.assertIn("theoryLink(q.ref)", tpl)  # quiz feedback links to its theory card too
        self.assertIn("UI.backToActivity", tpl)
        self.assertRegex(tpl, r"\.ref-back, \.no-print \{ display: none")

    def test_compiled_guide_passes_strict_verifier(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "g.html"
            builder.build(EXAMPLE, out, quiet=True)
            self.assertIn('"backToActivity"', out.read_text(encoding="utf-8"))
            rep = verifier.verify_html_file(out, min_questions=12, strict_guide=True, min_per_level=4)
            self.assertTrue(rep["ok"], rep["errors"])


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
        html = (SKILL_DIR / "docs" / "demos" / "acid.html").read_text(encoding="utf-8")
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

    def test_data_type_attribute_does_not_skip_eval_check(self) -> None:  # N1
        html = (SKILL_DIR / "docs" / "demos" / "acid.html").read_text(encoding="utf-8")
        html = re.sub(r"<script>", '<script data-type="application/json">eval(1);', html, count=1)
        errors, _ = verifier.audit_guide_structure(html)
        self.assertTrue(any("eval" in e or "dangerous" in e.lower() for e in errors), errors)

    def test_unquoted_external_and_spaced_style_close_are_rejected(self) -> None:  # N2
        for payload in ('<img src=https://evil.example/x.png>',
                        '<style>@import url(https://evil.example/a.css);</style >',
                        '<a href="data:image/svg+xml,<svg onload=alert(1)>">x</a>'):
            self.assertTrue(self._errors(payload), payload)

    def test_inline_svg_data_image_still_allowed(self) -> None:  # N2 must not over-block
        self.assertFalse(self._errors('<img src="data:image/svg+xml,%3Csvg%3E%3C/svg%3E" alt="x">'))


def _fresh_guide(tmp: Path) -> str:
    out = tmp / "g.html"
    builder.build(EXAMPLE, out, quiet=True)
    return out.read_text(encoding="utf-8")


def _payloads(name: str) -> list:
    text = (SKILL_DIR / "tests" / "fixtures" / name).read_text(encoding="utf-8")
    return [ln.replace("{TAB}", "\t") for ln in text.splitlines() if ln.strip() and not ln.startswith("#")]


class PayloadCorpus(unittest.TestCase):  # P3: every new bypass = one line in tests/fixtures/
    @classmethod
    def setUpClass(cls) -> None:
        with tempfile.TemporaryDirectory() as d:
            cls.base = _fresh_guide(Path(d))
        cls.base_errors, _ = verifier.audit_guide_structure(cls.base)

    def _errors(self, payload: str) -> list:
        return verifier.audit_guide_structure(self.base.replace("</body>", payload + "</body>", 1))[0]

    def test_fresh_guide_is_clean(self) -> None:
        self.assertEqual(self.base_errors, [])

    def test_every_hostile_payload_is_rejected(self) -> None:
        payloads = _payloads("hostile_payloads.txt")
        self.assertGreaterEqual(len(payloads), 40)
        for payload in payloads:
            with self.subTest(payload=payload):
                self.assertTrue(self._errors(payload), "verifier accepted a hostile payload")

    def test_no_legit_payload_is_rejected(self) -> None:
        for payload in _payloads("legit_payloads.txt"):
            with self.subTest(payload=payload):
                self.assertEqual(self._errors(payload), [])

    def test_runtime_python_parser_is_browser_accurate(self) -> None:
        self.assertTrue(verifier.html_parser_is_browser_accurate(), "update Python to its latest patch release")


class CspHashPinning(unittest.TestCase):  # P1
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.html = _fresh_guide(self.tmp)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_engine_pinned_by_sha256_without_unsafe_inline(self) -> None:
        engine = re.findall(r"<script>(.*?)</script>", self.html, re.DOTALL)
        self.assertEqual(len(engine), 1)
        csp = re.search(r'http-equiv="Content-Security-Policy" content="([^"]+)"', self.html).group(1)
        script_src = next(d for d in csp.split(";") if d.strip().startswith("script-src"))
        self.assertNotIn("'unsafe-inline'", script_src)
        self.assertIn(verifier.csp_script_hash(engine[0]), script_src)
        self.assertEqual(verifier.audit_guide_structure(self.html), ([], []))

    def test_edited_engine_fails_verification(self) -> None:
        tampered = self.html.replace("(() => {", "(() => { console.log(1);", 1)
        errors, _ = verifier.audit_guide_structure(tampered)
        self.assertTrue(any("sha256" in e for e in errors), errors)

    def test_legacy_unsafe_inline_guide_only_warns(self) -> None:
        legacy = re.sub(r"script-src 'sha256-[^']+'", "script-src 'unsafe-inline'", self.html)
        errors, warnings = verifier.audit_guide_structure(legacy)
        self.assertEqual(errors, [])
        self.assertTrue(any("unsafe-inline" in w for w in warnings))

    def test_output_uses_lf_on_every_os(self) -> None:
        self.assertNotIn(b"\r", (self.tmp / "g.html").read_bytes())


class Guardrails(unittest.TestCase):  # P4 / M9
    def test_references_document_every_ui_key_and_reserved_id(self) -> None:  # mejora 6 (C13 never again)
        doc = (SKILL_DIR / "references" / "html-study-architecture.md").read_text(encoding="utf-8")
        keys_line = next(l for l in doc.splitlines() if "Any label can be overridden" in l)
        self.assertEqual(sorted(set(builder.UI_DEFAULTS["en"]) - set(re.findall(r"`(\w+)`", keys_line))), [],
                         "ui keys missing from references/html-study-architecture.md")
        ids_part = doc.split("### Reserved Template IDs")[1].split("---")[0]
        self.assertEqual(sorted(builder.template_ids() - set(re.findall(r"`([\w-]+)`", ids_part))), [],
                         "template ids missing from references/html-study-architecture.md")

    def test_docs_demo_matches_fresh_build(self) -> None:
        demos = [
            ("examples/cs_acid_transactions.slots.txt", "docs/demos/acid.html"),
            ("examples/biology_cell_respiration.slots.txt", "docs/demos/biology.html"),
            ("examples/cs_acid_transactions.ca.slots.txt", "docs/demos/acid.ca.html"),
            ("examples/cs_acid_transactions.es.slots.txt", "docs/demos/acid.es.html"),
            ("examples/biology_cell_respiration.ca.slots.txt", "docs/demos/biology.ca.html"),
            ("examples/biology_cell_respiration.es.slots.txt", "docs/demos/biology.es.html"),
            ("examples/cs_acid_activities.slots.txt", "docs/demos/activities.html"),
            ("examples/cs_acid_activities.ca.slots.txt", "docs/demos/activities.ca.html"),
            ("examples/cs_acid_activities.es.slots.txt", "docs/demos/activities.es.html"),
        ]
        local_guides = [
            # Local-only manual test guides (excluded from git; checked when present)
            ("manual_tests/guia_prova.slots.txt", "manual_tests/Guia_Prova.html"),
            ("manual_tests/activities_prova.slots.txt", "manual_tests/Activities_Prova.html"),
        ]
        demos.extend((src, dst) for src, dst in local_guides if (SKILL_DIR / src).exists())
        with tempfile.TemporaryDirectory() as d:
            for src_rel, dst_rel in demos:
                out = Path(d) / Path(dst_rel).name
                builder.build(SKILL_DIR / src_rel, out, quiet=True)
                self.assertEqual(
                    (SKILL_DIR / dst_rel).read_text(encoding="utf-8"),
                    out.read_text(encoding="utf-8"),
                    f"{dst_rel} is stale → python3 scripts/build_guide.py {src_rel} -o {dst_rel}",
                )

    def test_ui_defaults_match_template_usage(self) -> None:
        template = (SKILL_DIR / "assets" / "template.html").read_text(encoding="utf-8")
        used = set(re.findall(r"\{\{ui\.(\w+)\}\}", template)) | set(re.findall(r"\bUI\.(\w+)", template))
        nav_src = re.search(r"def build_nav\(.*?\n(?=\n\n)", (SKILL_DIR / "scripts" / "build_guide.py").read_text(encoding="utf-8"), re.DOTALL).group(0)
        used |= set(re.findall(r'ui\["(\w+)"\]', nav_src)) | set(re.findall(r'\("\w+", "(\w+)"\)', nav_src))
        keys = set(builder.UI_DEFAULTS["en"])
        self.assertEqual(sorted(keys - used), [], "UI_DEFAULTS keys unused by the template (dead labels)")
        self.assertEqual(sorted(used - keys), [], "template labels missing from UI_DEFAULTS")
        for lang, labels in builder.UI_DEFAULTS.items():
            self.assertEqual(set(labels), keys, f"UI_DEFAULTS[{lang!r}] key set differs from 'en'")

    def test_activities_ui_defaults_and_references(self) -> None:
        act_tpl = (SKILL_DIR / "assets" / "activities_template.html").read_text(encoding="utf-8")
        used = set(re.findall(r"\{\{ui\.(\w+)\}\}", act_tpl)) | set(re.findall(r"\bUI\.(\w+)", act_tpl))
        nav_src = re.search(
            r"def build_activities_nav\(.*?\n(?=\n\n)",
            (SKILL_DIR / "scripts" / "build_guide.py").read_text(encoding="utf-8"),
            re.DOTALL,
        ).group(0)
        used |= set(re.findall(r'ui\["(\w+)"\]', nav_src))
        act_keys = set(builder.ACTIVITIES_UI_DEFAULTS["en"])
        all_act_keys = set(builder.SHARED_SHELL_UI_KEYS) | act_keys
        self.assertEqual(sorted(all_act_keys - used), [], "Activities UI keys unused by activities_template.html")
        self.assertEqual(sorted(used - all_act_keys), [], "activities_template.html labels missing from UI defaults")
        for lang, labels in builder.ACTIVITIES_UI_DEFAULTS.items():
            self.assertEqual(set(labels), act_keys, f"ACTIVITIES_UI_DEFAULTS[{lang!r}] key set differs from 'en'")
        doc = (SKILL_DIR / "references" / "activities-architecture.md").read_text(encoding="utf-8")
        for key in act_keys:
            self.assertIn(f"`{key}`", doc, f"Activity UI key {key} missing from activities-architecture.md")
        for tid in builder.template_ids(builder.ACTIVITIES_TEMPLATE):
            self.assertIn(f"`{tid}`", doc, f"Activities template id {tid} missing from activities-architecture.md")

    def test_anki_export_escapes_double_quotes(self) -> None:  # R5
        template = (SKILL_DIR / "assets" / "template.html").read_text(encoding="utf-8")
        esc = re.search(r"const esc = s => (.*?);\n", template).group(1)
        self.assertIn("&quot;", esc)


class IndexLabels(unittest.TestCase):
    def test_block_prefix_is_left_out(self) -> None:
        cards = "".join(f'<section id="c{i}"><h2>{t}</h2></section>' for i, t in enumerate(
            ("Bloc 1 · 05 Parell", "Bloque 1 · 01 Kit", "Block 1 · 02 Locks", "Block 1 · Locks", "Blocs de memòria")))
        self.assertEqual([label for _, label in builder._section_entries(cards)],
                         ["05 Parell", "01 Kit", "02 Locks", "Locks", "Blocs de memòria"])


class CompanionLink(unittest.TestCase):
    def _build(self, example: str, companion: object, folder: Path) -> subprocess.CompletedProcess:
        src = (SKILL_DIR / "examples" / example).read_text(encoding="utf-8")
        src = re.sub(r'"companion":\s*"[^"]*"', lambda m: f'"companion": {json.dumps(companion)}', src, count=1)
        slots = folder / "x.slots.txt"
        slots.write_text(src, encoding="utf-8")
        return subprocess.run([sys.executable, str(SKILL_DIR / "scripts" / "build_guide.py"), str(slots), "-o", str(folder / "x.html")],
                              capture_output=True, text=True, encoding="utf-8")

    def test_both_documents_link_to_their_sister_file(self) -> None:
        for example in ("cs_acid_transactions.slots.txt", "cs_acid_activities.slots.txt"):
            with self.subTest(example=example), tempfile.TemporaryDirectory() as d:
                res = self._build(example, "Other_1.html", Path(d))
                self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
                self.assertIn("Other_1.html is not in", res.stderr)
                self.assertIn('href="Other_1.html" target="_blank" rel="noopener"', (Path(d) / "x.html").read_text(encoding="utf-8"))
                (Path(d) / "Other_1.html").write_text("x", encoding="utf-8")
                self.assertNotIn("is not in", self._build(example, "Other_1.html", Path(d)).stderr)

    def test_readable_names_with_spaces_and_accents(self) -> None:
        name = "Fils en Java - Activitats pràctiques.html"
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / name).write_text("x", encoding="utf-8")
            res = self._build("cs_acid_transactions.slots.txt", name, Path(d))
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            self.assertNotIn("is not in", res.stderr)
            self.assertIn('href="Fils%20en%20Java%20-%20Activitats%20pr%C3%A0ctiques.html"',
                          (Path(d) / "x.html").read_text(encoding="utf-8"))

    def test_only_plain_file_names_are_accepted(self) -> None:
        for bad in ("../x.html", "https://evil.example/x.html", "javascript:x.html", 'a" onclick="x.html', "x.pdf", "", 3,
                    " x.html", ".x.html", "a/b.html", "a\\b.html", "a#b.html", "a?b.html", "a%20b.html", "a\nb.html"):
            with self.subTest(bad=bad), tempfile.TemporaryDirectory() as d:
                res = self._build("cs_acid_transactions.slots.txt", bad, Path(d))
                self.assertNotEqual(res.returncode, 0)
                self.assertIn("companion", res.stdout + res.stderr)


class StorageKeyWarning(unittest.TestCase):  # P6
    def test_auto_storage_key_warns_with_fix(self) -> None:
        src = re.sub(r'"storageKey"\s*:\s*"[^"]*",?', "", EXAMPLE.read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as d:
            slots = Path(d) / "g.slots.txt"
            slots.write_text(src, encoding="utf-8")
            res = subprocess.run([sys.executable, str(SKILL_DIR / "scripts" / "build_guide.py"), str(slots),
                                  "-o", str(Path(d) / "g.html"), "--no-verify"],
                                 capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("meta.storageKey not set", res.stderr)
        self.assertIn('"storageKey": "study_', res.stderr)


class MixedOptionCounts(unittest.TestCase):  # N5
    def test_two_and_three_option_questions_follow_streak_rules(self) -> None:
        import random
        rng = random.Random(11)
        for _ in range(300):
            levels = [1] * 6 + [2] * 6 + [3] * 6
            rng.shuffle(levels)
            quiz = []
            for i, lvl in enumerate(levels):
                n = rng.choice([2, 3, 4, 4, 4, 4])
                quiz.append({"id": f"q{i}", "level": lvl, "q": f"Q{i}?", "options": [f"Right {i}"] + [f"Wrong {i}{c}" for c in "abc"[: n - 1]],
                             "correct": 0, "why": "w"})
            builder.balance_correct_positions(quiz)
            pos = [q["correct"] for q in quiz]
            for q in quiz:
                self.assertTrue(q["options"][q["correct"]].startswith("Right"))
                self.assertLess(q["correct"], len(q["options"]))
            self.assertFalse(any(pos[i] == pos[i + 1] == pos[i + 2] for i in range(len(pos) - 2)), pos)
            for lvl in (1, 2, 3):
                lp = [q["correct"] for q in quiz if q["level"] == lvl]
                self.assertFalse(any(lp[i] == lp[i + 1] == lp[i + 2] for i in range(len(lp) - 2)), (lvl, lp))
            self.assertEqual(builder.balance_correct_positions(quiz), 0)


class ExerciseWiring(unittest.TestCase):  # R6.4
    def test_exercise_without_check_feedback_or_fields_fails(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            base = _fresh_guide(Path(d))
        bad = '<div class="exercise" data-ref="t-lifecycle"><p>No gradable field here.</p></div>'
        html = base.replace("<!-- @slot-end:practica -->", bad + "\n<!-- @slot-end:practica -->", 1)
        errors, _ = verifier.audit_guide_structure(html)
        for needle in ("missing .check", "missing .feedback", "no gradable field"):
            self.assertTrue(any(needle in e for e in errors), (needle, errors))


class CompressedPdfPages(unittest.TestCase):  # R7
    def test_pages_inside_object_streams_are_counted(self) -> None:
        import zlib
        body = (b"1 0 2 20 << /Type /Pages /Count 3 /Kids [5 0 R 6 0 R 7 0 R] >> "
                b"<< /Type /Page >> << /Type /Page >> << /Type /Page >>")
        comp = zlib.compress(body)
        pdf = (b"%PDF-1.5\n4 0 obj\n<< /Type /ObjStm /N 4 /First 9 /Filter /FlateDecode /Length "
               + str(len(comp)).encode() + b" >>\nstream\n" + comp + b"\nendstream\nendobj\n%%EOF")
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "modern.pdf"
            path.write_bytes(pdf)
            self.assertEqual(ocr.count_pages(path), 3)


@unittest.skipIf(sys.platform == "win32", "POSIX file modes")
class SavedGuidePermissions(unittest.TestCase):  # H3
    def _build(self, out: Path, *extra: str) -> None:
        res = subprocess.run([sys.executable, str(SKILL_DIR / "scripts" / "build_guide.py"), str(EXAMPLE), "-o", str(out), *extra],
                             capture_output=True, text=True)
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)

    def test_new_guide_is_not_private_0600(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "g.html"
            self._build(out)
            self.assertTrue(out.stat().st_mode & 0o044, oct(out.stat().st_mode))

    def test_rebuild_keeps_existing_mode(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "g.html"
            out.write_text("old", encoding="utf-8")
            out.chmod(0o640)
            self._build(out)
            self.assertEqual(out.stat().st_mode & 0o777, 0o640)

    def test_no_verify_is_also_atomic(self) -> None:  # C13: SKILL.md promises a temp file + replace in every mode
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "g.html"
            out.write_text("old", encoding="utf-8")
            out.chmod(0o640)
            self._build(out, "--no-verify")
            self.assertIn("quiz-data", out.read_text(encoding="utf-8"))
            self.assertEqual(out.stat().st_mode & 0o777, 0o640)  # same mode handling as the verified path
            self.assertEqual(sorted(x.name for x in Path(d).iterdir()), ["g.html"])  # no temp file left behind


class ShowcaseLanding(unittest.TestCase):  # H5
    html = (SKILL_DIR / "docs" / "index.html").read_text(encoding="utf-8")

    def test_relative_links_exist(self) -> None:
        refs = set(re.findall(r'(?:src|href|data-demo)="([^"#:]+?)"', self.html))
        missing = [r for r in sorted(refs) if r and not (SKILL_DIR / "docs" / r).exists()]
        self.assertEqual(missing, [])

    def test_translated_demos_exist(self) -> None:
        langs = re.findall(r'data-set-lang="(\w+)"', self.html)
        self.assertIn("en", langs)
        for demo in re.findall(r'data-demo="demos/(\w+)\.html"', self.html):
            for lang in langs:
                name = f"{demo}.html" if lang == "en" else f"{demo}.{lang}.html"
                self.assertTrue((SKILL_DIR / "docs" / "demos" / name).exists(), name)

    def test_install_commands_match_skill_name(self) -> None:
        name = re.search(r"^name:\s*(\S+)", (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8"), re.M).group(1)
        self.assertIn(f"npx skills add XLVII-DEV/{name}", self.html)
        self.assertIn(f"~/.agents/skills/{name}", self.html)

    def test_i18n_keys_and_defaults(self) -> None:
        m = re.search(r'^      const I18N = (\{.*\});$', self.html, re.M)
        self.assertIsNotNone(m)
        i18n = json.loads(m.group(1))
        self.assertEqual(set(i18n.keys()), {"en", "ca", "es"})
        en_keys = set(i18n["en"].keys())
        self.assertEqual(set(i18n["ca"].keys()), en_keys)
        self.assertEqual(set(i18n["es"].keys()), en_keys)

        void_tags = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}
        used_keys: set[str] = set()
        text_items: list[tuple[str, str]] = []

        class I18nParser(HTMLParser):
            def __init__(self) -> None:
                super().__init__(convert_charrefs=False)
                self.depth = 0
                self.frames: list[tuple[str, int, list[str]]] = []

            def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
                attr_map = dict(attrs)
                if self.frames:
                    rendered = "".join(f' {k}' if v is None else f' {k}="{v}"' for k, v in attrs)
                    for _, _, buf in self.frames:
                        buf.append(f"<{tag}{rendered}>")
                if "data-i18n-attr" in attr_map and attr_map["data-i18n-attr"]:
                    for pair in attr_map["data-i18n-attr"].split(";"):
                        if ":" in pair:
                            _, key = pair.split(":", 1)
                            used_keys.add(key.strip())
                if tag in void_tags:
                    return
                self.depth += 1
                if "data-i18n" in attr_map and attr_map["data-i18n"]:
                    key = attr_map["data-i18n"].strip()
                    used_keys.add(key)
                    self.frames.append((key, self.depth, []))

            def handle_endtag(self, tag: str) -> None:
                if tag in void_tags:
                    return
                if self.frames and self.frames[-1][1] == self.depth:
                    key, _, buf = self.frames.pop()
                    norm = re.sub(r"\s+", " ", "".join(buf)).strip()
                    text_items.append((key, norm))
                self.depth -= 1
                for _, _, buf in self.frames:
                    buf.append(f"</{tag}>")

            def handle_data(self, data: str) -> None:
                for _, _, buf in self.frames:
                    buf.append(data)

            def handle_entityref(self, name: str) -> None:
                for _, _, buf in self.frames:
                    buf.append(f"&{name};")

            def handle_charref(self, name: str) -> None:
                for _, _, buf in self.frames:
                    buf.append(f"&#{name};")

        I18nParser().feed(self.html)
        self.assertEqual(used_keys - en_keys, set())
        self.assertEqual(en_keys - used_keys, set())
        for key, default_html in text_items:
            self.assertEqual(i18n["en"][key], default_html, key)


class PatchAndAppend(unittest.TestCase):  # M3
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.guide = self.tmp / "g.html"
        builder.build(EXAMPLE, self.guide, quiet=True)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _run(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(SKILL_DIR / "scripts" / "build_guide.py"), "--guide", str(self.guide), *args],
                              capture_output=True, text=True)

    def _q(self, qid: str) -> Path:
        f = self.tmp / f"{qid}.json"
        f.write_text(json.dumps([{"id": qid, "level": 2, "q": "Which command persists every pending change?",
                                  "options": ["COMMIT", "ROLLBACK", "SAVEPOINT", "RELEASE"], "correct": 0,
                                  "why": "COMMIT makes the changes durable. ROLLBACK discards them instead."}]), encoding="utf-8")
        return f

    def test_patch_slot_and_append_quiz(self) -> None:
        sheet = self.tmp / "sheet.html"
        sheet.write_text("<table><tr><td>Nova xuleta de prova</td></tr></table>", encoding="utf-8")
        res = self._run("--patch-slot", "cheat-sheet", str(sheet), "--append-quiz", str(self._q("extra_1")))
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        html = self.guide.read_text(encoding="utf-8")
        self.assertIn("Nova xuleta de prova", html)
        self.assertEqual(len(builder.json.loads(re.search(r'id="quiz-data"[^>]*>(.*?)</script>', html, re.S).group(1))), 13)
        self.assertEqual(verifier.audit_guide_structure(html)[0], [])

    def test_duplicate_id_and_failed_verify_leave_guide_untouched(self) -> None:
        before = self.guide.read_bytes()
        self.assertNotEqual(self._run("--append-quiz", str(self._q("n1_q1"))).returncode, 0)
        bad = self.tmp / "bad.html"
        bad.write_text('<img src="https://evil.example/x.png">', encoding="utf-8")
        self.assertNotEqual(self._run("--patch-slot", "cheat-sheet", str(bad)).returncode, 0)
        self.assertEqual(self.guide.read_bytes(), before)

    def test_append_quiz_keeps_existing_questions(self) -> None:  # C2: saved answers stay valid
        quiz = lambda: json.loads(re.search(r'id="quiz-data"[^>]*>(.*?)</script>', self.guide.read_text(encoding="utf-8"), re.S).group(1))
        before = quiz()
        res = self._run("--append-quiz", str(self._q("extra_1")), "--append-quiz", str(self._q("extra_2")))
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        after = quiz()
        self.assertEqual(len(after), len(before) + 2)
        self.assertEqual([(q["id"], q["options"], q["correct"]) for q in after[:len(before)]],
                         [(q["id"], q["options"], q["correct"]) for q in before])


class CardAndQuestionEdit(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.guide = self.tmp / "g.html"
        builder.build(EXAMPLE, self.guide, quiet=True)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _run(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(SKILL_DIR / "scripts" / "build_guide.py"), *args],
                              capture_output=True, text=True, encoding="utf-8")

    def _file(self, name: str, text: str) -> str:
        path = self.tmp / name
        path.write_text(text, encoding="utf-8")
        return str(path)

    def _quiz(self) -> list:
        return json.loads(re.search(r'id="quiz-data"[^>]*>(.*?)</script>', self.guide.read_text(encoding="utf-8"), re.S).group(1))

    def _part(self, flag: str, ident: str) -> str:
        res = self._run("--extract", str(self.guide), flag, ident)
        self.assertEqual(res.returncode, 0, res.stderr)
        return res.stdout.strip()

    def _patch(self, *args: str) -> subprocess.CompletedProcess:
        return self._run("--guide", str(self.guide), *args)

    def test_outline_lists_cards_and_questions(self) -> None:
        res = self._run("--outline", str(self.guide))
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("card t-isolation", res.stdout)
        self.assertIn("question n1_q1  L1", res.stdout)

    def test_unchanged_round_trip_is_identical(self) -> None:
        before = self.guide.read_bytes()
        res = self._patch("--patch-card", "t-isolation", self._file("c.html", self._part("--card", "t-isolation")),
                          "--patch-quiz", "n1_q1", self._file("q.json", self._part("--question", "n1_q1")))
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertEqual(self.guide.read_bytes(), before)

    def test_patch_card_changes_only_that_card(self) -> None:
        other = [i for i in builder._SectionSpans(builder._slots_of(self.guide)["teoria"]).spans if i != "t-isolation"]
        kept = [self._part("--card", i) for i in other]
        new = self._part("--card", "t-isolation").replace("</h2>", " (revised)</h2>", 1)
        res = self._patch("--patch-card", "t-isolation", self._file("c.html", new))
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertEqual(self._part("--card", "t-isolation"), new)
        self.assertEqual([self._part("--card", i) for i in other], kept)

    def _patch_question(self, new: dict, *extra: str) -> subprocess.CompletedProcess:
        return self._patch("--patch-quiz", "n1_q1", self._file("q.json", json.dumps(new)), *extra)

    def test_new_id_takes_old_position_and_leaves_others(self) -> None:
        before = self._quiz()
        new = {**before[0], "id": "n1_new", "q": "Which command persists every pending change?", "correct": 0,
               "options": ["COMMIT", "ROLLBACK", "SAVEPOINT", "RELEASE"]}
        new.pop("quote", None)
        res = self._patch_question(new)
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        after = self._quiz()
        self.assertEqual(after[1:], before[1:])
        self.assertEqual(after[0]["correct"], before[0]["correct"])
        self.assertEqual(after[0]["options"][after[0]["correct"]], "COMMIT")

    def test_same_id_never_moves_options(self) -> None:
        old = self._quiz()[0]
        reworded = list(old["options"])
        wrong = (old["correct"] + 1) % len(reworded)
        reworded[wrong] += " x"
        res = self._patch_question({**old, "options": reworded})
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertEqual(self._quiz()[0]["options"], reworded)

        rekeyed = {**self._quiz()[0], "correct": wrong}  # fixing a wrong answer key
        res = self._patch_question(rekeyed)
        if res.returncode == 0:
            self.assertEqual((self._quiz()[0]["options"], self._quiz()[0]["correct"]), (reworded, wrong))
        else:
            self.assertIn("new id", res.stdout)

        before = self.guide.read_bytes()
        res = self._patch_question({**self._quiz()[0], "options": reworded[::-1]})
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("changed position", res.stderr)
        self.assertEqual(self.guide.read_bytes(), before)

    def test_later_edits_never_move_existing_options(self) -> None:
        builder.build(EXAMPLE, self.guide, quiet=True, balance=False)
        before = self._quiz()
        sheet = builder._slots_of(self.guide)["xuleta"]
        extra = {"id": "extra_1", "level": 2, "q": "Which command persists every pending change?", "correct": 0,
                 "options": ["COMMIT", "ROLLBACK", "SAVEPOINT", "RELEASE"], "why": "COMMIT makes changes durable."}
        res = self._patch("--patch-slot", "cheat-sheet", self._file("s.html", sheet),
                          "--append-quiz", self._file("x.json", json.dumps(extra)))
        if res.returncode == 0:
            self.assertEqual(self._quiz()[:len(before)], before)
        else:  # an unbalanced guide may still be rejected by the verifier, but never rewritten
            self.assertEqual(self._quiz(), before)
        res = self._patch("--patch-slot", "cheat-sheet", self._file("s.html", sheet))
        self.assertEqual(self._quiz()[:len(before)], before)

    def test_edit_flags_are_never_silently_ignored(self) -> None:
        card = self._file("c.html", self._part("--card", "t-isolation"))
        guide, edit = str(self.guide), ("--patch-card", "t-isolation", card)
        out = str(self.tmp / "never.txt")
        for args in (
            ("--outline", guide, "--guide", guide, *edit),
            ("--extract", guide, "-o", out, *edit),
            ("--extract", guide, "--card", "t-isolation", "--guide", guide, *edit),
            ("--outline", guide, "-o", out),
            ("--guide", guide, *edit, *edit),
        ):
            with self.subTest(args=args):
                self.assertNotEqual(self._run(*args).returncode, 0)
        self.assertFalse(Path(out).exists())

    def test_malformed_edits_fail_without_traceback(self) -> None:
        before = self.guide.read_bytes()
        old = self._quiz()[0]
        cases = [("--patch-quiz", "n1_q1", self._file(f"{i}.json", json.dumps({**old, **bad}))) for i, bad in enumerate((
            {"ref": ["x"]}, {"quote": 5}, {"options": [["a"], ["b"], ["c"], ["d"]]}, {"options": [1, 2, 3, 4]}))]
        cases.append(("--patch-card", "t-isolation", self._file("self.html", '<section class="card" id="t-isolation"/>')))
        cases.append(("--patch-slot", "quiz", self._file("s.json", "[1]"), "--patch-quiz", "n1_q1",
                      self._file("ok.json", json.dumps(old))))
        for args in cases:
            with self.subTest(args=args[:2]):
                res = self._patch(*args)
                self.assertNotEqual(res.returncode, 0)
                self.assertNotIn("Traceback", res.stderr)
                self.assertEqual(self.guide.read_bytes(), before)

    def test_short_guide_accepts_targeted_edit(self) -> None:
        slots = builder.parse_slots(EXAMPLE.read_text(encoding="utf-8"))
        quiz = json.loads(slots["quiz"])
        slots["quiz"] = json.dumps([q for level in (1, 2, 3) for q in [x for x in quiz if x["level"] == level][:2]])
        names = {"teoria": "theory", "practica": "practice", "xuleta": "cheat-sheet"}
        content = self._file("short.txt", "\n".join(f"<!-- @slot {names.get(k, k)} -->\n{v}" for k, v in slots.items()))
        builder.build(Path(content), self.guide, quiet=True)
        res = self._patch("--patch-card", "t-isolation", self._file("c.html", self._part("--card", "t-isolation")))
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)

    def test_bad_edits_leave_guide_untouched(self) -> None:
        before = self.guide.read_bytes()
        card = self._part("--card", "t-isolation")
        question = self._part("--question", "n1_q1")
        for args in (
            ("--patch-card", "t-nope", self._file("a.html", card)),
            ("--patch-card", "t-isolation", self._file("b.html", card.replace('id="t-isolation"', 'id="t-other"'))),
            ("--patch-card", "t-isolation", self._file("c.html", card + "<p>outside</p>")),
            ("--patch-card", "t-isolation", self._file("d.html", card + card)),
            ("--patch-quiz", "nope", self._file("e.json", question)),
            ("--patch-quiz", "n1_q1", self._file("f.json", question.replace('"n1_q1"', json.dumps(self._quiz()[1]["id"])))),
            ("--patch-quiz", "n1_q1", self._file("g.json", "[]")),
        ):
            with self.subTest(args=args[:2]):
                self.assertNotEqual(self._patch(*args).returncode, 0)
                self.assertEqual(self.guide.read_bytes(), before)

    def test_section_spans_ignore_comments_and_attribute_text(self) -> None:
        body = '<!-- <section id="no"> -->\n<section data-quote="a > b id=\'x\'" id="yes"><p>à</p></section>'
        spans = builder._SectionSpans(body).spans
        self.assertEqual(list(spans), ["yes"])
        start, end = spans["yes"]
        self.assertTrue(body[start:end].startswith("<section data-quote") and body[start:end].endswith("</section>"))

    def test_activity_card_can_be_patched(self) -> None:
        self.guide = self.tmp / "acts.html"
        builder.build(SKILL_DIR / "examples" / "cs_acid_activities.slots.txt", self.guide, quiet=True)
        first = next(iter(builder._SectionSpans(builder._slots_of(self.guide)["activities"]).spans))
        new = self._part("--card", first).replace("</h2>", " (revised)</h2>", 1)
        res = self._patch("--patch-card", first, self._file("a.html", new))
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertEqual(self._part("--card", first), new)


class QuizTheoryRef(unittest.TestCase):  # M2
    def _audit(self, ref: str) -> list:
        slots = builder.parse_slots(EXAMPLE.read_text(encoding="utf-8"))
        quiz = json.loads(slots["quiz"])
        quiz[0]["ref"] = ref
        return builder.audit_slots(slots, {}, quiz)[0]

    def test_valid_ref_passes_and_unknown_ref_fails(self) -> None:
        self.assertEqual(self._audit("t-isolation"), [])
        self.assertTrue(any("ref 't-nope'" in e for e in self._audit("t-nope")))


class NonUtf8Input(unittest.TestCase):  # C3 (O2)
    def test_latin1_source_gives_readable_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "apunts.md"
            src.write_bytes("Transacció atòmica: tot o res.".encode("latin-1"))
            with self.assertRaises(SystemExit) as cm:
                builder.load_sources([src])
            self.assertIn("not valid UTF-8", str(cm.exception))
            self.assertIn("apunts.md", str(cm.exception))


class AttrValueParsing(unittest.TestCase):  # C8: read attributes the way the browser does
    def test_spacing_quotes_and_name_boundaries(self) -> None:
        f = verifier._attr_val
        self.assertEqual(f('<span class="slot" data-ans = "a|b">', "data-ans"), "a|b")
        self.assertEqual(f("<input data-ans=omega>", "data-ans"), "omega")
        self.assertEqual(f("<span data-val='it&#39;s' class='chip'>", "class"), "chip")
        self.assertIsNone(f('<div my-class="x">', "class"))
        self.assertEqual(f('<div data-class="x" class="card">', "class"), "card")
        self.assertEqual(f('<option value="">', "value"), "")

    def test_unquoted_slot_without_chip_is_caught(self) -> None:
        html = (SKILL_DIR / "docs" / "demos" / "acid.html").read_text(encoding="utf-8")
        bad = '<div class="exercise" data-ref="t-isolation"><span class=slot data-ans=zzz></span>' \
              '<button class="btn primary check" type="button">x</button><div class="feedback"></div></div>'
        html = html.replace("<!-- @slot-end:practica -->", bad + "\n<!-- @slot-end:practica -->", 1)
        self.assertTrue(any("data-ans='zzz'" in e for e in verifier.audit_guide_structure(html)[0]))


class ActivitiesSecurityAndPatch(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.act_html = self.tmp / "activities.html"
        act_example = SKILL_DIR / "examples" / "cs_acid_activities.slots.txt"
        builder.build(act_example, self.act_html, quiet=True)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _run(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, str(SKILL_DIR / "scripts" / "build_guide.py"), "--guide", str(self.act_html), *args],
            capture_output=True, text=True,
        )

    def test_strict_activities_rejects_external_url_rogue_script_and_dark_svg(self) -> None:
        base = self.act_html.read_text(encoding="utf-8")
        self.assertEqual(verifier.audit_activities_structure(base)[0], [])

        ext = base.replace("<!-- @slot-end:activities -->", '<img src="https://evil.example/a.png">\n<!-- @slot-end:activities -->')
        self.assertTrue(verifier.audit_activities_structure(ext)[0])

        rogue = base.replace("</body>", "<script>alert(1)</script></body>")
        self.assertTrue(verifier.audit_activities_structure(rogue)[0])

        dark_svg = base.replace("<!-- @slot-end:activities -->", '<svg><rect fill="#000" width="5" height="5"/></svg>\n<!-- @slot-end:activities -->')
        self.assertTrue(any("hardcoded dark color" in e for e in verifier.audit_activities_structure(dark_svg)[0]))

    def test_patch_slot_activities_and_reject_append_quiz(self) -> None:
        patch = self.tmp / "acts.html"
        patch.write_text(
            '<section class="card activity" id="act-9" data-id="act-9">'
            '<h2 id="h-act-9">09 · Patched Challenge</h2>'
            '<p>Explain phantom reads.</p>'
            '<details class="approach-hint"><summary>How to approach it</summary><p>Compare range locks.</p></details>'
            '<div class="sol-controls"><button class="btn primary sol-toggle" type="button">Possible solutions</button></div>'
            '<div class="solutions-panel" hidden><ol class="sol-rank"><li class="sol-item"><strong>Serializable</strong></li></ol></div>'
            '</section>',
            encoding="utf-8",
        )
        res = self._run("--patch-slot", "activities", str(patch))
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        updated = self.act_html.read_text(encoding="utf-8")
        self.assertIn("Patched Challenge", updated)
        self.assertEqual(verifier.audit_activities_structure(updated)[0], [])

        q = self.tmp / "q.json"
        q.write_text('[{"id":"x","level":1,"q":"Q","options":["A","B"],"correct":0,"why":"W"}]', encoding="utf-8")
        self.assertNotEqual(self._run("--append-quiz", str(q)).returncode, 0)


class MultiPdfIngest(unittest.TestCase):  # F6
    ALPHA = (
        "# Overview\n"
        "Database transactions guarantee reliable state changes.\n"
        "\n"
        "## Isolation Levels\n"
        "```python\n"
        "# fake heading inside backtick fence\n"
        "def read():\n"
        "    return True\n"
        "```\n"
        "Read committed avoids dirty reads.\n"
        "\n"
        "### Tilde Fence Note\n"
        "~~~\n"
        "## fake heading inside tilde fence\n"
        "~~~\n"
        "#### Ignored level four\n"
        "Snapshot isolation prevents lost updates.\n"
    )
    BETA = (
        "Plain notes without any markdown headings.\n"
        "Second line carries three more words.\n"
    )

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)
        orig_convert = ocr.convert
        orig_list = ocr.list_pdfs
        self.addCleanup(setattr, ocr, "convert", orig_convert)
        self.addCleanup(setattr, ocr, "list_pdfs", orig_list)

    def _pdf(self, folder: Path, name: str) -> Path:
        p = folder / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"%PDF-1.4\n")
        return p

    def test_folder_sections_word_counts_and_casefold_order(self) -> None:
        src, out = self.tmp / "pdfs", self.tmp / "out"
        self._pdf(src, "Beta.PDF")
        self._pdf(src, "alpha.pdf")
        self._pdf(src / "sub", "nested.pdf")  # non-recursive: must be ignored
        (src / "notes.txt").write_text("ignored", encoding="utf-8")

        fake = {"alpha.pdf": ("markitdown", self.ALPHA), "Beta.PDF": ("macos-vision", self.BETA)}
        ocr.convert = lambda pdf, lang, force_ocr, min_words: fake[pdf.name]

        rc = ocr.convert_folder(src, out, "es", False, 50, False)
        self.assertEqual(rc, 0)
        self.assertEqual(sorted(p.name for p in out.iterdir()), ["Beta.md", "alpha.md", "index.md"])

        idx = (out / "index.md").read_text(encoding="utf-8")
        self.assertIn("Total PDFs: 2 | Converted: 2 | Failed: 0 | Total words: 52", idx)
        # casefold puts alpha.pdf before Beta.PDF (ASCII sort would put Beta.PDF first)
        self.assertLess(idx.index("## alpha.pdf"), idx.index("## Beta.PDF"))

        # Hand-calculated exact line ranges and word counts for alpha.md (17 lines, 40 words)
        self.assertIn("- File: `alpha.md`", idx)
        self.assertIn("- Backend: `markitdown`", idx)
        self.assertIn("- Words: 40 | Lines: 17", idx)
        self.assertIn("| # Overview | 1\u20133 | 7 |", idx)
        self.assertIn("| ## Isolation Levels | 4\u201311 | 17 |", idx)
        self.assertIn("| ### Tilde Fence Note | 12\u201317 | 16 |", idx)
        self.assertNotIn("fake heading inside backtick fence", idx)
        self.assertNotIn("fake heading inside tilde fence", idx)
        self.assertNotIn("Ignored level four", idx)

        # Beta.md has no headings: single (no headings) row covering lines 1–2 (12 words)
        self.assertIn("- File: `Beta.md`", idx)
        self.assertIn("- Backend: `macos-vision`", idx)
        self.assertIn("- Words: 12 | Lines: 2", idx)
        self.assertIn("| (no headings) | 1\u20132 | 12 |", idx)

        # Deterministic: no absolute paths and LF-only output
        self.assertNotIn(str(src), idx)
        self.assertNotIn(str(out), idx)
        for name in ("alpha.md", "Beta.md", "index.md"):
            self.assertNotIn(b"\r", (out / name).read_bytes())

    def test_idempotent_two_runs_are_byte_identical(self) -> None:
        src, out = self.tmp / "pdfs", self.tmp / "out"
        self._pdf(src, "alpha.pdf")
        self._pdf(src, "Beta.PDF")
        fake = {"alpha.pdf": ("markitdown", self.ALPHA), "Beta.PDF": ("macos-vision", self.BETA)}
        ocr.convert = lambda pdf, lang, force_ocr, min_words: fake[pdf.name]

        self.assertEqual(ocr.convert_folder(src, out, "es", False, 50, False), 0)
        first = {p.name: p.read_bytes() for p in out.iterdir()}
        self.assertEqual(ocr.convert_folder(src, out, "es", False, 50, False), 0)
        second = {p.name: p.read_bytes() for p in out.iterdir()}
        self.assertEqual(first, second)

    def test_partial_and_total_failures(self) -> None:
        src, out = self.tmp / "pdfs", self.tmp / "out"
        self._pdf(src, "good.pdf")
        self._pdf(src, "no_ocr.pdf")
        self._pdf(src, "corrupt.pdf")

        def partial(pdf, lang, force_ocr, min_words):
            if pdf.name == "no_ocr.pdf":
                raise SystemExit(2)
            if pdf.name == "corrupt.pdf":
                raise RuntimeError("corrupt xref table")
            return ("markitdown", self.BETA)

        ocr.convert = partial
        self.assertEqual(ocr.convert_folder(src, out, "es", False, 50, False), 1)
        self.assertEqual(sorted(p.name for p in out.iterdir()), ["good.md", "index.md"])
        idx = (out / "index.md").read_text(encoding="utf-8")
        self.assertIn("Total PDFs: 3 | Converted: 1 | Failed: 2 | Total words: 12", idx)
        self.assertIn("## no_ocr.pdf\n\n- Status: FAILED (`no OCR backend available (exit 2)`)", idx)
        self.assertIn("## corrupt.pdf\n\n- Status: FAILED (`RuntimeError: corrupt xref table`)", idx)

        def all_fail(pdf, lang, force_ocr, min_words):
            raise SystemExit(2)

        out_all = self.tmp / "out_all"
        ocr.convert = all_fail
        self.assertEqual(ocr.convert_folder(src, out_all, "es", False, 50, False), 2)
        idx_all = (out_all / "index.md").read_text(encoding="utf-8")
        self.assertIn("Total PDFs: 3 | Converted: 0 | Failed: 3 | Total words: 0", idx_all)

    def test_case_insensitive_name_collision_and_index_collision(self) -> None:
        src, out = self.tmp / "pdfs", self.tmp / "out"
        self._pdf(src, "Tema.pdf")
        self._pdf(src, "tema.PDF")
        self._pdf(src, "index.pdf")
        if len(ocr.list_pdfs(src)) < 3:
            # Case-insensitive FS (macOS/Windows) merges Tema.pdf and tema.PDF on disk; simulate both entries
            ocr.list_pdfs = lambda d: [d / "index.pdf", d / "Tema.pdf", d / "tema.PDF"]

        payloads = {
            "Tema.pdf": ("markitdown", "# First Tema\nUpper case stem content.\n"),
            "tema.PDF": ("markitdown", "# Second Tema\nLower case stem content.\n"),
            "index.pdf": ("markitdown", "# Source Named Index\nMust not clobber generated index.\n"),
        }
        ocr.convert = lambda pdf, lang, force_ocr, min_words: payloads[pdf.name]

        self.assertEqual(ocr.convert_folder(src, out, "es", False, 50, False), 0)
        self.assertEqual(sorted(p.name for p in out.iterdir()), ["Tema.md", "index-2.md", "index.md", "tema-2.md"])
        self.assertIn("Upper case stem content.", (out / "Tema.md").read_text(encoding="utf-8"))
        self.assertIn("Lower case stem content.", (out / "tema-2.md").read_text(encoding="utf-8"))
        self.assertIn("Must not clobber generated index.", (out / "index-2.md").read_text(encoding="utf-8"))
        idx = (out / "index.md").read_text(encoding="utf-8")
        self.assertIn("- File: `Tema.md`", idx)
        self.assertIn("- File: `tema-2.md`", idx)
        self.assertIn("- File: `index-2.md`", idx)

    def test_headings_are_guessed_when_the_text_has_none(self) -> None:
        body = ["Un proceso tiene su propia memoria y el sistema operativo lo planifica.",
                "Los hilos de un mismo proceso comparten esa memoria.", "Por eso hay que sincronizarlos.", "Fin del bloque."]
        text = "\n".join(["Apuntes de clase de PSP.", "Tema 2 Procesos", *body, "2.1 Estados de un proceso", *body,
                          "Pasos para lanzarlo:", "1. Crear el objeto", "2. Arrancar el hilo", "3. Esperar el final",
                          "HILOS Y CONCURRENCIA", *body, "int x = 3;", "SELECT A FROM B;", *body]) + "\n"
        secs = ocr.extract_sections(text)
        self.assertEqual([s.heading for s in secs], ["(before the first heading)", "~ Tema 2 Procesos",
                                                     "~ 2.1 Estados de un proceso", "~ HILOS Y CONCURRENCIA"])
        self.assertEqual([(s.start_line, s.end_line) for s in secs], [(1, 1), (2, 6), (7, 15), (16, 26)])
        self.assertEqual(sum(s.words for s in secs), ocr.word_count(text))

    def test_guessing_gives_up_on_lists_and_noise(self) -> None:
        steps = "\n".join(f"{i}. Paso Numero {i}" for i in range(1, 9))
        caps = "\n".join(["AVISO IMPORTANTE", "NO CORRER", "SALIDA NORTE", "ZONA AZUL", "fin"])
        for text in (steps, caps, "Solo un TITULO\ny texto normal.", ""):
            with self.subTest(text=text[:20]):
                self.assertEqual([s.heading for s in ocr.extract_sections(text)], ["(no headings)"])
        with_marks = "# Real\nTEMA 1 HILOS\ntexto\n2.1 Otra cosa\ntexto\n"
        self.assertEqual([s.heading for s in ocr.extract_sections(with_marks)], ["# Real"])

    def test_raw_form_feeds_do_not_shift_line_numbers(self) -> None:
        # --raw keeps OCR/pdfminer page breaks (\f): str.splitlines counts them as lines, grep/editors do not
        src, out = self.tmp / "pdfs", self.tmp / "out"
        self._pdf(src, "x.pdf")
        ocr.convert = lambda pdf, lang, force_ocr, min_words: ("markitdown", "# A\nuno\x0cdos\r\n## B\ntres\n")
        self.assertEqual(ocr.convert_folder(src, out, "es", False, 50, True), 0)
        md_lines = (out / "x.md").read_text(encoding="utf-8").split("\n")
        self.assertEqual(md_lines.index("## B") + 1, 3)
        idx = (out / "index.md").read_text(encoding="utf-8")
        self.assertIn("| # A | 1–2 | 2 |", idx)  # word_count skips the heading markup
        self.assertIn("| ## B | 3–4 | 1 |", idx)
        self.assertIn("Lines: 4", idx)

    def test_empty_folder_errors_cleanly(self) -> None:
        empty = self.tmp / "empty"
        empty.mkdir()
        self._pdf(empty / "sub", "only_nested.pdf")
        res = subprocess.run(
            [sys.executable, str(SKILL_DIR / "scripts" / "ocr_pdf.py"), str(empty), "-o", str(self.tmp / "out")],
            capture_output=True, text=True,
        )
        self.assertEqual(res.returncode, 2)
        self.assertIn("no PDF files found", res.stderr)


if __name__ == "__main__":
    unittest.main()
