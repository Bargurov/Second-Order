"""The Hormuz card schema and its local validator (hormuz-card-0.1, hormuz-report-index-0.1), on SYNTHETIC cards.

A card is prepared by the assistant: it may only be proposed_by_ai and may_be_affected, and any owner decision embedded
in it is refused. Figures carry a unit, a period or scope and a cited source; one without a denominator stays
descriptive. The report index binds every card version by the SHA-256 of its canonical JSON.
"""
import copy
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from second_order import fuels_mechanisms
from second_order import hormuz_cards as hc
from second_order.fuels_sources import CONTENT_DIR as FUELS_CONTENT

TRANSMISSION = frozenset({"agriculture", "chemicals"})
ANCHOR_ID = "test-hormuz-2026-03-10"
SOURCE = {"publisher": "Example Agency", "title": "Example report 2026", "url": "https://example.org/report.pdf#page=3",
          "date": "2026-03-10", "locator": "PDF page 3, table 1", "checked_on": "2026-12-01"}
ANCHOR = {"id": ANCHOR_ID, "kind": "report", "title": "Strait of Hormuz test report", "publisher": "Example Agency",
          "date": "2026-03-10", "url": "https://example.org/report.pdf"}


def reported(fig_id, value, *, unit="million tonnes", basis="descriptive", denominator=None, **over):
    figure = {"id": fig_id, "kind": "reported", "label": "Cargo shipped from the test region in 2024", "value": value,
              "unit": unit, "period": "2024", "scope": "All cargo", "basis": basis, "denominator": denominator,
              "source": dict(SOURCE), "calculation": None}
    figure.update(over)
    return figure


def figures():
    return [
        reported("hormuz-test-total", "20"),
        reported("hormuz-test-part", "5", scope="One product"),
        reported("hormuz-test-reported-share", "25", unit="percent", basis="share", scope="One product",
                 denominator={"figure": "hormuz-test-total", "label": "Cargo shipped from the test region"}),
        {"id": "hormuz-test-computed-share", "kind": "calculated", "label": "Computed share of the product",
         "value": "25", "unit": "percent", "period": "2024", "scope": "One product against all cargo",
         "basis": "share", "denominator": {"figure": "hormuz-test-total", "label": "Cargo shipped from the region"},
         "source": None, "calculation": {"formula": "share_percent", "numerator": "hormuz-test-part", "places": 0,
                                         "approximate": False,
                                         "note": "Computed by this project from the two cited figures."}},
    ]


def card(**over):
    base = {
        "card_version": "hormuz-card-0.1", "id": "hormuz-test", "version": 1, "previous_version": None,
        "title": "Hormuz: a test card", "anchor": {"id": ANCHOR_ID, "kind": "report"},
        "prepared_by": "Claude (AI-prepared)", "prepared_on": "2026-12-06", "status": "proposed_by_ai",
        "effect_state": "may_be_affected", "research_use": "excluded",
        "claim": "If shipping through the strait is disrupted, supply of the product may be affected.",
        "conditional_reasoning": ["If ships wait to pass, cargoes can arrive late.",
                                  "When supply tightens, buyers can turn to producers elsewhere."],
        "falsifier": "The claim would not hold if cargoes keep arriving on their usual schedule.",
        "transmission_refs": ["agriculture"],
        "sector_exposures": [{"id": "hormuz-test-sector", "sector": "Buyers of the product", "role": "Buyer",
                              "direction": "may lose", "reason": "If supply tightens, their costs can rise.",
                              "flip_condition": "If they bought ahead, the effect can be delayed.",
                              "evidence": ["hormuz-test-reported-share"]}],
        "company_exposures": [{"id": "hormuz-test-company", "company": "Example Producer Inc.",
                               "role": "Producer elsewhere", "direction": "may gain",
                               "reason": "If buyers turn elsewhere, it can sell more.",
                               "flip_condition": "If its own costs rise at the same time, the gain can vanish.",
                               "evidence": ["hormuz-test-passage"], "exposure_figure": None}],
        "figures": figures(),
        "passages": [{"id": "hormuz-test-passage",
                      "states": "The producer's annual report states that it sells the product.",
                      "source": dict(SOURCE)}],
        "open_questions": [{"id": "hormuz-test-question",
                            "question": "How much of the producer's sales would a disruption reach?",
                            "about": ["hormuz-test-company"]}],
    }
    base.update(over)
    return base


def figure(raw, fig_id):
    return next(f for f in raw["figures"] if f["id"] == fig_id)


class Refusals(unittest.TestCase):
    def refused(self, raw, *fragments):
        with self.assertRaises(hc.HormuzRefused) as caught:
            hc.check_card(raw, "card", TRANSMISSION)
        for fragment in fragments:
            self.assertIn(fragment, str(caught.exception))
        return str(caught.exception)


class ValidCard(Refusals):
    def test_a_valid_card_passes(self):
        raw = card()
        self.assertEqual(hc.check_card(raw, "card", TRANSMISSION), raw)

    def test_unknown_or_missing_top_fields_are_refused(self):
        raw = card()
        del raw["falsifier"]
        self.refused(raw, "card", "expected exactly the listed fields")
        self.refused(card(extra="x"), "expected exactly the listed fields")

    def test_card_version_is_fixed(self):
        self.refused(card(card_version="hormuz-card-0.2"), "card.card_version")


class OwnerDecisions(Refusals):
    def test_a_status_other_than_proposed_by_ai_is_an_owner_decision(self):
        for status in ("accepted", "rejected", "approved_by_owner"):
            self.refused(card(status=status), "card.status", "owner decision")

    def test_an_effect_state_other_than_may_be_affected_is_an_owner_decision(self):
        for state in ("affected", "not_affected", "confirmed"):
            self.refused(card(effect_state=state), "card.effect_state", "owner decision")

    def test_a_decision_field_at_the_top_is_refused_before_the_field_set(self):
        self.refused(card(owner_decision={"status": "accepted", "decided_on": "2026-12-07"}),
                     "card.owner_decision", "owner decision")
        self.refused(card(review={"state": "reviewed", "reviewed_on": "2026-12-07"}), "card.review", "owner decision")

    def test_a_decision_field_nested_anywhere_is_refused(self):
        raw = card()
        raw["company_exposures"][0]["approved"] = True
        self.refused(raw, "card.company_exposures[0].approved", "owner decision")
        raw = card()
        raw["figures"][0]["source"]["verdict"] = "fine"
        self.refused(raw, "card.figures[0].source.verdict", "owner decision")

    def test_prose_that_records_an_owner_decision_is_refused(self):
        for text in ("If shipping is disrupted, supply may be affected, as approved by the owner.",
                     "If shipping is disrupted, supply may be affected; the owner accepted this.",
                     "If shipping is disrupted, supply may be affected (owner's decision)."):
            self.refused(card(claim=text), "card.claim", "owner decision")

    def test_an_owner_authored_file_is_not_an_ai_prepared_card(self):
        self.refused(card(prepared_by="Owner"), "card.prepared_by", "owner decision")

    def test_research_use_stays_excluded(self):
        self.refused(card(research_use="included"), "card.research_use")


class Figures(Refusals):
    def test_a_figure_needs_a_unit(self):
        raw = card()
        figure(raw, "hormuz-test-total")["unit"] = ""
        self.refused(raw, "hormuz-test-total", "unit")

    def test_a_figure_needs_a_period_or_a_scope(self):
        raw = card()
        figure(raw, "hormuz-test-total").update(period=None, scope=None)
        self.refused(raw, "hormuz-test-total", "a period or a scope")
        raw = card()
        figure(raw, "hormuz-test-reported-share")["period"] = None  # no calculation reads this one
        hc.check_card(raw, "card", TRANSMISSION)

    def test_a_reported_figure_needs_a_source_url_date_and_locator(self):
        for field, value in (("url", None), ("url", "http://example.org/r"), ("date", None), ("date", "March 2026"),
                             ("locator", ""), ("locator", None)):
            raw = card()
            figure(raw, "hormuz-test-total")["source"][field] = value
            self.refused(raw, f"hormuz-test-total.source.{field}")

    def test_a_source_date_may_be_a_month(self):
        raw = card()
        figure(raw, "hormuz-test-total")["source"]["date"] = "2026-02"
        hc.check_card(raw, "card", TRANSMISSION)

    def test_checked_on_is_a_day_not_after_preparation_or_null(self):
        raw = card()
        figure(raw, "hormuz-test-total")["source"]["checked_on"] = None
        hc.check_card(raw, "card", TRANSMISSION)
        raw = card()
        figure(raw, "hormuz-test-total")["source"]["checked_on"] = "2026-12-07"
        self.refused(raw, "hormuz-test-total.source.checked_on")

    def test_a_figure_without_a_denominator_stays_descriptive(self):
        raw = card()
        figure(raw, "hormuz-test-total")["basis"] = "share"
        self.refused(raw, "hormuz-test-total.basis", "descriptive")

    def test_a_descriptive_figure_carries_no_denominator(self):
        raw = card()
        figure(raw, "hormuz-test-reported-share")["basis"] = "descriptive"
        self.refused(raw, "hormuz-test-reported-share.basis")

    def test_a_share_is_a_percent_or_a_fraction(self):
        raw = card()
        figure(raw, "hormuz-test-reported-share")["unit"] = "million tonnes"
        self.refused(raw, "hormuz-test-reported-share.unit")
        raw = card()
        figure(raw, "hormuz-test-reported-share")["value"] = "125"
        self.refused(raw, "hormuz-test-reported-share.value")

    def test_a_fraction_value_needs_the_fraction_unit(self):
        raw = card()
        figure(raw, "hormuz-test-reported-share").update(value="1/4", unit="fraction")
        hc.check_card(raw, "card", TRANSMISSION)
        raw = card()
        figure(raw, "hormuz-test-reported-share")["value"] = "1/4"
        self.refused(raw, "hormuz-test-reported-share.value")
        raw = card()
        figure(raw, "hormuz-test-reported-share").update(value="5/4", unit="fraction")
        self.refused(raw, "hormuz-test-reported-share.value")

    def test_a_value_is_an_exact_decimal_string(self):
        for value in (20, "20.", "-3", "1e3", "1,781", ""):
            raw = card()
            figure(raw, "hormuz-test-total")["value"] = value
            self.refused(raw, "hormuz-test-total.value")

    def test_a_denominator_names_another_figure_of_the_card(self):
        raw = card()
        figure(raw, "hormuz-test-reported-share")["denominator"]["figure"] = "hormuz-test-missing"
        self.refused(raw, "hormuz-test-reported-share.denominator.figure")
        raw = card()
        figure(raw, "hormuz-test-reported-share")["denominator"]["figure"] = "hormuz-test-reported-share"
        self.refused(raw, "hormuz-test-reported-share.denominator.figure")

    def test_a_blank_denominator_must_be_an_open_question(self):
        raw = card()
        figure(raw, "hormuz-test-reported-share")["denominator"]["figure"] = None
        self.refused(raw, "hormuz-test-reported-share.denominator", "open question")
        raw["open_questions"][0]["about"].append("hormuz-test-reported-share")
        hc.check_card(raw, "card", TRANSMISSION)

    def test_a_calculated_share_must_recompute_exactly(self):
        raw = card()
        figure(raw, "hormuz-test-computed-share")["value"] = "26"
        self.refused(raw, "hormuz-test-computed-share.value", "does not recompute")

    def test_a_calculated_share_rounds_half_to_even_at_its_places(self):
        raw = card()
        figure(raw, "hormuz-test-part")["value"] = "6.3"
        figure(raw, "hormuz-test-total")["value"] = "19"
        figure(raw, "hormuz-test-computed-share")["value"] = "33"  # 6.3 / 19 = 33.157...%
        hc.check_card(raw, "card", TRANSMISSION)
        figure(raw, "hormuz-test-computed-share")["calculation"]["places"] = 1
        self.refused(raw, "hormuz-test-computed-share.value")
        figure(raw, "hormuz-test-computed-share")["value"] = "33.2"
        hc.check_card(raw, "card", TRANSMISSION)

    def test_calculated_inputs_share_a_unit_and_a_period(self):
        raw = card()
        figure(raw, "hormuz-test-part")["unit"] = "thousand tonnes"
        self.refused(raw, "hormuz-test-computed-share.calculation", "unit")
        raw = card()
        figure(raw, "hormuz-test-part")["period"] = "2023"
        self.refused(raw, "hormuz-test-computed-share.calculation", "period")

    def test_a_calculated_figure_has_no_source_and_a_reported_one_no_calculation(self):
        raw = card()
        figure(raw, "hormuz-test-computed-share")["source"] = dict(SOURCE)
        self.refused(raw, "hormuz-test-computed-share.source")
        raw = card()
        figure(raw, "hormuz-test-total")["calculation"] = figure(card(), "hormuz-test-computed-share")["calculation"]
        self.refused(raw, "hormuz-test-total.calculation")

    def test_an_approximate_calculation_needs_its_note(self):
        raw = card()
        figure(raw, "hormuz-test-computed-share")["calculation"].update(approximate=True, note=None)
        self.refused(raw, "hormuz-test-computed-share.calculation.note")


class Exposures(Refusals):
    def test_direction_is_may_gain_or_may_lose(self):
        for direction in ("gains", "May gain", "may benefit", None):
            raw = card()
            raw["sector_exposures"][0]["direction"] = direction
            self.refused(raw, "hormuz-test-sector.direction", "may gain or may lose")

    def test_role_reason_and_flip_condition_are_required(self):
        for field in ("role", "reason", "flip_condition"):
            raw = card()
            raw["company_exposures"][0][field] = ""
            self.refused(raw, f"hormuz-test-company.{field}")

    def test_evidence_names_figures_or_passages_of_the_card(self):
        raw = card()
        raw["sector_exposures"][0]["evidence"] = ["hormuz-test-elsewhere"]
        self.refused(raw, "hormuz-test-sector.evidence")

    def test_an_exposure_figure_must_be_a_share_never_a_descriptive_figure(self):
        raw = card()
        raw["company_exposures"][0]["exposure_figure"] = "hormuz-test-total"
        self.refused(raw, "hormuz-test-company.exposure_figure", "descriptive")
        raw = card()
        raw["company_exposures"][0]["exposure_figure"] = "hormuz-test-reported-share"
        hc.check_card(raw, "card", TRANSMISSION)

    def test_an_empty_exposure_figure_must_be_an_open_question(self):
        raw = card()
        raw["open_questions"][0]["about"] = []
        self.refused(raw, "hormuz-test-company.exposure_figure", "open question")

    def test_an_open_question_is_about_items_of_the_card(self):
        raw = card()
        raw["open_questions"][0]["about"].append("hormuz-test-nowhere")
        self.refused(raw, "hormuz-test-question.about")


class Text(Refusals):
    def test_reasoning_steps_are_conditional(self):
        raw = card()
        raw["conditional_reasoning"][1] = "Buyers turn to producers elsewhere."
        self.refused(raw, "card.conditional_reasoning[1]", "If")

    def test_the_claim_is_conditional(self):
        self.refused(card(claim="Supply of the product is affected by the disruption."), "card.claim", "conditional")

    def test_prose_refuses_causal_and_forecast_phrasing(self):
        for text in ("If shipping is disrupted, supply may be affected due to the closure.",
                     "If shipping is disrupted, supply may be affected and prices will move."):
            message = self.refused(card(claim=text), "card.claim")
            self.assertNotIn(text, message)

    def test_prose_holds_no_figures_but_years(self):
        self.refused(card(claim="If shipping is disrupted, the 67% urea share may be affected."), "card.claim",
                     "numbers belong to the figures")
        hc.check_card(card(claim="If shipping is disrupted as in 2024, supply may be affected."), "card",
                      TRANSMISSION)

    def test_source_titles_and_locators_may_quote_digits(self):
        raw = card()
        figure(raw, "hormuz-test-total")["source"]["locator"] = 'PDF page 7, chart "16 million tonnes"'
        hc.check_card(raw, "card", TRANSMISSION)

    def test_a_refusal_names_the_field_never_the_text(self):
        text = "If shipping is disrupted, supply may be affected because of a secret reason."
        message = self.refused(card(claim=text), "card.claim")
        self.assertNotIn("secret", message)


class IdsAndTitles(Refusals):
    def test_every_id_carries_hormuz(self):
        self.refused(card(id="test-card"), "card.id", "hormuz")
        raw = card()
        raw["figures"][0]["id"] = "test-total"
        self.refused(raw, "hormuz")
        raw = card()
        raw["open_questions"][0]["id"] = "question-1"
        self.refused(raw, "hormuz")
        self.refused(card(anchor={"id": "test-2026-03-10", "kind": "report"}), "card.anchor.id", "hormuz")

    def test_ids_are_unique_within_a_card(self):
        raw = card()
        raw["passages"][0]["id"] = "hormuz-test-total"
        self.refused(raw, "hormuz-test-total", "repeated")

    def test_the_title_carries_hormuz(self):
        self.refused(card(title="A test card"), "card.title", "Hormuz")

    def test_the_anchor_kind_is_listed(self):
        self.refused(card(anchor={"id": ANCHOR_ID, "kind": "rumour"}), "card.anchor.kind")


class Transmission(Refusals):
    def test_a_transmission_ref_names_an_existing_item(self):
        self.refused(card(transmission_refs=["helium"]), "card.transmission_refs[0]")
        hc.check_card(card(transmission_refs=[]), "card", TRANSMISSION)

    def test_transmission_refs_are_not_repeated(self):
        self.refused(card(transmission_refs=["agriculture", "agriculture"]), "card.transmission_refs")

    def test_transmission_ids_come_from_the_existing_loader_unchanged(self):
        self.assertEqual(hc.transmission_ids(FUELS_CONTENT), fuels_mechanisms.SECTOR_IDS)

    def test_an_absent_transmission_file_gives_no_ids(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(hc.transmission_ids(Path(folder)), ())


def write_folder(root: Path, cards: list[dict], *, anchors=None) -> dict:
    entries: dict[str, list] = {}
    for raw in cards:
        name = f"hormuz-card-{raw['id'][len('hormuz-'):]}-v{raw['version']}.json"
        (root / name).write_text(json.dumps(raw, indent=2), encoding="utf-8")
        entries.setdefault(raw["id"], []).append({"version": raw["version"], "file": name,
                                                  "sha256": hc.card_sha256(raw)})
    index = {"index_version": "hormuz-report-index-0.1", "id": "hormuz-report-index",
             "title": "Hormuz report index (test)", "anchors": anchors or [dict(ANCHOR)],
             "cards": [{"id": card_id, "anchor": ANCHOR_ID, "versions": versions}
                       for card_id, versions in entries.items()]}
    (root / hc.INDEX_FILE).write_text(json.dumps(index, indent=2), encoding="utf-8")
    return index


class Report(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def refused(self, *fragments):
        with self.assertRaises(hc.HormuzRefused) as caught:
            hc.load_report(self.root, TRANSMISSION)
        for fragment in fragments:
            self.assertIn(fragment, str(caught.exception))

    def test_the_index_and_its_cards_load(self):
        second = card(version=2, previous_version=1)
        write_folder(self.root, [card(), second])
        report = hc.load_report(self.root, TRANSMISSION)
        self.assertEqual([c["version"] for c in report["cards"]["hormuz-test"]], [1, 2])
        self.assertEqual(report["index"]["anchors"][0]["id"], ANCHOR_ID)

    def test_a_changed_card_is_refused_by_its_hash(self):
        write_folder(self.root, [card()])
        path = self.root / "hormuz-card-test-v1.json"
        changed = json.loads(path.read_text(encoding="utf-8"))
        changed["falsifier"] = "The claim would not hold if cargoes keep arriving on time."
        path.write_text(json.dumps(changed), encoding="utf-8")
        self.refused("hormuz-card-test-v1.json", "SHA-256")

    def test_the_hash_ignores_key_order_whitespace_and_line_endings(self):
        raw = card()
        reordered = dict(reversed(list(raw.items())))
        self.assertEqual(hc.card_sha256(raw), hc.card_sha256(reordered))
        write_folder(self.root, [raw])
        path = self.root / "hormuz-card-test-v1.json"
        path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n"))
        hc.load_report(self.root, TRANSMISSION)

    def test_a_card_file_missing_from_the_index_is_refused(self):
        write_folder(self.root, [card()])
        (self.root / "hormuz-card-stray-v1.json").write_text(json.dumps(card(id="hormuz-stray")), encoding="utf-8")
        self.refused("not in the index")

    def test_a_listed_file_that_is_absent_is_refused(self):
        write_folder(self.root, [card()])
        (self.root / "hormuz-card-test-v1.json").unlink()
        self.refused("hormuz-card-test-v1.json", "cannot be read")

    def test_the_card_names_its_index_entry_and_anchor(self):
        index = write_folder(self.root, [card()])
        index["anchors"][0]["kind"] = "statement"
        (self.root / hc.INDEX_FILE).write_text(json.dumps(index), encoding="utf-8")
        self.refused("index.anchors[0].kind")
        write_folder(self.root, [card(anchor={"id": "other-hormuz-2026-01-01", "kind": "report"})])
        self.refused("anchor")

    def test_versions_are_consecutive_and_chain_their_previous_version(self):
        write_folder(self.root, [card(version=2, previous_version=1)])
        self.refused("versions")
        write_folder(self.root, [card(), card(version=2, previous_version=None)])
        self.refused("previous_version")

    def test_a_listed_file_name_follows_the_card_id_and_version(self):
        index = write_folder(self.root, [card()])
        (self.root / "hormuz-card-test-v1.json").rename(self.root / "hormuz-card-other-v1.json")
        index["cards"][0]["versions"][0]["file"] = "hormuz-card-other-v1.json"
        (self.root / hc.INDEX_FILE).write_text(json.dumps(index), encoding="utf-8")
        self.refused("file")

    def test_the_index_title_and_ids_carry_hormuz(self):
        index = write_folder(self.root, [card()])
        broken = copy.deepcopy(index)
        broken["title"] = "Report index"
        (self.root / hc.INDEX_FILE).write_text(json.dumps(broken), encoding="utf-8")
        self.refused("index.title", "Hormuz")
        broken = copy.deepcopy(index)
        broken["id"] = "report-index"
        (self.root / hc.INDEX_FILE).write_text(json.dumps(broken), encoding="utf-8")
        self.refused("index.id", "hormuz")

    def test_the_index_holds_no_owner_decision(self):
        index = write_folder(self.root, [card()])
        index["cards"][0]["decision"] = "accepted"
        (self.root / hc.INDEX_FILE).write_text(json.dumps(index), encoding="utf-8")
        self.refused("owner decision")

    def test_repeated_json_keys_are_refused(self):
        write_folder(self.root, [card()])
        path = self.root / "hormuz-card-test-v1.json"
        text = path.read_text(encoding="utf-8")
        path.write_text(text.replace('"version": 1,', '"version": 1, "version": 1,', 1), encoding="utf-8")
        self.refused("strict JSON")

    def test_the_local_validator_reports_ok_or_failed(self):
        write_folder(self.root, [card()])
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(hc.main([str(self.root)], transmission=TRANSMISSION), 0)
        self.assertIn("OK", out.getvalue())
        (self.root / "hormuz-card-test-v1.json").write_text("{}", encoding="utf-8")
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(hc.main([str(self.root)], transmission=TRANSMISSION), 1)
        self.assertTrue(out.getvalue().startswith("Failed: "))


if __name__ == "__main__":
    unittest.main()
