"""Stored analogue-core reports: one file per report id, written once, verified whenever it is read.

A report is stored as `<folder>/<report_id>.json` (UTF-8, LF). The id is the report's own SHA-256, so a stored file
can be checked by recomputing it. A stored report is never rewritten; a report built from older inputs, an older
method or an older engine is kept and labelled "earlier" against the current report.
"""
from datetime import date
import json
import os
from pathlib import Path
import tempfile

from second_order.analogue_core_contract import CoreRefused
from second_order.analogue_core_method import canonical_sha256


def _id_of(report: dict) -> str:
    """The id a report must carry: the SHA-256 of the report without its `report_id`."""
    return canonical_sha256({key: value for key, value in report.items() if key != "report_id"})


def _checked_id(report, where: str) -> str:
    if not isinstance(report, dict) or not isinstance(report.get("report_id"), str):
        raise CoreRefused(f"{where}: not a report with a report_id", 500)
    if _id_of(report) != report["report_id"]:
        raise CoreRefused(f"{where}: the content does not hash to its report_id", 500)
    return report["report_id"]


def store(report: dict, folder: Path) -> dict:
    """Write the report to `<folder>/<report_id>.json` through a temporary file and an atomic rename. An id already
    stored is left alone (bytes and modification time untouched)."""
    report_id = _checked_id(report, "report to store")
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / (report_id + ".json")
    if path.exists():
        return {"created": False, "report_id": report_id}
    text = json.dumps(report, sort_keys=True, indent=2, ensure_ascii=False) + "\n"
    handle, temporary = tempfile.mkstemp(dir=folder, prefix=".tmp-", suffix=".part")
    try:
        with os.fdopen(handle, "wb") as out:
            out.write(text.encode("utf-8"))
        os.replace(temporary, path)
    except BaseException:
        if os.path.exists(temporary):
            os.unlink(temporary)
        raise
    return {"created": True, "report_id": report_id}


def _read(path: Path) -> dict:
    try:
        report = json.loads(path.read_bytes().decode("utf-8"))
    except (OSError, ValueError) as error:
        raise CoreRefused(f"{path.name}: cannot be read as a stored report ({error})", 500) from error
    if _checked_id(report, path.name) != path.stem:
        raise CoreRefused(f"{path.name}: the file name is not the report's report_id", 500)
    return report


def _digests(value, path: str = "") -> dict:
    """Every `digest` value found at any depth, keyed by where it sits."""
    found = {}
    if isinstance(value, dict):
        for key, item in value.items():
            where = f"{path}/{key}"
            if key == "digest":
                found[where] = item
            else:
                found.update(_digests(item, where))
    elif isinstance(value, list):
        for index, item in enumerate(value):
            found.update(_digests(item, f"{path}/{index}"))
    return found


def _standing(report: dict, current: dict) -> str:
    same = (report.get("method", {}).get("sha256") == current.get("method", {}).get("sha256")
            and report.get("engine") == current.get("engine")
            and _digests(report.get("inputs")) == _digests(current.get("inputs")))
    return "current" if same else "earlier"


def stored_for(method_id: str, target: date, folder: Path, current: dict) -> list:
    """The stored reports of `method_id` for the target period, each labelled "current" or "earlier" against
    `current` (method SHA-256, engine or any input digest differs). A report without a target (the withheld
    `data_restricted` one) is never matched. A file that fails its id check refuses the whole read."""
    folder = Path(folder)
    if not folder.is_dir():
        return []
    found = []
    for path in sorted(folder.glob("*.json")):
        report = _read(path)
        if report.get("method", {}).get("method_id") != method_id:
            continue
        if report.get("target", {}).get("period") != target.isoformat():
            continue
        found.append({"report_id": report["report_id"], "standing": _standing(report, current), "report": report})
    return found
