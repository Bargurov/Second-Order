// The Fuels page opened from a manual event: the events part as the reader accepts it, the mark each tile takes from
// the version the address names, and the bar back to that version. Replies are captured from the server (SYNTHETIC).
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { fuelsRefusal } from "../src/fuels.ts";
import { formatDay } from "../src/format.ts";
import { citedBy, citedMark, eventBar, eventLink, eventListing, markFor } from "../src/fuelsEvent.ts";
import { eventHref } from "../src/manualEventReturn.ts";

const fixture = (name: string) => JSON.parse(readFileSync(new URL(`./fixtures/${name}`, import.meta.url), "utf-8"));
const page = fixture("fuels-view-event.json");
const events = page.events;
const ID = events.items[0].id;
const [V1, V2] = events.items[0].cited_by_version;
const DIESEL = V1.cites[0];
const NEWER = V2.cites[0]; // the same series, at the newer snapshot, the observation the page shows
const WEEKLY = V2.cites.find((c: any) => c.series === "WDISTUS1");

test("the captured page with an event passes the reader; a malformed item is refused", () => {
  assert.equal(fuelsRefusal(page), null);
  assert.equal(events.state, "connected");
  for (const change of [(e: any) => { e.items[0].version = 3; }, (e: any) => { e.items[0].cites = "x"; },
    (e: any) => { e.items = []; }, (e: any) => { e.state = "other"; }, (e: any) => { e.items[0].path = ""; }]) {
    const body = fixture("fuels-view-event.json");
    change(body.events);
    assert.notEqual(fuelsRefusal(body), null);
  }
  const none = fixture("fuels-view.json");
  assert.equal(fuelsRefusal(none), null);
  assert.deepEqual([none.events.state, none.events.items], ["not_connected", []]);
  none.events.items = events.items;
  assert.notEqual(fuelsRefusal(none), null);
});

test("citedBy is cited only when series, snapshot and date all equal", () => {
  const cites = V2.cites;
  const day = NEWER.observed;
  assert.deepEqual(citedBy(cites, NEWER.series, NEWER.snapshot, day), { state: "cited", observed: day });
  // A later snapshot that shows a later date: the version cites the earlier observation.
  assert.deepEqual(citedBy(cites, NEWER.series, "f".repeat(64), "2026-11-18"), { state: "other", observed: day });
  // The same snapshot at another date, and another snapshot on the same date, are not the cited observation; the
  // second is the cited date in another snapshot.
  assert.equal(citedBy(cites, NEWER.series, NEWER.snapshot, "2026-11-18").state, "other");
  assert.deepEqual(citedBy(cites, NEWER.series, "f".repeat(64), day), { state: "same_date", observed: day });
  assert.deepEqual(citedBy(cites, "RWTC", NEWER.snapshot, day), { state: "none", observed: null });
  assert.deepEqual(citedBy([], NEWER.series, NEWER.snapshot, day), { state: "none", observed: null });
});

test("the marks follow the version in the address, and an unknown id or version gives none", () => {
  const shown = { diesel: [NEWER.series, NEWER.snapshot, NEWER.observed], weekly: [WEEKLY.series, WEEKLY.snapshot, WEEKLY.observed] } as const;
  const v2 = eventLink(events, ID, "2")!;
  assert.deepEqual(markFor(v2, ...shown.diesel), { state: "cited", version: 2, observed: NEWER.observed });
  assert.deepEqual(markFor(v2, ...shown.weekly), { state: "cited", version: 2, observed: WEEKLY.observed });
  // Version 1 cites the older snapshot: the newer observation shown is not what it cites; the weekly tile has no mark.
  const v1 = eventLink(events, ID, "1")!;
  assert.deepEqual(markFor(v1, ...shown.diesel), { state: "other", version: 1, observed: DIESEL.observed });
  assert.equal(markFor(v1, ...shown.weekly), null);
  assert.equal(markFor(v1, DIESEL.series, DIESEL.snapshot, DIESEL.observed)?.state, "cited");
  for (const [id, version] of [["no-such-event", "1"], [ID, "3"], [ID, null], [ID, "0"], [ID, "x"], [ID, "1.5"], [null, "1"]] as const) {
    assert.equal(eventLink(events, id, version), null, `${id} ${version}`);
  }
  assert.equal(markFor(null, ...shown.diesel), null);
  assert.equal(eventLink({ state: "not_connected", schema: "fuels-event-0.2", text: "x", items: [] }, ID, "1"), null);
});

test("the bar names the version and returns to it; the mark words are the owner's", () => {
  const bar = eventBar(eventLink(events, ID, "1")!);
  assert.deepEqual(bar, { href: `/events/event/${ID}?version=1`, text: `← Back to the event: ${events.items[0].title} · version 1` });
  assert.equal(bar.href, eventHref(ID, 1));  // the one event address
  assert.equal(eventBar(eventLink(events, ID, "2")!).href, `/events/event/${ID}?version=2`);
  assert.equal(citedMark({ state: "cited", version: 2, observed: "2026-11-11" }), "cited by the event");
  assert.equal(citedMark({ state: "other", version: 1, observed: "2026-11-03" }),
    "Version 1 cites 3 Nov 2026, not the observation shown");
  // The tile shows the very date the version cites, from another snapshot: the mark does not deny the date it shows.
  assert.equal(citedMark({ state: "same_date", version: 2, observed: "2026-11-11" }),
    "Version 2 cites this date in an earlier snapshot");
  const later = { ...eventLink(events, ID, "2")!, cites: [{ ...NEWER, snapshot: "e".repeat(64) }] };
  const mark = markFor(later, NEWER.series, NEWER.snapshot, NEWER.observed)!;
  assert.deepEqual([mark.state, citedMark(mark)], ["same_date", "Version 2 cites this date in an earlier snapshot"]);
  assert.equal(citedMark(markFor(later, NEWER.series, NEWER.snapshot, "2026-11-18")!),
    `Version 2 cites ${formatDay(NEWER.observed)}, not the observation shown`);
});

test("the events part lists the event with its link, latest version and update", () => {
  const listing = eventListing(events);
  assert.equal(listing.length, 1);
  assert.equal(listing[0].href, events.items[0].path);
  assert.equal(listing[0].title, events.items[0].title);
  assert.match(listing[0].meta, /^Manual event · version 2 · Updated 18 Nov 2026 · new observation$/);
  assert.deepEqual(eventListing({ state: "not_connected", schema: "fuels-event-0.2", text: "", items: [] }), []);
});
