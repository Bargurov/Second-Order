import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import { aluminumRefusal, fetchAluminum, figureText, kindLetter } from "../src/aluminum.ts";

const texts = new Map<string, string>();
const fixture = (name = "aluminum-view.json"): any => {
  if (!texts.has(name)) texts.set(name, readFileSync(new URL(`./fixtures/${name}`, import.meta.url), "utf-8"));
  return JSON.parse(texts.get(name)!);
};
const refusal = (change: (body: any) => void, name?: string) => {
  const body = fixture(name);
  change(body);
  return aluminumRefusal(body) ?? "";
};
const withheldId = (body: any): string => Object.values<any>(body.records).find((r) => r.state === "withheld").id;

test("the verified fixture reads, and so do the two with withheld records", () => {
  assert.equal(aluminumRefusal(fixture()), null);
  assert.equal(aluminumRefusal(fixture("aluminum-view-csv-changed.json")), null);
  assert.equal(aluminumRefusal(fixture("aluminum-view-copper-missing.json")), null);
});

test("a non-object, a changed view version and a provider call are refused", () => {
  assert.notEqual(aluminumRefusal(null), null);
  assert.match(refusal((b) => { b.view_version = "aluminum-page-0.1"; }), /view_version/);
  assert.match(refusal((b) => { b.provider_called = true; }), /provider_called/);
});

test("a recorded review is refused", () => {
  assert.match(refusal((b) => { b.review = {}; }), /a review state this version does not read/);
});

test("an extra or a missing top-level key is refused", () => {
  assert.match(refusal((b) => { b.extra = 1; }), /top-level/);
  assert.match(refusal((b) => { delete b.package; }), /top-level/);
});

test("a page container of the wrong shape is refused, not read as empty", () => {
  assert.match(refusal((b) => { b.page.case.rows = {}; }), /page\.case\.rows/);
  assert.match(refusal((b) => { b.page.case.timeline = "x"; }), /page\.case\.timeline/);
  assert.match(refusal((b) => { b.page.case.folds = []; }), /page\.case\.folds/);
  assert.match(refusal((b) => { b.page.case.folds.open = "x"; }), /page\.case\.folds/);
  assert.match(refusal((b) => { b.page.details = null; }), /page\.details/);
  assert.match(refusal((b) => { b.page.lower = {}; }), /page\.lower/);
  assert.match(refusal((b) => { b.page.uses.sum = null; }), /page\.uses\.sum/);
  assert.match(refusal((b) => { delete b.page.case; }), /page/);
});

test("a row asks to be a quote only with \"quote\", on a row with no figure, no words of its own and one record", () => {
  const rule = (b: any) => b.page.details.find((d: any) => d.id === "stages").rows[1];
  assert.equal(rule(fixture()).show, "quote");
  assert.match(refusal((b) => { rule(b).show = "statement"; }), /page\.details\.rows\.show/);
  assert.match(refusal((b) => { rule(b).show = true; }), /page\.details\.rows\.show/);
  assert.match(refusal((b) => { rule(b).figure = "{a}"; }), /page\.details\.rows\.show/);
  assert.match(refusal((b) => { rule(b).text = "words"; }), /page\.details\.rows\.show/);
  assert.match(refusal((b) => { rule(b).records.b = "r.s0.stage-rule.bauxite"; }), /page\.details\.rows\.show/);
  assert.match(refusal((b) => { b.page.details[0].rows[0].show = "quote"; }), /page\.details\.rows\.show/);
});

test("the uses' names are words, one per use record, and their figure is a template", () => {
  assert.equal(fixture().page.uses.names.length, fixture().page.uses.records.length);
  assert.match(refusal((b) => { delete b.page.uses.names; }), /page\.uses\.names/);
  assert.match(refusal((b) => { b.page.uses.names.pop(); }), /page\.uses\.names/);
  assert.match(refusal((b) => { b.page.uses.names[0] = 1; }), /page\.uses\.names/);
  assert.match(refusal((b) => { delete b.page.uses.figure; }), /page\.uses\.figure/);
  assert.match(refusal((b) => { b.page.uses.figure = ["{a}%"]; }), /page\.uses\.figure/);
});

test("the demand plates are the use records in USGS's order", () => {
  assert.equal(aluminumRefusal(fixture()), null);
  assert.match(refusal((b) => { b.page.demand.plates.reverse(); }), /page\.demand: the plates are not the uses in USGS's order/);
  assert.match(refusal((b) => { b.page.demand.other.share = b.page.demand.lead.share; }), /page\.demand: the plates are not the uses in USGS's order/);
});
test("the demand names only records, sources and drawings the reply knows", () => {
  assert.match(refusal((b) => { b.page.demand.lead.backs.push("r.nowhere"); }), /page\.demand: a record id the reply does not carry/);
  assert.match(refusal((b) => { b.page.demand.lead.steps[0].passages = "x"; }), /page\.demand: .*a list of record ids/);
  assert.match(refusal((b) => { b.page.demand.labels["r.nowhere"] = "words"; }), /page\.demand: a record id the reply does not carry/);
  assert.match(refusal((b) => { b.page.demand.plates[0].drawing = "al-ship"; }), /page\.demand: a drawing the page does not know/);
  assert.match(refusal((b) => { delete b.page.demand.sources["jrc-2024"]; }), /page\.demand\.sources: a cited record's source has no short name/);
  assert.match(refusal((b) => { b.page.demand.sources["no-such-source"] = "Nobody"; }), /page\.demand\.sources: .*source id the reply does not carry/);
  assert.match(refusal((b) => { b.page.demand.extra = 1; }), /page\.demand: keys are not the ones this version reads/);
});
test("the demand's words are words", () => {
  assert.match(refusal((b) => { b.page.demand.lead.steps[0].label = 7; }), /page\.demand: .*\(steps\)/);
  assert.match(refusal((b) => { b.page.demand.lead.steps[0].sentence = {}; }), /page\.demand: .*\(steps\)/);
  assert.match(refusal((b) => { b.page.demand.tile.labels[0] = ""; }), /page\.demand: .*\(tile\)/);
  assert.match(refusal((b) => { b.page.demand.lead.key[0].mark = "red"; }), /page\.demand: .*\(key\)/);
  assert.match(refusal((b) => { b.page.demand.lead.key[0].line = 3; }), /page\.demand: .*\(key\)/);
  assert.match(refusal((b) => { b.page.demand.not_shown[0] = ""; }), /page\.demand: not the shape/);
});
test("the demand tile takes exactly four labels, since its values are set against them by position", () => {
  assert.deepEqual(fixture().page.demand.tile.labels, ["Year", "Out of", "Source", "Kind"]);
  const four = /^page\.demand\.tile\.labels: not the four labels the tile's rows take$/;
  assert.match(refusal((b) => { b.page.demand.tile.labels.push("Basis"); }), four);
  assert.match(refusal((b) => { b.page.demand.tile.labels.pop(); }), four);
  assert.match(refusal((b) => { b.page.demand.tile.labels = []; }), four);
});
test("the demand's shares and use names are the uses, in order", () => {
  assert.match(refusal((b) => { b.page.demand.plates[1].share = b.page.demand.plates[0].share; }), /page\.demand: the plates are not the uses in USGS's order/);
  assert.match(refusal((b) => { b.page.demand.plates[0].use = "Nothing"; }), /page\.demand: the plates are not the uses in USGS's order/);
});

test("a calculation's number must match as exact text", () => {
  for (const number of ["34.10", "034.1", "34.1 "]) {
    assert.match(refusal((b) => { b.records["c.s0.share.bauxite.guinea"].number = number; }), /c\.s0\.share\.bauxite\.guinea/, number);
  }
});

test("the verified count must match the sources", () => {
  assert.match(refusal((b) => { b.verified.of = 99; }), /verified/);
  assert.match(refusal((b) => { b.verified.sources = 1; }), /verified/);
});

test("a withheld record carrying a number, a statement or a period is refused", () => {
  const name = "aluminum-view-copper-missing.json";
  for (const [key, value] of [["number", "1"], ["statement", "x"], ["period", "2025"], ["geography", "x"], ["quote", "x"]]) {
    const message = refusal((b) => { b.records[withheldId(b)][key] = value; }, name);
    assert.match(message, /key/, key);
  }
});

test("an available record with an unknown key is refused", () => {
  assert.match(refusal((b) => { b.records["r.s0.bauxite.world"].based_on = ["x"]; }), /key/);
});

test("a calculation that does not recompute is refused", () => {
  const message = refusal((b) => { b.records["c.s0.share.bauxite.guinea"].number = "34.2"; });
  assert.match(message, /c\.s0\.share\.bauxite\.guinea/);
  assert.ok(!message.includes("34.2"));
});

test("a calculation on a number-less input is refused", () => {
  assert.match(refusal((b) => { b.records["r.s0.bauxite.guinea"].number = null; }), /input/);
  assert.match(refusal((b) => { b.records["c.s0.share.bauxite.guinea"].inputs.a = "r.nowhere"; }), /input/);
});

test("a number that is not a plain decimal is refused", () => {
  assert.match(refusal((b) => { b.records["r.s0.bauxite.world"].number = "4.4e5"; }), /number/);
});

test("an available record on an unverified or unlisted source is refused", () => {
  assert.match(refusal((b) => {
    const s = b.sources.find((x: any) => x.id === "usgs-csv-2026");
    s.state = "changed";
    b.verified.sources -= 1;
  }), /source/);
  assert.match(refusal((b) => { b.records["r.s0.bauxite.world"].source = "nobody"; }), /source/);
});

test("a page id missing from the records is refused, wherever it stands", () => {
  assert.match(refusal((b) => { b.page.details[0].rows[0].records.a = "c.missing"; }), /details/);
  assert.match(refusal((b) => { b.page.case.timeline[0].records.push("x.missing"); }), /case/);
  assert.match(refusal((b) => { b.page.case.folds.open.push("x.missing"); }), /case/);
  assert.match(refusal((b) => { b.page.uses.sum.records.a = "x.missing"; }), /uses/);
  assert.match(refusal((b) => { b.page.lower[0].records.push("x.missing"); }), /lower/);
  assert.match(refusal((b) => { b.page.figure.parts.bauxite = "x.missing"; }), /figure/);
});

test("an available figure part must be positive", () => {
  assert.match(refusal((b) => { b.records["r.s0.stage-rule.bauxite"].number = "0"; }), /figure/);
});

test("figureText groups, keeps decimals, shows a printed W, and withholds", () => {
  const { records } = fixture();
  const one = (id: string, template = "{a}") => figureText(template, { a: id }, records);
  assert.equal(one("r.s0.us.industry-stocks", "{a} kt"), `${Number(records["r.s0.us.industry-stocks"].number).toLocaleString("en-US")} kt`);
  const grouped = { a: { ...records["r.s0.bauxite.world"], number: "5700" } };
  assert.equal(figureText("{a}", { a: "a" }, grouped), "5,700");
  assert.equal(figureText("{a}", { a: "a" }, { a: { ...grouped.a, number: "13.26" } }), "13.26");
  assert.equal(one("r.s0.bauxite.united-states"), "W");
  const withheld = fixture("aluminum-view-copper-missing.json");
  assert.equal(figureText("{a}", { a: withheldId(withheld) }, withheld.records), null);
  assert.equal(figureText("{a}", { a: "r.nowhere" }, records), null);
});

test("a percent-valued record renders once", () => {
  const { records } = fixture();
  const record = records["r.mcs-bx.us.bayer-share-2025"];
  assert.ok(record.value.endsWith("%") && record.number !== null);
  const text = figureText("about {a}%", { a: record.id }, records)!;
  assert.equal(text, `about ${record.number}%`);
  assert.ok(!text.includes("%%"));
});

test("a range record renders its printed value", () => {
  const { records } = fixture();
  const id = "r.aa.input.refining.bauxite";
  assert.equal(records[id].number, null);
  assert.equal(figureText("{a} t", { a: id }, records), `${records[id].value} t`);
});

test("kind letters follow the order reported, outlook, calculation, mechanism, interpretation", () => {
  assert.deepEqual(["reported", "outlook", "calculation", "mechanism", "interpretation"].map((k) => kindLetter(k as any)),
    ["R", "G", "C", "M", "I"]);
});

test("fetchAluminum gives not-prepared on 503 and refuses a bad reply", async () => {
  const original = globalThis.fetch;
  const reply = (status: number, body: unknown) => (async () => new Response(JSON.stringify(body), { status })) as typeof fetch;
  try {
    globalThis.fetch = reply(503, { detail: "not prepared" });
    assert.equal((await fetchAluminum(new AbortController().signal)).state, "not-prepared");
    globalThis.fetch = reply(200, { ...fixture(), review: {} });
    const bad: any = await fetchAluminum(new AbortController().signal);
    assert.equal(bad.state, "error");
    assert.match(bad.message, /^The reply was refused: .*\.$/);
    globalThis.fetch = reply(200, fixture());
    assert.equal((await fetchAluminum(new AbortController().signal)).state, "ready");
  } finally {
    globalThis.fetch = original;
  }
});
