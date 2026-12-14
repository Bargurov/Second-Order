// The news-first Event Inbox's list rules: pages of eight, the counter, the last refresh and row dates read from the
// server's own digits in any time zone, and the one fault line. All sources and entries here are SYNTHETIC.
import assert from "node:assert/strict";
import test from "node:test";
import type { InboxItem, InboxSource, SourceState } from "../src/inbox.ts";
import {
  PAGE, clearReturn, countLine, faultLine, lastRefreshed, leaveReturn, nextShown, parseReturn, readReturn, rowDate,
  rowProcessing, shortSource, shortStamp, undatedCount, undatedNote, withoutFeedTime, type InboxReturn,
} from "../src/inboxList.ts";

const STARTING_ZONE = Intl.DateTimeFormat().resolvedOptions().timeZone;

function inZone<T>(zone: string, body: () => T): T {
  const original = process.env.TZ;
  process.env.TZ = zone;
  try {
    return body();
  } finally {
    process.env.TZ = original ?? STARTING_ZONE;
  }
}

function source(label: string, state: SourceState, startedAt: string | null): InboxSource {
  return {
    key: label.toLowerCase().replace(/\W+/g, "-"), label, publisher: "Simulated publisher", category: "Simulated topic",
    kind: "Statistical release", attribution: "", feed_url: "https://www.bls.gov/feed/cpi.rss",
    catalogue_url: "https://www.bls.gov/feed/", terms_url: "https://www.bls.gov/", policy_url: null,
    contact_required: false, state, problem: null,
    last_attempt: startedAt ? { started_at: startedAt, finished_at: null, outcome: state === "ok" ? "ok" : "failed",
                                detail: null, http_status: null } : null,
    last_success: null,
  };
}

function item(instant: string | null): InboxItem {
  return {
    id: "simulated-1", position: 1, title: "Simulated entry", title_truncated: false,
    link: "https://www.bls.gov/news.release/cpi.htm", excerpt: null, excerpt_truncated: false,
    excerpt_repeats_title: false,
    feed_timestamp: { raw: instant, origin: "updated", instant_utc: instant, suggestion: null, problem: null },
    first_seen_at: "2026-11-17T09:42:00+00:00", source: "bls-cpi", publisher: "U.S. Bureau of Labor Statistics",
    category: "Inflation", kind: "Statistical release", attribution: "", retrieved_at: "2026-11-17T09:42:00+00:00",
    content_sha256: "0".repeat(64), stale: false,
  };
}

test("countLine says how many of how many", () => {
  assert.equal(countLine(8, 47), "Showing 8 of 47");
  assert.equal(countLine(5, 5), "Showing all 5");
  assert.equal(countLine(0, 0), "");
});

test("nextShown adds eight up to the total", () => {
  assert.equal(PAGE, 8);
  assert.equal(nextShown(8, 47), 16);
  assert.equal(nextShown(40, 47), 47);
  assert.equal(nextShown(8, 3), 3);
});

test("shortStamp reads only the server's digits", () => {
  for (const zone of ["UTC", "America/New_York", "Pacific/Kiritimati"]) {
    inZone(zone, () => {
      assert.equal(shortStamp("2026-11-17T09:42:10+00:00"), "17 Nov 2026, 09:42 UTC");
      assert.equal(shortStamp("2026-11-17T09:42:10.123456+00:00"), "17 Nov 2026, 09:42 UTC");
      assert.equal(shortStamp("2026-11-17T09:42:10Z"), null);
      assert.equal(shortStamp(null), null);
    });
  }
});

test("lastRefreshed takes the newest attempt", () => {
  const sources = [source("A", "ok", "2026-11-17T08:00:00+00:00"), source("B", "failed", "2026-11-17T09:42:00+00:00"),
    source("C", "never_refreshed", null)];
  assert.equal(lastRefreshed(sources), "17 Nov 2026, 09:42 UTC");
  assert.equal(lastRefreshed([source("C", "never_refreshed", null)]), null);
});

test("rowDate names the feed's day or none", () => {
  inZone("Pacific/Kiritimati", () => {
    assert.equal(rowDate(item("2026-11-16T18:00:00+00:00")), "16 Nov 2026");
    assert.equal(rowDate(item("2026-11-16T23:30:00+00:00")), "16 Nov 2026");
  });
  assert.equal(rowDate(item(null)), "no feed date");
  const placeholder = item(null);
  placeholder.feed_timestamp = { ...placeholder.feed_timestamp, raw: "Thu, 08 Oct 2026 00:00:00 GMT" };
  assert.equal(rowDate(placeholder), "timestamp unclear");
});

test("faultLine is one line", () => {
  const started = "2026-11-17T09:42:00+00:00";
  assert.equal(faultLine([source("A", "ok", started), source("B", "never_refreshed", null)]), null);
  assert.deepEqual(faultLine([source("BLS: Consumer Price Index", "failed", started), source("A", "ok", started)]), {
    count: 1,
    text: "BLS: Consumer Price Index: the latest refresh failed (17 Nov 2026, 09:42 UTC); its entries may be out of date.",
  });
  assert.deepEqual(faultLine([source("EIA: Today in Energy", "not_requested", started)]), {
    count: 1,
    text: "EIA: Today in Energy: not requested at the latest refresh (17 Nov 2026, 09:42 UTC); its entries may be out of date.",
  });
  assert.deepEqual(faultLine([source("WTO: Latest news", "unreadable", null)]), {
    count: 1, text: "WTO: Latest news: its local record cannot be read, so its entries are not shown.",
  });
  assert.deepEqual(faultLine([source("A", "failed", started), source("B", "unreadable", null), source("C", "ok", started)]), {
    count: 2, text: "2 sources had a problem at the latest refresh; their entries may be out of date or not shown.",
  });
});

test("shortSource keeps the name before the feed's title", () => {
  assert.equal(shortSource("Federal Reserve: monetary policy press releases"), "Federal Reserve");
  assert.equal(shortSource("BLS: Consumer Price Index"), "BLS");
  assert.equal(shortSource("A label without a colon"), "A label without a colon");
});

test("rowProcessing shows a tag whenever the local records hold one", () => {
  const empty = { model_triage: false, simulated_triage: false, triage_attention: false, triage_requests: 0, captures: 0 };
  assert.equal(rowProcessing(undefined), null);
  assert.equal(rowProcessing(empty), null);
  assert.deepEqual(rowProcessing({ ...empty, triage_requests: 1 }), { label: "Triage prepared, not sent", tone: "none" });
  assert.deepEqual(rowProcessing({ ...empty, captures: 1 }), { label: "1 saved event", tone: "done" });
});

test("undatedNote counts every entry without a readable feed time while one lies past the rows shown", () => {
  const dated = item("2026-11-16T18:00:00+00:00");
  const undated = item(null);
  assert.equal(undatedNote([dated, dated, undated], 8), "");
  assert.equal(undatedNote([dated, dated, undated], 2),
    "1 entry without a readable feed time is listed after the dated ones.");
  assert.equal(undatedNote([dated, undated, undated, undated], 1),
    "3 entries without a readable feed time are listed after the dated ones.");
  assert.equal(undatedNote([dated, undated, undated], 2),  // One already shown, one past: both are counted.
    "2 entries without a readable feed time are listed after the dated ones.");
  assert.equal(undatedNote([dated, dated], 1), "");
});

test("withoutFeedTime keeps only the entries without a readable feed time, in the list's order", () => {
  const first = { ...item(null), id: "undated-1" };
  const second = { ...item(null), id: "undated-2" };
  const dated = { ...item("2026-11-16T18:00:00+00:00"), id: "dated" };
  assert.deepEqual(withoutFeedTime([dated, first, second]).map((entry) => entry.id), ["undated-1", "undated-2"]);
  assert.deepEqual(withoutFeedTime([dated]), []);
});

test("undatedCount says the list is narrowed to entries without a readable feed time", () => {
  assert.equal(undatedCount(8, 32), "Showing 8 of 32 without a readable feed time");
  assert.equal(undatedCount(12, 12), "Showing all 12 without a readable feed time");
  assert.equal(undatedCount(0, 0), "");
});

const RETURN: InboxReturn = { topic: "Energy", source: "", undated: true, shown: 16,
  selected: ["eia-todayinenergy:0123456789abcdef0123"], anchor: "eia-todayinenergy:0123456789abcdef0123", triage: null };
const TRIAGE = { ids: ["eia-todayinenergy:0123456789abcdef0123", "bls-cpi:0123456789abcdef0123"], mode: "paid" as const,
  reprocess: ["bls-cpi:0123456789abcdef0123"], focus: "bls-cpi:0123456789abcdef0123" };

test("parseReturn reads back exactly what the inbox wrote, and nothing malformed", () => {
  assert.deepEqual(parseReturn(JSON.stringify(RETURN)), RETURN);
  assert.deepEqual(parseReturn(JSON.stringify({ ...RETURN, anchor: null, selected: [] })), { ...RETURN, anchor: null, selected: [] });
  // The open triage results travel too: their entries, mode and re-request ticks, and the row to focus.
  assert.deepEqual(parseReturn(JSON.stringify({ ...RETURN, triage: TRIAGE })), { ...RETURN, triage: TRIAGE });
  assert.deepEqual(parseReturn(JSON.stringify({ ...RETURN, triage: { ...TRIAGE, focus: null } })),
    { ...RETURN, triage: { ...TRIAGE, focus: null } });
  for (const raw of [null, "", "not json", "[]", "null", JSON.stringify({ ...RETURN, shown: 0 }),
                     JSON.stringify({ ...RETURN, shown: 7.5 }), JSON.stringify({ ...RETURN, shown: "16" }),
                     JSON.stringify({ ...RETURN, undated: "yes" }), JSON.stringify({ ...RETURN, topic: 3 }),
                     JSON.stringify({ ...RETURN, selected: [1] }), JSON.stringify({ ...RETURN, anchor: 5 }),
                     JSON.stringify({ topic: "", source: "" }), JSON.stringify({ ...RETURN, triage: undefined }),
                     JSON.stringify({ ...RETURN, triage: { ...TRIAGE, mode: "free" } }),
                     JSON.stringify({ ...RETURN, triage: { ...TRIAGE, ids: "x" } }),
                     JSON.stringify({ ...RETURN, triage: { ...TRIAGE, ids: [] } }),
                     JSON.stringify({ ...RETURN, triage: { ...TRIAGE, reprocess: [2] } }),
                     JSON.stringify({ ...RETURN, triage: { ...TRIAGE, focus: 3 } })]) {
    assert.equal(parseReturn(raw), null, String(raw));
  }
});

test("the return note reads the same until cleared, and a storage that throws is the same as no note", () => {
  const store = new Map<string, string>();
  const storage = { getItem: (key: string) => store.get(key) ?? null, setItem: (key: string, value: string) => { store.set(key, value); },
    removeItem: (key: string) => { store.delete(key); } };
  leaveReturn(storage, RETURN);
  assert.deepEqual(readReturn(storage), RETURN);
  assert.deepEqual(readReturn(storage), RETURN);  // Reading twice (a development double render) keeps it.
  clearReturn(storage);
  assert.equal(readReturn(storage), null);  // Cleared: the next visit starts from the inbox's own memory.
  const broken = { getItem: () => { throw new Error("blocked"); }, setItem: () => { throw new Error("blocked"); },
    removeItem: () => { throw new Error("blocked"); } };
  assert.doesNotThrow(() => leaveReturn(broken, RETURN));
  assert.doesNotThrow(() => clearReturn(broken));
  assert.equal(readReturn(broken), null);
  assert.equal(readReturn(null), null);
});
