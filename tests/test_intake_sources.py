"""All publications and feeds below are synthetic. No requests, stored news or archives."""

import json
import unittest

from second_order.intake_sources import SOURCES, allowed, discover, extract


TODAY = "eia-todayinenergy"
PRESS = "eia-press"
DOE = "doe-announcements"
POLICY = "federal-register"
STORY = "https://www.eia.gov/todayinenergy/detail.php?id=12345"
RELEASE = "https://www.eia.gov/pressroom/releases/press999.php"
ANNOUNCEMENT = "https://www.energy.gov/articles/synthetic-announcement"
DOCUMENT = "https://www.govinfo.gov/content/pkg/FR-2026-03-12/html/2026-12345.htm"
TEXT = "Synthetic report on a change in diesel inventories at the example terminal. " * 4


def rss(*links):
    items = "".join(
        f"<item><title>Synthetic</title><link>{url}</link><description>Summary</description>"
        f"<guid>synthetic-{i}</guid></item>"
        for i, url in enumerate(links)
    )
    return f"<rss><channel>{items}</channel></rss>".encode()


def today(extra=""):
    return (
        f'<html><body><div class="tie-article"><h1>Synthetic story</h1><span class="date">March 12, 2026</span>'
        f'<div class="source">Figure excluded</div><p>{TEXT}</p>{extra}</div></body></html>'
    ).encode()


def policy_feed(*items):
    return json.dumps({"results": list(items)}).encode()


def policy_body(number="2026-12345"):
    return f"""<html><head><title>Synthetic policy</title></head><body><pre>
[Federal Register Volume 91, Number 49 (Thursday, March 12, 2026)]
[Rules and Regulations]
[Pages 10000-10002]
From the Federal Register Online via the Government Publishing Office [www.gpo.gov]
[FR Doc No: {number}]

SYNTHETIC AGENCY
{TEXT}
[FR Doc. {number} Filed 3-11-26; 8:45 am]
BILLING CODE 0000-00-P
</pre></body></html>""".encode()


class Discovery(unittest.TestCase):
    def test_catalogue_and_single_publication_per_url(self):
        self.assertEqual(set(SOURCES), {TODAY, PRESS, DOE, POLICY})
        for key, url in ((TODAY, STORY), (PRESS, RELEASE), (DOE, ANNOUNCEMENT)):
            spec = SOURCES[key]
            self.assertEqual(spec.lane, "story")
            self.assertTrue(spec.feed_url.startswith("https://"))
            self.assertGreaterEqual(spec.pause_seconds, 1)
            self.assertFalse(allowed(key, spec.feed_url))
            self.assertTrue(allowed(key, url))
            rows = discover(key, rss("https://example.com/story", url, url))
            self.assertEqual(len(rows), 1)
            self.assertEqual(set(rows[0]), {"entry_id", "url"})
            self.assertEqual(rows[0]["url"], url)
            self.assertEqual(rows, discover(key, rss(url)))
        self.assertTrue(SOURCES[TODAY].enabled)
        self.assertFalse(SOURCES[DOE].enabled)
        self.assertFalse(SOURCES[POLICY].enabled)

    def test_refuse_noncanonical_cross_source_and_deceptive_urls(self):
        for key, url in ((TODAY, STORY), (PRESS, RELEASE), (DOE, ANNOUNCEMENT), (POLICY, DOCUMENT)):
            for bad in (
                "http" + url[5:],
                url + "#",
                url + "?preview",
                url + "/..",
                url + "%2F",
                url.replace("www.", "user@www."),
                url.replace(".gov/", ".gov:443/"),
                url.replace(".gov/", ".gov.invalid/"),
                url.replace(".gov/", ".gov\\@invalid/"),
                url.replace(".gov/", ".gov/%2e%2e/"),
                url + "\t",
                url.replace("www.", "\nwww."),
            ):
                with self.subTest(key=key, url=bad):
                    self.assertFalse(allowed(key, bad))
            for other in set(SOURCES) - {key}:
                self.assertFalse(allowed(other, url))
        self.assertFalse(allowed(TODAY, STORY + "&redirect=abc"))
        self.assertFalse(allowed("unknown", STORY))
        self.assertFalse(allowed(POLICY, DOCUMENT.replace("03-12", "02-31")))

    def test_unsafe_or_unexpected_feeds_are_refused(self):
        for data in (b"<!DOCTYPE rss>" + rss(STORY), b"<html/>", b"not xml", b"\x00\xff"):
            with self.assertRaises(ValueError):
                discover(TODAY, data)
        for data in (b"{}", b"[]", b'{"results":"invalid"}', b"null", b"\xff"):
            with self.assertRaises(ValueError):
                discover(POLICY, data)

    def test_feed_rights_must_not_disappear_when_reduced_to_links(self):
        for notice in (
            b"<copyright>Example Publisher</copyright>",
            b'<dc:rights xmlns:dc="urn:dc">Restricted</dc:rights>',
            b"<description>&amp;copy; Example Publisher</description>",
        ):
            with self.assertRaises(ValueError):
                discover(TODAY, rss(STORY).replace(b"</item>", notice + b"</item>"))

    def test_policy_discovery_binds_govinfo_rendition_and_ignores_abstract(self):
        self.assertEqual(SOURCES[POLICY].lane, "policy")
        item = {
            "document_number": "2026-12345",
            "publication_date": "2026-03-12",
            "abstract": "Not full text",
            "html_url": "https://invalid.example/ignore-me",
        }
        rows = discover(
            POLICY,
            policy_feed(
                item,
                {**item, "raw_text_url": DOCUMENT},
                {**item, "document_number": "../untrusted"},
                {**item, "publication_date": "2026-13-99"},
                None,
            ),
        )
        self.assertEqual(rows, [{"entry_id": "federal-register:2026-12345", "url": DOCUMENT}])
        with self.assertRaises(ValueError):
            discover(POLICY, policy_feed(item, {**item, "publication_date": "2026-03-13"}))


class Extraction(unittest.TestCase):
    def test_eia_uses_existing_text_reader_and_credits(self):
        row = extract(TODAY, today("<script>noise</script>"), url=STORY)
        self.assertTrue(row["full_text"])
        self.assertTrue(row["permitted"])
        self.assertEqual(row["title"], "Synthetic story")
        self.assertEqual(row["date_printed"], "March 12, 2026")
        self.assertEqual(row["text"], TEXT.strip())
        self.assertIn("U.S. Energy Information Administration", row["basis"])
        self.assertIn("https://www.eia.gov/about/copyrights_reuse.php", row["basis"])

    def test_no_excerpt_or_lost_table_passes_for_full_text(self):
        self.assertFalse(extract(TODAY, today("<table><tr><td>3</td></tr></table>"))["full_text"])
        for data in (
            rss(STORY),
            b"<html>Summary</html>",
            today().split(b"</p>")[0] + b"</p>",
            today().replace(b"March 12, 2026", b""),
            today().replace(b"Synthetic story", b""),
        ):
            with self.assertRaises(ValueError):
                extract(TODAY, data)
        with self.assertRaises(ValueError):
            extract(TODAY, today(), url=RELEASE)

    def test_rights_notices_block_text_including_skipped_credits(self):
        for notice in (
            "&copy; Example",
            "All rights reserved",
            "Reprinted with permission",
            "Courtesy of Another Publisher",
            "Licensed from a third party",
            "Guest author",
            "All <b>rights</b> reserved",
            "Some rights reserved",
            "Syndicated by Example",
        ):
            row = extract(TODAY, today(f'<div class="source">{notice}</div>'))
            self.assertFalse(row["permitted"], notice)
            self.assertEqual(row["text"], "")

    def test_only_press_feed_can_use_a_canonical_root_relative_release(self):
        relative = RELEASE.removeprefix("https://www.eia.gov")
        self.assertEqual(discover(PRESS, rss(relative)), discover(PRESS, rss(RELEASE)))
        for wrong in (
            "//outside.example" + relative,
            "/.." + relative,
            relative + "?x",
            "/pressroom/elsewhere/press999.php",
        ):
            self.assertFalse(discover(PRESS, rss(wrong)))
        self.assertFalse(discover(TODAY, rss(relative)))

    def test_link_to_general_policy_is_never_a_waiver(self):
        link = b'<a href="/about/copyrights_reuse.php">Copyright &amp; Reuse</a>'
        raw = today().replace(b"</body>", b"<footer>" + link + b"</footer></body>")
        self.assertTrue(extract(TODAY, raw)["permitted"])
        for bad in (
            raw.replace(b"</footer>", b"Copyright Example</footer>"),
            raw.replace(b"</h1>", b"</h1>All rights reserved"),
            raw.replace(b"/about/", b"/other/"),
            raw.replace(b"<footer>", b"<div>"),
            today(link.decode()),
        ):
            self.assertFalse(extract(TODAY, bad)["permitted"])

    def test_main_column_date_is_before_the_release_title_only(self):
        raw = (
            f'<html><body><h1>Site heading</h1><div class="main_col">'
            f"<p>U.S. Energy Information Administration</p><p>For Immediate Release<br>March 12, 2026</p>"
            f"<h1>Release title</h1><p>{TEXT}</p><p>April 2, 2026</p></div></body></html>"
        ).encode()
        row = extract(PRESS, raw, url=RELEASE)
        self.assertTrue(
            extract(
                PRESS,
                raw.replace(b"U.S. Energy Information Administration", b"U.S. ENERGY INFORMATION ADMINISTRATION"),
            )["permitted"]
        )
        self.assertTrue(row["permitted"] and row["full_text"])
        self.assertEqual((row["date_printed"], row["title"]), ("March 12, 2026", "Release title"))
        for replacement in (b"", b"March 12, 2026<br>March 13, 2026"):
            with self.assertRaises(ValueError):
                extract(PRESS, raw.replace(b"March 12, 2026", replacement))
        self.assertFalse(
            extract(PRESS, raw.replace(b"</h1><p>", b"</h1><table><tr><td>0</td></tr></table><p>"))["full_text"]
        )
        self.assertFalse(
            extract(PRESS, raw.replace(b"U.S. Energy Information Administration", b"Unknown"))["permitted"]
        )

    def test_press_release_has_named_container_and_dated_publisher(self):
        raw = (
            f'<html><body><article class="press-release"><h1>Synthetic release</h1>'
            f'<time datetime="2026-03-12"></time><p>U.S. Energy Information Administration</p>'
            f"<p>{TEXT}</p></article></body></html>"
        ).encode()
        row = extract(PRESS, raw, url=RELEASE)
        self.assertTrue(row["full_text"])
        self.assertEqual(row["title"], "Synthetic release")
        self.assertEqual(row["date_printed"], "2026-03-12")
        self.assertEqual(row["permitted"], SOURCES[PRESS].enabled)
        for bad in (
            raw.replace(b"U.S. Energy Information Administration", b"Unknown contributor"),
            raw.replace(b"</article>", b"<p>Copyright 2026 Example</p></article>"),
        ):
            self.assertFalse(extract(PRESS, bad)["permitted"])

    def test_doe_preview_withholds_unreviewed_body(self):
        raw = (
            f'<html><body><h1>Synthetic announcement</h1><time datetime="2026-03-12"></time>'
            f'<div class="field--name-body"><p>{TEXT}</p></div></body></html>'
        ).encode()
        row = extract(DOE, raw, url=ANNOUNCEMENT)
        self.assertTrue(row["full_text"])
        self.assertEqual(row["title"], "Synthetic announcement")
        self.assertFalse(row["permitted"])
        self.assertEqual(row["text"], "")

    def test_policy_preview_checks_document_identity_and_end_marker(self):
        raw = policy_body()
        row = extract(POLICY, raw, url=DOCUMENT)
        self.assertEqual(row["date_printed"], "2026-03-12")
        self.assertEqual(row["title"], "Synthetic policy")
        self.assertTrue(row["full_text"])
        self.assertFalse(row["permitted"])
        self.assertEqual(row["text"], "")
        for bad in (
            policy_body("2026-12346"),
            raw.replace(b"March 12", b"March 13"),
            raw.replace(b"FR Doc. 2026-12345 Filed", b"FR Doc. 2026-12346 Filed"),
            raw.split(b"[FR Doc. ")[0] + b"</pre></body></html>",
        ):
            with self.assertRaises(ValueError):
                extract(POLICY, bad, url=DOCUMENT)
