// The chain reader, against replies the backend serves (captured by tests/test_chain_fixtures.py into
// fixtures/chain-*.json): fail-closed, naming the place and rule and never a served value. A chain that shows a quote
// or a filled sentence while its problem says withheld is refused whole. Every owner text here is a marked test value.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import {
  basisChanges, CHAIN_HEADER, CHAIN_VIEW_VERSION, horizonLine, JUDGMENTS, MEANINGS, NOT_A_CAUSE, parseChain,
  parseEntryChains, parseIndex, type ChainView,
} from "../src/chains.ts";

const read = (name: string): unknown =>
  JSON.parse(readFileSync(new URL(`./fixtures/chain-${name}.json`, import.meta.url), "utf8"));
const view = (name: string): ChainView => parseChain(read(name));
const copy = (name: string): Record<string, any> => read(name) as Record<string, any>;
const VIEWS = ["available", "newer-held", "evidence-changed", "context-changed", "withheld", "no-reading",
  "history-invalid"];

test("parses each chain fixture", () => {
  for (const name of VIEWS) {
    const shown = view(name);
    assert.equal(shown.view_version, CHAIN_VIEW_VERSION, name);
    assert.equal(shown.links.length, 10, name);
  }
  assert.equal(view("no-reading").reading, null);
  assert.equal(view("available").reading?.current, true);
  assert.equal(view("newer-held").chain.state, "newer_held");
  assert.equal(view("evidence-changed").approval.state, "approved_earlier_basis");
  assert.equal(view("withheld").reading?.masked, true);
  assert.equal(view("history-invalid").history.state, "invalid");
  const index = parseIndex(read("index"));
  assert.equal(index.groups[0].chains[0].id, "refinery-runs");
  assert.equal(index.copper.state, "ready");
  assert.equal(parseEntryChains(read("entry")).chains[0].version, 1);
  assert.equal(CHAIN_HEADER, "X-Second-Order-Chain");
});

test("reads a chain whose context changed: the link, the since item and the basis carry the state", () => {
  const shown = view("context-changed");
  assert.equal(shown.links.find((link) => link.id === "run-rates")?.rests_on.state, "context_changed");
  const cited = shown.since.items.find((item) => item.kind === "cited");
  assert.deepEqual(cited && { link: cited.link, state: cited.state }, { link: "run-rates", state: "context_changed" });
  assert.equal(shown.basis.cited["run-rates"], "context_changed");
});

test("a fuels mechanism and a sector party carry what the content holds now under current, and nothing else does", () => {
  const shown = view("available");
  const byId = new Map(shown.links.map((link) => [link.id, link]));
  const run = byId.get("run-rates"), cargo = byId.get("cargo-owners");
  assert.ok(run?.kind === "mechanism" && cargo?.kind === "exposure");
  assert.deepEqual(run.current, { title: "Simulated: the refining driver", author: "Claude (AI-drafted)",
    review: { state: "unreviewed", reviewed_on: null }, sources: [] });
  assert.equal(cargo.current?.title, "Simulated: shipping logistics");
  for (const link of shown.links) {
    for (const key of ["item_title", "author", "review", "sources"]) assert.ok(!Object.hasOwn(link, key), `${link.id}.${key}`);
  }
  const other = copy("available");
  other.links[3].current.review = { state: "reviewed", reviewed_on: "2026-11-12" };
  other.links[3].current.sources = [{ title: "Simulated: a note on refining", url: "https://example.invalid/refining" }];
  other.links[4].current = null;
  other.links[7].current = null;
  const read = parseChain(other).links;
  assert.deepEqual([read[3].kind === "mechanism" && read[3].current?.review, read[4].kind === "mechanism" && read[4].current],
    [{ state: "reviewed", reviewed_on: "2026-11-12" }, null]);
});

test("refuses current with other keys, another review shape, sources that are not records, or where none is served", () => {
  refusedAt("links[3]", (reply) => { reply.links[3].item_title = "Simulated: the refining driver"; });
  refusedAt("links[3]", (reply) => { delete reply.links[3].current; });
  refusedAt("links[6]", (reply) => { delete reply.links[6].current; });
  refusedAt("links[3].current", (reply) => { reply.links[3].current.extra = 1; });
  refusedAt("links[3].current", (reply) => { delete reply.links[3].current.sources; });
  refusedAt("links[3].current", (reply) => { reply.links[3].current.author = ""; });
  refusedAt("links[3].current.review", (reply) => {
    reply.links[3].current.review = { state: "reviewed", reviewed_on: "12 November" }; });
  refusedAt("links[3].current.review", (reply) => { reply.links[3].current.review = { state: "reviewed" }; });
  refusedAt("links[3].current.sources", (reply) => { reply.links[3].current.sources = ["a source"]; });
  refusedAt("links[6].current", (reply) => { reply.links[6].current = "Simulated: shipping logistics"; });
  refusedAt("links[6].current", (reply) => { reply.links[6].of = "company"; });
  refusedAt("links[3].current", (reply) => { reply.links[3].ref = "metals:restart-takes-time"; });
});

test("the four meanings and the line under the choices are the spec's words", () => {
  assert.deepEqual([...JUDGMENTS], ["holds", "offset", "neither", "not_sure"]);
  assert.equal(MEANINGS.holds, "You judge that this claim applies to this party in this horizon: the main mechanism "
    + "reaches it and outweighs the offsets listed");
  assert.equal(MEANINGS.offset, "You judge that the offsets listed outweigh the main mechanism for this party in this "
    + "horizon");
  assert.equal(MEANINGS.neither, "You judge that neither reaches this party in this horizon");
  assert.equal(MEANINGS.not_sure, "You do not judge it now");
  assert.equal(NOT_A_CAUSE, "Your choice is your judgment. The project does not test it, and nothing here shows a "
    + "cause.");
});

function refusal(change: (reply: Record<string, any>) => void, name = "newer-held"): string {
  const reply = copy(name);
  change(reply);
  try {
    parseChain(reply);
  } catch (error) {
    return (error as Error).message;
  }
  assert.fail("the reply was read");
}
/** The refusal names `place` and a rule, and holds no served value (a title, a sentence or an id). */
function refusedAt(place: string, change: (reply: Record<string, any>) => void, name = "newer-held"): void {
  const message = refusal(change, name);
  assert.ok(message.startsWith(`${place}:`), message);
  assert.ok(!/Simulated|TEST VALUE|[0-9a-f]{64}/.test(message), message);
}

test("refuses another version, a missing field and a wrong shape, naming the place", () => {
  refusedAt("view_version", (reply) => { reply.view_version = "chain-view-0.2"; });
  refusedAt("reply", (reply) => { delete reply.since; });
  refusedAt("reply", (reply) => { reply.extra = 1; });
  refusedAt("provider_called", (reply) => { reply.provider_called = true; });
  refusedAt("chain.state", (reply) => { reply.chain.state = "fine"; });
  refusedAt("links[2].kind", (reply) => { reply.links[2].kind = "invented"; });
  refusedAt("links[2].step", (reply) => { reply.links[2].step = 7; });
  refusedAt("links[3].role", (reply) => { reply.links[3].role = "other"; });
  refusedAt("links[0].assumes", (reply) => { reply.links[0].assumes = []; });
  refusedAt("exposures[0].main", (reply) => { reply.exposures[0].main = ["basket"]; });
  refusedAt("binding.approval_id", (reply) => { reply.binding.approval_id = null; });
  refusedAt("basis_id", (reply) => { reply.basis_id = "abc"; });
  refusedAt("reading.judgments", (reply) => { reply.reading.judgments = {}; });
  refusedAt("reading.masked", (reply) => { reply.reading.masked = true; });
  refusedAt("since.counted", (reply) => { reply.since.counted = 4; });
});

test("accepts a null approval state, a null since version, a not-pinned state and a computed basis list", () => {
  const reply = copy("history-invalid");
  assert.equal(reply.approval.state, null);
  parseChain(reply);
  const changed = copy("evidence-changed");
  changed.since.items.push({ kind: "entry", from: null, to: null, counted: true });
  changed.since.counted = 2;
  changed.links[0].rests_on.state = "not_pinned";
  changed.links[0].state = "not_pinned";
  assert.equal(parseChain(changed).since.items.length, 2);
});

const STATED = {
  id: "halt", kind: "stated", step: 11, label: null, rests_on: { text: "A passage.", state: "unreadable" },
  assumes: ["Nothing named"], missing: ["Nothing named"], passage: "document:p1", quote: null,
  where: "page 3", problem: "Withheld: the document is not verified",
};

test("refuses a quote shown while withheld", () => {
  const withheld = copy("newer-held");
  withheld.links.push({ ...STATED });
  assert.equal(parseChain(withheld).links[10].kind, "stated");
  const shown = copy("newer-held");
  shown.links.push({ ...STATED, quote: "Simulated quote of the document." });
  const message = (() => { try { parseChain(shown); } catch (error) { return (error as Error).message; } return ""; })();
  assert.match(message, /^links\[10\]\.quote: /);
  assert.ok(message.includes("withheld"));
  assert.ok(!message.includes("Simulated"));
  const nothing = copy("newer-held");
  nothing.links.push({ ...STATED, problem: null });
  assert.throws(() => parseChain(nothing), /links\[10\]\.problem: /);
});

test("refuses a filled sentence shown while withheld", () => {
  refusedAt("links[1].then.text", (reply) => { reply.links[1].then.text = "Brent is at a made-up price."; }, "withheld");
  refusedAt("links[1].now.text", (reply) => { reply.links[1].now.problem = "Withheld: no snapshot"; });
  refusedAt("links[1].now.problem", (reply) => { reply.links[1].now.text = null; reply.links[1].now.problem = null; });
  assert.equal(view("withheld").links[1].kind, "computed");
});

test("the index says the general chains could not be read and still lists the copper chains", () => {
  const index = copy("index");
  assert.deepEqual(parseIndex(index).general, { state: "ready", problem: null });
  index.groups = [];
  index.general = { state: "unreadable", problem: "The general event chains could not be read on this machine." };
  assert.equal(parseIndex(index).copper.chains.length, 1);
  const refusedIndex = (change: (reply: Record<string, any>) => void): string => {
    const reply = copy("index");
    change(reply);
    try { parseIndex(reply); } catch (error) { return (error as Error).message; }
    return "";
  };
  assert.match(refusedIndex((reply) => { delete reply.general; }), /^reply: /);
  assert.match(refusedIndex((reply) => { reply.general = { state: "unreadable", problem: null }; }), /^general\.state: /);
  assert.match(refusedIndex((reply) => { reply.general = { state: "unreadable", problem: "x" }; }), /^general: /);
});

test("the entry block names the chains it could not read, and a read that failed whole", () => {
  const entry = copy("entry");
  assert.deepEqual([parseEntryChains(entry).refused, parseEntryChains(entry).problem], [[], null]);
  entry.refused = [{ id: "other-runs", problem: "chains/other-runs/v1.json: the version file does not match" }];
  assert.equal(parseEntryChains(entry).refused[0].id, "other-runs");
  const whole = copy("entry");
  whole.chains = [];
  whole.problem = "The general event chains could not be read on this machine.";
  assert.equal(parseEntryChains(whole).problem, whole.problem);
  const refusedEntry = (change: (reply: Record<string, any>) => void): string => {
    const reply = copy("entry");
    change(reply);
    try { parseEntryChains(reply); } catch (error) { return (error as Error).message; }
    return "";
  };
  assert.match(refusedEntry((reply) => { delete reply.refused; }), /^reply: /);
  assert.match(refusedEntry((reply) => { reply.refused = [{ id: "Bad Id", problem: "x" }]; }), /^refused\[0\]: /);
  assert.match(refusedEntry((reply) => { reply.problem = ""; }), /^problem: /);
  assert.match(refusedEntry((reply) => { reply.problem = "whole read failed"; }), /^problem: /);
});

test("horizonLine names the start day, its basis and the boundary", () => {
  const shown = view("available");
  assert.equal(horizonLine(shown.chain.horizon), "Short term: 90 days counted from 2026-10-25, the day this machine "
    + "first saw the entry. That is not a verified publication date. The short term ends on 2027-01-23; the long term "
    + "is after it. The check-by date of an expectation stays in your follow-up.");
  assert.equal(horizonLine({ days: 90, from: "2025-09-01", through: "2025-11-30",
    from_basis: "the start of the period the register event states" }),
  "Short term: 90 days counted from 2025-09-01, the start of the period the register event states. The short term ends "
    + "on 2025-11-30; the long term is after it. The check-by date of an expectation stays in your follow-up.");
});

const clone = (shown: ChainView): ChainView => structuredClone(shown);

test("basisChanges lists a new snapshot", () => {
  const before = view("available");
  const after = clone(before);
  after.basis.snapshot = "f".repeat(64);
  after.bases.now.snapshot = { id: "f".repeat(64), retrieved_on: "2026-11-09", through: "2026-11-05" };
  assert.deepEqual(basisChanges(before, after), ["A fuels snapshot retrieved on 2026-11-09."]);
});

test("basisChanges lists a later entry version", () => {
  const before = view("available");
  const after = clone(before);
  after.basis.entry = { ...after.basis.entry!, content_sha256: "e".repeat(64), version: 2, versions: 2 };
  assert.deepEqual(basisChanges(before, after), ["The entry now has version 2 of 2."]);
});

test("basisChanges lists new watched entries", () => {
  const before = view("available");
  const after = clone(before);
  after.basis.watch[0].ids = [...after.basis.watch[0].ids!, "eia-todayinenergy:0000000000000000dead"];
  assert.deepEqual(basisChanges(before, after), ["1 new entry from EIA: Today in Energy."]);
  after.basis.watch[0].ids = [...after.basis.watch[0].ids!, "eia-todayinenergy:0000000000000000beef"];
  assert.deepEqual(basisChanges(before, after), ["2 new entries from EIA: Today in Energy."]);
});

test("basisChanges lists the other changes in the fixed order", () => {
  const before = view("available");
  const after = clone(before);
  after.basis.documents = [{ ref: "doc:a", acquisition_sha256: "2".repeat(64), state: "verified" }];
  before.basis.documents = [{ ref: "doc:a", acquisition_sha256: "1".repeat(64), state: "verified" }];
  after.basis.thesis = { version: 4, sha256: "4".repeat(64) };
  before.basis.thesis = { version: 3, sha256: "3".repeat(64) };
  after.basis.cited = { ...after.basis.cited, "run-rates": "changed" };
  after.basis.approval_id = null;
  after.basis.chain = { ...after.basis.chain, sha256: "9".repeat(64), version: 2 };
  assert.deepEqual(basisChanges(before, after), [
    "A document this chain cites has another acquisition: doc:a.", "The thesis has version 4.",
    "The words step 4 cites changed.", "The chain's approval changed.", "The chain has a new version."]);
});

test("basisChanges says a step changed beside its cited words apart from its words, each once per state", () => {
  const before = view("available");
  const after = clone(before);
  after.basis.cited = { ...after.basis.cited, "run-rates": "context_changed", "cargo-owners": "changed" };
  assert.deepEqual(basisChanges(before, after), ["What step 4 shows beside the words it cites changed.",
    "The words step 7 cites changed."]);
  assert.deepEqual(basisChanges(after, clone(after)), []);
  const later = clone(after);
  later.basis.cited = { ...later.basis.cited, "run-rates": "changed", "cargo-owners": "context_changed" };
  assert.deepEqual(basisChanges(after, later), ["The words step 4 cites changed.",
    "What step 7 shows beside the words it cites changed."]);
});

test("one line says what changed for a cited step, in Since your reading and above the form", async () => {
  const { citedChangeLine } = await import("../src/chains.ts");
  assert.equal(citedChangeLine("context_changed", 4), "What step 4 shows beside the words it cites changed.");
  assert.equal(citedChangeLine("changed", 8), "The words step 8 cites changed.");
});

test("a since item for cited words names its state, changed or changed beside them", () => {
  const cited = (state: unknown): Record<string, any> => {
    const reply = copy("evidence-changed");
    reply.since.items.push({ kind: "cited", link: "run-rates", step: 4, state, counted: true });
    reply.since.counted = 2;
    return reply;
  };
  for (const state of ["changed", "context_changed"]) {
    assert.deepEqual(parseChain(cited(state)).since.items[1], { kind: "cited", link: "run-rates", step: 4, state,
      counted: true });
  }
  for (const item of [{ kind: "cited", link: "run-rates", step: 4, state: "same", counted: true },
    { kind: "cited", link: "run-rates", step: 4, counted: true }]) {
    refusedAt("since.items[1]", (reply) => {
      reply.since.items.push(item);
      reply.since.counted = 2;
    }, "evidence-changed");
  }
});

test("basisChanges of equal views is empty", () => {
  assert.deepEqual(basisChanges(view("available"), view("available")), []);
});

test("basisChanges lists an entry that differs while its version cannot be numbered", () => {
  const before = view("available");
  const after = clone(before);
  after.basis.entry = { ...after.basis.entry!, content_sha256: "e".repeat(64), version: null, versions: null };
  assert.deepEqual(basisChanges(before, after), ["The entry now differs from the version this page showed; this "
    + "machine cannot number its versions."]);
  const reverse = clone(before);
  reverse.basis.entry = { ...reverse.basis.entry!, version: null };
  const numbered = clone(before);
  numbered.basis.entry = { ...numbered.basis.entry!, content_sha256: "e".repeat(64) };
  assert.equal(basisChanges(reverse, numbered).length, 1);
});

test("basisChanges lists a watched archive that cannot be read, and one that can be read again", () => {
  const before = view("available");
  const after = clone(before);
  after.basis.watch[0].ids = null;
  assert.deepEqual(basisChanges(before, after), ["The archive of EIA: Today in Energy cannot be read now."]);
  assert.deepEqual(basisChanges(after, before), ["The archive of EIA: Today in Energy can be read again."]);
});

test("basisChanges falls back to one line when the basis ids differ and no other line applies", () => {
  const before = view("available");
  const after = clone(before);
  before.basis.documents = [{ ref: "doc:a", acquisition_sha256: "1".repeat(64), state: "verified" }];
  after.basis.documents = [{ ref: "doc:a", acquisition_sha256: null, state: "unreadable" }];
  after.basis_id = "7".repeat(64);
  assert.deepEqual(basisChanges(before, after), ["Something this page rests on changed; the page now shows what is "
    + "held."]);
  after.basis_id = before.basis_id;
  assert.deepEqual(basisChanges(before, after), []);
  after.basis_id = "7".repeat(64);
  after.basis.approval_id = null;
  assert.deepEqual(basisChanges(before, after), ["The chain's approval changed."]);
});
