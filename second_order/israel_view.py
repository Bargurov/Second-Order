"""The Israel overview's one read (israel-view-0.1): the source record, CBS's printed release calendar, the three CBS
CPI series, the Bank of Israel's two representative rates, the held EIA Brent, the Brent-in-shekels case computed
from Brent and USD/ILS, and the case content.
Spec: docs/superpowers/specs/2026-12-13-israel-economic-monitor-design.md (private; not in the public repository),
sections 4.6, 6 and 7.

It never fetches, never writes, never creates a folder and never calls a model. Each part is read on its own: a source
whose read raises is unreadable, its problem naming the exception's class only, and the rest of the reply still
renders. A source given no root is not connected; a content file that is not on this server (the public tree and the
online demo hold no content/israel/private/sources.json or case.json) leaves its part empty without a fault.

Number text: a CPI value or a rate is the publisher's field as received, and a Brent value is EIA's text as the
snapshot holds it. A computed figure carries `value`, its exact text (fuels_crack.exact_text, or "numerator/denominator"
when the decimal does not terminate, as an average over 21 days may not), and `shown`, rounded for display only.

Three times stay apart (spec 4.6, owner's correction 6). Observation: the CPI index month, the rate's day, Brent's day.
Publication: only a held CBS release document's printed date (`release_document.dated`), or CBS's printed schedule,
which the reply labels as a plan. BoI and EIA values carry no publication time (Brent's `published_on` is null).
Retrieval: the UTC instant of the retrieval or snapshot that holds a value. No field is derived from another.

Scopes: every BoI value and every case figure is the owner's personal research use (boi_fx.SCOPE), the narrowest scope
of the case's inputs; Brent is personal use and private demonstration (fuels_sources.SCOPE). A month held on two CBS
bases shows its first identity (the first base seen) only, as desk_releases does.
"""
from datetime import date, datetime, timezone
from fractions import Fraction
from pathlib import Path

from . import (boi_fx, cbs_cpi, cbs_releases, fuels_crack, fuels_snapshots, fuels_sources, fuels_view, israel_case,
               israel_content, israel_long_history, israel_sources)
from .israel_sources import CONTENT_DIR

VIEW_VERSION = "israel-view-0.1"
BRENT_SERIES = "RBRTE"
BRENT_SCOPE = fuels_sources.SCOPE
CASE_SCOPE = boi_fx.SCOPE  # the narrowest scope of the case's inputs
CASE_RATE = "RER_USD_ILS"  # the case converts at shekels per dollar
PLAN = "CBS's printed schedule: a plan, not a publication time"

NO_RATES = "No representative rates on this server."
NO_RATES_HELD = "No representative rate has been retrieved on this server."
RATES_NOT_READ = "The representative rates cannot be read, so nothing is computed."
NO_BRENT = "No Brent snapshots on this server."
NO_BRENT_HELD = "No Brent snapshot has been retrieved on this server."
BRENT_NOT_READ = "No Brent value from the newest snapshot can be used, so nothing is computed."
NO_MONTH = "No month is computed: each month is listed with its reason."
CASE_NOT_COMPUTED = "The case could not be computed on this machine ({error})."
OTHER_SERIES = "The records in this series' folder name another CBS series, so no value is read from them."
CREDIT_PRODUCT = "{name_he} (קוד {code})"  # as Events credits 120010 (desk_releases.PRODUCT_HE)
NOT_READ = {"cpi": "The CBS records could not be read on this machine ({error}), so no value is read from them.",
            "fx": ("The Bank of Israel records could not be read on this machine ({error}), so no rate is read from "
                   "them."),
            "brent": "The fuels snapshots could not be read on this machine ({error}), so no Brent value is read."}
LABELS = {**{f"cpi:{code}": f"CBS {code}" for code in cbs_cpi.SERIES_TABLE},
          **{f"fx:{series}": f"Bank of Israel {series}" for series in boi_fx.SERIES}, "brent": "EIA Brent (RBRTE)"}
FAULTS = {"failed": "{label}: the last request failed; the values shown are from the last successful request.",
          "failed_never": "{label}: the last request failed; no value has been retrieved on this machine.",
          "unreadable": "{label}: its records cannot be read, so no value is listed.",
          "brent": "{label}: no value from the newest snapshot can be used, so none is listed.",
          "sources": "The source record cannot be read on this machine ({error}).",
          "calendar": "CBS's printed release calendar cannot be read on this machine ({error}).",
          "releases": "The CBS release documents cannot be read, so no release date is shown.",
          "content": "The case content cannot be read on this machine ({error}).",
          "case": CASE_NOT_COMPUTED}
FAULT_ORDER = ("sources", "calendar", "cpi", "releases", "fx", "brent", "case", "content")
# Places shown: dollars per barrel, shekels per dollar, shekels per barrel and per litre; percent and percentage
# points to one decimal; the indexed lines to one decimal and the ratio of the lines to four.
PLACES = {"dollar": 2, "rate": 3, "shekels": 1, "per_litre": 2, "percent": 1, "index": 1, "ratio": 4}


def view(*, cbs_root: Path | None, boi_root: Path | None, fuels_content: Path, fuels_snapshots: Path | None,
         content: Path = CONTENT_DIR, now: datetime, synthetic: bool = False) -> dict:
    """The whole reply. ``now`` (aware) picks CBS's next printed release and the case's "month has ended" rule.
    ``synthetic`` is true when the caller says its world is SYNTHETIC or the newest fuels snapshot came from the test
    fake."""
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("now must have a timezone")
    faults: dict[str, list[dict]] = {part: [] for part in FAULT_ORDER}
    sources = _content_part(Path(content) / israel_sources.SOURCES_FILE, "sources", faults,
                            lambda: {r["key"]: r for r in israel_sources.load_sources(content)[0]["records"]}) or {}
    following = _content_part(Path(content) / israel_sources.CALENDAR_FILE, "calendar", faults,
                              lambda: israel_sources.next_cbs_release(israel_sources.load_cbs_calendar(content), now))
    cpi, monitor = _cpi(cbs_root, faults)
    fx, usd = _fx(boi_root, faults)
    brent, brent_values, made_up = _brent(fuels_content, fuels_snapshots, faults)
    case = _case(fx[CASE_RATE], usd, brent["state"], brent_values, now.astimezone(timezone.utc).date(), faults)
    case_content = _content_part(Path(content) / israel_content.CASE_FILE, "content", faults,
                                 lambda: israel_content.load_case(content))
    history = None if synthetic or made_up else israel_long_history.summary(cbs_root, monitor)
    return {"view_version": VIEW_VERSION, "provider_called": False, "synthetic": bool(synthetic or made_up),
            **({"history": history} if history is not None else {}),
            "sources": sources, "next_cbs_release": None if following is None else {**following, "kind": PLAN},
            "cpi": cpi, "fx": fx, "brent": brent, "case": case, "content": case_content,
            "faults": [fault for part in FAULT_ORDER for fault in faults[part]]}


def _fault(part: str, state: str, text: str) -> dict:
    return {"part": part, "state": state, "text": text}


def _content_part(path: Path, part: str, faults: dict, read):
    """A committed content file's part: None when the file is not on this server (not connected, no fault); None and a
    fault naming the exception's class when it cannot be read."""
    try:
        if not path.is_file():
            return None
        return read()
    except Exception as exc:  # noqa: BLE001 - the part says so; the rest of the reply renders
        faults[part].append(_fault(part, "unreadable", FAULTS[part].format(error=type(exc).__name__)))
        return None


def _held_part(part: str, shown: dict, faults: dict) -> tuple[str, str | None]:
    """A records view's state and problem: a failed state's problem is the failed request's detail. A failed or
    unreadable state adds its fault line."""
    state, problem = shown["state"], shown["problem"]
    if state == "failed":
        problem = shown["last_attempt"]["detail"]
        key = "failed" if shown["last_success"] else "failed_never"
        faults[part.split(":")[0]].append(_fault(part, state, FAULTS[key].format(label=LABELS[part])))
    elif state == "unreadable":
        faults[part.split(":")[0]].append(_fault(part, state, FAULTS["unreadable"].format(label=LABELS[part])))
    return state, problem


def _unreadable(problem: str) -> dict:
    return {"state": "unreadable", "problem": problem, "last_attempt": None, "last_success": None,
            "observations": []}


# ---------------------------------------------------------------- CBS

def _cpi(root: Path | None, faults: dict) -> tuple[dict, dict]:
    """Each series' part. A folder whose records hold a version requested for another series (a refresh of 120010
    into series/140690, say) is unreadable, so its values are never shown under this series' name; the other series
    are read as they are."""
    if root is None:
        return {str(code): {"state": "not_connected", "problem": None, "last_success": None, "months": [],
                            "credit": None} for code in cbs_cpi.SERIES_TABLE}, {}
    documents = _documents(root, faults)
    parts, monitor = {}, {}
    for code in cbs_cpi.SERIES_TABLE:
        try:
            shown = cbs_cpi.view(cbs_cpi.series_folder(root, code))
        except Exception as exc:  # noqa: BLE001 - this series says its records cannot be read; the others render
            shown = _unreadable(NOT_READ["cpi"].format(error=type(exc).__name__))
        if not all(cbs_cpi.is_series_request(version["request_url"], code)
                   for observation in shown["observations"] for version in observation["versions"]):
            shown = _unreadable(OTHER_SERIES)
        monitor[code] = shown
        state, problem = _held_part(f"cpi:{code}", shown, faults)
        months = _months(shown["observations"], documents if code == cbs_cpi.SERIES else {})
        parts[str(code)] = {"state": state, "problem": problem, "last_success": shown["last_success"],
                            "months": months, "credit": _credit(code, shown["observations"], months)}
    return parts, monitor


def _credit(code: int, observations: list[dict], months: list[dict]) -> dict | None:
    """CBS's credit for the month the page shows (the newest index month, at its first identity's current version),
    by Events' rule (desk_releases): for 120010 the held release document of that month, else that version's exact
    request address; for 140690 and 110045 always that version's own request address, never 120010's document. The
    date is the UTC day that version was retrieved. None when no month is held."""
    if not months:
        return None
    shown = months[-1]
    current = next(o for o in observations if o["period"] == shown["period"])["versions"][-1]
    document = shown["release_document"]
    retrieved = datetime.fromisoformat(current["retrieved_at"]).astimezone(timezone.utc)
    return {"product": CREDIT_PRODUCT.format(name_he=cbs_cpi.SERIES_TABLE[code].name_he, code=code),
            "period": shown["period"], "extracted_on": retrieved.strftime("%d/%m/%Y"),
            "info_url": document["url"] if code == cbs_cpi.SERIES and document else current["request_url"],
            "licence_url": cbs_cpi.LICENCE_URL}


def _documents(root: Path, faults: dict) -> dict[str, dict]:
    """120010's recorded release documents by index month; none, and one fault line, when they do not verify or their
    read raises (the values are still listed)."""
    try:
        held, problem = cbs_releases.releases(root)
    except Exception:  # noqa: BLE001 - a document only dates a month apart
        held, problem = {}, cbs_releases.UNREADABLE
    if problem:
        faults["releases"].append(_fault("releases", "unreadable", FAULTS["releases"]))
        return {}
    return held


def _months(observations: list[dict], documents: dict[str, dict]) -> list[dict]:
    """One row per index month: its first identity (the first base seen; the view keeps a month's bases in first-seen
    order) at its current version. Other bases of the month are never set beside it."""
    rows, seen = [], set()
    for observation in observations:
        period = observation["period"]
        if period in seen:
            continue
        seen.add(period)
        versions = observation["versions"]
        first, current = versions[0], versions[-1]
        document = documents.get(period)
        rows.append({"period": period, "base_desc": observation["base_desc"], "value": current["value"],
                     "percent": current["percent"], "percent_year": current["percent_year"],
                     "version": current["version"], "versions": len(versions),
                     "first_retrieved_at": first["retrieved_at"], "retrieved_at": current["retrieved_at"],
                     "release_document": None if document is None else {
                         "number": document["number"], "dated": document["dated"], "url": document["url"],
                         "sha256": document["document_sha256"]}})
    return rows


# ---------------------------------------------------------------- the Bank of Israel

def _fx(root: Path | None, faults: dict) -> tuple[dict, dict[date, Fraction]]:
    """Both series' parts, and USD/ILS's current values by day for the case."""
    parts, usd = {}, {}
    for series in boi_fx.SERIES:
        part = {"state": "not_connected", "problem": None, "scope": boi_fx.SCOPE, "permission": boi_fx.PERMISSION,
                "last_success": None, "days": []}
        if root is not None:
            try:
                shown = boi_fx.view(boi_fx.series_folder(root, series))
            except Exception as exc:  # noqa: BLE001 - this series says its records cannot be read; the other renders
                shown = _unreadable(NOT_READ["fx"].format(error=type(exc).__name__))
            state, problem = _held_part(f"fx:{series}", shown, faults)
            days = [{"day": o["period"], "value": o["versions"][-1]["value"], "version": o["versions"][-1]["version"],
                     "retrieved_at": o["versions"][-1]["retrieved_at"], "latest": o["latest"]}
                    for o in shown["observations"]]
            part |= {"state": state, "problem": problem, "last_success": shown["last_success"], "days": days}
            if series == CASE_RATE:
                usd = {date.fromisoformat(row["day"]): Fraction(row["value"]) for row in days}
        parts[series] = part
    return parts, usd


# ---------------------------------------------------------------- EIA Brent

def _brent(content: Path, snapshots: Path | None, faults: dict) -> tuple[dict, dict[date, Fraction | None], bool]:
    """Brent as the fuels page reads it: the newest verified snapshot's RBRTE entry, judged by fuels_view._state_of
    against the committed fuels source record. Returns the part, its values by day (only when ok) and whether the
    newest snapshot came from the test fake."""
    part = {"state": "not_connected", "problem": None, "snapshot": None, "days": [], "published_on": None,
            "scope": BRENT_SCOPE}
    if snapshots is None:
        return part, {}, False
    try:
        record = fuels_sources.record_for(fuels_sources.load_sources(content)[0], BRENT_SERIES)
        loaded = fuels_snapshots.load_all(snapshots)
        latest = loaded["snapshots"][-1] if loaded["state"] == "verified" and loaded["snapshots"] else None
        entry = latest["series"].get(BRENT_SERIES) if latest else None
        judged, problem = fuels_view._state_of(loaded, record, entry,
                                               latest.get("provider") if latest else fuels_view.PROVIDER)
    except Exception as exc:  # noqa: BLE001 - Brent says it cannot be read; the rest of the reply renders
        part |= {"state": "unreadable", "problem": NOT_READ["brent"].format(error=type(exc).__name__)}
        faults["brent"].append(_fault("brent", "unreadable", FAULTS["brent"].format(label=LABELS["brent"])))
        return part, {}, False
    if loaded["state"] == "missing":
        state, problem = "never_refreshed", None
    elif loaded["state"] != "verified" or judged == "terms_changed":
        state = "unreadable"  # held, but no value is read from it (a set that does not verify, FRED, changed terms)
    else:
        state = {"verified": "ok"}.get(judged, "failed")  # refused at retrieval, or no Brent entry in the snapshot
    if latest is not None:
        part["snapshot"] = {"id": latest["snapshot_id"], "retrieved_at": latest["retrieved_at"],
                            "retrieved_on": fuels_snapshots.retrieved_on(latest)}
    part |= {"state": state, "problem": problem}
    if state in ("failed", "unreadable"):
        faults["brent"].append(_fault("brent", state, FAULTS["brent"].format(label=LABELS["brent"])))
    if state != "ok":
        return part, {}, fuels_view._made_up(latest)
    part["days"] = [{"day": day, "value": value} for day, value in entry["observations"]]
    return part, fuels_snapshots.values(entry), fuels_view._made_up(latest)


# ---------------------------------------------------------------- the case

def _exact(value: Fraction) -> str:
    try:
        return fuels_crack.exact_text(value)
    except ValueError:  # no terminating decimal: the fraction itself
        return f"{value.numerator}/{value.denominator}"


def _figure(value: Fraction, places: int) -> dict:
    return {"value": _exact(value), "shown": fuels_crack.shown(value, places)}


def _row(row: dict) -> dict:
    """A month of israel_case.months as text. Figures: dollars per barrel, shekels per dollar, Brent in shekels per
    barrel and per litre, over `days` common days. Change: Brent in shekels in percent, and its three parts (the dollar
    price, shekels per dollar, both together) in percentage points, which add exactly to it."""
    figures, change = row["figures"], row["change"]
    return {"month": row["month"], "state": row["state"], "reason": row["reason"],
            "figures": None if figures is None else {
                "days": len(figures.days), "dollar": _figure(figures.dollar, PLACES["dollar"]),
                "rate": _figure(figures.rate, PLACES["rate"]), "shekels": _figure(figures.shekels, PLACES["shekels"]),
                "per_litre": _figure(figures.per_litre, PLACES["per_litre"])},
            "change": None if change is None else {
                key: _figure(100 * change[key], PLACES["percent"]) for key in ("shekels", "dollar", "rate", "both")}}


def _not_computed(reason: str) -> dict:
    return {"state": "not_computed", "reason": reason, "definition": israel_case.DEFINITION, "cut_off": None,
            "months": [], "indexed": None, "latest": None, "ratio": None, "scope": CASE_SCOPE}


def _case(rates: dict, usd: dict[date, Fraction], brent_state: str, brent: dict[date, Fraction | None], today: date,
          faults: dict) -> dict:
    """The case from USD/ILS and Brent: every month with its state and reason, the indexed lines from the first
    computed month, the newest computed month (`latest`) and the cumulative change in shekels per dollar since the
    first computed month (`ratio`: the ratio of the indexed lines, never their gap)."""
    if rates["state"] == "not_connected":
        return _not_computed(NO_RATES)
    if rates["state"] == "unreadable":
        return _not_computed(RATES_NOT_READ)
    if not usd:
        return _not_computed(NO_RATES_HELD)
    if brent_state == "not_connected":
        return _not_computed(NO_BRENT)
    if brent_state == "never_refreshed":
        return _not_computed(NO_BRENT_HELD)
    if brent_state != "ok":
        return _not_computed(BRENT_NOT_READ)
    try:
        rows = israel_case.months(brent, usd, brent_end=max(brent, default=None), rate_end=max(usd), today=today)
        computed = [row for row in rows if row["state"] == "computed"]
        if not computed:
            return {**_not_computed(NO_MONTH), "months": [_row(row) for row in rows]}
        lines = israel_case.indexed([row["figures"] for row in computed])
        common = [day for day, value in brent.items() if value is not None and day in usd]
        ratio = 100 * (lines["rate_ratio"][-1] - 1)
        return {"state": "computed", "reason": None, "definition": israel_case.DEFINITION,
                "cut_off": max(common).isoformat(), "months": [_row(row) for row in rows],
                "indexed": {"months": lines["months"],
                            "dollar": [_figure(value, PLACES["index"]) for value in lines["dollar"]],
                            "shekels": [_figure(value, PLACES["index"]) for value in lines["shekels"]],
                            "rate_ratio": [_figure(value, PLACES["ratio"]) for value in lines["rate_ratio"]]},
                "latest": {**_row(computed[-1]), "scope": CASE_SCOPE},
                "ratio": {"since": lines["months"][0], "month": lines["months"][-1],
                          **_figure(ratio, PLACES["percent"]), "scope": CASE_SCOPE},
                "scope": CASE_SCOPE}
    except Exception as exc:  # noqa: BLE001 - the case says so; the sources it reads still render
        text = CASE_NOT_COMPUTED.format(error=type(exc).__name__)
        faults["case"].append(_fault("case", "unreadable", text))
        return _not_computed(text)
