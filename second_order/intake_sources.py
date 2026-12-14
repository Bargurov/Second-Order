"""Offline discovery and extraction for the isolated fuels intake.

EIA explicitly offers both subscriptions at https://www.eia.gov/tools/rssfeeds/.
Its robots.txt disallows crawlers on /rss. These fixed subscriptions are for an
operator's explicit RSS reader action only. No crawling, recursive links or
scheduled polling here. Each feed is discovery metadata only.

DOE and Federal Register are synthetic preview adapters. Neither can authorize
retention. FederalRegister.gov search results identify one GovInfo rendition
per document, never an additional story or an authenticated legal edition.
"""

from dataclasses import dataclass, replace
from datetime import date, datetime
from hashlib import sha256
from html import unescape
from html.parser import HTMLParser
import json
import re

from . import event_inbox, page_text


@dataclass(frozen=True)
class Source:
    label: str
    feed_url: str
    publication: re.Pattern
    lane: str
    enabled: bool
    basis: str
    pause_seconds: float = 2.0


_TODAY = event_inbox.SOURCES["eia-todayinenergy"]
_EIA_BASIS = (
    f"{_TODAY.attribution}. Credit the publication date and original page. "
    f"EIA text only, excluding third-party material and images. {_TODAY.terms_url}"
)
_GOVINFO = "https://www.govinfo.gov/content/pkg/FR-"
_DATE = r"20[0-9]{2}-[0-9]{2}-[0-9]{2}"
_NUMBER = r"20[0-9]{2}-[0-9]{5}"
SOURCES = {
    "eia-todayinenergy": Source(
        _TODAY.label,
        _TODAY.feed_url,
        re.compile(r"https://www\.eia\.gov/todayinenergy/detail\.php\?id=[1-9][0-9]{0,6}"),
        "story",
        True,
        _EIA_BASIS,
    ),
    "eia-press": Source(
        "EIA Press Releases",
        "https://www.eia.gov/rss/press_rss.xml",
        re.compile(r"https://www\.eia\.gov/pressroom/releases/press[1-9][0-9]{0,5}\.php"),
        "story",
        True,
        _EIA_BASIS + " Only explicitly identified EIA releases in the supported layout.",
    ),
    "doe-announcements": Source(
        "DOE Energy Announcements",
        "https://www.energy.gov/rss/energygov/2193718",
        re.compile(r"https://www\.energy\.gov/articles/[a-z0-9][a-z0-9-]{0,240}"),
        "story",
        False,
        "Offline preview only. Feed, layout and item rights need review. https://www.energy.gov/web-policies",
    ),
    "federal-register": Source(
        "Federal Register fuel policy via GovInfo",
        "https://www.federalregister.gov/api/v1/documents.json?conditions%5Bterm%5D=fuel&order=newest&per_page=20",
        re.compile(re.escape(_GOVINFO) + rf"({_DATE})/html/({_NUMBER})\.htm"),
        "policy",
        False,
        "Offline preview only. GovInfo text identity checks do not authenticate the official PDF "
        "or clear third-party rights. https://www.govinfo.gov/help/fr "
        "https://www.govinfo.gov/about/policies",
    ),
}


def allowed(key: str, url: str) -> bool:
    """Check the exact publication address, never a feed or redirect. Check enabled separately."""
    spec = SOURCES.get(key)
    if not spec or not isinstance(url, str):
        return False
    match = spec.publication.fullmatch(url)
    if not match:
        return False
    if spec.lane == "policy":
        try:
            date.fromisoformat(match[1])
        except ValueError:
            return False
    return True


def _documents(feed: bytes) -> list[dict]:
    # https://www.federalregister.gov/developers/documentation/api/v1
    # Form the granule URL per https://www.govinfo.gov/help/fr. Ignore every
    # supplied link, abstract and pagination cursor.
    data = json.loads(feed.decode("utf-8"))
    rows = data.get("results") if isinstance(data, dict) else None
    if not isinstance(rows, list) or len(rows) > 20:
        raise ValueError("Expected at most 20 Federal Register search results")
    documents = {}
    for row in rows:
        if not isinstance(row, dict):
            continue
        number, day = row.get("document_number"), row.get("publication_date")
        if not isinstance(number, str) or not isinstance(day, str):
            continue
        url = f"{_GOVINFO}{day}/html/{number}.htm"
        if not allowed("federal-register", url):
            continue
        if documents.setdefault(number, url) != url:
            raise ValueError("Conflicting publication dates for one Federal Register document")
    return [{"entry_id": f"federal-register:{number}", "url": url} for number, url in documents.items()]


def discover(key: str, feed: bytes, *, with_aliases: bool = False) -> list[dict]:
    spec = SOURCES[key]
    if len(feed) > event_inbox.MAX_BYTES:
        raise ValueError("Oversize discovery response")
    if spec.lane == "policy":
        return _documents(feed)
    # Reuse the feed decoder, DTD refusal, entry limits and host validation.
    rss = replace(
        _TODAY,
        key=key,
        feed_url=spec.feed_url,
        excerpts=False,
        link_host="www.energy.gov" if key == "doe-announcements" else "www.eia.gov",
        encodings=("utf-8",) if key == "doe-announcements" else _TODAY.encodings,
    )
    try:
        # Only this exact EIA link shape can be relative. Preserve the GUID.
        normalized = feed
        if key == "eia-press":
            normalized = re.sub(
                rb"<link>\s*(/pressroom/releases/press[1-9][0-9]{0,5}\.php)\s*</link>",
                rb"<link>https://www.eia.gov\1</link>",
                feed,
            )
        items = event_inbox.parse_feed(normalized, rss)["items"]
        metadata, _ = event_inbox.decoded(feed, rss)
    except event_inbox.FeedRejected as exc:
        raise ValueError(str(exc)) from None
    # The output deliberately cannot carry a license from feed to article.
    # Refuse a feed with a rights notice rather than silently dropping it.
    if _NOTICE.search(unescape(unescape(metadata))) or re.search(
        r"<(?:[\w.-]+:)?(?:rights|license)\b", metadata, re.I
    ):
        raise ValueError("Feed rights require review")
    # One acquisition per stable URL. Also scan every native Desk ID, even when an RSS guid differs.
    links = {}
    for item in items:
        if allowed(key, item["link"]):
            links.setdefault(item["link"], []).append(item["id"])
    return [
        dict(
            entry_id=f"{key}:{sha256(url.encode()).hexdigest()}",
            url=url,
            **({"aliases": ids} if with_aliases else {}),
        )
        for url, ids in links.items()
    ]


_PRESS = page_text.Layout(
    "intake-eia-press-1",
    page_text.Match("article", "press-release"),
    page_text.Match("h1"),
    date=page_text.Match("time"),
    date_attribute="datetime",
    title_inside=True,
    skip=(page_text.Match("time"), page_text.Match("figure")),
)
_PRESS_COLUMN = replace(
    _PRESS,
    key="intake-eia-press-column-1",
    container=page_text.Match("div", "main_col"),
    date=None,
    date_attribute=None,
    encodings=_TODAY.encodings,
)
_EIA_POLICY_LINK = '<a href="/about/copyrights_reuse.php">Copyright &amp; Reuse</a>'
_DOE = page_text.Layout(
    "intake-doe-1",
    page_text.Match("div", "field--name-body"),
    page_text.Match("h1"),
    date=page_text.Match("time"),
    date_attribute="datetime",
)
_POLICY = page_text.Layout("intake-govinfo-1", page_text.Match("pre"), page_text.Match("title"))
_LAYOUTS = {
    "eia-todayinenergy": page_text.EIA,
    "eia-press": _PRESS,
    "doe-announcements": _DOE,
    "federal-register": _POLICY,
}
_NOTICE = re.compile(
    r"©|\bcopyright(?:ed)?\b|rights reserved|with permission|syndicated by|"
    r"courtesy of|licensed (?:from|by|to)|third[- ]party|guest (?:author|post|contributor)|"
    r"provided by|contributed by|redistribution prohibited|do not reproduce|"
    r"reprinted from|republished from|creative commons",
    re.I,
)


class _Container(HTMLParser):
    """Check one complete body independently of the block reader, which tolerates truncated HTML."""

    def __init__(self, match: page_text.Match):
        super().__init__()
        self.match = match
        self.depth = self.count = 0
        self.parts = []
        self.headings = 0
        self.header = []

    def handle_starttag(self, tag, attrs):
        if self.depth and tag == "h1":
            self.headings += 1
        if self.match.fits(tag, dict(attrs)):
            self.count += 1
        if tag == self.match.tag and (self.depth or self.match.fits(tag, dict(attrs))):
            self.depth += 1
        if self.depth > 128:
            raise ValueError("Excessive publication nesting")

    def handle_endtag(self, tag):
        if self.depth and tag == self.match.tag:
            self.depth -= 1

    def handle_data(self, data):
        if self.depth:
            self.parts.append(data)
            if not self.headings and data.strip():
                self.header.append(data.strip())


def _policy_date(text: str, url: str | None) -> str:
    printed = re.search(
        r"\[Federal Register Volume [0-9]+, Number [0-9]+ \(([A-Za-z]+, [A-Za-z]+ "
        r"[0-9]{1,2}, [0-9]{4})\)\]",
        text,
    )
    number = re.findall(rf"\[FR Doc No: ({_NUMBER})\]", text)
    filed = re.findall(rf"\[FR Doc\. ({_NUMBER}) Filed [^]]+\]", text)
    if not printed or len(number) != 1 or filed != number:
        raise ValueError("Missing or inconsistent GovInfo publication markers")
    day = datetime.strptime(printed[1], "%A, %B %d, %Y").date().isoformat()
    if url is None or url != f"{_GOVINFO}{day}/html/{number[0]}.htm":
        raise ValueError("GovInfo publication does not match the requested document")
    return day


def extract(key: str, raw: bytes, *, url: str | None = None) -> dict:
    """Return publication prose only when permitted. The caller must also require full_text."""
    spec, layout = SOURCES[key], _LAYOUTS[key]
    if url is not None and not allowed(key, url):
        raise ValueError("Unexpected publication URL")
    if len(raw) > 2_000_000:
        raise ValueError("Oversize publication")
    if key == "eia-press" and not re.search(rb"<article\b", raw, re.I):
        layout = _PRESS_COLUMN
    page = page_text.decoded(raw, "text/html", layout.encodings)
    check = _Container(layout.container)
    try:
        check.feed(page)
        check.close()
    except (AssertionError, ValueError):
        raise ValueError("Unreadable publication markup") from None
    if check.count != 1 or check.depth:
        raise ValueError("Expected one complete publication container")
    read = page_text.read_page(raw, "text/html", layout)
    day = _policy_date(read["text"], url) if spec.lane == "policy" else read["date"]
    if layout is _PRESS_COLUMN:
        dates = [v for v in check.header if re.fullmatch(r"[A-Za-z]+ \d{1,2}, 20\d\d", v)]
        if (
            check.headings != 1
            or len(dates) != 1
            or len(check.header) < 2
            or check.header[-2].casefold() != "for immediate release"
            or check.header[-1] != dates[0]
        ):
            raise ValueError("Ambiguous press release header")
        day = dates[0]
    if not read["title"] or not day:
        raise ValueError("Missing title or publication date")
    # Inspect even the figure credits, metadata and material excluded by the layout.
    inspected = page
    if key.startswith("eia-"):
        # Ignore only the site's exact navigation link inside the footer.
        # Scan the original container separately, even for malformed nesting.
        inspected = re.sub(
            r"<footer\b[^>]*>.*?</footer>", lambda m: m[0].replace(_EIA_POLICY_LINK, ""), page, flags=re.S | re.I
        )
    notice = _NOTICE.search(unescape(inspected)) or _NOTICE.search(" ".join("".join(check.parts).split()))
    unidentified = key == "eia-press" and _TODAY.publisher not in read["text"]
    if layout is _PRESS_COLUMN:
        unidentified = not check.header or check.header[0].casefold() != _TODAY.publisher.casefold()
    permitted = spec.enabled and not notice and not unidentified
    basis = spec.basis
    if spec.enabled and not permitted:
        basis = "Withheld for review. Possible third-party material or unclear attribution. " + basis
    return {
        "title": read["title"],
        "date_printed": day,
        "text": read["text"] if permitted else "",
        "full_text": not read["partial"],
        "permitted": permitted,
        "basis": basis,
    }
