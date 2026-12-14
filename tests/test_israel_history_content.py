"""The Israel history content files (weights sets, verified CBS releases, dated regimes) and their strict readers.
No network; the committed files and synthetic edits only."""
import copy
import datetime
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from second_order import israel_history_content as C

SENTINEL = "ZZ-SENTINEL-VALUE"
TEXT_NUMBER = __import__("re").compile(r"^-?[0-9]+(\.[0-9]+)?$")


def month_end(period: str) -> datetime.date:
    year, month = int(period[:4]), int(period[5:])
    first_next = datetime.date(year + month // 12, month % 12 + 1, 1)
    return first_next - datetime.timedelta(days=1)


class Base(unittest.TestCase):
    def write(self, data) -> Path:
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: [p.unlink() for p in tmp.iterdir()] or tmp.rmdir())
        path = tmp / "content.json"
        path.write_bytes((json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
        return path

    def refuse(self, loader, raw, mutate, needle):
        data = copy.deepcopy(raw)
        mutate(data)
        with self.assertRaises(C.ContentRefused) as caught:
            loader(self.write(data))
        text = str(caught.exception)
        self.assertIn(needle, text)
        self.assertNotIn(SENTINEL, text)
        return text


class WeightsTests(Base):
    @classmethod
    def setUpClass(cls):
        cls.weights = C.load_weights(C.WEIGHTS_FILE)
        cls.raw = json.loads(C.WEIGHTS_FILE.read_bytes())

    def test_weights_set_in_force(self):
        w = self.weights
        self.assertEqual(C.weights_set(w, "2025-06")["codes"]["140690"], "26.46")
        self.assertEqual(C.weights_set(w, "2025-01")["codes"]["140690"], "26.46")
        self.assertEqual(C.weights_set(w, "2024-12")["codes"]["140690"], "27.10")
        self.assertEqual(C.weights_set(w, "2021-01")["codes"]["140690"], "25.90")
        self.assertEqual(C.weights_set(w, "2007-01")["codes"]["110045"], "930.44")
        self.assertEqual(C.weights_set(w, "2026-10")["codes"]["110045"], "948.32")
        self.assertEqual(C.weights_set(w, "2021-01")["price_reference"], "2020 prices")
        self.assertIsNone(C.weights_set(w, "2015-06")["price_reference"])
        self.assertEqual(C.weights_set(w, "2006-12")["effective"], "2005-01")
        self.assertIsNone(C.weights_set(w, "1993-12"))
        self.assertIsNone(C.weights_set(w, "1951-09"))
        for bad in ("2025", "2025-13", 5):
            with self.assertRaises(ValueError):
                C.weights_set(w, bad)

    def test_weights_never_estimated(self):
        w = self.weights
        for entry in w["sets"]:
            self.assertEqual(entry["codes"]["120010"], "1000")
        # a set lacking a code has no key for it
        self.assertNotIn("140690", C.weights_set(w, "2019-06")["codes"])
        self.assertNotIn("110045", C.weights_set(w, "2005-06")["codes"])
        self.assertIn("140690", C.weights_set(w, "2023-12")["codes"])
        # the reader refuses a null weight (and a number that is not text)
        self.refuse(C.load_weights, self.raw, lambda d: d["sets"][-1]["codes"].update({"140690": None}),
                    "sets[")
        self.refuse(C.load_weights, self.raw, lambda d: d["sets"][-1]["codes"].update({"140690": 26.46}),
                    "codes.140690")
        for entry in self.weights["sets"]:
            for value in entry["codes"].values():
                self.assertRegex(value, r"^[0-9]+(\.[0-9]+)?$")

    def test_file_facts(self):
        self.assertEqual(self.raw["version"], "cpi-weights-0.1")
        self.assertEqual(self.weights["sha256"], hashlib.sha256(C.WEIGHTS_FILE.read_bytes()).hexdigest())
        self.assertNotIn(b"\r\n", C.WEIGHTS_FILE.read_bytes())
        efs = [s["effective"] for s in self.raw["sets"]]
        self.assertEqual(efs, sorted(set(efs)))
        self.assertEqual(efs[:5], ["1994-01", "1999-01", "2001-01", "2003-01", "2005-01"])
        self.assertEqual(efs[-1], "2025-01")

    def test_refusals_name_the_field(self):
        r = lambda m, n: self.refuse(C.load_weights, self.raw, m, n)
        r(lambda d: d.update({SENTINEL: 1}), "weights file")
        r(lambda d: d.update({"version": SENTINEL}), "version")
        r(lambda d: d["sets"][2].update({SENTINEL: 1}), "sets[2]")
        r(lambda d: d["sets"][2].update({"effective": SENTINEL}), "sets[2].effective")
        r(lambda d: d["sets"][2].update({"effective": d["sets"][1]["effective"]}), "sets[2].effective")
        r(lambda d: d["sets"][2]["codes"].update({SENTINEL: "1"}), "sets[2].codes")
        r(lambda d: d["sets"][2]["codes"].update({"120010": SENTINEL}), "sets[2].codes.120010")
        r(lambda d: d["sets"][2].update({"price_reference": 5}), "sets[2].price_reference")
        r(lambda d: d["sets"][2].update({"source": ""}), "sets[2].source")
        r(lambda d: d.update({"sets": []}), "sets")
        tmp = self.write({})
        tmp.write_bytes(b'{"version": "cpi-weights-0.1", "sets": [], "sets": []}')
        with self.assertRaises(C.ContentRefused):
            C.load_weights(tmp)
        tmp.write_bytes(b"not json " + SENTINEL.encode())
        with self.assertRaises(C.ContentRefused) as caught:
            C.load_weights(tmp)
        self.assertNotIn(SENTINEL, str(caught.exception))


class ReleasesTests(Base):
    @classmethod
    def setUpClass(cls):
        cls.loaded = C.load_releases(C.RELEASES_FILE)
        cls.raw = json.loads(C.RELEASES_FILE.read_bytes())

    def test_releases_are_past_and_verified(self):
        rows = self.loaded["releases"]
        self.assertEqual(self.loaded["sha256"], hashlib.sha256(C.RELEASES_FILE.read_bytes()).hexdigest())
        self.assertEqual(self.raw["version"], "cbs-cpi-releases-0.1")
        self.assertIn("1999-12", rows)
        for period, row in rows.items():
            if row["printed_date"] is not None:
                printed = datetime.date.fromisoformat(row["printed_date"])
                self.assertGreater(printed, month_end(period))
                self.assertLessEqual(printed, datetime.date.fromisoformat(row["read_on"]))
            else:
                self.assertEqual(row["evidence"], "price statistics monthly")
                self.assertIsNone(row["printed_time"])
            self.assertIn(row["evidence"], ("release header", "price statistics monthly"))
            if row["printed_time"] is not None:
                self.assertRegex(row["printed_time"], r"^([01][0-9]|2[0-3]):[0-5][0-9]$")
            self.assertTrue(row["url"].startswith("https://"))
            for code, fields in row["printed"].items():
                self.assertRegex(code, r"^[0-9]+$")
                self.assertTrue(set(fields) <= {"value", "base", "percent", "percent_year"})
                for name, text in fields.items():
                    self.assertIsInstance(text, str)
                    if name != "base":
                        self.assertRegex(text, TEXT_NUMBER)
        today = datetime.date(2026, 12, 13)
        self.assertTrue(all(datetime.date.fromisoformat(r["printed_date"]) <= today
                            for r in rows.values() if r["printed_date"]))

    def test_documented_rows(self):
        rows = self.loaded["releases"]
        dec = rows["1999-12"]
        self.assertEqual((dec["printed_date"], dec["printed_time"]), ("2000-01-14", "13:30"))
        self.assertEqual(dec["printed"]["120010"],
                         {"value": "106.6", "base": "Average 1998", "percent": "0.0", "percent_year": "1.3"})
        self.assertEqual(rows["2008-07"]["printed_date"], "2008-08-15")
        self.assertEqual(rows["2008-07"]["printed_time"], "14:00")
        self.assertEqual(rows["2010-01"]["printed"]["110045"]["percent_year"], "2.9")
        self.assertEqual(rows["2015-01"]["printed"]["140690"], {"percent": "-8.8"})
        self.assertEqual(rows["2020-03"]["printed_date"], "2020-04-14")
        self.assertEqual(rows["2023-09"]["printed_time"], "18:30")
        # the 2005 release is dated but prints no hour: the time is null
        self.assertEqual((rows["2005-06"]["printed_date"], rows["2005-06"]["printed_time"]), ("2005-07-15", None))
        self.assertEqual(rows["2026-07"]["read_on"], "2026-12-12")
        self.assertEqual(rows["2026-10"]["read_on"], "2026-12-12")
        self.assertEqual(rows["1999-12"]["read_on"], "2026-12-13")
        self.assertEqual(rows["2026-07"]["printed_date"], "2026-08-14")
        self.assertEqual(rows["2026-07"]["printed_time"], "14:00")
        self.assertEqual((rows["2026-10"]["printed_date"], rows["2026-10"]["printed_time"]), ("2026-11-15", "18:30"))
        self.assertEqual(rows["2026-10"]["printed"]["140690"]["percent_year"], "8.3")
        for period in ("2020-04", "2022-09"):
            self.assertEqual(rows[period]["evidence"], "price statistics monthly")
            self.assertIsNone(rows[period]["printed_date"])
            self.assertIsNone(rows[period]["printed_time"])
            self.assertIsNone(rows[period]["number"])
        self.assertEqual(rows["2022-09"]["printed"]["110045"]["value"], "106.6")
        self.assertEqual(rows["2020-04"]["printed"]["140690"]["percent_year"], "-21.8")
        # a release number may be null where the notes give none
        self.assertTrue(all(r["number"] is None or isinstance(r["number"], str) for r in rows.values()))

    def test_release_moment(self):
        rows = self.loaded["releases"]
        self.assertEqual(C.release_moment(rows["1999-12"]), ("2000-01-14", "13:30"))
        self.assertIsNone(C.release_moment(rows["2005-06"]))
        self.assertIsNone(C.release_moment(rows["2020-04"]))
        self.assertEqual(C.release_moment(rows["2026-10"]), ("2026-11-15", "18:30"))

    def test_null_date_and_time_rules(self):
        # a monthly-issue row may have both null; it loads
        data = copy.deepcopy(self.raw)
        C.load_releases(self.write(data))
        self.assertIsNone(data["releases"]["2020-04"]["printed_date"])
        # a release-header row with a null date is refused
        self.refuse(C.load_releases, self.raw, lambda d: d["releases"]["1999-12"].update({"printed_date": None}),
                    "releases.1999-12.printed_date")
        # a release-header row may have a null time
        data = copy.deepcopy(self.raw)
        data["releases"]["1999-12"]["printed_time"] = None
        C.load_releases(self.write(data))
        # a monthly-issue row with an empty printed is refused
        self.refuse(C.load_releases, self.raw, lambda d: d["releases"]["2020-04"].update({"printed": {}}),
                    "releases.2020-04.printed")
        # a time without a date is refused
        self.refuse(C.load_releases, self.raw, lambda d: d["releases"]["2020-04"].update({"printed_time": "14:00"}),
                    "releases.2020-04.printed_time")
        # a given date still must follow the month and not be after the read day
        self.refuse(C.load_releases, self.raw,
                    lambda d: d["releases"]["2020-04"].update({"printed_date": "2020-04-30"}),
                    "releases.2020-04.printed_date")
        text = self.refuse(C.load_releases, self.raw,
                           lambda d: d["releases"]["2020-04"].update({"printed_date": "2027-01-01"}),
                           "releases.2020-04.printed_date")
        self.assertIn("a schedule is not a release", text)

    def test_refusals_name_the_field(self):
        r = lambda m, n: self.refuse(C.load_releases, self.raw, m, n)
        first = "1999-12"
        row = lambda d: d["releases"][first]
        r(lambda d: d.update({SENTINEL: 1}), "releases file")
        r(lambda d: d.update({"version": SENTINEL}), "version")
        r(lambda d: row(d).update({SENTINEL: 1}), f"releases.{first}")
        r(lambda d: d["releases"].update({SENTINEL: row(d)}), "releases")
        r(lambda d: row(d).update({"evidence": SENTINEL}), f"releases.{first}.evidence")
        r(lambda d: row(d).update({"printed_time": SENTINEL}), f"releases.{first}.printed_time")
        r(lambda d: row(d).update({"printed_time": "24:00"}), f"releases.{first}.printed_time")
        r(lambda d: row(d).update({"url": "http://x"}), f"releases.{first}.url")
        r(lambda d: row(d).update({"number": 12}), f"releases.{first}.number")
        r(lambda d: row(d).update({"read_on": SENTINEL}), f"releases.{first}.read_on")
        r(lambda d: row(d)["printed"]["120010"].update({"value": 106.6}), f"releases.{first}.printed.120010.value")
        r(lambda d: row(d)["printed"]["120010"].update({"value": SENTINEL}), f"releases.{first}.printed.120010.value")
        r(lambda d: row(d)["printed"]["120010"].update({"extra": "1"}), f"releases.{first}.printed.120010")
        r(lambda d: row(d)["printed"].update({SENTINEL: {"value": "1"}}), f"releases.{first}.printed")
        r(lambda d: row(d)["printed"]["120010"].update({"percent": None}), f"releases.{first}.printed.120010.percent")

    def test_schedule_is_not_a_release(self):
        text = self.refuse(C.load_releases, self.raw,
                           lambda d: d["releases"]["1999-12"].update({"printed_date": "2026-12-14"}),
                           "releases.1999-12.printed_date")
        self.assertIn("a schedule is not a release", text)
        self.assertNotIn("2026-12-14", text)
        # on the same day it is read is not a schedule
        data = copy.deepcopy(self.raw)
        data["releases"]["1999-12"].update({"printed_date": "2026-12-13", "read_on": "2026-12-13"})
        C.load_releases(self.write(data))

    def test_printed_date_must_follow_the_index_month(self):
        for bad in ("1999-12-31", "1999-12-01", "1999-11-15", "not-a-date", "2000-02-30"):
            text = self.refuse(C.load_releases, self.raw,
                               lambda d, bad=bad: d["releases"]["1999-12"].update({"printed_date": bad}),
                               "releases.1999-12.printed_date")
            self.assertNotIn(bad, text)
        data = copy.deepcopy(self.raw)
        data["releases"]["1999-12"]["printed_date"] = "2000-01-01"
        C.load_releases(self.write(data))


class RegimesTests(Base):
    @classmethod
    def setUpClass(cls):
        cls.regimes = C.load_regimes(C.REGIMES_FILE)
        cls.raw = json.loads(C.REGIMES_FILE.read_bytes())

    def test_regime_of(self):
        r = self.regimes
        self.assertNotEqual(C.regime_of(r, "1998-12")["measurement_era"], C.regime_of(r, "1999-01")["measurement_era"])
        self.assertEqual(C.regime_of(r, "1999-01")["measurement_era"], C.regime_of(r, "2026-10")["measurement_era"])
        self.assertEqual(C.regime_of(r, "1951-09")["measurement_era"], C.regime_of(r, "1998-12")["measurement_era"])
        self.assertEqual(C.regime_of(r, "1985-07")["regime"]["id"], "stabilization")
        self.assertEqual(C.regime_of(r, "1985-06")["regime"]["id"], "representative-rate")
        self.assertEqual(C.regime_of(r, "1977-09")["regime"]["id"], "official-rate")
        self.assertEqual(C.regime_of(r, "1977-10")["regime"]["id"], "representative-rate")
        self.assertEqual(C.regime_of(r, "1991-12")["regime"]["id"], "stabilization")
        self.assertEqual(C.regime_of(r, "1992-01")["regime"]["id"], "first-targets")
        self.assertEqual(C.regime_of(r, "1997-06")["regime"]["id"], "first-targets")
        self.assertEqual(C.regime_of(r, "1997-07")["regime"]["id"], "band-widened")
        self.assertEqual(C.regime_of(r, "2002-12")["regime"]["id"], "band-widened")
        self.assertEqual(C.regime_of(r, "2003-01")["regime"]["id"], "current-target")
        self.assertEqual(C.regime_of(r, "2026-10")["regime"]["id"], "current-target")
        for period in ("1951-09", "1985-07", "2026-10"):
            got = C.regime_of(r, period)
            self.assertEqual(set(got), {"regime", "measurement_era"})
            for part in got.values():
                self.assertEqual(set(part), {"id", "words"})
                self.assertTrue(part["words"].strip())
        for bad in ("2025", "2025-13", None):
            with self.assertRaises(ValueError):
                C.regime_of(r, bad)

    def test_regimes_cover_every_month(self):
        spans = [(e["from"], e["to"]) for e in self.raw["regimes"]]
        self.assertIsNone(spans[0][0])
        self.assertIsNone(spans[-1][1])
        self.assertEqual(len(spans), 6)

    def test_breaks(self):
        found = C.breaks(self.regimes)
        kinds = {(e["kind"], e["from"]) for e in found}
        self.assertIn(("measurement_break", "1999-01"), kinds)
        self.assertIn(("data_scale", "1985-01"), kinds)
        self.assertTrue(all(e["kind"] in ("measurement_break", "data_scale") for e in found))
        scale = [e for e in found if e["kind"] == "data_scale"][0]
        self.assertEqual(scale["to"], "1985-12")
        self.assertTrue(all(e["source"] for e in found))

    def test_entries_and_weights_agree(self):
        entries = self.regimes["entries"]
        kinds = {e["kind"] for e in entries}
        self.assertEqual(kinds, {"measurement_break", "data_scale", "weights_set", "definition_change", "imputation"})
        by_kind = lambda k: [e for e in entries if e["kind"] == k]
        self.assertEqual({e["from"] for e in by_kind("imputation")}, {"2020-03", "2023-10"})
        self.assertEqual([e["from"] for e in by_kind("definition_change")], ["2025-01"])
        weights = C.load_weights(C.WEIGHTS_FILE)
        self.assertEqual([e["from"] for e in by_kind("weights_set")], [s["effective"] for s in weights["sets"]])
        for e in entries:
            self.assertTrue(e["source"].strip())
        self.assertEqual(self.regimes["sha256"], hashlib.sha256(C.REGIMES_FILE.read_bytes()).hexdigest())
        self.assertEqual(self.raw["version"], "israel-regimes-0.1")
        self.assertNotIn(b"\r\n", C.REGIMES_FILE.read_bytes())

    def test_refusals_name_the_field(self):
        r = lambda m, n: self.refuse(C.load_regimes, self.raw, m, n)
        r(lambda d: d.update({SENTINEL: 1}), "regimes file")
        r(lambda d: d.update({"version": SENTINEL}), "version")
        r(lambda d: d["regimes"][2].update({SENTINEL: 1}), "regimes[2]")
        r(lambda d: d["regimes"][2].update({"from": SENTINEL}), "regimes[2].from")
        r(lambda d: d["regimes"][2].update({"words": ""}), "regimes[2].words")
        r(lambda d: d["regimes"][2].update({"id": d["regimes"][1]["id"]}), "regimes[2].id")
        # a gap or an overlap between regimes
        r(lambda d: d["regimes"][2].update({"from": "1986-01"}), "regimes[2].from")
        r(lambda d: d["regimes"][0].update({"from": "1951-09"}), "regimes[0].from")
        r(lambda d: d["regimes"][-1].update({"to": "2030-12"}), "regimes[5].to")
        r(lambda d: d["entries"][0].update({SENTINEL: 1}), "entries[0]")
        r(lambda d: d["entries"][0].update({"kind": SENTINEL}), "entries[0].kind")
        r(lambda d: d["entries"][0].update({"from": "2031-01", "to": "2030-01"}), "entries[0]")
        r(lambda d: d["entries"][0].update({"source": ""}), "entries[0].source")
        r(lambda d: d["entries"][1].update({"id": d["entries"][0]["id"]}), "entries[1].id")
        brk = lambda d: [e for e in d["entries"] if e["kind"] == "measurement_break"][0]
        r(lambda d: brk(d).pop("era_after"), "era_after")
        r(lambda d: brk(d)["era_before"].update({"words": ""}), "era_before.words")
        scale = lambda d: [e for e in d["entries"] if e["kind"] == "data_scale"][0]
        r(lambda d: scale(d).update({"era_after": {"id": "x", "words": "x"}}), "entries[")


if __name__ == "__main__":
    unittest.main()
