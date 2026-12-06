"""The review server of the Hormuz link-card browser check (frontend/tests/browser/hormuz-review-check.mjs), and its
helpers. Not a test module; nothing here writes the committed tree or data/.

serve --root R --port P: copies the committed UNCTAD Hormuz cards (content/link-cards/unctad-hormuz-2026-03-10) into
R/link-cards, creates SYNTHETIC accounts in R/accounts/accounts.db (the administrator "admin", a second administrator
"admin-b" and the user "reader-a", with synthetic test passwords), writes R/records/owner.json naming "admin" with the
synthetic public name "Synthetic Reviewer", and serves the administrator and client builds (frontend/dist and
frontend/dist-client) over those folders, in accounts mode.
publish-next --root R --card ID: publishes the card's next version below R/link-cards, as the assistant would (a copy
of the latest version with a revised falsifier, listed in the index by its SHA-256).
export --root R --out PATH: the export of the decisions saved below R/records (hormuz_reviews.export_bytes).
"""
import argparse
import copy
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from second_order import accounts, hormuz_cards as hc, hormuz_reviews as hr  # noqa: E402

ANCHOR = "unctad-hormuz-2026-03-10"
PASSWORDS = {"admin": "synthetic-admin-pass", "admin-b": "synthetic-admin-b-pass", "reader-a": "synthetic-reader-a"}
PUBLIC_NAME = "Synthetic Reviewer"
REVISED = ("The claim would not hold if the region's fertilizer shipments keep their usual tonnage through the "
           "disruption; this revision is a synthetic test revision.")


def serve(root: Path, port: int) -> None:
    import uvicorn
    from second_order.api import create_app
    shutil.copytree(hc.LINK_CARDS_DIR / ANCHOR, root / "link-cards" / ANCHOR)
    store = root / "accounts" / "accounts.db"
    accounts.create_store(store)
    opened = accounts.Accounts.open(store)
    ids = {name: accounts.create_user(opened, name, f"{name} (synthetic)", "user" if name == "reader-a" else "admin",
                                      password, "browser-check-setup")["user_id"]
           for name, password in PASSWORDS.items()}
    (root / "records").mkdir(parents=True)
    (root / "records" / hr.OWNER_FILE).write_text(json.dumps({"user_id": ids["admin"], "public_name": PUBLIC_NAME}),
                                                  encoding="utf-8")
    app = create_app(root / "prepared", ROOT / "frontend" / "dist", root / "drafts", root / "reviews", root / "intake",
                     root / "attempts", inbox=root / "inbox", triage=root / "triage", links=root / "links",
                     market=root / "market", related_records=root / "related", snapshot_index=root / "bis-index",
                     event_chain_records=root / "event-chains", research_notes_dir=root / "research-notes",
                     accounts=store, client_static=ROOT / "frontend" / "dist-client",
                     link_cards_dir=root / "link-cards", link_card_records=root / "records")
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")


def publish_next(root: Path, card_id: str) -> None:
    folder = root / "link-cards" / ANCHOR
    index = json.loads((folder / hc.INDEX_FILE).read_text(encoding="utf-8"))
    entry = next(item for item in index["cards"] if item["id"] == card_id)
    latest = json.loads((folder / entry["versions"][-1]["file"]).read_text(encoding="utf-8"))
    raw = copy.deepcopy(latest) | {"version": latest["version"] + 1, "previous_version": latest["version"],
                                   "falsifier": REVISED}
    name = f"{card_id}/v{raw['version']}.json"
    (folder / name).write_text(json.dumps(raw, indent=2), encoding="utf-8")
    entry["versions"].append({"version": raw["version"], "file": name, "sha256": hc.card_sha256(raw)})
    (folder / hc.INDEX_FILE).write_text(json.dumps(index, indent=2), encoding="utf-8")
    hc.load_report(folder)  # The published version passes the validator, or this helper fails.


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    serving = commands.add_parser("serve")
    serving.add_argument("--port", type=int, required=True)
    publishing = commands.add_parser("publish-next")
    publishing.add_argument("--card", required=True)
    exporting = commands.add_parser("export")
    exporting.add_argument("--out", type=Path, required=True)
    for command in (serving, publishing, exporting):
        command.add_argument("--root", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "serve":
        serve(args.root, args.port)
    elif args.command == "publish-next":
        publish_next(args.root, args.card)
    else:
        args.out.write_bytes(hr.export_bytes(args.root / "link-cards", args.root / "records", ANCHOR, None))


if __name__ == "__main__":
    main()
