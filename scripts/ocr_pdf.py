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
from typing import Callable, List, Optional, Tuple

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


def main() -> None:
    _force_utf8_stdio()
    ap = argparse.ArgumentParser(description="PDF -> text with automatic OCR fallback.")
    ap.add_argument("pdf", type=Path)
    ap.add_argument("-o", "--out", type=Path, required=True)
    ap.add_argument("--lang", default="es", help="es, ca, en, fr, de, pt, it (default: es)")
    ap.add_argument("--force-ocr", action="store_true", help="skip MarkItDown and OCR directly")
    ap.add_argument("--min-words", type=int, default=50, help="words per page below which a PDF counts as scanned")
    ap.add_argument("--raw", action="store_true", help="skip token-saving cleanup (captions, page numbers, table noise)")
    args = ap.parse_args()
    if not args.pdf.is_file():
        ap.error(f"file not found: {args.pdf}")
    backend, text = convert(args.pdf, args.lang, args.force_ocr, args.min_words)
    if not args.raw:
        text = clean_text(text)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(text, encoding="utf-8")
    print(f"[OK] {args.out} ({word_count(text)} words, backend={backend})")


if __name__ == "__main__":
    main()
