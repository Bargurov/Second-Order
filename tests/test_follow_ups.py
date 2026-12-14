"""The follow-ups ledger (follow_ups): event notes bound to an Inbox entry version, explicit closings, and the threads
they make with the copper notes. The inbox is filled from SYNTHETIC feeds into a temporary folder; every text of the
owner's here is a marked test value, never a view of the owner's."""
from datetime import datetime, timedelta, timezone
import json
import tempfile
import unittest
from pathlib import Path

from second_order import event_inbox, event_links, follow_ups, inbox_archive, research_notes
from second_order.event_chain_records import RecordRefused

from market_fakes import Clock, fill_inbox, inbox_feeds, item_id
from test_event_inbox import EIA, eia_item, eia_rss
from test_research_notes import SHA, make_subject

NOW = datetime(2026, 11, 11, 15, 0, tzinfo=timezone.utc)
TODAY = "2026-11-11"
ACCOUNT = {"user_id": "u1", "username": "owner"}
TITLE = "Synthetic refinery margins article"
EXCERPT = "Synthetic: refinery margins widened across the coastal region during the week"
OTHER_TITLE = "Synthetic natural gas storage article"
OTHER_EXCERPT = "Synthetic: storage injections slowed as the heating season began"
NOTE = "TEST VALUE, not the owner's view: a note on this entry."
QUESTION = "TEST VALUE, not the owner's view: what does the next release say?"
EXPECTATION = "TEST VALUE, not the owner's view: margins narrow by the next release."
CLOSING = "TEST VALUE, not the owner's view: nothing is left to check."
COPPER_ABOUT = {"kind": "comparison", "id": "annual-to-quarter"}
COPPER_QUESTION = "TEST VALUE, not the owner's view: does the next quarter agree?"


def feeds(title: str = TITLE, excerpt: str = EXCERPT, listed: bool = True) -> dict:
    """SYNTHETIC feeds: two EIA entries, the one the tests follow first (left out once it left its feed)."""
    answers = inbox_feeds()
    entries = ([eia_item(1, title, description=excerpt)] if listed else []) + \
        [eia_item(2, OTHER_TITLE, description=OTHER_EXCERPT)]
    answers[EIA] = [(200, eia_rss(entries))]
    return answers


def copper_request(parent: str | None, **changes) -> bytes:
    fields = {"parent_note_id": parent, "about": dict(COPPER_ABOUT), "subject_sha256": SHA, "follows": None,
              "text": "TEST VALUE, not the owner's view: a copper note.", "expectation": None, "question": None}
    fields.update(changes)
    return json.dumps(fields).encode("utf-8")


class FollowUps(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.folder, self.inbox, self.copper = root / "follow-ups", root / "event-inbox", root / "copper"
        self.clock = Clock(NOW)
        view = fill_inbox(self.inbox, feeds(), self.clock)
        self.item_id, self.other_id = item_id(view, TITLE), item_id(view, OTHER_TITLE)
        self.about = {"kind": "event", "id": self.item_id}

    # ------------------------------------------------------------------ helpers

    def refill(self, **changes) -> None:
        self.clock.advance(hours=1)
        fill_inbox(self.inbox, feeds(**changes), self.clock)

    def shown(self, ident: str | None = None) -> dict:
        view = event_inbox.inbox_view(self.inbox)
        return next(item for item in view["items"] + view["retained"] if item["id"] == (ident or self.item_id))

    def latest(self) -> str | None:
        past = follow_ups.history(self.folder)
        return past[-1]["note_id"] if past else None

    def note(self, ident: str | None = None, clock=None, **changes) -> dict:
        ident = ident or self.item_id
        fields = {"origin": None, "follows": None, "text": NOTE, "question": None, "expectation": None,
                  "check_by": None, **changes}
        if "parent_note_id" not in fields:
            fields["parent_note_id"] = self.latest()
        if fields["origin"] is None:
            item = self.shown(ident)
            fields["origin"] = {"item_id": item["id"], "content_sha256": item["content_sha256"]}
        payload = follow_ups.parse_note(json.dumps(fields).encode("utf-8"))
        return follow_ups.save_event_note(self.folder, self.inbox, ident, payload, ACCOUNT, clock or self.clock)

    def close(self, closes: str, about: dict | None = None, copper: list[dict] = (), **changes) -> dict:
        """A closing, with the quotes the route passes: the entry's for an entry, the copper subject's for copper."""
        about = about or self.about
        fields = {"about": about, "closes": closes, "text": CLOSING, **changes}
        if "parent_note_id" not in fields:
            fields["parent_note_id"] = self.latest()
        quotes = (follow_ups.entry_quotes(self.inbox, about["id"]) if about["kind"] == "event"
                  else make_subject()["quotes"])
        payload = follow_ups.parse_closing(json.dumps(fields).encode("utf-8"))
        return follow_ups.save_closing(self.folder, list(copper), payload, ACCOUNT, self.clock, quotes)

    def refusal(self, call) -> RecordRefused:
        with self.assertRaises(RecordRefused) as caught:
            call()
        return caught.exception

    def files(self) -> list[str]:
        return sorted(path.name for path in self.folder.iterdir()) if self.folder.is_dir() else []

    def threads(self, today: str = TODAY, copper: list[dict] = ()) -> list[dict]:
        return follow_ups.threads(follow_ups.history(self.folder), list(copper), today)

    def copper_notes(self) -> list[dict]:
        """Two research-note-0.1 records about one comparison, the later with a question, as the copper ledger holds
        them (written here with research_notes.save into a temporary folder)."""
        subject = make_subject()
        first = research_notes.save(self.copper, subject, research_notes.parse(copper_request(None)), ACCOUNT,
                                    self.clock)
        research_notes.save(self.copper, subject, research_notes.parse(copper_request(
            first["note_id"], follows=first["note_id"], question=COPPER_QUESTION)), ACCOUNT, self.clock)
        return research_notes.history(self.copper)


class Notes(FollowUps):
    def test_a_note_saves_one_file_bound_to_the_version_it_names(self):
        item = self.shown()
        record = self.note()
        self.assertEqual(self.files(), ["000001.json"])
        self.assertEqual(json.loads((self.folder / "000001.json").read_bytes().decode("utf-8")), record)
        self.assertEqual((record["record_version"], record["record_kind"], record["sequence"],
                          record["parent_note_id"]), ("follow-up-0.1", "event_note", 1, None))
        self.assertEqual((record["about"], record["account"], record["saved_at"]),
                         (self.about, ACCOUNT, "2026-11-11T15:00:00+00:00"))
        self.assertEqual(record["basis"]["event"]["content_sha256"], item["content_sha256"])
        self.assertEqual(record["basis"], {"event": event_links.check_origin(
            {"item_id": self.item_id, "content_sha256": item["content_sha256"]}, self.inbox)})
        self.assertEqual(record["note_id"], follow_ups.note_id(record))
        self.assertEqual(follow_ups.history(self.folder), [record])

    def test_the_requests_are_exact(self):
        note = {"parent_note_id": None, "origin": None, "follows": None, "text": NOTE, "question": None,
                "expectation": None, "check_by": None}
        closing = {"parent_note_id": None, "about": self.about, "closes": "f" * 64, "text": CLOSING}
        for parse, fields in ((follow_ups.parse_note, note), (follow_ups.parse_closing, closing)):
            for body in (b"[]", b"{", json.dumps({**fields, "saved_at": TODAY}).encode("utf-8"),
                         json.dumps({key: value for key, value in fields.items() if key != "text"}).encode("utf-8")):
                with self.subTest(parse=parse.__name__, body=body[:40]):
                    self.assertEqual(self.refusal(lambda: parse(body)).status, 422)
        for changes in ({"about": {"kind": "company", "id": "fcx"}}, {"about": {"kind": "event", "id": "x"}},
                        {"closes": "not a note id"}):
            with self.subTest(changes=changes):
                body = json.dumps({**closing, **changes}).encode("utf-8")
                self.assertEqual(self.refusal(lambda: follow_ups.parse_closing(body)).status, 422)

    def test_an_origin_that_is_malformed_or_names_another_entry_or_an_entry_not_held_is_refused(self):
        item = self.shown()
        for origin in ({"item_id": self.item_id}, {"item_id": self.item_id, "content_sha256": "A" * 64},
                       {"item_id": self.item_id, "content_sha256": item["content_sha256"], "shown": True},
                       {"item_id": self.other_id, "content_sha256": self.shown(self.other_id)["content_sha256"]}):
            with self.subTest(origin=origin):
                self.assertEqual(self.refusal(lambda: self.note(origin=origin)).status, 422)
        absent = "eia-todayinenergy:" + "0" * 20
        error = self.refusal(lambda: self.note(absent, origin={"item_id": absent, "content_sha256": "0" * 64}))
        self.assertEqual((error.status, error.message), (409, "This machine does not hold that entry; reload the page"))
        self.assertEqual(self.files(), [])

    def test_a_version_that_is_no_longer_the_latest_is_refused(self):
        first = self.shown()
        self.refill(title="Synthetic refinery margins article, revised")
        error = self.refusal(lambda: self.note(
            origin={"item_id": self.item_id, "content_sha256": first["content_sha256"]}))
        self.assertEqual((error.status, error.message, error.latest),
                         (409, "The entry changed since this page was loaded; reload to see its current version", None))
        self.assertEqual(self.files(), [])

    def test_an_entry_that_left_its_feed_is_followed_on_its_last_held_version(self):
        held = self.shown()
        self.refill(listed=False)
        self.assertEqual(self.shown()["content_sha256"], held["content_sha256"])
        first = self.note()
        self.assertEqual(first["basis"]["event"]["location"], "retained")
        self.close(first["note_id"])
        self.assertEqual(self.threads()[0]["state"], "closed")
        self.note(question=QUESTION)
        [thread] = self.threads()
        self.assertEqual((thread["state"], thread["question"], thread["notes"]), ("open", QUESTION, 2))

    def test_the_archives_last_version_is_refused_while_the_inbox_shows_another(self):
        """check_origin finds the named version only in the archive, as its last, while the inbox shows another (here
        the archive missed the latest refresh): the version on screen is the latest held one, not the archived one."""
        first = self.shown()
        self.refill(title="Synthetic refinery margins article, revised")
        key = "eia-todayinenergy"
        feed_url = event_inbox.SOURCES[key].feed_url
        _, archive, _ = inbox_archive.read_archive(self.inbox, key, feed_url, lambda link: True)
        for entry in archive["entries"]:
            if entry["id"] == self.item_id:
                entry["versions"] = entry["versions"][:1]
        inbox_archive.write_archive(self.inbox, key, archive)
        origin = {"item_id": self.item_id, "content_sha256": first["content_sha256"]}
        found = event_links.check_origin(origin, self.inbox)
        self.assertEqual((found["location"], found["version"], found["versions"]), ("archived", 1, 1))
        error = self.refusal(lambda: self.note(origin=origin))
        self.assertEqual((error.status, error.message),
                         (409, "The entry changed since this page was loaded; reload to see its current version"))
        self.assertEqual(self.files(), [])
        self.assertEqual(self.note()["basis"]["event"]["location"], "current")

    def test_six_words_of_the_entrys_excerpt_are_refused(self):
        self.refill(excerpt="Synthetic: the region reported a different week entirely")
        cases = {"the current version's excerpt":
                 "TEST VALUE, not the owner's view: the region reported a different week entirely.",
                 "an earlier version's excerpt":
                 "TEST VALUE, not the owner's view: margins widened across the coastal region during it."}
        for case, text in cases.items():
            with self.subTest(case=case):
                error = self.refusal(lambda: self.note(text=text))
                self.assertEqual(error.status, 422)
                self.assertIn("the note repeats 6 words of a source", error.message)
        error = self.refusal(lambda: self.note(
            question="TEST VALUE, not the owner's view: widened across the coastal region during the week?"))
        self.assertIn("the question repeats 6 words", error.message)
        self.assertEqual(self.files(), [])

    def test_a_check_by_before_the_saving_day_is_refused(self):
        evening = Clock(datetime(2026, 11, 11, 23, 30, tzinfo=timezone(timedelta(hours=-5))))  # 04:30 UTC, 12 Nov.
        for check_by in ("2026-11-11", "2026-02-30", "soon", 20261120):
            with self.subTest(check_by=check_by):
                error = self.refusal(lambda: self.note(clock=evening, check_by=check_by))
                self.assertEqual(error.status, 422)
                self.assertIn("the check-by date must be a date, YYYY-MM-DD, not before today (2026-11-12)",
                              error.message)
        self.assertEqual(self.files(), [])
        self.assertEqual(self.note(clock=evening, check_by="2026-11-12")["check_by"], "2026-11-12")

    def test_a_followed_note_must_be_an_earlier_note_about_the_same_entry(self):
        first = self.note()
        other = self.note(self.other_id)
        for follows in ("f" * 64, other["note_id"]):
            with self.subTest(follows=follows):
                error = self.refusal(lambda: self.note(follows=follows))
                self.assertEqual((error.status, error.message),
                                 (422, "follows must name an earlier note about the same entry"))
        self.assertEqual(self.files(), ["000001.json", "000002.json"])
        self.assertEqual(self.note(follows=first["note_id"])["follows"], first["note_id"])


class Threads(FollowUps):
    def test_an_expectation_without_a_question_or_a_date_is_an_open_undated_thread(self):
        record = self.note(expectation=EXPECTATION)
        [thread] = self.threads()
        self.assertEqual((thread["state"], thread["due"], thread["expectation"], thread["question"],
                          thread["check_by"]), ("open", "undated", EXPECTATION, None, None))
        self.assertEqual((thread["about"], thread["ledger"], thread["latest_note_id"], thread["notes"],
                          thread["last_saved_at"], thread["closed"]),
                         (self.about, "follow-ups", record["note_id"], 1, record["saved_at"], None))
        self.assertEqual(thread["opening_words"], "TEST VALUE, not the owner's view: a note on this entry.")

    def test_a_further_note_does_not_close_and_leaves_the_question_and_date_standing(self):
        self.note(question=QUESTION, check_by="2026-11-20")
        second = self.note(text="TEST VALUE, not the owner's view: a further note with neither field.")
        [thread] = self.threads()
        self.assertEqual((thread["state"], thread["question"], thread["check_by"], thread["notes"],
                          thread["latest_note_id"]), ("open", QUESTION, "2026-11-20", 2, second["note_id"]))

    def test_a_later_date_replaces_the_standing_date(self):
        self.note(check_by="2026-11-20")
        self.note(check_by="2026-12-15")
        self.assertEqual((self.threads()[0]["check_by"], self.threads()[0]["due"]), ("2026-12-15", "later"))
        self.note(check_by="2026-11-12")  # The latest stated date stands, an earlier day included.
        self.assertEqual((self.threads()[0]["check_by"], self.threads()[0]["due"]), ("2026-11-12", "due"))

    def test_closing_is_one_new_record_and_only_it_closes_the_thread(self):
        first = self.note(question=QUESTION, check_by="2026-11-11")
        self.assertEqual(self.threads("2026-12-01")[0]["state"], "open")  # A date that passed closes nothing.
        before = len(follow_ups.history(self.folder))
        closing = self.close(first["note_id"])
        self.assertEqual(len(follow_ups.history(self.folder)), before + 1)
        self.assertEqual(self.files(), ["000001.json", "000002.json"])
        self.assertEqual((closing["record_kind"], closing["about"], closing["closes"], closing["text"]),
                         ("closing", self.about, {"ledger": "follow-ups", "note_id": first["note_id"]}, CLOSING))
        [thread] = self.threads()
        self.assertEqual((thread["state"], thread["closed"]),
                         ("closed", {"note_id": closing["note_id"], "saved_at": closing["saved_at"]}))

    def test_a_closing_that_names_an_older_note_is_refused(self):
        first = self.note()
        second = self.note()
        error = self.refusal(lambda: self.close(first["note_id"]))
        self.assertEqual((error.status, error.message, error.latest),
                         (409, "A newer note exists on this follow-up; reload", second["note_id"]))
        self.assertEqual(self.files(), ["000001.json", "000002.json"])

    def test_a_closing_without_an_open_thread_is_refused(self):
        self.assertEqual(self.refusal(lambda: self.close("f" * 64)).status, 404)
        first = self.note()
        self.close(first["note_id"])
        self.assertEqual(self.refusal(lambda: self.close(first["note_id"])).status, 404)  # It is closed already.
        self.assertEqual(self.files(), ["000001.json", "000002.json"])

    def test_a_closing_that_copies_six_words_of_the_entrys_excerpt_is_refused(self):
        first = self.note()
        error = self.refusal(lambda: self.close(first["note_id"], text=(
            "TEST VALUE, not the owner's view: margins widened across the coastal region during it.")))
        self.assertEqual(error.status, 422)
        self.assertIn("the closing repeats 6 words of a source", error.message)
        self.assertEqual(self.files(), ["000001.json"])

    def test_a_closing_over_the_length_limit_or_with_another_scripts_digit_is_refused(self):
        first = self.note()
        cases = {"the closing must be 1 to 2000 characters": "TEST VALUE, not the owner's view: " + "x" * 2000,
                 "the closing holds the digit": "TEST VALUE, not the owner's view: see ٠3."}
        for message, text in cases.items():
            with self.subTest(message=message):
                error = self.refusal(lambda: self.close(first["note_id"], text=text))
                self.assertEqual(error.status, 422)
                self.assertIn(message, error.message)
        self.assertEqual(self.files(), ["000001.json"])

    def test_a_copper_closing_that_copies_six_words_of_its_quotes_is_refused(self):
        copper = self.copper_notes()
        error = self.refusal(lambda: self.close(copper[-1]["note_id"], about=COPPER_ABOUT, copper=copper, text=(
            "TEST VALUE, not the owner's view: the mine cut its output by a tenth.")))  # Six words of the quote.
        self.assertEqual(error.status, 422)
        self.assertIn("the closing repeats 6 words of a source", error.message)
        self.assertEqual(self.files(), [])

    def test_a_note_saved_with_an_earlier_clock_is_still_the_threads_latest_note(self):
        self.note()
        earlier = self.note(clock=Clock(NOW - timedelta(hours=1)), question=QUESTION)  # The clock went back.
        [thread] = self.threads()
        self.assertEqual((thread["latest_note_id"], thread["last_saved_at"], thread["notes"]),
                         (earlier["note_id"], "2026-11-11T14:00:00+00:00", 2))
        self.close(earlier["note_id"])
        self.assertEqual(self.threads()[0]["state"], "closed")

    def test_a_note_after_a_closing_reopens_with_only_its_own_fields(self):
        first = self.note(question=QUESTION, expectation=EXPECTATION, check_by="2026-11-20")
        self.close(first["note_id"])
        later = self.note(text="TEST VALUE, not the owner's view: one more thing to look at after all.")
        [thread] = self.threads()
        self.assertEqual((thread["state"], thread["question"], thread["expectation"], thread["check_by"],
                          thread["due"], thread["closed"]), ("open", None, None, None, "undated", None))
        self.assertEqual((thread["notes"], thread["latest_note_id"]), (2, later["note_id"]))

    def test_a_copper_thread_is_read_from_its_ledger_and_closed_in_this_one(self):
        copper = self.copper_notes()
        before = {path.name: path.read_bytes() for path in self.copper.iterdir()}
        [thread] = self.threads(copper=copper)
        self.assertEqual((thread["about"], thread["ledger"], thread["state"], thread["due"], thread["question"],
                          thread["notes"], thread["latest_note_id"]),
                         (COPPER_ABOUT, "copper", "open", "undated", COPPER_QUESTION, 2, copper[-1]["note_id"]))
        closing = self.close(copper[-1]["note_id"], about=COPPER_ABOUT, copper=copper)
        self.assertEqual(closing["closes"], {"ledger": "copper", "note_id": copper[-1]["note_id"]})
        self.assertEqual(self.files(), ["000001.json"])
        self.assertEqual({path.name: path.read_bytes() for path in self.copper.iterdir()}, before)
        self.assertEqual(self.threads(copper=copper)[0]["state"], "closed")

    def test_today_is_due_and_tomorrow_makes_it_overdue(self):
        self.note(check_by=TODAY)  # Saved at 15:00 UTC on the day itself.
        self.assertEqual(self.threads(TODAY)[0]["due"], "due")
        self.assertEqual(self.threads("2026-11-12")[0]["due"], "overdue")
        self.assertEqual(self.threads("2026-11-04")[0]["due"], "due")  # Seven days ahead is still due.
        self.assertEqual(self.threads("2026-11-03")[0]["due"], "later")


class Ledger(FollowUps):
    def test_a_record_of_another_version_or_a_stray_file_makes_the_history_inconsistent(self):
        first = self.note()
        original = (self.folder / "000001.json").read_bytes()

        def forged(change) -> None:  # A record with a valid id that this version did not write.
            record = json.loads(original.decode("utf-8"))
            change(record)
            record["note_id"] = follow_ups.note_id(record)
            (self.folder / "000001.json").write_bytes(json.dumps(record, sort_keys=True, indent=1).encode("utf-8"))

        cases = {"inconsistent": lambda record: record.update(record_version="follow-up-0.2"),
                 "cannot be verified": lambda record: record.update(record_kind="reading")}
        for words, change in cases.items():
            with self.subTest(words=words):
                forged(change)
                error = self.refusal(lambda: follow_ups.history(self.folder))
                self.assertEqual(error.status, 500)
                self.assertIn(words, error.message)
                self.assertEqual(self.refusal(lambda: self.note(parent_note_id=first["note_id"])).status, 500)
                self.assertEqual(self.files(), ["000001.json"])
        (self.folder / "000001.json").write_bytes(original)
        (self.folder / "copied research note.json").write_bytes(b"{}")
        error = self.refusal(lambda: follow_ups.history(self.folder))
        self.assertEqual(error.status, 500)
        self.assertIn("unexpected file", error.message)
        self.assertNotIn("copied", error.message)
        self.assertEqual(self.refusal(lambda: self.close(first["note_id"], parent_note_id=first["note_id"])).status,
                         500)

    def test_a_record_that_follows_or_closes_a_note_about_another_entry_is_unverifiable(self):
        def refused_when(name: str, change) -> None:  # The newest record, forged with a valid id, then put back.
            original = (self.folder / name).read_bytes()
            record = json.loads(original.decode("utf-8"))
            change(record)
            record["note_id"] = follow_ups.note_id(record)
            (self.folder / name).write_bytes(json.dumps(record, sort_keys=True, indent=1).encode("utf-8"))
            error = self.refusal(lambda: follow_ups.history(self.folder))
            self.assertEqual(error.status, 500)
            self.assertIn("names a note that is not an earlier note about the same entry", error.message)
            (self.folder / name).write_bytes(original)

        first = self.note()
        other = self.note(self.other_id)
        refused_when("000002.json", lambda record: record.update(follows=first["note_id"]))
        closing = self.close(other["note_id"], about={"kind": "event", "id": self.other_id})
        refused_when("000003.json", lambda record: record["closes"].update(note_id=first["note_id"]))
        self.assertEqual(follow_ups.history(self.folder)[-1], closing)

    def test_exactly_one_record_can_follow_a_parent(self):
        parent = self.note()
        closing = self.close(parent["note_id"])
        records = follow_ups.history(self.folder)
        self.assertEqual(follow_ups.record_after(records, parent["note_id"]), closing)
        self.assertIsNone(follow_ups.record_after(records, closing["note_id"]))
        self.assertEqual(follow_ups.record_after(records, None), parent)
        error = self.refusal(lambda: self.note(parent_note_id=parent["note_id"]))
        self.assertEqual((error.status, error.latest), (409, closing["note_id"]))
        self.assertEqual(self.files(), ["000001.json", "000002.json"])


    def test_ledger_of_reports_a_valid_an_absent_and_an_inconsistent_folder(self):
        records, ledger = follow_ups.ledger_of(self.folder)  # No folder yet.
        self.assertEqual((records, ledger), ([], {"state": "valid", "problem": None, "latest": None}))
        saved = self.note()
        records, ledger = follow_ups.ledger_of(self.folder)
        self.assertEqual((records, ledger), ([saved], {"state": "valid", "problem": None,
                                                       "latest": saved["note_id"]}))
        (self.folder / "000001.json").write_bytes(b"not json")
        records, ledger = follow_ups.ledger_of(self.folder)
        self.assertEqual((records, ledger["state"], ledger["latest"]), ([], "invalid", None))
        self.assertIn("inconsistent", ledger["problem"])


class Views(FollowUps):
    def test_the_entry_view_marks_a_note_saved_on_an_earlier_version_and_names_what_differs(self):
        first = self.shown()
        record = self.note()
        self.refill(title="Synthetic refinery margins article, revised")
        view = follow_ups.entry_view(self.folder, self.inbox, self.item_id, TODAY)
        now = self.shown()
        self.assertEqual((view["view_version"], view["item_id"], view["held"]),
                         ("follow-up-view-0.2", self.item_id, True))
        self.assertEqual(view["current"], {"content_sha256": now["content_sha256"], "version": 2, "versions": 2,
                                           "title": "Synthetic refinery margins article, revised", "excerpt": EXCERPT,
                                           "link": now["link"], "feed_timestamp_raw": now["feed_timestamp"]["raw"]})
        self.assertEqual([version["content_sha256"] for version in view["versions"]],
                         [first["content_sha256"], now["content_sha256"]])
        [shown] = view["records"]
        self.assertEqual(shown["note_id"], record["note_id"])
        self.assertEqual((shown["saved_on"], shown["on_latest"], shown["differs"], shown["basis_held"]),
                         ({"version": 1, "versions": 1}, False, ["title"], True))
        self.assertEqual((view["thread"]["state"], view["ledger"]),
                         ("open", {"state": "valid", "problem": None, "latest": record["note_id"]}))

    def test_a_note_whose_version_is_not_held_is_shown_from_its_own_record(self):
        record = self.note()
        self.refill(title="Synthetic refinery margins article, revised")
        inbox_archive.archive_path(self.inbox, "eia-todayinenergy").unlink()  # The archive is missing here now.
        view = follow_ups.entry_view(self.folder, self.inbox, self.item_id, TODAY)
        self.assertEqual((view["held"], view["versions"], view["current"]["version"], view["current"]["versions"]),
                         (True, [], None, 0))
        [shown] = view["records"]
        self.assertEqual((shown["basis_held"], shown["on_latest"], shown["saved_on"], shown["differs"]),
                         (False, False, {"version": 1, "versions": 1}, ["title"]))
        self.assertEqual(shown["basis"], record["basis"])

    def test_the_entry_view_names_the_state_of_the_archive_that_numbers_its_versions(self):
        """The version number comes from the source's archive; the reply names the archive's state and its fixed problem
        sentence (inbox_archive's, never the file's text), so the page can say why a number is missing. The version on
        screen is still the feed record's, named by its content SHA-256."""
        readable = follow_ups.entry_view(self.folder, self.inbox, self.item_id, TODAY)
        self.assertEqual((readable["current"]["version"], readable["archive"]), (1, {"state": "ok", "problem": None}))
        path = inbox_archive.archive_path(self.inbox, "eia-todayinenergy")
        path.write_bytes(b"not json")
        unread = follow_ups.entry_view(self.folder, self.inbox, self.item_id, TODAY)
        self.assertEqual((unread["held"], unread["current"]["content_sha256"], unread["current"]["version"],
                          unread["current"]["versions"], unread["versions"]),
                         (True, self.shown()["content_sha256"], None, 0, []))
        self.assertEqual(unread["archive"],
                         {"state": "unreadable", "problem": "The local archive is not readable JSON"})
        path.unlink()
        missing = follow_ups.entry_view(self.folder, self.inbox, self.item_id, TODAY)
        self.assertEqual((missing["current"]["version"], missing["archive"]),
                         (None, {"state": "missing", "problem": None}))

    def test_every_closing_is_listed_with_its_words_and_time_a_copper_one_included(self):
        copper = self.copper_notes()
        first = self.note()
        self.clock.advance(minutes=5)
        event_closing = self.close(first["note_id"])
        self.clock.advance(minutes=5)
        copper_words = "TEST VALUE, not the owner's view: the comparison is settled."
        copper_closing = self.close(copper[-1]["note_id"], about=COPPER_ABOUT, copper=copper, text=copper_words)
        listed = follow_ups.closings(follow_ups.history(self.folder), copper)
        self.assertEqual([item["note_id"] for item in listed], [copper_closing["note_id"], event_closing["note_id"]])
        self.assertEqual(set(listed[0]), {"note_id", "parent_note_id", "about", "closes", "text", "saved_at", "account",
                                          "reopened"})
        self.assertEqual((listed[0]["text"], listed[0]["saved_at"], listed[0]["closes"], listed[0]["about"]),
                         (copper_words, "2026-11-11T15:10:00+00:00",
                          {"ledger": "copper", "note_id": copper[-1]["note_id"]}, COPPER_ABOUT))
        self.assertEqual((listed[1]["text"], listed[1]["saved_at"], listed[1]["closes"]["ledger"]),
                         (CLOSING, "2026-11-11T15:05:00+00:00", "follow-ups"))
        self.assertEqual([(item["account"], item["reopened"]) for item in listed],
                         [({"username": "owner"}, False)] * 2)

    def test_a_closing_followed_by_a_note_is_listed_as_reopened(self):
        first = self.note()
        earlier = self.close(first["note_id"])
        self.assertFalse(follow_ups.closings(follow_ups.history(self.folder), [])[0]["reopened"])
        later = self.note()
        self.assertTrue(follow_ups.closings(follow_ups.history(self.folder), [])[0]["reopened"])
        self.close(later["note_id"])
        listed = follow_ups.closings(follow_ups.history(self.folder), [])
        self.assertEqual([(item["note_id"] == earlier["note_id"], item["reopened"]) for item in listed],
                         [(False, False), (True, True)])


if __name__ == "__main__":
    unittest.main()
