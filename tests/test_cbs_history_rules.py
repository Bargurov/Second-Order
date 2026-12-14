"""The CBS long-history rules file and its strict reader. No network; the committed file and synthetic edits only."""
import copy
import hashlib
import json
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path

from second_order import cbs_history_rules as R

ROOT = Path(__file__).resolve().parent.parent
FIXTURE = ROOT / "tests" / "fixtures" / "cbs-history-rules" / "0.1.json"
SENTINEL = "ZZ-SENTINEL-VALUE"


def grow_problems(pinned: dict, current: dict) -> list[str]:
    """Why `current` is not a growth of `pinned` (empty when it is). The rules file may only grow: a series,
    name, base, definition, null-change month or count-excess entry is appended, never edited or removed.
    A definition may close (its `to` going from null to a month) when a later one is appended."""
    problems = []
    if pinned.get("rules_version") != current.get("rules_version"):
        problems.append("rules_version")
    for code, old in pinned["series"].items():
        new = current["series"].get(code)
        if new is None:
            problems.append(f"series.{code}: removed")
            continue
        for key in ("code", "name_he", "catalogue_first", "first_served"):
            if old[key] != new[key]:
                problems.append(f"series.{code}.{key}: changed")
        for key in ("names", "bases", "count_excess"):
            if new[key][:len(old[key])] != old[key]:
                problems.append(f"series.{code}.{key}: an earlier entry changed")
        for field in ("percent", "percent_year"):
            if new["null_changes"][field][:len(old["null_changes"][field])] != old["null_changes"][field]:
                problems.append(f"series.{code}.null_changes.{field}: an earlier entry changed")
        for i, entry in enumerate(old["definitions"]):
            later = new["definitions"][i] if i < len(new["definitions"]) else None
            if later is None:
                problems.append(f"series.{code}.definitions[{i}]: removed")
            elif later != entry and not (entry["to"] is None and {**later, "to": None} == entry):
                problems.append(f"series.{code}.definitions[{i}]: changed")
    return problems


class RulesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rules = R.load_rules()
        cls.raw = json.loads(R.RULES_FILE.read_bytes())

    def write(self, data) -> Path:
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: [p.unlink() for p in tmp.iterdir()] or tmp.rmdir())
        path = tmp / "rules.json"
        path.write_bytes((json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
        return path

    def test_committed_rules_load(self):
        self.assertEqual(R.RULES_VERSION, "cbs-history-rules-0.1")
        self.assertEqual(sorted(self.rules["series"]), ["110045", "120010", "140690"])
        counts = {code: len(s["bases"]) for code, s in self.rules["series"].items()}
        self.assertEqual(counts, {"120010": 23, "140690": 18, "110045": 10})
        self.assertEqual(self.rules["sha256"], hashlib.sha256(R.RULES_FILE.read_bytes()).hexdigest())
        self.assertIn("Fuel, chagingand and oils for vehicles", R.accepted_names(self.rules, 140690))
        self.assertEqual(R.accepted_names(self.rules, 110045), ["The index, excluding energy"])
        self.assertEqual(R.series_rules(self.rules, 110045)["first_served"], "2007-02")
        self.assertNotIn(b"\r\n", R.RULES_FILE.read_bytes())

    def test_base_identity_1985(self):
        one = R.base_identity(self.rules, 120010, "1984-12", "Average 1980")
        self.assertEqual(one["scale"], Fraction(1))
        self.assertEqual(one["id"], "avg1980")
        scaled = R.base_identity(self.rules, 120010, "1985-06", "Average 1980")
        self.assertEqual(scaled["scale"], Fraction(1, 100))
        self.assertEqual(scaled["id"], "avg1980-1985")
        self.assertIsNone(R.base_identity(self.rules, 120010, "1986-01", "Average 1980"))
        self.assertTrue(R.known_label(self.rules, 120010, "Average 1980"))
        self.assertFalse(R.known_label(self.rules, 120010, "Average 2026"))
        self.assertEqual(R.base_identity(self.rules, 120010, "1986-01", "Average 1985")["scale"], Fraction(1))
        self.assertIsNone(R.base_identity(self.rules, 120010, "1951-08", "September 1951"))
        self.assertEqual(R.base_identity(self.rules, 140690, "1985-01", "Average 1980")["id"], "avg1980-1985")
        self.assertEqual(R.base_identity(self.rules, 120010, "1959-02", "January 1959")["id"], "jan1959")

    def test_older_labels(self):
        older = R.older_labels(self.rules, 120010, "Average 2024")
        self.assertEqual(len(older), 21)
        self.assertEqual(older.count("Average 1980"), 1)
        self.assertEqual(older[0], "Average 2022")
        self.assertEqual(older[-1], "September 1951")
        self.assertEqual(len(R.older_labels(self.rules, 140690, "Average 2024")), 16)
        self.assertEqual(R.older_labels(self.rules, 120010, "September 1951"), [])

    def test_null_allowed(self):
        n = R.null_allowed
        self.assertTrue(n(self.rules, 120010, "1951-09", "percent"))
        self.assertFalse(n(self.rules, 120010, "1951-10", "percent"))
        self.assertTrue(n(self.rules, 120010, "1952-08", "percent_year"))
        self.assertFalse(n(self.rules, 120010, "1952-09", "percent_year"))
        self.assertFalse(n(self.rules, 110045, "2007-02", "percent"))
        self.assertTrue(n(self.rules, 110045, "2007-02", "percent_year"))
        self.assertFalse(n(self.rules, 110045, "2008-01", "percent_year"))
        self.assertTrue(n(self.rules, 140690, "1983-12", "percent_year"))
        with self.assertRaises(ValueError):
            n(self.rules, 120010, "1951-09", "value")

    def test_count_excess(self):
        self.assertEqual(R.count_excess(self.rules, 110045, 2000), 1)
        self.assertEqual(R.count_excess(self.rules, 110045, 2010), 0)
        self.assertEqual(R.count_excess(self.rules, 120010, 2000), 0)

    def test_decades(self):
        self.assertEqual(R.decades(self.rules, 140690, "2026-10"), [1980, 1990, 2000, 2010, 2020])
        self.assertEqual(R.decades(self.rules, 120010, "1951-09"), [1950])
        self.assertEqual(R.decades(self.rules, 110045, "2026-10"), [2000, 2010, 2020])
        self.assertEqual(R.decades(self.rules, 110045, "1999-12"), [])

    def test_definition_in_force(self):
        self.assertEqual(R.definition(self.rules, 140690, "2024-12")["id"], "fuel-oils")
        self.assertEqual(R.definition(self.rules, 140690, "2025-01")["id"], "fuel-charging-oils")
        self.assertEqual(R.definition(self.rules, 110045, "2024-12")["id"], "excluded-without-charging")
        self.assertEqual(R.definition(self.rules, 110045, "2026-10")["id"], "excluded-with-charging")
        self.assertEqual(R.definition(self.rules, 120010, "1999-01")["id"], "cpi-general")
        with self.assertRaises(R.RulesRefused):
            R.definition(self.rules, 140690, "1982-12")

    def refused(self, mutate, needle):
        data = copy.deepcopy(self.raw)
        mutate(data)
        with self.assertRaises(R.RulesRefused) as caught:
            R.load_rules(self.write(data))
        text = str(caught.exception)
        self.assertIn(needle, text)
        self.assertNotIn(SENTINEL, text)
        return text

    def test_refusals_name_the_field(self):
        s = lambda d: d["series"]["120010"]
        self.refused(lambda d: s(d).update({SENTINEL: 1}), "series.120010")
        self.refused(lambda d: d.update({SENTINEL: 1}), "rules file")
        self.refused(lambda d: s(d)["bases"][3].update({SENTINEL: 1}), "series.120010.bases[3]")
        # overlapping pair: the 4th identity starts where the 3rd does
        self.refused(lambda d: s(d)["bases"][3].update({"first": s(d)["bases"][2]["first"]}), "series.120010.bases[3].first")
        # a gap: the first identity no longer starts at the catalogue's first month
        self.refused(lambda d: s(d)["bases"][0].update({"first": "1951-10"}), "series.120010.bases[0].first")
        for bad in ("0", "-1/100", "1/0", "0.5", SENTINEL, "1/100/2", 1):
            self.refused(lambda d, bad=bad: s(d)["bases"][5].update({"scale": bad}), "series.120010.bases[5].scale")
        # a first after last
        self.refused(lambda d: s(d)["definitions"][0].update({"from": "2031-01", "to": "2030-01"}),
                     "series.120010.definitions[0]")
        self.refused(lambda d: s(d)["null_changes"]["percent_year"][0].update({"from": "2031-01", "to": "2030-12"}),
                     "series.120010.null_changes.percent_year[0]")
        self.refused(lambda d: s(d)["bases"][2].update({"first": SENTINEL}), "series.120010.bases[2].first")
        self.refused(lambda d: s(d)["names"].append(5), "series.120010.names[1]")
        self.refused(lambda d: s(d)["count_excess"].append({"decade": 1955, "most": 1, "evidence": "x"}),
                     "series.120010.count_excess[0].decade")
        self.refused(lambda d: d["series"]["140690"]["definitions"][1].update({"id": "fuel-oils"}),
                     "series.140690.definitions[1].id")

    def test_malformed_files_are_refused_without_values(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: [p.unlink() for p in tmp.iterdir()] or tmp.rmdir())
        path = tmp / "r.json"
        path.write_bytes(b'{"rules_version": "' + SENTINEL.encode() + b'", "series": {}}')
        with self.assertRaises(R.RulesRefused) as caught:
            R.load_rules(path)
        self.assertIn("rules_version", str(caught.exception))
        self.assertNotIn(SENTINEL, str(caught.exception))
        path.write_bytes(b"not json " + SENTINEL.encode())
        with self.assertRaises(R.RulesRefused) as caught:
            R.load_rules(path)
        self.assertNotIn(SENTINEL, str(caught.exception))
        path.write_bytes(b'{"rules_version": "cbs-history-rules-0.1", "series": {}, "series": {}}')
        with self.assertRaises(R.RulesRefused):
            R.load_rules(path)

    def test_rules_only_grow(self):
        latest = FIXTURE.with_name("0.1-20261214.json")
        self.assertEqual(latest.read_bytes(), R.RULES_FILE.read_bytes())
        pinned = json.loads(FIXTURE.read_text(encoding="utf-8"))
        current = json.loads(R.RULES_FILE.read_text(encoding="utf-8"))
        self.assertEqual(grow_problems(pinned, current), [])
        # appending passes
        grown = copy.deepcopy(current)
        s = grown["series"]["120010"]
        s["bases"].append({"id": "avg2026", "label": "Average 2026", "first": "2027-01", "scale": "1", "source": "x"})
        s["names"].append("A second name")
        grown["series"]["110045"]["names"].append("Another name")
        s["null_changes"]["percent"].append({"from": "2031-01", "to": "2031-01", "source": "x"})
        s["count_excess"].append({"decade": 2030, "most": 1, "evidence": "x"})
        g = grown["series"]["140690"]["definitions"]
        g[-1]["to"] = "2031-12"
        g.append({"id": "later", "from": "2032-01", "to": None, "text": "x", "source": "x"})
        grown["series"]["999999"] = copy.deepcopy(current["series"]["120010"])
        self.assertEqual(grow_problems(pinned, grown), [])
        # editing or removing an earlier entry fails
        def edits(mutate):
            changed = copy.deepcopy(current)
            mutate(changed)
            self.assertNotEqual(grow_problems(pinned, changed), [])
        edits(lambda c: c["series"]["120010"]["bases"][4].update({"first": "1977-02"}))
        edits(lambda c: c["series"]["120010"]["bases"].pop(0))
        edits(lambda c: c["series"]["120010"]["names"].__setitem__(0, "Renamed"))
        edits(lambda c: c["series"]["110045"]["count_excess"][0].update({"most": 2}))
        edits(lambda c: c["series"]["110045"]["null_changes"]["percent_year"][0].update({"to": "2007-11"}))
        edits(lambda c: c["series"]["140690"]["definitions"][0].update({"text": "other"}))
        edits(lambda c: c["series"]["140690"]["definitions"][0].update({"to": "2024-11"}))
        edits(lambda c: c["series"].pop("110045"))
        edits(lambda c: c["series"]["120010"].update({"first_served": "1951-10"}))


if __name__ == "__main__":
    unittest.main()
