// The Desk's news area (desk-view-0.6) against the captured replies in fixtures/desk-*.json: the fail-closed reader (a
// manual event's row included), the filter kept in the address, the first view, the date label, the older-items line
// and the fault lines. Publishers are SYNTHETIC.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { deskRefusal, type DeskView } from "../src/desk.ts";
import {
  applyFilter, dateLabel, dayLabel, faultLines, filterFromQuery, firstView, foundLabel, hiddenLine, inView, isDefault,
  latestBody, lowerFirst, NO_NEWS_FILTER, olderLine, queryOf, typeCounts, TYPE_WORDS, updatedLabel, type NewsArea,
  type NewsItem,
} from "../src/deskNews.ts";
import { attentionNames, familyRetrievals, headerRetrieval } from "../src/deskSources.ts";
import { trackingOf } from "../src/deskTracking.ts";

const fixture = (name: string): DeskView =>
  JSON.parse(readFileSync(new URL(`./fixtures/desk-${name}.json`, import.meta.url), "utf8"));
const NAMES = ["empty", "ready", "partial", "ledger-invalid", "news", "news-unreadable", "home"];
const loose = (value: unknown) => value as Record<string, unknown>;
const area: NewsArea = fixture("news").news;
const NOW = "2026-11-16T21:00:00+00:00";
const item = (change: Partial<NewsItem>): NewsItem => ({ ...area.items[1], ...change });
const countBy = <T,>(rows: T[], key: (row: T) => string): Record<string, number> => {
  const counts: Record<string, number> = {};
  for (const row of rows) counts[key(row)] = (counts[key(row)] ?? 0) + 1;
  return counts;
};

function refusedAt(place: string, name: string, change: (view: DeskView) => void): void {
  const view = fixture(name);
  change(view);
  const refusal = deskRefusal(view);
  assert.ok(refusal?.startsWith(`${place}: `), `expected a refusal at ${place}, got ${refusal}`);
}

test("the reader accepts the captured desks and refuses a broken news item", () => {
  for (const name of NAMES) assert.equal(deskRefusal(fixture(name)), null, name);
  const at = area.items.findIndex((one) => one.internal_path === null);
  refusedAt(`news.items[${at}].internal_path`, "news", (view) => {
    view.news.items[at].internal_path = "/events/inbox/x";
  });
  refusedAt("news.older[0].internal_path", "ready", (view) => { view.news.older[0].internal_path = "/events"; });
  refusedAt("news.older[0].follow", "partial", (view) => { view.news.older[0].followed = true; });
  refusedAt("news.items[0].follow", "news", (view) => {
    const one = view.news.items[0];
    one.follow = true;
    one.followed = true;
  });
  refusedAt("news.items[0].link", "news", (view) => { view.news.items[0].link = "http://gazette.example.org/x"; });
  refusedAt("news.items[0].at_basis", "news", (view) => { loose(view.news.items[0]).at_basis = "guessed"; });
  refusedAt("news.items[0].summary", "news", (view) => { view.news.items[0].summary = "x".repeat(241); });
  refusedAt("news.items[0].audience", "news", (view) => { loose(view.news.items[0]).audience = "owner"; });
  refusedAt("news.items[0].default_hidden", "news", (view) => { view.news.items[0].default_hidden = true; });
  refusedAt("news.items[0]", "news", (view) => { delete loose(view.news.items[0]).also; });
  refusedAt("news.items[0].details", "news", (view) => { delete loose(view.news.items[0].details).note; });
  refusedAt("news.facets", "news", (view) => { loose(view.news.facets).extra = 1; });
  refusedAt("news.faults[0]", "news", (view) => { loose(view.news.faults[0]).extra = 1; });
  refusedAt("news.items", "empty", (view) => { view.news.items = fixture("news").news.items; });
});

test("a feed timestamp the feed left empty is read as null; an empty string is still refused", () => {
  const view = fixture("news");
  view.news.items[0].details.raw = null;
  assert.equal(deskRefusal(view), null);
  refusedAt("news.items[0].details", "news", (one) => { loose(one.news.items[0].details).raw = ""; });
});

test("a summary is counted in characters, as the server cuts it: an emoji is one", () => {
  const view = fixture("news");
  view.news.items[0].summary = `${"😀".repeat(10)}${"x".repeat(225)}`;  // 235 characters, 245 UTF-16 units.
  assert.equal(deskRefusal(view), null);
  refusedAt("news.items[0].summary", "news", (one) => {
    one.news.items[0].summary = `${"😀".repeat(10)}${"x".repeat(231)}`;  // 241 characters.
  });
  refusedAt("news.items[0].summary", "news", (one) => { one.news.items[0].summary = ""; });
});

test("every nullable text the server serves: null is read, an empty string is refused", () => {
  type Change = (view: DeskView, value: null | "") => void;
  const followless = area.items.findIndex((one) => !one.follow);
  const fields: [string, Change][] = [
    ["news.items[0].summary", (view, value) => { loose(view.news.items[0]).summary = value; }],
    ["news.items[0].details", (view, value) => { loose(view.news.items[0].details).raw = value; }],
    ["news.items[0].details", (view, value) => { loose(view.news.items[0].details).element = value; }],
    ["news.items[0].details", (view, value) => { loose(view.news.items[0].details).note = value; }],
    ["news.items[0].details", (view, value) => { loose(view.news.items[0].details).credit = value; }],
    ["news.items[0].details", (view, value) => { loose(view.news.items[0].details).terms_url = value; }],
    ["news.items[0]", (view, value) => { loose(view.news.items[0]).updated_at = value; }],
    [`news.items[${followless}].internal_path`, (view, value) => {
      loose(view.news.items[followless]).internal_path = value; }],
    ["news.older[0].details", (view, value) => { loose(view.news.older[0].details).raw = value; }],
    ["news.rules", (view, value) => { loose(view.news.rules).version = value; }],
    ["news.rules", (view, value) => { loose(view.news.rules).problem = value; }],
    ["news.faults[0]", (view, value) => { loose(view.news.faults[0]).family = value; }],
    ["news.sources[0]", (view, value) => { loose(view.news.sources[0]).requested_at = value; }],
    ["news.sources[0]", (view, value) => { loose(view.news.sources[0]).reason = value; }],
  ];
  for (const [place, change] of fields) {
    const view = fixture("news");
    change(view, null);
    assert.equal(deskRefusal(view), null, `${place} as null`);
    refusedAt(place, "news", (one) => change(one, ""));
  }
});

test("astral characters near each limit are read: a title of 300, a summary of 240, a credit", () => {
  const view = fixture("news");
  const one = view.news.items[0];
  one.title = `${"📈".repeat(150)}${"t".repeat(150)}`;  // event_inbox.MAX_TITLE characters, 450 UTF-16 units.
  one.summary = `${"🌍".repeat(40)}${"s".repeat(199)}…`;  // 240 characters with the ellipsis.
  one.details.credit = `Synthetic credit ${"𝐀".repeat(60)}`;
  one.short_name = "Synthetic 📰";
  assert.equal(deskRefusal(view), null);
});

test("an unknown filter in the address falls back to the default view", () => {
  assert.deepEqual(filterFromQuery("?type=bogus&topic=nothing&publisher=x", area), NO_NEWS_FILTER);
  assert.deepEqual(filterFromQuery("", area), NO_NEWS_FILTER);
});

test("a known filter is read from the address and written back", () => {
  const filter = filterFromQuery("?type=news&topic=trade&publisher=Synthetic%20Ledger", area);
  assert.deepEqual(filter, { type: "news", topic: "trade", publisher: "Synthetic Ledger" });
  assert.deepEqual(filterFromQuery(queryOf(filter), area), filter);
  assert.equal(queryOf(NO_NEWS_FILTER), "");
  assert.equal(queryOf({ ...NO_NEWS_FILTER, type: "official" }), "?type=official");
  assert.equal(filterFromQuery("?topic=other", area).topic, "other");
});

test("the first view holds 8, at most 2 per publisher, without hidden publishers", () => {
  const { shown, more } = firstView(area.items, NO_NEWS_FILTER, area);
  assert.ok(shown.length <= 8 && !shown.some((one) => one.default_hidden));
  assert.ok(Object.values(countBy(shown, (one) => one.publisher)).every((n) => n <= 2));
  assert.equal(shown.length, 6);
  assert.ok(more.every((one) => !one.default_hidden));
  assert.equal(more.length, 1);  // The third Ledger report waits.
});

test("a chosen filter lifts the per-publisher limit and shows hidden publishers", () => {
  const ledger = { ...NO_NEWS_FILTER, publisher: "Synthetic Ledger" };
  assert.equal(firstView(area.items, ledger, area).shown.length, 3);
  const hidden = { ...NO_NEWS_FILTER, publisher: "TechCrunch" };
  assert.deepEqual(firstView(area.items, hidden, area).shown.map((one) => one.publisher), ["TechCrunch"]);
  const news = firstView(area.items, { ...NO_NEWS_FILTER, type: "news" }, area);
  assert.equal(news.shown.length, 7);  // Hidden TechCrunch is included, and 8 is still the most.
  assert.equal(applyFilter(area.items, { ...NO_NEWS_FILTER, type: "company" }).length, 1);
  assert.equal(applyFilter(area.items, { ...NO_NEWS_FILTER, topic: "other" }).length, 0);
});

test("dates: day and month, the time only within 48 hours, never 23:59 for a dated entry", () => {
  assert.equal(dateLabel(item({ at: "2026-11-11T23:59:59+00:00", at_basis: "dated" }), NOW), "11 Nov");
  assert.equal(dateLabel(item({ at: "2026-11-16T17:45:00+00:00", at_basis: "published" }), NOW), "16 Nov · 17:45 UTC");
  assert.equal(dateLabel(item({ at: "2026-11-12T10:00:00+00:00", at_basis: "published" }), NOW), "12 Nov");
  assert.equal(dateLabel(item({ at: "2025-12-16T10:00:00+00:00", at_basis: "published" }), NOW), "16 Dec 2025");
  assert.equal(dateLabel(item({ at_basis: "first_seen", first_seen_at: "2026-11-16T20:17:00+00:00" }), NOW),
    "date not stated · found 16 Nov");
});

test("a stated time later than the first sighting reads as such, never as \"date not stated\"", () => {
  const later = item({ at_basis: "first_seen", first_seen_at: "2026-11-16T20:17:00+00:00",
    details: { ...area.items[1].details, raw: "Fri, 20 Nov 2026 09:00:00 GMT", stated_later: true } });
  assert.equal(dateLabel(later, NOW), "found 16 Nov · stated time later");
  const view = fixture("news");
  const one = view.news.items[0];
  Object.assign(one, { at_basis: "first_seen" });
  Object.assign(one.details, { raw: "Fri, 20 Nov 2026 09:00:00 GMT", stated_later: true });
  assert.equal(deskRefusal(view), null);
  refusedAt("news.items[0].details.stated_later", "news", (changed) => {
    Object.assign(changed.news.items[0], { at_basis: "published" });
    changed.news.items[0].details.stated_later = true;
  });
  refusedAt("news.items[0].details.stated_later", "news", (changed) => {
    Object.assign(changed.news.items[0], { at_basis: "first_seen" });
    Object.assign(changed.news.items[0].details, { raw: null, stated_later: true });
  });
  refusedAt("news.items[0].details.stated_later", "news", (changed) => {
    loose(changed.news.items[0].details).stated_later = "yes";
  });
  refusedAt("news.items[0].details", "news", (changed) => {
    delete loose(changed.news.items[0].details).stated_later;
  });
});

test("the older line counts and spans the publication dates", () => {
  const at = (when: string) => item({ at: when });
  const many = Array.from({ length: 24 }, () => at("2026-03-01T10:00:00+00:00"))
    .concat([at("2025-12-16T10:00:00+00:00"), at("2026-11-01T10:00:00+00:00")]);
  assert.equal(olderLine(many),
    "26 older releases arrived with recent refreshes · published 16 Dec 2025 – 1 Nov 2026");
  assert.equal(olderLine([at("2026-10-12T15:00:00+00:00")]),
    "1 older release arrived with recent refreshes · published 12 Oct 2026");
  assert.equal(olderLine([]), "");
});

test("the older line says matching when a filter is chosen", () => {
  const one = item({ at: "2026-10-12T15:00:00+00:00" });
  assert.equal(olderLine([one, one], true),
    "2 older matching releases arrived with recent refreshes · published 12 Oct 2026");
  assert.equal(olderLine([one], true), "1 older matching release arrived with recent refreshes · published 12 Oct 2026");
});

test("found and updated: the first sighting and the current version's day", () => {
  assert.equal(dayLabel("2026-11-12T10:00:00+00:00", NOW), "12 Nov");
  assert.equal(dayLabel("2025-11-12T10:00:00+00:00", NOW), "12 Nov 2025");
  assert.equal(foundLabel(item({ first_seen_at: "2026-11-16T20:17:00+00:00" }), NOW), "found 16 Nov");
  assert.equal(foundLabel(item({ first_seen_at: "2025-12-30T20:17:00+00:00" }), NOW), "found 30 Dec 2025");
  assert.equal(updatedLabel(item({ updated_at: null }), NOW), null);
  assert.equal(updatedLabel(item({ updated_at: "2026-11-15T08:00:00+00:00" }), NOW), "Updated 15 Nov");
});

test("the type tag's words and a kind in lower case, an acronym kept", () => {
  assert.deepEqual(TYPE_WORDS, { official: "Official", news: "News", company: "Company" });
  assert.equal(lowerFirst("Statistical release"), "statistical release");
  assert.equal(lowerFirst("FOMC statement"), "FOMC statement");
  assert.equal(lowerFirst("analysis"), "analysis");
  assert.equal(lowerFirst(""), "");
});

test("at most three fault lines in served order, then the rules problem; the rest counted", () => {
  const fault = (n: number) => ({ kind: `k${n}`, family: "official-feeds", sources: [], text: `Fault ${n}.` });
  const with_ = (faults: number[], problem: string | null): NewsArea => ({ ...area, faults: faults.map(fault),
    rules: { ...area.rules, problem } });
  assert.deepEqual(faultLines(with_([], null)), { lines: [], more: 0 });
  assert.deepEqual(faultLines(with_([1], "The list cannot be read.")), { lines: [{ kind: "k1", text: "Fault 1." },
    { kind: "rules", text: "The list cannot be read." }], more: 0 });
  const many = faultLines(with_([1, 2, 3, 4, 5], "The list cannot be read."));
  assert.deepEqual(many.lines.map((line) => line.kind), ["k1", "k2", "k3"]);
  assert.equal(many.more, 3);
  assert.equal(faultLines(area).lines[0].text, area.faults[0].text);
  // A regions file that cannot be read is one more line, after the rules problem (spec 5; the plan's Review Focus 1).
  const regions = "regions: the file cannot be read as JSON";
  assert.deepEqual(faultLines({ ...with_([1], "The list cannot be read."), regions_problem: regions }).lines.slice(1), [
    { kind: "rules", text: "The list cannot be read." }, { kind: "regions", text: regions }]);
  assert.equal(faultLines({ ...with_([], null), regions_problem: null }).lines.length, 0);
  // A manual event refused at load, or one that cannot be placed, is one more line, after the regions line (its reports
  // are listed on their own rows).
  const events = "The manual event synthetic-event could not be read: v2.json: members: expected a list. Its reports are "
    + "listed on their own rows.";
  assert.deepEqual(faultLines({ ...with_([1], null), regions_problem: regions, events_problem: events }).lines, [
    { kind: "k1", text: "Fault 1." }, { kind: "regions", text: regions }, { kind: "events", text: events }]);
  assert.deepEqual(faultLines({ ...with_([], null), regions_problem: null, events_problem: events }).lines,
    [{ kind: "events", text: events }]);
  assert.equal(faultLines({ ...with_([1, 2, 3], null), events_problem: events }).more, 1);
});

test("the sources listed only when chosen are counted apart from the default view", () => {
  const hidden = hiddenLine(area.items);
  assert.deepEqual(hidden, { count: 1,
    text: "1 item from TechCrunch is listed only when its type or publisher is chosen." });
  const two = [...area.items, { ...area.items.find((one) => one.default_hidden)!, id: "prnewswire-business:1", short_name: "PR Newswire" }];
  assert.equal(hiddenLine(two)?.text,
    "2 items from TechCrunch and PR Newswire are listed only when their type or publisher is chosen.");
  assert.equal(hiddenLine(area.items.filter((one) => !one.default_hidden)), null);
});

test("the type switch counts what each choice lists: All agrees with Latest's count in the default view", () => {
  const listed = (filter: typeof NO_NEWS_FILTER) => {
    const { shown, more } = firstView(area.items, filter, area);
    return shown.length + more.length;
  };
  const counts = typeCounts(area.items, NO_NEWS_FILTER);
  assert.equal(counts[""], area.items.length - 1);  // TechCrunch is listed only when chosen; the hidden line counts it.
  assert.equal(counts[""], listed(NO_NEWS_FILTER));
  assert.equal(hiddenLine(area.items)?.count, 1);
  assert.deepEqual({ official: counts.official, news: counts.news, company: counts.company }, area.facets.types);
  for (const type of ["official", "news", "company"] as const) {
    assert.equal(counts[type], listed({ ...NO_NEWS_FILTER, type }), type);
  }
  // A chosen type keeps All at what choosing All lists; a chosen publisher counts the filtered set.
  assert.equal(typeCounts(area.items, { ...NO_NEWS_FILTER, type: "official" })[""], counts[""]);
  const tech = typeCounts(area.items, { ...NO_NEWS_FILTER, publisher: "TechCrunch" });
  assert.deepEqual(tech, { "": 1, official: 0, news: 1, company: 0 });
  const ledger = { ...NO_NEWS_FILTER, publisher: "Synthetic Ledger" };
  assert.equal(typeCounts(area.items, ledger)[""], listed(ledger));
});

test("the view of a list: a filter applies, and the default view leaves out the hidden sources", () => {
  assert.ok(isDefault(NO_NEWS_FILTER) && !isDefault({ ...NO_NEWS_FILTER, topic: "trade" }));
  assert.equal(inView(area.items, NO_NEWS_FILTER).length, area.items.length - 1);
  assert.equal(inView(area.items, { ...NO_NEWS_FILTER, type: "news" }).length, 7);
  assert.deepEqual(inView(area.older, { ...NO_NEWS_FILTER, type: "official" }).map((one) => one.short_name),
    ["EIA", "EIA"]);
});

test("a stories fault without a family is read and shown, its items still listed; an unknown family is refused", () => {
  const view = fixture("news");
  view.news.faults.push({ kind: "stories", family: null, sources: [],
    text: "Story groups could not be read; reports are listed one by one." });
  assert.equal(deskRefusal(view), null);
  assert.equal(firstView(view.news.items, NO_NEWS_FILTER, view.news).shown.length, 6);
  assert.deepEqual(faultLines(view.news).lines, [{ kind: "stale", text: area.faults[0].text },
    { kind: "stories", text: "Story groups could not be read; reports are listed one by one." }]);
  refusedAt("news.faults[0]", "news", (one) => { loose(one.news.faults[0]).family = "fuel-prices"; });
  refusedAt("news.faults[0]", "news", (one) => { loose(one.news.faults[0]).kind = "guessed"; });
  refusedAt("news.faults[0]", "news", (one) => { loose(one.news.faults[0]).text = ""; });
  refusedAt("news.faults[0]", "news", (one) => { loose(one.news.faults[0]).sources = [1]; });
});

test("a Desk whose news cannot be read: read, Latest says so in its sentence, the other areas still render", () => {
  const view = fixture("news-unreadable");
  assert.equal(deskRefusal(view), null);
  const news = view.news;
  assert.deepEqual(latestBody(news, NO_NEWS_FILTER),
    { kind: "problem", text: "The news could not be read on this machine (OSError)." });
  assert.deepEqual(faultLines(news), { lines: [], more: 0 });
  assert.equal(hiddenLine(news.items), null);
  assert.equal(firstView(news.items, NO_NEWS_FILTER, news).shown.length, 0);
  // The feeds' own records still give the official family its time; the publisher feeds are not read here.
  assert.equal(headerRetrieval(familyRetrievals(view.status.families, news.sources)),
    "Last retrieved: official feeds 11 Nov, 15:00 UTC");
  // My tracking and the sources fold are read apart from the news.
  const analyses = view.status.families.find((family) => family.id === "analyses");
  const tracking = trackingOf(view.follow_ups, analyses, view.today);
  assert.equal(view.follow_ups.threads.state, "ready");
  assert.equal(tracking.open, view.follow_ups.threads.items.length + view.follow_ups.chains.items.length
    + view.follow_ups.hypotheses.items.length);
  assert.ok(tracking.open >= 1);
  assert.equal(view.status.families.find((family) => family.id === "official-feeds")?.state, "current");
  assert.ok(attentionNames(view.status.families).length > 0);  // The fold's summary still counts what needs attention.
  refusedAt("news.problem", "news-unreadable", (one) => { one.news.problem = null; });
  refusedAt("news.items", "news-unreadable", (one) => { one.news.items = fixture("news").news.items; });
});

test("Latest's body follows the area: never refreshed, nothing in the window, no match, or the list", () => {
  assert.deepEqual(latestBody(fixture("empty").news, NO_NEWS_FILTER), { kind: "never_refreshed" });
  assert.deepEqual(latestBody({ ...area, items: [] }, NO_NEWS_FILTER), { kind: "window_empty" });
  assert.deepEqual(latestBody(area, NO_NEWS_FILTER), { kind: "list", count: area.items.length - 1 });
  assert.deepEqual(latestBody(area, { ...NO_NEWS_FILTER, topic: "other" }), { kind: "filtered_empty" });
  assert.deepEqual(latestBody(area, { ...NO_NEWS_FILTER, publisher: "TechCrunch" }), { kind: "list", count: 1 });
});

test("the reader refuses desk-view-0.4 and reads the home's desk with its regions, record kinds and older counts", () => {
  const old = fixture("home");
  old.view_version = "desk-view-0.4";
  assert.equal(deskRefusal(old), "view_version: is not the version this page reads");
  const home = fixture("home");
  assert.equal(deskRefusal(home), null);
  assert.equal(home.news.scopes.length, 4);
  assert.deepEqual(home.news.items.map((one) => one.record).filter((kind, at, all) => all.indexOf(kind) === at).sort(),
    ["event", "inbox", "publisher"]);
  const imported = home.news.older.find((one) => one.record === "imported")!;
  assert.equal(imported.at_basis, "listing");
  assert.equal(typeof imported.details.import_label, "string");
  refusedAt("news.items[0].region", "home", (view) => { loose(view.news.items[0]).region = { code: "fr" }; });
  refusedAt("news.items[0].record", "home", (view) => { loose(view.news.items[0]).record = "wire"; });
  refusedAt("news.facets.publishers[0]", "home", (view) => { delete loose(view.news.facets.publishers[0]).older; });
  refusedAt("news.facets.topics[0]", "home", (view) => { loose(view.news.facets.topics[0]).older = -1; });
  refusedAt("news.scopes[0]", "home", (view) => { view.news.scopes[0].status = "guessed" as "proposed"; });
  refusedAt("news.regions_problem", "home", (view) => { loose(view.news).regions_problem = ""; });
  refusedAt("news.events_problem", "home", (view) => { loose(view.news).events_problem = ""; });
  refusedAt("news", "home", (view) => { delete loose(view.news).events_problem; });
  refusedAt("news.items[0].details", "home", (view) => { delete loose(view.news.items[0].details).stated_day; });
  refusedAt("news.items[0].details", "home", (view) => { view.news.items[0].details.stated_day = "21 Nov 2026"; });
  refusedAt("news.items[0].details.stated_later", "home", (view) => { view.news.items[0].details.stated_day = "2026-11-21"; });
  const undated = home.news.items.find((one) => one.undated)!;
  assert.equal(undated.at_basis, "first_seen");
});

test("a manual event's row is read strictly: its own fields, its times and chain, and each report line inside it", () => {
  const home = fixture("home");
  const at = home.news.items.findIndex((one) => one.record === "event");
  assert.ok(at >= 0, "the home's desk holds a manual event");
  const place = `news.items[${at}]`;
  const event = (view: DeskView) => loose(view.news.items[at]);
  const part = (view: DeskView, key: string) => loose(event(view)[key]);
  const line = (view: DeskView, list: string, number: number) => (event(view)[list] as Record<string, unknown>[])[number];
  // An extra or a missing key, of the row and of each of its parts.
  refusedAt(place, "home", (view) => { event(view).extra = 1; });
  refusedAt(place, "home", (view) => { delete event(view).chain; });
  refusedAt(place, "home", (view) => { delete event(view).times; });
  refusedAt(`${place}.times`, "home", (view) => { part(view, "times").extra = null; });
  refusedAt(`${place}.update`, "home", (view) => { part(view, "update").extra = null; });
  refusedAt(`${place}.chain`, "home", (view) => { delete part(view, "chain").path; });
  refusedAt(`${place}.members[0]`, "home", (view) => { line(view, "members", 0).extra = 1; });
  refusedAt(`${place}.background[1]`, "home", (view) => { line(view, "background", 1).extra = 1; });
  refusedAt(`${place}.background[1].item`, "home", (view) => { loose(line(view, "background", 1).item).extra = 1; });
  // The row names one event: its id, entry id, source and page agree, it is a published date with no region.
  refusedAt(place, "home", (view) => { event(view).path = "/events/event/another-event"; });
  refusedAt(place, "home", (view) => { event(view).source = "manual-event:another-event"; });
  refusedAt(place, "home", (view) => { event(view).entry_id = "event:another-event"; });
  refusedAt(place, "home", (view) => { event(view).region = { code: "us" }; });
  refusedAt(place, "home", (view) => { event(view).undated = true; });
  refusedAt(`${place}.version`, "home", (view) => { event(view).version = 3; });  // of 2
  refusedAt(`${place}.version`, "home", (view) => { event(view).version = 0; });
  refusedAt(`${place}.topics[0]`, "home", (view) => { delete loose((event(view).topics as unknown[])[0]).terms; });
  // Its update is a derived reason with its date and words; its times are instants and days or null.
  refusedAt(`${place}.update`, "home", (view) => { part(view, "update").reason = "typed by hand"; });
  refusedAt(`${place}.update`, "home", (view) => { part(view, "update").on = "17 Nov 2026"; });
  refusedAt(`${place}.update`, "home", (view) => { part(view, "update").what = ""; });
  refusedAt(`${place}.times`, "home", (view) => { loose(part(view, "times").published).first = "28 Oct"; });
  refusedAt(`${place}.times`, "home", (view) => { loose(part(view, "times").observed).price = "2026-11-03T00:00:00Z"; });
  refusedAt(`${place}.times`, "home", (view) => { part(view, "times").retrieved = ""; });
  // Its chain is the chain page of the chain it names.
  refusedAt(`${place}.chain`, "home", (view) => { part(view, "chain").path = "/events/chains/another-chain"; });
  refusedAt(`${place}.chain`, "home", (view) => { part(view, "chain").version = 0; });
  refusedAt(`${place}.faults`, "home", (view) => { event(view).faults = [""]; });
  // A report inside it is a feed item read as on its own row; one the event cannot vouch for is its state line.
  refusedAt(`${place}.members[0].link`, "home", (view) => { line(view, "members", 0).link = "http://www.eia.gov/x"; });
  refusedAt(`${place}.background[1]`, "home", (view) => { line(view, "background", 1).state = "not_held"; });
  refusedAt(`${place}.background[1]`, "home", (view) => { line(view, "background", 1).role = "core"; });
  refusedAt(`${place}.background[1]`, "home", (view) => {  // a report the feed does not list carries no item
    Object.assign(line(view, "background", 1), { state: "not_listed", title: "SYNTHETIC pinned title" }); });
  refusedAt(`${place}.background[1].title`, "home", (view) => {  // one the event cannot vouch for has no title
    line(view, "background", 1).title = "SYNTHETIC pinned title"; });
  refusedAt(`${place}.background[1].title`, "home", (view) => {  // one the feed does not list shows its pinned title
    Object.assign(line(view, "background", 1), { state: "not_listed", item: null }); });
  refusedAt(`${place}.times`, "home", (view) => { loose(part(view, "times").published).count = 0; });
  refusedAt(`${place}.background[1]`, "home", (view) => {  // the item is that very report
    loose(line(view, "background", 1).item).entry_id = "eia-todayinenergy:00000000000000000000"; });
  const unlisted = fixture("home");
  Object.assign(line(unlisted, "background", 1), { state: "not_listed", title: "SYNTHETIC pinned title", item: null });
  assert.equal(deskRefusal(unlisted), null);
  const lone = fixture("home");
  Object.assign(line(lone, "background", 1), { item: null });
  Object.assign(event(lone), { update: null, times: { published: { first: null, last: null, count: 0 },
    observed: { price: null, weekly: null }, retrieved: null } });
  assert.equal(deskRefusal(lone), null);
  // Older events read an event row the same way.
  const older = fixture("home");
  older.news.older.push(older.news.items.splice(at, 1)[0]);
  assert.equal(deskRefusal(older), null);
  refusedAt(`news.older[${older.news.older.length - 1}]`, "home", (view) => {
    const moved = view.news.items.splice(at, 1)[0];
    loose(moved).extra = 1;
    view.news.older.push(moved);
  });
});

test("the first view: an event row is its own source and counts toward no publisher's two rows", () => {
  const home = fixture("home").news;
  const event = home.items.find((one) => one.record === "event")!;
  const eia = home.items.find((one) => one.publisher === "U.S. Energy Information Administration")!;
  const report = (id: string) => ({ ...eia, id, entry_id: id });
  const listed = [report("eia:1"), report("eia:2"), event, report("eia:3")];
  assert.deepEqual(firstView(listed, NO_NEWS_FILTER, home).shown.map((one) => one.id), ["eia:1", "eia:2", event.id]);
  // Two events are two sources: neither holds the other back.
  const another = { ...event, id: "event:another-event", entry_id: "event:another-event", source: "manual-event:another-event" };
  const third = { ...event, id: "event:third-event", entry_id: "event:third-event", source: "manual-event:third-event" };
  assert.equal(firstView([event, another, third], NO_NEWS_FILTER, home).shown.length, 3);
  // A source listed only when chosen inside it does not hide the event in the default view.
  assert.ok(inView([event], NO_NEWS_FILTER).includes(event));
  assert.equal(hiddenLine([event]), null);
});

test("a region's fields agree: a series scope names its scope and status, an approved one its date, a tag its spelling", () => {
  const home = fixture("home");
  const at = home.news.items.findIndex((one) => one.region?.basis === "series_scope");
  assert.ok(at >= 0);
  const place = `news.items[${at}].region`;
  const region = (view: DeskView) => loose(view.news.items[at].region);
  refusedAt(place, "home", (view) => { region(view).scope = null; });
  refusedAt(place, "home", (view) => { region(view).status = null; });
  refusedAt(place, "home", (view) => { region(view).status = "approved"; });  // approved_on stays null
  refusedAt(place, "home", (view) => { region(view).approved_on = "2026-11-20"; });  // still proposed
  refusedAt(place, "home", (view) => { Object.assign(region(view), { status: "approved", approved_on: "20 Nov" }); });
  refusedAt(place, "home", (view) => { Object.assign(region(view), { basis: "publisher_tag", tag: null }); });
  refusedAt(place, "home", (view) => { Object.assign(region(view), { basis: "publisher_tag", tag: "USA" }); });  // scope kept
  const approved = fixture("home");
  Object.assign(region(approved), { status: "approved", approved_on: "2026-11-20" });
  assert.equal(deskRefusal(approved), null);
  const tagged = fixture("home");
  Object.assign(region(tagged), { basis: "publisher_tag", tag: "USA", scope: null, status: null, approved_on: null,
    definitions: [] });
  assert.equal(deskRefusal(tagged), null);
  // The scope lines of the sources fold agree the same way.
  refusedAt("news.scopes[0]", "home", (view) => { view.news.scopes[0].status = "approved"; });
  refusedAt("news.scopes[0]", "home", (view) => { view.news.scopes[0].approved_on = "2026-11-20"; });
  const line = fixture("home");
  Object.assign(line.news.scopes[0], { status: "approved", approved_on: "2026-11-20" });
  assert.equal(deskRefusal(line), null);
});
