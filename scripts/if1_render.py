"""Rendering of the FOMC surprise / KRE results: Markdown, CSV and one SVG chart.

Pure functions of the results dict built by ``if1_fomc_surprise_kre``. The dict
holds ranks, groups and KRE percentiles only, so nothing printed here can carry
a surprise value or a tercile boundary in basis points (protocol D4).
"""
from __future__ import annotations

import csv
import io
import platform
import sys
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts import if1_stats as st  # noqa: E402
from scripts import if1_surprise_source as src  # noqa: E402

NA = "not available"
CSV_HEADER = ["identity", "decision_date", "window", "kre_pct", "kre_pct_weekday",
              "surprise_rank_raw", "group_raw", "surprise_rank_orth", "group_orth",
              "status"]
OUT_OF_FRAME = ("2019-10-11", "2020-03-19", "2020-03-23", "2020-03-31", "2020-08-27")
MISSING_SENTENCE = ("2020-03-15 has no session (P1) and is missing from the primary window; "
                    "its absence may affect the test of the hypothesis, and the direction of "
                    "that effect is unknown.")
FALLBACK_SENTENCE = ("The four 2020 announcements outside the decision frame (2020-03-19, "
                     "2020-03-23, 2020-03-31 and 2020-08-27) are not used; their absence may "
                     "affect the test of the hypothesis, and the direction of that effect is "
                     "unknown.")
ORTH_SENTENCE = ("2020-03-03 and 2020-03-15 are unscheduled 2020 decisions without an "
                 "orthogonalized value (S2); their absence may affect the test of the "
                 "hypothesis, and the direction of that effect is unknown.")
JUNETEENTH_NOTE = ("The 2025-06-18 decision was a Wednesday. Its inherited window ended on "
                   "Friday 2025-06-20, because 2025-06-19 (Juneteenth) was not a session.")
NOT_APPLICABLE = "not applicable (only published percentiles are available)"
CLOSING = ("The labels describe co-movement in this sample under thresholds fixed before the "
           "join; they make no causal or trading claim.")
LABEL_TEXT = {"not_classified": "not classified (descriptive only)"}
SEPARATOR = "\n"


# ---------------------------------------------------------------- formatting

def _f(x, nd=2, signed=False):
    if x is None:
        return NA
    return f"{x:+.{nd}f}" if signed else f"{x:.{nd}f}"


def _rank(x):
    if x is None:
        return ""
    return str(int(x)) if float(x).is_integer() else f"{x:.1f}"


def _label(x):
    return LABEL_TEXT.get(x, x)


def _table(header, rows):
    lines = ["| " + " | ".join(header) + " |", "|" + "|".join("---" for _ in header) + "|"]
    lines += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return lines


def _cell(results, window, measure):
    for c in results["cells"]:
        if c["window"] == window and c["measure"] == measure:
            return c
    raise KeyError((window, measure))


def _ordered_cells(results):
    head = tuple(results["headline"])
    return sorted(results["cells"], key=lambda c: (
        (c["window"], c["measure"]) != head, results["windows"].index(c["window"]),
        c["measure"] != "raw"))


def _leave_summary(c):
    runs = c["lodo"] + c["loyo"]
    known = [r for r in runs if r["gap"] is not None and r["rho"] is not None]
    pos = sum(1 for r in known if r["gap"] > 0 and r["rho"] > 0)
    return runs, known, pos


def _run_counts(runs):
    known = [r for r in runs if r["gap"] is not None and r["rho"] is not None]
    pos = sum(1 for r in known if r["gap"] > 0 and r["rho"] > 0)
    gaps = [r["gap"] for r in known]
    rhos = [r["rho"] for r in known]
    return len(runs), pos, len(runs) - len(known), gaps, rhos


# ---------------------------------------------------------------- Markdown

def _results_section(results):
    cells = _ordered_cells(results)
    lines = ["## Results table", "", "Statistics (KRE percentiles in percentile points):", ""]
    rows = []
    for c in cells:
        s = c["stats"] or {}
        perm = (NA if c["perm_count"] is None
                else f"{c['perm_count']} / {st.N_PERMUTATIONS}")
        rows.append([c["window"], c["measure"], c["role"], c["n"],
                     ", ".join(str(y) for y in c["years_present"]) or NA,
                     _f(s.get("n_bottom"), 0), _f(s.get("n_top"), 0),
                     _f(s.get("median_bottom")), _f(s.get("median_top")),
                     _f(s.get("gap"), 2, True), _f(s.get("rho"), 3), perm,
                     _f(c["perm_rate"], 4)])
    lines += _table(["window", "measure", "role", "n", "years", "n bottom", "n top",
                     "median bottom", "median top", "gap", "rho", "permutations", "rate"],
                    rows)
    lines += ["", "Labels under the pre-set thresholds:", ""]
    rows = []
    for c in cells:
        lb = c["labels"]
        rows.append([c["window"], c["measure"], "ok" if lb["coverage_ok"] else "not met",
                     _label(lb["h_a"]), _label(lb["h_b"]), _label(lb["combined"])])
    lines += _table(["window", "measure", "coverage", "H-A", "H-B", "combined"], rows)
    lines += ["", "Leave-outs (each run recomputes the terciles, the gap and rho):", ""]
    rows = []
    for c in cells:
        cols = [c["window"], c["measure"]]
        gaps, rhos = [], []
        for runs in (c["lodo"], c["loyo"]):
            total, pos, unk, g, r = _run_counts(runs)
            gaps += g
            rhos += r
            txt = f"{total} runs, {pos} with gap > 0 and rho > 0"
            if unk:
                txt += f", {unk} without a gap or rho"
            cols.append(txt)
        cols.append(f"{_f(min(gaps), 2, True)} to {_f(max(gaps), 2, True)}" if gaps else NA)
        cols.append(f"{_f(min(rhos), 3)} to {_f(max(rhos), 3)}" if rhos else NA)
        rows.append(cols)
    lines += _table(["window", "measure", "leave-one-decision-out", "leave-one-year-out",
                     "gap range", "rho range"], rows)
    hw, hm = results["headline"]
    head = _cell(results, hw, hm)
    lines += ["", f"Leave-one-year-out detail for the headline ({hw} window, {hm} surprise):", ""]
    rows = [[r["dropped"], r["n"], _f(r["gap"], 2, True), _f(r["rho"], 3)]
            for r in head["loyo"]]
    lines += _table(["dropped year", "n", "gap", "rho"], rows)
    return lines


def _reasons(results, window, measure, decision_date, fallback_code):
    """Every reason a decision is unusable in one cell, from the data held."""
    ident = next(d["identity"] for d in results["decisions"]
                 if d["decision_date"] == decision_date)
    out = []
    if results["per_decision"][window][ident]["pct"] is None:
        out.append(results["per_decision"][window][ident]["missing"] or "P2")
    sc = results["surprise_codes"][ident][measure]
    if sc:
        out.append(sc)
    return out or [fallback_code]


def _matching_section(results):
    lines = ["## Matching and missing data", ""]
    n = len(results["decisions"])
    for w in results["windows"]:
        for m in ("raw", "orth"):
            blk = results["matching"][w][m]
            inside = []
            for d, c in blk["missing"]:
                reasons = _reasons(results, w, m, d, c)
                if d in blk["outside_study_period"]:
                    reasons.append("outside the study period")
                inside.append(f"{d} ({'; '.join(reasons)})")
            lines.append(f"- {w} window, {m} surprise: {blk['row_present']} of {n} rows "
                         f"present, {blk['usable']} usable; missing: "
                         f"{', '.join(inside) if inside else 'none'}.")
    outside = sorted({d for w in results["windows"] for m in ("raw", "orth")
                      for d in results["matching"][w][m]["outside_study_period"]})
    if outside:
        lines += ["", f"The {len(outside)} decisions of 2024-2025 are outside the study "
                  "period. Codes per window and measure:", ""]
        for d in outside:
            codes = []
            for w in results["windows"]:
                for m in ("raw", "orth"):
                    code = dict(results["matching"][w][m]["missing"]).get(d, "usable")
                    codes.append(f"{w} {m} {code}")
            lines.append(f"- {d}: " + ", ".join(codes))
    lines += ["", f"Duplicate dates outside the decision dates, dropped: "
              f"{len(results['duplicates_outside'])}.", "",
              "Five announcements in the source in 2018-2025 are not among the 65 decisions "
              "and are not used; all five are flagged unscheduled: "
              f"{', '.join(OUT_OF_FRAME[:-1])} and {OUT_OF_FRAME[-1]}.", ""]
    if "primary" in results["windows"]:
        lines += [MISSING_SENTENCE, "", FALLBACK_SENTENCE, "", ORTH_SENTENCE]
    else:
        lines += [FALLBACK_SENTENCE, "", ORTH_SENTENCE]
    return lines


def _dow_section(results):
    lines = ["## Day of week", ""]
    for w in results["windows"]:
        blk = results["day_of_week"][w]
        lines.append(f"{w.capitalize()} window:")
        lines.append("")
        if not blk["applicable"]:
            lines += [NOT_APPLICABLE, ""]
            continue
        lines.append("Reference intervals by ending weekday: " + ", ".join(
            f"{wd} {n}" for wd, n in blk["reference_counts"].items()) + ".")
        lines.append("")
        rows = []
        for name, key in (("all decisions", "all"), ("2018-2023 with a raw surprise", "study")):
            b = blk[key]
            rows.append([name, b["n"], _f(b["median_full"]), _f(b["median_matched"]),
                         _f(b["diff"], 2, True)])
        lines += _table(["rows", "n", "median (full reference)", "median (same weekday)",
                         "difference"], rows)
        off = blk["off_weekday"]
        lines += ["", f"Most common ending weekday: {blk['common_weekday']}. Decisions ending "
                  "on another weekday: " + ("; ".join(f"{d} ends {e} ({wd})" for d, e, wd in off)
                                            if off else "none") + ".", ""]
    lines.append("Decisions whose decision date is not a Wednesday:")
    lines.append("")
    for r in results["non_wednesday"]:
        parts = []
        for w in results["windows"]:
            v = r["windows"][w]
            if v and v[:1].isdigit():
                parts.append(f"{w} window ending {v}")
            elif v:
                parts.append(f"{w} window not available ({v})")
            else:
                parts.append(f"{w} window ending date not available")
        per = ", ".join(parts)
        lines.append(f"- {r['decision_date']} ({r['weekday']}): {per}")
    lines += ["", JUNETEENTH_NOTE, "",
              "The day-of-week check reports medians only; it carries no label and never "
              "changes the headline.", "",
              "Weekday matching does not match interval length: the 2025-06-18 inherited "
              "window spans two calendar days, while most Friday-ending reference "
              "intervals span one."]
    return lines


def _headline_paragraph(results):
    w, m = results["headline"]
    c = _cell(results, w, m)
    s, lb = c["stats"] or {}, c["labels"]
    runs, _, pos = _leave_summary(c)
    window_txt = w + " window"
    if s.get("terciles_overlap") or s.get("gap") is None:
        text = (f"Headline ({window_txt}, raw surprise, n = {c['n']}): the terciles overlap, "
                f"so the group medians and the gap are not available; Spearman rho is "
                f"{_f(s.get('rho'), 3)}. {pos} of {len(runs)} leave-out runs keep both a "
                f"positive gap and a positive rho. Labels under the pre-set thresholds: "
                f"H-A {_label(lb['h_a'])}, H-B {_label(lb['h_b'])}, combined "
                f"{_label(lb['combined'])}.")
        if w == "inherited":
            text += " The window is the trading day after the announcement."
        return text
    text = (f"Headline ({window_txt}, raw surprise, n = {c['n']}): the median KRE percentile "
            f"is {_f(s.get('median_bottom'))} in the small-surprise tercile "
            f"(n = {_f(s.get('n_bottom'), 0)}) and {_f(s.get('median_top'))} in the "
            f"large-surprise tercile (n = {_f(s.get('n_top'), 0)}), a gap of "
            f"{_f(s.get('gap'), 2, True)} percentile points. Spearman rho between the "
            f"absolute surprise and the KRE percentile is {_f(s.get('rho'), 3)}. "
            f"{pos} of {len(runs)} leave-out runs keep both a positive gap and a positive "
            f"rho. In {NA if c['perm_count'] is None else c['perm_count']} of 2,000 shuffles "
            f"the gap was at least as large as observed (rate {_f(c['perm_rate'], 4)}). "
            f"Labels under the pre-set thresholds: H-A {_label(lb['h_a'])}, "
            f"H-B {_label(lb['h_b'])}, combined {_label(lb['combined'])}.")
    if w == "inherited":
        text += " The window is the trading day after the announcement."
    return text


def _sub_sentence(c):
    s, lb = c["stats"] or {}, c["labels"]
    wtxt = ("inherited window, the trading day after the announcement"
            if c["window"] == "inherited" else f"{c['window']} window")
    head = f"Sub-check ({wtxt}, {c['measure']} surprise, n = {c['n']}): "
    if lb["h_a"] == "not_classified":
        reasons = []
        if c["n"] < st.MIN_USABLE:
            reasons.append(f"{c['n']} usable observations, below the {st.MIN_USABLE} the "
                           "protocol requires")
        absent = [y for y in st.YEARS if y not in c["years_present"]]
        if absent:
            reasons.append("no usable observation in " + ", ".join(map(str, absent)))
        text = "; ".join(reasons) + ", so it is reported descriptively and not classified."
        if c["measure"] == "orth":
            text += (" The source sets the orthogonalized surprise to NA for "
                     "March-December 2020 by design.")
        return head + text
    return (head + f"gap {_f(s.get('gap'), 2, True)}, rho {_f(s.get('rho'), 3)}, "
            f"permutation rate {_f(c['perm_rate'], 4)}; H-A {_label(lb['h_a'])}, "
            f"H-B {_label(lb['h_b'])}, combined {_label(lb['combined'])}.")


def _limitations(results):
    primary = "primary" in results["windows"]
    items = ["2020-03-15 is missing from the primary window (P1)."] if primary else []
    items += [
        "The reference was built around the inherited window. It excludes starts e-1, e and "
        "e+1, so it holds the interval ending at the session before each decision. That "
        "interval shares one endpoint close with the primary window but no return day.",
        "The reference holds 2018-2025 ordinary days, while the study decisions are 2018-2023.",
        ] + ([
        "The primary window also contains the decision day's trading hours before the "
        "announcement, while the surprise is a 30-minute intraday measure."] if primary else []) + [
        "The orthogonalized surprise has partial coverage.",
        "The coverage rule was amended before the freeze, after the workbook's sheet names, "
        "headers and date coverage were seen and before any surprise value was seen: the "
        "source ends in December 2023, so the study period became 2018-2023 with at least "
        "46 usable observations (60/65 of 49, rounded up) and every year 2018-2023, "
        "replacing at least 60 and every year 2018-2025. Under the original rule every cell "
        "would be not classified.",
        "The sample is small (n in the 40s).",
        "The source switched from Eurodollar to SOFR futures in January 2023.",
        "This is a post-outcome follow-up: the Mission I KRE results were seen before the "
        "protocol was written, but no surprise value was.",
        "Weekday matching does not match interval length."]
    return ["## Limitations", ""] + [f"- {t}" for t in items]


def _verified(results):
    lines = ["## Verified vs assumed", "",
             f"- [v] The source SHA-256 matched before the run: `{results['source']['sha256']}`.",
             ]
    checks = {n: ok for n, ok, _ in results["gate_checks"]}
    mark = "[v]" if checks.get("cache_sha256") else "[ ]"
    lines.append(f"- {mark} The cache SHA-256: `{results['cache_sha256']}`"
                 + ("." if checks.get("cache_sha256") else " (check FAILED)."))
    for name, ok, detail in results["gate_checks"]:
        lines.append(f"- {'[v]' if ok else '[ ]'} Gate check `{name}`: "
                     f"{'passed' if ok else 'FAILED'} ({detail}).")
    lines += ["- [v] The matching counts come from the same run.",
              "- [ ] The split of 10 minutes before and 20 minutes after the announcement "
              "(from Bauer and Swanson 2023; the page does not state it).",
              "- [ ] The SF Fed's construction of MPS and MPS_ORTH as described in the workbook.",
              "- [ ] The Yahoo adjusted closes in the cache."]
    return lines


def _reproduction(results):
    return ["## Reproduction", "",
            "Command: `python -E -s -m scripts.if1_fomc_surprise_kre --emit --surprises "
            "<local path to monetary-policy-surprises-data.xlsx>`", "",
            f"- Expected source SHA-256: `{src.EXPECTED_SHA256}`.",
            f"- File URL: {src.SOURCE_FILE_URL}",
            "- The workbook is not in the repository (D4).",
            f"- Seed {st.SEED} and {st.N_PERMUTATIONS:,} permutations; this file was written "
            f"by Python {platform.python_version()}.",
            "- CSV columns: " + ", ".join(CSV_HEADER) + ".",
            "- `status` is `usable` when the decision is usable in both the raw and the "
            "orthogonalized cell of its window. Otherwise it lists the codes joined by `;`: "
            "the window code (P1 no session, P2 missing price), S1 (no source row), then "
            "`raw:S2` and `orth:S2` (empty source value), then OUT (a source value exists but "
            "the year is outside 2018-2023).",
            "- The headline set is the rows of the headline window with a non-empty "
            "surprise_rank_raw; status reads usable only when both measures are usable.",
            "- kre_pct is rounded to 6 decimals. The full-reference percentiles lie on the "
            "grid 100*j/3632 (j an integer), and some permutation shuffles tie exactly with "
            "the observed gap, so a recomputation from the CSV should first snap each kre_pct "
            "to that grid: j = round(kre_pct x 36.32), pct = j / 36.32.",
            "- Permutation counts from the CSV, one cell (window and measure) at a time: take "
            "the rows of the window with a non-empty surprise rank for the measure and sort "
            "them by decision_date, oldest first. Put their surprise ranks, in that date order, "
            f"into one list, and create a new `random.Random({st.SEED})` for the cell "
            "(Python's `random` module). Then call the generator's `shuffle` on that same list "
            f"{st.N_PERMUTATIONS:,} times. `shuffle` works in place, so each shuffle starts "
            "from the order the previous one left; the list is never reset to date order or "
            "copied. After each shuffle, give the i-th rank to the i-th date, form the "
            "terciles (k = n // 3; a tie at a boundary joins the group) and take the gap: the "
            "median snapped kre_pct of the top tercile minus that of the bottom tercile. A "
            "shuffle counts when its gap is at least the observed gap minus 1e-9; the observed "
            "gap is the same calculation on the ranks in date order. These steps reproduce the "
            "exact counts with the fixed seed. Copying the date-ordered list afresh before "
            "each shuffle, or sharing one generator across the cells, gives other counts. "
            "Shuffling the ranks gives the same groups as shuffling the absolute surprises: "
            "`shuffle` moves positions without reading the values, and the ranks keep the "
            "order and the ties of the absolute surprises.", "",
            "Provenance: the code was reviewed before the first emit, which ran at commit "
            "e44ede1. Two later commits changed code after the outputs had been seen. Neither "
            "changed a number, label, rank, group or CSV value of this run:", "",
            "- Commit 3152363 changed the chart only. It moved the 40-60 band label into the "
            "legend, because the label overlapped a data point. On the next emit this file "
            "and the CSV were byte-identical.",
            "- Commit 1bb4ea6 added the window definitions, the coverage-amendment limitation, "
            "every missing-data reason per date, a corrected sentence on the announcements "
            "outside the decision frame and other wording; its renderer changes compose "
            "wording only. It also changed the computation code in two places. First, the run "
            "stops if a primary-window return is not on adjusted prices. A check of this kind "
            "can only stop a run; this emit completed, so every primary-window return was "
            "already on adjusted prices and no input changed. Second, on the fallback path, "
            "each published six-decimal percentile is snapped to the grid 100*j/3632 before "
            "use. The fallback path runs only when the verification gate fails; this emit "
            "passed the gate (see Verified vs assumed), so the inherited percentiles were "
            "recomputed from the reference intervals and the snap did not run. On the next "
            "emit the CSV and the chart were byte-identical, and no number in this file was "
            "removed or changed; the numbers added belong to the new wording.",
            "- A later documentation commit rewrote this paragraph and the reproduction notes "
            "above, and added the Python version. The CSV, the chart and every number in this "
            "file are unchanged."]


def render_results_md(results) -> str:
    w, m = results["headline"]
    gate = "passed" if results["gate_passed"] else "failed"
    lines = ["# IF1 - FOMC surprise size and KRE moves: results", "",
             f"Protocol `{results['protocol']}`, frozen in "
             "`stats/IF1_FOMC_SURPRISE_KRE_PROTOCOL.md`. Verification gate: " + gate + ".",
             "",
             "The study is descriptive. The permutation rate is a comparison check only.",
             "",
             f"The headline is the {w} window with the {m} surprise.",
             ""]
    if "primary" in results["windows"]:
        lines.append("Primary window: from the close of the previous session to the close of "
                     "the decision day; it also contains the decision day's trading hours "
                     "before the announcement.")
    lines.append("Inherited window (Mission I): from the anchor close to the next session's "
                 "close; for 64 of the 65 decisions it starts after the announcement, so it "
                 "measures the trading day after the announcement (only for 2020-03-15 does "
                 "it contain the announcement).")
    lines += []
    if not results["gate_passed"]:
        lines += ["", "Under the fallback of protocol section 4, the hypotheses concern the "
                  "trading day after the announcement, and there is no primary window."]
    lines.append("")
    lines += _results_section(results) + [""]
    lines += _matching_section(results) + [""]
    lines += _dow_section(results) + [""]
    lines += ["## Research note", "", _headline_paragraph(results), ""]
    for c in _ordered_cells(results):
        if c["role"] == "sub-check":
            lines += [_sub_sentence(c), ""]
    lines += [CLOSING, ""]
    lines += _limitations(results) + [""]
    lines += _verified(results) + [""]
    lines += _reproduction(results)
    return SEPARATOR.join(lines) + "\n"


# ---------------------------------------------------------------- CSV

def _status(results, window, ident, usable_both):
    if usable_both:
        return "usable"
    parts = []
    code = results["per_decision"][window][ident]["missing"]
    if results["per_decision"][window][ident]["pct"] is None:
        parts.append(code or "P2")
    sc = results["surprise_codes"][ident]
    if "S1" in (sc["raw"], sc["orth"]):
        parts.append("S1")
    for m in ("raw", "orth"):
        if sc[m] == "S2":
            parts.append(f"{m}:S2")
    return ";".join(parts) if parts else "OUT"


def render_csv(results) -> str:
    buf = io.StringIO()
    wr = csv.writer(buf, lineterminator="\n")
    wr.writerow(CSV_HEADER)
    for w in results["windows"]:
        raw, orth = _cell(results, w, "raw"), _cell(results, w, "orth")
        for d in results["decisions"]:
            dd, ident = d["decision_date"], d["identity"]
            pd = results["per_decision"][w][ident]
            row = [ident, dd, w,
                   "" if pd["pct"] is None else f"{pd['pct']:.6f}",
                   "" if pd["pct_weekday"] is None else f"{pd['pct_weekday']:.6f}"]
            for c in (raw, orth):
                row += [_rank(c["rank"].get(dd)), c["group"].get(dd, "")]
            row.append(_status(results, w, ident, dd in raw["rank"] and dd in orth["rank"]))
            wr.writerow(row)
    return buf.getvalue()


# ---------------------------------------------------------------- SVG chart

BLUE, ORANGE, GREY, RING = "#257de0", "#f47230", "#9c9c9c", "#ffffff"
INK, MUTED, GRID, AXIS, BAND = "#191919", "#666666", "#e7e7e7", "#c2c2c2", "#efefef"
FONT = 'font-family="system-ui, -apple-system, Segoe UI, sans-serif"'
LEFT, RIGHT, TOP, BOTTOM = 80, 730, 120, 370


def _text(x, y, s, size=12, fill=INK, anchor="start", extra=""):
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}" '
            f'text-anchor="{anchor}" {FONT} {extra}>{escape(s)}</text>')


def render_chart_svg(results) -> str:
    w, m = results["headline"]
    c = _cell(results, w, m)
    n = c["n"]
    overlap = bool(c["stats"] and c["stats"]["terciles_overlap"]) or not c["stats"]
    pct_by_date = {d["decision_date"]: results["per_decision"][w][d["identity"]]["pct"]
                   for d in results["decisions"]}

    def x_of(r):
        return LEFT + (r - 0.5) / max(n, 1) * (RIGHT - LEFT)

    def y_of(p):
        return BOTTOM - p / 100 * (BOTTOM - TOP)

    o = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 460" '
         'width="760" height="460" role="img">',
         '<rect x="0" y="0" width="760" height="460" fill="#ffffff"/>',
         _text(LEFT, 30, f"FOMC decisions 2018-2023: KRE move percentile by surprise rank "
               f"({w} window)", 16, INK, extra='font-weight="600"'),
         _text(LEFT, 50, f"n = {n}; protocol {results['protocol']}; descriptive only"
               + ("; terciles overlap: groups not available" if overlap else ""), 12, MUTED),
         f'<rect x="{LEFT}" y="{y_of(60):.1f}" width="{RIGHT - LEFT}" '
         f'height="{y_of(40) - y_of(60):.1f}" fill="{BAND}"/>',
         ]
    for t in (0, 20, 40, 60, 80, 100):
        y = y_of(t)
        o.append(f'<line x1="{LEFT}" y1="{y:.1f}" x2="{RIGHT}" y2="{y:.1f}" stroke="{GRID}" '
                 'stroke-width="1"/>')
        o.append(_text(LEFT - 8, y + 4, str(t), 11, MUTED, "end"))
    o.append(f'<line x1="{LEFT}" y1="{BOTTOM}" x2="{RIGHT}" y2="{BOTTOM}" stroke="{AXIS}" '
             'stroke-width="1"/>')
    o.append(f'<line x1="{LEFT}" y1="{TOP}" x2="{LEFT}" y2="{BOTTOM}" stroke="{AXIS}" '
             'stroke-width="1"/>')
    ticks = [1] + list(range(10, n + 1, 10))
    if n - ticks[-1] >= 4:
        ticks.append(n)
    for t in ticks:
        o.append(_text(x_of(t), BOTTOM + 16, str(t), 11, MUTED, "middle"))
    o.append(_text((LEFT + RIGHT) / 2, BOTTOM + 36,
                   "Rank of absolute surprise (1 = smallest), raw MPS", 12, INK, "middle"))
    o.append(_text(18, (TOP + BOTTOM) / 2, "KRE absolute percentile vs 1,816 ordinary days",
                   12, INK, "middle", f'transform="rotate(-90 18 {(TOP + BOTTOM) / 2:.1f})"'))
    group = {k: ("middle" if overlap else g) for k, g in c["group"].items()}
    ranks = c["rank"]
    if not overlap:
        bottom_r = [ranks[k] for k, g in group.items() if g == "bottom"]
        top_r = [ranks[k] for k, g in group.items() if g == "top"]
        for xr, label, anchor in ((max(bottom_r) + 0.5, "bottom tercile", "end"),
                                  (min(top_r) - 0.5, "top tercile", "start")):
            x = x_of(xr)
            o.append(f'<line x1="{x:.1f}" y1="{TOP - 14}" x2="{x:.1f}" y2="{BOTTOM}" '
                     f'stroke="{AXIS}" stroke-width="1.5" stroke-dasharray="5 4"/>')
            o.append(_text(x + (-4 if anchor == "end" else 4), TOP - 18, label, 11, MUTED,
                           anchor))
        s = c["stats"]
        for rs, med, col in ((bottom_r, s["median_bottom"], BLUE),
                             (top_r, s["median_top"], ORANGE)):
            y = y_of(med)
            x1, x2 = x_of(min(rs)), x_of(max(rs))
            o.append(f'<line x1="{x1:.1f}" y1="{y:.1f}" x2="{x2:.1f}" y2="{y:.1f}" '
                     f'stroke="{col}" stroke-width="2"/>')
            o.append(_text((x1 + x2) / 2, y - 6, f"median {med:.2f}", 11, INK, "middle",
                           f'stroke="{RING}" stroke-width="3" paint-order="stroke"'))
    for d in sorted(ranks, key=lambda k: ranks[k]):
        p = pct_by_date[d]
        x, y = x_of(ranks[d]), y_of(p)
        tip = (f"<title>{escape(d)}, rank {_rank(ranks[d])}, {group[d]}, "
               f"KRE percentile {p:.2f}</title>")
        if group[d] == "bottom":
            o.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5" fill="{BLUE}" stroke="{RING}" '
                     f'stroke-width="2">{tip}</circle>')
        elif group[d] == "top":
            o.append(f'<rect x="{x - 4.5:.1f}" y="{y - 4.5:.1f}" width="9" height="9" '
                     f'fill="{ORANGE}" stroke="{RING}" stroke-width="2">{tip}</rect>')
        else:
            o.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5" fill="none" stroke="{GREY}" '
                     f'stroke-width="2">{tip}</circle>')
    ly = BOTTOM + 66
    o.append(f'<circle cx="{LEFT + 6}" cy="{ly}" r="5" fill="{BLUE}" stroke="{RING}" '
             'stroke-width="2"/>')
    o.append(_text(LEFT + 18, ly + 4, "Bottom tercile", 12, INK))
    o.append(f'<circle cx="{LEFT + 146}" cy="{ly}" r="5" fill="none" stroke="{GREY}" '
             'stroke-width="2"/>')
    o.append(_text(LEFT + 158, ly + 4, "Middle", 12, INK))
    o.append(f'<rect x="{LEFT + 230}" y="{ly - 4.5}" width="9" height="9" fill="{ORANGE}" '
             f'stroke="{RING}" stroke-width="2"/>')
    o.append(_text(LEFT + 246, ly + 4, "Top tercile", 12, INK))
    o.append(f'<rect x="{LEFT + 340}" y="{ly - 5}" width="14" height="10" fill="{BAND}" '
             f'stroke="{AXIS}" stroke-width="1"/>')
    o.append(_text(LEFT + 360, ly + 4, "40-60 band", 12, INK))
    o.append("</svg>")
    return "\n".join(o) + "\n"
