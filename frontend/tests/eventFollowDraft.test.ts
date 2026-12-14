// The event page's kept words (src/eventFollowDraft.ts): a send from the note form or its Close… that does not end
// "saved" keeps the owner's words in this tab's sessionStorage, under second-order:event-follow-draft:<event id>, one
// slot per kind (a note's and a closing's), each with every field's words, the version and SHA-256 they were written
// on, the account the page was bound to and the whole sent request (none for words never sent). A send that ends
// "saved" drops its own kind only. The next load takes them (read, then removed): another account's are not shown;
// words a record holds as their whole request, by that account, were saved and do not come back. Close…'s words are
// kept when a read shows the thread no longer open, and the note form's when Reload is chosen. Leaving the page asks
// for any words on screen that are not the kept ones. Storage that refuses is no storage. Every owner text here is a
// marked test value.
import assert from "node:assert/strict";
import { test } from "node:test";
import type { Closer } from "../src/components/CloseFollowUp.tsx";
import type { ClosingBody, SaveResult } from "../src/desk.ts";
import type { EventSent } from "../src/eventFollowUp.ts";
import {
  DRAFT_KEY, draftKey, dropKind, keepingCloser, keepingSends, keepSent, keepShown, keptLine, LEAVE_WORDS, NOT_OPEN,
  peekKept, putBack, putKept, restoredLine, restorePlan, savedLine, takeKept, unkept, unsentClosing, unsentNote,
  wasSaved, type Kept, type KeptClosing, type KeptNote,
} from "../src/eventFollowDraft.ts";

const ID = "synthetic-home-event";
const OTHER = "synthetic-other-event";
const SHA_2 = "2".repeat(64);
const SHA_3 = "3".repeat(64);
const PARENT = "c".repeat(64);
const USER = "u-0123456789abcdef";  // SYNTHETIC accounts.
const OTHER_USER = "u-fedcba9876543210";
type SentNote = Extract<EventSent, { record_kind: "event_follow_note" }>;
type SentClosing = Extract<EventSent, { record_kind: "closing" }>;
const NOTE: SentNote = { record_kind: "event_follow_note", event_id: ID, request_id: "a".repeat(32),
  origin: { id: ID, version: 2, sha256: SHA_2 }, parent_note_id: PARENT, follows: PARENT,
  text: "TEST VALUE: words written before the newer version.", question: "TEST VALUE: does the newer version hold?",
  expectation: "TEST VALUE: the runs stay where they are.", check_by: "2026-12-11" };
const CLOSING: SentClosing = { record_kind: "closing", event_id: ID, request_id: "b".repeat(32),
  origin: { id: ID, version: 2, sha256: SHA_2 }, parent_note_id: PARENT, closes: PARENT,
  text: "TEST VALUE: closing words written on the earlier version." };
const NOTE_WORDS = { text: NOTE.text, question: "TEST VALUE: does the newer version hold?",
  expectation: "TEST VALUE: the runs stay where they are.", checkBy: "2026-12-11" };
const NOTE_PART: KeptNote = { account: null, version: 2, sha256: SHA_2, sent: NOTE, words: NOTE_WORDS };
const CLOSING_PART: KeptClosing = { account: null, version: 2, sha256: SHA_2, sent: CLOSING,
  words: { text: CLOSING.text } };
const BOTH: Kept = { v: 3, event: ID, note: NOTE_PART, closing: CLOSING_PART };
const EMPTY = { text: "", question: "", expectation: "", checkBy: "" };
const AT_3 = { version: 3, sha256: SHA_3 };

function storage(start: Record<string, string> = {}) {
  const held = new Map(Object.entries(start));
  return { getItem: (key: string) => held.get(key) ?? null, setItem: (key: string, value: string) => { held.set(key, value); },
    removeItem: (key: string) => { held.delete(key); }, held };
}
/** A browser that refuses its storage: every call throws. */
const refusing = { getItem: (): string | null => { throw new Error("SecurityError"); },
  setItem: (): void => { throw new Error("QuotaExceededError"); }, removeItem: (): void => { throw new Error("SecurityError"); } };

/** The record the server stores for `sent`, as the page's read lists it, by `user` (the local operator unless named),
 * with `change` made. */
const recordFor = (sent: EventSent, user = "local-operator", change: Record<string, unknown> = {}) => ({
  about: { kind: "manual_event", id: sent.event_id }, account: { user_id: user, username: "SYNTHETIC" },
  basis: { event: sent.origin }, note_id: "e".repeat(64), parent_note_id: sent.parent_note_id,
  record_version: "event-follow-up-0.1", request_id: sent.request_id, saved_at: "2026-11-18T12:00:00Z", sequence: 3,
  text: sent.text, record_kind: sent.record_kind,
  ...(sent.record_kind === "closing" ? { closes: { ledger: "event-follow-ups", note_id: sent.closes } }
    : { follows: sent.follows, question: sent.question, expectation: sent.expectation, check_by: sent.check_by }),
  named: { version: sent.origin.version, sha256: sent.origin.sha256 }, on_latest: true, ...change });

const saved = { state: "saved", record: {} } as const;
const refused = { state: "refused", status: 409, detail: "SYNTHETIC refusal", latest: null } as const;
/** The four functions of a note's save, as useSettledSave takes them, with the outcomes given. */
function sends(sendGives: SaveResult | Error, settleGives: { state: string } = { state: "not_saved" }, cleared = true) {
  return {
    send: async (): Promise<SaveResult> => {
      if (sendGives instanceof Error) throw sendGives;
      return sendGives;
    },
    sentOf: (body: EventSent): EventSent => body,
    settle: async () => settleGives,
    clears: (outcome: { state: string }) => cleared && outcome.state === "saved",
  };
}
/** The event page's closer, its POST answering `gives`. */
const closer = (gives: SaveResult): Closer => ({ send: async () => gives, sentOf: () => CLOSING,
  settle: async () => ({ state: "not_saved" }), clears: (outcome) => outcome.state === "saved",
  noun: "event follow-up", records: "event follow-ups", notSaved: "SYNTHETIC" });
const BODY: ClosingBody = { parent_note_id: PARENT, about: { kind: "manual_event", id: ID }, closes: PARENT,
  text: CLOSING.text };

test("the key names the event", () => {
  assert.equal(DRAFT_KEY, "second-order:event-follow-draft:");
  assert.equal(draftKey(ID), "second-order:event-follow-draft:synthetic-home-event");
});

test("a send not ending \"saved\" keeps its words, its whole request and the account; a saved one drops its own kind",
  async () => {
    for (const outcome of [refused, { state: "refused", status: 422, detail: "SYNTHETIC", latest: null } as const,
      { state: "unconfirmed", message: "SYNTHETIC" } as const]) {
      const tab = storage();
      assert.deepEqual(await keepingSends(tab, sends(outcome), null).send(NOTE), outcome,
        "the outcome is passed on unchanged");
      assert.deepEqual(peekKept(tab, ID), { v: 3, event: ID, note: NOTE_PART, closing: null }, outcome.state);
    }
    const bound = storage();
    await keepingSends(bound, sends(refused), USER).send(NOTE);
    assert.deepEqual(peekKept(bound, ID)?.note, { ...NOTE_PART, account: USER }, "the account the page is bound to");
    const tab = storage({ [draftKey(ID)]: JSON.stringify({ ...BOTH, closing: null }) });
    await keepingSends(tab, sends(saved), null).send(NOTE);
    assert.equal(tab.held.has(draftKey(ID)), false, "nothing else was kept: the key goes");
    // A "saved" reply that is not the sent request does not end "saved"; a send that throws keeps its words too.
    const unconfirmed = storage();
    await keepingSends(unconfirmed, sends(saved, undefined, false), null).send(NOTE);
    assert.deepEqual(peekKept(unconfirmed, ID)?.note, NOTE_PART);
    const thrown = storage();
    await assert.rejects(keepingSends(thrown, sends(new Error("SYNTHETIC")), null).send(NOTE), /SYNTHETIC/);
    assert.deepEqual(peekKept(thrown, ID)?.note, NOTE_PART);
  });

test("a settling read keeps the words unless it ends \"saved\"", async () => {
  for (const state of ["not_saved", "unknown"]) {
    const tab = storage();
    const kept = keepingSends(tab, sends({ state: "unconfirmed", message: "SYNTHETIC" }, { state }), null);
    await kept.send(NOTE);
    assert.deepEqual(await kept.settle(NOTE), { state });
    assert.deepEqual(peekKept(tab, ID)?.note, NOTE_PART, state);
  }
  const tab = storage();
  const kept = keepingSends(tab, sends({ state: "unconfirmed", message: "SYNTHETIC" }, saved), null);
  await kept.send(NOTE);
  assert.ok(tab.held.has(draftKey(ID)), "kept while the outcome is not known");
  await kept.settle(NOTE);
  assert.equal(tab.held.has(draftKey(ID)), false, "a settled \"saved\" drops it");
});

test("(a) a closing refused, then a note refused: each keeps its own words, and leaving asks nothing", async () => {
  const tab = storage();
  const plain = closer(refused);
  const keeping = keepingCloser(tab, plain, null);
  assert.deepEqual([keeping.noun, keeping.records, keeping.notSaved, keeping.sentOf, keeping.clears],
    [plain.noun, plain.records, plain.notSaved, plain.sentOf, plain.clears], "nothing else of the closer changes");
  assert.deepEqual(await keeping.send(BODY), refused);
  await keepingSends(tab, sends(refused), null).send(NOTE);
  assert.deepEqual(peekKept(tab, ID), BOTH);
  assert.equal(unkept(peekKept(tab, ID), { note: NOTE_WORDS, closing: CLOSING.text }), false);
});

test("(b) a closing refused, then a note saved: the closing's words stay kept", async () => {
  const tab = storage();
  await keepingCloser(tab, closer(refused), null).send(BODY);
  await keepingSends(tab, sends(refused), null).send(NOTE);
  await keepingSends(tab, sends(saved), null).send(NOTE);
  assert.deepEqual(peekKept(tab, ID), { v: 3, event: ID, note: null, closing: CLOSING_PART });
  assert.equal(unkept(peekKept(tab, ID), { note: EMPTY, closing: CLOSING.text }), false);
  // And the other way round: a note kept, a closing saved.
  const other = storage({ [draftKey(ID)]: JSON.stringify(BOTH) });
  await keepingCloser(other, closer(saved), null).send(BODY);
  assert.deepEqual(peekKept(other, ID), { v: 3, event: ID, note: NOTE_PART, closing: null });
});

test("(c) a closing shown while its thread is closed stays kept through a note's save, and goes back into Close… "
  + "once the thread is open", async () => {
  const tab = storage({ [draftKey(ID)]: JSON.stringify({ ...BOTH, note: null }) });
  const first = restorePlan(takeKept(tab, ID)!, [], null, true, false);
  assert.deepEqual(first, { note: null, closing: { part: CLOSING_PART, put: false }, saved: [],
    keep: { v: 3, event: ID, note: null, closing: CLOSING_PART } });
  putKept(tab, first.keep!);
  await keepingSends(tab, sends(saved), null).send(NOTE);  // The note that reopens the thread.
  assert.deepEqual(peekKept(tab, ID)?.closing, CLOSING_PART, "not dropped by the note's save");
  assert.equal(putBack("closing", true, true), true, "the thread open again: Close… takes it");
  dropKind(tab, ID, "closing");  // Taken into Close….
  assert.equal(tab.held.has(draftKey(ID)), false);
  assert.equal(unkept(peekKept(tab, ID), { note: EMPTY, closing: CLOSING.text }), true,
    "in Close… and no longer kept: leaving asks");
});

test("(d) a note kept, then a closing refused: both kept; leaving asks for words storage could not keep", async () => {
  const tab = storage();
  await keepingSends(tab, sends(refused), null).send(NOTE);
  await keepingCloser(tab, closer({ state: "refused", status: 422, detail: "SYNTHETIC", latest: null }), null).send(BODY);
  assert.deepEqual(peekKept(tab, ID), BOTH);
  assert.equal(unkept(peekKept(tab, ID), { note: NOTE_WORDS, closing: CLOSING.text }), false);
  // The closing's words could not be written: the note's stay kept, and leaving asks for the closing's.
  const full = storage();
  await keepingSends(full, sends(refused), null).send(NOTE);
  await keepingCloser({ ...full, setItem: refusing.setItem }, closer(refused), null).send(BODY);
  assert.deepEqual(peekKept(full, ID), { v: 3, event: ID, note: NOTE_PART, closing: null });
  assert.equal(unkept(peekKept(full, ID), { note: NOTE_WORDS, closing: CLOSING.text }), true);
});

test("leaving asks for words on screen that are not the kept ones, and for nothing else", () => {
  assert.equal(unkept(null, { note: EMPTY, closing: "" }), false, "nothing written");
  assert.equal(unkept(null, { note: { ...EMPTY, checkBy: "2026-12-11" }, closing: null }), true);
  assert.equal(unkept(null, { note: EMPTY, closing: " TEST VALUE: words. " }), true);
  assert.equal(unkept(BOTH, { note: { ...NOTE_WORDS, text: ` ${NOTE.text}\n` }, closing: ` ${CLOSING.text}` }), false,
    "compared as the server stores them");
  for (const field of ["text", "question", "expectation", "checkBy"] as const) {
    const changed = { ...NOTE_WORDS, [field]: "TEST VALUE: changed." };
    assert.equal(unkept(BOTH, { note: changed, closing: null }), true, field);
  }
  assert.equal(unkept(BOTH, { note: null, closing: "TEST VALUE: other closing words." }), true);
  assert.equal(unkept({ ...BOTH, note: null }, { note: NOTE_WORDS, closing: null }), true, "a closing keeps no note");
});

test("a kept kind whose whole request a record holds was saved: it does not come back", () => {
  const plan = restorePlan(BOTH, [recordFor(NOTE)], null, true, true);
  assert.deepEqual(plan, { note: null, closing: { part: CLOSING_PART, put: true }, saved: ["note"], keep: null });
  assert.deepEqual(restorePlan(BOTH, [recordFor(NOTE), recordFor(CLOSING)], null, true, true),
    { note: null, closing: null, saved: ["note", "closing"], keep: null });
  assert.equal(wasSaved(CLOSING_PART, [recordFor(CLOSING)]), true);
  assert.equal(savedLine(["note"]), "Your note was saved.");
  assert.equal(savedLine(["closing"]), "Your closing was saved.");
  assert.equal(savedLine(["note", "closing"]), "Your note and your closing were saved.");
  // Not in the records: back where it can be saved, or shown and kept when the page cannot write.
  assert.deepEqual(restorePlan(BOTH, [recordFor({ ...NOTE, request_id: "d".repeat(32) })], null, true, true),
    { note: { part: NOTE_PART, put: true }, closing: { part: CLOSING_PART, put: true }, saved: [], keep: null });
  assert.deepEqual(restorePlan(BOTH, [], null, false, true),
    { note: { part: NOTE_PART, put: false }, closing: { part: CLOSING_PART, put: false }, saved: [], keep: BOTH });
  assert.deepEqual(restorePlan(BOTH, [], null, true, false), { note: { part: NOTE_PART, put: true },
    closing: { part: CLOSING_PART, put: false }, saved: [], keep: { ...BOTH, note: null } });
});

test("(I1) a request id is not enough: a record under another account, or with other words, is not the one sent",
  () => {
    const mine: Kept = { v: 3, event: ID, note: { ...NOTE_PART, account: USER },
      closing: { ...CLOSING_PART, account: USER } };
    const back = { note: { part: mine.note, put: true }, closing: { part: mine.closing, put: true }, saved: [],
      keep: null };
    assert.deepEqual(restorePlan(mine, [recordFor(NOTE, OTHER_USER), recordFor(CLOSING, OTHER_USER)], USER, true, true),
      back, "the request ids under another account: not saved, and the words come back");
    assert.deepEqual(restorePlan(mine, [recordFor(NOTE, USER), recordFor(CLOSING, USER)], USER, true, true).saved,
      ["note", "closing"], "under the account they were kept for: saved");
    for (const change of [{ text: "TEST VALUE: other words." }, { question: null }, { expectation: "TEST VALUE: x." },
      { check_by: null }, { follows: null }, { parent_note_id: "f".repeat(64) }, { record_kind: "closing" },
      { basis: { event: { ...NOTE.origin, version: 3, sha256: SHA_3 } } },
      { about: { kind: "manual_event", id: OTHER } }]) {
      const plan = restorePlan(BOTH, [recordFor(NOTE, undefined, change)], null, true, true);
      assert.deepEqual([plan.saved, plan.note], [[], { part: NOTE_PART, put: true }], JSON.stringify(change));
    }
    for (const change of [{ text: "TEST VALUE: other closing words." },
      { closes: { ledger: "event-follow-ups", note_id: "f".repeat(64) } }]) {
      const plan = restorePlan(BOTH, [recordFor(CLOSING, undefined, change)], null, true, true);
      assert.deepEqual([plan.saved, plan.closing], [[], { part: CLOSING_PART, put: true }], JSON.stringify(change));
    }
    // Words never sent are never saved, whatever a record holds.
    const never = unsentClosing(null, CLOSING.origin, CLOSING.text);
    assert.equal(wasSaved(never, [recordFor(CLOSING)]), false);
    assert.deepEqual(restorePlan({ v: 3, event: ID, note: null, closing: never }, [recordFor(CLOSING)], null, true,
      true).closing, { part: never, put: true });
  });

test("(I1) words kept for another account are neither shown nor named nor dropped", () => {
  const theirs: Kept = { v: 3, event: ID, note: { ...NOTE_PART, account: OTHER_USER },
    closing: { ...CLOSING_PART, account: OTHER_USER } };
  const left = { note: null, closing: null, saved: [], keep: theirs };
  assert.deepEqual(restorePlan(theirs, [], USER, true, true), left, "another account signed in");
  assert.deepEqual(restorePlan(theirs, [recordFor(NOTE, OTHER_USER)], USER, true, true), left,
    "even a record of theirs is not named here");
  assert.deepEqual(restorePlan(theirs, [], null, true, true), left, "a page with no accounts");
  assert.deepEqual(restorePlan(BOTH, [], USER, true, true), { note: null, closing: null, saved: [], keep: BOTH },
    "words kept without accounts are not shown to an account");
  const mixed: Kept = { ...theirs, closing: { ...CLOSING_PART, account: USER } };
  assert.deepEqual(restorePlan(mixed, [], USER, true, true), { note: null,
    closing: { part: mixed.closing, put: true }, saved: [], keep: { ...theirs, closing: null } },
  "each slot by its own account");
});

test("(I2) Close…'s words, never sent, are kept as never sent when a read shows the thread no longer open", async () => {
  const tab = storage();
  const shown = keepShown(tab, ID, "closing", unsentClosing(null, AT_3, ` ${CLOSING.text}\n`));
  assert.deepEqual(shown, { account: null, version: 3, sha256: SHA_3, sent: null, words: { text: CLOSING.text } });
  assert.deepEqual(peekKept(tab, ID), { v: 3, event: ID, note: null, closing: shown });
  assert.equal(unkept(peekKept(tab, ID), { note: null, closing: CLOSING.text }), false, "kept: leaving asks nothing");
  // The next load: the thread still closed, shown and kept; open again on a page that can write, back into Close….
  assert.deepEqual(restorePlan(peekKept(tab, ID)!, [], null, true, false), { note: null,
    closing: { part: shown, put: false }, saved: [], keep: { v: 3, event: ID, note: null, closing: shown } });
  assert.deepEqual(restorePlan(peekKept(tab, ID)!, [], null, true, true).closing, { part: shown, put: true });
  // A refused "Yes, close it" kept these very words: its slot, with the request, stays as it is.
  const refusedTab = storage();
  await keepingCloser(refusedTab, closer(refused), null).send(BODY);
  assert.deepEqual(keepShown(refusedTab, ID, "closing", unsentClosing(null, AT_3, CLOSING.text)), CLOSING_PART);
  assert.deepEqual(peekKept(refusedTab, ID)?.closing, CLOSING_PART);
  // Words changed since: kept as never sent, in place of the sent ones.
  const changed = keepShown(refusedTab, ID, "closing", unsentClosing(null, AT_3, "TEST VALUE: changed words."));
  assert.deepEqual(peekKept(refusedTab, ID)?.closing, changed);
  assert.equal(changed.sent, null);
  // Put back into Close… on load (and so taken from the tab), the same words keep the slot they came with.
  const empty = storage();
  assert.deepEqual(keepShown(empty, ID, "closing", unsentClosing(null, AT_3, CLOSING.text), CLOSING_PART),
    CLOSING_PART);
  assert.deepEqual(peekKept(empty, ID)?.closing, CLOSING_PART);
  // Kept by another account: these words are kept as this account's.
  const other = storage({ [draftKey(ID)]: JSON.stringify({ ...BOTH, closing: { ...CLOSING_PART,
    account: OTHER_USER } }) });
  assert.equal(keepShown(other, ID, "closing", unsentClosing(USER, AT_3, CLOSING.text)).account, USER);
});

test("(M1) Reload keeps the note form's words on screen, as never sent", async () => {
  const tab = storage();
  const question = { ...EMPTY, question: " TEST VALUE: a question only. " };
  const part = keepShown(tab, ID, "note", unsentNote(null, AT_3, question));
  assert.deepEqual(part, { account: null, version: 3, sha256: SHA_3, sent: null,
    words: { ...EMPTY, question: "TEST VALUE: a question only." } });
  assert.equal(unkept(peekKept(tab, ID), { note: question, closing: null }), false, "kept: the reload asks nothing");
  assert.deepEqual(restorePlan(takeKept(tab, ID)!, [], null, true, true).note, { part, put: true });
  // Words a refused save kept stay with its request.
  const refusedTab = storage();
  await keepingSends(refusedTab, sends(refused), null).send(NOTE);
  assert.deepEqual(keepShown(refusedTab, ID, "note", unsentNote(null, AT_3, NOTE_WORDS)), NOTE_PART);
});

test("taking removes both kinds; dropping removes one", () => {
  const tab = storage();
  putKept(tab, BOTH);
  assert.deepEqual(peekKept(tab, ID), BOTH, "peeking leaves them");
  assert.deepEqual(takeKept(tab, ID), BOTH);
  assert.equal(tab.held.size, 0);
  assert.equal(takeKept(tab, ID), null);
  putKept(tab, BOTH);
  dropKind(tab, ID, "note");
  assert.deepEqual(peekKept(tab, ID), { ...BOTH, note: null });
  dropKind(tab, ID, "closing");
  assert.equal(tab.held.size, 0, "nothing left: the key goes");
});

test("a draft for another event is not taken", () => {
  const tab = storage();
  putKept(tab, BOTH);
  assert.equal(takeKept(tab, OTHER), null);
  assert.equal(peekKept(tab, OTHER), null);
  dropKind(tab, OTHER, "note");
  assert.deepEqual(peekKept(tab, ID), BOTH, "the other event's words stay kept");
  const moved = storage({ [draftKey(OTHER)]: JSON.stringify(BOTH) });  // A value naming another event than its key.
  assert.equal(takeKept(moved, OTHER), null);
});

test("storage that throws is treated as no storage", async () => {
  for (const tab of [refusing, null]) {
    assert.doesNotThrow(() => keepSent(tab, NOTE, null));
    assert.doesNotThrow(() => putKept(tab, BOTH));
    assert.doesNotThrow(() => dropKind(tab, ID, "note"));
    assert.doesNotThrow(() => keepShown(tab, ID, "note", unsentNote(null, AT_3, NOTE_WORDS)));
    assert.equal(peekKept(tab, ID), null);
    assert.equal(takeKept(tab, ID), null);
    assert.deepEqual(await keepingSends(tab, sends(refused), null).send(NOTE), refused, "the send is not disturbed");
    assert.equal(unkept(peekKept(tab, ID), { note: NOTE_WORDS, closing: null }), true, "so leaving asks");
  }
  // A full storage keeps nothing new, and no older words of that kind come back instead.
  const full = storage({ [draftKey(ID)]: JSON.stringify({ ...BOTH, note: unsentNote(null, NOTE.origin,
    { ...NOTE_WORDS, text: "TEST VALUE: older words." }) }) });
  let writes = 0;
  keepSent({ ...full, setItem: (key: string, value: string) => {
    if (writes++ === 0) throw new Error("QuotaExceededError");
    full.setItem(key, value);
  } }, NOTE, null);
  assert.deepEqual(peekKept(full, ID), { ...BOTH, note: null });
});

test("every field of the note's words survives", () => {
  const tab = storage();
  keepSent(tab, NOTE, null);
  assert.deepEqual(takeKept(tab, ID), { v: 3, event: ID, note: NOTE_PART, closing: null });
  keepSent(tab, { ...NOTE, question: null, expectation: null, check_by: null }, null);
  assert.deepEqual(takeKept(tab, ID)?.note?.words, { ...EMPTY, text: NOTE.text }, "empty fields are kept empty");
  keepSent(tab, CLOSING, null);
  assert.deepEqual(takeKept(tab, ID)?.closing, CLOSING_PART);
});

test("a malformed stored value, or one of an earlier shape (v:2 among them), is ignored and removed", () => {
  const words = NOTE_WORDS as Record<string, unknown>;
  const v1 = { v: 1, event: ID, kind: "note", version: 2, sha256: SHA_2, words: NOTE_WORDS };
  const v2 = { v: 2, event: ID, note: { version: 2, sha256: SHA_2, request_id: NOTE.request_id, words: NOTE_WORDS },
    closing: null };
  const note = (change: Record<string, unknown>) => JSON.stringify({ ...BOTH, note: { ...NOTE_PART, ...change } });
  const sent = (change: Record<string, unknown>) => note({ sent: { ...NOTE, ...change } });
  const bad = ["", "nonsense", "[]", "null", "{}", JSON.stringify(v1), JSON.stringify(v2), JSON.stringify({ ...BOTH, v: 2 }),
    JSON.stringify({ ...BOTH, note: null, closing: null }), JSON.stringify({ ...BOTH, extra: true }),
    note({ version: 0 }), note({ version: 1.5 }), note({ sha256: "A".repeat(64) }), note({ extra: 1 }),
    note({ account: "" }), note({ account: 1 }), note({ request_id: NOTE.request_id }),
    note({ words: { ...words, text: "" } }), note({ words: { ...words, question: null } }),
    note({ words: { ...words, checkBy: "soon" } }), note({ words: { text: NOTE.text } }),
    note({ sent: null, words: EMPTY }), note({ version: 3 }), note({ sha256: SHA_3 }),
    sent({ request_id: "A".repeat(32) }), sent({ event_id: OTHER }), sent({ text: "TEST VALUE: other words." }),
    sent({ question: null }), sent({ check_by: "soon" }), sent({ follows: "x" }), sent({ extra: 1 }),
    sent({ record_kind: "closing" }), sent({ origin: { ...NOTE.origin, id: OTHER } }), note({ sent: CLOSING }),
    JSON.stringify({ ...BOTH, closing: { ...CLOSING_PART, words: NOTE_WORDS } }),
    JSON.stringify({ ...BOTH, closing: { ...CLOSING_PART, words: { text: 1 } } }),
    JSON.stringify({ ...BOTH, closing: { ...CLOSING_PART, sent: { ...CLOSING, closes: "x" } } }),
    JSON.stringify({ ...BOTH, closing: { ...CLOSING_PART, sent: NOTE } })];
  for (const raw of bad) {
    const tab = storage({ [draftKey(ID)]: raw });
    assert.equal(peekKept(tab, ID), null, raw);
    assert.ok(tab.held.has(draftKey(ID)), "peeking removes nothing");
    assert.equal(takeKept(tab, ID), null, raw);
    assert.equal(tab.held.has(draftKey(ID)), false, `${raw} is removed`);
  }
  // Words never sent hold no request, and any one field is enough.
  const never: Kept = { v: 3, event: ID, note: unsentNote(USER, AT_3, { ...EMPTY, checkBy: "2026-12-11" }),
    closing: unsentClosing(USER, AT_3, CLOSING.text) };
  assert.deepEqual(peekKept(storage({ [draftKey(ID)]: JSON.stringify(never) }), ID), never);
});

test("the lines", () => {
  assert.equal(putBack("note", true, false), true, "a note: into the note form, on a closed thread too");
  assert.equal(putBack("closing", true, false), false);
  assert.equal(putBack("note", false, true), false, "a page that cannot write puts nothing back");
  assert.equal(restoredLine("note", 2),
    "Your unsaved words from version 2 are back. Nothing is saved until you choose Save.");
  assert.equal(restoredLine("closing", 2),
    "Your unsaved words from version 2 are back. Nothing is saved until you choose Yes, close it.");
  assert.equal(keptLine(2), "Your unsaved words from version 2 are kept in this tab until this page can save them.");
  assert.equal(NOT_OPEN, "A closing is saved only on an open thread.");
  assert.equal(LEAVE_WORDS, "Discard your unsaved words?", "the event page's question, for a note's and a closing's");
});
