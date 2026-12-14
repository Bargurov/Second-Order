"""Offline prior-use screen for the isolated intake. Only verdicts leave this module.

Scan the actual working tree, including hidden files, ignored logs and Desk stores.
The intake's own records must live outside that tree. A clear result concerns this
tree at scan time only, not prior human knowledge or other copies of the project.
"""

from collections import defaultdict
from contextlib import closing
import hashlib
import html
from pathlib import Path
import re
import sqlite3
import stat
from urllib.parse import parse_qsl, unquote, urlsplit


_SCHEME = re.compile(rb"https?://", re.I)
_URL = re.compile(rb"""[^\x00-\x20<>"'\\]+""")
_HEX = re.compile(rb"[0-9a-fA-F]{20,}")
_TRACKING = {"fbclid", "gclid", "mc_cid", "mc_eid"}
_TEXT = {".json", ".jsonl", ".ndjson", ".csv", ".log", ".txt", ".md", ".xml", ".tsv"}


def _address(url: str) -> tuple:
    parts = urlsplit(html.unescape(url))
    if not parts.hostname or parts.scheme not in ("https", "http"):
        raise ValueError
    port = parts.port
    if (parts.scheme, port) in (("https", 443), ("http", 80)):
        port = None
    query = sorted(
        (key, value)
        for key, value in parse_qsl(parts.query, keep_blank_values=True)
        if not key.lower().startswith("utm_") and key.lower() not in _TRACKING
    )
    return (parts.hostname.removeprefix("www.").rstrip("."), port, unquote(parts.path).rstrip("/"), tuple(query))


class _Screen:
    def __init__(self, candidates: list[dict]):
        self.ids = defaultdict(set)
        self.hashes = defaultdict(set)
        self.addresses = defaultdict(set)
        self.literals = defaultdict(set)
        self.exposed = set()
        for i, row in enumerate(candidates):
            entry = row["entry_id"].encode()
            digest = row["text_sha256"].lower().encode()
            if not entry or not re.fullmatch(rb"[0-9a-f]{64}", digest):
                raise ValueError
            self.ids[entry].add(i)
            for alias in row.get("aliases", ()):
                self.ids[alias.encode()].add(i)
            self.hashes[digest].add(i)
            self.addresses[_address(row["url"])].add(i)
            self.literals[row["url"].encode()].add(i)
        self.duplicates = {
            i
            for index in (self.ids, self.hashes, self.addresses)
            for group in index.values()
            if len(group) > 1
            for i in group
        }
        # Feed and index IDs end in a colon and 20 hex digits. Index those
        # suffixes so full-tree scan cost needn't scale with the entire batch.
        self.suffixes = defaultdict(list)
        self.other = []
        for entry in self.ids:
            if re.search(rb":[0-9a-fA-F]{20}$", entry):
                self.suffixes[entry[-20:]].append(entry)
            else:
                self.other.append(entry)
        self.urls = tuple(self.literals)

    def find(self, data: bytes) -> None:
        for entry in self.other:
            if entry in data:
                self.exposed.update(self.ids[entry])
        for match in _HEX.finditer(data):
            start, end = match.span()
            for entry in self.suffixes.get(data[start : start + 20], ()):
                if data.endswith(entry, 0, start + 20):
                    self.exposed.update(self.ids[entry])
            for offset in range(start, end - 63):
                self.exposed.update(self.hashes.get(data[offset : offset + 64].lower(), ()))

        # Preserve literal substring hits even when the surrounding text is
        # neither a well-formed URL nor parseable JSON (e.g. an old log).
        data = data.replace(rb"\/", b"/").replace(rb"\u0026", b"&")
        for match in _SCHEME.finditer(data):
            start = match.start()
            if data.startswith(self.urls, start):
                for url in self.urls:
                    if data.startswith(url, start):
                        self.exposed.update(self.literals[url])
            raw = _URL.match(data, start).group()
            try:
                key = _address(raw.decode().rstrip(".,;:!?)]}"))
            except ValueError:
                continue
            self.exposed.update(self.addresses.get(key, ()))

    def database(self, path: Path) -> None:
        # Inspect actual rows too: a value may span pages or use UTF-16.
        # Immutable reads cannot create sidecars. They miss pending writes,
        # so the walk refuses a nonempty WAL or rollback journal.
        uri = path.absolute().as_uri() + "?mode=ro&immutable=1"
        with closing(sqlite3.connect(uri, uri=True)) as db:
            db.execute("PRAGMA query_only=ON")
            db.execute("PRAGMA trusted_schema=OFF")
            if db.execute("PRAGMA quick_check").fetchall() != [("ok",)]:
                raise ValueError
            for (name,) in db.execute("SELECT name FROM sqlite_schema WHERE type='table'"):
                table = name.replace('"', '""')
                for row in db.execute(f'SELECT * FROM "{table}"'):
                    for value in row:
                        if isinstance(value, str):
                            self.find(value.encode())

    def walk(self, root: Path) -> None:
        for path in root.iterdir():
            if path.name.lower() in {".git", "node_modules"}:
                continue
            info = path.lstat()
            if stat.S_ISLNK(info.st_mode) or path.is_junction():
                raise ValueError
            self.find(path.name.encode())
            if stat.S_ISDIR(info.st_mode):
                # news-texts/texts/<source>/<digest>/ also identifies the entry.
                self.exposed.update(self.ids.get(f"{root.name}:{path.name}".encode(), ()))
                self.walk(path)
                continue
            if not stat.S_ISREG(info.st_mode):
                raise ValueError
            data = path.read_bytes()
            self.exposed.update(self.hashes.get(hashlib.sha256(data).hexdigest().encode(), ()))
            self.find(data)
            if data.startswith(b"SQLite format 3\0"):
                self.database(path)
            elif path.suffix.lower() in {".sqlite", ".sqlite3", ".db"}:
                raise ValueError
            elif data and path.name.lower().endswith(("-wal", "-journal")):
                raise ValueError
            elif data.startswith((b"\xff\xfe\0\0", b"\0\0\xfe\xff")):
                self.find(data.decode("utf-32").encode())
            elif data.startswith((b"\xff\xfe", b"\xfe\xff")):
                self.find(data.decode("utf-16").encode())
            elif path.suffix.lower() in _TEXT:
                if b"\0" in data:
                    raise ValueError
                data.decode("utf-8")


def scan(repo: Path, candidates: list[dict]) -> list[str]:
    """One verdict per input in its original order. No arbitrary winner among revisions."""
    if not candidates:
        return []
    try:
        screen = _Screen(candidates)
        if repo.is_symlink() or repo.is_junction():
            raise ValueError
        screen.walk(repo)
    except (OSError, ValueError, sqlite3.Error, RecursionError):
        return ["uncertain"] * len(candidates)
    return [
        "exposed" if i in screen.exposed else "duplicate" if i in screen.duplicates else "clear"
        for i in range(len(candidates))
    ]
