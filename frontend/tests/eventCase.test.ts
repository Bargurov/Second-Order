import assert from "node:assert/strict";
import test from "node:test";
import { caseQuery, compareEvidence, sourceTest, trackingFor, consistent, receipts, heldBy, memberReceipt } from "../src/eventCase.ts";
import type { ManualEventView, MeasuredLine } from "../src/manualEvent.ts";
import type { EventFollowView } from "../src/eventFollowUp.ts";

const hash = "a".repeat(64);
const other = "b".repeat(64);
const before = { series: "WDISTUS1", kind: "weekly", value: "100", shown: "100", unit: "kb", snapshot: hash,
  observed: "2026-11-06", state: "verified" } as MeasuredLine;
const current = { ...before, snapshot: other };
const pair = (x: Partial<MeasuredLine>) => compareEvidence([{ ...current, ...x }], [before])[0].status;
test("strict routes reject silently choosing another version", () => {
  assert.deepEqual(caseQuery("?case=1&version=3"), { version: 3, from: 2 });
  assert.deepEqual(caseQuery("?version=1&case=1"), { version: 1, from: null });
  assert.deepEqual(caseQuery("?case=1&version=3&from=1"), { version: 3, from: 1 });
  for (const extra of ["", "&version=3&version=2", "&version=3&from=3", "&version=2&from=3",
    "&version=1&from=0", "&version=1&from=", "&version=2&case=1", "&version=01", "&version=2&unknown=1"]) {
    assert.equal(caseQuery("?case=1" + extra), null);
  }
});
test("distinguish a correction from a new period and another receipt without float rounding", () => {
  assert.equal(pair({ value: "100.000000000000000001" }), "Corrected value");
  assert.equal(pair({ value: "100.00" }), "Same figure · new snapshot");
  assert.equal(pair({ snapshot: hash }), "Unchanged");
  assert.equal(pair({ observed: "2026-11-27", value: "101" }), "New observation");
  assert.equal(pair({ observed: "2026-10-30" }), "Earlier observation");
  assert.equal(pair({ snapshot: hash, value: "99" }), "Cannot compare");
});
test("no fabricated change for inconsistent, missing, damaged or duplicate lines", () => {
  for (const patch of [{ unit: "bbl" }, { state: "cannot_be_verified" as const }, { value: null },
    { observed: "2026-02-30" }]) assert.equal(pair(patch), "Cannot compare");
  assert.equal(compareEvidence([current], null)[0].status, "Selected version");
  assert.equal(compareEvidence([current], [])[0].status, "Added citation");
  assert.equal(compareEvidence([], [before])[0].status, "No longer cited");
  assert.equal(compareEvidence([current, current], [before])[0].status, "Cannot compare");
  assert.equal(compareEvidence([current], [{ ...before, state: "cannot_be_verified" }])[0].status, "Cannot compare");
});
const verified = { state: "verified", content_sha256: hash, title: "A" };
const members = [{ ...verified, ref: "A" }, { ...verified, ref: "B" },
  { ...verified, ref: "C", content_sha256: other, state: "cannot_be_verified" }];
const quote = (member: string) => ({ member, quote: "held", state: "verified", period: "2026" });
const example = { id: "r", sha256: other, version: 2, latest: 2, members, reported: [quote("A"), quote("C")],
  explanations: [{ text: "Both", stated_by: [quote("A"), quote("B")] }, { text: "Idea", stated_by: [] }],
} as unknown as ManualEventView;
test("simulating a removal excludes all identical texts and never promotes an interpretation", () => {
  const all = sourceTest(example, "");
  assert.equal(all.sources.length, 1);
  assert.deepEqual(all.reported.map(x => x.status), ["Located", "Unverified"]);
  assert.deepEqual(all.explanations.map(x => x.status), ["Attributed", "Hypothesis"]);
  const lost = sourceTest(example, hash);
  assert.deepEqual(lost.reported.map(x => x.status), ["Removed", "Unverified"]);
  assert.deepEqual(lost.explanations.map(x => x.status), ["Removed", "Hypothesis"]);
  assert.equal(lost.affected, 2);
  assert.equal(sourceTest(example, "").affected, 0);
});
test("all attributions are required, and ambiguous member references are refused", () => {
  const broken = { ...example, members: [...example.members, example.members[0]] };
  assert.equal(sourceTest(broken, "").reported[0].status, "Unverified");
  assert.equal(sourceTest(broken, "").explanations[0].status, "Partial");
  assert.equal(sourceTest(broken, "").explanations[0].found[0].member.ref, "B");
  const distinct = { ...example, members: example.members.map(m => m.ref === "B" ? { ...m, content_sha256: other } : m) };
  assert.equal(sourceTest(distinct, hash).explanations[0].status, "Partial");
});
test("never mix two versions from different event histories", () => {
  const versions = [{ version: 1, published_on: "2026-11-16", reviewed_on: null },
    { version: 2, published_on: "2026-11-18", reviewed_on: null }];
  const now = { ...example, versions, published_on: versions[1].published_on };
  const old = { ...now, sha256: hash, version: 1, published_on: versions[0].published_on };
  assert.ok(consistent(now, old, 1));
  for (const patch of [{ id: "another" }, { version: 2 }, { latest: 3 }, { sha256: other },
    { published_on: "2026-11-15" }]) assert.ok(!consistent(now, { ...old, ...patch }, 1));
});
test("only show private notes bound to this exact event version", () => {
  const pin = { id: "r", version: 2, sha256: other };
  const record = { basis: { event: pin }, named: pin, about: { id: "r" }, sequence: 2 };
  const view = { id: "r", ledger: { state: "valid" }, event_problem: null, event: pin, records: [record] } as unknown as EventFollowView;
  assert.deepEqual(trackingFor(example, view), [record]);
  for (const bad of [{ ...pin, version: 1 }, { ...pin, sha256: hash }, { ...pin, id: "q" }]) {
    assert.deepEqual(trackingFor(example, { ...view, records: [{ ...record, basis: { event: bad } } as never] }), []);
  }
  assert.equal(trackingFor(example, { ...view, event_problem: "unreadable" }), null);
});

test("a revision enters at its own receipt, including microseconds, never at first sight or publication", () => {
  const start = "2026-11-06T08:00:00Z";
  const end = "2026-11-06T08:00:00.000002Z";
  const post = { ...example.members[0], version: 2, first_seen_at: start, updated_at: end };
  const view = { ...example, members: [post], measured: [{ ...current, retrieved_at: start }] };
  assert.deepEqual(receipts(view), [start, end]);
  assert.equal(memberReceipt({ ...post, updated_at: null }), null);
  assert.equal(heldBy(memberReceipt(post), start), false);
  assert.equal(heldBy(end, end), true);
  assert.equal(heldBy("2026-11-06T10:00:00.000003+02:00", end), false);
  assert.equal(heldBy("2026-11-06T10:00:00+02:00", end), true);
  assert.equal(heldBy(null, end), false);
  assert.equal(heldBy("2026-11-06", end), false);
  assert.equal(heldBy("2026-02-30T08:00:00Z", end), false);
  assert.equal(sourceTest(view, "", start).reported[0].status, "Outside cutoff");
  assert.equal(sourceTest(view, "", end).reported[0].status, "Located");
});
test("one omitted snapshot hides all its figures and never manufactures removals or additions", () => {
  const x = { ...current, retrieved_at: "2026-11-06T08:00:00Z" };
  const y = { ...x, series: "ABC" };
  const filtered = compareEvidence([x, y], [before], "", other);
  assert.ok(filtered.every(row => !row.now && row.status === "Excluded"));
  assert.equal(compareEvidence([x], [before], "2026-11-06T07:00:00Z")[0].status, "Excluded");
  assert.equal(compareEvidence([x], [before], "2026-11-06T09:00:00Z")[0].status, "Excluded");
});
