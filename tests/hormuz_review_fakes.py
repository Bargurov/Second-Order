"""SYNTHETIC Hormuz link cards, owner file and accounts for the review tests and the review browser check.

Not a test module. Everything is written below a temporary folder: one anchor folder in the layout of
content/link-cards (index.json and <card id>/v<n>.json) with two synthetic cards, a hypothesis (may_be_affected) and a
sourced card (affected, with direct evidence on every step), and the records folder with an owner file naming a
synthetic account and a synthetic public name. No value here is the owner's.
"""
import copy
import json
from datetime import datetime, timezone
from pathlib import Path

from second_order import hormuz_cards as hc
from test_hormuz_cards import ANCHOR, ANCHOR_ID, TRANSMISSION, card, write_folder

HYPOTHESIS = "hormuz-test-hypothesis"
SOURCED = "hormuz-test-sourced"
OWNER = {"user_id": "u-synthetic-owner", "public_name": "Synthetic Reviewer"}
OWNER_ACCOUNT = {"user_id": "u-synthetic-owner", "username": "synthetic-owner"}
FIXED = datetime(2026, 12, 6, 9, 0, tzinfo=timezone.utc)
REVISED = "The claim would not hold if cargoes keep arriving on their usual schedule, as the revision states."


def hypothesis_card() -> dict:
    return card(id=HYPOTHESIS, title="Hormuz: a synthetic hypothesis card")


def sourced_card() -> dict:
    return card(id=SOURCED, title="Hormuz: a synthetic sourced card", effect_state="affected")


def write_world(root: Path) -> tuple[Path, Path]:
    """(content, records): content/<anchor>/ with both synthetic cards at version 1, and records/ with the owner file."""
    content, records = root / "content", root / "records"
    folder = content / ANCHOR_ID
    folder.mkdir(parents=True)
    write_folder(folder, [hypothesis_card(), sourced_card()])
    write_owner(records)
    return content, records


def write_owner(records: Path, **over) -> Path:
    records.mkdir(parents=True, exist_ok=True)
    path = records / "owner.json"
    path.write_text(json.dumps(OWNER | over, indent=2), encoding="utf-8")
    return path


def publish_next(content: Path, card_id: str) -> dict:
    """Publish the next version of one card, as the assistant would: a copy of the latest version with a revised
    falsifier, listed in the index by its SHA-256. Returns the new card."""
    folder = content / ANCHOR_ID
    index = json.loads((folder / hc.INDEX_FILE).read_text(encoding="utf-8"))
    entry = next(item for item in index["cards"] if item["id"] == card_id)
    latest = json.loads((folder / entry["versions"][-1]["file"]).read_text(encoding="utf-8"))
    raw = copy.deepcopy(latest) | {"version": latest["version"] + 1, "previous_version": latest["version"],
                                   "falsifier": REVISED}
    name = f"{card_id}/v{raw['version']}.json"
    (folder / name).write_text(json.dumps(raw, indent=2), encoding="utf-8")
    entry["versions"].append({"version": raw["version"], "file": name, "sha256": hc.card_sha256(raw)})
    (folder / hc.INDEX_FILE).write_text(json.dumps(index, indent=2), encoding="utf-8")
    return raw


__all__ = ["ANCHOR", "ANCHOR_ID", "TRANSMISSION", "HYPOTHESIS", "SOURCED", "OWNER", "OWNER_ACCOUNT", "FIXED",
           "write_world", "write_owner", "publish_next", "hypothesis_card", "sourced_card"]
