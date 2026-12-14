import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import { test } from "node:test";
import { DRAWING_ALT, DRAWING_IDS, GOLD_PARTS, type DrawingId } from "../src/demandDrawings.ts";

const dir = new URL("../src/assets/demand/", import.meta.url);
const svg = (id: string): string => readFileSync(new URL(`${id}.svg`, dir), "utf8");
const outsideDefs = (text: string): string => text.replace(/<defs>[\s\S]*?<\/defs>/, "");
const GOLD = /(?:fill|stroke)="(?:#dcc07a|#84661b|url\(#g\))"/;

test("the ids match the files", () => {
  assert.deepEqual([...DRAWING_IDS], ["ev-cutaway", "crate", "cu-networks", "cu-solar", "cu-wind"]);
  for (const id of DRAWING_IDS) {
    assert.ok(existsSync(new URL(`${id}.svg`, dir)), id);
    assert.ok(DRAWING_ALT[id] && GOLD_PARTS[id], id);
  }
});

test("no drawing carries text or a digit", () => {
  for (const id of DRAWING_IDS) {
    const text = svg(id);
    assert.ok(!/<text|<tspan|<style|<script|foreignObject|<image/i.test(text), id);
    const nodes = text.replace(/<[^>]*>/g, "");
    assert.ok(!/\d/.test(nodes), `${id}: a digit in a text node`);
  }
});

test("gold only on named parts", () => {
  for (const id of DRAWING_IDS) {
    const parts = new Set<string>();
    for (const tag of outsideDefs(svg(id)).match(/<[a-z][^>]*>/g) ?? []) {
      if (!GOLD.test(tag)) continue;
      const part = /data-part="([^"]+)"/.exec(tag)?.[1];
      assert.ok(part, `${id}: a gold element without data-part: ${tag}`);
      parts.add(part);
    }
    assert.deepEqual([...parts].sort(), [...GOLD_PARTS[id as DrawingId]].sort(), id);
  }
  assert.deepEqual([...GOLD_PARTS["ev-cutaway"]], ["motor-windings", "cable-core"]);
});

test("the battery is not gold", () => {
  const tags = svg("ev-cutaway").match(/<[a-z][^>]*data-part="battery"[^>]*>/g) ?? [];
  assert.equal(tags.length, 1);
  assert.ok(!GOLD.test(tags[0]));
  assert.ok(!/#dcc07a|#84661b|url\(#g\)/.test(tags[0]));
});

test("every alt text begins General illustration", () => {
  for (const id of DRAWING_IDS) assert.ok(DRAWING_ALT[id].startsWith("General illustration"), id);
});

test("each magnified circle holds one part: the left the motor's windings, the right the cable's core", () => {
  const tags = outsideDefs(svg("ev-cutaway")).match(/<[a-z][^>]*>/g) ?? [];
  const at = (tag: string, name: string) => Number(new RegExp(`\\s${name}="([^"]+)"`).exec(tag)?.[1]);
  const lenses = tags.filter((tag) => tag.startsWith("<circle") && at(tag, "r") === 56)
    .map((tag) => ({ x: at(tag, "cx"), y: at(tag, "cy") })).sort((a, b) => a.x - b.x);
  assert.equal(lenses.length, 2);
  const inside = ({ x, y }: { x: number; y: number }) => tags
    .filter((tag) => GOLD.test(tag) && Math.hypot(at(tag, "cx") - x, at(tag, "cy") - y) < 56)
    .map((tag) => /data-part="([^"]+)"/.exec(tag)?.[1]);
  const [motor, cable] = lenses.map(inside);
  assert.ok(motor.length > 0 && motor.every((part) => part === "motor-windings"), JSON.stringify(motor));
  assert.ok(cable.length > 0 && cable.every((part) => part === "cable-core"), JSON.stringify(cable));
});
