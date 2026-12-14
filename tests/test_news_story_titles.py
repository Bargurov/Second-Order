"""A mixed story's headline (owner, 2026-12-07): the reader sees the story's own headline, but nothing prepared for a
model carries a headline that came from a report whose publisher allows display only. Such a story is named, for a
model, by the earliest permitted report's headline, or by a neutral identifier when it has none. Every feed here is
SYNTHETIC, answered by a simulated network; nothing is sent to a model or a publisher."""
from dataclasses import replace
from datetime import timedelta
import json
from pathlib import Path
import tempfile
import unittest

from news_desk_fakes import Feeds, START, SYNTHETIC, assess, desk_in, item, publishers, rss
from second_order import (brief_drafting, econ_context, news_batches, news_feeds, news_reports, news_stories,
                          news_views, relevance_batches, relevance_requests, story_briefs, story_deeper)

# Display only: its headline may be shown, nothing of it may go to a model.
GAZETTE = replace(SYNTHETIC["synthetic-gazette"], display="headline", material="none",
                  material_basis="SYNTHETIC: display only; nothing of it may be used.")
LEDGER = SYNTHETIC["synthetic-ledger"]
RESTRICTED = "SYNTHETIC Gazette: smelter strike spreads to a second port"
MARK = "second port"  # Words only the restricted headline holds.
RESTRICTED_EXCERPT = "SYNTHETIC-RESTRICTED-EXCERPT the gazette's own summary."
ALONE = "SYNTHETIC Gazette: refinery fire under investigation"  # A story of display-only reports alone.
PERMITTED = "SYNTHETIC Ledger: ministry confirms strike at the national smelter"
NOW = START + timedelta(hours=3)


class MixedStoryCase(unittest.TestCase):
    """A story founded by a display-only report (so its headline is that report's), joined by a permitted one."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        network = Feeds({
            GAZETTE.feed.feed_url: (200, rss([item(GAZETTE.feed.link_host, "strike", RESTRICTED, START,
                                                   RESTRICTED_EXCERPT),
                                              item(GAZETTE.feed.link_host, "fire", ALONE, START + timedelta(minutes=30),
                                                   "SYNTHETIC: a fire.")])),
            LEDGER.feed.feed_url: (200, rss([item(LEDGER.feed.link_host, "confirm", PERMITTED,
                                                  START + timedelta(hours=1), "SYNTHETIC: the ministry confirmed the "
                                                                             "strike at the national smelter.")]))})
        self.desk = desk_in(Path(folder.name), publishers({GAZETTE.key: GAZETTE, LEDGER.key: LEDGER}), network)
        news_feeds.refresh(self.desk.feeds, self.desk.fetcher, [GAZETTE, LEDGER], lambda: NOW)
        reports = news_reports.pool(self.desk.inbox, self.desk.feeds, self.desk.publishers)["reports"]
        news_stories.group(self.desk.newsroom, reports, set(), "setup", NOW, "group-key-0001")
        news_stories.merge(self.desk.newsroom, self.story_id(PERMITTED), {
            "into": self.story_id(RESTRICTED), "reason": "SYNTHETIC: one strike", "idempotency_key": "merge-key-0001"},
            "setup", NOW)
        self.mixed = self.story_id(RESTRICTED)

    def story_id(self, title: str) -> str:
        return next(story_id for story_id, story in news_views.world(self.desk, NOW)["stories"].items()
                    if any(row["title"] == title for row in story["reports"]))

    def story(self, story_id: str | None = None) -> dict:
        return news_views.world(self.desk, NOW)["stories"][story_id or self.mixed]

    def assertNotForModel(self, prepared: object):
        text = prepared.decode("utf-8") if isinstance(prepared, bytes) else json.dumps(prepared, ensure_ascii=False)
        self.assertNotIn(MARK, text)
        self.assertNotIn(RESTRICTED_EXCERPT, text)


class MixedStoryTest(MixedStoryCase):
    def test_the_reader_sees_the_story_headline_and_a_model_gets_a_permitted_one(self):
        story = self.story()
        self.assertEqual((story["title"], story["title_basis"]), (RESTRICTED, "first_report"))
        self.assertEqual([row["material"] for row in story["reports"]], ["none", "permitted"])
        self.assertEqual((story["analysis_title"], story["analysis_title_basis"]), (PERMITTED, "permitted_report"))
        page = news_views.story_view(self.desk, self.mixed, NOW)  # What the reader's story page shows.
        self.assertEqual((page["title"], page["title_basis"]), (RESTRICTED, "first_report"))
        self.assertNotIn(PERMITTED, json.dumps(page["title"]))

    def test_both_brief_stages_name_the_story_by_the_permitted_headline(self):
        story = self.story()
        requests = {1: brief_drafting.stage_1_bytes(story, story["material"], self.desk.texts),
                    2: brief_drafting.stage_2_bytes(story, story["material"], self.desk.texts, None,
                                                    brief_drafting.largest(story["material"]), "brief-s1-" + "1" * 16)}
        for stage, request in requests.items():
            with self.subTest(stage=stage):
                user = json.loads(request)["messages"][0]["content"]
                self.assertTrue(user.startswith(f"Story: {PERMITTED}\n"))
                self.assertNotForModel(request)

    def test_go_deeper_saves_the_permitted_headline_and_its_text_names_the_story_by_it(self):
        form = story_deeper.source_form(self.story(), "synthetic-user", self.desk.texts)
        self.assertEqual(form["headline"], PERMITTED)
        self.assertIn(f"\nStory: {PERMITTED}\n", form["source_text"])
        self.assertNotForModel(form)

    def test_the_relevance_request_and_both_packets_carry_no_restricted_headline(self):
        story = self.story()
        body = relevance_requests.request_body(story, {})
        self.assertIn(f'"story_headline": "{PERMITTED}"', body["messages"][0]["content"])
        self.assertNotForModel(body)
        batch, _ = relevance_batches.preview(self.desk, NOW, "assisted", story_ids=[self.mixed])
        packet = relevance_batches.packet(self.desk, batch["batch_id"], NOW)
        self.assertEqual([row["material"]["story_headline"] for row in packet["items"]], [PERMITTED])
        self.assertNotForModel(packet)
        assess(self.desk, NOW)  # SYNTHETIC: assessed as relevant, so its brief may be prepared.
        batch, _ = news_batches.preview(self.desk, NOW, "assisted", story_ids=[self.mixed])
        packet = news_batches.packet(self.desk, batch["batch_id"], NOW)
        self.assertEqual([row["title"] for row in packet["items"]], [PERMITTED])
        self.assertNotForModel(packet)

    def test_a_context_item_from_this_story_names_it_by_the_permitted_headline(self):
        story = self.story()
        row = story["material"]["reports"][0]
        found = econ_context._publication(self.desk, story, row, "p1", "earlier_release", "SYNTHETIC: why.")
        self.assertEqual((found["story_title"], found["title"]), (PERMITTED, PERMITTED))

    def test_a_story_of_display_only_reports_has_a_neutral_name_for_a_model(self):
        alone = self.story(self.story_id(ALONE))
        self.assertEqual(alone["title"], ALONE)
        self.assertEqual((alone["analysis_title"], alone["analysis_title_basis"]),
                         (f"News story {alone['story_id']}", "neutral"))
        self.assertEqual(alone["material"]["reports"], [])

    def test_an_editors_headline_is_used_unless_it_repeats_a_display_only_one(self):
        news_stories.retitle(self.desk.newsroom, self.mixed, {"title": "Smelter strike: the editors' headline",
                                                              "reason": "SYNTHETIC", "idempotency_key": "title-key-0001"},
                             "setup", NOW)
        self.assertEqual((self.story()["analysis_title"], self.story()["analysis_title_basis"]),
                         ("Smelter strike: the editors' headline", "story"))
        news_stories.retitle(self.desk.newsroom, self.mixed, {"title": RESTRICTED.upper(), "reason": "SYNTHETIC",
                                                              "idempotency_key": "title-key-0002"}, "setup", NOW)
        story = self.story()
        self.assertEqual((story["title"], story["analysis_title"]), (RESTRICTED.upper(), PERMITTED))


class DetachedFounderTest(MixedStoryCase):
    """The restricted founding report detached into a story of its own (owner, 2026-12-07): the story it left still
    takes its reader's headline from that founder, but nothing prepared for a model names it so."""

    def setUp(self):
        super().setUp()
        reports = news_reports.pool(self.desk.inbox, self.desk.feeds, self.desk.publishers)["reports"]
        founder = next(row["entry_id"] for row in self.story()["reports"] if row["title"] == RESTRICTED)
        done, _ = news_stories.detach(self.desk.newsroom, self.mixed, {
            "entry_id": founder, "reason": "SYNTHETIC: a separate report", "idempotency_key": "detach-key-0001"},
            reports, "setup", NOW)
        self.detached = done["new_story_id"]

    def test_the_story_left_holds_the_permitted_report_alone_and_its_reader_headline_is_unchanged(self):
        story = self.story()
        self.assertEqual([row["title"] for row in story["reports"]], [PERMITTED])
        self.assertEqual((story["title"], story["title_basis"]), (RESTRICTED, "first_report"))
        page = news_views.story_view(self.desk, self.mixed, NOW)
        self.assertEqual((page["title"], page["title_basis"]), (RESTRICTED, "first_report"))
        self.assertEqual((story["analysis_title"], story["analysis_title_basis"]), (PERMITTED, "permitted_report"))

    def test_both_brief_stages_send_the_permitted_headline(self):
        story = self.story()
        requests = {1: brief_drafting.stage_1_bytes(story, story["material"], self.desk.texts),
                    2: brief_drafting.stage_2_bytes(story, story["material"], self.desk.texts, None,
                                                    brief_drafting.largest(story["material"]), "brief-s1-" + "2" * 16)}
        for stage, request in requests.items():
            with self.subTest(stage=stage):
                user = json.loads(request)["messages"][0]["content"]
                self.assertTrue(user.startswith(f"Story: {PERMITTED}\n"))
                self.assertNotForModel(request)

    def test_go_deeper_and_the_relevance_request_send_the_permitted_headline(self):
        story = self.story()
        form = story_deeper.source_form(story, "synthetic-user", self.desk.texts)
        self.assertEqual(form["headline"], PERMITTED)
        self.assertIn(f"\nStory: {PERMITTED}\n", form["source_text"])
        self.assertNotForModel(form)
        body = relevance_requests.request_body(story, {})
        self.assertIn(f'"story_headline": "{PERMITTED}"', body["messages"][0]["content"])
        self.assertNotForModel(body)

    def test_the_detached_report_is_a_story_of_its_own_with_a_neutral_name_for_a_model(self):
        alone = self.story(self.detached)
        self.assertEqual(([row["title"] for row in alone["reports"]], alone["title"]), ([RESTRICTED], RESTRICTED))
        self.assertEqual((alone["analysis_title"], alone["analysis_title_basis"]),
                         (f"News story {self.detached}", "neutral"))


class AnalysisTitleRuleTest(unittest.TestCase):
    """story_briefs.analysis_title on its own: the words decide, not which publisher wrote them first."""

    def test_the_rule(self):
        def row(title: str, material: str, at: str) -> dict:
            return {"title": title, "material": material, "at": at, "entry_id": f"e-{at}"}
        cases = {
            "a permitted report holds the same words": ([row(RESTRICTED, "none", "1"), row(RESTRICTED, "permitted", "2")],
                                                        RESTRICTED, (RESTRICTED, "story")),
            "only a display-only report holds them": ([row(RESTRICTED, "none", "1"), row(PERMITTED, "permitted", "3"),
                                                       row("SYNTHETIC later permitted", "permitted", "4")],
                                                      RESTRICTED, (PERMITTED, "permitted_report")),
            "spacing, case and punctuation do not hide them": ([row(RESTRICTED, "none", "1"),
                                                                row(PERMITTED, "permitted", "3")],
                                                               f"  {RESTRICTED.lower()}!", (PERMITTED, "permitted_report")),
            "no permitted report": ([row(RESTRICTED, "none", "1")], RESTRICTED, ("News story s1", "neutral")),
            "the editors' own words": ([row(RESTRICTED, "none", "1")], "Editors' words", ("Editors' words", "story")),
        }
        for label, (rows, title, expected) in cases.items():
            with self.subTest(case=label):
                self.assertEqual(story_briefs.analysis_title("s1", title, rows), expected)

    def test_a_display_only_headline_held_anywhere_on_the_desk_is_not_used(self):
        """A founder detached from the story, or an editors' headline copied from another story's report."""
        def row(title: str, material: str, at: str) -> dict:
            return {"title": title, "material": material, "at": at, "entry_id": f"e-{at}"}
        desk = [row(RESTRICTED, "none", "1"), row(PERMITTED, "permitted", "3"), row(ALONE, "none", "4")]
        shown_only = story_briefs.display_only_titles(desk)
        cases = {RESTRICTED: (PERMITTED, "permitted_report"), ALONE.lower(): (PERMITTED, "permitted_report"),
                 PERMITTED: (PERMITTED, "story"), "Editors' words": ("Editors' words", "story")}
        for title, expected in cases.items():
            with self.subTest(title=title):
                self.assertEqual(story_briefs.analysis_title("s1", title, [desk[1]], shown_only), expected)
        self.assertEqual(story_briefs.analysis_title("s1", RESTRICTED, [], shown_only), ("News story s1", "neutral"))


if __name__ == "__main__":
    unittest.main()
