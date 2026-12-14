"""The Data Hub's CBS reader: the month versions of the consumer price index, read through cbs_cpi.view only.

Reads only. A version is one stored content of one (index month, base) identity; the charted figure is CBS's
`percent_year` (the index's own value, base and monthly change go to extras["months"], as stored). A month version is
not a retrieval: the requests are the view's own attempts, given in extras["requests"] (how many, the newest of any
outcome, whether it failed, and the last success, whose time is the series' last request for freshness).
One (month, base) is one identity: a month that CBS has stated under two bases is never charted, so its bases are never
compared. Its versions are passed as vintages in state "unverifiable", with no value and a sentence naming the bases,
so the month reads unverifiable and never "not requested"; every version of both stays in extras["months"] and the month
is named in extras["base_conflicts"].
What is held without a usable version is named in extras["source_state"]: "last_request_failed" (every request
failed: the failed attempt's own detail is the problem) or "held_not_charted" (every held month is under two bases).
Design: docs/superpowers/specs/2026-12-13-economic-data-hub-design.md (private; not in the public repository),
sections 5.2 and 5.2a.
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

from . import cbs_cpi, data_hub_series, israel_sources
from .data_hub_sources import _result

NEVER_REQUESTED = "The CBS series was never requested here: no retrieval is held."
ALL_UNDER_TWO_BASES = "Every held month is stated under more than one base, so none is charted."
TWO_BASES = "CBS states {month} under more than one base ({bases}), so no version of it is charted or compared."


def _vintage(period: str, base_desc: str, version: dict, problem: str | None = None) -> dict:
    """One month version; with a problem, a version of a month under two bases: unverifiable and without a value."""
    return {"vintage_id": f"{period}:{base_desc}:v{version['version']}", "kind": "cbs_version", "source": "api",
            "retrieved_at": version["retrieved_at"], "published": None, "published_basis": None,
            "server_last_modified": None, "provider_prepared": None, "window": [period, period],
            "state": "stored" if problem is None else "unverifiable", "problem": problem, "record_changed": False,
            "observations": [[period, version["percent_year"]]] if problem is None else []}


def _requests(held: dict) -> dict:
    """The view's requests: their count (the newest attempt's number), the newest of any outcome and the last success."""
    attempt, success = held["last_attempt"], held["last_success"]
    return {"count": attempt["retrieval"], "newest_at": attempt["finished_at"],
            "newest_failed": attempt["outcome"] == "failed",
            "stored_at": success["finished_at"] if success else None}


def cbs_series(root: Path | None, code: int, *, now: datetime | None = None) -> dict:
    result = _held(root, code)
    if now is not None:
        try:
            plan = israel_sources.next_cbs_release(israel_sources.load_cbs_calendar(), now)
        except israel_sources.IsraelRefused:
            plan = None  # A missing or damaged schedule cannot invalidate held observations.
        result["extras"]["next_release"] = plan
    return result


def _held(root: Path | None, code: int) -> dict:
    if type(code) is not int or code not in cbs_cpi.SERIES_TABLE:
        raise ValueError(cbs_cpi.NOT_A_SERIES)
    if root is None:
        return _result("not_held", NEVER_REQUESTED)
    held = cbs_cpi.view(cbs_cpi.series_folder(Path(root), code))
    if not all(cbs_cpi.is_series_request(version["request_url"], code)
               for item in held["observations"] for version in item["versions"]):
        return _result("unverifiable", "The records in this folder name another CBS series.")
    if held["state"] == "unreadable":
        return _result("unverifiable", held["problem"])
    if held["state"] == "never_refreshed":
        return _result("not_held", NEVER_REQUESTED)
    requests = _requests(held)
    observations = held["observations"]
    if not observations:  # an ok answer always holds a month, so every request recorded here failed
        return _result("not_held", held["last_attempt"]["detail"],
                       extras={"last_attempt": held["last_attempt"], "last_success": held["last_success"],
                               "requests": requests, "source_state": "last_request_failed"})
    bases: dict[str, list[str]] = {}
    for item in observations:
        bases.setdefault(item["period"], []).append(item["base_desc"])
    conflicts = sorted(period for period, found in bases.items() if len(found) > 1)
    months, vintages = [], []
    for item in observations:
        period = item["period"]
        problem = (TWO_BASES.format(month=period, bases=" and ".join(bases[period]))
                   if period in conflicts else None)
        for version in item["versions"]:
            months.append({"period": period, "base_desc": item["base_desc"], "version": version["version"],
                           "value": version["value"], "percent": version["percent"],
                           "percent_year": version["percent_year"], "retrieved_at": version["retrieved_at"],
                           "last_held_at": version["last_held_at"]})
            vintages.append(_vintage(period, item["base_desc"], version, problem))
    extras = {"months": months, "base_conflicts": conflicts, "last_attempt": held["last_attempt"],
              "last_success": held["last_success"], "requests": requests}
    if not any(vintage["state"] == "stored" for vintage in vintages):
        return _result("not_held", ALL_UNDER_TWO_BASES, vintages, extras={**extras, "source_state": "held_not_charted"})
    failed = held["last_attempt"]["detail"] if requests["newest_failed"] else None  # the failed request's own detail
    return _result("ok", failed, vintages, data_hub_series.first_held(vintages), extras)
