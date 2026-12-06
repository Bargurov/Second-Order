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
from scripts import if1_stats as st  # noqa: E402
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
WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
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


def snap_fraction(abs_pct: float) -> float:
    """A published 0-1 percentile snapped to the 1/3632 grid, on the 0-100 scale."""
    return round(float(abs_pct) * 3632) / 3632 * 100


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


def _average_rank_map(values: Mapping[str, float]) -> dict[str, float]:
    """Average rank (1 = smallest, ties share the mean rank) per key."""
    keys = sorted(values)
    ranks = st._average_ranks([values[k] for k in keys])
    return dict(zip(keys, ranks))


def _weekday_name(iso: str) -> str:
    return WEEKDAYS[date.fromisoformat(iso).weekday()]


def _build_cell(window, measure, role, decisions, matches, pct):
    abs_s, pct_w = {}, {}
    for d in decisions:
        dd = d["decision_date"]
        value, _ = matches[dd]
        p = pct.get(d["identity"])
        if int(dd[:4]) in st.YEARS and value is not None and p is not None:
            abs_s[dd] = abs(value)
            pct_w[dd] = float(p)
    years = sorted({int(k[:4]) for k in abs_s})
    stats = st.cell_stats(abs_s, pct_w) if abs_s else None
    lodo = st.leave_one_decision_out(abs_s, pct_w) if abs_s else []
    loyo = st.leave_one_year_out(abs_s, pct_w) if abs_s else []
    perm = st.permutation_count(abs_s, pct_w, stats["gap"]) if stats else None
    groups = st.tercile_groups(abs_s) if abs_s else None
    ranks = _average_rank_map(abs_s)
    if groups is None:
        group = {k: "n/a" for k in abs_s}
    else:
        bottom, top = set(groups[0]), set(groups[1])
        group = {k: "bottom" if k in bottom else "top" if k in top else "middle"
                 for k in abs_s}
    # D4: only ranks and groups leave this function; |surprise| stays local.
    return {"window": window, "measure": measure, "role": role, "n": len(abs_s),
            "years_present": years, "stats": stats, "lodo": lodo, "loyo": loyo,
            "perm_count": perm,
            "perm_rate": None if perm is None else perm / st.N_PERMUTATIONS,
            "labels": st.classify(stats, lodo + loyo, years_present=set(years)) if stats
            else st.classify({"n": 0}, [], years_present=set()),
            "rank": ranks, "group": group}


def _dow_block(window, decisions, pct, pct_weekday, end_session, raw_cell, ref_counts):
    ids = [d for d in decisions if pct.get(d["identity"]) is not None]

    def block(rows):
        full = [pct[d["identity"]] for d in rows]
        matched = [pct_weekday[d["identity"]] for d in rows]
        if not rows:
            return {"n": 0, "median_full": None, "median_matched": None, "diff": None}
        mf, mm = float(_median(full)), float(_median(matched))
        return {"n": len(rows), "median_full": mf, "median_matched": mm, "diff": mm - mf}

    usable = set(raw_cell["rank"])
    study = [d for d in ids if d["decision_date"] in usable]
    ends = {d["identity"]: end_session[d["identity"]] for d in ids}
    common = Counter(_weekday_name(e) for e in ends.values()).most_common(1)
    mode = common[0][0] if common else None
    off = [(d["decision_date"], ends[d["identity"]], _weekday_name(ends[d["identity"]]))
           for d in ids if _weekday_name(ends[d["identity"]]) != mode]
    return {"applicable": True, "reference_counts": ref_counts, "all": block(ids),
            "study": block(study), "common_weekday": mode, "off_weekday": off}


def assemble_results(*, decisions, pct, pct_weekday, end_session, kre_missing,
                     surprises, gate_passed, gate_checks, reference_ends,
                     source_sha256, cache_sha256, duplicates_outside) -> dict:
    """Pure assembly of cells, matching tables and day-of-week blocks (no I/O)."""
    windows = ["primary", "inherited"] if gate_passed else ["inherited"]
    headline = (windows[0], "raw")
    dates = [d["decision_date"] for d in decisions]
    matches = {m: src.match(dates, surprises, m) for m in ("raw", "orth")}
    cells, matching = [], {}
    for w in windows:
        wpct = pct.get(w, {})
        for m in ("raw", "orth"):
            role = "headline" if (w, m) == headline else "sub-check"
            cells.append(_build_cell(w, m, role, decisions, matches[m], wpct))
    by_key = {(c["window"], c["measure"]): c for c in cells}
    for w in windows:
        wpct = pct.get(w, {})
        matching[w] = {}
        for m in ("raw", "orth"):
            usable = set(by_key[(w, m)]["rank"])
            missing, outside = [], []
            for d in decisions:
                dd, ident = d["decision_date"], d["identity"]
                if dd in usable:
                    continue
                value, scode = matches[m][dd]
                if wpct.get(ident) is None:
                    code = kre_missing.get(w, {}).get(ident, "P2")
                elif scode is not None:
                    code = scode
                else:
                    code = "OUT"
                missing.append((dd, code))
                if int(dd[:4]) not in st.YEARS:
                    outside.append(dd)
            matching[w][m] = {"row_present": sum(1 for dd in dates if dd in surprises),
                              "usable": len(usable), "missing": missing,
                              "outside_study_period": outside}
    ref_counts = Counter(WEEKDAYS[date.fromisoformat(e).weekday()] for e in reference_ends)
    dow = {}
    for w in windows:
        if gate_passed:
            dow[w] = _dow_block(w, decisions, pct.get(w, {}), pct_weekday.get(w, {}),
                                end_session.get(w, {}), by_key[(w, "raw")],
                                {wd: ref_counts.get(wd, 0) for wd in WEEKDAYS[:5]})
        else:
            dow[w] = {"applicable": False}
    non_wed = []
    for d in decisions:
        if date.fromisoformat(d["decision_date"]).weekday() == 2:
            continue
        per = {}
        for w in windows:
            per[w] = (end_session.get(w, {}).get(d["identity"])
                      or kre_missing.get(w, {}).get(d["identity"]))
        non_wed.append({"decision_date": d["decision_date"],
                        "weekday": _weekday_name(d["decision_date"]), "windows": per})
    per_decision = {w: {d["identity"]: {
        "pct": pct.get(w, {}).get(d["identity"]),
        "pct_weekday": pct_weekday.get(w, {}).get(d["identity"]),
        "end_session": end_session.get(w, {}).get(d["identity"]),
        "missing": kre_missing.get(w, {}).get(d["identity"])} for d in decisions}
        for w in windows}
    surprise_codes = {d["identity"]: {m: matches[m][d["decision_date"]][1]
                                      for m in ("raw", "orth")} for d in decisions}
    return {"protocol": "if1-v1",
            "source": {"sha256": source_sha256, "url": src.SOURCE_FILE_URL,
                       "sheet": src.SHEET, "raw_header": src.RAW_HEADER,
                       "orth_header": src.ORTH_HEADER},
            "cache_sha256": cache_sha256, "gate_passed": bool(gate_passed),
            "gate_checks": list(gate_checks), "headline": headline, "windows": windows,
            "decisions": [dict(d) for d in decisions], "cells": cells,
            "matching": matching, "day_of_week": dow, "non_wednesday": non_wed,
            "per_decision": per_decision, "surprise_codes": surprise_codes,
            "duplicates_outside": list(duplicates_outside)}


def build_results(db_path, surprises_path, gate) -> dict:
    """Join surprises to KRE responses (I/O wrapper around assemble_results)."""
    got = src.sha256_file(surprises_path)
    if got != src.EXPECTED_SHA256:
        raise ValueError(f"source sha256 MISMATCH: expected {src.EXPECTED_SHA256}, got {got}")
    published = parse_published_fomc_1d_raw()
    decisions = [{"identity": r["identity"], "decision_date": r["decision_date"]}
                 for r in published]
    dates = [d["decision_date"] for d in decisions]
    kw = dict(sheet=src.SHEET, date_header=src.DATE_HEADER, raw_header=src.RAW_HEADER,
              orth_header=src.ORTH_HEADER)
    surprises = src.load_surprises(surprises_path, decision_dates=dates, **kw)
    duplicates = sorted(set(src.duplicate_dates(
        surprises_path, sheet=src.SHEET, date_header=src.DATE_HEADER)) - set(dates))
    passed = bool(gate["passed"])
    pct = {"inherited": {}}
    pct_weekday, end_session, kre_missing = {}, {}, {"inherited": {}}
    reference_ends = []
    if passed:
        ref_pairs = [(end, v) for _, end, v in gate["reference"]]
        ref_values = [v for _, _, v in gate["reference"]]
        reference_ends = [end for _, end, _ in gate["reference"]]
        resp = {"inherited": {}, "primary": {}}
        end_session = {"inherited": {}, "primary": {}}
        for d in decisions:
            ev = gate["events"].get(d["identity"])
            if ev is None:
                kre_missing["inherited"][d["identity"]] = "P2"
                continue
            resp["inherited"][d["identity"]] = ev["response"]
            end_session["inherited"][d["identity"]] = ev["end_session"]
        frame = i1.adjusted_joint_frame(i1.FOMC_SPEC, db_path)
        items, p1 = primary_items(decisions, frame)
        records = i2a.compute_membership_records(
            i2a.LaneAssets("FOMC", "KRE", "SPY", "XLF"), "event", items, db_path=db_path)
        avail = {r["identity"]: r["value"] for r in records
                 if r["metric"] == "raw_return" and r["horizon"] == 1
                 and r["status"] == "available"}
        for r in records:
            if (r["metric"] == "raw_return" and r["horizon"] == 1
                    and r["status"] == "available" and r["basis"] != "adjusted"):
                raise ValueError(f"primary record of {r['identity']} is not on adjusted "
                                 f"prices (basis {r['basis']})")
        kre_missing["primary"] = dict(p1)
        pct["primary"] = {}
        for item in items:
            if item.identity not in avail:
                kre_missing["primary"][item.identity] = "P2"
                continue
            end = ending_session(frame, item.anchor_session)
            want = "-".join(item.identity.split("-")[-3:])
            if end != want:
                raise ValueError(f"primary window of {item.identity} ends {end}, not {want}")
            resp["primary"][item.identity] = avail[item.identity]
            end_session["primary"][item.identity] = end
        for w in ("primary", "inherited"):
            pct[w] = {i: i2b.mid_rank_percentile(v, ref_values, absolute=True) * 100
                      for i, v in resp[w].items()}
            pct_weekday[w] = {i: weekday_matched_pct(v, ref_pairs, end_session[w][i])
                              for i, v in resp[w].items()}
    else:
        pct["inherited"] = {r["identity"]: snap_fraction(r["abs_pct"]) for r in published}
    return assemble_results(
        decisions=decisions, pct=pct, pct_weekday=pct_weekday, end_session=end_session,
        kre_missing=kre_missing, surprises=surprises, gate_passed=passed,
        gate_checks=gate["checks"], reference_ends=reference_ends, source_sha256=got,
        cache_sha256=src.sha256_file(db_path) if Path(db_path).exists() else "not available",
        duplicates_outside=duplicates)


def emit(db_path, surprises_path, out_dir, out=print) -> int:
    """Verify the source, run the gate, build the results and write the three files."""
    from scripts import if1_render as render
    got = src.sha256_file(surprises_path)
    if got != src.EXPECTED_SHA256:
        out(f"source sha256 MISMATCH: expected {src.EXPECTED_SHA256}, got {got}")
        return 1
    out(f"source sha256 verified: {got}")
    gate = run_gate(db_path)
    for name, ok, detail in gate["checks"]:
        out(f"{'OK  ' if ok else 'FAIL'} {name}: {detail}")
    out("PASSED" if gate["passed"] else "FAILED")
    if not gate["passed"]:
        out("gate FAILED at emit time; the committed gate outcome (bd1476a) is PASSED, "
            "so outputs are not written")
        return 3
    res = build_results(db_path, surprises_path, gate)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    files = {"IF1_FOMC_SURPRISE_KRE_RESULTS.md": render.render_results_md(res),
             "IF1_FOMC_SURPRISE_KRE_RESULTS.csv": render.render_csv(res),
             "IF1_FOMC_SURPRISE_KRE_CHART.svg": render.render_chart_svg(res)}
    for name, text in files.items():
        path = out_dir / name
        path.write_text(text, encoding="utf-8", newline="\n")
        out(str(path))
    for c in res["cells"]:
        labels = c["labels"]
        out(f"{c['window']} {c['measure']} n={c['n']} H-A={labels['h_a']} "
            f"H-B={labels['h_b']} combined={labels['combined']}")
    return 0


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
    ap.add_argument("--emit", action="store_true")
    ap.add_argument("--surprises", metavar="PATH")
    ap.add_argument("--out-dir")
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
    if a.emit:
        if not a.surprises:
            ap.error("--emit needs --surprises")
        return emit(Path(a.db) if a.db else i1.default_db_path(), a.surprises,
                    Path(a.out_dir) if a.out_dir else ROOT / "stats")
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
