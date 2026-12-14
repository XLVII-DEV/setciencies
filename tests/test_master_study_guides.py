"""Standalone unit tests for setciencies (build_guide.py, verify_html_quiz.py, and template.html)."""

from __future__ import annotations

import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
BUILD_PATH = SKILL_DIR / "scripts" / "build_guide.py"
VERIFY_PATH = SKILL_DIR / "scripts" / "verify_html_quiz.py"
EXAMPLES_DIR = SKILL_DIR / "examples"
EXAMPLE_SLOTS = EXAMPLES_DIR / "cs_acid_transactions.slots.txt"


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


guide_builder = _load_module("build_guide", BUILD_PATH)
quiz_verifier = _load_module("verify_html_quiz", VERIFY_PATH)


class StudyGuidesTests(unittest.TestCase):
    def test_all_examples_compile_verify_and_roundtrip(self) -> None:
        slot_files = sorted(EXAMPLES_DIR.glob("*.slots.txt"))
        self.assertGreaterEqual(len(slot_files), 2)
        node_bin = shutil.which("node")

        with tempfile.TemporaryDirectory() as tmp:
            for slot_file in slot_files:
                out_html = Path(tmp) / f"{slot_file.stem}.html"
                extracted = Path(tmp) / f"{slot_file.stem}.extracted.txt"
                rebuilt = Path(tmp) / f"{slot_file.stem}.rebuilt.html"

                mode = guide_builder.detect_slots_mode(
                    guide_builder.parse_slots(slot_file.read_text(encoding="utf-8"))
                )
                guide_builder.build(slot_file, out_html)
                if mode == "activities":
                    rep = quiz_verifier.verify_html_file(out_html, strict_activities=True)
                else:
                    rep = quiz_verifier.verify_html_file(out_html, min_questions=12, strict_guide=True, min_per_level=4)
                self.assertTrue(rep["ok"], msg=f"{slot_file.name} errors: {rep['errors']}")

                guide_builder.extract_slots_from_html(out_html, extracted)
                guide_builder.build(extracted, rebuilt)
                self.assertEqual(out_html.read_text(encoding="utf-8"), rebuilt.read_text(encoding="utf-8"))

                html_text = out_html.read_text(encoding="utf-8")
                if mode == "guide":
                    self.assertIn("btnExportAnki", html_text)
                    self.assertIn("btnExamMode", html_text)
                else:
                    self.assertIn("sol-toggle", html_text)
                    self.assertIn("approach-hint", html_text)
                self.assertNotIn("btnPrint", html_text)
                self.assertIn('<svg class="ico', html_text)
                for banned_emoji in ("\U0001f319", "\u2600\ufe0f", "\U0001f5a8", "\U0001f4c4", "\u23f1", "\U0001f4e5", "\u274c", "\u2705"):
                    self.assertNotIn(banned_emoji, html_text)

                if node_bin:
                    js_file = Path(tmp) / f"{slot_file.stem}.js"
                    js_file.write_text(re.findall(r"<script>(.*?)</script>", html_text, re.S)[-1], encoding="utf-8")
                    res = subprocess.run([node_bin, "--check", str(js_file)], capture_output=True, text=True)
                    self.assertEqual(res.returncode, 0, msg=res.stderr)

    def test_presets_and_seven_languages(self) -> None:
        base_raw = EXAMPLE_SLOTS.read_text(encoding="utf-8")
        with tempfile.TemporaryDirectory() as tmp:
            for preset in ("warm-serif", "ink-editorial", "slate-tech"):
                raw = base_raw.replace('"themePreset": "warm-serif"', f'"themePreset": "{preset}"')
                p = Path(tmp) / f"{preset}.slots.txt"
                p.write_text(raw, encoding="utf-8")
                out = Path(tmp) / f"{preset}.html"
                guide_builder.build(p, out)
                self.assertIn(f'data-preset="{preset}"', out.read_text(encoding="utf-8"))

            bad_raw = base_raw.replace('"themePreset": "warm-serif"', '"themePreset": "neon-cyber"')
            bad_p = Path(tmp) / "bad_preset.slots.txt"
            bad_p.write_text(bad_raw, encoding="utf-8")
            with self.assertRaises(SystemExit):
                guide_builder.build(bad_p, Path(tmp) / "bad.html")

            for lang in ("en", "es", "ca", "fr", "de", "pt", "it"):
                l_raw = base_raw.replace('"lang": "en"', f'"lang": "{lang}"')
                lp = Path(tmp) / f"{lang}.slots.txt"
                lp.write_text(l_raw, encoding="utf-8")
                out = Path(tmp) / f"{lang}.html"
                guide_builder.build(lp, out)
                self.assertIn(f'<html lang="{lang}"', out.read_text(encoding="utf-8"))

    def test_edge_cases_english_hints_and_atomic_cli_write(self) -> None:
        base_raw = EXAMPLE_SLOTS.read_text(encoding="utf-8")
        with tempfile.TemporaryDirectory() as tmp:
            edge_raw = (
                base_raw.replace(
                    '"title": "Study Guide · Database Transactions & ACID Guarantees"',
                    '"title": "Test {{slot.teoria}} Guide"',
                )
                .replace(
                    '<h2 id="h-lifecycle">Why Transactions Exist &amp; How They Execute</h2>',
                    '<h2 id="h-lifecycle">C++ &amp; Java &lt;T&gt;</h2>',
                )
                .replace("<pre><code>", "<pre><code>const tpl = '{{user.name}}';\n")
                .replace('"Atomicity"', '"List<String>"')
                .replace('"Schema Consistency checks"', '"List<Integer>"')
            )
            edge_slots = Path(tmp) / "edge.slots.txt"
            edge_slots.write_text(edge_raw, encoding="utf-8")
            edge_html = Path(tmp) / "edge.html"
            guide_builder.build(edge_slots, edge_html)
            html_out = edge_html.read_text(encoding="utf-8")
            self.assertIn("C++ &amp; Java &lt;T&gt;", html_out)
            self.assertNotIn("&amp;amp;", html_out)
            self.assertIn("{{user.name}}", html_out)
            meta_json = json.loads(
                html_out.split('<script type="application/json" id="guide-meta">')[1].split("</script>")[0]
            )
            self.assertEqual(meta_json["title"], "Test {{slot.teoria}} Guide")
            rep = quiz_verifier.verify_html_file(edge_html, min_questions=12, strict_guide=True, min_per_level=4)
            self.assertTrue(rep["ok"], msg=f"Unexpected errors: {rep['errors']}")

            # Booleans rejected and 4/5 letter bias caught with English AI Fix hints
            rep_bool = quiz_verifier.audit_quiz(
                [{"id": "q1", "level": True, "q": "Q?", "options": ["A", "B"], "correct": True, "why": "x"}],
                min_questions=1,
            )
            self.assertFalse(rep_bool["ok"])
            short_b = [
                {"id": f"b{i}", "q": f"Q{i}", "options": ["Opt A1", "Opt B2", "Opt C3", "Opt D4"], "correct": 1 if i < 4 else 0}
                for i in range(5)
            ]
            rep_b = quiz_verifier.audit_quiz(short_b, min_questions=5)
            self.assertFalse(rep_b["ok"])
            self.assertTrue(any("AI Fix:" in e for e in rep_b["errors"]))

            # Atomic CLI build does not leave broken file on disk
            failing = Path(tmp) / "fail.slots.txt"
            failing.write_text(
                base_raw.replace(
                    '<span class="slot" data-ans="COMMIT"></span>',
                    '<span class="slot" data-ans="MISSING_CHIP"></span>',
                ),
                encoding="utf-8",
            )
            never_written = Path(tmp) / "should_not_exist.html"
            res = subprocess.run(
                [sys.executable, str(BUILD_PATH), str(failing), "-o", str(never_written), "--min-questions", "12"],
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(res.returncode, 0)
            self.assertFalse(never_written.exists())
            self.assertIn("AI Fix:", res.stdout + res.stderr)
            self.assertIn("[NOT SAVED]", res.stdout)

            # Legacy Windows pipe encoding (cp1252) must not crash on non-ASCII output
            env = dict(os.environ, PYTHONIOENCODING="cp1252")
            res_cp = subprocess.run(
                [sys.executable, str(BUILD_PATH), str(failing), "-o", str(never_written), "--min-questions", "12"],
                capture_output=True,
                env=env,
            )
            self.assertNotIn(b"UnicodeEncodeError", res_cp.stderr)
            self.assertIn(b"AI Fix:", res_cp.stdout)

    def test_quiz_audit_rejects_letter_bias_and_too_few_questions(self) -> None:
        biased = [
            {"id": f"q{i}", "level": i % 3 + 1, "q": f"Question number {i}?",
             "options": [f"Alpha {i}", f"Bravo {i}", f"Charlie {i}", f"Delta {i}"],
             "correct": 0, "why": "Rule. Distractor."}
            for i in range(12)
        ]
        report = quiz_verifier.audit_quiz(biased, min_questions=12)
        self.assertFalse(report["ok"])
        self.assertTrue(report["errors"])

        too_few = quiz_verifier.audit_quiz(biased[:3], min_questions=12)
        self.assertFalse(too_few["ok"])
        self.assertTrue(any("minimum" in e for e in too_few["errors"]))

    def test_exercise_data_ref_must_point_to_existing_card(self) -> None:
        base = EXAMPLE_SLOTS.read_text(encoding="utf-8")
        self.assertIn('data-ref="t-lifecycle"', base)
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "bad.slots.txt"
            bad.write_text(base.replace('data-ref="t-lifecycle"', 'data-ref="t-missing"'), encoding="utf-8")
            out = Path(tmp) / "bad.html"
            res = subprocess.run([sys.executable, str(BUILD_PATH), str(bad), "-o", str(out)], capture_output=True, text=True)
            self.assertNotEqual(res.returncode, 0)
            self.assertFalse(out.exists())
            self.assertIn("t-missing", res.stdout + res.stderr)

    def test_block2_shuffle_is_permutation_and_avoids_gap_order(self) -> None:
        node_bin = shutil.which("node")
        if not node_bin:
            self.skipTest("node not installed")
        template = (SKILL_DIR / "assets" / "template.html").read_text(encoding="utf-8")
        match = re.search(r"const shuffleChildren = .*?\n  \};", template, re.S)
        self.assertIsNotNone(match, "shuffleChildren not found in template.html")
        script = match.group(0) + """
const parent = { kids: [], appendChild(el) { this.kids.push(el); } };
for (let run = 0; run < 500; run++) {
  const items = ['a', 'b', 'c'].map(v => ({ v }));
  parent.kids = [];
  shuffleChildren(parent, items, items);
  const out = parent.kids.map(k => k.v);
  if (out.slice().sort().join() !== 'a,b,c') throw new Error('not a permutation: ' + out);
  if (out.join() === 'a,b,c') throw new Error('kept original order');
}
const single = { kids: [], appendChild(el) { this.kids.push(el); } };
shuffleChildren(single, [{ v: 'x' }], null);
if (single.kids.length !== 0) throw new Error('single item should be left untouched');
"""
        res = subprocess.run([node_bin, "-e", script], capture_output=True, text=True)
        self.assertEqual(res.returncode, 0, res.stderr)

    def test_ocr_pdf_backend_selection(self) -> None:
        ocr = _load_module("ocr_pdf", SKILL_DIR / "scripts" / "ocr_pdf.py")
        self.assertEqual(ocr.lang_codes("es"), ("spa", "es-ES"))
        self.assertEqual(ocr.lang_codes("xx"), ("xx", "xx"))
        self.assertTrue(ocr.is_scanned("", 3, 50))
        self.assertFalse(ocr.is_scanned("palabra " * 200, 3, 50))

        with tempfile.TemporaryDirectory() as tmp:
            pdf = Path(tmp) / "f.pdf"
            pdf.write_bytes(b"%PDF-1.4 /Type /Page /Type /Pages /Type /Page")
            self.assertEqual(ocr.count_pages(pdf), 2)

            orig_md, orig_backends = ocr.try_markitdown, ocr.OCR_BACKENDS
            try:
                # Scanned: MarkItDown empty -> first working OCR backend wins
                ocr.try_markitdown = lambda p: ""
                ocr.OCR_BACKENDS = [("none", lambda p, l: None), ("fake", lambda p, l: "texto reconocido " * 5)]
                self.assertEqual(ocr.convert(pdf, "es", False, 50)[0], "fake")
                # Short digital PDF: OCR recovers less text -> keep MarkItDown
                ocr.try_markitdown = lambda p: "texto digital corto con varias palabras"
                ocr.OCR_BACKENDS = [("fake", lambda p, l: "texto")]
                self.assertEqual(ocr.convert(pdf, "es", False, 50)[0], "markitdown")
                # No backend and nothing extracted -> exit code 2
                ocr.try_markitdown = lambda p: None
                ocr.OCR_BACKENDS = [("none", lambda p, l: None)]
                with self.assertRaises(SystemExit) as cm:
                    ocr.convert(pdf, "es", False, 50)
                self.assertEqual(cm.exception.code, 2)
            finally:
                ocr.try_markitdown, ocr.OCR_BACKENDS = orig_md, orig_backends

        raw = "\n".join([
            "TEMA 8 •", "| col | --- |", "• Vaciado venoso centrípeto (figura 2).", "Figura 2. Vaciado venoso.",
            "117", "TEMA 8 •", "La figura 3 muestra el ciático.", "TEMA 8 •", "", "", "~ .",
        ])
        cleaned = ocr.clean_text(raw)
        self.assertIn("• Vaciado venoso centrípeto (figura 2).", cleaned)  # body line with inline ref kept
        self.assertIn("La figura 3 muestra el ciático.", cleaned)  # sentence mentioning a figure kept
        self.assertNotIn("Figura 2. Vaciado venoso.", cleaned)  # caption dropped
        self.assertNotIn("117", cleaned)  # page number dropped
        self.assertNotIn("---", cleaned)
        self.assertEqual(cleaned.count("TEMA 8 •"), 1)  # repeated header kept once

    def test_activities_presets_languages_and_validation(self) -> None:
        act_slots = EXAMPLES_DIR / "cs_acid_activities.slots.txt"
        base_raw = act_slots.read_text(encoding="utf-8")
        with tempfile.TemporaryDirectory() as tmp:
            for preset in ("warm-serif", "ink-editorial", "slate-tech"):
                p = Path(tmp) / f"{preset}.slots.txt"
                p.write_text(base_raw.replace('"themePreset":"slate-tech"', f'"themePreset":"{preset}"'), encoding="utf-8")
                out = Path(tmp) / f"{preset}.html"
                self.assertEqual(guide_builder.build(p, out, quiet=True), "activities")
                self.assertIn(f'data-preset="{preset}"', out.read_text(encoding="utf-8"))

            for lang in ("en", "es", "ca", "fr", "de", "pt", "it"):
                lp = Path(tmp) / f"{lang}.slots.txt"
                lp.write_text(base_raw.replace('"lang":"en"', f'"lang":"{lang}"'), encoding="utf-8")
                out = Path(tmp) / f"{lang}.html"
                guide_builder.build(lp, out, quiet=True)
                txt = out.read_text(encoding="utf-8")
                self.assertIn(f'<html lang="{lang}"', txt)
                if lang == "es":
                    self.assertIn("Posibles soluciones", txt)

            # Mixing study-guide and activities slots is rejected
            mixed = Path(tmp) / "mixed.slots.txt"
            mixed.write_text(base_raw + "\n<!-- @slot theory -->\n<p>x</p>\n", encoding="utf-8")
            with self.assertRaises(SystemExit):
                guide_builder.parse_slots(mixed.read_text(encoding="utf-8"))

            # Missing .approach-hint or .solutions-panel fails audit
            no_hint = Path(tmp) / "no_hint.slots.txt"
            no_hint.write_text(base_raw.replace('class="approach-hint"', 'class="plain-box"', 1), encoding="utf-8")
            with self.assertRaises(SystemExit):
                guide_builder.build(no_hint, Path(tmp) / "no_hint.html", quiet=True)

            # Solutions must start hidden; class names in prose do not count as components
            no_hidden = Path(tmp) / "no_hidden.slots.txt"
            no_hidden.write_text(base_raw.replace('class="solutions-panel" hidden', 'class="solutions-panel"', 1), encoding="utf-8")
            with self.assertRaisesRegex(SystemExit, "shows its solutions"):
                guide_builder.build(no_hidden, Path(tmp) / "no_hidden.html", quiet=True)
            prose = Path(tmp) / "prose.slots.txt"
            prose.write_text(base_raw.replace('class="btn primary sol-toggle"', 'class="btn primary"', 1)
                             .replace('<h2', '<p>The <code>.sol-toggle</code> button reveals them.</p><h2', 1), encoding="utf-8")
            with self.assertRaisesRegex(SystemExit, "sol-toggle"):
                guide_builder.build(prose, Path(tmp) / "prose.html", quiet=True)

            # Source grounding checks activity src-tag[data-quote]
            src_md = Path(tmp) / "notes.md"
            src_md.write_text("Under READ COMMITTED each statement sees a fresh snapshot of committed data.", encoding="utf-8")
            grounded = Path(tmp) / "grounded.slots.txt"
            grounded.write_text(
                base_raw.replace(
                    '<span class="src-tag">Source: Isolation &amp; Concurrency</span>',
                    '<span class="src-tag" data-quote="Under READ COMMITTED each statement sees a fresh snapshot">Source: Isolation</span>',
                ),
                encoding="utf-8",
            )
            guide_builder.build(grounded, Path(tmp) / "grounded.html", quiet=True, sources=[src_md])
            ungrounded = Path(tmp) / "ungrounded.slots.txt"
            ungrounded.write_text(
                base_raw.replace(
                    '<span class="src-tag">Source: Isolation &amp; Concurrency</span>',
                    '<span class="src-tag" data-quote="This sentence is nowhere in the course material">Source: Isolation</span>',
                ),
                encoding="utf-8",
            )
            with self.assertRaises(SystemExit):
                guide_builder.build(ungrounded, Path(tmp) / "ungrounded.html", quiet=True, sources=[src_md])


if __name__ == "__main__":
    unittest.main()
