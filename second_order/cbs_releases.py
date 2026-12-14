"""CBS release documents recorded as evidence of one fact: the date a release prints (spec 2.1, 2.3, 2.4, 2.6).

A record is write-once (`releases/120010/YYYY-MM.doc` first, then `.json`). It stores no time of day, no embargo line
and no "published" field, and it never moves a row. Only tests call `record` in this stage; `releases` reads only,
creates nothing, and gives no record at all when one does not verify.
"""
from datetime import date, datetime, timezone
import hashlib
import json
from pathlib import Path
import re
from typing import Callable

from .cbs_cpi import SERIES
from .inbox_raw import write_once

RELEASE_VERSION = "cbs-release-0.1"
URL = re.compile(r"https://www\.cbs\.gov\.il/(he|en)/mediarelease/Madad/[^\s?#]+")
NUMBER = re.compile(r"[0-9]{3}/[0-9]{4}")
PERIOD = re.compile(r"([0-9]{4})-(0[1-9]|1[0-2])")
SHA256 = re.compile(r"[0-9a-f]{64}")
MAX_DOCUMENT = 10 * 1024 * 1024
KEYS = {"release_version", "series", "period", "number", "dated", "url", "document_sha256", "document_bytes",
        "recorded_at", "checks"}
CHECKS = {"number", "printed_date", "index_month"}
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December"]
UNREADABLE = "A CBS release record or its document does not verify, so no release date is read from the records."


class ReleaseRefused(ValueError):
    """A release not recorded; str() is the fixed sentence."""


def record(folder: Path, period: str, number: str, dated: date, url: str, document: bytes, text: str,
           clock: Callable[[], datetime]) -> dict:
    match = PERIOD.fullmatch(period) if isinstance(period, str) else None
    if match is None:
        raise ReleaseRefused("The index month is not in the form YYYY-MM.")
    year, month = int(match.group(1)), int(match.group(2))
    if not isinstance(url, str) or URL.fullmatch(url) is None:
        raise ReleaseRefused("The address is not a CBS price-index release address.")
    if not isinstance(number, str) or NUMBER.fullmatch(number) is None:
        raise ReleaseRefused("The release number is not in the form NNN/YYYY.")
    if len(document) > MAX_DOCUMENT:
        raise ReleaseRefused("The document is larger than 10 MB.")
    first_allowed = date(year + (month == 12), month % 12 + 1, 1)
    if dated < first_allowed:
        raise ReleaseRefused("The release date is before the month after the index month.")
    printed = f"{MONTHS[dated.month - 1]} {dated.day}, {dated.year}"
    checks = {"number": _printed(number, text), "printed_date": _printed(printed, text),
              "index_month": _printed(f"{MONTHS[month - 1]} {year}", text)}
    if not all(checks.values()):
        raise ReleaseRefused("The text does not hold the release number, its printed date and the index month.")
    moment = clock()
    if moment.tzinfo is None:
        raise ValueError("The clock must give a time with its zone")
    base = folder / "releases" / str(SERIES)
    doc_path, json_path = base / f"{period}.doc", base / f"{period}.json"
    if json_path.exists() or (doc_path.exists() and doc_path.read_bytes() != document):
        raise ReleaseRefused("A release is already recorded for this index month.")
    written = {"release_version": RELEASE_VERSION, "series": SERIES, "period": period, "number": number,
               "dated": dated.isoformat(), "url": url, "document_sha256": hashlib.sha256(document).hexdigest(),
               "document_bytes": len(document),
               "recorded_at": moment.astimezone(timezone.utc).isoformat(timespec="seconds"), "checks": checks}
    write_once(doc_path, document)
    if not write_once(json_path, (json.dumps(written, ensure_ascii=False, indent=2) + "\n").encode("utf-8")):
        raise ReleaseRefused("A release is already recorded for this index month.")
    return written


def _printed(phrase: str, text: str) -> bool:
    """The phrase as a whole: not inside a longer number or word (so 14/2031 is not found in 114/2031)."""
    return re.search(rf"(?<![0-9A-Za-z]){re.escape(phrase)}(?![0-9])", text) is not None


def releases(folder: Path) -> tuple[dict[str, dict], str | None]:
    """Every recorded release by index month, or ({}, problem) when any record or its document does not verify."""
    base = folder / "releases" / str(SERIES)
    found = {}
    try:
        if not base.is_dir():  # Python 3.12 raises here for a folder it may not read (not only ENOENT)
            return {}, None
        for path in sorted(base.iterdir()):
            name = path.name
            if name.startswith(".") and name.endswith(".tmp"):
                continue  # left by write_once if a process was killed mid-write
            if name.endswith(".json") and PERIOD.fullmatch(name[:-5]):
                item = json.loads(path.read_bytes())
                if not _verifies(item, name[:-5], base):
                    return {}, UNREADABLE
                found[name[:-5]] = item
            elif not (name.endswith(".doc") and PERIOD.fullmatch(name[:-4])):
                return {}, UNREADABLE  # a lone .doc (an interrupted record) is ignored; `record` completes it
    except (OSError, ValueError, TypeError, RecursionError):
        return {}, UNREADABLE
    return found, None


def _verifies(item, period: str, base: Path) -> bool:
    if not isinstance(item, dict) or set(item) != KEYS or item["release_version"] != RELEASE_VERSION:
        return False
    if type(item["series"]) is not int or item["series"] != SERIES or item["period"] != period:
        return False
    if not (isinstance(item["number"], str) and NUMBER.fullmatch(item["number"])
            and isinstance(item["url"], str) and URL.fullmatch(item["url"])):
        return False
    try:
        if not isinstance(item["dated"], str) or date.fromisoformat(item["dated"]).isoformat() != item["dated"]:
            return False
        if datetime.fromisoformat(item["recorded_at"]).tzinfo is None:
            return False
    except (TypeError, ValueError):
        return False
    checks = item["checks"]
    if not isinstance(checks, dict) or set(checks) != CHECKS or any(v is not True for v in checks.values()):
        return False
    data = (base / f"{period}.doc").read_bytes()
    return (isinstance(item["document_sha256"], str) and SHA256.fullmatch(item["document_sha256"]) is not None
            and hashlib.sha256(data).hexdigest() == item["document_sha256"]
            and type(item["document_bytes"]) is int and item["document_bytes"] == len(data))
