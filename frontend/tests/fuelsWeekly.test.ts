// The weekly figures' reader (fuelsWeekly.ts) against replies captured from the server on SYNTHETIC data, and its
// wording (fuelsWeeklyText.ts). Every refusal names its place; no test reads a real value.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { sparklinePath } from "../src/fuelsBarrel.ts";
import {
  FUELS_WEEKLY_VIEW_VERSION, isFriday, referenceWeeks, retrievedDay, weeklyLineBreaks, weeklyLinePath, weeklyRefusal,
} from "../src/fuelsWeekly.ts";
import * as text from "../src/fuelsWeeklyText.ts";
import { changeText, DATES_TEXT, datesParts, KIND_LINE, KIND_TEXT, positionText, RANGE_NOTE, stockWord } from "../src/fuelsWeeklyText.ts";

const fixture = (name: string) => JSON.parse(readFileSync(new URL(`./fixtures/${name}`, import.meta.url), "utf-8"));
const series = (body: any, role: string) => body.series.find((s: any) => s.role === role);
const refusal = (change: (body: any) => void, name = "fuels-weekly.json") => {
  const body = fixture(name);
  change(body);
  return weeklyRefusal(body);
};
const refusedAt = (found: string | null, place: string) => {
  assert.notEqual(found, null, `expected a refusal at ${place}`);
  assert.ok((found as string).includes(place), `${found} should name ${place}`);
};

test("the positive fixture is accepted", () => {
  assert.equal(weeklyRefusal(fixture("fuels-weekly.json")), null);
  assert.equal(FUELS_WEEKLY_VIEW_VERSION, "fuels-weekly-view-0.3");
});

test("every captured reply is accepted", () => {
  for (const name of ["fuels-weekly.json", "fuels-weekly-missing.json", "fuels-weekly-null.json",
    "fuels-weekly-gap.json", "fuels-weekly-capacity.json", "fuels-weekly-behind.json", "fuels-weekly-refused.json",
    "fuels-weekly-late.json", "fuels-weekly-late-capacity.json", "fuels-weekly-series.json",
    "fuels-weekly-history.json"]) {
    assert.equal(weeklyRefusal(fixture(name)), null, name);
  }
});

test("a change that is not latest minus previous is refused", () => {
  refusedAt(refusal((b) => { series(b, "gross_inputs").change.value = "999"; }), "gross_inputs.change");
});

test("weeks not seven days apart are refused", () => {
  refusedAt(refusal((b) => { series(b, "gross_inputs").previous.week = "2026-10-23"; }), "gross_inputs.previous.week");
});

test("a week that is not a Friday is refused", () => {
  refusedAt(refusal((b) => { series(b, "gross_inputs").latest.week = "2026-11-05"; }), "gross_inputs.latest.week");
});

test("two Thursdays seven days apart are refused", () => {
  const found = refusal((b) => {
    const row = series(b, "gross_inputs");
    row.latest.week = "2026-11-05";
    row.previous.week = "2026-10-29";
    row.history[row.history.length - 1][0] = "2026-11-05";
    row.history[row.history.length - 2][0] = "2026-10-29";
  });
  refusedAt(found, "gross_inputs");
  assert.ok((found as string).includes("Friday"));
});

test("a frequency that is not weekly is refused", () => {
  refusedAt(refusal((b) => { b.frequency = "daily"; }), "frequency");
});

test("a value written 1,234 is refused", () => {
  refusedAt(refusal((b) => { series(b, "gross_inputs").latest.value = "1,234"; }), "gross_inputs.latest.value");
});

test("a null latest value without a latest_problem is refused", () => {
  refusedAt(refusal((b) => { series(b, "gasoline_stocks").latest_problem = null; }, "fuels-weekly-null.json"),
    "gasoline_stocks.latest_problem");
});

test("a range whose low is not the minimum of its five values is refused", () => {
  refusedAt(refusal((b) => { series(b, "gasoline_stocks").range.low = "1"; }), "gasoline_stocks.range.low");
});

test("a range whose high is not the maximum of its five values is refused", () => {
  refusedAt(refusal((b) => { series(b, "distillate_stocks").range.high = "999999"; }), "distillate_stocks.range.high");
});

test("a position inconsistent with low and high is refused", () => {
  refusedAt(refusal((b) => { series(b, "gasoline_stocks").range.position = "below"; }), "gasoline_stocks.range.position");
});

test("range weeks that differ from the reference weeks are refused", () => {
  refusedAt(refusal((b) => { series(b, "gasoline_stocks").range.weeks[0].week = "2025-11-14"; }),
    "gasoline_stocks.range.weeks");
});

test("a capacity note inconsistent with capacity's values is refused", () => {
  refusedAt(refusal((b) => { series(b, "utilization").capacity.weeks[0].value = "17000"; }), "utilization.capacity.weeks[0]");
});

const LATE = "fuels-weekly-late.json";            // utilization ends 5 September 2025, capacity 6 November 2026
const LATE_GAP = "fuels-weekly-late-capacity.json"; // the same, and capacity holds no row for 29 August 2025
const UNAVAILABLE = "The capacity comparison is not available: ";

test("utilization a year behind capacity is read: behind, its capacity weeks before capacity's 52-week history", () => {
  const body = fixture(LATE);
  assert.equal(weeklyRefusal(body), null);
  const util = series(body, "utilization");
  assert.equal(util.latest.week, "2025-09-05");
  assert.deepEqual(util.behind, { days: 437 });
  assert.deepEqual(util.capacity.weeks.map((item: any) => [item.week, item.held]), [["2025-08-29", true], ["2025-09-05", true]]);
  assert.ok(series(body, "capacity").history[0][0] > "2025-09-05");
});

test("a capacity week not held before capacity's 52 weeks is read, and its reason and date must be exact", () => {
  const body = fixture(LATE_GAP);
  assert.equal(weeklyRefusal(body), null);
  assert.equal(series(body, "utilization").capacity.problem, `${UNAVAILABLE}No figure is held for the week ending 29 August 2025.`);
  const problem = (text: string) => refusal((b) => { series(b, "utilization").capacity.problem = text; }, LATE_GAP);
  refusedAt(problem(`${UNAVAILABLE}No figure is held for the week ending 5 September 2025.`), "utilization.capacity.problem");
  refusedAt(problem(`${UNAVAILABLE}EIA gave no value for the week ending 29 August 2025.`), "utilization.capacity.problem");
});

test("a value served for a capacity week that is not held is refused", () => {
  refusedAt(refusal((b) => { series(b, "utilization").capacity.weeks[0].value = "18000"; }, LATE_GAP),
    "utilization.capacity.weeks[0].value");
});

test("a capacity week that is not one of utilization's two weeks is refused", () => {
  refusedAt(refusal((b) => { series(b, "utilization").capacity.weeks[0].week = "2026-10-23"; }),
    "utilization.capacity.weeks[0].week");
});

test("a capacity week inside capacity's history served as not held is refused", () => {
  refusedAt(refusal((b) => {
    const note = series(b, "utilization").capacity;
    note.weeks[0] = { week: note.weeks[0].week, held: false, value: null };
    note.state = "unavailable";
    note.problem = `${UNAVAILABLE}No figure is held for the week ending 30 October 2026.`;
  }), "utilization.capacity.weeks[0]");
});

test("capacity weeks before capacity's history are read on their own: the note must follow its two observations", () => {
  const changed = (change: string) => refusal((b) => {
    const note = series(b, "utilization").capacity;
    note.weeks[1].value = String(Number(note.weeks[0].value) + 50);
    note.state = "changed";
    note.change = change;
  }, LATE);
  assert.equal(changed("50"), null);
  refusedAt(changed("40"), "utilization.capacity.change");
});

test("a capacity week held although the capacity series is not verified is refused", () => {
  const unverified = (b: any) => Object.assign(series(b, "capacity"), { state: "refused", problem: "SYNTHETIC refusal.",
    latest: null, previous: null, change: null, behind: null, range: null, capacity: null, latest_problem: null,
    change_problem: null, history: [] });
  refusedAt(refusal(unverified), "utilization.capacity.weeks[0].held");
  assert.equal(refusal((b) => {
    unverified(b);
    const note = series(b, "utilization").capacity;
    note.weeks = note.weeks.map((item: any) => ({ week: item.week, held: false, value: null }));
    Object.assign(note, { state: "unavailable", change: null,
      problem: `${UNAVAILABLE}No figure is held for the week ending 30 October 2026.` });
  }), null);
});

test("a capacity week after capacity's latest week served as held is refused", () => {
  refusedAt(refusal((b) => {
    const capacity = series(b, "capacity");
    capacity.history.pop();
    const [[w0, v0], [w1, v1]] = capacity.history.slice(-2);
    Object.assign(capacity, { latest: { week: w1, value: v1 }, previous: { week: w0, value: v0 },
      change: { value: String(Number(v1) - Number(v0)), word: null }, behind: { days: 17 } });
  }), "utilization.capacity.weeks[1].held");
});

test("a capacity note that says unavailable although both weeks are held is refused", () => {
  refusedAt(refusal((b) => {
    const note = series(b, "utilization").capacity;
    note.state = "unavailable";
    note.problem = "The capacity comparison is not available: made up.";
  }), "utilization.capacity.state");
});

test("a capacity note that compares although utilization has no change for the week is refused", () => {
  const bend = (b: any) => {
    const util = series(b, "utilization");
    util.history = util.history.filter(([week]: [string]) => week !== util.previous.week);
    util.previous = null;
    util.change = null;
    util.change_problem = "No figure is held for the week ending 30 October 2026.";
  };
  refusedAt(refusal(bend), "utilization.capacity.state");
  assert.equal(refusal((b) => {
    bend(b);
    const note = series(b, "utilization").capacity;
    note.state = "unavailable";
    note.change = null;
    note.problem = "The capacity comparison is not available: utilization has no change for the week. "
      + "No figure is held for the week ending 30 October 2026.";
  }), null);
});

test("a behind that does not follow retrieved_on is refused", () => {
  refusedAt(refusal((b) => { series(b, "gross_inputs").behind = { days: 20 }; }), "gross_inputs.behind");
  refusedAt(refusal((b) => { series(b, "gross_inputs").behind = null; }, "fuels-weekly-behind.json"),
    "gross_inputs.behind");
  refusedAt(refusal((b) => { series(b, "gross_inputs").snapshot.retrieved_on = "2026-12-01"; }), "gross_inputs.behind");
});

test("a behind that does not follow the row's own file is refused", () => {
  const mixed = "fuels-weekly-series.json";
  refusedAt(refusal((b) => { series(b, "distillate_stocks").behind = { days: 6 }; }, mixed), "distillate_stocks.behind");
  refusedAt(refusal((b) => { series(b, "gasoline_stocks").snapshot.retrieved_on = "2026-11-24"; }, mixed),
    "gasoline_stocks.behind");
});

test("rows read from different files are accepted", () => {
  const body = fixture("fuels-weekly-series.json");
  assert.equal(weeklyRefusal(body), null);
  assert.equal(series(body, "distillate_stocks").snapshot.alone, true);
  assert.equal(series(body, "distillate_stocks").snapshot.retrieved_on, "2026-11-19");
  assert.equal(series(body, "gasoline_stocks").snapshot.retrieved_on, "2026-11-16");
  assert.equal(series(body, "gasoline_stocks").snapshot.alone, false);
});

test("a verified row without its file is refused", () => {
  refusedAt(refusal((b) => { series(b, "gross_inputs").snapshot = null; }), "gross_inputs.snapshot");
});

test("a row file with a bad id, day or alone is refused", () => {
  refusedAt(refusal((b) => { series(b, "gross_inputs").snapshot.id = "x"; }), "gross_inputs.snapshot");
  refusedAt(refusal((b) => { series(b, "gross_inputs").snapshot.retrieved_on = "19 Nov"; }), "gross_inputs.snapshot");
  refusedAt(refusal((b) => { series(b, "gross_inputs").snapshot.alone = "yes"; }), "gross_inputs.snapshot");
  refusedAt(refusal((b) => { series(b, "gross_inputs").snapshot.extra = 1; }), "gross_inputs.snapshot");
  refusedAt(refusal((b) => { series(b, "gross_inputs").snapshot.retrieved_at = ""; }), "gross_inputs.snapshot");
  refusedAt(refusal((b) => { delete series(b, "gross_inputs").snapshot.source; }), "gross_inputs.snapshot");
  refusedAt(refusal((b) => { series(b, "gross_inputs").snapshot.source = "file"; }), "gross_inputs.snapshot");
});

test("a row read from EIA's history file says so", () => {
  const body = fixture("fuels-weekly-history.json");
  assert.equal(weeklyRefusal(body), null);
  assert.equal(series(body, "distillate_stocks").snapshot.source, "history_file");
  assert.equal(series(body, "distillate_stocks").snapshot.alone, true);
  assert.equal(series(body, "gasoline_stocks").snapshot.source, "api");
});

test("a row with a file in a store that is not verified is refused", () => {
  const file = series(fixture("fuels-weekly.json"), "gross_inputs").snapshot;
  refusedAt(refusal((b) => { series(b, "gross_inputs").snapshot = file; }, "fuels-weekly-missing.json"),
    "gross_inputs.snapshot");
});

test("a unit kind that does not match the role is refused", () => {
  refusedAt(refusal((b) => { series(b, "gross_inputs").kind = "stock"; }), "gross_inputs.kind");
});

test("a zero change reads 0 kb with no word, and 0.0 pts for utilization", () => {
  assert.equal(changeText("stock", "0"), "0 kb");
  assert.equal(stockWord(null), "");
  assert.equal(changeText("share", "0.0"), "0.0 pts");
});

test("utilization's change is in percentage points, with a sign", () => {
  assert.equal(changeText("share", "0.8"), "+0.8 pts");
  assert.equal(changeText("share", "-1.2"), "−1.2 pts");
});

test("an input's change is in thousand barrels per day", () => {
  assert.equal(changeText("rate", "145"), "+145 kb/d");
  assert.equal(changeText("rate", "-1250"), "−1,250 kb/d");
});

test("a stock's change is in thousand barrels, a build or a draw by its sign, and no word for zero", () => {
  assert.equal(changeText("stock", "-1250"), "−1,250 kb");
  assert.equal(changeText("stock", "300"), "+300 kb");
  assert.equal(stockWord("build"), "build");
  assert.equal(stockWord("draw"), "draw");
  assert.equal(stockWord(null), "");
});

test("no change text carries the word percent", () => {
  for (const kind of ["share", "rate", "stock"] as const) {
    for (const value of ["0.8", "-1250", "0", "0.0"]) assert.doesNotMatch(changeText(kind, value), /percent/i);
  }
});

test("total motor gasoline's text names finished motor gasoline and blending components, and leaves ethanol out", () => {
  const line = KIND_LINE.gasoline_stocks.toLowerCase();
  assert.match(line, /finished motor gasoline/);
  assert.match(line, /blending components/);
  assert.match(line, /ethanol is not in it/);
});

test("the kind, position and date wording is the approved text", () => {
  assert.equal(KIND_TEXT.share, "Share of operable capacity in use");
  assert.equal(KIND_TEXT.rate, "Average per day over the week");
  assert.equal(KIND_TEXT.stock, "Level at the week's end");
  assert.deepEqual(["below", "within", "above"].map(positionText),
    ["below the range", "within the range", "above the range"]);
  assert.equal(DATES_TEXT, "publication date not known");
  assert.equal(RANGE_NOTE, "computed here from EIA's weekly figures by this project's matching of weeks; "
    + "not a reconstruction of EIA's chart");
});

test("the reference weeks are the nearest Fridays of the same day in the five years before", () => {
  assert.deepEqual(referenceWeeks("2026-11-06").map((w) => w.week),
    ["2025-11-07", "2024-11-08", "2023-11-03", "2022-11-04", "2021-11-05"]);
  assert.equal(isFriday("2026-11-06"), true);
  assert.equal(isFriday("2026-11-05"), false);
});

const fridays = (count: number, from = "2026-09-04") => Array.from({ length: count }, (_, i) => {
  const day = new Date(Date.parse(`${from}T00:00:00Z`) + i * 7 * 86_400_000);
  return day.toISOString().slice(0, 10);
});
const moves = (path: string) => (path.match(/M/g) ?? []).length;

test("eight consecutive Fridays give one line segment", () => {
  const rows: [string, string | null][] = fridays(8).map((day, i) => [day, String(100 + i)]);
  assert.equal(moves(weeklyLinePath(rows, 100, 20)), 1);
});

test("a week with no row gives two line segments and adds no value", () => {
  const rows: [string, string | null][] = [["2026-10-02", "1"], ["2026-10-09", "2"], ["2026-10-23", "4"],
    ["2026-10-30", "5"]];
  assert.equal(moves(weeklyLinePath(rows, 100, 20)), 2);
  const broken = weeklyLineBreaks(rows);
  assert.deepEqual(broken.filter((row) => row[1] !== null), rows);
  assert.ok(broken.some((row) => row[1] === null && row[0] === "2026-10-16"));
});

test("a week with a null value gives two line segments", () => {
  const rows: [string, string | null][] = [["2026-10-02", "1"], ["2026-10-09", "2"], ["2026-10-16", null],
    ["2026-10-23", "4"], ["2026-10-30", "5"]];
  assert.equal(moves(weeklyLinePath(rows, 100, 20)), 2);
});

test("the price sparkline still gives one segment across a missing week", () => {
  const rows: [string, string | null][] = [["2026-10-02", "1"], ["2026-10-09", "2"], ["2026-10-23", "4"],
    ["2026-10-30", "5"]];
  assert.equal(moves(sparklinePath(rows, 100, 20)), 1);
});

test("no exported text holds a phrase of the browser check's scan or a bare diesel", () => {
  const source = readFileSync(new URL("./browser/fuels-check.mjs", import.meta.url), "utf-8");
  const block = source.slice(source.indexOf("const AFFIRMATIVE = [") + "const AFFIRMATIVE = ".length);
  const phrases: RegExp[] = new Function(`return ${block.slice(0, block.indexOf("];") + 1)}`)();
  assert.ok(phrases.length > 10);
  const strings: string[] = [];
  const collect = (value: unknown) => {
    if (typeof value === "string") strings.push(value);
    else if (value && typeof value === "object") Object.values(value).forEach(collect);
  };
  Object.values(text).forEach((value) => { if (typeof value !== "function") collect(value); });
  assert.ok(strings.length >= 5);
  for (const line of strings) {
    for (const pattern of phrases) assert.equal(pattern.test(line.toLowerCase()), false, `${pattern} in "${line}"`);
    assert.equal(/diesel(?! fuels and fuel oils)/i.test(line), false, `bare diesel in "${line}"`);
  }
});

test("the dates line: the week part only with a week, the publication text and the retrieval day always", () => {
  assert.deepEqual(datesParts("2026-11-06", "2026-11-16"),
    { week: "Fri 6 Nov 2026", dates: DATES_TEXT, retrieved: "16 Nov 2026" });
  assert.deepEqual(datesParts(null, "2026-11-16"), { week: null, dates: DATES_TEXT, retrieved: "16 Nov 2026" });
  assert.equal(datesParts(null, null).retrieved, "");
  assert.equal(datesParts(null, null).dates, DATES_TEXT);
});

test("the dates line's day is the one most verified rows share", () => {
  const positive = fixture("fuels-weekly.json");
  assert.equal(retrievedDay(positive), positive.snapshot.retrieved_on);
  assert.equal(retrievedDay(fixture("fuels-weekly-series.json")), "2026-11-16");
  assert.equal(retrievedDay(fixture("fuels-weekly-missing.json")), null);
  const file = (day: string) => ({ id: "a".repeat(64), retrieved_at: `${day}T15:00:00+00:00`, retrieved_on: day,
    alone: false, source: "api" });
  const tie: any = { snapshot: { retrieved_on: "2026-11-01" }, series: [
    { state: "verified", snapshot: file("2026-11-16") }, { state: "verified", snapshot: file("2026-11-19") },
    { state: "refused", snapshot: file("2026-11-01") }, { state: "refused", snapshot: file("2026-11-01") }] };
  assert.equal(retrievedDay(tie), "2026-11-19");
  tie.series = tie.series.filter((row: any) => row.state !== "verified");
  assert.equal(retrievedDay(tie), "2026-11-01");
});

test("a tile from another day says so, and alone says on its own", () => {
  const mixed = fixture("fuels-weekly-series.json");
  const day = retrievedDay(mixed);
  const distillate = series(mixed, "distillate_stocks");
  assert.equal(text.tileRetrieved(distillate, day), "Retrieved 19 Nov 2026, on its own.");
  assert.equal(text.tileRetrieved({ ...distillate, snapshot: { ...distillate.snapshot, alone: false } }, day),
    "Retrieved 19 Nov 2026.");
  assert.equal(text.tileRetrieved(series(mixed, "gasoline_stocks"), day), null);
  assert.equal(text.tileRetrieved({ ...distillate, snapshot: null }, day), null);
  assert.equal(text.ON_ITS_OWN, "on its own");
});

test("a tile from EIA's history file always says so, on the dates line's day too", () => {
  const body = fixture("fuels-weekly-history.json");
  const distillate = series(body, "distillate_stocks");
  const line = "Retrieved 19 Nov 2026 from EIA's history file, on its own.";
  assert.equal(text.tileRetrieved(distillate, retrievedDay(body)), line);
  assert.equal(text.tileRetrieved(distillate, "2026-11-19"), line);
  assert.equal(text.FROM_HISTORY_FILE, "from EIA's history file");
});
