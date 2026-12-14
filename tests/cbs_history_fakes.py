"""SYNTHETIC answers of CBS's price-index API (long history) and a SYNTHETIC rules file. No network; no value is real.

Months lie in the fictional years 2031-2059. Numbers are written into the answer from their text, verbatim."""
import calendar
import json
from pathlib import Path

from second_order.cbs_history import Answer

NAME = "Synthetic Price Index - General"
JSON_TYPE = "application/json; charset=utf-8"
URL = "https://api.cbs.gov.il/index/data/price"
PAGE = f"{URL}?id=120010&format=json&download=false&lang=en&page=1"


class Number(str):
    """A JSON number written from its text verbatim."""


def row(year: int, month: int, value: str, percent="0.3", percent_year="2.6", base="Average 2030",
        prev_base=None) -> dict:
    return {"year": year, "month": month, "monthDesc": calendar.month_name[month],
            "percent": None if percent is None else Number(percent),
            "percentYear": None if percent_year is None else Number(percent_year),
            "currBase": {"baseDesc": base, "value": Number(value)}, "prevBase": prev_base}


def _json(value) -> str:
    if isinstance(value, Number):
        return str(value)
    if isinstance(value, dict):
        return "{" + ", ".join(f"{json.dumps(k)}: {_json(v)}" for k, v in value.items()) + "}"
    if isinstance(value, list):
        return "[" + ", ".join(_json(v) for v in value) + "]"
    return json.dumps(value, ensure_ascii=False)


def _answer(rows: list, code: str, name: str, total_items, next_url) -> bytes:
    total = len(rows) if total_items is None else total_items
    document = {"month": [{"code": Number(code), "name": name, "date": rows}], "quarter": None,
                "paging": {"total_items": Number(str(total)), "page_size": 1000, "current_page": 1, "last_page": 1,
                           "first_url": PAGE, "previous_url": None, "current_url": PAGE, "next_url": next_url,
                           "last_url": PAGE}}
    return _json(document).encode("utf-8")


def window_answer(*rows: dict, code: str = "120010", name: str = NAME, total_items: int | None = None,
                  next_url: str | None = None) -> bytes:
    return _answer(list(rows), code, name, total_items, next_url)


def chain_answer(code: str, period: str, base: str, links: list[tuple[str, str]], value: str = "101.5",
                 name: str = NAME) -> bytes:
    """One newest month whose `prevBase` lists `links` as (baseDesc, coeff), newest base first."""
    year, month = int(period[:4]), int(period[5:])
    prev = [{"coeff": Number(coeff), "baseDesc": label, "value": Number("100.0")} for label, coeff in links]
    return _answer([row(year, month, value, base=base, prev_base=prev)], code, name, None, None)


def rules_world(tmp: Path, extra_names: tuple = (), extra_bases: tuple = (), count_excess=((2040, 1),)) -> Path:
    """Write a SYNTHETIC rules file for series 120010 and return its path.

    Identities by first month: "Average 2030" 2031-01 (scale 1), "Average 2030" 2032-01 (scale 1/100), "Average 2032"
    2033-01, "Average 2034" 2035-01. `percent` may be null in 2031-01; `percent_year` in 2031-01 to 2031-12.
    count_excess holds (decade, most) pairs. `extra_names` appends API names; `extra_bases` appends
    (id, label, first, scale) identities. Series 140690 and 110045 are left out."""
    source = "synthetic fixture"
    bases = [("avg2030", "Average 2030", "2031-01", "1"), ("avg2030-b", "Average 2030", "2032-01", "1/100"),
             ("avg2032", "Average 2032", "2033-01", "1"), ("avg2034", "Average 2034", "2035-01", "1")]
    bases += list(extra_bases)
    series = {
        "code": 120010, "names": [NAME, *extra_names], "name_he": "synthetic",
        "catalogue_first": "2031-01", "first_served": "2031-01",
        "definitions": [{"id": "synthetic", "from": "2031-01", "to": None, "text": "synthetic", "source": source}],
        "null_changes": {"percent": [{"from": "2031-01", "to": "2031-01", "source": source}],
                         "percent_year": [{"from": "2031-01", "to": "2031-12", "source": source}]},
        "count_excess": [{"decade": d, "most": m, "evidence": source} for d, m in count_excess],
        "bases": [{"id": i, "label": label, "first": first, "scale": scale, "source": source}
                  for i, label, first, scale in bases]}
    path = Path(tmp) / "rules.json"
    path.write_bytes(json.dumps({"rules_version": "cbs-history-rules-0.1", "series": {"120010": series}},
                                indent=1).encode("utf-8"))
    return path


class UnexpectedRequest(BaseException):
    """Raised by `fetch_from` for an address it was not given. A BaseException so that `refresh`, which records every
    Exception as a failed retrieval, cannot swallow it: the test fails."""


def fetch_from(answers: dict):
    """A Fetch serving `answers` ({url: Answer}). Every requested address is appended to the function's `.requested`
    list (in order); an address not in `answers` raises UnexpectedRequest."""
    def fetch(url: str) -> Answer:
        fetch.requested.append(url)
        if url not in answers:
            raise UnexpectedRequest(url)
        return answers[url]
    fetch.requested = []
    return fetch


def failing(exception: BaseException):
    """A Fetch that logs the address in `.requested` and then raises `exception` (the failure refresh records)."""
    def fetch(url: str) -> Answer:
        fetch.requested.append(url)
        raise exception
    fetch.requested = []
    return fetch
