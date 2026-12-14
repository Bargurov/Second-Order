import assert from "node:assert/strict";
import { test } from "node:test";

import { stageGeometry } from "../src/aluminumFigure.ts";

const NOTE = "Cannot be drawn to scale: the rule's source did not verify.";
const parts = (a: string | null, b: string | null, c: string | null) => ({ bauxite: a, alumina: b, aluminum: c });

test("4, 2 and 1 give heights 200, 100 and 50 on one floor", () => {
  const g = stageGeometry(parts("4", "2", "1"));
  assert.equal(g.drawable, true);
  assert.equal(g.note, null);
  assert.deepEqual(g.fills, {
    bauxite: { top: 100, height: 200 },
    alumina: { top: 200, height: 100 },
    aluminum: { top: 250, height: 50 },
  });
});

test("the proportion holds for 8, 4 and 2", () => {
  const g = stageGeometry(parts("8", "4", "2"));
  assert.deepEqual(g.fills!.bauxite, { top: 100, height: 200 });
  assert.deepEqual(g.fills!.alumina, { top: 200, height: 100 });
  assert.deepEqual(g.fills!.aluminum, { top: 250, height: 50 });
});

test("a withheld part leaves outlines and the note", () => {
  const g = stageGeometry(parts("4", null, "1"));
  assert.equal(g.drawable, false);
  assert.equal(g.fills, null);
  assert.equal(g.note, NOTE);
});

test("a zero or non-numeric part is not drawable", () => {
  for (const bad of ["0", "abc", "", "-2"]) {
    const g = stageGeometry(parts("4", bad, "1"));
    assert.equal(g.drawable, false, bad);
    assert.equal(g.fills, null);
    assert.equal(g.note, NOTE);
  }
});

test("the measure unit is the smallest part's height, and null when not drawable", () => {
  assert.equal(stageGeometry(parts("4", "2", "1")).unit, 50);
  assert.equal(stageGeometry(parts("8", "4", "2")).unit, 50);
  assert.equal(stageGeometry(parts("4", null, "1")).unit, null);
  assert.equal(stageGeometry(parts("4", "0", "1")).unit, null);
});
