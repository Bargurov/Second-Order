// The event page's follow-up section, its words and what it offers (src/eventFollowWords.ts), against the replies
// the server serves on SYNTHETIC worlds (fixtures/event-follow-*.json, written by the routes' tests). F1: a write is
// offered only when the page shows the latest version and the follow-up read's event is that version and file.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import type { EventFollowView } from "../src/eventFollowUp.ts";
import {
  arrivalOf, basisNote, CHANGED, closedLine, closeHold, followingLine, followOffer, FORM_WORDS, formKind,
  latestVersion, recordVersionLine, reloadHref, savedOnceLine, todayUtc,
} from "../src/eventFollowWords.ts";
import type { ManualEventView } from "../src/manualEvent.ts";

const follow = (name: "none" | "open" | "updated"): EventFollowView =>
  JSON.parse(readFileSync(new URL(`./fixtures/event-follow-${name}.json`, import.meta.url), "utf8"));
const ID = "refinery-runs-and-distillate";
const SHA_1 = "46427ef388515c7d9c1d3117b603bbc7a6775e2b933753e97731e80c5685c09a";
const SHA_2 = "85f7f354514645b556f346fec7c5232a8ea3ec32dc74d75dc97d97bd53ea1bd8";
const page = (version: number, latest: number, sha256: string) =>
  ({ id: ID, version, latest, sha256 }) as ManualEventView;

test("a write is offered only on the latest version, read the same by both reads (F1)", () => {
  assert.equal(followOffer(follow("none"), page(1, 1, SHA_1)), "write");
  assert.equal(followOffer(follow("open"), page(1, 1, SHA_1)), "write");
  assert.equal(followOffer(follow("updated"), page(2, 2, SHA_2)), "write");
  // The page shows version 1 of 2: the records, and the way to the latest.
  assert.equal(followOffer(follow("updated"), page(1, 2, SHA_1)), "older");
  // The page was drawn as the latest, but the follow-up read names another version or another file.
  assert.equal(followOffer(follow("updated"), page(1, 1, SHA_1)), "changed");
  assert.equal(followOffer(follow("open"), page(1, 1, "0".repeat(64))), "changed");
  // A ledger that cannot be verified, an event that cannot be read: its sentence alone.
  const invalid = { ...follow("none"), ledger: { state: "invalid" as const, problem: "SYNTHETIC", latest: null } };
  assert.equal(followOffer(invalid, page(1, 1, SHA_1)), "none");
  const unread = { ...follow("open"), event: null, event_problem: "SYNTHETIC" };
  assert.equal(followOffer(unread, page(1, 1, SHA_1)), "none");
});

test("the latest version is the follow-up read's when it can be read, else the page's", () => {
  assert.equal(latestVersion(follow("updated"), page(1, 1, SHA_1)), 2);
  assert.equal(latestVersion({ ...follow("updated"), event: null, event_problem: "SYNTHETIC" }, page(1, 3, SHA_1)), 3);
});

test("an open thread says since when it is followed and how many notes it holds", () => {
  assert.equal(followingLine(follow("open")), "You follow this event since 20 Nov 2026 · 1 note");
  const two = follow("open");
  two.thread = { ...two.thread!, notes: 2 };
  assert.equal(followingLine(two), "You follow this event since 20 Nov 2026 · 2 notes");
  assert.equal(followingLine(follow("none")), null);
  assert.equal(followingLine(follow("updated")), null);
});

test("a closed thread says it was updated after the closing, or when it was closed", () => {
  const updated = follow("updated").thread!;
  assert.equal(closedLine(updated), "Updated after you closed it: Updated 18 Nov 2026 · new observation");
  const quiet = { ...updated, line: null, since: [], update: null };
  assert.equal(closedLine(quiet), "Closed 20 Nov 2026. A note saved here opens it again.");
  assert.equal(closedLine(follow("open").thread!), null);
});

test("R11: a closed thread whose closing's version is no longer as it was says so on the page", () => {
  const closed = follow("updated").thread!;
  const rewritten = { ...closed, basis_verifies: false, since: [], update: null, line: null };
  assert.equal(closedLine(rewritten), "Closed 20 Nov 2026. A note saved here opens it again.");
  assert.equal(basisNote(rewritten), "Version 1 is not as it was when your record named it");
  // A closed thread that verifies says nothing of its basis; an event that cannot be read says its own sentence.
  assert.equal(basisNote(closed), null);
  assert.equal(basisNote({ ...rewritten, event: null, event_problem: "SYNTHETIC" }), null);
  // An open thread: under Basis changed its basis line, and when its version is rewritten the R11 sentence.
  const open = follow("open").thread!;
  assert.equal(basisNote(open), null);
  assert.equal(basisNote({ ...open, line: "basis_changed" }),
    "Saved on version 1 · no verified update since");
  assert.equal(basisNote({ ...open, line: "basis_changed", basis_verifies: false }),
    "Version 1 is not as it was when your record named it");
});

test("F1: an opened Close… sends nothing once its row shows another version or file; it opens again", () => {
  const v1 = { version: 1, sha256: SHA_1 };
  const v2 = { version: 2, sha256: SHA_2 };
  assert.equal(closeHold(v1, v1, true), null);
  const moved = closeHold(v1, v2, true);
  assert.equal(moved?.again, true);
  assert.equal(moved?.why, "This closing was opened on version 1; the event's latest version is now 2. Nothing is "
    + "sent until you choose Close… again, on version 2; your words are kept.");
  const rewritten = closeHold(v1, { version: 1, sha256: "0".repeat(64) }, true);
  assert.equal(rewritten?.again, true);
  assert.match(rewritten?.why ?? "", /^Version 1 is not as it was when this closing was opened\./);
  // The page offers no write: nothing to send and nothing to open again; the section says why.
  assert.deepEqual(closeHold(v1, v1, false), { why: null, again: false });
  assert.deepEqual(closeHold(v1, v2, false), { why: null, again: false });
});

test("a record names its version, and the form its three forms; no line holds the owner's words", () => {
  assert.equal(recordVersionLine("note", 1), "Saved on version 1");
  assert.equal(recordVersionLine("closing", 2), "Closed on version 2");
  assert.equal(formKind(follow("none")), "follow");
  assert.equal(formKind(follow("open")), "add");
  assert.equal(formKind(follow("updated")), "reopen");
  assert.deepEqual(FORM_WORDS.reopen, { heading: "Reopen with a note", save: "Save the note and reopen" });
  assert.equal(FORM_WORDS.follow.save, "Save the note");
  assert.equal(FORM_WORDS.add.save, "Save the note");
  assert.equal(savedOnceLine(3), "Saved once, on version 3, with this server's time.");
  const lines = [followingLine(follow("open")), closedLine(follow("updated").thread!)].join(" ");
  assert.doesNotMatch(lines, /TEST VALUE/);
});

test("the address's arrival, the Reload address and the date's minimum", () => {
  assert.equal(arrivalOf("#reopen"), "reopen");
  assert.equal(arrivalOf("#follow"), "follow");
  assert.equal(arrivalOf(""), null);
  assert.equal(arrivalOf("#follow-up"), null);
  assert.equal(reloadHref({ pathname: `/events/event/${ID}`, search: "" }), `/events/event/${ID}`);
  assert.equal(reloadHref({ pathname: `/events/event/${ID}`, search: "?version=2" }), `/events/event/${ID}?version=2`);
  assert.equal(todayUtc(new Date("2026-12-02T23:30:00-05:00")), "2026-12-03");
});

test("holds the server's CHANGED sentence as event_follow_ups.py writes it", () => {
  const source = readFileSync(new URL("../../second_order/event_follow_ups.py", import.meta.url), "utf8");
  assert.equal(/^CHANGED = "([^"]*)"$/m.exec(source)?.[1], CHANGED);
});
