"""The write-once registry of retained metals-history documents and retrievals.

Standard library only, and no network library: reads never fetch. retain() matches the owner's inbox files to the
checklist's items, checks each file's format by its first bytes, checks the bytes against the route's check, grades the
retrieval, and writes (never overwriting anything):

    documents/<sha256>.<ext>                       the bytes, once per distinct content
    retrievals/<sha256>/<approval>-<item>.json     one record per document, approval and item; its grade written once
    acquisitions/<approval>/retain-<stamp>.json    one report per run

Every write uses mode "xb", or a temporary file opened "xb" and renamed onto an absent name. The inbox is only read.
A document's grade is derived on read (document_grade), never stored.
"""
import base64
import hashlib
import json
import os
import re
import time
from datetime import date, datetime, timezone
from pathlib import Path

from second_order.metals_history_content import (ContentRefused, USGS_HOSTS, canonical_sha256, check_checklist,
                                                 load_strict)

RETRIEVAL_VERSION = "metals-history-retrieval-0.1"
ACQUISITION_VERSION = "metals-history-acquisition-0.1"

MAGIC = {
    "pdf": b"%PDF-",
    "xlsx": b"PK\x03\x04",
    "xls": b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1",
    "html": None,  # decodes as UTF-8 or cp1252 and holds "<html" in the first 4096 bytes
}

# From the strongest to the weakest.
GRADES = ("s3_etag", "archive_capture", "twin", "listing_size", "owner_only")
GRADE_TEXT = {
    "s3_etag": "matches the MD5 that the USGS S3 host's ETag reports for this single-part object; a value the host "
               "reports, not a checksum USGS publishes",
    "archive_capture": "identical to the Internet Archive's capture of the original USGS address; a match to the "
                       "archive's copy",
    "twin": "identical bytes retrieved by two distinct routes, one of them a USGS host; the routes are not "
            "independent sources",
    "listing_size": "the size matches the archive listing the owner saved; no hash was available",
    "owner_only": "retained on the owner's download alone; not independently authenticated",
}

_IA_SOURCE = "the Internet Archive's capture index"
CHECK_KINDS = {
    "md5_s3": {"digest": "md5-hex", "reference_source": "the USGS S3 host's ETag, read by HEAD"},
    "sha1_ia": {"digest": "sha1-base32", "reference_source": _IA_SOURCE},
    "sha1_ia_cross": {"digest": "sha1-base32", "reference_source": _IA_SOURCE},
    "bytes_listing": {"digest": "byte-count", "reference_source": "the archive listing the owner saved"},
}

_RECORD_KEYS = ("version", "doc_id", "sha256", "md5", "sha1_base32", "bytes", "format", "file_name", "issue_id",
                "original_url", "route", "retrieved_from", "host", "approval_id", "checklist_item",
                "checklist_sha256", "downloaded_on", "retained_at", "grade", "grade_text", "check")


class RegistryRefused(ValueError):
    """The registry refused a file, a record or a state; nothing was written for it."""


# ----- inbox matching -----------------------------------------------------------------------------------------------

def _normal_name(name: str) -> str:
    """Lower case, with a browser's ' (k)' or '(k)' suffix removed before the extension."""
    stem, dot, ext = name.lower().rpartition(".")
    if not dot:
        return name.lower()
    if stem.endswith(")") and "(" in stem:
        inner = stem[stem.rindex("(") + 1:-1]
        if inner.isdigit():
            stem = stem[:stem.rindex("(")].rstrip(" ")
    return f"{stem}.{ext}"


def match_inbox(names: list, items: list) -> tuple:
    """(item number -> file name, problems [{file, why}], unmatched names). An item with two files matches neither."""
    by_name = {item["file_name"].lower(): item["n"] for item in items}
    found = {}
    unmatched = []
    for name in sorted(names):
        number = by_name.get(_normal_name(name))
        if number is None:
            unmatched.append(name)
        else:
            found.setdefault(number, []).append(name)
    matched, problems = {}, []
    for number, files in found.items():
        if len(files) == 1:
            matched[number] = files[0]
        else:
            for name in files:
                problems.append({"file": name, "why": f"item {number} has {len(files)} files in the inbox "
                                                      f"({', '.join(files)}); both are left, remove the extra one"})
    return matched, problems, unmatched


# ----- format and route checks --------------------------------------------------------------------------------------

def check_magic(fmt: str, data: bytes):
    if fmt == "html":
        head = data[:4096]
        for codec in ("utf-8", "cp1252"):
            try:
                text = head.decode(codec, errors="strict" if codec == "utf-8" else "replace")
            except UnicodeDecodeError:
                continue
            if "<html" in text.lower():
                return
            break
        raise RegistryRefused("the file is not an HTML page (no <html in its first 4096 bytes)")
    if not data.startswith(MAGIC[fmt]):
        raise RegistryRefused(f"the file is not a {fmt} document (its first bytes do not match); an error page "
                              f"saved under a document name is refused")


def _md5(data: bytes) -> str:
    return hashlib.md5(data).hexdigest()


def _sha1_base32(data: bytes) -> str:
    return base64.b32encode(hashlib.sha1(data).digest()).decode("ascii")


def _check_dict(kind: str, scope: str, expected, actual) -> dict:
    spec = CHECK_KINDS[kind]
    return {"kind": kind, "digest": spec["digest"], "reference_source": spec["reference_source"], "scope": scope,
            "expected": expected, "actual": actual, "match": expected == actual}


def check_route(item: dict, route: dict, data: bytes) -> tuple:
    """(the retrieval's grade, its check dict or None). Raises RegistryRefused for a refusing mismatch."""
    check = route["check"]
    if check is None:
        return "owner_only", None
    kind = check["kind"]
    if kind == "md5_s3":
        seen = check["observed"]
        scope = (f"the single-part S3 object at {route['url']}; ETag read by HEAD on {seen['read_on']} "
                 f"(Last-Modified {seen['last_modified'] or 'not recorded'}; "
                 f"encryption {seen['encryption'] or 'not recorded'})")
        result = _check_dict(kind, scope, check["value"], _md5(data))
        if result["match"] and len(data) != check["bytes"]:
            raise RegistryRefused(f"{item['file_name']}: the MD5 matches but the size is {len(data)} bytes, "
                                  f"not the {check['bytes']} the host reports")
        if not result["match"]:
            raise RegistryRefused(f"{item['file_name']}: the MD5 {result['actual']} is not the S3 ETag "
                                  f"{check['value']}")
        return "s3_etag", result
    if kind in ("sha1_ia", "sha1_ia_cross"):
        capture = check["observed"]["capture"] or "not recorded"
        scope = f"the Internet Archive's capture {capture} of the item's original USGS address {item['original_url']}"
        result = _check_dict(kind, scope, check["value"], _sha1_base32(data))
        if result["match"]:
            return "archive_capture", result
        if kind == "sha1_ia":
            raise RegistryRefused(f"{item['file_name']}: the SHA-1 {result['actual']} is not the capture's "
                                  f"{check['value']}")
        return "owner_only", result
    scope = f"the file name {item['file_name']} in the archive listing the owner saved"
    result = _check_dict(kind, scope, check["bytes"], len(data))
    if not result["match"]:
        raise RegistryRefused(f"{item['file_name']}: {len(data)} bytes, the saved listing says {check['bytes']}")
    return "listing_size", result


# ----- records and grades -------------------------------------------------------------------------------------------

def _utc(now: datetime) -> datetime:
    return now.replace(tzinfo=timezone.utc) if now.tzinfo is None else now.astimezone(timezone.utc)


def retrieval_record(item, route, data, grade, check, approval_id, checklist_sha256, downloaded_on,
                     retained_at) -> dict:
    sha = hashlib.sha256(data).hexdigest()
    if isinstance(retained_at, datetime):
        retained_at = _utc(retained_at).strftime("%Y-%m-%dT%H:%M:%SZ")
    if isinstance(downloaded_on, date):
        downloaded_on = downloaded_on.isoformat()
    return {
        "version": RETRIEVAL_VERSION, "doc_id": sha, "sha256": sha, "md5": _md5(data),
        "sha1_base32": _sha1_base32(data), "bytes": len(data), "format": item["format"],
        "file_name": item["file_name"], "issue_id": item["issue_id"], "original_url": item["original_url"],
        "route": route["route"], "retrieved_from": route["url"], "host": route["host"], "approval_id": approval_id,
        "checklist_item": item["n"], "checklist_sha256": checklist_sha256, "downloaded_on": downloaded_on,
        "retained_at": retained_at, "grade": grade, "grade_text": GRADE_TEXT[grade], "check": check,
    }


def document_grade(records: list) -> dict:
    """The strongest of the records' grades and twin. A record may be a dict or a (file name, dict) pair."""
    named = [r if isinstance(r, tuple) else (f"{r['approval_id']}/{r['checklist_item']}/{r['route']}", r)
             for r in records]
    mismatches = sum(1 for _, r in named if r["check"] is not None and r["check"]["match"] is False)
    twins = [name for name, r in named for other_name, other in named
             if r["retrieved_from"] != other["retrieved_from"] and (r["host"] in USGS_HOSTS or other["host"] in USGS_HOSTS)]
    candidates = {r["grade"] for _, r in named}
    if twins:
        candidates.add("twin")
    grade = next((g for g in GRADES if g in candidates), "owner_only")
    giving = sorted(set(twins)) if grade == "twin" else [n for n, r in named if r["grade"] == grade]
    return {"grade": grade, "grade_text": GRADE_TEXT[grade], "from": giving, "mismatches": mismatches}


# ----- writing ------------------------------------------------------------------------------------------------------

def _json_bytes(obj) -> bytes:
    return (json.dumps(obj, indent=1, ensure_ascii=False) + "\n").encode("utf-8")


def _write_new(path: Path, data: bytes):
    with open(path, "xb") as handle:
        handle.write(data)


def _write_document(path: Path, data: bytes):
    temporary = path.parent / f".tmp-{path.stem}-{os.getpid()}-{time.time_ns()}"
    try:
        handle = open(temporary, "xb")
    except FileExistsError:
        raise RegistryRefused(f"{temporary.name} is left from an earlier interrupted run; it is left in place, "
                              f"check it and remove it by hand") from None
    # The exclusive open succeeded. Only this call's temporary belongs to us, even if writing or closing fails.
    try:
        with handle:
            handle.write(data)
        if path.exists():
            raise RegistryRefused(f"{path.name} already exists")
        if os.name == "nt":
            os.rename(temporary, path)  # Windows refuses an occupied destination.
        else:
            os.link(temporary, path)  # POSIX rename would overwrite a concurrent writer.
            temporary.unlink()
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise


def _read_records(directory: Path) -> list:
    out = []
    if directory.is_dir():
        for path in sorted(directory.glob("*.json")):
            try:
                out.append((path.name, load_strict(path)))
            except ContentRefused as error:
                raise RegistryRefused(f"{path.name}: unreadable retrieval record ({error})") from error
    return out


def retrievals_of(root: Path, sha256: str) -> list:
    """(file name, record) pairs for one document, to hand to document_grade."""
    return _read_records(Path(root) / "retrievals" / sha256)


def _write_record(directory: Path, approval: str, item_number: str, record: dict) -> tuple:
    """(file name, whether this call wrote it). A record that exists for this approval and item is left as it is."""
    directory.mkdir(parents=True, exist_ok=True)
    name = f"{approval}-{item_number}.json"
    try:
        _write_new(directory / name, _json_bytes(record))
    except FileExistsError:
        return name, False
    return name, True


def _verify_saved(name, saved, data, item, approval, checklist_sha):
    """Rebuild the record from the original route and bytes, validating the two stored timestamps."""
    if not isinstance(saved, dict) or set(saved) != set(_RECORD_KEYS):
        raise RegistryRefused(f"{name}: incomplete retrieval provenance")
    route = next((r for r in item["routes"] if r["route"] == saved["route"]), None)
    if route is None:
        raise RegistryRefused(f"{name}: unknown route")
    try:
        downloaded = date.fromisoformat(saved["downloaded_on"])
        retained = datetime.strptime(saved["retained_at"], "%Y-%m-%dT%H:%M:%SZ")
    except (ValueError, TypeError) as error:
        raise RegistryRefused(f"{name}: invalid dates") from error
    check_magic(item["format"], data)
    grade, check = check_route(item, route, data)
    expected = retrieval_record(item, route, data, grade, check, approval, checklist_sha, downloaded, retained)
    if canonical_sha256(saved) != canonical_sha256(expected):
        raise RegistryRefused(f"{name}: retrieval differs from its checklist or document")
    return saved


def verified_documents(root: Path, checklists: list, *, allow_missing=False):
    """Recheck every retrieval against trusted checklists. Missing bytes can only be listed for attention."""
    items = {}
    for checklist in checklists:
        approval = checklist["approval_id"]
        digest = canonical_sha256(checklist)
        for item in checklist["items"]:
            name = f"{approval}-{item['n']}.json"
            if name in items:
                raise RegistryRefused(f"{name}: ambiguous checklist")
            items[name] = item, approval, digest
    directory = root / "retrievals"
    if not directory.exists():
        return
    for folder in sorted(directory.iterdir()):
        sha = folder.name
        if not folder.is_dir() or not re.fullmatch("[0-9a-f]{64}", sha):
            raise RegistryRefused(f"{sha}: expected a retrieval directory named by SHA-256")
        records = retrievals_of(root, sha)
        if not records:
            continue
        paths = list((root / "documents").glob(f"{sha}.*"))
        if not paths and allow_missing:
            continue
        if len(paths) != 1:
            raise RegistryRefused(f"{sha}: expected one retained document")
        path = paths[0]
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != sha:
            raise RegistryRefused(f"{sha}: document hash mismatch")
        issues = set()
        for name, record in records:
            if name not in items:
                raise RegistryRefused(f"{name}: no committed checklist item")
            item, approval, digest = items[name]
            if path.name != sha + "." + item["format"]:
                raise RegistryRefused(f"{name}: unexpected document extension")
            _verify_saved(name, record, data, item, approval, digest)
            issues.add(item["issue_id"])
        if len(issues) != 1:
            raise RegistryRefused(f"{sha}: the same document is recorded under multiple issues")
        yield sha, records, document_grade(records)


def _retain_one(root: Path, item, file_name, route, data, grade, check, approval, checklist_sha, downloaded_on,
                retained_at):
    sha = hashlib.sha256(data).hexdigest()
    documents = root / "documents"
    existing = sorted(documents.glob(f"{sha}.*")) if documents.is_dir() else []
    records = _read_records(root / "retrievals" / sha)
    for name, record in records:
        if not isinstance(record, dict) or "issue_id" not in record:
            raise RegistryRefused(f"{name}: missing retrieval issue_id")
        if record["issue_id"] != item["issue_id"]:
            raise RegistryRefused(f"the same bytes are already retained under issue {record['issue_id']} "
                                  f"({name}), not {item['issue_id']}")
    if records and not existing:
        raise RegistryRefused(f"retrievals/{sha} has records but its document is missing; nothing is repaired "
                              f"silently")
    if existing:
        if len(existing) != 1:
            raise RegistryRefused(f"{sha}: expected one retained document")
        if existing[0].suffix != "." + item["format"]:
            raise RegistryRefused(f"the same bytes are retained as {existing[0].name}, not a .{item['format']}")
        if hashlib.sha256(existing[0].read_bytes()).hexdigest() != sha:
            raise RegistryRefused(f"{existing[0].name} does not hold the bytes its name says")
    record = retrieval_record(item, route, data, grade, check, approval, checklist_sha, downloaded_on, retained_at)
    new_document = not existing
    if new_document:
        documents.mkdir(parents=True, exist_ok=True)
        _write_document(documents / f"{sha}.{item['format']}", data)
    name, written = _write_record(root / "retrievals" / sha, approval, item["n"], record)
    if not written:
        # Describe the immutable retrieval, even when the rerun requested a different route.
        record = _verify_saved(name, dict(records).get(name), data, item, approval, checklist_sha)
    check = record["check"]
    entry = {"item": item["n"], "file": file_name, "sha256": sha, "route": record["route"], "grade": record["grade"],
             "check": None if check is None else {"kind": check["kind"], "match": check["match"]},
             "record": f"retrievals/{sha}/{name}", "record_written": written}
    return new_document, entry


def retain(inbox: Path, root: Path, checklist: dict, routes_used: dict, dates: dict, default_date: date,
           now: datetime) -> dict:
    inbox, root = Path(inbox), Path(root)
    check_checklist(checklist)
    if not inbox.is_dir():
        raise RegistryRefused(f"the inbox {inbox} is not a folder")
    resolved_inbox, resolved_root = inbox.resolve(), root.resolve()
    if resolved_root == resolved_inbox or resolved_inbox in resolved_root.parents:
        raise RegistryRefused(f"the registry root {root} is the inbox or lies inside it; the inbox is never written to")
    approval = checklist["approval_id"]
    checklist_sha = canonical_sha256(checklist)
    stamp = _utc(now).strftime("%Y%m%dT%H%M%SZ")
    retained_at = _utc(now).strftime("%Y-%m-%dT%H:%M:%SZ")
    report_path = root / "acquisitions" / approval / f"retain-{stamp}.json"
    if report_path.exists():
        raise RegistryRefused(f"{report_path.name} already exists; a run a second apart is refused")
    items = {item["n"]: item for item in checklist["items"]}
    names = [p.name for p in inbox.iterdir() if p.is_file()]
    matched, problems, unmatched = match_inbox(names, checklist["items"])
    retained, already, refused = [], [], [{"file": p["file"], "item": None, "why": p["why"]} for p in problems]
    for number in sorted(matched, key=lambda n: checklist["items"].index(items[n])):
        item, name = items[number], matched[number]
        try:
            data = (inbox / name).read_bytes()
            wanted = routes_used.get(number, "primary")
            route = next((r for r in item["routes"] if r["route"] == wanted), None)
            if route is None:
                raise RegistryRefused(f"item {number} has no {wanted} route")
            check_magic(item["format"], data)
            grade, check = check_route(item, route, data)
            downloaded = dates.get(number, default_date)
            new_document, entry = _retain_one(root, item, name, route, data, grade, check, approval, checklist_sha,
                                              downloaded, retained_at)
        except (RegistryRefused, OSError) as error:
            why = str(error) if isinstance(error, RegistryRefused) else f"could not be read or written ({error})"
            refused.append({"file": name, "item": number, "why": why})
            continue
        (retained if new_document else already).append(entry)
    missing = [item["n"] for item in checklist["items"] if item["n"] not in matched
               and not any(p["why"].startswith(f"item {item['n']} ") for p in problems)]
    report = {"version": ACQUISITION_VERSION, "approval_id": approval, "checklist_sha256": checklist_sha,
              "run_at": retained_at, "retained": retained, "already_recorded": already, "refused": refused,
              "unmatched": unmatched, "missing": missing}
    report_path.parent.mkdir(parents=True, exist_ok=True)
    _write_new(report_path, _json_bytes(report))
    return {"retained": retained, "already_recorded": already, "refused": refused, "unmatched": unmatched,
            "missing": missing, "report_path": report_path}
