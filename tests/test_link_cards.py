"""The link-card schema and its local validator (hormuz-card-0.2, hormuz-card-index-0.2), on SYNTHETIC cards.

A card is prepared by the assistant and is always proposed_by_ai. It may be affected when every step of its path rests
on direct evidence (a reported figure or a passage with a source, a locator and a source check), or may_be_affected
when the link is inferred; a hypothesis card may leave evidence missing only with an open question. Each exposure has
an explicit type and one of the five roles; a company exposure without a matching figure from its own filing stays
may_be_affected. Any owner decision embedded in the file is refused. The index of one anchor folder binds each card
version by the SHA-256 of its canonical JSON. The validator serves any report: a report's own naming rules (the
Hormuz report's ids and titles) are checked by that report's content test, never here.
"""
import copy
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from second_order import fuels_mechanisms
from second_order import link_cards as lc
from second_order.fuels_sources import CONTENT_DIR as FUELS_CONTENT

TRANSMISSION = frozenset({"agriculture", "chemicals"})
ANCHOR_ID = "test-report-2026-03-10"
SOURCE = {"kind": "official_publication", "publisher": "Example Agency", "title": "Example report 2026",
          "url": "https://example.org/report.pdf#page=3", "date": "2026-03-10", "locator": "PDF page 3, table 1",
          "checked_on": "2026-12-01"}
FILING = dict(SOURCE, kind="company_filing", publisher="Example Producer Inc. (annual report)",
              title="Annual report 2025", url="https://example.org/filing.htm", locator="p. 12, segment table")
ANCHOR = {"id": ANCHOR_ID, "kind": "report", "title": "Example test report", "publisher": "Example Agency",
          "date": "2026-03-10", "url": "https://example.org/report.pdf"}
ROLES = ("regional_producer", "producer_elsewhere", "distributor", "user", "substitute")


def reported(fig_id, value, *, unit="million tonnes", basis="descriptive", denominator=None, source=None, **over):
    figure = {"id": fig_id, "kind": "reported", "label": "Cargo shipped from the test region in 2024", "value": value,
              "unit": unit, "period": "2024", "scope": "All cargo", "basis": basis, "denominator": denominator,
              "source": dict(source or SOURCE), "calculation": None}
    figure.update(over)
    return figure


def figures():
    return [
        reported("card-test-total", "20"),
        reported("card-test-part", "5", scope="One product"),
        reported("card-test-reported-share", "25", unit="percent", basis="share", scope="One product",
                 denominator={"figure": "card-test-total", "label": "Cargo shipped from the test region"}),
        {"id": "card-test-computed-share", "kind": "calculated", "label": "Computed share of the product",
         "value": "25", "unit": "percent", "period": "2024", "scope": "One product against all cargo",
         "basis": "share", "denominator": {"figure": "card-test-total", "label": "Cargo shipped from the region"},
         "source": None, "calculation": {"formula": "share_percent", "numerator": "card-test-part", "places": 0,
                                         "approximate": False,
                                         "note": "Computed by this project from the two cited figures."}},
    ]


def filing_figures(publisher="Example Producer Inc. (annual report)"):
    """A company's own filing: its sales and the share of them that passes the strait."""
    source = dict(FILING, publisher=publisher)
    return [
        reported("card-test-company-sales", "800", unit="US$ million", scope="Example Producer sales",
                 source=source),
        reported("card-test-company-share", "40", unit="percent", basis="share",
                 scope="Example Producer sales shipped through the strait", source=source,
                 denominator={"figure": "card-test-company-sales", "label": "Example Producer sales"}),
    ]


def exposure(exp_id, kind, name, role, direction, **over):
    item = {"id": exp_id, "type": kind, "name": name, "role": role, "direction": direction,
            "effect_state": "may_be_affected", "reason": "If supply tightens, its costs or sales can change.",
            "flip_condition": "If it bought ahead or holds contracts, the effect can be delayed.",
            "evidence": ["card-test-reported-share"], "exposure_figure": None}
    item.update(over)
    return item


def card(**over):
    base = {
        "card_version": "hormuz-card-0.2", "id": "card-test", "version": 1, "previous_version": None,
        "title": "A test card", "anchor": {"id": ANCHOR_ID, "kind": "report"},
        "prepared_by": "Claude (AI-prepared)", "prepared_on": "2026-12-06", "status": "proposed_by_ai",
        "effect_state": "may_be_affected", "research_use": "excluded",
        "claim": "If shipping through the strait is disrupted, supply of the product may be affected.",
        "path": [{"id": "card-test-step-input", "step": "The product is made from a feedstock.",
                  "evidence": ["card-test-passage"]},
                 {"id": "card-test-step-route", "step": "Much of the product leaves the region by sea.",
                  "evidence": ["card-test-reported-share"]}],
        "conditional_reasoning": ["If ships wait to pass, cargoes can arrive late.",
                                  "When supply tightens, buyers can turn to producers elsewhere."],
        "falsifier": "The claim would not hold if cargoes keep arriving on their usual schedule.",
        "transmission_refs": ["agriculture"],
        "exposures": [exposure("card-test-sector", "sector", "Buyers of the product", "user", "may lose"),
                      exposure("card-test-company", "company", "Example Producer Inc.", "producer_elsewhere",
                               "may gain", evidence=["card-test-passage"])],
        "figures": figures(),
        "passages": [{"id": "card-test-passage",
                      "states": "The agency's report states that the product is made from a feedstock.",
                      "source": dict(SOURCE)}],
        "open_questions": [{"id": "card-test-question",
                            "question": "How much of the producer's sales would a disruption reach?",
                            "about": ["card-test-company"]}],
    }
    base.update(over)
    return base


def figure(raw, fig_id):
    return next(f for f in raw["figures"] if f["id"] == fig_id)


def item(raw, group, item_id):
    return next(i for i in raw[group] if i["id"] == item_id)


class Refusals(unittest.TestCase):
    def passes(self, raw):
        self.assertEqual(lc.check_card(raw, "card", TRANSMISSION), raw)

    def refused(self, raw, *fragments):
        with self.assertRaises(lc.LinkCardRefused) as caught:
            lc.check_card(raw, "card", TRANSMISSION)
        for fragment in fragments:
            self.assertIn(fragment, str(caught.exception))
        return str(caught.exception)


class ValidCard(Refusals):
    def test_a_valid_card_passes(self):
        self.passes(card())

    def test_unknown_or_missing_top_fields_are_refused(self):
        raw = card()
        del raw["falsifier"]
        self.refused(raw, "card", "expected exactly the listed fields")
        self.refused(card(extra="x"), "expected exactly the listed fields")

    def test_card_version_is_fixed(self):
        self.refused(card(card_version="hormuz-card-0.1"), "card.card_version")


class EffectStates(Refusals):
    def test_a_draft_is_affected_or_may_be_affected_and_always_proposed_by_ai(self):
        self.passes(card(effect_state="affected"))
        self.passes(card(effect_state="may_be_affected"))
        for state in ("affected", "may_be_affected"):
            self.refused(card(effect_state=state, status="accepted"), "card.status", "owner decision")

    def test_any_other_effect_state_is_an_owner_decision(self):
        for state in ("confirmed", "not_affected", "rejected"):
            self.refused(card(effect_state=state), "card.effect_state", "owner decision")

    def test_an_affected_card_needs_direct_evidence_on_every_step(self):
        raw = card(effect_state="affected")
        item(raw, "path", "card-test-step-route")["evidence"] = []
        raw["open_questions"][0]["about"].append("card-test-step-route")
        self.refused(raw, "card-test-step-route.evidence", "direct evidence")

    def test_a_calculated_figure_is_not_direct_evidence(self):
        raw = card(effect_state="affected")
        item(raw, "path", "card-test-step-route")["evidence"] = ["card-test-computed-share"]
        self.refused(raw, "card-test-step-route.evidence", "direct evidence")
        raw["effect_state"] = "may_be_affected"
        self.passes(raw)

    def test_a_source_not_checked_at_its_locator_is_not_direct_evidence(self):
        raw = card(effect_state="affected")
        raw["passages"][0]["source"]["checked_on"] = None
        self.refused(raw, "card-test-step-input.evidence", "direct evidence")
        raw["effect_state"] = "may_be_affected"
        self.passes(raw)

    def test_a_hypothesis_card_may_leave_a_step_without_evidence_only_with_an_open_question(self):
        raw = card()
        item(raw, "path", "card-test-step-route")["evidence"] = []
        self.refused(raw, "card-test-step-route.evidence", "open question")
        raw["open_questions"][0]["about"].append("card-test-step-route")
        self.passes(raw)

    def test_a_path_has_at_least_two_steps_each_in_prose(self):
        raw = card()
        raw["path"] = raw["path"][:1]
        self.refused(raw, "card.path")
        raw = card()
        raw["path"][0]["step"] = "Two thirds of the product, 67%, is made from a feedstock."
        self.refused(raw, "card-test-step-input.step", "numbers belong to the figures")


class OwnerDecisions(Refusals):
    def test_a_status_other_than_proposed_by_ai_is_an_owner_decision(self):
        for status in ("accepted", "rejected", "approved_by_owner"):
            self.refused(card(status=status), "card.status", "owner decision")

    def test_a_decision_field_at_the_top_is_refused_before_the_field_set(self):
        self.refused(card(owner_decision={"status": "accepted", "decided_on": "2026-12-07"}),
                     "card.owner_decision", "owner decision")
        self.refused(card(review={"state": "reviewed", "reviewed_on": "2026-12-07"}), "card.review", "owner decision")

    def test_a_decision_field_nested_anywhere_is_refused(self):
        raw = card()
        raw["exposures"][1]["approved"] = True
        self.refused(raw, "card.exposures[1].approved", "owner decision")
        raw = card()
        raw["figures"][0]["source"]["verdict"] = "fine"
        self.refused(raw, "card.figures[0].source.verdict", "owner decision")

    def test_prose_that_records_an_owner_decision_is_refused(self):
        for text in ("If shipping is disrupted, supply may be affected, as approved by the owner.",
                     "If shipping is disrupted, supply may be affected; the owner accepted this.",
                     "If shipping is disrupted, supply may be affected (owner's decision)."):
            self.refused(card(claim=text), "card.claim", "owner decision")

    def test_a_source_check_is_not_an_owner_decision(self):
        raw = card()
        raw["passages"][0]["source"] = dict(FILING, checked_on="2026-12-06")
        self.passes(raw)

    def test_an_owner_authored_file_is_not_an_ai_prepared_card(self):
        self.refused(card(prepared_by="Owner"), "card.prepared_by", "owner decision")

    def test_research_use_stays_excluded(self):
        self.refused(card(research_use="included"), "card.research_use")


class Exposures(Refusals):
    def test_each_exposure_has_an_explicit_type(self):
        for kind in ("region", "Company", None):
            raw = card()
            raw["exposures"][0]["type"] = kind
            self.refused(raw, "card-test-sector.type", "sector or company")
        raw = card()
        del raw["exposures"][0]["type"]
        self.refused(raw, "card-test-sector", "expected exactly the listed fields")

    def test_each_role_is_one_of_the_five_approved_roles(self):
        for role in ROLES:
            raw = card()
            raw["exposures"][0]["role"] = role
            self.passes(raw)
        for role in ("Buyer", "alternative supplier", "processor", ""):
            raw = card()
            raw["exposures"][0]["role"] = role
            self.refused(raw, "card-test-sector.role", "one of the five roles")

    def test_an_exposure_is_affected_or_may_be_affected_only(self):
        raw = card()
        raw["exposures"][0]["effect_state"] = "confirmed"
        self.refused(raw, "card-test-sector.effect_state", "owner decision")

    def test_an_affected_sector_exposure_needs_direct_evidence(self):
        raw = card()
        raw["exposures"][0].update(effect_state="affected", evidence=["card-test-reported-share"])
        self.passes(raw)
        raw["exposures"][0]["evidence"] = ["card-test-computed-share"]
        self.refused(raw, "card-test-sector.evidence", "direct evidence")

    def test_a_company_without_a_figure_from_its_filing_stays_may_be_affected(self):
        raw = card()
        raw["exposures"][1]["effect_state"] = "affected"
        self.refused(raw, "card-test-company.effect_state", "may_be_affected")

    def test_a_company_affected_on_a_share_from_its_own_filing_passes(self):
        raw = card(figures=figures() + filing_figures())
        raw["exposures"][1].update(effect_state="affected", exposure_figure="card-test-company-share",
                                   evidence=["card-test-company-share"])
        self.passes(raw)

    def test_a_company_figure_from_another_source_keeps_it_may_be_affected(self):
        raw = card(figures=figures() + filing_figures())
        raw["exposures"][1].update(effect_state="affected", exposure_figure="card-test-reported-share",
                                   evidence=["card-test-reported-share"])
        self.refused(raw, "card-test-company.effect_state", "filing")
        raw = card(figures=figures() + filing_figures(publisher="Another Company plc (annual report)"))
        raw["exposures"][1].update(effect_state="affected", exposure_figure="card-test-company-share",
                                   evidence=["card-test-company-share"])
        self.refused(raw, "card-test-company.effect_state", "filing")

    def test_a_company_figure_must_be_checked_at_its_locator_to_be_affected(self):
        raw = card(figures=figures() + filing_figures())
        figure(raw, "card-test-company-share")["source"]["checked_on"] = None
        raw["exposures"][1].update(effect_state="affected", exposure_figure="card-test-company-share",
                                   evidence=["card-test-company-share"])
        self.refused(raw, "card-test-company")

    def test_direction_is_may_gain_or_may_lose(self):
        for direction in ("gains", "May gain", "may benefit", None):
            raw = card()
            raw["exposures"][0]["direction"] = direction
            self.refused(raw, "card-test-sector.direction", "may gain or may lose")

    def test_name_reason_and_flip_condition_are_required(self):
        for field in ("name", "reason", "flip_condition"):
            raw = card()
            raw["exposures"][1][field] = ""
            self.refused(raw, f"card-test-company.{field}")

    def test_evidence_names_figures_or_passages_of_the_card(self):
        raw = card()
        raw["exposures"][0]["evidence"] = ["card-test-elsewhere"]
        self.refused(raw, "card-test-sector.evidence")

    def test_an_exposure_without_evidence_needs_an_open_question(self):
        raw = card()
        raw["exposures"][0]["evidence"] = []
        self.refused(raw, "card-test-sector.evidence", "open question")
        raw["open_questions"][0]["about"].append("card-test-sector")
        self.passes(raw)

    def test_an_exposure_figure_must_be_a_share_never_a_descriptive_figure(self):
        raw = card()
        raw["exposures"][1]["exposure_figure"] = "card-test-total"
        self.refused(raw, "card-test-company.exposure_figure", "descriptive")
        raw["exposures"][1]["exposure_figure"] = "card-test-reported-share"
        self.passes(raw)

    def test_an_empty_company_exposure_figure_must_be_an_open_question(self):
        raw = card()
        raw["open_questions"][0]["about"] = []
        self.refused(raw, "card-test-company.exposure_figure", "open question")

    def test_an_open_question_is_about_items_of_the_card(self):
        raw = card()
        raw["open_questions"][0]["about"].append("card-test-nowhere")
        self.refused(raw, "card-test-question.about")


class Figures(Refusals):
    def test_a_figure_needs_a_unit(self):
        raw = card()
        figure(raw, "card-test-total")["unit"] = ""
        self.refused(raw, "card-test-total", "unit")

    def test_a_figure_needs_a_period_or_a_scope(self):
        raw = card()
        figure(raw, "card-test-total").update(period=None, scope=None)
        self.refused(raw, "card-test-total", "a period or a scope")
        raw = card()
        figure(raw, "card-test-reported-share")["period"] = None  # no calculation reads this one
        self.passes(raw)

    def test_a_reported_figure_needs_a_source_url_date_locator_and_kind(self):
        for field, value in (("url", None), ("url", "http://example.org/r"), ("date", None), ("date", "March 2026"),
                             ("locator", ""), ("locator", None), ("kind", "blog"), ("kind", None)):
            raw = card()
            figure(raw, "card-test-total")["source"][field] = value
            self.refused(raw, f"card-test-total.source.{field}")

    def test_a_source_date_may_be_a_year_a_month_or_a_day(self):
        for value in ("2021", "2026-02", "2026-02-25"):
            raw = card()
            figure(raw, "card-test-total")["source"]["date"] = value
            self.passes(raw)

    def test_checked_on_is_a_day_not_after_preparation_or_null(self):
        raw = card()
        figure(raw, "card-test-total")["source"]["checked_on"] = None
        self.passes(raw)
        raw = card()
        figure(raw, "card-test-total")["source"]["checked_on"] = "2026-12-07"
        self.refused(raw, "card-test-total.source.checked_on")

    def test_a_figure_without_a_denominator_stays_descriptive(self):
        raw = card()
        figure(raw, "card-test-total")["basis"] = "share"
        self.refused(raw, "card-test-total.basis", "descriptive")

    def test_a_descriptive_figure_carries_no_denominator(self):
        raw = card()
        figure(raw, "card-test-reported-share")["basis"] = "descriptive"
        self.refused(raw, "card-test-reported-share.basis")

    def test_a_share_is_a_percent_or_a_fraction(self):
        raw = card()
        figure(raw, "card-test-reported-share")["unit"] = "million tonnes"
        self.refused(raw, "card-test-reported-share.unit")
        raw = card()
        figure(raw, "card-test-reported-share")["value"] = "125"
        self.refused(raw, "card-test-reported-share.value")

    def test_a_fraction_value_needs_the_fraction_unit(self):
        raw = card()
        figure(raw, "card-test-reported-share").update(value="1/4", unit="fraction")
        self.passes(raw)
        raw = card()
        figure(raw, "card-test-reported-share")["value"] = "1/4"
        self.refused(raw, "card-test-reported-share.value")
        raw = card()
        figure(raw, "card-test-reported-share").update(value="5/4", unit="fraction")
        self.refused(raw, "card-test-reported-share.value")

    def test_a_value_is_an_exact_decimal_string(self):
        for value in (20, "20.", "-3", "1e3", "1,781", ""):
            raw = card()
            figure(raw, "card-test-total")["value"] = value
            self.refused(raw, "card-test-total.value")

    def test_a_denominator_names_another_figure_of_the_card(self):
        raw = card()
        figure(raw, "card-test-reported-share")["denominator"]["figure"] = "card-test-missing"
        self.refused(raw, "card-test-reported-share.denominator.figure")
        raw = card()
        figure(raw, "card-test-reported-share")["denominator"]["figure"] = "card-test-reported-share"
        self.refused(raw, "card-test-reported-share.denominator.figure")

    def test_a_blank_denominator_must_be_an_open_question(self):
        raw = card()
        figure(raw, "card-test-reported-share")["denominator"]["figure"] = None
        self.refused(raw, "card-test-reported-share.denominator", "open question")
        raw["open_questions"][0]["about"].append("card-test-reported-share")
        self.passes(raw)

    def test_a_calculated_share_must_recompute_exactly(self):
        raw = card()
        figure(raw, "card-test-computed-share")["value"] = "26"
        self.refused(raw, "card-test-computed-share.value", "does not recompute")

    def test_a_calculated_share_rounds_half_to_even_at_its_places(self):
        raw = card()
        figure(raw, "card-test-part")["value"] = "6.3"
        figure(raw, "card-test-total")["value"] = "19"
        figure(raw, "card-test-computed-share")["value"] = "33"  # 6.3 / 19 = 33.157...%
        self.passes(raw)
        figure(raw, "card-test-computed-share")["calculation"]["places"] = 1
        self.refused(raw, "card-test-computed-share.value")
        figure(raw, "card-test-computed-share")["value"] = "33.2"
        self.passes(raw)

    def test_calculated_inputs_share_a_unit_and_a_period(self):
        raw = card()
        figure(raw, "card-test-part")["unit"] = "thousand tonnes"
        self.refused(raw, "card-test-computed-share.calculation", "unit")
        raw = card()
        figure(raw, "card-test-part")["period"] = "2023"
        self.refused(raw, "card-test-computed-share.calculation", "period")

    def test_a_calculated_figure_has_no_source_and_a_reported_one_no_calculation(self):
        raw = card()
        figure(raw, "card-test-computed-share")["source"] = dict(SOURCE)
        self.refused(raw, "card-test-computed-share.source")
        raw = card()
        figure(raw, "card-test-total")["calculation"] = figure(card(), "card-test-computed-share")["calculation"]
        self.refused(raw, "card-test-total.calculation")

    def test_an_approximate_calculation_needs_its_note(self):
        raw = card()
        figure(raw, "card-test-computed-share")["calculation"].update(approximate=True, note=None)
        self.refused(raw, "card-test-computed-share.calculation.note")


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
        self.passes(card(claim="If shipping is disrupted as in 2024, supply may be affected."))

    def test_source_titles_and_locators_may_quote_digits(self):
        raw = card()
        figure(raw, "card-test-total")["source"]["locator"] = 'PDF page 7, chart "16 million tonnes"'
        self.passes(raw)

    def test_a_refusal_names_the_field_never_the_text(self):
        text = "If shipping is disrupted, supply may be affected because of a secret reason."
        message = self.refused(card(claim=text), "card.claim")
        self.assertNotIn("secret", message)


class IdsAndTitles(Refusals):
    def test_every_id_is_lower_case_words_joined_by_single_hyphens(self):
        self.refused(card(id="Card-Test"), "card.id", "lower-case id")
        raw = card()
        raw["figures"][0]["id"] = "card_test_total"
        self.refused(raw, "card.figures[0].id", "lower-case id")
        raw = card()
        raw["path"][0]["id"] = "card--step"
        self.refused(raw, "card.path[0].id", "lower-case id")
        raw = card()
        raw["open_questions"][0]["id"] = "question 1"
        self.refused(raw, "card.open_questions[0].id", "lower-case id")
        self.refused(card(anchor={"id": "Test-2026-03-10", "kind": "report"}), "card.anchor.id", "lower-case id")
        self.refused(card(id="a" * 101), "card.id", "lower-case id")

    def test_ids_and_titles_need_not_name_a_place(self):
        """The generic validator serves any report; no id or title has to carry the Hormuz report's place."""
        self.passes(card(id="test-card", title="A test card"))
        self.passes(card(anchor={"id": "test-2026-03-10", "kind": "report"}))

    def test_ids_are_unique_within_a_card(self):
        raw = card()
        raw["passages"][0]["id"] = "card-test-total"
        self.refused(raw, "card-test-total", "repeated")

    def test_the_title_is_non_empty_text_and_may_carry_digits(self):
        self.refused(card(title=""), "card.title")
        self.refused(card(title=" A test card"), "card.title")
        self.passes(card(title="A test card for 2026 and its 3 links"))

    def test_the_anchor_kind_is_listed(self):
        self.refused(card(anchor={"id": ANCHOR_ID, "kind": "rumour"}), "card.anchor.kind")


class Transmission(Refusals):
    def test_a_transmission_ref_names_an_existing_item(self):
        self.refused(card(transmission_refs=["helium"]), "card.transmission_refs[0]")
        self.passes(card(transmission_refs=[]))

    def test_transmission_refs_are_not_repeated(self):
        self.refused(card(transmission_refs=["agriculture", "agriculture"]), "card.transmission_refs")

    def test_transmission_ids_come_from_the_existing_loader_unchanged(self):
        self.assertEqual(lc.transmission_ids(FUELS_CONTENT), fuels_mechanisms.SECTOR_IDS)

    def test_an_absent_transmission_file_gives_no_ids(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(lc.transmission_ids(Path(folder)), ())


def write_folder(root: Path, cards: list[dict], *, anchor=None) -> dict:
    """One anchor folder: index.json and <card id>/v<n>.json."""
    entries: dict[str, list] = {}
    for raw in cards:
        name = f"{raw['id']}/v{raw['version']}.json"
        (root / raw["id"]).mkdir(parents=True, exist_ok=True)
        (root / name).write_text(json.dumps(raw, indent=2), encoding="utf-8")
        entries.setdefault(raw["id"], []).append({"version": raw["version"], "file": name,
                                                  "sha256": lc.card_sha256(raw)})
    index = {"index_version": "hormuz-card-index-0.2", "id": "test-link-index",
             "title": "Link cards (test)", "anchor": dict(anchor or ANCHOR),
             "cards": [{"id": card_id, "versions": versions} for card_id, versions in entries.items()]}
    (root / lc.INDEX_FILE).write_text(json.dumps(index, indent=2), encoding="utf-8")
    return index


class Report(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / ANCHOR_ID
        self.root.mkdir()

    def write_index(self, index):
        (self.root / lc.INDEX_FILE).write_text(json.dumps(index), encoding="utf-8")

    def refused(self, *fragments):
        with self.assertRaises(lc.LinkCardRefused) as caught:
            lc.load_report(self.root, TRANSMISSION)
        for fragment in fragments:
            self.assertIn(fragment, str(caught.exception))

    def test_the_index_and_its_cards_load(self):
        write_folder(self.root, [card(), card(version=2, previous_version=1)])
        report = lc.load_report(self.root, TRANSMISSION)
        self.assertEqual([c["version"] for c in report["cards"]["card-test"]], [1, 2])
        self.assertEqual(report["index"]["anchor"]["id"], ANCHOR_ID)

    def test_the_folder_is_named_after_its_anchor(self):
        write_folder(self.root, [card()])
        other = Path(self.temp.name) / "other-report-2026-03-10"
        self.root.rename(other)
        with self.assertRaises(lc.LinkCardRefused) as caught:
            lc.load_report(other, TRANSMISSION)
        self.assertIn("folder", str(caught.exception))

    def test_the_index_points_to_one_anchor_of_kind_report(self):
        index = write_folder(self.root, [card()])
        index["anchor"]["kind"] = "statement"
        self.write_index(index)
        self.refused("index.anchor.kind")

    def test_a_changed_card_is_refused_by_its_hash(self):
        write_folder(self.root, [card()])
        path = self.root / "card-test" / "v1.json"
        changed = json.loads(path.read_text(encoding="utf-8"))
        changed["falsifier"] = "The claim would not hold if cargoes keep arriving on time."
        path.write_text(json.dumps(changed), encoding="utf-8")
        self.refused("card-test/v1.json", "SHA-256")

    def test_the_hash_ignores_key_order_whitespace_and_line_endings(self):
        raw = card()
        self.assertEqual(lc.card_sha256(raw), lc.card_sha256(dict(reversed(list(raw.items())))))
        write_folder(self.root, [raw])
        path = self.root / "card-test" / "v1.json"
        path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n"))
        lc.load_report(self.root, TRANSMISSION)

    def test_a_card_file_missing_from_the_index_is_refused(self):
        write_folder(self.root, [card()])
        (self.root / "card-test" / "v2.json").write_text("{}", encoding="utf-8")
        self.refused("card-test/v2.json", "not in the index")

    def test_any_other_json_file_in_the_folder_is_refused(self):
        write_folder(self.root, [card()])
        (self.root / "notes.json").write_text("{}", encoding="utf-8")
        self.refused("notes.json", "not in the index")

    def test_a_listed_file_that_is_absent_is_refused(self):
        write_folder(self.root, [card()])
        (self.root / "card-test" / "v1.json").unlink()
        self.refused("card-test/v1.json", "cannot be read")

    def test_the_card_names_the_index_anchor(self):
        write_folder(self.root, [card(anchor={"id": "other-report-2026-01-01", "kind": "report"})])
        self.refused("anchor")

    def test_versions_are_consecutive_and_chain_their_previous_version(self):
        write_folder(self.root, [card(version=2, previous_version=1)])
        self.refused("versions")

    def test_a_second_version_names_the_first(self):
        write_folder(self.root, [card(), card(version=2, previous_version=None)])
        self.refused("previous_version")

    def test_a_listed_file_follows_the_card_id_and_version(self):
        index = write_folder(self.root, [card()])
        index["cards"][0]["versions"][0]["file"] = "card-test/version1.json"
        self.write_index(index)
        self.refused("file")

    def test_the_index_ids_are_lower_case_and_its_titles_need_not_name_a_place(self):
        index = write_folder(self.root, [card()])
        broken = copy.deepcopy(index)
        broken["id"] = "Link-Index"
        self.write_index(broken)
        self.refused("index.id", "lower-case id")
        broken = copy.deepcopy(index)
        broken["title"] = ""
        self.write_index(broken)
        self.refused("index.title")
        self.assertNotIn("Hormuz", index["title"] + index["anchor"]["title"])
        self.write_index(index)
        self.assertEqual(lc.load_report(self.root, TRANSMISSION)["index"]["id"], "test-link-index")

    def test_the_index_holds_no_owner_decision(self):
        index = write_folder(self.root, [card()])
        index["cards"][0]["decision"] = "accepted"
        self.write_index(index)
        self.refused("owner decision")

    def test_repeated_json_keys_are_refused(self):
        write_folder(self.root, [card()])
        path = self.root / "card-test" / "v1.json"
        text = path.read_text(encoding="utf-8")
        path.write_text(text.replace('"version": 1,', '"version": 1, "version": 1,', 1), encoding="utf-8")
        self.refused("strict JSON")

    def test_the_local_validator_reports_ok_or_failed(self):
        write_folder(self.root, [card()])
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(lc.main([str(self.root)], transmission=TRANSMISSION), 0)
        self.assertIn("OK", out.getvalue())
        (self.root / "card-test" / "v1.json").write_text("{}", encoding="utf-8")
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(lc.main([str(self.root)], transmission=TRANSMISSION), 1)
        self.assertTrue(out.getvalue().startswith("Failed: "))

    def test_an_invalid_transmission_file_is_reported_as_failed(self):
        """The fuels loader's own refusal (fuels_sources.FuelsRefused) is reported, never raised."""
        write_folder(self.root, [card()])
        fuels = Path(self.temp.name) / "fuels"
        fuels.mkdir()
        (fuels / "transmission.json").write_text("{}", encoding="utf-8")
        out = io.StringIO()
        real = lc.transmission_ids
        with mock.patch.object(lc, "transmission_ids", lambda: real(fuels)), redirect_stdout(out):
            self.assertEqual(lc.main([str(self.root)]), 1)
        self.assertTrue(out.getvalue().startswith("Failed: "), out.getvalue())


if __name__ == "__main__":
    unittest.main()
