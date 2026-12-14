// The follow-up block of an event page, against replies the backend serves (captured by tests/test_desk_api.py into
// fixtures/follow-up-*.json): an entry without notes, with an open follow-up, with a note saved on an earlier version,
// and a closed one. The reader is fail-closed and names the place and rule of each refusal. A note is one POST bound
// to the version on screen; a lost reply is settled from the record that follows its parent and is never sent again.
// Every owner text here is a marked test value, never a view of the owner's.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { atEnds } from "./serverTextCases.ts";
import { bindAdminAccount } from "../src/admin/adminApi.ts";
import { clearsDraft, FOLLOW_UP_HEADER, settleFollowUp, type Sent } from "../src/desk.ts";
import {
  canClose, differsLine, fetchFollowUp, FOLLOW_UP_VIEW_VERSION, followsOf, followUpRefusal, noteBody, NOT_HELD_NOTE,
  notHeldFacts, notHeldWhy, saveEventNote, savedOnLine, seenBy, sentNote, versionNote, type FollowUpView, type NoteBody,
  type NoteRecord,
} from "../src/followUp.ts";

type Name = "empty" | "open" | "changed" | "closed" | "unreadable-archive";
const NAMES: readonly Name[] = ["empty", "open", "changed", "closed"];
const fixture = (name: Name): FollowUpView =>
  JSON.parse(readFileSync(new URL(`./fixtures/follow-up-${name}.json`, import.meta.url), "utf8"));
const after = (name: "closing" | "none") =>
  JSON.parse(readFileSync(new URL(`./fixtures/follow-up-after-${name}.json`, import.meta.url), "utf8"));
const ITEM = "eia-todayinenergy:2a2d67884b035117ce49";
const loose = (value: unknown) => value as Record<string, unknown>;
const noteOf = (view: FollowUpView) => view.records.find((one) => one.record_kind === "event_note") as NoteRecord;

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
/** A server whose POST never answers (the note may or may not have arrived) and whose other reads answer `read`. */
const lostThen = (read: typeof fetch, seen: Call[]) => (async (input: RequestInfo | URL, init?: RequestInit) => {
  if (init?.method === "POST") {
    seen.push({ url: String(input), init });
    throw new TypeError("connection lost");
  }
  return read(input, init);
}) as typeof fetch;
const posts = (seen: Call[]) => seen.filter((call) => call.init.method === "POST").length;

function refusalOf(name: Name, change: (view: FollowUpView) => void): string | null {
  const view = fixture(name);
  change(view);
  return followUpRefusal(view, ITEM);
}
/** The reply is refused at `place`, and the refusal names the place and rule, never a served value. */
function refusedAt(place: string, name: Name, change: (view: FollowUpView) => void): void {
  const refusal = refusalOf(name, change);
  assert.ok(refusal?.startsWith(`${place}: `), `expected a refusal at ${place}, got ${refusal}`);
  assert.doesNotMatch(refusal, /Synthetic|TEST VALUE|operator|eia\.gov/, "a refusal names a place, never a value");
}

test("the reader accepts the four captured replies and refuses another version", async () => {
  for (const name of NAMES) assert.equal(followUpRefusal(fixture(name), ITEM), null, name);
  assert.equal(fixture("open").view_version, FOLLOW_UP_VIEW_VERSION);
  refusedAt("view_version", "open", (view) => { view.view_version = "follow-up-view-0.1"; });
  refusedAt("reply", "open", (view) => { loose(view).extra = 1; });
  refusedAt("reply", "open", (view) => { delete loose(view).thread; });
  refusedAt("item_id", "open", (view) => { view.item_id = "fed-monetary:0123456789abcdef0123"; });
  refusedAt("records[0]", "open", (view) => { loose(view.records[0]).score = 1; });
  refusedAt("records[0].about", "open", (view) => { loose(view.records[0]).about = { kind: "event", id: "x" }; });
  refusedAt("records[0].on_latest", "open", (view) => { noteOf(view).on_latest = false; });
  refusedAt("records[0]", "changed", (view) => { noteOf(view).differs = ["bad" as never]; });
  refusedAt("records[0].differs", "open", (view) => { noteOf(view).differs = ["title"]; });
  refusedAt("thread.state", "closed", (view) => { loose(view.thread).state = "open"; });
  refusedAt("thread.state", "open", (view) => { loose(view.thread).state = "closed"; });
  refusedAt("thread", "open", (view) => { loose(view.thread).latest_note_id = "e".repeat(64); });
  refusedAt("thread", "open", (view) => { view.thread = null; });
  refusedAt("held", "open", (view) => { view.held = false; });
  refusedAt("ledger", "open", (view) => { view.ledger = { state: "invalid", problem: "x", latest: null }; });
  // A reply for another entry than the one asked for is refused too.
  assert.ok(followUpRefusal(fixture("open"), "fed-monetary:0123456789abcdef0123")?.startsWith("item_id: "));
  // The fetch shows a refused reply as an error naming the place, and a missing entry as missing.
  const bad = fixture("open");
  bad.view_version = "follow-up-view-0.1";
  assert.deepEqual(await withFetch(replying(200, bad), () => fetchFollowUp(ITEM)), { state: "error",
    message: "The reply could not be read by this page (view_version: is not the version this page reads)." });
  assert.equal((await withFetch(replying(200, fixture("open")), () => fetchFollowUp(ITEM))).state, "ready");
  assert.equal((await withFetch(replying(404, { detail: "No such entry" }), () => fetchFollowUp(ITEM))).state, "missing");
  const down = await withFetch((async () => { throw new TypeError("refused"); }) as typeof fetch,
    () => fetchFollowUp(ITEM));
  assert.equal(down.state, "error");
});

test("the request path encodes the entry id once", async () => {
  const seen: Call[] = [];
  await withFetch(replying(200, fixture("open"), seen), () => fetchFollowUp(ITEM));
  assert.deepEqual(seen.map((call) => [call.url, call.init.method]),
    [["/api/events/inbox/eia-todayinenergy%3A2a2d67884b035117ce49/follow-up", undefined]]);
  const view = fixture("open");
  const body = noteBody(view, { text: "TEST VALUE, not the owner's view: a note.", question: "", expectation: "",
    checkBy: "", follows: null });
  const posted: Call[] = [];
  await withFetch(replying(500, { detail: "x" }, posted), () => saveEventNote(ITEM, body));
  assert.equal(posted[0].url, "/api/events/inbox/eia-todayinenergy%3A2a2d67884b035117ce49/notes");
  assert.ok(!posted[0].url.includes("%253A"), "the colon is encoded once, never twice");
});

test("a note body binds the version on screen and the ledger's latest id", async () => {
  const view = fixture("open");
  const draft = { text: "  TEST VALUE, not the owner's view: a second note.  ", question: "", expectation: "", checkBy: "",
    follows: followsOf(view) };
  const body = noteBody(view, draft);
  assert.deepEqual(body, { parent_note_id: view.ledger.latest, origin: { item_id: ITEM,
    content_sha256: view.current!.content_sha256 }, follows: view.thread!.latest_note_id,
  text: "TEST VALUE, not the owner's view: a second note.", question: null, expectation: null, check_by: null });
  assert.deepEqual(Object.keys(body), ["parent_note_id", "origin", "follows", "text", "question", "expectation",
    "check_by"]);
  // An entry without notes has no parent and nothing to follow.
  const empty = fixture("empty");
  assert.equal(noteBody(empty, { ...draft, follows: followsOf(empty) }).parent_note_id, null);
  assert.equal(followsOf(empty), null);
  // The send: one POST with the follow-up header and the account, saved when the reply is the note that was sent.
  const note = noteOf(view);
  const { saved_on: _on, on_latest: _latest, differs: _differs, basis_held: _held, ...stored } = note;
  const record = { ...stored, parent_note_id: body.parent_note_id, text: body.text, follows: body.follows,
    question: null, expectation: null, check_by: null };
  bindAdminAccount("local-operator-id");
  const seen: Call[] = [];
  try {
    assert.deepEqual(await withFetch(replying(201, { record }, seen), () => saveEventNote(ITEM, body)),
      { state: "saved", record });
  } finally {
    bindAdminAccount(null);
  }
  assert.equal(seen.length, 1);
  assert.equal(seen[0].init.method, "POST");
  assert.deepEqual(seen[0].init.headers, { "Content-Type": "application/json", Accept: "application/json",
    [FOLLOW_UP_HEADER]: "1", "X-Second-Order-Account": "local-operator-id" });
  assert.deepEqual(JSON.parse(String(seen[0].init.body)), body);
  // A 409 carries the latest id; another 4xx is a refusal; nothing else proves the note was saved.
  const run = (fake: typeof fetch) => withFetch(fake, () => saveEventNote(ITEM, body));
  const latest = "f".repeat(64);
  assert.deepEqual(await run(replying(409, { detail: "The parent is not the latest record; reload to see it", latest })),
    { state: "refused", status: 409, detail: "The parent is not the latest record; reload to see it", latest });
  assert.deepEqual(await run(replying(422, { detail: "the note must be 1 to 2000 characters" })),
    { state: "refused", status: 422, detail: "the note must be 1 to 2000 characters", latest: null });
  assert.equal((await run(replying(500, { detail: "The local records could not be written (OSError)" }))).state,
    "unconfirmed");
  assert.equal((await run(replying(409, { detail: "x" }))).state, "unconfirmed");
  for (const other of [{ ...record, text: "TEST VALUE, not the owner's view: another note." },
    { ...record, parent_note_id: "e".repeat(64) }, { ...record, question: "TEST VALUE, not the owner's view: q?" },
    { ...record, about: { kind: "event", id: "fed-monetary:0123456789abcdef0123" } }]) {
    assert.equal((await run(replying(201, { record: other }))).state, "unconfirmed");
  }
  assert.equal((await run(replying(201, { record, extra: 1 }))).state, "unconfirmed");
  assert.deepEqual(await run(lostThen(replying(500, {}), [])), { state: "unconfirmed",
    message: "No reply arrived from the local server." });
});

test("an empty question, expectation or date is sent as null", () => {
  const view = fixture("empty");
  const words = "TEST VALUE, not the owner's view: words.";
  const blank = noteBody(view, { text: words, question: "   ", expectation: "\n", checkBy: "", follows: null });
  assert.deepEqual([blank.question, blank.expectation, blank.check_by], [null, null, null]);
  const full = noteBody(view, { text: words, question: " TEST VALUE, not the owner's view: q? ",
    expectation: "TEST VALUE, not the owner's view: e.", checkBy: "2026-12-01", follows: null });
  assert.deepEqual([full.question, full.expectation, full.check_by], ["TEST VALUE, not the owner's view: q?",
    "TEST VALUE, not the owner's view: e.", "2026-12-01"]);
  // An entry this machine does not hold has no version to bind a note to.
  const unheld = { ...view, held: false, current: null };
  assert.throws(() => noteBody(unheld, { text: words, question: "", expectation: "", checkBy: "", follows: null }));
});

test("a note saved on an earlier version is marked and names what differs", () => {
  const changed = fixture("changed");
  const note = noteOf(changed);
  assert.equal(note.on_latest, false);
  assert.equal(savedOnLine(note), "Saved on version 1 of 1");
  assert.equal(differsLine(note), "The title and the excerpt differ now.");
  // What you saw is the archive's version (with its excerpt); Now is the version on screen.
  const then = seenBy(changed, note);
  assert.equal(then.title, "Synthetic refinery margins article");
  assert.equal(then.excerpt, "Synthetic: refinery margins widened across the coastal region during the week");
  assert.equal(changed.current!.title, "Synthetic refinery margins article, revised");
  // A note on the latest version names no difference.
  assert.equal(differsLine(noteOf(fixture("open"))), null);
  // A version the archive does not hold falls back to the note's own record, which has no excerpt.
  const unheld = fixture("changed");
  unheld.versions = unheld.versions.filter((one) => one.content_sha256 !== noteOf(unheld).basis.event.content_sha256);
  noteOf(unheld).basis_held = false;
  assert.deepEqual(seenBy(unheld, noteOf(unheld)), { title: "Synthetic refinery margins article", excerpt: null,
    link: "https://www.eia.gov/todayinenergy/detail.php?id=90001", timestamp: "Wed, 07 Oct 2026  09:00:00 EST" });
  // One, two and three differences are worded plainly.
  const words = (differs: NoteRecord["differs"]) => differsLine({ ...note, differs });
  assert.equal(words(["link"]), "The link differs now.");
  assert.equal(words(["title", "excerpt", "timestamp"]), "The title, the excerpt and the feed timestamp differ now.");
  assert.match(words([])!, /earlier version/);
  // The server compared the excerpt too when it holds the version, so the unchanged list names it then.
  assert.equal(words([]), "This is an earlier version of the entry; its title, excerpt, link and timestamp are unchanged.");
  assert.equal(differsLine({ ...note, differs: [], basis_held: false }),
    "This is an earlier version of the entry; its title, link and timestamp are unchanged.");
});

test("a note whose version is not held is shown from its own record with the design's fixed sentence", () => {
  assert.equal(NOT_HELD_NOTE, "This machine does not hold the version this note was saved on; shown from the note's own "
    + "record.");
  // A held version shows nothing of the kind.
  assert.equal(notHeldFacts(fixture("changed"), noteOf(fixture("changed"))), null);
  // Archived but missing: the entry is on screen, the note's version is not among the held ones.
  const missing = fixture("changed");
  missing.versions = missing.versions.filter((one) => one.content_sha256 !== noteOf(missing).basis.event.content_sha256);
  noteOf(missing).basis_held = false;
  const own = { title: "Synthetic refinery margins article", excerpt: null,
    link: "https://www.eia.gov/todayinenergy/detail.php?id=90001", timestamp: "Wed, 07 Oct 2026  09:00:00 EST" };
  assert.deepEqual(notHeldFacts(missing, noteOf(missing)), { sentence: NOT_HELD_NOTE, facts: own });
  // The entry itself is not held (current null): every note is not on the latest version, none has differences, and
  // each still shows its own record's facts with the sentence.
  const gone = fixture("open");
  Object.assign(gone, { held: false, current: null, versions: [] });
  Object.assign(noteOf(gone), { on_latest: false, basis_held: false, differs: [] });
  assert.equal(followUpRefusal(gone, ITEM), null);
  assert.deepEqual(notHeldFacts(gone, noteOf(gone)), { sentence: NOT_HELD_NOTE, facts: own });
});

/** The empty fixture's entry as it reads while its source's archive is `state`: no version held, none numbered. */
function unnumbered(state: "missing" | "unreadable", problem: string | null = null): FollowUpView {
  const view = fixture("empty");
  Object.assign(view, { versions: [], archive: { state, problem } });
  Object.assign(view.current!, { version: null, versions: 0 });
  return view;
}

test("a version on screen without a number says why, and what can still be verified", () => {
  assert.equal(versionNote(fixture("empty")), null, "a numbered version needs no note");
  const sha = fixture("empty").current!.content_sha256.slice(0, 12);
  const verified = ` What can be verified: the version on screen, by its content SHA-256 (${sha}…), which a note `
    + "saved here is bound to.";
  const unread = unnumbered("unreadable", "The local archive is not readable JSON");
  assert.equal(followUpRefusal(unread, ITEM), null);
  assert.equal(versionNote(unread), "No version number: this source's local archive cannot be read (The local archive "
    + "is not readable JSON), so this entry's versions cannot be counted and earlier ones cannot be shown." + verified);
  const missing = unnumbered("missing");
  assert.equal(followUpRefusal(missing, ITEM), null);
  assert.equal(versionNote(missing), "No version number: no local archive of this source's versions is held on this "
    + "machine, so this entry's versions cannot be counted." + verified);
  // The archive reads, but does not hold the version on screen (it was retrieved while the archive could not be read).
  const behind = fixture("changed");
  behind.current = { ...behind.current!, version: null };
  assert.equal(followUpRefusal(behind, ITEM), null);
  assert.equal(versionNote(behind), "No version number: the local archive reads, but it does not hold the version on "
    + `screen (it holds 2 versions of this entry). What can be verified: the version on screen, by its content SHA-256 `
    + `(${behind.current.content_sha256.slice(0, 12)}…), which a note saved here is bound to.`);
  // An archive that is not read holds no version and numbers none; a problem is named only for an unreadable one.
  refusedAt("archive", "empty", (view) => { view.archive = { state: "unreadable", problem: null }; });
  refusedAt("archive", "empty", (view) => { view.archive = { state: "ok", problem: "x" }; });
  refusedAt("archive", "empty", (view) => { loose(view).archive = { state: "lost", problem: null }; });
  refusedAt("archive", "empty", (view) => { view.archive = { state: "missing", problem: null }; });
});

test("the closing control is offered only while the thread is open", () => {
  assert.equal(canClose(fixture("open")), true);
  assert.equal(canClose(fixture("changed")), true);
  assert.equal(canClose(fixture("closed")), false);
  assert.equal(canClose(fixture("empty")), false);
  const invalid = fixture("empty");
  invalid.ledger = { state: "invalid", problem: "The saved follow-ups are inconsistent: x", latest: null };
  assert.equal(canClose(invalid), false);
  // A closed thread offers a note, which opens it again: the thread still names its latest note to follow.
  assert.equal(followsOf(fixture("closed")), fixture("closed").thread!.latest_note_id);
});

test("a lost reply to a note is settled from the record that follows its parent, with one POST sent", async () => {
  const view = fixture("open");
  const body: NoteBody = noteBody(view, { text: "TEST VALUE, not the owner's view: a lost note.", question: "",
    expectation: "", checkBy: "", follows: followsOf(view) });
  const { saved_on: _on, on_latest: _latest, differs: _differs, basis_held: _held, ...stored } = noteOf(view);
  const record = { ...stored, parent_note_id: body.parent_note_id, text: body.text, follows: body.follows,
    question: null, expectation: null, check_by: null };
  const reply = { ...after("none"), ledger: { state: "valid", problem: null, latest: record.note_id }, record };
  const seen: Call[] = [];
  const server = lostThen(replying(200, reply, seen), seen);
  assert.equal((await withFetch(server, () => saveEventNote(ITEM, body))).state, "unconfirmed");
  const sent: Sent = sentNote(ITEM, body);
  // What is remembered is the whole request: the parent, the subject, the version named, follows, the words, the
  // question, the expectation and the date.
  assert.deepEqual(sent, { record_kind: "event_note", about: { kind: "event", id: ITEM }, ...body });
  assert.deepEqual(await withFetch(server, () => settleFollowUp(sent)), { state: "saved", record });
  assert.equal(posts(seen), 1);
  const read = seen.find((call) => call.init.method !== "POST")!;
  assert.equal(read.url, `/api/desk/follow-ups/after?parent=${body.parent_note_id}`);
  // Another note after the same parent is not this save; none after it is not saved; checking again sends no POST.
  const other = { ...reply, record: { ...record, text: "TEST VALUE, not the owner's view: another note." } };
  assert.deepEqual(await withFetch(replying(200, other), () => settleFollowUp(sent)), { state: "not_saved" });
  assert.deepEqual(await withFetch(replying(200, after("none")), () => settleFollowUp(sent)), { state: "not_saved" });
  const reads: Call[] = [];
  const down = (async (input: RequestInfo | URL, init?: RequestInit) => {
    reads.push({ url: String(input), init: init ?? {} });
    throw new TypeError("still down");
  }) as typeof fetch;
  assert.equal((await withFetch(down, () => settleFollowUp(sent))).state, "unknown");
  assert.equal((await withFetch(down, () => settleFollowUp(sent))).state, "unknown");
  assert.equal(posts(reads), 0);
  // An entry's first note has no parent: its settle read names none.
  const first = sentNote(ITEM, { ...body, parent_note_id: null });
  const firstSeen: Call[] = [];
  await withFetch(replying(200, after("none"), firstSeen), () => settleFollowUp(first));
  assert.equal(firstSeen[0].url, "/api/desk/follow-ups/after");
});

test("a note whose text has a character at an end that only trim() or only strip() removes is recognised as saved", async () => {
  const view = fixture("open");
  const { saved_on: _on, on_latest: _latest, differs: _differs, basis_held: _held, ...stored } = noteOf(view);
  for (const [text, words] of atEnds()) {
    const body = noteBody(view, { text, question: "", expectation: "", checkBy: "", follows: followsOf(view) });
    const record = { ...stored, parent_note_id: body.parent_note_id, text: words, follows: body.follows,
      question: null, expectation: null, check_by: null };
    // The 201 holds the words the server stored: the note is saved, not unconfirmed.
    assert.deepEqual(await withFetch(replying(201, { record }), () => saveEventNote(ITEM, body)),
      { state: "saved", record }, JSON.stringify(text));
    // A lost reply is settled from the record that follows the parent, and it is this save.
    const reply = { ...after("none"), ledger: { state: "valid", problem: null, latest: record.note_id }, record };
    assert.deepEqual(await withFetch(replying(200, reply), () => settleFollowUp(sentNote(ITEM, body))),
      { state: "saved", record }, JSON.stringify(text));
  }
});

// ---------------------------------------------------------------- a lost save is identified by its whole request

const ANOTHER = "e".repeat(64);
/** A note with every field set, its request as the page sends it, and the record follow_ups.py stores for it. */
function fullSave() {
  const view = fixture("open");
  const body = noteBody(view, { text: "TEST VALUE, not the owner's view: a note with every field.",
    question: "TEST VALUE, not the owner's view: does the next release agree?",
    expectation: "TEST VALUE, not the owner's view: margins stay wide.", checkBy: "2026-12-01",
    follows: followsOf(view) });
  const { saved_on: _on, on_latest: _latest, differs: _differs, basis_held: _held, ...stored } = noteOf(view);
  const record = { ...stored, parent_note_id: body.parent_note_id, text: body.text, follows: body.follows,
    question: body.question, expectation: body.expectation, check_by: body.check_by };
  return { view, body, record };
}
/** The settle read's reply when `record` is the one saved right after the parent. */
const settledOn = (record: { note_id: string }) => ({ ...after("none"),
  ledger: { state: "valid", problem: null, latest: record.note_id }, record });
const savedBoth = async (body: NoteBody, record: { note_id: string }, what: string) => {
  assert.deepEqual(await withFetch(replying(201, { record }), () => saveEventNote(ITEM, body)),
    { state: "saved", record }, `201: ${what}`);
  assert.deepEqual(await withFetch(replying(200, settledOn(record)), () => settleFollowUp(sentNote(ITEM, body))),
    { state: "saved", record }, `settle: ${what}`);
};

test("a note that differs from the sent request in one field is not this save, on the 201 and the settle read", async () => {
  const { body, record } = fullSave();
  await savedBoth(body, record, "the record as sent");
  const others: [string, typeof record][] = [
    ["another version of the entry",
      { ...record, basis: { event: { ...record.basis.event, content_sha256: ANOTHER } } }],
    ["no followed note", { ...record, follows: null }],
    ["another followed note", { ...record, follows: ANOTHER }],
    ["another question", { ...record, question: "TEST VALUE, not the owner's view: another question?" }],
    ["no question", { ...record, question: null }],
    ["another expectation", { ...record, expectation: "TEST VALUE, not the owner's view: another expectation." }],
    ["no expectation", { ...record, expectation: null }],
    ["another date", { ...record, check_by: "2026-12-02" }],
    ["no date", { ...record, check_by: null }],
  ];
  for (const [what, other] of others) {
    assert.equal((await withFetch(replying(201, { record: other }), () => saveEventNote(ITEM, body))).state,
      "unconfirmed", `201: ${what}`);
    assert.deepEqual(await withFetch(replying(200, settledOn(other)), () => settleFollowUp(sentNote(ITEM, body))),
      { state: "not_saved" }, `settle: ${what}`);
  }
  // A 201 whose record is about another kind of subject is not this save either.
  const thesis = { ...record, about: { kind: "thesis", id: ITEM } };
  assert.equal((await withFetch(replying(201, { record: thesis }), () => saveEventNote(ITEM, body))).state,
    "unconfirmed");
});

test("a note with each field as the server stores it is this save: str.strip(), an empty field as null", async () => {
  const { view, record } = fullSave();
  // Typed with spaces at the ends of the words, the question and the expectation, and no date.
  const typed = noteBody(view, { text: `  ${record.text}  `, question: `  ${record.question}\n`,
    expectation: ` ${record.expectation} `, checkBy: "", follows: followsOf(view) });
  const dateless = { ...record, check_by: null };
  await savedBoth(typed, dateless, "typed with spaces at the ends");
  // A request that still holds the spaces is compared after the server's own strip, which keeps U+FEFF.
  const raw: NoteBody = { ...typed, text: `\t${record.text}\n`, question: ` ${record.question}\u3000`,
    expectation: `\ufeff${record.expectation} ` };
  await savedBoth(raw, { ...dateless, expectation: `\ufeff${record.expectation}` }, "sent with the spaces in it");
  // An empty question, expectation and date are sent as null, and the record holds null.
  const blank = noteBody(view, { text: record.text, question: "   ", expectation: "\n", checkBy: "",
    follows: followsOf(view) });
  assert.deepEqual([blank.question, blank.expectation, blank.check_by], [null, null, null]);
  await savedBoth(blank, { ...record, question: null, expectation: null, check_by: null }, "empty fields sent as null");
});

test("a lost note whose settle read finds a record that differs only in its question keeps the draft", async () => {
  const { body, record } = fullSave();
  const other = { ...record, question: "TEST VALUE, not the owner's view: a question that was not sent?" };
  const seen: Call[] = [];
  const server = lostThen(replying(200, settledOn(other), seen), seen);
  const lost = await withFetch(server, () => saveEventNote(ITEM, body));
  assert.equal(lost.state, "unconfirmed");
  const sent = sentNote(ITEM, body);
  const settled = await withFetch(server, () => settleFollowUp(sent));
  assert.deepEqual(settled, { state: "not_saved" });
  assert.equal(posts(seen), 1);
  // The decision components/settledSave.ts takes before onSaved clears the draft: neither result clears it.
  assert.equal(clearsDraft(lost, sent), false);
  assert.equal(clearsDraft(settled, sent), false);
  // Even a result marked saved keeps the draft when its record is not the whole request that was sent.
  assert.equal(clearsDraft({ state: "saved", record: other }, sent), false);
  assert.equal(clearsDraft({ state: "saved", record }, sent), true);
  assert.equal(clearsDraft({ state: "unknown", message: "No reply arrived from the local server." }, sent), false);
});

test("parses the unreadable-archive fixture", () => {
  const view = fixture("unreadable-archive");
  assert.equal(followUpRefusal(view, "eia-todayinenergy:0123456789abcdef0123"), null);
  assert.deepEqual([view.held, view.current, view.archive.state], [false, null, "unreadable"]);
});

test("notHeldWhy names the unreadable archive and its problem", () => {
  const view = fixture("unreadable-archive");
  assert.equal(notHeldWhy(view), "Why: the inbox does not hold this entry now, and this source's local archive cannot "
    + `be read (${view.archive.problem}), so no earlier version of it can be shown.`);
});

test("notHeldWhy covers each archive state", () => {
  const view = fixture("unreadable-archive");
  const why = (state: FollowUpView["archive"]["state"]) => notHeldWhy({ ...view, archive: { state, problem: null } });
  assert.equal(why("missing"), "Why: the inbox does not hold this entry now, and no local archive of this source's "
    + "versions is held on this machine.");
  assert.equal(why("ok"), "Why: the inbox does not hold this entry now, and the local archive can be read but holds no "
    + "version of it.");
  assert.equal(why("imported"), "Why: the imported record's files hold no version of this entry.");
});

test("notHeldWhy is null when an entry is on screen", () => {
  for (const name of ["empty", "open", "changed", "closed"] as const) assert.equal(notHeldWhy(fixture(name)), null);
});
