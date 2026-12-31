"""Real-browser runtime tests for assets/template.html (P1 CSP hash, R4 copy, R6 Block 2).

Runs the compiled example in every engine available: headless Chrome/Chromium/Edge (CI on
Linux, Windows and macOS) and, on macOS, WebKit through tests/webkit_dump.swift. Skips when
none is installed. tests/fixtures/browser_checks.js is injected after the engine with its own
sha256 added to the CSP, plus one unhashed script that the CSP must block.
"""

from __future__ import annotations

import html
import importlib.util
import json
import os
import re
import uuid
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Dict, List, Optional, Tuple

SKILL_DIR = Path(__file__).resolve().parent.parent


def _load(name: str, rel: str):
    spec = importlib.util.spec_from_file_location(name, SKILL_DIR / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


builder = _load("build_guide_b", "scripts/build_guide.py")
verifier = _load("verify_html_quiz_b", "scripts/verify_html_quiz.py")

# Two extra activities: exA/exB test cross-exercise drops; exB's <select> has no empty option.
FIXTURE_EXERCISES = """
<div class="exercise" id="exA" data-id="ex-a" data-ref="t-lifecycle">
  <p>A: <span class="slot" data-ans="alpha"></span> <input class="field" type="text" data-ans="omega" aria-label="A2"></p>
  <div class="chip-bank"><span class="chip" data-val="alpha">alpha</span><span class="chip" data-val="beta">beta</span></div>
  <button class="btn primary check" type="button">Check</button><div class="feedback"></div>
</div>
<details class="oral-check"><summary>Half?</summary><div class="oral-ans">It is <math alttext="1/2"><mfrac><mn>1</mn><mn>2</mn></mfrac></math>.</div></details>
<div class="exercise" id="exB" data-ref="t-lifecycle">
  <p>B: <span class="slot" data-ans="gamma"></span>
  <select class="field" data-ans="x"><option value="x">x</option><option value="y">y</option></select></p>
  <div class="chip-bank"><span class="chip" data-val="gamma">gamma</span><span class="chip" data-val="delta">delta</span></div>
  <button class="btn primary check" type="button">Check</button><div class="feedback"></div>
</div>
"""
# Content outside the usual cards, and an exercise tied to no topic: the pages must still show all of it
LOOSE_THEORY = "<p>LOOSE-BEFORE</p>\n"
# Phone layout: a table with a formula and an empty header, and a wide diagram inside an oral check
PHONE_THEORY = (
    '<table id="phoneTable"><thead><tr><th>Case</th><th><math alttext="1/2"><mfrac><mn>1</mn><mn>2</mn></mfrac></math></th>'
    '<th></th></tr></thead><tbody><tr><td>a</td><td>b</td><td>c</td></tr></tbody>'
    '<tfoot><tr><td>sum</td><td>d</td><td>e</td></tr></tfoot></table>'
    '<details class="oral-check"><summary>Wide?</summary><div class="oral-ans"><figure class="diagram">'
    '<svg viewBox="0 0 800 100"><rect width="10" height="10" style="fill:var(--ink)"/></svg></figure></div></details>'
)
CAPITALS = ''.join(f'<div class="key-takeaway" id="cap{i}"><strong>Idea:</strong> {text}</div>'
                   for i, text in enumerate(("cómodo primero", "<code>start</code> crea", "pH bajo", "¿por qué?")))
CAPITALS += ('<div class="callout trap" id="cap4"><strong>Idea:</strong> apretar las baquetas.</div>'
             '<p id="cap5">Un <strong>Idea:</strong> dentro de la frase.</p>'
             '<p id="cap6">Frase. <strong>Idea:</strong> tras un punto.</p>')
LOOSE_THEORY_END = '<div class="callout">LOOSE-BETWEEN</div>\n'
LOOSE_PRACTICE = """
<h3>LOOSE-PRACTICE</h3>
<div class="exercise" id="exSolo"><p>NO-REF <input class="field" type="text" data-ans="yes" aria-label="Solo"></p>
  <button class="btn primary check" type="button">Check</button><div class="feedback"></div></div>
<div class="callout" id="looseTail">LOOSE-TAIL</div>
"""
ROGUE_SCRIPT = "<script>document.documentElement.dataset.rogue = '1';</script>"


def _chrome_binary() -> Optional[str]:
    candidates = [
        os.environ.get("CHROME_BIN"),
        shutil.which("google-chrome"), shutil.which("google-chrome-stable"),
        shutil.which("chromium"), shutil.which("chromium-browser"), shutil.which("chrome"),
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Chromium.app/Contents/MacOS/Chromium",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    ]
    return next((c for c in candidates if c and Path(c).exists()), None)


def _engines() -> List[str]:
    found = []
    if _chrome_binary():
        found.append("chrome")
    if sys.platform == "darwin" and shutil.which("swift"):
        found.append("webkit")
    only = os.environ.get("STUDY_GUIDES_BROWSER")
    return [e for e in found if not only or e == only]


def _dump_dom(engine: str, page: Path, workdir: Path) -> str:
    if engine == "chrome":
        cmd = [
            _chrome_binary(), "--headless=new", "--disable-gpu", "--no-sandbox", "--no-first-run",
            "--no-default-browser-check", f"--user-data-dir={workdir / 'profile'}",
            "--virtual-time-budget=5000", "--dump-dom", page.as_uri(),
        ]
    else:
        cmd = ["swift", str(SKILL_DIR / "tests" / "webkit_dump.swift"), str(page), "6"]  # C9 check waits a timer tick; hidden pages get slow timers
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", timeout=180)
    if res.returncode != 0:
        raise AssertionError(f"{engine} failed ({res.returncode}): {res.stderr[-800:]}")
    return res.stdout


def _build_fixture(workdir: Path) -> Path:
    src = (SKILL_DIR / "examples" / "cs_acid_transactions.slots.txt").read_text(encoding="utf-8")
    src = src.replace("<!-- @slot quiz -->", FIXTURE_EXERCISES + LOOSE_PRACTICE + "\n<!-- @slot quiz -->", 1)
    src = src.replace('<section class="card" id="t-lifecycle">', LOOSE_THEORY + '<section class="card" id="t-lifecycle">LOOSE-TEXT', 1)
    src = src.replace('<section class="card" id="t-isolation">', LOOSE_THEORY_END + '<section class="card" id="t-isolation">', 1)
    # F8 · a code block inside an oral check gets a Copy button and an id: neither may reach its flashcard
    src = src.replace('<section class="card" id="t-isolation">', '<section class="card" id="t-isolation">'
                      '<details class="oral-check"><summary>Code?</summary><div class="oral-ans">'
                      '<pre id="oralPre"><code>x</code></pre></div></details>', 1)
    at = src.index('</section>', src.index('<section class="card" id="t-isolation">'))  # after the card's own content
    src = src[:at] + PHONE_THEORY + CAPITALS + src[at:]
    # Fresh storageKey per run: file:// pages share localStorage, and Block 2 answers now persist
    key = f"browser_test_{uuid.uuid4().hex[:12]}"
    src = src.replace('"storageKey": "study_cs_acid_v1"', f'"storageKey": "{key}"', 1)
    slots = workdir / "fixture.slots.txt"
    slots.write_text(src, encoding="utf-8")
    page = workdir / "fixture.html"
    builder.build(slots, page, quiet=True)
    checks = (SKILL_DIR / "tests" / "fixtures" / "browser_checks.js").read_text(encoding="utf-8")
    doc = page.read_text(encoding="utf-8")
    # C1 · seed a saved answer before the engine: first level-1 question marked correct (ok=true)
    # while pickedIdx points to a wrong option, as if the author reordered the options afterwards
    quiz = json.loads(re.search(r'id="quiz-data"[^>]*>(.*?)</script>', doc, re.S).group(1))
    q = next(q for q in quiz if q.get("level") == 1)
    # A second question saved with its option text, graded against an older (wrong) key: it must be re-graded
    q2 = [x for x in quiz if x.get("level") == 1][1]
    saved = {"answered": {q["id"]: {"pickedIdx": (q["correct"] + 1) % len(q["options"]), "ok": True},
                          q2["id"]: {"pickedIdx": q2["correct"], "ok": False, "picked": q2["options"][q2["correct"]]}},
             # F4 · exA saved under its data-id; the example's exercise #0 in the old by-position format
             "practice": {"id:ex-a": {"slots": ["alpha"], "inputs": [""], "done": False},
                          "0": {"slots": ["x", "", ""], "inputs": ["", "typed"], "done": False}}}
    seed = f"localStorage.setItem({json.dumps(key)}, {json.dumps(json.dumps(saved))});"
    doc = re.sub(r"(script-src 'sha256-[^']+')",
                 lambda m: f"{m.group(1)} {verifier.csp_script_hash(checks)} {verifier.csp_script_hash(seed)}", doc, count=1)
    doc = doc.replace("</head>", f"<script>{seed}</script>\n</head>", 1)
    doc = doc.replace("</body>", f"{ROGUE_SCRIPT}\n<script>{checks}</script>\n</body>", 1)
    page.write_text(doc, encoding="utf-8", newline="\n")
    return page


class BrowserRuntime(unittest.TestCase):
    results: Dict[str, Dict[str, object]] = {}

    @classmethod
    def setUpClass(cls) -> None:
        engines = _engines()
        if os.environ.get("REQUIRE_CHROME") and "chrome" not in engines:
            raise RuntimeError("REQUIRE_CHROME is set but no headless Chrome/Chromium/Edge was found")
        if not engines:
            raise unittest.SkipTest("no headless Chrome/Chromium/Edge or macOS WebKit (swift) available")
        cls._tmp = tempfile.TemporaryDirectory()
        workdir = Path(cls._tmp.name)
        page = _build_fixture(workdir)
        for engine in engines:
            dom = _dump_dom(engine, page, workdir)
            found = re.findall(r'<pre id="__checks">(.*?)</pre>', dom, re.DOTALL)
            m = found[-1] if found else None
            cls.results[engine] = json.loads(html.unescape(m)) if m else {"error": "no #__checks in DOM (engine or checks script did not run)"}

    @classmethod
    def tearDownClass(cls) -> None:
        if hasattr(cls, "_tmp"):
            cls._tmp.cleanup()

    def _check(self, *keys: str) -> None:
        for engine, res in self.results.items():
            with self.subTest(engine=engine):
                self.assertNotIn("error", res, res.get("error"))
                for key in keys:
                    self.assertIs(res.get(key), True, f"{engine}: {key} -> {res}")

    def test_engine_runs_and_unhashed_script_is_blocked(self) -> None:  # P1
        self._check("engineRan", "unhashedScriptBlocked")

    def test_select_starts_on_placeholder(self) -> None:  # R6.2
        self._check("selectsStartEmpty")

    def test_drop_only_accepts_chips_of_same_exercise(self) -> None:  # R6.1
        self._check("crossExerciseDropRejected", "freeTextDropRejected", "sameExerciseDropAccepted")

    def test_reset_clears_picked_chip_and_fields(self) -> None:  # R6.3
        self._check("resetClearsPickedChip", "resetClearsFields")

    def test_practice_answers_persist_with_progress_badge(self) -> None:  # A7
        self._check("practiceAnswerPersisted", "practiceProgressShown", "resetForgetsSavedAnswers")

    def test_mock_exam_and_tab_keyboard(self) -> None:  # A9 / A10
        self._check("tabsArrowKeys", "mockShowsAllLevels", "mockReportShown")

    def test_saved_correct_answer_shows_no_cross(self) -> None:  # C1
        self._check("savedCorrectShowsNoCross", "correctedKeyRegradesSaved")

    def test_typing_is_saved_without_blur(self) -> None:  # C10
        self._check("typingSavedWithoutBlur")

    def test_block2_reset_confirms_inline_and_keeps_quiz(self) -> None:  # F2
        self._check("resetPracticeAsksFirst", "resetPracticeEscapeKeeps", "resetPracticeCancelKeeps",
                    "resetPracticeClearsAll", "resetPracticeKeepsQuizAndTheme", "resetPracticeProgressAndFocus",
                    "resetNothingAnnounced")

    def test_global_reset_clears_blocks_2_and_3(self) -> None:  # F2
        self._check("resetAllClearsBlocks2And3")

    def test_exam_warning_survives_a_skipped_tick(self) -> None:  # C9
        self._check("examWarningNotMissed")

    def test_block2_keys_are_stable_and_legacy_migrates(self) -> None:  # F4
        self._check("savedByDataIdRestored", "legacyPositionMigrated", "practiceKeysUnique")

    def test_quiz_shortcuts(self) -> None:  # F8
        self._check("digitNeedsQuestion", "keysIgnoredInFields", "arrowOpensQuestionAndFocuses",
                    "browserShortcutsKept", "digitAnswers", "digitAnswersOnce", "arrowMovesOn", "arrowMovesBack",
                    "helpToggles")

    def test_pages_turn_and_lose_nothing(self) -> None:
        self._check("pagesTurn", "pagesLoseNothing", "linkOpensItsSheet", "theoryAndBack")

    def test_solved_exercise_survives_leaving_the_field(self) -> None:
        self._check("solvedSurvivesBlur")

    def test_flashcards(self) -> None:  # F8
        self._check("flashDeckComplete", "flashNoGradeBeforeAnswer", "flashAnswerShownAndFocused", "flashKnownSaved",
                    "flashReviewedComesBack", "flashDone", "flashRestarts", "flashLeavesOnTab", "flashCardsAreClean")

    def test_phone_tables_and_cloned_diagrams(self) -> None:
        self._check("tableLabelsReadFormulas", "tableNoEmptyLabels", "tablesStackOnlyOnPhones",
                    "flashcardsHaveNoZoomButton", "ankiHasNoButtonText")

    def test_tall_exercise_keeps_buttons_and_result_in_reach(self) -> None:
        self._check("checkShowsItsResult", "exerciseButtonsStickOnPhones")

    def test_text_under_a_label_starts_with_a_capital(self) -> None:
        self._check("capitalsUnderLabels")

    def test_index_leaves_out_the_block_prefix(self) -> None:
        self._check("indexHasNoBlockPrefix", "titlesHaveNoBlockPrefix")

    def test_home_index_lists_the_test_and_the_summary(self) -> None:
        self._check("indexEndsWithTestAndSummary")

    def test_progress_report_is_copied(self) -> None:
        self._check("progressReportComplete")

    def test_anki_export_keeps_formulas_readable(self) -> None:  # F7
        self._check("ankiFormulaAlttext")

    def test_copy_without_clipboard_api(self) -> None:  # R4
        self._check("copyFallbackExecCommand", "copyFallbackSelectsCode")


# Is the syllabus title on a sheet with at least one of its rows? Run after the engine has dealt the sheets.
SYLLABUS_CHECK = """
const rows = () => [...document.querySelectorAll('.bands > li')].some(n => n.getClientRects().length);
let result = 'no title';
for (let n = 0; n < 4 && result === 'no title'; n++) {
  if (document.querySelector('.toc-title').getClientRects().length) result = rows() ? 'together' : 'stranded';
  else document.querySelector('.turn-next').click();
}
document.body.insertAdjacentHTML('beforeend', `<pre id="__checks">${result}</pre>`);
"""


class SyllabusHeading(unittest.TestCase):
    """The sheets depend on the real window size, so each size is a new browser run (Chrome only)."""

    @unittest.skipUnless("chrome" in _engines(), "needs headless Chrome/Chromium/Edge")
    def test_heading_stays_with_its_list_at_any_window_height(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            page = Path(tmp) / "guide.html"
            # ten topics: a syllabus long enough to need a second sheet
            src = (SKILL_DIR / "examples" / "cs_acid_transactions.slots.txt").read_text(encoding="utf-8")
            extra = "".join(f'<section class="card" id="t-x{i}"><h2>Extra topic {i}</h2><p>Text.</p></section>' for i in range(8))
            slots = Path(tmp) / "long.slots.txt"
            slots.write_text(src.replace("<!-- @slot practice -->", extra + "\n<!-- @slot practice -->", 1), encoding="utf-8")
            builder.build(slots, page, quiet=True)
            doc = page.read_text(encoding="utf-8")
            doc = re.sub(r"(script-src 'sha256-[^']+')",
                         lambda m: f"{m.group(1)} {verifier.csp_script_hash(SYLLABUS_CHECK)}", doc, count=1)
            page.write_text(doc.replace("</body>", f"<script>{SYLLABUS_CHECK}</script></body>"), encoding="utf-8")
            for height in SYLLABUS_HEIGHTS:
                with self.subTest(height=height):
                    cmd = [_chrome_binary(), "--headless=new", "--disable-gpu", "--no-sandbox", "--no-first-run",
                           f"--user-data-dir={Path(tmp) / 'profile'}", f"--window-size=1440,{height}",
                           "--virtual-time-budget=5000", "--dump-dom", page.as_uri()]
                    dom = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", timeout=180).stdout
                    self.assertEqual(re.findall(r'<pre id="__checks">(.*?)</pre>', dom)[-1:], ["together"])


SYLLABUS_HEIGHTS = (600, 900, 1150, 1250)  # at 600 and from 1150 the list used to start on the next sheet


# What shows depends on the window: sticky exercise buttons, and which drawing of a two-layout diagram.
LAYOUT_CHECK = """
const shown = s => getComputedStyle(document.querySelector(s)).display !== 'none';
const small = innerWidth <= 700, tallScreen = innerHeight >= 700 && innerWidth <= 860;
const sticky = getComputedStyle(document.querySelector('.exercise .ex-actions')).position === 'sticky';
const ok = shown('figure.two-layouts > .diagram-tall') === small && shown('figure.two-layouts > .diagram-wide') === !small
  && sticky === tallScreen && !document.querySelector('figure.two-layouts .zoom-btn');
document.body.insertAdjacentHTML('beforeend', `<pre id="__checks">${ok ? 'ok' : [innerWidth, innerHeight, sticky].join(' ')}</pre>`);
"""
TWO_LAYOUTS = ('<figure class="diagram"><svg class="diagram-tall" viewBox="0 0 320 200"><rect width="10" height="10" style="fill:var(--ink)"/></svg>'
               '<svg class="diagram-wide" viewBox="0 0 720 100"><rect width="10" height="10" style="fill:var(--ink)"/></svg></figure>')


class LayoutBySize(unittest.TestCase):
    @unittest.skipUnless("chrome" in _engines(), "needs headless Chrome/Chromium/Edge")
    def test_diagram_drawing_and_sticky_buttons_follow_the_window(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            page = Path(tmp) / "guide.html"
            src = (SKILL_DIR / "examples" / "cs_acid_transactions.slots.txt").read_text(encoding="utf-8")
            slots = Path(tmp) / "two.slots.txt"
            slots.write_text(src.replace("<!-- @slot practice -->", f'<section class="card" id="t-two"><h2>Two</h2>{TWO_LAYOUTS}</section>\n<!-- @slot practice -->', 1), encoding="utf-8")
            builder.build(slots, page, quiet=True)
            doc = page.read_text(encoding="utf-8")
            doc = re.sub(r"(script-src 'sha256-[^']+')",
                         lambda m: f"{m.group(1)} {verifier.csp_script_hash(LAYOUT_CHECK)}", doc, count=1)
            page.write_text(doc.replace("</body>", f"<script>{LAYOUT_CHECK}</script></body>"), encoding="utf-8")
            for size in ("500,600", "500,950", "1440,900"):
                with self.subTest(size=size):
                    cmd = [_chrome_binary(), "--headless=new", "--disable-gpu", "--no-sandbox", "--no-first-run",
                           f"--user-data-dir={Path(tmp) / 'profile'}", f"--window-size={size}",
                           "--virtual-time-budget=5000", "--dump-dom", page.as_uri()]
                    dom = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", timeout=180).stdout
                    self.assertEqual(re.findall(r'<pre id="__checks">(.*?)</pre>', dom)[-1:], ["ok"])

    def test_wide_drawing_alone_is_rejected(self) -> None:
        errors, _ = verifier._audit_document_baseline('<figure class="diagram"><svg class="diagram-wide"></svg></figure>', ())
        self.assertTrue(any("no tall one" in e for e in errors), errors)


def _build_activities_fixture(workdir: Path) -> Path:
    src = (SKILL_DIR / "examples" / "cs_acid_activities.slots.txt").read_text(encoding="utf-8")
    key = f"act_browser_test_{uuid.uuid4().hex[:12]}"
    src = src.replace('"storageKey":"act_acid_en_v1"', f'"storageKey":"{key}"', 1)
    slots = workdir / "activities.slots.txt"
    slots.write_text(src, encoding="utf-8")
    page = workdir / "activities.html"
    builder.build(slots, page, quiet=True)
    checks = (SKILL_DIR / "tests" / "fixtures" / "activities_browser_checks.js").read_text(encoding="utf-8")
    doc = page.read_text(encoding="utf-8")
    doc = re.sub(
        r"(script-src 'sha256-[^']+')",
        lambda m: f"{m.group(1)} {verifier.csp_script_hash(checks)}",
        doc,
        count=1,
    )
    doc = doc.replace("</body>", f"{ROGUE_SCRIPT}\n<script>{checks}</script>\n</body>", 1)
    # Simulate a hand-edited page: act-3's panel loses `hidden`; the engine must still start it closed
    act3 = doc.index('id="act-3"')
    panel = doc.index('class="solutions-panel" hidden', act3)
    doc = doc[:panel] + 'class="solutions-panel"' + doc[panel + len('class="solutions-panel" hidden'):]
    page.write_text(doc, encoding="utf-8", newline="\n")
    return page


class ActivitiesBrowserRuntime(unittest.TestCase):
    results: Dict[str, Dict[str, object]] = {}

    @classmethod
    def setUpClass(cls) -> None:
        engines = _engines()
        if os.environ.get("REQUIRE_CHROME") and "chrome" not in engines:
            raise RuntimeError("REQUIRE_CHROME is set but no headless Chrome/Chromium/Edge was found")
        if not engines:
            raise unittest.SkipTest("no headless Chrome/Chromium/Edge or macOS WebKit (swift) available")
        cls._tmp = tempfile.TemporaryDirectory()
        workdir = Path(cls._tmp.name)
        page = _build_activities_fixture(workdir)
        for engine in engines:
            dom = _dump_dom(engine, page, workdir)
            found = re.findall(r'<pre id="__checks">(.*?)</pre>', dom, re.DOTALL)
            m = found[-1] if found else None
            cls.results[engine] = json.loads(html.unescape(m)) if m else {"error": "no #__checks in DOM"}

    @classmethod
    def tearDownClass(cls) -> None:
        if hasattr(cls, "_tmp"):
            cls._tmp.cleanup()

    def _check(self, *keys: str) -> None:
        for engine, res in self.results.items():
            with self.subTest(engine=engine):
                self.assertNotIn("error", res, res.get("error"))
                for key in keys:
                    self.assertIs(res.get(key), True, f"{engine}: {key} -> {res}")

    def test_activities_engine_csp_and_toggles(self) -> None:
        self._check(
            "engineRan",
            "unhashedScriptBlocked",
            "solutionsHiddenInitially",
            "solutionsOpenOnClick",
            "solutionsCloseOnSecondClick",
            "solutionsClosedWithoutHiddenAttr",
            "approachStartsClosed",
            "approachOpensOnClick",
            "swipeLeavesScrollersAlone", "turnSlidesBothSheets",
        )

    def test_activities_status_filter_and_reset(self) -> None:
        self._check(
            "statusPersisted",
            "badgeUpdated",
            "filterPendingHidesDone",
            "filterAllShowsAll",
            "resetClearsActivitiesKeepsTheme",
        )


if __name__ == "__main__":
    unittest.main()
