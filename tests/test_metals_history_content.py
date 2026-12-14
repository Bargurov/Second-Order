"""The committed metals-history records and their strict loaders (SYNTHETIC fakes for every refusal)."""
import ast
import copy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from second_order import metals_history_content as mhc
from second_order.metals_history_content import ContentRefused
from tests import metals_history_fakes as fakes

ROOT = Path(__file__).resolve().parents[1]
CONTENT = ROOT / "content" / "metals-history"
SOURCES = CONTENT / "sources.json"
CHECKLIST = CONTENT / "checklists" / "copper-mis-pilot-01.json"
INVENTORY = CONTENT / "inventory" / "usgs-mis-copper.json"
GENERATOR = CONTENT / "inventory" / "build_usgs_mis_copper.py"


def refusal(check, raw) -> str:
    with unittest.TestCase().assertRaises(ContentRefused) as caught:
        check(raw)
    return str(caught.exception)


def s3_evidence(issue: dict) -> list:
    return [h["evidence"] for f in issue["files"] for h in f["hosts"] if h["host"] == "usgs-s3"]


class CommittedRecords(unittest.TestCase):
    def test_the_committed_sources_exclude_prices_exchange_stocks_and_mixed_tables(self):
        sources = mhc.check_sources(mhc.load_strict(SOURCES))
        self.assertEqual([p["id"] for p in sources["publishers"]], ["usgs"])
        usgs = sources["publishers"][0]
        self.assertEqual(usgs["credit"], "U.S. Geological Survey")
        self.assertIn("Public Domain", usgs["terms"]["statement"])
        by_table = {}
        for entry in usgs["excluded"]:
            by_table.setdefault(entry["table"], []).append(entry)
        self.assertEqual(sorted(by_table), ["T1", "T10", "T11", "T12", "T8"])
        for table in ("T11", "T12"):
            (entry,) = by_table[table]
            self.assertEqual((entry["rows"], entry["columns"], entry["owner"]), (None, None, "third-party"))
        (t1,) = by_table["T1"]
        self.assertEqual(t1["columns"], None)
        self.assertEqual(t1["rows"], ["COMEX", "U.S. producer cathode"])
        self.assertEqual(t1["owner"], "third-party")
        t10 = {e["owner"]: e for e in by_table["T10"]}
        self.assertEqual(t10["third-party"]["columns"], ["COMEX", "LME"])
        self.assertEqual(t10["mixed"]["columns"], ["Total refined"])
        self.assertEqual(len(by_table["T10"]), 2)
        (t8,) = by_table["T8"]
        self.assertEqual((t8["rows"], t8["columns"], t8["owner"]), (None, None, "mixed"))

    def test_the_committed_pilot_checklist(self):
        checklist = mhc.check_checklist(mhc.load_strict(CHECKLIST))
        items = checklist["items"]
        self.assertEqual([i["n"] for i in items], "L1 L2 P1 P2 P3 P4 P5 P6 P7 P8 L3".split())
        self.assertEqual([i["priority"] for i in items], list(range(1, 12)))
        self.assertEqual(checklist["approval_id"], "copper-mis-pilot-01")
        self.assertEqual(checklist["inbox"], "data/metals-history/inbox/copper-mis-pilot-01/")
        by_n = {i["n"]: i for i in items}
        check = by_n["P1"]["routes"][0]["check"]
        self.assertEqual(check["kind"], "sha1_ia")
        self.assertEqual(check["value"], "ULJ34B4P6Y7JWQQFTNUNAULO4WGP3ICW")
        p4 = by_n["P4"]["routes"]
        self.assertEqual([(r["route"], r["host"], r["check"]["kind"]) for r in p4],
                         [("primary", "usgs-apps-archive", "sha1_ia_cross"), ("fallback", "web-archive", "sha1_ia")])
        p7 = by_n["P7"]["routes"][0]["check"]
        self.assertEqual((p7["kind"], p7["value"], p7["bytes"]), ("md5_s3", "4aeb1326d86fc71629c9a94a0316a96b", 277958))
        p8 = by_n["P8"]["routes"][0]["check"]
        self.assertEqual((p8["kind"], p8["value"], p8["bytes"]), ("md5_s3", "1c1e8b81a4686e02a72e8f367948d629", 297691))
        self.assertEqual(p7["observed"]["last_modified"], "2025-09-12")
        self.assertEqual(p8["observed"]["last_modified"], "2026-05-26")
        self.assertEqual({i["kind"] for i in items if i["n"].startswith("L")}, {"listing"})
        self.assertTrue(all(i["routes"][0]["check"] is None for i in items if i["kind"] == "listing"))

    def test_the_committed_inventory_counts(self):
        inventory = mhc.check_inventory(mhc.load_strict(INVENTORY))
        issues = inventory["issues"]
        self.assertEqual(len(issues), 303)
        self.assertEqual(sum(1 for i in issues if len(i["months"]) > 1), 8)
        self.assertEqual(len(inventory["not_established"]), 29)
        self.assertEqual(inventory["not_posted"], ["2025-10", "2025-11", "2025-12"])
        all_l = [i for i in issues if {h["evidence"] for f in i["files"] for h in f["hosts"]} == {"L"}]
        self.assertEqual(len(all_l), 35)
        ia_l = [i["issue_id"] for i in all_l if "usgs-s3" not in {h["host"] for f in i["files"] for h in f["hosts"]}]
        self.assertEqual(len(ia_l), 17)
        self.assertEqual(ia_l, ["1999-09", "2000-02", "2000-03", "2000-04"] + ["2000-%02d" % m for m in range(8, 13)]
                         + ["2001-%02d" % m for m in range(1, 9)])
        s3_l = [i["issue_id"] for i in all_l if i["issue_id"] not in ia_l]
        self.assertEqual(s3_l, ["2018-03", "2018-04", "2018-08", "2018-09", "2018-11", "2018-12", "2022-02", "2022-03",
                                "2022-04", "2022-05", "2022-07", "2022-08", "2022-09", "2022-10", "2022-11", "2023-05",
                                "2023-07", "2023-08"])
        on_s3 = [i for i in issues if s3_evidence(i)]
        self.assertEqual(len(on_s3), 98)
        only_u = [i["issue_id"] for i in on_s3 if set(s3_evidence(i)) == {"U"}]
        self.assertEqual(only_u, ["2023-03"])
        head = [i for i in on_s3 if "V-head" in s3_evidence(i)]
        plain = [i for i in on_s3 if "V-head" not in s3_evidence(i) and "V" in s3_evidence(i)]
        self.assertEqual((len(head), len(plain)), (63, 16))
        # Archive-era issues with no capture at all rest on the archive host's inferred names (U), not on the S3 host.
        no_capture_u = [i["issue_id"] for i in issues if i not in on_s3
                        and {h["evidence"] for f in i["files"] for h in f["hosts"]} == {"U"}]
        self.assertEqual(no_capture_u, ["2017-02", "2017-03", "2017-04", "2017-05"])

    def test_the_committed_inventory_by_era(self):
        inventory = mhc.check_inventory(mhc.load_strict(INVENTORY))
        by_id = {i["issue_id"]: i for i in inventory["issues"]}
        self.assertEqual(inventory["issues"][0]["issue_id"], "1996-05")
        self.assertEqual(inventory["issues"][-1]["issue_id"], "2025-07/2025-09")
        months = [m for i in inventory["issues"] for m in i["months"]]
        self.assertEqual(months, sorted(set(months)))
        self.assertFalse(set(months) & set(inventory["not_established"]))
        self.assertFalse(set(months) & set(inventory["not_posted"]))
        # 1996-2004: only the Internet Archive; 62 of 79 have a status-200 capture; no apps-archive entry.
        early = [i for i in inventory["issues"] if i["months"][0] < "2005-01"]
        self.assertEqual(len(early), 79)
        self.assertEqual({h["host"] for i in early for f in i["files"] for h in f["hosts"]}, {"web-archive"})
        self.assertEqual(sum(1 for i in early if "V-cap" in {h["evidence"] for f in i["files"] for h in f["hosts"]}), 62)
        # 2005 to May 2017: 119 monthly + 7 combined; 115 + 6 captured.
        mid = [i for i in inventory["issues"] if "2005-01" <= i["months"][0] <= "2017-05"]
        self.assertEqual((len(mid), sum(1 for i in mid if len(i["months"]) > 1)), (126, 7))
        captured = [i for i in mid if "V-cap" in {h["evidence"] for f in i["files"] for h in f["hosts"]}]
        self.assertEqual((len(captured), sum(1 for i in captured if len(i["months"]) > 1)), (121, 6))
        self.assertEqual(by_id["2009-01/2009-06"]["months"], ["2009-%02d" % m for m in range(1, 7)])
        # The windows read: four issues, as the inventory's section 2 reports them.
        read = {i["issue_id"]: i["windows_read"] for i in inventory["issues"] if i["windows_read"]["stocks"]}
        self.assertEqual(sorted(read), ["2019-12", "2020-01", "2022-12", "2025-07/2025-09"])
        self.assertEqual(read["2019-12"], {"stocks": {"from": "2018-12", "to": "2019-12"},
                                           "consumption": {"from": "2018-12", "to": "2019-12"}})
        self.assertEqual(read["2025-07/2025-09"]["stocks"], {"from": "2024-09", "to": "2025-09"})
        self.assertEqual(read["2025-07/2025-09"]["consumption"], {"from": "2024-10", "to": "2025-09"})
        prints = {i["issue_id"]: i["combined_prints"] for i in inventory["issues"] if i["combined_prints"]}
        self.assertEqual(prints, {"2025-07/2025-09": "months"})
        self.assertTrue(all(i["printed"] is None for i in inventory["issues"]))

    def test_the_pilot_checklist_agrees_with_the_inventory(self):
        checklist = mhc.check_checklist(mhc.load_strict(CHECKLIST))
        inventory = mhc.check_inventory(mhc.load_strict(INVENTORY))
        files = {f["file_name"]: (i, f) for i in inventory["issues"] for f in i["files"]}
        pilots = [i for i in checklist["items"] if i["kind"] == "issue"]
        self.assertEqual(len(pilots), 8)
        for item in pilots:
            issue, file = files[item["file_name"]]
            self.assertEqual(issue["issue_id"], item["issue_id"], item["n"])
            self.assertEqual(file["original_url"], item["original_url"], item["n"])
            self.assertEqual(file["format"], item["format"], item["n"])
        # Capture timestamps are recorded for the pilot items only, and agree with the checklist's capture addresses.
        stamped = {name: [h["capture"] for h in f["hosts"] if h["capture"]] for name, (i, f) in files.items()
                   if any(h["capture"] for h in f["hosts"])}
        self.assertEqual(sorted(stamped), sorted(i["file_name"] for i in pilots if i["n"] in {"P1", "P2", "P3", "P4", "P5", "P6"}))
        for item in pilots:
            captures = [r for r in item["routes"] if r["host"] == "web-archive"]
            if captures:
                self.assertEqual(stamped[item["file_name"]], [captures[0]["check"]["observed"]["capture"]])

    def test_every_committed_record_is_lf_with_one_trailing_newline(self):
        for path in (SOURCES, CHECKLIST, INVENTORY, GENERATOR):
            data = path.read_bytes()
            self.assertNotIn(b"\r", data, path.name)
            self.assertTrue(data.endswith(b"\n") and not data.endswith(b"\n\n"), path.name)
            self.assertFalse(data.startswith(b"\xef\xbb\xbf"), path.name)
            data.decode("utf-8")

    def test_the_inventory_generator_reproduces_the_committed_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "inventory.json"
            done = subprocess.run([sys.executable, str(GENERATOR), str(out)], capture_output=True, text=True)
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertEqual(out.read_bytes(), INVENTORY.read_bytes())

    def test_the_module_imports_no_network_library(self):
        tree = ast.parse(Path(mhc.__file__).read_text(encoding="utf-8"))
        names = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names |= {a.name.split(".")[0] for a in node.names}
            elif isinstance(node, ast.ImportFrom):
                names.add((node.module or "").split(".")[0])
        self.assertFalse(names & {"httpx", "urllib", "http", "socket", "ssl", "requests"}, names)


class StrictLoading(unittest.TestCase):
    def load(self, data: bytes):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "record.json"
            path.write_bytes(data)
            return mhc.load_strict(path)

    def refused(self, data: bytes) -> str:
        with self.assertRaises(ContentRefused) as caught:
            self.load(data)
        return str(caught.exception)

    def test_a_valid_record_loads_and_hashes_the_same_whatever_the_line_endings_it_was_checked_out_with(self):
        obj = fakes.fake_sources()
        self.assertEqual(self.load(fakes.record_bytes(obj)), obj)
        self.assertEqual(mhc.canonical_sha256(obj), mhc.canonical_sha256(copy.deepcopy(obj)))
        self.assertEqual(mhc.canonical_sha256({"b": 1, "a": [2, "é"]}),
                         mhc.canonical_sha256({"a": [2, "é"], "b": 1}))
        self.assertEqual(len(mhc.canonical_sha256(obj)), 64)

    def test_a_duplicate_key_is_refused_at_its_path(self):
        self.assertIn("$.a: duplicate key", self.refused(b'{"a": 1, "a": 2}\n'))
        self.assertIn("$.x[1].b: duplicate key", self.refused(b'{"x": [1, {"b": 1, "b": 2}]}\n'))

    def test_nan_infinity_a_bom_and_crlf_are_refused(self):
        for token in (b"NaN", b"Infinity", b"-Infinity"):
            self.assertIn("non-finite", self.refused(b'{"a": ' + token + b'}\n'))
        self.assertIn("non-finite", self.refused(b'{"a": 1e999}\n'))
        self.assertIn("byte order mark", self.refused(fakes.record_bytes({"a": 1}, bom=True)))
        self.assertIn("CR byte", self.refused(fakes.record_bytes({"a": 1}, crlf=True)))
        self.assertIn("trailing newline", self.refused(fakes.record_bytes({"a": 1}, trailing_newline=False)))
        self.assertIn("trailing newline", self.refused(b'{"a": 1}\n\n'))
        self.assertIn("UTF-8", self.refused(b'{"a": "\xff"}\n'))
        self.assertIn("not valid JSON", self.refused(b'{"a": }\n'))


class SourcesRefusals(unittest.TestCase):
    def test_the_fake_passes(self):
        self.assertEqual(mhc.check_sources(fakes.fake_sources())["version"], "metals-history-sources-0.1")

    def test_an_unknown_key_names_its_path(self):
        raw = fakes.fake_sources()
        raw["publishers"][0]["excluded"][1]["surprise"] = 1
        self.assertIn("$.publishers[0].excluded[1].surprise: unknown key", refusal(mhc.check_sources, raw))

    def test_a_missing_key_and_a_wrong_owner_name_their_paths(self):
        raw = fakes.fake_sources()
        del raw["publishers"][0]["credit"]
        self.assertIn("$.publishers[0].credit: missing key", refusal(mhc.check_sources, raw))
        raw = fakes.fake_sources()
        raw["publishers"][0]["excluded"][0]["owner"] = "publisher"
        self.assertIn("$.publishers[0].excluded[0].owner", refusal(mhc.check_sources, raw))

    def test_a_wrong_version_is_refused(self):
        raw = fakes.fake_sources()
        raw["version"] = "metals-history-sources-0.2"
        self.assertIn("$.version", refusal(mhc.check_sources, raw))


class ChecklistRefusals(unittest.TestCase):
    def test_the_fake_passes(self):
        self.assertEqual(len(mhc.check_checklist(fakes.fake_checklist())["items"]), 4)

    def test_an_unknown_key_names_its_path(self):
        raw = fakes.fake_checklist()
        raw["items"][2]["routes"][1]["check"]["extra"] = 1
        self.assertIn("$.items[2].routes[1].check.extra: unknown key", refusal(mhc.check_checklist, raw))

    def test_a_bad_file_name_is_refused_at_its_path(self):
        for name in ("a/b.pdf", "a\\b.pdf", "..pdf", ".x.pdf", "x.exe", "x" * 120 + ".pdf"):
            raw = fakes.fake_checklist()
            raw["items"][0]["file_name"] = name
            self.assertIn("$.items[0].file_name", refusal(mhc.check_checklist, raw), name)

    def test_plain_http_on_the_s3_host_is_refused(self):
        raw = fakes.fake_checklist()
        raw["items"][1]["routes"][0]["url"] = raw["items"][1]["routes"][0]["url"].replace("https://", "http://")
        self.assertIn("$.items[1].routes[0].url", refusal(mhc.check_checklist, raw))

    def test_the_usgs_host_labels_need_their_own_address_prefix(self):
        for host, bad in (("usgs-apps-archive", "https://example.invalid/x.xls"),
                          ("sciencebase", "https://apps.usgs.gov/x.xls"),
                          ("usgs-page", "https://www.sciencebase.gov/x"),
                          ("usgs-apps-archive", "http://apps.usgs.gov/x.xls")):
            raw = fakes.fake_checklist()
            raw["items"][2]["routes"][0]["host"] = host
            raw["items"][2]["routes"][0]["url"] = bad
            self.assertIn("$.items[2].routes[0].url", refusal(mhc.check_checklist, raw), (host, bad))
        for host, good in (("usgs-apps-archive", "https://apps.usgs.gov/x.xls"),
                           ("sciencebase", "https://www.sciencebase.gov/x"),
                           ("usgs-page", "https://www.usgs.gov/x")):
            raw = fakes.fake_checklist()
            raw["items"][2]["routes"][0]["host"] = host
            raw["items"][2]["routes"][0]["url"] = good
            mhc.check_checklist(raw)

    def test_an_approval_id_must_be_a_plain_id(self):
        for value in ("..", "../x", "a/b", "a\\b", "A-b", "a--b", "-a", "a-", "a b", "a.b", ""):
            raw = fakes.fake_checklist()
            raw["approval_id"] = value
            self.assertIn("$.approval_id", refusal(mhc.check_checklist, raw), value)
        raw = fakes.fake_checklist()
        raw["approval_id"] = "copper-mis-pilot-01"
        mhc.check_checklist(raw)

    def test_an_md5_etag_must_be_null_or_equal_to_the_value(self):
        raw = fakes.fake_checklist()
        raw["items"][1]["routes"][0]["check"]["observed"]["etag"] = "f" * 32
        self.assertIn("$.items[1].routes[0].check.observed.etag", refusal(mhc.check_checklist, raw))
        raw = fakes.fake_checklist()
        raw["items"][1]["routes"][0]["check"]["observed"]["etag"] = None
        mhc.check_checklist(raw)

    def test_an_absolute_inbox_path_is_refused(self):
        for inbox in ("C:\\Users\\x\\inbox\\", "/abs/inbox/", "a\\b/", "../inbox/"):
            raw = fakes.fake_checklist()
            raw["inbox"] = inbox
            self.assertIn("$.inbox", refusal(mhc.check_checklist, raw), inbox)

    def test_a_duplicate_item_or_file_name_is_refused(self):
        raw = fakes.fake_checklist()
        raw["items"][1]["n"] = "P1"
        self.assertIn("$.items[1].n", refusal(mhc.check_checklist, raw))
        raw = fakes.fake_checklist()
        raw["items"][1]["file_name"] = raw["items"][0]["file_name"]
        self.assertIn("$.items[1].file_name", refusal(mhc.check_checklist, raw))

    def test_an_md5_with_a_dash_or_not_32_hex_is_refused(self):
        for value in ("0123456789abcdef0123456789abcdef-2", "0123456789abcdef", "0123456789ABCDEF0123456789ABCDEF",
                      "g123456789abcdef0123456789abcdef"):
            raw = fakes.fake_checklist()
            raw["items"][1]["routes"][0]["check"]["value"] = value
            self.assertIn("$.items[1].routes[0].check.value", refusal(mhc.check_checklist, raw), value)
        raw = fakes.fake_checklist()
        raw["items"][1]["routes"][0]["check"]["observed"]["etag"] = "0123456789abcdef0123456789abcdef-2"
        self.assertIn("$.items[1].routes[0].check.observed.etag", refusal(mhc.check_checklist, raw))

    def test_a_sha1_that_is_not_32_base32_characters_is_refused(self):
        for value in ("A" * 31, "A" * 33, "a" * 32, "1" * 32, "A" * 31 + "="):
            raw = fakes.fake_checklist()
            raw["items"][0]["routes"][0]["check"]["value"] = value
            self.assertIn("$.items[0].routes[0].check.value", refusal(mhc.check_checklist, raw), value)
        raw = fakes.fake_checklist()
        raw["items"][2]["routes"][0]["check"]["value"] = "x"
        self.assertIn("$.items[2].routes[0].check.value", refusal(mhc.check_checklist, raw))

    def test_a_check_on_the_wrong_host_is_refused(self):
        raw = fakes.fake_checklist()
        raw["items"][0]["routes"][0]["check"]["kind"] = "md5_s3"
        self.assertIn("$.items[0].routes[0].check.kind", refusal(mhc.check_checklist, raw))
        raw = fakes.fake_checklist()
        raw["items"][2]["routes"][1]["check"]["kind"] = "sha1_ia_cross"
        self.assertIn("$.items[2].routes[1].check.kind", refusal(mhc.check_checklist, raw))

    def test_priority_follows_the_order_and_issue_items_name_their_issue(self):
        raw = fakes.fake_checklist()
        raw["items"][1]["priority"] = 5
        self.assertIn("$.items[1].priority", refusal(mhc.check_checklist, raw))
        raw = fakes.fake_checklist()
        raw["items"][0]["issue_id"] = None
        self.assertIn("$.items[0].issue_id", refusal(mhc.check_checklist, raw))
        raw = fakes.fake_checklist()
        raw["items"][3]["issue_id"] = "2000-01"
        self.assertIn("$.items[3].issue_id", refusal(mhc.check_checklist, raw))

    def test_a_route_order_is_primary_then_fallback(self):
        raw = fakes.fake_checklist()
        raw["items"][2]["routes"][0]["route"] = "fallback"
        self.assertIn("$.items[2].routes[0].route", refusal(mhc.check_checklist, raw))


class InventoryRefusals(unittest.TestCase):
    def test_the_fake_passes(self):
        self.assertEqual(len(mhc.check_inventory(fakes.fake_inventory())["issues"]), 2)

    def test_an_unknown_key_names_its_path(self):
        raw = fakes.fake_inventory()
        raw["issues"][1]["files"][0]["hosts"][0]["more"] = 1
        self.assertIn("$.issues[1].files[0].hosts[0].more: unknown key", refusal(mhc.check_inventory, raw))

    def test_unsorted_or_repeated_months_are_refused_at_their_paths(self):
        raw = fakes.fake_inventory()
        raw["issues"][1]["months"] = ["2001-03", "2001-02"]
        self.assertIn("$.issues[1].months[1]", refusal(mhc.check_inventory, raw))
        raw = fakes.fake_inventory()
        raw["issues"][1]["months"] = ["2001-02", "2001-02"]
        self.assertIn("$.issues[1].months[1]", refusal(mhc.check_inventory, raw))
        raw = fakes.fake_inventory()
        raw["not_established"] = ["2000-07", "2000-06"]
        self.assertIn("$.not_established[1]", refusal(mhc.check_inventory, raw))
        raw = fakes.fake_inventory()
        raw["not_posted"] = ["2025-10", "2025-10"]
        self.assertIn("$.not_posted[1]", refusal(mhc.check_inventory, raw))
        raw = fakes.fake_inventory()
        raw["issues"][0]["months"] = ["2001-13"]
        self.assertIn("$.issues[0].months[0]", refusal(mhc.check_inventory, raw))

    def test_a_window_whose_from_is_after_its_to_is_refused(self):
        raw = fakes.fake_inventory()
        raw["issues"][1]["windows_read"]["stocks"] = {"from": "2001-04", "to": "2001-03"}
        self.assertIn("$.issues[1].windows_read.stocks", refusal(mhc.check_inventory, raw))

    def test_an_issue_id_that_disagrees_with_its_months_is_refused(self):
        raw = fakes.fake_inventory()
        raw["issues"][1]["issue_id"] = "2001-02/2001-04"
        self.assertIn("$.issues[1].issue_id", refusal(mhc.check_inventory, raw))

    def test_a_duplicate_file_name_or_host_is_refused(self):
        raw = fakes.fake_inventory()
        raw["issues"][1]["files"][0]["file_name"] = "synthetic-one.pdf"
        raw["issues"][1]["files"][0]["format"] = "pdf"
        self.assertIn("$.issues[1].files[0].file_name", refusal(mhc.check_inventory, raw))
        raw = fakes.fake_inventory()
        raw["issues"][0]["files"][0]["hosts"].append({"host": "web-archive", "evidence": "L", "capture": None})
        self.assertIn("$.issues[0].files[0].hosts[1].host", refusal(mhc.check_inventory, raw))

    def test_plain_http_on_the_s3_host_is_refused(self):
        raw = fakes.fake_inventory()
        file = raw["issues"][1]["files"][0]
        file["original_url"] = file["original_url"].replace("https://", "http://")
        self.assertIn("$.issues[1].files[0].original_url", refusal(mhc.check_inventory, raw))

    def test_a_format_that_disagrees_with_the_file_name_is_refused(self):
        raw = fakes.fake_inventory()
        raw["issues"][0]["files"][0]["format"] = "xls"
        self.assertIn("$.issues[0].files[0].format", refusal(mhc.check_inventory, raw))

    def test_a_bad_evidence_tag_a_bad_capture_and_a_premature_printed_are_refused(self):
        raw = fakes.fake_inventory()
        raw["issues"][0]["files"][0]["hosts"][0]["evidence"] = "V-cdx"
        self.assertIn("$.issues[0].files[0].hosts[0].evidence", refusal(mhc.check_inventory, raw))
        raw = fakes.fake_inventory()
        raw["issues"][0]["files"][0]["hosts"][0]["capture"] = "2000-01-02"
        self.assertIn("$.issues[0].files[0].hosts[0].capture", refusal(mhc.check_inventory, raw))
        raw = fakes.fake_inventory()
        raw["issues"][0]["printed"] = {}
        self.assertIn("$.issues[0].printed", refusal(mhc.check_inventory, raw))

    def test_a_combined_issue_with_a_window_read_must_say_what_it_prints(self):
        raw = fakes.fake_inventory()
        raw["issues"][1]["combined_prints"] = None
        self.assertIn("$.issues[1].combined_prints", refusal(mhc.check_inventory, raw))
        raw["issues"][1]["windows_read"] = {"stocks": None, "consumption": None}
        mhc.check_inventory(raw)
        raw["issues"][1]["windows_read"] = {"stocks": {"from": "2000-02", "to": "2001-03"}, "consumption": None}
        self.assertIn("$.issues[1].combined_prints", refusal(mhc.check_inventory, raw))

    def test_combined_prints_only_on_a_combined_issue(self):
        raw = fakes.fake_inventory()
        raw["issues"][0]["combined_prints"] = "months"
        self.assertIn("$.issues[0].combined_prints", refusal(mhc.check_inventory, raw))


class LayoutChecks(unittest.TestCase):
    def test_the_fake_passes(self):
        self.assertEqual(len(mhc.check_layout(fakes.fake_layout())["tables"]), 2)

    def test_a_third_party_or_mixed_column_is_never_extracted(self):
        for owner in ("third-party", "mixed"):
            raw = fakes.fake_layout()
            raw["tables"][0]["columns"][2]["owner"] = owner
            raw["tables"][0]["columns"][2]["extract"] = True
            raw["tables"][0]["columns"][2]["series"] = "usgs-mis:cu:us:stocks:comex"
            self.assertIn("$.tables[0].columns[2].extract", refusal(mhc.check_layout, raw), owner)

    def test_a_third_party_table_extracts_nothing(self):
        raw = fakes.fake_layout()
        raw["tables"][1]["columns"][0]["owner"] = "publisher"
        raw["tables"][1]["columns"][0]["extract"] = True
        raw["tables"][1]["columns"][0]["series"] = "usgs-mis:cu:us:prices:comex"
        self.assertIn("$.tables[1].columns[0].extract", refusal(mhc.check_layout, raw))
        raw = fakes.fake_layout()
        raw["tables"][1]["owner"] = "mixed"
        raw["tables"][1]["columns"][0]["owner"] = "publisher"
        raw["tables"][1]["columns"][0]["extract"] = True
        raw["tables"][1]["columns"][0]["series"] = "usgs-mis:cu:us:prices:comex"
        self.assertIn("$.tables[1].columns[0].extract", refusal(mhc.check_layout, raw))

    def test_basis_and_owner_are_separate_fields(self):
        raw = mhc.check_layout(fakes.fake_layout())
        columns = {c["label_as_printed"]: c for c in raw["tables"][0]["columns"]}
        self.assertEqual((columns["Other"]["basis"], columns["Other"]["owner"]), ("modelled", "publisher"))
        self.assertEqual((columns["COMEX"]["basis"], columns["COMEX"]["owner"]), ("surveyed", "third-party"))
        broken = fakes.fake_layout()
        broken["tables"][0]["columns"][1]["basis"] = "publisher"
        self.assertIn("$.tables[0].columns[1].basis", refusal(mhc.check_layout, broken))
        broken = fakes.fake_layout()
        broken["tables"][0]["columns"][1]["owner"] = "modelled"
        self.assertIn("$.tables[0].columns[1].owner", refusal(mhc.check_layout, broken))

    def test_a_publisher_modelled_or_estimated_column_may_be_extracted(self):
        # ruling M9: the layout loader allows it; the series catalogue (stage 2) decides which series are surveyed only
        for basis in ("modelled", "estimated"):
            raw = fakes.fake_layout()
            column = raw["tables"][0]["columns"][1]
            column.update(basis=basis, extract=True, series="usgs-mis:cu:us:stocks:other")
            mhc.check_layout(raw)
            self.assertEqual(column["basis"], basis)
            column["series"] = None
            self.assertIn("$.tables[0].columns[1].series", refusal(mhc.check_layout, raw))
        # a third-party or mixed owner is never extracted, whatever the basis
        raw = fakes.fake_layout()
        raw["tables"][0]["columns"][2].update(basis="estimated", extract=True, series="usgs-mis:cu:us:stocks:comex")
        self.assertIn("$.tables[0].columns[2].extract", refusal(mhc.check_layout, raw))

    def test_an_unknown_key_value_is_refused(self):
        raw = fakes.fake_layout()
        raw["tables"][0]["key"] = "world_stocks"
        self.assertIn("$.tables[0].key", refusal(mhc.check_layout, raw))
        for key in ("salient", "mine_production", "refined_production", "refined_consumption", "stocks_by_holder",
                    "apparent_consumption", "refined_prices", "scrap_prices", "imports", "exports", "other"):
            ok = fakes.fake_layout()
            ok["tables"][0]["key"] = key
            mhc.check_layout(ok)

    def test_a_series_id_that_breaks_the_pattern_is_refused(self):
        for series in ("Usgs-mis:cu:us:stocks:refineries", "usgs-mis:cu:us:stocks", "usgs-mis:cu:us:Stocks:x",
                       "usgs-mis:cuuu:us:stocks:x", "usgs-mis:cu:us:stocks:refineries ", "usgs-mis:cu:usa:stocks:x"):
            raw = fakes.fake_layout()
            raw["tables"][0]["columns"][0]["series"] = series
            self.assertIn("$.tables[0].columns[0].series", refusal(mhc.check_layout, raw), series)

    def test_an_extracted_column_needs_a_series_and_a_locator_needs_a_sheet_or_pages(self):
        raw = fakes.fake_layout()
        raw["tables"][0]["columns"][0]["series"] = None
        self.assertIn("$.tables[0].columns[0].series", refusal(mhc.check_layout, raw))
        raw = fakes.fake_layout()
        raw["tables"][0]["locator"] = {"sheet": "T10", "pages": [1]}
        self.assertIn("$.tables[0].locator", refusal(mhc.check_layout, raw))
        raw = fakes.fake_layout()
        raw["tables"][1]["locator"] = {"pages": []}
        self.assertIn("$.tables[1].locator.pages", refusal(mhc.check_layout, raw))

    def test_the_issue_span_must_run_forward(self):
        raw = fakes.fake_layout()
        raw["issues"] = {"first": "2002-01", "last": "2001-12"}
        self.assertIn("$.issues", refusal(mhc.check_layout, raw))


class TrailingNewlineRefusals(unittest.TestCase):
    """A pattern must match the whole value: a trailing newline is never accepted."""

    def test_identifiers_ending_in_a_newline_are_refused_at_their_paths(self):
        raw = fakes.fake_inventory()
        raw["issues"][0]["months"] = ["2001-01\n"]
        self.assertIn("$.issues[0].months[0]", refusal(mhc.check_inventory, raw))
        raw = fakes.fake_inventory()
        raw["read_on"] = "2026-01-02\n"
        self.assertIn("$.read_on", refusal(mhc.check_inventory, raw))
        raw = fakes.fake_inventory()
        raw["issues"][0]["files"][0]["hosts"][0]["capture"] = "20000102030405\n"
        self.assertIn("$.issues[0].files[0].hosts[0].capture", refusal(mhc.check_inventory, raw))
        raw = fakes.fake_inventory()
        raw["issues"][0]["files"][0]["file_name"] = "synthetic-one.pdf\n"
        self.assertIn("$.issues[0].files[0].file_name", refusal(mhc.check_inventory, raw))
        raw = fakes.fake_inventory()
        raw["issues"][1]["issue_id"] = "2001-02/2001-03\n"
        self.assertIn("$.issues[1].issue_id", refusal(mhc.check_inventory, raw))
        raw = fakes.fake_checklist()
        raw["items"][1]["routes"][0]["check"]["value"] = fakes.MD5_A + "\n"
        self.assertIn("$.items[1].routes[0].check.value", refusal(mhc.check_checklist, raw))
        raw = fakes.fake_checklist()
        raw["items"][1]["routes"][0]["check"]["observed"]["etag"] = fakes.MD5_A + "\n"
        self.assertIn("$.items[1].routes[0].check.observed.etag", refusal(mhc.check_checklist, raw))
        raw = fakes.fake_checklist()
        raw["items"][0]["routes"][0]["check"]["value"] = fakes.SHA1_A + "\n"
        self.assertIn("$.items[0].routes[0].check.value", refusal(mhc.check_checklist, raw))
        raw = fakes.fake_checklist()
        raw["items"][0]["file_name"] = "synthetic-a.pdf\n"
        self.assertIn("$.items[0].file_name", refusal(mhc.check_checklist, raw))
        raw = fakes.fake_layout()
        raw["tables"][0]["columns"][0]["series"] = "usgs-mis:cu:us:stocks:refineries\n"
        self.assertIn("$.tables[0].columns[0].series", refusal(mhc.check_layout, raw))


if __name__ == "__main__":
    unittest.main()
