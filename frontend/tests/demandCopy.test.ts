// The demand block's words (demandCopy.ts): each builder against the exact strings of the spec (2026-11-24, sections 3
// to 5, with round two) for Stated Policies 2030, and the kt grouping.
import assert from "node:assert/strict";
import { test } from "node:test";
import {
  arrowLine, BLOCK_TEASER, caption, enlarged, fill, formula, INTRO, kindLine, kt, lowerHead, MARKS, MOVES, noRise, num,
  partsLine, signed, standing, summaryPart, summaryShare, underLower, underUpper, withheldLine,
} from "../src/demandCopy.ts";

test("enlarged", () => assert.equal(enlarged("8.7"), "The rise, enlarged 8.7 times"));
test("underUpper", () => assert.equal(underUpper("Electric vehicles", "794", "2.9"),
  "Electric vehicles: 794 kt, 2.9% of all copper demand in 2025"));
test("underLower", () => assert.equal(underLower("Electric vehicles", "+969", "27.0"),
  "Electric vehicles: +969 kt, 27.0% of the projected rise"));
test("lowerHead", () => assert.equal(lowerHead("+3,595", "2030", "Stated Policies scenario"),
  "Only the projected rise · +3,595 kt · 2025 → 2030 · Stated Policies scenario"));
test("noRise", () => assert.equal(noRise("2030"),
  "The total does not rise between 2025 and 2030 in this scenario, so no part of a rise is shown."));
test("kindLine", () => assert.equal(kindLine("Stated Policies scenario"),
  "IEA projection, Stated Policies scenario. Not an observation."));
test("summaryShare", () => assert.equal(summaryShare("2.9", "794", "27,775"),
  "2.9% of all copper demand in 2025 · 794 of 27,775 kt"));
test("summaryPart", () => assert.equal(summaryPart("27.0", "+969", "+3,595", "2030", "Stated Policies scenario"),
  "27.0% of the projected rise, 2025 → 2030, Stated Policies scenario · +969 of +3,595 kt"));
test("kt groups thousands and keeps the stored decimals", () => {
  assert.equal(kt("27775"), "27,775");
  assert.equal(kt("57.8"), "57.8");
  assert.equal(kt("3595"), "3,595");
  assert.equal(kt("0.00585"), "0.00585");
  assert.equal(kt("1234567.25"), "1,234,567.25");
  assert.equal(kt("-4584"), "-4,584");
});

test("signed: a plus for a rise, a minus sign for a fall, none for zero", () => {
  assert.equal(signed("969"), "+969");
  assert.equal(signed("3595"), "+3,595");
  assert.equal(signed("-102.5"), "−102.5");
  assert.equal(signed("0"), "0");
});
test("num: a shown percentage with a minus sign; under 0.1 as it is", () => {
  assert.equal(num("-5.2"), "−5.2");
  assert.equal(num("27.0"), "27.0");
  assert.equal(num("under 0.1"), "under 0.1");
});
test("arrowLine: the engine's arrow and the use in lower case", () => {
  assert.equal(arrowLine("up", "Electric vehicles"), "▲ electric vehicles (IEA projection)");
  assert.equal(arrowLine("down", "Wind"), "▼ wind (IEA projection)");
  assert.equal(arrowLine("mixed", "Solar PV"), "◆ solar PV (IEA projection)");
});
test("formula: the enlargement, computed, for the chosen column", () => {
  assert.equal(formula("27,775", "3,595", "8.7"),
    "The lower bar enlarges the rise = (27,775 + 3,595) ÷ 3,595 = 8.7 times · a drawing scale, not a finding");
});
test("fill: the Other uses placeholders (ruling R7)", () => {
  assert.equal(fill("{share}% of all copper demand in 2025 sits in one row the IEA calls Other uses.", { share: "71.2" }),
    "71.2% of all copper demand in 2025 sits in one row the IEA calls Other uses.");
  assert.equal(fill("“Total energy technologies”, {subtotal} kt, then “Other uses”, {other} kt; the total, {total} kt.",
    { subtotal: "8,003", other: "19,772", total: "27,775" }),
    "“Total energy technologies”, 8,003 kt, then “Other uses”, 19,772 kt; the total, 27,775 kt.");
});
test("caption: spec 5's caption, the rows' excess for 2025 and the chosen column", () => {
  assert.equal(caption("41.8", 1, "70.0", 1, "2030", "Stated Policies scenario"),
    "The drawings show where copper sits in each technology, in general. They are not drawn to scale, and the IEA’s "
    + "sheet does not say which parts its rows count. The rows add to 41.8 kt more than the printed total in 2025 and "
    + "70.0 kt more in 2030 (Stated Policies scenario); nothing is rescaled. No past change can be shown: the sheet "
    + "holds one year outside its scenario columns.");
  assert.match(caption("41.8", 1, "-24.3", -1, "2040", "Current Policies scenario"),
    /41\.8 kt more than the printed total in 2025 and 24\.3 kt less in 2040 \(Current Policies scenario\);/);
  assert.match(caption("0.0", 0, "0.0", 0, "2030", "Stated Policies scenario"),
    /add to exactly the printed total in 2025 and in 2030 \(Stated Policies scenario\);/);
});
test("caption: an excess shown as under 0.1 says more or less by the sign of the stored figures", () => {
  assert.match(caption("41.8", 1, "under 0.1", -1, "2030", "Stated Policies scenario"),
    /41\.8 kt more than the printed total in 2025 and under 0\.1 kt less in 2030 \(Stated Policies scenario\);/);
  assert.match(caption("41.8", 1, "under 0.1", 1, "2030", "Stated Policies scenario"),
    /and under 0\.1 kt more in 2030 \(Stated Policies scenario\);/);
  assert.match(caption("under 0.1", -1, "0.0", 0, "2030", "Stated Policies scenario"),
    /add to under 0\.1 kt less than the printed total in 2025 and exactly the printed total in 2030 /);
});
test("standing: each arrow's line is true of every scenario and year the sheet prints", () => {
  assert.equal(standing("up", "794"), "Above 794 kt in every scenario and year the sheet prints.");
  assert.equal(standing("down", "794"), "Below 794 kt in every scenario and year the sheet prints.");
  assert.equal(standing("mixed", "19,772"),
    "Not above 19,772 kt in every scenario and year the sheet prints, nor below it in every one.");
});
test("partsLine: a column whose total does not rise names no part, and no factor is implied", () => {
  assert.equal(partsLine("2030", [{ scenario: "Current Policies scenario", part: "27.5" },
    { scenario: "Stated Policies scenario", part: null }, { scenario: "High Demand scenario", part: "29.2" }]),
  "Its part of the rise to 2030 is 27.5% (Current Policies), no part (Stated Policies: the total does not rise) and "
    + "29.2% (High Demand).");
});
test("the opened plate's marks say only what the sources and the sentence support, each line on its own", () => {
  const lines = MARKS.map((mark) => `${mark.before}${mark.strong ?? ""}${mark.after ?? ""}`);
  assert.equal(lines[0], "Gold: the motor’s windings and the cable’s core, where the sentence places copper. Both are a "
    + "general illustration, the assistant’s reading; no retained source says which parts of a car hold copper, or "
    + "draws them.");
  assert.equal(MARKS[0].strong, "general illustration");
  assert.ok(lines[2].startsWith("Not drawn: a charger; the IEA’s sheet does not say whether its row counts charging."));
  assert.ok(lines.every((line) => !/as above|step 2/.test(line)));
});
test("the head's words: the intro allows a use with no reason, the selects move projected figures only", () => {
  assert.match(INTRO, /^Each main use is drawn with one sentence on why it takes copper, where a retained source backs one, /);
  assert.equal(MOVES, "These change the projected figures only; the 2025 numbers stay the same.");
  assert.equal(BLOCK_TEASER, "IEA · Critical Minerals Dataset 2026, sheet 1 · reasons backed by retained filings");
});
test("withheldLine: copper's withheld demand part says why; nothing for an available part or another metal", () => {
  const problem = "The demand notes cannot be read, so the demand block is not shown";
  assert.equal(withheldLine("copper", { state: "withheld", problem }), `What drives demand is not shown: ${problem}`);
  assert.equal(withheldLine("copper", { state: "available", problem: null }), null);
  assert.equal(withheldLine("lithium", { state: "withheld", problem }), null);
});
test("no circled digit in any word", async () => {
  const copy = await import("../src/demandCopy.ts");
  const words = Object.values(copy).filter((value) => typeof value === "string").join(" ");
  assert.ok(!/[\u2460\u2461]/.test(words));
});
