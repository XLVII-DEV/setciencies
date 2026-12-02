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
MarkItDown does **not** OCR and fails silently. After converting, check word counts (`wc -w` / `(Get-Content f.md | Measure-Object -Word).Words`): **< ~50 words per page ⇒ scanned**. OCR it before reading, by OS:
- **macOS** (no installs): `swift scripts/ocr_macos.swift "in.pdf" es-ES > "$SCRATCH/sources/in.md"` (PDFKit + Vision; ~1 s/page).
- **Linux**: `ocrmypdf -l spa --force-ocr in.pdf out.pdf && markitdown out.pdf`, or `pdftoppm -r 200 -png in.pdf p && for i in p*.png; do tesseract "$i" - -l spa; done`.
- **Windows**: `winget install UB-Mannheim.TesseractOCR` (+ poppler for `pdftoppm`), then the Linux tesseract loop in PowerShell. Without installs: the agent's native PDF reading (needs page rendering; more tokens).
Use the language code of the source (`spa`/`cat`/`eng` for tesseract; `es-ES`/`ca-ES`/`en-US` for Vision).

## Clean noisy tables before reading
Textbooks laid out in columns convert into fake tables (`| --- |`, empty cells). Strip them, cross-platform:
```bash
python3 -c "import re,sys;p=sys.argv[1];t=open(p,encoding='utf-8').read();t=re.sub(r'\|',' ',t);t=re.sub(r'-{3,}','',t);t=re.sub(r'[ \t]+',' ',t);t=re.sub(r'\n\s*\n+','\n',t);open(p,'w',encoding='utf-8').write(t)" file.md
```
(On Windows use `py -3` instead of `python3`.)

- **Token budget**: Markdown costs ~10× fewer tokens than reading PDF pages directly (188 slide pages ≈ 30k tokens as `.md` vs ≈ 300k as PDF). Never dump every converted file into context: first map headings (`grep -n '^#\|^[0-9]\.'` or `Select-String -Pattern '^#|^[0-9]\.'`), then read only the sections the guide needs. For exams covering whole units, read each unit once after cleaning; strip repeated slide footers.
