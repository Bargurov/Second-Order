// The Sectors catalogue (src/sectors.ts): one record per destination, each card entering where the top bar's Sectors
// row enters, so the card and the bar never point to different pages.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { SECTIONS } from "../src/routes.ts";
import { SECTORS, sectorCards } from "../src/sectors.ts";

const row = SECTIONS.find((section) => section.id === "sectors")!.items;

test("the catalogue holds Metals, Energy / Fuels and Companies, in that order", () => {
  assert.deepEqual(sectorCards().map((card) => card.name), ["Metals", "Energy / Fuels", "Companies"]);
});

test("each card enters at its item in the Sectors row, Companies included", () => {
  const cards = sectorCards();
  assert.deepEqual(cards.map((card) => card.path), row.map((item) => item.path));
  const companies = row.find((item) => item.label === "Companies")!.path;
  assert.equal(cards.find((card) => card.name === "Companies")!.path, companies);
});

test("every item of the Sectors row has exactly one card, and every card has an item", () => {
  assert.deepEqual(SECTORS.map((sector) => sector.row), row.map((item) => item.label));
  assert.equal(new Set(SECTORS.map((sector) => sector.row)).size, SECTORS.length);
});

test("a card whose item is not in the Sectors row is left out rather than shown without a way in", () => {
  const stray = { row: "Nowhere", name: "Nowhere", line: "A record with no item.", action: "Open it" };
  const cards = sectorCards([...SECTORS, stray]);
  assert.equal(cards.length, SECTORS.length);
  assert.ok(cards.every((card) => card.name !== "Nowhere"));
});

test("each card has a name, one sentence and one action of its own", () => {
  const cards = sectorCards();
  for (const card of cards) {
    assert.ok(card.name.trim() !== "", "name");
    assert.match(card.line, /^[A-Z].*\.$/, `${card.name}: the line is a sentence`);
    assert.doesNotMatch(card.line.slice(0, -1).replace(/\bU\.S\./g, "US"), /[.!?]\s/,
      `${card.name}: the line is one sentence`);
    assert.match(card.action, /^Open /, `${card.name}: the action opens the destination`);
  }
  assert.equal(new Set(cards.map((card) => card.action)).size, cards.length, "actions are told apart by their words");
});

test("the Energy / Fuels card says what the fuels page holds, in the owner's words", () => {
  assert.equal(sectorCards().find((card) => card.name === "Energy / Fuels")!.line,
    "Explore EIA spot prices for crude oil and fuels, refinery activity, and U.S. fuel inventories.");
});

test("copper is reached from Metals: no card enters a copper page", () => {
  for (const card of sectorCards()) assert.doesNotMatch(card.path, /copper/, card.name);
  assert.match(sectorCards()[0].line, /copper/i, "the Metals card says the copper research opens from there");
});

test("no card text holds a phrase of the browser checks' scan", () => {
  const source = readFileSync(new URL("./browser/fuels-check.mjs", import.meta.url), "utf-8");
  const block = source.slice(source.indexOf("const AFFIRMATIVE = [") + "const AFFIRMATIVE = ".length);
  const phrases: RegExp[] = new Function(`return ${block.slice(0, block.indexOf("];") + 1)}`)();
  assert.ok(phrases.length > 10);
  for (const card of sectorCards()) {
    for (const text of [card.name, card.line, card.action]) {
      for (const pattern of phrases) assert.equal(pattern.test(text.toLowerCase()), false, `${pattern} in "${text}"`);
    }
  }
});
