"""A SYNTHETIC Valero research package for tests (made-up documents; the records are the committed ones).

synthetic_package(target, variant) copies the committed research/valero below ``target`` and writes SYNTHETIC documents
in place of the private retained ones: each source's file and, for the three releases filed with a Form 8-K, the 8-K's
cover document beside it. Each sources.json entry, its cover and their acquisition outcomes are rewritten to the
synthetic files' sizes and SHA-256, so the committed records then read as verified, as fcx_fakes does for FCX. The
variants break one document each, for the withheld states: the Q3 release, the Houston release or the 10-Q, missing or
changed, or the Q3 release's 8-K cover. The committed folder is only read; data/ is never read.
"""
import json
from hashlib import sha256
from pathlib import Path, PurePosixPath
import shutil

RESEARCH = Path(__file__).resolve().parents[1] / "research" / "valero"
RELEASE, NEWS, TENQ = "release-2026q3", "news-2026-10-30", "10q-2026q3"
VARIANTS = ("verified", "release-missing", "release-changed", "news-missing", "news-changed", "10q-missing",
            "10q-changed", "cover-changed", "cover-missing")
# variant -> (source id, which file, what happens to it)
BROKEN = {"release-missing": (RELEASE, "file", "missing"), "release-changed": (RELEASE, "file", "changed"),
          "news-missing": (NEWS, "file", "missing"), "news-changed": (NEWS, "file", "changed"),
          "10q-missing": (TENQ, "file", "missing"), "10q-changed": (TENQ, "file", "changed"),
          "cover-changed": (RELEASE, "cover", "changed"), "cover-missing": (RELEASE, "cover", "missing")}


def read_json(path: Path):
    return json.loads(Path(path).read_bytes().decode("utf-8"))


def write_json(path: Path, data) -> None:
    Path(path).write_bytes((json.dumps(data, indent=1, ensure_ascii=False) + "\n").encode("utf-8"))


def edit(path: Path, change) -> None:
    """Rewrite one JSON file of a copied package through ``change(data)``."""
    data = read_json(path)
    change(data)
    write_json(path, data)


def document_bytes(source_id: str, part: str = "file") -> bytes:
    line = f"SYNTHETIC Valero {part} {source_id}: made-up bytes for tests, not a company document.\n".encode("ascii")
    return line * (1024 // len(line) + 1)


def cover_name(entry: dict) -> str:
    return PurePosixPath(entry["cover"]["retained"]).name


def file_path(documents: Path, entry: dict, part: str = "file") -> Path:
    """Where a source's file, or its 8-K cover, sits below the documents folder."""
    return Path(documents) / entry["folder"] / (entry["name"] if part == "file" else cover_name(entry))


def _record(research: Path, approval: str, attempt: int, raw: bytes) -> None:
    path = research / "acquisition" / approval / f"outcome-{attempt}.json"
    edit(path, lambda outcome: outcome.update({"bytes": len(raw), "sha256": sha256(raw).hexdigest()}))


def synthetic_package(target: Path, variant: str = "verified") -> tuple[Path, Path]:
    """(research folder, documents folder) below ``target``: see the module docstring."""
    if variant not in VARIANTS:
        raise ValueError(f"unknown variant {variant!r}")
    target = Path(target)
    research, documents = target / "research", target / "sources"
    shutil.copytree(RESEARCH, research, ignore=shutil.ignore_patterns("__pycache__"))
    listing = read_json(research / "sources.json")
    for entry in listing["sources"]:
        parts = [("file", entry, entry["attempt"])]
        if "cover" in entry:
            parts.append(("cover", entry["cover"], entry["cover"]["attempt"]))
        for part, holder, attempt in parts:
            raw = document_bytes(entry["id"], part)
            path = file_path(documents, entry, part)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
            holder["bytes"], holder["sha256"] = len(raw), sha256(raw).hexdigest()
            _record(research, entry["approval_id"], attempt, raw)
    write_json(research / "sources.json", listing)
    if variant in BROKEN:
        sid, part, how = BROKEN[variant]
        path = file_path(documents, next(item for item in listing["sources"] if item["id"] == sid), part)
        if how == "missing":
            path.unlink()
        else:
            raw = bytearray(path.read_bytes())
            raw[len(raw) // 2] ^= 1
            path.write_bytes(bytes(raw))
    return research, documents
