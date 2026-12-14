"""SYNTHETIC helpers for the mechanism graph tests: a temporary repo that holds copies of the committed Hormuz link
cards, their index and the fuels transmission file, and a minimal made-up projection that pins them.
Nothing here is a real projection; the titles and ids of the projection are SYNTHETIC. ``bind_edges`` and
``edge_records`` run the binding rules on any projection, the committed one included."""
import json
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from second_order.mechanism_graph import canonical_sha  # noqa: E402

CARDS = "content/link-cards/unctad-hormuz-2026-03-10"
TRANSMISSION = "content/fuels/transmission.json"
ITEM = "/items/4"


def write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes((json.dumps(value, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def tmp_repo(test) -> Path:
    """A SYNTHETIC repo: copies of the committed cards, their index and the transmission file."""
    repo = Path(tempfile.mkdtemp())
    test.addCleanup(shutil.rmtree, repo, True)
    shutil.copytree(ROOT / CARDS, repo / CARDS)
    (repo / TRANSMISSION).parent.mkdir(parents=True)
    shutil.copy(ROOT / TRANSMISSION, repo / TRANSMISSION)
    return repo


def synthetic_projection(repo: Path) -> dict:
    """A SYNTHETIC projection pinning the copied files: the index, one card and one transmission item."""
    def pin(path):
        return canonical_sha(read_json(repo / path))
    transmission = read_json(repo / TRANSMISSION)
    return {
        "projection_version": "mechanism-projection-0.1", "id": "synthetic-projection", "version": 1,  # private format
        "title": "SYNTHETIC projection", "prepared_by": "SYNTHETIC", "prepared_on": "2026-12-13",
        "review": {"state": "not_reviewed"}, "route": "/synthetic",
        "sources": {
            "index": {"kind": "link_card_index", "path": f"{CARDS}/index.json", "sha256": pin(f"{CARDS}/index.json")},
            "fert": {"kind": "link_card", "path": f"{CARDS}/hormuz-nitrogen-fertilizer/v1.json", "index": "index",
                     "sha256": pin(f"{CARDS}/hormuz-nitrogen-fertilizer/v1.json")},
            "transmission": {"kind": "fuels_transmission", "path": TRANSMISSION,
                             "item_pins": {ITEM: canonical_sha(transmission["items"][4])}},
        },
        "nodes": [{"id": "a", "entity": "stage:ammonia"}, {"id": "b", "entity": "commodity:urea"}],
        "edges": [], "observations": [],
    }


def write_projection(folder: Path, projection: dict, anchor: str = "synthetic-projection") -> None:
    """Writes <folder>/<anchor>/v<n>.json and an index.json that pins it."""
    n = projection["version"]
    write_json(folder / anchor / f"v{n}.json", projection)
    write_json(folder / anchor / "index.json", {
        "index_version": "mechanism-projection-index-0.1", "id": anchor,  # private format
        "versions": [{"version": n, "file": f"v{n}.json", "sha256": canonical_sha(projection),
                      "published_on": "2026-12-13"}]})


def card(name: str = "hormuz-nitrogen-fertilizer") -> dict:
    """A SYNTHETIC working copy of a committed Hormuz card (edit it freely; the file on disk is untouched)."""
    return read_json(ROOT / CARDS / name / "v1.json")


def index_doc() -> dict:
    return read_json(ROOT / CARDS / "index.json")


def sources_of(doc, kind: str = "link_card", ref: str = "c") -> dict:
    """A SYNTHETIC one-source dict around a document, as pin_sources would return it."""
    from second_order.mechanism_graph import Source
    return {ref: Source(ref=ref, kind=kind, doc=doc, sha256=canonical_sha(doc), version=1,
                        published_on="2026-12-13", path="SYNTHETIC/" + ref, route="/synthetic", item_pins=None)}


def edge_records(projection: dict, repo: Path = ROOT) -> dict:
    """{edge id: record} for a projection's edges, read from its pinned sources (Tasks 1 and 2)."""
    from second_order.mechanism_graph import pin_sources
    from second_order.mechanism_rules import record
    sources = pin_sources(projection, repo)
    return {e["id"]: record(sources, e["reads"]["source"], e["reads"]["pointer"]) for e in projection["edges"]}


def bind_edges(projection: dict, registry: dict, repo: Path = ROOT) -> dict:
    """{edge id: direction binding} for a projection (committed or a test's edited copy): pins its sources, reads
    every edge's record, builds the view's own ctx (``mechanism_view.build_ctx``), then runs ``direction`` and
    ``check_figures`` on each edge as the view does. Entity pins are not checked here, so a test may edit the registry
    to reach a binding rule."""
    from second_order import mechanism_bindings as mb
    from second_order.mechanism_view import build_ctx
    records = edge_records(projection, repo)
    ctx = build_ctx(projection, registry, records)
    bindings = {}
    for spec in projection["edges"]:
        rec = records[spec["id"]]
        bindings[spec["id"]] = mb.direction(spec, rec, ctx)
        mb.check_figures(rec["evidence"], spec.get("figures", {}), ctx, (spec["from"], spec["to"]),
                         rec["state"] == "supported", f"edge {spec['id']}")
    return bindings
