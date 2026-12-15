#!/usr/bin/env python3
"""
Cross-platform PDF -> Markdown/text with automatic OCR fallback for scanned PDFs.

Order:
  1. MarkItDown (if installed). If it yields >= --min-words per page, use it.
  2. OCR backend, first available:
       macOS  -> scripts/ocr_macos.swift (PDFKit + Vision, no installs)
       any    -> ocrmypdf --sidecar (needs ocrmypdf + tesseract)
       any    -> pdftoppm + tesseract
  3. Otherwise exit 2 with install hints for the current OS.

Usage:
    python3 ocr_pdf.py input.pdf -o output.md [--lang es] [--force-ocr] [--min-words 50]
    python3 ocr_pdf.py folder/   -o out_dir/  [--lang es] [--force-ocr] [--min-words 50]
    (Windows: py -3 ocr_pdf.py ...)
"""
from __future__ import annotations

import argparse
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path
from typing import Callable, List, NamedTuple, Optional, Sequence, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
SWIFT_OCR = SCRIPT_DIR / "ocr_macos.swift"

# short code -> (tesseract code, Apple Vision code)
LANGS = {
    "es": ("spa", "es-ES"),
    "ca": ("cat", "ca-ES"),
    "en": ("eng", "en-US"),
    "fr": ("fra", "fr-FR"),
    "de": ("deu", "de-DE"),
    "pt": ("por", "pt-PT"),
    "it": ("ita", "it-IT"),
}

INSTALL_HINTS = {
    "Darwin": "Install Xcode Command Line Tools (`xcode-select --install`) for `swift`, "
              "or `brew install ocrmypdf tesseract-lang`.",
    "Linux": "`sudo apt install ocrmypdf tesseract-ocr-spa tesseract-ocr-cat poppler-utils` "
             "(or your distro's equivalent).",
    "Windows": "`winget install UB-Mannheim.TesseractOCR` and poppler "
               "(`winget install oschwartz10612.Poppler`), then reopen the terminal.",
}


def _force_utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass


def lang_codes(lang: str) -> Tuple[str, str]:
    """Map a short code (es) to (tesseract, vision) codes; pass unknown codes through."""
    return LANGS.get(lang.lower(), (lang, lang))


_PAGE_RE = re.compile(rb"/Type\s*/Page(?![a-zA-Z])")
_PAGES_COUNT_RE = re.compile(rb"/Type\s*/Pages\b[^>]*?/Count\s+(\d+)|/Count\s+(\d+)[^>]*?/Type\s*/Pages\b")


def _object_streams(data: bytes) -> List[bytes]:
    """Inflate PDF 1.5+ object streams (/Type /ObjStm), where page dictionaries are usually hidden."""
    out: List[bytes] = []
    for m in re.finditer(rb"/Type\s*/ObjStm\b", data):
        start = data.find(b"stream", m.end())
        if start < 0:
            continue
        start += len(b"stream")
        start += 2 if data[start:start + 2] == b"\r\n" else 1
        end = data.find(b"endstream", start)
        if end < 0:
            continue
        try:
            out.append(zlib.decompressobj().decompress(data[start:end]))
        except zlib.error:
            continue
    return out


def count_pages(pdf: Path) -> int:
    """Page count without third-party libs: /Type /Page objects and the /Pages /Count, both in plain
    text and inside compressed object streams (otherwise modern PDFs look like 1 page and skip OCR)."""
    data = pdf.read_bytes()
    best = 1
    for chunk in [data] + _object_streams(data):
        best = max(best, len(_PAGE_RE.findall(chunk)))
        for m in _PAGES_COUNT_RE.finditer(chunk):
            best = max(best, int(m.group(1) or m.group(2)))
    return best


def word_count(text: str) -> int:
    """Count real words, ignoring <!-- page N --> markers so an empty OCR never looks successful."""
    return len(re.findall(r"\w{2,}", re.sub(r"<!--.*?-->", " ", text, flags=re.DOTALL)))


def is_scanned(text: str, pages: int, min_words: int) -> bool:
    return word_count(text) < min_words * pages


_CAPTION_RE = re.compile(r"^\s*[•\-]?\s*(fig(ura|ure)?s?\.?|ilustraci[oó]n|imagen|image)\s*\d+[a-z]?\b",
                         re.IGNORECASE)
_PAGE_NUM_RE = re.compile(r"^\s*[-–—]?\s*\d{1,4}\s*[-–—]?\s*$")
_NOISE_RE = re.compile(r"^[\s\W_]{0,6}$")  # lines with only punctuation / OCR crumbs
_CODE_CHARS_RE = re.compile(r"[{}()\[\];=<>]")  # code lines (`}`, `);`, `x = 1;`) are body content
_TABLE_SEP_RE = re.compile(r"^\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)*\|?$")  # |---|:--:| or ---
_TABLE_ROW_RE = re.compile(r"^\|.*\|$")
_FENCE_RE = re.compile(r"^(`{3,}|~{3,})(.*)$")  # CommonMark fence: ``` / ~~~ (3+), closed by the same char, >= length
# Short control lines (Python/YAML/shell) repeat legitimately in code: never deduplicate them as headers
_CONTROL_RE = re.compile(r"^(?:else|elif\b.*|try|except\b.*|finally|pass|break|continue|return\b.*|fi|done|end)\s*:?$")


def clean_text(text: str) -> str:
    """Token-saving cleanup that never drops body content.

    Removes: Markdown table separators/rules (rows are flattened, code pipes kept), standalone page numbers, figure-caption
    lines (they repeat the body text), punctuation-only crumbs, short headers/footers
    repeated >= 3 times (first occurrence kept; never code-like lines with {}();=<>, indented lines or short
    control lines such as else:/pass/break), and runs of blank lines (collapsed to one, so paragraphs stay
    separate). Leading indentation is kept, and fenced blocks (``` or ~~~, 3+ chars, closed by the same char
    and at least the same length) are left untouched, so code keeps its structure.
    """
    lines: List[tuple] = []  # (line to emit, comparison key, inside a code fence, indented)
    fence = ""  # opening fence of the current code block ("" = outside)
    for ln in text.splitlines():
        s = ln.strip()
        m = _FENCE_RE.match(s)
        if fence:
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence) and not m.group(2).strip():
                fence = ""  # closing fence
            lines.append((ln.rstrip(), s, True, False))
            continue
        if m and not (m.group(1)[0] == "`" and "`" in m.group(2)):  # ```inline``` on one line is not a fence
            fence = m.group(1)
            lines.append((ln.rstrip(), s, True, False))
            continue
        if _TABLE_SEP_RE.match(s):
            continue  # Markdown table separator / horizontal rule
        indent = ln[: len(ln) - len(ln.lstrip())]
        if _TABLE_ROW_RE.match(s):
            cells = [c.strip() for c in s.strip("|").split("|")]
            s = " ".join(c for c in cells if not re.fullmatch(r":?-{3,}:?", c))  # flatten only real table rows
            indent = ""
        s = re.sub(r"[ \t]+", " ", s).strip()
        # Code indentation (<= 16 columns) marks a code line; a deep indent is a centred header/footer instead
        lines.append((indent + s if s else "", s, False, 0 < len(indent.expandtabs(4)) <= 16))
    counts: dict = {}
    for _, key, fenced, _ind in lines:
        if not fenced and 0 < len(key) <= 40:
            counts[key] = counts.get(key, 0) + 1
    seen: set = set()
    out: List[str] = []
    for ln, key, fenced, indented in lines:
        if fenced:
            out.append(ln)
            continue
        if not key:
            if out and out[-1] != "":
                out.append("")  # keep one blank line between paragraphs
            continue
        if key.startswith("<!-- page"):
            continue
        is_code = bool(_CODE_CHARS_RE.search(key)) or indented or bool(_CONTROL_RE.match(key))
        if _PAGE_NUM_RE.match(key) or _CAPTION_RE.match(key) or (_NOISE_RE.match(key) and not is_code):
            continue
        if counts.get(key, 0) >= 3 and not is_code:
            if key in seen:
                continue
            seen.add(key)
        out.append(ln)
    while out and out[-1] == "":
        out.pop()
    return "\n".join(out) + "\n"


OCR_TIMEOUT = 1800  # seconds per external command; a hung backend falls through to the next one


def _run(cmd: List[str]) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                              timeout=OCR_TIMEOUT)
    except subprocess.TimeoutExpired:
        print(f"[TIMEOUT] {cmd[0]} exceeded {OCR_TIMEOUT}s; trying next backend.", file=sys.stderr)
        return subprocess.CompletedProcess(cmd, 124, "", "timeout")


def try_markitdown(pdf: Path) -> Optional[str]:
    if not shutil.which("markitdown"):
        return None
    res = _run(["markitdown", str(pdf)])
    return res.stdout if res.returncode == 0 else None


def ocr_swift(pdf: Path, lang: str) -> Optional[str]:
    if platform.system() != "Darwin" or not shutil.which("swift") or not SWIFT_OCR.exists():
        return None
    res = _run(["swift", str(SWIFT_OCR), str(pdf), lang_codes(lang)[1]])
    return res.stdout if res.returncode == 0 and res.stdout.strip() else None


def ocr_ocrmypdf(pdf: Path, lang: str) -> Optional[str]:
    if not shutil.which("ocrmypdf"):
        return None
    with tempfile.TemporaryDirectory() as tmp:
        sidecar = Path(tmp) / "out.txt"
        res = _run(["ocrmypdf", "-l", lang_codes(lang)[0], "--force-ocr", "--sidecar", str(sidecar),
                    str(pdf), str(Path(tmp) / "out.pdf")])
        if res.returncode == 0 and sidecar.exists():
            return sidecar.read_text(encoding="utf-8", errors="replace")
    return None


def ocr_tesseract(pdf: Path, lang: str) -> Optional[str]:
    if not (shutil.which("pdftoppm") and shutil.which("tesseract")):
        return None
    with tempfile.TemporaryDirectory() as tmp:
        prefix = Path(tmp) / "p"
        if _run(["pdftoppm", "-r", "200", "-png", str(pdf), str(prefix)]).returncode != 0:
            return None
        parts: List[str] = []
        for i, img in enumerate(sorted(Path(tmp).glob("p*.png")), 1):
            res = _run(["tesseract", str(img), "-", "-l", lang_codes(lang)[0]])
            if res.returncode != 0:
                print(f"[WARN] tesseract failed on page {i}: {res.stderr.strip()[:200]}", file=sys.stderr)
                continue
            parts.append(f"\n<!-- page {i} -->\n{res.stdout}")
        return "".join(parts) if parts else None


OCR_BACKENDS: List[Tuple[str, Callable[[Path, str], Optional[str]]]] = [
    ("macos-vision", ocr_swift),
    ("ocrmypdf", ocr_ocrmypdf),
    ("tesseract", ocr_tesseract),
]


def convert(pdf: Path, lang: str, force_ocr: bool, min_words: int) -> Tuple[str, str]:
    """Return (backend_name, text). Raises SystemExit(2) if no backend works."""
    pages = count_pages(pdf)
    md_text: Optional[str] = None
    if not force_ocr:
        md_text = try_markitdown(pdf)
        if md_text is not None and not is_scanned(md_text, pages, min_words):
            return "markitdown", md_text
        if md_text is not None:
            print(f"[SCANNED?] markitdown gave {word_count(md_text)} words for ~{pages} pages; running OCR...",
                  file=sys.stderr)
    for name, fn in OCR_BACKENDS:
        text = fn(pdf, lang)
        if text and word_count(text) > 0:  # markers alone do not count as words
            # Short digital PDFs can look "scanned"; keep MarkItDown if OCR does not recover more text
            if md_text is not None and word_count(md_text) >= word_count(text):
                return "markitdown", md_text
            return name, text
    if md_text is not None and word_count(md_text) > 0:
        return "markitdown", md_text
    hint = INSTALL_HINTS.get(platform.system(), INSTALL_HINTS["Linux"])
    print(f"[NO OCR BACKEND] No OCR engine available. {hint}\n"
          "Fallback: let the agent read the PDF pages natively (more tokens).", file=sys.stderr)
    raise SystemExit(2)


_HEADING_RE = re.compile(r"^\s{0,3}(#{1,3})[ \t]+(.+?)(?:[ \t]+#+[ \t]*)?$")


# NamedTuple, not @dataclass: with `from __future__ import annotations`, Python 3.13/3.14 dataclasses crash
# when this script is loaded by path without a sys.modules entry (as the tests and agents do)
class Section(NamedTuple):
    heading: str
    start_line: int
    end_line: int
    words: int


class PdfEntry(NamedTuple):
    pdf: str
    md: Optional[str] = None
    backend: Optional[str] = None
    words: int = 0
    lines: int = 0
    sections: Tuple[Section, ...] = ()
    error: Optional[str] = None


def file_lines(text: str) -> List[str]:
    """Split like grep/editors do: only on \n (str.splitlines also breaks on \f, \v, \u2028..., which
    OCR/pdfminer output keeps with --raw, and would shift every line number in index.md)."""
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    return [ln[:-1] if ln.endswith("\r") else ln for ln in lines]


_NUMBERED_RE = re.compile(r"^(\d{1,2}(?:\.\d{1,2}){0,3})(?:[.)]|\.-)?\s+(?=[^\W\d_])")
_UNIT_RE = re.compile(
    r"^(?:tema|unidad|unitat|uf|bloque?|cap[ií]tulo|cap[ií]tol|apartado|apartat|lecci[oó]n?|lli[cç][oó]|chapter|unit|"
    r"lecture|section|part|chapitre|unit[eé]|kapitel|einheit|unidade|aula|capitolo|unit[aà]|lezione)\s+(?:\d{1,2}|[IVX]{1,5})\b",
    re.IGNORECASE)


def guess_headings(lines: Sequence[str]) -> List[Tuple[int, str]]:
    """Likely headings of a text without '#' (OCR and most PDF conversions lose them): "Tema 2 ...",
    "3.1 Title" and short ALL-CAPS lines. Numbered lists and pages full of matches are discarded."""
    rows = [(i, ln.strip()) for i, ln in enumerate(lines, 1) if ln.strip()]

    def top_number(pos: int) -> Optional[int]:
        m = _NUMBERED_RE.match(rows[pos][1]) if 0 <= pos < len(rows) else None
        return int(m.group(1)) if m and "." not in m.group(1) else None

    found: List[Tuple[int, str]] = []
    for pos, (num, s) in enumerate(rows):
        if len(s) > 80 or len(s.split()) > 12 or s[-1] in ".,;:?!" or re.search(r"[{}=<>|\\]|\.{4,}", s):
            continue
        letters = [c for c in s if c.isalpha()]
        numbered = _NUMBERED_RE.match(s)
        if numbered:
            n = top_number(pos)
            # "1. Open" / "2. Save" on consecutive lines is a list, not two chapters
            ok = s[numbered.end()].isupper() and (n is None or (top_number(pos + 1) != n + 1 and top_number(pos - 1) != n - 1))
        else:
            ok = bool(_UNIT_RE.match(s)) or (len(letters) >= 6 and len(s.split()) >= 2 and all(c.isupper() for c in letters))
        if ok and not (found and found[-1][1] == s):
            found.append((num, s))
    return found if 2 <= len(found) <= max(2, len(rows) // 4) else []


def extract_sections(text: str) -> List[Section]:
    """Return #..### headings outside ```/~~~ fences with 1-based line ranges and word counts.
    Without any '#', fall back to guessed headings, marked with a leading "~"."""
    lines = file_lines(text)
    total_lines = len(lines)
    headings: List[Tuple[int, str]] = []
    fence = ""
    for idx, ln in enumerate(lines, 1):
        s = ln.strip()
        m = _FENCE_RE.match(s)
        if fence:
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence) and not m.group(2).strip():
                fence = ""
            continue
        if m and not (m.group(1)[0] == "`" and "`" in m.group(2)):
            fence = m.group(1)
            continue
        hm = _HEADING_RE.match(ln)
        if hm:
            headings.append((idx, f"{hm.group(1)} {hm.group(2).strip()}"))
    if not headings:
        headings = [(num, f"~ {title}") for num, title in guess_headings(lines)]
        if headings and any(ln.strip() for ln in lines[: headings[0][0] - 1]):
            headings.insert(0, (1, "(before the first heading)"))
    if not headings:
        start = 1 if total_lines else 0
        return [Section("(no headings)", start, total_lines, word_count(text))]
    sections: List[Section] = []
    for i, (start, heading) in enumerate(headings):
        end = headings[i + 1][0] - 1 if i + 1 < len(headings) else total_lines
        words = word_count("\n".join(lines[start - 1 : end]))
        sections.append(Section(heading, start, end, words))
    return sections


def list_pdfs(src: Path) -> List[Path]:
    """Return top-level *.pdf files (case-insensitive extension) sorted deterministically by casefold."""
    return sorted(
        (p for p in src.iterdir() if p.is_file() and p.suffix.casefold() == ".pdf"),
        key=lambda p: (p.name.casefold(), p.name),
    )


def _unique_md_name(stem: str, used: set[str]) -> str:
    name = f"{stem}.md"
    n = 2
    while name.casefold() in used:
        name = f"{stem}-{n}.md"
        n += 1
    used.add(name.casefold())
    return name


def _short_error(exc: BaseException) -> str:
    if isinstance(exc, SystemExit):
        if exc.code == 2:
            return "no OCR backend available (exit 2)"
        if isinstance(exc.code, str) and exc.code.strip():
            msg = exc.code.strip()
        else:
            return f"exit {exc.code}"
    else:
        msg = str(exc).strip()
        name = type(exc).__name__
        msg = f"{name}: {msg}" if msg and not msg.startswith(name) else (msg or name)
    return re.sub(r"\s+", " ", msg)[:160]


def build_index(entries: Sequence[PdfEntry]) -> str:
    """Build a deterministic Markdown index (no dates or absolute paths) for converted PDFs."""
    total = len(entries)
    failed = sum(1 for e in entries if e.error is not None)
    converted = total - failed
    total_words = sum(e.words for e in entries if e.error is None)
    out: List[str] = [
        "# Sources Index",
        "",
        f"Total PDFs: {total} | Converted: {converted} | Failed: {failed} | Total words: {total_words}",
    ]
    for e in entries:
        out.extend(["", f"## {e.pdf}", ""])
        if e.error is not None:
            reason = e.error.replace("`", "'")
            out.append(f"- Status: FAILED (`{reason}`)")
            continue
        out.append(f"- File: `{e.md}`")
        out.append(f"- Backend: `{e.backend}`")
        out.append(f"- Words: {e.words} | Lines: {e.lines}")
        out.extend(["", "| Section | Lines | Words |", "| --- | --- | --- |"])
        for sec in e.sections:
            heading = sec.heading.replace("|", "\\|")
            out.append(f"| {heading} | {sec.start_line}\u2013{sec.end_line} | {sec.words} |")
    return "\n".join(out) + "\n"


def convert_folder(
    src: Path,
    out: Path,
    lang: str = "es",
    force_ocr: bool = False,
    min_words: int = 50,
    raw: bool = False,
) -> int:
    """Convert all top-level PDFs in src into out/ plus index.md.

    Returns 0 if all succeeded, 1 if some failed, 2 if all failed.
    """
    pdfs = sorted(list_pdfs(src), key=lambda p: (p.name.casefold(), p.name))
    if not pdfs:
        raise ValueError(f"no PDF files found in: {src}")
    out.mkdir(parents=True, exist_ok=True)
    used: set[str] = {"index.md"}
    entries: List[PdfEntry] = []
    for pdf in pdfs:
        try:
            backend, text = convert(pdf, lang, force_ocr, min_words)
            if not raw:
                text = clean_text(text)
            md_name = _unique_md_name(pdf.stem, used)
            (out / md_name).write_text(text, encoding="utf-8", newline="\n")
        except (SystemExit, Exception) as exc:
            reason = _short_error(exc)
            entries.append(PdfEntry(pdf=pdf.name, error=reason))
            print(f"[FAIL] {pdf.name}: {reason}", file=sys.stderr)
            continue
        words = word_count(text)
        line_count = len(file_lines(text))
        sections = tuple(extract_sections(text))
        entries.append(PdfEntry(pdf=pdf.name, md=md_name, backend=backend, words=words, lines=line_count,
                                sections=sections))
        print(f"[OK] {pdf.name} -> {md_name} ({words} words, {line_count} lines, backend={backend})")
    index_path = out / "index.md"
    index_path.write_text(build_index(entries), encoding="utf-8", newline="\n")
    failed = sum(1 for e in entries if e.error is not None)
    converted = len(entries) - failed
    total_words = sum(e.words for e in entries if e.error is None)
    print(f"[DONE] {converted}/{len(entries)} PDFs converted ({failed} failed, {total_words} words) -> {index_path}")
    if failed == 0:
        return 0
    return 2 if converted == 0 else 1


def main() -> None:
    _force_utf8_stdio()
    ap = argparse.ArgumentParser(description="PDF (or folder of PDFs) -> text with automatic OCR fallback.")
    ap.add_argument("pdf", type=Path, help="input PDF file or folder of PDFs")
    ap.add_argument("-o", "--out", type=Path, required=True, help="output .md file or output folder")
    ap.add_argument("--lang", default="es", help="es, ca, en, fr, de, pt, it (default: es)")
    ap.add_argument("--force-ocr", action="store_true", help="skip MarkItDown and OCR directly")
    ap.add_argument("--min-words", type=int, default=50, help="words per page below which a PDF counts as scanned")
    ap.add_argument("--raw", action="store_true", help="skip token-saving cleanup (captions, page numbers, table noise)")
    args = ap.parse_args()
    if args.pdf.is_dir():
        if not list_pdfs(args.pdf):
            ap.error(f"no PDF files found in: {args.pdf}")
        if args.out.exists() and not args.out.is_dir():
            ap.error(f"output path is not a folder: {args.out}")
        rc = convert_folder(args.pdf, args.out, args.lang, args.force_ocr, args.min_words, args.raw)
        if rc:
            raise SystemExit(rc)
        return
    if not args.pdf.is_file():
        ap.error(f"file not found: {args.pdf}")
    backend, text = convert(args.pdf, args.lang, args.force_ocr, args.min_words)
    if not args.raw:
        text = clean_text(text)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(text, encoding="utf-8", newline="\n")
    print(f"[OK] {args.out} ({word_count(text)} words, backend={backend})")


if __name__ == "__main__":
    main()
