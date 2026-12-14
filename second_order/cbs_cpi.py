"""CBS consumer price index series (SERIES_TABLE: 120010, 140690, 110045): one write-once record per explicit
retrieval; versions derived on read.

A folder holds one series. 120010's folder is the CBS root (`data/cbs`, where its records have always been) and each
other series has `<root>/series/<code>` (`series_folder`), with its own numbers and its own lock. `refresh` refuses a
series into a folder whose records name another (CbsRefused "other_series"), and a folder whose records name two
series is unreadable, so `view(folder)` always means one series.

`refresh` is the only function here that requests anything: one GET of CBS's documented public price-index API, sent
through the fetch it is given (`real_fetch` sends it; tests inject a fake). Under one OS lock per folder it writes the
answer's bytes (`retrievals/NNNNNN.body`) and then the retrieval's record (`retrievals/NNNNNN.json`), whatever the
outcome; nothing is ever rewritten. `view` reads only. It verifies every record against its fields, its number and its
answer's bytes (an ok record's months are parsed again from those bytes) and replays the records in number order, so an
index month's versions, and the retrievals that first and last held each, are derived, never stored. One record that
does not verify makes the whole view unreadable.
Spec: docs/superpowers/specs/2026-12-03-events-freshness-cbs-cpi-design.md (private; not in the public repository),
Part 2 (2.1 the API's shape, 2.4 storage, 2.5 the four cases, 2.7 the record); the three series and their folders:
docs/superpowers/specs/2026-12-13-israel-economic-monitor-design.md (private; not in the public repository), 4.1.

Changing this module must keep every stored record verifying, since records are append-only and are never rewritten.
An ok record verifies only while `parse`, under the rules as they then stand, gives exactly the months it stores, and
only while its `retrieval_version` equals RETRIEVAL_VERSION. Tightening a rule of the answer's shape, changing what
`parse` writes for a month (a key, or a number's text), or bumping RETRIEVAL_VERSION without keeping a reader for
cbs-retrieval-0.1 makes every stored ok record fail verification, and so the whole view unreadable. A failed record
is verified by its detail's fixed form only (NO_ANSWER, ANSWER_FAILED), so a rule relaxed or reworded later leaves it
readable; a clock stepped back during a request is written as finished = started. An HTTP 200 answer shaped as
documented but holding no index month is a failed retrieval (NO_MONTH), never a success. A record names its series
(`series`, a key of SERIES_TABLE) and its `request_url` (that series' documented address), and its months are parsed
again under that series' code and name; a 120010 record written before the table existed verifies as it did.
"""
from contextlib import ExitStack
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import re
from typing import Callable

import httpx

from . import attempt_locks
from .inbox_raw import write_once


@dataclass(frozen=True)
class CbsSeries:
    """One CBS price-index series: its code, and its English and Hebrew names as CBS writes them."""
    code: int
    name: str
    name_he: str


# Each English name is the API's own, character for character (140690's "chagingand" is CBS's spelling): `parse`
# refuses an answer under any other name, so a name CBS changes later fails that series' retrievals with the named
# rule, and its last success stays.
SERIES_TABLE = {
    120010: CbsSeries(120010, "Consumer Price Index - General", "מדד המחירים לצרכן - כללי"),
    140690: CbsSeries(140690, "Fuel, chagingand and oils for vehicles", "דלק, הטענה ושמנים לכלי רכב"),
    110045: CbsSeries(110045, "The index, excluding energy", "המדד ללא אנרגיה"),
}

ROOT = Path(__file__).resolve().parent.parent
SOURCE_KEY = "cbs-cpi"
SERIES = 120010  # the general index: the Events home's series, kept in the CBS root
SERIES_NAME = SERIES_TABLE[SERIES].name
SERIES_NAME_HE = SERIES_TABLE[SERIES].name_he
CBS_DIR = ROOT / "data" / "cbs"
API_URL = "https://api.cbs.gov.il/index/data/price"
LICENCE_URL = "https://www.cbs.gov.il/he/Pages/%D7%A8%D7%99%D7%A9%D7%99%D7%95%D7%9F-%D7%A9%D7%99%D7%9E%D7%95%D7%A9.aspx"
RETRIEVAL_VERSION = "cbs-retrieval-0.1"
VIEW_VERSION = "cbs-view-0.1"
DEFAULT_LAST = 3
MAX_LAST = 24
MAX_BODY = 1_000_000
TIMEOUT = 30
USER_AGENT = "second-order/0.1"
LOCK = "cbs-refresh"
BUSY = "A CBS refresh is already running on this folder. Nothing was requested."
OTHER_SERIES = "This folder holds another CBS series. Nothing was requested."
NOT_A_SERIES = f"The CBS series must be one of {', '.join(map(str, SERIES_TABLE))}"
UNREADABLE = "A CBS retrieval record or its answer's bytes do not verify, so no value is read from the records."

NUMBER_TEXT = re.compile(r"-?[0-9]+(\.[0-9]+)?")
YEAR = re.compile(r"[0-9]{4}")
MONTH = re.compile(r"[0-9]{1,2}")
SHA256 = re.compile(r"[0-9a-f]{64}")
# A failed record's detail is read by its fixed form only, so a later change to a rule's words, or a rule relaxed,
# never turns a stored record into one that does not verify.
NO_ANSWER = re.compile(r"No answer from CBS \(.+\)\.")
NO_MONTH = "The answer holds no index month."
ANSWER_FAILED = re.compile(r"HTTP [0-9]+ from CBS\.|The answer is larger than 1 MB\.|The answer is not readable JSON\."
                           r"|The answer is not shaped as documented: .+: .+\.|The answer holds no index month\.")
RECORD_FILE = re.compile(r"([0-9]{6})\.json")
NUMBERED_FILE = re.compile(r"([0-9]{6})\.(json|body)")
ANSWER_KEYS = {"month", "quarter", "paging"}
DATE_KEYS = {"year", "month", "monthDesc", "percent", "percentYear", "currBase", "prevBase"}
BASE_KEYS = {"baseDesc", "value"}
RECORD_KEYS = {"retrieval_version", "number", "series", "request_url", "started_at", "finished_at", "outcome",
               "http_status", "content_type", "detail", "body_sha256", "body_bytes", "records"}
FIGURES = ("percent", "percent_year", "value")  # a version's content: these three numbers, compared as Decimals


def now() -> datetime:
    return datetime.now(timezone.utc)


@dataclass(frozen=True)
class Answer:
    """What one GET received: the HTTP status, the declared content type and the body's bytes (at most MAX_BODY + 1)."""
    status: int
    content_type: str | None
    body: bytes


Fetch = Callable[[str], Answer]


class CbsRefused(ValueError):
    """A refresh refused before any request; `code` names why and str() is the sentence shown."""

    def __init__(self, code: str, sentence: str):
        super().__init__(sentence)
        self.code = code


class AnswerRefused(ValueError):
    """An answer not shaped as documented: `place` is where in the answer, `rule` what it breaks."""

    def __init__(self, place: str, rule: str):
        super().__init__(f"{place}: {rule}")
        self.place, self.rule = place, rule


class _Number(str):
    """A JSON number's text, as the answer wrote it (so 117.40 stays "117.40" and a JSON string is told apart)."""


def request_url(last: int, series: int = SERIES) -> str:
    return f"{API_URL}?id={series}&format=json&download=false&lang=en&coef=false&last={last}"


_SERIES_URLS = {code: frozenset(request_url(last, code) for last in range(1, MAX_LAST + 1)) for code in SERIES_TABLE}
ALLOWED_URLS = frozenset().union(*_SERIES_URLS.values())


def is_series_request(url, code: int) -> bool:
    """Whether `url` is the documented address of series `code` (N from 1 to MAX_LAST), character for character. A
    reader of one series' folder uses it to refuse records that another series' refresh wrote there."""
    return type(code) is int and code in _SERIES_URLS and isinstance(url, str) and url in _SERIES_URLS[code]


def series_folder(root: Path, code: int) -> Path:
    """One series' folder under the CBS root: the root itself for 120010, `root/series/<code>` for the others."""
    _known(code)
    return root if code == SERIES else root / "series" / str(code)


def _known(series) -> CbsSeries:
    if type(series) is not int or series not in SERIES_TABLE:
        raise ValueError(NOT_A_SERIES)
    return SERIES_TABLE[series]


# ---------------------------------------------------------------- the answer

def parse(body: bytes, retrieved_month: str, series: int = SERIES) -> list[dict]:
    """The index months of an answer of one series of the table, each number kept as its text; raises AnswerRefused
    for an answer not shaped as documented (spec 2.1) or not under that series' code and name, and json's own
    ValueError for bytes that are not JSON."""
    named = _known(series)
    answer = json.loads(body, parse_float=_Number, parse_int=_Number)
    if not isinstance(answer, dict) or set(answer) != ANSWER_KEYS:
        raise AnswerRefused("answer", "keys other than month, quarter and paging")
    if answer["quarter"] is not None:
        raise AnswerRefused("quarter", "not null")
    paging = answer["paging"]
    if not isinstance(paging, dict) or "total_items" not in paging or "next_url" not in paging:
        raise AnswerRefused("paging", "no total_items or next_url")
    if paging["next_url"] is not None:
        raise AnswerRefused("paging.next_url", "not null")
    entries = answer["month"]
    if not isinstance(entries, list) or len(entries) != 1 or not isinstance(entries[0], dict):
        raise AnswerRefused("month", "not one series")
    if entries[0].get("code") != str(named.code):
        raise AnswerRefused("month[0].code", f"not {named.code}")
    if entries[0].get("name") != named.name:
        raise AnswerRefused("month[0].name", f"not {named.name}")
    rows = entries[0].get("date")
    if not isinstance(rows, list):
        raise AnswerRefused("month[0].date", "not a list")
    records = [_row(f"month[0].date[{index}]", row) for index, row in enumerate(rows)]
    if not _is_number(paging["total_items"]) or paging["total_items"] != str(len(records)):
        raise AnswerRefused("paging.total_items", "not the number of months")
    seen = set()
    for index, item in enumerate(records):
        if item["period"] in seen:
            raise AnswerRefused(f"month[0].date[{index}]", "a month given twice")
        if item["period"] > retrieved_month:
            raise AnswerRefused(f"month[0].date[{index}]", "a month later than the retrieval")
        seen.add(item["period"])
    return records


def _row(place: str, row) -> dict:
    if not isinstance(row, dict) or set(row) != DATE_KEYS:
        raise AnswerRefused(place, "keys other than the documented ones")
    year, month, base = row["year"], row["month"], row["currBase"]
    if not (isinstance(year, str) and YEAR.fullmatch(year)):
        raise AnswerRefused(f"{place}.year", "not a year")
    if not (isinstance(month, str) and MONTH.fullmatch(month) and 1 <= int(month) <= 12):
        raise AnswerRefused(f"{place}.month", "not a month number")
    if not _is_text(row["monthDesc"]):
        raise AnswerRefused(f"{place}.monthDesc", "not text")
    for key in ("percent", "percentYear"):
        if not _is_number(row[key]):
            raise AnswerRefused(f"{place}.{key}", "not a number")
    if not isinstance(base, dict) or set(base) != BASE_KEYS:
        raise AnswerRefused(f"{place}.currBase", "keys other than baseDesc and value")
    if not (_is_text(base["baseDesc"]) and base["baseDesc"].strip()):
        raise AnswerRefused(f"{place}.currBase.baseDesc", "not text")
    if not (_is_number(base["value"]) and Decimal(base["value"]) > 0):
        raise AnswerRefused(f"{place}.currBase.value", "not a positive number")
    if row["prevBase"] is not None:
        raise AnswerRefused(f"{place}.prevBase", "not null")
    return {"period": f"{year}-{int(month):02d}", "base_desc": str(base["baseDesc"]), "value": str(base["value"]),
            "percent": str(row["percent"]), "percent_year": str(row["percentYear"])}


def _is_number(value) -> bool:
    return type(value) is _Number and NUMBER_TEXT.fullmatch(value) is not None


def _is_text(value) -> bool:
    return isinstance(value, str) and type(value) is not _Number


def _judge(status: int, body: bytes, retrieved_month: str, series: int) -> tuple[str, str | None, list[dict]]:
    """The outcome, fixed detail and months of an answer: the same bytes always give the same three. An answer shaped
    as documented that holds no index month is failed (NO_MONTH): it confirms nothing, so the months held and the last
    success stay as they were (`parse` itself still accepts it, so a rule here never changes an ok record's months)."""
    if status != 200:
        return "failed", f"HTTP {status} from CBS.", []
    if len(body) > MAX_BODY:
        return "failed", "The answer is larger than 1 MB.", []
    try:
        records = parse(body, retrieved_month, series)
    except AnswerRefused as refused:
        return "failed", f"The answer is not shaped as documented: {refused.place}: {refused.rule}.", []
    except (ValueError, RecursionError):
        return "failed", "The answer is not readable JSON.", []
    if not records:
        return "failed", NO_MONTH, []
    return "ok", None, records


# ---------------------------------------------------------------- the request

def real_fetch(url: str, transport: httpx.BaseTransport | None = None) -> Answer:
    """One GET of the documented address: no key, a 30-second timeout, no redirect followed, and the body read only
    up to MAX_BODY + 1 bytes. Network errors are raised to the caller (refresh records them)."""
    if url not in ALLOWED_URLS:
        raise ValueError(f"Only a documented CBS address for series {', '.join(map(str, SERIES_TABLE))} can be "
                         "requested")
    with httpx.Client(timeout=TIMEOUT, follow_redirects=False, transport=transport, trust_env=False) as client:
        with client.stream("GET", url, headers={"User-Agent": USER_AGENT}) as response:
            chunks, size = [], 0
            for chunk in response.iter_bytes():
                chunks.append(chunk)
                size += len(chunk)
                if size > MAX_BODY:
                    break
            return Answer(response.status_code, response.headers.get("content-type"),
                          b"".join(chunks)[:MAX_BODY + 1])


def refresh(folder: Path, fetch: Fetch, clock: Callable[[], datetime] = now, last: int = DEFAULT_LAST,
            series: int = SERIES) -> dict:
    """Request one series of the table once and write one retrieval record, whatever the outcome. A refresh already
    running on this folder refuses this one before any request (CbsRefused "refresh_in_progress"), and so does a
    folder whose verified records name another series (CbsRefused "other_series")."""
    if not 1 <= last <= MAX_LAST:
        raise ValueError(f"The number of months must be from 1 to {MAX_LAST}")
    _known(series)
    with ExitStack() as stack:
        try:
            stack.enter_context(attempt_locks.hold(folder / "locks", LOCK))
        except attempt_locks.Busy:
            raise CbsRefused("refresh_in_progress", BUSY) from None
        if any(item["series"] != series for item in _read(folder) or []):
            raise CbsRefused("other_series", OTHER_SERIES)
        retrievals = folder / "retrievals"
        number, url = _next_number(retrievals), request_url(last, series)
        start = clock()
        started = _stamp(start)
        try:
            answer, failure = fetch(url), None
        except Exception as error:  # every outcome is recorded; the class name is the detail
            answer, failure = None, type(error).__name__
        finished = _stamp(max(start, clock()))  # a clock stepped back during the request: finished is started
        if answer is not None and len(answer.body) > MAX_BODY + 1:
            answer = replace(answer, body=answer.body[:MAX_BODY + 1])
        written = _record(series, number, url, started, finished, answer, failure)
        name = f"{number:06d}"
        if answer is not None and not write_once(retrievals / f"{name}.body", answer.body):
            raise OSError(f"retrievals/{name}.body already exists")
        if not write_once(retrievals / f"{name}.json", _dumps(written)):
            raise OSError(f"retrievals/{name}.json already exists")
        held = _read(folder)
        counts = _replay(held)[1].get(number) if held is not None else None
    return {"retrieval": number, "outcome": written["outcome"], "detail": written["detail"], "counts": counts}


def _record(series: int, number: int, url: str, started: str, finished: str, answer: Answer | None,
            failure: str | None) -> dict:
    if answer is None:
        outcome, detail, records = "failed", f"No answer from CBS ({failure}).", []
        status = content_type = digest = size = None
    else:
        outcome, detail, records = _judge(answer.status, answer.body, started[:7], series)
        status, content_type = answer.status, answer.content_type
        digest, size = hashlib.sha256(answer.body).hexdigest(), len(answer.body)
    return {"retrieval_version": RETRIEVAL_VERSION, "number": number, "series": series, "request_url": url,
            "started_at": started, "finished_at": finished, "outcome": outcome, "http_status": status,
            "content_type": content_type, "detail": detail, "body_sha256": digest, "body_bytes": size,
            "records": records}


def _next_number(retrievals: Path) -> int:
    """One more than any number a record or a body already holds (a body left by an interrupted refresh included)."""
    if not retrievals.is_dir():
        return 1
    held = [int(match.group(1)) for path in retrievals.iterdir() if (match := NUMBERED_FILE.fullmatch(path.name))]
    return max(held, default=0) + 1


def _stamp(moment: datetime) -> str:
    if moment.tzinfo is None:
        raise ValueError("The clock must give a time with its zone")
    return moment.astimezone(timezone.utc).isoformat(timespec="seconds")


def _dumps(record: dict) -> bytes:
    return (json.dumps(record, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


# ---------------------------------------------------------------- the view

def view(folder: Path) -> dict:
    """The series as the verified records give it. Reads only: takes no lock, writes nothing and creates nothing."""
    held = _read(folder)
    if held is None:
        return _view("unreadable", UNREADABLE, None, None, [])
    if not held:
        return _view("never_refreshed", None, None, None, [])
    observations, counts = _replay(held)
    attempts = [_attempt(item, counts.get(item["number"])) for item in held]
    successes = [attempt for attempt in attempts if attempt["outcome"] == "ok"]
    return _view(attempts[-1]["outcome"], None, attempts[-1], successes[-1] if successes else None, observations)


def _view(state: str, problem: str | None, last_attempt: dict | None, last_success: dict | None,
          observations: list[dict]) -> dict:
    return {"view_version": VIEW_VERSION, "state": state, "problem": problem, "last_attempt": last_attempt,
            "last_success": last_success, "observations": observations}


def _attempt(item: dict, counts: dict | None) -> dict:
    return {"retrieval": item["number"], "started_at": item["started_at"], "finished_at": item["finished_at"],
            "outcome": item["outcome"], "detail": item["detail"], "counts": counts}


def _read(folder: Path) -> list[dict] | None:
    """Every retrieval record in number order, each verified; None when one does not verify (or cannot be read), and
    None when the records name more than one series (a folder holds one)."""
    retrievals = folder / "retrievals"
    try:
        if not retrievals.is_dir():  # Python 3.12 raises here for a folder it may not read (not only ENOENT)
            return []
        numbers = sorted(int(match.group(1)) for path in retrievals.iterdir()
                         if (match := RECORD_FILE.fullmatch(path.name)))
        held = []
        for number in numbers:
            item = json.loads((retrievals / f"{number:06d}.json").read_bytes())
            if not _verifies(item, number, retrievals):
                return None
            held.append(item)
        return held if len({item["series"] for item in held}) <= 1 else None
    except (OSError, ValueError, TypeError, RecursionError):
        return None


def _verifies(item, number: int, retrievals: Path) -> bool:
    """Whether a record is one `refresh` wrote under this number: its keys, fixed fields and times (its series one of
    the table, its address that series' documented one); its answer's bytes by SHA-256 and size; an ok record's months
    as those bytes give them again under its series; a failed record's detail by its fixed form (a failed answer is
    not judged again, so a rule changed later leaves it as it was written)."""
    if not isinstance(item, dict) or set(item) != RECORD_KEYS:
        return False
    if (item["retrieval_version"] != RETRIEVAL_VERSION or type(item["series"]) is not int
            or item["series"] not in _SERIES_URLS or item["request_url"] not in _SERIES_URLS[item["series"]]
            or type(item["number"]) is not int or item["number"] != number):
        return False
    started, finished = _moment(item["started_at"]), _moment(item["finished_at"])
    if started is None or finished is None or finished < started:
        return False
    body = retrievals / f"{number:06d}.body"
    if item["body_sha256"] is None:
        return (not body.exists() and item["outcome"] == "failed" and isinstance(item["detail"], str)
                and NO_ANSWER.fullmatch(item["detail"]) is not None and item["records"] == []
                and [item[key] for key in ("http_status", "content_type", "body_bytes")] == [None, None, None])
    data = body.read_bytes()
    if (not isinstance(item["body_sha256"], str) or not SHA256.fullmatch(item["body_sha256"])
            or hashlib.sha256(data).hexdigest() != item["body_sha256"] or type(item["body_bytes"]) is not int
            or item["body_bytes"] != len(data) or type(item["http_status"]) is not int
            or not (item["content_type"] is None or isinstance(item["content_type"], str))):
        return False
    if item["outcome"] == "ok":
        return (item["detail"] is None and item["http_status"] == 200
                and parse(data, item["started_at"][:7], item["series"]) == item["records"])
    return (item["outcome"] == "failed" and item["records"] == [] and isinstance(item["detail"], str)
            and ANSWER_FAILED.fullmatch(item["detail"]) is not None)


def _moment(text) -> datetime | None:
    """A record's time, only in the form `refresh` writes it (UTC, whole seconds, +00:00)."""
    try:
        moment = datetime.fromisoformat(text)
    except (TypeError, ValueError):
        return None
    if moment.tzinfo is None or _stamp(moment) != text:
        return None
    return moment


def _replay(held: list[dict]) -> tuple[list[dict], dict[int, dict]]:
    """Versions of each identity (index month, base) and each ok retrieval's counts, against the state before it."""
    identities: dict[tuple[str, str], list[dict]] = {}
    counts: dict[int, dict] = {}
    for item in held:
        if item["outcome"] != "ok":
            continue
        tally = {"new": 0, "unchanged": 0, "changed": 0}
        for row in item["records"]:
            versions = identities.setdefault((row["period"], row["base_desc"]), [])
            if versions and _content(versions[-1]) == _content(row):
                versions[-1]["last_held_at"] = item["finished_at"]
                tally["unchanged"] += 1
                continue
            tally["changed" if versions else "new"] += 1
            versions.append({"version": len(versions) + 1, "value": row["value"], "percent": row["percent"],
                             "percent_year": row["percent_year"], "content_sha256": _content_sha256(row),
                             "retrieved_at": item["finished_at"], "retrieval": item["number"],
                             "request_url": item["request_url"], "body_sha256": item["body_sha256"],
                             "last_held_at": item["finished_at"]})
        counts[item["number"]] = tally
    observations = [{"period": period, "base_desc": base, "versions": versions}
                    for (period, base), versions in identities.items()]
    observations.sort(key=lambda observation: observation["period"])  # one month's bases keep first-seen order
    return observations, counts


def _content(row: dict) -> tuple[Decimal, ...]:
    return tuple(Decimal(row[key]) for key in FIGURES)


def _content_sha256(row: dict) -> str:
    """SHA-256 of the canonical JSON of the three numbers: 0 and 0.0, or 117.4 and 117.40, give one content."""
    figures = ",".join(f'"{key}":{_canonical(row[key])}' for key in FIGURES)
    return hashlib.sha256(("{" + figures + "}").encode("ascii")).hexdigest()


def _canonical(text: str) -> str:
    number = Decimal(text)
    return "0" if number == 0 else format(number.normalize(), "f")
