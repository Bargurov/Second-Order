"""The Valero documents the review server serves (--company-valero), kept out of review_browser_server.py.

serve_valero(root, mode) returns the (research folder, documents folder) the app reads, always below the root and never
from data/:
- no mode: the committed research and an empty documents folder, so every Valero figure is withheld;
- ``synthetic``: the SYNTHETIC Valero package (valero_fakes), every document verified;
- ``missing``: the same with the Q3 results release (release-2026q3) removed;
- ``changed``: the same with one byte of the Houston release's exhibit (news-2026-10-30) changed;
- ``10q-missing``: the same with the third-quarter Form 10-Q (10q-2026q3) removed, the reverse of ``missing`` for the
  What changed answers (spec
  docs/superpowers/specs/2026-12-03-valero-what-changed-design.md (private; not in the public repository)
  §4.8).
"""
from pathlib import Path

import valero_fakes

MODES = ("synthetic", "missing", "changed", "10q-missing")
VARIANTS = {"synthetic": "verified", "missing": "release-missing", "changed": "news-changed",
            "10q-missing": "10q-missing"}


def serve_valero(root: Path, mode: str | None) -> tuple[Path, Path]:
    """(research folder, documents folder) for ``mode`` (see the module docstring)."""
    from second_order import company_registry
    root = Path(root)
    if mode is None:
        return company_registry.COMPANIES["valero"].research, root / "valero-no-documents"
    if mode not in VARIANTS:
        raise ValueError(f"unknown Valero mode {mode!r}")
    target = root / f"valero-{mode}"
    if (target / "research").is_dir():  # A kept root (--keep-records) already holds it.
        return target / "research", target / "sources"
    return valero_fakes.synthetic_package(target, VARIANTS[mode])
