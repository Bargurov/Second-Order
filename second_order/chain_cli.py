"""The general chain development command (python -m second_order chains pin ...), run in the working session only.

The assistant writes a general chain version v<N>.json as event-chain-0.3 with "pin": null; `pin` copies into it what
the version rests on (chain_pin.pin: the entry or register event, the fuels snapshot, the cited content words, the copper
records, the watched sources' entry ids and what each link shows beside its cited words; the pin refuses a version
written as another chain_version and checks the links against the content as held now), checks the whole chain as the
app would load it (its own files and pin, chain_schema, which reads no content), writes the version back (LF,
indent=1) and appends it to the chain's index with its SHA-256 and publication date. A version already in the index is
refused, so a published version never changes. Only the chain's folder under --content is written (the check runs on a
copy in a temporary folder, as event_chain_cli's does); the inbox, the snapshots and every other folder are only read.
The app never runs this; nothing here fetches or calls a model.
"""
import argparse
from datetime import date
from pathlib import Path
import shutil
import tempfile

from . import bis_snapshot, chain_schema, company_research_view, event_inbox, fuels_snapshots, fuels_sources
from . import thesis_schema, thesis_sources
from .chain_pin import ChainFolders, pin
from .event_chain_cli import METALS_DIR, RECORDS_DIR as COPPER_RECORDS_DIR, _json_bytes, _replace, _strict
from .event_chain_evidence import Folders
from .event_chain_schema import ID, INDEX, ChainRefused

RECORDS_DIR = thesis_sources.ROOT / "data" / "chains"  # The owner's general chain records; a pin never reads them.


def add_commands(commands: argparse._SubParsersAction) -> None:
    chains = commands.add_parser("chains", help="General event chains, in the working session: pin a written chain "
                                                "version on what it rests on and publish it in the chain's index")
    actions = chains.add_subparsers(dest="chains_action", required=True)
    pinning = actions.add_parser("pin", help='Fill v<N>.json\'s "pin": null from the local records and append it to '
                                             "the index; a version already in the index is refused")
    pinning.add_argument("--chain", required=True, help="The chain id (its folder under --content)")
    pinning.add_argument("--version", required=True, type=int, help="The version to pin: the next one after the index")
    pinning.add_argument("--published-on", required=True, type=date.fromisoformat, help="Publication date, YYYY-MM-DD")
    pinning.add_argument("--content", type=Path, default=chain_schema.CHAINS_DIR,
                         help="The general chains (content/chains); the only folder written")
    pinning.add_argument("--fuels-content", type=Path, default=fuels_sources.CONTENT_DIR,
                         help="The fuels sources record, drivers and transmission files (read)")
    pinning.add_argument("--snapshots", type=Path, default=fuels_snapshots.SNAPSHOTS_DIR,
                         help="The fuels price snapshots (read)")
    pinning.add_argument("--inbox", type=Path, default=event_inbox.INBOX_DIR,
                         help="The Event Inbox cache, its records and archives (read)")
    pinning.add_argument("--metals", type=Path, default=METALS_DIR,
                         help="The register and the metals mechanism list (read)")
    copper = pinning.add_argument_group("document-backed chains", "The copper records a register event, a stated "
                                                                  "link or a thesis element rests on (read)")
    copper.add_argument("--theses", type=Path, default=thesis_schema.THESES_DIR)
    copper.add_argument("--thesis-sources", type=Path, default=thesis_sources.SOURCES_DIR)
    copper.add_argument("--metals-sources", type=Path, default=None, help="Default: --thesis-sources, as the app")
    copper.add_argument("--research", type=Path, default=company_research_view.RESEARCH_DIR)
    copper.add_argument("--company-sources", type=Path, default=company_research_view.SOURCES_DIR)


def pin_version(chain_id: str, number: int, published_on: date, folders: ChainFolders) -> dict:
    """Pin and publish version ``number`` of ``chain_id``; returns {"chain", "version", "sha256"}. Raises ChainRefused
    (422) and writes nothing when the version is not the next one, its file is not an unpinned version of this chain,
    what it rests on cannot be pinned (its links against the content included), or the chain with the pinned version
    would not load from its own files."""
    if not ID.fullmatch(chain_id):
        raise ChainRefused(422, f"--chain: {chain_id!r} is not a lowercase chain id")
    folder = Path(folders.content) / chain_id
    index_path = folder / INDEX
    if index_path.exists():
        index = _strict(index_path, f"{chain_id}/{INDEX}")
        if not (isinstance(index, dict) and index.get("index_version") == chain_schema.INDEX_VERSION
                and index.get("id") == chain_id and isinstance(index.get("versions"), list)):
            raise ChainRefused(422, f"{chain_id}/{INDEX}: not the index of this chain")
    else:
        index = {"index_version": chain_schema.INDEX_VERSION, "id": chain_id, "versions": []}
    if any(isinstance(entry, dict) and entry.get("version") == number for entry in index["versions"]):
        raise ChainRefused(422, f"{chain_id}: version {number} is already in the index; a published version never "
                                "changes, so write the next version")
    expected = len(index["versions"]) + 1
    if number != expected:
        raise ChainRefused(422, f"{chain_id}: the next version is {expected}, not {number}")
    name = f"v{number}.json"
    written = _strict(folder / name, f"{chain_id}/{name}")
    if not (isinstance(written, dict) and written.get("id") == chain_id and written.get("version") == number):
        raise ChainRefused(422, f"{chain_id}/{name}: not version {number} of this chain")
    if "pin" not in written or written["pin"] is not None:
        raise ChainRefused(422, f'{chain_id}/{name}: expected "pin": null, to be pinned')

    pinned = {**written, "pin": pin(written, folders)}
    sha256 = bis_snapshot.sha256(bis_snapshot.canonical(pinned))
    entry = {"version": number, "file": name, "sha256": sha256, "published_on": published_on.isoformat()}
    published = {**index, "versions": [*index["versions"], entry]}
    files = {name: _json_bytes(pinned), INDEX: _json_bytes(published)}

    with tempfile.TemporaryDirectory(prefix="second-order-chain-pin-") as tmp:
        trial = Path(tmp) / chain_id
        shutil.copytree(folder, trial)
        for file_name, data in files.items():
            (trial / file_name).write_bytes(data)
        # The whole chain as the app loads it, with the new version, before anything is written.
        _, refused = chain_schema.load_chains(Path(tmp))
        if chain_id in refused:
            raise ChainRefused(422, f"the pinned version would not load: {refused[chain_id]}")
    _replace(folder / name, files[name])
    _replace(index_path, files[INDEX])
    return {"chain": chain_id, "version": number, "sha256": sha256}


def run(args: argparse.Namespace) -> dict:
    copper = Folders(theses=args.theses, thesis_sources=args.thesis_sources, metals=args.metals,
                     metals_sources=args.metals_sources or args.thesis_sources, research=args.research,
                     company_sources=args.company_sources, records=COPPER_RECORDS_DIR)
    folders = ChainFolders(content=args.content, fuels_content=args.fuels_content, snapshots=args.snapshots,
                           metals=args.metals, inbox=args.inbox, records=RECORDS_DIR, copper=copper)
    return pin_version(args.chain, args.version, args.published_on, folders)
