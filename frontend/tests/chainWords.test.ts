import assert from "node:assert/strict";
import { test } from "node:test";
import { approvalLabel, claimParts, plainWord, rowMarks } from "../src/chainWords.ts";

test("a claim is marked inside its sentence, and only when it is there", () => {
  assert.deepEqual(claimParts("Producers gain, while refiners gain when the crack widens.", "refiners gain when the crack widens"),
    ["Producers gain, while ", "refiners gain when the crack widens", "."]);
  assert.equal(claimParts("A sentence.", "another claim"), null);
  assert.equal(claimParts(null, "claim"), null);
  assert.equal(claimParts("A sentence.", null), null);
});

test("a link that changed beside its cited words says so in plain words", () => {
  assert.equal(plainWord("context_changed"), "changed beside its cited words");
  assert.equal(plainWord("changed"), "changed");
});

test("a row's marks name the review, the reading and the recheck count only when it is above none", () => {
  assert.deepEqual(rowMarks({ approval: "approved", reading: "current", recheck: 3 }),
    ["approved", "reading saved", "3 to recheck"]);
  assert.deepEqual(rowMarks({ approval: "awaiting_review", reading: null, recheck: 0 }),
    ["awaiting your review", "no reading yet"]);
  assert.equal(approvalLabel(null), "review state cannot be verified");
});

test("Then names a reading only when Since compares against a reading", async () => {
  const { thenHeading } = await import("../src/chainWords.ts");
  assert.equal(thenHeading("reading"), "Then · what your reading saw");
  assert.equal(thenHeading("pin"), "Then · what this version was pinned on");
});

const NOW = { title: "Simulated: the refining driver", author: "Claude (AI-drafted)",
  review: { state: "unreviewed", reviewed_on: null }, sources: [] };

test("a link's voice says where its text comes from, never the content's live author or review", async () => {
  const { voiceOf } = await import("../src/chainWords.ts");
  const now = { ...NOW, author: "A. Writer", review: { state: "reviewed", reviewed_on: "2026-11-01" } };
  const mechanism = (ref: string, current: unknown) => ({ kind: "mechanism", role: "main", ref, current }) as never;
  assert.equal(voiceOf(mechanism("drivers:refining", now)), "conditional · from a fuels driver");
  assert.equal(voiceOf(mechanism("transmission:aviation", now)), "conditional · from a fuels channel");
  assert.equal(voiceOf(mechanism("metals:thin-stocks", null)), "conditional · from the metals list");
  assert.equal(voiceOf(mechanism("drivers:refining", null)), "conditional · from a fuels driver");
  assert.equal(voiceOf({ kind: "exposure", of: "thesis_element", current: null } as never),
    "conditional · from a thesis element");
  assert.equal(voiceOf({ kind: "exposure", of: "sector", current: now } as never), "conditional · from a channel");
  assert.equal(voiceOf({ kind: "event" } as never), "the source's words");
  for (const link of [mechanism("drivers:refining", now), mechanism("transmission:aviation", NOW),
    { kind: "exposure", of: "sector", current: NOW }]) {
    assert.doesNotMatch(voiceOf(link as never), /A\. Writer|AI-drafted|review/);
  }
});

test("what the content holds now is one line labelled as current, outside the approved basis", async () => {
  const { currentLine } = await import("../src/chainWords.ts");
  assert.equal(currentLine(NOW),
    "Now, outside the approved basis: Simulated: the refining driver · Claude (AI-drafted) · unreviewed");
  assert.equal(currentLine({ ...NOW, author: "Owner", review: { state: "reviewed", reviewed_on: "2026-11-12" } }),
    "Now, outside the approved basis: Simulated: the refining driver · Owner · reviewed on 2026-11-12");
});

test("a copper state is shown in plain words and a general one by its label", async () => {
  const { stateLabel, withheldReason } = await import("../src/chainWords.ts");
  assert.equal(stateLabel("newer_held"), "Newer data is held");
  assert.equal(stateLabel("needs_review"), "needs review");
  assert.equal(withheldReason({ rests_on: { text: "The entry is gone", state: "gone" } } as never),
    "The entry is gone (gone)");
  assert.equal(withheldReason(undefined), "no reason was served");
});

test("a withheld figure or quote says Withheld once, before the server's reason", async () => {
  const { withheldLine } = await import("../src/chainWords.ts");
  const gone = "Withheld: this snapshot is not on this machine, or the snapshots do not verify";
  assert.equal(withheldLine(gone), gone);
  assert.equal(withheldLine("The copper records cannot be read, so what this chain cites from them is not checked"),
    "Withheld: The copper records cannot be read, so what this chain cites from them is not checked");
  assert.equal(withheldLine(null), "Withheld: no reason was served");
});

test("the event page's block says whether a chain starts from the entry is not known when a chain was not read", async () => {
  const { entryUnknown } = await import("../src/chainWords.ts");
  const block = (chains: number, refused: number, problem: string | null) =>
    ({ chains: Array.from({ length: chains }, () => ({})), refused: Array.from({ length: refused }, () => ({})), problem }) as never;
  assert.equal(entryUnknown(block(1, 0, null)), null);
  assert.equal(entryUnknown(block(0, 0, null)), null);
  assert.equal(entryUnknown(block(0, 1, null)),
    "A chain could not be read on this machine, so whether one starts from this entry is not known.");
  assert.equal(entryUnknown(block(0, 0, "whole")),
    "A chain could not be read on this machine, so whether one starts from this entry is not known.");
  assert.equal(entryUnknown(block(1, 1, null)),
    "Another chain could not be read on this machine, so whether it also starts from this entry is not known.");
});

test("the one same-data box is for one snapshot, or the same prices with every series compared and both sides filled", async () => {
  const { sameData } = await import("../src/chainWords.ts");
  const side = (id: string | null, text: string | null) =>
    ({ snapshot_id: id, retrieved_on: null, through: null, text, problem: text === null ? "x" : null });
  const link = (then: Record<string, unknown>, now: Record<string, unknown>, change: Record<string, unknown> | null) =>
    ({ kind: "computed", then, now, change }) as never;
  const a = "a".repeat(64), b = "b".repeat(64);
  const filled = (id: string) => side(id, "Brent $80");
  assert.equal(sameData(link(side(a, null), side(a, null), null)), true);
  assert.equal(sameData(link(filled(a), filled(b), { case: "same", not_compared: [] })), true);
  assert.equal(sameData(link(filled(a), filled(b), { case: "same", not_compared: ["diesel"] })), false);
  assert.equal(sameData(link(side(a, null), filled(b), { case: "same", not_compared: [] })), false);
  assert.equal(sameData(link(filled(a), side(b, null), { case: "same", not_compared: [] })), false);
  assert.equal(sameData(link(filled(a), filled(b), { case: "new", not_compared: [] })), false);
  assert.equal(sameData(link(side(null, null), side(null, null), null)), false);
});

test("every server line of the comparison is kept: the requested-again line and each Not compared line", async () => {
  const { comparisonLines } = await import("../src/chainWords.ts");
  const again = "Requested again on 2026-11-06; the prices it could compare are the same as your reading's, through 2026-11-02.";
  const lost = ["Not compared: New York Harbor diesel is not stored in both snapshots.",
    "Not compared: WTI is not stored in both snapshots."];
  const view = (items: unknown[]) => ({ since: { against: "reading", items, counted: 0 } }) as never;
  assert.deepEqual(comparisonLines(view([{ kind: "prices", change: { case: "same", not_compared: ["diesel", "wti"] },
    lines: [again, ...lost], counted: false }])), [again, ...lost]);
  assert.deepEqual(comparisonLines(view([{ kind: "prices", change: { case: "same", not_compared: [] }, lines: [again, "Second."],
    counted: false }])), [again, "Second."]);
  assert.deepEqual(comparisonLines(view([{ kind: "prices", change: { case: "new", not_compared: ["wti"] },
    lines: ["New prices through 2026-11-02 since your reading.", lost[1]], counted: true }])), [lost[1]]);
  assert.deepEqual(comparisonLines(view([{ kind: "prices", change: { case: "new", not_compared: [] },
    lines: ["New prices."], counted: true }])), []);
  assert.deepEqual(comparisonLines(view([])), []);
});

test("the bases panel counts entries in the singular for one", async () => {
  const { entriesFrom } = await import("../src/chainWords.ts");
  assert.equal(entriesFrom(1, "EIA"), "1 entry from EIA");
  assert.equal(entriesFrom(2, "EIA"), "2 entries from EIA");
  assert.equal(entriesFrom(0, "EIA"), "0 entries from EIA");
});

test("a served code is shown in plain words through one map, never raw", async () => {
  const { currentLine, judgmentWord, plainWord, withheldReason } = await import("../src/chainWords.ts");
  for (const [code, words] of [["left_feed", "left its feed; kept in the local archive"],
    ["not_held", "not held on this machine"], ["archive_unreadable", "not in its feed; its archive cannot be read"],
    ["record_changed", "its record changed"], ["approved_earlier_basis", "approved on an earlier basis"],
    ["needs_revision", "needs revision"], ["thesis_element", "thesis element"], ["same", "as pinned"]]) {
    assert.equal(plainWord(code), words, code);
  }
  assert.equal(plainWord("an_unlisted_code"), "an unlisted code");
  assert.equal(judgmentWord("not_sure"), "not sure");
  assert.equal(currentLine({ ...NOW, review: { state: "needs_revision", reviewed_on: null } }),
    "Now, outside the approved basis: Simulated: the refining driver · Claude (AI-drafted) · needs revision");
  assert.equal(withheldReason({ rests_on: { text: "The entry, as pinned.", state: "left_feed" } } as never),
    "The entry, as pinned. (left its feed; kept in the local archive)");
});

test("the chain page's lede claims no measure of the event's effect and no cause", async () => {
  const { CHAIN_LEDE } = await import("../src/chainWords.ts");
  assert.equal(CHAIN_LEDE, "A conditional reading, link by link. It does not measure the event's effect and claims no cause.");
});
