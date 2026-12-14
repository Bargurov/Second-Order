// The call record's reader (record.ts), against the replies captured from the server on SYNTHETIC worlds
// (tests/test_record_api.py writes fixtures/record-*.json). The reader is fail-closed: each embedded round passes the
// round page's reader, the stages and counts are re-derived only to refuse a reply that disagrees, and a refusal names
// the place and the rule, never the value. Every owner text is a marked test value and every figure is made up.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import {
  COUNTED, expectedStage, fetchRecord, RECORD_VIEW_VERSION, recordRefusal, refreshCanBeDue, STAGES, type RecordView,
} from "../src/record.ts";
import type { RoundView } from "../src/round.ts";

type Name = "world" | "empty" | "unreadable" | "notes" | "unconfigured";
const ALL: readonly Name[] = ["world", "empty", "unreadable", "notes", "unconfigured"];
const fixture = (name: Name): RecordView =>
  JSON.parse(readFileSync(new URL(`./fixtures/record-${name}.json`, import.meta.url), "utf8"));
const loose = (value: unknown) => value as Record<string, any>;

/** The reader's sentence for a captured reply changed in memory. */
function refusal(name: Name, change: (view: Record<string, any>) => void): string | null {
  const view = loose(fixture(name));
  change(view);
  return recordRefusal(view);
}

test("the reader accepts the five captured replies, the unconfigured round source included", () => {
  assert.equal(RECORD_VIEW_VERSION, "call-record-view-0.1");
  for (const name of ALL) assert.equal(recordRefusal(fixture(name)), null, name);
});

test("each round's stage is the one its read gives; the counters count the first five stages", () => {
  assert.deepEqual(STAGES, ["with_verdict", "waiting_for_verdict", "waiting_for_figure", "open", "missed", "planned",
    "nothing_to_judge"]);
  assert.deepEqual(COUNTED, ["with_verdict", "waiting_for_verdict", "waiting_for_figure", "open", "missed"]);
  const view = fixture("world");
  assert.deepEqual(view.rounds.items.map((one) => [one.read.round_id.slice(-10), one.stage]), [
    ["2026-11-27", "open"], ["2026-11-20", "waiting_for_figure"], ["2026-11-13", "missed"],
    ["2026-11-06", "with_verdict"], ["2026-10-30", "waiting_for_verdict"]]);
  for (const name of ["world", "empty", "notes"] as const) {
    for (const one of fixture(name).rounds.items) assert.equal(expectedStage(one.read), one.stage, name);
  }
});

test("the reader refuses a reply that disagrees, naming the place and the rule, never the value", () => {
  assert.equal(refusal("world", (view) => { view.rounds.items[0].stage = "with_verdict"; }),
    "rounds.items[0].stage: is not the stage its round's read gives");
  assert.equal(refusal("world", (view) => { view.counts.missed += 1; }),
    "counts.missed: is not the tally of the rounds' stages");
  assert.equal(refusal("world", (view) => {
    const items = view.rounds.items;
    [items[1], items[2]] = [items[2], items[1]];
  }), "rounds.items: are not listed newest week first, each round once");
  assert.equal(refusal("world", (view) => { view.showcase.pilot.store = "C:/a/local/research.sqlite"; }),
    "showcase.pilot: does not have exactly the expected fields");
  assert.equal(refusal("world", (view) => { view.showcase.pilot.counts = { missed: 1 }; }),
    "showcase.pilot: does not have exactly the expected fields");
  assert.equal(refusal("world", (view) => { view.rounds.items[0].read.view_version = "fuels-round-view-0.3"; }),
    "rounds.items[0].read.view_version: is not the version this page reads");
  assert.equal(refusal("world", (view) => { view.rounds.items[3].read.extra = 1; }),
    "rounds.items[3].read: does not have exactly the expected fields");
  assert.equal(refusal("world", (view) => { view.extra = true; }), "reply: does not have exactly the expected fields");
  assert.equal(refusal("world", (view) => { view.provider_called = true; }), "provider_called: is not false");
  assert.equal(refusal("world", (view) => { delete view.synthetic; }),
    "synthetic: is not set exactly when a round's read is synthetic");
  assert.equal(refusal("world", (view) => { view.view_version = "call-record-view-0.2"; }),
    "view_version: is not the version this page reads");
  assert.equal(recordRefusal(null), "reply: does not have exactly the expected fields");
});

const DUE = "is not due exactly where its round waits for the figure";

test("R10: the refresh command is due where the round waits for its figure, closed in words or not", () => {
  const view = fixture("world");
  assert.deepEqual(view.rounds.items.map((one) => [one.read.round_id.slice(-10), one.read.state, one.refresh_due]), [
    ["2026-11-27", "open", false], ["2026-11-20", "closed", true], ["2026-11-13", "waiting", true],
    ["2026-11-06", "closed", false], ["2026-10-30", "closed", false]]);
  assert.equal(refusal("world", (one) => { delete one.rounds.items[1].refresh_due; }),
    "rounds.items[1]: does not have exactly the expected fields");
  assert.equal(refusal("world", (one) => { one.rounds.items[1].refresh_due = 1; }), `rounds.items[1].refresh_due: ${DUE}`);
  // A round waiting for its figure always has it, as before; an open window or a figure held never does.
  assert.equal(refusal("world", (one) => { one.rounds.items[2].refresh_due = false; }),
    `rounds.items[2].refresh_due: ${DUE}`);
  for (const at of [0, 3, 4]) {
    assert.equal(refusal("world", (one) => { one.rounds.items[at].refresh_due = true; }),
      `rounds.items[${at}].refresh_due: ${DUE}`, String(at));
  }
  // Read before the closed round's expected time, it cannot be due.
  assert.equal(refusal("world", (one) => { one.read_at = "2026-11-25T12:00:00+00:00"; }),
    `rounds.items[1].refresh_due: ${DUE}`);
});

test("R10: a closed round can be due only after its expected time, published, with nothing of its week held", () => {
  const view = fixture("world");
  const closed = view.rounds.items[1].read;
  const expected = closed.round!.expected_at;
  assert.equal(refreshCanBeDue(closed, view.read_at), true);
  assert.equal(refreshCanBeDue(closed, expected), true);
  assert.equal(refreshCanBeDue(closed, new Date(Date.parse(expected) - 60_000).toISOString()), false);
  const copy = (change: (read: RoundView) => void) => {
    const read = structuredClone(closed);
    change(read);
    return refreshCanBeDue(read, view.read_at);
  };
  assert.equal(copy((read) => { read.round!.not_held = { reason: "SYNTHETIC: not published", recorded_on: "2026-11-25" }; }),
    false);
  for (const state of ["value", "no_value", "withheld"] as const) {
    assert.equal(copy((read) => { read.figure.state = state; }), false, state);
  }
  assert.equal(copy((read) => { read.trial.status = "proposed"; }), false);
  // The round page's captures: a waiting round is always due; none other, closed with a figure or not closed.
  const round = (name: string): RoundView =>
    JSON.parse(readFileSync(new URL(`./fixtures/round-${name}.json`, import.meta.url), "utf8"));
  const LATER = "2026-12-12T12:00:00+00:00";
  assert.equal(refreshCanBeDue(round("waiting"), LATER), true);
  for (const name of ["closed", "null-verdict", "verdict", "no-value", "postponed", "terms-changed", "open", "planned"]) {
    assert.equal(refreshCanBeDue(round(name), LATER), false, name);
  }
});

test("R1: the counts are the tally while the rounds are read, and not known with the reason otherwise", () => {
  // A round source that cannot be read or is not configured gives no count at all, never 0.
  for (const name of ["unreadable", "unconfigured"] as const) {
    const view = fixture(name);
    assert.equal(view.counts.problem, `The EIA round counts are not known: ${view.rounds.problem}`, name);
    assert.equal(refusal(name, (one) => { one.counts.missed = 0; }),
      "counts: are given while the rounds cannot be read", name);
    assert.equal(refusal(name, (one) => {
      one.counts = { state: "known", problem: null, with_verdict: 0, waiting_for_verdict: 0, waiting_for_figure: 0,
        open: 0, missed: 0 };
    }), "counts: are given while the rounds cannot be read", name);
    assert.equal(refusal(name, (one) => { one.counts.problem = "The EIA round counts are not known: another reason"; }),
      "counts.problem: is not the reason the rounds cannot be read", name);
    assert.equal(refusal(name, (one) => { one.rounds.items = fixture("world").rounds.items; }),
      "rounds.items: list rounds that cannot be read", name);
  }
  // Rounds that are read give known counts, zeroes included as numbers.
  const empty = fixture("empty");
  assert.deepEqual(COUNTED.map((name) => empty.counts[name]), [0, 0, 0, 1, 2]);
  assert.equal(refusal("empty", (view) => { view.counts.with_verdict = null; }),
    "counts.with_verdict: is not the tally of the rounds' stages");
  assert.equal(refusal("empty", (view) => {
    view.counts = { state: "not_known", problem: "The EIA round counts are not known: x", with_verdict: null,
      waiting_for_verdict: null, waiting_for_figure: null, open: null, missed: null };
  }), "counts: are not known while the rounds are read");
  assert.equal(refusal("world", (view) => { view.rounds.state = "not_configured"; }),
    "rounds: is not a rounds state with its sentence only when they cannot be read");
});

test("the notes are read fail-closed: a source that cannot be read lists no call, and none of its closings", () => {
  // A copper note's closing is in the follow-ups ledger: none can be given while that ledger cannot be read.
  assert.equal(refusal("notes", (view) => {
    view.notes.sources[0] = { source: "follow_ups", state: "unreadable",
      problem: "The saved follow-ups could not be read" };
    view.notes.items = view.notes.items.filter((one: { source: string }) => one.source !== "follow_ups");
  }), "notes.items[1].closing: is given while the follow-ups that hold it cannot be read");
  assert.equal(refusal("notes", (view) => {
    view.notes.sources[2] = { source: "event_follow_ups", state: "unreadable",
      problem: "The event follow-ups could not be read" };
  }), "notes.items[0].source: is not a note ledger that was read");
  assert.equal(refusal("notes", (view) => { view.notes.items.reverse(); }),
    "notes.items: are not listed newest saved first");
  assert.equal(refusal("notes", (view) => { view.notes.items[2].saved_on.versions = null; }),
    "notes.items[2].saved_on: is not the version the note was saved on, as its ledger names it");
  assert.equal(refusal("notes", (view) => { view.notes.items[0].subject.path = "https://example.com/x"; }),
    "notes.items[0].subject: does not name the subject and its page");
  assert.equal(refusal("notes", (view) => { view.notes.sources.pop(); }),
    "notes.sources: are not the three note ledgers, in order");
});

test("the pilot is read apart: its rows, its case and its path, and never the store or its counts", () => {
  assert.equal(refusal("unconfigured", (view) => { view.showcase.pilot.statements[1].path = "/hypotheses/x"; }),
    "showcase.pilot.statements[1]: shows a case it does not name");
  assert.equal(refusal("unconfigured", (view) => { view.showcase.pilot.statements[0].state = "held"; }),
    "showcase.pilot.statements[0].state: is not a statement state");
  assert.equal(refusal("unconfigured", (view) => { view.showcase.pilot.statements[0].in_summary = true; }),
    "showcase.pilot.statements[0].in_summary: does not follow from its state");
  assert.equal(refusal("unconfigured", (view) => { view.showcase.pilot.statements.reverse(); }),
    "showcase.pilot.statements: are not in date order");
  assert.equal(refusal("unconfigured", (view) => { view.showcase.pilot.ledger_version = "fomc-pilot-ledger-0.2"; }),
    "showcase.pilot.ledger_version: is not the version this page reads");
  assert.equal(refusal("unreadable", (view) => { view.showcase.pilot = fixture("world").showcase.pilot; }),
    "showcase: is not a pilot that cannot be read, with its sentence");
  // A frozen case links to its hypothesis, with its freeze time and directions.
  assert.equal(refusal("unconfigured", (view) => {
    Object.assign(view.showcase.pilot.statements[0], { state: "pending", reason: null, case: "hyp-1",
      frozen_at: "2026-12-09T22:00:00Z", directions: { "yield:ust2y_cmt_h15": "down" }, path: "/hypotheses/hyp-1" });
  }), null);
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
const replying = (status: number, body: unknown, seen: Call[]) => (async (input: RequestInfo | URL,
  init?: RequestInit) => {
  seen.push({ url: String(input), init: init ?? {} });
  return new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });
}) as typeof fetch;

test("fetchRecord sends one GET to /api/record and shows the reply only after the reader accepts it", async () => {
  const seen: Call[] = [];
  const world = fixture("world");
  assert.deepEqual(await withFetch(replying(200, world, seen), () => fetchRecord()), { state: "ready", data: world });
  assert.deepEqual(seen.map((one) => [one.url, one.init.method ?? "GET"]), [["/api/record", "GET"]]);
  const bad = { ...world, extra: 1 };
  assert.deepEqual(await withFetch(replying(200, bad, []), () => fetchRecord()), { state: "error",
    message: "The reply could not be read by this page (reply: does not have exactly the expected fields)." });
  assert.deepEqual(await withFetch(replying(403, { detail: "Admins only." }, []), () => fetchRecord()),
    { state: "error", message: "Admins only." });
  const unreachable = (async () => { throw new TypeError("fetch failed"); }) as typeof fetch;
  assert.equal((await withFetch(unreachable, () => fetchRecord())).state, "error");
});

test("F1: a note with an expectation and no check-by day is read; its call stays whole", () => {
  const view = fixture("notes");
  const event = view.notes.items.find((one) => one.source === "event_follow_ups")!;
  assert.equal(event.check_by, null);
  assert.notEqual(event.expectation, "");
  assert.equal(recordRefusal(view), null);
  assert.equal(refusal("notes", (changed) => { changed.notes.items[0].check_by = "soon"; }),
    "notes.items[0]: does not hold its note, saving time, expectation and check-by day");
});

test("F2: a follow-up saved on a version the archive does not number is read", () => {
  assert.equal(refusal("notes", (view) => {
    const on = view.notes.items.find((one: { source: string }) => one.source === "follow_ups").saved_on;
    on.version = null;
    on.versions = 0;
  }), null);
  assert.equal(refusal("notes", (view) => {
    const on = view.notes.items.find((one: { source: string }) => one.source === "follow_ups").saved_on;
    on.version = 2;  // beyond the versions the archive numbers
  }), "notes.items[2].saved_on: is not the version the note was saved on, as its ledger names it");
});

test("F3: a copper note's subject may no longer be listed: its title is null", () => {
  assert.equal(refusal("notes", (view) => {
    view.notes.items.find((one: { source: string }) => one.source === "copper").subject.title = null;
  }), null);
});
