import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import { test } from "node:test";
import { DRAWING_ALT } from "../src/demandDrawings.ts";
import { AL_DRAWING_ALT, AL_DRAWING_IDS, AL_RULED_PARTS } from "../src/aluminumDrawings.ts";

const dir = new URL("../src/assets/demand/", import.meta.url);
const svg = (id: string): string => readFileSync(new URL(`${id}.svg`, dir), "utf8");

test("the ids match the files and every id has an alt and parts", () => {
  assert.deepEqual([...AL_DRAWING_IDS], ["al-transport", "al-can", "al-building", "al-power-line", "al-durables", "al-machinery", "crate"]);
  for (const id of AL_DRAWING_IDS) {
    assert.ok(existsSync(new URL(`${id}.svg`, dir)), id);
    assert.ok(AL_DRAWING_ALT[id] && AL_RULED_PARTS[id], id);
  }
});

test("no drawing carries text or a digit between tags", () => {
  for (const id of AL_DRAWING_IDS) {
    const text = svg(id);
    assert.ok(!/<text|<tspan|<style|<script|foreignObject|<image/i.test(text), id);
    assert.ok(!/\d/.test(text.replace(/<[^>]*>/g, "")), `${id}: a digit between tags`);
  }
});

test("the data-part values equal the ruled parts", () => {
  for (const id of AL_DRAWING_IDS) {
    const parts = new Set([...svg(id).matchAll(/data-part="([^"]+)"/g)].map((m) => m[1]));
    assert.deepEqual([...parts].sort(), [...AL_RULED_PARTS[id]].sort(), id);
  }
  assert.deepEqual(AL_RULED_PARTS["al-transport"], ["body", "chassis", "fuselage", "wings"]);
  assert.deepEqual(AL_RULED_PARTS["al-can"], ["can"]);
  assert.deepEqual(AL_RULED_PARTS["al-building"], ["window-frames"]);
  assert.deepEqual(AL_RULED_PARTS["al-power-line"], ["conductor"]);
  assert.deepEqual(AL_RULED_PARTS["al-durables"], ["tube"]);
});

test("every ruled element carries a data-part or sits in a g with one", () => {
  for (const id of AL_DRAWING_IDS) {
    const body = svg(id).replace(/<defs>[\s\S]*?<\/defs>/, "");
    const open: boolean[] = [];
    for (const tag of body.match(/<\/?[a-z][^>]*>/g) ?? []) {
      if (tag.startsWith("</")) { open.pop(); continue; }
      const self = tag.endsWith("/>");
      const has = /data-part="/.test(tag);
      if (/fill="url\(#m\)"/.test(tag)) assert.ok(has || open.some(Boolean), `${id}: unmarked ruled element ${tag}`);
      if (!self) open.push(has);
    }
  }
});

// The approved board's alt texts (aluminum-demand-2026-12-02/boards/phone-closed.html), verbatim.
const BOARD_ALT: Record<string, string> = {
  "al-transport": "General illustration, not to scale: a car whose body, doors and chassis are ruled as aluminium, and an aircraft whose fuselage and wings are ruled; wheels, glass and lamps are not marked.",
  "al-can": "General illustration: two ruled cans, with a loop from one to the other.",
  "al-building": "General illustration: a building whose window frames are ruled; which parts hold aluminium is the assistant's reading.",
  "al-power-line": "General illustration: an overhead line between two towers, its conductor cut through with ruled strands.",
  "al-durables": "General illustration: a refrigerator and, magnified, a ruled cooling tube; that such tube counts as a consumer durable is the assistant's reading.",
  "al-machinery": "General illustration: a machine on its bed; no part is ruled, since no retained source names one.",
  crate: "General illustration: a closed crate with a blank tag; nothing is drawn inside it.",
};

test("every alt text is the approved board's, verbatim; machinery says no part is ruled", () => {
  assert.deepEqual(Object.keys(AL_DRAWING_ALT), [...AL_DRAWING_IDS]);
  for (const id of AL_DRAWING_IDS) assert.equal(AL_DRAWING_ALT[id], BOARD_ALT[id], id);
  assert.deepEqual(AL_RULED_PARTS["al-machinery"], []);
  assert.ok(!/url\(#m\)/.test(svg("al-machinery")));
});

test("the crate's alt is aluminium's own: copper's speaks of a sheet aluminium has none of", () => {
  assert.notEqual(AL_DRAWING_ALT.crate, DRAWING_ALT.crate);
  assert.doesNotMatch(AL_DRAWING_ALT.crate, /sheet/);
});

test("the lead drawing is 640 x 350 and the others 320 x 160", () => {
  for (const id of AL_DRAWING_IDS) {
    const want = id === "al-transport" ? "0 0 640 350" : "0 0 320 160";
    assert.equal(/viewBox="([^"]+)"/.exec(svg(id))?.[1], want, id);
  }
});
