"""Guards for the FCX company page before and while a second company is added: the reply for the same files stays the
same bytes, the committed fixtures and research package stay as they are, the route and versions stay, and the FCX view
loads without a fuels module.

The public package omits a historical refused request. These ten pins cover the complete public reply,
including an empty requests list. Restoring that single list entry reproduced every pre-export body hash.
Synthetic worlds always run. The retained cases require local data/company-sources/fcx documents.
All changed files live in temporary folders. The committed package and local documents are read only.
"""
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import account_fakes  # noqa: E402
import fcx_fakes  # noqa: E402
import review_fcx  # noqa: E402
from test_company_research import DATA, FIXTURES, HAVE_DATA, NEEDS_DATA, RESEARCH, fixture_subset  # noqa: E402

from second_order import company_research_view as crv  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
BODY_HASHES = {
    "unavailable": "b867170d581d69ae22d3975f145a0f48adb969e8f8a025fd5667877c8e056b32",
    "verified": "13ef9d7f2fd1fb5e6f6e8097dc01a70e73ff14b477328542377ebb74ec5661ab",
    "release-missing": "1f6da282ce353479b241d898609cf9451089d5cd526e9f4726b123117c0faac3",
    "release-changed": "40153ae4bdc927612a67a761ea20250387e4cd80758b2b5038c810fa858bc6de",
    "news-changed": "bb7d3340694aa1feb08bd6c6795f75bfea0396f9a628389450c41494dcd24735",
    "news-missing": "9aa35a1a086f1cedeafaae5ee84101c12991cdc61f76ad25204d730e6e392969",
    "retained-verified": "931a031ce9399be80ca19e49250126a3ae229814022faa587b02670f56445838",
    "retained-changed": "1483014ca52c1fb80ab6d79acbc06ce5f12ac7e7aa42d5f349b6a6d236c3cb8b",
    "retained-missing": "7c4b674ae60e11477140cd11274c4b764b9eea9b56203bab29264cedd7b56706",
    "retained-release-changed": "791a96534e6249be9d4d8fd26b8898a861848e6ef40ae57a992d34447479b116",
}  # state name -> SHA-256 of GET /api/companies/fcx as an admin
FILE_HASHES = {"page.json": "273274faf100bca19e3497b29ae7b9a93eb57a0bae64a9fe4de5ac0d206b5a80",
               "facts.json": "201542c0be3b48d8282ba476dec2ccfb02060f77cbbe0a43600a2de20000e9e1"}
SYNTHETIC = ("verified", "release-missing", "release-changed", "news-changed", "news-missing")
RETAINED = ("retained-verified", "retained-changed", "retained-release-changed", "retained-missing")
GOLDEN = {"unavailable": "company-fcx-unavailable.json", "retained-verified": "company-fcx-view.json",
          "retained-changed": "company-fcx-news-changed.json"}
RELEASE = "release-2026q3"


def _flip(path: Path) -> None:
    raw = bytearray(path.read_bytes())
    raw[len(raw) // 2] ^= 1
    path.write_bytes(bytes(raw))


def _release_path(research: Path, documents: Path) -> Path:
    entry = next(s for s in crv.load_sources(research) if s["id"] == RELEASE)
    return documents / entry["folder"] / entry["name"]


def world(name: str, root: Path) -> tuple[Path, Path]:
    """(research, documents) for a named state, built below ``root``."""
    if name == "unavailable":
        return RESEARCH, root / "no-data"
    if name in SYNTHETIC:
        variant = name if name in fcx_fakes.VARIANTS else "verified"
        research, documents = fcx_fakes.synthetic_package(root / "synthetic", variant)
        if name == "release-missing":
            _release_path(research, documents).unlink()
        elif name == "release-changed":
            _flip(_release_path(research, documents))
        return research, documents
    if name == "retained-verified":
        return RESEARCH, DATA
    review_fcx.company_copy(root / "company-sources", name.removeprefix("retained-"))
    return RESEARCH, root / "company-sources"


def body(name: str, root: Path, research_override: Path | None = None) -> bytes:
    research, documents = world(name, root)
    accounts = account_fakes.World(root / "accounts")
    reply = accounts.client("admin", company_research_dir=research_override or research,
                            company_sources_dir=documents).get("/api/companies/fcx")
    assert reply.status_code == 200, (name, reply.status_code)
    return reply.content


class Roots(unittest.TestCase):
    def root(self) -> Path:
        path = Path(tempfile.mkdtemp(prefix="second-order-compat-"))
        self.addCleanup(shutil.rmtree, path, True)
        return path


class Reply(Roots):
    def states(self):
        yield "unavailable"
        yield from SYNTHETIC
        if HAVE_DATA:
            yield from RETAINED

    def test_the_fcx_reply_body_is_unchanged_in_each_state(self):
        for name in self.states():
            with self.subTest(state=name):
                first_root, second_root = self.root(), self.root()
                first, second = body(name, first_root), body(name, second_root)
                for raw, root in ((first, first_root), (second, second_root)):
                    self.assertNotIn(str(root).encode(), raw, f"{name} holds a temporary path")
                    self.assertNotIn(str(root).replace("\\", "/").encode(), raw, f"{name} holds a temporary path")
                if first != second:
                    kept = Path(tempfile.mkstemp(prefix=f"compat-{name}-", suffix=".json")[1])
                    kept.write_bytes(first)
                    self.fail(f"{name} is not reproducible across temporary roots; first body kept at {kept}")
                self.assertEqual(hashlib.sha256(first).hexdigest(), BODY_HASHES.get(name), name)

    def test_the_pinned_states_cover_every_state(self):
        self.assertEqual(set(BODY_HASHES), {"unavailable", *SYNTHETIC, *RETAINED})

    def test_the_fcx_reply_equals_its_golden_copy_in_each_state(self):
        for name, fixture in GOLDEN.items():
            if name.startswith("retained") and not HAVE_DATA:
                continue
            with self.subTest(state=name):
                root = self.root()
                public = root / "public-research"  # as the fixtures were built: without the private acquisitions
                shutil.copytree(RESEARCH, public, ignore=shutil.ignore_patterns("fcx-filings-*", "fcx-news-*"))
                reply = json.loads(body(name, root, public))
                self.assertEqual(fixture_subset(reply), json.loads((FIXTURES / fixture).read_text(encoding="utf-8")))


class Package(Roots):
    def test_fcx_page_json_is_unchanged(self):
        for name, pinned in FILE_HASHES.items():
            with self.subTest(file=name):
                self.assertEqual(hashlib.sha256((RESEARCH / name).read_bytes()).hexdigest(), pinned)
        self.assertEqual(set(FILE_HASHES), {"page.json", "facts.json"})

    def test_fcx_keeps_its_route_and_versions(self):
        self.assertEqual(crv.VIEW_VERSION, "company-research-0.2")
        self.assertEqual(crv.PAGE_VERSION, "company-page-0.2")
        accounts = account_fakes.World(self.root() / "accounts")
        options = {"company_research_dir": RESEARCH, "company_sources_dir": self.root() / "no-data"}
        self.assertEqual(accounts.client("admin", **options).get("/api/companies/fcx").status_code, 200)
        self.assertEqual(accounts.client("reader-a", **options).get("/api/companies/fcx").status_code, 403)
        self.assertEqual(accounts.client(None, **options).get("/api/companies/fcx").status_code, 401)
        paths = {getattr(route, "path", "") for route in accounts.app(**options).routes}
        self.assertIn("/api/companies/fcx/scenario", paths)


class Imports(unittest.TestCase):
    def test_the_fcx_view_loads_no_fuels_module(self):
        code = ("import sys; import second_order.company_research_view, second_order.company_research_api; "
                "print(sorted(m for m in sys.modules if m.startswith('second_order.fuels')))")
        done = subprocess.run([sys.executable, "-B", "-c", code], cwd=ROOT, capture_output=True, text=True, timeout=120)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(done.stdout.strip(), "[]")


if __name__ == "__main__":
    unittest.main()
