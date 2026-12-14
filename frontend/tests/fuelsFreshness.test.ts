// The fuels page's freshness line and stale-data notice (fuelsFreshness.ts), against replies captured from the server on
// SYNTHETIC data and fixed page clocks. Display only: nothing here is stored or scored.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { COPY_TEXT, daysSince, freshnessLine, isDue, REFRESH_COMMAND, REFRESH_DUE_DAYS, staleNotice }
  from "../src/fuelsFreshness.ts";

const fixture = (name: string) => JSON.parse(readFileSync(new URL(`./fixtures/${name}`, import.meta.url), "utf-8"));
const at = (iso: string) => new Date(iso);
const RETRIEVED = "2026-11-06T14:00:00+00:00";  // the synthetic world's retrieval

test("the refresh command is the operator's existing command, and a refresh is due after seven days", () => {
  assert.equal(REFRESH_COMMAND, "python -m second_order fuels refresh");
  assert.equal(REFRESH_DUE_DAYS, 7);
});

test("six days after the retrieval the prices are not due for a refresh", () => {
  const days = daysSince(RETRIEVED, at("2026-11-12T23:59:00Z"));
  assert.equal(days, 6);
  assert.equal(isDue(days), false);
});

test("seven days after the retrieval a refresh is due, counted in UTC calendar days", () => {
  const days = daysSince(RETRIEVED, at("2026-11-13T00:01:00Z"));
  assert.equal(days, 7);
  assert.equal(isDue(days), true);
  assert.equal(isDue(12), true);
});

test("a retrieval late on a UTC day is one day old early the next UTC day", () => {
  assert.equal(daysSince("2026-11-06T23:59:00+00:00", at("2026-11-07T00:01:00Z")), 1);
  assert.equal(daysSince("2026-11-06T00:00:00+00:00", at("2026-11-06T23:59:59Z")), 0);
  // An offset timestamp counts by its UTC day: 20:00 in New York on 6 Nov is 01:00 UTC on 7 Nov.
  assert.equal(daysSince("2026-11-06T20:00:00-05:00", at("2026-11-07T12:00:00Z")), 0);
  // Python's isoformat writes microseconds on a real retrieval.
  assert.equal(daysSince("2026-11-06T14:23:45.123456+00:00", at("2026-11-18T12:00:00Z")), 12);
});

test("a retrieval in the future of the page clock (the clock is behind) is 0 days old, never negative", () => {
  assert.equal(daysSince("2026-11-20T10:00:00+00:00", at("2026-11-18T12:00:00Z")), 0);
  assert.equal(isDue(0), false);
});

test("an unreadable timestamp gives no day count and is never due", () => {
  for (const text of ["", "yesterday", "2026-13-45T00:00:00Z", "2026-02-30T00:00:00Z", "2026-11-06",
    "2026-11-06T14:00:00"]) {  // the last has no offset, so its day would depend on the reader's time zone
    assert.equal(daysSince(text, at("2026-11-18T12:00:00Z")), null, text);
  }
  assert.equal(daysSince(null as unknown as string, at("2026-11-18T12:00:00Z")), null);
  assert.equal(isDue(null), false);
});

test("the notice states the refresh day and how long ago, in days, with one day singular", () => {
  const twelve = staleNotice(RETRIEVED, 12);
  assert.equal(`${twelve.head} ${twelve.body}`, "Saved prices: this page shows the figures from the refresh on 6 Nov 2026, "
    + "12 days ago. It never fetches prices itself. To update them, run the refresh command:");
  const one = staleNotice(RETRIEVED, 1);
  assert.equal(`${one.head} ${one.body}`, "Saved prices: this page shows the figures from the refresh on 6 Nov 2026, "
    + "1 day ago. It never fetches prices itself. To update them, run the refresh command:");
});

test("the copy button's words", () => {
  assert.deepEqual(COPY_TEXT, { button: "Copy command", copied: "Copied", manual: "Select the command and copy it" });
});

test("the line gives the prices' observation date and the retrieval day, current within the week and due after it", () => {
  const view = fixture("fuels-view.json");
  const current = freshnessLine(view, at("2026-11-07T12:00:00Z"));
  assert.equal(current?.text, "Prices as of 3 Nov 2026 · retrieved 6 Nov 2026");
  assert.deepEqual(current?.observed, { date: "2026-11-03", text: "3 Nov 2026" });
  assert.deepEqual(current?.retrieved, { at: "2026-11-06T14:00:00.000Z", text: "6 Nov 2026" });
  assert.equal(current?.state, "current");
  assert.equal(current?.days, 1);
  const due = freshnessLine(view, at("2026-11-18T12:00:00Z"));
  assert.equal(due?.text, "Prices as of 3 Nov 2026 · retrieved 6 Nov 2026");
  assert.equal(due?.state, "due");
  assert.equal(due?.days, 12);
});

test("without an observation date the line says the prices are withheld on a verified snapshot, else missing", () => {
  const withheld = fixture("fuels-view-behind-diesel.json");
  assert.equal(withheld.snapshot.state, "verified");
  assert.equal(withheld.barrel.date, null);
  const line = freshnessLine(withheld, at("2026-11-07T12:00:00Z"));
  assert.equal(line?.text, "Prices withheld · retrieved 6 Nov 2026");
  assert.equal(line?.observed, null);
  const changed = { ...withheld, snapshot: { ...withheld.snapshot, state: "changed" } };
  assert.equal(freshnessLine(changed, at("2026-11-07T12:00:00Z"))?.text, "Prices missing · retrieved 6 Nov 2026");
});

test("no line when no snapshot is held, or when its retrieval time cannot be read", () => {
  const missing = fixture("fuels-view-missing.json");
  assert.equal(missing.snapshot.retrieved_at, null);
  assert.equal(freshnessLine(missing, at("2026-11-18T12:00:00Z")), null);
  const view = fixture("fuels-view.json");
  const garbled = { ...view, snapshot: { ...view.snapshot, retrieved_at: "not a time" } };
  assert.equal(freshnessLine(garbled, at("2026-11-18T12:00:00Z")), null);
});
