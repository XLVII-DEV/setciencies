---
name: setciencies
description: >-
  Creates and edits offline interactive HTML study material from a topic or course
  files: study guides (theory, fill-in drills, 3-level quiz, exam mode, flashcards,
  Anki export, A4 cheat-sheet) and standalone activity sheets (practice exercises with
  hints and hidden, ranked solutions). Use it whenever a student or teacher asks for a
  study guide, exam prep, quiz, flashcards, cheat-sheet or a set of practice activities
  on a subject, in any language ("guia mestra", "guía de estudio", "activitats",
  "actividades"), even if they do not mention HTML. Also use it first, before searching
  for the file, to change or extend an existing study guide or activities HTML, whatever its file name.
  Also use it when the user pastes a "SETCIENCIES PROGRESS" report. Not for plain Q&A, summaries, raw notes, solving or grading homework, or app UI.
---

# Setciències · Study Guides

> **GOLDEN RULE FOR THE AGENT**: **NEVER** hand-write a full HTML document, CSS, sidebar, or JavaScript engine from scratch. The entire visual and interactive layer lives in [`assets/template.html`](./assets/template.html) (6-slot **Study Guide**) and [`assets/activities_template.html`](./assets/activities_template.html) (3-slot **Activities Sheet**). Author only the lightweight slots file and compile it with [`scripts/build_guide.py`](./scripts/build_guide.py), which handles theme presets, interactive engines, and strict structural/anti-bias validation in one command.

---

## Deterministic 5-Step Workflow

### Step 0 · Minimal Context Gate & Level Calibration
1. **Ensure 3 parameters** before reading long PDFs or searching externally:
   - **`language`**: HTML `<html lang="...">` and output language (`en`, `es`, `ca`, `fr`, `de`, `pt`, `it` supported out of the box, or custom `"ui"`).
   - **`subject`**: exact topic, module, or syllabus.
   - **`level`**: academic level — calibrate depth and teaching tone accordingly:
     - *High School / Intro*: concrete everyday analogies before formal notation; break every calculation or mechanism into explicit step-by-step traces.
     - *Vocational (CFGS) / Undergraduate*: balance intuitive mental models with exact terminology, API/formula contracts, and realistic exam traps.
     - *Advanced / Certification / Oral Defense*: emphasize architectural trade-offs, subtle edge cases, performance/security failure modes, and live "what happens if we change X?" scenarios.
   - **Zero-friction rule**: never re-ask parameters already given in the prompt or workspace rules.
   - **Deliverable gate (optional Activities HTML)**:
     - Unless the user already specified what they want, offer the choice cleanly (e.g., **Study Guide HTML** [default], **Complementary Activities HTML** only, or **Both**).
     - Whenever generating **Activities** (either directly or as an add-on), ask **how many** activities to generate if not stated (suggest `5–6` by default) and read [references/activities-architecture.md](./references/activities-architecture.md) before authoring.
2. **Local inventory first**: inspect existing user notes, slides, exercises, and code before external research. Only fetch external references (calibrated to `level`) to fill syllabus gaps.
3. **Read sources as Markdown, never binaries**: convert PDF/DOCX/PPTX/etc. with MarkItDown into a scratch folder, map headings with `grep`, and read only the needed sections. **For PDFs run `python3 scripts/ocr_pdf.py in.pdf -o out.md --lang es`** (any OS; auto-detects scans and OCRs them, since MarkItDown alone returns empty text for scanned PDFs; also strips captions, page numbers and table noise, saving ~15–20% of source tokens without losing body text). For multiple PDFs, run `python3 scripts/ocr_pdf.py <folder>/ -o <scratch>/sources --lang es` and read `index.md` first to decide which line ranges to open. Commands per OS, OCR fallbacks and token budget: [references/source-ingestion.md](./references/source-ingestion.md).

### Step 1 · Edit Mode vs New Document Mode (Guide vs Activities)
- **Updating an existing guide or activities HTML** built with this skill — never re-read or rewrite the whole file:
  - *Change one card, activity or question*: list the ids, read only the one you need, edit it and put it back:
    `python3 scripts/build_guide.py --outline "<File.html>"`
    `python3 scripts/build_guide.py --extract "<File.html>" --card <id> -o "<temp>/card.html"` (or `--question <id> -o "<temp>/q.json"`)
    `python3 scripts/build_guide.py --guide "<File.html>" --patch-card <id> "<temp>/card.html"` (or `--patch-quiz <id> "<temp>/q.json"`)
    A card keeps its id. Same question `id` = same question: keep the options in their order (to fix a wrong key, change only `correct`; saved answers are re-graded). If it now asks something else, give it a new `id`.
  - *Add questions (Study Guide)*: write only the new ones (fresh unique `id`s) to a JSON file and run
    `python3 scripts/build_guide.py --guide "<Guide.html>" --append-quiz "<temp>/new_q.json"`.
  - *Replace one slot* (e.g. `theory`, `cheat-sheet`, or `activities`): write just that slot's body and run
    `python3 scripts/build_guide.py --guide "<File.html>" --patch-slot <slot> "<temp>/patch.html"`.
  All `--guide` edits are repeatable, re-verify and overwrite only on `[PASS]` (`-o` to save elsewhere; add `--sources` as in Step 3; minimum counts default to what the guide already has).
  Letter balancing only touches new or rewritten questions, never the order of existing ones. For other edits inside a slot (e.g. one exercise), extract the editable slots instead of reading the full compiled HTML:
  ```bash
  python3 scripts/build_guide.py --extract "<Existing_File.html>" -o "<temp>/content.slots.txt"
  ```
  (On Windows use `py -3` instead of `python3` in every command.)
  Edit only the needed slots and run Step 3.
- **Creating a new Activities Sheet (`<Topic> - Activities.html`)**: 3-slot mode (`meta`, `hero`, `activities`), compiled automatically by `build_guide.py` into `assets/activities_template.html`. Read [references/activities-architecture.md](./references/activities-architecture.md) (and optionally [cs_acid_activities.slots.txt](./examples/cs_acid_activities.slots.txt)) for the **Anti-Substitution Rule** (no trivial number/variable swaps), the **5 High-Effort Archetypes**, the collapsible **How to approach it** (`details.approach-hint`), and the click-revealed **Possible solutions** (`Posibles soluciones`) ranked best-to-worst.
- **Creating a new Study Guide (`<Topic>.html`)**: the 6-slot cheat-sheet below is enough; do **not** open references or examples by default. Open [references/html-study-architecture.md](./references/html-study-architecture.md) only for `ui` label overrides, reserved ids or exact audit thresholds, and **one** example ([STEM](./examples/cs_acid_transactions.slots.txt) / [sciences](./examples/biology_cell_respiration.slots.txt)) only if a component is still unclear.

  ```html
  <!-- @slot meta -->   {"lang":"ca","themePreset":"slate-tech","title":"…","topbarMeta":"…","storageKey":"study_x_v1","sidebarFoot":"…"}
  <!-- @slot hero -->   <div class="eyebrow">…</div><h1>…</h1><p>…</p>
                       <div class="summary-strip"><div class="pill-box"><span class="pill-label">…</span><strong>…</strong></div></div>
  <!-- @slot theory --> <section class="card" id="t-x"><h2 id="h-x">01 …</h2>
    <span class="src-tag" data-quote="exact sentence">Source: …</span>  <ol class="step-trace"><li>…</li></ol>  <pre><code>…</code></pre>
    <figure class="diagram"><svg …><text style="fill:var(--ink)">…</text></svg><figcaption>…</figcaption></figure>
    <div class="compare-grid"><div class="compare-box bad"><strong>…</strong>…</div><div class="compare-box good"><strong>…</strong>…</div></div>
    <div class="callout trap"><strong>…</strong> …</div>  <div class="key-takeaway"><strong>…</strong> …</div>
    <details class="oral-check"><summary>Q?</summary><div class="oral-ans">A</div></details></section>
  <!-- @slot practice --> <div class="exercise" data-ref="t-x" data-hint="…" data-ok="…">
    <span class="chip" data-val="a">a</span> … <span class="slot" data-ans="a"></span>
    <input class="field" type="text" data-ans="a|b">  <select class="field" data-ans="a"><option value="a">a</option>…</select>
    <button class="btn primary check" type="button">…</button><div class="feedback"></div></div>
  <!-- @slot quiz -->   [{"id":"n1_q1","level":1,"src":"…","q":"…","options":["…","…","…","…"],"correct":0,"why":"…","ref":"t-x","quote":"exact sentence from the source"}]
  <!-- @slot cheat-sheet --> <table>…</table>  (pure HTML, 1–2 A4 pages)
  ```
  **Phones** (the material is often read on a 375 px screen):
  - **Diagrams are vertical**: `viewBox` width ≤ 360, steps stacked top to bottom, `font-size` ≥ 13 in viewBox units, short labels. A wider one shrinks until unreadable and needs a tap to enlarge; use one only when the layout truly requires it.
  - **Two drawings** when a diagram reads clearly better left to right on a computer (flows, timelines, cycles): put both in one `<figure class="diagram">`, `<svg class="diagram-tall">` (the vertical one, always) and `<svg class="diagram-wide" viewBox="0 0 720 …">`. The guide shows the wide one above 700 px. Keep the same labels and give ids (markers) different names in each. Not for diagrams that already read well vertically.
  - **Code**: keep lines ≤ 50 characters where the language allows; longer ones wrap on phones and lose their alignment.
  - **Tables**: one `<thead>` row, no `colspan`/`rowspan`, short cells, ≤ 4 columns. Each row becomes a block titled by its first cell, so put the item's name there.
  - **Practice**: ≤ 5 short chips per exercise; the chip bank stays pinned while scrolling.

  **Formulas**: native MathML with a plain-text `alttext` (screen readers and the Anki export use it): `<math display="block" alttext="S = 1/((1−p)+p/n)"><mi>S</mi><mo>=</mo><mfrac><mn>1</mn><mrow>…</mrow></mfrac></math>` (drop `display` for inline). No LaTeX, KaTeX or MathJax: they would show as raw text. The quiz, `<h2>` and `data-*` are plain text: write formulas there with Unicode (`x² ≤ √n`).
  Rules: SVG colours only via `var(--ink|--accent|--border-strong)`; escape code as `&lt;`; no external URLs, `<script>`, `on*=`, `<iframe>`; never reuse template ids (`teoria`, `practica`, `xuleta`, `sidebar`, `quiz-data`…); never nest `<section>` inside a card (use `<div>`).

### Step 2 · Author the 6 Slots ("Master Professor" Pedagogy)
Teach like an extraordinary classroom professor, not a dry encyclopedia. Never dump lists of isolated definitions.

1. **`meta`** (JSON): `{"lang": "en", "themePreset": "warm-serif", "title": "...", "topbarMeta": "...", "storageKey": "study_..."}`
   - When both a guide and an activities sheet exist in the same folder, add `"companion": "<other file>.html"` to each `meta` so their indexes link to each other.
   - Study guides have a single look (warm paper, one ink per topic) and are read page by page, without scrolling; activity sheets share it (one ink per activity). `themePreset` is still accepted (`warm-serif`, `ink-editorial`, `slate-tech`) but no longer changes the screen colours. Details in the architecture reference.
2. **`hero`** (HTML): `.eyebrow`, `<h1>`, crisp scope paragraph, and `.summary-strip` with `.pill-box` items.
3. **`theory`** (HTML — **Block 1**, alias `teoria`): `<section class="card" id="t-...">` with `<h2 id="h-...">` (`01 …`: just the number and the title, never "Block 1 ·" in a heading or eyebrow; "Block 1–4" are only the names of the slots here). The home index and the sidebar list the topics and then the test and the final summary: the engine adds those entries, do not write them yourself. Write the text after a bold label ("Common mistake:", "Key takeaway:") starting with a capital. Follow the **4-Move Card Structure**:
   - **Move 1 · Intuition first**: state what real problem this concept solves (1–2 sentences) before introducing formal definitions.
   - **Move 2 · Mechanism & Visual**: show how it works internally via dark-mode-safe `<svg>` (`style="fill:var(--ink)"`), `<ol class="step-trace">` whiteboard traces, or comparison tables.
   - **Move 3 · Worked Example**: walk through concrete input → intermediate state → final output (pulled from real course exercises when available).
   - **Move 4 · Contrast & Takeaway**: pair `<div class="compare-grid">` (`Common mistake` vs `Right way`) or `.callout.trap` with a closing `<div class="key-takeaway"><strong>Key takeaway:</strong> ...</div>`.
   - Use `<span class="src-tag">Source: ...</span>` for traceability, `<pre><code>` for code (auto-gets Copy button), and optional `<details class="oral-check">` for active recall / oral exam practice (also exported to Anki `.tsv`). Start its `<summary>` with "Question:" in the guide's language (`Pregunta:` in Catalan and Spanish), never "Oral defense".
4. **`practice`** (HTML — **Block 2**, alias `practica`): `.exercise[data-ref="t-..."]` blocks (`data-ref` = id of the related Block 1 card; renders a "Review theory · <card title>" button below the activity that jumps to it and offers a way back) mixing `.chip[data-val]` + `.slot[data-ans]`, `input.field[data-ans]`, and `select.field[data-ans]` (alternatives separated by `|`). Saved answers follow each exercise, not its position; add an optional unique `data-id` (`[A-Za-z0-9_.-]`) only if you will later change that exercise's answers and want to keep the student's progress.
5. **`quiz`** (pure JSON, no `<script>` or Markdown fences — **Block 3**): array of `{id, level, q, options, correct, why, src?, ref?, quote?}` across `1` (Foundations), `2` (Application), and `3` (Mastery); recommended `6` questions per level (`18` total); the build enforces a minimum of `12` (`4` per level) by default.
   - **`ref`**: id of the Block 1 card that teaches the question (`"t-..."`). After answering, the feedback shows the `why`, the `quote` and a "Review theory" button that jumps there; the build fails on an unknown id and warns when it is missing.
   - **Letter positions are automatic**: write the right answer anywhere (e.g. always first); the build rotates it into a balanced A/B/C/D spread (`--no-balance` to keep yours). Never mention letters in `why`.
   - **No length bias**: the correct option must not be the longest; keep all 4 options of similar length (correct ≤ 1.2× the longest distractor). The verifier fails the build otherwise. **How**: write the correct option first and keep it concise, then write each distractor at the same or greater length and technical depth (a plausible misconception, not filler).
   - **2-Layer Diagnostic `why` Rule**: never just restate the correct option. Write 2 concise sentences: *(a)* the rule that proves the right answer, and *(b)* why the most tempting distractor misleads.
6. **`cheat-sheet`** (HTML — **Block 4**, alias `xuleta`): ultra-dense pure-HTML tables and rules designed to fit cleanly on **1–2 A4 pages** when printing via `Cmd/Ctrl + P` (`@media print`).

### Step 3 · Compile & Strictly Verify (Single Command)
Run `build_guide.py` (always writes atomically via a temp file, also with `--no-verify`; injects round-trip markers, and runs `verify_html_quiz.py --strict-guide` — do **not** run `verify_html_quiz.py` separately):

```bash
python3 scripts/build_guide.py "<content.slots.txt>" -o "<output>/<Topic>.html" --min-questions 18 --sources "<scratch>/sources"
# Windows: py -3 scripts\build_guide.py "<content.slots.txt>" -o "<output>\<Topic>.html" --min-questions 18 --sources "<scratch>\sources"
```

- For a **Study Guide**, `--min-questions 18` matches the recommended full guide (drop it for short guides, default `12`). For an **Activities Sheet**, omit `--min-questions` (`build_guide.py` auto-detects `activities` mode and runs `--strict-activities`):
  ```bash
  python3 scripts/build_guide.py "<activities.slots.txt>" -o "<output>/<Topic> - Activities.html" --sources "<scratch>/sources"
  ```

- **Grounding**: give every question a `"quote"` (and each card's `src-tag` a `data-quote`) copied **literally** from the converted sources (≥ 20 chars; mark omissions with `…`), and add `--sources <scratch>/sources` to the build. It fails if a quote is not in the sources (case, accents, punctuation and OCR line breaks are ignored). This proves the content comes from the material, not that the question interprets it correctly: still re-read each `why` against its quote.
- The build also fails on unbalanced HTML in a slot, ids reserved by the template or repeated across slots, `<!-- @slot` marker comments inside content (the word `@slot` in prose or `<code>` is fine), a `<section>` nested in a card and unsafe `storageKey`; it warns on near-duplicate questions.
- If verification exits non-zero, follow each `→ AI Fix:` hint, edit `.slots.txt`, and re-run until `[PASS]` (`exit 0`).

### Source fidelity
A guide that teaches something wrong is worse than none: the student will trust it in the exam.
- Anything **not** in the student's material (a gap you filled from general knowledge or the web) is tagged as complementary in its `src-tag` and the question's `src`, in the guide's language (`Source: complementary`), with no `quote`.
- If the material contradicts what you believe is correct, do not silently "fix" it: keep their version and add a `.callout` noting the discrepancy, because their teacher's version is what gets graded.

### Review mode · the user pastes a progress report
The guide's **Progress for AI** button (quiz page) copies a `=== SETCIENCIES PROGRESS v1 ===` report: score per level, each missed question with the chosen and the correct option, unanswered ids and solved exercises.
1. Find the misconception behind each miss (the chosen option tells what was confused with what) and group the misses that share a cause. Many unanswered level 3 ids mean the student stopped before the hard part.
2. Tell the student the diagnosis in one short paragraph.
3. Build a short review guide with its own `storageKey` (`..._review1`) and file name (`<Topic> - Review.html`, in the guide's language): one card per misconception, explained from a **different angle** (new analogy, diagram or example) with a contrast box for exactly that confusion, and **new** questions (`--min-questions` = as many as you wrote, at least 6). Reuse the original guide's sources; `--extract` gives its slots.
4. With no misses, say so and offer harder level 3 questions or the next unit instead of a review.

### Step 4 · Deliver
- **Location & name**: save to the folder the user or workspace rules specify; otherwise next to the source material with a short, readable name: the guide is just the topic (`Fils en Java.html`) and its activities sheet adds the word "Activities" in the guide's language (`Fils en Java - Activitats.html`). No `Study_Guide_` prefix or underscores; never overwrite an unrelated file with the same name. Keep `.slots.txt` in a scratch/temp folder unless the user asks to keep it; the compiled HTML already embeds it for `--extract`.
- **Spot-check before reporting**: open the file (macOS `open`, Linux `xdg-open`, Windows `start "" file.html`) when a browser is available and confirm dark mode and the interactive controls render. Say explicitly if you could not open it.
- **Close the loop**: for a study guide, tell the student that after the quiz they can press **Progress for AI** and paste the result in the chat to get a review of their mistakes.
- **Report in 2–3 lines**: output path, question or activity count, preset, and any verifier warnings left unresolved. Do not paste the HTML or the slots into the chat.
- **Optional complementary follow-up**:
  - If you just delivered a **Study Guide** (and the user did not already ask for or decline activities in Step 0), ask whether they want an independent **complementary Activities HTML** (`<Topic> - Activities.html`) grounded in the source theory and class exercises to expand practice — and **how many** activities to include.
  - Conversely, if you just delivered an **Activities HTML** directly (and they did not decline a guide), ask whether they also want the study guide (`<Topic>.html`).
