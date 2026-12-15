<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./docs/assets/banner-dark.svg" />
  <source media="(prefers-color-scheme: light)" srcset="./docs/assets/banner-light.svg" />
  <img alt="Setciències — Offline interactive study guides designed for real understanding" src="./docs/assets/banner-light.svg" width="100%" />
</picture>

<br/><br/>

Transform PDFs, slides, notes, or codebases into single-file offline study guides designed for real understanding — intuition-first theory, active practice, bias-free 3-level quizzes, timed exams, 1-click Anki decks, and printable A4 cheat-sheets.

[![CI](https://img.shields.io/github/actions/workflow/status/XLVII-DEV/setciencies/ci.yml?branch=main&style=flat-square&label=CI&color=146c53)](https://github.com/XLVII-DEV/setciencies/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-881337.svg?style=flat-square)](./LICENSE)
[![100% Offline HTML](https://img.shields.io/badge/Output-100%25%20Offline%20HTML-146c53.svg?style=flat-square)](#core-capabilities)
[![Python 3.11+ Stdlib](https://img.shields.io/badge/Python-3.11%2B%20Stdlib%20Only-1f2421.svg?style=flat-square)](#cli-usage)
[![7 UI Languages](https://img.shields.io/badge/UI%20Languages-EN%20%C2%B7%20ES%20%C2%B7%20CA%20%C2%B7%20FR%20%C2%B7%20DE%20%C2%B7%20PT%20%C2%B7%20IT-8c5214.svg?style=flat-square)](#core-capabilities)

**[Live Interactive Showcase](https://xlvii-dev.github.io/setciencies/)** · **[ACID Demo](https://xlvii-dev.github.io/setciencies/demos/acid.html)** · **[Biology Demo](https://xlvii-dev.github.io/setciencies/demos/biology.html)** · **[Installation](#quick-install)** · **[Català](#català)** · **[Español](#español)**

</div>

---

<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./docs/assets/preview-dark.png" />
  <source media="(prefers-color-scheme: light)" srcset="./docs/assets/preview-light.png" />
  <img alt="Compiled Study Guide preview showing sidebar navigation, 4-move pedagogy card, and inline diagram" src="./docs/assets/preview-light.png" width="920" />
</picture>

<br/>
<sub>Real compiled output of <code>examples/cs_acid_transactions.slots.txt</code> · Try switching themes, presets, and demos in the <a href="https://xlvii-dev.github.io/setciencies/">Live Interactive Showcase</a>.</sub>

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
- **Single-file output**: zero CDNs, zero external fonts, works straight from `file://`.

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

## Three Curated Visual Presets

Every guide supports one-click **Warm Dark Mode**, `/` sidebar filtering, and instant preset styling tuned for long-form reading:

| `warm-serif` (Paper & Bronze) | `ink-editorial` (Ivory & Burgundy) | `slate-tech` (Crisp Slate & Dark Mode) |
| :---: | :---: | :---: |
| [<img src="./docs/assets/preset-warm-serif.png" alt="Warm Serif preset preview" width="100%" />](https://xlvii-dev.github.io/setciencies/demos/acid.html) | [<img src="./docs/assets/preset-ink-editorial.png" alt="Ink Editorial preset preview" width="100%" />](https://xlvii-dev.github.io/setciencies/demos/biology.html) | [<img src="./docs/assets/preset-slate-tech.png" alt="Slate Tech dark mode preview" width="100%" />](https://xlvii-dev.github.io/setciencies/) |
| Classic academic reading paper for CS, theory, and law. | High-contrast editorial layout for sciences and humanities. | Sans-serif technical palette built for code-heavy guides. |

---

## Active Recall: 3-Level Quiz, Timed Exam & Anki Export

<div align="center">
  <img src="./docs/assets/quiz-exam.png" alt="3-level quiz with Exam mode, Anki export, mistake retry, and source tags" width="880" />
</div>

- **Three progressive tiers**: *Foundations (I)*, *Application (II)*, and *Mastery (III)* with runtime Fisher-Yates shuffling and persistent `localStorage` scoring (`/10`).
- **Strict anti-bias audit (`PASS`/`FAIL`)**: `verify_html_quiz.py --strict-guide` rejects quizzes where one letter dominates or the longest option is disproportionately right — globally and per level.
- **Timed Exam Mode & Mistake Retry**: hides immediate feedback until submission under a 1-min/question countdown, then lets students drill only missed items.
- **1-Click Anki Export (`.tsv`)**: exports every quiz item and `<details class="oral-check">` card into a UTF-8 `.tsv` deck tagged by level and source.
- **Built-in Flashcards & Shortcuts**: the same deck inside the guide, with saved "I know it / Review again"; `→` and `1`–`4` answer the quiz from the keyboard (`?` lists them).

---

## Why Setciències?

| Criterion | Hand-coded manually | Generic AI prompt | With Setciències |
| :--- | :--- | :--- | :--- |
| **Time & effort** | Hours writing CSS/JS | Constant manual prompt fixes | **1 command, `~60 ms` build** |
| **LLM output tokens** | — | `~37,150` tokens (`2,387` lines) | **`~7,382` tokens (`-80.1%`, `5x` cheaper)** |
| **Quiz quality** | Hard to balance options | Option `B` or longest is always right | **Strict anti-bias audit (`PASS`/`FAIL`)** |
| **Dark mode & A4 print** | Hard to maintain | Dark SVGs turn invisible; 10-page dumps | **3 presets + dark mode + clean `Cmd+P` A4** |
| **Active study tools** | Static text | Basic Q&A | **Timed Exam + Saved mistakes + Anki `.tsv`** |
| **Editing later** | Editing tangled HTML | Re-generating from scratch | **`--extract` pulls clean 6 slots back out** |

---

## Core Capabilities

| Capability | What It Does |
| :--- | :--- |
| **Master Professor Pedagogy** | Guides agents through 4-move cards: intuition first, internal mechanism (`<svg>` + `.step-trace`), worked example, and `.compare-grid` mistake pairs. |
| **Interactive Practice Drills** | Supports drag-and-drop chip banks and typed fill-in exercises linked directly back to the relevant theory card. |
| **Dark-Safe A4 Print (`@media print`)** | Pressing `Cmd/Ctrl + P` switches automatically to crisp light paper and prints a compact 1–2 page cheat-sheet. |
| **Lossless Round-Trip (`--extract`)** | Extracts the 6 clean `.slots.txt` blocks back out of any compiled HTML guide for fast edits and instant recompilation. |
| **Hardened Offline Security** | Single-pass HTML security audit + pinned SHA-256 `Content-Security-Policy` (`connect-src 'none'`, zero `unsafe-inline` scripts). |
| **7 Native UI Languages** | Built-in `en`, `es`, `ca`, `fr`, `de`, `pt`, and `it` interface strings, plus full custom `"ui"` overrides in `@slot meta`. |

---

## Example Prompts & CLI Usage

### Example Prompts
- *"Use setciencies to turn my Operating Systems PDFs and lab exercises into an interactive study guide (`en`, undergraduate level)."*
- *"Use setciencies with the `ink-editorial` preset to build an exam prep guide and Anki deck from my Cellular Respiration notes."*
- *"Extract the slots from `Study_Guide_SQL.html` and add 6 harder Level III edge-case questions."*

### CLI Usage

```bash
# Compile either included example (warm-serif CS or ink-editorial Biology)
python3 scripts/build_guide.py examples/cs_acid_transactions.slots.txt -o Study_Guide_ACID.html --min-questions 12
python3 scripts/build_guide.py examples/biology_cell_respiration.slots.txt -o Study_Guide_Bio.html --min-questions 12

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

- **[Showcase interactiu](https://xlvii-dev.github.io/setciencies/)** · **[Demo ACID](https://xlvii-dev.github.io/setciencies/demos/acid.html)** · **[Demo Biologia](https://xlvii-dev.github.io/setciencies/demos/biology.html)**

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

- **[Showcase interactivo](https://xlvii-dev.github.io/setciencies/)** · **[Demo ACID](https://xlvii-dev.github.io/setciencies/demos/acid.html)** · **[Demo Biología](https://xlvii-dev.github.io/setciencies/demos/biology.html)**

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
