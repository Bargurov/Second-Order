// The Hormuz link-card review page's reader and save, against replies the backend serves (captured by
// tests/test_hormuz_review_api.py into fixtures/hormuz-review-*.json): the two committed UNCTAD cards with SYNTHETIC
// decisions, a SYNTHETIC world (a sourced card verified, a hypothesis decided on an earlier revision, read by an
// administrator who is not the owner), and an unreadable history. The reader is fail-closed and names the place and rule
// of each refusal, never a value. A save is one POST; a lost reply is settled from the saved history, never sent again.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { bindAdminAccount } from "../src/admin/adminApi.ts";
import {
  ALLOWED, HORMUZ_REVIEW_HEADER, decisionBody, formProblem, hormuzReviewRefusal, saveDecision, settle,
  type CardView, type DecisionBody, type DecisionView, type ReviewView,
} from "../src/hormuzReviews.ts";

const fixture = (name: string): ReviewView =>
  JSON.parse(readFileSync(new URL(`./fixtures/hormuz-review-${name}.json`, import.meta.url), "utf8"));
const UNCTAD = "unctad-hormuz-2026-03-10";
const FERTILIZER = "hormuz-nitrogen-fertilizer";
const HELIUM = "hormuz-helium";
const cardOf = (view: ReviewView, id: string): CardView => view.cards.find((item) => item.id === id)!;

function refusedAt(place: string, name: string, change: (view: ReviewView) => void): void {
  const view = fixture(name);
  change(view);
  const refusal = hormuzReviewRefusal(view);
  assert.ok(refusal?.startsWith(`${place}: `), `expected a refusal at ${place}, got ${refusal}`);
  assert.doesNotMatch(refusal, /Synthetic Reviewer|Checked each|strait step rests/, "a refusal names no value");
}

test("reads each captured reply", () => {
  for (const name of ["unctad", "synthetic", "invalid"]) assert.equal(hormuzReviewRefusal(fixture(name)), null, name);
  assert.equal(hormuzReviewRefusal(fixture("unctad"), UNCTAD), null);
  assert.ok(hormuzReviewRefusal(fixture("unctad"), "another-hormuz-report")?.startsWith("anchor: "));
});

test("the two committed cards are hypotheses: evidence_checked or rejected, never verified", () => {
  const view = fixture("unctad");
  assert.deepEqual(view.cards.map((item) => [item.id, item.label, item.allowed]), [
    [FERTILIZER, "may_be_affected", ["evidence_checked", "rejected"]],
    [HELIUM, "may_be_affected", ["evidence_checked", "rejected"]],
  ]);
  assert.deepEqual(view.owner, { can_save: true, public_name: "Synthetic Reviewer", problem: null });
  const fertilizer = cardOf(view, FERTILIZER);
  assert.deepEqual(fertilizer.decisions.map((item) => [item.decision, item.state]),
    [["evidence_checked", "superseded"], ["rejected", "current"]]);
  assert.equal(fertilizer.binding.supersedes, fertilizer.decisions[1].decision_id);
  assert.deepEqual(cardOf(view, HELIUM).decisions, []);
  assert.equal(JSON.stringify(view).includes("user_id"), false, "no account is served");
});

test("the synthetic world shows verified on a sourced card and a decision on an earlier revision", () => {
  const view = fixture("synthetic");
  assert.equal(view.owner.can_save, false);
  assert.match(view.owner.problem ?? "", /Only the owner/);
  const [hypothesis, sourced] = view.cards;
  assert.deepEqual(sourced.allowed, ALLOWED.affected);
  assert.deepEqual(sourced.decisions.map((item) => [item.decision, item.state]), [["verified", "current"]]);
  assert.deepEqual(hypothesis.decisions.map((item) => [item.card.version, item.state]), [[1, "earlier_revision"]]);
  assert.equal(hypothesis.binding.card_version, 2);
  assert.equal(fixture("invalid").history.state, "invalid");
});

test("refuses a reply that offers verified on a hypothesis or holds a decision its label does not allow", () => {
  refusedAt(`cards[${HELIUM}].allowed`, "unctad", (view) => { cardOf(view, HELIUM).allowed = ["verified", "rejected"]; });
  refusedAt(`cards[${FERTILIZER}].decisions[0].decision`, "unctad", (view) => {
    cardOf(view, FERTILIZER).decisions[0].decision = "verified";
  });
  refusedAt(`cards[${FERTILIZER}].decisions[1].reason`, "unctad", (view) => {
    cardOf(view, FERTILIZER).decisions[1].reason = " ";
  });
});

test("refuses a binding that is not the current revision, its evidence and its latest decision", () => {
  refusedAt(`cards[${FERTILIZER}].binding`, "unctad", (view) => {
    cardOf(view, FERTILIZER).binding.card_sha256 = "0".repeat(64);
  });
  refusedAt(`cards[${FERTILIZER}].binding`, "unctad", (view) => {
    cardOf(view, FERTILIZER).binding.supersedes = cardOf(view, FERTILIZER).decisions[0].decision_id;
  });
  refusedAt(`cards[${HELIUM}].binding`, "unctad", (view) => { cardOf(view, HELIUM).binding.evidence_sha256 = "1".repeat(64); });
});

test("refuses states that do not follow from the history, and any account in a decision", () => {
  refusedAt(`cards[${FERTILIZER}].decisions[0].state`, "unctad", (view) => {
    cardOf(view, FERTILIZER).decisions[0].state = "current";
  });
  refusedAt("cards[hormuz-test-hypothesis].decisions[0].state", "synthetic", (view) => {
    view.cards[0].decisions[0].state = "current";
  });
  refusedAt(`cards[${FERTILIZER}].decisions[0]`, "unctad", (view) => {
    (cardOf(view, FERTILIZER).decisions[0] as DecisionView & { account?: unknown }).account = { user_id: "u-1" };
  });
  refusedAt("cards[hormuz-test-hypothesis].decisions", "invalid", (view) => {
    view.cards[0].decisions = fixture("synthetic").cards[0].decisions;
  });
  refusedAt("owner", "unctad", (view) => { view.owner.problem = "Something"; });
});

test("refuses a card whose evidence list or label is not the card's own", () => {
  refusedAt(`cards[${HELIUM}].evidence`, "unctad", (view) => { cardOf(view, HELIUM).evidence.items.reverse(); });
  refusedAt(`cards[${HELIUM}].card`, "unctad", (view) => { cardOf(view, HELIUM).card.effect_state = "affected"; });
});

test("the form sends only what the label allows, and a rejection only with a reason", () => {
  const card = cardOf(fixture("unctad"), HELIUM);
  assert.equal(formProblem(card, null, ""), "Choose a decision.");
  assert.equal(formProblem(card, "verified", "Checked."), "This decision is not allowed for the card's label.");
  assert.equal(formProblem(card, "rejected", "  "), "A rejection needs a reason.");
  assert.match(formProblem(card, "rejected", "x".repeat(1001)) ?? "", /limited/);
  assert.equal(formProblem(card, "evidence_checked", ""), null);
  assert.deepEqual(decisionBody(card, "rejected", "  A reason.  "), { ...card.binding, decision: "rejected",
    reason: "A reason." });
});

type Call = { url: string; init: RequestInit };
async function withFetch<T>(fake: typeof fetch, run: () => Promise<T>): Promise<T> {
  const original = globalThis.fetch;
  globalThis.fetch = fake;
  try {
    return await run();
  } finally {
    globalThis.fetch = original;
  }
}
const replying = (status: number, body: unknown, seen: Call[] = []) => (async (input: RequestInfo | URL,
  init?: RequestInit) => {
  seen.push({ url: String(input), init: init ?? {} });
  return new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });
}) as typeof fetch;

function savedFrom(card: CardView, sent: DecisionBody): DecisionView {
  return { decision_id: "a".repeat(64), sequence: 1, previous_decision_id: null,
    card: { id: card.id, version: sent.card_version, sha256: sent.card_sha256, title: card.title }, label: card.label,
    evidence: card.evidence, decision: sent.decision, reason: sent.reason, supersedes: sent.supersedes,
    superseded_by: null, reviewer: { public_name: "Synthetic Reviewer" }, decided_at: "2026-12-06T09:00:00+00:00",
    state: "current" };
}

test("a save is one POST with the review header and the account binding", async () => {
  const card = cardOf(fixture("unctad"), HELIUM);
  const sent = decisionBody(card, "evidence_checked", " Checked. ");
  const seen: Call[] = [];
  bindAdminAccount("u-synthetic-owner");
  try {
    const result = await withFetch(replying(201, { decision: savedFrom(card, sent) }, seen),
      () => saveDecision(UNCTAD, card, sent));
    assert.equal(result.state, "ready");
  } finally {
    bindAdminAccount(null);
  }
  assert.equal(seen.length, 1);
  assert.equal(seen[0].url, `/api/link-cards/${UNCTAD}/cards/${HELIUM}/decisions`);
  assert.equal(seen[0].init.method, "POST");
  assert.deepEqual(seen[0].init.headers, { "Content-Type": "application/json", Accept: "application/json",
    [HORMUZ_REVIEW_HEADER]: "1", "X-Second-Order-Account": "u-synthetic-owner" });
  assert.deepEqual(JSON.parse(String(seen[0].init.body)), sent);
});

test("each reply is read as what it is: a 409 blocks, a refusal fails, a lost or unreadable reply is unconfirmed", async () => {
  const card = cardOf(fixture("unctad"), HELIUM);
  const sent = decisionBody(card, "evidence_checked", "");
  const run = (status: number, body: unknown) => withFetch(replying(status, body), () => saveDecision(UNCTAD, card, sent));
  assert.deepEqual(await run(409, { detail: "The card changed.", latest: null }),
    { state: "blocked", message: "The card changed.", latest: null });
  assert.equal((await run(409, { detail: "x", latest: null, extra: 1 })).state, "unconfirmed");
  assert.deepEqual(await run(403, { detail: "Only the owner may save." }),
    { state: "failed", message: "Only the owner may save." });
  assert.equal((await run(500, { detail: "x" })).state, "unconfirmed");
  assert.equal((await run(201, { decision: { ...savedFrom(card, sent), reason: "Another." } })).state, "unconfirmed");
  const lost = await withFetch((async () => { throw new TypeError("network"); }) as typeof fetch,
    () => saveDecision(UNCTAD, card, sent));
  assert.equal(lost.state, "unconfirmed");
});

test("a lost reply is settled from the saved history", () => {
  const view = fixture("unctad");
  const fertilizer = cardOf(view, FERTILIZER);
  const [first, second] = fertilizer.decisions;
  const asSent = (one: DecisionView): DecisionBody => ({ card_version: one.card.version, card_sha256: one.card.sha256,
    evidence_sha256: one.evidence.sha256, supersedes: one.supersedes, decision: one.decision, reason: one.reason });
  assert.equal(settle(view, FERTILIZER, asSent(second)), "saved");
  assert.equal(settle(view, FERTILIZER, asSent(first)), "superseded");
  assert.equal(settle(view, FERTILIZER, { ...asSent(first), reason: "Other words." }), "conflict");
  assert.equal(settle(view, FERTILIZER, { ...asSent(second), supersedes: second.decision_id }), "not-saved");
  assert.equal(settle(fixture("invalid"), "hormuz-test-hypothesis", asSent(second)), "unverifiable");
});
