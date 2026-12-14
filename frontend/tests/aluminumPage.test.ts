// The aluminium page's layout decisions (src/aluminumPage.ts), against the three captured replies: the status line,
// what a detail row, a timeline step or a fold item shows, a withheld row that shows no figure, a calculation's formula
// with its inputs named by record id, the AI-draft and illustration labels, the case cells, the uses and the parts.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import {
  AI_DRAFT, CHECK_ONLY, ILLUSTRATION, caseCell, demandView, listView, partNumbers, quoteView, rowQuote, rowView, sourceMeta, statusLine,
  usesSources, usesSum, useItems,
} from "../src/aluminumPage.ts";

/** USGS's rule, in its data release's own words. */
const USGS_RULE = "As a general rule, 4 tons of dried bauxite is required to produce 2 tons of alumina, which, in turn, "
  + "can be used to produce 1 ton of aluminum.";

const fixture = (name = "aluminum-view.json"): any =>
  JSON.parse(readFileSync(new URL(`./fixtures/${name}`, import.meta.url), "utf-8"));
const CSV = "aluminum-view-csv-changed.json";
const COPPER = "aluminum-view-copper-missing.json";
/** "title, locator" of a record, as the page names its source. */
const placeOf = (view: any, id: string) => {
  const record = view.records[id];
  return `${view.sources.find((s: any) => s.id === record.source).title}, ${record.locator_text}`;
};
const detail = (view: any, id: string) => view.page.details.find((d: any) => d.id === id);
const rowOf = (view: any, id: string, record: string) =>
  detail(view, id).rows.find((row: any) => Object.values(row.records).includes(record));
/** A reply with one record turned into the withheld shape the server sends. */
const withholding = (view: any, id: string, reason = "Not shown: it rests on a test source, which is changed on this read.") => {
  const { kind, source, stage } = view.records[id];
  view.records[id] = { id, kind, state: "withheld", source, stage, reason };
  return view;
};

test("the status line says every source verified, or how many and that the rest's figures are withheld", () => {
  assert.equal(statusLine(fixture()), "AI-drafted research, awaiting your review · sources verified on this read");
  const partial = statusLine(fixture(CSV));
  assert.equal(partial, "AI-drafted research, awaiting your review · 22 of 23 sources verified on this read; "
    + "the figures resting on the others are withheld");
  assert.ok(!partial.includes("· sources verified on this read"));
});

test("a figure row shows its figure, its words, its kind, its record and its source with the locator", () => {
  const view = fixture();
  const v = rowView(rowOf(view, "alumina", "r.aa.input.refining.bauxite"), view);
  assert.equal(v.withheld, false);
  assert.equal(v.figure, `${view.records["r.aa.input.refining.bauxite"].value} t`);
  assert.equal(v.text, "Bauxite per tonne of alumina at Alcoa's refineries.");
  assert.deepEqual(v.kinds, ["R"]);
  assert.deepEqual(v.ids, ["r.aa.input.refining.bauxite"]);
  assert.deepEqual(v.sources, ["Alcoa Corporation, Annual Report on Form 10-K for 2025, page 14"]);
  assert.deepEqual(v.formulas, []);
  assert.deepEqual(v.labels, []);
});

test("a row of two records from one place names both records and the source once", () => {
  const view = fixture();
  const v = rowView(rowOf(view, "electricity", "r.aa.input.smelting.electricity-low"), view);
  const [low, high] = ["low", "high"].map((end) => view.records[`r.aa.input.smelting.electricity-${end}`].number);
  assert.equal(v.figure, `${low} to ${high} MWh`);
  assert.deepEqual(v.ids, ["r.aa.input.smelting.electricity-low", "r.aa.input.smelting.electricity-high"]);
  assert.equal(v.sources.length, 1);
});

test("a figure row without words of its own shows its records' statements", () => {
  const view = fixture();
  const row = rowOf(view, "electricity", "r.cenx.sebree.power-sensitivity-1usd");
  assert.equal(row.text, undefined);
  const v = rowView(row, view);
  assert.equal(v.text, Object.values<string>(row.records).map((id) => view.records[id].statement).join(" "));
});

test("the stages detail opens with the rule's parts in its own short words, then USGS's rule in USGS's words", () => {
  const view = fixture();
  const [parts, rule] = detail(view, "stages").rows;
  const first = rowView(parts, view);
  assert.equal(first.figure, "4 : 2 : 1");
  assert.equal(first.text, "USGS's rule by weight: dried bauxite, then alumina, then aluminium.");
  assert.ok(!/\d/.test(first.text));
  assert.equal(rowQuote(parts, view), null);
  assert.equal(rule.show, "quote");
  const quote = rowQuote(rule, view)!;
  assert.equal(quote.quote, USGS_RULE);
  assert.notEqual(quote.quote, view.records["r.s0.stage-rule"].statement);
  assert.equal(quote.id, "r.s0.stage-rule");
  assert.equal(quote.source, placeOf(view, "r.s0.stage-rule"));
  assert.match(quote.source!, /, row: BAUXITE AND ALUMINA · /);
  // With the CSV changed, the rule is withheld: only why, never its words.
  const changed = fixture(CSV);
  const withheld = rowQuote(detail(changed, "stages").rows[1], changed)!;
  assert.deepEqual([withheld.quote, withheld.summary, withheld.reason], [null, null, changed.records["r.s0.stage-rule"].reason]);
  assert.ok(!JSON.stringify(withheld).includes("general rule"));
});

test("a quote is only the source's own words; without them the package's summary stands as plain text (R23)", () => {
  const view = fixture();
  const rule = detail(view, "stages").rows[1];
  const quoted = rowQuote(rule, view)!;
  assert.deepEqual([quoted.quote, quoted.summary], [USGS_RULE, null]);
  // The same available record with no verbatim words: its summary is shown, and never as a quote.
  const noQuote = fixture();
  noQuote.records["r.s0.stage-rule"].quote = null;
  const summary = rowQuote(rule, noQuote)!;
  assert.equal(summary.quote, null);
  assert.equal(summary.summary, noQuote.records["r.s0.stage-rule"].statement);
  assert.equal(summary.reason, null);
  const plain = quoteView("r.mcs-al.substitute.copper", Object.assign(fixture(), {}));
  assert.equal(plain.summary, null);
});

test("a statement-only row has no figure and shows the record's statement", () => {
  const view = fixture();
  const id = "r.mcs-al.us.smelters-2025";
  const v = rowView(rowOf(view, "aluminum", id), view);
  assert.equal(v.figure, null);
  assert.equal(v.text, view.records[id].statement);
  assert.deepEqual(v.sources, ["Mineral Commodity Summaries 2026: Aluminum, page 1"]);
});

test("a calculation row shows its formula with each input named by its record id", () => {
  const view = fixture();
  const v = rowView(rowOf(view, "bauxite", "c.s0.share.bauxite.guinea"), view);
  assert.equal(v.figure, `${view.records["c.s0.share.bauxite.guinea"].number}%`);
  assert.deepEqual(v.kinds, ["C"]);
  assert.deepEqual(v.formulas, ["a / b * 100 · a = r.s0.bauxite.guinea, b = r.s0.bauxite.world"]);
  // A calculation has no document of its own: its sources are its inputs' places, once each.
  assert.deepEqual(v.sources, [placeOf(view, "r.s0.bauxite.guinea"), placeOf(view, "r.s0.bauxite.world")]);
  assert.match(v.sources[0], /^Mineral Commodity Summaries 2026 data release: commodities data file, row: /);
});

test("a row of two calculations names which formula is whose", () => {
  const view = fixture();
  const v = rowView(rowOf(view, "electricity", "c.aa.power-price-10-per-mwh.low"), view);
  assert.equal(v.formulas.length, 2);
  assert.ok(v.formulas[0].startsWith("c.aa.power-price-10-per-mwh.low: "), v.formulas[0]);
  assert.ok(v.formulas[1].startsWith("c.aa.power-price-10-per-mwh.high: "), v.formulas[1]);
});

test("a withheld row shows Withheld's reason and no figure, formula or statement", () => {
  const verified = fixture();
  const view = fixture(CSV);
  const id = "c.s0.share.bauxite.guinea";
  const v = rowView(rowOf(view, "bauxite", id), view);
  assert.equal(v.withheld, true);
  assert.equal(v.figure, null);
  assert.deepEqual(v.formulas, []);
  assert.deepEqual(v.reasons, [view.records[id].reason]);
  assert.equal(v.text, "");
  const shown = JSON.stringify(v);
  const number = verified.records[id].number;
  assert.ok(!shown.includes(number), `${number} in ${shown}`);
  assert.ok(!shown.includes(verified.records[id].statement));
});

test("no withheld row of any detail carries a figure, a formula or a statement of its records", () => {
  const verified = fixture();
  const view = fixture(CSV);
  let seen = 0;
  for (const d of view.page.details) {
    for (const row of d.rows) {
      const ids = Object.values<string>(row.records);
      if (!ids.some((id) => view.records[id].state === "withheld")) continue;
      seen += 1;
      const v = rowView(row, view);
      const shown = JSON.stringify(v);
      assert.equal(v.withheld, true, d.id);
      assert.equal(v.figure, null, d.id);
      assert.deepEqual([v.formulas, v.conditions], [[], []], d.id);
      const reading = ids.some((id) => view.records[id].kind === "interpretation");
      assert.deepEqual(v.labels, reading ? [AI_DRAFT] : [], d.id);
      for (const id of ids) {
        const was = verified.records[id];
        for (const text of [was.statement, was.quote, was.number && was.number.length > 2 ? was.number : null]) {
          if (text) assert.ok(!shown.includes(text), `${id}: ${text}`);
        }
      }
    }
  }
  assert.ok(seen >= 20, String(seen));
});

test("R20: a withheld row drops its own words, so no detail row, timeline step or fold item keeps text or a statement", () => {
  const verified = fixture();
  const view = fixture(CSV);
  const { case: c, lower } = view.page;
  const rows = [
    ...view.page.details.flatMap((d: any) => d.rows.map((row: any) => ({ row, v: rowView(row, view) }))),
    ...[...c.timeline.map((step: any) => step.records), ...Object.values<string[]>(c.folds).flat().map((id) => [id]),
      ...lower.flatMap((item: any) => item.records.map((id: string) => [id]))]
      .map((ids: string[]) => ({ row: { records: Object.fromEntries(ids.map((id, at) => [`r${at}`, id])) }, v: listView(ids, view) })),
  ].filter(({ v }) => v.withheld);
  assert.ok(rows.length >= 25, String(rows.length));
  for (const { row, v } of rows) {
    const shown = JSON.stringify(v);
    assert.equal(v.text, "", shown);
    if (row.text) assert.ok(!shown.includes(row.text), row.text);
    for (const id of Object.values<string>(row.records)) {
      assert.ok(!shown.includes(verified.records[id].statement), `${id}: its statement`);
    }
    assert.ok(v.kinds.length > 0 && v.ids.length > 0 && v.reasons.length > 0, shown);
  }
  // The Malaysia row: withheld, it says nothing of its ratio (its words once put the ratio above a hundred).
  const malaysia = rowView(rowOf(view, "aluminum", "c.s0.output-to-capacity.malaysia"), view);
  assert.deepEqual([malaysia.withheld, malaysia.text, malaysia.figure], [true, "", null]);
  assert.ok(!/hundred|above/i.test(JSON.stringify(malaysia)));
});

test("an assistant's reading and mechanism carry the AI-draft label, and a mechanism its conditions", () => {
  const view = fixture();
  const reading = rowView(rowOf(view, "aluminum", "i.us-ratio-is-not-idle-capacity"), view);
  assert.deepEqual(reading.kinds, ["I"]);
  assert.deepEqual(reading.labels, [AI_DRAFT]);
  // The assistant's reading names no document, and the reply carries nothing it rests on: no source is shown.
  assert.deepEqual(reading.sources, []);
  assert.equal(AI_DRAFT, "AI draft, awaiting your review");
  const mechanism = rowView(rowOf(view, "electricity", "m.power-price-scale"), view);
  assert.deepEqual(mechanism.kinds, ["M"]);
  assert.deepEqual(mechanism.labels, [AI_DRAFT]);
  assert.deepEqual(mechanism.conditions, view.records["m.power-price-scale"].mechanism.conditions);
});

test("the checks fold labels the illustration and the checks", () => {
  const view = fixture();
  assert.deepEqual(view.page.case.folds.checks.slice(0, 2),
    ["c.case.illustration-output-to-capacity-less-shut-plants", "c.check.us-smelter-capacity-plant-sum"]);
  const illustration = listView(["c.case.illustration-output-to-capacity-less-shut-plants"], view);
  assert.deepEqual(illustration.labels, [ILLUSTRATION]);
  assert.equal(ILLUSTRATION, "Illustration only");
  assert.equal(illustration.figure, null);
  assert.equal(illustration.text, view.records["c.case.illustration-output-to-capacity-less-shut-plants"].statement);
  assert.equal(illustration.formulas[0], "o / (c - h - m) * 100 · o = r.s0.smelter.united-states, "
    + "c = r.s0.capacity.united-states, h = r.myb-al.cap.hawesville-2022, m = r.myb-al.cap.new-madrid-2022");
  assert.deepEqual(listView(["c.check.us-smelter-capacity-plant-sum"], view).labels, [CHECK_ONLY]);
});

test("a timeline step of several records shows each record's statement, ids and sources", () => {
  const view = fixture();
  const step = view.page.case.timeline[0];
  const v = listView(step.records, view);
  assert.deepEqual(v.ids, step.records);
  assert.equal(v.text, step.records.map((id: string) => view.records[id].statement).join(" "));
  assert.deepEqual(v.kinds, ["R"]);
  assert.ok(v.sources.length >= 1);
});

test("the case cells show the page's words, or nothing but why when a record they rest on is withheld", () => {
  const view = fixture();
  const row = view.page.case.rows[0];
  assert.deepEqual(caseCell(row, view), { cells: row.cells, reasons: [], ids: row.records });
  const changed = withholding(fixture(), row.records[2]);
  const cell = caseCell(changed.page.case.rows[0], changed);
  assert.equal(cell.cells, null);
  assert.deepEqual(cell.reasons, [changed.records[row.records[2]].reason]);
  assert.deepEqual(caseCell(changed.page.case.rows[1], changed).cells, changed.page.case.rows[1].cells);
});

test("each use reads its name and its share, or Withheld with the reason; the sum comes from its record", () => {
  const view = fixture();
  const items = useItems(view);
  assert.equal(items.length, 7);
  assert.deepEqual(items[0], { id: "r.mcs-al.us.end-use.transportation", name: "Transportation",
    figure: `${view.records["r.mcs-al.us.end-use.transportation"].number}%`, reason: null });
  assert.deepEqual(usesSum(view), { text: `They add to ${view.records["c.mcs-al.us.end-use-sum"].number}.`, reasons: [] });
  const changed = withholding(fixture(), "r.mcs-al.us.end-use.packaging");
  const packaging = useItems(changed)[1];
  assert.equal(packaging.figure, null);
  assert.equal(packaging.reason, changed.records["r.mcs-al.us.end-use.packaging"].reason);
  const sum = usesSum(withholding(fixture(), "c.mcs-al.us.end-use-sum"));
  assert.equal(sum.text, null);
  assert.equal(sum.reasons.length, 1);
});

test("a substitution quote shows the source's words and place, or only why when withheld", () => {
  const view = fixture(COPPER);
  assert.deepEqual(quoteView("r.mcs-al.substitute.copper", view), {
    id: "r.mcs-al.substitute.copper", quote: view.records["r.mcs-al.substitute.copper"].quote, summary: null,
    source: "Mineral Commodity Summaries 2026: Aluminum, page 2", reason: null,
  });
  const copper = quoteView("r.mcs-cu.aluminum-for-copper", view);
  assert.equal(copper.quote, null);
  assert.equal(copper.reason, view.records["r.mcs-cu.aluminum-for-copper"].reason);
});

test("the figure's three parts are the rule's numbers, or null when withheld", () => {
  assert.deepEqual(partNumbers(fixture()), { bauxite: "4", alumina: "2", aluminum: "1" });
  assert.deepEqual(partNumbers(fixture(CSV)), { bauxite: null, alumina: null, aluminum: null });
});

test("a withheld reading keeps its AI-draft label", () => {
  const view = fixture(CSV);
  const id = "i.us-ratio-is-not-idle-capacity";
  assert.equal(view.records[id].state, "withheld");
  const v = rowView(rowOf(view, "aluminum", id), view);
  assert.equal(v.withheld, true);
  assert.deepEqual(v.labels, [AI_DRAFT]);
});

test("a calculation on records from several documents names each place, once", () => {
  const view = fixture();
  const id = "c.case.illustration-output-to-capacity-less-shut-plants";
  const inputs = Object.values<string>(view.records[id].inputs);
  assert.deepEqual(listView([id], view).sources, [...new Set(inputs.map((input) => placeOf(view, input)))]);
  const sum = listView(["c.check.us-smelter-capacity-plant-sum"], view);
  assert.equal(sum.sources.length, new Set(sum.sources).size);
  assert.ok(sum.sources.length >= 3, String(sum.sources.length));
});

test("the Method fold's source line leaves out a part the source does not have, so none ends in a separator", () => {
  const { sources } = fixture();
  const undated = sources.filter((s: any) => s.date === null);
  assert.ok(undated.length >= 4, String(undated.length));
  for (const source of sources) {
    const line = sourceMeta(source);
    assert.ok(!line.trimEnd().endsWith("·") && !line.includes("· ·") && !line.includes("null"), line);
    assert.equal(line, [source.id, source.publisher, source.form, source.date].filter((p) => p).join(" · "));
  }
  assert.equal(sourceMeta({ ...undated[0], form: "" }), `${undated[0].id} · ${undated[0].publisher}`);
});

test("the uses' basis is followed by the uses' own source line, with its page", () => {
  assert.deepEqual(usesSources(fixture()), ["Mineral Commodity Summaries 2026: Aluminum, page 1"]);
});

test("the lead reads its share, its backing line and its three steps", () => {
  const d = demandView(fixture());
  assert.equal(d.lead.share.text, `${fixture().records["r.mcs-al.us.end-use.transportation"].number}%`);
  assert.equal(d.lead.backing, "Backed by JRC (page 13), Alcoa, 10-K for 2025 (page 15) and DOE (page 18).");
  assert.deepEqual(d.lead.steps.map((s) => s.passages.length), [2, 1, 3]);
  assert.equal(d.lead.steps[0].passages[1].label, "A producer’s own description");
});
test("plates follow USGS's order and Machinery names no substitute", () => {
  const d = demandView(fixture());
  assert.deepEqual(d.plates.map((p) => p.use), ["Packaging", "Building", "Electrical", "Consumer durables", "Machinery"]);
  assert.equal(d.plates[4].substitutes.length, 0);
  assert.equal(d.plates[4].closed, fixture().page.demand.closed_none);
});
test("a withheld share shows its reason and no figure anywhere in the view", () => {
  const view = withholding(fixture(), "r.mcs-al.us.end-use.transportation");
  const d = demandView(view);
  assert.equal(d.lead.share.text, null);
  assert.ok(d.lead.share.reasons.length > 0);
  assert.doesNotMatch(JSON.stringify(d), /36\s*%/);
});
test("a withheld backing record drops the backing line and marks its step", () => {
  const d = demandView(withholding(fixture(), "r.doe.use.transport-fuel-economy"));
  assert.equal(d.lead.backing, null);
  assert.deepEqual(d.lead.steps.map((s) => s.unchecked), [false, true, false]);
  assert.equal(d.lead.steps[0].passages[0].quote !== null, true);
});
test("the only percentages the block can show are the seven printed shares", () => {
  const found = JSON.stringify(demandView(fixture())).match(/\d+(?:\.\d+)?%/g) ?? [];
  const printed = fixture().page.uses.records.map((id: string) => `${fixture().records[id].number}%`);
  assert.ok(found.length > 0);
  assert.deepEqual(found.filter((p) => !printed.includes(p)), []);
});
