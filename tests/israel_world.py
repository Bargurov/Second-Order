"""A SYNTHETIC world for the Israel view (israel_view): CBS folders for the three series, Bank of Israel folders for the
two representative rates and one fuels snapshot, each written through its own module with that module's fakes. No
network is reached, nothing is written under data/, and no value here is real.

- CBS (tests/cbs_fakes.py): 24 fictional index months, November 2029 to October 2031, for each of 120010, 140690 and
  110045. Months to December 2030 are on the made-up base "Average 2028" and months from January 2031 on "Average
  2030" (a base change, as CBS's January 2025 one). A second retrieval gives December 2030 on "Average 2030" as well,
  so that month is held on two bases, and gives 120010's October 2031 a changed value (a second version). 120010 holds
  one recorded release document (October 2031, dated 15 Nov 2031), invented text.
- Bank of Israel (tests/boi_fakes.py): every weekday of the fuels fake's span (1 Sep 2025 to 3 Nov 2026) except the
  SYNTHETIC closures below, for RER_USD_ILS and RER_EUR_ILS, in one answer each.
- EIA (tests/fuels_fakes.py): one snapshot of the fake's five series; the fake marks it SYNTHETIC.
- Content: the SYNTHETIC source record and case in tests/fixtures/israel-content-synthetic (obviously fictional: every
  quotation, title, publisher, reading and estimate says SYNTHETIC, every link that is not a code constant is on
  example.invalid; they pass the unchanged validators), beside CBS's committed printed calendar (exportable). No
  quotation from content/israel/private/sources.json or case.json reaches the world or the frontend fixtures.

`write_world` returns the keyword arguments israel_view.view takes for its folders, so a caller writes
`israel_view.view(**write_world(root), now=...)`. Phase B's review server reuses it.
"""
from datetime import date, datetime, timezone
import math
import os
from pathlib import Path
import shutil
import stat
import sys

HERE = Path(__file__).resolve().parent
for _path in (HERE.parent, HERE):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))
import boi_fakes  # noqa: E402
import cbs_fakes  # noqa: E402
import fuels_fakes  # noqa: E402
from second_order import boi_fx, cbs_cpi, cbs_releases, fuels_sources, israel_content, israel_sources  # noqa: E402
from second_order.cbs_cpi import Answer  # noqa: E402

STATES = ("ok", "never", "failed", "unreadable", "faults")
BRENT_STATES = ("ok", "never", "refused", "fred", "unreadable")
OLD_BASE, NEW_BASE = "Average 2028", "Average 2030"  # made-up bases; the change is at January 2031
PERIODS = tuple(f"{2029 + (10 + n) // 12:04d}-{(10 + n) % 12 + 1:02d}" for n in range(24))  # 2029-11 .. 2031-10
TWO_BASES = "2030-12"  # also given on NEW_BASE by the second retrieval
REVISED = "2031-10"  # 120010's value changes in the second retrieval
CBS_FIRST = ("2031-11-16T06:00:05+00:00", "2031-11-16T06:00:07+00:00")
CBS_SECOND = ("2031-11-20T06:00:05+00:00", "2031-11-20T06:00:07+00:00")
CBS_FAILED = ("2031-12-15T06:00:05+00:00", "2031-12-15T06:00:07+00:00")
# Each series' made-up level on the old base, its level from January 2031 on the new base, its monthly step and the
# centre of its 12-month change (tenths of a percent).
LEVELS = {120010: (104.0, 100.2, 0.2, 30), 140690: (96.0, 99.1, 0.5, 10), 110045: (105.0, 100.4, 0.2, 32)}
RELEASE = {"period": "2031-10", "number": "123/2031", "dated": date(2031, 11, 15),
           "url": "https://www.cbs.gov.il/en/mediarelease/Madad/Pages/2031/synthetic-october-2031.aspx",
           "document": b"<html>SYNTHETIC release 123/2031, invented text</html>",
           "text": "Release 123/2031. Jerusalem, November 15, 2031. The index for October 2031 (SYNTHETIC, invented).",
           "recorded_at": datetime(2031, 11, 16, 8, 0, tzinfo=timezone.utc)}

# SYNTHETIC closures: weekdays with no representative rate (the fake's stand-ins for Israeli holidays, Christmas, New
# Year's Day and Easter). Every month keeps at least ten days.
CLOSURES = frozenset({"2025-09-23", "2025-09-24", "2025-10-02", "2025-10-07", "2025-10-14", "2025-12-25",
                      "2026-01-01", "2026-04-02", "2026-04-03", "2026-04-22", "2026-05-22", "2026-09-21"})
BOI_FIRST = ("2026-11-04T13:40:00+00:00", "2026-11-04T13:40:02+00:00")
BOI_FAILED = ("2026-11-05T13:40:00+00:00", "2026-11-05T13:40:02+00:00")
RATE_LEVELS = {"RER_USD_ILS": (3.700, 0.120, 13), "RER_EUR_ILS": (4.050, 0.100, 17)}
FAILED_ANSWER = Answer(503, "text/html", b"SYNTHETIC service unavailable")
SYNTHETIC_CONTENT = HERE / "fixtures" / "israel-content-synthetic"
BRENT_REFUSED_AT = datetime(2026, 11, 7, 14, tzinfo=timezone.utc)  # later than fuels_fakes.RETRIEVED


def cpi_rows(code: int, revised: bool = False) -> list[dict]:
    """The 24 SYNTHETIC months of one series (cbs_fakes.month rows), the base change at January 2031."""
    old, new, step, centre = LEVELS[code]
    rows = []
    for n, period in enumerate(PERIODS):
        year, number = int(period[:4]), int(period[5:])
        on_new = period >= "2031-01"
        level = (new + step * (n - 14)) if on_new else (old + step * n)
        if revised and code == cbs_cpi.SERIES and period == REVISED:
            level += 0.1
        percent = ("0.2", "0.3", "-0.1", "0.4", "0.0", "0.1")[n % 6]
        tenths = centre + (n * 3) % 11 - 5
        rows.append(cbs_fakes.month(year, number, f"{level:.1f}", percent=percent,
                                    percent_year=f"{tenths / 10:.1f}", base=NEW_BASE if on_new else OLD_BASE))
    return rows


def rebased_december(code: int) -> dict:
    """December 2030 as the second retrieval gives it: on the new base, with another value (SYNTHETIC)."""
    return cbs_fakes.month(2030, 12, f"{LEVELS[code][1] - 0.2:.1f}", percent="0.1",
                           percent_year=f"{(LEVELS[code][3] - 2) / 10:.1f}", base=NEW_BASE)


def _cbs_series(root: Path, code: int, state: str) -> None:
    folder = cbs_cpi.series_folder(root, code)
    if state == "never":
        return
    first = cbs_fakes.of_series(code, *cpi_rows(code))
    cbs_cpi.refresh(folder, cbs_fakes.Network(first), cbs_fakes.clock(*CBS_FIRST), 24, series=code)
    second = [rebased_december(code) if row["year"] == 2030 and row["month"] == 12 else row
              for row in cpi_rows(code, revised=True)]
    cbs_cpi.refresh(folder, cbs_fakes.Network(cbs_fakes.of_series(code, *second)), cbs_fakes.clock(*CBS_SECOND), 24,
                    series=code)
    if state == "failed":
        cbs_cpi.refresh(folder, cbs_fakes.Network(FAILED_ANSWER), cbs_fakes.clock(*CBS_FAILED), 24, series=code)
    elif state == "unreadable":
        spoil(folder / "retrievals" / "000001.body")


def write_cbs(root: Path, state: str = "ok") -> Path:
    """The CBS root: the three series in `state` ("faults": 120010 failed after its successes, 140690 unreadable,
    110045 ok), and 120010's recorded release document whenever it holds records."""
    if state not in STATES:
        raise ValueError(f"cbs must be one of {', '.join(STATES)}")
    root.mkdir(parents=True, exist_ok=True)
    each = {120010: "failed", 140690: "unreadable", 110045: "ok"} if state == "faults" else {}
    for code in cbs_cpi.SERIES_TABLE:
        _cbs_series(root, code, each.get(code, state))
    if state != "never":
        cbs_releases.record(root, RELEASE["period"], RELEASE["number"], RELEASE["dated"], RELEASE["url"],
                            RELEASE["document"], RELEASE["text"], lambda: RELEASE["recorded_at"])
    return root


def rate_days() -> list[str]:
    """The weekdays the SYNTHETIC rates are given on: the fuels fake's span less CLOSURES."""
    return [day for day in boi_fakes.weekdays(boi_fakes.FIRST.isoformat(), boi_fakes.LAST.isoformat())
            if day not in CLOSURES]


def rate_value(series: str, day: str) -> str:
    level, swing, period = RATE_LEVELS[series]
    return f"{level + swing * math.sin(date.fromisoformat(day).toordinal() / period):.3f}"


def _boi_series(root: Path, series: str, state: str) -> None:
    folder = boi_fx.series_folder(root, series)
    if state == "never":
        return
    days = rate_days()
    body = boi_fakes.answer(*(boi_fakes.rate(day, rate_value(series, day), series) for day in days))
    boi_fx.refresh(folder, boi_fakes.Network(body), boi_fakes.clock(*BOI_FIRST), len(days), series=series)
    if state == "failed":
        boi_fx.refresh(folder, boi_fakes.Network(FAILED_ANSWER), boi_fakes.clock(*BOI_FAILED), len(days),
                       series=series)
    elif state == "unreadable":
        spoil(folder / "retrievals" / "000001.body")


def write_boi(root: Path, state: str = "ok") -> Path:
    """The BoI root: both series in `state` ("faults": RER_USD_ILS failed after its success, RER_EUR_ILS
    unreadable)."""
    if state not in STATES:
        raise ValueError(f"boi must be one of {', '.join(STATES)}")
    root.mkdir(parents=True, exist_ok=True)
    each = {"RER_USD_ILS": "failed", "RER_EUR_ILS": "unreadable"} if state == "faults" else {}
    for series in boi_fx.SERIES:
        _boi_series(root, series, each.get(series, state))
    return root


def write_brent(folder: Path, state: str = "ok") -> Path:
    """The fuels snapshots folder: "ok" one SYNTHETIC EIA snapshot; "never" none; "refused" a later snapshot whose
    Brent was refused at retrieval; "fred" only a FRED-era snapshot; "unreadable" a snapshot that no longer matches its
    hash."""
    if state not in BRENT_STATES:
        raise ValueError(f"brent must be one of {', '.join(BRENT_STATES)}")
    folder.mkdir(parents=True, exist_ok=True)
    if state == "fred":
        fuels_fakes.write_fred_snapshot(folder)
    elif state != "never":
        snapshot_id = fuels_fakes.write_snapshot(folder)
        if state == "refused":
            fuels_fakes.write_snapshot(folder, retrieved=BRENT_REFUSED_AT, rows={"RBRTE": {"units": "$/GAL"}})
        elif state == "unreadable":
            spoil(folder / f"{snapshot_id}.json")
    return folder


def write_content(folder: Path) -> Path:
    """The world's Israel content folder: the SYNTHETIC source record and case, and CBS's committed printed calendar."""
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "private").mkdir(exist_ok=True)
    for name in (israel_sources.SOURCES_FILE, israel_content.CASE_FILE):
        shutil.copyfile(SYNTHETIC_CONTENT / name, folder / name)
    shutil.copyfile(israel_sources.CONTENT_DIR / israel_sources.CALENDAR_FILE, folder / israel_sources.CALENDAR_FILE)
    return folder


def spoil(path: Path) -> None:
    """Change a held file's bytes (write_once leaves it read-only), so its record or hash no longer verifies."""
    os.chmod(path, stat.S_IREAD | stat.S_IWRITE)
    path.write_bytes(path.read_bytes() + b" ")


def write_world(root: Path, *, with_boi: bool = True, cbs: str = "ok", boi: str = "ok", brent: str = "ok") -> dict:
    """The world's folders under `root`, as israel_view.view's keyword arguments (without `now`): CBS in `cbs`, the Bank
    of Israel in `boi` (no BoI root at all without `with_boi`), the fuels snapshots in `brent`, the committed fuels
    sources and the world's SYNTHETIC Israel content (write_content)."""
    root = Path(root)
    return {"cbs_root": write_cbs(root / "cbs", cbs),
            "boi_root": write_boi(root / "boi" / "fx", boi) if with_boi else None,
            "fuels_content": fuels_sources.CONTENT_DIR,
            "fuels_snapshots": write_brent(root / "fuels-snapshots", brent),
            "content": write_content(root / "content-israel")}
