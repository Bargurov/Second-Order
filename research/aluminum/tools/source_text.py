"""Texts of the retained aluminium sources, the same way every time. Reads local files only.

- SEC EDGAR HTML (10-K, 10-Q, 8-K covers and exhibits): split at the HTML page breaks with the hidden XBRL header
  removed, table cells separated by spaces and character references decoded. This is Valero's splitting
  (research/valero/tools/source_text.py), copied so neither package depends on the other.
- EIA HTML pages: one page each, scripts, styles and navigation markup removed.
- PDF (USGS chapters, DOE, EIA MECS, JRC, the reused copper chapter): one text per PDF page, read with pypdf. pypdf is
  not a project requirement; without it the PDF quote checks are skipped and the checker says so.
- XLSX (the two USGS Minerals Yearbook workbooks): every sheet's cells as printed strings, read with the standard
  library (zip + XML), so a figure is checked against its cell, not against a rendering.
- CSV (the reused USGS MCS 2026 data release): rows as printed, windows-1252.

``normal`` collapses whitespace and unifies a few typographic variants (non-breaking spaces, soft hyphens), so a quote
is checked against the page text whatever the line breaks. Quotes keep their own quotation marks and dashes.

Run ``python -I source_text.py <source id> <out folder>`` to write one normalized text file per page (or one file per
sheet for a workbook).
"""
import csv
import html
import io
import re
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree

REPO = Path(__file__).resolve().parents[3]
AL = REPO / "data/sector-sources/aluminum"
CU = REPO / "data/sector-sources/copper"

# source id -> (kind, path)
FILES = {
    "usgs-csv-2026": ("csv", CU / "usgs-csv-2026/MCS2026_Commodities_Data.csv"),
    "usgs-mcs2026-copper": ("pdf", CU / "usgs-2026/mcs2026-copper.pdf"),
    "usgs-mcs2026-aluminum": ("pdf", AL / "usgs-mcs2026-aluminum/mcs2026-aluminum.pdf"),
    "usgs-mcs2026-bauxite": ("pdf", AL / "usgs-mcs2026-bauxite-alumina/mcs2026-bauxite-alumina.pdf"),
    "usgs-myb2022-aluminum-tables": ("xlsx", AL / "usgs-myb2022-aluminum-tables/myb1-2022-alumi-ERT.xlsx"),
    "usgs-myb2022-bauxite-tables": ("xlsx", AL / "usgs-myb2022-bauxite-alumina-tables/myb1-2022-bauxite-alumina.xlsx"),
    "doe-bandwidth-2017": ("pdf", AL / "doe-bandwidth-aluminum-2017/Aluminum_bandwidth_study_2017.pdf"),
    "eia-epm-5-6-a": ("eia_html", AL / "eia-epm-table-5-6-a/epm_table_5_6_a.html"),
    "eia-mecs2018-11-1": ("pdf", AL / "eia-mecs2018-table-11-1/Table11_1.pdf"),
    "eia-tie-2014-05-09": ("eia_html", AL / "eia-tie-16211/detail-16211.html"),
    "eia-tie-2017-09-12": ("eia_html", AL / "eia-tie-32872/detail-32872.html"),
    "jrc-2024": ("pdf", AL / "jrc-136525/JRC136525_01.pdf"),
    "cenx-8k-2022-06-22": ("sec_html", AL / "sec-cenx-8k-2022-06-22/tm2219060d1_ex99-1.htm"),
    "cenx-10k-2024": ("sec_html", AL / "sec-cenx-10k-2024/cenx-20241231.htm"),
    "cenx-8k-2025-08-07": ("sec_html", AL / "sec-cenx-8k-2025-08-07/a20250630q2ex991earningsre.htm"),
    "cenx-8k-2026-02-02": ("sec_html", AL / "sec-cenx-8k-2026-02-02/tm264772d1_ex99-1.htm"),
    "cenx-10k-2025": ("sec_html", AL / "sec-cenx-10k-2025/cenx-20251231.htm"),
    "cenx-8k-2026-11-05": ("sec_html", AL / "sec-cenx-8k-2026-11-05/a20260930q3ex991earningsre.htm"),
    "aa-10k-2025": ("sec_html", AL / "sec-aa-10k-2025/aa-20251231.htm"),
    "aa-10q-2026q3": ("sec_html", AL / "sec-aa-10q-2026q3/aa-20260930.htm"),
    "cck-10k-2025": ("sec_html", AL / "sec-cck-10k-2025/cck-20251231.htm"),
    "ball-10k-2025": ("sec_html", AL / "sec-ball-10k-2025/ball-20251231x10k.htm"),
    "f-10k-2025": ("sec_html", AL / "sec-f-10k-2025/f-20251231.htm"),
}
COVERS = {
    "cenx-8k-2022-06-22": AL / "sec-cenx-8k-2022-06-22/tm2219060d1_8k.htm",
    "cenx-8k-2025-08-07": AL / "sec-cenx-8k-2025-08-07/cenx-20250807.htm",
    "cenx-8k-2026-02-02": AL / "sec-cenx-8k-2026-02-02/tm264772d1_8k.htm",
    "cenx-8k-2026-11-05": AL / "sec-cenx-8k-2026-11-05/cenx-20261105.htm",
}
NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
      "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
      "p": "http://schemas.openxmlformats.org/package/2006/relationships"}


def normal(text: str) -> str:
    """One line, single spaces; non-breaking and thin spaces as spaces, soft hyphens removed."""
    text = text.replace("\xa0", " ").replace(" ", " ").replace(" ", " ").replace("\xad", "")
    return re.sub(r"\s+", " ", text).strip()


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


def eia_pages(path: Path) -> list[str]:
    text = path.read_bytes().decode("utf-8", "replace")
    text = re.sub(r"<(script|style|noscript)[^>]*>.*?</\1>", " ", text, flags=re.S | re.I)
    text = re.sub(r"<(?:br|/p|/div|/tr|/li|/h\d|/t[dh])[^>]*>", " ", text, flags=re.I)
    return [normal(html.unescape(re.sub(r"<[^>]+>", " ", text)))]


def pdf_pages(path: Path) -> list[str] | None:
    try:
        from pypdf import PdfReader
    except ImportError:
        return None
    reader = PdfReader(io.BytesIO(path.read_bytes()))
    return [normal(page.extract_text() or "") for page in reader.pages]


def _col(ref: str) -> str:
    return re.match(r"[A-Z]+", ref).group(0)


def xlsx_sheets(path: Path) -> dict[str, dict[str, str]]:
    """{sheet name: {cell ref: value as stored}}; shared and inline strings resolved, numbers as stored text."""
    with zipfile.ZipFile(io.BytesIO(path.read_bytes())) as z:
        shared = []
        if "xl/sharedStrings.xml" in z.namelist():
            root = ElementTree.fromstring(z.read("xl/sharedStrings.xml"))
            for si in root.findall("m:si", NS):
                shared.append("".join(t.text or "" for t in si.iter(f"{{{NS['m']}}}t")))
        book = ElementTree.fromstring(z.read("xl/workbook.xml"))
        rels = ElementTree.fromstring(z.read("xl/_rels/workbook.xml.rels"))
        target = {r.get("Id"): r.get("Target") for r in rels.findall("p:Relationship", NS)}
        out = {}
        for sheet in book.find("m:sheets", NS).findall("m:sheet", NS):
            rid = sheet.get(f"{{{NS['r']}}}id")
            name = target[rid].lstrip("/")
            name = name if name.startswith("xl/") else "xl/" + name
            root = ElementTree.fromstring(z.read(name))
            cells = {}
            for c in root.iter(f"{{{NS['m']}}}c"):
                kind, v = c.get("t"), c.find("m:v", NS)
                if kind == "s" and v is not None:
                    value = shared[int(v.text)]
                elif kind == "inlineStr":
                    value = "".join(t.text or "" for t in c.iter(f"{{{NS['m']}}}t"))
                else:
                    value = v.text if v is not None else None
                if value is not None and value != "":
                    cells[c.get("r")] = value
            out[sheet.get("name")] = cells
        return out


def csv_rows(path: Path) -> list[list[str]]:
    return list(csv.reader(io.StringIO(path.read_bytes().decode("windows-1252"), newline="")))


def pages(source: str):
    """The source's page texts (a list), sheets (a dict) or rows (a list of lists); None when a PDF cannot be read."""
    kind, path = FILES[source]
    if kind == "sec_html":
        return html_pages(path)
    if kind == "eia_html":
        return eia_pages(path)
    if kind == "pdf":
        return pdf_pages(path)
    if kind == "xlsx":
        return xlsx_sheets(path)
    return csv_rows(path)


def cover_pages(source: str) -> list[str]:
    return html_pages(COVERS[source])


if __name__ == "__main__":
    out = Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    src = sys.argv[1]
    got = cover_pages(src[6:]) if src.startswith("cover:") else pages(src)
    if isinstance(got, dict):
        for number, (name, cells) in enumerate(got.items(), 1):
            lines = [f"{ref}\t{value}" for ref, value in cells.items()]
            (out / f"{number:03d}-{re.sub(r'[^A-Za-z0-9]+', '_', name)}.txt").write_bytes("\n".join(lines).encode("utf-8"))
        print(src, len(got), "sheets")
    elif got is None:
        print(src, "PDF not readable without pypdf")
    else:
        for number, text in enumerate(got, 1):
            row = text if isinstance(text, str) else "\t".join(text)
            (out / f"{number:03d}.txt").write_bytes(row.encode("utf-8"))
        print(src, len(got), "pages")
