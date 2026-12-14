"""The balance definition checker: the synthetic widget passes; every departure from the shape is refused by path."""
import json
import re
import tempfile
import unittest
from pathlib import Path

from second_order import store
from second_order.balance_definition import BalanceRefused, check_definition, load_definition
from tests.balance_fakes import widget_definition


class RefusalTests(unittest.TestCase):
    def refused(self, record, start, absent=()):
        with self.assertRaises(BalanceRefused) as caught:
            check_definition(record)
        self.assertEqual(caught.exception.status, 500)
        message = str(caught.exception)
        self.assertTrue(message.startswith(start), message)
        for value in absent:
            self.assertNotIn(value, message)

    def test_widget_definitions_pass(self):
        for weekly in (False, True):
            record = widget_definition(weekly)
            self.assertIs(check_definition(record), record)

    def test_unknown_field_refused(self):
        record = widget_definition()
        record["zzzextra"] = 1
        self.refused(record, "definition:", ("zzzextra",))

    def test_missing_field_refused(self):
        record = widget_definition()
        del record["documents"]
        self.refused(record, "definition:")

    def test_sign_refused(self):
        for bad in (2, True):
            record = widget_definition()
            record["terms"][0]["sign"] = bad
            self.refused(record, "terms[0].sign")

    def test_two_residuals_refused(self):
        record = widget_definition()
        record["terms"][0]["class"] = "residual"
        self.refused(record, "terms")

    def test_residual_role_mismatch_refused(self):
        record = widget_definition()
        record["residual_role"] = "output"
        self.refused(record, "residual_role", ("output",))

    def test_residual_role_without_residual_refused(self):
        record = widget_definition()
        for term in record["terms"]:
            term["class"] = "measured"
        self.refused(record, "residual_role")

    def test_context_series_in_identity_refused(self):
        record = widget_definition()
        record["context"][0]["series"] = "SYN-OUT"
        self.refused(record, "context[0].series", ("SYN-OUT",))

    def test_role_used_twice_refused(self):
        record = widget_definition()
        record["context"][0]["role"] = "output"
        self.refused(record, "context[0].role")

    def test_unit_relation_refused(self):
        record = widget_definition()
        record["units"]["flow"] = "t_per_hour"
        self.refused(record, "units.flow", ("t_per_hour",))

    def test_weekday_with_other_length_refused(self):
        record = widget_definition()
        record["period"]["end_weekday"] = "Sunday"
        self.refused(record, "period.end_weekday")

    def test_window_without_source_refused(self):
        record = widget_definition()
        del record["not_comparable"][0]["source"]
        self.refused(record, "not_comparable[0]")

    def test_window_order_refused(self):
        record = widget_definition()
        record["not_comparable"][0]["first_period"] = "2041-02-15"
        self.refused(record, "not_comparable[0]", ("2041-02-15",))

    def test_window_weekday_refused(self):
        record = widget_definition(weekly=True)
        record["not_comparable"][0]["first_period"] = "2041-01-07"
        self.refused(record, "not_comparable[0].first_period", ("2041-01-07",))

    def test_window_role_outside_identity_refused(self):
        record = widget_definition()
        record["not_comparable"][0]["roles"] = ["rate"]
        self.refused(record, "not_comparable[0].roles")

    def test_published_places_refused(self):
        for bad in (-1, 1.5, True):
            record = widget_definition()
            record["terms"][0]["published_places"] = bad
            self.refused(record, "terms[0].published_places")

    def test_unknown_document_refused(self):
        record = widget_definition()
        record["identity"]["source"]["document"] = "zzznodoc"
        self.refused(record, "identity.source.document", ("zzznodoc",))

    def test_iso_week_dates_refused(self):
        record = widget_definition()
        record["prepared_on"] = "2041-W05-5"
        self.refused(record, "prepared_on", ("2041-W05-5",))
        record = widget_definition(weekly=True)
        record["not_comparable"][0]["first_period"] = "2041-W01-7"
        self.refused(record, "not_comparable[0].first_period", ("2041-W01-7",))

    def test_http_url_refused(self):
        record = widget_definition()
        record["documents"][0]["url"] = "http://example.invalid/x"
        self.refused(record, "documents[0].url", ("example.invalid",))


class LoaderTests(unittest.TestCase):
    def write(self, folder, name, text):
        directory = Path(folder) / name
        directory.mkdir()
        (directory / "definition.json").write_text(text, encoding="utf-8")

    def test_load_missing_is_503(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(BalanceRefused) as caught:
                load_definition("synthetic-widget", Path(folder))
        self.assertEqual(caught.exception.status, 503)
        self.assertEqual(str(caught.exception), "balance definition: the record is not on this machine")

    def test_load_repeated_key_is_500(self):
        with tempfile.TemporaryDirectory() as folder:
            self.write(folder, "synthetic-widget", '{"id": "a", "id": "b"}')
            with self.assertRaises(BalanceRefused) as caught:
                load_definition("synthetic-widget", Path(folder))
        self.assertEqual(caught.exception.status, 500)
        self.assertEqual(str(caught.exception), "balance definition: expected strict JSON")

    def test_load_oversized_is_500(self):
        with tempfile.TemporaryDirectory() as folder:
            self.write(folder, "synthetic-widget", " " * 200_001)
            with self.assertRaises(BalanceRefused) as caught:
                load_definition("synthetic-widget", Path(folder))
        self.assertEqual(caught.exception.status, 500)
        self.assertEqual(str(caught.exception), "balance definition: expected a record of limited size")

    def test_load_not_utf8_is_500(self):
        with tempfile.TemporaryDirectory() as folder:
            directory = Path(folder) / "synthetic-widget"
            directory.mkdir()
            (directory / "definition.json").write_bytes(b'{"id": "\xff"}')
            with self.assertRaises(BalanceRefused) as caught:
                load_definition("synthetic-widget", Path(folder))
        self.assertEqual(caught.exception.status, 500)
        self.assertEqual(str(caught.exception), "balance definition: expected a readable UTF-8 file")

    def test_load_id_must_match_folder(self):
        with tempfile.TemporaryDirectory() as folder:
            self.write(folder, "other-widget", json.dumps(widget_definition()))
            with self.assertRaises(BalanceRefused) as caught:
                load_definition("other-widget", Path(folder))
        self.assertEqual(caught.exception.status, 500)
        self.assertEqual(str(caught.exception), "id: expected the folder's name")

    def test_load_returns_record_and_digest(self):
        with tempfile.TemporaryDirectory() as folder:
            self.write(folder, "synthetic-widget", json.dumps(widget_definition()))
            record, digest = load_definition("synthetic-widget", Path(folder))
        self.assertEqual(record, widget_definition())
        self.assertRegex(digest, r"^[0-9a-f]{64}$")
        self.assertEqual(digest, store.digest(record))


class CommittedDefinitionTests(unittest.TestCase):
    def committed(self):
        return load_definition("us-distillate-weekly")[0]

    def test_committed_definition_loads(self):
        record = self.committed()
        self.assertEqual(record["id"], "us-distillate-weekly")

    def test_committed_identity(self):
        record = self.committed()
        self.assertEqual(record["stock"]["series"], "WDISTUS1")
        rows = [(t["role"], t["series"], t["sign"], t["class"]) for t in record["terms"]]
        self.assertEqual(rows, [("production", "WDIRPUS2", 1, "measured"), ("imports", "WDIIMUS2", 1, "smoothed"),
                                ("exports", "WDIEXUS2", -1, "estimated"), ("supplied", "WDIUPUS2", -1, "residual")])
        self.assertEqual(record["residual_role"], "supplied")
        self.assertEqual((record["units"]["stock"], record["units"]["flow"]), ("kb", "kb_per_day"))
        self.assertIn("this project's inference from the units and the period", record["units"]["relation"])
        self.assertEqual((record["period"]["length_days"], record["period"]["end_weekday"]), (7, "Friday"))

    def test_committed_window(self):
        windows = self.committed()["not_comparable"]
        self.assertEqual(len(windows), 1)
        window = windows[0]
        self.assertEqual(window["roles"], ["exports", "supplied"])
        self.assertEqual((window["first_period"], window["last_period"]), ("2021-10-29", "2022-03-04"))
        self.assertEqual(window["source_words"], "November 2021 through February 2022")
        self.assertIn("union", window["reading"])
        self.assertIn("conservative", window["reading"])

    def test_committed_biofuel_sources(self):
        record = self.committed()
        ids = {document["id"] for document in record["documents"]}
        for name in ("eia-800-instructions", "eia-804-instructions", "eia-805-instructions", "eia-810-instructions"):
            self.assertIn(name, ids)
        missing = {entry["id"]: entry for entry in record["missing"]}
        cited = {"biofuels-blending": ("eia-805-instructions", "Biofuels Blending"),
                 "biofuels-imports": ("eia-804-instructions", "Table 2. Commodity Names and Product Codes"),
                 "biofuels-coprocessing": ("eia-810-instructions", "Production During Month")}
        for name, (document, locator) in cited.items():
            entry = missing[name]
            self.assertEqual((entry["source"]["document"], entry["source"]["locator"]), (document, locator), name)
            self.assertLessEqual(len(entry["text"]), 600)
        self.assertIn("under product code 666, not the distillate codes 465-468", missing["biofuels-imports"]["text"])
        self.assertIn("EIA-800 names no biofuel", missing["biofuels-coprocessing"]["text"])
        self.assertNotIn("biofuels-treatment", missing)

    def test_committed_context_outside_identity(self):
        record = self.committed()
        context = {entry["series"] for entry in record["context"]}
        self.assertEqual(context, {"WPULEUS3", "WOCLEUS2"})
        identity = {record["stock"]["series"]} | {term["series"] for term in record["terms"]}
        self.assertFalse(context & identity)

    def test_committed_missing_ids(self):
        self.assertEqual([entry["id"] for entry in self.committed()["missing"]],
                         ["secondary-tertiary-stocks", "government-reserves", "inter-padd-movements",
                          "grade-exports-supplied", "biofuels-blending", "biofuels-imports", "biofuels-coprocessing",
                          "sampling-error"])


if __name__ == "__main__":
    unittest.main()
