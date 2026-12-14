"""The Israel case content's checks (israel_content) on the SYNTHETIC case tests/fixtures/israel-content-synthetic.
tests/test_israel_content_private.py runs every test here again on the committed case, which is private, and adds the
checks that need it (quotations verbatim from the fact sheet, the design's words)."""
import copy
import json
import tempfile
import unittest
from pathlib import Path

from second_order.fuels_mechanisms import check_text
from second_order.israel_content import CASE_FILE, CASE_VERSION, load_case
from second_order.israel_sources import IsraelRefused

SYNTHETIC = Path(__file__).resolve().parent / "fixtures" / "israel-content-synthetic"


def _committed(folder: Path) -> dict:
    """The case in `folder`."""
    return json.loads((folder / CASE_FILE).read_text(encoding="utf-8"))


class IsraelContentTests(unittest.TestCase):
    CONTENT = SYNTHETIC  # the folder whose case.json every test reads; the private subclass gives content/israel

    def refused(self, edit) -> str:
        """The message of the refusal that `edit` (applied to a copy of the case) provokes."""
        raw = copy.deepcopy(_committed(self.CONTENT))
        edit(raw)
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "private").mkdir()
            (Path(folder) / CASE_FILE).write_text(json.dumps(raw, ensure_ascii=False), encoding="utf-8")
            with self.assertRaises(IsraelRefused) as caught:
                load_case(Path(folder))
        return str(caught.exception)

    def test_the_case_loads_with_four_layers(self):
        case = load_case(self.CONTENT)
        self.assertEqual(case["case_version"], CASE_VERSION)
        self.assertEqual(CASE_VERSION, "israel-case-0.1")
        self.assertEqual(set(case), {"case_version", "author", "review", "arithmetic", "rule", "estimates",
                                     "hypotheses"})
        self.assertEqual(set(case["arithmetic"]), {"text"})
        for placeholder in ("{shekels}", "{dollar}", "{rate}", "{both}"):
            self.assertIn(placeholder, case["arithmetic"]["text"])
        self.assertEqual(set(case["rule"]), {"text", "order", "url", "read_on", "later"})
        self.assertEqual(len(case["estimates"]), 3)
        self.assertEqual([h["id"] for h in case["hypotheses"]], ["timing", "offsetting", "beyond_fuel", "state"])
        for hypothesis in case["hypotheses"]:
            self.assertEqual(set(hypothesis), {"id", "title", "statement", "consistent", "contradicting", "needs"})

    def test_hypotheses_hold_no_digits_and_no_forecast_or_attribution_phrasing(self):
        for hypothesis in load_case(self.CONTENT)["hypotheses"]:
            for field in ("title", "statement", "consistent", "contradicting", "needs"):
                check_text(hypothesis[field], f"{hypothesis['id']}.{field}", 600, digits=True, phrases=True)

    def test_estimates_hold_every_field_and_an_https_source(self):
        for estimate in load_case(self.CONTENT)["estimates"]:
            for field in ("quote", "publisher", "document", "locator", "sample", "method", "horizon", "url",
                          "read_on"):
                self.assertTrue(estimate[field], field)
            self.assertTrue(estimate["url"].startswith("https://"))

    def test_the_case_is_marked_ai_drafted_and_unreviewed(self):
        case = load_case(self.CONTENT)
        self.assertEqual(case["author"], "Claude (AI-drafted)")
        self.assertEqual(case["review"], {"state": "unreviewed", "reviewed_on": None})
        self.assertIn("review", self.refused(lambda raw: raw["review"].update(state="reviewed")))

    def test_refusals_name_the_file_and_field_never_the_text(self):
        message = self.refused(lambda raw: raw["hypotheses"][0].update(statement="The move was caused by the rate."))
        self.assertIn("case.json", message)
        self.assertIn("hypotheses[0].statement", message)
        self.assertNotIn("caused", message)
        self.assertIn("hypotheses", self.refused(lambda raw: raw["hypotheses"].reverse()))
        self.assertIn("estimates[1].url", self.refused(lambda raw: raw["estimates"][1].update(url="http://x")))
        self.assertIn("case_version", self.refused(lambda raw: raw.update(case_version="other")))
        self.assertIn("case.json", self.refused(lambda raw: raw.update(extra=1)))
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(IsraelRefused):
                load_case(Path(folder))


if __name__ == "__main__":
    unittest.main()
