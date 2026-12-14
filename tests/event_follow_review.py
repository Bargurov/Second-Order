"""The review world of tests/review_browser_server.py --event-follow synthetic, for the event follow-up browser check
(frontend/tests/browser/event-follow-check.mjs). Not a test module; every file is SYNTHETIC and written below the root
it is given, never into a data/ folder.

In place: the Events home's event (manual_event_fakes.write_home_event over the home's inbox and the fuels snapshots
the server reads) with version 1 only; the newer price snapshot version 2 cites is held from the start, as a refresh
before a new version leaves it. Staged below root/staged/, for the check to move in at its marked points (the server
reads them on its next request):
- v2/: the event's index.json with versions 1 and 2, and v2.json, as write_home_event writes them;
- same-data/fuels-snapshots/ and same-data/fuels-weekly/: an identical refresh, the price snapshot version 2 cites and
  the weekly snapshot, retrieved again one day later: new snapshot ids, the same observations;
- v3/: index.json with versions 1 to 3, and v3.json: version 2 with one possible explanation added, its only change.
  An explanation is wording, which no reason counts (spec section 6), so version 3 has no update;
- uncited/fuels-snapshots/ and uncited/fuels-weekly/: series the event does not cite, a day or a week later. The price
  snapshot version 2 cites, written again (event_follow_replay.written_again) retrieved 18 Nov at 09:00 UTC, after the
  identical refresh and before the server's clock, with one more weekday of every price but diesel (Brent, WTI,
  gasoline and Henry Hub; the event cites diesel alone); and the weekly snapshot, retrieved 17 Nov at 18:00 UTC, with
  one more week of crude oil input (the event cites distillate stocks and gross inputs). Each added value repeats the
  series' last one.
"""
from datetime import timedelta
import json
from pathlib import Path
import shutil

import event_follow_replay
import fuels_fakes
import fuels_weekly_fakes
import manual_event_fakes
from second_order import fuels_sources, manual_events

STAGED = "staged"
EVENT = manual_event_fakes.HOME_EVENT
EXPLANATION = "SYNTHETIC: high runs may reflect refiners favouring diesel yields"
STATED = "refinery runs stay high"  # The core report of 10 Nov holds these words, as its reported claim does.
UNCITED_PRICES = tuple(series for series in fuels_fakes.SERIES_OF.values() if series != manual_event_fakes.DIESEL)
UNCITED_WEEKLY = fuels_weekly_fakes.SERIES["crude_input"]
UNCITED_LATER = timedelta(days=1, hours=3)  # After the cited snapshots: 18 Nov 09:00 and 17 Nov 18:00 UTC.


def _folders(root: Path, events: Path) -> manual_events.Folders:
    return manual_events.Folders(events=events, inbox=root / "event-inbox", fuels_content=fuels_sources.CONTENT_DIR,
                                 fuels_snapshots=root / "fuels-snapshots", fuels_weekly=root / "fuels-weekly")


def _keep(folder: Path, names: tuple[str, ...], into: Path) -> None:
    into.mkdir(parents=True)
    for name in names:
        shutil.move(folder / name, into / name)


def write(root: Path, earlier: str, weekly: str) -> dict:
    """The world described in the module docstring, over the home's inbox (root/event-inbox), the --fuels snapshot
    ``earlier`` and the --fuels-weekly snapshot ``weekly``. Returns the staged refresh's snapshot ids, and the uncited
    ones under "uncited"."""
    root = Path(root)
    staged = root / STAGED
    events = root / "manual-events"
    home = dict(weekly=weekly, wto=True)
    later = manual_event_fakes.write_home_event(events, root / "event-inbox", root / "fuels-snapshots", earlier,
                                                versions=1, **home)
    uncited = {"price": event_follow_replay.written_again(
        root / "fuels-snapshots" / f"{later}.json", staged / "uncited" / "fuels-snapshots", UNCITED_LATER,
        UNCITED_PRICES)["again"], "weekly": event_follow_replay.written_again(
        root / "fuels-weekly" / f"{weekly}.json", staged / "uncited" / "fuels-weekly", UNCITED_LATER,
        (UNCITED_WEEKLY,))["again"]}
    whole = staged / "whole"  # Scratch: the same event with both versions, of which version 2 is kept.
    manual_event_fakes.write_home_event(whole, root / "event-inbox", root / "fuels-snapshots", earlier, **home)
    written = whole / EVENT
    assert (written / "v1.json").read_bytes() == (events / EVENT / "v1.json").read_bytes()
    _keep(written, ("index.json", "v2.json"), staged / "v2")
    same = staged / "same-data"
    price = fuels_fakes.write_snapshot(same / "fuels-snapshots",
                                       retrieved=manual_event_fakes.HOME_RETRIEVED + timedelta(days=1))
    week = fuels_weekly_fakes.write_weekly_snapshot(same / "fuels-weekly",
                                                    retrieved=fuels_weekly_fakes.RETRIEVED + timedelta(days=1))
    record = json.loads((staged / "v2" / "v2.json").read_bytes().decode("utf-8"))
    record["version"], record["previous_version"] = 3, 2
    record["explanations"] = [{"text": EXPLANATION,
                               "stated_by": [{"member": record["anchor"]["member"], "quote": STATED}]}]
    shutil.copyfile(staged / "v2" / "index.json", written / "index.json")
    manual_event_fakes.write_event_version(_folders(root, whole), EVENT, 3, record)
    _keep(written, ("index.json", "v3.json"), staged / "v3")
    shutil.rmtree(whole)
    return {"price": price, "weekly": week, "uncited": uncited}
