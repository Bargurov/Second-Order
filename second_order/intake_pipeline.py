"""Operator-only prospective intake. No Desk, model, draw, or research scoring.

Only explicit collection can use the network. The archive is never served. The
quality report ends at a human review queue, before any topic judgment.
"""

from collections import Counter
from datetime import date, datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import re
import time

import httpx

from . import intake_exposure as exposure, intake_sources as sources, intake_vault as vault

UTC = timezone.utc
FUEL = re.compile(
    r"\b(?:gasoline|diesel|distillates?|jet fuel|refinery|refineries|refiners?|refining|crude|"
    r"petroleum|fuels?|oil)\b",
    re.IGNORECASE,
)
MONTHS = "january february march april may june july august september october november december".split()
SCREEN = (
    "policy",
    "unreproducible",
    "date_unknown",
    "outside_window",
    "late",
    "partial",
    "rights",
    "terms",
    "target",
    "exposure",
    "uncertain",
    "duplicate",
    "review_pending",
)
MAX_BYTES = 4_000_000
LIMIT = 30


def printed_day(value):
    """The printed day, without converting its clock to another zone."""
    if not isinstance(value, str):
        return None
    text = value.strip()
    try:
        if m := re.fullmatch(r"(\d{4}-\d{2}-\d{2})(?:T\S+)?", text):
            return datetime.fromisoformat(text).date()
        if m := re.fullmatch(r"([A-Za-z]+) (\d{1,2}), (\d{4})", text):
            month, day, year = m.groups()
        elif m := re.fullmatch(r"(\d{1,2}) ([A-Za-z]+) (\d{4})", text):
            day, month, year = m.groups()
        else:
            return None
        return date(int(year), MONTHS.index(month.lower()) + 1, int(day))
    except ValueError:
        return None


def utcnow():
    return datetime.now(UTC)


def _utc(value):
    if value.tzinfo is None:
        raise ValueError("Intake requires a dated clock with a time zone.")
    return value.astimezone(UTC)


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def digest(config):
    return _sha(json.dumps(config, sort_keys=True, separators=(",", ":"), allow_nan=False).encode())


def _implementation():
    files = (
        "intake_cli",
        "intake_pipeline",
        "intake_sources",
        "intake_exposure",
        "intake_vault",
        "event_inbox",
        "page_text",
        "news_texts",
        "news_registry",
        "html_markup",
    )
    return {
        name: _sha(Path(__file__).with_name(name + ".py").read_bytes().replace(b"\r\n", b"\n"))
        for name in files
        if Path(__file__).with_name(name + ".py").is_file()
    }


def plan(start: str, keys: list[str], repo: Path, interval_minutes=180, exclusions=()):
    """Fixed 30 UTC days. A plan neither creates a directory nor schedules a job."""
    day = date.fromisoformat(start)
    if day.isoformat() != start or not keys or len(set(keys)) != len(keys):
        raise ValueError("Use a full ISO start date and distinct sources.")
    if type(interval_minutes) is not int or not 60 <= interval_minutes <= 1440:
        raise ValueError("Subscription interval must be between 60 and 1440 minutes.")
    if not isinstance(exclusions, (list, tuple)) or any(
        not isinstance(v, str) or not re.fullmatch("[0-9a-f]{64}", v) for v in exclusions
    ):
        raise ValueError("Expected a list of SHA-256 URL digests.")
    selected = {}
    for key in sorted(keys):
        spec = sources.SOURCES.get(key)
        if not spec or not spec.enabled:
            raise ValueError("Only enabled sources can enter a prospective plan.")
        selected[key] = {
            "feed": spec.feed_url,
            "lane": spec.lane,
            "basis": spec.basis,
            "pause_seconds": spec.pause_seconds,
        }
    if not all(
        p.is_dir() and not p.is_symlink() and not p.is_junction() for p in (repo, repo / ".git", repo / "data")
    ):
        raise ValueError("Select the primary repository with its data folder, outside any linked worktree.")
    return {
        "version": "isolated-intake-0.1",
        "start": start,
        "end_exclusive": (day + timedelta(days=30)).isoformat(),
        "interval_minutes": interval_minutes,
        "sources": selected,
        "repository": str(repo.resolve()),
        "max_articles_per_poll": LIMIT,
        "max_bytes_per_response": MAX_BYTES,
        "minimum_terms": 5,
        "target": "valero",
        "excluded_urls": sorted(set(exclusions)),
        "max_attempts_per_url": 3,
        "review": {
            "cutoff": "Strictly before midnight UTC ending the printed day, and within the sealed window",
            "topic": "Independent review of headline or first paragraph for oil, fuels, refining, fuel tax, policy or trade",
            "support": "Other independently cleared same-window items held by that cutoff, same tests and exclusions",
            "exclude": "Preflight URLs, prior study pool, exposed or uncertain items, repeats, Valero mentions and issuer reports",
            "handoff": "No draw or writer use. Independent approval of prior use, rights and topic required.",
        },
        "implementation": _implementation(),
    }


def _window(config):
    return tuple(datetime.fromisoformat(config[k]).replace(tzinfo=UTC) for k in ("start", "end_exclusive"))


def _check(root, config, approval):
    project = Path(config["repository"])
    if root.resolve().is_relative_to(project.resolve()) or project.resolve().is_relative_to(root.resolve()):
        raise ValueError("Keep the collection and project separate.")
    current = plan(
        config["start"], list(config["sources"]), project, config["interval_minutes"], config["excluded_urls"]
    )
    if digest(config) != approval or digest(current) != approval:
        raise ValueError("Approval, collection settings or pinned implementation changed.")


def seal(root, config, approval, now):
    _check(root, config, approval)
    if _utc(now) >= _window(config)[0]:
        raise ValueError("Seal before the first day starts.")
    record = {"kind": "plan", "plan": config, "approval": approval, "at": _utc(now).isoformat()}
    return vault.append(root, record, b"", "", expected_count=0)


def _open(root):
    rows = vault.read(root)
    if not rows or rows[0][0].get("kind") != "plan":
        raise ValueError("An initialized private intake is required.")
    record = rows[0][0]
    _check(root, record["plan"], record["approval"])
    return record["plan"], rows


def _download(url):
    # Called only on a fixed catalog feed or an exact adapter-approved URL.
    with httpx.stream(
        "GET",
        url,
        follow_redirects=False,
        timeout=15,
        trust_env=False,
        headers={"User-Agent": "SecondOrder/0.1 private RSS subscription", "Accept-Encoding": "identity"},
    ) as reply:
        if reply.status_code != 200 or reply.headers.get("content-encoding", "identity").lower() != "identity":
            raise ValueError("Response refused.")
        result = bytearray()
        for block in reply.iter_raw(65536):
            if len(result) + len(block) > MAX_BYTES:
                raise ValueError("Response too large.")
            result.extend(block)
        return bytes(result)


def _get(fetch, url):
    data = fetch(url)
    if not isinstance(data, bytes) or not 0 < len(data) <= MAX_BYTES:
        raise ValueError("Response missing or too large.")
    return data


def _material(key, raw, url):
    result = sources.extract(key, raw, url=url)
    text = result["text"]
    if result["permitted"] is not True or not result["basis"]:
        return None
    if not text.strip() or not result["title"].strip() or type(result["full_text"]) is not bool:
        raise ValueError("Unusable article.")
    return {
        "title": result["title"],
        "date_printed": result["date_printed"],
        "full_text": result["full_text"],
        "basis": result["basis"],
        "permitted": True,
        "raw_sha256": _sha(raw),
        "text_sha256": _sha(text.encode()),
    }, text


def _aliases(rows):
    result = {}
    for row, _, _ in rows:
        if row["kind"] in ("discovery", "aliases"):
            result.setdefault(row["entry_id"], set()).update(row["aliases"])
    return result


def collect(root, approval, *, clock=utcnow, fetch=_download, sleep=time.sleep):
    config, rows = _open(root)
    if approval != digest(config):
        raise ValueError("Wrong plan approval.")
    start, end = _window(config)
    now = _utc(clock())
    if not start <= now < end:
        raise ValueError("Outside the sealed collection window.")
    runs = [r for r, _, _ in rows if r["kind"] == "poll"]
    if runs:
        last = runs[-1]
        if rows[-1][0]["kind"] != "finish":
            raise ValueError("Interrupted collection. Inspect the vault before another request.")
        if now < datetime.fromisoformat(last["at"]) + timedelta(minutes=config["interval_minutes"]):
            return _aggregate(rows, "open")
    poll = len(runs) + 1

    def write(kind, meta, raw=b"", text=""):
        row = (dict(meta, kind=kind, poll=poll), raw, text)
        vault.append(root, *row, expected_count=len(rows))
        rows.append(row)

    # Claim this interval before any request. The losing process cannot reuse it.
    write("poll", {"at": now.isoformat()})
    held = {r["entry_id"] for r, _, _ in rows if r["kind"] == "article"}
    failures = Counter(r["entry_id"] for r, _, _ in rows if r["kind"] == "failed")
    held.update(eid for eid, n in failures.items() if n >= config["max_attempts_per_url"])
    held.update(r["entry_id"] for r, _, _ in rows if r["kind"] == "failed" and r["reason"] == "rights")
    pending = {r["entry_id"]: r for r, _, _ in rows if r["kind"] == "discovery" and r["entry_id"] not in held}
    aliases = _aliases(rows)
    last_request = {}
    requests = 0

    def get(spec, url):
        host = httpx.URL(url).host
        if host in last_request:
            delay = spec.pause_seconds - (time.monotonic() - last_request[host])
            if delay > 0:
                sleep(delay)
        if not now <= _utc(clock()) < end:
            raise ValueError("Clock outside intake window.")
        try:
            return _get(fetch, url)
        finally:
            last_request[host] = time.monotonic()

    for key in config["sources"]:
        spec = sources.SOURCES[key]
        if _utc(clock()) >= end:
            break
        try:
            feed = get(spec, spec.feed_url)
            items = sources.discover(key, feed, with_aliases=True)
            if not items:
                raise ValueError("No supported publication links.")
        except (ValueError, OSError, httpx.HTTPError, LookupError):
            write("feed_error", {"source": key})
            continue
        seen = _utc(clock()).isoformat()
        for item in items:
            eid = item["entry_id"]
            if not sources.allowed(key, item["url"]) or _sha(item["url"].encode()) in config["excluded_urls"]:
                continue
            known = aliases.setdefault(eid, set())
            extra = set(item.get("aliases", [])) - known
            known.update(extra)
            if eid in held or eid in pending:
                if extra:
                    write("aliases", {"entry_id": eid, "aliases": sorted(extra)})
                continue
            entry = {
                "entry_id": eid,
                "source": key,
                "url": item["url"],
                "aliases": item.get("aliases", []),
                "seen": seen,
                "feed_sha256": _sha(feed),
            }
            write("discovery", entry)
            pending[eid] = entry
    # New arrivals first. Preserve deferred items even after a feed rolls over.
    for entry in sorted(pending.values(), key=lambda x: x["seen"], reverse=True):
        if requests >= LIMIT or _utc(clock()) >= end:
            break
        key, url = entry["source"], entry["url"]
        if key not in config["sources"] or not sources.allowed(key, url):
            raise ValueError("Unapproved publication address.")
        meta = {k: entry[k] for k in ("entry_id", "source", "url", "aliases", "seen")}
        requests += 1
        try:
            raw = get(sources.SOURCES[key], url)
            received = _utc(clock())
            if received < datetime.fromisoformat(meta["seen"]):
                raise ValueError("Receipt time moved backwards.")
        except (ValueError, OSError, httpx.HTTPError, LookupError):
            write("failed", {"entry_id": entry["entry_id"], "reason": "request"})
            continue
        try:
            material = _material(key, raw, url)
        except (ValueError, LookupError):
            write("failed", {"entry_id": entry["entry_id"], "reason": "unreadable"})
            continue
        if material is None:
            write("failed", {"entry_id": entry["entry_id"], "reason": "rights"})
            continue
        facts, text = material
        write("article", dict(meta, **facts, received=received.isoformat()), raw, text)
    write("finish", {"at": _utc(clock()).isoformat(), "deferred": len(pending) - requests})
    return _aggregate(rows, "open")


def _classify(article, config, match):
    record, raw, text = article
    key = record["source"]
    try:
        expected = _material(key, raw, record["url"])
        if not expected or expected[1] != text or any(record[k] != v for k, v in expected[0].items()):
            return "unreproducible"
    except (ValueError, LookupError):
        return "unreproducible"
    if config["sources"][key]["lane"] != "story":
        return "policy"
    day = printed_day(record["date_printed"])
    if not day:
        return "date_unknown"
    received = datetime.fromisoformat(record["received"])
    start, end = _window(config)
    if not start.date() <= day < end.date() or not start <= received < end or received.date() < day:
        return "outside_window"
    if received.date() > day:
        return "late"
    if not record["full_text"]:
        return "partial"
    if not record["permitted"]:
        return "rights"
    if len(FUEL.findall(text)) < config["minimum_terms"]:
        return "terms"
    if config["target"] in text.casefold():
        return "target"
    return {"clear": "review_pending", "exposed": "exposure", "duplicate": "duplicate"}.get(match, "uncertain")


def _aggregate(rows, phase):
    counts = Counter(r["kind"] for r, _, _ in rows)
    reasons = Counter(r["reason"] for r, _, _ in rows if r["kind"] == "failed")
    return {
        "request_errors": reasons["request"],
        "rights_refused": reasons["rights"],
        "unreadable": reasons["unreadable"],
        "phase": phase,
        "runs": counts["poll"],
        "incomplete": counts["poll"] - counts["finish"],
        "discovered": counts["discovery"],
        "captured": counts["article"],
        "failed": counts["failed"],
        "feed_errors": counts["feed_error"],
        "deferred": sum(r["deferred"] for r, _, _ in rows if r["kind"] == "finish"),
    }


def status(root, now):
    config, rows = _open(root)
    start, end = _window(config)
    phase = "scheduled" if _utc(now) < start else "open" if _utc(now) < end else "closed"
    report = _aggregate(rows, phase)
    if phase == "closed":
        if report["incomplete"]:
            raise ValueError("Interrupted collection. Inspect the vault before screening.")
        articles = [row for row in rows if row[0]["kind"] == "article"]
        aliases = _aliases(rows)
        candidates = [dict(r, aliases=sorted(aliases[r["entry_id"]])) for r, _, _ in articles]
        matches = exposure.scan(Path(config["repository"]), candidates) if candidates else []
        counts = Counter(_classify(a, config, m) for a, m in zip(articles, matches, strict=True))
        report["screen"] = {k: counts[k] for k in SCREEN}
        timing = dict(known=0, on_time=0, late_discovery=0, late_capture=0)
        for row, _, _ in articles:
            day = printed_day(row["date_printed"])
            received = datetime.fromisoformat(row["received"]).date()
            if day and day <= received:
                timing["known"] += 1
                if received == day:
                    timing["on_time"] += 1
                elif datetime.fromisoformat(row["seen"]).date() > day:
                    timing["late_discovery"] += 1
                else:
                    timing["late_capture"] += 1
        report["timing"] = timing
    return report
