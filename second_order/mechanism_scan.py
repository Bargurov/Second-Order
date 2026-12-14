"""The content scan behind the mechanism graph's export protection: which paths are graph content, which tracked
files hold a graph format, and what is on the disk. ``mechanism_graph`` imports these names, judges a checkout with
them (``export_hold``, ``hold_verdict``) and loads the public export tool; this module never reads the tool.

Every refusal is ``mechanism_graph.GraphRefused``, imported when raised (``mechanism_graph`` imports this module).
"""
from __future__ import annotations

import fnmatch
import json
import subprocess
from pathlib import Path

# GRAPH_CONTENT is written as exclude patterns the public export tool reads (its ``matches``: a "dir/" prefix, an exact
# path or an fnmatch glob); the export manifest holds the first three unchanged, and its rule for the private design
# folder already covers the prototype. Every pattern names private paths (not in the public repository).

GRAPH_CONTENT = ("content/mechanism-graph/",  # the graph content: registry and projections (private)
                 "frontend/tests/fixtures/mechanism-graph-*",  # the rendered view fixtures (private)
                 "tests/test_mechanism_*_private.py",  # the tests that read the graph content or release/
                 "docs/superpowers/prototypes/economic-mechanism-graph/")  # the prototype (private)
GRAPH_FORMATS = ("mechanism-entities-", "mechanism-projection-", "mechanism-graph-view-")  # private formats' names


def _refused(message: str):
    from second_order.mechanism_graph import GraphRefused  # here, not at the top: mechanism_graph imports this module
    return GraphRefused(message)


def _git(repo: Path, *args: str, stdin: bytes | None = None) -> subprocess.CompletedProcess:
    """Runs git; refused by name, never a traceback, when git cannot run at all."""
    try:
        return subprocess.run(["git", "-C", str(repo), *args], input=stdin, capture_output=True)
    except OSError as error:
        raise _refused(f"git cannot run ({error}), so the export protection cannot tell what is tracked") from None


def matches(path: str, pattern: str) -> bool:
    """The export tool's own reading of one pattern ("dir/" prefix, exact path or glob), for a tree without the tool
    (a public checkout); a private test holds it equal to the tool's ``matches``."""
    if pattern.endswith("/"):
        return path.startswith(pattern)
    return path == pattern or fnmatch.fnmatchcase(path, pattern)


def is_graph_path(path: str) -> bool:
    return any(matches(path, pattern) for pattern in GRAPH_CONTENT)


def probe(pattern: str) -> str:
    """A SYNTHETIC path the pattern covers: a manifest must exclude it, so a narrower rule never counts."""
    return pattern + "SYNTHETIC.json" if pattern.endswith("/") else pattern.replace("*", "SYNTHETIC")


_FORMAT_NEEDLES = tuple("mechanism-".encode(codec) for codec in ("utf-8", "utf-16-le", "utf-16-be"))


def _index(repo: Path) -> dict[str, str]:
    """{path: blob id} of every tracked file as the index holds it: what a commit of this checkout would publish,
    whether or not the file is still on the disk."""
    listed = _git(repo, "ls-files", "-s", "-z")
    if listed.returncode != 0:
        raise _refused("git cannot list the tracked files: " + listed.stderr.decode("utf-8", "replace").strip())
    index = {}
    for entry in listed.stdout.decode("utf-8").split("\0"):
        if entry:
            meta, path = entry.split("\t", 1)
            mode, blob = meta.split()[:2]
            if mode.startswith(("100", "120")):  # files and links; a submodule's commit is no file of this tree
                index[path] = blob
    return index


def _tracked(repo: Path) -> list[str]:
    return list(_index(repo))


def _blobs(repo: Path, blobs: list[str]) -> dict[str, bytes]:
    """{blob id: content}, read in one ``git cat-file --batch``."""
    if not blobs:
        return {}
    run = _git(repo, "cat-file", "--batch", stdin=("\n".join(blobs) + "\n").encode("ascii"))
    if run.returncode != 0:
        raise _refused("git cannot read the tracked files: " + run.stderr.decode("utf-8", "replace").strip())
    out, at, read = run.stdout, 0, {}
    while at < len(out):
        end = out.index(b"\n", at)
        header = out[at:end].split()
        if len(header) != 3:  # "<id> missing": nothing to read
            at = end + 1
            continue
        size = int(header[2])
        read[header[0].decode("ascii")] = out[end + 1:end + 1 + size]
        at = end + 1 + size + 1
    return read


def _json_of(data: bytes):
    """The JSON a blob holds, in UTF-8 (with or without a byte-order mark) or UTF-16 (with one); None when it holds
    none."""
    codec = "utf-16" if data.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"
    try:
        return json.loads(data.decode(codec))
    except (UnicodeDecodeError, ValueError):
        return None


def _names_a_graph_format(value) -> bool:
    """True when a JSON value holds, at any depth, a ``*_version`` key whose value names a graph format."""
    if isinstance(value, dict):
        return any((key.endswith("_version") and isinstance(item, str) and item.startswith(GRAPH_FORMATS))
                   or _names_a_graph_format(item) for key, item in value.items())
    if isinstance(value, list):
        return any(_names_a_graph_format(item) for item in value)
    return False


def graph_format_files(repo: Path, paths: list[str] | None = None) -> list[str]:
    """The tracked files among paths (default: all) whose indexed content is JSON naming a graph format at any depth:
    any name or extension, UTF-8 with or without a byte-order mark or UTF-16 with one. A file too deeply nested to
    read counts as graph content (fails closed)."""
    index = _index(repo)
    wanted = [p for p in (index if paths is None else paths) if p in index]
    content = _blobs(repo, sorted({index[p] for p in wanted}))
    found = []
    for path in wanted:
        data = content.get(index[path], b"")
        if not any(needle in data for needle in _FORMAT_NEEDLES):
            continue
        try:
            if _names_a_graph_format(_json_of(data)):
                found.append(path)
        except RecursionError:
            found.append(path)
    return found


def _on_disk(repo: Path) -> list[str]:
    """The files on the disk under any GRAPH_CONTENT pattern, tracked or not."""
    found = set()
    for pattern in GRAPH_CONTENT:
        if pattern.endswith("/"):
            folder = repo / pattern
            files = folder.rglob("*") if folder.is_dir() else []
        else:
            files = repo.glob(pattern)
        found |= {p.relative_to(repo).as_posix() for p in files if p.is_file()}
    return sorted(found)
