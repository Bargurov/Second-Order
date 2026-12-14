"""The Israel view (israel_view): one read of the three CBS CPI series, the Bank of Israel's representative rates, the
held EIA Brent and the Brent-in-shekels case, on SYNTHETIC worlds (tests/israel_world.py). Nothing is requested and
nothing is written under data/.

The frontend reader is tested against frontend/tests/fixtures/israel-*.json, captured here from the producer, never
hand-written: SECOND_ORDER_WRITE_FRONTEND_FIXTURES=1 writes them; otherwise each is compared by parsed JSON."""
from datetime import datetime, timezone
from fractions import Fraction
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest import mock

HERE = Path(__file__).resolve().parent
for _path in (HERE.parent, HERE):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))
import cbs_fakes  # noqa: E402
import israel_world as world  # noqa: E402
from second_order import (boi_fx, cbs_cpi, cbs_releases, desk_releases, fuels_snapshots, fuels_sources,  # noqa: E402
                          fuels_view, israel_case, israel_content, israel_sources, israel_view)

FIXTURES = HERE.parent / "frontend" / "tests" / "fixtures"
WRITE_FIXTURES = "SECOND_ORDER_WRITE_FRONTEND_FIXTURES"
NOW = datetime(2026, 12, 13, 10, 0, tzinfo=timezone.utc)  # CBS's next printed release: Tue 15 Dec 2026, 18:30
AFTER_CALENDAR = datetime(2027, 12, 1, 9, 0, tzinfo=timezone.utc)  # past the printed calendar's last row
CODES = ("120010", "140690", "110045")
USD, EUR = boi_fx.SERIES
RESEARCH, DEMO = "personal_research_use", "personal_and_private_demo"
SECRET = "SECRET message naming C:/hidden/folder"
TOP_KEYS = {"view_version", "provider_called", "synthetic", "sources", "next_cbs_release", "cpi", "fx", "brent", "case",
            "content", "faults"}
CPI_KEYS = {"state", "problem", "last_success", "months", "credit"}
CREDIT_KEYS = {"product", "period", "extracted_on", "info_url", "licence_url"}
MONTH_KEYS = {"period", "base_desc", "value", "percent", "percent_year", "version", "versions", "first_retrieved_at",
              "retrieved_at", "release_document"}
FX_KEYS = {"state", "problem", "scope", "permission", "last_success", "days"}
DAY_KEYS = {"day", "value", "version", "retrieved_at", "latest"}
BRENT_KEYS = {"state", "problem", "snapshot", "days", "published_on", "scope"}
CASE_KEYS = {"state", "reason", "definition", "cut_off", "months", "indexed", "latest", "ratio", "scope"}
FORBIDDEN = ("caused", "because of", "due to", "drove", "driven by", "led to", "will ", "expect", "forecast",
             "impact of", "official rate")
# Publishers' verbatim words, checked elsewhere only for being verbatim: the estimates' quotations, BoI's description
# of the fixing and the heading CBS printed over its calendar.
QUOTED = {("content", "estimates", "*", "quote"), ("sources", "*", "fixing", "quote"),
          ("next_cbs_release", "source", "heading")}


def strings(value, path=()):
    """Every string in a reply with its path (list items as "*"), keys included."""
    if isinstance(value, str):
        yield path, value
    elif isinstance(value, dict):
        for key, item in value.items():
            yield path + ("<key>",), key
            yield from strings(item, path + (key,))
    elif isinstance(value, list):
        for item in value:
            yield from strings(item, path + ("*",))


def quoted(path: tuple) -> bool:
    """Whether a string sits at one of the QUOTED paths ("*" stands for any list item or map key)."""
    return any(len(path) == len(rule) and all(r in ("*", p) for r, p in zip(rule, path)) for rule in QUOTED)


def files(base: Path) -> dict:
    return {path.relative_to(base).as_posix(): path.read_bytes() for path in base.rglob("*") if path.is_file()}


class Worlds(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temporary.cleanup)
        cls.base = Path(temporary.name)
        cls.ok = world.write_world(cls.base / "ok")

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def view(self, folders: dict, now: datetime = NOW, **changes) -> dict:
        return israel_view.view(**{**folders, **changes}, now=now)

    def faults_world(self) -> dict:
        """Every fault at once: CBS 120010 failed after its successes and 140690 unreadable; BoI USD failed after its
        success and EUR unreadable; the newest snapshot refused Brent; the release document changed; the case content
        and the printed calendar do not check."""
        folders = world.write_world(self.root / "faults", cbs="faults", boi="faults", brent="refused")
        world.spoil(folders["cbs_root"] / "releases" / "120010" / f"{world.RELEASE['period']}.doc")
        content = folders["content"]
        (content / israel_sources.CALENDAR_FILE).write_bytes(b"{}\n")
        (content / israel_content.CASE_FILE).write_bytes(b"[]\n")
        return folders

    def changed_terms(self) -> Path:
        """A copy of the committed fuels content whose Brent record differs from the one the snapshot holds."""
        content = self.root / "fuels-content"
        shutil.copytree(fuels_sources.CONTENT_DIR, content)
        path = content / fuels_sources.SOURCES_FILE
        record = json.loads(path.read_text(encoding="utf-8"))
        brent = next(entry for entry in record["series"] if entry["series_id"] == "RBRTE")
        brent["basis"] += " SYNTHETIC change to the record."
        path.write_bytes((json.dumps(record, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
        return content

    def assertShape(self, shown: dict) -> None:
        self.assertEqual(set(shown), TOP_KEYS)
        self.assertEqual((shown["view_version"], shown["provider_called"]), ("israel-view-0.1", False))
        self.assertEqual(set(shown["cpi"]), set(CODES))
        self.assertEqual(set(shown["fx"]), set(boi_fx.SERIES))
        for part in shown["cpi"].values():
            self.assertEqual(set(part), CPI_KEYS)
            for row in part["months"]:
                self.assertEqual(set(row), MONTH_KEYS)
            self.assertEqual(part["credit"] is None, not part["months"])
            if part["credit"] is not None:
                self.assertEqual(set(part["credit"]), CREDIT_KEYS)
        for part in shown["fx"].values():
            self.assertEqual(set(part), FX_KEYS)
            for row in part["days"]:
                self.assertEqual(set(row), DAY_KEYS)
        self.assertEqual(set(shown["brent"]), BRENT_KEYS)
        self.assertEqual(set(shown["case"]), CASE_KEYS)
        for fault in shown["faults"]:
            self.assertEqual(set(fault), {"part", "state", "text"})


class IsraelViewTests(Worlds):
    def test_each_source_in_each_state_renders_its_part(self):
        held = files(self.base / "ok")
        shown = self.view(self.ok)
        self.assertEqual(files(self.base / "ok"), held)  # the view writes nothing
        self.assertShape(shown)
        self.assertTrue(shown["synthetic"])  # the fake's snapshot is made-up, so the reply says so untold
        self.assertEqual(shown["faults"], [])
        for code in CODES:
            part = shown["cpi"][code]
            self.assertEqual((part["state"], part["problem"], part["last_success"]["retrieval"]), ("ok", None, 2))
            self.assertEqual([row["period"] for row in part["months"]], list(world.PERIODS))
        for series in boi_fx.SERIES:
            part = shown["fx"][series]
            self.assertEqual((part["state"], part["problem"]), ("ok", None))
            self.assertEqual([row["day"] for row in part["days"]], world.rate_days())
            self.assertEqual({row["latest"] for row in part["days"]}, {"held"})
            self.assertEqual(part["days"][0]["value"], world.rate_value(series, world.rate_days()[0]))
        brent = shown["brent"]
        loaded = fuels_snapshots.load_all(self.ok["fuels_snapshots"])
        entry = loaded["snapshots"][-1]["series"]["RBRTE"]
        self.assertEqual((brent["state"], brent["problem"]), ("ok", None))
        self.assertEqual(brent["days"], [{"day": day, "value": value} for day, value in entry["observations"]])
        self.assertEqual(brent["snapshot"], {"id": loaded["snapshots"][-1]["snapshot_id"],
                                             "retrieved_at": "2026-11-06T14:00:00+00:00", "retrieved_on": "2026-11-06"})
        case = shown["case"]
        self.assertEqual((case["state"], case["reason"], case["definition"]),
                         ("computed", None, israel_case.DEFINITION))
        self.assertEqual(case["cut_off"], "2026-11-03")
        by_month = {row["month"]: row for row in case["months"]}
        self.assertEqual(shown["brent"]["days"][0]["day"], "2025-10-02")  # Thursday; October's first weekday is the 1st
        self.assertEqual(by_month["2025-09"]["reason"], "Brent starts on 2 Oct 2025.")
        self.assertEqual(by_month["2025-10"]["reason"], "Brent starts on 2 Oct 2025.")
        self.assertEqual(by_month["2025-11"]["reason"], "No change: the month before was not computed.")
        self.assertEqual(by_month["2026-11"]["reason"], "Brent ends on 3 Nov 2026.")
        self.assertEqual(case["latest"]["month"], "2026-10")
        self.assertEqual(case["indexed"]["months"], [f"{y}-{m:02d}" for y, m in
                                                     [(2025, 11), (2025, 12)] + [(2026, n) for n in range(1, 11)]])
        latest, first = case["latest"], by_month["2025-11"]
        change = {key: Fraction(item["value"]) / 100 for key, item in latest["change"].items()}
        self.assertEqual((1 + change["dollar"]) * (1 + change["rate"]), 1 + change["shekels"])  # exact, as text
        self.assertEqual(change["both"], change["dollar"] * change["rate"])
        rates = Fraction(latest["figures"]["rate"]["value"]) / Fraction(first["figures"]["rate"]["value"])
        self.assertEqual(Fraction(case["ratio"]["value"]), 100 * (rates - 1))  # the ratio of the lines, not the gap
        self.assertEqual(case["ratio"]["since"], "2025-11")
        dollar, shekels = (Fraction(case["indexed"][line][-1]["value"]) for line in ("dollar", "shekels"))
        self.assertEqual(shekels / dollar - 1, rates - 1)
        self.assertNotEqual(shekels - dollar, 100 * (rates - 1))
        self.assertEqual(shown["next_cbs_release"]["date"], "2026-12-15")
        self.assertEqual(shown["content"], israel_content.load_case(self.ok["content"]))
        self.assertEqual(self.ok["content"].parent, self.base / "ok")  # the world's SYNTHETIC content folder
        self.assertTrue(all("SYNTHETIC" in record["publisher"] for record in shown["sources"].values()))
        self.assertEqual(set(shown["sources"]), set(israel_sources.KEYS))

        for state, given, now in (("failed", dict(cbs="failed", boi="failed", brent="refused"), NOW),
                                  ("unreadable", dict(cbs="unreadable", boi="unreadable", brent="unreadable"), NOW),
                                  ("never_refreshed", dict(cbs="never", boi="never", brent="never"), AFTER_CALENDAR)):
            with self.subTest(state=state):
                shown = self.view(world.write_world(self.root / state, **given), now)
                self.assertShape(shown)
                self.assertEqual({part["state"] for part in [*shown["cpi"].values(), *shown["fx"].values(),
                                                            shown["brent"]]}, {state})
                self.assertIsNotNone(shown["content"])  # the committed parts still render
                self.assertEqual(set(shown["sources"]), set(israel_sources.KEYS))
                self.assertEqual(shown["case"]["state"], "not_computed")
                if state == "failed":  # values from the last success stay, with the failed request's detail
                    for code in CODES:
                        part = shown["cpi"][code]
                        self.assertEqual((part["problem"], part["last_success"]["retrieval"], len(part["months"])),
                                         ("HTTP 503 from CBS.", 2, 24))
                    for series in boi_fx.SERIES:
                        part = shown["fx"][series]
                        self.assertEqual((part["problem"], part["last_success"]["retrieval"], len(part["days"])),
                                         ("HTTP 503 from the Bank of Israel.", 1, len(world.rate_days())))
                    self.assertEqual(shown["brent"]["days"], [])
                    self.assertIn("RBRTE", shown["brent"]["problem"])
                    self.assertEqual(shown["brent"]["snapshot"]["retrieved_at"], "2026-11-07T14:00:00+00:00")
                    self.assertEqual(shown["case"]["reason"], israel_view.BRENT_NOT_READ)
                    self.assertEqual([(f["part"], f["state"]) for f in shown["faults"]],
                                     [(f"cpi:{code}", "failed") for code in CODES] +
                                     [(f"fx:{series}", "failed") for series in boi_fx.SERIES] + [("brent", "failed")])
                elif state == "unreadable":
                    for code in CODES:
                        self.assertEqual((shown["cpi"][code]["problem"], shown["cpi"][code]["months"]),
                                         (cbs_cpi.UNREADABLE, []))
                    for series in boi_fx.SERIES:
                        self.assertEqual((shown["fx"][series]["problem"], shown["fx"][series]["days"]),
                                         (boi_fx.UNREADABLE, []))
                    self.assertIn("no longer matches its hash", shown["brent"]["problem"])
                    self.assertEqual((shown["brent"]["snapshot"], shown["brent"]["days"]), (None, []))
                    self.assertEqual(shown["case"]["reason"], israel_view.RATES_NOT_READ)
                    self.assertEqual(len(shown["faults"]), 6)
                else:
                    for part in [*shown["cpi"].values(), *shown["fx"].values()]:
                        self.assertEqual((part["problem"], part["last_success"]), (None, None))
                    self.assertEqual((shown["brent"]["problem"], shown["brent"]["snapshot"]), (None, None))
                    self.assertEqual(shown["case"]["reason"], israel_view.NO_RATES_HELD)
                    self.assertEqual((shown["case"]["months"], shown["case"]["latest"]), ([], None))
                    self.assertIsNone(shown["next_cbs_release"])
                    self.assertFalse(shown["synthetic"])  # no snapshot is held and the caller said nothing
                    self.assertEqual(shown["faults"], [])

        with self.subTest(state="not_connected"):
            absent = self.root / "absent"
            shown = self.view({"cbs_root": None, "boi_root": None, "fuels_content": fuels_sources.CONTENT_DIR,
                               "fuels_snapshots": None, "content": absent})
            self.assertShape(shown)
            self.assertEqual({part["state"] for part in [*shown["cpi"].values(), *shown["fx"].values(),
                                                        shown["brent"]]}, {"not_connected"})
            self.assertEqual((shown["sources"], shown["content"], shown["next_cbs_release"], shown["faults"]),
                             ({}, None, None, []))  # content/israel not on this server: not connected, no fault
            self.assertEqual(shown["case"]["reason"], israel_view.NO_RATES)
            self.assertFalse(absent.exists())

    def test_the_case_starts_at_the_first_month_both_inputs_cover_in_full(self):
        case = self.view(self.ok)["case"]
        brent_first = self.view(self.ok)["brent"]["days"][0]["day"]
        self.assertEqual((brent_first, world.rate_days()[0]), ("2025-10-02", "2025-09-01"))
        rows = case["months"]
        self.assertEqual([(row["month"], row["state"], row["reason"]) for row in rows[:3]],
                         [("2025-09", "not_computed", "Brent starts on 2 Oct 2025."),
                          ("2025-10", "not_computed", "Brent starts on 2 Oct 2025."),
                          ("2025-11", "computed", "No change: the month before was not computed.")])
        self.assertFalse([row for row in rows if "common days" in (row["reason"] or "")])  # never "0 common days"
        # The index base (=100) and the ratio's first month are November 2025, the first month both cover in full.
        self.assertEqual((case["indexed"]["months"][0], case["ratio"]["since"]), ("2025-11", "2025-11"))
        self.assertEqual([Fraction(case["indexed"][line][0]["value"]) for line in ("dollar", "shekels")], [100, 100])
        self.assertEqual(Fraction(case["indexed"]["rate_ratio"][0]["value"]), 1)
        # A month-on-month change exists only between two consecutive computed months.
        for before, row in zip(rows, rows[1:]):
            consecutive = before["state"] == row["state"] == "computed"
            self.assertEqual(row["change"] is not None, consecutive, row["month"])
            if row["state"] == "computed" and not consecutive:
                self.assertEqual(row["reason"], "No change: the month before was not computed.")
        self.assertIsNone(rows[0]["change"])

    def test_without_a_boi_root_fx_is_not_connected_and_the_case_says_why(self):
        shown = self.view(world.write_world(self.root, with_boi=False))
        self.assertShape(shown)
        for series in boi_fx.SERIES:
            self.assertEqual(shown["fx"][series], {"state": "not_connected", "problem": None, "scope": RESEARCH,
                                                   "permission": boi_fx.PERMISSION, "last_success": None, "days": []})
        case = shown["case"]
        self.assertEqual((case["state"], case["reason"]), ("not_computed", "No representative rates on this server."))
        self.assertEqual((case["months"], case["indexed"], case["latest"], case["ratio"], case["cut_off"]),
                         ([], None, None, None, None))
        self.assertEqual({shown["cpi"][code]["state"] for code in CODES}, {"ok"})
        self.assertEqual(shown["brent"]["state"], "ok")
        self.assertEqual(shown["faults"], [])

    def test_every_boi_value_and_figure_computed_from_one_is_personal_research_use(self):
        for given in ({}, {"boi_root": None}):
            with self.subTest(boi=bool(given)):
                shown = self.view(self.ok, **given)
                for series in boi_fx.SERIES:
                    self.assertEqual((shown["fx"][series]["scope"], shown["fx"][series]["permission"]),
                                     (RESEARCH, boi_fx.PERMISSION))
                    self.assertEqual(shown["sources"][f"boi:{series}"]["scope"], RESEARCH)
                self.assertEqual(shown["case"]["scope"], RESEARCH)
                self.assertEqual((shown["brent"]["scope"], shown["sources"]["eia:RBRTE"]["scope"]), (DEMO, DEMO))
        shown = self.view(self.ok)
        self.assertTrue(shown["fx"][USD]["days"] and shown["fx"][EUR]["days"])
        self.assertEqual((shown["case"]["latest"]["scope"], shown["case"]["ratio"]["scope"]), (RESEARCH, RESEARCH))
        for row in shown["case"]["months"]:  # every figure sits in the case, whose scope is the BoI's
            self.assertEqual(row["figures"] is None, row["state"] == "not_computed")

    def test_the_three_times_stay_apart(self):
        shown = self.view(self.ok)
        retrievals = {world.CBS_FIRST[1], world.CBS_SECOND[1]}
        for code in CODES:
            for row in shown["cpi"][code]["months"]:
                self.assertNotIn("published_at", row)
                self.assertIn(row["first_retrieved_at"], retrievals)
                self.assertIn(row["retrieved_at"], retrievals)
                is_document = code == "120010" and row["period"] == world.RELEASE["period"]
                self.assertEqual(row["release_document"] is not None, is_document, (code, row["period"]))
        general = {row["period"]: row for row in shown["cpi"]["120010"]["months"]}
        revised = general[world.REVISED]
        self.assertEqual((revised["version"], revised["versions"], revised["first_retrieved_at"],
                          revised["retrieved_at"]), (2, 2, world.CBS_FIRST[1], world.CBS_SECOND[1]))
        document = revised["release_document"]
        held, problem = cbs_releases.releases(self.ok["cbs_root"])
        self.assertIsNone(problem)
        self.assertEqual(document, {"number": "123/2031", "dated": "2031-11-15", "url": world.RELEASE["url"],
                                    "sha256": held[world.RELEASE["period"]]["document_sha256"]})
        self.assertNotIn(document["dated"], {moment[:10] for moment in retrievals})  # not a retrieval's day

        no_document = self.root / "cbs"
        shutil.copytree(self.ok["cbs_root"], no_document, ignore=shutil.ignore_patterns("releases"))
        without = self.view(self.ok, cbs_root=no_document)
        self.assertEqual({row["release_document"] is None for row in without["cpi"]["120010"]["months"]}, {True})

        following = shown["next_cbs_release"]
        self.assertIn("a plan, not a publication time", following["kind"])
        self.assertEqual((following["index_month"], following["date"], following["time_israel"], following["at_utc"]),
                         ("2026-11", "2026-12-15", "18:30", "2026-12-15T16:30:00+00:00"))
        self.assertIsNone(shown["brent"]["published_on"])
        for row in shown["brent"]["days"]:
            self.assertEqual(set(row), {"day", "value"})
        for path, text in strings(shown):
            if path and path[-1] == "<key>" and ("published" in text or "publication" in text):
                self.assertEqual((path, text), (("brent", "<key>"), "published_on"))

    def test_each_cpi_credit_links_the_release_document_or_the_exact_request(self):
        shown = self.view(self.ok)
        terms = {term["url"] for record in shown["sources"].values() for term in record["terms"]}
        self.assertTrue(terms)
        period = world.RELEASE["period"]  # every series' newest month; only 120010 holds its release document
        expected = {"120010": ("20/11/2031", world.RELEASE["url"]),  # its October was revised by the second retrieval
                    "140690": ("16/11/2031", cbs_cpi.request_url(24, 140690)),
                    "110045": ("16/11/2031", cbs_cpi.request_url(24, 110045))}
        for code, (extracted_on, info_url) in expected.items():
            with self.subTest(code=code):
                part = shown["cpi"][code]
                self.assertEqual(part["months"][-1]["period"], period)  # the tile's month
                self.assertEqual(part["credit"], {
                    "product": f"{cbs_cpi.SERIES_TABLE[int(code)].name_he} (קוד {code})", "period": period,
                    "extracted_on": extracted_on, "info_url": info_url, "licence_url": cbs_cpi.LICENCE_URL})
                self.assertNotIn(part["credit"]["info_url"], terms)  # the API guide stays in the source row's terms
        self.assertEqual(shown["cpi"]["120010"]["credit"]["product"], desk_releases.PRODUCT_HE)
        for code in ("140690", "110045"):  # never another series' release document
            self.assertNotEqual(shown["cpi"][code]["credit"]["info_url"], world.RELEASE["url"])
            self.assertIn(f"?id={code}&", shown["cpi"][code]["credit"]["info_url"])

        # Events credits the same month by the same rule (desk_releases), with and without the release document.
        no_document = self.root / "cbs"
        shutil.copytree(self.ok["cbs_root"], no_document, ignore=shutil.ignore_patterns("releases"))
        for root, info_url in ((self.ok["cbs_root"], world.RELEASE["url"]),
                               (no_document, cbs_cpi.request_url(24, 120010))):
            with self.subTest(root=root.name):
                credit = self.view(self.ok, cbs_root=root)["cpi"]["120010"]["credit"]
                held, problem = cbs_releases.releases(root)
                events = desk_releases.area_parts(cbs_cpi.view(root), held, problem, None, NOW.date())["rows"]
                [row] = [row for row in events if row["release"]["period"] == period]
                self.assertEqual(credit["info_url"], info_url)
                self.assertEqual({key: credit[key] for key in ("product", "extracted_on", "info_url", "licence_url")},
                                 row["release"]["credit"])

        for state, given in (("failed", dict(cbs="failed")), ("never", dict(cbs="never")),
                             ("unreadable", dict(cbs="unreadable"))):
            with self.subTest(state=state):
                parts = self.view(world.write_world(self.root / state, **given))["cpi"]
                for code in CODES:
                    if state == "failed":  # the values from the last success, and their credit
                        self.assertEqual(parts[code]["credit"]["period"], period)
                    else:
                        self.assertIsNone(parts[code]["credit"])
        absent = self.view({**self.ok, "cbs_root": None})["cpi"]
        self.assertEqual({absent[code]["credit"] for code in CODES}, {None})

    def test_a_folder_holding_another_series_is_unreadable_not_relabelled(self):
        general = cbs_fakes.of_series(120010, *world.cpi_rows(120010))

        def write(root: Path, folders: tuple) -> Path:
            for code in folders:  # 120010's answer, refreshed as 120010, into each folder named
                cbs_cpi.refresh(cbs_cpi.series_folder(root, code), cbs_fakes.Network(general),
                                cbs_fakes.clock(*world.CBS_FIRST), 24, series=120010)
            return root

        mislabelled = write(self.root / "mislabelled", (120010, 140690, 110045))
        alone = write(self.root / "alone", (120010,))
        for code in (140690, 110045):  # the CBS module reads each folder as one series' verified records
            self.assertEqual(cbs_cpi.view(cbs_cpi.series_folder(mislabelled, code))["state"], "ok")
        shown = self.view(self.ok, cbs_root=mislabelled)
        self.assertShape(shown)
        values = {row["value"] for row in self.view(self.ok, cbs_root=alone)["cpi"]["120010"]["months"]}
        for code in ("140690", "110045"):
            with self.subTest(code=code):
                self.assertEqual(shown["cpi"][code], {"state": "unreadable", "problem": israel_view.OTHER_SERIES,
                                                      "last_success": None, "months": [], "credit": None})
        self.assertEqual(shown["cpi"]["120010"], self.view(self.ok, cbs_root=alone)["cpi"]["120010"])
        self.assertEqual(shown["faults"], [
            {"part": f"cpi:{code}", "state": "unreadable",
             "text": f"CBS {code}: its records cannot be read, so no value is listed."} for code in (140690, 110045)])
        self.assertTrue(values)
        self.assertEqual((shown["fx"], shown["brent"], shown["case"]), (self.view(self.ok)["fx"],
                                                                         self.view(self.ok)["brent"],
                                                                         self.view(self.ok)["case"]))

    def test_a_month_on_two_bases_shows_its_first_identity_only(self):
        shown = self.view(self.ok)
        for code in CODES:
            with self.subTest(code=code):
                held = [o for o in cbs_cpi.view(cbs_cpi.series_folder(self.ok["cbs_root"], int(code)))["observations"]
                        if o["period"] == world.TWO_BASES]
                self.assertEqual([o["base_desc"] for o in held], [world.OLD_BASE, world.NEW_BASE])  # two identities
                rows = [row for row in shown["cpi"][code]["months"] if row["period"] == world.TWO_BASES]
                first = held[0]["versions"][-1]
                self.assertEqual(len(rows), 1)
                self.assertEqual((rows[0]["base_desc"], rows[0]["value"], rows[0]["percent_year"]),
                                 (world.OLD_BASE, first["value"], first["percent_year"]))
                other = world.rebased_december(int(code))
                self.assertNotIn(str(other["currBase"]["value"]), json.dumps(rows[0]))
                periods = [row["period"] for row in shown["cpi"][code]["months"]]
                self.assertEqual(periods, sorted(set(periods)))

    def test_a_source_that_raises_is_isolated(self):
        real_cbs, real_boi = cbs_cpi.view, boi_fx.view

        def cbs_view(folder):
            if folder == cbs_cpi.series_folder(self.ok["cbs_root"], 140690):
                raise PermissionError(SECRET)
            return real_cbs(folder)

        def boi_view(folder):
            if folder == boi_fx.series_folder(self.ok["boi_root"], EUR):
                raise PermissionError(SECRET)
            return real_boi(folder)

        raising = mock.Mock(side_effect=OSError(SECRET))
        cases = [("cpi:140690", mock.patch.object(cbs_cpi, "view", side_effect=cbs_view)),
                 ("fx:RER_EUR_ILS", mock.patch.object(boi_fx, "view", side_effect=boi_view)),
                 ("brent", mock.patch.object(fuels_snapshots, "load_all", raising)),
                 ("releases", mock.patch.object(cbs_releases, "releases", raising)),
                 ("sources", mock.patch.object(israel_sources, "load_sources", raising)),
                 ("calendar", mock.patch.object(israel_sources, "load_cbs_calendar", raising)),
                 ("content", mock.patch.object(israel_content, "load_case", raising)),
                 ("case", mock.patch.object(israel_case, "months", raising))]
        whole = self.view(self.ok, synthetic=True)
        for part, patch in cases:
            with self.subTest(part=part), patch:
                shown = self.view(self.ok, synthetic=True)
                self.assertShape(shown)
                self.assertNotIn("SECRET", json.dumps(shown))
                [fault] = shown["faults"]
                self.assertEqual(fault["part"], part)
                if part in ("sources", "calendar", "content", "case"):  # a series names the class in its problem
                    self.assertIn("(OSError)", fault["text"])
                kept = {key for key in TOP_KEYS if shown[key] == whole[key]}
                if part == "cpi:140690":
                    self.assertEqual((shown["cpi"]["140690"]["state"], shown["cpi"]["140690"]["months"]),
                                     ("unreadable", []))
                    self.assertIn("(PermissionError)", shown["cpi"]["140690"]["problem"])
                    self.assertEqual(shown["cpi"]["120010"], whole["cpi"]["120010"])
                    self.assertEqual(kept, TOP_KEYS - {"cpi", "faults"})
                elif part == "fx:RER_EUR_ILS":
                    self.assertEqual((shown["fx"][EUR]["state"], shown["fx"][EUR]["days"]), ("unreadable", []))
                    self.assertIn("(PermissionError)", shown["fx"][EUR]["problem"])
                    self.assertEqual(shown["fx"][USD], whole["fx"][USD])
                    self.assertEqual(kept, TOP_KEYS - {"fx", "faults"})  # the case reads USD/ILS only
                elif part == "brent":
                    self.assertEqual((shown["brent"]["state"], shown["brent"]["snapshot"]), ("unreadable", None))
                    self.assertIn("(OSError)", shown["brent"]["problem"])
                    self.assertEqual(shown["case"]["reason"], israel_view.BRENT_NOT_READ)
                    self.assertEqual(kept, TOP_KEYS - {"brent", "case", "faults"})
                elif part == "releases":
                    self.assertEqual({row["release_document"] for row in shown["cpi"]["120010"]["months"]}, {None})
                    self.assertEqual(kept, TOP_KEYS - {"cpi", "faults"})
                elif part == "sources":
                    self.assertEqual(shown["sources"], {})
                    self.assertEqual(kept, TOP_KEYS - {"sources", "faults"})
                elif part == "calendar":
                    self.assertIsNone(shown["next_cbs_release"])
                    self.assertEqual(kept, TOP_KEYS - {"next_cbs_release", "faults"})
                elif part == "content":
                    self.assertIsNone(shown["content"])
                    self.assertEqual(kept, TOP_KEYS - {"content", "faults"})
                else:
                    self.assertEqual((shown["case"]["state"], shown["case"]["months"]), ("not_computed", []))
                    self.assertIn("(OSError)", shown["case"]["reason"])
                    self.assertEqual(kept, TOP_KEYS - {"case", "faults"})

    def test_brent_is_read_as_the_fuels_page_reads_it(self):
        page = fuels_view.view(self.ok["fuels_content"], self.ok["fuels_snapshots"])
        [series] = [row for row in page["series"] if row["series_id"] == "RBRTE"]
        shown = self.view(self.ok)
        self.assertEqual((series["state"], shown["brent"]["state"]), ("verified", "ok"))
        last = shown["brent"]["days"][-1]
        self.assertEqual((last["day"], Fraction(last["value"])),
                         (series["latest"]["date"], Fraction(series["latest"]["value"])))

        fred = world.write_world(self.root / "fred", brent="fred")
        changed = {**self.ok, "fuels_content": self.changed_terms()}
        refused = world.write_world(self.root / "refused", brent="refused")
        for name, folders, problem, state in (("fred", fred, fuels_view.OLD_PROVIDER, "unreadable"),
                                              ("terms", changed, fuels_view.TERMS_CHANGED, "unreadable"),
                                              ("refused", refused, None, "failed")):
            with self.subTest(snapshot=name):
                page = fuels_view.view(folders["fuels_content"], folders["fuels_snapshots"])
                [series] = [row for row in page["series"] if row["series_id"] == "RBRTE"]
                shown = self.view(folders)
                self.assertNotEqual(series["state"], "verified")
                self.assertEqual(shown["brent"]["state"], state)
                self.assertEqual(shown["brent"]["problem"], problem or series["problem"])
                self.assertEqual(shown["brent"]["days"], [])
                self.assertEqual(shown["fx"][USD]["state"], "ok")
                self.assertEqual((shown["case"]["state"], shown["case"]["reason"], shown["case"]["months"]),
                                 ("not_computed", israel_view.BRENT_NOT_READ, []))
                self.assertTrue(shown["synthetic"])

    def test_no_fixed_word_says_or_implies_cause_or_forecast(self):
        replies = [self.view(self.ok), self.view(self.ok, boi_root=None), self.view(self.faults_world()),
                   self.view(world.write_world(self.root / "never", cbs="never", boi="never", brent="never")),
                   self.view(world.write_world(self.root / "fred", brent="fred", cbs="unreadable")),
                   self.view({"cbs_root": None, "boi_root": None, "fuels_content": fuels_sources.CONTENT_DIR,
                              "fuels_snapshots": None, "content": self.root / "absent"})]
        with mock.patch.object(israel_case, "months", side_effect=ValueError(SECRET)):
            replies.append(self.view(self.ok))
        checked = 0
        for reply in replies:
            for path, text in strings(reply):
                if quoted(path):
                    continue
                checked += 1
                for phrase in FORBIDDEN:
                    self.assertNotIn(phrase, text.lower(), path)
        constants = [value for name, value in vars(israel_view).items() if name.isupper() and isinstance(value, str)]
        constants += [text for value in vars(israel_view).values() if isinstance(value, dict)
                      for text in value.values() if isinstance(text, str)]
        self.assertGreater(len(constants), 10)
        for text in constants:
            for phrase in FORBIDDEN:
                self.assertNotIn(phrase, text.lower(), text)
        self.assertGreater(checked, 1000)
        self.assertTrue(quoted(("content", "estimates", "*", "quote")))
        self.assertFalse(quoted(("content", "hypotheses", "*", "statement")))

    def test_the_frontend_fixtures(self):
        full = self.view(self.ok, synthetic=True)
        self.assertEqual(full["case"]["state"], "computed")
        self.check_fixture("israel-full.json", full, self.base)
        no_boi = self.view(world.write_world(self.root / "no-boi", with_boi=False), synthetic=True)
        self.assertEqual(no_boi["case"]["reason"], israel_view.NO_RATES)
        self.check_fixture("israel-no-boi.json", no_boi)
        never = self.view(world.write_world(self.root / "never", cbs="never", boi="never", brent="never"),
                          AFTER_CALENDAR, synthetic=True)
        self.assertEqual((never["cpi"]["120010"]["state"], never["next_cbs_release"]), ("never_refreshed", None))
        self.check_fixture("israel-never.json", never)
        faults = self.view(self.faults_world(), synthetic=True)
        self.assertEqual([(fault["part"], fault["state"]) for fault in faults["faults"]],
                         [("calendar", "unreadable"), ("cpi:120010", "failed"), ("cpi:140690", "unreadable"),
                          ("releases", "unreadable"), ("fx:RER_USD_ILS", "failed"), ("fx:RER_EUR_ILS", "unreadable"),
                          ("brent", "failed"), ("content", "unreadable")])
        self.check_fixture("israel-faults.json", faults)

    def check_fixture(self, name: str, reply: dict, root: Path | None = None) -> None:
        text = json.dumps(reply, ensure_ascii=False)
        for path in (str(root or self.root), tempfile.gettempdir(), str(HERE.parent)):
            self.assertNotIn(path, text, name)
            self.assertNotIn(json.dumps(path)[1:-1], text, name)
        path = FIXTURES / name
        if os.environ.get(WRITE_FIXTURES) == "1":
            path.write_bytes((json.dumps(reply, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
        else:
            self.assertTrue(path.is_file(), f"{name} is missing; write it with {WRITE_FIXTURES}=1 python -m unittest "
                                             "tests.test_israel_view")
            self.assertEqual(reply, json.loads(path.read_text(encoding="utf-8")),
                             f"{name} is stale; regenerate it with {WRITE_FIXTURES}=1 python -m unittest "
                             "tests.test_israel_view")


if __name__ == "__main__":
    unittest.main()
