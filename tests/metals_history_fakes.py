"""SYNTHETIC records for the metals-history tests (made-up file names and values; no survey value anywhere).

Each fake_* function returns a fresh, valid record (a new dict every call), so a test can break one field and ask the
matching check_* function to refuse it. record_bytes writes a record the way the committed ones are written (UTF-8, LF,
one trailing newline), with switches to produce the faulty forms the strict loader refuses.
"""
import json

SHA1_A = "A" * 32
SHA1_B = "B2" * 16
MD5_A = "0123456789abcdef0123456789abcdef"


def fake_sources() -> dict:
    return {
        "version": "metals-history-sources-0.1",
        "publishers": [{
            "id": "usgs",
            "name": "U.S. Geological Survey",
            "terms": {"statement": "Synthetic terms statement.", "url": "https://example.invalid/terms",
                      "read_on": "2026-01-02"},
            "credit": "U.S. Geological Survey",
            "excluded": [
                {"document": "synthetic-doc", "table": "T11", "rows": None, "columns": None, "owner": "third-party",
                 "source_as_printed": "Source: Synthetic Prices.", "why": "synthetic reason"},
                {"document": "synthetic-doc", "table": "T10", "rows": None, "columns": ["Total refined"],
                 "owner": "mixed", "source_as_printed": None, "why": "synthetic reason"},
            ],
        }],
    }


def fake_checklist() -> dict:
    s3 = "https://d9-wret.s3.us-west-2.amazonaws.com/assets/palladium/production/s3fs-public/media/files/"
    ia = "https://web.archive.org/web/20000102030405id_/http://old.example.invalid/dir/"
    return {
        "version": "metals-history-checklist-0.1",
        "approval_id": "synthetic-pilot-01",
        "purpose": "synthetic purpose",
        "inbox": "data/metals-history/inbox/synthetic-pilot-01/",
        "items": [
            {"n": "P1", "priority": 1, "kind": "issue", "issue_id": "2000-01", "file_name": "synthetic-a.pdf",
             "format": "pdf", "original_url": "http://old.example.invalid/dir/synthetic-a.pdf",
             "routes": [{"route": "primary", "url": ia + "synthetic-a.pdf", "host": "web-archive",
                         "check": {"kind": "sha1_ia", "value": SHA1_A, "bytes": None,
                                   "observed": {"capture": "20000102030405", "status": 200, "mimetype": None,
                                                "read_on": "2026-01-02"}}}],
             "question": "synthetic question"},
            {"n": "P2", "priority": 2, "kind": "issue", "issue_id": "2025-01", "file_name": "synthetic-b.xlsx",
             "format": "xlsx", "original_url": s3 + "synthetic-b.xlsx",
             "routes": [{"route": "primary", "url": s3 + "synthetic-b.xlsx", "host": "usgs-s3",
                         "check": {"kind": "md5_s3", "value": MD5_A, "bytes": 1234,
                                   "observed": {"etag": MD5_A, "encryption": "AES256", "last_modified": "2025-09-12",
                                                "read_on": "2026-01-02"}}}],
             "question": "synthetic question"},
            {"n": "P3", "priority": 3, "kind": "issue", "issue_id": "2009-01/2009-06",
             "file_name": "synthetic-c.xls", "format": "xls",
             "original_url": "http://old.example.invalid/dir/synthetic-c.xls",
             "routes": [{"route": "primary", "url": "https://apps.usgs.gov/synthetic-c.xls",
                         "host": "usgs-apps-archive",
                         "check": {"kind": "sha1_ia_cross", "value": SHA1_B, "bytes": None,
                                   "observed": {"capture": "20100603104224", "status": 200, "mimetype": None,
                                                "read_on": "2026-01-02"}}},
                        {"route": "fallback", "url": ia + "synthetic-c.xls", "host": "web-archive",
                         "check": {"kind": "sha1_ia", "value": SHA1_B, "bytes": None,
                                   "observed": {"capture": "20100603104224", "status": 200, "mimetype": None,
                                                "read_on": "2026-01-02"}}}],
             "question": "synthetic question"},
            {"n": "L1", "priority": 4, "kind": "listing", "issue_id": None, "file_name": "synthetic-page.html",
             "format": "html", "original_url": "https://example.invalid/page/",
             "routes": [{"route": "primary", "url": "https://www.usgs.gov/page/", "host": "usgs-page",
                         "check": None}],
             "question": "synthetic question"},
        ],
    }


def fake_inventory() -> dict:
    s3 = "https://d9-wret.s3.us-west-2.amazonaws.com/assets/palladium/production/s3fs-public/media/files/"
    none_window = {"stocks": None, "consumption": None}
    return {
        "version": "metals-history-inventory-0.1",
        "series": "synthetic-series",
        "read_on": "2026-01-02",
        "not_established": ["2000-06"],
        "not_posted": ["2025-10"],
        "issues": [
            {"issue_id": "2001-01", "months": ["2001-01"],
             "files": [{"file_name": "synthetic-one.pdf", "format": "pdf",
                        "original_url": "http://old.example.invalid/dir/synthetic-one.pdf",
                        "hosts": [{"host": "web-archive", "evidence": "V-cap", "capture": None}]}],
             "printed": None, "windows_read": dict(none_window), "combined_prints": None},
            {"issue_id": "2001-02/2001-03", "months": ["2001-02", "2001-03"],
             "files": [{"file_name": "synthetic-two.xlsx", "format": "xlsx", "original_url": s3 + "synthetic-two.xlsx",
                        "hosts": [{"host": "usgs-s3", "evidence": "V-head", "capture": None}]}],
             "printed": None,
             "windows_read": {"stocks": {"from": "2000-02", "to": "2001-03"},
                              "consumption": {"from": "2000-04", "to": "2001-03"}},
             "combined_prints": "months"},
        ],
    }


def fake_layout() -> dict:
    return {
        "version": "metals-history-layout-0.1",
        "series": "synthetic-series",
        "era": "synthetic era",
        "issues": {"first": "2001-01", "last": "2001-12"},
        "format": "xlsx",
        "read_from": ["synthetic-document-id"],
        "read_on": "2026-01-02",
        "tables": [
            {"key": "stocks_by_holder", "number_as_printed": "T10", "title_as_printed": "SYNTHETIC STOCKS",
             "locator": {"sheet": "T10"}, "unit_as_printed": "Metric tons", "period_rows": "13 month-ends",
             "source_as_printed": None, "owner": "publisher",
             "columns": [
                 {"label_as_printed": "Refineries", "series": "usgs-mis:cu:us:stocks:refineries",
                  "basis": "surveyed", "owner": "publisher", "extract": True},
                 {"label_as_printed": "Other", "series": None, "basis": "modelled", "owner": "publisher",
                  "extract": False},
                 {"label_as_printed": "COMEX", "series": None, "basis": "surveyed", "owner": "third-party",
                  "extract": False},
             ]},
            {"key": "refined_prices", "number_as_printed": "T11", "title_as_printed": "SYNTHETIC PRICES",
             "locator": {"pages": [3, 4]}, "unit_as_printed": "Cents per pound", "period_rows": "12 months",
             "source_as_printed": "Source: Synthetic Prices.", "owner": "third-party",
             "columns": [
                 {"label_as_printed": "Price", "series": None, "basis": "surveyed", "owner": "third-party",
                  "extract": False},
             ]},
        ],
    }


def record_bytes(obj, *, bom: bool = False, crlf: bool = False, trailing_newline: bool = True) -> bytes:
    """The record as the committed ones are written: UTF-8, LF, one trailing newline (or a faulty variant)."""
    text = json.dumps(obj, indent=1, ensure_ascii=False)
    if crlf:
        text = text.replace("\n", "\r\n")
    if trailing_newline:
        text += "\r\n" if crlf else "\n"
    data = text.encode("utf-8")
    return (b"\xef\xbb\xbf" + data) if bom else data


def coverage_issue(issue_id: str, *, fmt: str = "pdf", combined_prints=None, windows_read=None) -> dict:
    """A SYNTHETIC issue in the inventory's shape for the coverage tests (months run from the first to the last of the id)."""
    first, _, last = issue_id.partition("/")
    last = last or first
    year, month = int(first[:4]), int(first[5:])
    months = []
    while True:
        text = "%04d-%02d" % (year, month)
        months.append(text)
        if text == last:
            break
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    return {"issue_id": issue_id, "months": months,
            "files": [{"file_name": "synthetic-" + issue_id.replace("/", "-") + "." + fmt, "format": fmt,
                       "original_url": "https://example.invalid/x." + fmt, "hosts": []}],
            "printed": None,
            "windows_read": windows_read or {"stocks": None, "consumption": None},
            "combined_prints": combined_prints}


def coverage_inventory(issues, *, not_established=(), not_posted=()) -> dict:
    return {"version": "metals-history-inventory-0.1", "series": "synthetic-series", "read_on": "2026-01-02",
            "not_established": list(not_established), "not_posted": list(not_posted), "issues": list(issues)}
