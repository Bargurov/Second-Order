"""SYNTHETIC chain content for the general-chain tests: drivers and transmission files in the fuels mechanism format,
the metals mechanism list of event_chain_fakes, and the links of a valid fuels chain and a valid metals chain on them.
Every title, line and text here is made up; nothing stands for committed or real content.

The world (write_world): an Event Inbox filled from simulated feeds, whose EIA feed holds the entry the fuels chain
starts from (INBOX_ITEM) and one other; one synthetic fuels snapshot (A); the synthetic mechanism files beside the
committed fuels sources record (read as it is, as fuels_fakes.write_world does); an empty records folder; and the
synthetic copper world of event_chain_fakes, whose register the metals chain starts from."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
for _path in (HERE.parent, HERE):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))
import event_chain_fakes  # noqa: E402
from second_order import fuels_mechanisms, fuels_sources  # noqa: E402
from second_order.chain_pin import ChainFolders  # noqa: E402
from second_order.chain_refs import Refs  # noqa: E402
from second_order.inbox_archive import entry_id  # noqa: E402

WORLD_TITLE = "Simulated: refineries run at high rates"
WORLD_EXCERPT = "Simulated excerpt: refinery runs stayed high while product stocks rose over the week."
WORLD_LINK = "https://www.eia.gov/todayinenergy/detail.php?id=90001"
OTHER_TITLE = "Simulated: natural gas storage rose"
OTHER_EXCERPT = "Simulated excerpt: storage injections continued at a steady pace."
OTHER_LINK = "https://www.eia.gov/todayinenergy/detail.php?id=90002"
WORLD_SEEN = datetime(2026, 10, 25, 9, 32, 20, tzinfo=timezone.utc)  # When the world's inbox was first refreshed.
INBOX_ITEM = "inbox:" + entry_id("eia-todayinenergy", WORLD_LINK)  # The EIA feed has no guid: its link is its identity.
EFFECT_TEXT = ("Simulated carriers that index surcharges to published fuel prices can pass much of a fuel cost on to "
               "shippers; simulated carriers on fixed rates absorb more of it. Simulated freight rates also depend "
               "on demand.")
CARGO_CLAIM = "Simulated carriers that index surcharges to published fuel prices can pass much of a fuel cost on to shippers"
FIXED_CLAIM = "simulated carriers on fixed rates absorb more of it"
FLIPS = ["Simulated: freight demand is weak, so carriers absorb fuel costs.",
         "Simulated: contracts fix rates without a fuel clause.",
         "Simulated: freight demand surges, so rates move on their own."]


def _driver(ident: str) -> dict:
    return {"id": ident, "title": f"Simulated: the {ident.replace('_', ' ')} driver",
            "mechanism": f"Simulated mechanism text for the {ident.replace('_', ' ')} driver.",
            "acts_on": "crude",
            "direction": [f"Simulated: when {ident.replace('_', ' ')} is tight, the effect tends to widen.",
                          f"Simulated: when {ident.replace('_', ' ')} is ample, the effect tends to narrow."],
            "changes_when": [f"Simulated: the {ident.replace('_', ' ')} condition reverses."],
            "watch": [f"Simulated: the {ident.replace('_', ' ')} indicator."], "sources": []}


def _channel(ident: str) -> dict:
    name = ident.replace("_", " ")
    return {"id": ident, "sector": f"Simulated: {name}", "trigger": "Simulated: a fuel cost move",
            "chain": ["Simulated fuel cost", "Simulated pass-through", "Simulated margin"], "effect": "mixed",
            "effect_text": EFFECT_TEXT if ident == "shipping_logistics" else f"Simulated effect text for {name}.",
            "second_order": [f"Simulated: sustained {name} margins can change behavior.",
                             f"Simulated: a second {name} response can follow."],
            "flips_when": list(FLIPS) if ident == "shipping_logistics" else [f"Simulated: {name} flips."],
            "lag": "Simulated: weeks to quarters.", "lag_sourced": False, "sources": []}


def _file(kind: str, items: list[dict]) -> dict:
    return {"mechanisms_version": fuels_mechanisms.MECHANISMS_VERSION, "kind": kind, "prepared_on": "2026-11-06",
            "author": "Claude (AI-drafted)", "review": {"state": "unreviewed", "reviewed_on": None}, "items": items}


def write_mechanism_files(content: Path) -> None:
    """Write SYNTHETIC drivers.json and transmission.json into the folder ``content``."""
    content = Path(content)
    content.mkdir(parents=True, exist_ok=True)
    for name, value in ((fuels_mechanisms.DRIVERS_FILE,
                         _file("drivers", [_driver(i) for i in fuels_mechanisms.DRIVER_IDS])),
                        (fuels_mechanisms.TRANSMISSION_FILE,
                         _file("transmission", [_channel(i) for i in fuels_mechanisms.SECTOR_IDS]))):
        (content / name).write_bytes((json.dumps(value, indent=1) + "\n").encode("utf-8"))
    # The files must load as the committed ones do.
    fuels_mechanisms.load_drivers(content)
    fuels_mechanisms.load_transmission(content)


def edit_content(content: Path, name: str, ident: str, field: str, number: int | None, text: str) -> None:
    """Change line ``number`` of ``field`` (the whole field when ``number`` is None) in the item ``ident`` of the
    SYNTHETIC drivers.json or transmission.json in the folder ``content``, and write the file back with LF. Refuses
    (ValueError) an edit that changes nothing, or one after which either file no longer loads as fuels content."""
    path = Path(content) / name
    value = json.loads(path.read_bytes().decode("utf-8"))
    item = next(item for item in value["items"] if item["id"] == ident)
    holder, key = (item, field) if number is None else (item[field], number)
    if holder[key] == text:
        raise ValueError(f"{ident}.{field} already holds {text!r}")
    holder[key] = text
    path.write_bytes((json.dumps(value, indent=1) + "\n").encode("utf-8"))
    if fuels_mechanisms.load_drivers(content) is None or fuels_mechanisms.load_transmission(content) is None:
        raise ValueError("the mechanism files no longer load as fuels content")


def refs_for(root: Path) -> Refs:
    """Refs over SYNTHETIC fuels files (root/fuels-content) and the synthetic metals mechanism list (root/metals)."""
    root = Path(root)
    write_mechanism_files(root / "fuels-content")
    event_chain_fakes.write_mechanisms(root / "metals")
    return Refs(root / "fuels-content", root / "metals")


def fuels_links() -> list[dict]:
    refining, season = _driver("refining"), _driver("seasonality")
    channel = _channel("refiners_energy")
    return [
        {"id": "event", "kind": "event", "ref": INBOX_ITEM, "label": "The agency's note on refinery runs"},
        {"id": "basket", "kind": "computed", "source": "fuels", "label": "Crude, products and the crack",
         "text": "Brent is at {brent}, {brent_change}; the basket is at {basket} and the crack is {crack}."},
        {"id": "split", "kind": "computed", "source": "fuels", "label": "The split of the basket's change",
         "text": "Over the month {month_split}."},
        {"id": "run-rates", "kind": "mechanism", "role": "main", "ref": "drivers:refining",
         "line": refining["direction"][0], "bears_on": ["cargo-owners", "fixed-carriers"],
         "assumes": ["Assumes product stocks stay ample."]},
        {"id": "capacity", "kind": "mechanism", "role": "offsetting", "ref": "transmission:refiners_energy",
         "line": channel["second_order"][0], "bears_on": ["cargo-owners"],
         "assumes": ["Assumes capacity is free to respond."]},
        {"id": "season", "kind": "mechanism", "role": "alternative", "ref": "drivers:seasonality",
         "line": season["direction"][0], "bears_on": ["basket", "split"], "assumes": []},
        {"id": "cargo-owners", "kind": "exposure", "of": "sector", "name": "Cargo owners paying fuel surcharges",
         "claim": {"ref": "transmission:shipping_logistics", "text": CARGO_CLAIM},
         "conditions": [FLIPS[0]], "assumes": []},
        {"id": "fixed-carriers", "kind": "exposure", "of": "sector", "name": "Carriers on fixed rates",
         "claim": {"ref": "transmission:shipping_logistics", "text": FIXED_CLAIM},
         "conditions": [FLIPS[1]], "assumes": []},
        {"id": "producers", "kind": "not_held", "for": None,
         "text": "Not held: oil producers, whom the channel also covers, are not judged in this chain."},
    ]


def metals_links() -> list[dict]:
    passages = [event_chain_fakes.SECOND, event_chain_fakes.THIRD]
    return [
        {"id": "event", "kind": "event", "ref": event_chain_fakes.EVENT, "label": "The producer reports its sales"},
        {"id": "halt", "kind": "stated", "passage": passages[0], "label": "One pit was halted by a release"},
        {"id": "ramp", "kind": "stated", "passage": passages[1], "label": "The company names a capacity timing"},
        {"id": "restart", "kind": "mechanism", "role": "main", "ref": "metals:restart-takes-time", "line": None,
         "bears_on": ["mine-supply", "company"], "assumes": ["Assumes the restart runs in stages."]},
        {"id": "stocks", "kind": "mechanism", "role": "offsetting", "ref": "metals:thin-stocks", "line": None,
         "bears_on": ["mine-supply"], "assumes": []},
        {"id": "mine-supply", "kind": "exposure", "of": "thesis_element", "name": "The reason on mine supply",
         "claim": {"kind": "reason", "id": "mine-supply-slow"}, "conditions": [], "assumes": []},
        {"id": "company", "kind": "exposure", "of": "company", "name": "The company's operating status",
         "claim": {"link": "halt"}, "conditions": [], "assumes": []},
        {"id": "no-prices", "kind": "not_held", "for": None,
         "text": "Not held: no computed link, as no monthly copper price is retained."},
        {"id": "no-output", "kind": "not_held", "for": "ramp",
         "text": "No retained source states the reported output after the restart."},
    ]


def write_chain(content: Path, chain_id: str, versions: list[dict], published: list[str]) -> None:
    """Write ``content/chains/<chain_id>/`` index.json and v1.json … vN.json (event-chain-index-0.2)."""
    folder = Path(content) / "chains" / chain_id
    entries = []
    for number, (version, day) in enumerate(zip(versions, published, strict=True), start=1):
        event_chain_fakes._write(folder / f"v{number}.json", version)
        entries.append({"version": number, "file": f"v{number}.json",
                        "sha256": hashlib.sha256(event_chain_fakes._canonical(version)).hexdigest(),
                        "published_on": day})
    event_chain_fakes._write(folder / "index.json",
                             {"index_version": "event-chain-index-0.2", "id": chain_id, "versions": entries})


def world_feeds(excerpt: str = WORLD_EXCERPT, listed: bool = True) -> dict:
    """SYNTHETIC answers for one inbox refresh: the EIA feed holds the world's entry (with ``excerpt``, left out when
    not ``listed``) and the other entry; every other feed is empty."""
    from market_fakes import inbox_feeds
    from test_event_inbox import EIA, eia_item, eia_rss
    answers = inbox_feeds()
    entries = ([eia_item(1, WORLD_TITLE, WORLD_LINK, description=excerpt)] if listed else []) + \
        [eia_item(2, OTHER_TITLE, OTHER_LINK, description=OTHER_EXCERPT)]
    answers[EIA] = [(200, eia_rss(entries))]
    return answers


def write_world(root: Path) -> ChainFolders:
    """Write the world below ``root`` (see the module docstring) and return its folders. The general chains folder
    (root/content/chains, so write_chain(root / "content", ...) fills it) and the records folder start empty."""
    import fuels_fakes
    from market_fakes import Clock, fill_inbox
    root = Path(root)
    copper = event_chain_fakes.write_world(root / "copper")
    fuels_content = root / "fuels-content"
    write_mechanism_files(fuels_content)
    shutil.copyfile(fuels_sources.CONTENT_DIR / fuels_sources.SOURCES_FILE, fuels_content / fuels_sources.SOURCES_FILE)
    snapshots = root / "fuels-snapshots"
    fuels_fakes.write_snapshot(snapshots)
    inbox = root / "event-inbox"
    fill_inbox(inbox, world_feeds(), Clock(WORLD_SEEN))
    records = root / "chain-records"
    records.mkdir()
    return ChainFolders(content=root / "content" / "chains", fuels_content=fuels_content, snapshots=snapshots,
                        metals=copper.metals, inbox=inbox, records=records, copper=copper)
