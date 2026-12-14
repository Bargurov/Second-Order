// The link-card page's layout, read from the card's own fields (frontend/src/linkCardLayout.ts): which items lead the
// card as its key evidence, how each chart is captioned, which open question stands beside a bar, and the short names
// in the header and the tabs, and the names a card's drawn chain may show. The two committed UNCTAD cards come from the
// captured reply; the other cards are SYNTHETIC, built here, including one whose only evidence is text.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import {
  accessText, caption, chainNames, chartedFigures, evidenceFirst, gapText, keyEvidence, mechanismSteps, pageTitle,
  questionParts, shareFacts, shareFraction, shortPublisher, shortShare, shownValue, sourceLabel, sourcesLabel, tabTitles,
  uncertainty, wholeNote, wholesNote, type KeyBlock,
} from "../src/linkCardLayout.ts";
import { DRAWN_CHAINS } from "../src/linkCardDrawings.ts";
import type { Card, Figure, Passage, ReviewView, Source } from "../src/linkCardReviews.ts";

const view: ReviewView = JSON.parse(readFileSync(new URL("./fixtures/link-card-review-unctad-hormuz.json",
  import.meta.url), "utf8"));
const real = (id: string): Card => structuredClone(view.cards.find((item) => item.id === id)!.card);
const FERTILIZER = "hormuz-nitrogen-fertilizer";
const HELIUM = "hormuz-helium";
const figureOf = (card: Card, id: string): Figure => card.figures.find((item) => item.id === id)!;
const kinds = (blocks: KeyBlock[]) => blocks.map((block) => block.kind);
const share = (block: KeyBlock | undefined) => {
  assert.equal(block?.kind, "share");
  return block as Extract<KeyBlock, { kind: "share" }>;
};

// SYNTHETIC values only.
const SOURCE: Source = { kind: "official_publication", publisher: "Example Agency (EXA)", title: "Example review 2026",
  url: "https://example.org/review.pdf#page=4", date: "2026-02", locator: "Printed p. 4, section 2, second paragraph",
  checked_on: "2026-12-01" };
const passage = (id: string, states: string): Passage => ({ id, states, source: { ...SOURCE } });
function textOnly(): Card {
  return {
    id: "card-test-text-only", version: 1, title: "Example: a link the sources state in words", prepared_by:
      "Claude (AI-prepared)", prepared_on: "2026-12-07", status: "proposed_by_ai", effect_state: "may_be_affected",
    claim: "If the route stays closed, supply of the example product may be affected.",
    path: [
      { id: "card-test-step-made", step: "The example product is made in the region.", evidence: ["card-test-passage-made"] },
      { id: "card-test-step-route", step: "Its cargoes can leave by the closed route; the share that does is open.",
        evidence: [] },
    ],
    conditional_reasoning: ["If cargoes cannot leave, buyers can turn elsewhere."],
    falsifier: "The claim would not hold if cargoes keep leaving on schedule.", transmission_refs: [], exposures: [],
    // The validator asks for one figure at least; this one is descriptive and no step cites it, as in a card whose
    // path rests on text alone.
    figures: [{ id: "card-test-company-sales", kind: "reported", label: "Example Producer net sales", value: "800",
      unit: "US$ million", period: "Fiscal year 2025", scope: "Example Producer Inc., all segments",
      basis: "descriptive", denominator: null, source: { ...SOURCE, kind: "company_filing" }, calculation: null }],
    passages: [passage("card-test-passage-made", "The agency states that the example product is made in the region."),
      passage("card-test-passage-other", "The agency states that buyers hold some stocks.")],
    open_questions: [{ id: "card-test-question-route", question: "What share of the cargoes takes the closed route?",
      about: ["card-test-step-route"] }],
  } as Card;
}

test("the fertilizer card leads with the chain of its passage steps, then the 67% and the 1/3 in path order", () => {
  const card = real(FERTILIZER);
  const key = keyEvidence(card);
  assert.deepEqual(kinds(key.blocks), ["chain", "share", "share"]);
  const chain = key.blocks[0] as Extract<KeyBlock, { kind: "chain" }>;
  assert.deepEqual(chain.steps.map((step) => [step.number, step.passages.map((item) => item.id)]), [
    [1, ["hormuz-nitrogen-passage-iea-gas-feedstock"]], [2, ["hormuz-nitrogen-passage-iea-urea-derivative"]]]);
  assert.equal(chain.steps[0].step, card.path[0].step, "a node is the step as the card words it");
  const [urea, third] = [share(key.blocks[1]), share(key.blocks[2])];
  assert.deepEqual([urea.number, urea.figure.id, urea.shown, urea.fraction], [1,
    "hormuz-nitrogen-urea-share-gulf-seaborne-2024", "67%", 0.67]);
  assert.deepEqual([third.number, third.figure.id, third.shown], [2, "hormuz-nitrogen-global-seaborne-share-via-hormuz",
    "1/3"]);
  assert.ok(Math.abs(third.fraction - 1 / 3) < 1e-12);
  assert.equal(key.differentWholes, true, "the two shares have different wholes");
  assert.equal(key.charted, true);
  assert.deepEqual(key.open, [], "no step of this card is without evidence");
  assert.equal(urea.question, null);
  assert.equal(third.question, null);
});

test("each fertilizer caption is the card's label plus its period, and the 1/3 keeps one note under its bar", () => {
  const card = real(FERTILIZER);
  const [urea, third] = keyEvidence(card).blocks.slice(1).map(share);
  assert.equal(urea.caption,
    "Urea's share of the fertilizer transported by sea from the Persian Gulf region in 2024");
  assert.equal(urea.note, "The whole: All fertilizer types shipped by sea from the Persian Gulf region, 16 million "
    + "tonnes in 2024.");
  assert.equal(third.caption, "Share of global seaborne trade in fertilizers that passes through the Strait of Hormuz",
    "no period is stated, so the caption adds none");
  assert.equal(third.note, "The whole: Global seaborne trade in fertilizers, whose absolute tonnage the report does "
    + "not give. The source gives no year for this share.");
  assert.equal(third.wholeGiven, false);
  assert.equal(urea.wholeGiven, true);
});

test("the helium card leads with the computed share, its two sources and the strait question beside the bar", () => {
  const card = real(HELIUM);
  const key = keyEvidence(card);
  assert.deepEqual(kinds(key.blocks), ["share"], "a single passage step is no chain");
  const qatar = share(key.blocks[0]);
  assert.deepEqual([qatar.figure.id, qatar.shown, qatar.fraction, qatar.calculated, qatar.step],
    ["hormuz-helium-qatar-share-2025", "about 33%", 0.33, true, 2]);
  assert.deepEqual(qatar.parts.map((item) => item.id), ["hormuz-helium-qatar-production-2025",
    "hormuz-helium-world-production-2025"]);
  assert.deepEqual(qatar.sources.map((item) => item.locator), [
    figureOf(card, "hormuz-helium-qatar-production-2025").source!.locator,
    figureOf(card, "hormuz-helium-world-production-2025").source!.locator]);
  assert.equal(qatar.question?.id, "hormuz-helium-question-strait-share");
  assert.deepEqual(qatar.gapSteps, [3]);
  assert.equal(qatar.caption, "Qatar's share of world helium production, 2025 (estimated)",
    "the year and the estimate stay, said once");
  assert.equal(qatar.note, "The bar's length shows only Qatar's share of world helium production, estimated.");
  assert.deepEqual(key.open, [], "the strait question stands beside the bar, not again below it");
  assert.equal(key.differentWholes, false);
});

test("a card whose path rests on text alone leads with the passage the path cites first, unquoted", () => {
  const card = textOnly();
  const key = keyEvidence(card);
  assert.deepEqual(kinds(key.blocks), ["passage"]);
  const lead = key.blocks[0] as Extract<KeyBlock, { kind: "passage" }>;
  assert.deepEqual([lead.step, lead.passage.id], [1, "card-test-passage-made"]);
  assert.equal(lead.passage.states, card.passages[0].states, "the summary is the card's own, unchanged");
  assert.equal(key.charted, false);
  assert.deepEqual(key.open.map((item) => [item.question.id, item.gapSteps]), [["card-test-question-route", [2]]]);
});

test("a card whose path cites no passage still leads with its first passage", () => {
  const card = textOnly();
  card.path[0].evidence = [];
  card.open_questions[0].about = ["card-test-step-made", "card-test-step-route"];
  const key = keyEvidence(card);
  assert.deepEqual(key.blocks.map((block) => block.kind === "passage" ? [block.step, block.passage.id] : null),
    [[null, "card-test-passage-made"]]);
  assert.deepEqual(key.open.map((item) => item.gapSteps), [[1, 2]]);
});

test("two passage steps in a row make a chain instead of a key passage", () => {
  const card = textOnly();
  card.path[1].evidence = ["card-test-passage-other"];
  card.open_questions[0].about = ["card-test-passage-other"];
  assert.deepEqual(kinds(keyEvidence(card).blocks), ["chain"]);
});

test("a share cited only by an exposure, or with a value that is no share, is not charted", () => {
  const card = real(FERTILIZER);
  card.path[2].evidence = ["hormuz-nitrogen-gulf-seaborne-fertilizer-2024"];
  assert.deepEqual(keyEvidence(card).blocks.slice(1).map((block) => share(block).figure.id),
    ["hormuz-nitrogen-global-seaborne-share-via-hormuz"]);
  const odd = { ...figureOf(card, "hormuz-nitrogen-urea-share-gulf-seaborne-2024"), value: "120" };
  assert.equal(shareFraction(odd), null);
  assert.equal(shareFraction({ ...odd, unit: "million tonnes", value: "16" }), null);
  assert.equal(shareFraction({ ...odd, unit: "fraction", value: "2/0" }), null);
});

test("no more than two shares lead, in the order the path cites them", () => {
  const card = real(FERTILIZER);
  const extra = { ...figureOf(card, "hormuz-nitrogen-urea-share-gulf-seaborne-2024"), id: "card-test-extra-share" };
  card.figures.push(extra);
  card.path[0].evidence = ["card-test-extra-share"];
  const shares = keyEvidence(card).blocks.filter((block) => block.kind === "share").map((block) => share(block).figure.id);
  assert.deepEqual(shares, ["card-test-extra-share", "hormuz-nitrogen-urea-share-gulf-seaborne-2024"]);
});

test("values, captions and notes read from the figure alone", () => {
  const card = real(HELIUM);
  const world = figureOf(card, "hormuz-helium-world-production-2025");
  assert.equal(shownValue(world), "190 million cubic meters");
  assert.equal(caption({ ...world, period: null }), world.label);
  assert.equal(caption({ ...world, period: "2024" }), `${world.label} in 2024`);
  assert.equal(caption({ ...world, label: "Output, estimated", period: "2025 (estimated)" }), "Output, 2025 (estimated)",
    "a closing word the period gives in brackets is said once");
  assert.equal(caption({ ...world, label: "Output, estimated", period: "2025" }), "Output, estimated in 2025",
    "kept when the period does not say it");
  assert.equal(caption({ ...world, label: "Output, rounded", period: "2025 (estimated)" }),
    "Output, rounded, 2025 (estimated)", "kept when the period says something else");
  assert.equal(wholeNote(card, figureOf(card, "hormuz-helium-qatar-share-2025"), false), null,
    "a computed share names its parts above the bar, so it needs no note unless a question stands beside it");
});

test("a source's short name is its publisher's own abbreviation, or the publisher, and its page or year", () => {
  assert.equal(shortPublisher("UN Trade and Development (UNCTAD)"), "UNCTAD");
  assert.equal(shortPublisher("International Energy Agency (IEA)"), "IEA");
  assert.equal(shortPublisher("U.S. Geological Survey, National Minerals Information Center"), "U.S. Geological Survey");
  assert.equal(shortPublisher("U.S. Geological Survey, National Minerals Information Center", true), "USGS");
  assert.equal(shortPublisher("Example Agency", true), "Example Agency", "two capitalised words keep the name");
  assert.equal(shortPublisher("Air Products and Chemicals, Inc. (Form 10-K filed with the U.S. Securities and Exchange "
    + "Commission)"), "Air Products and Chemicals");
  const fertilizer = real(FERTILIZER);
  const helium = real(HELIUM);
  assert.equal(sourceLabel(figureOf(fertilizer, "hormuz-nitrogen-urea-share-gulf-seaborne-2024").source!), "UNCTAD, p. 7");
  assert.equal(sourceLabel(fertilizer.passages[0].source), "IEA, 2021");
  assert.equal(sourceLabel(figureOf(helium, "hormuz-helium-qatar-production-2025").source!), "USGS, p. 97",
    "an agency's source is named by its initials");
  assert.equal(sourceLabel(helium.passages[0].source), "USGS, 2026", "no page named, so the year");
  assert.equal(sourceLabel(helium.passages[1].source), "Air Products and Chemicals, p. 23", "a company keeps its name");
  assert.equal(sourcesLabel(share(keyEvidence(helium).blocks[0]).sources), "USGS, p. 97",
    "two rows of one page share one name");
  assert.equal(sourcesLabel([SOURCE, { ...SOURCE, locator: "Section 3" }]), "EXA, p. 4; EXA, 2026");
});

test("the page title and the tabs drop the prefix every card title shares", () => {
  const titles = view.cards.map((item) => item.title);
  assert.deepEqual(tabTitles(titles), ["Nitrogen fertilizer shipped from the Persian Gulf", "Helium supply from Qatar"]);
  assert.equal(pageTitle(titles), "Hormuz: two possible links");
  assert.deepEqual(tabTitles(["Example: one link", "Other: two"]), ["Example: one link", "Other: two"]);
  assert.equal(pageTitle(["Example: one link", "Other: two"]), "Two possible links from this report");
  assert.equal(pageTitle(["Example: one link"]), "Example: one possible link");
});

const chainOf = (card: Card) => keyEvidence(card).blocks.find((block) => block.kind === "chain") as
  Extract<KeyBlock, { kind: "chain" }>;
/** A card's SHA-256 as the server computes it (link_cards.card_sha256): its JSON with sorted keys, no whitespace, UTF-8. */
const cardSha256 = (card: unknown): string => {
  const canonical = (item: unknown): unknown => Array.isArray(item) ? item.map(canonical)
    : item !== null && typeof item === "object" ? Object.fromEntries(Object.keys(item).sort()
      .map((key) => [key, canonical((item as Record<string, unknown>)[key])])) : item;
  return createHash("sha256").update(JSON.stringify(canonical(card)), "utf8").digest("hex");
};
const committed = (id: string): Card => JSON.parse(readFileSync(new URL(
  `../../content/link-cards/unctad-hormuz-2026-03-10/${id}/v1.json`, import.meta.url), "utf8"));
const indexSha = (id: string): string => JSON.parse(readFileSync(new URL(
  "../../content/link-cards/unctad-hormuz-2026-03-10/index.json", import.meta.url), "utf8"))
  .cards.find((item: { id: string }) => item.id === id).versions[0].sha256;

test("the fertilizer chain is drawn as natural gas, ammonia and urea for the version whose SHA-256 it names", () => {
  const card = committed(FERTILIZER);
  assert.equal(cardSha256(card), indexSha(FERTILIZER), "this test computes a card's SHA-256 as the server does");
  assert.equal(DRAWN_CHAINS[FERTILIZER].card_sha256, indexSha(FERTILIZER), "drawn for version 1 as published");
  assert.deepEqual(chainNames(card, chainOf(card), indexSha(FERTILIZER)), ["Natural gas", "Ammonia", "Urea"]);
  const names = DRAWN_CHAINS[FERTILIZER].names;
  for (const [at, step] of card.path.slice(0, 2).entries()) {
    assert.ok(names.slice(at, at + 2).every((name) => step.step.toLowerCase().includes(name.toLowerCase())),
      `each name is in the words of the step it joins in the drawn version: ${step.id}`);
  }
});

test("SYNTHETIC: the same names in a sentence that denies the link give another SHA-256, so the steps show as worded", () => {
  const card = committed(FERTILIZER);
  card.path[0].step = "Natural gas is not the feedstock for ammonia in this synthetic test revision.";
  card.path[1].step = "Ammonia is not used to make urea in this synthetic test revision.";
  for (const [at, step] of card.path.slice(0, 2).entries()) {
    assert.ok(DRAWN_CHAINS[FERTILIZER].names.slice(at, at + 2)
      .every((name) => step.step.toLowerCase().includes(name.toLowerCase())), "the names are all still there");
  }
  const sha = cardSha256(card);
  assert.notEqual(sha, indexSha(FERTILIZER));
  assert.equal(chainNames(card, chainOf(card), sha), null, "another signature: no drawing");
});

test("any other version, or a card nobody drew, shows the steps as worded", () => {
  const later = { ...committed(FERTILIZER), version: 2, previous_version: 1,
    falsifier: "The claim would not hold if the region's shipments keep their tonnage; a synthetic revision." } as Card;
  assert.equal(chainNames(later, chainOf(later), cardSha256(later)), null, "a new version needs its own drawing");
  const moved = committed(FERTILIZER);
  moved.path[0].id = "hormuz-nitrogen-step-other";
  assert.equal(chainNames(moved, chainOf(moved), indexSha(FERTILIZER)), null, "other steps, so no drawing");
  const other = { ...committed(FERTILIZER), id: "card-test-undrawn" } as Card;
  assert.equal(chainNames(other, chainOf(other), indexSha(FERTILIZER)), null, "a card nobody drew");
  assert.ok(Object.values(DRAWN_CHAINS).every((drawing) => drawing.names.length === drawing.steps.length + 1
    && /^[0-9a-f]{64}$/.test(drawing.card_sha256)));
});

// ---------------------------------------------------------------- the reading layer

test("the fertilizer mechanism: steps 1 and 2 open their IEA passages, steps 3 and 4 point to the 67% and the 1/3 rows", () => {
  const card = real(FERTILIZER);
  const steps = mechanismSteps(card, keyEvidence(card));
  assert.deepEqual(steps.map((step) => [step.number, step.rows.map(shortShare), step.others, step.open]), [
    [1, [], ["hormuz-nitrogen-passage-iea-gas-feedstock"], false],
    [2, [], ["hormuz-nitrogen-passage-iea-urea-derivative"], false],
    // The 16 million tonnes are the 67%'s whole, shown in its row; nothing else is left for a Source control.
    [3, ["67%"], [], false],
    // The LNG passage is shown by no row, so step 4 keeps a Source control for it beside the link to the 1/3.
    [4, ["1/3"], ["hormuz-nitrogen-passage-unctad-lng"], false],
  ]);
  assert.deepEqual(steps.map((step) => step.step), card.path.map((step) => step.step), "every step as the card words it");
  assert.deepEqual([...chartedFigures(keyEvidence(card)).keys()], ["hormuz-nitrogen-urea-share-gulf-seaborne-2024",
    "hormuz-nitrogen-gulf-seaborne-fertilizer-2024", "hormuz-nitrogen-global-seaborne-share-via-hormuz"]);
});

test("the helium mechanism: step 2 points to the 33% row, step 3 is open", () => {
  const card = real(HELIUM);
  const steps = mechanismSteps(card, keyEvidence(card));
  assert.deepEqual(steps.map((step) => [step.number, step.rows.map((row) => row.shown), step.others, step.open]), [
    [1, [], ["hormuz-helium-passage-usgs-qatar-by-product"], false],
    [2, ["about 33%"], [], false],
    [3, [], [], true],
  ]);
});

test("what remains uncertain: questions about a step or a shown figure are read with the card, the rest wait below", () => {
  const fertilizer = real(FERTILIZER);
  const first = uncertainty(fertilizer, keyEvidence(fertilizer));
  assert.deepEqual(first.shown.map((item) => [item.question.id, item.about]), [
    ["hormuz-nitrogen-question-global-tonnage", "About the 1/3."],
    ["hormuz-nitrogen-question-gulf-loading", "About the 67% with its whole and path step 4."],
  ]);
  assert.deepEqual(first.more.map((item) => item.id), ["hormuz-nitrogen-question-cf-exposure"], "an exposure's question");
  assert.deepEqual([first.shown[1].ask, first.shown[1].more], ["Does all of the 16 million tonnes shipped by sea from "
    + "the Persian Gulf region pass through the strait, or do some cargoes load at ports outside it?", "The chart does not say."]);

  const helium = real(HELIUM);
  const second = uncertainty(helium, keyEvidence(helium));
  assert.deepEqual(second.shown.map((item) => [item.question.id, item.ask, item.about]), [[
    "hormuz-helium-question-strait-share", "What share of Qatar's helium shipments passes through the Strait of Hormuz?",
    "Path step 3 has no evidence yet. About the 33% with the figures it is computed from."]]);
  assert.deepEqual(second.more.map((item) => item.id), ["hormuz-helium-question-air-products-exposure",
    "hormuz-helium-question-users-outside-us"]);

  const text = textOnly();
  assert.deepEqual(uncertainty(text, keyEvidence(text)).shown.map((item) => item.about),
    ["Path step 2 has no evidence yet."]);
});

test("question parts and gaps are fixed words around the card's own text", () => {
  assert.deepEqual(questionParts("Is it so? The source does not say."), ["Is it so?", "The source does not say."]);
  assert.deepEqual(questionParts("Is it so?"), ["Is it so?", ""]);
  assert.deepEqual(questionParts("No question mark here."), ["No question mark here.", ""]);
  assert.equal(gapText([]), "");
  assert.equal(gapText([3]), "Path step 3 has no evidence yet.");
  assert.equal(gapText([1, 2, 4]), "Path steps 1, 2 and 4 have no evidence yet.");
});

test("each row names its whole, its period when the source gives none, and its scope; two wholes are never combined", () => {
  const fertilizer = real(FERTILIZER);
  const key = keyEvidence(fertilizer);
  const [urea, third] = key.blocks.slice(1).map(share);
  assert.deepEqual(shareFacts(fertilizer, urea), [
    ["Share of", "Fertilizer transported by sea from the Persian Gulf region in 2024 · 16 million tonnes"],
    ["Scope", "Urea, one of the four fertilizer types in the chart"]]);
  assert.deepEqual(shareFacts(fertilizer, third), [
    ["Share of", "Global seaborne trade in fertilizers, whose absolute tonnage the report does not give"],
    ["Period", "Not stated by the source"],
    ["Scope", "Global seaborne trade in fertilizers; the page states no year for this share"]]);
  assert.equal(wholesNote(key), "Each figure is a share of the whole named under it. The wholes differ, so the 67% and "
    + "the 1/3 are never added, multiplied or read as one share.");
  const helium = real(HELIUM);
  const hkey = keyEvidence(helium);
  assert.deepEqual(shareFacts(helium, share(hkey.blocks[0])), [
    ["Share of", "World helium production, estimated and rounded"], ["Scope", "Qatar against the rounded world total"]],
    "the parts are drawn above the bar, so the whole's figure is not said again");
  assert.equal(wholesNote(hkey), null, "one share, no note");
});

test("a phone leads with the evidence only when this card version shows no drawn flow", () => {
  const fertilizer = committed(FERTILIZER);
  assert.equal(evidenceFirst(fertilizer, keyEvidence(fertilizer), indexSha(FERTILIZER)), false, "the drawn flow leads");
  const later = { ...committed(FERTILIZER), version: 2, previous_version: 1 } as Card;
  assert.equal(evidenceFirst(later, keyEvidence(later), cardSha256(later)), true, "another version is not drawn");
  const helium = committed(HELIUM);
  assert.equal(evidenceFirst(helium, keyEvidence(helium), indexSha(HELIUM)), true, "no chain at all");
  const text = textOnly();
  assert.equal(evidenceFirst(text, keyEvidence(text), "0".repeat(64)), true);
});

test("why a reader cannot save: the first sentence in view, the setup behind its control, the example apart", () => {
  const none = accessText("No owner is set for link-card reviews, so no decision can be saved. Write owner.json in the "
    + "review records folder (data/link-cards by default) with your account's user_id and the public reviewer name you "
    + "approve: {\"user_id\": \"...\", \"public_name\": \"...\"}");
  assert.equal(none.first, "No owner is set for link-card reviews, so no decision can be saved.");
  assert.equal(none.rest, "Write owner.json in the review records folder (data/link-cards by default) with your "
    + "account's user_id and the public reviewer name you approve:");
  assert.equal(none.example, "{\"user_id\": \"...\", \"public_name\": \"...\"}");
  const other = accessText("Only the owner named in the owner file can save a decision; this account can read the cards");
  assert.deepEqual(other, { first: "Only the owner named in the owner file can save a decision; this account can read "
    + "the cards.", rest: "", example: null }, "one sentence: nothing to open");
});
