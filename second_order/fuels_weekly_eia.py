"""The weekly supply import (fuels-eia-weekly-0.1): with fuels_eia, the only fuels code that touches the network.

It reads the fifteen weekly series of the committed weekly source record through fuels_eia's collector (frequency
weekly, Friday week-ending periods only) over the window RETRIEVED_ON - 2192 days to RETRIEVED_ON (New York date), and
appends one hash-named snapshot to the weekly folder. A series that does not come back whole is recorded refused with
its reason and no observations; the others are kept. A key in a reply outside request.params, or HTTP 401, 403, 429 or
5xx, aborts with nothing written. The report holds identities, dates, states and counts, never a value. The reader and
the folder helper are in fuels_weekly_snapshots, which imports no network module.

With `series` (`fuels refresh --weekly-only --series ID`) it reads that one series of the record the same way, over the
same window, and appends a fuels-weekly-snapshot-0.2 file whose `series_requested` names it: the file speaks for that
series alone, and every other series keeps the file it was read from. Without `series` the file is as before (0.1).
"""
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx

from . import fuels_eia, fuels_snapshots, fuels_weekly_sources
from .data import ny_date
from .fred import ImportRefused  # the shared refusal the CLI prints as "Failed: ..."
from .fuels_weekly_snapshots import SERIES_SNAPSHOT_VERSION, SNAPSHOT_VERSION
from .schema import utc

ADAPTER_VERSION = "fuels-eia-weekly-0.1"
HISTORY_DAYS = 2192  # six years: the five reference weeks of the range, and the week five years back
SEMANTICS = {
    "week_ending": "the Friday a weekly figure ends on, as EIA's weekly period states it",
    "eia_publication_date": ("publication date not known: EIA's API does not give it, so it is stored as unknown and "
                             "never inferred from the week or the retrieval"),
    "retrieved_at": "our clock after the last reply arrived; shows possession, not first public availability",
    "history": ("the values EIA's file held when retrieved; not a record of what was known in the weeks they "
                "describe, since EIA may revise a value after it first publishes it"),
}


def refresh_weekly(folder: Path, content: Path, api_key: str, client: httpx.Client | None = None,
                   clock=lambda: datetime.now(timezone.utc), series: str | None = None) -> dict:
    """Fetch the fifteen weekly series, or `series` alone, and append one snapshot to `folder`. Returns no values."""
    if not api_key:
        raise ImportRefused("EIA_API_KEY is not set; only the refresh command reads it")
    sources, sources_sha = fuels_weekly_sources.load_weekly_sources(content)
    records = sources["series"]
    if series is not None:
        records = [record for record in records if record["series_id"] == series]
        if not records:
            raise ImportRefused(f"{series} is not a weekly series of the record")
    retrieved_on = ny_date(utc(clock()))
    start = retrieved_on - timedelta(days=HISTORY_DAYS)
    own_client = client is None
    client = client or httpx.Client(timeout=30.0)
    requests = fuels_eia.Requests(client, api_key)
    try:
        entries = fuels_eia.collect(requests, records, start, retrieved_on, "weekly")
    finally:
        if own_client:
            client.close()
    retrieved_at = utc(clock()).isoformat()
    payload = {"snapshot_version": SNAPSHOT_VERSION if series is None else SERIES_SNAPSHOT_VERSION,
               "adapter_version": ADAPTER_VERSION, "provider": "eia",
               "semantics": SEMANTICS, "retrieved_on": retrieved_on.isoformat(),
               "observation_start": start.isoformat(), "observation_end": retrieved_on.isoformat(),
               "retrieved_at": retrieved_at, "sources_sha256": sources_sha,
               "request": {"endpoint": fuels_eia.EIA_API, "frequency": "weekly", "data": ["value"],
                           "sort": "period ascending", "page_rows": fuels_eia.PAGE_ROWS},
               "series": entries, **({} if series is None else {"series_requested": [series]})}
    snapshot_id, created = fuels_snapshots.write(folder, payload)
    summary = {}
    for series_id, entry in entries.items():
        obs = entry["observations"]
        summary[series_id] = {"state": entry["state"], "problem": entry["problem"], "rows": len(obs),
                              "first_week": obs[0][0] if obs else None, "last_week": obs[-1][0] if obs else None}
    return {"snapshot_id": snapshot_id, "created": created, "retrieved_on": retrieved_on.isoformat(),
            "retrieved_at": retrieved_at, "requests": requests.count, "series": summary,
            **({} if series is None else {"series_requested": [series]})}
