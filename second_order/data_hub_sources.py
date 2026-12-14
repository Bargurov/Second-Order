"""The Data Hub's source readers: each turns a family's stored files into vintages (data_hub_series' shape).

Reads only: files are opened through the existing, verifying loaders (fuels_snapshots, fuels_weekly_snapshots), never
by path here, and nothing is fetched or written. The Hub holds no series id of its own: ids come from the catalog.
Design: docs/superpowers/specs/2026-12-13-economic-data-hub-design.md (private; not in the public repository),
sections 5.2 and 5.2a.

Times stay apart. `retrieved_at` is copied as the file stores it. `published` is set only from a statement inside the
provider's own file (the release date of an EIA history file). `server_last_modified` is the file's kept Last-Modified
header, verbatim; it never fills `published`.

A stored EIA vintage whose stored terms differ from today's committed record (fuels_view._state_of's own comparison) is
flagged `terms_changed` and keeps its values as held: the Hub shows what was held when. When the committed record cannot
be read (its loader refuses it), neither terms nor permission can be checked, so every stored vintage of the family is
withheld: state "unverifiable", no value, its problem naming the record file and quoting the loader's sentence (the
loader's sentence alone stays in extras["record_problem"]). A refused vintage keeps its own problem, and its
`record_changed` is never guessed. A reader that holds evidence but no usable vintage names its reason in
extras["source_state"] (here: price files of another provider only, "terms_changed" with fuels_view.OLD_PROVIDER, the
Fuels page's state and words).
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from . import data_hub_series, fuels_round_held, fuels_view, fuels_snapshots, fuels_sources, fuels_weekly_snapshots
from . import fuels_weekly_sources

HISTORY_BASIS = "the release date EIA's history file states for its newest week"
NOT_HELD_PRICES = fuels_snapshots.MISSING
NOT_HELD_WEEKLY = fuels_weekly_snapshots.NO_FILE_FOR_SERIES
TERMS_CHANGED = fuels_view.TERMS_CHANGED  # the Fuels pages' sentence for a file taken under other committed terms
UNREADABLE_RECORD = ("The committed source record content/fuels/{name} cannot be read, so the held values cannot be "
                     "checked against it and are not shown: {problem}")


@dataclass(frozen=True)
class Folders:
    """The folders the Hub reads. A field a reader does not use stays unused; None means the folder is absent."""
    fuels_content: Path
    fuels_snapshots: Path | None
    fuels_weekly: Path | None
    market: Path
    store: Path | None
    cbs: Path | None


def _result(state: str, problem: str | None, vintages: list[dict] | None = None, first_held: dict | None = None,
            extras: dict | None = None) -> dict:
    return {"state": state, "problem": problem, "vintages": vintages or [], "first_held": first_held or {},
            "extras": extras or {}}


def _store_problem(loaded: dict, not_held: str) -> dict | None:
    """The reply for a store that is missing or does not verify; None when it verifies."""
    if loaded["state"] == "verified":
        return None
    if loaded["state"] == "missing":
        return _result("not_held", loaded["problem"] or not_held)
    return _result("unverifiable", loaded["problem"])


def _record(loader, folder: Path, series_id: str) -> tuple[dict | None, str | None]:
    """Today's source record of the series (None when the series has left it), and the loader's own refusal sentence
    when the record cannot be read (then the record is None too)."""
    try:
        sources, _ = loader(folder)
    except fuels_sources.FuelsRefused as refusal:
        return None, str(refusal)
    return next((item for item in sources["series"] if item["series_id"] == series_id), None), None


def _record_changed(entry: dict, record: dict | None, readable: bool) -> bool:
    """A series that left a readable record, or whose description or units differ, has a changed record. An unreadable
    record is reported apart (extras["record_problem"]), not guessed at here."""
    if not readable:
        return False
    terms = entry.get("terms")
    if record is None or not isinstance(terms, dict):
        return True
    return any(terms.get(field) != record.get(field) for field in ("eia_description", "eia_units"))


def _withheld(name: str, record_problem: str | None) -> str | None:
    """The problem of every stored vintage when the committed record `name` cannot be read, else None."""
    return None if record_problem is None else UNREADABLE_RECORD.format(name=name, problem=record_problem)


def _vintage(snapshot: dict, entry: dict, record: dict | None, withheld: str | None) -> dict:
    """One file's entry as a vintage; with `withheld` (the record cannot be read) a stored entry is unverifiable and
    carries no value."""
    stored, readable = entry.get("state") == "stored", withheld is None
    history = fuels_weekly_snapshots.source_file(snapshot)
    return {
        "vintage_id": snapshot["snapshot_id"],
        "kind": "snapshot" if history is None else "history_file",
        "source": None,  # a weekly reader names it
        "retrieved_at": snapshot["retrieved_at"],
        "published": None if history is None else history["release_date"],
        "published_basis": None if history is None or history["release_date"] is None else HISTORY_BASIS,
        "server_last_modified": None if history is None else history["last_modified"],
        "provider_prepared": None,
        "window": [snapshot["observation_start"], snapshot["observation_end"]],
        "state": "refused" if not stored else "stored" if readable else "unverifiable",
        "problem": entry.get("problem") if not stored else withheld,
        "record_changed": (not stored) and _record_changed(entry, record, readable),
        # fuels_view._state_of's comparison; an unreadable record is reported apart, never guessed at
        "terms_changed": stored and readable and entry.get("terms") != record,
        "observations": [[period, value] for period, value in entry["observations"]] if stored and readable else [],
    }


def _eia_prices(family: dict, series: dict, folders: Folders) -> dict:
    loaded = fuels_snapshots.load_all(folders.fuels_snapshots)
    failure = _store_problem(loaded, NOT_HELD_PRICES)
    if failure is not None:
        return failure
    record, record_problem = _record(fuels_sources.load_sources, folders.fuels_content, series["source_id"])
    withheld = _withheld(fuels_sources.SOURCES_FILE, record_problem)
    vintages, not_read = [], []
    for snapshot in loaded["snapshots"]:
        if snapshot.get("provider") != fuels_view.PROVIDER:  # the Fuels page's own words: it no longer reads these
            not_read.append({"snapshot_id": snapshot["snapshot_id"], "provider": snapshot.get("provider"),
                             "reason": fuels_view.OLD_PROVIDER})
            continue
        entry = (snapshot.get("series") or {}).get(series["source_id"])
        if entry is not None:
            vintages.append(_vintage(snapshot, entry, record, withheld))
    extras = {**({"record_problem": record_problem} if record_problem else {}),
              **({"not_read": not_read} if not_read else {})}
    if not vintages and not_read:  # the Fuels page's own state and sentence for these files
        return _result("not_held", fuels_view.OLD_PROVIDER, extras={**extras, "source_state": "terms_changed"})
    if not vintages:
        return _result("not_held", NOT_HELD_PRICES, extras=extras)
    return _result("ok", None, vintages, data_hub_series.first_held(vintages), extras)


def _eia_weekly(family: dict, series: dict, folders: Folders) -> dict:
    loaded = fuels_weekly_snapshots.load_weekly(folders.fuels_weekly)
    failure = _store_problem(loaded, NOT_HELD_WEEKLY)
    if failure is not None:
        return failure
    series_id = series["source_id"]
    record, record_problem = _record(fuels_weekly_sources.load_weekly_sources, folders.fuels_content, series_id)
    extras = {"record_problem": record_problem} if record_problem else {}
    withheld = _withheld(fuels_weekly_sources.WEEKLY_FILE, record_problem)
    vintages = []
    for snapshot in loaded["snapshots"]:
        asked = fuels_weekly_snapshots.requested(snapshot)
        entry = (snapshot.get("series") or {}).get(series_id)
        if (asked is not None and series_id not in asked) or not isinstance(entry, dict):
            continue
        vintage = _vintage(snapshot, entry, record, withheld)
        vintage["source"] = "history_file" if vintage["kind"] == "history_file" else "api"
        vintages.append(vintage)
    if not vintages:
        return _result("not_held", NOT_HELD_WEEKLY, extras=extras)
    first = {} if withheld else fuels_round_held.first_loaded(loaded, series_id)  # nothing verified is first held
    return _result("ok", None, vintages, first, extras)


def _h15(family: dict, series: dict, folders: Folders) -> dict:
    from . import data_hub_rates  # imported here: data_hub_rates and data_hub_cbs import this module's helpers
    return data_hub_rates.h15_series(folders, series["source_id"])


def _store_snapshots(family: dict, series: dict, folders: Folders) -> dict:
    from . import data_hub_rates
    return data_hub_rates.fred_series(folders, series["source_id"])


def _cbs(family: dict, series: dict, folders: Folders, *, now: datetime | None = None) -> dict:
    from . import data_hub_cbs
    return data_hub_cbs.cbs_series(folders.cbs, int(series["source_id"]), now=now)


READERS = {"eia-prices": _eia_prices, "eia-weekly": _eia_weekly, "h15-package": _h15,
           "store-snapshots": _store_snapshots, "cbs-cpi": _cbs}


def read_series(family: dict, series: dict, folders: Folders, *, now: datetime | None = None) -> dict:
    """One series as `{"state": "ok" | "unverifiable" | "not_held", "problem", "vintages", "first_held", "extras"}`."""
    try:
        reader = READERS[family["reader"]]
    except KeyError:
        raise ValueError(f"No reader named {family['reader']!r}.") from None
    if reader is _cbs:
        return reader(family, series, folders, now=now)
    return reader(family, series, folders)
