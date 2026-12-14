"""Synthetic weekly supply data and EIA replies for the weekly import. Every value here is SYNTHETIC; no network is reached.

Used by the weekly tests, the view and API fixtures and the browser check (through the CLI at the foot). The datasets
are deterministic: Fridays from RETRIEVED_ON - 2192 days to LATEST, with plausible made-up values.
"""
from datetime import date, datetime, timedelta, timezone
from fractions import Fraction
from pathlib import Path
import argparse
import json
import math
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # run as a script: import the project from the repo root
from second_order import fuels_weekly_file, fuels_weekly_sources
from second_order.fuels_weekly_eia import HISTORY_DAYS, refresh_weekly
import fuels_fakes
from fuels_fakes import FAKE_KEY, FakeEia
from fuels_history_fakes import HISTORY_LAST_MODIFIED, slashed, synthetic_book

RETRIEVED = datetime(2026, 11, 16, 15, tzinfo=timezone.utc)
RETRIEVED_ON = date(2026, 11, 16)
LATEST = date(2026, 11, 6)
SERIES_RETRIEVED = datetime(2026, 11, 19, 15, tzinfo=timezone.utc)  # the one-series file of the mixed store
LATER_WEEK = date(2026, 11, 13)  # the week that file holds beyond LATEST
VARIANTS = ("positive", "null_latest", "gap_2023", "null_2023", "capacity_null", "capacity_later", "capacity_changed",
            "behind", "behind_null", "short", "zero", "previous_gap", "utilization_late", "utilization_late_capacity_gap",
            "utilization_late_capacity_null")
UTILIZATION_LATE = date(2025, 9, 5)  # utilization's last week in the utilization_late variants: before capacity's 52 weeks
DROP = object()  # a bend value: the week has no row at all
SERIES = fuels_weekly_sources.SERIES


def _fridays(first: date, last: date) -> list[date]:
    day = first + timedelta(days=(4 - first.weekday()) % 7)
    out = []
    while day <= last:
        out.append(day)
        day += timedelta(days=7)
    return out


def _wave(day: date, period: float) -> float:
    return math.sin(day.toordinal() / period)


def _base(weeks: list[date]) -> dict[str, dict[date, str]]:
    """Every role's value by week, as the exact decimal text; stocks are sums of their parts, the distillate flows close on the stocks, utilization is gross
    inputs over capacity to one decimal."""
    out: dict[str, dict[date, str]] = {role: {} for role in SERIES}
    stocks_before = None
    for day in weeks:
        capacity = 18000 + 20 * ((day.toordinal() // 28) % 10)
        gross = round(16000 + 450 * _wave(day, 9) + 120 * _wave(day, 3))
        crude = gross - 350 - round(40 * (1 + _wave(day, 5)))
        finished = round(95000 + 6000 * _wave(day, 17) + 300 * _wave(day, 2))
        blending = round(120000 + 8000 * _wave(day, 23) + 400 * _wave(day, 3.3))
        d_low = round(105000 + 9000 * _wave(day, 19) + 250 * _wave(day, 2.7))
        d_mid = round(4500 + 300 * _wave(day, 13))
        d_high = round(3000 + 200 * _wave(day, 11))
        rate = Fraction(gross, capacity) * 100
        stocks = d_low + d_mid + d_high
        production = round(4900 + 120 * _wave(day, 7))
        imports = round(150 + 40 * _wave(day, 5))
        exports = round(1100 + 90 * _wave(day, 11))
        change = 0 if stocks_before is None else Fraction(stocks - stocks_before, 7)
        supplied = round(production + imports - exports - change)  # each week closes within rounding
        stocks_before = stocks
        values = {"utilization": f"{round(rate, 1):.1f}", "gross_inputs": gross, "crude_input": crude,
                  "capacity": capacity, "gasoline_stocks": finished + blending, "finished_gasoline": finished,
                  "blending_components": blending, "distillate_stocks": stocks,
                  "distillate_0_15": d_low, "distillate_15_500": d_mid, "distillate_over_500": d_high, "distillate_production": production,
                  "distillate_imports": imports, "distillate_exports": exports, "distillate_supplied": supplied}
        for role, value in values.items():
            out[role][day] = str(value)
    return out


def weekly_datasets(variant: str = "positive", **bends) -> dict[str, list[tuple[date, str | None]]]:
    """Series id to its (Friday, text or None) rows, ascending. `bends` maps a role to {week: text, None or DROP}."""
    if variant not in VARIANTS:
        raise ValueError(f"unknown variant {variant!r}")
    weeks = _fridays(RETRIEVED_ON - timedelta(days=HISTORY_DAYS), LATEST)
    roles = _base(weeks)
    if variant == "null_latest":
        roles["gasoline_stocks"][LATEST] = None
    elif variant == "gap_2023":
        del roles["distillate_stocks"][date(2023, 11, 3)]
    elif variant == "null_2023":
        roles["distillate_stocks"][date(2023, 11, 3)] = None
    elif variant == "capacity_null":
        roles["capacity"][date(2026, 10, 30)] = None
    elif variant == "capacity_later":
        roles["capacity"][LATEST + timedelta(days=7)] = roles["capacity"][LATEST]
    elif variant == "capacity_changed":
        roles["capacity"][LATEST] = str(int(roles["capacity"][LATEST]) + 50)
    elif variant == "behind":
        roles["gross_inputs"] = {d: v for d, v in roles["gross_inputs"].items() if d <= date(2026, 10, 30)}
    elif variant == "behind_null":  # gross inputs end on 30 October, and EIA gave no value for that week
        roles["gross_inputs"] = {d: v for d, v in roles["gross_inputs"].items() if d <= date(2026, 10, 30)}
        roles["gross_inputs"][date(2026, 10, 30)] = None
    elif variant == "previous_gap":
        del roles["gross_inputs"][LATEST - timedelta(days=7)]
    elif variant == "short":
        roles["crude_input"] = {d: v for d, v in roles["crude_input"].items() if d >= date(2026, 8, 7)}
    elif variant == "zero":
        roles["gasoline_stocks"][LATEST] = roles["gasoline_stocks"][LATEST - timedelta(days=7)]
    elif variant.startswith("utilization_late"):  # utilization ends on 5 September 2025; capacity runs on to LATEST
        roles["utilization"] = {d: v for d, v in roles["utilization"].items() if d <= UTILIZATION_LATE}
        if variant == "utilization_late_capacity_gap":  # capacity has no row for the week before utilization's last
            del roles["capacity"][UTILIZATION_LATE - timedelta(days=7)]
        elif variant == "utilization_late_capacity_null":  # EIA gave no capacity value for utilization's last week
            roles["capacity"][UTILIZATION_LATE] = None
    for role, changes in bends.items():
        for day, value in changes.items():
            if value is DROP:
                roles[role].pop(day, None)
            else:
                roles[role][day] = value
    return {SERIES[role]: sorted(rows.items()) for role, rows in roles.items()}


def fake_eia(data, **options) -> FakeEia:
    """The EIA fake answering weekly, looking the weekly records up first."""
    record, _ = fuels_weekly_sources.load_weekly_sources()
    return FakeEia(data, sources=record, frequency="weekly", **options)


def write_weekly_snapshot(folder: Path, variant: str = "positive", retrieved: datetime = RETRIEVED,
                          series: str | None = None, bends: dict | None = None, **fake_options) -> str:
    """One SYNTHETIC weekly snapshot in `folder`: every series, or `series` alone (a fuels-weekly-snapshot-0.2 file, as
    `fuels refresh --weekly-only --series` writes); `bends` as weekly_datasets takes them. Returns its id."""
    fake = fake_eia(weekly_datasets(variant, **(bends or {})), **fake_options)
    report = refresh_weekly(folder, fuels_weekly_sources.CONTENT_DIR, FAKE_KEY, fake.client(), lambda: retrieved,
                            series=series)
    return report["snapshot_id"]


def write_mixed_store(folder: Path) -> tuple[str, str]:
    """The positive full file retrieved at RETRIEVED, then a distillate-stocks-only file retrieved at SERIES_RETRIEVED
    that also holds LATER_WEEK (LATEST's value plus 1,500). Returns (full id, one-series id)."""
    distillate = SERIES["distillate_stocks"]
    later = str(int(dict(weekly_datasets()[distillate])[LATEST]) + 1500)
    full_id = write_weekly_snapshot(folder)
    one_id = write_weekly_snapshot(folder, retrieved=SERIES_RETRIEVED, series=distillate,
                                   bends={"distillate_stocks": {LATER_WEEK: later}})
    return full_id, one_id


def write_history_store(folder: Path) -> tuple[str, str]:
    """The positive full file retrieved at RETRIEVED, then a distillate-stocks file read from EIA's history file
    (`--history-file`, fuels-weekly-snapshot-0.3) retrieved at SERIES_RETRIEVED that also holds LATER_WEEK (LATEST's
    value plus 1,500), released (as the file states) on 18 Nov 2026. Returns (full id, history id)."""
    distillate = SERIES["distillate_stocks"]
    rows = dict(weekly_datasets()[distillate])
    rows[LATER_WEEK] = str(int(rows[LATEST]) + 1500)
    full_id = write_weekly_snapshot(folder)
    history_id = write_history_snapshot(folder, SERIES_RETRIEVED, rows.items(), distillate, release="11/18/2026")
    return full_id, history_id


def write_history_snapshot(folder: Path, retrieved: datetime, rows, series: str = "WDISTUS1",
                           release: str | None = None, last_modified: str | None = HISTORY_LAST_MODIFIED) -> str:
    """One SYNTHETIC fuels-weekly-snapshot-0.3 file in `folder`, as `fuels refresh --weekly-only --series ID
    --history-file` writes it, with its kept copy in the weekly-files folder beside: a synthetic book of `rows` (Friday,
    value text, int or None) titled with the record's own description runs through the importer's checks
    (fuels_weekly_file.history_payload) and store. `release` (M/D/YYYY) defaults to the Wednesday after the last row.
    The copy's bytes are SYNTHETIC text, not a workbook. Returns the snapshot id."""
    sources, sources_sha = fuels_weekly_sources.load_weekly_sources()
    record = next(entry for entry in sources["series"] if entry["series_id"] == series)
    rows = sorted((week, None if value is None else str(value)) for week, value in rows)
    release = slashed(rows[-1][0] + timedelta(days=5)) if release is None else release
    book = synthetic_book(series, [(week, None if value is None else float(value)) for week, value in rows],
                          title="Weekly " + record["eia_description"], release=release)
    listed = [[week.isoformat(), value] for week, value in rows]
    data = b"SYNTHETIC history file " + json.dumps(listed).encode("utf-8")
    payload = fuels_weekly_file.history_payload(
        book, {"data": data, "content_type": fuels_weekly_file.EXCEL_TYPE, "last_modified": last_modified}, record,
        sources_sha, retrieved)
    return fuels_weekly_file.store(Path(folder), data, payload)[0]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Write a SYNTHETIC weekly snapshot (browser check).")
    parser.add_argument("command",
                        choices=("snapshot", "refused-snapshot", "price-file", "mixed-store", "history-store"))
    parser.add_argument("folder", type=Path)
    parser.add_argument("--variant", choices=VARIANTS, default="positive")
    parser.add_argument("--retrieved", type=datetime.fromisoformat, default=RETRIEVED)
    arguments = parser.parse_args()
    if arguments.command == "refused-snapshot":  # distillate stocks' units differ from the record: that series is refused
        print(write_weekly_snapshot(arguments.folder, arguments.variant, arguments.retrieved,
                                    rows={SERIES["distillate_stocks"]: {"units": "SYNTHETIC-DIFFERENT"}}))
    elif arguments.command == "mixed-store":  # a full file, then a newer distillate-stocks-only file
        print(" ".join(write_mixed_store(arguments.folder)))
    elif arguments.command == "history-store":  # a full file, then a newer distillate file from EIA's history file
        print(" ".join(write_history_store(arguments.folder)))
    elif arguments.command == "price-file":  # a price snapshot copied into the weekly folder
        print(fuels_fakes.write_snapshot(arguments.folder))
    else:
        print(write_weekly_snapshot(arguments.folder, arguments.variant, arguments.retrieved))
