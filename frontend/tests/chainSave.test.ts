// The chain saver: one POST per review or reading, bound to the page's basis; a lost reply is settled by one GET of the
// record after the parent and counts as saved only when that record is the whole request that was sent. Every owner
// text here is a marked test value.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { CHAIN_HEADER, parseChain } from "../src/chains.ts";
import {
  changeBox, clearsChain, isSentChain, keptDraftLines, keptOn409, newRequestId, readingBody, reviewBody, sendChain,
  settleChain, type ChainSent, type ReadingBody,
} from "../src/chainSave.ts";

const read = (name: string): any =>
  JSON.parse(readFileSync(new URL(`./fixtures/chain-${name}.json`, import.meta.url), "utf8"));
const TEST = "TEST VALUE, not the owner's view: ";
const CHAIN = "refinery-runs";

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
const lost = (seen: Call[]) => (async (input: RequestInfo | URL, init?: RequestInit) => {
  seen.push({ url: String(input), init: init ?? {} });
  throw new TypeError("connection lost");
}) as typeof fetch;
const posts = (seen: Call[]) => seen.filter((call) => call.init.method === "POST").length;

/** The reading the settle fixture holds, as the page would have sent it. */
function sentReading(): ChainSent {
  const { record } = read("settle-reading");
  const body: ReadingBody = { request_id: record.request_id, parent_reading_id: record.parent_reading_id,
    chain_sha256: record.chain.sha256, approval_id: record.approval_id, basis_id: record.basis_id,
    judgments: record.judgments, line: ` ${record.line}\n` };
  return { kind: "readings", body, viewerId: record.account.user_id };
}
function sentReview(): ChainSent {
  const { record } = read("settle-review");
  return { kind: "reviews", viewerId: record.account.user_id, body: { request_id: record.request_id,
    parent_review_id: record.parent_review_id, chain_sha256: record.chain.sha256, status: record.status,
    notes: record.notes } };
}

test("newRequestId is 32 lowercase hexadecimal characters and differs each time", () => {
  assert.match(newRequestId(), /^[0-9a-f]{32}$/);
  assert.notEqual(newRequestId(), newRequestId());
});

test("the bodies carry the view's binding and the draft", () => {
  const shown = parseChain(read("available"));
  const draft = { judgments: { "cargo-owners": { short_term: "holds", long_term: "offset" },
    "fixed-carriers": { short_term: "neither", long_term: "not_sure" } }, line: TEST + "a line" } as const;
  const body = readingBody(shown, draft as any, "a".repeat(32));
  assert.deepEqual(Object.keys(body), ["request_id", "parent_reading_id", "chain_sha256", "approval_id", "basis_id",
    "judgments", "line"]);
  assert.equal(body.approval_id, shown.binding.approval_id);
  assert.equal(body.basis_id, shown.basis_id);
  assert.equal(body.parent_reading_id, shown.binding.parent_reading_id);
  const review = reviewBody(shown, { status: "needs_revision", notes: TEST + "notes" }, "b".repeat(32));
  assert.deepEqual(review, { request_id: "b".repeat(32), parent_review_id: shown.binding.parent_review_id,
    chain_sha256: shown.binding.chain_sha256, status: "needs_revision", notes: TEST + "notes" });
  assert.throws(() => readingBody(parseChain(read("no-reading")), draft as any, "a".repeat(32)), /approval/);
});

test("isSentChain matches the whole request", () => {
  const { record } = read("settle-reading");
  assert.equal(isSentChain(record, sentReading()), true);  // The line is compared as the server strips it.
  assert.equal(isSentChain(read("settle-review").record, sentReview()), true);
});

test("isSentChain refuses another request id with the same words", () => {
  const sent = sentReading();
  (sent.body as ReadingBody).request_id = "9".repeat(32);
  assert.equal(isSentChain(read("settle-reading").record, sent), false);
  const review = sentReview();
  review.body.request_id = "9".repeat(32);
  assert.equal(isSentChain(read("settle-review").record, review), false);
});

test("isSentChain refuses another account", () => {
  assert.equal(isSentChain(read("settle-reading").record, { ...sentReading(), viewerId: "u-2" }), false);
});

test("isSentChain refuses another basis, approval, chain version, judgments, line and parent", () => {
  const { record } = read("settle-reading");
  const change = (edit: (body: ReadingBody) => void): boolean => {
    const sent = sentReading();
    edit(sent.body as ReadingBody);
    return isSentChain(record, sent);
  };
  assert.equal(change((body) => { body.basis_id = "1".repeat(64); }), false);
  assert.equal(change((body) => { body.approval_id = "1".repeat(64); }), false);
  assert.equal(change((body) => { body.chain_sha256 = "1".repeat(64); }), false);
  assert.equal(change((body) => { body.judgments["cargo-owners"].short_term = "offset"; }), false);
  assert.equal(change((body) => { body.line = TEST + "another line"; }), false);
  assert.equal(change((body) => { body.parent_reading_id = "1".repeat(64); }), false);
  assert.equal(isSentChain(record, { ...sentReading(), kind: "reviews" } as ChainSent), false);
  assert.equal(isSentChain({ ...record, extra: 1 }, sentReading()), false);
  assert.equal(isSentChain(null, sentReading()), false);
  const review = sentReview();
  review.body = { ...review.body, status: "needs_revision" } as ChainSent["body"];
  assert.equal(isSentChain(read("settle-review").record, review), false);
});

test("sendChain sends one POST with the chain header and reads the saved record", async () => {
  const seen: Call[] = [];
  const result = await withFetch(replying(201, { record: read("settle-reading").record }, seen),
    () => sendChain(CHAIN, sentReading()));
  assert.equal(result.state, "saved");
  assert.equal(seen.length, 1);
  assert.equal(seen[0].url, `/api/chains/${CHAIN}/readings`);
  assert.equal((seen[0].init.headers as Record<string, string>)[CHAIN_HEADER], "1");
  assert.deepEqual(JSON.parse(String(seen[0].init.body)), sentReading().body);
});

test("sendChain: a lost reply and a reply of another save are unconfirmed, never a second POST", async () => {
  const seen: Call[] = [];
  assert.equal((await withFetch(lost(seen), () => sendChain(CHAIN, sentReading()))).state, "unconfirmed");
  const other = sentReading();
  (other.body as ReadingBody).request_id = "9".repeat(32);
  assert.equal((await withFetch(replying(201, { record: read("settle-reading").record }, seen),
    () => sendChain(CHAIN, other))).state, "unconfirmed");
  assert.equal((await withFetch(replying(500, { detail: "x" }, seen), () => sendChain(CHAIN, sentReading()))).state,
    "unconfirmed");
  assert.equal(posts(seen), 3);
});

test("the settled save keeps the draft on a 409", async () => {
  const latest = "c".repeat(64);
  const result = await withFetch(replying(409, { detail: "What this page showed has changed since it was loaded.",
    latest }), () => sendChain(CHAIN, sentReading()));
  assert.deepEqual(result, { state: "refused", status: 409, detail: "What this page showed has changed since it was "
    + "loaded.", latest });
  assert.equal(clearsChain(result, sentReading()), false);
  const saved = { state: "saved", record: read("settle-reading").record } as const;
  assert.equal(clearsChain(saved, sentReading()), true);
  assert.equal(clearsChain(saved, { ...sentReading(), viewerId: "u-2" }), false);
  assert.equal(clearsChain({ state: "unconfirmed", message: "x" }, sentReading()), false);
  const other = await withFetch(replying(409, { detail: "x" }), () => sendChain(CHAIN, sentReading()));
  assert.equal(other.state, "unconfirmed");
});

test("settleChain sends no second POST", async () => {
  const seen: Call[] = [];
  const settled = await withFetch(replying(200, read("settle-reading"), seen), () => settleChain(CHAIN, sentReading()));
  assert.equal(settled.state, "saved");
  assert.equal(posts(seen), 0);
  assert.equal(seen.length, 1);
  assert.equal(seen[0].url, `/api/chains/${CHAIN}/after?kind=readings`);
  const parented = sentReading();
  (parented.body as ReadingBody).parent_reading_id = "d".repeat(64);
  const none: Call[] = [];
  const nothing = await withFetch(replying(200, read("settle-none"), none), () => settleChain(CHAIN, parented));
  assert.deepEqual(nothing, { state: "not_saved" });
  assert.equal(none[0].url, `/api/chains/${CHAIN}/after?kind=readings&parent=${"d".repeat(64)}`);
  assert.equal(posts(none), 0);
});

test("settleChain: another save's record is not saved, an unreadable history or reply is unknown", async () => {
  const other = sentReading();
  (other.body as ReadingBody).request_id = "9".repeat(32);
  assert.deepEqual(await withFetch(replying(200, read("settle-reading")), () => settleChain(CHAIN, other)),
    { state: "not_saved" });
  const invalid = { view_version: "chain-settle-0.1", history: { state: "invalid", problem: "The saved readings "
    + "history is inconsistent", latest: null }, record: null };
  const unknown = await withFetch(replying(200, invalid), () => settleChain(CHAIN, sentReading()));
  assert.equal(unknown.state, "unknown");
  const broken = { ...read("settle-reading"), view_version: "chain-settle-0.2" };
  assert.equal((await withFetch(replying(200, broken), () => settleChain(CHAIN, sentReading()))).state, "unknown");
  assert.equal((await withFetch(lost([]), () => settleChain(CHAIN, sentReading()))).state, "unknown");
  assert.equal((await withFetch(replying(500, { detail: "x" }), () => settleChain(CHAIN, sentReading()))).state,
    "unknown");
  const review = await withFetch(replying(200, read("settle-review")), () => settleChain(CHAIN, sentReview()));
  assert.equal(review.state, "saved");
});

test("after any 409 the sent view is kept, and what changed is shown only when the basis differs", () => {
  const sent = parseChain(read("available"));
  const reloaded = parseChain(read("evidence-changed"));
  const noApproval = "The chain has no current approval, or it is not this one; reload to see it";
  const kept = keptOn409({ state: "refused", status: 409, detail: noApproval, latest: null }, sent);
  assert.deepEqual(kept, { view: sent, message: noApproval });
  const stale = keptOn409({ state: "refused", status: 409, detail: "A later reading followed it", latest: "c".repeat(64) },
    sent);
  assert.equal(stale?.message, "A later reading followed it");
  assert.equal(keptOn409({ state: "refused", status: 422, detail: "x", latest: null }, sent), null);
  assert.equal(keptOn409({ state: "unconfirmed", message: "x" }, sent), null);
  assert.equal(changeBox(stale, sent), null);  // Another tab's reading: the basis is the same, so no change is listed.
  assert.equal(changeBox(null, reloaded), null);
  const box = changeBox(kept, reloaded);
  assert.equal(box?.message, noApproval);
  assert.ok(box !== null && box.lines.includes("The chain's approval changed."), JSON.stringify(box));
});

test("a draft the closed form keeps is shown as lines that can be copied", () => {
  const shown = parseChain(read("available"));
  const [first] = shown.exposures;
  assert.deepEqual(keptDraftLines(shown, { judgments: {}, line: "  " }), []);
  assert.deepEqual(keptDraftLines(shown, { judgments: { [first.id]: { short_term: "not_sure" } },
    line: `${TEST}the freight parties look closest to me.` }), [
    `${first.name}: short term not sure, long term not chosen`,
    `Your line: ${TEST}the freight parties look closest to me.`]);
  assert.deepEqual(keptDraftLines(shown, { judgments: { gone: { short_term: "holds", long_term: "offset" } }, line: "" }),
    ["gone: short term holds, long term offset"]);
});
