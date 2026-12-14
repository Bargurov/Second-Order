"""Bank of Israel representative rates (SERIES: RER_USD_ILS, RER_EUR_ILS): one write-once record per explicit
retrieval; versions derived on read. Stored and shown for the owner's personal research use only: every view carries
SCOPE and the unresolved PERMISSION text.

A folder holds one series: `series_folder(root, series)` is `root/<SERIES>` (root default data/boi/fx), with its own
numbers and its own lock. `refresh` refuses a series into a folder whose records name another (BoiRefused
"other_series"), and a folder whose records name two series is unreadable, so `view(folder)` always means one series.

`refresh` is the only function here that requests anything: one keyless GET of the series database's documented
address (SDMX v2, dataflow EXR, CSV with labels), sent through the fetch it is given (`real_fetch` sends it; tests
inject a fake). Under one OS lock per folder it writes the answer's bytes (`retrievals/NNNNNN.body`) and then the
retrieval's record (`retrievals/NNNNNN.json`), whatever the outcome; nothing is ever rewritten. `view` reads only. It
verifies every record against its fields, its number and its answer's bytes (an ok record's rows are parsed again from
those bytes) and replays the records in number order, so each day's versions, the retrievals that first and last held
each, and where each held day stands against the newest ok answer (`latest`) are derived, never stored. One record that
does not verify makes the whole view unreadable.

`parse` reads columns by name: lenient on columns, strict on values. The header must hold SERIES_CODE, TIME_PERIOD,
OBS_VALUE and RELEASE_STATUS once each and may hold any other column in any order; a UTF-8 BOM, CRLF line ends and
quoted fields are read as CSV is read. Each row is as long as the header and holds the series' own code, a day no later
than the retrieval's UTC day and given once, a positive decimal (kept as its text) and release status YP. An HTTP 200
answer that is not such CSV (a captcha page, say) is a failed retrieval, and so is one shaped as documented that holds
no rate (NO_RATE).

Changing this module must keep every stored record verifying, since records are append-only and are never rewritten.
An ok record verifies only while `parse`, under the rules as they then stand, gives exactly the rows it stores, and only
while its `retrieval_version` equals RETRIEVAL_VERSION: tightening a rule, changing what `parse` writes for a row, or
bumping RETRIEVAL_VERSION without keeping a reader for boi-fx-retrieval-0.1 makes the whole view unreadable. A failed
record is verified by its detail's fixed form only (NO_ANSWER, ANSWER_FAILED), so a rule relaxed or reworded later
leaves it readable; a clock stepped back during a request is written as finished = started.
Spec: docs/superpowers/specs/2026-12-13-israel-economic-monitor-design.md (private; not in the public repository),
section 4.2. The answer's columns: Q1 to Q3 of the fact sheet
docs/superpowers/research/research_notes/Israel economic monitor sources/bank_of_israel_rates_fx.md (private; not in the public repository).
"""
from contextlib import ExitStack
import csv
from dataclasses import replace
from datetime import date, datetime, timezone
from decimal import Decimal
import hashlib
import io
import json
from pathlib import Path
import re
from typing import Callable

import httpx

from . import attempt_locks
from .cbs_cpi import Answer
from .inbox_raw import write_once

ROOT = Path(__file__).resolve().parent.parent
SOURCE_KEY = "boi-fx"
SERIES = ("RER_USD_ILS", "RER_EUR_ILS")
BOI_DIR = ROOT / "data" / "boi" / "fx"
API_URL = "https://edge.boi.gov.il/FusionEdgeServer/sdmx/v2/data/dataflow/BOI.STATISTICS/EXR/1.0"
RETRIEVAL_VERSION = "boi-fx-retrieval-0.1"
VIEW_VERSION = "boi-fx-view-0.1"
DEFAULT_LAST = 30
MAX_LAST = 750
MAX_BODY = 1_000_000
TIMEOUT = 30
USER_AGENT = "second-order/0.1"
SCOPE = "personal_research_use"
PERMISSION = ("The Bank of Israel's terms require its prior written consent to copy or publish its content. Consent "
              "has not been sought or given. These rates are stored and shown for the owner's personal research use "
              "only, by the owner's decision; this is not the Bank of Israel's authorization.")
REQUIRED_COLUMNS = ("SERIES_CODE", "TIME_PERIOD", "OBS_VALUE", "RELEASE_STATUS")
LOCK = "boi-refresh"
BUSY = "A Bank of Israel refresh is already running on this folder. Nothing was requested."
OTHER_SERIES = "This folder holds another Bank of Israel series. Nothing was requested."
NOT_A_SERIES = f"The Bank of Israel series must be one of {', '.join(SERIES)}"
UNREADABLE = ("A Bank of Israel retrieval record or its answer's bytes do not verify, so no rate is read from the "
              "records.")

NUMBER_TEXT = re.compile(r"-?[0-9]+(\.[0-9]+)?")
DAY = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
SHA256 = re.compile(r"[0-9a-f]{64}")
NOT_CSV = "The answer is not CSV with the documented columns: "
NO_RATE = "The answer holds no rate."
# A failed record's detail is read by its fixed form only, so a later change to a rule's words, or a rule relaxed,
# never turns a stored record into one that does not verify.
NO_ANSWER = re.compile(r"No answer from the Bank of Israel \(.+\)\.")
ANSWER_FAILED = re.compile(r"HTTP [0-9]+ from the Bank of Israel\.|The answer is larger than 1 MB\."
                           r"|The answer is not CSV with the documented columns: .+: .+\.|The answer holds no rate\.")
RECORD_FILE = re.compile(r"([0-9]{6})\.json")
NUMBERED_FILE = re.compile(r"([0-9]{6})\.(json|body)")
RECORD_KEYS = {"retrieval_version", "number", "series", "request_url", "started_at", "finished_at", "outcome",
               "http_status", "content_type", "detail", "body_sha256", "body_bytes", "records"}


def now() -> datetime:
    return datetime.now(timezone.utc)


Fetch = Callable[[str], Answer]


class BoiRefused(ValueError):
    """A refresh refused before any request; `code` names why and str() is the sentence shown."""

    def __init__(self, code: str, sentence: str):
        super().__init__(sentence)
        self.code = code


class AnswerRefused(ValueError):
    """An answer that is not CSV with the documented columns: `place` is where in the answer, `rule` what it breaks."""

    def __init__(self, place: str, rule: str):
        super().__init__(f"{place}: {rule}")
        self.place, self.rule = place, rule


def request_url(series: str, last: int) -> str:
    return f"{API_URL}/{series}?format=csv&labels=both&locale=en&lastNObservations={last}"


_SERIES_URLS = {series: frozenset(request_url(series, last) for last in range(1, MAX_LAST + 1)) for series in SERIES}
_ALLOWED_URLS = frozenset().union(*_SERIES_URLS.values())


def allowed(url: str) -> bool:
    """Whether `url` is the documented address of one series of SERIES with N from 1 to MAX_LAST, character for
    character."""
    return url in _ALLOWED_URLS


def series_folder(root: Path, series: str) -> Path:
    """One series' folder under the BoI root: `root/<SERIES>`."""
    _known(series)
    return root / series


def _known(series) -> str:
    if type(series) is not str or series not in SERIES:
        raise ValueError(NOT_A_SERIES)
    return series


# ---------------------------------------------------------------- the answer

def parse(body: bytes, series: str, retrieved_day: str) -> list[dict]:
    """The rates of one series in a CSV answer, each value kept as its text; raises AnswerRefused for an answer that
    is not CSV with the documented columns or whose rows break a rule. Rows are counted as a spreadsheet counts them,
    the header being row 1. A wholly blank line (no field at all), before the header, between rows or at the end, is
    skipped and still counted; a line holding anything, a space or an empty quoted field included, is a row."""
    _known(series)
    try:
        text = body.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise AnswerRefused("answer", "not UTF-8 text") from None
    reader = csv.reader(io.StringIO(text, newline=""), strict=True)
    number, header, rates, seen = 0, None, [], set()
    try:
        for number, fields in enumerate(reader, start=1):
            if not fields:
                continue
            if header is None:
                header, at = fields, _columns(fields)
            else:
                rates.append(_rate(f"row {number}", fields, len(header), at, series, retrieved_day, seen))
    except csv.Error:
        raise AnswerRefused(f"row {number + 1}", "not readable as CSV") from None
    if header is None:
        raise AnswerRefused("answer", "no header row")
    return rates


def _columns(header: list[str]) -> dict[str, int]:
    for name in REQUIRED_COLUMNS:
        if name not in header:
            raise AnswerRefused("header", f"no {name}")
        if header.count(name) > 1:
            raise AnswerRefused("header", f"{name} more than once")
    return {name: header.index(name) for name in REQUIRED_COLUMNS}


def _rate(place: str, fields: list[str], width: int, at: dict[str, int], series: str, retrieved_day: str,
          seen: set[str]) -> dict:
    if len(fields) != width:
        raise AnswerRefused(place, "not as many fields as the header")
    code, day, value, status = (fields[at[name]] for name in REQUIRED_COLUMNS)
    if code != series:
        raise AnswerRefused(f"{place}, SERIES_CODE", f"not {series}")
    if not (DAY.fullmatch(day) and _is_date(day)):
        raise AnswerRefused(f"{place}, TIME_PERIOD", "not a day")
    if day > retrieved_day:
        raise AnswerRefused(f"{place}, TIME_PERIOD", "a day later than the retrieval")
    if day in seen:
        raise AnswerRefused(f"{place}, TIME_PERIOD", "a day given twice")
    if not (NUMBER_TEXT.fullmatch(value) and Decimal(value) > 0):
        raise AnswerRefused(f"{place}, OBS_VALUE", "not a positive number")
    if status != "YP":
        raise AnswerRefused(f"{place}, RELEASE_STATUS", "not YP")
    seen.add(day)
    return {"day": day, "value": value, "release_status": status}


def _is_date(text: str) -> bool:
    try:
        date.fromisoformat(text)
    except ValueError:
        return False
    return True


def _judge(status: int, body: bytes, retrieved_day: str, series: str) -> tuple[str, str | None, list[dict]]:
    """The outcome, fixed detail and rows of an answer: the same bytes always give the same three. An answer shaped as
    documented that holds no rate is failed (NO_RATE): it confirms nothing, so the days held and the last success stay
    as they were."""
    if status != 200:
        return "failed", f"HTTP {status} from the Bank of Israel.", []
    if len(body) > MAX_BODY:
        return "failed", "The answer is larger than 1 MB.", []
    try:
        rates = parse(body, series, retrieved_day)
    except AnswerRefused as refused:
        return "failed", f"{NOT_CSV}{refused.place}: {refused.rule}.", []
    if not rates:
        return "failed", NO_RATE, []
    return "ok", None, rates


# ---------------------------------------------------------------- the request

def real_fetch(url: str, transport: httpx.BaseTransport | None = None) -> Answer:
    """One GET of the documented address: no key, the project's user agent, a 30-second timeout, no redirect followed,
    and the body read only up to MAX_BODY + 1 bytes. Network errors are raised to the caller (refresh records them)."""
    if not allowed(url):
        raise ValueError(f"Only the documented Bank of Israel address for {', '.join(SERIES)} can be requested")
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


def refresh(folder: Path, fetch: Fetch, clock: Callable[[], datetime] = now, last: int = DEFAULT_LAST, *,
            series: str) -> dict:
    """Request one series once and write one retrieval record, whatever the outcome. A refresh already running on this
    folder refuses this one before any request (BoiRefused "refresh_in_progress"), and so does a folder whose verified
    records name another series (BoiRefused "other_series")."""
    _known(series)
    if type(last) is not int or not 1 <= last <= MAX_LAST:
        raise ValueError(f"The number of days must be a whole number from 1 to {MAX_LAST}")
    with ExitStack() as stack:
        try:
            stack.enter_context(attempt_locks.hold(folder / "locks", LOCK))
        except attempt_locks.Busy:
            raise BoiRefused("refresh_in_progress", BUSY) from None
        if any(item["series"] != series for item in _read(folder) or []):
            raise BoiRefused("other_series", OTHER_SERIES)
        retrievals = folder / "retrievals"
        number, url = _next_number(retrievals), request_url(series, last)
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


def _record(series: str, number: int, url: str, started: str, finished: str, answer: Answer | None,
            failure: str | None) -> dict:
    if answer is None:
        outcome, detail, rates = "failed", f"No answer from the Bank of Israel ({failure}).", []
        status = content_type = digest = size = None
    else:
        outcome, detail, rates = _judge(answer.status, answer.body, started[:10], series)
        status, content_type = answer.status, answer.content_type
        digest, size = hashlib.sha256(answer.body).hexdigest(), len(answer.body)
    return {"retrieval_version": RETRIEVAL_VERSION, "number": number, "series": series, "request_url": url,
            "started_at": started, "finished_at": finished, "outcome": outcome, "http_status": status,
            "content_type": content_type, "detail": detail, "body_sha256": digest, "body_bytes": size,
            "records": rates}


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
    """The series as the verified records give it, with its scope and permission. Reads only: takes no lock, writes
    nothing and creates nothing."""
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
            "last_success": last_success, "observations": observations, "scope": SCOPE, "permission": PERMISSION}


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
    SERIES, its address that series' documented one); its answer's bytes by SHA-256 and size; an ok record's rows as
    those bytes give them again under its series and its UTC day; a failed record's detail by its fixed form (a failed
    answer is not judged again, so a rule changed later leaves it as it was written)."""
    if not isinstance(item, dict) or set(item) != RECORD_KEYS:
        return False
    if (item["retrieval_version"] != RETRIEVAL_VERSION or type(item["series"]) is not str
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
                and parse(data, item["series"], item["started_at"][:10]) == item["records"])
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
    """Versions of each day, each ok retrieval's counts against the state before it, and each held day against the
    newest ok answer (`latest`)."""
    days: dict[str, list[dict]] = {}
    counts: dict[int, dict] = {}
    for item in held:
        if item["outcome"] != "ok":
            continue
        tally = {"new": 0, "unchanged": 0, "changed": 0}
        for row in item["records"]:
            versions = days.setdefault(row["day"], [])
            if versions and _content(versions[-1]) == _content(row):
                versions[-1]["last_held_at"] = item["finished_at"]
                tally["unchanged"] += 1
                continue
            tally["changed" if versions else "new"] += 1
            versions.append({"version": len(versions) + 1, "value": row["value"],
                             "release_status": row["release_status"], "retrieved_at": item["finished_at"],
                             "retrieval": item["number"], "request_url": item["request_url"],
                             "body_sha256": item["body_sha256"], "last_held_at": item["finished_at"]})
        counts[item["number"]] = tally
    newest = [item for item in held if item["outcome"] == "ok"][-1:]
    answered = {row["day"] for item in newest for row in item["records"]}
    first = min(answered, default=None)
    observations = [{"period": day, "versions": versions, "latest": _latest(day, answered, first)}
                    for day, versions in sorted(days.items())]
    return observations, counts


def _latest(day: str, answered: set[str], first: str | None) -> str:
    """A held day against the newest ok answer: held in it; before its first day, outside it (it asked for fewer
    days); otherwise missing from it. An answer asks for the newest N days, so a held day after its last day is one the
    source no longer gives: missing, like a day absent inside its span. A held day is never deleted."""
    if day in answered:
        return "held"
    if first is None or day < first:
        return "outside_latest_answer"
    return "missing_from_latest_answer"


def _content(row: dict) -> tuple[Decimal, str]:
    """A version's content: the rate compared as a Decimal (3.915 and 3.9150 are one rate) and its release status."""
    return Decimal(row["value"]), row["release_status"]
