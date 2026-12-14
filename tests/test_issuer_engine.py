"""Focused exposure comparisons. All supplied figures and passages are synthetic."""
from pathlib import Path
import unittest
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from second_order import issuer_engine as engine, issuer_engine_api


def cell(spec, year, value):
    return {
        "id": f"r3-{spec.id}-q3-{year}", "source": "release-2026q3", "kind": "published",
        "metric": spec.metric, "basis": spec.basis, "unit": spec.unit, "page": spec.page,
        "printed_page": spec.printed_page, "row": spec.row, "location": spec.location,
        "column": f"Three Months Ended September 30, {year}",
        "period": {"kind": "quarter", "start": f"{year}-07-01", "end": f"{year}-09-30", "label": f"Q3 {year}"},
        "state": "available", "non_gaap": spec.non_gaap, "value": value, "display": value,
        "quote": "Example only", "rests_on": ["release-2026q3"],
    }


def package(company):
    documents = engine.DOCUMENTS[company]
    sources = {}
    for sid, form in [("release-2026q3", "news release"), ("10q-2026q3", "10-Q")]:
        day, path = documents[sid]
        sources[sid] = {
            "id": sid, "form": form, "period_end": "2026-09-30", "date": day, "state": "verified",
            "title": "Example", "date_kind": "Example dateline", "retrieved_at": "2026-11-05T00:00:00Z",
            "url": f"https://www.sec.gov/Archives/edgar/data/{path}", "sha256": "a" * 64,
            "issuer": documents["issuer"],
        }
    cells = [cell(spec, year, value if spec.non_gaap else str(year)) for spec in engine.LINES[company]
             for year, value in ((2025, "0.19"), (2026, "0.20"))]
    passages = {pid: {"id": pid, "source": "10q-2026q3", "page": page, "printed_page": str(page),
                      "location": "Example", "quote": "Example management statement", "state": "available"}
                for pid, _, page in engine.PASSAGES[company]}
    return sources, {item["id"]: item for item in cells}, passages, {}


class ExposureTest(unittest.TestCase):
    def setUp(self):
        self.sources, self.records, self.passages, _ = package("valero")
        self.spec = engine.LINES["valero"][0]
        self.prior = self.records["r3-refining-margin-per-bbl-q3-2025"]

    def compare(self):
        return engine.compare(self.spec, self.records, self.sources["release-2026q3"])

    def test_exact_and_direction_only_in_native_units(self):
        self.assertEqual(self.compare()["delta"], "0.01")
        self.prior.update(value="0.21", display="0.21")
        self.assertEqual(self.compare()["delta"], "-0.01")
        self.prior.update(value="0.20", display="0.20")
        self.assertEqual(self.compare()["delta"], "0.00")

    def test_missing_prior_or_relabelled_cell_never_falls_back(self):
        del self.records[self.prior["id"]]
        self.assertIsNone(self.compare()["delta"])
        self.records["other"] = {**self.prior, "id": "other"}
        result = self.compare()
        self.assertIsNone(result["prior"])
        self.assertEqual(result["current"]["value"], "0.20")
        self.assertIsNone(result["delta"])

    def test_ambiguous_quarter_even_if_one_id_is_expected(self):
        for key, item in list(self.records.items()):
            if item["metric"] != self.spec.metric:
                continue
            with self.subTest(id=key):
                self.records["alternative"] = {**item, "id": "alternative", "row": "Other table"}
                result = self.compare()
                self.assertIsNone(result["delta"])
                self.assertCountEqual(result["candidates"], ["alternative", key])
                del self.records["alternative"]

    def test_definition_period_and_pin_guards(self):
        for changes in [
            {"kind": "computed"}, {"unit": "USD"}, {"metric": "Market price"}, {"basis": "region:uk"},
            {"period": {**self.prior["period"], "kind": "nine_months"}},
            {"period": {**self.prior["period"], "start": "2025-07-02"}},
            {"period": {**self.prior["period"], "label": "Q2 2025"}},
            {"source": "10q-2026q3"}, {"rests_on": ["10q-2026q3"]}, {"non_gaap": False},
            {"direction": "unfavorable"}, {"reference": True}, {"page": 4}, {"printed_page": "4"},
            {"location": "Different table"}, {"row": "Other measure"}, {"column": "Forecast"},
            {"state": "withheld"}, {"display": "(0.19)"}, {"display": "0.19%"}, {"assumptions": []},
            {"value": "0.191", "display": "0.191"}, {"quote": ""},
        ]:
            with self.subTest(changes=changes), patch.dict(self.prior, changes):
                result = self.compare()
                self.assertIsNone(result["delta"])
                self.assertIsNone(result["prior"])
                self.assertTrue(result["problem"])


class ExposureApiTest(unittest.TestCase):
    def setUp(self):
        app = FastAPI()
        issuer_engine_api.add_routes(app, company_sources=Path("vlo-files"), fcx_sources=Path("fcx-files"))
        self.client = TestClient(app)

    @patch("second_order.company_core.read")
    def test_get_each_issuer_scoped_and_no_unknown_fallback(self, read):
        for company, directory in (("valero", "vlo-files"), ("fcx", "fcx-files")):
            read.return_value = package(company)
            response = self.client.get(f"/api/companies/exposure?company={company}")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.headers["Cache-Control"], "private, no-store")
            data = response.json()
            self.assertEqual(data["company"], company)
            self.assertEqual(read.call_args.args[1], Path(directory))
            self.assertEqual(read.call_args.args[2].id, company)
            self.assertFalse(data["provider_called"])
            expected = ["0.01" if company == "valero" else "1", "1", "1"]
            self.assertEqual([line["delta"] for line in data["rows"]], expected)
            self.assertEqual(len([p for p in data["passages"] if p["quote"]]), 3)
        self.assertEqual(self.client.get("/api/companies/exposure?company=other").status_code, 404)
        self.assertEqual(self.client.post("/api/companies/exposure").status_code, 405)
        self.assertEqual(read.call_count, 2)

    @patch("second_order.company_core.read")
    def test_release_and_filing_are_independent(self, read):
        sources, records, passages, raw = package("valero")
        read.return_value = sources, records, passages, raw
        for state in ("missing", "changed"):
            with patch.dict(sources["release-2026q3"], state=state):
                result = self.client.get("/api/companies/exposure")
                self.assertNotIn("0.19", result.text)
                self.assertTrue(all(r["delta"] is None for r in result.json()["rows"]))
                self.assertIn("Example management statement", result.text)
            with patch.dict(sources["10q-2026q3"], state=state):
                result = self.client.get("/api/companies/exposure")
                self.assertNotIn("Example management statement", result.text)
                self.assertTrue(all(r["delta"] is not None for r in result.json()["rows"]))

    @patch("second_order.company_core.read")
    def test_wrong_document_identity_refused(self, read):
        read.return_value = package("fcx")
        self.assertEqual(self.client.get("/api/companies/exposure?company=valero").status_code, 500)
        read.return_value = package("valero")
        release = read.return_value[0]["release-2026q3"]
        for changes in [{"url": release["url"] + ".amended"}, {"date": "2026-10-26"}, {"form": "10-Q"}]:
            with self.subTest(changes=changes), patch.dict(release, changes):
                self.assertEqual(self.client.get("/api/companies/exposure").status_code, 500)

    @patch("second_order.company_core.read")
    def test_one_misplaced_passage_does_not_hide_verified_siblings(self, read):
        read.return_value = package("fcx")
        passage = read.return_value[2]["q3-p-provisional-mechanism"]
        for changes in [{"source": "release-2026q3"}, {"page": 7}, {"state": "withheld"}]:
            with self.subTest(changes=changes), patch.dict(passage, changes):
                data = self.client.get("/api/companies/exposure?company=fcx").json()
                self.assertEqual([bool(p["quote"]) for p in data["passages"]], [False, True, True])
