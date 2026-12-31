<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./docs/assets/logo-dark.svg" />
  <img src="./docs/assets/logo-light.svg" alt="setciències" width="344" />
</picture>

**English** · [Català](./README.ca.md) · [Español](./README.es.md)

**Give your AI agent your notes. Get back one HTML file you can actually study with:**<br/>clear explanations, exercises, a three-level quiz, a timed exam and a printable summary. It works offline, on a laptop or a phone.

[![CI](https://img.shields.io/github/actions/workflow/status/XLVII-DEV/setciencies/ci.yml?branch=main&style=flat-square&label=CI&color=265c33)](https://github.com/XLVII-DEV/setciencies/actions/workflows/ci.yml)
[![MIT](https://img.shields.io/badge/license-MIT-7e2f5f?style=flat-square)](./LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B%20stdlib-244f94?style=flat-square)](#cli)

Try a live guide: [Databases](https://xlvii-dev.github.io/setciencies/demos/acid.html) · [Biology](https://xlvii-dev.github.io/setciencies/demos/biology.html) · [Activity sheet](https://xlvii-dev.github.io/setciencies/demos/activities.html) &nbsp;|&nbsp; [Install](#start)

<img src="./docs/assets/readme/tour.en.gif" alt="A tour of a compiled guide: cover, theory page, solved exercise, answered quiz question, final summary and dark mode" width="880" />

<sub>Real output, straight from the examples in this repository.</sub>

</div>

<a id="start"></a>

## Start in one minute

**1. Install the skill**

```bash
npx skills add XLVII-DEV/setciencies
```

Works with agents that load skills: Claude Code, Codex, Cursor, Gemini CLI, Antigravity, Windsurf and others.

<details>
<summary>Without <code>npx</code></summary>

```bash
git clone https://github.com/XLVII-DEV/setciencies.git ~/.agents/skills/setciencies
```

For Claude Code, clone into <code>~/.claude/skills/setciencies</code> instead.

</details>

**2. Ask for what you need**

> Use setciencies to turn these database slides and lab exercises into a study guide. Second-year vocational level.

**3. Open the file**

You get `<Topic>.html`. Double-click it. No account, no server, no internet, and your progress stays in your browser.

## What is inside a guide

A guide reads like a book: one page at a time, turned with `←` `→`, on warm paper, with one ink colour per topic.

| | |
| :--- | :--- |
| **Understand** | Each topic starts with the problem it solves, shows how it works with a diagram or a step-by-step trace, walks through an example and ends with the mistake people usually make. |
| **Practise** | Drag or tap chips, pick from a list or type the answer. Every exercise links back to the theory it came from. |
| **Test yourself** | Three levels: foundations, application, mastery. Each answer explains why it is right and why the tempting one is not, and names its source. |
| **Sit a mock exam** | A countdown of one minute per question and no feedback until you submit. Then redo only what you missed. |
| **Remember** | Flashcards with "I know it / Review again", one-click export to Anki, and a final summary that prints on one or two A4 pages. |

<table>
<tr>
<td width="50%" valign="top"><img src="./docs/assets/readme/practice.en.png" alt="A solved fill-in exercise with every gap in green" /></td>
<td width="50%" valign="top"><img src="./docs/assets/readme/quiz.en.png" alt="A quiz question answered correctly, with the explanation below" /></td>
</tr>
</table>

**Practise.** Instant feedback and a way back to the theory. **Test yourself.** The answer comes with the reason.

## Study, miss, review

A quiz score tells you how you did. It does not fix anything. So the guide closes the loop:

```mermaid
flowchart LR
    A["Take the quiz"] --> B["Press Progress for AI"] --> C["Paste it in the chat"] --> D["Get a short review of your mistakes"]
    D --> A
```

What gets copied looks like this:

```text
=== SETCIENCIES PROGRESS v1 ===
guide: Study Guide · Database Transactions & ACID Guarantees
storageKey: study_cs_acid_v1
lang: en
date: 2026-12-31
level 1: 3/4 correct, 4/4 answered
level 2: 0/4 correct, 0/4 answered
level 3: 0/4 correct, 0/4 answered

missed (1):
- [n1_q3 · L1 · t-lifecycle · Lecture 3 p.4] Which ACID property ensures committed updates survive a sudden power failure?
    chose: Statement Atomicity guarantees | correct: Durability
...
=== END PROGRESS ===
```

Your agent works out the confusion behind each miss, explains it from a different angle and writes **new** questions, so you cannot pass by remembering the old answers.

## Activity sheets, when you want harder problems

Ask for practice activities and you get a separate sheet: open problems with hints and solutions ranked from best to weakest, both hidden until you open them. Mark each one as solved or to review.

<div align="center"><img src="./docs/assets/readme/activities.en.png" alt="An open activity about a balance bug, with its code, a hidden hint and hidden solutions" width="800" /></div>

## On your phone, at night

Pages are dealt to fit the screen, so a phone gets more, shorter pages. Warm dark mode is one click away.

<div align="center">
<img src="./docs/assets/readme/phone.en.png" alt="A theory page on a phone" width="220" />&nbsp;&nbsp;
<img src="./docs/assets/readme/dark.en.png" alt="The same theory page in dark mode" width="610" />
</div>

## How it works

The model never writes the web page. It writes **only the content**, in six plain blocks, and a compiler that ships with the skill builds the page around it.

```mermaid
flowchart LR
    A["Your PDFs, slides, notes or code"] --> B["The agent writes six content blocks"] --> C["build_guide.py checks and compiles"] --> D["One offline HTML file"]
    C -. "✗" .-> B
```

| The six blocks | |
| :--- | :--- |
| `meta` | Language, title and a key for saving progress |
| `hero` | The cover |
| `theory` | One card per topic |
| `practice` | Fill-in exercises |
| `quiz` | Questions as JSON |
| `cheat-sheet` | The summary to print |

In the included database example, the content is about **17 KB** of text and the finished file about **210 KB**: the engine, the styles and the font never have to be generated again.

### A guide that fails the checks is not built

- **No answer giveaways.** Correct letters are spread out, and the right option cannot be conspicuously the longest.
- **Every exercise can be solved.** No gap without a matching chip or option.
- **Quotes are real.** With `--sources`, each quoted sentence must appear in your material.
- **Nothing calls home.** No external links or injected scripts, and a strict Content-Security-Policy blocks network requests.
- **Readable in dark mode.** Diagrams must use the theme colours.

These checks catch structural problems. They cannot tell whether an explanation is correct, so keep your own notes at hand.

## Things you can ask

| For | Say |
| :--- | :--- |
| A new guide | Make me a study guide on cellular respiration from these notes. |
| Activities | Write practice activities with hidden solutions about transactions. |
| A change | In SQL.html, add six harder level III questions. |
| A review | *(paste your progress report)* |

<a id="cli"></a>

## Using the compiler yourself

Python 3.11 or newer, standard library only. On Windows, use `py -3`.

**Build the included examples**

```bash
python3 scripts/build_guide.py examples/cs_acid_transactions.slots.txt -o ACID.html
python3 scripts/build_guide.py examples/biology_cell_respiration.slots.txt -o Biology.html
python3 scripts/build_guide.py examples/cs_acid_activities.slots.txt -o "ACID - Activities.html"
```

**Change a guide without opening its HTML**

```bash
python3 scripts/build_guide.py --outline ACID.html                              # ids
python3 scripts/build_guide.py --extract ACID.html --card t-lifecycle -o card.html
python3 scripts/build_guide.py --guide ACID.html --patch-card t-lifecycle card.html
python3 scripts/build_guide.py --extract ACID.html -o acid.slots.txt            # all six blocks
```

**Run the tests**

```bash
python3 -m unittest discover -s tests -v
```

## Questions

<details>
<summary><strong>Do I need to know how to code?</strong></summary>

No. You talk to your agent and open the file it gives you.

</details>

<details>
<summary><strong>Which languages?</strong></summary>

The interface is built in for English, Spanish, Catalan, French, German, Portuguese and Italian, and any label can be replaced. The content is written in whatever language you ask for.

</details>

<details>
<summary><strong>Where is my progress?</strong></summary>

In the browser on your device. Nothing is uploaded. The progress report only leaves your computer if you paste it somewhere.

</details>

<details>
<summary><strong>Can I share a guide?</strong></summary>

Yes, it is a single file. Check that you are allowed to share the material it was built from.

</details>

<details>
<summary><strong>Which browsers?</strong></summary>

Current ones. The tests run in Chrome and WebKit.

</details>

## License

MIT, see [LICENSE](./LICENSE). The embedded font is Atkinson Hyperlegible Next, under the [SIL Open Font License](./assets/fonts/OFL.txt).
