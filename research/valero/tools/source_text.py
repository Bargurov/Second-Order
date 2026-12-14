"""Page texts of the retained Valero documents, the same way every time.

All are SEC EDGAR HTML copies (approval valero-sec-docs-01): the 10-K's and the 10-Q's inline XBRL, and three releases
filed as exhibit 99.01 to Forms 8-K. Each 8-K's cover document is retained beside its exhibit (COVERS) to verify the
exhibit's designation. Each file is split at its page breaks, with the hidden XBRL header removed, table cells
separated by spaces and character references decoded. A last part after the final page break that carries no text is
not a page. ``normal`` collapses whitespace, so a quote is checked against the page text whatever the line breaks.
Reads local files only.

The splitting is FCX's (research/fcx/tools/source_text.py), copied so the FCX package stays unchanged until the owner
decides on shared company tooling (decision D6 in
docs/superpowers/specs/2026-11-16-refiner-company-page-design.md (private; not in the public repository)).

Run ``python -I source_text.py <source id> <out folder>`` to write one normalized text file per page.
"""
import html
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
VALERO = REPO / "data/company-sources/valero"
SOURCES = {
    "10k-2025": VALERO / "sec-10k-2025/vlo-20251231.htm",
    "10q-2026q3": VALERO / "sec-10q-2026q3/vlo-20260930.htm",
    "release-2026q3": VALERO / "sec-8k-2026-10-22/a9302026exh9901earningsrel.htm",
    "news-2026-10-30": VALERO / "sec-8k-2026-10-30/a10302026exh9901pressrelea.htm",
    "release-2025q4": VALERO / "sec-8k-2026-01-29/a12312025exh9901earningsre.htm",
}
COVERS = {
    "release-2026q3": VALERO / "sec-8k-2026-10-22/vlo-20261022.htm",
    "news-2026-10-30": VALERO / "sec-8k-2026-10-30/vlo-20261029.htm",
    "release-2025q4": VALERO / "sec-8k-2026-01-29/vlo-20260129.htm",
}


def normal(text: str) -> str:
    """One line, single spaces, typographic quotes and dashes kept as printed."""
    return re.sub(r"\s+", " ", text.replace("\xa0", " ")).strip()


def html_pages(path: Path) -> list[str]:
    text = path.read_bytes().decode("utf-8")
    text = re.sub(r"<ix:header>.*?</ix:header>", " ", text, flags=re.S)
    parts = re.split(r"<hr[^>]*page-break-after:\s*always[^>]*/?>|"
                     r"<div[^>]*page-break-(?:after|before):\s*always[^>]*>", text, flags=re.I)
    pages = []
    for part in parts:
        part = re.sub(r"<(?:br|/p|/div|/tr|/li|/h\d|/t[dh])[^>]*>", " ", part, flags=re.I)
        pages.append(normal(html.unescape(re.sub(r"<[^>]+>", "", part))))
    if len(pages) > 1 and not pages[-1]:
        pages.pop()
    return pages


def pages(source: str) -> list[str]:
    return html_pages(SOURCES[source])


def cover_pages(source: str) -> list[str]:
    return html_pages(COVERS[source])


if __name__ == "__main__":
    out = Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    texts = cover_pages(sys.argv[1][6:]) if sys.argv[1].startswith("cover:") else pages(sys.argv[1])
    for number, text in enumerate(texts, 1):
        (out / f"{number:03d}.txt").write_bytes(text.encode("utf-8"))
    print(sys.argv[1], len(texts), "pages")
