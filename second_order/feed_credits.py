"""Credits in a publisher feed (event-inbox-parser-0.2): the entries a feed carries for other publishers, and the
creator a licence asks to be credited.

A newsroom's feed may list work that is not its own: a wire agency's copy (Voice of America's AP, Reuters and AFP
stories, whose terms forbid storing them) or a partner's article republished under a content-sharing agreement (Global
Voices). A source names such creators (``Source.excluded_credits``, compared without case) or the marks such articles
carry in their text (``Source.excluded_markers``, regular expressions); event_inbox.parse_feed skips the entry before
anything of it is kept and records why. To find a mark, the entry's description and full-article element are read here
and never kept. A source whose licence asks for the author to be credited (``Source.credit_creator``, Global Voices'
CC BY) keeps each entry's creator. Every other source is parsed exactly as by event-inbox-parser-0.1.

Item rights (event-inbox-parser-0.3, owner 2026-12-07): a public-domain publisher's feed can still list work whose
rights are someone else's (the USGS: "non-USGS" material needs its holder's permission). A source that names the
credits its own work carries (``Source.own_credits``) has each entry's rights read here (``rights``): "own" when every
creator it credits names the publisher and nothing else and it carries no rights notice; "external" when it credits
only others, or carries a notice and credits no one; "shared" when it credits the publisher with another creator, an
office or partner that cannot be told apart, or a notice; "unclear" when it credits no one. Only an "own" entry keeps
its excerpt: for any other the excerpt is read here only to look for a rights mark, and never kept, shown or used; its
headline and link are kept and it is never material for a model. A feed that states no creators at all therefore keeps
no excerpts: that is the conservative default when the metadata cannot tell the kinds apart.
"""
import html
import re
import xml.etree.ElementTree as ET

VERSION = "event-inbox-parser-0.2"
RIGHTS_VERSION = "event-inbox-parser-0.3"  # 0.2 with item rights, for a source with own_credits.
ATOM = "{http://www.w3.org/2005/Atom}"
RSS1 = "{http://purl.org/rss/1.0/}"
DC = "{http://purl.org/dc/elements/1.1/}"
MRSS = "{http://search.yahoo.com/mrss/}"  # Media RSS: media:credit and media:copyright, at any depth of an entry.
CONTENT_ENCODED = "{http://purl.org/rss/1.0/modules/content/}encoded"
MAX_CREATOR = 120
MAX_NOTICE = 200
RSS_AUTHOR = re.compile(r"\S+@\S+\s*\((.+)\)")  # RSS 2.0's author element: "address (Name)".
RIGHTS_BASES = ("own", "external", "shared", "unclear")
RIGHTS_FIELDS = {"basis", "credited", "notice"}
# A mark of someone's rights in an entry's title or excerpt. Only the mark itself is noted, never the words around it.
RIGHTS_MARK = re.compile(r"©|\(c\)\s*\d{4}|\bcopyright(?:ed)?\b|\ball rights reserved\b|\bused (?:with|by) permission\b|"
                         r"\bcourtesy of\b", re.IGNORECASE)
# A rights element counts as no notice only when its whole wording is one of these, word for word (ignoring case),
# written in letters, spaces and full stops alone, with no address beside it. A negation ("not in the public domain"),
# an exception ("except third-party material"), any other word, a sign such as "©" or "(c)", an address (media:copyright
# url) or no wording at all make it a notice (2026-12-07).
PUBLIC_DOMAIN = frozenset({"public domain", "in the public domain", "this work is in the public domain",
                           "u s public domain", "us public domain", "in the u s public domain", "in the us public domain"})
PLAIN_WORDING = re.compile(r"[A-Za-z. ]+")
ADDRESS_ATTRIBUTES = ("url", "href")  # media:copyright url; an href on any rights element.
NOT_OWN = {"external": "it credits another creator, or carries a rights notice",
           "shared": "it credits the publisher together with another creator, an office or a rights notice",
           "unclear": "it states no creator"}


def uses_credits(source) -> bool:
    return bool(source.excluded_credits or source.excluded_markers or source.credit_creator)


def _text(element: ET.Element | None, tag: str) -> str | None:
    child = None if element is None else element.find(tag)
    return None if child is None else "".join(child.itertext())


def _plain(raw: str | None) -> str:
    return " ".join("".join(char if char.isprintable() else " " for char in raw or "").split())


def _name(raw: str | None) -> str | None:
    raw = _plain(raw)
    named = RSS_AUTHOR.fullmatch(raw)
    name = (named.group(1).strip() if named else raw)[:MAX_CREATOR]
    return name or None


def creator(entry: ET.Element, kind: str) -> str | None:
    """The entry's credited creator as plain text (RSS dc:creator or author, RSS 1.0 dc:creator, Atom author name),
    or None."""
    if kind == "atom":
        raw = _text(entry.find(f"{ATOM}author"), f"{ATOM}name")
    elif kind == "rss1":
        raw = _text(entry, f"{DC}creator")
    else:
        raw = _text(entry, f"{DC}creator") or _text(entry, "author")
    return _name(raw)


def credited(entry: ET.Element, kind: str) -> list[str]:
    """Every creator the entry credits, once each, in order: RSS dc:creator, author and media:credit; RSS 1.0
    dc:creator; Atom author names."""
    if kind == "atom":
        raws = ["".join(name.itertext()) for author in entry.findall(f"{ATOM}author")
                for name in author.findall(f"{ATOM}name")]
    elif kind == "rss1":
        raws = ["".join(element.itertext()) for element in entry.findall(f"{DC}creator")]
    else:
        raws = ["".join(element.itertext()) for tag in (f"{DC}creator", "author") for element in entry.findall(tag)]
    raws += ["".join(element.itertext()) for element in entry.iter(f"{MRSS}credit")]
    names = []
    for name in map(_name, raws):
        if name and name not in names:
            names.append(name)
    return names


def public_domain(text: str) -> bool:
    """Whether a rights element's wording is, as a whole, a plain statement of public domain (PUBLIC_DOMAIN)."""
    return PLAIN_WORDING.fullmatch(text) is not None and _words(text) in PUBLIC_DOMAIN


def _statement(element: ET.Element) -> str | None:
    """A rights element as a notice, or None when it is a plain statement of public domain and nothing more."""
    text = _plain("".join(element.itertext()))
    address = next((_plain(element.get(name)) for name in ADDRESS_ATTRIBUTES if _plain(element.get(name))), None)
    if address is None and public_domain(text):
        return None
    if address is None:
        return text or "a rights element with no wording"
    return f"{text} (rights stated at {address})" if text else f"rights stated at {address}"


def notice(entry: ET.Element, kind: str, title_raw: str | None, excerpt_raw: str | None) -> str | None:
    """The entry's rights notice: a rights element (dc:rights, Atom rights, media:copyright) that is not a plain
    statement of public domain and nothing more (``public_domain``, no address), as it reads; else a rights mark in its
    title or excerpt, named by the mark alone; else None."""
    for tag in (f"{ATOM}rights" if kind == "atom" else f"{DC}rights", f"{MRSS}copyright"):
        for element in entry.iter(tag):
            found = _statement(element)
            if found is not None:
                return found[:MAX_NOTICE]
    words = " ".join(_plain(html.unescape(re.sub(r"<[^>]+>", " ", part or ""))) for part in (title_raw, excerpt_raw))
    found = RIGHTS_MARK.search(words)
    return f"a rights mark in the feed's text (\"{found.group(0)}\")" if found else None


def _words(text: str) -> str:
    return " ".join(re.findall(r"[^\W_]+", text.casefold()))


def _names_publisher(name: str, own: tuple[str, ...]) -> bool | None:
    """True when the credit names the publisher and nothing else; False when it names the publisher with more (a
    partner, an office); None when it does not name the publisher. Words only: "U.S." and "US" both count."""
    rest, named = f" {_words(name)} ", False
    for phrase in sorted({_words(item) for item in own}, key=len, reverse=True):
        while f" {phrase} " in rest:
            rest, named = rest.replace(f" {phrase} ", " ", 1), True
    return (rest.strip() == "") if named else None


def basis(names: list[str], found: str | None, own: tuple[str, ...]) -> str:
    """The kind of work an entry is, from the creators it credits, its notice and the publisher's own credits."""
    publisher = [_names_publisher(name, own) for name in names]
    if not names:
        return "external" if found else "unclear"
    if found is None and all(mark is True for mark in publisher):
        return "own"
    return "shared" if any(mark is not None for mark in publisher) else "external"


def rights(entry: ET.Element, kind: str, source, title_raw: str | None, excerpt_raw: str | None) -> dict:
    """{basis, credited, notice}: whose work the entry says it is (the module's item rights)."""
    names, found = credited(entry, kind), notice(entry, kind, title_raw, excerpt_raw)
    return {"basis": basis(names, found, source.own_credits), "credited": names, "notice": found}


def rights_valid(value: object, excerpt: object, own: tuple[str, ...]) -> bool:
    """Whether a kept entry's rights are well formed and agree with themselves: the basis is the one its credits and
    notice give (so "own" needs every credit to name the publisher alone and no notice), and an excerpt is held only
    beside "own"."""
    return isinstance(value, dict) and set(value) == RIGHTS_FIELDS and value["basis"] in RIGHTS_BASES and \
        isinstance(value["credited"], list) and all(isinstance(name, str) for name in value["credited"]) and \
        (value["notice"] is None or isinstance(value["notice"], str)) and \
        value["basis"] == basis(value["credited"], value["notice"], own) and (value["basis"] == "own" or excerpt is None)


def excluded(entry: ET.Element, kind: str, credited: str | None, source) -> str | None:
    """Why the entry is another publisher's work that this source's terms exclude, or None."""
    if credited is not None and credited.casefold() in {name.casefold() for name in source.excluded_credits}:
        return f"credited to {credited}, whose material this publisher's terms exclude"
    if not source.excluded_markers:
        return None
    parts = ([entry.find(f"{ATOM}summary"), entry.find(f"{ATOM}content")] if kind == "atom" else
             [entry.find(f"{RSS1}description" if kind == "rss1" else "description"), entry.find(CONTENT_ENCODED)])
    text = " ".join(" ".join(re.sub(r"<[^>]+>", " ", "".join(part.itertext())).split())
                    for part in parts if part is not None)
    for marker in source.excluded_markers:
        found = re.search(marker, text, re.IGNORECASE)
        if found:
            return f"marked as another publisher's work (\"{found.group(0)[:80]}\")"
    return None
