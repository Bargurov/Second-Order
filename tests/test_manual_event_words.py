"""The manual event's read in words (manual-event-view-0.1): what a version changed in one short sentence grouped by
kind, with its findings beside it; the newer-data hints in words; each price as Fuels shows it; the view's times and
chain link, the summary's; a summary member's pinned title; and a change that cannot be verified gives no reason.

Every world here is SYNTHETIC and built in a temporary folder (tests/manual_event_fakes.py, via test_manual_event_view's
World).
"""
from datetime import datetime, timezone
from fractions import Fraction
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
for _path in (HERE.parent, HERE):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))
from second_order import manual_event_view as view_model, manual_event_words as words  # noqa: E402
import manual_event_fakes as fakes  # noqa: E402
from test_manual_event_view import World  # noqa: E402

PRICE = {"kind": "price", "series": "DIESEL", "label": "NY Harbor ULSD spot", "unit": "usd_per_gal",
         "observed": "2026-11-11", "first_time": False, "old": None, "new": None}
WEEKLY = {"kind": "weekly", "series": "WDISTUS1", "label": "Distillate fuel oil stocks", "unit": "kb",
          "observed": "2026-11-06", "first_time": True, "old": None, "new": None}


class Sentences(unittest.TestCase):
    def test_dates_as_the_pages_write_them(self):
        self.assertEqual(("11 Nov 2026", "6 Nov 2026", "28 Dec 2025"),
                         (words.day_words("2026-11-11"), words.day_words("2026-11-06T05:56:00+00:00"),
                          words.day_words("2025-12-28")))

    def test_new_observation_is_one_sentence_grouped_by_kind(self):
        gasoline = {**PRICE, "series": "GASOLINE", "label": "NY Harbor gasoline spot"}
        stocks = {**WEEKLY, "series": "WGTSTUS1", "label": "Total motor gasoline stocks"}
        self.assertEqual("New observation: prices through 11 Nov 2026, and the first weekly supply figures, through the "
                         "week ending 6 Nov 2026.", words.what("new_observation", [PRICE, gasoline, WEEKLY, stocks]))
        self.assertEqual("New observation: NY Harbor ULSD spot through 11 Nov 2026.",
                         words.what("new_observation", [PRICE]))
        self.assertEqual("New observation: Distillate fuel oil stocks, cited for the first time, through the week ending "
                         "6 Nov 2026.", words.what("new_observation", [WEEKLY]))
        later = {**stocks, "first_time": False, "observed": "2026-10-30"}  # One of the group was cited before.
        self.assertEqual("New observation: weekly supply figures through the week ending 6 Nov 2026.",
                         words.what("new_observation", [WEEKLY, later]))

    def test_corrected_value_and_new_source_in_words(self):
        corrected = {**PRICE, "observed": "2026-11-03", "old": "4.823", "new": "4.810"}
        self.assertEqual("Corrected value: NY Harbor ULSD spot on 3 Nov 2026.",
                         words.what("corrected_value", [corrected]))
        brent = {**corrected, "series": "RBRTE", "label": "Brent spot", "observed": "2026-11-04"}
        week = {**WEEKLY, "first_time": False, "old": "103330", "new": "103400"}
        self.assertEqual("Corrected value: prices from 3 Nov 2026 to 4 Nov 2026, and Distillate fuel oil stocks for the "
                         "week ending 6 Nov 2026.", words.what("corrected_value", [corrected, brent, week]))
        found = [{"member": "inbox:a", "title": "Report A", "quote": "one"},
                 {"member": "inbox:a", "title": "Report A", "quote": "two"},
                 {"member": "inbox:b", "title": "Report B", "quote": "three"}]
        self.assertEqual("New source: Report A; Report B.", words.what("new_source", found))

    def test_hint_lines_read_in_words(self):
        change = {"case": "new_and_revised", "new_through": "2026-11-11", "revised": [["diesel", "2026-11-03"]],
                  "not_compared": ["brent"]}
        self.assertEqual(["Newer data is held: new prices through 11 Nov 2026 since this version was pinned.",
                          "Newer data is held: EIA revised 1 price already held, on 3 Nov 2026.",
                          "Not compared: Brent is not stored in both snapshots."], words.price_lines(change))
        revised = {"case": "revised", "new_through": None, "not_compared": [],
                   "revised": [["diesel", "2026-11-03"], ["gasoline", "2026-11-04"]]}
        self.assertEqual(["Newer data is held: EIA revised 2 prices already held, from 3 Nov 2026 to 4 Nov 2026."],
                         words.price_lines(revised))
        self.assertEqual("Newer data is held: new weekly figures through the week ending 13 Nov 2026, retrieved on "
                         "20 Nov 2026, since this version was pinned.", words.weekly_line("2026-11-13", "2026-11-20"))


class Read(World):
    def test_a_price_shows_as_fuels_shows_it_with_its_trailing_zeros(self):
        first = self.view(1)["measured"][0]  # Diesel at 3.000 on 3 Nov: the exact value is "3".
        self.assertEqual(("3", "3.000"), (first["value"], first["shown"]))
        diesel = self.view(2)["measured"][0]
        self.assertEqual(("3.42", "3.420", "3.000", "0.420"), (diesel["value"], diesel["shown"],
                                                               diesel["computed"]["from_shown"],
                                                               diesel["computed"]["change_shown"]))
        self.assertEqual("64.50", view_model.shown("price", "usd_per_bbl", Fraction(645, 10)))  # Brent's two places
        self.assertEqual("103330", view_model.shown("weekly", "kb", Fraction(103330)))  # a weekly figure, exact

    def test_a_revised_price_reads_in_words_beside_its_old_and_new_figures(self):
        revised = self.copy_snapshot(self.older, datetime(2026, 11, 20, 9, tzinfo=timezone.utc),
                                     ((fakes.DIESEL, fakes.OLDER_OBSERVED, "3.010"),))
        record = {**self.record(1), "version": 2, "previous_version": 1}
        self.cite(record, "price", revised)
        self.write(2, record)
        (change,) = self.view(2)["changes"]
        self.assertEqual(("corrected_value", "Corrected value: NY Harbor ULSD spot on 3 Nov 2026."),
                         (change["reason"], change["what"]))
        self.assertEqual([{"kind": "price", "series": fakes.DIESEL, "label": "NY Harbor ULSD spot",
                           "unit": "usd_per_gal", "observed": fakes.OLDER_OBSERVED, "first_time": False,
                           "old": "3.000", "new": "3.010"}], change["findings"])
        # The newest snapshot held, the revised one, against the one version 1 cites: said in words.
        self.assertEqual(["Newer data is held: EIA revised 1 price already held, on 3 Nov 2026."],
                         self.view(1)["newer_held"])

    def test_a_measurement_change_that_cannot_be_verified_gives_no_reason(self):
        before = self.summary()
        for case, edit in (
                ("a later date in a snapshot not held", lambda record: self.cite(record, "price", "0" * 64,
                                                                                  "2026-11-12")),
                ("a later date the snapshot holds no value for", lambda record: self.cite(record, "price", self.newer,
                                                                                           "2026-11-14")),
                ("a series cited for the first time that is not stored", lambda record: record["measured"].append(
                    {"kind": "price", "series": "RNGWHHDX", "snapshot": self.newer,
                     "observed": fakes.NEWER_OBSERVED}))):
            with self.subTest(case=case):
                record = self.next_version(3)
                edit(record)
                self.write(3, record)
                shown = self.view(3)
                self.assertIn("cannot_be_verified", [line["state"] for line in shown["measured"]])
                self.assertEqual([], shown["changes"])
                after = self.summary()
                self.assertEqual((before["placed_at"], before["update"]), (after["placed_at"], after["update"]))
        # A corrected value whose snapshot no longer verifies gives none either.
        revised = self.copy_snapshot(self.newer, datetime(2026, 11, 20, 9, tzinfo=timezone.utc),
                                     ((fakes.DIESEL, fakes.NEWER_OBSERVED, "3.500"),))
        record = self.next_version(3)
        self.cite(record, "price", revised)
        self.write(3, record)
        self.assertEqual(["corrected_value"], [change["reason"] for change in self.view(3)["changes"]])
        path = self.folders.fuels_snapshots / f"{revised}.json"
        path.write_bytes(path.read_bytes() + b" ")
        self.assertEqual([], self.view(3)["changes"])

    def test_the_view_carries_the_summarys_times_and_chain(self):
        shown, summary = self.view(), self.summary()
        self.assertEqual((summary["times"], summary["chain"]), (shown["times"], shown["chain"]))
        self.assertEqual(2, shown["times"]["published"]["count"])
        self.assertEqual({"id": "eia-refinery-runs", "version": 2, "path": "/events/chains/eia-refinery-runs"},
                         shown["chain"])
        self.assertEqual(self.record(2)["links"], shown["links"])  # The record's own links stay as written.
        first = self.view(1)
        self.assertEqual((fakes.OLDER_OBSERVED, None), (first["times"]["observed"]["price"],
                                                        first["times"]["observed"]["weekly"]))

    def test_a_summary_member_carries_its_pinned_title_or_none(self):
        record = self.record(2)
        record["members"][1]["content_sha256"] = "f" * 64  # Held, but not at this version.
        self.write(2, record)
        members = self.summary()["members"]
        self.assertEqual([fakes.CORE_TITLE, None, fakes.BACKGROUND_TITLE], [member["title"] for member in members])
        self.assertEqual(1, self.summary()["times"]["published"]["count"])


if __name__ == "__main__":
    unittest.main()
