"""The review server of the link-card browser check (frontend/tests/browser/link-card-review-check.mjs), and its
helpers. Not a test module; nothing here writes the committed tree or data/.

serve --root R --port P: copies the committed UNCTAD Hormuz cards (content/link-cards/unctad-hormuz-2026-03-10) into
R/link-cards, writes beside them a SYNTHETIC report whose one card's path rests on text alone (a passage, and a step
left open; its one figure, which the validator requires, is a company's sales that only an exposure cites), checked by
the validator, creates SYNTHETIC accounts in R/accounts/accounts.db (the administrator "admin", a second administrator
"admin-b", a third administrator "admin-c" shown as "admin (TEST, opening check)", a name long enough to wrap the
operator bar on a phone, and the user "reader-a", with synthetic test passwords), writes R/records/owner.json naming "admin" with the
synthetic public name "Synthetic Reviewer", and serves the administrator and client builds (frontend/dist and
frontend/dist-client) over those folders, in accounts mode.
publish-next --root R --card ID [--deny-chain]: publishes the card's next version below R/link-cards, as the assistant
would (a copy of the latest version with a revised falsifier, listed in the index by its SHA-256); with --deny-chain its
first two steps also deny the link while keeping the words they join (SYNTHETIC sentences, for the drawn-chain check).
export --root R --out PATH: the export of the decisions saved below R/records (link_card_reviews.export_bytes).
"""
import argparse
import copy
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from second_order import accounts, link_cards as lc, link_card_reviews as lcr  # noqa: E402
from test_link_cards import ANCHOR as TEST_ANCHOR, FILING, SOURCE, card, exposure, reported, write_folder  # noqa: E402

ANCHOR = "unctad-hormuz-2026-03-10"
PASSWORDS = {"admin": "synthetic-admin-pass", "admin-b": "synthetic-admin-b-pass", "admin-c": "synthetic-admin-c-pass",
             "reader-a": "synthetic-reader-a"}
# The display name of the activation's opening check, long enough to put Sign out on a line of its own at 375 px.
DISPLAY = {"admin-c": "admin (TEST, opening check)"}
PUBLIC_NAME = "Synthetic Reviewer"
TEXT_ANCHOR = "test-text-report-2026-03-10"
TEXT_CARD = "card-test-text-only"


def text_only_card() -> dict:
    """A SYNTHETIC card whose path rests on text only: one passage on its first step, its second step left open; its
    one figure is a company's sales, cited by an exposure and by no step, so nothing in it can be charted."""
    return card(
        id=TEXT_CARD, title="Synthetic: a link the sources state in words",
        anchor={"id": TEXT_ANCHOR, "kind": "report"},
        claim="If shipping through the strait stays disrupted, supply of the example product may be affected.",
        path=[{"id": "card-test-step-input", "step": "The example product is made from a feedstock shipped by sea.",
               "evidence": ["card-test-passage"]},
              {"id": "card-test-step-route", "step": "Its cargoes can pass the strait; the share that does is open.",
               "evidence": []}],
        figures=[reported("card-test-company-sales", "800", unit="US$ million", label="Example Producer net sales",
                          period="Fiscal year 2025", scope="Example Producer Inc., all segments", source=FILING)],
        passages=[{"id": "card-test-passage",
                   "states": "The agency's report states that the example product is made from a feedstock shipped "
                             "by sea.",
                   "source": dict(SOURCE)}],
        exposures=[exposure("card-test-sector", "sector", "Buyers of the example product", "user", "may lose",
                            evidence=["card-test-passage"]),
                   exposure("card-test-company", "company", "Example Producer Inc.", "producer_elsewhere", "may gain",
                            evidence=["card-test-company-sales"])],
        open_questions=[{"id": "card-test-question-route",
                         "question": "What share of the example product's cargoes passes the strait? The agency's "
                                     "report does not say.",
                         "about": ["card-test-step-route"]},
                        {"id": "card-test-question-company",
                         "question": "How much of Example Producer's sales would a disruption reach? Its filing does "
                                     "not say.",
                         "about": ["card-test-company"]}])


DENIED_STEPS = ("Natural gas is not the feedstock for ammonia in this synthetic test revision.",
                "Ammonia is not used to make urea in this synthetic test revision.")
REVISED = ("The claim would not hold if the region's fertilizer shipments keep their usual tonnage through the "
           "disruption; this revision is a synthetic test revision.")


def serve(root: Path, port: int) -> None:
    import uvicorn
    from second_order.api import create_app
    shutil.copytree(lc.LINK_CARDS_DIR / ANCHOR, root / "link-cards" / ANCHOR)
    text_folder = root / "link-cards" / TEXT_ANCHOR
    text_folder.mkdir()
    write_folder(text_folder, [text_only_card()], anchor=dict(TEST_ANCHOR, id=TEXT_ANCHOR,
                                                              title="Synthetic report with text evidence only"))
    lc.load_report(text_folder)  # The synthetic card passes the validator, or the server does not start.
    store = root / "accounts" / "accounts.db"
    accounts.create_store(store)
    opened = accounts.Accounts.open(store)
    ids = {name: accounts.create_user(opened, name, DISPLAY.get(name, f"{name} (synthetic)"),
                                      "user" if name == "reader-a" else "admin",
                                      password, "browser-check-setup")["user_id"]
           for name, password in PASSWORDS.items()}
    (root / "records").mkdir(parents=True)
    (root / "records" / lcr.OWNER_FILE).write_text(json.dumps({"user_id": ids["admin"], "public_name": PUBLIC_NAME}),
                                                  encoding="utf-8")
    app = create_app(root / "prepared", ROOT / "frontend" / "dist", root / "drafts", root / "reviews", root / "intake",
                     root / "attempts", inbox=root / "inbox", triage=root / "triage", links=root / "links",
                     market=root / "market", related_records=root / "related", snapshot_index=root / "bis-index",
                     event_chain_records=root / "event-chains", research_notes_dir=root / "research-notes",
                     accounts=store, client_static=ROOT / "frontend" / "dist-client",
                     link_cards_dir=root / "link-cards", link_card_records=root / "records")
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")


def publish_next(root: Path, card_id: str, deny_chain: bool = False) -> None:
    folder = root / "link-cards" / ANCHOR
    index = json.loads((folder / lc.INDEX_FILE).read_text(encoding="utf-8"))
    entry = next(item for item in index["cards"] if item["id"] == card_id)
    latest = json.loads((folder / entry["versions"][-1]["file"]).read_text(encoding="utf-8"))
    raw = copy.deepcopy(latest) | {"version": latest["version"] + 1, "previous_version": latest["version"],
                                   "falsifier": REVISED}
    if deny_chain:
        for step, text in zip(raw["path"], DENIED_STEPS):
            step["step"] = text
    name = f"{card_id}/v{raw['version']}.json"
    (folder / name).write_text(json.dumps(raw, indent=2), encoding="utf-8")
    entry["versions"].append({"version": raw["version"], "file": name, "sha256": lc.card_sha256(raw)})
    (folder / lc.INDEX_FILE).write_text(json.dumps(index, indent=2), encoding="utf-8")
    lc.load_report(folder)  # The published version passes the validator, or this helper fails.


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    serving = commands.add_parser("serve")
    serving.add_argument("--port", type=int, required=True)
    publishing = commands.add_parser("publish-next")
    publishing.add_argument("--card", required=True)
    publishing.add_argument("--deny-chain", action="store_true")
    exporting = commands.add_parser("export")
    exporting.add_argument("--out", type=Path, required=True)
    for command in (serving, publishing, exporting):
        command.add_argument("--root", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "serve":
        serve(args.root, args.port)
    elif args.command == "publish-next":
        publish_next(args.root, args.card, args.deny_chain)
    else:
        args.out.write_bytes(lcr.export_bytes(args.root / "link-cards", args.root / "records", ANCHOR, None))


if __name__ == "__main__":
    main()
