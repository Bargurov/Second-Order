"""SYNTHETIC magnitudes content for the magnitudes tests, on the event-chain world plus a synthetic thesis version 2.

Every sentence and figure is made up from the synthetic worlds; nothing stands for a real source or a real size. The
ids below exist in those worlds, so a resolver can resolve them there:

  usgs-2026 row "2023"                the CSV `read` record (no thesis figure uses that row; thesis_fakes.USGS[2026])
  fcx:q3-p-smelting-capacity          the passage `read` record, as shown "800,000" (research/fcx facts, copied by the
                                      synthetic package)
  fcx:k25-ptfi-normal-rate-copper     the FCX record behind the converted size (1.7 billion pounds a year)
  copper:usgs26-mine-2024             the synthetic thesis figure the share is taken against (22,900 kt)
  fcx:r3-lme-avg-q3-2026, fcx:r3-comex-avg-q3-2026, fcx:q3-embedded-cu-market-price-2026-09-30
                                      FCX price records; copper:wb-copper-2026m10 is the thesis's price figure
  copper:producer-sales-2025          the thesis passage the terms line quotes
  reading-mine-supply, reading-smelting-capacity
                                      the two reading ids of thesis_chain_fakes.chain_v2

771.1 = 1.7 billion pounds x 453.59237 kt per billion pounds; 3.37 = 771.1 / 22,900 x 100.
"""
import copy
import hashlib
import json
from pathlib import Path

import event_chain_fakes  # noqa: F401  (also puts the tests folder and the repository root on sys.path)
import thesis_chain_fakes
import thesis_fakes

THESIS = "copper"


def _canonical(value) -> bytes:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def _sha(value) -> str:
    return hashlib.sha256(_canonical(value)).hexdigest()


def _json(path: Path):
    return json.loads(Path(path).read_bytes().decode("utf-8"))


def write_thesis_v2(folders, published_on: str | None) -> dict:
    """Append the synthetic thesis-0.2 version 2 (thesis_chain_fakes.chain_v2) to the world's copper index, version 1
    staying as it was; returns version 2."""
    folder = Path(folders.theses) / THESIS
    v1 = _json(folder / "v1.json")
    v2 = thesis_chain_fakes.chain_v2(v1, folders.thesis_sources)
    thesis_fakes.write_theses(Path(folders.theses), [v1, v2], [thesis_fakes.OPENED_ON, published_on], thesis_id=THESIS)
    return v2


def magnitudes_v1(folders) -> dict:
    """A shape-valid SYNTHETIC magnitudes version 1 pinning the world's thesis version 2 and its copied facts.json."""
    folder = Path(folders.theses) / THESIS
    thesis_sha = _sha(_json(folder / "v2.json"))
    facts_sha = _sha(_json(Path(folders.research) / "facts.json"))
    return copy.deepcopy({
        "magnitudes_version": "magnitudes-0.1", "id": THESIS, "version": 1, "previous_version": None,
        "prepared_on": "2026-12-08",
        "provenance": {"ai_assisted": True, "human_review": "not_reviewed", "research_use": "excluded"},
        "pins": {"thesis": {"id": THESIS, "version": 2, "sha256": thesis_sha}, "fcx_facts": {"sha256": facts_sha}},
        "records": [
            {"id": "usgs-mine-2023", "kind": "read", "source": "usgs-2026", "measure": "Synthetic world mine production",
             "unit": "kt", "value": "22400", "as_shown": "22,400", "year": "2023", "basis": "Synthetic mine output",
             "locator": {"row": 4, "column": "World mine production (kt)", "label_column": "Year", "label": "2023"}},
            {"id": "smelting-capacity-t", "kind": "read", "passage": "fcx:q3-p-smelting-capacity",
             "measure": "PTFI combined smelting capacity", "unit": "metric tons of copper cathode per year",
             "value": "800000", "as_shown": "800,000"},
            {"id": "ptfi-normal-rate-kt", "kind": "computed", "measure": "PTFI underground output at normal rates",
             "unit": "kt of copper per year", "value": "771.1", "decimals": 1, "formula": "a * 453.59237",
             "inputs": {"a": "fcx:k25-ptfi-normal-rate-copper"}, "assumptions": [], "mix": None,
             "note": "Synthetic: billion pounds converted at 453.59237 kt per billion pounds."},
            {"id": "ptfi-share-of-mine", "kind": "computed", "measure": "Normal-rate output as a share of world mine "
                                                                        "output", "unit": "percent",
             "value": "3.37", "decimals": 2, "formula": "a / b * 100",
             "inputs": {"a": "ptfi-normal-rate-kt", "b": "copper:usgs26-mine-2024"},
             "assumptions": ["whole-pit-basis"], "mix": None, "note": None},
            {"id": "whole-pit-basis", "kind": "assumption",
             "statement": "Synthetic: the whole of the pit's normal-rate output is counted, not one owner's share.",
             "used_by": ["ptfi-share-of-mine"]},
        ],
        "grasberg": {
            "sentence": "Synthetic: about {ptfi-share-of-mine}% of world mine output in 2024.",
            "basis": "Synthetic: {ptfi-normal-rate-kt} kt at normal rates against {copper:usgs26-mine-2024} kt.",
            "scale_note": "Synthetic: the 2023 world mine output was {usgs-mine-2023} kt.",
            "method": ["Synthetic: the pounds are converted to kt, then divided by the world figure."],
            "loss": {"label": "Synthetic: output lost to a halt is not measured here.",
                     "why": "Synthetic: a halt can be made up later, so the loss depends on the period chosen.",
                     "missing": "Synthetic: no retained source states the size of the loss.",
                     "examples": ["Synthetic: one year's output fell, another's did not."]},
            "chain_note": "Synthetic: see the chain for how a halt reaches users.",
            "not_measured": "Synthetic: smelting capacity of {smelting-capacity-t} t is not turned into a loss.",
        },
        "price": {"headline": "fcx:r3-lme-avg-q3-2026",
                  "others": ["fcx:q3-embedded-cu-market-price-2026-09-30", "fcx:r3-comex-avg-q3-2026"],
                  "thesis_record": "copper:wb-copper-2026m10"},
        "tc": {"text": "Synthetic: the producer reports {copper:producer-sales-2025}.",
               "quotes": ["copper:producer-sales-2025"]},
        "readings": [
            {"reading": "reading-mine-supply",
             "thresholds": ["Synthetic: mine output above {copper:usgs26-mine-2024} kt would weaken this reading."],
             "magnitude": "Synthetic: normal-rate output is {ptfi-share-of-mine}% of the world."},
            {"reading": "reading-smelting-capacity", "thresholds": [], "magnitude": None},
        ],
        "watch_until": "2027-12-08",
        "watch": [
            {"id": "synthetic-output-watch", "observation": "Synthetic: world mine output for the next year.",
             "expected": "Synthetic: output near {copper:usgs26-mine-2024} kt.",
             "expected_basis": "Synthetic: the last figure held.",
             "held_now": "Synthetic: {copper:usgs26-mine-2024} kt in 2024.",
             "against_a": "Synthetic: a rise would count against the first reading.",
             "against_b": "Synthetic: a fall would count against the second reading."},
        ],
    })


def write_magnitudes(theses: Path, versions: list[dict], published: list[str | None]) -> None:
    """Write ``theses/copper/magnitudes/`` index.json and v1.json ... vN.json; the index pins each file's canonical
    SHA-256."""
    folder = Path(theses) / THESIS / "magnitudes"
    folder.mkdir(parents=True, exist_ok=True)
    entries = []
    for number, (version, day) in enumerate(zip(versions, published, strict=True), start=1):
        (folder / f"v{number}.json").write_bytes((json.dumps(version, indent=1, ensure_ascii=False) + "\n").encode("utf-8"))
        entries.append({"version": number, "file": f"v{number}.json", "sha256": _sha(version), "published_on": day})
    (folder / "index.json").write_bytes((json.dumps(
        {"index_version": "magnitudes-index-0.1", "id": THESIS, "versions": entries}, indent=1) + "\n").encode("utf-8"))
