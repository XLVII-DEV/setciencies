# HTML Study Architecture Reference (`setciencies`)

All styling, dark mode, 3 theme presets, searchable sidebar (`/`), 1-click code copy, timed exam mode, Anki `.tsv` exporter, and Block 2/3 engines live in [`assets/template.html`](../assets/template.html). **Never rewrite CSS or JS by hand** — author only the 6 slots and compile with `scripts/build_guide.py`.

---

## 1. Visual Presets & Dark-Mode-Safe SVG Rules

Set `"themePreset"` inside `<!-- @slot meta -->`:

| Preset | Light Feel | Dark Feel | Ideal Domain |
| :--- | :--- | :--- | :--- |
| `warm-serif` *(default)* | Warm yellow paper `#fbf7ec` + Bronze `#8c5214` + Serif titles | Warm charcoal `#141310` + Ocre `#e5a94c` | General academic, reading-heavy courses |
| `ink-editorial` | Ivory `#fcfaf7` + Burgundy `#881337` + Serif titles | Deep slate `#121214` + Rose `#fb7185` | Law, History, Biology/Medicine, Humanities |
| `slate-tech` | Crisp white/slate `#f6f8fa` + Petrol `#0f5c73` + Geometric Sans | GitHub-dark `#0d1117` + Sky `#58a6ff` | Software Engineering, Cloud, Math, Physics |

> **Critical SVG rule**: inside inline `<svg>`, **always** use CSS variables via `style="fill:var(--ink)"`, `style="stroke:var(--border-strong)"`, `style="fill:var(--accent)"`. **Never** use hardcoded `#000`, `#1f2421`, or `black` (invisible in dark mode and rejected by `--strict-guide`).

---

## 2. Six-Slot Contract & Pedagogical Components

1. **`<!-- @slot meta -->`** (pure JSON):
   ```json
   {
     "lang": "en",
     "themePreset": "warm-serif",
     "title": "Study Guide · Topic",
     "topbarMeta": "Subject · Unit",
     "storageKey": "study_topic_v1",
     "sidebarFoot": "Course · Level"
   }
   ```
   - Built-in `UI_DEFAULTS` languages: `en`, `es`, `ca`, `fr`, `de`, `pt`, `it`.
   - Any label can be overridden via `"ui": {...}` (`index`, `closeIndex`, `skipToContent`, `filterPlaceholder`, `noMatches`, `dark`, `light`, `copy`, `copied`, `resetEx`, `resetPractice`, `resetAll`, `resetAsk`, `confirmReset`, `cancel`, `resetDone`, `nothingToReset`, `goTheory`, `backToActivity`, `start`, `theory`, `practice`, `quiz`, `sheet`, `practiceEyebrow`, `practiceTitle`, `quizEyebrow`, `quizTitle`, `sheetEyebrow`, `sheetTitle`, `level1`, `level2`, `level3`, `onlyWrong`, `reset`, `examMode`, `submitExam`, `timeLeft`, `mockExam`, `breakdown`, `exportAnki`, `score`, `grade`, `globalScore`, `toReview`, `noWrong`, `empty`, `allCorrect`, `correctCount`, `hint`, `flashcards`, `showAnswer`, `flashReview`, `flashKnown`, `flashDone`, `flashRestart`, `shortcuts`, `keyPick`, `keyMove`, `keyFlash`, `keyFilter`, `keyHelp`, `companion`).
   - Optional `"companion": "Activities_X.html"`: adds a link to the sister document at the end of the index (opens in a new tab). Plain file name in the same folder; the build warns if it is not there yet.
2. **`<!-- @slot hero -->`** (HTML): `.eyebrow`, `<h1>`, concise intro `<p>`, `.summary-strip > .pill-box > .pill-label + strong`.
3. **`<!-- @slot theory -->`** (HTML — **Block 1**, legacy alias `teoria`):
   - Wrap each subtopic in `<section class="card" id="t-slug">` with `<h2 id="h-slug">Title</h2>`.
   - **Pedagogical components**:
     - `<span class="src-tag">Source: Lecture 3</span>`: traceability badge.
     - `<ol class="step-trace"><li>...</li></ol>`: numbered whiteboard step-by-step execution or derivation trace.
     - `<div class="compare-grid"><div class="compare-box bad"><strong>Common mistake</strong>...</div><div class="compare-box good"><strong>Right way</strong>...</div></div>`: side-by-side mistake vs fix.
     - `<div class="callout">` and `<div class="callout trap"><strong>Exam trap:</strong> ...</div>`.
     - `<div class="key-takeaway"><strong>Key takeaway:</strong> ...</div>`: closing synthesis rule.
     - `<details class="oral-check"><summary>Question...</summary><div class="oral-ans">Model answer...</div></details>`: active recall card (automatically included in `Anki (.tsv)` export).
     - `<figure class="diagram"><svg ...>...</svg><figcaption>...</figcaption></figure>` and `<pre><code>...</code></pre>`.
     - `<math display="block" alttext="E = mc²">...</math>`: native MathML, rendered offline by every current browser and coloured by the theme. Building blocks: `<mi>` identifier, `<mn>` number, `<mo>` operator (`&lt;` for <), `<mrow>` group, `<mfrac>`, `<msup>`, `<msub>`, `<msubsup>`, `<msqrt>`, `<munderover>` (sums, integrals), `<mtable>/<mtr>/<mtd>` (matrices, systems), `<mtext>` words. Always set `alttext`: the Anki export replaces the formula with it (without it, 1/2 is exported as "12"). Theory is not printed, so repeat key formulas in the cheat-sheet.
4. **`<!-- @slot practice -->`** (HTML — **Block 2**, legacy alias `practica`):
   - `<div class="exercise" data-ref="t-related-card" data-hint="short hint" data-ok="Success message">` (`data-ref` = id of the Block 1 card that teaches it; adds a "Review theory" jump button) combining `.chip[data-val]` + `.slot[data-ans]`, `<input class="field" type="text" data-ans="a|b">`, and `<select class="field" data-ans="a"><option value="a">...</option></select>`, ending with `<button class="btn primary check" type="button">Check</button><div class="feedback"></div>`.
   - **Saved progress** (`localStorage`, key `practice`) is stored per exercise under `id:<data-id>` when the optional `data-id` is set (unique, `[A-Za-z0-9_.-]{1,64}`, checked by the build), else under `h:<hash>` of `data-ref` + every `data-ans` in order (identical exercises get `~2`, `~3`…). The wording is not hashed, so fixing a typo keeps progress; the position is not used, so inserting or reordering exercises moves nothing. Changing an exercise's answers without a `data-id` starts it fresh. Guides saved with the old by-position format (`"0"`, `"1"`…) migrate once on load.
5. **`<!-- @slot quiz -->`** (pure JSON, **no** `<script>` tags — **Block 3**):
   ```json
   [{"id": "n1_q1", "level": 1, "src": "Unit 1", "q": "Question...", "options": ["A", "B", "C", "D"], "correct": 2, "why": "Rule proving C is correct, and why the primary distractor fails."}]
   ```
   - Supports **Timed Exam Mode** (`1 min/question`, hides answers until submit, grades `/10`) and **Anki `.tsv` export**.
   - **Flashcards** (automatic, nothing to author): every `oral-check` plus every question, front → answer + `why`. "I know it" retires the card (saved in `localStorage` as `flashKnown`), "Review again" sends it to the back of the queue. Write `oral-check` questions that make sense on their own.
   - **Shortcuts** in Block 3: `→`/`←` highlight a question, `1`–`4` answer the highlighted one, `1`/`2` grade an open flashcard, `?` shows the help, `/` filters the index. Ignored inside text fields.
6. **`<!-- @slot cheat-sheet -->`** (HTML — **Block 4**, legacy alias `xuleta`): pure-HTML A4 tables and checklists.

### Reserved Template IDs (do not reuse inside slots)
`mainContent`, `inici`, `teoria`, `practica`, `autoavaluacio`, `xuleta`, `sidebar`, `sidebarBackdrop`, `navFilter`, `navList`, `navEmpty`, `btnToggleIndex`, `btnCloseIndex`, `btnTheme`, `themeLabel`, `examTimer`, `examTimerText`, `btnExamMode`, `btnSubmitExam`, `btnExportAnki`, `btnFlash`, `kbdHelp`, `quizScore`, `quizHost`, `btnOnlyWrong`, `btnResetQuiz`, `examReport`, `srLive`, `btnResetPractice`, `resetPracticeConfirm`, `resetPracticeAsk`, `btnResetAll`, `resetAllConfirm`, `resetAllAsk`, `guide-meta`, `quiz-data`.

---

## 3. Automated Checks Enforced by `--strict-guide`
1. **Offline & DOM/HTML Security** (one browser-accurate `HTMLParser` pass over tags, attributes, `<script>` and `<style>` bodies): `<html lang>` present, required 4 block containers `#teoria/#practica/#autoavaluacio/#xuleta`, zero external URLs (`http(s)://`, `//`, `\\`, in any attribute incl. `srcset`, and in CSS incl. comments/escapes/`@import`; plain `<a href>` links are allowed), zero `<iframe>/<object>/<embed>/<base>/<noscript>/<xmp>`, `on*=`, `javascript:`, non-image `data:` URIs (SVG `data:` only in `<img>`), extra `<script>`, `innerHTML/eval`, and dark-mode-safe SVGs. **CSP**: the build pins the engine with `script-src 'sha256-…'` (no `'unsafe-inline'`), so a script that slips through still cannot run; the verifier fails if the engine no longer matches its hash and warns on legacy `'unsafe-inline'` guides (rebuild them).
2. **Block 2 Solvability**: every `.exercise` has `.check`, `.feedback` and ≥ 1 gradable field; every `.slot[data-ans]` has a matching `.chip[data-val]` in its `.exercise`; every `<select data-ans>` has a matching `<option>` (an empty `—` placeholder is added at runtime if missing, so a select never starts on an answer); every `data-ref` points to an existing id (missing `data-ref` is a warning).
3. **Block 3 Anti-Bias Audit (Global & Per-Level `1`, `2`, `3`)**:
   - Enforces `--min-questions` and `--min-per-level` (`max(1, min_questions // 3)` default).
   - Letter caps/streaks are satisfied automatically by `build_guide.py` (auto-balance; `--no-balance` opts out). Caps any single letter at `35%` (`>= 6` questions) or `50%` (`4–5` questions) and forbids `>= 3` consecutive identical answer positions.
   - Caps longest-option correct hits at `30%` global / `35%` per level and flags length outliers (`>= 30` chars exceeding `1.20x max` or `1.35x mean`).
   - Rejects booleans in `correct`/`level`, duplicate/empty options, and giveaway options (*"All of the above"*); warns if `"why"` is `< 35` chars.
4. **Slot audit (in `build_guide.py`, before compiling)**: errors for unbalanced tags per slot (optional end tags like `</li>`, `</td>`, `</p>` may be omitted), ids reserved by the template (read from `assets/template.html`) or duplicated across slots, `<!-- @slot … -->` marker comments inside content (the word `@slot` in prose or `<code>` is fine), and `storageKey` outside `[A-Za-z0-9_.-]{1,64}` (a missing one is derived from the title with a warning: set it explicitly so editing the title never resets saved progress); warnings for cards without `.src-tag`, questions without `src`, and near-duplicate questions (≥ 90 % similar).
5. **Source grounding (`--sources FILE_OR_DIR ...`)**: every quiz `"quote"` and every `<span class="src-tag" data-quote="...">` must appear literally in the given `.md`/`.txt` sources (`*.slots.*` files are skipped). Matching ignores case, accents, punctuation, whitespace and OCR hyphenation; `…`/`...` split a quote into fragments that must appear in order; quotes under 20 chars fail. Without `--sources`, quotes only produce a warning; with it, questions lacking `quote` are warned.
6. **Atomic Output**: `build_guide.py` validates on a temporary file before overwriting the destination.
