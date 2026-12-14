"""Strict loaders for the committed metals-history records (sources, pilot checklist, MIS inventory, table layouts).

Standard library only, and no network library: reads never fetch. A record is UTF-8 with LF and one trailing newline.
load_strict refuses a byte order mark, any CR byte, a missing or doubled trailing newline, a duplicate key and
NaN/Infinity. The check_* functions take the loaded object, refuse every unknown or missing key, and return it
unchanged. Every refusal is a ContentRefused whose message starts with the path inside the record ("$.items[2].n") and
then the rule. canonical_sha256 hashes the canonical JSON, so a CRLF checkout still matches a committed hash.
"""
import hashlib
import json
import math
import re
from pathlib import Path

SOURCES_VERSION = "metals-history-sources-0.1"
CHECKLIST_VERSION = "metals-history-checklist-0.1"
INVENTORY_VERSION = "metals-history-inventory-0.1"
LAYOUT_VERSION = "metals-history-layout-0.1"

HOSTS = ("usgs-s3", "usgs-apps-archive", "web-archive", "sciencebase", "usgs-page")
USGS_HOSTS = ("usgs-s3", "usgs-apps-archive", "usgs-page", "sciencebase")
FORMATS = ("pdf", "xls", "xlsx", "html")
EVIDENCE = ("V", "V-head", "V-cap", "L", "S", "U")
FILE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,118}\.(pdf|xls|xlsx|html)$")
SERIES_ID = re.compile(r"^[a-z0-9-]+:[a-z]{1,3}:[a-z]{2}:[a-z]+(-[a-z]+)*:[a-z0-9]+(-[a-z0-9]+)*$")
MONTH = re.compile(r"^[0-9]{4}-(0[1-9]|1[0-2])$")
DATE = re.compile(r"^[0-9]{4}-(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01])$")
CAPTURE = re.compile(r"^[0-9]{14}$")
MD5 = re.compile(r"^[0-9a-f]{32}$")
SHA1_BASE32 = re.compile(r"^[A-Z2-7]{32}$")
ITEM_NUMBER = re.compile(r"^(L|P)[1-9][0-9]*$")
S3_PREFIX = "https://d9-wret.s3.us-west-2.amazonaws.com/"
ARCHIVE_PREFIX = "https://web.archive.org/"
HOST_PREFIXES = {
    "usgs-s3": S3_PREFIX,
    "web-archive": ARCHIVE_PREFIX,
    "usgs-apps-archive": "https://apps.usgs.gov/",
    "sciencebase": "https://www.sciencebase.gov/",
    "usgs-page": "https://www.usgs.gov/",
}
APPROVAL_ID = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
CHECK_KINDS = ("md5_s3", "sha1_ia", "sha1_ia_cross", "bytes_listing")
TABLE_KEYS = ("salient", "mine_production", "refined_production", "refined_consumption", "stocks_by_holder",
              "apparent_consumption", "refined_prices", "scrap_prices", "imports", "exports", "other")


class ContentRefused(ValueError):
    """A committed record broke a rule; the message names the path inside the record and the rule."""


def _refuse(path: str, rule: str):
    raise ContentRefused(f"{path}: {rule}")


# ----- loading ---------------------------------------------------------------------------------------------------

class _Object(dict):
    """A decoded JSON object that remembers the keys it saw twice."""
    duplicates: list


def _pairs(pairs):
    out = _Object()
    out.duplicates = []
    for key, value in pairs:
        if key in out:
            out.duplicates.append(key)
        out[key] = value
    return out


def _plain(value, path: str):
    """Convert decoded objects to plain dicts, refusing the first duplicate key at its path."""
    if isinstance(value, _Object):
        if value.duplicates:
            _refuse(f"{path}.{value.duplicates[0]}", "duplicate key")
        return {k: _plain(v, f"{path}.{k}") for k, v in value.items()}
    if isinstance(value, list):
        return [_plain(v, f"{path}[{i}]") for i, v in enumerate(value)]
    return value


def _constant(token):
    raise ContentRefused(f"$: non-finite number {token} is refused")


def _float(text):
    number = float(text)
    if not math.isfinite(number):
        raise ContentRefused(f"$: non-finite number {text} is refused")
    return number


def load_strict(path: Path) -> object:
    data = Path(path).read_bytes()
    if data.startswith(b"\xef\xbb\xbf"):
        _refuse("$", "a byte order mark is refused")
    if b"\r" in data:
        _refuse("$", "a CR byte is refused (records use LF)")
    if not data.endswith(b"\n") or data.endswith(b"\n\n"):
        _refuse("$", "the record must end with exactly one trailing newline")
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        _refuse("$", "the record is not valid UTF-8")
    try:
        decoded = json.loads(text, object_pairs_hook=_pairs, parse_constant=_constant, parse_float=_float)
    except json.JSONDecodeError as error:
        _refuse("$", f"not valid JSON ({error.msg} at line {error.lineno})")
    return _plain(decoded, "$")


def canonical_sha256(obj: object) -> str:
    text = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# ----- field helpers -----------------------------------------------------------------------------------------------

def _object(raw, path: str, keys) -> dict:
    if not isinstance(raw, dict):
        _refuse(path, "must be an object")
    for key in raw:
        if key not in keys:
            _refuse(f"{path}.{key}", "unknown key")
    for key in keys:
        if key not in raw:
            _refuse(f"{path}.{key}", "missing key")
    return raw


def _list(raw, path: str, *, minimum: int = 0) -> list:
    if not isinstance(raw, list):
        _refuse(path, "must be a list")
    if len(raw) < minimum:
        _refuse(path, f"must hold at least {minimum} entr{'y' if minimum == 1 else 'ies'}")
    return raw


def _text(raw, path: str, *, null: bool = False):
    if raw is None and null:
        return None
    if not isinstance(raw, str) or not raw.strip():
        _refuse(path, "must be a non-empty string" + (" or null" if null else ""))
    return raw


def _int(raw, path: str, *, minimum: int = 0, null: bool = False):
    if raw is None and null:
        return None
    if isinstance(raw, bool) or not isinstance(raw, int) or raw < minimum:
        _refuse(path, f"must be an integer of at least {minimum}" + (" or null" if null else ""))
    return raw


def _bool(raw, path: str) -> bool:
    if not isinstance(raw, bool):
        _refuse(path, "must be true or false")
    return raw


def _enum(raw, path: str, allowed, *, null: bool = False):
    if raw is None and null:
        return None
    if not isinstance(raw, str) or raw not in allowed:
        _refuse(path, f"must be one of {', '.join(allowed)}" + (" or null" if null else ""))
    return raw


def _match(raw, path: str, pattern, what: str, *, null: bool = False):
    if raw is None and null:
        return None
    if not isinstance(raw, str) or not pattern.fullmatch(raw):
        _refuse(path, f"must be {what}" + (" or null" if null else ""))
    return raw


def _version(raw: dict, expected: str):
    if raw["version"] != expected:
        _refuse("$.version", f"must be {expected}")


def _url(raw, path: str, host: str = None):
    _text(raw, path)
    if not raw.startswith(("https://", "http://")) or any(c.isspace() for c in raw):
        _refuse(path, "must be an http(s) address without spaces")
    if host in HOST_PREFIXES and not raw.startswith(HOST_PREFIXES[host]):
        _refuse(path, f"an address on the {host} host must be https and begin {HOST_PREFIXES[host]}")
    return raw


def _file_name(raw, path: str, seen: set):
    _match(raw, path, FILE_NAME, "a plain file name (letters, digits, . _ -, ending .pdf .xls .xlsx or .html)")
    if raw in seen:
        _refuse(path, f"duplicate file name {raw}")
    seen.add(raw)
    return raw


def _months(raw, path: str) -> list:
    """A strictly ascending list of YYYY-MM months (sorted, none repeated)."""
    _list(raw, path)
    previous = None
    for index, month in enumerate(raw):
        _match(month, f"{path}[{index}]", MONTH, "a month YYYY-MM")
        if previous is not None and month <= previous:
            _refuse(f"{path}[{index}]", f"months must be sorted and not repeated ({month} after {previous})")
        previous = month
    return raw


def _issue_id(raw, path: str):
    ok = isinstance(raw, str) and (MONTH.fullmatch(raw) or (len(raw) == 15 and raw[7] == "/" and MONTH.fullmatch(raw[:7])
                                                        and MONTH.fullmatch(raw[8:]) and raw[:7] < raw[8:]))
    if not ok:
        _refuse(path, "must be YYYY-MM, or YYYY-MM/YYYY-MM (first/last month) for a combined issue")
    return raw


# ----- sources ----------------------------------------------------------------------------------------------------

def check_sources(raw) -> dict:
    _object(raw, "$", ("version", "publishers"))
    _version(raw, SOURCES_VERSION)
    ids = set()
    for p, publisher in enumerate(_list(raw["publishers"], "$.publishers", minimum=1)):
        path = f"$.publishers[{p}]"
        _object(publisher, path, ("id", "name", "terms", "credit", "excluded"))
        _text(publisher["id"], f"{path}.id")
        if publisher["id"] in ids:
            _refuse(f"{path}.id", f"duplicate publisher {publisher['id']}")
        ids.add(publisher["id"])
        _text(publisher["name"], f"{path}.name")
        _text(publisher["credit"], f"{path}.credit")
        terms = _object(publisher["terms"], f"{path}.terms", ("statement", "url", "read_on"))
        _text(terms["statement"], f"{path}.terms.statement")
        _url(terms["url"], f"{path}.terms.url")
        _match(terms["read_on"], f"{path}.terms.read_on", DATE, "a date YYYY-MM-DD")
        for e, entry in enumerate(_list(publisher["excluded"], f"{path}.excluded")):
            epath = f"{path}.excluded[{e}]"
            _object(entry, epath, ("document", "table", "rows", "columns", "owner", "source_as_printed", "why"))
            _text(entry["document"], f"{epath}.document")
            _text(entry["table"], f"{epath}.table")
            for field in ("rows", "columns"):
                if entry[field] is not None:
                    for i, label in enumerate(_list(entry[field], f"{epath}.{field}", minimum=1)):
                        _text(label, f"{epath}.{field}[{i}]")
            _enum(entry["owner"], f"{epath}.owner", ("third-party", "mixed"))
            _text(entry["source_as_printed"], f"{epath}.source_as_printed", null=True)
            _text(entry["why"], f"{epath}.why")
    return raw


# ----- checklist --------------------------------------------------------------------------------------------------

def _inbox(raw, path: str):
    _text(raw, path)
    if "\\" in raw or raw.startswith("/") or re.match(r"^[A-Za-z]:", raw) or ".." in raw.split("/"):
        _refuse(path, "must be a relative path with forward slashes, inside the repository's data folder")
    return raw


def _check(check, path: str, host: str):
    _object(check, path, ("kind", "value", "bytes", "observed"))
    kind = _enum(check["kind"], f"{path}.kind", CHECK_KINDS)
    if kind == "md5_s3" and host != "usgs-s3":
        _refuse(f"{path}.kind", "md5_s3 belongs on a usgs-s3 route")
    if kind == "sha1_ia" and host != "web-archive":
        _refuse(f"{path}.kind", "sha1_ia belongs on a route the Internet Archive serves (web-archive)")
    if kind == "sha1_ia_cross" and host not in USGS_HOSTS:
        _refuse(f"{path}.kind", "sha1_ia_cross belongs on a USGS-host route")
    if kind == "md5_s3":
        _match(check["value"], f"{path}.value", MD5, "32 lower-case hex characters (an ETag with '-' is not an MD5)")
        _int(check["bytes"], f"{path}.bytes", minimum=1)
        observed = _object(check["observed"], f"{path}.observed", ("etag", "encryption", "last_modified", "read_on"))
        etag = _text(observed["etag"], f"{path}.observed.etag", null=True)
        if etag is not None and not MD5.fullmatch(etag):
            _refuse(f"{path}.observed.etag", "must be a single-part ETag (32 hex, no '-')")
        if etag is not None and etag != check["value"]:
            _refuse(f"{path}.observed.etag", "must be null or equal to the value compared")
        _text(observed["encryption"], f"{path}.observed.encryption", null=True)
        _match(observed["last_modified"], f"{path}.observed.last_modified", DATE, "a date YYYY-MM-DD", null=True)
        _match(observed["read_on"], f"{path}.observed.read_on", DATE, "a date YYYY-MM-DD")
    elif kind in ("sha1_ia", "sha1_ia_cross"):
        _match(check["value"], f"{path}.value", SHA1_BASE32, "32 characters of A-Z and 2-7 (a base32 SHA-1)")
        _int(check["bytes"], f"{path}.bytes", null=True)
        observed = _object(check["observed"], f"{path}.observed", ("capture", "status", "mimetype", "read_on"))
        _match(observed["capture"], f"{path}.observed.capture", CAPTURE, "a 14-digit capture time", null=True)
        _int(observed["status"], f"{path}.observed.status", minimum=100, null=True)
        _text(observed["mimetype"], f"{path}.observed.mimetype", null=True)
        _match(observed["read_on"], f"{path}.observed.read_on", DATE, "a date YYYY-MM-DD")
    else:
        if check["value"] is not None:
            _refuse(f"{path}.value", "a bytes_listing check has no digest (null)")
        _int(check["bytes"], f"{path}.bytes", minimum=1)
        observed = _object(check["observed"], f"{path}.observed", ("read_on",))
        _match(observed["read_on"], f"{path}.observed.read_on", DATE, "a date YYYY-MM-DD")


def check_checklist(raw) -> dict:
    _object(raw, "$", ("version", "approval_id", "purpose", "inbox", "items"))
    _version(raw, CHECKLIST_VERSION)
    _match(raw["approval_id"], "$.approval_id", APPROVAL_ID, "a plain id such as copper-mis-pilot-01 (lower-case letters, "
           "digits and single hyphens)")
    _text(raw["purpose"], "$.purpose")
    _inbox(raw["inbox"], "$.inbox")
    numbers, names = set(), set()
    for i, item in enumerate(_list(raw["items"], "$.items", minimum=1)):
        path = f"$.items[{i}]"
        _object(item, path, ("n", "priority", "kind", "issue_id", "file_name", "format", "original_url", "routes",
                             "question"))
        _match(item["n"], f"{path}.n", ITEM_NUMBER, "an item number such as L1 or P4")
        if item["n"] in numbers:
            _refuse(f"{path}.n", f"duplicate item {item['n']}")
        numbers.add(item["n"])
        _int(item["priority"], f"{path}.priority", minimum=1)
        if item["priority"] != i + 1:
            _refuse(f"{path}.priority", f"must be the 1-based position in the checklist ({i + 1})")
        kind = _enum(item["kind"], f"{path}.kind", ("issue", "listing"))
        if kind == "issue":
            _issue_id(item["issue_id"], f"{path}.issue_id")
        elif item["issue_id"] is not None:
            _refuse(f"{path}.issue_id", "a listing has no issue (null)")
        _file_name(item["file_name"], f"{path}.file_name", names)
        _enum(item["format"], f"{path}.format", FORMATS)
        if not item["file_name"].endswith("." + item["format"]):
            _refuse(f"{path}.format", f"must match the file name's extension (.{item['format']})")
        _url(item["original_url"], f"{path}.original_url")
        routes = _list(item["routes"], f"{path}.routes", minimum=1)
        if len(routes) > 2:
            _refuse(f"{path}.routes", "at most a primary and a fallback route")
        for r, route in enumerate(routes):
            rpath = f"{path}.routes[{r}]"
            _object(route, rpath, ("route", "url", "host", "check"))
            _enum(route["route"], f"{rpath}.route", ("primary", "fallback"))
            if route["route"] != ("primary", "fallback")[r]:
                _refuse(f"{rpath}.route", "routes run primary first, then fallback")
            host = _enum(route["host"], f"{rpath}.host", HOSTS)
            _url(route["url"], f"{rpath}.url", host)
            if route["check"] is not None:
                _check(route["check"], f"{rpath}.check", host)
        _text(item["question"], f"{path}.question")
    return raw


# ----- inventory --------------------------------------------------------------------------------------------------

def _window(raw, path: str):
    if raw is None:
        return None
    _object(raw, path, ("from", "to"))
    _match(raw["from"], f"{path}.from", MONTH, "a month YYYY-MM")
    _match(raw["to"], f"{path}.to", MONTH, "a month YYYY-MM")
    if raw["from"] > raw["to"]:
        _refuse(path, f"window runs backwards (from {raw['from']} is after to {raw['to']})")
    return raw


def check_inventory(raw) -> dict:
    _object(raw, "$", ("version", "series", "read_on", "not_established", "not_posted", "issues"))
    _version(raw, INVENTORY_VERSION)
    _match(raw["series"], "$.series", re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$"), "a series family id such as usgs-mis-cu")
    _match(raw["read_on"], "$.read_on", DATE, "a date YYYY-MM-DD")
    _months(raw["not_established"], "$.not_established")
    _months(raw["not_posted"], "$.not_posted")
    names, ids, last_month = set(), set(), None
    for i, issue in enumerate(_list(raw["issues"], "$.issues", minimum=1)):
        path = f"$.issues[{i}]"
        _object(issue, path, ("issue_id", "months", "files", "printed", "windows_read", "combined_prints"))
        _months(issue["months"], f"{path}.months")
        if not issue["months"]:
            _refuse(f"{path}.months", "an issue prints at least one month")
        _issue_id(issue["issue_id"], f"{path}.issue_id")
        first, last = issue["months"][0], issue["months"][-1]
        expected = first if first == last else f"{first}/{last}"
        if issue["issue_id"] != expected:
            _refuse(f"{path}.issue_id", f"must be {expected} for these months")
        if issue["issue_id"] in ids:
            _refuse(f"{path}.issue_id", f"duplicate issue {issue['issue_id']}")
        ids.add(issue["issue_id"])
        if last_month is not None and first <= last_month:
            _refuse(f"{path}.months", f"issues must follow each other in order ({first} is not after {last_month})")
        last_month = last
        for f, file in enumerate(_list(issue["files"], f"{path}.files", minimum=1)):
            fpath = f"{path}.files[{f}]"
            _object(file, fpath, ("file_name", "format", "original_url", "hosts"))
            _file_name(file["file_name"], f"{fpath}.file_name", names)
            _enum(file["format"], f"{fpath}.format", FORMATS)
            if not file["file_name"].endswith("." + file["format"]):
                _refuse(f"{fpath}.format", f"must match the file name's extension (.{file['format']})")
            _url(file["original_url"], f"{fpath}.original_url")
            seen_hosts = set()
            for h, entry in enumerate(_list(file["hosts"], f"{fpath}.hosts", minimum=1)):
                hpath = f"{fpath}.hosts[{h}]"
                _object(entry, hpath, ("host", "evidence", "capture"))
                host = _enum(entry["host"], f"{hpath}.host", HOSTS)
                if host in seen_hosts:
                    _refuse(f"{hpath}.host", f"duplicate host {host} for this file")
                seen_hosts.add(host)
                if host == "usgs-s3" and not file["original_url"].startswith(S3_PREFIX):
                    _refuse(f"{fpath}.original_url", f"a file on the usgs-s3 host must be https and begin {S3_PREFIX}")
                _enum(entry["evidence"], f"{hpath}.evidence", EVIDENCE)
                _match(entry["capture"], f"{hpath}.capture", CAPTURE, "a 14-digit capture time", null=True)
        if issue["printed"] is not None:
            _refuse(f"{path}.printed", "must be null until the printed windows are recorded (Task 7)")
        windows = _object(issue["windows_read"], f"{path}.windows_read", ("stocks", "consumption"))
        _window(windows["stocks"], f"{path}.windows_read.stocks")
        _window(windows["consumption"], f"{path}.windows_read.consumption")
        prints = _enum(issue["combined_prints"], f"{path}.combined_prints", ("months", "totals"), null=True)
        if (len(issue["months"]) >= 2 and prints is None
                and (windows["stocks"] is not None or windows["consumption"] is not None)):
            _refuse(f"{path}.combined_prints", "a combined issue with a window read must say what it prints "
                                               "(months or totals)")
        if prints is not None and len(issue["months"]) < 2:
            _refuse(f"{path}.combined_prints", "only a combined issue (several months) has combined_prints")
    return raw


# ----- layout -----------------------------------------------------------------------------------------------------

def check_layout(raw) -> dict:
    _object(raw, "$", ("version", "series", "era", "issues", "format", "read_from", "read_on", "tables"))
    _version(raw, LAYOUT_VERSION)
    _match(raw["series"], "$.series", re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$"), "a series family id such as usgs-mis-cu")
    _text(raw["era"], "$.era")
    span = _object(raw["issues"], "$.issues", ("first", "last"))
    _match(span["first"], "$.issues.first", MONTH, "a month YYYY-MM")
    _match(span["last"], "$.issues.last", MONTH, "a month YYYY-MM")
    if span["first"] > span["last"]:
        _refuse("$.issues", f"the span runs backwards ({span['first']} is after {span['last']})")
    _enum(raw["format"], "$.format", FORMATS)
    for i, doc in enumerate(_list(raw["read_from"], "$.read_from", minimum=1)):
        _text(doc, f"$.read_from[{i}]")
    _match(raw["read_on"], "$.read_on", DATE, "a date YYYY-MM-DD")
    for t, table in enumerate(_list(raw["tables"], "$.tables", minimum=1)):
        path = f"$.tables[{t}]"
        _object(table, path, ("key", "number_as_printed", "title_as_printed", "locator", "unit_as_printed",
                              "period_rows", "source_as_printed", "owner", "columns"))
        _enum(table["key"], f"{path}.key", TABLE_KEYS)
        _text(table["number_as_printed"], f"{path}.number_as_printed")
        _text(table["title_as_printed"], f"{path}.title_as_printed")
        locator = table["locator"]
        if not isinstance(locator, dict) or len(locator) != 1 or not (set(locator) & {"sheet", "pages"}):
            _refuse(f"{path}.locator", 'must be {"sheet": name} or {"pages": [numbers]}')
        if "sheet" in locator:
            _text(locator["sheet"], f"{path}.locator.sheet")
        else:
            for p, page in enumerate(_list(locator["pages"], f"{path}.locator.pages", minimum=1)):
                _int(page, f"{path}.locator.pages[{p}]", minimum=1)
        _text(table["unit_as_printed"], f"{path}.unit_as_printed", null=True)
        _text(table["period_rows"], f"{path}.period_rows")
        _text(table["source_as_printed"], f"{path}.source_as_printed", null=True)
        owner = _enum(table["owner"], f"{path}.owner", ("publisher", "third-party", "mixed"))
        for c, column in enumerate(_list(table["columns"], f"{path}.columns", minimum=1)):
            cpath = f"{path}.columns[{c}]"
            _object(column, cpath, ("label_as_printed", "series", "basis", "owner", "extract"))
            _text(column["label_as_printed"], f"{cpath}.label_as_printed")
            _match(column["series"], f"{cpath}.series", SERIES_ID, "a series id such as usgs-mis:cu:us:stocks:refineries",
                   null=True)
            _enum(column["basis"], f"{cpath}.basis", ("surveyed", "modelled", "estimated"))
            col_owner = _enum(column["owner"], f"{cpath}.owner", ("publisher", "third-party", "mixed"))
            extract = _bool(column["extract"], f"{cpath}.extract")
            if extract:
                if owner != "publisher" or col_owner != "publisher":
                    _refuse(f"{cpath}.extract", "a third-party or mixed column, or any column of such a table, is never extracted")
                if column["series"] is None:
                    _refuse(f"{cpath}.series", "an extracted column needs a series id")
    return raw
