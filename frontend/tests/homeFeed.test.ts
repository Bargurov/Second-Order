// The home feed's pure helpers (homeFeed.ts) on the captured home desk (fixtures/desk-home.json) and SYNTHETIC rows:
// the filters kept in the address, which rows match and how many show (a manual event's row through the reports inside
// it), the count lines (a region with no row on show says why, from its sources and the counts), the date and region
// words, the event row's words and its address in Fuels, the way-back note, the three reads and the rule for reading
// again after a refresh.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import type { DeskView, SourceLine } from "../src/desk.ts";
import {
  firstView, hasTopic, isEvent, NO_NEWS_FILTER, type EventItem, type FeedItem, type MemberLine, type NewsArea, type NewsItem,
  type ScopeLine, type StateLine,
} from "../src/deskNews.ts";
import type { DeskRefreshResult } from "../src/deskRefresh.ts";
import { rereadAfter } from "../src/deskRefresh.ts";
import {
  anchorPlace, clearHomeReturn, dateParts, entryIds, eventMeta, eventMore, eventTimes, eventUpdated, faceCredit,
  facetLabel, HOME_RETURN_KEY, homeCountLine, homeFilterFromQuery, homeListed, homeMatch, homeQueryOf, inFuelsHref, isHomeDefault,
  leaveHomeReturn, loadHome, NO_HOME_FILTER, opensEmptyAnalyze, parseHomeReturn, readHomeReturn, regionFacts,
  regionHidden, regionUnconnected, regionWords, rowsShown, undatedCounter, undatedLine, versionLine, type HomeFilter,
  type HomeReturn,
} from "../src/homeFeed.ts";

const desk: DeskView = JSON.parse(readFileSync(new URL("./fixtures/desk-home.json", import.meta.url), "utf8"));
const area: NewsArea = desk.news;
const reports = area.items.filter((one): one is NewsItem => !isEvent(one));
const base = reports[0];
const row = (id: string, change: Partial<NewsItem> = {}): NewsItem => ({ ...base, id, entry_id: id, ...change });
const filter = (change: Partial<HomeFilter>): HomeFilter => ({ ...NO_HOME_FILTER, ...change });
const us = reports.find((one) => one.region?.code === "us")!;
// The home's manual event: two core reports of EIA (the first repeated by VOA), an EIA background report and one the
// event cannot vouch for, as its state line with its item.
const event = area.items.find(isEvent)!;
const [runs, share] = event.members as NewsItem[];
const unverified = event.background[1] as StateLine;
const wto = reports.find((one) => one.publisher === "World Trade Organization")!;
const fed = reports.find((one) => one.publisher === "Board of Governors of the Federal Reserve System")!;
const withBackground = (...background: MemberLine[]): EventItem => ({ ...event, background });

test("an unknown region reads as All regions; a known one and the older filters are kept", () => {
  assert.equal(homeFilterFromQuery("?region=xx", area).region, "");
  assert.equal(homeFilterFromQuery("?region=us", area).region, "us");
  assert.equal(homeFilterFromQuery("?region=il", area).region, "il");
  assert.deepEqual(homeFilterFromQuery("?type=company", area), { type: "company", topic: "", publisher: "", region: "" });
  assert.equal(homeFilterFromQuery("?type=nonsense&topic=nothing&publisher=Nobody", area).type, "");
  assert.equal(homeFilterFromQuery("?topic=other", area).topic, "other");
  assert.equal(homeFilterFromQuery("?publisher=Voice%20of%20America", area).publisher, "Voice of America");
});

test("a source or topic whose rows all lie under Older events is kept; one the facets do not list is not", () => {
  const found = area.facets.publishers.find((one) => one.publisher === "Bank of Canada")!;
  assert.deepEqual([found.count, found.older], [0, 1]);
  assert.equal(homeFilterFromQuery("?publisher=Bank%20of%20Canada", area).publisher, "Bank of Canada");
  assert.equal(homeFilterFromQuery("?publisher=Nobody%20Inc", area).publisher, "");
  const lone = { ...area, facets: { ...area.facets, topics: [{ interest: "shipping", label: "Shipping", count: 0, older: 2 }] } };
  assert.equal(homeFilterFromQuery("?topic=shipping", lone).topic, "shipping");
  assert.equal(homeFilterFromQuery("?topic=shipping", area).topic, "");
});

test("the query lists region, type, topic and source in that order and leaves empty values out", () => {
  assert.equal(homeQueryOf(NO_HOME_FILTER), "");
  assert.equal(homeQueryOf(filter({ publisher: "BLS", topic: "inflation", type: "official", region: "us" })),
    "?region=us&type=official&topic=inflation&publisher=BLS");
  assert.equal(homeQueryOf(filter({ type: "news" })), "?type=news");
  assert.equal(isHomeDefault(NO_HOME_FILTER), true);
  assert.equal(isHomeDefault(filter({ region: "il" })), false);
});

test("the menu number reads 'VOA (3)', and shows the Older events rows apart when there are any", () => {
  assert.equal(facetLabel("VOA", { count: 3, older: 0 }), "VOA (3)");
  assert.equal(facetLabel("Bank of Canada", { count: 0, older: 2 }), "Bank of Canada (0 · 2 older)");
});

test("a row matches a source filter through its leader or through an 'Also reported by' member, and says which", () => {
  const member = reports.find((one) => one.also.some((also) => also.publisher === "Voice of America"))!;
  const voa = filter({ publisher: "Voice of America" });
  assert.deepEqual(homeMatch(member, voa), { match: true, viaAlso: "Voice of America", viaMember: null });
  assert.deepEqual(homeMatch(base, voa), { match: true, viaAlso: null, viaMember: null });
  assert.deepEqual(homeMatch(member, filter({ publisher: member.publisher })), { match: true, viaAlso: null, viaMember: null });
  assert.equal(homeMatch(us, voa).match, false);
});

test("an event matches a source through a report inside it, a background report or an 'Also reported by', and names that line", () => {
  const mixed = withBackground(wto, unverified);
  assert.deepEqual(homeMatch(mixed, filter({ publisher: runs.publisher })),
    { match: true, viaAlso: null, viaMember: runs.entry_id });
  assert.deepEqual(homeMatch(mixed, filter({ publisher: wto.publisher })),
    { match: true, viaAlso: null, viaMember: wto.entry_id });
  assert.deepEqual(homeMatch(mixed, filter({ publisher: "Voice of America" })),
    { match: true, viaAlso: "Voice of America", viaMember: runs.entry_id });
  assert.deepEqual(homeMatch(mixed, filter({ publisher: fed.publisher })), { match: false, viaAlso: null, viaMember: null });
  // A report the event cannot vouch for is still looked at through its item; a line without an item matches nothing.
  const fedLine: StateLine = { ...unverified, item: { ...unverified.item!, publisher: fed.publisher } };
  assert.deepEqual(homeMatch(withBackground(fedLine), filter({ publisher: fed.publisher })),
    { match: true, viaAlso: null, viaMember: unverified.entry_id });
  assert.equal(homeMatch(withBackground({ ...fedLine, item: null }), filter({ publisher: fed.publisher })).match, false);
  // The default view lists it and names no line; the event states no region, so a region does not list it.
  assert.deepEqual(homeMatch(event, NO_HOME_FILTER), { match: true, viaAlso: null, viaMember: null });
  assert.equal(homeMatch(event, filter({ region: "us" })).match, false);
  assert.ok(homeListed(area.items, NO_HOME_FILTER).includes(event));
  assert.ok(homeListed(area.items, filter({ publisher: "Voice of America" })).includes(event));
  assert.ok(!homeListed(area.items, filter({ publisher: fed.publisher })).includes(event));
});

test("an event matches a topic or a type through a report inside it, one report meeting every choice", () => {
  const mixed = withBackground(wto, unverified);
  assert.deepEqual(homeMatch(mixed, filter({ topic: "trade" })), { match: true, viaAlso: null, viaMember: wto.entry_id });
  assert.equal(homeMatch(mixed, filter({ topic: "inflation" })).match, false);
  assert.equal(hasTopic(mixed, "trade"), true);  // Through its background report, not the topics it was served with.
  assert.equal(hasTopic(event, "trade"), false);
  assert.equal(hasTopic(event, "energy"), true);
  assert.equal(homeMatch(mixed, filter({ type: "official" })).viaMember, runs.entry_id);
  assert.equal(homeMatch(mixed, filter({ type: "news" })).match, false);
  // No one report is both EIA's and about trade.
  assert.equal(homeMatch(mixed, filter({ publisher: runs.publisher, topic: "trade" })).match, false);
  assert.equal(homeMatch(mixed, filter({ publisher: wto.publisher, topic: "trade" })).viaMember, wto.entry_id);
  // Other lists an event only through a report without a topic.
  assert.equal(homeMatch(mixed, filter({ topic: "other" })).match, false);
  assert.equal(homeMatch(withBackground({ ...wto, topics: [] }), filter({ topic: "other" })).viaMember, wto.entry_id);
  assert.equal(hasTopic(withBackground({ ...unverified, item: null }), "other"), false);
});

test("a report keeps on its face the credit its licence or its feed asks for, inside an event as on its own row", () => {
  const credit = "Source: U.S. Energy Information Administration";
  assert.equal(faceCredit(runs), credit);
  assert.equal(faceCredit(share), credit);
  assert.equal(faceCredit(event.background[0] as NewsItem), credit);
  assert.equal(faceCredit(unverified.item!), credit);  // A report the event cannot vouch for keeps it too.
  const voa = reports.find((one) => one.publisher === "Voice of America")!;
  assert.equal(faceCredit(voa), voa.details.credit);  // The licence asks for it with the use (CREDIT_ON_FACE).
  assert.equal(voa.details.credit_visible, true);
  assert.equal(faceCredit({ ...runs, details: { ...runs.details, credit_visible: false } }), null);
  assert.equal(faceCredit({ ...runs, details: { ...runs.details, credit: null } }), null);
  assert.equal(faceCredit(fed), null);  // The fixture's Fed rows give their credit in Details only.
});

test("the entries a row shows: its own, or every report inside an event that carries an item", () => {
  assert.deepEqual(entryIds(base), [base.entry_id]);
  assert.deepEqual(entryIds(event), [runs.entry_id, share.entry_id, (event.background[0] as NewsItem).entry_id,
    unverified.entry_id]);
  assert.deepEqual(entryIds(withBackground({ ...unverified, item: null })), [runs.entry_id, share.entry_id]);
});

test("the region matches the leader's region code only; type and topic match the leader", () => {
  assert.equal(homeMatch(us, filter({ region: "us" })).match, true);
  assert.equal(homeMatch(us, filter({ region: "il" })).match, false);
  assert.equal(homeMatch(base, filter({ region: "us" })).match, false);
  assert.equal(homeMatch(us, filter({ type: "news" })).match, false);
  assert.equal(homeMatch(us, filter({ topic: "other" })).match, us.topics.length === 0);
  assert.equal(homeMatch(row("none", { topics: [] }), filter({ topic: "other" })).match, true);
});

test("the default view drops the sources listed only when chosen; any chosen filter keeps them", () => {
  const hidden = area.items.find((one) => one.default_hidden)!;
  assert.ok(!homeListed(area.items, NO_HOME_FILTER).includes(hidden));
  assert.ok(homeListed(area.items, filter({ region: "us" })).length < area.items.length);
  assert.ok(homeListed(area.items, filter({ type: hidden.role })).includes(hidden));
  assert.equal(homeListed(area.items, filter({ region: "il" })).length, 0);
});

test("the rows a region filter hides, with the region's own, are the rows All regions lists", () => {
  assert.equal(regionHidden(area.items, NO_HOME_FILTER), 0);
  const allRegions = homeListed(area.items, NO_HOME_FILTER).length;
  const inUs = homeListed(area.items, filter({ region: "us" })).length;
  assert.ok(area.items.some((one) => one.default_hidden), "the fixture holds a source listed only when chosen");
  assert.equal(regionHidden(area.items, filter({ region: "us" })) + inUs, allRegions);
  assert.equal(regionHidden(area.items, filter({ region: "il" })), allRegions);
  assert.equal(regionHidden(area.items, filter({ region: "us", type: "company" })), 0);
  // With another filter chosen the sources listed only when chosen are listed, so they count in both views.
  const news = filter({ type: "news" });
  assert.equal(regionHidden(area.items, { ...news, region: "us" }) + homeListed(area.items, { ...news, region: "us" }).length,
    homeListed(area.items, news).length);
});

test("the default first view holds at most two rows from one publisher among the first eight, the rest follow in order", () => {
  const many = ["A", "B", "C", "D"].flatMap((publisher) => [0, 1, 2].map((at) => row(`${publisher}:${at}`, { publisher })));
  const first = rowsShown(many, NO_HOME_FILTER, area, null);
  assert.deepEqual(first.map((one) => one.id), ["A:0", "A:1", "B:0", "B:1", "C:0", "C:1", "D:0", "D:1"]);
  assert.deepEqual(rowsShown(many, NO_HOME_FILTER, area, 11).slice(8).map((one) => one.id), ["A:2", "B:2", "C:2"]);
  assert.equal(rowsShown(many, NO_HOME_FILTER, area, 99).length, 12);
});

// The window of spec section 9's stored data: Fed 1, BLS 2, EIA 4 and WTO 8 dated rows, newest first, and one row
// without a readable publication date, which the server lists after every dated row.
const WINDOW = ["WTO", "EIA", "WTO", "WTO", "EIA", "Fed", "WTO", "EIA", "WTO", "WTO", "EIA", "WTO", "BLS", "WTO", "BLS"];
const seen: Record<string, number> = {};
const stored = [...WINDOW.map((publisher) => {
  seen[publisher] = (seen[publisher] ?? 0) + 1;
  return row(`${publisher}:${seen[publisher]}`, { publisher });
}), row("BLS:undated", { publisher: "BLS", undated: true, at_basis: "first_seen" })];
const ids = (rows: NewsItem[]) => rows.map((one) => one.id);

test("the default view opens on the capped first view of dated rows only, fewer than eight when the cap holds rows back", () => {
  const first = rowsShown(stored, NO_HOME_FILTER, area, null);
  assert.deepEqual(ids(first), ["WTO:1", "EIA:1", "WTO:2", "EIA:2", "Fed:1", "BLS:1", "BLS:2"]);
  assert.equal(first.length, 7);
  for (const publisher of ["WTO", "EIA", "Fed", "BLS"]) {
    assert.ok(first.filter((one) => one.publisher === publisher).length <= area.per_publisher, publisher);
  }
  assert.equal(first.some((one) => one.undated), false);
  // The opening is the first view, never filled up to eight with held-back rows; a count below it is the first view
  // too, and a count counts the rows on show.
  assert.deepEqual(ids(rowsShown(stored, NO_HOME_FILTER, area, 1)), ids(first));
  assert.deepEqual(ids(rowsShown(stored, NO_HOME_FILTER, area, 7)), ids(first));
  assert.deepEqual(ids(rowsShown(stored, NO_HOME_FILTER, area, 8)), [...ids(first), "WTO:3"]);
  assert.equal(undatedLine(homeListed(stored, NO_HOME_FILTER), first),
    "1 report without a readable publication date is listed after the dated ones.");
});

test("Show more appends the held-back dated rows in order, then the rows without a readable publication date", () => {
  const more = rowsShown(stored, NO_HOME_FILTER, area, 7 + 8);
  assert.deepEqual(ids(more.slice(7)), ["WTO:3", "WTO:4", "EIA:3", "WTO:5", "WTO:6", "EIA:4", "WTO:7", "WTO:8"]);
  const all = rowsShown(stored, NO_HOME_FILTER, area, 99);
  assert.equal(all.length, 16);
  assert.equal(all.at(-1)?.id, "BLS:undated");
  assert.equal(all.findIndex((one) => one.undated), all.length - 1);
});

// Ruling 14: with no dated row held back by the cap, the opening view fills up to eight with undated rows, the cap kept.
const undatedRow = (id: string, publisher: string) => row(id, { publisher, undated: true, at_basis: "first_seen" });

test("a window of only undated rows opens on them, at most two per publisher, the rest after Show more", () => {
  const only = [undatedRow("A:1", "A"), undatedRow("A:2", "A"), undatedRow("A:3", "A"), undatedRow("B:1", "B")];
  const first = rowsShown(only, NO_HOME_FILTER, area, null);
  assert.deepEqual(ids(first), ["A:1", "A:2", "B:1"]);
  assert.deepEqual(ids(rowsShown(only, NO_HOME_FILTER, area, 4)), ["A:1", "A:2", "B:1", "A:3"]);
  const many = [...Array(12)].map((_, at) => undatedRow(`u:${at}`, `P${at}`));
  assert.deepEqual(ids(rowsShown(many, NO_HOME_FILTER, area, null)), ids(many.slice(0, 8)));
});

test("with no dated row held back, undated rows fill the opening view up to eight, keeping the cap", () => {
  const listed = [row("Fed:1", { publisher: "Fed" }), row("BLS:1", { publisher: "BLS" }), row("BLS:2", { publisher: "BLS" }),
    undatedRow("BLS:u1", "BLS"), undatedRow("EIA:u1", "EIA"), undatedRow("EIA:u2", "EIA"), undatedRow("EIA:u3", "EIA")];
  const first = rowsShown(listed, NO_HOME_FILTER, area, null);
  // BLS already has two dated rows, so its undated one waits; EIA gets two.
  assert.deepEqual(ids(first), ["Fed:1", "BLS:1", "BLS:2", "EIA:u1", "EIA:u2"]);
  assert.deepEqual(ids(rowsShown(listed, NO_HOME_FILTER, area, 99)).slice(5), ["BLS:u1", "EIA:u3"]);
  assert.equal(undatedLine(listed, first), "4 reports without a readable publication date are listed after the dated ones.");
  // A dated row held back keeps Ruling 9: no undated row comes before it, and the opening view is the dated first view.
  const held = [...listed.slice(0, 3), row("BLS:3", { publisher: "BLS" }), ...listed.slice(3)];
  assert.deepEqual(ids(rowsShown(held, NO_HOME_FILTER, area, null)), ["Fed:1", "BLS:1", "BLS:2"]);
  assert.deepEqual(ids(rowsShown(held, NO_HOME_FILTER, area, 4)), ["Fed:1", "BLS:1", "BLS:2", "BLS:3"]);
});

test("a chosen filter lists its rows in order without the cap, opening on the first eight", () => {
  const many = [...Array(5)].map((_, at) => row(`a:${at}`, { publisher: "A" }));
  assert.deepEqual(rowsShown(many, filter({ publisher: "A" }), area, 3).map((one) => one.id), ["a:0", "a:1", "a:2"]);
  assert.equal(rowsShown(many, filter({ region: "us" }), area, 8).length, 5);
  assert.deepEqual(ids(rowsShown(stored, filter({ type: stored[0].role }), area, null)), ids(stored.slice(0, 8)));
});

test("an undated row past the rows shown makes the undated line say how many there are", () => {
  const dated = [...Array(8)].map((_, at) => row(`d:${at}`));
  const late = [row("u:0", { undated: true, at_basis: "first_seen" }), row("u:1", { undated: true, at_basis: "first_seen" })];
  const listed = [...dated, ...late];
  assert.equal(undatedLine(listed, dated), "2 reports without a readable publication date are listed after the dated ones.");
  assert.equal(undatedLine([...dated, late[0]], dated), "1 report without a readable publication date is listed after the dated ones.");
  assert.equal(undatedLine(listed, listed), "");
  assert.equal(undatedLine(dated, dated), "");
  assert.equal(undatedCounter(2, 2), "Showing 2 of 2 without a readable publication date");
  assert.equal(undatedCounter(8, 12), "Showing 8 of 12 without a readable publication date");
});

test("the count line names a region filter, what it hides, and the rows under Older events", () => {
  assert.equal(homeCountLine(NO_HOME_FILTER, 8, 15, 0, 3), "Showing 8 of 15");
  assert.equal(homeCountLine(filter({ region: "us" }), 3, 3, 12, 0),
    "Showing 3 of 3 attributed to the U.S. · 12 more in other regions or without a stated region");
  assert.equal(homeCountLine(filter({ region: "us" }), 3, 3, 0, 0), "Showing 3 of 3 attributed to the U.S.");
  // Without the region's sources and listed rows (regionFacts) the line gives the counts and claims nothing about why.
  assert.equal(homeCountLine(filter({ region: "il" }), 0, 0, 7, 0),
    "Showing 0 of 0 attributed to Israel · 7 more in other regions or without a stated region");
  assert.equal(homeCountLine(filter({ region: "us" }), 0, 0, 0, 0, true),
    "Regions cannot be attributed: the regions file cannot be read.");
  assert.equal(homeCountLine(filter({ region: "" }), 8, 15, 0, 0, true), "Showing 8 of 15");
});

test("under a chosen filter the count line ends with the Older events count; in the default view and for 0 it adds nothing", () => {
  const one = filter({ publisher: "Bank of Canada" });
  assert.equal(homeCountLine(one, 0, 0, 0, 1), "Showing 0 of 0 · 1 under Older events");
  assert.equal(homeCountLine(filter({ type: "news" }), 2, 2, 0, 2), "Showing 2 of 2 · 2 under Older events");
  assert.equal(homeCountLine(filter({ type: "news" }), 2, 2, 0, 0), "Showing 2 of 2");
  assert.equal(homeCountLine(NO_HOME_FILTER, 8, 15, 0, 4), "Showing 8 of 15");
  assert.equal(homeCountLine(filter({ region: "us" }), 3, 3, 12, 2),
    "Showing 3 of 3 attributed to the U.S. · 12 more in other regions or without a stated region · 2 under Older events");
});

// A region with no row on show. SYNTHETIC: an Israeli series scoped to Israel, its source line in each state, and rows
// attributed to it in the feed or only under Older events. The key and label are the ones the server gives CBS CPI
// (desk_releases.SOURCE_LABEL); every row, state and time here is made up.
const CBS = "CBS: Consumer Price Index – General (120010)";
const IL_SCOPE: ScopeLine = { source: "cbs-cpi", code: "il", label: "Israel", scope: "SYNTHETIC: a series for Israel",
  status: "proposed", approved_on: null, definitions: [{ url: "https://example.invalid/scope", quote: "SYNTHETIC" }] };
const cbsLine = (state: SourceLine["state"]): SourceLine => ({ key: "cbs-cpi", label: CBS, state,
  requested_at: state === "never_refreshed" ? null : "2031-07-15T06:02:00+00:00", new: null, changed: null, reason: null });
const israeli = (id: string, topic = "inflation"): NewsItem => row(id, { source: "cbs-cpi", publisher: "SYNTHETIC CBS",
  short_name: "CBS", role: "official", record: "release", also: [], default_hidden: false,
  topics: [{ interest: topic, basis: "source", terms: [] }],
  region: { code: "il", label: "Israel", basis: "series_scope", tag: null, scope: IL_SCOPE.scope, status: "proposed",
    approved_on: null, definitions: [] } });
/** The fixture's area with the Israeli source in `state`, and the rows attributed to Israel in the feed and Older events. */
const withIsrael = (state: SourceLine["state"], feed: NewsItem[] = [], older: NewsItem[] = []): NewsArea => ({ ...area,
  sources: [...area.sources, cbsLine(state)], scopes: [...area.scopes, IL_SCOPE], items: [...area.items, ...feed],
  older: [...area.older, ...older] });
/** The count line the home shows over an area under a filter, from the counts HomeFeed reads. */
const lineOf = (view: NewsArea, chosen: HomeFilter): string => {
  const listed = homeListed(view.items, chosen);
  return homeCountLine(chosen, rowsShown(listed, chosen, view, null).length, listed.length,
    regionHidden(view.items, chosen), homeListed(view.older, chosen).length, view.regions_problem !== null,
    regionFacts(view, chosen.region));
};
const IL = filter({ region: "il" });
const US = filter({ region: "us" });
const OTHERS = "7 more in other regions or without a stated region";  // The fixture's All regions rows, none in Israel.
// The home can tell only what the Desk lists: a CBS month leaves both lists 14 days after its first retrieval unless a
// revision arrived within 7 (desk_news._record_list), and is still held on this machine.
const NONE_IL = "No row attributed to Israel is listed in the feed or under Older events";
const NONE_US = "No row attributed to the U.S. is listed in the feed or under Older events";

test("a region's sources are the source lines its scopes name, a scoped source this server does not read excluded", () => {
  assert.deepEqual(regionFacts(area, "us").sources.map((one) => one.key), ["fed-monetary", "bls-empsit", "bls-cpi"]);
  assert.ok(area.scopes.some((one) => one.source === "census-indicators"), "the fixture scopes a source it does not read");
  assert.deepEqual(regionFacts(area, "il"), { sources: [], listed: 0 });
  assert.deepEqual(regionFacts(withIsrael("never_refreshed"), "il"), { sources: [cbsLine("never_refreshed")], listed: 0 });
  assert.deepEqual(regionFacts(area, ""), { sources: [], listed: 0 });
  // Listed: the rows attributed to the region in the feed and under Older events, before the other filters.
  assert.equal(regionFacts(area, "us").listed, 4);
  assert.equal(regionFacts(withIsrael("ok", [israeli("il:1")], [israeli("il:0", "energy")]), "il").listed, 2);
});

test("Israel with its source connected but never requested says no row is listed and why, not that none is connected", () => {
  const view = withIsrael("never_refreshed");
  assert.equal(lineOf(view, IL), `${NONE_IL} · ${CBS} has never been requested on this machine`);
  assert.equal(regionUnconnected(IL, regionFacts(view, "il")), false);
});

test("Israel with its source requested and no row listed says none is listed, not that none is held", () => {
  assert.equal(lineOf(withIsrael("ok"), IL), NONE_IL);  // Its months past both lists, say.
});

test("Israel with its rows only under Older events counts them there", () => {
  assert.equal(regionHidden(area.items, IL), 7);
  assert.equal(lineOf(withIsrael("ok", [], [israeli("il:1"), israeli("il:2")]), IL),
    `Showing 0 of 0 attributed to Israel · ${OTHERS} · 2 under Older events`);
});

test("Israel with its rows hidden by a topic filter says that none of its listed rows matches it", () => {
  const view = withIsrael("ok", [israeli("il:1"), israeli("il:2")]);
  assert.equal(lineOf(view, IL), `Showing 2 of 2 attributed to Israel · ${OTHERS}`);
  assert.equal(lineOf(view, { ...IL, topic: "energy" }), "None of the 2 rows attributed to Israel match the topic filter");
  assert.equal(lineOf(view, { ...IL, type: "news", topic: "energy" }),
    "None of the 2 rows attributed to Israel match the type and topic filters");
  assert.equal(lineOf(withIsrael("ok", [israeli("il:1")]), { ...IL, publisher: "Voice of America" }),
    "The one row attributed to Israel does not match the source filter");
  // One row under Older events meets the filter; the rows the filter hides are counted apart.
  const older = withIsrael("ok", [israeli("il:1"), israeli("il:2")], [israeli("il:0", "energy")]);
  assert.equal(lineOf(older, { ...IL, topic: "energy" }), "Showing 0 of 0 attributed to Israel · 2 more in other regions "
    + "or without a stated region · 1 under Older events · 2 attributed to Israel hidden by the topic filter");
});

test("Israel with its source unreadable, failed or not requested, and no row, says so", () => {
  assert.equal(lineOf(withIsrael("unreadable"), IL), `${NONE_IL} · ${CBS} cannot be read`);
  assert.equal(lineOf(withIsrael("failed"), IL), `${NONE_IL} · ${CBS} failed at its last request`);
  assert.equal(lineOf(withIsrael("not_requested"), IL), `${NONE_IL} · ${CBS} was not requested at its last attempt`);
  // Under another filter as well: nothing listed, so the filter is not the reason.
  assert.equal(lineOf(withIsrael("failed"), { ...IL, topic: "energy" }), `${NONE_IL} · ${CBS} failed at its last request`);
});

test("Israel with older rows and a failed refresh counts the older rows and names the failure", () => {
  assert.equal(lineOf(withIsrael("failed", [], [israeli("il:1")]), IL),
    `Showing 0 of 0 attributed to Israel · ${OTHERS} · 1 under Older events · ${CBS} failed at its last request`);
  // With rows on show the line is the usual one: the fault lines and Sources and data tell of the failure.
  assert.equal(lineOf(withIsrael("failed", [israeli("il:2")], [israeli("il:1")]), IL),
    `Showing 1 of 1 attributed to Israel · ${OTHERS} · 1 under Older events`);
});

test("only a region with no source on this server and no listed row says none is connected", () => {
  assert.equal(lineOf(area, IL), "No Israeli source is connected yet, so no record is attributed to Israel.");
  assert.equal(regionUnconnected(IL, regionFacts(area, "il")), true);
  assert.equal(regionUnconnected(NO_HOME_FILTER, regionFacts(area, "")), false);
  // A row attributed to Israel with no Israeli scope (a checked tag, say) is listed, so the region is not unconnected.
  const tagged = { ...area, items: [...area.items, israeli("il:tag")] };
  assert.equal(regionUnconnected(IL, regionFacts(tagged, "il")), false);
  assert.equal(lineOf(tagged, { ...IL, topic: "energy" }), "The one row attributed to Israel does not match the topic filter");
  // An unreadable regions file is said first, whatever the sources.
  assert.equal(lineOf({ ...withIsrael("failed"), regions_problem: "regions: the file cannot be read" }, IL),
    "Regions cannot be attributed: the regions file cannot be read.");
});

test("the U.S. filter with no row on show says why in the same way", () => {
  const { items, older } = area;
  const usLess = { ...area, items: items.filter((one) => one.region?.code !== "us"),
    older: older.filter((one) => one.region?.code !== "us") };
  const states = (change: Record<string, SourceLine["state"]>): NewsArea => ({ ...usLess,
    sources: usLess.sources.map((one) => (one.key in change ? { ...one, state: change[one.key] } : one)) });
  assert.equal(lineOf(states({ "fed-monetary": "never_refreshed", "bls-cpi": "failed" }), US),
    `${NONE_US} · Federal Reserve: monetary policy press releases has never been requested on this machine · `
    + "BLS: Consumer Price Index failed at its last request");
  assert.equal(lineOf(usLess, US), NONE_US);  // Every U.S. source requested.
  assert.equal(lineOf(area, { ...US, topic: "trade" }), "None of the 4 rows attributed to the U.S. match the topic filter");
  const noScope = { ...usLess, scopes: area.scopes.filter((one) => one.code !== "us") };
  assert.equal(lineOf(noScope, US), "No U.S. source is connected yet, so no record is attributed to the U.S.");
  assert.equal(regionUnconnected(US, regionFacts(noScope, "us")), true);
});

test("the way back finds an event row by its id, opening Older events when it lies there; a gone event gives null", () => {
  const others = area.items.filter((one) => one !== event);
  assert.equal(anchorPlace(event.id, others, [...area.older, event]), "older");
  assert.equal(anchorPlace(event.id, area.items, area.older), "feed");
  assert.equal(anchorPlace(event.id, others, area.older), null);  // Refused or removed since: nothing is focused.
  assert.equal(anchorPlace(runs.entry_id, area.items, area.older), null);  // A report inside it has no row of its own.
});

test("the event row is its own source in the opening view: it counts toward no publisher's two rows", () => {
  const eia = (id: string) => row(id, { publisher: runs.publisher });
  const listed: FeedItem[] = [eia("EIA:1"), eia("EIA:2"), event, eia("EIA:3")];
  assert.deepEqual(ids(rowsShown(listed, NO_HOME_FILTER, area, null)), ["EIA:1", "EIA:2", event.id]);
  assert.deepEqual(ids(firstView(listed, NO_NEWS_FILTER, area).shown), ["EIA:1", "EIA:2", event.id]);
  const again = (key: string): EventItem => ({ ...event, id: `event:${key}`, entry_id: `event:${key}`, source: `manual-event:${key}` });
  assert.deepEqual(ids(rowsShown([event, again("b"), again("c")], NO_HOME_FILTER, area, null)),
    [event.id, "event:b", "event:c"]);
});

test("In Fuels opens the event's prices with the version the row shows", () => {
  assert.equal(inFuelsHref(event), "/fuels?event=synthetic-home-event&version=2#prices");
  assert.equal(inFuelsHref({ ...event, version: 1 }), "/fuels?event=synthetic-home-event&version=1#prices");
});

test("the event row's words: its counts, the Updated line and the three times apart, a part not held left out", () => {
  assert.equal(eventMeta(event), "Fuels · 2 reports · 2 background");
  assert.equal(eventMeta({ ...event, members: [runs], background: [] }), "Fuels · 1 report");
  assert.equal(eventUpdated(event.update!), "Updated 17 Nov 2026 · new observation");
  assert.equal(eventUpdated({ ...event.update!, reason: "corrected_value" }), "Updated 17 Nov 2026 · corrected value");
  assert.equal(eventUpdated({ ...event.update!, reason: "new_source" }), "Updated 17 Nov 2026 · new source");
  assert.deepEqual(eventTimes(event.times), { published: "Reports published 28 Oct to 10 Nov 2026",
    observed: "Latest observation 3 Nov 2026 (prices)", retrieved: "Retrieved 17 Nov 2026" });
  const times = (change: Partial<EventItem["times"]>) => eventTimes({ ...event.times, ...change });
  assert.deepEqual(times({ published: { first: "2026-10-05T14:00:00+00:00", last: "2026-11-05T14:00:00+00:00", count: 4 },
    observed: { price: "2026-11-11", weekly: "2026-11-06" }, retrieved: "2026-11-18T05:56:31.959677+00:00" }), {
    published: "Reports published 5 Oct to 5 Nov 2026",
    observed: "Latest observation 11 Nov 2026 (prices) · week ending 6 Nov 2026", retrieved: "Retrieved 18 Nov 2026" });
  // Dates only: one date when the first and the last fall on the same day; the year on both sides across a year.
  assert.equal(times({ published: { first: "2026-11-05T09:00:00+00:00", last: "2026-11-05T14:00:00+00:00", count: 2 } })
    .published, "Reports published 5 Nov 2026");
  assert.equal(times({ published: { first: "2025-12-28T09:00:00+00:00", last: "2026-01-05T14:00:00+00:00", count: 2 } })
    .published, "Reports published 28 Dec 2025 to 5 Jan 2026");
  // "Report" or "Reports" by how many core reports give the Published, the server's count (the event page uses it too).
  assert.equal(times({ published: { first: "2026-11-05T14:00:00+00:00", last: "2026-11-05T14:00:00+00:00", count: 1 } })
    .published, "Report published 5 Nov 2026");
  assert.equal(eventTimes({ ...event, members: [runs] }.times).published, "Reports published 28 Oct to 10 Nov 2026");
  assert.equal(times({ observed: { price: null, weekly: "2026-11-06" } }).observed, "Latest observation week ending 6 Nov 2026");
  assert.deepEqual(times({ published: { first: null, last: null, count: 0 }, observed: { price: null, weekly: null },
    retrieved: null }),
    { published: null, observed: null, retrieved: null });
  assert.equal(eventMore(2, 2), "Show 2 more reports and 2 background");
  assert.equal(eventMore(1, 0), "Show 1 more report");
  assert.equal(eventMore(0, 1), "Show 1 background");
});

test("the way back opens Older events when the anchor now lies there; an id in neither place gives null", () => {
  const moved = area.older[0];
  assert.equal(anchorPlace(moved.id, area.items, area.older), "older");
  assert.equal(anchorPlace(area.items[1].id, area.items, area.older), "feed");
  assert.equal(anchorPlace(moved.entry_id, [], area.older), "older");
  assert.equal(anchorPlace("fed-monetary:gone", area.items, area.older), null);
  assert.equal(anchorPlace(null, area.items, area.older), null);
});

test("only an empty Analyze an event form is a departure the home notes on its own", () => {
  const to = (address: string) => new URL(address, "http://localhost");
  assert.equal(opensEmptyAnalyze(to("/events/analyze")), true);  // The top bar's Analyze an event.
  assert.equal(opensEmptyAnalyze(to("/events/analyze/")), true);
  // A row's Analyze and a draft carry their own address; the row's note is written before it leaves.
  assert.equal(opensEmptyAnalyze(to("/events/analyze?inbox=fed-monetary%3Aabc")), false);
  assert.equal(opensEmptyAnalyze(to("/events/analyze?draft=0123&from=%2Fanalyses")), false);
  assert.equal(opensEmptyAnalyze(to("/events/inbox/fed-monetary%3Aabc")), false);
  assert.equal(opensEmptyAnalyze(to("/analyses")), false);
  assert.equal(opensEmptyAnalyze(to("/")), false);
});

test("each date line reads exactly as the copy says", () => {
  assert.deepEqual(dateParts(row("p", { at: "2026-11-10T12:55:00+00:00", at_basis: "published" })),
    { published: "Published 10 Nov 2026, 12:55 UTC", firstSeen: null });
  assert.deepEqual(dateParts(row("d", { at: "2026-11-13T00:00:00+00:00", at_basis: "dated" })),
    { published: "Published 13 Nov 2026 (date only)", firstSeen: null });
  const seen = { first_seen_at: "2026-11-16T20:17:00+00:00" };
  const raw = (text: string | null, later = false) => ({ ...base.details, raw: text, stated_later: later });
  assert.deepEqual(dateParts(row("n", { ...seen, at: seen.first_seen_at, at_basis: "first_seen", undated: true, details: raw(null) })),
    { published: "Publication date not stated", firstSeen: "First seen 16 Nov 2026, 20:17 UTC" });
  assert.deepEqual(dateParts(row("u", { ...seen, at: seen.first_seen_at, at_basis: "first_seen", undated: true,
    details: raw("sometime in the autumn") })),
  { published: "Publication date unclear", firstSeen: "First seen 16 Nov 2026, 20:17 UTC" });
  const later = (stated_day: string | null) => row("l", { ...seen, at: seen.first_seen_at, at_basis: "first_seen",
    details: { ...raw("a text the browser could not parse", true), stated_day } });
  assert.deepEqual(dateParts(later("2026-11-21")),
    { published: "Published 21 Nov 2026 (stated; later than first seen)", firstSeen: "First seen 16 Nov 2026, 20:17 UTC" });
  assert.equal(dateParts(later(null)).published, "Publication date unclear");
  const imported = area.older.find((one) => one.record === "imported")!;
  assert.match(dateParts(imported).published, /^Listed \d+ \w{3} \d{4}$/);
  assert.equal(dateParts(imported).firstSeen, null);
  assert.deepEqual(dateParts(row("i", { ...seen, at: seen.first_seen_at, at_basis: "listing", undated: true, record: "imported",
    details: raw(null) })), { published: "Publication date not stated", firstSeen: "First seen 16 Nov 2026, 20:17 UTC" });
});

test("a region reads as its tag and, while the scope is proposed, says so; no region says no stated region", () => {
  assert.deepEqual(regionWords(us), { tag: "U.S.", note: "proposed series scope" });
  assert.deepEqual(regionWords(row("a", { region: { ...us.region!, status: "approved", approved_on: "2026-11-20" } })),
    { tag: "U.S.", note: null });
  assert.deepEqual(regionWords(row("t", { region: { ...us.region!, basis: "publisher_tag", status: null, tag: "USA" } })),
    { tag: "U.S.", note: null });
  assert.deepEqual(regionWords(base), { tag: "No stated region", note: null });
  // A scope whose status is anything but approved (a malformed one included) keeps the proposed words.
  for (const status of [null, "guessed", ""]) {
    const odd = { ...us.region!, status } as unknown as NonNullable<NewsItem["region"]>;
    assert.deepEqual(regionWords(row("o", { region: odd })), { tag: "U.S.", note: "proposed series scope" }, String(status));
  }
});

test("Details give a record's version with when it was seen (spec 6.2), and only the number when no date is held", () => {
  const details = (version: number | null, versions: number | null) => ({ ...base.details, version, versions });
  assert.equal(versionLine(row("v", { details: details(2, 2), updated_at: "2026-11-17T09:05:00+00:00" })),
    "version 2 of 2, seen 17 Nov 2026, 09:05 UTC");
  assert.equal(versionLine(row("v", { details: details(1, 1), updated_at: null })), "version 1 of 1");
  assert.equal(versionLine(row("v", { details: details(1, 2), updated_at: null })), "version 1 of 2");
  assert.equal(versionLine(row("v", { details: details(null, null), updated_at: null })), null);
  assert.equal(versionLine(row("v", { details: details(null, 3), updated_at: null })), null);
});

const note: HomeReturn = { v: 2, query: "?region=us&type=official", undated: false, shown: 16, olderOpen: true, olderShown: 8,
  selected: ["a:1"], anchor: "a:1", member: null, triage: { ids: ["a:1"], mode: "simulated", reprocess: [], focus: null } };

test("the home's note names the report inside an event Analyze was opened on; a note of version 1 is ignored", () => {
  const fromEvent = { ...note, anchor: event.id, member: runs.entry_id };
  assert.deepEqual(parseHomeReturn(JSON.stringify(fromEvent)), fromEvent);
  const { member: _member, ...first } = note;
  assert.equal(parseHomeReturn(JSON.stringify({ ...first, v: 1 })), null);  // As 0.5.66 wrote it.
  assert.equal(parseHomeReturn(JSON.stringify({ ...fromEvent, v: 1 })), null);
  assert.equal(parseHomeReturn(JSON.stringify(first)), null);  // No member: not this note.
  assert.equal(parseHomeReturn(JSON.stringify({ ...fromEvent, member: 7 })), null);
  assert.equal(parseHomeReturn(JSON.stringify({ ...fromEvent, member: "" })), null);
  // A report is named only inside an event's row.
  assert.equal(parseHomeReturn(JSON.stringify({ ...note, member: runs.entry_id })), null);
  assert.equal(parseHomeReturn(JSON.stringify({ ...fromEvent, anchor: null })), null);
});

test("the home's note is read back, and the 0.5.64 Event Inbox note, a wrong version and broken JSON are not", () => {
  assert.deepEqual(parseHomeReturn(JSON.stringify(note)), note);
  assert.deepEqual(parseHomeReturn(JSON.stringify({ ...note, triage: null, anchor: null })), { ...note, triage: null, anchor: null });
  const inbox = { topic: "", source: "", undated: false, shown: 8, selected: [], anchor: null, triage: null };
  assert.equal(parseHomeReturn(JSON.stringify(inbox)), null);
  assert.equal(parseHomeReturn(JSON.stringify({ ...note, v: 3 })), null);
  assert.equal(parseHomeReturn(JSON.stringify({ ...note, shown: 0 })), null);
  assert.equal(parseHomeReturn(JSON.stringify({ ...note, olderOpen: "yes" })), null);
  assert.equal(parseHomeReturn(JSON.stringify({ ...note, selected: [1] })), null);
  // The filters ride along as the address query, so the way back by a link to / (Analyze's "← Events") keeps them.
  assert.deepEqual(parseHomeReturn(JSON.stringify({ ...note, query: "" })), { ...note, query: "" });
  // No count: the view's opening rows (rowsShown with null).
  assert.deepEqual(parseHomeReturn(JSON.stringify({ ...note, shown: null })), { ...note, shown: null });
  const { query: _query, ...withoutQuery } = note;
  assert.equal(parseHomeReturn(JSON.stringify(withoutQuery)), null);
  assert.equal(parseHomeReturn(JSON.stringify({ ...note, query: null })), null);
  assert.equal(parseHomeReturn(JSON.stringify({ ...note, query: "region=us" })), null);
  assert.equal(parseHomeReturn("{not json"), null);
  assert.equal(parseHomeReturn("[]"), null);
  assert.equal(parseHomeReturn(null), null);
  assert.equal(HOME_RETURN_KEY, "second-order:events-home-return");
});

test("the note is left, read without being removed, and cleared; a blocked storage leaves none and breaks nothing", () => {
  const held = new Map<string, string>();
  const storage = { getItem: (key: string) => held.get(key) ?? null, setItem: (key: string, value: string) => { held.set(key, value); },
    removeItem: (key: string) => { held.delete(key); } };
  leaveHomeReturn(storage, note);
  assert.deepEqual(readHomeReturn(storage), note);
  assert.deepEqual(readHomeReturn(storage), note);
  held.set("second-order:event-inbox-return", JSON.stringify({ topic: "" }));
  assert.equal(held.has(HOME_RETURN_KEY), true);
  clearHomeReturn(storage);
  assert.equal(readHomeReturn(storage), null);
  assert.equal(held.has("second-order:event-inbox-return"), true);
  const blocked = { getItem: () => { throw new Error("blocked"); }, setItem: () => { throw new Error("full"); },
    removeItem: () => { throw new Error("blocked"); } };
  leaveHomeReturn(blocked, note);
  assert.equal(readHomeReturn(blocked), null);
  clearHomeReturn(blocked);
  assert.equal(readHomeReturn(null), null);
});

test("a refresh is followed by a new read unless it was refused for another account", () => {
  const done = { state: "done", reply: {} } as DeskRefreshResult;
  assert.equal(rereadAfter(done), true);
  assert.equal(rereadAfter({ state: "unconfirmed", message: "lost" }), true);
  assert.equal(rereadAfter({ state: "failed", message: "refused" }), true);
  assert.equal(rereadAfter({ state: "failed", message: "another account", accountChanged: true }), false);
});

test("the home reads the Desk, the Inbox and the processing index together, once each, with the same signal", async () => {
  const calls: string[] = [];
  const signals: (AbortSignal | undefined)[] = [];
  const reader = (name: string) => async (signal?: AbortSignal) => {
    calls.push(name);
    signals.push(signal);
    return { state: "missing" as const, message: name };
  };
  const control = new AbortController();
  const result = await loadHome({ fetchDesk: reader("desk"), fetchInbox: reader("inbox"), fetchProcessing: reader("processing") },
    control.signal);
  assert.deepEqual(calls.sort(), ["desk", "inbox", "processing"]);
  assert.ok(signals.every((signal) => signal === control.signal));
  assert.deepEqual([result.desk, result.inbox, result.processing].map((one) => one.state === "missing" && one.message),
    ["desk", "inbox", "processing"]);
});
