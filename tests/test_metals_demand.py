import unittest

import metals_fakes
from metals_fakes import copper_demand_cells
from second_order import thesis_sources, metals_iea
from second_order.metals_demand import DemandRefused, read


class MetalsDemandTests(unittest.TestCase):
    def test_shares_of_2025(self):
        s = read(copper_demand_cells())["shares"]
        self.assertEqual((s["Electric vehicles"], s["Other uses"], s["Electricity networks"], s["Solar PV"], s["Wind"]),
                         ("2.9", "71.2", "16.4", "7.1", "2.0"))
        self.assertEqual(s["Hydrogen technologies"], "under 0.1")

    def test_stated_policies_2030_parts_and_factor(self):
        c = read(copper_demand_cells())["columns"]["steps"]["2030"]
        self.assertEqual((c["rise"], c["factor"]), ("3595", "8.7"))
        self.assertEqual((c["parts"]["Electric vehicles"], c["parts"]["Other uses"], c["parts"]["Electricity networks"]),
                         ("27.0", "23.2", "32.5"))
        self.assertEqual(c["excess"], "70.0")

    def test_factor_follows_the_column(self):  # 30,792 / 3,017
        self.assertEqual(read(copper_demand_cells())["columns"]["cps"]["2030"]["factor"], "10.2")

    def test_a_falling_use_keeps_its_sign(self):
        cols = read(copper_demand_cells())["columns"]
        self.assertEqual(cols["hd"]["2030"]["parts"]["Other uses"], "-2.6")
        self.assertEqual(cols["cps"]["2035"]["parts"]["Solar PV"], "-5.2")
        self.assertIn("Solar PV", cols["cps"]["2035"]["falls"])

    def test_a_total_that_does_not_rise_has_no_factor_or_parts(self):
        c = read(copper_demand_cells(J17="27775"))["columns"]["steps"]["2030"]
        self.assertEqual((c["rise"], c["factor"], c["parts"]), ("0", None, None))

    def test_order_is_fixed_from_2025_and_stated_policies_2030(self):
        r = read(copper_demand_cells())
        self.assertEqual(r["order"], ["Electric vehicles", "Other uses", "Electricity networks", "Solar PV", "Wind"])
        self.assertEqual(r["smaller"], ["Grid battery storage", "Other low emissions power generation",
                                        "Hydrogen technologies"])

    def test_rows_add_to_more_than_the_printed_total(self):
        r = read(copper_demand_cells())
        self.assertEqual(r["base_excess"], "41.8")
        self.assertEqual(r["columns"]["steps"]["2030"]["excess"], "70.0")

    def test_other_uses_checks(self):
        self.assertEqual(read(copper_demand_cells())["checks"], {"seven_rows": True, "adds_up": True})
        self.assertFalse(read(copper_demand_cells(B16="19773"))["checks"]["adds_up"])

    def test_range_and_arrows(self):
        r = read(copper_demand_cells())
        self.assertEqual(r["range"]["Electric vehicles"]["2030"], {"low": ["cps", "1623"], "high": ["hd", "2017"]})
        self.assertEqual((r["arrows"]["Electric vehicles"], r["arrows"]["Electricity networks"], r["arrows"]["Solar PV"]),
                         ("up", "up", "mixed"))

    def test_a_moved_label_is_refused_with_its_place(self):
        with self.assertRaises(DemandRefused) as caught:
            read(copper_demand_cells(A15="Total energy technology"))
        self.assertEqual(caught.exception.place, "1 Total demand for key minerals!A15")

    def test_the_retained_workbook_reads(self):
        from pathlib import Path
        import json
        root = Path(__file__).resolve().parent.parent
        sources = root / "data" / "sector-sources" / "copper"
        if not (sources / "iea-dataset-2026").is_dir():
            self.skipTest("the retained IEA workbook is absent")
        entries = json.loads((root / "content" / "metals" / "sources.json").read_text(encoding="utf-8"))
        entries = entries["sources"] if isinstance(entries, dict) else entries
        entry = next(item for item in entries if item["id"] == "iea-dataset-2026")
        state, raw = thesis_sources.verify(entry, sources)
        self.assertEqual(state["state"], "verified")
        cells = thesis_sources.content(entry, raw, [metals_iea.DEMAND_SHEET])[metals_iea.DEMAND_SHEET]
        result = read(cells)
        c = result["columns"]["steps"]["2030"]
        self.assertEqual(result["shares"]["Electric vehicles"], "2.9")
        self.assertEqual((c["parts"]["Electric vehicles"], c["factor"]), ("27.0", "8.7"))


if __name__ == "__main__":
    unittest.main()
