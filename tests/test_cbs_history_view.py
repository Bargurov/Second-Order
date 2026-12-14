"""The long-history view: versions, conditions, first-held times, verified releases, chain versions and vintages.

Worlds are built through `cbs_history.refresh` with fake fetches, never by hand-written records. SYNTHETIC months
2031-2059, except the cases that must reproduce a documented shape on the committed content files (the January 1999
measurement break, the December 1999 release, 140690's January 2025 definition): their values are fictional."""
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest

from second_order import cbs_history as h
from second_order import cbs_history_view as v
from second_order.cbs_history_rules import definition, load_rules
from second_order.israel_history_content import load_regimes, load_releases, regime_of
from tests.cbs_history_fakes import JSON_TYPE, chain_answer, fetch_from, row, rules_world, window_answer

CODE = 120010
APRIL = datetime(2031, 4, 1, tzinfo=timezone.utc)
LATE_APRIL = datetime(2031, 4, 20, tzinfo=timezone.utc)
WORDS = "printed change not provided by CBS"
EXCESS = "CBS's count states one more month than it served"
LINKS = [("Average 2032", "1.050"), ("Average 2030", "1.100")]
CONDITIONS = ("unverifiable", "never_requested", "refused", "outside_window", "missing_in_comparable", "not_listed",
              "provider_null", "null_to_value", "value_to_null", "revised", "held")
VIEW_KEYS = {"view_version", "series", "state", "problem", "last_attempt", "last_success", "months", "base_conflicts",
             "chain", "coverage", "retrieval_facts", "linked", "retrievals"}
MONTH_KEYS = {"period", "base_id", "base_label", "definition", "regime", "measurement_era", "condition", "notes",
              "published", "published_basis", "first_held_at", "versions"}
VERSION_KEYS = {"version", "value", "percent", "percent_year", "retrieved_at", "retrieval", "request_url",
                "body_sha256", "last_held_at"}
CHAIN_KEYS = {"version", "coefficients", "base_label", "period", "retrieved_at", "retrieval", "last_held_at"}
VINTAGE_KEYS = {"vintage_id", "kind", "source", "retrieved_at", "published", "published_basis", "server_last_modified",
                "provider_prepared", "window", "state", "problem", "record_changed", "observations"}
LINKED_KEYS = {"verified", "checked", "ties", "mismatches", "not_reproducible", "unlinked"}
RETRIEVAL_KEYS = {"retrieval", "kind", "decade", "outcome", "started_at", "finished_at", "request_url", "body_sha256",
                  "detail", "extras"}


def utc(*parts) -> datetime:
    return datetime(*parts, tzinfo=timezone.utc)


def stamp(moment: datetime) -> str:
    return moment.isoformat(timespec="seconds")


def r31(month: int, value: str, percent: str = "0.3") -> dict:
    """A 2031 row on "Average 2030": no 12-month change (allowed all 2031), no monthly change in January."""
    return row(2031, month, value, percent=None if month == 1 else percent, percent_year=None)


THREE = (r31(1, "100.0"), r31(2, "100.3"), r31(3, "100.6"))


def overwrite(path: Path, data: bytes):
    """Tamper with a write-once file (stored read-only): remove it, write it again."""
    os.chmod(path, 0o600)
    path.unlink()
    path.write_bytes(data)


class World(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: shutil.rmtree(self.tmp, ignore_errors=True))
        self.rules = load_rules(rules_world(self.tmp))
        self.folder = self.tmp / "data" / "120010"

    def fresh(self, name: str):
        self.folder = self.tmp / name / "120010"

    def window(self, decade: int, when: datetime, *rows, total_items=None, status=200):
        body = window_answer(*rows, total_items=total_items)
        fetch = fetch_from({h.window_url(CODE, decade): h.Answer(status, JSON_TYPE, body)})
        result = h.refresh(self.folder, CODE, "window", decade, fetch, lambda: when, self.rules)
        self.assertEqual(result["outcome"], "ok" if status == 200 else "failed", result["detail"])
        return result

    def chain(self, period: str, base: str, links, when: datetime):
        fetch = fetch_from({h.chain_url(CODE): h.Answer(200, JSON_TYPE, chain_answer("120010", period, base, links))})
        result = h.refresh(self.folder, CODE, "chain", None, fetch, lambda: when, self.rules)
        self.assertEqual(result["outcome"], "ok", result["detail"])
        return result

    def view(self, **kw):
        return v.view(self.folder, CODE, self.rules, **kw)

    @staticmethod
    def month(view: dict, period: str) -> dict:
        return next(m for m in view["months"] if m["period"] == period)

    def committed(self, when=utc(2031, 3, 1)):
        """120010 on the committed rules file: one 1990s window listing 1998-12, 1999-01 and 1999-12 (values
        fictional), retrieved in 2031."""
        rules = load_rules()
        folder = self.tmp / "committed" / "120010"
        body = window_answer(row(1998, 12, "100.0", "0.1", "8.6", base="Average 1993"),
                             row(1999, 1, "100.2", "0.2", "8.5", base="Average 1998"),
                             row(1999, 12, "101.3", "0.1", "1.3", base="Average 1998"),
                             name=rules["series"]["120010"]["names"][0])
        fetch = fetch_from({h.window_url(CODE, 1990): h.Answer(200, JSON_TYPE, body)})
        result = h.refresh(folder, CODE, "window", 1990, fetch, lambda: when, rules)
        self.assertEqual(result["outcome"], "ok", result["detail"])
        return folder, rules

    def releases(self) -> dict:
        """A SYNTHETIC releases file: a release header with number and time (2031-01), a monthly issue (2031-02), a
        header quoting no time (2031-03), a header with time and no number in summer time (2031-04)."""
        url = "https://example.org/synthetic/{}.pdf"
        rows = {
            "2031-01": {"number": "012/2031", "printed_date": "2031-02-14", "printed_time": "13:30",
                        "url": url.format("r-2031-01"), "read_on": "2031-03-01", "evidence": "release header",
                        "printed": {}},
            "2031-02": {"number": None, "printed_date": None, "printed_time": None, "url": url.format("m-2031-03"),
                        "read_on": "2031-04-01", "evidence": "price statistics monthly",
                        "printed": {"120010": {"value": "100.3"}}},
            "2031-03": {"number": "101/2031", "printed_date": "2031-04-15", "printed_time": None,
                        "url": url.format("r-2031-03"), "read_on": "2031-05-01", "evidence": "release header",
                        "printed": {}},
            "2031-04": {"number": None, "printed_date": "2031-05-15", "printed_time": "18:30",
                        "url": url.format("r-2031-04"), "read_on": "2031-06-01", "evidence": "release header",
                        "printed": {}},
        }
        path = self.tmp / "releases.json"
        path.write_bytes(json.dumps({"version": "cbs-cpi-releases-0.1", "releases": rows}).encode("utf-8"))
        return load_releases(path)


class TestVersions(World):
    def test_versions_like_cbs_cpi(self):
        self.window(2030, APRIL, *THREE)
        self.window(2030, LATE_APRIL, *THREE)
        view = self.view()
        self.assertEqual(set(view), VIEW_KEYS)
        self.assertEqual((view["view_version"], view["series"], view["state"], view["problem"]),
                         ("cbs-history-view-0.1", CODE, "ok", None))
        month = self.month(view, "2031-02")
        self.assertEqual(set(month), MONTH_KEYS)
        self.assertEqual(len(month["versions"]), 1)
        version = month["versions"][0]
        self.assertEqual(set(version), VERSION_KEYS)
        record = h.read_records(self.folder, self.rules)[0]
        self.assertEqual(version, {"version": 1, "value": "100.3", "percent": "0.3", "percent_year": None,
                                   "retrieved_at": stamp(APRIL), "retrieval": 1,
                                   "request_url": h.window_url(CODE, 2030), "body_sha256": record["body_sha256"],
                                   "last_held_at": stamp(LATE_APRIL)})
        self.assertEqual((month["base_id"], month["base_label"], month["condition"]),
                         ("avg2030", "Average 2030", "held"))
        self.assertEqual(view["last_attempt"], {"retrieval": 2, "kind": "window", "decade": 2030,
                                                "started_at": stamp(LATE_APRIL), "finished_at": stamp(LATE_APRIL),
                                                "outcome": "ok", "detail": None,
                                                "counts": {"new": 0, "unchanged": 3, "changed": 0}})
        # a changed value is the next version; the other months only move their last_held_at
        may = utc(2031, 5, 2)
        self.window(2030, may, THREE[0], r31(2, "100.4"), THREE[2])
        view = self.view()
        month = self.month(view, "2031-02")
        self.assertEqual([x["version"] for x in month["versions"]], [1, 2])
        self.assertEqual(month["versions"][0]["last_held_at"], stamp(LATE_APRIL))
        self.assertEqual((month["versions"][1]["value"], month["versions"][1]["retrieval"],
                          month["versions"][1]["retrieved_at"]), ("100.4", 3, stamp(may)))
        self.assertEqual(month["condition"], "revised")
        self.assertEqual(self.month(view, "2031-01")["condition"], "held")
        self.assertEqual(self.month(view, "2031-01")["versions"][0]["last_held_at"], stamp(may))
        self.assertEqual(view["last_attempt"]["counts"], {"new": 0, "unchanged": 2, "changed": 1})
        # the same number written with another trailing zero is the same content (compared as Decimals)
        self.window(2030, utc(2031, 5, 3), THREE[0], r31(2, "100.40", "0.30"), THREE[2])
        self.assertEqual(len(self.month(self.view(), "2031-02")["versions"]), 2)


class TestConditions(World):
    def test_conditions(self):
        self.assertEqual(v.CONDITIONS, CONDITIONS)
        in_2040 = row(2040, 1, "100.0", base="Average 2034")
        worlds = {
            "held": lambda: self.window(2030, APRIL, *THREE),
            "revised": lambda: (self.window(2030, APRIL, *THREE),
                                self.window(2030, LATE_APRIL, THREE[0], r31(2, "100.4"), THREE[2])),
            "missing_in_comparable": lambda: (self.window(2030, APRIL, *THREE),
                                              self.window(2030, LATE_APRIL, THREE[0], THREE[2])),
            "not_listed": lambda: self.window(2030, APRIL, THREE[0], THREE[2]),
            "refused": lambda: (self.window(2030, utc(2041, 2, 1), status=500),
                                self.window(2040, utc(2041, 2, 1), in_2040)),
            "outside_window": lambda: self.window(2040, utc(2041, 2, 1), in_2040),
            "never_requested": lambda: self.chain("2031-03", "Average 2030", [], APRIL),
        }
        for condition, build in worlds.items():
            with self.subTest(condition=condition):
                self.fresh(condition)
                build()
                self.assertEqual(self.month(self.view(), "2031-02")["condition"], condition)
        # coverage counts every condition, zeros included, in the Hub's order
        self.fresh("refused")
        coverage = self.view()["coverage"]
        self.assertEqual(list(coverage["months_by_condition"]), list(CONDITIONS))
        expected = dict.fromkeys(CONDITIONS, 0)
        expected.update(refused=108, held=1)  # 2031-01 .. 2039-12 refused; 2040-01 held
        self.assertEqual(coverage, {"first": "2040-01", "last": "2040-01", "served": 1,
                                    "months_by_condition": expected})

    def test_metadata_integrity_on_a_count_difference_of_two(self):
        self.rules = load_rules(rules_world(self.tmp, count_excess=((2040, 2),)))
        self.window(2040, utc(2050, 1, 20), row(2041, 2, "100.0", base="Average 2034"), total_items=3)
        facts = self.view()["retrieval_facts"]
        self.assertEqual(len(facts), 1)
        self.assertEqual(facts[0]["words"], "CBS's count states 2 more months than it served")

    def test_count_excess_month_is_not_listed(self):
        """110045's shape: a decade answer whose count states one more month than it served (2007-01 there; 2047-01
        here). The literal 238/237 of the full answer cannot occur in one decade's window (120 months at most)."""
        rows = [row(y, m, "100.0", percent="0.0", percent_year="0.0", base="Average 2034")
                for y in range(2040, 2050) for m in range(1, 13) if (y, m) != (2047, 1)]
        self.assertEqual(len(rows), 119)
        self.window(2040, utc(2050, 1, 20), *rows, total_items=120)
        self.chain("2049-12", "Average 2034", LINKS, utc(2050, 1, 21))
        view = self.view()
        self.assertEqual(self.month(view, "2047-01")["condition"], "not_listed")
        self.assertEqual(self.month(view, "2047-02")["condition"], "held")
        self.assertEqual(self.month(view, "2035-06")["condition"], "outside_window")
        self.assertEqual(view["retrieval_facts"], [{"retrieval": 1, "decade": 2040, "declared_total": 120,
                                                    "served": 119, "words": EXCESS}])
        self.assertEqual(view["retrievals"][0]["extras"], {"declared_total": 120, "served": 119})
        self.assertEqual(view["coverage"]["served"], 119)
        linked = view["linked"]
        self.assertTrue(linked["verified"])
        missing = {(e["period"], e["field"]) for e in linked["not_reproducible"]}
        self.assertTrue({("2047-02", "percent"), ("2048-01", "percent_year")} <= missing)
        self.assertNotIn("2047-01", [e["period"] for e in linked["unlinked"]])

    def test_outside_window_vs_never_requested(self):
        self.fresh("nothing")
        view = self.view()
        self.assertEqual((view["state"], view["months"], view["chain"], view["linked"]),
                         ("never_refreshed", [], {"versions": []}, None))
        self.assertEqual(view["coverage"], {"first": None, "last": None, "served": 0,
                                            "months_by_condition": dict.fromkeys(CONDITIONS, 0)})
        # a chain answer and no window record: every month of the range is never_requested
        self.fresh("chain-only")
        self.chain("2031-03", "Average 2030", [], APRIL)
        view = self.view()
        self.assertEqual([m["period"] for m in view["months"]], ["2031-01", "2031-02", "2031-03"])
        self.assertEqual({m["condition"] for m in view["months"]}, {"never_requested"})
        # 2030 and 2050 requested, 2040 never: its months are outside_window, never never_requested
        self.fresh("gap")
        self.window(2030, APRIL, *THREE)
        self.window(2050, utc(2051, 2, 1), row(2050, 1, "100.0", base="Average 2034"))
        view = self.view()
        self.assertEqual(view["months"][-1]["period"], "2050-01")
        self.assertEqual(self.month(view, "2045-06")["condition"], "outside_window")
        self.assertEqual(self.month(view, "2031-02")["condition"], "held")
        # the April 2031 answer could not list June 2031: no record covers it, and it is never read as missing
        self.assertEqual(self.month(view, "2031-06")["condition"], "outside_window")
        self.assertEqual(view["coverage"]["months_by_condition"]["never_requested"], 0)
        # a later, shorter answer of the same decade implies no deletion
        self.window(2030, LATE_APRIL, THREE[0], THREE[1])
        self.assertEqual(self.month(self.view(), "2031-03")["condition"], "held")
        # failed windows only: no month is listed, so the view holds no month range
        self.fresh("failed-only")
        self.window(2030, APRIL, status=500)
        view = self.view()
        self.assertEqual((view["state"], view["months"]), ("failed", []))
        self.assertEqual(view["last_attempt"]["detail"], "HTTP 500 from CBS.")
        self.assertIsNone(view["last_success"])

    def test_null_change_is_a_note(self):
        self.window(2030, APRIL, row(2031, 1, "100.0", percent=None, percent_year=None),
                    row(2031, 2, "100.3", percent="0.3", percent_year=None),
                    row(2031, 3, "100.6", percent="0.3", percent_year="2.6"))
        view = self.view()
        self.assertEqual(self.month(view, "2031-01")["notes"], [{"field": "percent", "words": WORDS},
                                                                {"field": "percent_year", "words": WORDS}])
        self.assertEqual(self.month(view, "2031-02")["notes"], [{"field": "percent_year", "words": WORDS}])
        self.assertEqual(self.month(view, "2031-03")["notes"], [])
        self.assertEqual({m["condition"] for m in view["months"]}, {"held"})
        self.assertEqual(self.month(view, "2031-01")["versions"][0]["percent"], None)
        self.assertEqual(view["coverage"]["months_by_condition"]["provider_null"], 0)


class TestBasesAndChains(World):
    def test_base_conflict_is_not_a_revision(self):
        self.window(2030, APRIL, *THREE)
        before = self.month(self.view(), "2031-02")["versions"]
        # a later answer serves 2031-02 under a known label outside its months ("Average 2032" starts 2033-01)
        may = utc(2031, 5, 1)
        self.window(2030, may, THREE[0], row(2031, 2, "98.0", percent="0.3", percent_year=None, base="Average 2032"),
                    THREE[2], r31(4, "100.9"))
        self.chain("2031-04", "Average 2030", [], utc(2031, 5, 2))
        view = self.view()
        self.assertEqual(view["base_conflicts"], [{"period": "2031-02", "base_ids": ["avg2030", None],
                                                   "retrievals": [1, 2]}])
        month = self.month(view, "2031-02")
        self.assertEqual(month["versions"], before)
        self.assertEqual((month["base_id"], month["base_label"], month["condition"]),
                         ("avg2030", "Average 2030", "held"))
        self.assertEqual(view["coverage"]["months_by_condition"]["revised"], 0)
        linked = view["linked"]
        self.assertEqual(linked["unlinked"], [{"period": "2031-02", "base_id": None}])
        self.assertEqual((linked["verified"], linked["checked"], linked["mismatches"], linked["not_reproducible"]),
                         (True, 1, [], []))  # only 2031-04 against 2031-03; nothing touches 2031-02

    def test_chain_versions(self):
        self.chain("2035-03", "Average 2034", LINKS, utc(2035, 4, 1))
        self.chain("2035-04", "Average 2034", LINKS, utc(2035, 5, 1))  # identical links, a later month
        versions = self.view()["chain"]["versions"]
        self.assertEqual(versions, [{"version": 1,
                                     "coefficients": [{"base_label": "Average 2032", "coeff": "1.050"},
                                                      {"base_label": "Average 2030", "coeff": "1.100"}],
                                     "base_label": "Average 2034", "period": "2035-03",
                                     "retrieved_at": stamp(utc(2035, 4, 1)), "retrieval": 1,
                                     "last_held_at": stamp(utc(2035, 5, 1))}])
        changed = [("Average 2032", "1.051"), ("Average 2030", "1.100")]
        self.chain("2035-05", "Average 2034", changed, utc(2035, 6, 1))
        later = self.view()["chain"]["versions"]
        self.assertEqual(later[0], versions[0])
        self.assertEqual(set(later[1]), CHAIN_KEYS)
        self.assertEqual((later[1]["version"], later[1]["retrieval"], later[1]["coefficients"][0]["coeff"]),
                         (2, 3, "1.051"))
        self.chain("2035-06", "Average 2034", changed, utc(2035, 7, 1))
        final = self.view()["chain"]["versions"]
        self.assertEqual(len(final), 2)
        self.assertEqual(final[1]["last_held_at"], stamp(utc(2035, 7, 1)))
        self.assertEqual(self.view()["last_attempt"]["counts"], {"links": 2})

    def test_chain_as_at(self):
        self.window(2030, utc(2035, 3, 1), row(2035, 1, "100.0", base="Average 2034"))
        self.assertIsNone(v.chain_as_at(self.view(), utc(2059, 1, 1)))
        self.chain("2035-03", "Average 2034", LINKS, utc(2035, 4, 1))
        self.chain("2035-05", "Average 2034", [("Average 2032", "1.051"), ("Average 2030", "1.100")],
                   utc(2035, 6, 1))
        view = self.view()
        self.assertIsNone(v.chain_as_at(view, utc(2035, 3, 31, 23, 59, 59)))
        self.assertEqual(v.chain_as_at(view, utc(2035, 4, 1))["version"], 1)
        self.assertEqual(v.chain_as_at(view, utc(2035, 5, 31))["version"], 1)
        self.assertEqual(v.chain_as_at(view, utc(2035, 6, 1))["version"], 2)
        self.assertEqual(v.chain_as_at(view, utc(2035, 6, 1)), view["chain"]["versions"][1])
        with self.assertRaises(ValueError):
            v.chain_as_at(view, datetime(2035, 6, 1))

    def test_linked_uses_the_newest_chain(self):
        self.window(2030, utc(2035, 2, 1), row(2034, 12, "104.0", "0.2", "2.0", base="Average 2032"),
                    row(2035, 1, "100.0", "1.0", "2.0", base="Average 2034"))
        self.assertIsNone(self.view()["linked"])
        self.chain("2035-01", "Average 2034", LINKS, utc(2035, 2, 2))
        linked = self.view()["linked"]
        self.assertEqual(set(linked), LINKED_KEYS)
        # 100.0 x 1.100 x 1.050 = 115.5 against 104.0 x 1.100 = 114.4: 0.96..., printed 1.0
        self.assertEqual((linked["verified"], linked["checked"], linked["mismatches"], linked["unlinked"]),
                         (True, 1, [], []))
        self.assertEqual([(e["period"], e["field"]) for e in linked["not_reproducible"]],
                         [("2034-12", "percent"), ("2034-12", "percent_year"), ("2035-01", "percent_year")])
        self.chain("2035-01", "Average 2034", [("Average 2032", "1.100"), ("Average 2030", "1.100")], utc(2035, 2, 3))
        linked = self.view()["linked"]
        self.assertFalse(linked["verified"])
        self.assertEqual([(e["period"], e["field"], e["link"]) for e in linked["mismatches"]],
                         [("2035-01", "percent", {"from": "avg2032", "to": "avg2034"})])


class TestLabels(World):
    def test_definition_by_month(self):
        rules = load_rules()
        folder = self.tmp / "committed" / "140690"
        body = window_answer(row(2024, 12, "100.0", base="Average 2022"),
                             row(2025, 1, "100.4", "0.4", "1.0", base="Average 2024"),
                             code="140690", name=rules["series"]["140690"]["names"][0])
        fetch = fetch_from({h.window_url(140690, 2020): h.Answer(200, JSON_TYPE, body)})
        self.assertEqual(h.refresh(folder, 140690, "window", 2020, fetch, lambda: utc(2031, 3, 1), rules)["outcome"],
                         "ok")
        view = v.view(folder, 140690, rules)
        before, after = self.month(view, "2024-12")["definition"], self.month(view, "2025-01")["definition"]
        self.assertEqual(before, definition(rules, 140690, "2024-12")["id"])
        self.assertEqual(after, definition(rules, 140690, "2025-01")["id"])
        self.assertNotEqual(before, after)
        self.window(2030, APRIL, *THREE)
        self.assertEqual({m["definition"] for m in self.view()["months"]}, {"synthetic"})

    def test_published_only_when_verified(self):
        self.window(2030, utc(2031, 6, 1), *THREE, r31(4, "100.9"), r31(5, "101.2"))
        view = self.view(releases=self.releases())
        published = {m["period"]: (m["published"], m["published_basis"]) for m in view["months"]}
        self.assertEqual(published, {"2031-01": ("2031-02-14T13:30+02:00", "release header 012/2031"),
                                     "2031-02": (None, None),   # a monthly issue attests the printing, not the moment
                                     "2031-03": (None, None),   # a header quoting no time
                                     "2031-04": ("2031-05-15T18:30+03:00", "release header"),
                                     "2031-05": (None, None)})  # no row: never the period end or the retrieval time
        self.assertEqual({(m["published"], m["published_basis"]) for m in self.view()["months"]}, {(None, None)})
        folder, rules = self.committed()
        view = v.view(folder, CODE, rules, releases=load_releases())
        self.assertEqual((self.month(view, "1999-12")["published"], self.month(view, "1999-12")["published_basis"]),
                         ("2000-01-14T13:30+02:00", "release header 012/2000"))
        self.assertIsNone(self.month(view, "1999-01")["published"])

    def test_regime_labels(self):
        folder, rules = self.committed()
        regimes = load_regimes()
        view = v.view(folder, CODE, rules, regimes=regimes)
        self.assertEqual(view["months"][0]["period"], rules["series"]["120010"]["catalogue_first"])
        for month in view["months"]:
            labels = regime_of(regimes, month["period"])
            self.assertEqual((month["regime"], month["measurement_era"]),
                             (labels["regime"]["id"], labels["measurement_era"]["id"]))
        self.assertNotEqual(self.month(view, "1998-12")["measurement_era"],
                            self.month(view, "1999-01")["measurement_era"])
        self.assertEqual({(m["regime"], m["measurement_era"]) for m in v.view(folder, CODE, rules)["months"]},
                         {(None, None)})


class TestAsAt(World):
    def test_held_at_never_backfills(self):
        folder, rules = self.committed(utc(2031, 3, 1))
        view = v.view(folder, CODE, rules)
        self.assertEqual(self.month(view, "1999-01")["first_held_at"], "2031-03-01T00:00:00+00:00")
        self.assertEqual(v.held_at(view, utc(2031, 2, 28, 23, 59, 59)), [])
        self.assertEqual(v.held_at(view, utc(2031, 3, 1)), ["1998-12", "1999-01", "1999-12"])
        # per month, whatever its period: the 2040s answer came first, the 2031 months later
        self.window(2040, utc(2041, 2, 1), row(2041, 1, "100.0", base="Average 2034"))
        self.window(2030, utc(2041, 3, 1), *THREE)
        self.window(2030, utc(2041, 4, 1), *THREE)
        view = self.view()
        self.assertEqual(self.month(view, "2031-01")["first_held_at"], stamp(utc(2041, 3, 1)))
        self.assertEqual(v.held_at(view, utc(2041, 1, 31)), [])
        self.assertEqual(v.held_at(view, utc(2041, 2, 28)), ["2041-01"])
        self.assertEqual(v.held_at(view, utc(2041, 3, 1)), ["2031-01", "2031-02", "2031-03", "2041-01"])
        israel = timezone(timedelta(hours=2))
        self.assertEqual(v.held_at(view, datetime(2041, 3, 1, 1, 59, tzinfo=israel)), ["2041-01"])
        with self.assertRaises(ValueError):
            v.held_at(view, datetime(2041, 3, 1))

    def test_vintages_hub_shape(self):
        self.window(2030, APRIL, *THREE)
        self.window(2030, utc(2031, 4, 2), status=500)
        self.chain("2031-03", "Average 2030", [], utc(2031, 4, 3))
        self.window(2030, utc(2031, 5, 1), THREE[0], THREE[2], r31(4, "100.9"))
        view = self.view(releases=self.releases())
        self.assertEqual(self.month(view, "2031-01")["published"], "2031-02-14T13:30+02:00")
        self.assertEqual([e["retrieval"] for e in view["retrievals"]], [1, 2, 3, 4])
        for entry in view["retrievals"]:
            extra = {"observations"} if entry["kind"] == "window" and entry["outcome"] == "ok" else set()
            self.assertEqual(set(entry), RETRIEVAL_KEYS | extra)
        self.assertEqual(view["retrievals"][1]["detail"], "HTTP 500 from CBS.")
        out = v.vintages(view)
        self.assertEqual([x["vintage_id"] for x in out], ["120010:000001", "120010:000004"])
        record = h.read_records(self.folder, self.rules)[0]
        self.assertEqual(out[0], {"vintage_id": "120010:000001", "kind": "cbs_history_version", "source": "api",
                                  "retrieved_at": record["finished_at"], "published": None, "published_basis": None,
                                  "server_last_modified": None, "provider_prepared": None,
                                  "window": ["2030-01", "2039-12"], "state": "stored", "problem": None,
                                  "record_changed": False,
                                  "observations": [["2031-01", "100.0"], ["2031-02", "100.3"], ["2031-03", "100.6"]]})
        self.assertEqual(out[1]["observations"], [["2031-01", "100.0"], ["2031-03", "100.6"], ["2031-04", "100.9"]])
        for vintage in out:
            self.assertEqual(set(vintage), VINTAGE_KEYS)
            periods = [period for period, _ in vintage["observations"]]
            self.assertEqual(periods, sorted(set(periods)))
            self.assertIsNone(vintage["published"])


class TestReading(World):
    def test_unreadable_isolated(self):
        for name in ("bad", "good"):
            self.fresh(name)
            self.window(2030, APRIL, *THREE)
        bad = self.tmp / "bad" / "120010"
        body = bad / "retrievals" / "000001.body"
        overwrite(body, body.read_bytes().replace(b"100.3", b"100.4"))
        view = v.view(bad, CODE, self.rules)
        self.assertEqual(set(view), VIEW_KEYS)
        self.assertEqual((view["state"], view["problem"]), ("unreadable", v.UNREADABLE))
        self.assertEqual([view[k] for k in ("last_attempt", "last_success", "months", "base_conflicts", "chain",
                                            "retrieval_facts", "linked", "retrievals")],
                         [None, None, [], [], {"versions": []}, [], None, []])
        self.assertEqual(view["coverage"]["served"], 0)
        self.assertEqual(v.view(self.tmp / "good" / "120010", CODE, self.rules)["state"], "ok")
        # records of one series read under another series' code are not read either
        folder, rules = self.committed()
        self.assertEqual(v.view(folder, 140690, rules)["state"], "unreadable")

    def test_view_reads_only(self):
        nowhere = self.tmp / "nowhere" / "120010"
        self.assertEqual(v.view(nowhere, CODE, self.rules)["state"], "never_refreshed")
        self.assertFalse(nowhere.parent.exists())
        self.window(2030, APRIL, *THREE)
        before = sorted((str(p), p.stat().st_mtime_ns) for p in self.folder.rglob("*"))
        v.view(self.folder, CODE, self.rules, releases=self.releases(), regimes=load_regimes())
        self.assertEqual(sorted((str(p), p.stat().st_mtime_ns) for p in self.folder.rglob("*")), before)


if __name__ == "__main__":
    unittest.main()
