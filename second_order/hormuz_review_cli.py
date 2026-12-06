"""`python -m second_order link-cards export-reviews --anchor <anchor id> [--out PATH]`: every saved decision of one
report's Hormuz link cards, as public JSON (hormuz_reviews.export).

The export has no filter: it always holds every decision of the report, across all its cards and revisions, rejections
and superseded decisions included. When the history cannot be read in full, it fails and writes nothing. The same
history gives the same bytes, written as they are: to standard output, or with --out to the file (replaced only after
the whole export succeeded). The owner reviews and commits the file; this command never does.
"""
import json
import os
import sys
from pathlib import Path

from . import hormuz_cards, hormuz_reviews

CONTENT_DIR = hormuz_cards.LINK_CARDS_DIR
RECORDS_DIR = hormuz_reviews.RECORDS_DIR
TRANSMISSION = None  # The committed fuels transmission file's ids, read by hormuz_cards.


def add_commands(commands) -> None:
    cards = commands.add_parser("link-cards", help="The owner's review decisions on Hormuz link cards (local only)")
    actions = cards.add_subparsers(dest="link_cards_action", required=True)
    export = actions.add_parser("export-reviews",
                                help="Print every saved decision of one report as public JSON: all cards, revisions, "
                                     "rejections and superseded decisions, under the owner's public reviewer name and "
                                     "without account details. Fails when the history cannot be read in full")
    export.add_argument("--anchor", required=True, help="The report's anchor id, for example unctad-hormuz-2026-03-10")
    export.add_argument("--out", type=Path, default=None,
                        help="Write the exact bytes to this file instead of standard output (a shell redirect may "
                             "re-encode them, as Windows PowerShell does)")


def _write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.tmp-{os.getpid()}")
    try:
        temporary.write_bytes(data)
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def run(args, *, content: Path | None = None, records: Path | None = None, transmission=None, stdout=None) -> int:
    """0 with the export written, or 1 with "Failed: ..." on standard error and nothing written."""
    out = stdout if stdout is not None else sys.stdout.buffer
    try:
        data = hormuz_reviews.export_bytes(content or CONTENT_DIR, records or RECORDS_DIR, args.anchor,
                                           transmission if transmission is not None else TRANSMISSION)
        if args.out is None:
            out.write(data)
            out.flush()
        else:
            _write(args.out, data)
            count = json.loads(data)["decision_count"]
            out.write(f"Wrote {count} decisions of {args.anchor} to {args.out} "
                      f"(SHA-256 {hormuz_reviews.bis_snapshot.sha256(data)})\n".encode("utf-8"))
    except hormuz_reviews.ReviewRefused as exc:
        print(f"Failed: {exc.message}", file=sys.stderr)
        return 1
    except Exception as exc:  # A transmission file or an output path that cannot be used: nothing is written.
        print(f"Failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    return 0
