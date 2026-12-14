"""What the Data Hub's two views share: reading one series without ever raising, and the series' state line.

Reads only. A reader or engine failure never reaches a reply as an error: the series reads "unverifiable" with the
failure's own sentence. The state follows the Desk's freshness rules (desk_freshness.member_status, unchanged), from
the newest stored retrieval (CBS: the view's last success). Cases outside them, each from what is held:
- a restricted series: "not_offered";
- stored values whose newest request was refused or failed: "last_request_failed" (the Desk's rule,
  desk_collect.fuel_prices), the values shown dated as the Events home dates CBS's (desk_releases);
- stored values whose newest file was taken under other committed terms: "terms_changed" (fuels_view's sentence);
- nothing stored and a reader that names what it holds (extras["source_state"]: the H.15 source states, CBS's failed
  requests or months under two bases, old-provider price files): that state, with the reader's sentence, or for a
  failed request the Desk's own not-held sentence;
- nothing stored and vintages held that cannot be verified (EIA files whose committed record cannot be read, refused
  ones besides or not): "unverifiable", with the newest such vintage's problem, never "never stored";
- nothing stored but a refusal: "never_stored", naming the newest refusal and its day.
"Never requested" is said only when nothing at all is recorded. A refusal older than a stored retrieval is a timeline
fact only. `newest_retrieved_at` is the newest retrieval held of any outcome (CBS: the view's last attempt).
Design: docs/superpowers/specs/2026-12-13-economic-data-hub-design.md (private; not in the public repository),
section 5.3.
"""
import calendar
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from zoneinfo import ZoneInfo

from . import data_hub_catalog, data_hub_series, data_hub_sources, desk_collect, desk_freshness

VIEW_VERSION = "data-hub-view-0.1"
NEW_YORK = ZoneInfo("America/New_York")
NOT_OFFERED = "Not offered: nothing is offered to refresh this series."
TIMES = ("published", "published_basis", "server_last_modified", "provider_prepared", "retrieved_at")
SERVER_NOTE = "server metadata, not a verified publication time"
PREPARED_NOTE = "the package's preparation stamp, as printed"
LAST_FAILED = "The last request failed; values shown are from {day}."  # the Events home's CBS line (desk_releases)
NEVER_STORED = "Never stored: the newest request, on {day}, was refused: {problem}"


class SeriesUnknown(LookupError):
    def __init__(self, hub_id: str):
        super().__init__(f"No series {hub_id} in the Data Hub catalog.")
        self.hub_id = hub_id


class VintageUnknown(LookupError):
    def __init__(self, vintage_id: str, hub_id: str):
        super().__init__(f"No vintage {vintage_id} for {hub_id}.")
        self.vintage_id = vintage_id


def new_york_date(now: datetime) -> date:
    return now.astimezone(NEW_YORK).date()


def instant(text: str) -> datetime:
    parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def is_restricted(family: dict) -> bool:
    return bool(family.get("restriction"))


def unverifiable(got: dict, problem: str) -> dict:
    """The same reply with the series unverifiable: the reader's or engine's own sentence, no first-held map."""
    return {**got, "state": "unverifiable", "problem": problem, "first_held": {}}


def read(family: dict, series: dict, folders: data_hub_sources.Folders, *, now: datetime | None = None) -> dict:
    """data_hub_sources.read_series, with a reader failure turned into the unverifiable state. The engine's own
    refusals (ValueError) are caught where the engine is called, and map to the same state with the engine's message."""
    try:
        return data_hub_sources.read_series(family, series, folders, now=now)
    except Exception as failure:  # noqa: BLE001 - one series only; the reply names it and carries no traceback
        return unverifiable({"vintages": [], "extras": {}}, str(failure) or type(failure).__name__)


def check_values(vintages: list[dict]) -> None:
    """Raise the engine's own ValueError for a window that does not parse, or a value that is not a decimal (which only
    a comparison would reach)."""
    data_hub_series.conditions(vintages, [], lambda day: None)
    for vintage in vintages:
        for period, value in vintage["observations"]:
            if value is not None:
                try:
                    Decimal(value)
                except (InvalidOperation, ValueError, TypeError):
                    data_hub_series.conditions([vintage], [period], lambda day: None)


def summarise(family: dict, series: dict, got: dict, rules: dict, now: datetime) -> tuple[dict, dict]:
    """(got, summary): got made unverifiable, with the engine's message, if the engine refuses the vintages."""
    try:
        if got["state"] == "ok" and not is_restricted(family):
            check_values(got["vintages"])
        return got, summary(family, series, got, rules, now)
    except ValueError as refusal:
        got = unverifiable(got, str(refusal))
        return got, summary(family, series, got, rules, now)


def _rule(family: dict, series: dict, rules: dict) -> dict:
    rule = family.get("freshness")
    if rule is None:
        return {"check_after_days": None, "data_within_days": None, "expected": None}
    if "desk_family" in rule:
        return desk_freshness.rule_for(rules, rule["desk_family"], series["source_id"])
    return rule


def _month_end(period: str) -> str:
    year, month = int(period[:4]), int(period[5:7])
    return date(year, month, calendar.monthrange(year, month)[1]).isoformat()


def _snapshot_coverage(got: dict) -> dict:
    """FRED: the listing's own first, last and newest retrieval; no value is read."""
    held = got["extras"].get("snapshots", [])
    firsts, lasts = [item["first"] for item in held], [item["last"] for item in held]
    return {"first": min(firsts) if firsts else None, "last": max(lasts) if lasts else None,
            "count": max((item["count"] for item in held), default=0), "nulls": None,
            "newest_retrieved_at": max((item["retrieved_at"] for item in held), default=None, key=instant),
            "vintages": len(held)}


def _order(vintage: dict) -> tuple:
    return (instant(vintage["retrieved_at"]), vintage["vintage_id"])


def _day(text: str) -> str:
    return instant(text).astimezone(timezone.utc).date().isoformat()


def newest_refusal(vintages: list[dict]) -> dict | None:
    refused = [v for v in vintages if v["state"] == "refused"]
    if not refused:
        return None
    newest = max(refused, key=_order)
    return {"vintage_id": newest["vintage_id"], "retrieved_at": newest["retrieved_at"], "problem": newest["problem"],
            "record_changed": newest["record_changed"]}


def request_facts(got: dict) -> dict:
    """The series' requests: the reader's own (CBS: cbs_cpi.view's attempts), else its vintages'. {count (None: the
    vintages are the requests), newest_at (any outcome), newest_failed, stored_at (the newest stored retrieval)}."""
    given = got["extras"].get("requests")
    if given is not None:
        return given
    held = sorted(got["vintages"], key=_order)
    stored = [v for v in held if v["state"] == "stored"]
    return {"count": None, "newest_at": held[-1]["retrieved_at"] if held else None,
            "newest_failed": bool(held) and held[-1]["state"] == "refused",
            "stored_at": stored[-1]["retrieved_at"] if stored else None}


UNVERIFIABLE_SOURCE_STATES = ("package_does_not_verify", "snapshot_does_not_verify", "store_unreadable")


def _retained_state(got: dict, unverifiable: bool) -> str | None:
    """The reader's own source state when it names what is held here and no vintage is usable (H.15's source states,
    CBS's failed requests or months under two bases, old-provider price files), else None. On an unverifiable reply only
    the states that mean "unverifiable" count (an engine refusal must not borrow another)."""
    state = got["extras"].get("source_state")
    if unverifiable:
        return state if state in UNVERIFIABLE_SOURCE_STATES else None
    return None if state in (None, "packages_usable") else state


def _cannot_verify(ident: str, title: str, problem: str, now: datetime) -> str:
    return desk_freshness.member_status(desk_collect.facts(ident, title, file="unreadable", note=problem), {},
                                        new_york_date(now))["sentence"]


def _stored_state(family: dict, series: dict, got: dict, asked: dict, cover: dict, rules: dict,
                  now: datetime) -> tuple[str, str, str | None]:
    """(state, sentence, problem) of a series with stored vintages."""
    ident, title = series["hub_id"], series["label"]
    if asked["newest_failed"]:
        refused = [v for v in got["vintages"] if v["state"] == "refused"]
        problem = got["problem"] or (max(refused, key=_order)["problem"] if refused else None)
        return "last_request_failed", LAST_FAILED.format(day=_day(asked["stored_at"])), problem
    newest = max((v for v in got["vintages"] if v["state"] == "stored"), key=_order)
    if newest.get("terms_changed"):
        return "terms_changed", data_hub_sources.TERMS_CHANGED, got["problem"]
    through = cover["last"]
    facts = desk_collect.facts(ident, title, requested_at=asked["stored_at"],
                               data_through=(_month_end(through) if through and series["frequency"] == "monthly"
                                             else through))
    status = desk_freshness.member_status(facts, _rule(family, series, rules), new_york_date(now))
    return status["state"], status["sentence"], got["problem"]


def _unstored_state(family: dict, series: dict, got: dict, rules: dict,
                    now: datetime) -> tuple[str, str, str | None, dict | None]:
    """(state, sentence, problem, refusal) of a series no vintage stores: from what is held, "never requested" only
    when nothing at all is recorded."""
    ident, title = series["hub_id"], series["label"]
    held_state = _retained_state(got, False)
    if held_state == "last_request_failed":  # the Desk's own not-held sentence; the attempt's detail stays the problem
        status = desk_freshness.member_status(desk_collect.not_held(ident, title, "last_request_failed"),
                                              _rule(family, series, rules), new_york_date(now))
        return "last_request_failed", status["sentence"], got["problem"], None
    if held_state:
        return held_state, got["problem"], got["problem"], None
    unchecked = [v for v in got["vintages"] if v["state"] == "unverifiable"]
    if unchecked:
        problem = max(unchecked, key=_order)["problem"]
        return "unverifiable", _cannot_verify(ident, title, problem, now), problem, None
    refusal = newest_refusal(got["vintages"])
    if refusal is not None:
        return "never_stored", NEVER_STORED.format(day=_day(refusal["retrieved_at"]), problem=refusal["problem"]), \
            got["problem"], refusal
    status = desk_freshness.member_status(desk_collect.not_held(ident, title, "never_requested"),
                                          _rule(family, series, rules), new_york_date(now))
    return status["state"], status["sentence"], got["problem"], None


def summary(family: dict, series: dict, got: dict, rules: dict, now: datetime) -> dict:
    """The series' coverage and state: {state, sentence, problem, refusal, requests, first, last, count, nulls,
    newest_retrieved_at, vintages}. `requests` is the reader's own count of requests (CBS), else None."""
    ident, title = series["hub_id"], series["label"]
    refusal, count, problem = None, None, got["problem"]
    if is_restricted(family):
        cover = _snapshot_coverage(got) if got["state"] == "ok" else dict.fromkeys(
            ("first", "last", "count", "nulls", "newest_retrieved_at"), None) | {"vintages": 0}
        state, sentence = "not_offered", NOT_OFFERED
    elif got["state"] == "unverifiable":
        cover = dict.fromkeys(("first", "last", "count", "nulls", "newest_retrieved_at"), None) | {"vintages": 0}
        held_state = _retained_state(got, True)
        if held_state:
            state, sentence = held_state, got["problem"]
        else:
            state, sentence = "unverifiable", _cannot_verify(ident, title, got["problem"], now)
    else:
        cover = data_hub_series.coverage(got["vintages"])
        asked = request_facts(got)
        count, cover["newest_retrieved_at"] = asked["count"], asked["newest_at"]
        if cover["vintages"]:
            state, sentence, problem = _stored_state(family, series, got, asked, cover, rules, now)
        else:
            state, sentence, problem, refusal = _unstored_state(family, series, got, rules, now)
    return {"state": state, "sentence": sentence, "problem": problem, "refusal": refusal, "requests": count, **cover}


def quality(family: dict, series: dict, got: dict, row: dict, rules: dict, calendars: dict, now: datetime) -> dict | None:
    """A failed latest request must not hide the age of the last usable observation."""
    if is_restricted(family) or got["state"] == "unverifiable" or row["state"] in (
            "terms_changed", "unverifiable", "held_not_charted", *UNVERIFIABLE_SOURCE_STATES):
        return None
    try:
        closures = set()
        if row["first"] and series["calendars"] and series["frequency"] != "monthly":
            named = data_hub_catalog.closures_between(calendars, series["calendars"],
                                                       date.fromisoformat(row["first"]), date.fromisoformat(row["last"]))
            closures = {day.isoformat() for day in named}
        report = data_hub_series.quality(got["vintages"], series["frequency"], closures)
        if report is None:
            return None
        last = report["last_value"]
        limit = _rule(family, series, rules)["data_within_days"]
        stale = None
        if last and limit is not None:
            through = _month_end(last) if series["frequency"] == "monthly" else last
            stale = (new_york_date(now) - date.fromisoformat(through)).days > limit
        return {**report, "limit_days": limit, "stale": stale}
    except (ValueError, OverflowError):
        return None


def times(vintage: dict) -> dict:
    """The four times and the two stamps exactly as the reader gave them, each stamp with its own label."""
    out = {key: vintage.get(key) for key in TIMES}
    out["server_last_modified"] = vintage.get("server_last_modified")
    out["provider_prepared"] = vintage.get("provider_prepared")
    out["server_last_modified_note"] = SERVER_NOTE if out["server_last_modified"] else None
    out["provider_prepared_note"] = PREPARED_NOTE if out["provider_prepared"] else None
    return out
