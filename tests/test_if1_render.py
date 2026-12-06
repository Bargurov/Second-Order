"""Tests for the FOMC surprise / KRE rendering (synthetic results only)."""
from __future__ import annotations

import csv
import io
import re
import sys
import unittest
import xml.etree.ElementTree as ET
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts import if1_fomc_surprise_kre as k  # noqa: E402
from scripts import if1_render as r  # noqa: E402

NON_WEDNESDAYS = ["2018-11-08", "2020-03-03", "2020-03-15", "2020-11-05", "2024-11-07"]


def synthetic_inputs(*, gate_passed=True, tie=False):
    """Kwargs for assemble_results built from the tracked I2B rows only (no prices)."""
    decisions = [{"identity": p["identity"], "decision_date": p["decision_date"]}
                 for p in k.parse_published_fomc_1d_raw()]
    surprises = {}
    for i, d in enumerate(decisions):
        dd = d["decision_date"]
        if int(dd[:4]) > 2023:
            continue
        v = 5.0 if tie else (1000 + i * 7.654321) * (1 if i % 2 == 0 else -1)
        orth = None if (dd[:4] == "2020" and dd != "2020-01-29") else v / 2
        surprises[dd] = {"raw": v, "orth": orth}
    pct, end, missing = {"inherited": {}}, {"inherited": {}}, {"inherited": {}}
    for i, d in enumerate(decisions):
        pct["inherited"][d["identity"]] = (i * 37.123) % 100
        dd = date.fromisoformat(d["decision_date"])
        end["inherited"][d["identity"]] = (
            "2025-06-20" if d["decision_date"] == "2025-06-18"
            else (dd + timedelta(days=1)).isoformat())
    weekday = {"inherited": {i: v * 0.9 for i, v in pct["inherited"].items()}}
    if gate_passed:
        pct["primary"] = {d["identity"]: (i * 53.411) % 100 for i, d in enumerate(decisions)
                          if d["decision_date"] != "2020-03-15"}
        end["primary"] = {d["identity"]: d["decision_date"] for d in decisions
                          if d["decision_date"] != "2020-03-15"}
        weekday["primary"] = {i: v * 0.9 for i, v in pct["primary"].items()}
        missing["primary"] = {"fomc-policy-decision-2020-03-15": "P1"}
    else:
        weekday, end = {}, {}
    ref = [(date(2019, 1, 1) + timedelta(days=j)).isoformat() for j in range(100)]
    return dict(decisions=decisions, pct=pct, pct_weekday=weekday, end_session=end,
                kre_missing=missing, surprises=surprises, gate_passed=gate_passed,
                gate_checks=[("cache_sha256", True, "ok"), ("pins_2385_2011", True, "ok")],
                reference_ends=ref if gate_passed else [], source_sha256="a" * 64,
                cache_sha256="b" * 64, duplicates_outside=["1988-01-05"])


def synthetic_results(**kw):
    return k.assemble_results(**synthetic_inputs(**kw))


class RenderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inputs = synthetic_inputs()
        cls.res = k.assemble_results(**cls.inputs)
        cls.md = r.render_results_md(cls.res)
        cls.csv = r.render_csv(cls.res)
        cls.svg = r.render_chart_svg(cls.res)

    def test_outputs_hold_no_surprise_values(self):
        values = []
        for row in self.inputs["surprises"].values():
            values += [v for v in (row["raw"], row["orth"]) if v is not None]
        for measure in ("raw", "orth"):
            abs_s = sorted(abs(row[measure]) for row in self.inputs["surprises"].values()
                           if row[measure] is not None)
            kk = len(abs_s) // 3
            values += [abs_s[kk - 1], abs_s[-kk]]
        forbidden = set()
        for v in values:
            for x in (v, abs(v)):
                forbidden |= {repr(x), f"{x:.2f}", f"{x:.3f}", f"{x:.6f}"}
        for name, text in (("md", self.md), ("csv", self.csv), ("svg", self.svg)):
            tokens = set(re.findall(r"-?\d+(?:\.\d+)?", text))
            tokens |= {t.lstrip("-") for t in tokens}
            self.assertEqual(tokens & forbidden, set(), name)

    def test_results_md_sections(self):
        heads = ["## Results table", "## Matching and missing data", "## Day of week",
                 "## Research note", "## Limitations", "## Verified vs assumed",
                 "## Reproduction"]
        pos = [self.md.index("\n" + h + "\n") for h in heads]
        self.assertEqual(pos, sorted(pos))
        self.assertTrue(self.md.startswith(
            "# IF1 - FOMC surprise size and KRE moves: results\n"))
        dow = self.md[pos[2]:pos[3]]
        for d in NON_WEDNESDAYS:
            self.assertIn(d, dow)
        self.assertIn(r.JUNETEENTH_NOTE, dow)
        self.assertIn("2020-03-15 has no session (P1) and is missing from the primary "
                      "window; its absence may affect the test of the hypothesis, and the "
                      "direction of that effect is unknown.", self.md)
        self.assertIn("not classified (descriptive only)", self.md)
        self.assertIn("Headline (primary window, raw surprise, n = 48)", self.md)

    def test_no_prohibited_vocabulary(self):
        pat = re.compile(r"\b(p-value|significant|causes|caused|predicts|forecast|signal|"
                         r"buy|sell|confirmed)\b", re.I)
        for name, text in (("md", self.md), ("csv", self.csv), ("svg", self.svg)):
            self.assertIsNone(pat.search(text), name)

    def test_csv_columns_rows_and_status(self):
        rows = list(csv.reader(io.StringIO(self.csv)))
        self.assertEqual(",".join(rows[0]),
                         "identity,decision_date,window,kre_pct,kre_pct_weekday,"
                         "surprise_rank_raw,group_raw,surprise_rank_orth,group_orth,status")
        body = [dict(zip(rows[0], x)) for x in rows[1:]]
        self.assertEqual(len(body), 130)
        self.assertEqual([b["window"] for b in body[:65]], ["primary"] * 65)
        late = [b for b in body if b["decision_date"][:4] in ("2024", "2025")]
        self.assertEqual(len(late), 32)
        for b in late:
            self.assertEqual(b["status"], "S1")
            self.assertEqual((b["surprise_rank_raw"], b["group_raw"]), ("", ""))
        p = next(b for b in body if b["window"] == "primary"
                 and b["decision_date"] == "2020-03-15")
        self.assertEqual((p["status"], p["kre_pct"]), ("P1;orth:S2", ""))
        a = next(b for b in body if b["window"] == "primary"
                 and b["decision_date"] == "2020-04-29")
        self.assertEqual(a["status"], "orth:S2")
        self.assertNotEqual(a["surprise_rank_raw"], "")
        self.assertEqual(a["surprise_rank_orth"], "")
        self.assertRegex(a["kre_pct"], r"^\d+\.\d{6}$")
        ok = next(b for b in body if b["decision_date"] == "2018-01-31")
        self.assertEqual(ok["status"], "usable")
        self.assertNotIn("\r", self.csv)

    def test_chart_svg_headline_only(self):
        root = ET.fromstring(self.svg)
        ns = "{http://www.w3.org/2000/svg}"
        titles = [t for t in root.iter(ns + "title")]
        self.assertEqual(len(titles), 48)
        for s in ("40-60 band", "bottom tercile", "top tercile", "median "):
            self.assertIn(s, self.svg)
        self.assertEqual(root.get("viewBox"), "0 0 760 460")
        self.assertEqual(self.svg.count("40-60 band"), 1)
        texts = {t.text: t for t in root.iter(ns + "text")}
        self.assertEqual(texts["bottom tercile"].get("text-anchor"), "end")
        self.assertEqual(texts["top tercile"].get("text-anchor"), "start")
        self.assertEqual(texts["bottom tercile"].get("fill"), "#666666")
        self.assertEqual(self.svg.count("stroke-dasharray"), 2)

    def test_leave_out_table_counts_unknown_runs(self):
        self.assertIn("Leave-one-year-out detail for the headline", self.md)
        self.assertIn("dropped year", self.md)


class FixRoundTests(unittest.TestCase):
    def test_section_5_statements_and_text(self):
        md = r.render_results_md(synthetic_results())
        self.assertIn("2020-03-19, 2020-03-23, 2020-03-31 and 2020-08-27) are not used", md)
        self.assertIn(r.ORTH_SENTENCE, md)
        self.assertIn("the 2025-06-18 inherited window spans two calendar days", md)
        self.assertNotIn("the inherited window spans two calendar days", md)
        self.assertIn("- 2024-11-07: primary raw S1", md)
        self.assertIn("(S1; outside the study period)", md)
        self.assertIn("then OUT", md)

    def test_fallback_conditional_text(self):
        md = r.render_results_md(synthetic_results(gate_passed=False))
        self.assertNotIn("missing from the primary window (P1)", md)
        self.assertNotIn("trading hours before the", md)
        self.assertNotIn("inherited window not available", md)

    def test_failed_check_not_marked_verified(self):
        inp = synthetic_inputs()
        inp["gate_checks"] = [("cache_sha256", False, "bad"), ("pins_2385_2011", True, "ok")]
        md = r.render_results_md(k.assemble_results(**inp))
        self.assertIn("- [ ] The cache SHA-256", md)
        self.assertIn("- [ ] Gate check `cache_sha256`: FAILED", md)
        self.assertIn("- [v] Gate check `pins_2385_2011`", md)

    def test_overlap_and_coverage_reasons(self):
        md = r.render_results_md(synthetic_results(tie=True))
        self.assertIn("the terciles overlap, so the group medians and the gap are not "
                      "available", md)
        self.assertNotIn("a gap of not available", md)
        md = r.render_results_md(synthetic_results())
        self.assertIn("41 usable observations, below the 46 the protocol requires", md)


class FinalWaveTests(unittest.TestCase):
    def test_text_changes(self):
        md = r.render_results_md(synthetic_results())
        self.assertIn("Five announcements in the source in 2018-2025 are not among the 65 "
                      "decisions and are not used; all five are flagged unscheduled:", md)
        self.assertNotIn("in the source are not among", md)
        self.assertIn("Primary window: from the close of the previous session", md)
        self.assertIn("Inherited window (Mission I): from the anchor close", md)
        self.assertIn("Sub-check (inherited window, the trading day after the announcement, "
                      "raw surprise", md)
        self.assertIn("The coverage rule was amended before the freeze", md)
        self.assertIn("Provenance: the code was reviewed before the first emit", md)
        self.assertIn("j = round(kre_pct x 36.32)", md)
        self.assertNotIn("text-only", md)
        self.assertIn("The headline set is the rows of the headline window", md)
        self.assertIn("The day-of-week check reports medians only", md)
        self.assertIn("2020-03-15 (P1; S2)", md)
        self.assertIn("primary window not available (P1)", md)
        self.assertNotIn("ending P1", md)

    def test_provenance_names_each_post_emit_commit_and_why_nothing_changed(self):
        md = r.render_results_md(synthetic_results())
        prov = md[md.index("Provenance:"):]
        for text in ("ran at commit e44ede1",
                     "Commit 3152363 changed the chart only",
                     "Commit 1bb4ea6",
                     "not on adjusted prices",
                     "can only stop a run",
                     "snapped to the grid 100*j/3632",
                     "runs only when the verification gate fails",
                     "the snap did not run",
                     "A later documentation commit"):
            self.assertIn(text, prov)

    def test_reproduction_states_the_permutation_order(self):
        md = r.render_results_md(synthetic_results())
        rep = md[md.index("## Reproduction"):md.index("Provenance:")]
        for text in ("sort them by decision_date, oldest first",
                     "a new `random.Random(20261205)` for the cell",
                     "on that same list 2,000 times",
                     "each shuffle starts from the order the previous one left",
                     "never reset to date order or copied",
                     "give the i-th rank to the i-th date",
                     "at least the observed gap minus 1e-9",
                     "this file was written by Python "):
            self.assertIn(text, rep)

    def test_fallback_has_orth_sentence_and_no_primary_definition(self):
        md = r.render_results_md(synthetic_results(gate_passed=False))
        self.assertIn(r.ORTH_SENTENCE, md)
        self.assertNotIn("Primary window: from the close", md)
        self.assertIn("Inherited window (Mission I)", md)


class FallbackTests(unittest.TestCase):
    def test_fallback_when_gate_failed(self):
        res = synthetic_results(gate_passed=False)
        self.assertEqual(res["headline"], ("inherited", "raw"))
        self.assertNotIn("primary", {c["window"] for c in res["cells"]})
        md = r.render_results_md(res)
        self.assertIn("not applicable", md)
        self.assertIn("the trading day after the announcement", md)
        self.assertIn("direction of that effect is unknown", md)
        self.assertEqual(len(r.render_csv(res).strip().split("\n")), 66)

    def test_overlap_renders_not_available(self):
        res = synthetic_results(tie=True)
        md = r.render_results_md(res)
        self.assertIn("not available", md)
        svg = r.render_chart_svg(res)
        self.assertNotIn("stroke-dasharray", svg)
        self.assertIn("terciles overlap: groups not available", svg)
        ET.fromstring(svg)


if __name__ == "__main__":
    unittest.main()
