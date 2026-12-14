"""Display approval follows a particular analysis, independent of the retained files on this machine."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import account_fakes  # noqa: E402
import fcx_fakes  # noqa: E402
import valero_fakes  # noqa: E402

HEADER = "X-Company-Display-Approved-On"


class CompanyApproval(unittest.TestCase):
    def test_only_the_approved_content_carries_the_date(self):
        for company, package in (("fcx", fcx_fakes), ("valero", valero_fakes)):
            with self.subTest(company=company), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                research, documents = package.synthetic_package(root / "copy", "news-changed")
                prefix = "company" if company == "fcx" else "valero"
                client = account_fakes.World(root / "accounts").client("admin", **{
                    f"{prefix}_research_dir": research, f"{prefix}_sources_dir": documents,
                })

                def read():
                    response = client.get(f"/api/companies/{company}")
                    self.assertEqual(response.status_code, 200)
                    data = response.json()
                    self.assertEqual(data["verified"], len(data["sources"]) - 1)
                    self.assertTrue(any(item["state"] == "withheld" for item in data["records"].values()))
                    return response.headers.get(HEADER)

                self.assertEqual(read(), "2026-12-14")
                path = research / "page.json"
                page = json.loads(path.read_bytes())
                original = json.dumps(page, sort_keys=True)
                path.write_text(original, encoding="utf-8")
                self.assertEqual(read(), "2026-12-14")  # object key order and whitespace are immaterial
                page["summary"][0]["text"] += " Additional interpretation."
                path.write_text(json.dumps(page), encoding="utf-8")
                self.assertIsNone(read())
                path.write_text(original, encoding="utf-8")
                facts = research / "facts.json"
                data = json.loads(facts.read_bytes())
                data["records"][0]["metric"] += " (revised)"
                facts.write_text(json.dumps(data), encoding="utf-8")
                self.assertIsNone(read())
