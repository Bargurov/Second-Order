// The owner's two chain writes (second_order/chain_api.py): a review of the chain's latest version and a reading of its
// exposures, each one POST with the chain header and the account binding, bound to what the page showed (the binding
// and basis id of the view). A lost reply is never sent again: `settleChain` reads the one record that follows the sent
// parent (GET /api/chains/<id>/after) and the save counts as done only when that record is the whole request that was
// sent (spec 6.5, `isSentChain`): the request id, the account, the chain version, the approval, the basis, the
// judgments and the words, each as the server stores them. Anything else, another save's record included, is "not
// saved"; a check that cannot be made is "unknown" and offers Check again, which repeats the check and never the save.
import { accountBinding } from "./admin/adminApi.ts";
import type { SettleOutcome } from "./components/settledSave.ts";
import type { SaveResult } from "./desk.ts";
import {
  basisChanges, CHAIN_HEADER, CHAIN_SETTLE_VERSION, HORIZONS, rec, Refused, storedReadingOf, storedReviewOf,
  type ChainView, type Horizon, type Judgment, type Pairs, type StoredReading, type StoredReview,
} from "./chains.ts";
import { judgmentWord } from "./chainWords.ts";
import { serverTrim } from "./serverText.ts";

const NO_REPLY = "No reply arrived from the local server.";
const UNREADABLE = "The reply could not be read as the record that was sent; the saved records are checked before "
  + "anything else.";
const NO_APPROVAL = "The chain has no current approval, so a reading cannot be saved.";
const SHA = /^[0-9a-f]{64}$/;

export type ReviewDraft = { status: "approved" | "needs_revision"; notes: string };
export type ReadingDraft = { judgments: Record<string, Partial<Record<Horizon, Judgment>>>; line: string };
export type ReviewBody = { request_id: string; parent_review_id: string | null; chain_sha256: string;
  status: "approved" | "needs_revision"; notes: string };
export type ReadingBody = { request_id: string; parent_reading_id: string | null; chain_sha256: string;
  approval_id: string; basis_id: string; judgments: Pairs; line: string };
/** The whole request of a save, with the account the page was opened for: what a lost reply is looked for as. */
export type ChainSent = { kind: "reviews" | "readings"; body: ReviewBody | ReadingBody; viewerId: string };
export type ChainRecord = StoredReview | StoredReading;

/** A random value for one request: 16 random bytes as 32 lowercase hexadecimal characters. */
export function newRequestId(): string {
  return Array.from(crypto.getRandomValues(new Uint8Array(16)), (byte) => byte.toString(16).padStart(2, "0")).join("");
}

/** The review request for the view on screen, bound to its chain version and its latest review. */
export function reviewBody(view: ChainView, draft: ReviewDraft, requestId: string): ReviewBody {
  return { request_id: requestId, parent_review_id: view.binding.parent_review_id,
    chain_sha256: view.binding.chain_sha256, status: draft.status, notes: draft.notes };
}

/** The reading request for the view on screen: bound to its current approval, its basis id and its latest reading, and
 * naming only this chain's exposures. An incomplete draft is sent as it is; the server refuses it and the draft stays. */
export function readingBody(view: ChainView, draft: ReadingDraft, requestId: string): ReadingBody {
  if (view.binding.approval_id === null) throw new Error(NO_APPROVAL);
  const judgments: Record<string, unknown> = {};
  for (const exposure of view.exposures) {
    if (Object.hasOwn(draft.judgments, exposure.id)) judgments[exposure.id] = { ...draft.judgments[exposure.id] };
  }
  return { request_id: requestId, parent_reading_id: view.binding.parent_reading_id,
    chain_sha256: view.binding.chain_sha256, approval_id: view.binding.approval_id, basis_id: view.basis_id,
    judgments: judgments as Pairs, line: draft.line };
}

const sentParent = (sent: ChainSent): string | null =>
  sent.kind === "reviews" ? (sent.body as ReviewBody).parent_review_id : (sent.body as ReadingBody).parent_reading_id;
const readRecord = (kind: ChainSent["kind"], value: unknown): ChainRecord =>
  kind === "reviews" ? storedReviewOf(value, "record") : storedReadingOf(value, "record");
const sameJudgments = (stored: Pairs, sent: Pairs): boolean => {
  const ids = Object.keys(sent);
  return Object.keys(stored).length === ids.length && ids.every((id) => Object.hasOwn(stored, id)
    && stored[id].short_term === sent[id]?.short_term && stored[id].long_term === sent[id]?.long_term);
};

/** Whether a stored record is the whole request that was sent: its record kind, request id, parent, account (the
 * viewer's), chain version, and for a review its status and notes, for a reading its approval, basis id, judgments and
 * line (the words as the server stores them: `serverTrim`). Never throws. */
export function isSentChain(record: unknown, sent: ChainSent): boolean {
  try {
    const found = readRecord(sent.kind, record);
    if (found.request_id !== sent.body.request_id || found.account.user_id !== sent.viewerId
      || found.chain.sha256 !== sent.body.chain_sha256) return false;
    if (sent.kind === "reviews") {
      const body = sent.body as ReviewBody, review = found as StoredReview;
      return review.parent_review_id === body.parent_review_id && review.status === body.status
        && review.notes === serverTrim(body.notes);
    }
    const body = sent.body as ReadingBody, reading = found as StoredReading;
    return reading.parent_reading_id === body.parent_reading_id && reading.approval_id === body.approval_id
      && reading.basis_id === body.basis_id && sameJudgments(reading.judgments, body.judgments)
      && reading.line === serverTrim(body.line);
  } catch (error) {
    if (error instanceof Refused) return false;
    throw error;
  }
}

/** Whether the owner's draft may be cleared after a save or its settle read: only for a "saved" result whose record is
 * the whole request that was sent. Every other result, a 409 included, keeps every word. */
export function clearsChain(outcome: SaveResult | SettleOutcome<ChainRecord>, sent: ChainSent): boolean {
  return outcome.state === "saved" && isSentChain(outcome.record, sent);
}

const isRec = (value: unknown): value is Record<string, unknown> =>
  typeof value === "object" && value !== null && !Array.isArray(value);
const detailOf = (body: unknown): string | null =>
  (isRec(body) && typeof body.detail === "string" && body.detail.length > 0 ? body.detail : null);

/** One POST of the request with the chain header and the account binding. 201 with the sent record is "saved"; a 409
 * with exactly {detail, latest} and another 4xx are "refused"; a 5xx, a lost reply or one that cannot be read as the
 * sent record is "unconfirmed" and is never sent again from here. */
export async function sendChain(chainId: string, sent: ChainSent): Promise<SaveResult> {
  let response: Response;
  try {
    response = await fetch(`/api/chains/${encodeURIComponent(chainId)}/${sent.kind}`, { method: "POST",
      body: JSON.stringify(sent.body),
      headers: { "Content-Type": "application/json", Accept: "application/json", [CHAIN_HEADER]: "1",
                 ...accountBinding() } });
  } catch {
    return { state: "unconfirmed", message: NO_REPLY };
  }
  const payload: unknown = await response.json().catch(() => null);
  const detail = detailOf(payload);
  if (response.status === 409) {
    const latest = isRec(payload) ? payload.latest : undefined;
    return isRec(payload) && Object.keys(payload).length === 2 && detail !== null
      && (latest === null || (typeof latest === "string" && SHA.test(latest)))
      ? { state: "refused", status: 409, detail, latest: latest as string | null }
      : { state: "unconfirmed", message: `Unexpected response (${response.status}).` };
  }
  if (response.status >= 400 && response.status < 500) {
    return { state: "refused", status: response.status, detail: detail ?? `Unexpected response (${response.status}).`,
      latest: null };
  }
  if (!response.ok) return { state: "unconfirmed", message: detail ?? `Unexpected response (${response.status}).` };
  try {
    const record = response.status === 201 ? rec(payload, ["record"], "reply").record : null;
    if (record !== null && isRec(record) && record.chain_id === chainId && isSentChain(record, sent)) {
      return { state: "saved", record };
    }
  } catch (error) {
    if (!(error instanceof Refused)) throw error;
  }
  return { state: "unconfirmed", message: UNREADABLE };
}

/** What the saved records say about a save whose reply was lost, from the one record that follows the sent parent:
 * "saved" when it is the whole sent request; "not_saved" when none follows it or another record does, even one with the
 * same words; "unknown" when the read fails, cannot be read by this page or the history cannot be verified. A GET
 * only: never sends again. */
export async function settleChain(chainId: string, sent: ChainSent): Promise<SettleOutcome<ChainRecord>> {
  const parent = sentParent(sent);
  const url = `/api/chains/${encodeURIComponent(chainId)}/after?kind=${sent.kind}`
    + (parent === null ? "" : `&parent=${encodeURIComponent(parent)}`);
  let response: Response;
  try {
    response = await fetch(url, { headers: { Accept: "application/json", ...accountBinding() } });
  } catch {
    return { state: "unknown", message: NO_REPLY };
  }
  const body: unknown = await response.json().catch(() => null);
  if (!response.ok) return { state: "unknown", message: detailOf(body) ?? `Unexpected response (${response.status}).` };
  try {
    const found = rec(body, ["view_version", "history", "record"], "reply");
    if (found.view_version !== CHAIN_SETTLE_VERSION) throw new Refused("view_version: is not the version this page reads");
    const history = rec(found.history, ["state", "problem", "latest"], "history");
    if (history.state !== "valid") {
      if (history.state !== "invalid" || typeof history.problem !== "string" || history.problem === "") {
        throw new Refused("history: is not a history state with its problem");
      }
      return { state: "unknown", message: history.problem };
    }
    if (found.record === null) return { state: "not_saved" };
    const record = readRecord(sent.kind, found.record);
    const follows = sent.kind === "reviews" ? (record as StoredReview).parent_review_id
      : (record as StoredReading).parent_reading_id;
    if (record.chain_id !== chainId || follows !== parent) {
      throw new Refused("record: is not the record that follows the parent that was asked");
    }
    return isSentChain(record, sent) ? { state: "saved", record } : { state: "not_saved" };
  } catch (error) {
    if (!(error instanceof Refused)) throw error;
    return { state: "unknown", message: `The saved records could not be read by this page (${error.message}).` };
  }
}

/** What a reading form keeps after a refusal it sent: the view the page showed and the server's sentence. */
export type Kept409 = { view: ChainView; message: string };

/** On any 409 of a save (a stale parent, a changed chain, an approval that changed, a changed basis), the view the page
 * showed when it sent and the server's sentence, which the reloaded view is compared with; null for anything else. */
export function keptOn409(result: SaveResult, shown: ChainView): Kept409 | null {
  return result.state === "refused" && result.status === 409 ? { view: shown, message: result.detail } : null;
}

/** What changed since the page loaded, shown above the form after a 409: the server's sentence and the fixed lines of
 * basisChanges (never empty then), only while the basis the page showed differs from the one it now holds. */
export function changeBox(kept: Kept409 | null, view: ChainView): { message: string; lines: string[] } | null {
  if (kept === null || kept.view.basis_id === view.basis_id) return null;
  return { message: kept.message, lines: basisChanges(kept.view, view) };
}

/** A draft that a closed form still holds, as plain lines the owner can read and copy: each judged exposure by its name
 * (in the view's order; one the view no longer lists by its id), each horizon's word or "not chosen", then the line.
 * Empty when nothing is drafted. */
export function keptDraftLines(view: ChainView, draft: ReadingDraft): string[] {
  const named = new Map(view.exposures.map((exposure) => [exposure.id, exposure.name]));
  const ids = [...view.exposures.map((exposure) => exposure.id).filter((id) => Object.hasOwn(draft.judgments, id)),
    ...Object.keys(draft.judgments).filter((id) => !named.has(id))];
  const lines = ids.map((id) => `${named.get(id) ?? id}: ` + HORIZONS.map((horizon) => {
    const word = draft.judgments[id][horizon];
    return `${horizon === "short_term" ? "short term" : "long term"} ${word === undefined ? "not chosen" : judgmentWord(word)}`;
  }).join(", "));
  return draft.line.trim() === "" ? lines : [...lines, `Your line: ${draft.line}`];
}
