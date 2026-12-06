"""FOMC surprise / KRE follow-up: windows, weekday matching and the gate comparison.

Reuses the published Mission I pipeline (i1 frame, i2a substrate, i2b mid-rank
percentile). Two KRE windows per FOMC decision are used:

* inherited window: the published 1d window, anchor close to the next close;
* primary window: previous session close to decision-day close, which equals an
  i2a 1d raw-return record anchored on the session before the decision date.

All statements here are descriptive. The verification gate checks that the
price cache plus the unchanged v1 code reproduce the published numbers.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Mapping, Sequence

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts import i1_candidate_universe as i1  # noqa: E402
from scripts import i2a_response_substrate as i2a  # noqa: E402
from scripts import i2b_memp_primary as i2b  # noqa: E402
from scripts import if1_surprise_source as src  # noqa: E402

PUBLISHED_PATH = ROOT / "stats" / "I2B_MEMP_PRIMARY_COMPARISON.md"
CACHE_SHA256 = "a5bb09f87fa6566588baa6638119ce7b0b349d02143c72415b49d426b14c2754"
PIN_JOINT, PIN_ERA = 2385, 2011
FOMC_1D_N = 1816
FOMC_1D_PER_YEAR = {2018: 227, 2019: 228, 2020: 226, 2021: 228,
                    2022: 227, 2023: 226, 2024: 228, 2025: 226}
FOMC_1D_BLOCKS = 927
PUBLISHED_MEMP = "0.674559"
PUBLISHED_SIGNED_MEDIAN = "0.339207"
YEARS = tuple(range(2018, 2026))  # coverage report rows-per-year only; not if1_stats.YEARS

_ROW = re.compile(
    r"^\|\s*FOMC\s*\|\s*(fomc-policy-decision-(\d{4}-\d{2}-\d{2}))\s*\|\s*(\d{4}-\d{2}-\d{2})\s*"
    r"\|\s*1d\s*\|\s*raw_return\s*\|\s*(-?\d+\.\d+)\s*\|\s*(-?\d+\.\d+)\s*\|\s*(-?\d+\.\d+)\s*\|\s*$")


def parse_published_fomc_1d_raw(path=PUBLISHED_PATH) -> list[dict]:
    """Per-event rows (FOMC, 1d, raw return) of the published I2B table, values as printed."""
    out = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        m = _ROW.match(line.strip())
        if m:
            out.append({"identity": m.group(1), "decision_date": m.group(2),
                        "anchor_session": m.group(3), "response": m.group(4),
                        "abs_pct": m.group(5), "signed_pct": m.group(6)})
    return out


def primary_items(decisions: Sequence[Mapping], frame: Sequence[str]):
    """Attempt items for the primary window: the anchor is the session before the decision date.

    Decisions whose date is not a joint session map to "P1" (no session of their own).
    """
    pos = {d: i for i, d in enumerate(frame)}
    items, p1 = [], {}
    for d in decisions:
        i = pos.get(d["decision_date"])
        if i is None or i == 0:
            p1[d["identity"]] = "P1"
            continue
        prev = frame[i - 1]
        items.append(i2a.AttemptItem(d["identity"], prev, prev, (1,)))
    return items, p1


def ending_session(frame: Sequence[str], anchor: str) -> str:
    """The session after the anchor; raises if the anchor is absent or last."""
    try:
        i = list(frame).index(anchor)
    except ValueError:
        raise ValueError(f"anchor not in frame: {anchor}") from None
    if i + 1 >= len(frame):
        raise ValueError(f"anchor is the last session: {anchor}")
    return frame[i + 1]


def weekday_matched_pct(y: float, reference: Sequence[tuple[str, float]], end_date: str) -> float:
    """Mid-rank percentile (0-100) of |y| among reference returns ending on the same weekday."""
    wd = date.fromisoformat(end_date).weekday()
    values = [v for d, v in reference if date.fromisoformat(d).weekday() == wd]
    if not values:
        raise ValueError(f"no reference interval ends on weekday {wd} (end date {end_date})")
    return i2b.mid_rank_percentile(y, values, absolute=True) * 100


def compare_published(reproduced: Mapping[str, Mapping[str, float]],
                      published: Sequence[dict]) -> list[str]:
    """Mismatch descriptions between reproduced values and published strings (6 dp)."""
    out = []
    for p in published:
        got = reproduced.get(p["identity"])
        if got is None:
            out.append(f"{p['identity']}: not reproduced")
            continue
        for key in ("response", "abs_pct", "signed_pct"):
            g = f"{got[key]:.6f}"
            if g != p[key]:
                out.append(f"{p['identity']} {key}: reproduced {g}, published {p[key]}")
    return out


def _median(xs):
    import statistics
    return statistics.median(xs)


def _check_cache(db_path):
    sha = src.sha256_file(db_path)
    return sha == CACHE_SHA256, sha


def _check_pins(db_path):
    frame = i1.adjusted_joint_frame(i1.FOMC_SPEC, db_path)
    n_era = len(i1.era_indices(frame))
    try:
        i1.verify_pins(len(frame), n_era)
    except Exception as e:  # recorded as a failed check
        return False, str(e)
    return True, f"{len(frame)} joint, {n_era} era"


def _check_reference(db_path):
    lane = i1.build_universe(db_path)["FOMC"]
    cell = lane.cells[1]
    per_year = dict(sorted(Counter(int(lane.joint_sessions[i][:4])
                                   for i in cell.candidate_indices).items()))
    blocks = len(i1.canonical_non_overlapping_windows(cell.candidate_indices, 1))
    ok = (cell.final_count == FOMC_1D_N and per_year == FOMC_1D_PER_YEAR
          and blocks == FOMC_1D_BLOCKS)
    return ok, f"N={cell.final_count}, per_year={per_year}, blocks={blocks}"


def _i2b_repro(substrate, published):
    recs = [r for r in substrate["records"] if r["family"] == "FOMC" and r["horizon"] == 1
            and r["metric"] == "raw_return" and r["status"] == "available"]
    events = {r["identity"]: r for r in recs if r["membership"] == "event"}
    ref = [r["value"] for r in recs if r["membership"] == "reference"]
    repro = {}
    for ident, r in events.items():
        v = r["value"]
        repro[ident] = {"response": v,
                        "abs_pct": i2b.mid_rank_percentile(v, ref, absolute=True),
                        "signed_pct": i2b.mid_rank_percentile(v, ref, absolute=False)}
    problems = compare_published(repro, published)
    if len(published) != 65:
        problems.append(f"{len(published)} published rows, expected 65")
    if len(repro) != 65:
        problems.append(f"{len(repro)} reproduced events, expected 65")
    if repro:
        m_abs = f"{_median([x['abs_pct'] for x in repro.values()]):.6f}"
        m_sig = f"{_median([x['signed_pct'] for x in repro.values()]):.6f}"
        if m_abs != PUBLISHED_MEMP:
            problems.append(f"MEMP {m_abs}, expected {PUBLISHED_MEMP}")
        if m_sig != PUBLISHED_SIGNED_MEDIAN:
            problems.append(f"signed median {m_sig}, expected {PUBLISHED_SIGNED_MEDIAN}")
    return problems


def run_gate(db_path) -> dict:
    """Verification gate; each check is independent and a failure never stops the others."""
    checks = []

    def record(name, fn):
        try:
            ok, detail = fn()
        except Exception as e:
            ok, detail = False, f"{type(e).__name__}: {e}"
        checks.append((name, bool(ok), detail))

    record("cache_sha256", lambda: _check_cache(db_path))
    record("pins_2385_2011", lambda: _check_pins(db_path))
    record("fomc_1d_reference", lambda: _check_reference(db_path))

    events, reference = {}, []
    state = {}

    def i2b_check():
        published = parse_published_fomc_1d_raw()
        sub = i2a.build_substrate(db_path)
        state["sub"] = sub
        problems = _i2b_repro(sub, published)
        return (not problems), ("65 rows, MEMP and signed median reproduced" if not problems
                                else "; ".join(problems[:5]) + f" ({len(problems)} problems)")

    record("i2b_reproduction", i2b_check)

    if "sub" in state:
        try:
            frame = i1.adjusted_joint_frame(i1.FOMC_SPEC, db_path)
            recs = [r for r in state["sub"]["records"] if r["family"] == "FOMC"
                    and r["horizon"] == 1 and r["metric"] == "raw_return"
                    and r["status"] == "available"]
            for r in recs:
                end = ending_session(frame, r["anchor_session"])
                if r["membership"] == "event":
                    events[r["identity"]] = {
                        "decision_date": "-".join(r["identity"].split("-")[-3:]),
                        "anchor_session": r["anchor_session"], "end_session": end,
                        "response": r["value"]}
                else:
                    reference.append((r["anchor_session"], end, r["value"]))
        except Exception as e:
            events, reference = {}, []
            checks.append(("assemble_events_reference", False, f"{type(e).__name__}: {e}"))
    return {"passed": all(ok for _, ok, _ in checks), "checks": checks,
            "events": events, "reference": reference}


def _coverage(path, sheet, date_header, raw_header, orth_header) -> dict:
    """Date-coverage report: counts and date lists only, never a surprise value."""
    decisions = [d["decision_date"] for d in parse_published_fomc_1d_raw()]
    sur = src.load_surprises(path, sheet=sheet, date_header=date_header,
                             raw_header=raw_header, orth_header=orth_header,
                             decision_dates=decisions)
    dates = sorted(sur)
    per_year = Counter(int(d[:4]) for d in dates)
    rep = {"sha256": src.sha256_file(path), "rows": len(dates),
           "skipped_rows": src.count_skipped_rows(path, sheet=sheet, date_header=date_header),
           "first_date": dates[0] if dates else None, "last_date": dates[-1] if dates else None,
           "rows_per_year": {str(y): per_year.get(y, 0) for y in YEARS},
           "years_missing": [str(y) for y in YEARS if per_year.get(y, 0) == 0],
           "duplicate_dates_outside_decisions": sorted(
               set(src.duplicate_dates(path, sheet=sheet, date_header=date_header))
               - set(decisions))}
    for measure in ("raw", "orth"):
        m = src.match(decisions, sur, measure)
        rep[measure] = {"present_nonempty": sum(1 for v, _ in m.values() if v is not None),
                        "S1": sorted(d for d, (_, r) in m.items() if r == "S1"),
                        "S2": sorted(d for d, (_, r) in m.items() if r == "S2")}
    return rep


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--describe", metavar="PATH")
    ap.add_argument("--coverage", metavar="PATH")
    ap.add_argument("--sheet", default=src.SHEET)
    ap.add_argument("--date-header", default=src.DATE_HEADER)
    ap.add_argument("--raw-header", default=src.RAW_HEADER)
    ap.add_argument("--orth-header", default=src.ORTH_HEADER)
    ap.add_argument("--gate", action="store_true")
    ap.add_argument("--db")
    a = ap.parse_args(argv)
    if a.describe:
        print(json.dumps(src.describe_workbook(a.describe), indent=2))
        return 0
    if a.coverage:
        if not all((a.sheet, a.date_header, a.raw_header, a.orth_header)):
            ap.error("--coverage needs --sheet, --date-header, --raw-header, --orth-header")
        print(json.dumps(_coverage(a.coverage, a.sheet, a.date_header, a.raw_header,
                                   a.orth_header), indent=2))
        return 0
    if a.gate:
        res = run_gate(Path(a.db) if a.db else i1.default_db_path())
        for name, ok, detail in res["checks"]:
            print(f"{'OK  ' if ok else 'FAIL'} {name}: {detail}")
        print("PASSED" if res["passed"] else "FAILED")
        return 0 if res["passed"] else 1
    ap.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
