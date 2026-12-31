# Complementary Activities Architecture Reference (`setciencies`)

Standalone **Activities HTML** sheets (`<Topic> - Activities.html`) live in [`assets/activities_template.html`](../assets/activities_template.html) and compile with [`scripts/build_guide.py`](../scripts/build_guide.py). They are completely independent from the Study Guide HTML and exist to **extend practice and build a solid base when class exercises are scarce**.

---

## 1. Pedagogical Rules ("Real Effort" Standard)

### Anti-Substitution Rule (Mandatory)
- **NEVER** generate trivial variations that merely swap numbers, variable names, table/class names, or entity labels from an existing example while keeping the exact same mechanical steps.
- Every activity must force the student to **analyze, transfer, diagnose, design under constraints, or defend edge cases** using the course theory and existing exercises as the foundation.

### Five High-Effort Archetypes
Mix archetypes across the requested count instead of repeating one pattern:
1. **Diagnosis & Bug Hunt**: Present broken code, a flawed proof, a bad SQL/concurrency trace, or a misapplied rule from class. Ask the student to pinpoint the root cause, show a failing counterexample, and fix it.
2. **Scenario Transfer**: Take a mechanism taught on one domain in the notes and apply it to a different domain with altered assumptions where the naive copy fails.
3. **Multi-Constraint Design**: Ask the student to design a solution satisfying 2–3 competing constraints (e.g., correctness + latency + memory, or legal/biological constraints) and justify trade-offs.
4. **Edge-Case & Trap Defense**: Ask what happens when a precondition breaks, inputs are extreme/malformed, operations overlap, or an exception interrupts mid-way.
5. **Cross-Topic Synthesis**: Combine at least two separate blocks/concepts from the syllabus in one cohesive problem.

### Best-to-Worst Solution Ladder (`Posibles soluciones`)
- Keep solutions **hidden behind the click button** (`{{ui.showSolutions}}`, e.g., `"Posibles soluciones"` in Spanish).
- When multiple valid or instructive approaches exist, rank them **from best to worst** inside `<ol class="sol-rank">`:
  - **`.sol-tier.best`** (`#1 · Optimal / Recommended`): cleanly satisfies all constraints, handles edge cases, and avoids hidden costs.
  - **`.sol-tier.ok`** (`#2 · Acceptable with trade-offs`): works in basic cases or solves the problem, but has scalability, clarity, or edge-case caveats (explicitly explain the cost).
  - **`.sol-tier.poor`** (`#3 · Common trap / Flawed`): tempting naive approach or frequent exam mistake — explain **why** it fails or breaks under load/edge cases.
- When a problem truly has only one valid canonical solution, present that solution with `.sol-tier.best` and explain why alternative shortcuts fail.

---

## 2. Three-Slot Contract (`meta`, `hero`, `activities`)

1. **`<!-- @slot meta -->`** (pure JSON):
   ```json
   {
     "lang": "es",
     "themePreset": "slate-tech",
     "title": "Actividades · Transacciones ACID",
     "topbarMeta": "Acceso a Datos · Práctica complementaria",
     "storageKey": "act_acid_es_v1",
     "sidebarFoot": "CFGS DAM · Práctica de examen"
   }
   ```
   - Uses the same presets (`warm-serif`, `ink-editorial`, `slate-tech`) and 7 built-in languages (`en`, `es`, `ca`, `fr`, `de`, `pt`, `it`).
   - Built-in activity `ui` keys (overridable via `"ui": {...}`): `activities`, `activitiesEyebrow`, `activitiesTitle`, `approachHint`, `showSolutions`, `hideSolutions`, `markDone`, `markReview`, `statusPending`, `statusDone`, `statusReview`, `filterAll`, `filterPending`, `noPendingActivities`, `companion`. The pager also reuses the shell keys `page`, `of`, `prevPage` and `nextPage`: on screen the sheet is read one page at a time (cover, progress, then each activity over as many pages as it needs); printing shows the whole text.
   - Optional `"companion": "Study_Guide_X.html"`: adds a link to the study guide in the same folder at the end of the index. Set it in both documents to link them both ways.

2. **`<!-- @slot hero -->`** (HTML):
   `.eyebrow`, `<h1>`, concise instructions `<p>` explaining how to work through the set (attempt first → open framing hint only if stuck → compare against ranked solutions), and `.summary-strip > .pill-box`.

3. **`<!-- @slot activities -->`** (HTML — Spanish/Catalan aliases `actividades` / `activitats`):
   Wrap each exercise in `<section class="card activity" id="act-1" data-id="act-1">` (never nest `<section>` inside it; use `<div>` inside cards):
   ```html
   <section class="card activity" id="act-1" data-id="act-1">
     <div class="act-head">
       <h2 id="h-act-1">01 · Short descriptive title</h2>
       <div class="act-tags">
         <span class="act-badge">Diagnosis</span>
         <span class="src-tag" data-quote="Exact sentence copied from source">Source: Unit 3</span>
       </div>
     </div>
     <p>Self-contained problem statement, requirements, data, or code...</p>

     <details class="approach-hint">
       <summary>How to approach it</summary>
       <div class="approach-body">
         <p>Strategic framing questions or decomposition steps without spoiling the answer.</p>
       </div>
     </details>

     <div class="sol-controls">
       <button class="btn primary sol-toggle" type="button" aria-expanded="false">Possible solutions</button>
     </div>
     <div class="solutions-panel" hidden>
       <ol class="sol-rank">
         <li class="sol-item">
           <div class="sol-head"><span class="sol-tier best">#1 · Optimal</span> <strong>Approach name</strong></div>
           <p>Complete solution + why it ranks #1.</p>
         </li>
         <li class="sol-item">
           <div class="sol-head"><span class="sol-tier ok">#2 · Acceptable</span> <strong>Alternative approach</strong></div>
           <p>Solution + concrete trade-off.</p>
         </li>
         <li class="sol-item">
           <div class="sol-head"><span class="sol-tier poor">#3 · Common trap</span> <strong>Flawed approach</strong></div>
           <p>Why students fall for this and exact failure mode.</p>
         </li>
       </ol>
     </div>
   </section>
   ```
   - Do **not** author `<textarea>` scratchpads or manual Done/Review buttons: the runtime in `activities_template.html` automatically appends the `Mark as solved` / `Needs review` bar (persisted to `localStorage`) and `Copy` buttons on `<pre><code>` blocks.
   - Do **not** reuse reserved template IDs: `mainContent`, `inici`, `activitats-head`, `activitats`, `actProgress`, `actEmpty`, `btnFilterAll`, `btnFilterPending`, `sidebar`, `sidebarBackdrop`, `navFilter`, `navList`, `navEmpty`, `btnToggleIndex`, `btnCloseIndex`, `btnTheme`, `themeLabel`, `btnResetAll`, `resetAllConfirm`, `resetAllAsk`, `srLive`, `guide-meta`.

---

## 3. Compilation & Verification (`--strict-activities`)

```bash
python3 scripts/build_guide.py "<activities.slots.txt>" -o "<output>/<Topic> - Activities.html" --sources "<scratch>/sources"
```

- `build_guide.py` auto-detects Activities mode from `<!-- @slot activities -->`, validates HTML balance, reserved/duplicate IDs, unique `data-id`, required `.approach-hint` + `.sol-toggle` + `.solutions-panel` (with `hidden`: the build fails otherwise, and the engine starts every panel closed anyway) + `.sol-item` (matched as class names on real tags, not as words in prose), grounds every `<span class="src-tag" data-quote="...">` against `--sources`, pins the engine `<script>` SHA-256 in CSP, and runs `verify_html_quiz.py --strict-activities` atomically.
- `--extract` and `--guide ... --patch-slot activities ...` work identically to Study Guides.
