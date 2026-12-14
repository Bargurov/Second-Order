// My tracking's group of event follow-ups (second_order/event_follow_view.py, tracking_group), as the Desk carries it
// (follow_ups.events), against replies captured from the server on SYNTHETIC worlds (tests/test_desk_event_tracking.py
// writes fixtures/desk-event-*.json). The reader is fail-closed and names the place and rule, never a value.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { deskRefusal, type DeskView } from "../src/desk.ts";
import { bindAdminAccount } from "../src/admin/adminApi.ts";
import {
  basisLine, canWriteEvent, eventCloser, eventFollowUpRefusal, eventNoteBody, EVENT_FOLLOW_VIEW_VERSION,
  eventTrackingRefusal, fetchEventFollowUp, isEventSent, newRequestId, saveEventFollowNote, screenOrigin,
  sentEventNote, settleEventFollowUp, type EventFollowView, type EventTracking,
} from "../src/eventFollowUp.ts";
import type { ManualEventView } from "../src/manualEvent.ts";

const desk = (name: "updated" | "open"): DeskView =>
  JSON.parse(readFileSync(new URL(`./fixtures/desk-event-${name}.json`, import.meta.url), "utf8"));
const group = (name: "updated" | "open"): EventTracking => (desk(name).follow_ups as unknown as { events: EventTracking })
  .events;
const loose = (value: unknown) => value as Record<string, any>;
const WHERE = "follow_ups.events";

function refusedAt(place: string, name: "updated" | "open", change: (events: Record<string, any>) => void): void {
  const events = group(name);
  change(loose(events));
  const refusal = eventTrackingRefusal(events, WHERE);
  assert.ok(refusal?.startsWith(`${place}: `), `expected a refusal at ${place}, got ${refusal}`);
  assert.doesNotMatch(refusal, /TEST VALUE|test-owner|Refinery|refinery/, "a refusal names a place, never a value");
}

test("both captured groups are read, and the Desk that carries them", () => {
  for (const name of ["updated", "open"] as const) {
    assert.equal(eventTrackingRefusal(group(name), WHERE), null, name);
    assert.equal(deskRefusal(desk(name)), null, name);
  }
  const [closed] = group("updated").threads;
  assert.deepEqual([closed.state, closed.line, closed.marks], ["closed", "updated_after_closing", []]);
  assert.equal(group("updated").closings.length, 1);
  const [open] = group("open").threads;
  assert.deepEqual([open.state, open.line, open.due], ["open", "basis_changed", "due"]);
});

test("the Desk reader refuses a missing group, an unknown field in it and one that does not read", () => {
  const view = loose(desk("updated"));
  delete view.follow_ups.events;
  assert.match(deskRefusal(view) ?? "", /^follow_ups: /);
  const other = loose(desk("updated"));
  other.follow_ups.events.threads[0].line = "updated_after_closing";
  other.follow_ups.events.threads[0].state = "open";
  assert.match(deskRefusal(other) ?? "", /^follow_ups\.events\.threads\[0\]\./);
});

test("a group is refused when its parts do not follow from each other", () => {
  refusedAt(`${WHERE}`, "open", (events) => { events.extra = 1; });
  refusedAt(`${WHERE}.state`, "open", (events) => { events.state = "broken"; });
  refusedAt(`${WHERE}.ledger`, "open", (events) => { events.ledger.state = "invalid"; });
  refusedAt(`${WHERE}.threads[0].line`, "open", (events) => { events.threads[0].line = "updated_after_closing"; });
  refusedAt(`${WHERE}.threads[0].marks`, "updated", (events) => { events.threads[0].marks = ["event updated since your note"]; });
  refusedAt(`${WHERE}.threads[0].event_problem`, "open", (events) => { events.threads[0].event = null; });
  refusedAt(`${WHERE}.threads[0].path`, "open", (events) => { events.threads[0].path = "/events/event/other"; });
  refusedAt(`${WHERE}.threads[0].closed`, "open", (events) => { events.threads[0].closed = { note_id: "0".repeat(64), saved_at: "2026-11-20T09:00:00+00:00" }; });
  refusedAt(`${WHERE}.closings[0].about`, "updated", (events) => { events.closings[0].about.kind = "event"; });
  refusedAt(`${WHERE}.closings[0].closes`, "updated", (events) => { events.closings[0].closes.ledger = "follow-ups"; });
});

test("an event that cannot be read keeps its thread listed with the sentence, and no line", () => {
  const events = group("open");
  const [thread] = events.threads;
  const unread = { ...thread, event: null, event_problem: "The event cannot be read.", line: null, marks: [],
    since: [], update: null, title: null };
  assert.equal(eventTrackingRefusal({ ...events, threads: [unread] }, WHERE), null);
  assert.ok(eventTrackingRefusal({ ...events, threads: [{ ...unread, line: "basis_changed" }] }, WHERE)
    ?.startsWith(`${WHERE}.threads[0].line: `));
});

test("a group that cannot be read lists nothing, and says why", () => {
  const sentence = "The event follow-ups could not be read on this machine (RuntimeError).";
  const withheld = { state: "unreadable", problem: sentence, ledger: { state: "invalid", problem: sentence, latest: null },
    threads: [], closings: [] };
  assert.equal(eventTrackingRefusal(withheld, WHERE), null);
  assert.ok(eventTrackingRefusal({ ...withheld, threads: group("open").threads }, WHERE)
    ?.startsWith(`${WHERE}.threads: `));
  assert.ok(eventTrackingRefusal({ ...withheld, closings: group("updated").closings }, WHERE)
    ?.startsWith(`${WHERE}.closings: `));
  assert.ok(eventTrackingRefusal({ ...withheld, problem: null }, WHERE)?.startsWith(`${WHERE}.problem: `));
  assert.ok(eventTrackingRefusal({ ...group("open"), ledger: withheld.ledger }, WHERE)?.startsWith(`${WHERE}.ledger: `));
});

test("a value that is not an object is refused without throwing", () => {
  for (const value of [null, 3, "x", [], undefined]) {
    assert.equal(eventTrackingRefusal(value, WHERE), `${WHERE}: does not have exactly the expected fields`);
  }
});

// ---------------------------------------------------------------- the page's read, writes and settling

const follow = (name: "none" | "open" | "updated"): EventFollowView =>
  JSON.parse(readFileSync(new URL(`./fixtures/event-follow-${name}.json`, import.meta.url), "utf8"));
const ID = "refinery-runs-and-distillate";
const ME = "local-operator";
const RID = "a".repeat(32);
const OTHER_RID = "b".repeat(32);
const SHA_1 = "46427ef388515c7d9c1d3117b603bbc7a6775e2b933753e97731e80c5685c09a";
const SHA_2 = "85f7f354514645b556f346fec7c5232a8ea3ec32dc74d75dc97d97bd53ea1bd8";
const page = (version: number, latest: number, sha256: string) => ({ id: ID, version, latest, sha256 }) as ManualEventView;
const ORIGIN = screenOrigin(page(1, 1, SHA_1));
const DRAFT = { text: " TEST VALUE: watch whether the distillate draw goes on. ", question: "", expectation: "",
  checkBy: "", follows: null };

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
const bare = (record: Record<string, any>): Record<string, any> => {
  const { named, on_latest, ...stored } = record;
  return stored;
};
const noteBody = (parent: string | null = null) => eventNoteBody(ORIGIN, parent, DRAFT, RID);
/** The note the server would store for the request: the fixture's first record with the request's own id. */
const storedNote = (request: string = RID, change: Record<string, unknown> = {}) =>
  ({ ...bare(follow("open").records[0] as any), request_id: request, ...change });
const withAccount = async (run: () => Promise<void>) => {
  bindAdminAccount(ME);
  try {
    await run();
  } finally {
    bindAdminAccount(null);
  }
};

test("the page's three captured reads are read, and refuse another event, another version and a contradicting thread", () => {
  assert.equal(EVENT_FOLLOW_VIEW_VERSION, "event-follow-up-view-0.1");
  for (const name of ["none", "open", "updated"] as const) assert.equal(eventFollowUpRefusal(follow(name), ID), null, name);
  assert.match(eventFollowUpRefusal(follow("open"), "another-event") ?? "", /^id: /);
  const other = loose(follow("open"));
  other.view_version = "event-follow-up-view-0.2";
  assert.match(eventFollowUpRefusal(other, ID) ?? "", /^view_version: /);
  const foreign = loose(follow("open"));
  foreign.records[0].about.id = "another-event";
  foreign.records[0].basis.event.id = "another-event";
  assert.match(eventFollowUpRefusal(foreign, ID) ?? "", /^records\[0\]\.about/);
  const open = loose(follow("open"));
  open.thread.state = "closed";
  open.thread.closed = { note_id: "0".repeat(64), saved_at: "2026-11-20T12:00:00+00:00" };
  assert.match(eventFollowUpRefusal(open, ID) ?? "", /^thread/);
  const version = loose(follow("open"));
  version.records[0].record_version = "event-follow-up-0.2";
  assert.match(eventFollowUpRefusal(version, ID) ?? "", /^records\[0\]/);
  const lost = loose(follow("open"));
  lost.thread = null;
  assert.match(eventFollowUpRefusal(lost, ID) ?? "", /^thread/);
  const extra = loose(follow("updated"));
  extra.records[1].closes.note_id = "0".repeat(64);
  assert.match(eventFollowUpRefusal(extra, ID) ?? "", /^(records|thread)/);
});

test("fetchEventFollowUp: ready for a read, missing for 404, an error for one the reader refuses", async () => {
  const seen: Call[] = [];
  const ready = await withFetch(replying(200, follow("open"), seen), () => fetchEventFollowUp(ID));
  assert.equal(ready.state, "ready");
  assert.equal(seen[0].url, `/api/events/manual/${ID}/follow-up`);
  assert.equal((await withFetch(replying(404, { detail: "No such event." }), () => fetchEventFollowUp(ID))).state, "missing");
  assert.equal((await withFetch(replying(200, follow("open")), () => fetchEventFollowUp("another-event"))).state, "error");
});

test("newRequestId: 32 lowercase hexadecimal characters, a hundred draws all distinct", () => {
  const ids = Array.from({ length: 100 }, newRequestId);
  assert.ok(ids.every((id) => /^[0-9a-f]{32}$/.test(id)));
  assert.equal(new Set(ids).size, 100);
});

test("F1: the origin is the page's own read; a write is allowed only on the latest version the follow-up read shares", () => {
  assert.deepEqual(screenOrigin(page(1, 1, SHA_1)), { id: ID, version: 1, sha256: SHA_1 });
  const view = follow("open");
  assert.equal(canWriteEvent(view, page(1, 1, SHA_1)), true);
  assert.equal(canWriteEvent(view, page(1, 1, "0".repeat(64))), false);   // another SHA-256
  assert.equal(canWriteEvent(view, page(2, 2, SHA_1)), false);            // another version
  assert.equal(canWriteEvent(follow("updated"), page(1, 2, SHA_1)), false); // the page shows an older version
  assert.equal(canWriteEvent(follow("updated"), page(2, 2, SHA_2)), true);
  assert.equal(canWriteEvent(view, { ...page(1, 1, SHA_1), id: "another-event" } as ManualEventView), false);
  assert.equal(canWriteEvent({ ...view, ledger: { state: "invalid", problem: "SYNTHETIC", latest: null } }, page(1, 1, SHA_1)), false);
  assert.equal(canWriteEvent({ ...view, event: null, event_problem: "SYNTHETIC" }, page(1, 1, SHA_1)), false);
});

test("eventNoteBody keeps the origin as given and trims the words as the server stores them", () => {
  const origin = { id: ID, version: 1, sha256: SHA_1 };
  assert.deepEqual(eventNoteBody(origin, null, { ...DRAFT, expectation: " TEST VALUE: e ", checkBy: "2026-12-01" }, RID),
    { parent_note_id: null, request_id: RID, origin, follows: null, text: "TEST VALUE: watch whether the distillate draw goes on.",
      question: null, expectation: "TEST VALUE: e", check_by: "2026-12-01" });
  assert.equal(eventNoteBody(origin, null, DRAFT, RID).origin, origin);
});

test("saveEventFollowNote: a 201 holding the whole request is saved, sent once with the header and the account", async () => {
  await withAccount(async () => {
    const seen: Call[] = [];
    const record = storedNote();
    assert.deepEqual(await withFetch(replying(201, { record }, seen), () => saveEventFollowNote(ID, noteBody())),
      { state: "saved", record });
    assert.equal(seen.length, 1);
    assert.equal(seen[0].url, `/api/events/manual/${ID}/notes`);
    assert.equal(seen[0].init.method, "POST");
    assert.deepEqual(seen[0].init.headers, { "Content-Type": "application/json", Accept: "application/json",
      "X-Second-Order-Follow-Up": "1", "X-Second-Order-Account": ME });
    assert.deepEqual(JSON.parse(String(seen[0].init.body)), noteBody());
  });
});

test("saveEventFollowNote: refusals, and replies that are not the sent request", async () => {
  const save = (status: number, body: unknown, request = noteBody()) =>
    withFetch(replying(status, body), () => saveEventFollowNote(ID, request));
  assert.deepEqual(await save(409, { detail: "CHANGED", latest: SHA_1 }),
    { state: "refused", status: 409, detail: "CHANGED", latest: SHA_1 });
  assert.equal((await save(409, { detail: "CHANGED", latest: SHA_1, extra: 1 })).state, "unconfirmed");
  assert.deepEqual(await save(422, { detail: "ORIGIN" }), { state: "refused", status: 422, detail: "ORIGIN", latest: null });
  assert.equal((await save(500, { detail: "boom" })).state, "unconfirmed");
  const lost = (async () => { throw new TypeError("network"); }) as unknown as typeof fetch;
  assert.equal((await withFetch(lost, () => saveEventFollowNote(ID, noteBody()))).state, "unconfirmed");
  for (const change of [{ basis: { event: { id: ID, version: 2, sha256: SHA_1 } } },
    { basis: { event: { id: ID, version: 1, sha256: SHA_2 } } }, { request_id: OTHER_RID },   // F2
    { text: "TEST VALUE: other words." }, { parent_note_id: SHA_1 }]) {
    assert.equal((await save(201, { record: storedNote(RID, change) })).state, "unconfirmed", JSON.stringify(change));
  }
  assert.equal((await save(201, { record: storedNote(RID, { account: { user_id: "someone-else", username: "x" } }) })).state,
    "saved");   // no account is bound here, so none is compared
  await withAccount(async () => {
    assert.equal((await save(201, { record: storedNote(RID, { account: { user_id: "someone-else", username: "x" } }) })).state,
      "unconfirmed");
  });
});

test("eventCloser POSTs exactly the given origin with a fresh request id, and reads nothing first", async () => {
  const closing = follow("updated").records[1] as any;
  const body = { parent_note_id: closing.parent_note_id as string, about: { kind: "manual_event", id: ID },
    closes: closing.closes.note_id as string, text: "TEST VALUE: closing this event follow-up." };
  const seen: Call[] = [];
  // The mocked server answers 409 CHANGED: no read is made first and nothing is sent again.
  const result = await withFetch(replying(409, { detail: "CHANGED", latest: SHA_2 }, seen), () => eventCloser(ID, ORIGIN).send(body));
  assert.deepEqual(result, { state: "refused", status: 409, detail: "CHANGED", latest: SHA_2 });
  assert.equal(seen.length, 1);
  assert.equal(seen[0].url, `/api/events/manual/${ID}/closings`);
  assert.equal((seen[0].init.headers as Record<string, string>)["X-Second-Order-Follow-Up"], "1");
  const sent = JSON.parse(String(seen[0].init.body));
  assert.deepEqual(Object.keys(sent).sort(), ["closes", "origin", "parent_note_id", "request_id", "text"]);
  assert.deepEqual(sent.origin, ORIGIN);
  assert.match(sent.request_id, /^[0-9a-f]{32}$/);
  // The sent request the control looks for after a lost reply names that same request id, and a new send a new one.
  const closer = eventCloser(ID, ORIGIN);
  const first = closer.sentOf(body) as any;
  assert.deepEqual(closer.sentOf(body), first);
  assert.notEqual((closer.sentOf({ ...body }) as any).request_id, first.request_id);
  const echoed: Call[] = [];
  const stored = (call: Call) => ({ ...bare(closing), request_id: JSON.parse(String(call.init.body)).request_id });
  const saved = await withFetch((async (url: RequestInfo | URL, init?: RequestInit) => {
    echoed.push({ url: String(url), init: init ?? {} });
    return new Response(JSON.stringify({ record: stored(echoed[0]) }), { status: 201 });
  }) as typeof fetch, async () => {
    const fresh = eventCloser(ID, { id: ID, version: 1, sha256: SHA_1 });
    const result = await fresh.send(body);
    return { result, sent: fresh.sentOf(body) };
  });
  assert.equal(saved.result.state, "saved");
  assert.equal((saved.sent as any).request_id, JSON.parse(String(echoed[0].init.body)).request_id);
});

test("F2: settleEventFollowUp reads once with the account binding, never POSTs, and saves only the whole request", async () => {
  const sent = sentEventNote(ID, noteBody());
  const reply = (record: unknown, account = { user_id: ME, username: "operator" }) => ({
    view_version: "event-follow-up-settle-0.1", ledger: { state: "valid", problem: null, latest: SHA_1 }, record, account });
  await withAccount(async () => {
    const seen: Call[] = [];
    const record = storedNote();
    assert.deepEqual(await withFetch(replying(200, reply(record), seen), () => settleEventFollowUp(sent)),
      { state: "saved", record });
    assert.equal(seen.length, 1);
    assert.equal(seen[0].url, "/api/events/manual/follow-ups/after");
    assert.equal(seen[0].init.method ?? "GET", "GET");
    assert.equal((seen[0].init.headers as Record<string, string>)["X-Second-Order-Account"], ME);
    const settle = (body: unknown, status = 200, request = sent) =>
      withFetch(replying(status, body), () => settleEventFollowUp(request));
    assert.equal((await settle(reply(storedNote(OTHER_RID)))).state, "not_saved");
    assert.equal((await settle(reply(storedNote(RID, { account: { user_id: "someone-else", username: "x" } })))).state,
      "not_saved");
    assert.equal((await settle(reply(null))).state, "not_saved");
    assert.equal((await settle(reply(storedNote(RID, { text: "TEST VALUE: other." })))).state, "not_saved");
    assert.equal((await settle({ detail: "account_changed" }, 401)).state, "unknown");
    assert.equal((await settle({ ...reply(record), ledger: { state: "invalid", problem: "SYNTHETIC", latest: null } })).state, "unknown");
    assert.equal((await settle({ ...reply(record), view_version: "x" })).state, "unknown");
    assert.equal((await settle(reply(record, { user_id: "someone-else", username: "x" }))).state, "unknown");
  });
  const parented = sentEventNote(ID, noteBody(SHA_1));
  const seen: Call[] = [];
  await withFetch(replying(200, reply(null), seen), () => settleEventFollowUp(parented));
  assert.equal(seen[0].url, `/api/events/manual/follow-ups/after?parent=${SHA_1}`);
  assert.deepEqual(seen[0].init.headers, { Accept: "application/json" });
});

test("isEventSent: the request id, the account, the origin, the kind and the words must all be the ones sent", () => {
  const sent = sentEventNote(ID, noteBody());
  const user = { user_id: ME };
  assert.equal(isEventSent(storedNote(), sent, user), true);
  assert.equal(isEventSent(storedNote(), sent, null), true);
  assert.equal(isEventSent(storedNote(OTHER_RID), sent, user), false);
  assert.equal(isEventSent(storedNote(), sent, { user_id: "x" }), false);
  assert.equal(isEventSent(storedNote(RID, { record_kind: "closing" }), sent, user), false);
  assert.equal(isEventSent(storedNote(RID, { about: { kind: "manual_event", id: "x" } }), sent, user), false);
  assert.equal(isEventSent(storedNote(RID, { question: "TEST VALUE: q" }), sent, user), false);
  const dated = sentEventNote(ID, { ...noteBody(), check_by: "2026-12-01" });
  assert.equal(isEventSent(storedNote(RID, { check_by: "2026-12-01" }), dated, user), true);
  assert.equal(isEventSent(storedNote(RID, { check_by: "2026-12-02" }), dated, user), false);
  assert.equal(isEventSent(storedNote(RID, { check_by: null }), dated, user), false);
  const undated = sentEventNote(ID, { ...noteBody(), check_by: null });
  assert.equal(isEventSent(storedNote(RID, { check_by: null }), undated, user), true);
  assert.equal(isEventSent(storedNote(RID, { check_by: "2026-12-01" }), undated, user), false);   // stored as sent: null stays null
  assert.equal(isEventSent(null, sent, user), false);
  assert.equal(isEventSent({}, sent, user), false);
});

test("basisLine gives the three sentences", () => {
  const [line] = group("open").threads;
  assert.equal(basisLine(line), "Saved on version 1 · Updated 18 Nov 2026 · new observation");
  assert.equal(basisLine({ ...line, update: null, since: [] }), "Saved on version 1 · no verified update since");
  assert.equal(basisLine({ ...line, basis_verifies: false, since: [], update: null }),
    "Version 1 is not as it was when your record named it");
});
