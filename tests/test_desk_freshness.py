import json
import tempfile
import unittest
from datetime import date
from pathlib import Path

from second_order import desk_freshness as df

TODAY = date(2026, 11, 11)


def facts(**over):
    base = {"id": "m", "title": "Member", "file": "verified", "held": True, "not_held_reason": None,
            "requested_at": None, "data_through": None, "published": None, "edition_date": None,
            "period_end": None, "newer_held": None, "note": None}
    base.update(over)
    return base


class FreshnessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rules = df.load_rules()

    def rule(self, family, member="m"):
        return df.rule_for(self.rules, family, member)

    def status(self, family, member="m", **over):
        return df.member_status(facts(id=member, **over), self.rule(family, member), TODAY)

    def test_a_feed_requested_three_days_ago_is_refresh_due(self):
        s = self.status("official-feeds", requested_at="2026-11-08T10:00:00+00:00")
        self.assertEqual(s["requested_days"], 3)
        self.assertEqual(s["state"], "refresh_due")
        self.assertIn("3 days ago", s["sentence"])

    def test_a_recent_request_with_data_twelve_days_old_is_no_newer_data(self):
        s = self.status("fuel-prices", requested_at="2026-11-11T08:00:00+00:00", data_through="2026-10-30")
        self.assertEqual(s["data_days"], 12)
        self.assertEqual(s["state"], "no_newer_data")
        self.assertIn("2026-11-11", s["sentence"])
        self.assertIn("2026-10-30", s["sentence"])

    def test_requesting_again_does_not_change_data_through_or_the_state(self):
        a = self.status("fuel-prices", requested_at="2026-11-09T08:00:00+00:00", data_through="2026-10-30")
        b = self.status("fuel-prices", requested_at="2026-11-11T08:00:00+00:00", data_through="2026-10-30")
        self.assertEqual(a["data_days"], b["data_days"])
        self.assertEqual(a["state"], b["state"])
        self.assertEqual(a["state"], "no_newer_data")

    def test_an_old_request_with_old_data_is_refresh_due(self):
        s = self.status("fuel-prices", requested_at="2026-11-01T08:00:00+00:00", data_through="2026-10-25")
        self.assertEqual(s["state"], "refresh_due")

    def test_a_feed_has_no_data_limit_so_an_old_newest_entry_is_still_current(self):
        s = self.status("official-feeds", requested_at="2026-11-11T08:00:00+00:00", data_through="2025-01-01")
        self.assertEqual(s["state"], "current")

    def test_a_changed_or_missing_file_cannot_be_verified(self):
        for file in ("changed", "missing", "unreadable"):
            s = self.status("fuel-prices", file=file, requested_at="2026-11-11T08:00:00+00:00",
                            newer_held="2026-11-10")
            self.assertEqual(s["state"], "cannot_verify")
            self.assertTrue(s["sentence"].startswith("Cannot be verified"))

    def test_newer_held_outranks_the_calendar(self):
        s = self.status("sector-data", edition_date="2024-01-01", newer_held="2026-10-01")
        self.assertEqual(s["state"], "newer_held")
        self.assertEqual(s["sentence"], "Newer data is held: 2026-10-01.")

    def test_an_annual_edition_past_twelve_months_is_newer_expected_with_its_basis(self):
        s = self.status("sector-data", edition_date="2025-11-01")
        self.assertEqual(s["expected_next"], {"date": "2026-11-01",
                                              "basis": "edition dated 2025-11-01 + 12 months", "passed": True})
        self.assertEqual(s["state"], "newer_expected")
        self.assertIn("Not confirmed: nothing here asks the publisher.", s["sentence"])
        young = self.status("sector-data", edition_date="2026-02-06")
        self.assertFalse(young["expected_next"]["passed"])
        self.assertEqual(young["state"], "current")

    def test_the_company_rule_counts_from_the_quarter_after_the_latest_period_end(self):
        s = self.status("company-reports", "fcx-periodic", period_end="2026-09-30")
        nxt = s["expected_next"]
        self.assertEqual(nxt["date"], "2027-02-14")
        self.assertFalse(nxt["passed"])
        for part in ("2026-09-30", "2026-12-31", "45 days"):
            self.assertIn(part, nxt["basis"])
        self.assertIsNone(self.status("company-reports", "fcx-releases", period_end="2026-09-30")["expected_next"])
        self.assertIsNone(self.status("company-reports", "fcx-periodic")["expected_next"])

    def test_a_member_override_replaces_the_family_value(self):
        wb = self.rule("sector-data", "worldbank-commodity-markets-outlook")
        self.assertEqual(wb["expected"], {"kind": "months_after_edition", "months": 6})
        self.assertEqual(self.rule("sector-data", "usgs")["expected"]["months"], 12)
        s = self.status("sector-data", "worldbank-commodity-markets-outlook", edition_date="2026-03-15")
        self.assertEqual(s["state"], "newer_expected")
        clamp = df.expected_next({"expected": {"kind": "months_after_edition", "months": 1}},
                                 {"edition_date": "2026-01-31"})
        self.assertEqual(clamp["date"], "2026-02-28")

    def test_current_never_claims_the_latest(self):
        s = self.status("official-feeds", requested_at="2026-11-11T08:00:00+00:00")
        self.assertEqual(s["state"], "current")
        self.assertIn("does not confirm that the retained copy is the publisher's latest", s["sentence"])

    def test_a_member_that_is_not_held_maps_by_its_reason(self):
        for reason, state in (("contact_not_set", "not_requested_contact"), ("never_requested", "never_requested"),
                              ("last_request_failed", "never_requested"), ("unreadable", "cannot_verify")):
            s = self.status("official-feeds", held=False, not_held_reason=reason, file="not_applicable")
            self.assertEqual(s["state"], state)

    def test_each_not_held_reason_has_its_own_sentence(self):
        words = {"contact_not_set": "Not requested at its last attempt: the contact was not set then.",
                 "never_requested": "Never requested on this machine.",
                 "last_request_failed": "Not held: the last request failed and nothing earlier is held.",
                 "unreadable": "Cannot be verified: the record cannot be read."}
        for reason, sentence in words.items():
            s = self.status("official-feeds", held=False, not_held_reason=reason, file="not_applicable")
            self.assertEqual(s["sentence"], sentence)
        self.assertEqual(len(set(words.values())), 4)

    def test_a_member_not_requested_for_want_of_a_contact_dates_that_attempt_in_the_past(self):
        # The attempt is history: whether the contact is set now is the Desk's contact line, not this sentence.
        s = self.status("official-feeds", held=False, not_held_reason="contact_not_set", file="not_applicable",
                        attempted_at="2026-10-26T10:27:20+00:00")
        self.assertEqual(s["state"], "not_requested_contact")
        self.assertEqual(s["sentence"],
                         "Not requested at its last attempt, on 2026-10-26: the contact was not set then.")
        self.assertNotIn("is not set", s["sentence"])

    def test_a_failed_request_never_says_it_was_never_requested(self):
        s = self.status("fuel-prices", held=False, not_held_reason="last_request_failed", file="not_applicable")
        self.assertNotIn("Never requested", s["sentence"])

    def test_cannot_verify_states_its_real_cause(self):
        for file, part in (("changed", "does not match its record"), ("missing", "is missing"),
                           ("unreadable", "cannot be read")):
            s = self.status("fuel-prices", file=file, requested_at="2026-11-11T08:00:00+00:00")
            self.assertEqual(s["state"], "cannot_verify")
            self.assertTrue(s["sentence"].startswith("Cannot be verified: "))
            self.assertIn(part, s["sentence"])

    def test_an_analysis_names_its_causes_and_never_its_later_basis_as_one(self):
        # The collector puts only the causes in the note and a retained later basis in newer_held.
        later = "The thesis has a newer published version (2) than the one this chain was pinned on (1)"
        s = self.status("analyses", file="changed", note="The passage a:1 is not found where it is cited",
                        newer_held=later)
        self.assertEqual(s["state"], "cannot_verify")
        self.assertEqual(s["sentence"], "Cannot be verified: The passage a:1 is not found where it is cited.")
        self.assertNotIn("newer published version", s["sentence"])
        self.assertEqual(s["newer_held"], later)

    def test_the_states_run_from_cannot_verify_through_evidence_changed_to_current(self):
        self.assertEqual(df.STATES, ("cannot_verify", "evidence_changed", "never_requested", "not_requested_contact",
                                     "newer_held", "no_newer_data", "refresh_due", "newer_expected", "current"))

    def test_evidence_changed_is_a_state_of_its_own_after_cannot_verify_and_not_held_and_before_newer_held(self):
        changed = "the words step 4 cites are no longer in Simulated: the refining driver"
        later = "new prices through 2026-11-03 since this version was pinned"
        s = self.status("analyses", evidence_changed=changed + ".")
        self.assertEqual((s["state"], s["sentence"]), ("evidence_changed", f"Evidence changed: {changed}."))
        s = self.status("analyses", evidence_changed=changed, newer_held=later)
        self.assertEqual((s["state"], s["sentence"], s["newer_held"]),
                         ("evidence_changed", f"Evidence changed: {changed}.", later))
        cause = "the fuels mechanism content cannot be read"
        s = self.status("analyses", file="changed", note=cause, evidence_changed=changed, newer_held=later)
        self.assertEqual((s["state"], s["sentence"], s["evidence_changed"]),
                         ("cannot_verify", f"Cannot be verified: {cause}.", changed))
        s = self.status("analyses", held=False, not_held_reason="never_requested", file="not_applicable",
                        evidence_changed=changed)
        self.assertEqual(s["state"], "never_requested")
        self.assertEqual(self.status("analyses", newer_held=later)["state"], "newer_held")

    def test_a_family_whose_worst_member_is_evidence_changed_reads_evidence_changed(self):
        fam = self.rules["families"][6]
        changed = self.status("analyses", "general-chain:a", evidence_changed="the words step 4 cites changed")
        newer = self.status("analyses", "b", newer_held="a later acquisition is held")
        current = self.status("analyses", "c")
        out = df.family_summary(fam, [current, newer, changed])
        self.assertEqual((out["id"], out["state"], out["held_state"]),
                         ("analyses", "evidence_changed", {"state": "evidence_changed", "member": "general-chain:a"}))
        unverified = self.status("analyses", "d", file="changed", note="a passage is not found where it is cited")
        out = df.family_summary(fam, [changed, unverified])
        self.assertEqual((out["state"], out["held_state"]),
                         ("cannot_verify", {"state": "cannot_verify", "member": "d"}))

    def test_a_held_member_without_a_request_time_says_it_is_not_recorded(self):
        s = self.status("official-feeds")
        self.assertEqual(s["state"], "never_requested")
        self.assertNotIn("Never requested", s["sentence"])
        self.assertEqual(s["sentence"], "Held, but the time it was requested is not recorded.")

    def test_a_family_with_a_member_not_held_is_partial_coverage_with_the_reason(self):
        fam = self.rules["families"][0]
        members = [self.status("official-feeds", f"m{i}", requested_at="2026-11-11T08:00:00+00:00")
                   for i in range(3)]
        members += [self.status("official-feeds", f"n{i}", held=False, not_held_reason="contact_not_set",
                                file="not_applicable") for i in range(2)]
        out = df.family_summary(fam, members)
        self.assertEqual(out["state"], "partial_coverage")
        self.assertEqual(out["coverage"]["members"], 5)
        self.assertEqual(out["coverage"]["held"], 3)
        self.assertEqual(out["coverage"]["not_held"],
                         [{"id": "n0", "title": "Member",
                           "reason": "not requested at its last attempt: the contact was not set then"},
                          {"id": "n1", "title": "Member",
                           "reason": "not requested at its last attempt: the contact was not set then"}])
        self.assertEqual(out["held_state"], {"state": "current", "member": "m0"})
        self.assertEqual(out["id"], "official-feeds")
        self.assertEqual(len(out["members"]), 5)

    def test_a_feed_whose_archive_cannot_be_read_is_listed_apart_from_the_state_of_its_record(self):
        fam = self.rules["families"][0]
        requested = "2026-11-11T08:00:00+00:00"
        readable = self.status("official-feeds", "a", requested_at=requested, archive={"state": "ok", "problem": None})
        unread = self.status("official-feeds", "b", title="B", requested_at=requested,
                             archive={"state": "unreadable", "problem": "The local archive is not readable JSON"})
        out = df.family_summary(fam, [readable, unread])
        self.assertEqual((unread["state"], out["state"], out["held_state"]),
                         ("current", "current", {"state": "current", "member": "a"}))
        self.assertEqual(out["archive_problems"],
                         [{"id": "b", "title": "B", "problem": "The local archive is not readable JSON"}])
        self.assertEqual(df.family_summary(fam, [readable])["archive_problems"], [])
        self.assertEqual(df.family_summary(self.rules["families"][3], [self.status("fuel-prices")])["archive_problems"],
                         [])

    def test_a_family_with_nothing_held_is_nothing_retrieved(self):
        fam = self.rules["families"][0]
        m = self.status("official-feeds", held=False, not_held_reason="never_requested", file="not_applicable")
        out = df.family_summary(fam, [m])
        self.assertEqual(out["state"], "nothing_retrieved")
        self.assertIsNone(out["held_state"])
        self.assertEqual(df.family_summary(fam, [])["state"], "nothing_retrieved")

    def test_a_fully_held_family_takes_its_most_severe_member(self):
        fam = self.rules["families"][0]
        ok = self.status("official-feeds", "a", requested_at="2026-11-11T08:00:00+00:00")
        due = self.status("official-feeds", "b", requested_at="2026-11-01T08:00:00+00:00")
        bad = self.status("official-feeds", "c", file="changed", requested_at="2026-11-11T08:00:00+00:00")
        out = df.family_summary(fam, [ok, due])
        self.assertEqual((out["state"], out["held_state"]["member"]), ("refresh_due", "b"))
        out = df.family_summary(fam, [ok, due, bad])
        self.assertEqual(out["state"], "cannot_verify")
        self.assertEqual(out["coverage"]["held"], 3)

    def write(self, rules):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / "freshness.json"
        path.write_text(json.dumps(rules), encoding="utf-8")
        return path

    def test_a_rules_file_with_an_unknown_field_or_a_negative_number_is_refused(self):
        def changed(fn):
            rules = json.loads(json.dumps(self.rules))
            fn(rules)
            return rules
        bad = [
            changed(lambda r: r["families"][0].update(extra=1)),
            changed(lambda r: r["families"][0].update(check_after_days=-1)),
            changed(lambda r: r["families"][0].update(check_after_days=True)),
            changed(lambda r: r["families"][4]["expected"].update(months=-3)),
            changed(lambda r: r["families"][4]["expected"].update(kind="weekly")),
            changed(lambda r: r["families"][4]["members"]["worldbank-commodity-markets-outlook"].update(note="x")),
            changed(lambda r: r["families"].reverse()),
            changed(lambda r: r.update(freshness_version="other")),
            changed(lambda r: r.update(extra=1)),
        ]
        for rules in bad:
            with self.assertRaises(df.RulesRefused):
                df.load_rules(self.write(rules))
        with self.assertRaises(df.RulesRefused):
            df.load_rules(Path(tempfile.gettempdir()) / "no-such-freshness-rules.json")
        self.assertEqual(df.load_rules(self.write(self.rules)), self.rules)

    def test_the_rules_digest_follows_the_content_not_the_bytes(self):
        self.assertEqual(df.rules_digest(self.rules), df.rules_digest(json.loads(json.dumps(self.rules))))
        other = json.loads(json.dumps(self.rules))
        other["families"][0]["check_after_days"] = 3
        self.assertNotEqual(df.rules_digest(self.rules), df.rules_digest(other))


if __name__ == "__main__":
    unittest.main()
