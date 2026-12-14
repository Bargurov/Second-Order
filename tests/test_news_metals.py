"""Metals in the news (owner's Part B, 2026-12-06 and 2026-12-07): the interest metals (news-interests-0.3), matched
deterministically by its terms; three publishers examined for news-registry-0.6 (ICSG, the IEA's news and commentaries,
USGS news releases), each recorded with what its own terms allow and connected only where access and use are
permitted; and the USGS feed's rights read entry by entry (event-inbox-parser-0.3): only an entry the feed credits to
the USGS alone keeps its excerpt. Every feed response here is SYNTHETIC, answered by a simulated network; nothing
reaches a publisher."""
from datetime import timedelta
from html import escape
import json
from pathlib import Path
import tempfile
import unittest

from news_desk_fakes import Feeds, START, desk_in, rfc822
from second_order import event_inbox, inbox_archive, news_feeds, news_registry, news_reports, story_briefs, user_news

NOW = START + timedelta(hours=6)
# The owner's terms (2026-12-06), as listed; the plural forms and the exchange's name are this vocabulary's own.
TERMS = ("copper", "smelter", "smelters", "TC/RC", "TC/RCs", "cathode", "cathodes", "ore grade", "ore grades",
         "mine output", "LME", "London Metal Exchange")
CONTEXT = ("concentrate", "concentrates", "treatment charge", "treatment charges")  # Only beside a term above,
CONTEXT_PAIR = (("treatment charge", "treatment charges"), ("concentrate", "concentrates"))  # or one of each together.


def metals(title: str, excerpt: str | None = None, source: str = "synthetic") -> dict | None:
    return next((topic for topic in user_news.topics(source, title, excerpt) if topic["interest"] == "metals"), None)


class VocabularyTest(unittest.TestCase):
    def test_metals_is_an_interest_with_the_owner_terms_and_its_context_terms(self):
        interest = user_news.BY_SLUG["metals"]
        self.assertEqual((interest.label, interest.sources), ("Metals", ()))
        self.assertEqual(interest.terms, TERMS)
        self.assertEqual(interest.context, CONTEXT)
        self.assertEqual(interest.pair, CONTEXT_PAIR)
        self.assertEqual([item.slug for item in user_news.INTERESTS][-1], "metals")
        vocabulary = user_news.vocabulary()
        self.assertEqual(vocabulary["vocabulary_version"], "news-interests-0.3")
        row = next(item for item in vocabulary["interests"] if item["interest"] == "metals")
        self.assertEqual((row["terms"], row["context_terms"], row["context_pair"]),
                         (list(TERMS), list(CONTEXT), [list(group) for group in CONTEXT_PAIR]))
        self.assertTrue(all(item["context_terms"] == [] and item["context_pair"] == []
                            for item in vocabulary["interests"] if item["interest"] != "metals"))
        self.assertIn("only beside", vocabulary["rule"])
        self.assertIn("together", vocabulary["rule"])


class MatchingTest(unittest.TestCase):
    def test_headlines_about_metals_match_and_name_their_terms(self):
        cases = {
            "Copper prices climb as Chile output slips": ["copper"],
            "Smelter fees hit a record low in the annual benchmark": ["smelter"],
            "Annual TC/RC benchmark settles at zero": ["TC/RC"],
            "Spot TC/RCs stay negative for a third year": ["TC/RCs"],
            "LME stocks fall to a two-year low": ["LME"],
            "London Metal Exchange suspends nickel trading": ["London Metal Exchange"],
            "Ore grade decline raises costs at Andean mines": ["ore grade"],
            "Peru mine output falls 4% in October": ["mine output"],
            "Cathode premiums rise in Shanghai": ["cathode"],
            "Copper concentrate shipments from Peru rise": ["copper", "concentrate"],
            "Treatment charges slump as smelters compete for concentrate": ["smelters", "concentrate",
                                                                            "treatment charges"],
        }
        for title, terms in cases.items():
            with self.subTest(title=title):
                found = metals(title)
                self.assertIsNotNone(found)
                self.assertEqual(found["basis"], "terms")
                self.assertEqual(sorted(term["term"] for term in found["terms"]), sorted(terms))

    def test_similar_headlines_that_are_not_about_metals_do_not_match(self):
        for title in ("Investors concentrate on the Fed's minutes",  # A verb, with no metals term beside it.
                      "Hospitals raise treatment charges for uninsured patients",
                      "Orange juice concentrate prices jump after a frost",
                      "Copperfield returns to the Las Vegas stage",  # A whole word only.
                      "Concentrated solar power plant opens in Spain",
                      "Mine safety rules tightened after an accident",
                      "Output at German factories rose in October",
                      "Grade inflation spreads at universities",
                      "Smelt season opens on Lake Michigan"):
            with self.subTest(title=title):
                self.assertIsNone(metals(title))

    def test_a_term_in_the_excerpt_matches_and_a_context_term_needs_a_term_in_the_same_entry(self):
        found = metals("Peru's exports rose in October", "Copper shipments led the increase.")
        self.assertEqual(found["terms"], [{"term": "copper", "field": "excerpt"}])
        found = metals("Concentrate imports rose in October", "Smelters in China bought more.")
        self.assertEqual(found["terms"], [{"term": "smelters", "field": "excerpt"},
                                          {"term": "concentrate", "field": "title"}])
        self.assertIsNone(metals("Concentrate imports rose in October", "Juice makers bought more."))

    def test_a_treatment_charge_with_a_concentrate_is_metals_without_a_third_word(self):
        found = metals("Treatment charges collapse as zinc concentrate shipments rise")  # "zinc" is no metals term.
        self.assertEqual((found["basis"], found["terms"]),
                         ("terms", [{"term": "concentrate", "field": "title"},
                                    {"term": "treatment charges", "field": "title"}]))
        found = metals("Annual talks open", "The treatment charge offered for each tonne of concentrates fell.")
        self.assertEqual([term["term"] for term in found["terms"]], ["concentrates", "treatment charge"])
        for title in ("Hospitals raise treatment charges for uninsured patients",
                      "Orange juice concentrate prices jump after a frost",
                      "Investors concentrate on the Fed's minutes",
                      "Juice makers concentrate on frozen concentrates",  # Two of one group are not a pair.
                      "Clinics cut treatment charges and treatment charge waivers"):
            with self.subTest(title=title):
                self.assertIsNone(metals(title))

    def test_the_other_interests_match_as_before(self):
        self.assertEqual([topic["interest"] for topic in user_news.topics("synthetic", "Copper tariffs rise", None)],
                         ["trade", "metals"])
        self.assertEqual(user_news.topics("synthetic", "Payrolls rose in October", None),
                         [{"interest": "employment", "basis": "terms", "terms": [{"term": "payrolls",
                                                                                  "field": "title"}]}])


ICSG, IEA, USGS = "icsg", "iea-news", "usgs-news"


class RegistryTest(unittest.TestCase):
    def test_three_metals_publishers_are_recorded_with_what_their_own_terms_allow(self):
        self.assertEqual(news_registry.REGISTRY_VERSION, "news-registry-0.6")
        icsg, iea, usgs = (news_registry.PUBLISHERS[key] for key in (ICSG, IEA, USGS))
        for publisher in (icsg, iea, usgs):
            with self.subTest(publisher=publisher.key):
                self.assertEqual(publisher.role, "official")
                self.assertIn("2026-12-06", publisher.checked)
                self.assertTrue(publisher.terms_url.startswith("https://") and publisher.note)
                self.assertIsNone(publisher.live_verified)  # Nothing was requested from any of them.
        # ICSG: no feed, and its notice forbids reproduction without its prior permission.
        self.assertEqual((icsg.status, icsg.feed, icsg.material, icsg.display, icsg.interest),
                         ("needs_agreement", None, "none", "headline", "metals"))
        self.assertIn("prior permission", icsg.checked)
        self.assertEqual(icsg.terms_url, "https://icsg.org/copyright/")  # The owner's address (2026-12-07).
        self.assertIn("https://icsg.org/copyright/", icsg.checked)
        self.assertNotIn("index.php", icsg.checked + icsg.note)
        self.assertTrue(icsg.agreement)
        # The IEA: its own material is CC BY 4.0, but it documents no feed for its news and commentaries.
        self.assertEqual((iea.status, iea.feed, iea.material, iea.interest), ("not_connected", None, "permitted", None))
        self.assertIn("CC BY 4.0", iea.material_basis)
        self.assertIn("no RSS or Atom feed", iea.checked)
        # USGS: public domain, its national news releases feed linked from its own page; connected, not yet requested.
        self.assertEqual((usgs.status, usgs.material, usgs.display, usgs.interest),
                         ("connected", "permitted", "headline_excerpt", None))
        self.assertEqual(usgs.feed.feed_url, "https://www.usgs.gov/news/national-news-release/feed")
        self.assertEqual((usgs.attribution, usgs.feed.link_host, usgs.feed.contact_required, usgs.feed.keep_raw),
                         ("Credit: U.S. Geological Survey", "www.usgs.gov", False, False))
        self.assertIn("public domain", usgs.material_basis.lower())
        self.assertEqual([p.key for p in news_registry.connected() if p.key in (ICSG, IEA, USGS)], [USGS])
        # Entry by entry: the publisher-level display and material are what an entry credited to the USGS alone gets.
        self.assertEqual(usgs.feed.own_credits, ("U.S. Geological Survey", "USGS", "United States Geological Survey",
                                                 "US Geological Survey"))
        self.assertEqual(event_inbox.parser_version(usgs.feed), "event-inbox-parser-0.3")
        self.assertIn("credits to the USGS alone", usgs.note)
        self.assertIn("credits to the USGS alone", usgs.material_basis)

    def test_no_licensed_press_is_added(self):
        licensed = {key for key, p in news_registry.PUBLISHERS.items() if p.headlines == "licence"}
        self.assertEqual(licensed, {"bloomberg", "reuters", "ap"})
        self.assertTrue(all(news_registry.PUBLISHERS[key].status == "needs_agreement" for key in licensed))

    def test_publishers_not_connected_are_never_requested(self):
        with tempfile.TemporaryDirectory() as directory:
            network = Feeds({})
            desk = desk_in(Path(directory), dict(news_registry.PUBLISHERS), network)
            for address in ("https://icsg.org/press-releases/", "https://www.iea.org/news"):
                with self.subTest(address=address), self.assertRaises(Exception):
                    desk.fetcher.fetch(address)
            self.assertEqual(network.requests, [])


FEED_HEAD = ('<?xml version="1.0" encoding="utf-8"?><rss version="2.0" '
             'xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:media="http://search.yahoo.com/mrss/">'
             '<channel><title>Synthetic</title>')


def usgs_item(slug: str, title: str, excerpt: str, extra: str = "") -> str:
    link = f"https://www.usgs.gov/news/national-news-release/{slug}"
    return (f"<item><title>{escape(title)}</title><link>{link}</link><guid>{link}</guid>"
            f"<pubDate>{rfc822(START)}</pubDate>{extra}<description>{escape(excerpt)}</description></item>")


# One entry of each kind. Every excerpt opens with a marker, so a test can look for it in every byte kept.
OWN, EXTERNAL, SHARED, UNCLEAR, MARKED = "own", "partner-study", "joint", "quake", "photo"
# Statements of public domain beside a USGS credit (2026-12-07): only the plain one is unambiguous. A copyright sign
# beside the words, or a rights element that gives an address and no words, is a notice.
PD_PLAIN, PD_DENIED, PD_EXCEPT = "pd-plain", "pd-denied", "pd-except"
PD_SIGN, PD_ADDRESS = "pd-sign", "pd-address"
RIGHTS_ADDRESS = "https://synthetic.example/usgs-rights"
TITLES = {OWN: "Synthetic USGS report: copper mine output in 2026",
          EXTERNAL: "Synthetic study of a copper district",
          SHARED: "Synthetic joint release on smelter emissions",
          UNCLEAR: "Synthetic USGS report on an earthquake swarm",
          MARKED: "Synthetic USGS release with a credited photograph",
          PD_PLAIN: "Synthetic USGS map release stated as public domain",
          PD_DENIED: "Synthetic USGS release stated as not public domain",
          PD_EXCEPT: "Synthetic USGS release with a third-party exception",
          PD_SIGN: "Synthetic USGS release stated as public domain beside a sign",
          PD_ADDRESS: "Synthetic USGS release whose rights are only an address"}
EXCERPTS = {OWN: "OWN-EXCERPT Synthetic estimate of world mine output.",
            EXTERNAL: "EXTERNAL-EXCERPT Synthetic findings of a university team.",
            SHARED: "SHARED-EXCERPT Synthetic joint findings.",
            UNCLEAR: "UNCLEAR-EXCERPT Synthetic seismic note near a smelter.",
            MARKED: "MARKED-EXCERPT Synthetic text. Photo courtesy of Jane Roe.",
            PD_PLAIN: "PDPLAIN-EXCERPT Synthetic map of mineral deposits.",
            PD_DENIED: "PDDENIED-EXCERPT Synthetic text whose rights are reserved.",
            PD_EXCEPT: "PDEXCEPT-EXCERPT Synthetic text with partner material.",
            PD_SIGN: "PDSIGN-EXCERPT Synthetic text beside a symbol.",
            PD_ADDRESS: "PDADDRESS-EXCERPT Synthetic text whose terms are elsewhere."}
EXTRAS = {OWN: "<dc:creator>U.S. Geological Survey</dc:creator>",
          EXTERNAL: ("<dc:creator>Jane Doe, University of Somewhere</dc:creator>"
                     "<dc:rights>© 2026 University of Somewhere. All rights reserved.</dc:rights>"),
          SHARED: "<dc:creator>USGS and NOAA</dc:creator>",
          UNCLEAR: "",
          MARKED: "<dc:creator>USGS</dc:creator><media:credit>Jane Roe</media:credit>",
          PD_PLAIN: "<dc:creator>USGS</dc:creator><dc:rights>Public domain.</dc:rights>",
          PD_DENIED: "<dc:creator>USGS</dc:creator><dc:rights>This material is not in the public domain.</dc:rights>",
          PD_EXCEPT: ("<dc:creator>USGS</dc:creator>"
                      "<dc:rights>Public domain, except third-party material.</dc:rights>"),
          PD_SIGN: "<dc:creator>USGS</dc:creator><dc:rights>Public domain ©</dc:rights>",
          PD_ADDRESS: f'<dc:creator>USGS</dc:creator><media:copyright url="{RIGHTS_ADDRESS}"/>'}
OWNED = (OWN, PD_PLAIN)
NOT_OWN = (EXTERNAL, SHARED, UNCLEAR, MARKED, PD_DENIED, PD_EXCEPT, PD_SIGN, PD_ADDRESS)


def usgs_feed() -> bytes:
    return (FEED_HEAD + "".join(usgs_item(slug, TITLES[slug], EXCERPTS[slug], EXTRAS[slug]) for slug in TITLES)
            + "</channel></rss>").encode("utf-8")


class UsgsFeedCase(unittest.TestCase):
    """One explicit refresh of the USGS feed, answered by the SYNTHETIC feed above."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        usgs = news_registry.PUBLISHERS[USGS]
        self.network = Feeds({usgs.feed.feed_url: (200, usgs_feed())})
        self.desk = desk_in(self.root, dict(news_registry.PUBLISHERS), self.network)
        self.view = news_feeds.refresh(self.desk.feeds, self.desk.fetcher, [usgs], lambda: NOW)
        pool = news_reports.pool(self.desk.inbox, self.desk.feeds, self.desk.publishers)["reports"]
        self.reports = {row["link"].rsplit("/", 1)[1]: row for row in pool.values() if row["source"] == USGS}
        state, record, _ = event_inbox.read_record(self.desk.feeds, USGS, usgs.feed)
        self.assertEqual(state, "ok")
        self.stored = {item["link"].rsplit("/", 1)[1]: item for item in record["last_success"]["items"]}


class ConnectionTest(UsgsFeedCase):
    def test_the_usgs_feed_is_read_once_credited_and_its_metals_entry_found_by_its_words(self):
        self.assertEqual(self.network.requests, [news_registry.PUBLISHERS[USGS].feed.feed_url])
        self.assertEqual([row["outcome"] for row in self.view["refreshed"]], ["ok"])
        self.assertEqual({slug: row["title"] for slug, row in self.reports.items()}, TITLES)
        own = self.reports[OWN]
        self.assertIn("metals", [topic["interest"] for topic in own["topics"]])
        self.assertEqual((own["display"], own["material"], own["attribution"]),
                         ("headline_excerpt", "permitted", "Credit: U.S. Geological Survey"))
        # The earthquake entry's excerpt names a smelter, but that excerpt is not kept (no creator), so it is no metals.
        self.assertNotIn("metals", [topic["interest"] for topic in self.reports[UNCLEAR]["topics"]])


class ItemRightsTest(UsgsFeedCase):
    """The regular refresh path (news_feeds.refresh) on a SYNTHETIC USGS feed holding one entry of each kind."""

    def test_an_entry_credited_to_the_usgs_alone_keeps_and_shows_its_excerpt_as_material(self):
        self.assertEqual(self.stored[OWN]["rights"], {"basis": "own", "credited": ["U.S. Geological Survey"],
                                                      "notice": None})
        self.assertEqual(self.stored[OWN]["excerpt"], EXCERPTS[OWN])
        report = self.reports[OWN]
        self.assertEqual((report["excerpt"], report["item_rights"]["basis"]), (EXCERPTS[OWN], "own"))

    def test_an_external_creator_with_a_rights_notice_keeps_headline_and_link_only(self):
        self.assertEqual(self.stored[EXTERNAL]["rights"],
                         {"basis": "external", "credited": ["Jane Doe, University of Somewhere"],
                          "notice": "© 2026 University of Somewhere. All rights reserved."})
        self.assertIsNone(self.stored[EXTERNAL]["excerpt"])
        report = self.reports[EXTERNAL]
        self.assertEqual((report["title"], report["link"], report["excerpt"], report["display"], report["material"]),
                         (TITLES[EXTERNAL], f"https://www.usgs.gov/news/national-news-release/{EXTERNAL}", None,
                          "headline", "none"))
        self.assertEqual(report["attribution"], "By Jane Doe, University of Somewhere; listed by U.S. Geological Survey")

    def test_shared_or_unclear_credit_is_treated_like_an_external_creator(self):
        expected = {SHARED: {"basis": "shared", "credited": ["USGS and NOAA"], "notice": None},
                    UNCLEAR: {"basis": "unclear", "credited": [], "notice": None},
                    MARKED: {"basis": "shared", "credited": ["USGS", "Jane Roe"],
                             "notice": "a rights mark in the feed's text (\"courtesy of\")"}}
        for slug, rights in expected.items():
            with self.subTest(entry=slug):
                self.assertEqual(self.stored[slug]["rights"], rights)
                self.assertIsNone(self.stored[slug]["excerpt"])
                self.assertEqual((self.reports[slug]["excerpt"], self.reports[slug]["display"],
                                  self.reports[slug]["material"]), (None, "headline", "none"))
        self.assertEqual(self.reports[UNCLEAR]["attribution"], "Listed by U.S. Geological Survey; creator not stated")

    def test_no_excerpt_but_the_usgs_own_is_kept_in_any_byte_written(self):
        written = b"".join(path.read_bytes() for path in self.root.rglob("*") if path.is_file())
        self.assertIn(b"OWN-EXCERPT", written)
        for slug in NOT_OWN:
            with self.subTest(entry=slug):
                self.assertNotIn(EXCERPTS[slug].split()[0].encode("utf-8"), written)
        self.assertFalse(any("raw" in path.parts for path in self.root.rglob("*")))  # keep_raw is off.

    def test_public_domain_is_accepted_only_when_the_whole_statement_says_so(self):
        self.assertEqual(self.stored[PD_PLAIN]["rights"], {"basis": "own", "credited": ["USGS"], "notice": None})
        self.assertEqual(self.stored[PD_PLAIN]["excerpt"], EXCERPTS[PD_PLAIN])
        self.assertEqual((self.reports[PD_PLAIN]["display"], self.reports[PD_PLAIN]["material"]),
                         ("headline_excerpt", "permitted"))
        for slug, notice in ((PD_DENIED, "This material is not in the public domain."),
                             (PD_EXCEPT, "Public domain, except third-party material.")):
            with self.subTest(entry=slug):
                self.assertEqual(self.stored[slug]["rights"], {"basis": "shared", "credited": ["USGS"],
                                                               "notice": notice})
                self.assertIsNone(self.stored[slug]["excerpt"])
                self.assertEqual((self.reports[slug]["excerpt"], self.reports[slug]["material"]), (None, "none"))

    def test_a_copyright_sign_or_an_address_alone_keeps_headline_and_link_only(self):
        written = b"".join(path.read_bytes() for path in self.root.rglob("*") if path.is_file())
        for slug, notice in ((PD_SIGN, "Public domain ©"), (PD_ADDRESS, f"rights stated at {RIGHTS_ADDRESS}")):
            with self.subTest(entry=slug):
                self.assertEqual(self.stored[slug]["rights"], {"basis": "shared", "credited": ["USGS"],
                                                               "notice": notice})
                self.assertIsNone(self.stored[slug]["excerpt"])
                report = self.reports[slug]
                self.assertEqual((report["title"], report["link"], report["excerpt"], report["display"],
                                  report["material"]),
                                 (TITLES[slug], f"https://www.usgs.gov/news/national-news-release/{slug}", None,
                                  "headline", "none"))
                self.assertNotIn(EXCERPTS[slug].split()[0].encode("utf-8"), written)
        # "Public domain." beside the same credit is still the USGS's own: its excerpt is kept and may be used.
        self.assertEqual((self.stored[PD_PLAIN]["rights"]["basis"], self.stored[PD_PLAIN]["excerpt"]),
                         ("own", EXCERPTS[PD_PLAIN]))
        found = story_briefs.material("synthetic-story", [self.reports[slug] for slug in (PD_PLAIN, PD_SIGN, PD_ADDRESS)])
        self.assertEqual([row["title"] for row in found["reports"]], [TITLES[PD_PLAIN]])
        self.assertEqual({row["title"] for row in found["not_used"]}, {TITLES[PD_SIGN], TITLES[PD_ADDRESS]})
        sent = json.dumps(found, ensure_ascii=False)
        self.assertNotIn("PDSIGN-EXCERPT", sent)
        self.assertNotIn("PDADDRESS-EXCERPT", sent)

    def test_only_the_usgs_own_entries_are_material_for_a_model(self):
        found = story_briefs.material("synthetic-story", list(self.reports.values()))
        self.assertEqual({row["title"] for row in found["reports"]}, {TITLES[slug] for slug in OWNED})
        left = {row["title"]: row["reason"] for row in found["not_used"]}
        self.assertEqual(set(left), {TITLES[slug] for slug in NOT_OWN})
        self.assertTrue(all("does not credit it to U.S. Geological Survey alone" in reason for reason in left.values()))
        sent = json.dumps(found)
        self.assertTrue(all(EXCERPTS[slug].split()[0] not in sent for slug in NOT_OWN))

    def test_a_record_holding_an_excerpt_for_an_entry_not_the_usgs_own_is_refused(self):
        usgs = news_registry.PUBLISHERS[USGS].feed
        path = self.desk.feeds / f"{USGS}.json"
        record = json.loads(path.read_bytes())
        external = next(item for item in record["last_success"]["items"] if item["rights"]["basis"] == "external")
        external["excerpt"] = "Tampered."
        path.write_bytes(json.dumps(record).encode("utf-8"))
        self.assertEqual(event_inbox.read_record(self.desk.feeds, USGS, usgs)[0], "unreadable")

    def tampered(self, slug: str, change) -> dict:
        record = json.loads((self.desk.feeds / f"{USGS}.json").read_bytes())
        item = next(item for item in record["last_success"]["items"] if item["link"].endswith(f"/{slug}"))
        change(item["rights"])
        return record

    def test_a_record_whose_credit_or_notice_does_not_support_own_is_refused(self):
        usgs = news_registry.PUBLISHERS[USGS].feed
        path = self.desk.feeds / f"{USGS}.json"
        changes = {"a notice beside own": (OWN, lambda rights: rights.update(notice="© 2026 Somebody")),
                   "another creator beside own": (OWN, lambda rights: rights.update(credited=["Jane Doe"])),
                   "no creator beside own": (OWN, lambda rights: rights.update(credited=[])),
                   "an office beside own": (OWN, lambda rights: rights.update(credited=["USGS Volcano Science Center"])),
                   "external relabelled own": (EXTERNAL, lambda rights: rights.update(basis="own")),
                   "unclear relabelled external": (UNCLEAR, lambda rights: rights.update(basis="external"))}
        original = path.read_bytes()
        for label, (slug, change) in changes.items():
            with self.subTest(change=label):
                path.write_bytes(json.dumps(self.tampered(slug, change)).encode("utf-8"))
                self.assertEqual(event_inbox.read_record(self.desk.feeds, USGS, usgs)[0], "unreadable")
        path.write_bytes(original)
        self.assertEqual(event_inbox.read_record(self.desk.feeds, USGS, usgs)[0], "ok")

    def test_an_archive_whose_credit_or_notice_does_not_support_own_is_refused(self):
        usgs = news_registry.PUBLISHERS[USGS].feed
        path = inbox_archive.archive_path(self.desk.feeds, USGS)

        def read() -> str:
            return inbox_archive.read_archive(self.desk.feeds, USGS, usgs.feed_url, lambda link: True,
                                              own_credits=usgs.own_credits)[0]
        self.assertEqual(read(), "ok")
        original = path.read_bytes()
        for label, change in (("a notice", {"notice": "© 2026 Somebody"}), ("another creator", {"credited": ["NOAA"]})):
            with self.subTest(change=label):
                archive = json.loads(original)
                version = next(entry for entry in archive["entries"] if entry["identity"].endswith(f"/{OWN}"))[
                    "versions"][-1]
                version["rights"].update(change)
                version["content_sha256"] = inbox_archive.content_sha256(version)  # Only the rights disagree.
                path.write_bytes(json.dumps(archive).encode("utf-8"))
                self.assertEqual(read(), "unreadable")
        path.write_bytes(original)
        self.assertEqual(read(), "ok")


class ItemRightsRuleTest(unittest.TestCase):
    """The rule itself, entry by entry, on SYNTHETIC entries read by the parser (no network)."""

    def rights(self, extra: str, excerpt: str = "Synthetic text.") -> dict:
        parsed = event_inbox.parse_feed((FEED_HEAD + usgs_item("x", "Synthetic title", excerpt, extra)
                                         + "</channel></rss>").encode("utf-8"), news_registry.USGS_NEWS)
        item = parsed["items"][0]
        return {**item["rights"], "excerpt": item["excerpt"]}

    def test_each_kind_of_credit(self):
        cases = {
            "<dc:creator>USGS</dc:creator>": ("own", True),
            "<dc:creator>U.S. Geological Survey (USGS)</dc:creator>": ("own", True),
            "<dc:creator>USGS Volcano Science Center</dc:creator>": ("shared", False),  # An office or a partner?
            "<dc:creator>U.S. Geological Survey</dc:creator><dc:creator>NOAA</dc:creator>": ("shared", False),
            "<author>news@usgs.gov (United States Geological Survey)</author>": ("own", True),
            "<dc:creator>USGS</dc:creator><dc:rights>Public domain</dc:rights>": ("own", True),
            "<dc:creator>USGS</dc:creator><dc:rights>In the U.S. public domain</dc:rights>": ("own", True),
            "<dc:creator>USGS</dc:creator><dc:rights>Not public domain</dc:rights>": ("shared", False),
            "<dc:creator>USGS</dc:creator><dc:rights>Public domain (see credits)</dc:rights>": ("shared", False),
            "<dc:creator>USGS</dc:creator><dc:rights>Public domain except photographs</dc:rights>": ("shared", False),
            "<dc:creator>USGS</dc:creator><dc:rights>Public domain.</dc:rights>": ("own", True),
            "<dc:creator>USGS</dc:creator><dc:rights>Public domain ©</dc:rights>": ("shared", False),
            "<dc:creator>USGS</dc:creator><dc:rights>© Public domain</dc:rights>": ("shared", False),
            "<dc:creator>USGS</dc:creator><dc:rights>Public domain (c)</dc:rights>": ("shared", False),
            "<dc:creator>USGS</dc:creator><dc:rights>Public domain 2026</dc:rights>": ("shared", False),
            f'<dc:creator>USGS</dc:creator><media:copyright url="{RIGHTS_ADDRESS}"/>': ("shared", False),
            f'<dc:creator>USGS</dc:creator><media:copyright url="{RIGHTS_ADDRESS}">Public domain</media:copyright>':
                ("shared", False),
            "<dc:creator>USGS</dc:creator><dc:rights></dc:rights>": ("shared", False),
            "<dc:creator>USGS</dc:creator><dc:rights>Copyright 2026 Somebody</dc:rights>": ("shared", False),
            "<dc:creator>USGS</dc:creator><media:copyright>Somebody</media:copyright>": ("shared", False),
            "<dc:creator>Jane Doe</dc:creator>": ("external", False),  # A name the feed does not tie to the USGS.
            "<dc:rights>All rights reserved</dc:rights>": ("external", False),
            "": ("unclear", False),
        }
        for extra, (basis, kept) in cases.items():
            with self.subTest(extra=extra):
                found = self.rights(extra)
                self.assertEqual((found["basis"], found["excerpt"] is not None), (basis, kept))

    def test_a_rights_mark_in_the_text_counts_and_only_the_mark_is_noted(self):
        found = self.rights("<dc:creator>USGS</dc:creator>", "Synthetic text. (c) 2026 A. Person, used with permission.")
        self.assertEqual((found["basis"], found["excerpt"]), ("shared", None))
        self.assertEqual(found["notice"], "a rights mark in the feed's text (\"(c) 2026\")")


if __name__ == "__main__":
    unittest.main()
