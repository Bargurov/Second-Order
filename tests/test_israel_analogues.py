"""SYNTHETIC CPI reconstructions. No archive, network or production folder is required."""
from fractions import Fraction
import math
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parent))
import account_fakes
from second_order import cbs_history_rules, israel_analogues as screen, israel_analogues_api

RULES = cbs_history_rules.load_rules()


def history(shape="cycle"):
    """All coefficients one. The recurring shock repeats every 36 months, the other histories have no cycle."""
    bases = cbs_history_rules.series_rules(RULES, 120010)["bases"]
    months, levels = [], []
    for k in range(334):
        month = f"{1999 + k // 12}-{1 + k % 12:02d}"
        base = [b for b in bases if b["first"] <= month][-1]
        value = {"cycle": 1000 + round(30 * math.sin(math.tau * k / 36)), "null": 1000,
                 "trend": 1000 + k * k}[shape]
        def change(n):
            return f"{float(round(100 * (Fraction(value, levels[-n]) - 1), 1)):.1f}" if k >= n else None
        current = {"value": str(value), "percent": change(1), "percent_year": change(12),
                   "retrieved_at": "2026-12-13T12:00:00Z", "body_sha256": "a" * 64,
                   "request_url": "https://api.cbs.gov.il/index/data/price"}
        months.append({"period": month, "base_id": base["id"], "base_label": base["label"],
                       "condition": "held", "versions": [current],
                       "published": None})
        levels.append(value)
    label = bases[-1]["label"]
    links = [{"base_label": key, "coeff": "1"} for key in cbs_history_rules.older_labels(RULES, 120010, label)]
    chain = {"base_label": label, "coefficients": links, "version": 1, "retrieved_at": "2026-12-13T12:01:00Z"}
    return {"months": months, "coverage": {"last": month}, "base_conflicts": [], "state": "ok",
            "chain": {"versions": [chain]}}


class Comparison(unittest.TestCase):
    def test_repeated_shock_and_season_counterfactual(self):
        held = history()
        result = screen.compare(held, RULES)
        primary = result["primary"]
        self.assertEqual(result["target"]["path"][13:], [None] * 12)
        self.assertEqual((primary["eligible"], primary["pool"], primary["blocks"]), (307, 26, 25))
        later = result["sensitivity"]
        self.assertEqual((later["eligible"], later["pool"], later["blocks"]), (259, 22, 21))
        self.assertEqual(primary["verdict"], "analogue_set")
        self.assertEqual(primary["summary"]["n"], len(primary["episodes"]))
        self.assertEqual(set(primary["summary"]), {"n", "median", "low", "high"})
        levels = {m["period"]: int(m["versions"][0]["value"]) for m in held["months"]}
        periods = list(levels)
        last = -12
        for row in primary["episodes"]:
            start = periods.index(row["month"])
            self.assertGreaterEqual(start - last, 12)
            self.assertGreaterEqual(start, 15)
            last = start
            self.assertLess(start + 12, len(periods))
            for h in (3, 6, 12):
                cell = row["forward"][str(h)]
                end = periods[start + h]
                expected = 100 * (levels[end] / levels[row["month"]] - 1)
                self.assertAlmostEqual(cell["change"], round(expected, 1) if h == 12 else expected, places=5)
                self.assertAlmostEqual(cell["scheduled"] + cell["new"] + cell["rounding"], cell["rate"])
                if h != 12:
                    refs = cell["season"]
                    self.assertEqual([r["month"] for r in refs], [m for m in periods[:-h] if
                                     m[5:] == row["month"][5:] and m != row["month"]])
                else:
                    self.assertNotIn("season", cell)
        self.assertGreaterEqual(len(primary["episodes"]), 8)

    def test_tail_and_later_links_cannot_change_earlier_replay(self):
        held = history()
        expected = screen.compare(held, RULES, "2016-01")
        for m in held["months"]:
            if m["period"] > "2016-01":
                m["versions"][0]["value"] = "123456"
        held["chain"]["versions"][0]["coefficients"][0]["coeff"] = "99"
        result = screen.compare(held, RULES, "2016-01")
        for key in ("target", "bands", "primary", "sensitivity"):
            self.assertEqual(expected[key], result[key])

    def test_no_fabricated_set_on_a_flat_history_or_trend(self):
        for shape in ("null", "trend"):
            report = screen.compare(history(shape), RULES)["primary"]
            self.assertIn(report["verdict"], ("isolated_parallels", "no_match"))
            self.assertIsNone(report["summary"])
        short = screen.compare(history(), RULES, "2003-06")
        self.assertEqual(short["primary"]["verdict"], "history_too_short")
        self.assertEqual(short["primary"]["episodes"], [])
        self.assertIsNone(short["sensitivity"])

    def test_release_after_target_is_never_mistaken_for_an_available_input(self):
        held = history()
        held["months"][100]["published"] = "2027-01-10T12:00:00Z"
        self.assertEqual(screen.compare(held, RULES)["state"], "unavailable")

    def test_era_boundary_for_partial_paths(self):
        result = screen.compare(history(), RULES, "2004-04")
        self.assertEqual(result["sensitivity"]["eligible"], 0)
        self.assertEqual(result["primary"]["checks"]["skipped"], 8)
        result = screen.compare(history(), RULES, "2000-05")
        self.assertEqual(result["target"]["path"][:8], [None] * 8)
        self.assertIsNone(result["primary"]["checks"]["path"])

    def test_draft_does_not_freeze_or_change_the_core(self):
        method = screen._draft()
        self.assertEqual(method["status"], "draft")
        self.assertIsNone(method["bands"])
        self.assertEqual(method["followed"]["outcome_window"], {"first": 1, "last": 12})
        self.assertIsNone(method["match"]["season_window"])
        self.assertTrue(method["followed"]["season_benchmark"])
        self.assertEqual(method["followed"]["summarised_horizons"], [12])
        self.assertEqual((method["match"]["pool_minimum"], method["match"]["set_minimum"]), (10, 5))

    def test_gap_bad_link_or_ambiguous_base_blocks_comparison(self):
        for damage in ("gap", "link", "conflict"):
            held = history()
            if damage == "gap":
                del held["months"][57]
            elif damage == "conflict":
                held["base_conflicts"].append({"period": "2000-12"})
            else:
                held["chain"]["versions"][0]["coefficients"][0]["coeff"] = "99"
            self.assertEqual(screen.compare(held, RULES)["state"], "unavailable")

    def test_exact_split_keeps_print_rounding_separate(self):
        old = Fraction(100)
        entering, leaving, residual = screen.split(old, old * Fraction("1.015"), old * Fraction("1.03"),
                                                    old * Fraction("1.03") * Fraction("1.003"), Fraction("-1.2"))
        self.assertAlmostEqual(float(entering), 0.3044, places=4)
        self.assertAlmostEqual(float(leaving), -1.5222, places=4)
        self.assertEqual(entering + leaving + residual, Fraction("-1.2"))

    def test_api_rejects_bad_month_and_withholds_paths(self):
        app = FastAPI()
        israel_analogues_api.add_routes(app, cbs_root=Path("private") / "cbs")
        with TestClient(app) as client:
            self.assertEqual(client.get("/api/israel/analogues?month=2026-13").status_code, 422)
            with patch.object(screen, "read", side_effect=ValueError("private information")):
                response = client.get("/api/israel/analogues")
            self.assertNotIn("private", response.text)
            self.assertEqual(response.json()["state"], "unavailable")
        self.assertEqual(screen.read(None)["state"], "unavailable")

    def test_integrated_read_is_admin_only_and_uses_no_network_or_writes(self):
        with tempfile.TemporaryDirectory() as root:
            world = account_fakes.World(Path(root) / "accounts")
            cbs = Path(root) / "data" / "cbs"
            (cbs.parent / "cbs-history" / "120010").mkdir(parents=True)
            for user, expected in ((None, 401), ("reader-a", 403), ("admin", 200)):
                with world.client(user, cbs_dir=cbs) as client:
                    with patch.object(screen.cbs_history_view, "view", return_value=history()) as archive:
                        reply = client.get("/api/israel/analogues?month=2015-03")
                    self.assertEqual(reply.status_code, expected, user)
                    if expected == 200:
                        self.assertEqual(reply.json()["target"]["month"], "2015-03")
                        self.assertEqual(archive.call_count, 1)
                    else:
                        archive.assert_not_called()
            self.assertEqual(account_fakes.every_file(cbs.parent), {})
