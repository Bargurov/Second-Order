"""The aluminium world the review server serves (--aluminum), kept out of review_browser_server.py.

serve_aluminum(root, mode, data_root) returns the (research folder, data root, copper thesis file) the app reads:
- no mode: an empty package below the root, so the page answers 503 ("not prepared");
- ``verified``: the SYNTHETIC aluminium package (aluminum_fakes), every retained file verified;
- ``csv-changed``: the same with one byte of the USGS CSV changed, so what rests on it is withheld;
- ``pdf-missing``: the same with the USGS aluminium chapter PDF missing, so what rests on it (the seven US shares by use
  and USGS's substitute sentences) is withheld while the page still loads;
- ``copper-missing``: the same with the copper chapter PDF missing, so only the copper chapter's quote is withheld;
- ``retained``: the committed research/aluminum, the data root (``data_root``, default <repo>/data) and the committed
  copper thesis, all only read: the real retained files, as the app reads them.
Every mode but ``retained`` lives below the root and never reads data/; only ``retained`` takes a data root.
"""
from pathlib import Path

import aluminum_fakes

MODES = ("verified", "csv-changed", "pdf-missing", "copper-missing", "retained")


def serve_aluminum(root: Path, mode: str | None, data_root: Path | None = None) -> tuple[Path, Path, Path]:
    """(research folder, data root, copper thesis file) for ``mode`` (see the module docstring)."""
    root = Path(root)
    if data_root is not None and mode != "retained":
        raise ValueError("a data root is read only by the retained mode")
    if mode is None:
        return root / "aluminum-none" / "research", root / "aluminum-none" / "data", root / "aluminum-none" / "thesis.json"
    if mode not in MODES:
        raise ValueError(f"unknown aluminium mode {mode!r}")
    if mode == "retained":
        return (aluminum_fakes.RESEARCH, Path(data_root) if data_root is not None else aluminum_fakes.ROOT / "data",
                aluminum_fakes.THESIS)
    target = root / f"aluminum-{mode}"
    if (target / "research").is_dir():  # A kept root (--keep-records) already holds it.
        return target / "research", target / "data", target / "content" / "theses" / "copper" / "v1.json"
    return aluminum_fakes.synthetic_package(target, mode)
