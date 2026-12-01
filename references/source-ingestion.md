# Source Ingestion (token-efficient reading)

**Convert source documents to Markdown before reading**: if [MarkItDown](https://github.com/microsoft/markitdown) is installed (`markitdown --version`), convert every non-text source (PDF, DOCX, PPTX, XLSX, EPUB, HTML, images) to Markdown first and read the `.md`, never the binary. It preserves headings, lists and tables and costs far fewer tokens. Write the output to the agent's scratch/temp folder (`$SCRATCH` below), not next to the user's files:
```bash
markitdown slides.pptx -o "$SCRATCH/sources/slides.md"
for f in sources/*; do markitdown "$f" -o "$SCRATCH/sources/$(basename "${f%.*}").md"; done
```
Then `grep` the Markdown for the topic and read only the relevant sections. If MarkItDown is missing, fall back to the agent's native PDF/Office reading and suggest `pipx install 'markitdown[all]'` (Python ≥ 3.10). MarkItDown does not read `.odt`: use `pandoc file.odt -t gfm -o file.md`.
- **Token budget**: Markdown costs ~10× fewer tokens than reading PDF pages directly (one measured case: 188 slide pages ≈ 30k tokens as `.md` vs ≈ 300k as PDF). Never `cat` every converted file into context: first `wc -w` and `grep -n '^#\|^[0-9]\.'` to map headings, then read only the sections the guide needs. Slide decks repeat titles and footers on every page; strip them (`grep -v` the repeated footer) before reading.
