"""SYNTHETIC answers of CBS's price-index API for series 120010 (cbs_cpi). No network is reached; no value is real.

The shape is the one spec 2.1 records for the documented API (verified 3 Dec 2026): a top-level `month` list holding
one series entry (`code`, `name` and its `date` rows), `quarter` null and `paging`; each date row holds `year`,
`month`, `monthDesc`, `percent`, `percentYear`, `currBase` {`baseDesc`, `value`} and `prevBase` (null with
`coef=false`). Every month here is a fictional month of 2031 on the fictional base "Average 2030", and every number is
written into the answer from its text, verbatim, as the API writes numbers.

`of_series` gives an answer of any series of cbs_cpi.SERIES_TABLE (120010, 140690, 110045) in the same shape, under
that series' code and its name as the API writes it.
"""
import calendar
from datetime import datetime
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # imported by a script: the project from the root
from second_order import cbs_cpi  # noqa: E402
from second_order.cbs_cpi import API_URL, SERIES_NAME, Answer  # noqa: E402

JSON_TYPE = "application/json; charset=utf-8"
PAGE = f"{API_URL}?id=120010&format=json&download=false&lang=en&coef=false&page=1"


class Number(str):
    """A JSON number written from its text verbatim (so "0.0" stays 0.0 and "117.40" stays 117.40)."""


def month(year: int, month: int, value: str, percent: str = "0.3", percent_year: str = "2.6",
          base: str = "Average 2030") -> dict:
    """One date row of the answer: an index month, its value on its base and CBS's two changes."""
    return {"year": year, "month": month, "monthDesc": calendar.month_name[month], "percent": Number(percent),
            "percentYear": Number(percent_year), "currBase": {"baseDesc": base, "value": Number(value)},
            "prevBase": None}


def answer(*months: dict, code: str = "120010", name: str = SERIES_NAME, next_url: str | None = None,
           prev_base: dict | None = None) -> bytes:
    """The answer's bytes for these date rows, one page, shaped as the documented API gives them."""
    rows = [dict(row, prevBase=prev_base) for row in months] if prev_base is not None else list(months)
    document = {"month": [{"code": Number(code) if code.isdigit() else code, "name": name, "date": rows}],
                "quarter": None,
                "paging": {"total_items": len(rows), "page_size": 100, "current_page": 1, "last_page": 1,
                           "first_url": PAGE, "previous_url": None, "current_url": PAGE, "next_url": next_url,
                           "last_url": PAGE}}
    return _json(document).encode("utf-8")


def of_series(code: int, *months: dict) -> bytes:
    """The answer of one series of cbs_cpi.SERIES_TABLE for these date rows, under its code and its name."""
    return answer(*months, code=str(code), name=cbs_cpi.SERIES_TABLE[code].name)


def _json(value) -> str:
    if isinstance(value, Number):
        return str(value)
    if isinstance(value, dict):
        return "{" + ", ".join(f"{json.dumps(key)}: {_json(item)}" for key, item in value.items()) + "}"
    if isinstance(value, list):
        return "[" + ", ".join(_json(item) for item in value) + "]"
    return json.dumps(value, ensure_ascii=False)


class Network:
    """A fake `cbs_cpi.Fetch`: gives its answers in turn and keeps each requested address in `requests`. Bytes become
    a 200 JSON answer; an `Answer` is given as it is; an exception is raised."""

    def __init__(self, *answers):
        self.answers, self.requests = list(answers), []

    def __call__(self, url: str) -> Answer:
        self.requests.append(url)
        reply = self.answers.pop(0)
        if isinstance(reply, BaseException):
            raise reply
        return reply if isinstance(reply, Answer) else Answer(200, JSON_TYPE, reply)


def clock(*moments):
    """A clock giving each moment in turn (aware datetimes, or ISO text with +00:00); a refresh reads it twice."""
    pending = [moment if isinstance(moment, datetime) else datetime.fromisoformat(moment) for moment in moments]

    def read() -> datetime:
        return pending.pop(0)

    return read
