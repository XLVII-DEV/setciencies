<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./docs/assets/banner-dark.svg" />
  <source media="(prefers-color-scheme: light)" srcset="./docs/assets/banner-light.svg" />
  <img alt="Setciències — Offline interactive study guides designed for real understanding" src="./docs/assets/banner-light.svg" width="100%" />
</picture>

<br/><br/>

Transform PDFs, slides, notes, or codebases into single-file offline study guides designed for real understanding — intuition-first theory, active practice, bias-free 3-level quizzes, timed exams, 1-click Anki decks, and a printable A4 final summary.

[![CI](https://img.shields.io/github/actions/workflow/status/XLVII-DEV/setciencies/ci.yml?branch=main&style=flat-square&label=CI&color=146c53)](https://github.com/XLVII-DEV/setciencies/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-881337.svg?style=flat-square)](./LICENSE)
[![100% Offline HTML](https://img.shields.io/badge/Output-100%25%20Offline%20HTML-146c53.svg?style=flat-square)](#core-capabilities)
[![Python 3.11+ Stdlib](https://img.shields.io/badge/Python-3.11%2B%20Stdlib%20Only-1f2421.svg?style=flat-square)](#cli-usage)
[![7 UI Languages](https://img.shields.io/badge/UI%20Languages-EN%20%C2%B7%20ES%20%C2%B7%20CA%20%C2%B7%20FR%20%C2%B7%20DE%20%C2%B7%20PT%20%C2%B7%20IT-8c5214.svg?style=flat-square)](#core-capabilities)

**[Live Interactive Showcase](https://xlvii-dev.github.io/setciencies/)** · **[ACID Demo](https://xlvii-dev.github.io/setciencies/demos/acid.html)** · **[Biology Demo](https://xlvii-dev.github.io/setciencies/demos/biology.html)** · **[Activities Demo](https://xlvii-dev.github.io/setciencies/demos/activities.html)** · **[Installation](#quick-install)** · **[Català](#català)** · **[Español](#español)**

</div>

---

<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./docs/assets/preview-dark.png" />
  <source media="(prefers-color-scheme: light)" srcset="./docs/assets/preview-light.png" />
  <img alt="A theory page of a compiled study guide, with its key idea, a diagram and the page arrows" src="./docs/assets/preview-light.png" width="920" />
</picture>

<br/>
<sub>Real compiled output of <code>examples/cs_acid_transactions.slots.txt</code> · Turn the pages, switch to dark mode and try the other demos in the <a href="https://xlvii-dev.github.io/setciencies/">Live Interactive Showcase</a>.</sub>

</div>

---

## Quick Install

> [!TIP]
> Compatible with **Antigravity, Claude Code, Cursor, OpenAI Codex, Windsurf, and Gemini CLI**:
> ```bash
> npx skills add XLVII-DEV/setciencies
> ```

<details>
<summary>Manual installation (if <code>npx</code> is unavailable)</summary>

```bash
git clone https://github.com/XLVII-DEV/setciencies.git ~/.agents/skills/setciencies
```

</details>

---

## How It Works

Instead of asking an AI agent to rewrite 2,400 lines of HTML, CSS, and JavaScript every time, **`setciencies`** separates **pedagogical content** from the **audited interactive engine**:

```mermaid
flowchart LR
    A["PDFs / Slides / Notes / Code"] --> B["LLM writes 6 slots (.slots.txt)"]
    B --> C["scripts/build_guide.py"]
    C --> D["Strict Audit: CSP + DOM + Anti-Bias Quiz"]
    D --> E["Single Offline HTML (~60 ms)"]
```

- **6 lightweight slots**: `meta`, `hero`, `theory`, `practice`, `quiz`, and `cheat-sheet` (legacy aliases `teoria`, `practica`, `xuleta` remain supported).
- **Single-file output**: zero CDNs, embedded font, works straight from `file://`.

<details>
<summary>Example <code>.slots.txt</code> structure</summary>

```html
<!-- @slot meta -->
{"lang": "en", "themePreset": "warm-serif", "title": "..."}

<!-- @slot hero -->
<h1>Transactions and ACID Guarantees</h1>
<div class="summary-strip">...</div>

<!-- @slot theory -->
<section class="card" id="t-lifecycle">...</section>

<!-- @slot practice -->
<div class="exercise" data-ref="t-lifecycle">...</div>

<!-- @slot quiz -->
[{"id": "q1", "level": 1, "q": "...", "options": [...], "correct": 0}]

<!-- @slot cheat-sheet -->
<table>...</table>
```

</details>

---

## Made for Long Study Sessions

Study guides read like a book: one page at a time, turned with `←` / `→`, no scrolling. Warm yellowish paper instead of white, one quiet ink per topic, an embedded high-legibility font, and one-click **Warm Dark Mode**.

The guide opens without the index; the **Index** button brings it up.

### Activity sheets

Ask for practice activities and you get a standalone sheet with the same look, also read page by page: a cover, your progress, then each activity over as many pages as it needs, one ink per activity. Hints and ranked solutions stay hidden until you open them, you can mark each activity as solved or to review, and printing gives you the whole text.

---

## Active Recall: 3-Level Quiz, Timed Exam & Anki Export

<div align="center">
  <img src="./docs/assets/quiz-exam.png" alt="A question in exam mode, with the countdown, four options and the source of the question" width="880" />
</div>

- **Three progressive tiers**: *Foundations (I)*, *Application (II)*, and *Mastery (III)* with runtime Fisher-Yates shuffling and persistent `localStorage` scoring (`/10`).
- **Strict anti-bias audit (`PASS`/`FAIL`)**: `verify_html_quiz.py --strict-guide` rejects quizzes where one letter dominates or the longest option is disproportionately right — globally and per level.
- **Timed Exam Mode & Mistake Retry**: hides immediate feedback until submission under a 1-min/question countdown, then lets students drill only missed items.
- **1-Click Anki Export (`.tsv`)**: exports every quiz item and `<details class="oral-check">` card into a UTF-8 `.tsv` deck tagged by level and source.
- **Built-in Flashcards & Shortcuts**: the same deck inside the guide, with saved "I know it / Review again"; `←` / `→` turn the page and `1`–`4` answer from the keyboard (`?` lists them).

---

## Why Setciències?

| Criterion | Hand-coded manually | Generic AI prompt | With Setciències |
| :--- | :--- | :--- | :--- |
| **Time & effort** | Hours writing CSS/JS | Constant manual prompt fixes | **1 command, `~60 ms` build** |
| **LLM output tokens** | — | `~37,150` tokens (`2,387` lines) | **`~7,382` tokens (`-80.1%`, `5x` cheaper)** |
| **Quiz quality** | Hard to balance options | Option `B` or longest is always right | **Strict anti-bias audit (`PASS`/`FAIL`)** |
| **Dark mode & A4 print** | Hard to maintain | Dark SVGs turn invisible; 10-page dumps | **Page-by-page reading + dark mode + clean `Cmd+P` A4** |
| **Active study tools** | Static text | Basic Q&A | **Timed Exam + Saved mistakes + Anki `.tsv`** |
| **Editing later** | Editing tangled HTML | Re-generating from scratch | **`--extract` pulls clean 6 slots back out** |

---

## Core Capabilities

| Capability | What It Does |
| :--- | :--- |
| **Master Professor Pedagogy** | Guides agents through 4-move cards: intuition first, internal mechanism (`<svg>` + `.step-trace`), worked example, and `.compare-grid` mistake pairs. |
| **Interactive Practice Drills** | Supports drag-and-drop chip banks and typed fill-in exercises linked directly back to the relevant theory card. |
| **Dark-Safe A4 Print (`@media print`)** | Pressing `Cmd/Ctrl + P` switches automatically to crisp light paper and prints a compact 1–2 page final summary. |
| **Lossless Round-Trip (`--extract`)** | Extracts the 6 clean `.slots.txt` blocks back out of any compiled HTML guide for fast edits and instant recompilation. |
| **Hardened Offline Security** | Single-pass HTML security audit + pinned SHA-256 `Content-Security-Policy` (`connect-src 'none'`, zero `unsafe-inline` scripts). |
| **7 Native UI Languages** | Built-in `en`, `es`, `ca`, `fr`, `de`, `pt`, and `it` interface strings, plus full custom `"ui"` overrides in `@slot meta`. |

---

## Example Prompts & CLI Usage

### Example Prompts
- *"Use setciencies to turn my Operating Systems PDFs and lab exercises into an interactive study guide (`en`, undergraduate level)."*
- *"Use setciencies to build an exam prep guide and Anki deck from my Cellular Respiration notes."*
- *"Use setciencies to write practice activities with hidden solutions on database transactions."*
- *"Extract the slots from `Study_Guide_SQL.html` and add 6 harder Level III edge-case questions."*

### CLI Usage

```bash
# Compile either included study guide (Computer Science or Biology)
python3 scripts/build_guide.py examples/cs_acid_transactions.slots.txt -o Study_Guide_ACID.html --min-questions 12
python3 scripts/build_guide.py examples/biology_cell_respiration.slots.txt -o Study_Guide_Bio.html --min-questions 12

# Compile the included activity sheet
python3 scripts/build_guide.py examples/cs_acid_activities.slots.txt -o Activities_ACID.html

# Extract slots back from a compiled guide for quick edits
python3 scripts/build_guide.py --extract Study_Guide_ACID.html -o acid.slots.txt

# Run the standalone test suite (Python 3.11+, zero third-party packages)
python3 -m unittest discover -s tests -v
# Windows: replace python3 with py -3 in the commands above
```

---

<details id="català">
<summary><strong>Català — Resum, demos i instal·lació</strong></summary>

### En què consisteix?
**Setciències** és una *Agent Skill* dissenyada per estudiar de manera efectiva: converteix apunts, PDFs o codi en una **guia d'estudi HTML interactiva en un sol fitxer 100% offline** pensada per entendre la intuïció, practicar activament, examinar-se amb temps i exportar a Anki. En lloc de fer que la IA reescrigui milers de línies d'HTML/CSS/JS, l'agent només redacta **6 blocs lleugers (`.slots.txt`)** i `scripts/build_guide.py` els compila i audita automàticament.

- **[Showcase interactiu](https://xlvii-dev.github.io/setciencies/)** · **[Demo ACID](https://xlvii-dev.github.io/setciencies/demos/acid.ca.html)** · **[Demo Biologia](https://xlvii-dev.github.io/setciencies/demos/biology.ca.html)** · **[Demo Activitats](https://xlvii-dev.github.io/setciencies/demos/activities.ca.html)**

La guia es llegeix **pàgina a pàgina**, com un llibre i sense fer scroll, sobre paper càlid i amb mode fosc. També pots demanar **fulls d'activitats** amb el mateix disseny, pistes i solucions amagades.

### Avantatges respecte a fer-ho a mà o amb un prompt normal
- **Estudi actiu complet**: inclou explicacions en 4 moviments (*intuïció → mecanisme → exemple resolt → error típic vs com es fa bé*), exercicis d'arrossegar/omplir, **Mode Examen cronometrat**, **exportació Anki (`.tsv`) en 1 clic** i **impressió A4 neta (`Cmd/Ctrl + P`)**.
- **Test sense biaixos garantit**: `verify_html_quiz.py --strict-guide` bloqueja que una lletra o la resposta més llarga guanyi per defecte, tant globalment com per nivell (`I`, `II`, `III`).
- **5x menys tokens (`-80.1%`)**: passa de `~37.150` tokens a `~7.382` tokens per guia.
- **Edició sense pèrdua (`--extract`)**: pots extreure els 6 slots d'un HTML ja compilat, editar-los i recompilar en mil·lisegons.

### Instal·lació ràpida
```bash
npx skills add XLVII-DEV/setciencies
# o manualment:
git clone https://github.com/XLVII-DEV/setciencies.git ~/.agents/skills/setciencies
```

</details>

<details id="español">
<summary><strong>Español — Resumen, demos e instalación</strong></summary>

### ¿En qué consiste?
**Setciències** es una *Agent Skill* pensada para estudiar de forma efectiva: transforma apuntes, PDFs o código en una **guía de estudio HTML interactiva en un único archivo 100% offline** diseñada para comprender la intuición, practicar activamente, examinarse con cronómetro y exportar a Anki. En lugar de hacer que la IA reescriba miles de líneas de HTML/CSS/JS, el agente solo redacta **6 bloques ligeros (`.slots.txt`)** y `scripts/build_guide.py` los compila y audita automáticamente.

- **[Showcase interactivo](https://xlvii-dev.github.io/setciencies/)** · **[Demo ACID](https://xlvii-dev.github.io/setciencies/demos/acid.es.html)** · **[Demo Biología](https://xlvii-dev.github.io/setciencies/demos/biology.es.html)** · **[Demo Actividades](https://xlvii-dev.github.io/setciencies/demos/activities.es.html)**

La guía se lee **página a página**, como un libro y sin scroll, sobre papel cálido y con modo oscuro. También puedes pedir **hojas de actividades** con el mismo diseño, pistas y soluciones ocultas.

### Ventajas frente a hacerlo manualmente o con un prompt normal
- **Estudio activo completo**: explicaciones en 4 pasos (*intuición → mecanismo → ejemplo resuelto → error común vs forma correcta*), ejercicios de rellenar, **Modo Examen cronometrado**, **exportación a Anki (`.tsv`) en 1 clic** e **impresión A4 limpia (`Cmd/Ctrl + P`)**.
- **Test sin sesgos garantizado**: `verify_html_quiz.py --strict-guide` impide que una misma letra o la opción más larga sea siempre la correcta, tanto globalmente como por nivel (`I`, `II`, `III`).
- **5x menos tokens (`-80.1%`)**: pasa de `~37.150` tokens a `~7.382` tokens por guía.
- **Edición sin pérdida (`--extract`)**: extrae los 6 slots de cualquier HTML ya compilado para modificarlo y recompilarlo al instante.

### Instalación rápida
```bash
npx skills add XLVII-DEV/setciencies
# o manualmente:
git clone https://github.com/XLVII-DEV/setciencies.git ~/.agents/skills/setciencies
```

</details>

---

## License

MIT — see [LICENSE](./LICENSE).
