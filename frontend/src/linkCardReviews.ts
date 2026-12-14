// The owner's review of one report's link cards (second_order/link_card_reviews.py, link-card-review-view-0.1) and
// the one owner save beside it (second_order/link_card_review_api.py). The reply is read fail-closed: the reader checks
// what the server guarantees (each card's binding is its current revision, its latest decision and its evidence; the
// allowed decisions follow the label; each decision's state follows the history; no account is served) and refuses the
// whole reply, naming the place and rule and never the value, when a served field breaks one. A save is one POST; a
// lost reply is settled from the saved history (`settle`), never by sending again.
import type { Loaded } from "./api.ts";
import { accountBinding } from "./admin/adminApi.ts";

export const LINK_CARD_REVIEW_VIEW_VERSION = "link-card-review-view-0.1";
export const LINK_CARD_REVIEW_HEADER = "X-Second-Order-Link-Card-Review";
export const REASON_MAX = 1000;
const BASE = "/api/link-cards";
const UNREACHABLE = "The local API did not answer. Start it with: python -m second_order serve";

export type Label = "affected" | "may_be_affected";
export type Decision = "verified" | "evidence_checked" | "rejected";
export const ALLOWED: Record<Label, Decision[]> = {
  affected: ["verified", "rejected"], may_be_affected: ["evidence_checked", "rejected"],
};
export const LABEL_TEXT: Record<Label, string> = {
  affected: "Affected: sourced on every step", may_be_affected: "May be affected: a hypothesis",
};
export const DECISION_TEXT: Record<Decision, string> = {
  verified: "Verified", evidence_checked: "Evidence checked", rejected: "Rejected",
};
export const DECISION_HELP: Record<Decision, string> = {
  verified: "The claim is sourced: you checked the direct evidence of every step at its locator.",
  evidence_checked: "You checked the cited evidence at its locators. The card stays a hypothesis (may be affected).",
  rejected: "The card does not hold as written. A reason is required and stays in the history.",
};

type Rec = Record<string, unknown>;
export type Source = { kind: string; publisher: string; title: string; url: string; date: string; locator: string;
  checked_on: string | null };
export type Figure = { id: string; kind: "reported" | "calculated"; label: string; value: string; unit: string;
  period: string | null; scope: string; basis: "descriptive" | "share"; denominator: { figure: string | null; label: string } | null;
  source: Source | null; calculation: { formula: string; numerator: string; places: number; approximate: boolean;
    note: string } | null };
export type Passage = { id: string; states: string; source: Source };
export type Exposure = { id: string; type: "sector" | "company"; name: string; role: string; direction: string;
  effect_state: Label; reason: string; flip_condition: string; evidence: string[]; exposure_figure: string | null };
export type Card = { id: string; version: number; title: string; prepared_by: string; prepared_on: string;
  status: string; effect_state: Label; claim: string; path: { id: string; step: string; evidence: string[] }[];
  conditional_reasoning: string[]; falsifier: string; transmission_refs: string[]; exposures: Exposure[];
  figures: Figure[]; passages: Passage[]; open_questions: { id: string; question: string; about: string[] }[] } & Rec;
export type Evidence = { sha256: string; items: { id: string; kind: "figure" | "passage"; sha256: string }[] };
export type DecisionView = { decision_id: string; sequence: number; previous_decision_id: string | null;
  card: { id: string; version: number; sha256: string; title: string }; label: Label; evidence: Evidence;
  decision: Decision; reason: string; supersedes: string | null; superseded_by: string | null;
  reviewer: { public_name: string }; decided_at: string; state: "current" | "superseded" | "earlier_revision" };
export type Binding = { card_version: number; card_sha256: string; evidence_sha256: string; supersedes: string | null };
export type CardView = { id: string; title: string; label: Label; card: Card; evidence: Evidence;
  revisions: { version: number; sha256: string; title: string; label: Label }[]; allowed: Decision[];
  decisions: DecisionView[]; binding: Binding };
export type ReviewView = { view_version: string; provider_called: false;
  anchor: { id: string; kind: string; title: string; publisher: string; date: string; url: string };
  owner: { can_save: boolean; public_name: string | null; problem: string | null };
  history: { state: "valid" | "invalid"; problem: string | null; decisions: number }; cards: CardView[] };

// ---------------------------------------------------------------- the reader

class Refused extends Error {}

function need(ok: unknown, where: string, rule: string): asserts ok {
  if (!ok) throw new Refused(`${where}: ${rule}`);
}
const isRec = (value: unknown): value is Rec => typeof value === "object" && value !== null && !Array.isArray(value);
const isText = (value: unknown): value is string => typeof value === "string" && value.length > 0;
const isCount = (value: unknown): value is number => typeof value === "number" && Number.isInteger(value) && value >= 1;
const SHA = /^[0-9a-f]{64}$/;
const isSha = (value: unknown): value is string => typeof value === "string" && SHA.test(value);
const LABELS: readonly string[] = ["affected", "may_be_affected"];
const CARD_FIELDS = ["card_version", "id", "version", "previous_version", "title", "anchor", "prepared_by",
  "prepared_on", "status", "effect_state", "research_use", "claim", "path", "conditional_reasoning", "falsifier",
  "transmission_refs", "exposures", "figures", "passages", "open_questions"];

function rec(value: unknown, keys: readonly string[], where: string): Rec {
  need(isRec(value) && Object.keys(value).length === keys.length && keys.every((key) => Object.hasOwn(value, key)),
    where, "does not have exactly the expected fields");
  return value;
}
function list(value: unknown, where: string): unknown[] {
  need(Array.isArray(value), where, "is not a list");
  return value;
}
const texts = (value: unknown, where: string): void => {
  need(list(value, where).every(isText), where, "is not a list of texts");
};

function sourceOf(value: unknown, where: string): void {
  const found = rec(value, ["kind", "publisher", "title", "url", "date", "locator", "checked_on"], where);
  need(isText(found.publisher) && isText(found.title) && isText(found.locator) && isText(found.date)
    && typeof found.url === "string" && found.url.startsWith("https://"), where, "does not name its source and locator");
  need(found.checked_on === null || isText(found.checked_on), `${where}.checked_on`, "is not a date or null");
}

function evidenceOf(value: unknown, where: string): Evidence {
  const found = rec(value, ["sha256", "items"], where);
  need(isSha(found.sha256), `${where}.sha256`, "is not a SHA-256");
  list(found.items, `${where}.items`).forEach((item, at) => {
    const one = rec(item, ["id", "kind", "sha256"], `${where}.items[${at}]`);
    need(isText(one.id) && (one.kind === "figure" || one.kind === "passage") && isSha(one.sha256),
      `${where}.items[${at}]`, "is not an evidence item");
  });
  return found as unknown as Evidence;
}

/** The fields of a card the page shows: each must be what the card validator guarantees. */
function cardOf(value: unknown, where: string): Card {
  const card = rec(value, CARD_FIELDS, where) as unknown as Card;
  need(isText(card.id) && isCount(card.version) && isText(card.title) && isText(card.claim) && isText(card.falsifier),
    where, "does not name its card");
  need(card.status === "proposed_by_ai" && LABELS.includes(card.effect_state), where,
    "is not an assistant's draft with a label");
  list(card.path, `${where}.path`).forEach((step, at) => {
    const one = rec(step, ["id", "step", "evidence"], `${where}.path[${at}]`);
    need(isText(one.id) && isText(one.step), `${where}.path[${at}]`, "is not a step");
    texts(one.evidence, `${where}.path[${at}].evidence`);
  });
  texts(card.conditional_reasoning, `${where}.conditional_reasoning`);
  texts(card.transmission_refs, `${where}.transmission_refs`);
  list(card.figures, `${where}.figures`).forEach((figure, at) => {
    const place = `${where}.figures[${at}]`;
    const one = rec(figure, ["id", "kind", "label", "value", "unit", "period", "scope", "basis", "denominator",
      "source", "calculation"], place);
    need([one.id, one.label, one.value, one.unit, one.scope].every(isText) && (one.period === null || isText(one.period)),
      place, "is not a figure");
    need((one.kind === "reported") === (one.source !== null) && (one.kind === "calculated") === (one.calculation !== null),
      place, "does not carry a source when reported or a calculation when calculated");
    if (one.source !== null) sourceOf(one.source, `${place}.source`);
    if (one.denominator !== null) {
      const denominator = rec(one.denominator, ["figure", "label"], `${place}.denominator`);
      need(isText(denominator.label) && (denominator.figure === null || isText(denominator.figure)),
        `${place}.denominator`, "is not a denominator");
    }
  });
  list(card.passages, `${where}.passages`).forEach((passage, at) => {
    const one = rec(passage, ["id", "states", "source"], `${where}.passages[${at}]`);
    need(isText(one.id) && isText(one.states), `${where}.passages[${at}]`, "is not a passage");
    sourceOf(one.source, `${where}.passages[${at}].source`);
  });
  list(card.exposures, `${where}.exposures`).forEach((exposure, at) => {
    const place = `${where}.exposures[${at}]`;
    const one = rec(exposure, ["id", "type", "name", "role", "direction", "effect_state", "reason", "flip_condition",
      "evidence", "exposure_figure"], place);
    need([one.id, one.type, one.name, one.role, one.direction, one.reason, one.flip_condition].every(isText)
      && LABELS.includes(one.effect_state as string), place, "is not an exposure");
    texts(one.evidence, `${place}.evidence`);
    need(one.exposure_figure === null || isText(one.exposure_figure), `${place}.exposure_figure`,
      "is not a figure id or empty");
  });
  list(card.open_questions, `${where}.open_questions`).forEach((question, at) => {
    const one = rec(question, ["id", "question", "about"], `${where}.open_questions[${at}]`);
    need(isText(one.id) && isText(one.question), `${where}.open_questions[${at}]`, "is not a question");
    texts(one.about, `${where}.open_questions[${at}].about`);
  });
  return card;
}

function decisionOf(value: unknown, where: string, card: CardView, previous: DecisionView | undefined): DecisionView {
  const found = rec(value, ["decision_id", "sequence", "previous_decision_id", "card", "label", "evidence", "decision",
    "reason", "supersedes", "superseded_by", "reviewer", "decided_at", "state"], where) as unknown as DecisionView;
  need(isSha(found.decision_id) && isCount(found.sequence), where, "does not name its decision");
  need(found.previous_decision_id === null || isSha(found.previous_decision_id), `${where}.previous_decision_id`,
    "is not a decision id");
  need(previous === undefined ? found.supersedes === null : found.supersedes === previous.decision_id
    && found.sequence > previous.sequence, `${where}.supersedes`, "is not the card's decision before it");
  const revision = rec(found.card, ["id", "version", "sha256", "title"], `${where}.card`);
  const listed = card.revisions[(revision.version as number) - 1];
  need(revision.id === card.id && isCount(revision.version) && listed !== undefined && listed.sha256 === revision.sha256
    && listed.label === found.label, `${where}.card`, "does not name a published revision of this card");
  evidenceOf(found.evidence, `${where}.evidence`);
  need(ALLOWED[found.label]?.includes(found.decision), `${where}.decision`, "is not allowed for its revision's label");
  need(typeof found.reason === "string" && (found.decision !== "rejected" || found.reason.trim() !== ""),
    `${where}.reason`, "is missing where a rejection needs one");
  const reviewer = rec(found.reviewer, ["public_name"], `${where}.reviewer`);
  need(isText(reviewer.public_name), `${where}.reviewer`, "does not name the public reviewer");
  need(isText(found.decided_at), `${where}.decided_at`, "does not hold its time");
  need(found.superseded_by === null || isSha(found.superseded_by), `${where}.superseded_by`, "is not a decision id");
  return found;
}

function cardViewOf(value: unknown, where: string, history: ReviewView["history"]): CardView {
  const found = rec(value, ["id", "title", "label", "card", "evidence", "revisions", "allowed", "decisions", "binding"],
    where) as unknown as CardView;
  need(isText(found.id), where, "does not name its card");
  where = `cards[${found.id}]`;
  need(LABELS.includes(found.label), `${where}.label`, "is not a label");
  const card = cardOf(found.card, `${where}.card`);
  need(card.id === found.id && card.title === found.title && card.effect_state === found.label, `${where}.card`,
    "is not this card's current revision");
  const evidence = evidenceOf(found.evidence, `${where}.evidence`);
  need(evidence.items.map((item) => item.id).join("\n")
    === [...card.figures.map((item) => item.id), ...card.passages.map((item) => item.id)].join("\n"),
  `${where}.evidence`, "does not list every figure and passage of the card in order");
  const revisions = list(found.revisions, `${where}.revisions`);
  revisions.forEach((item, at) => {
    const one = rec(item, ["version", "sha256", "title", "label"], `${where}.revisions[${at}]`);
    need(one.version === at + 1 && isSha(one.sha256) && isText(one.title) && LABELS.includes(one.label as string),
      `${where}.revisions[${at}]`, "is out of order");
  });
  need(revisions.length === card.version, `${where}.revisions`, "does not end with the current revision");
  need(JSON.stringify(found.allowed) === JSON.stringify(ALLOWED[found.label]), `${where}.allowed`,
    "does not follow from the label");
  const decisions = list(found.decisions, `${where}.decisions`);
  need(history.state === "valid" || decisions.length === 0, `${where}.decisions`,
    "holds decisions in a history that cannot be verified");
  let previous: DecisionView | undefined;
  decisions.forEach((item, at) => {
    previous = decisionOf(item, `${where}.decisions[${at}]`, found, previous);
  });
  decisions.forEach((item, at) => {
    const one = item as DecisionView;
    const next = decisions[at + 1] as DecisionView | undefined;
    need(one.superseded_by === (next?.decision_id ?? null), `${where}.decisions[${at}].superseded_by`,
      "is not the card's decision after it");
    const state = next !== undefined ? "superseded" : one.card.version === card.version ? "current" : "earlier_revision";
    need(one.state === state, `${where}.decisions[${at}].state`, "does not follow from the history");
  });
  const binding = rec(found.binding, ["card_version", "card_sha256", "evidence_sha256", "supersedes"], `${where}.binding`);
  need(binding.card_version === card.version && binding.card_sha256 === (revisions.at(-1) as Rec).sha256
    && binding.evidence_sha256 === evidence.sha256
    && binding.supersedes === ((decisions.at(-1) as DecisionView | undefined)?.decision_id ?? null),
  `${where}.binding`, "is not the current revision, its evidence and its latest decision");
  return found;
}

/** Why a served reply cannot be read, naming the place and rule (never a value), or null when it can. */
export function linkCardReviewRefusal(body: unknown, anchor?: string): string | null {
  try {
    const found = rec(body, ["view_version", "provider_called", "anchor", "owner", "history", "cards"], "reply");
    need(found.view_version === LINK_CARD_REVIEW_VIEW_VERSION, "view_version", "is not the version this page reads");
    need(found.provider_called === false, "provider_called", "is not false");
    const anchorFound = rec(found.anchor, ["id", "kind", "title", "publisher", "date", "url"], "anchor");
    need([anchorFound.id, anchorFound.kind, anchorFound.title, anchorFound.publisher, anchorFound.date].every(isText)
      && (anchor === undefined || anchorFound.id === anchor), "anchor", "is not the report this page asked for");
    const owner = rec(found.owner, ["can_save", "public_name", "problem"], "owner");
    need(typeof owner.can_save === "boolean" && (owner.public_name === null || isText(owner.public_name))
      && (owner.can_save ? owner.problem === null && isText(owner.public_name) : isText(owner.problem)),
    "owner", "does not say whether this reader may save");
    const history = rec(found.history, ["state", "problem", "decisions"], "history");
    need((history.state === "valid" && history.problem === null)
      || (history.state === "invalid" && isText(history.problem)), "history", "is not a history state");
    const cards = list(found.cards, "cards").map((item, at) => cardViewOf(item, `cards[${at}]`,
      history as ReviewView["history"]));
    need(cards.length > 0 && new Set(cards.map((item) => item.id)).size === cards.length, "cards",
      "is empty or repeats a card");
    const count = cards.reduce((sum, item) => sum + item.decisions.length, 0);
    need(history.decisions === count, "history.decisions", "is not the number of decisions served");
    const ids = cards.flatMap((item) => item.decisions.map((one) => one.sequence));
    need(new Set(ids).size === ids.length && ids.every((sequence) => sequence <= count), "cards",
      "repeats a decision or skips one in the ledger");
    return null;
  } catch (error) {
    if (error instanceof Refused) return error.message;
    if (error instanceof TypeError || error instanceof RangeError) return "reply: is not shaped as expected";
    throw error;
  }
}

export async function fetchLinkCardReview(anchor: string, signal?: AbortSignal): Promise<Loaded<ReviewView>> {
  let response: Response;
  try {
    response = await fetch(`${BASE}/${encodeURIComponent(anchor)}`, { signal, headers: { Accept: "application/json" } });
  } catch (error) {
    if (signal?.aborted) throw error;
    return { state: "error", message: UNREACHABLE };
  }
  const body: unknown = await response.json().catch(() => null);
  const message = isRec(body) && typeof body.detail === "string" ? body.detail
    : `Unexpected response (${response.status}).`;
  if (response.status === 404) return { state: "missing", message };
  if (!response.ok) return { state: "error", message };
  const refusal = linkCardReviewRefusal(body, anchor);
  return refusal === null ? { state: "ready", data: body as ReviewView }
    : { state: "error", message: `The reply could not be read by this page (${refusal}).` };
}

// ---------------------------------------------------------------- what the page shows

/**
 * The decision state a card's tab shows. A decision is shown only when it is on the card's current revision; when the
 * latest is on an earlier revision there is no decision on this one, and the earlier decision stays in the history.
 * "No decision yet" only when the ledger was verified and holds nothing for the card; when it cannot be verified, the
 * page cannot say whether a decision exists.
 */
export function decisionStatus(view: ReviewView, card: CardView): string {
  if (view.history.state !== "valid") return "Decision history unavailable";
  const latest = card.decisions.at(-1);
  if (latest === undefined) return "No decision yet";
  return latest.state === "current" ? DECISION_TEXT[latest.decision] : `No decision on revision ${card.card.version}`;
}

/** The line the history area shows before its list: the tab's state, unless a decision on this revision is shown. */
export function historyNote(view: ReviewView, card: CardView): string | null {
  return view.history.state === "valid" && card.decisions.at(-1)?.state === "current" ? null
    : `${decisionStatus(view, card)}.`;
}

/** Each decision's place in the history; one on an earlier revision names that revision. */
export function decisionStateText(card: CardView, item: DecisionView): string {
  if (item.state === "current") return "Current";
  if (item.state === "superseded") {
    return `Superseded by decision ${card.decisions.find((one) => one.decision_id === item.superseded_by)?.sequence}`;
  }
  return `On revision ${item.card.version}, not the current revision`;
}

// ---------------------------------------------------------------- the save

export type DecisionBody = Binding & { decision: Decision; reason: string };
export type Action<T> =
  | { state: "ready"; data: T }
  | { state: "blocked"; message: string; latest: string | null }
  | { state: "failed" | "unconfirmed"; message: string };

/** The exact body of a save: the binding the page loaded, the decision and the reason trimmed as the server stores it. */
export const decisionBody = (card: CardView, decision: Decision, reason: string): DecisionBody =>
  ({ ...card.binding, decision, reason: reason.trim() });

/** Why the form cannot send yet, or null: a decision the label allows, and a reason for a rejection. */
export function formProblem(card: CardView, decision: Decision | null, reason: string): string | null {
  if (decision === null) return "Choose a decision.";
  if (!card.allowed.includes(decision)) return "This decision is not allowed for the card's label.";
  if (decision === "rejected" && reason.trim() === "") return "A rejection needs a reason.";
  if (reason.trim().length > REASON_MAX) return `The reason is limited to ${REASON_MAX} characters.`;
  return null;
}

const UNREADABLE = "The reply could not be read as the decision that was sent; check the saved history before trying again.";

export async function saveDecision(anchor: string, card: CardView, sent: DecisionBody):
  Promise<Action<DecisionView>> {
  let response: Response;
  try {
    response = await fetch(`${BASE}/${encodeURIComponent(anchor)}/cards/${encodeURIComponent(card.id)}/decisions`, {
      method: "POST", body: JSON.stringify(sent),
      headers: { "Content-Type": "application/json", Accept: "application/json", [LINK_CARD_REVIEW_HEADER]: "1",
                 ...accountBinding() } });
  } catch {
    return { state: "unconfirmed", message: "No reply arrived from the local server; nothing was sent again." };
  }
  const payload: unknown = await response.json().catch(() => null);
  const detail = isRec(payload) && typeof payload.detail === "string" ? payload.detail : null;
  if (response.status === 409) {
    const exact = isRec(payload) && Object.keys(payload).length === 2 && detail !== null
      && (payload.latest === null || typeof payload.latest === "string");
    return exact ? { state: "blocked", message: detail, latest: payload.latest as string | null }
      : { state: "unconfirmed", message: `Unexpected response (${response.status}).` };
  }
  if (!response.ok) {
    return { state: response.status >= 500 ? "unconfirmed" : "failed",
             message: detail ?? `Unexpected response (${response.status}).` };
  }
  const saved = isRec(payload) && Object.keys(payload).length === 1 ? payload.decision : null;
  const same = isRec(saved) && isRec(saved.card) && saved.card.id === card.id && saved.card.sha256 === sent.card_sha256
    && isRec(saved.evidence) && saved.evidence.sha256 === sent.evidence_sha256 && saved.supersedes === sent.supersedes
    && saved.decision === sent.decision && saved.reason === sent.reason;
  return response.status === 201 && same ? { state: "ready", data: saved as unknown as DecisionView }
    : { state: "unconfirmed", message: UNREADABLE };
}

/**
 * What the saved history says about a save whose reply was lost. Only the card's decision that follows the sent
 * supersedes can be it, and it is it only if its revision, evidence, decision and reason are what was sent.
 * "saved": it is the latest. "superseded": newer decisions follow. "conflict": another decision took that place.
 * "not-saved": none follows it. "unverifiable": the history cannot be verified. Read-only: never sends again.
 */
export function settle(view: ReviewView, cardId: string, sent: DecisionBody):
  "saved" | "superseded" | "conflict" | "not-saved" | "unverifiable" {
  if (view.history.state === "invalid") return "unverifiable";
  const card = view.cards.find((item) => item.id === cardId);
  if (card === undefined) return "unverifiable";
  const at = card.decisions.findIndex((item) => item.supersedes === sent.supersedes);
  if (at < 0) return "not-saved";
  const found = card.decisions[at];
  const same = found.card.sha256 === sent.card_sha256 && found.evidence.sha256 === sent.evidence_sha256
    && found.decision === sent.decision && found.reason === sent.reason;
  if (!same) return "conflict";
  return at === card.decisions.length - 1 ? "saved" : "superseded";
}
