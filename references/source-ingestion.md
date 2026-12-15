# Source Ingestion (token-efficient reading)

**Convert source documents to Markdown before reading**: if [MarkItDown](https://github.com/microsoft/markitdown) is installed (`markitdown --version`), convert every non-text source (PDF, DOCX, PPTX, XLSX, EPUB, HTML, images) to Markdown first and read the `.md`, never the binary. Write output to the agent's scratch/temp folder (`$SCRATCH`), not next to the user's files.

macOS / Linux (bash/zsh):
```bash
for f in sources/*; do markitdown "$f" -o "$SCRATCH/sources/$(basename "${f%.*}" | tr ' ' _).md"; done
```
Windows (PowerShell):
```powershell
Get-ChildItem sources\* | ForEach-Object { markitdown $_.FullName -o "$env:SCRATCH\sources\$($_.BaseName -replace ' ','_').md" }
```
If MarkItDown is missing, fall back to the agent's native PDF/Office reading and suggest `pipx install 'markitdown[all]'` (Python ≥ 3.10). MarkItDown does not read `.odt`: use `pandoc file.odt -t gfm -o file.md`.

## Scanned PDFs (MarkItDown returns empty text)
MarkItDown does **not** OCR and fails silently. **For PDFs, use the one-command wrapper on any OS** (stdlib only): it runs MarkItDown, detects scans (< ~50 words/page), OCRs with the first available engine, keeps MarkItDown's text if OCR recovers less, and exits `2` with OS-specific install hints if no engine exists:
```bash
python3 scripts/ocr_pdf.py "in.pdf" -o "$SCRATCH/sources/in.md" --lang es   # Windows: py -3 scripts\ocr_pdf.py ...
```
Flags: `--lang es|ca|en|fr|de|pt|it`, `--force-ocr` (skip MarkItDown), `--min-words N`, `--raw` (skip cleanup). The last line prints the backend used. Engines it tries, in order (also usable manually):
- **macOS** (no installs): `swift scripts/ocr_macos.swift "in.pdf" es-ES > "$SCRATCH/sources/in.md"` (PDFKit + Vision; ~1 s/page).
- **Linux**: `ocrmypdf -l spa --force-ocr in.pdf out.pdf && markitdown out.pdf`, or `pdftoppm -r 200 -png in.pdf p && for i in p*.png; do tesseract "$i" - -l spa; done`.
- **Windows**: `winget install UB-Mannheim.TesseractOCR` (+ poppler for `pdftoppm`), then the Linux tesseract loop in PowerShell. Without installs: the agent's native PDF reading (needs page rendering; more tokens).
Use the language code of the source (`spa`/`cat`/`eng` for tesseract; `es-ES`/`ca-ES`/`en-US` for Vision).

## Multiple PDFs (folder mode + `index.md`)
Pass a folder instead of a single file to convert every top-level `*.pdf` (case-insensitive, non-recursive, sorted with `casefold`) into one output directory:
```bash
python3 scripts/ocr_pdf.py "<folder>/" -o "$SCRATCH/sources" --lang es   # Windows: py -3 scripts\ocr_pdf.py ...
```
Each PDF is written as `<stem>.md` (case-insensitive collisions become `<stem>-2.md`, `-3`…; `--raw` skips cleanup), alongside a deterministic **`index.md`** containing totals (PDFs, converted, failed, total words) and, per PDF, its `.md` filename, backend, word/line counts, and a table of `#`–`###` headings (outside code fences) with exact line ranges (`start–end`) and word counts. Texts without `#` (OCR, most PDF conversions) get guessed headings marked `~` ("Tema 2 …", "3.1 Title", short ALL-CAPS lines; numbered lists are skipped): treat them as hints — read `index.md` first to open only the ranges needed. Exit codes: `0` all converted, `1` some failed (the rest still convert and failures are recorded in `index.md`), `2` all failed (or empty folder). Leaving `index.md` inside `$SCRATCH/sources` when passing `--sources "$SCRATCH/sources"` to `build_guide.py` is harmless.

## Clean noisy tables before reading
`ocr_pdf.py` already cleans its output (use `--raw` to disable). For other converted files (DOCX/PPTX via MarkItDown), textbooks laid out in columns convert into fake tables (`| --- |`, empty cells). Strip them, cross-platform:
```bash
python3 -c "import sys;sys.path.insert(0,'scripts');from ocr_pdf import clean_text as c;p=sys.argv[1];t=open(p,encoding='utf-8').read();open(p,'w',encoding='utf-8').write(c(t))" file.md
```
(On Windows use `py -3` instead of `python3`.)

- **Token budget**: Markdown costs ~10× fewer tokens than reading PDF pages directly (188 slide pages ≈ 30k tokens as `.md` vs ≈ 300k as PDF). Never dump every converted file into context: first map headings (`grep -n '^#\|^[0-9]\.'` or `Select-String -Pattern '^#|^[0-9]\.'`), then read only the sections the guide needs. For exams covering whole units, read each unit once after cleaning; strip repeated slide footers.
