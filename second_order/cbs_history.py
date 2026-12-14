"""CBS long history: the parse half and the refresh half.

Parse half: window and chain answers of CBS's price-index API judged under the rules file; pure (bytes and rules in,
rows out). A number is kept as the answer's text. Changing what `parse_window` or `parse_chain` writes, or tightening a
rule, makes stored ok records stop verifying (they are re-parsed from their bytes), so the rules file may only grow.

Refresh half: `refresh` is the only function here that requests anything, one GET through the fetch it is given
(`real_fetch` sends it; tests inject a fake). Under one OS lock per series folder (`<root>/<code>`) it writes the
answer's bytes (`retrievals/NNNNNN.body`) and then the retrieval's record (`retrievals/NNNNNN.json`), whatever the
outcome; nothing is ever rewritten. `read_records` verifies every stored record: an ok record by parsing its stored
bytes again, a failed record by its transport facts and fixed detail (so it stays readable after the rules file grows)."""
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
from .cbs_history_rules import (accepted_names, count_excess, decades, known_label, load_rules, null_allowed,
                                older_labels, series_rules)
from .inbox_raw import write_once

API_URL = "https://api.cbs.gov.il/index/data/price"
RETRIEVAL_VERSION = "cbs-history-retrieval-0.1"
MAX_BODY = 1_000_000
CODES = (120010, 140690, 110045)
TIMEOUT = 30
USER_AGENT = "second-order/0.1"
LOCK = "cbs-history-refresh"

NUMBER_TEXT = re.compile(r"-?[0-9]+(\.[0-9]+)?")
YEAR = re.compile(r"[0-9]{4}")
MONTH = re.compile(r"[0-9]{1,2}")
ANSWER_KEYS = {"month", "quarter", "paging"}
DATE_KEYS = {"year", "month", "monthDesc", "percent", "percentYear", "currBase", "prevBase"}
BASE_KEYS = {"baseDesc", "value"}
PREV_KEYS = {"coeff", "baseDesc", "value"}


class AnswerRefused(ValueError):
    """An answer not shaped as documented: `place` is where in the answer, `rule` what it breaks."""

    def __init__(self, place: str, rule: str):
        super().__init__(f"{place}: {rule}")
        self.place, self.rule = place, rule


class _Number(str):
    """A JSON number's text, as the answer wrote it (so 117.40 stays "117.40" and a JSON string is told apart)."""


def window_url(code: int, decade: int) -> str:
    return (f"{API_URL}?id={code}&format=json&download=false&lang=en&coef=false&startPeriod=01-{decade}"
            f"&endPeriod=12-{decade + 9}&pagesize=1000&page=1")


def chain_url(code: int) -> str:
    return f"{API_URL}?id={code}&format=json&download=false&lang=en&coef=true&last=1"


def allowed(code: int, kind: str, decade: int | None) -> str:
    """The one URL for a request's shape; ValueError for any other shape. Ranges are checked by the callers."""
    if type(code) is not int or code not in CODES:
        raise ValueError("series code is not one of the three")
    if kind == "window" and type(decade) is int and decade % 10 == 0:
        return window_url(code, decade)
    if kind == "chain" and decade is None:
        return chain_url(code)
    raise ValueError("request is not a window with a decade or a chain")


def _is_number(value) -> bool:
    return type(value) is _Number and NUMBER_TEXT.fullmatch(value) is not None


def _is_text(value) -> bool:
    return isinstance(value, str) and type(value) is not _Number


def _load(body: bytes, code: int, rules: dict) -> tuple[dict, list]:
    """The answer's paging and its one series' date rows, after the top-level rules."""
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
    series = answer["month"]
    if not isinstance(series, list) or len(series) != 1 or not isinstance(series[0], dict):
        raise AnswerRefused("month", "not one series")
    if series[0].get("code") != str(code):
        raise AnswerRefused("month[0].code", f"not {code}")
    if series[0].get("name") not in accepted_names(rules, code):
        raise AnswerRefused("month[0].name", "not an accepted name")
    rows = series[0].get("date")
    if not isinstance(rows, list):
        raise AnswerRefused("month[0].date", "not a list")
    return paging, rows


def _row(place: str, row, code: int, rules: dict, chain: bool) -> dict:
    if not isinstance(row, dict) or set(row) != DATE_KEYS:
        raise AnswerRefused(place, "keys other than the documented ones")
    year, month, base = row["year"], row["month"], row["currBase"]
    if not (isinstance(year, str) and YEAR.fullmatch(year)):
        raise AnswerRefused(f"{place}.year", "not a year")
    if not (isinstance(month, str) and MONTH.fullmatch(month) and 1 <= int(month) <= 12):
        raise AnswerRefused(f"{place}.month", "not a month number")
    if not _is_text(row["monthDesc"]):
        raise AnswerRefused(f"{place}.monthDesc", "not text")
    period = f"{year}-{int(month):02d}"
    for key, field in (("percent", "percent"), ("percentYear", "percent_year")):
        value = row[key]
        if value is None and null_allowed(rules, code, period, field):
            continue
        if not _is_number(value):
            raise AnswerRefused(f"{place}.{key}", "not a number")
    if not isinstance(base, dict) or set(base) != BASE_KEYS:
        raise AnswerRefused(f"{place}.currBase", "keys other than baseDesc and value")
    if not (_is_text(base["baseDesc"]) and base["baseDesc"].strip()):
        raise AnswerRefused(f"{place}.currBase.baseDesc", "not text")
    if not known_label(rules, code, base["baseDesc"]):
        raise AnswerRefused(f"{place}.currBase.baseDesc", "not in the base timeline")
    if not (_is_number(base["value"]) and Decimal(base["value"]) > 0):
        raise AnswerRefused(f"{place}.currBase.value", "not a positive number")
    if not chain and row["prevBase"] is not None:
        raise AnswerRefused(f"{place}.prevBase", "not null")
    return {"period": period, "base_label": str(base["baseDesc"]), "value": str(base["value"]),
            "percent": None if row["percent"] is None else str(row["percent"]),
            "percent_year": None if row["percentYear"] is None else str(row["percentYear"])}


def parse_window(body: bytes, code: int, decade: int, retrieved_month: str, rules: dict) -> tuple[list[dict], dict]:
    """The rows of a window answer (sorted by period, numbers as text) and its extras: {} or the count excess.
    Raises AnswerRefused for an answer not shaped as documented, json's own ValueError for bytes that are not JSON."""
    paging, rows = _load(body, code, rules)
    records = [_row(f"month[0].date[{i}]", row, code, rules, False) for i, row in enumerate(rows)]
    first, last = f"{decade}-01", f"{decade + 9}-12"
    seen = set()
    for i, item in enumerate(records):
        place = f"month[0].date[{i}]"
        if not first <= item["period"] <= last:
            raise AnswerRefused(place, "a month outside the window")
        if item["period"] > retrieved_month:
            raise AnswerRefused(place, "a month later than the retrieval")
        if item["period"] in seen:
            raise AnswerRefused(place, "a month given twice")
        seen.add(item["period"])
    total = paging["total_items"]
    if not _is_number(total) or not total.isdigit():
        raise AnswerRefused("paging.total_items", "not the number of months")
    extras = {}
    served = len(records)
    if int(total) != served:
        if not served < int(total) <= served + count_excess(rules, code, decade):
            raise AnswerRefused("paging.total_items", "not the number of months")
        extras = {"declared_total": int(total), "served": served}
    return sorted(records, key=lambda item: item["period"]), extras


def parse_chain(body: bytes, code: int, retrieved_month: str, rules: dict) -> list[dict]:
    """The newest month's base chain: one object with its period, base label and the links, newest base first."""
    paging, rows = _load(body, code, rules)
    if len(rows) != 1:
        raise AnswerRefused("month[0].date", "not one month")
    place = "month[0].date[0]"
    record = _row(place, rows[0], code, rules, True)
    if record["period"] > retrieved_month:
        raise AnswerRefused(place, "a month later than the retrieval")
    if not _is_number(paging["total_items"]) or paging["total_items"] != "1":
        raise AnswerRefused("paging.total_items", "not the number of months")
    prev = rows[0]["prevBase"]
    if not isinstance(prev, list):
        raise AnswerRefused(f"{place}.prevBase", "not a list")
    links = []
    for i, entry in enumerate(prev):
        here = f"{place}.prevBase[{i}]"
        if not isinstance(entry, dict) or set(entry) != PREV_KEYS:
            raise AnswerRefused(here, "keys other than coeff, baseDesc and value")
        if not (_is_number(entry["coeff"]) and Decimal(entry["coeff"]) > 0):
            raise AnswerRefused(f"{here}.coeff", "not a positive number")
        if not _is_text(entry["baseDesc"]):
            raise AnswerRefused(f"{here}.baseDesc", "not text")
        links.append({"base_label": str(entry["baseDesc"]), "coeff": str(entry["coeff"])})
    if [link["base_label"] for link in links] != older_labels(rules, code, record["base_label"]):
        raise AnswerRefused(f"{place}.prevBase", "not the older bases of the timeline, newest first")
    return [{"period": record["period"], "base_label": record["base_label"], "links": links}]


# ---------------------------------------------------------------- the refresh half

SHA256 = re.compile(r"[0-9a-f]{64}")
NUMBERED_FILE = re.compile(r"([0-9]{6})\.(json|body)")
RECORD_FILE = re.compile(r"([0-9]{6})\.json")
# A failed record's detail is read by its fixed form only, so a rule changed or relaxed later never turns a stored
# failed record into one that does not verify.
NO_ANSWER = re.compile(r"No answer from CBS \(.+\)\.")
NO_MONTH = "The answer holds no index month."
ANSWER_FAILED = re.compile(r"The answer is not readable JSON\."
                           r"|The answer is not shaped as documented: .+: .+\.|The answer holds no index month\.")
RECORD_KEYS = {"retrieval_version", "number", "series", "kind", "window", "request_url", "started_at", "finished_at",
               "outcome", "http_status", "content_type", "detail", "body_sha256", "body_bytes", "rules_version",
               "rules_sha256", "extras", "records"}
BUSY = "A CBS history refresh is already running on this folder. Nothing was requested."


def now() -> datetime:
    return datetime.now(timezone.utc)


@dataclass(frozen=True)
class Answer:
    """What one GET received: the HTTP status, the declared content type and the body's bytes (at most MAX_BODY + 1)."""
    status: int
    content_type: str | None
    body: bytes


Fetch = Callable[[str], Answer]


class HistoryRefused(ValueError):
    """A refresh refused before any request or write; `code` is refresh_in_progress, other_series or not_a_decade."""

    def __init__(self, code: str, sentence: str):
        super().__init__(sentence)
        self.code = code


def _month_of(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).strftime("%Y-%m")


def real_fetch(url: str, transport: httpx.BaseTransport | None = None) -> Answer:
    """One GET of an allowed address: window_url for a series' decades (its first through the current one) or
    chain_url, for the three codes; anything else raises before any request. No key, a 30-second timeout, no redirect
    followed, the body read only up to MAX_BODY + 1 bytes. Network errors are raised to the caller."""
    rules, month = load_rules(), _month_of(now())
    urls = {chain_url(code) for code in CODES}
    urls |= {window_url(code, d) for code in CODES for d in decades(rules, code, month)}
    if url not in urls:
        raise ValueError("Only a documented CBS address for the three price series can be requested")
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


def _transport_failure(status: int, size: int) -> str | None:
    """Independent of series rules, so even an old failure must agree with these facts."""
    if status != 200:
        return f"HTTP {status} from CBS."
    if size > MAX_BODY:
        return "The answer is larger than 1 MB."
    return None


def _judge(code: int, kind: str, decade: int | None, answer: Answer, month: str, rules: dict) -> tuple:
    """The outcome, fixed detail, records and extras of an answer: the same bytes always give the same four."""
    failure = _transport_failure(answer.status, len(answer.body))
    if failure:
        return "failed", failure, [], {}
    try:
        if kind == "window":
            records, extras = parse_window(answer.body, code, decade, month, rules)
        else:
            records, extras = parse_chain(answer.body, code, month, rules), {}
    except AnswerRefused as refused:
        return "failed", f"The answer is not shaped as documented: {refused.place}: {refused.rule}.", [], {}
    except (ValueError, RecursionError):  # not JSON (a deeply nested body raises RecursionError)
        return "failed", "The answer is not readable JSON.", [], {}
    if not records:
        return "failed", NO_MONTH, [], {}
    return "ok", None, records, extras


def _check_request(folder: Path, code: int, kind: str, decade: int | None, rules: dict, today: str) -> str:
    """The request's address, or a refusal: nothing is created, locked or requested before this passes."""
    if type(code) is not int or code not in CODES:
        raise ValueError("series code is not one of the three")
    series_rules(rules, code)
    if kind == "window":
        if type(decade) is not int or decade % 10 or decade not in decades(rules, code, today):
            raise HistoryRefused("not_a_decade", "That decade is not one this series can be requested for.")
    elif kind == "chain":
        if decade is not None:
            raise HistoryRefused("not_a_decade", "A chain has no decade.")
    else:
        raise ValueError("kind is not window or chain")
    url = allowed(code, kind, decade)
    if folder.name.isdigit() and int(folder.name) != code:
        raise HistoryRefused("other_series", "This folder holds another series.")
    retrievals = folder / "retrievals"
    if retrievals.is_dir():
        for path in retrievals.iterdir():
            if RECORD_FILE.fullmatch(path.name):
                try:
                    named = json.loads(path.read_bytes()).get("series")
                except (OSError, ValueError, AttributeError, RecursionError):
                    continue  # a record that cannot be read is the view's to report, not a reason to refuse here
                if named != code:
                    raise HistoryRefused("other_series", "This folder holds another series.")
    return url


def refresh(folder: Path, code: int, kind: str, decade: int | None, fetch: Fetch,
            clock: Callable[[], datetime] = now, rules: dict | None = None) -> dict:
    """Request one window or the chain once and write one retrieval record, whatever the outcome. `folder` is the
    series folder `<root>/<code>`. Kind, decade and series are checked first (HistoryRefused "not_a_decade",
    "other_series"); a refresh already running on the folder refuses this one before any request
    ("refresh_in_progress"). Returns {"retrieval", "outcome", "detail", "counts"}; counts is {"months": n} for an ok
    window, {"links": n} for an ok chain, None for a failed one. The clock is read three times: to bound the decade,
    at the start, and at the end."""
    rules = load_rules() if rules is None else rules
    url = _check_request(folder, code, kind, decade, rules, _month_of(clock()))
    with ExitStack() as stack:
        try:
            stack.enter_context(attempt_locks.hold(folder / "locks", LOCK))
        except attempt_locks.Busy:
            raise HistoryRefused("refresh_in_progress", BUSY) from None
        retrievals = folder / "retrievals"
        number = _next_number(retrievals)
        start = clock()
        started = _stamp(start)
        try:
            answer, failure = fetch(url), None
        except Exception as error:  # every outcome is recorded; the class name is the detail
            answer, failure = None, type(error).__name__
        finished = _stamp(max(start, clock()))  # a clock stepped back during the request: finished is started
        if answer is not None and len(answer.body) > MAX_BODY + 1:
            answer = replace(answer, body=answer.body[:MAX_BODY + 1])
        written = _record(number, code, kind, decade, url, started, finished, answer, failure, rules)
        name = f"{number:06d}"
        if answer is not None and not write_once(retrievals / f"{name}.body", answer.body):
            raise OSError(f"retrievals/{name}.body already exists")
        if not write_once(retrievals / f"{name}.json", _dumps(written)):
            raise OSError(f"retrievals/{name}.json already exists")
    counts = None
    if written["outcome"] == "ok":
        counts = {"months": len(written["records"])} if kind == "window" else {"links": len(written["records"][0]["links"])}
    return {"retrieval": number, "outcome": written["outcome"], "detail": written["detail"], "counts": counts}


def _record(number: int, code: int, kind: str, decade: int | None, url: str, started: str, finished: str,
            answer: Answer | None, failure: str | None, rules: dict) -> dict:
    """A failed record keeps `records` [] and `extras` {}; with an answer it keeps the body's hash and size (the bytes
    are written first), without one every answer field is null and no body is written."""
    if answer is None:
        outcome, detail, records, extras = "failed", f"No answer from CBS ({failure}).", [], {}
        status = content_type = digest = size = None
    else:
        outcome, detail, records, extras = _judge(code, kind, decade, answer, started[:7], rules)
        status, content_type = answer.status, answer.content_type
        digest, size = hashlib.sha256(answer.body).hexdigest(), len(answer.body)
    return {"retrieval_version": RETRIEVAL_VERSION, "number": number, "series": code, "kind": kind,
            "window": {"decade": decade} if kind == "window" else None, "request_url": url, "started_at": started,
            "finished_at": finished, "outcome": outcome, "http_status": status, "content_type": content_type,
            "detail": detail, "body_sha256": digest, "body_bytes": size, "rules_version": rules["rules_version"],
            "rules_sha256": rules["sha256"], "extras": extras, "records": records}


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


def read_records(folder: Path, rules: dict) -> list[dict] | None:
    """Every retrieval record of the series folder in number order, each verified; None when one does not verify, names
    another series than the folder (its name when that is a code, else the first record's), or cannot be read. A lone
    body with no record is ignored. Reads only."""
    retrievals = folder / "retrievals"
    try:
        if not retrievals.is_dir():
            return []
        numbers = sorted(int(m.group(1)) for path in retrievals.iterdir() if (m := RECORD_FILE.fullmatch(path.name)))
        expected = int(folder.name) if folder.name.isdigit() else None
        held = []
        for number in numbers:
            item = json.loads((retrievals / f"{number:06d}.json").read_bytes())
            if expected is None and isinstance(item, dict):
                expected = item.get("series")
            if not _verifies(item, number, retrievals, rules, expected):
                return None
            held.append(item)
        return held
    except (OSError, ValueError, TypeError, KeyError, RecursionError):
        return None


def _verifies(item, number: int, retrievals: Path, rules: dict, series) -> bool:
    """Whether a record is one `refresh` wrote under this number. An ok record's rows and extras must be what its
    stored bytes give again under the rules as they stand; a failure must match the HTTP status, size and detail form.
    `rules_version` and `rules_sha256` must be text but never enter the judgement."""
    if not isinstance(item, dict) or set(item) != RECORD_KEYS:
        return False
    code, kind, window = item["series"], item["kind"], item["window"]
    if (item["retrieval_version"] != RETRIEVAL_VERSION or type(code) is not int or code != series
            or type(item["number"]) is not int or item["number"] != number or kind not in ("window", "chain")):
        return False
    decade = None
    if kind == "window":
        if not isinstance(window, dict) or set(window) != {"decade"} or type(window["decade"]) is not int:
            return False
        decade = window["decade"]
    elif window is not None:
        return False
    try:
        if item["request_url"] != allowed(code, kind, decade):
            return False
    except ValueError:
        return False
    if not (isinstance(item["rules_version"], str) and isinstance(item["rules_sha256"], str)):
        return False
    started, finished = _moment(item["started_at"]), _moment(item["finished_at"])
    if started is None or finished is None or finished < started:
        return False
    body = retrievals / f"{number:06d}.body"
    if item["body_sha256"] is None:
        return (not body.exists() and item["outcome"] == "failed" and isinstance(item["detail"], str)
                and NO_ANSWER.fullmatch(item["detail"]) is not None and item["records"] == []
                and item["extras"] == {}
                and [item[key] for key in ("http_status", "content_type", "body_bytes")] == [None, None, None])
    data = body.read_bytes()
    if (not isinstance(item["body_sha256"], str) or not SHA256.fullmatch(item["body_sha256"])
            or hashlib.sha256(data).hexdigest() != item["body_sha256"] or type(item["body_bytes"]) is not int
            or item["body_bytes"] != len(data) or type(item["http_status"]) is not int
            or not (item["content_type"] is None or isinstance(item["content_type"], str))):
        return False
    failure = _transport_failure(item["http_status"], len(data))
    if failure:
        return (item["outcome"] == "failed" and item["detail"] == failure
                and item["records"] == [] and item["extras"] == {})
    if item["outcome"] == "ok":
        month = item["started_at"][:7]
        if item["detail"] is not None:
            return False
        if kind == "window":
            records, extras = parse_window(data, code, decade, month, rules)
        else:
            records, extras = parse_chain(data, code, month, rules), {}
        # Match _judge: an empty answer is a failed retrieval, even when the stored bytes agree.
        return bool(records) and records == item["records"] and extras == item["extras"]
    return (item["outcome"] == "failed" and item["records"] == [] and item["extras"] == {}
            and isinstance(item["detail"], str) and ANSWER_FAILED.fullmatch(item["detail"]) is not None)


def _moment(text) -> datetime | None:
    """A record's time, only in the form `refresh` writes it (UTC, whole seconds, +00:00)."""
    try:
        moment = datetime.fromisoformat(text)
    except (TypeError, ValueError):
        return None
    if moment.tzinfo is None or _stamp(moment) != text:
        return None
    return moment
