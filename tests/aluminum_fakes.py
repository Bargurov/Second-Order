"""A SYNTHETIC aluminium package for tests (made-up documents; the records are the committed ones).

synthetic_package(root, mode) copies the committed research/aluminum (facts.json, sources.json, page.json and the
acquisition outcome records) below ``root`` and writes SYNTHETIC bytes in place of every private retained file: each
own source's file and, for the four releases filed with a Form 8-K, the cover beside it, under
data/sector-sources/aluminum; and the two files reused from the copper thesis under data/sector-sources/copper. Each
sources.json entry, its cover and their outcome records are rewritten to the synthetic files' sizes and SHA-256. A
copper thesis file holding the two reused entries (rewritten likewise) and their copper acquisition records, with the
fields thesis_sources.verify checks, are written beside them, so every file reads as verified, as valero_fakes does
for Valero. The modes break one file each: the copper CSV changed by a byte, the aluminium chapter PDF missing, or the
copper chapter PDF missing. The committed folders are only read; data/ is never read.
"""
import json
from hashlib import sha256
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[1]
RESEARCH = ROOT / "research" / "aluminum"
THESIS = ROOT / "content" / "theses" / "copper" / "v1.json"
MODES = ("verified", "csv-changed", "pdf-missing", "copper-missing")
# mode -> (sources.json id, what happens to its retained file)
BROKEN = {"csv-changed": ("usgs-csv-2026", "changed"), "pdf-missing": ("usgs-mcs2026-aluminum", "missing"),
          "copper-missing": ("usgs-mcs2026-copper", "missing")}


def read_json(path: Path):
    return json.loads(Path(path).read_bytes().decode("utf-8"))


def write_json(path: Path, data) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_bytes((json.dumps(data, indent=1, ensure_ascii=False) + "\n").encode("utf-8"))


def edit(path: Path, change) -> None:
    """Rewrite one JSON file of a copied package through ``change(data)``."""
    data = read_json(path)
    change(data)
    write_json(path, data)


def document_bytes(source_id: str, part: str = "file") -> bytes:
    line = f"SYNTHETIC aluminium {part} {source_id}: made-up bytes for tests, not a published document.\n"
    return line.encode("ascii") * (1024 // len(line) + 1)


def _written(path: Path, raw: bytes) -> dict:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def _copper(data_root: Path, entry: dict, thesis_entry: dict) -> Path:
    """Write a reused file and its copper acquisition record; rewrite the package and thesis entries to match."""
    copper = data_root / "sector-sources" / "copper"
    path = copper / thesis_entry["folder"] / thesis_entry["name"]
    sized = _written(path, document_bytes(entry["id"]))
    entry.update(sized)
    thesis_entry.update(sized)
    record = {"n": thesis_entry["attempt"], "approval_id": thesis_entry["approval_id"], "url": thesis_entry["url"],
              "kind": thesis_entry["kind"], "outcome": "complete", **sized,
              "retained": f"data/sector-sources/copper/{thesis_entry['folder']}/{thesis_entry['name']}"}
    if thesis_entry["origin"] == "get":
        record.update({"http_status": 200, "hash_kind": "complete_response",
                       "body_completed_at": thesis_entry["retrieved_at"]})
    else:
        record.update({"origin": "owner_download", "http_status": None, "hash_kind": "owner_file",
                       "recorded_at": thesis_entry["retrieved_at"]})
    write_json(copper / "acquisitions" / thesis_entry["approval_id"] / f"outcome-{thesis_entry['attempt']}.json",
               record)
    return path


def synthetic_package(root: Path, mode: str = "verified") -> tuple[Path, Path, Path]:
    """(research folder, data root, copper thesis file) below ``root``: see the module docstring."""
    if mode not in MODES:
        raise ValueError(f"unknown mode {mode!r}")
    root = Path(root)
    research, data_root = root / "research", root / "data"
    copper_thesis = root / "content" / "theses" / "copper" / "v1.json"
    research.mkdir(parents=True)
    for name in ("facts.json", "sources.json", "page.json"):
        shutil.copyfile(RESEARCH / name, research / name)
    for record in RESEARCH.glob("acquisition/*/outcome-*.json"):
        target = research / record.relative_to(RESEARCH)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(record, target)
    listing = read_json(research / "sources.json")
    thesis = {item["id"]: item for item in read_json(THESIS)["sources"]}
    reused, files = [], {}
    for entry in listing["sources"]:
        if "reused" in entry:
            thesis_entry = thesis[entry["reused"]["source"]]
            files[entry["id"]] = _copper(data_root, entry, thesis_entry)
            reused.append(thesis_entry)
            continue
        parts = [("file", entry, entry["attempt"])]
        if "cover" in entry:
            parts.append(("cover", entry["cover"], entry["cover"]["attempt"]))
        for part, holder, attempt in parts:
            sized = _written(root / holder["retained"], document_bytes(entry["id"], part))
            holder.update(sized)
            edit(research / "acquisition" / entry["approval_id"] / f"outcome-{attempt}.json",
                 lambda outcome: outcome.update(sized))
        files[entry["id"]] = root / entry["retained"]
    write_json(research / "sources.json", listing)
    write_json(copper_thesis, {"sources": reused})
    if mode in BROKEN:
        sid, how = BROKEN[mode]
        if how == "missing":
            files[sid].unlink()
        else:
            raw = bytearray(files[sid].read_bytes())
            raw[len(raw) // 2] ^= 1
            files[sid].write_bytes(bytes(raw))
    return research, data_root, copper_thesis
