"""CBS's consumer price index on the Events home: one row per index month (record kind "release"), the CBS line among
the sources' latest requests and its fault lines (spec 2026-12-03 events-freshness-cbs-cpi, 2.2, 2.3, 2.5, 2.7).

A row is built from the verified retrieval records (cbs_cpi.view) and the recorded release documents
(cbs_releases.releases). It shows the month's first identity (the first base seen) and that identity's current
version; the version before it, when there is one, gives the Changed line (its texts, and the figures whose numbers
differ: "0.3" and "0.30" are one number); the month's other bases are listed in Details and never compared with it.
Every number is a CBS field as the answer wrote it. The row is placed by the first retrieval of its first identity
(at_basis "first_seen", undated): a release document's date, when one is held, is shown apart and never places it, and
nothing here says when CBS published anything. The credit follows the licence's template with the extraction date
(UTC) of the version shown. A release row has no action of its own (no triage, Analyze or Follow). Release records
that do not verify, or whose read raises, leave every row with no document.

A server given no CBS folder shows nothing about CBS: no row, no line, no fault and no CBS scope line (news_inputs).
A CBS read that raises is isolated in news_inputs: CBS shows its records as not readable (the source line names the
exception's class, never its message) and one fault line, and the rest of the news area still renders.
Nothing here fetches, writes or calls a model; a folder that does not exist reads as never refreshed and is not
created.
"""
from datetime import date
from decimal import Decimal
from pathlib import Path

from . import cbs_cpi, cbs_releases, desk_news, news_region, user_news

PUBLISHER = "Central Bureau of Statistics (Israel)"
SHORT = "CBS"
KIND = "Statistical release"
SOURCE_LABEL = "CBS: Consumer Price Index – General (120010)"
PRODUCT_HE = "מדד המחירים לצרכן - כללי (קוד 120010)"
TITLE = "Consumer Price Index – General, {month}: {value} (base: {base})"
FIGURES = ("value", "percent", "percent_year")  # The Changed line's order.
FAULT_TEXT = {"failed": "CBS CPI: the last request failed; values shown are from {day}.",
              "failed_never": "CBS CPI: the last request failed; no value has been retrieved on this machine.",
              "unreadable": "CBS CPI: its records cannot be read, so no value is listed."}
NOT_READ = "The CBS records could not be read on this machine ({error}), so no value is read from them."


def news_inputs(folder: Path | None, regions: dict | None, today: date) -> dict:
    """desk_news.NewsInputs' CBS fields and the regions to pass on: the folder's rows, line and faults, or, for a server
    given no CBS folder, none of them and the regions without the CBS scope. A read that raises gives the parts of an
    unreadable view, whose problem names the exception's class only, so the other rows and lines still render."""
    if folder is None:
        return {"regions": without_scope(regions), "releases": [], "release_sources": [], "release_faults": []}
    try:
        parts = area_parts(cbs_cpi.view(folder), *_releases(folder), regions, today)
    except Exception as exc:  # noqa: BLE001 - CBS says its records cannot be read; the news area still renders
        unreadable = cbs_cpi._view("unreadable", NOT_READ.format(error=type(exc).__name__), None, None, [])
        parts = area_parts(unreadable, {}, None, regions, today)
    return {"regions": regions, "releases": parts["rows"], "release_sources": [parts["source"]],
            "release_faults": parts["faults"]}


def _releases(folder: Path) -> tuple[dict[str, dict], str | None]:
    """cbs_releases.releases; a read that raises is taken as release records that do not verify (rows, no document)."""
    try:
        return cbs_releases.releases(folder)
    except Exception:  # noqa: BLE001 - a document only dates a row apart; the values are still listed
        return {}, cbs_releases.UNREADABLE


def without_scope(regions: dict | None) -> dict | None:
    if regions is None:
        return None
    return {**regions, "scopes": [scope for scope in regions["scopes"] if scope["source"] != cbs_cpi.SOURCE_KEY]}


def area_parts(view: dict, releases: dict[str, dict], release_problem: str | None, regions: dict | None,
               today: date) -> dict:
    """The rows, the source line and the fault lines of one cbs_cpi.view; ``today`` dates the failed line's day."""
    held = {} if release_problem else releases
    identities: dict[str, list[dict]] = {}  # Each month's identities, in the view's order: its first base first.
    for observation in view["observations"]:
        identities.setdefault(observation["period"], []).append(observation)
    rows = [_row(first, others, held.get(period), regions) for period, (first, *others) in identities.items()]
    return {"rows": rows, "source": _source(view), "faults": _faults(view, today)}


def _month(period: str) -> str:
    year, month = period.split("-")
    return f"{cbs_releases.MONTHS[int(month) - 1]} {year}"


def _row(observation: dict, others: list[dict], document: dict | None, regions: dict | None) -> dict:
    versions = observation["versions"]
    first, current = versions[0], versions[-1]
    before = versions[-2] if len(versions) > 1 else None
    period, ident = observation["period"], f"{cbs_cpi.SOURCE_KEY}:{cbs_cpi.SERIES}:{observation['period']}"
    title = TITLE.format(month=_month(period), value=current["value"], base=observation["base_desc"])
    info_url = document["url"] if document else current["request_url"]
    return {
        "id": ident, "entry_id": ident, "version_sha256": current["content_sha256"], "source": cbs_cpi.SOURCE_KEY,
        "publisher": PUBLISHER, "short_name": SHORT, "role": "official", "kind": KIND, "title": title,
        "link": info_url, "summary": None, "summary_shortened": False, "at": first["retrieved_at"],
        "at_basis": "first_seen", "undated": True, "first_seen_at": first["retrieved_at"],
        "updated_at": current["retrieved_at"] if current["version"] > 1 else None,
        "topics": user_news.topics(cbs_cpi.SOURCE_KEY, title, None), "display": "headline",
        "audience": desk_news.AUDIENCE, "default_hidden": False, "record": "release", "analyze": False,
        "triage": False, "region": news_region.region_of(cbs_cpi.SOURCE_KEY, None, regions), "internal_path": None,
        "follow": False, "followed": False, "chain": False, "also": [],
        "details": {"raw": None, "element": None, "note": None, "stated_later": False, "stated_day": None,
                    "credit": None, "credit_visible": False, "terms_url": cbs_cpi.LICENCE_URL,
                    "version": current["version"], "versions": len(versions), "import_label": None},
        "release": {
            "series": cbs_cpi.SERIES, "series_name": cbs_cpi.SERIES_NAME, "series_name_he": cbs_cpi.SERIES_NAME_HE,
            "period": period, "value": current["value"], "base_desc": observation["base_desc"],
            "percent": current["percent"], "percent_year": current["percent_year"], "version": current["version"],
            "versions": len(versions),
            "changed": None if before is None else _changed(before, current),
            "first_retrieved_at": first["retrieved_at"], "retrieved_at": current["retrieved_at"],
            "last_held_at": current["last_held_at"], "request_url": current["request_url"],
            "answer_sha256": current["body_sha256"],
            "document": None if document is None else {"number": document["number"], "dated": document["dated"],
                                                       "url": document["url"], "sha256": document["document_sha256"]},
            "other_bases": [{"base_desc": other["base_desc"], "value": other["versions"][-1]["value"],
                             "retrieved_at": other["versions"][-1]["retrieved_at"]} for other in others],
            "credit": {"product": PRODUCT_HE,
                       "extracted_on": desk_news.utc_day(current["retrieved_at"]).strftime("%d/%m/%Y"),
                       "info_url": info_url, "licence_url": cbs_cpi.LICENCE_URL}}}


def _changed(before: dict, current: dict) -> dict:
    """The version before the current one, as its texts unchanged, and the figures whose numbers differ (at least one:
    cbs_cpi adds a version only on a difference in number)."""
    return {"fields": [key for key in FIGURES if Decimal(before[key]) != Decimal(current[key])],
            "from_value": before["value"], "from_percent": before["percent"],
            "from_percent_year": before["percent_year"], "from_retrieved_at": before["retrieved_at"],
            "to_retrieved_at": current["retrieved_at"]}


def _source(view: dict) -> dict:
    """The CBS line, in desk_news.source_line's shape: the last attempt's request time and counts, and the reason a feed
    line gives for the same state (a record that does not verify: the view's own fixed sentence)."""
    attempt = view["last_attempt"]
    counts = attempt["counts"] if attempt else None
    reason = view["problem"] if view["state"] == "unreadable" else desk_news.SOURCE_REASONS.get(view["state"])
    return {"key": cbs_cpi.SOURCE_KEY, "label": SOURCE_LABEL, "state": view["state"],
            "requested_at": attempt["started_at"] if attempt else None,
            "new": counts["new"] if counts else None, "changed": counts["changed"] if counts else None,
            "reason": reason}


def _faults(view: dict, today: date) -> list[dict]:
    """One line when the last request failed (dated by the last success's retrieval) or the records cannot be read."""
    sources = [cbs_cpi.SOURCE_KEY]
    if view["state"] == "failed":
        success = view["last_success"]
        text = FAULT_TEXT["failed_never"] if success is None else FAULT_TEXT["failed"].format(
            day=desk_news._day_text(desk_news.utc_day(success["finished_at"]), today))
        return [desk_news._fault("failed", None, sources, text)]
    if view["state"] == "unreadable":
        return [desk_news._fault("archive", None, sources, FAULT_TEXT["unreadable"])]
    return []
