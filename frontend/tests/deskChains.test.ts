// The Desk's general chains at desk-view-0.3: the reader is fail-closed on a thread's chain and an entry's chain mark,
// the marks are the server's own lines, and the Chain link goes to the chain's own page. A general chain whose evidence
// changed is a member state of its own, apart from Cannot be verified and Newer data is held, read from the reply
// tests/test_chain_fixtures.py captures (desk-chain-evidence-changed.json); a copper chain's member may hold it too,
// read from the captured desk-copper-chain-evidence-changed.json, and no other member may. The other replies are the
// captured Desk fixtures with a SYNTHETIC chain set into a thread or a member; every title starts "Simulated: ".
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { chainLink, chainMarks, deskChainOf, eventChainMark } from "../src/deskChains.ts";
import { DESK_VIEW_VERSION, deskRefusal, familyState, laterBasisLine, memberLabel, memberNote,
  type DeskView, type Family, type Member } from "../src/desk.ts";
import * as desk from "../src/desk.ts";

const fixture = (name: string): DeskView =>
  JSON.parse(readFileSync(new URL(`./fixtures/desk-${name}.json`, import.meta.url), "utf8"));
const loose = (value: unknown) => value as Record<string, unknown>;
const CHAIN = { id: "refinery-runs", title: "Simulated: refinery runs and the crack",
  path: "/events/chains/refinery-runs", lines: ["chain awaiting your review", "3 new entries from EIA since your reading"] };

function refusedAt(where: string, change: (view: DeskView) => void): void {
  const view = fixture("ready");
  change(view);
  const refusal = deskRefusal(view);
  assert.ok(refusal !== null && refusal.includes(where), `${where}: ${refusal}`);
}

test("reads desk-view-0.9", () => {
  assert.equal(DESK_VIEW_VERSION, "desk-view-0.9");
  const view = fixture("ready");
  assert.equal(view.view_version, "desk-view-0.9");
  assert.equal(deskRefusal(view), null);
  loose(view.follow_ups.threads.items[0]).chain = CHAIN;  // Dynamic counts are read as the server's own lines.
  loose(view.news.older[0]).chain = true;
  assert.equal(deskRefusal(view), null);
  view.view_version = "desk-view-0.2";
  assert.notEqual(deskRefusal(view), null);
  assert.deepEqual(deskChainOf(null, "chain"), null);
  assert.deepEqual(deskChainOf({ ...CHAIN, lines: [] }, "chain"), { ...CHAIN, lines: [] });
  assert.equal(eventChainMark(false, "mark"), false);
  assert.deepEqual(chainMarks(CHAIN), CHAIN.lines);
});

test("refuses a thread chain without lines", () => {
  assert.throws(() => deskChainOf({ id: CHAIN.id, title: CHAIN.title, path: CHAIN.path }, "chain"), /chain: /);
  refusedAt("follow_ups.threads.items[0].chain", (view) => {
    const { lines, ...bare } = CHAIN;
    void lines;
    loose(view.follow_ups.threads.items[0]).chain = bare;
  });
  refusedAt("follow_ups.threads.items[0].chain.lines", (view) => {
    loose(view.follow_ups.threads.items[0]).chain = { ...CHAIN, lines: [""] };
  });
  refusedAt("follow_ups.threads.items[0].chain.lines", (view) => {
    loose(view.follow_ups.threads.items[0]).chain = { ...CHAIN, lines: [" padded "] };
  });
  refusedAt("follow_ups.threads.items[0].chain.lines", (view) => {
    loose(view.follow_ups.threads.items[0]).chain = { ...CHAIN, lines: "chain awaiting your review" };
  });
  refusedAt("news.older[0].chain", (view) => { loose(view.news.older[0]).chain = "yes"; });
  refusedAt("news.older[0]", (view) => { delete loose(view.news.older[0]).chain; });
});

test("refuses a chain path that is not its id's", () => {
  assert.throws(() => deskChainOf({ ...CHAIN, path: "/events/chains/other-runs" }, "chain"), /chain.path: /);
  assert.throws(() => deskChainOf({ ...CHAIN, path: "/theses/copper/events" }, "chain"), /chain.path: /);
  assert.throws(() => deskChainOf({ ...CHAIN, id: "Not An Id", path: "/events/chains/Not An Id" }, "chain"),
    /chain.id: /);
  refusedAt("follow_ups.threads.items[0].chain.path", (view) => {
    loose(view.follow_ups.threads.items[0]).chain = { ...CHAIN, path: "/events/chains/other-runs" };
  });
});

test("shows the Chain link", () => {
  assert.deepEqual(chainLink(CHAIN), { label: "Chain", to: "/events/chains/refinery-runs" });
  const view = fixture("ready");
  assert.equal(view.news.older[0].chain, false);
});

test("reads a ready chains group that carries a problem", () => {
  const view = fixture("ready");
  const rows = view.follow_ups.chains.items;
  loose(view.follow_ups).chains = { state: "ready", problem: "The general event chains could not be read on this "
    + "machine (RuntimeError), so they are not listed.", items: rows };
  assert.equal(deskRefusal(view), null);
});

// ---------------------------------------------------------------- a general chain whose evidence changed

const CHANGED = "what step 4 shows beside the words it cites is no longer as pinned in Simulated: the refining "
  + "driver: what changes the driver";
const LATER = "new prices through 2026-11-03 since this version was pinned";
const CAUSE = "the fuels mechanism content cannot be read";
const analysesOf = (view: DeskView): Family => view.status.families.find((family) => family.id === "analyses")!;

/** The ready Desk with its copper chain member made a general chain, as the server serves one in ``state``: Evidence
 * changed (its reason in evidence_changed and its sentence), or Cannot be verified with the evidence change apart. */
function changedDesk(state: "evidence_changed" | "cannot_verify"): { view: DeskView; member: Member } {
  const view = fixture("ready");
  const analyses = analysesOf(view);
  const member = analyses.members.find((one) => one.id.startsWith("chain:"))!;
  const general = { id: "general-chain:refinery-runs", path: "/events/chains/refinery-runs" };
  Object.assign(member, general, state === "evidence_changed"
    ? { state, file: "verified", note: null, newer_held: LATER, evidence_changed: CHANGED,
      sentence: `Evidence changed: ${CHANGED}.` }
    : { state, file: "changed", note: CAUSE, newer_held: LATER, evidence_changed: CHANGED,
      sentence: `Cannot be verified: ${CAUSE}.` });
  Object.assign(analyses, { state, held_state: { state, member: member.id } });
  return { view, member };
}

test("reads the captured Desk whose general chain's evidence changed: family and member read Evidence changed", () => {
  const view = fixture("chain-evidence-changed");
  assert.equal(deskRefusal(view), null);
  const analyses = analysesOf(view);
  const member = analyses.members.find((one) => one.id === "general-chain:refinery-runs")!;
  assert.deepEqual([analyses.state, analyses.held_state], ["evidence_changed",
    { state: "evidence_changed", member: "general-chain:refinery-runs" }]);
  assert.deepEqual([member.state, member.file, member.note, member.evidence_changed, member.sentence],
    ["evidence_changed", "verified", null, CHANGED, `Evidence changed: ${CHANGED}.`]);
  assert.equal(familyState(analyses), "Evidence changed");
  assert.equal(memberLabel(member), "Evidence changed");
  assert.equal(memberNote(member), null);
  for (const family of view.status.families) {  // Every member holds the field; only the chain's is set.
    for (const one of family.members) assert.equal(one.evidence_changed, one === member ? CHANGED : null, one.id);
  }
});

const COPPER = "chain:synthetic-world-chain";
const COPPER_CHANGED = "the passage fcx:k25-mud-rush-85pct differs from its pinned wording or location";

test("reads the captured Desk whose copper chain's evidence changed: family, member and row", () => {
  const view = fixture("copper-chain-evidence-changed");
  assert.equal(deskRefusal(view), null);
  const analyses = analysesOf(view);
  const member = analyses.members.find((one) => one.id === COPPER)!;
  assert.deepEqual([analyses.state, analyses.held_state], ["evidence_changed",
    { state: "evidence_changed", member: COPPER }]);
  assert.deepEqual([member.state, member.file, member.note, member.evidence_changed, member.newer_held,
    member.sentence], ["evidence_changed", "verified", null, COPPER_CHANGED, null,
    `Evidence changed: ${COPPER_CHANGED}.`]);
  assert.equal(memberLabel(member), "Evidence changed");
  assert.equal(laterBasisLine(member), null);
  const row = view.follow_ups.chains.items.find((one) => one.id === "synthetic-world-chain")!;
  assert.equal(row.waiting, "Awaiting your review; Its evidence changed since it was pinned");
  const place = `status.families[6].members[${analyses.members.indexOf(member)}].evidence_changed`;
  for (const change of [null, 4]) {  // The state says the evidence changed; the member must say what changed.
    const changed = fixture("copper-chain-evidence-changed");
    (analysesOf(changed).members.find((one) => one.id === COPPER) as unknown as Record<string, unknown>)
      .evidence_changed = change;
    const refusal = deskRefusal(changed);
    assert.ok(refusal !== null && refusal.includes(place), `${place}: ${refusal}`);
  }
});

test("the reader accepts the new state and field, and refuses evidence_changed text in any other state", () => {
  assert.equal(deskRefusal(changedDesk("evidence_changed").view), null);
  assert.equal(deskRefusal(changedDesk("cannot_verify").view), null);
  // Evidence changed is more severe than Newer data is held: the family is given by the chain, never by the thesis.
  refusedAt("status.families[6].held_state", (view) => {
    const { member } = changedDesk("evidence_changed");
    Object.assign(analysesOf(view).members[2], member);
    Object.assign(analysesOf(view), { state: "newer_held",
      held_state: { state: "newer_held", member: "thesis:copper" } });
  });
  const place = "status.families[6].members[2].evidence_changed";
  refusedAt(place, (view) => { analysesOf(view).members[2].evidence_changed = CHANGED; });  // A current member.
  refusedAt("status.families[6].members[1].evidence_changed", (view) => {
    analysesOf(view).members[1].evidence_changed = CHANGED;  // A member whose newer data is held.
  });
  refusedAt(place, (view) => {  // The state says the evidence changed; the member must say what changed.
    Object.assign(analysesOf(view), changedDesk("evidence_changed").view.status.families[6]);
    analysesOf(view).members[2].evidence_changed = null;
  });
  refusedAt(place, (view) => {
    Object.assign(analysesOf(view), changedDesk("cannot_verify").view.status.families[6]);
    (analysesOf(view).members[2] as unknown as Record<string, unknown>).evidence_changed = 4;
  });
  refusedAt("status.families[6].members[2]", (view) => {
    delete (analysesOf(view).members[2] as unknown as Record<string, unknown>).evidence_changed;
  });
});

test("a general or a copper chain's member may hold evidence_changed, in either state; no other member may", () => {
  for (const state of ["evidence_changed", "cannot_verify"] as const) {
    const { view } = changedDesk(state);  // The copper chain's own member, as the server now serves it.
    Object.assign(analysesOf(view).members[2], { id: "chain:synthetic-world-chain", path: "/theses/copper/events" });
    analysesOf(view).held_state = { state, member: "chain:synthetic-world-chain" };
    assert.equal(deskRefusal(view), null, state);
  }
  refusedAt("status.families[6].members[3].evidence_changed", (view) => {  // A comparison keeps its mapping.
    Object.assign(analysesOf(view).members[3], { state: "evidence_changed", evidence_changed: CHANGED,
      sentence: `Evidence changed: ${CHANGED}.` });
    Object.assign(analysesOf(view), { state: "evidence_changed", held_state: { state: "evidence_changed",
      member: "comparison:synthetic-annual-to-quarter" } });
  });
  refusedAt("status.families[6].members[1].evidence_changed", (view) => {  // The thesis, Cannot be verified.
    Object.assign(analysesOf(view).members[1], { state: "cannot_verify", file: "changed", note: CAUSE,
      evidence_changed: CHANGED, sentence: `Cannot be verified: ${CAUSE}.` });
    Object.assign(analysesOf(view), { state: "cannot_verify", held_state: { state: "cannot_verify",
      member: "thesis:copper" } });
  });
});

test("Evidence changed is labelled as its own state, never as Cannot be verified or Newer data is held", () => {
  const { view, member } = changedDesk("evidence_changed");
  assert.equal(desk.STATE_WORDS.evidence_changed, "Evidence changed");
  assert.equal(memberLabel(member), "Evidence changed");
  assert.equal(familyState(analysesOf(view)), "Evidence changed");
  assert.equal(memberNote(member), null);
});

test("newer data held is said apart in Evidence changed, and an evidence change apart in Cannot be verified", () => {
  const changed = changedDesk("evidence_changed").member;
  assert.equal(laterBasisLine(changed), `Newer data is also held: ${LATER}.`);
  assert.equal(desk.evidenceAlsoLine(changed), null);  // Its own sentence says it.
  const unverified = changedDesk("cannot_verify").member;
  assert.equal(desk.evidenceAlsoLine(unverified), `The evidence also changed: ${CHANGED}.`);
  assert.equal(laterBasisLine(unverified), `Newer data is also held: ${LATER}.`);
  assert.equal(desk.evidenceAlsoLine({ ...unverified, evidence_changed: null }), null);
  const thesis = analysesOf(fixture("ready")).members.find((one) => one.state === "newer_held")!;
  assert.equal(laterBasisLine(thesis), null);  // Its own sentence says it.
  assert.equal(desk.evidenceAlsoLine(thesis), null);
});
