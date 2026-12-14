// The Israel overview's reader and words (spec section 6 and 7): the reply of /api/israel (four SYNTHETIC captures in
// fixtures/israel-*.json) passes the fail-closed reader only with exactly its keys, and every fixed word is the spec's,
// each figure as its publisher wrote it. Nothing here requests anything.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { Refused } from "../src/deskChains.ts";
import { CREDIT_BEFORE, CREDIT_INFO, CREDIT_LICENCE, CREDIT_MIDDLE } from "../src/release.ts";
import { caseSeries, cpiSeries, dayWords, fxSeries, nearestIndex, readIsrael, SERIES_COLORS, type IsraelView }
  from "../src/israel.ts";
import {
  arithmeticLine, boiShown, creditLines, creditNote, decompositionHeading, decompositionNote, decompositionRows, definitionLine,
  fxStripNote, fxSubLine, nextReleaseLine, nextReleaseQuote, notesLine, NOT_CONNECTED, permissionLine, ratioLine, scopeLabel, sourceRows, tileLines,
  uncertainties, WORDS,
} from "../src/israelText.ts";
import { REFUSED, wordsOf } from "./israelWords.ts";

const NAMES = ["full", "no-boi", "never", "faults"] as const;
const raw = (name: string): any => JSON.parse(readFileSync(new URL(`./fixtures/israel-${name}.json`, import.meta.url), "utf8"));
const view = (name: string): IsraelView => readIsrael(raw(name));
test("the optional history summary accepts counts only and validates spans and comparisons", () => {
  const reply = raw("full");
  reply.synthetic = false;
  const row = { state: "ok", first: "2030-10", last: "2030-12", held: 2, gaps: 1, revised: 1,
    omissions: 0, conflicts: 0, compared: 2, agree: 1, differences: ["2030-10"], excluded: 0 };
  reply.history = { "120010": row, "140690": row, "110045": row };
  assert.deepEqual(readIsrael(reply).history?.["120010"], row);
  for (const change of [{ held: 3 }, { agree: 2 }, { gaps: -1 }, { last: "2029-01" }, { value: "999" },
    { differences: ["2029-01"] }, { state: "unreadable" }]) {
    reply.history["120010"] = { ...row, ...change };
    assert.throws(() => readIsrael(reply), Refused);
  }
});
const PERMISSION = "The Bank of Israel's terms require its prior written consent to copy or publish its content. Consent has "
  + "not been sought or given. These rates are stored and shown for the owner's personal research use only, by the owner's "
  + "decision; this is not the Bank of Israel's authorization.";

/** Every place a reply holds an object, as a path, so each can be refused with an extra and with a missing key. */
const PLACES: string[][] = [
  [], ["sources"], ["sources", "cbs:120010"], ["sources", "boi:RER_USD_ILS", "fixing"], ["sources", "boi:RER_USD_ILS", "permission"],
  ["sources", "cbs:120010", "terms", "0"], ["next_cbs_release"], ["next_cbs_release", "source"], ["cpi"], ["cpi", "120010"],
  ["cpi", "120010", "last_success"], ["cpi", "120010", "last_success", "counts"], ["cpi", "120010", "months", "0"],
  ["cpi", "120010", "credit"], ["cpi", "140690", "credit"],
  ["fx"], ["fx", "RER_USD_ILS"], ["fx", "RER_USD_ILS", "last_success"], ["fx", "RER_USD_ILS", "days", "0"], ["brent"],
  ["brent", "snapshot"], ["brent", "days", "0"], ["case"], ["case", "months", "0"], ["case", "months", "3", "figures"],
  ["case", "months", "3", "figures", "dollar"], ["case", "months", "3", "change"], ["case", "indexed"], ["case", "indexed", "dollar", "0"],
  ["case", "latest"], ["case", "latest", "figures"], ["case", "ratio"], ["content"], ["content", "review"], ["content", "arithmetic"],
  ["content", "rule"], ["content", "estimates", "0"], ["content", "hypotheses", "0"],
];
const at = (root: any, path: string[]) => path.reduce((value, key) => value[key], root);

test("reads each fixture and refuses an extra key", () => {
  for (const name of NAMES) {
    const read = view(name);
    assert.equal(read.view_version, "israel-view-0.1");
    assert.equal(read.provider_called, false);
    assert.equal(read.synthetic, true);
  }
  assert.equal(view("never").next_cbs_release, null);
  const twoBases = raw("full").cpi["120010"].months.find((month: any) => month.release_document !== null);
  assert.ok(twoBases, "the full fixture holds a month with a release document");
  const kept: string[] = [];
  for (const path of PLACES) {
    const extra = raw("full");
    at(extra, path).surplus = 1;
    assert.throws(() => readIsrael(extra), Refused, `an extra key at ${path.join(".") || "the top"} is refused`);
    const keys = Object.keys(at(raw("full"), path));
    const missing = raw("full");
    delete at(missing, path)[keys[keys.length - 1]];
    assert.throws(() => readIsrael(missing), Refused, `a missing key at ${path.join(".") || "the top"} is refused`);
    kept.push(path.join("."));
  }
  assert.equal(kept.length, PLACES.length);
  const refuse = (name: string, change: (copy: any) => void) => {
    const copy = raw(name);
    change(copy);
    assert.throws(() => readIsrael(copy), Refused, name);
  };
  refuse("full", (copy) => { copy.view_version = "israel-view-0.2"; });
  refuse("full", (copy) => { copy.provider_called = true; });
  refuse("full", (copy) => { copy.cpi["120010"].state = "fine"; });
  refuse("full", (copy) => { copy.cpi["120010"].months[1].value = 104.1; });
  refuse("full", (copy) => { copy.cpi["120010"].months[1].percent_year = "2,5"; });
  refuse("full", (copy) => { copy.cpi["120010"].months.reverse(); });
  refuse("full", (copy) => { copy.fx.RER_USD_ILS.scope = "public"; });
  refuse("full", (copy) => { copy.fx.RER_USD_ILS.days[0].day = "2025-9-1"; });
  refuse("full", (copy) => { copy.case.definition = "Brent in shekels: the average shekel price."; });
  refuse("full", (copy) => { copy.case.ratio.scope = "cbs_open_licence_assumption"; });
  refuse("full", (copy) => { copy.next_cbs_release.at_utc = "later"; });
  refuse("full", (copy) => { copy.next_cbs_release.kind = "published"; });
  refuse("full", (copy) => { copy.content.arithmetic.text = "Brent in shekels changed."; });
  refuse("full", (copy) => { copy.content.review.state = "reviewed"; });
  refuse("full", (copy) => { delete copy.sources["eia:RBRTE"]; });
  refuse("full", (copy) => { copy.faults = [{ part: "brent", state: "failed" }]; });
  refuse("full", (copy) => { copy.brent.scope = "personal_research_use"; });
  assert.throws(() => readIsrael(null), Refused);
  assert.throws(() => readIsrael([]), Refused);
});

test("the reader accepts the public tree's state: no source record and no case content, with no fault", () => {
  const copy = raw("never");
  copy.sources = {};
  copy.content = null;
  const demo = readIsrael(copy);
  assert.deepEqual(demo.sources, {});
  assert.equal(demo.content, null);
  assert.equal(demo.faults.length, 0);
  assert.deepEqual(creditLines(demo), []);
  const rows = sourceRows(demo);
  assert.equal(rows.length, 6);
  for (const row of rows) {
    assert.doesNotMatch(row.terms, /licence 2\.1|Terms of Use/, "no wording from the source record");
  }
  assert.ok(tileLines(demo).every((tile) => tile.state === "never_refreshed"));
  assert.equal(WORDS.notesMissing, "The case's notes are not on this server.");
  assert.equal(nextReleaseLine(demo.next_cbs_release), "No later CPI release is held in CBS's printed schedule on this server.");
  // a source record holding some of its six keys is not the empty state
  const partial = raw("never");
  delete partial.sources["eia:RBRTE"];
  assert.throws(() => readIsrael(partial), Refused);
});

test("the ratio line is the ratio, not the gap", () => {
  const full = view("full");
  // November 2025 is the first month both inputs cover in full (the SYNTHETIC Brent starts on Thursday 2 October)
  assert.equal(full.case.indexed?.months[0], "2025-11");
  assert.equal(ratioLine(full.case), "Shekels per dollar since Nov 2025: −1.2%. That is the ratio of the two lines, not the gap "
    + "between them.");
  // 120 and 132 stand 12 points apart while the currency moved 10%: the words give the ratio only
  const edited = raw("full");
  edited.case.ratio.shown = "-5.7";
  edited.case.indexed.dollar[11].shown = "120.0";
  edited.case.indexed.shekels[11].shown = "132.0";
  const line = ratioLine(readIsrael(edited).case);
  assert.equal(line, "Shekels per dollar since Nov 2025: −5.7%. That is the ratio of the two lines, not the gap between them.");
  assert.doesNotMatch(line, /12\.0|points/);
  assert.equal(ratioLine(view("no-boi").case), null);
});

test("the next release line is a plan", () => {
  const next = view("full").next_cbs_release;
  assert.ok(next);
  assert.equal(nextReleaseLine(next), "Next CPI release on CBS's printed schedule: Tue 15 Dec 2026, 18:30 Israel time "
    + "(a plan, not a publication time).");
  const quote = nextReleaseQuote(next);
  assert.ok(quote);
  assert.match(quote.quote, /^“The price indices will be published .*”$/);
  assert.equal(quote.attribution, "CBS release 362/2026");
  assert.equal(quote.url, next.source.url);
  assert.equal(nextReleaseLine(null), "No later CPI release is held in CBS's printed schedule on this server.");
  assert.equal(nextReleaseQuote(null), null);
  assert.doesNotMatch(nextReleaseLine(next), REFUSED);
});

test("boi parts carry the scope and the permission line", () => {
  const full = view("full");
  const tiles = tileLines(full);
  assert.deepEqual(tiles.map((tile) => tile.key), ["cpi:120010", "cpi:140690", "cpi:110045", "fx:RER_USD_ILS", "fx:RER_EUR_ILS"]);
  assert.deepEqual(tiles.map((tile) => tile.scope), [null, null, null, "Personal research use", "Personal research use"]);
  assert.equal(permissionLine(full.fx), PERMISSION);
  assert.equal(scopeLabel("personal_research_use"), "Personal research use");
  assert.equal(scopeLabel("personal_and_private_demo"), "Personal use and private demonstration");
  assert.equal(scopeLabel("cbs_open_licence_assumption"), "CBS open licence (the owner's reading)");
  assert.equal(WORDS.caseScope, "Personal research use (uses BoI rates)");
  assert.equal(full.case.scope, "personal_research_use");
  assert.equal(full.case.latest?.scope, "personal_research_use");
  assert.equal(full.case.ratio?.scope, "personal_research_use");
  const usd = tiles[3];
  assert.equal(usd.figure, "3.605");
  assert.ok(usd.meta.some((part) => part === "Bank of Israel RER_USD_ILS"));
  assert.equal(usd.dates[1].text, "How BoI sets this rate: see The shekel.");
  const rows = sourceRows(full);
  assert.deepEqual(rows.filter((row) => row.scope === "Personal research use").map((row) => row.key),
    ["fx:RER_USD_ILS", "fx:RER_EUR_ILS"]);
  assert.throws(() => scopeLabel("public" as never));
});

test("the three times of a tile stay apart", () => {
  const [general, fuel, , usd] = tileLines(view("full"));
  assert.equal(general.figure, "2.8%");
  assert.deepEqual(general.dates.map((date) => date.kind), ["observation", "publication", "retrieval"]);
  assert.match(general.dates[0].text, /^Index month /);
  assert.equal(fuel.dates[1].text.startsWith("CBS release dated ") || fuel.dates[1].text === "No CBS release document held", true);
  assert.deepEqual(usd.dates.map((date) => date.kind), ["observation", "sampling", "retrieval"]);
  assert.match(usd.dates[0].text, /^Rate day [A-Z][a-z]{2} \d{1,2} [A-Z][a-z]{2} \d{4}$/);
  assert.match(usd.dates[2].text, /^Retrieved .* UTC$/);
});

test("not connected words without boi", () => {
  const without = view("no-boi");
  const tiles = tileLines(without);
  for (const tile of tiles.slice(3)) {
    assert.equal(tile.figure, "—");
    assert.equal(tile.sub, "Not connected on this server.");
    assert.equal(tile.scope, null);
    assert.equal(tile.dates.length, 0);
  }
  assert.equal(tiles[0].state, "ok");
  assert.equal(without.case.reason, "No representative rates on this server.");
  assert.equal(without.case.latest, null);
  assert.equal(ratioLine(without.case), null);
  assert.deepEqual(decompositionRows(without.case.latest), []);
  const rows = sourceRows(without);
  assert.match(rows[3].lastRequest, /^Not connected on this server\.$/);
  const never = tileLines(view("never"));
  assert.equal(never[0].sub, "Not retrieved yet on this server.");
  const faults = tileLines(view("faults"));
  assert.equal(faults[0].figure.endsWith("%"), true);
  assert.match(faults[0].note ?? "", /last request failed; the values shown are from the last successful request/);
  assert.equal(faults[1].sub, "Its records cannot be read, so no value is listed.");
});

test("the decomposition rows show four lines with signs", () => {
  const latest = view("full").case.latest;
  const rows = decompositionRows(latest);
  assert.deepEqual(rows.map((row) => row.label), ["Brent in shekels", "from the dollar price of Brent", "from shekels per dollar",
    "from both together"]);
  assert.deepEqual(rows.map((row) => row.value), ["+3.1%", "+2.6 pp", "+0.4 pp", "0.0 pp"]);
  assert.deepEqual(rows.map((row) => row.kind), ["total", "part", "part", "part"]);
  assert.equal(decompositionHeading(latest), "Computed here · Oct 2026 against Sep 2026");
  assert.match(decompositionNote(latest) ?? "", /^₪304\.8 per barrel, ₪1\.92 per litre of crude: the month's average dollar price × the month's average rate, over 22 common days\. Rounded parts may not add to the rounded total\.$/);
  const edited = raw("full");
  edited.case.latest.change.shekels.shown = "-1.2";
  edited.case.latest.change.dollar.shown = "-1.5";
  edited.case.latest.change.rate.shown = "0.3";
  edited.case.latest.change.both.shown = "-0.0";
  const read = decompositionRows(readIsrael(edited).case.latest);
  assert.deepEqual(read.map((row) => row.value), ["−1.2%", "−1.5 pp", "+0.3 pp", "0.0 pp"]);
  const text = arithmeticLine(view("full").content!, latest);
  // the fixtures carry the SYNTHETIC case content (tests/fixtures/israel-content-synthetic), not the private case's words
  assert.equal(text, "SYNTHETIC arithmetic words: Brent in shekels changed by +3.1%: +2.6 points from the dollar price, "
    + "+0.4 points from shekels per dollar, 0.0 points from both together.");
  // a month Brent starts inside is not computed; the first computed month has no change: no rows, and the words say why
  const [september, october, first] = raw("full").case.months;
  assert.deepEqual([september.state, october.state, october.reason], ["not_computed", "not_computed",
    "Brent starts on 2 Oct 2025."]);
  assert.equal(first.month, "2025-11");
  assert.equal(first.change, null);
  assert.equal(first.reason, "No change: the month before was not computed.");
  assert.deepEqual(decompositionRows({ ...view("full").case.latest!, change: null }), []);
});

test("every fixed word is free of cause and forecast", () => {
  const strings: string[] = [...Object.values(WORDS).flat(),
    ...NOT_CONNECTED.flatMap((row) => [row.title, row.publisher, row.identifiers.join(" "), row.note, row.status]),
    definitionLine(), scopeLabel("personal_research_use"), scopeLabel("personal_and_private_demo"),
    scopeLabel("cbs_open_licence_assumption")];
  for (const name of NAMES) strings.push(...wordsOf(view(name)));
  assert.ok(strings.length > 200);
  for (const text of strings) assert.doesNotMatch(text, REFUSED, text);
  // the tag and the one exemption: CBS's own heading, quoted and attributed, and estimates[].quote
  const quote = nextReleaseQuote(view("full").next_cbs_release);
  assert.match(quote!.quote, /will be published/);
  assert.match(quote!.quote, /^“.*”$/);
});

test("the definition line names the product of averages", () => {
  assert.equal(definitionLine(), "Brent in shekels: the month's average dollar price × the month's average rate, over the days both "
    + "are held.");
  assert.equal(view("full").case.definition, definitionLine());
  assert.match(definitionLine(), /the month's average dollar price × the month's average rate/);
  assert.doesNotMatch(definitionLine(), /average shekel price/);
});

test("no target range is read until a verified record and its contract exist", () => {
  for (const name of NAMES) {
    for (const record of Object.values(view(name).sources)) assert.equal(record.target_range, null, `${name} ${record.key}`);
  }
  // any value but none is refused, a well-formed SYNTHETIC shape included, on every record
  const shaped = { low: "1", high: "3", quote: "SYNTHETIC invented words", url: "https://example.invalid/target", read_on: "2026-12-14" };
  for (const key of ["cbs:120010", "cbs:140690", "boi:RER_USD_ILS", "eia:RBRTE"]) {
    for (const value of [shaped, { low: "1", high: "3" }, {}, [], "1-3", 0, false]) {
      const copy = raw("full");
      copy.sources[key].target_range = value;
      assert.throws(() => readIsrael(copy), Refused, `${key} ${JSON.stringify(value)}`);
    }
  }
});

test("the not-connected list names five datasets with their identifiers", () => {
  assert.equal(NOT_CONNECTED.length, 5);
  assert.deepEqual(NOT_CONNECTED.map((row) => row.title), ["Policy rate and decisions", "Regulated 95-octane price and its components",
    "Imports, exports, fuel imports", "Unemployment and employment", "Wages and employee jobs"]);
  assert.deepEqual(NOT_CONNECTED.map((row) => row.identifiers.join(",")),
    ["MNT_RIB_BOI_D", "the ministry's monthly notice", "80,19,82", "41097,41327", "613346,613232"]);
  assert.deepEqual(NOT_CONNECTED.map((row) => row.publisher), ["Bank of Israel", "Ministry of Energy",
    "CBS series databank", "CBS Labour Force Survey", "CBS, from National Insurance reports"]);
  for (const row of NOT_CONNECTED) assert.equal(row.status, "Researched 13 Dec 2026 · not connected");
});

test("the uncertainties are the spec's ten", () => {
  for (const name of NAMES) {
    const items = uncertainties(view(name));
    assert.deepEqual(items.map((item) => item.title), ["Timing", "Calendars", "Proxy", "Definition", "The vehicle-fuel item",
      "Publication time", "Revisions", "Estimates", "Use", "Freshness"], name);
    assert.ok(items[0].text.startsWith(WORDS.timingGeneral), name);
    assert.match(items[4].text, /51\.68 per 1,000/);
    assert.match(items[8].text, /narrowest scope/);
  }
  assert.equal(uncertainties(view("full"))[0].text, `${WORDS.timingGeneral} ${WORDS.timingWithRates}${WORDS.seeAvailability}`);
  assert.equal(uncertainties(view("no-boi"))[0].text, WORDS.timingGeneral);
});

test("the sources table and the credit lines", () => {
  const full = view("full");
  const rows = sourceRows(full);
  assert.deepEqual(rows.map((row) => row.key), ["cbs:120010", "cbs:140690", "cbs:110045", "fx:RER_USD_ILS", "fx:RER_EUR_ILS", "brent"]);
  assert.match(rows[0].lastRequest, /^20 Nov 2031, 06:00 UTC · ok · 1 new, 1 changed$/);
  assert.equal(rows[0].refresh, "python -m second_order cbs refresh --series all");
  assert.equal(rows[3].refresh, "python -m second_order boi refresh --series all");
  assert.equal(rows[5].refresh, "python -m second_order fuels refresh");
  assert.match(rows[5].lastRequest, /^Snapshot of 6 Nov 2026 · values to 3 Nov 2026$/);
  const credits = creditLines(full);
  assert.equal(credits.length, 3);
  assert.match(credits[0].before, /^הלשכה המרכזית לסטטיסטיקה \(הלמ"ס\), מדד המחירים לצרכן - כללי \(קוד 120010\), \(20\/11\/2031\), ניתן לצפייה באתר: $/);
  assert.equal(credits[0].licenceUrl, full.sources["cbs:120010"].terms[0].url);
});

const request = (code: string, last = 24) =>
  `https://api.cbs.gov.il/index/data/price?id=${code}&format=json&download=false&lang=en&coef=false&last=${last}`;

test("the credit links the release document or the exact data request, never the API guide", () => {
  const full = view("full");
  const guide = full.sources["cbs:120010"].terms[1].url;
  const credits = creditLines(full);
  assert.deepEqual(credits.map((line) => line.key), ["cbs:120010", "cbs:140690", "cbs:110045"]);
  assert.equal(credits[0].infoUrl, full.cpi["120010"].months.at(-1)?.release_document?.url);
  assert.equal(credits[1].infoUrl, request("140690"));
  assert.equal(credits[2].infoUrl, request("110045"));
  for (const [at, code] of [[0, "120010"], [1, "140690"], [2, "110045"]] as const) {
    const credit = full.cpi[code].credit;
    assert.ok(credit);
    assert.ok(credit.product.endsWith(` (קוד ${code})`), code);
    assert.equal(credit.period, full.cpi[code].months.at(-1)?.period);
    assert.deepEqual(credits[at], { key: `cbs:${code}`, before: CREDIT_BEFORE(credit.product, credit.extracted_on), info: CREDIT_INFO,
      middle: CREDIT_MIDDLE, licence: CREDIT_LICENCE, infoUrl: credit.info_url, licenceUrl: credit.licence_url });
    assert.notEqual(credits[at].infoUrl, guide);
  }
  assert.equal(credits[1].before, CREDIT_BEFORE(full.cpi["140690"].credit?.product ?? "", "16/11/2031"));
  // without a held release document, the general index credits its exact data request
  const noDocument = raw("full");
  noDocument.cpi["120010"].months.at(-1).release_document = null;
  noDocument.cpi["120010"].credit.info_url = request("120010");
  assert.equal(creditLines(readIsrael(noDocument))[0].infoUrl, request("120010"));
  // the credit rides on the CBS part, so a server without the source record still credits what it shows
  const noRecord = raw("full");
  noRecord.sources = {};
  assert.deepEqual(creditLines(readIsrael(noRecord)), credits);
  assert.deepEqual(creditLines(view("never")), []);
  const refuse = (why: string, change: (copy: any) => void) => {
    const copy = raw("full");
    change(copy);
    assert.throws(() => readIsrael(copy), Refused, why);
  };
  refuse("the API guide as the general index's link", (copy) => { copy.cpi["120010"].credit.info_url = guide; });
  refuse("the API guide as a component's link", (copy) => { copy.cpi["140690"].credit.info_url = guide; });
  refuse("a request naming another code", (copy) => { copy.cpi["140690"].credit.info_url = request("120010"); });
  refuse("the general index's request for a component", (copy) => { copy.cpi["110045"].credit.info_url = request("140690"); });
  refuse("the general index's release document for a component", (copy) => {
    copy.cpi["140690"].credit.info_url = copy.cpi["120010"].months.at(-1).release_document.url; });
  refuse("the general index named by another code", (copy) => { copy.cpi["120010"].credit.info_url = request("110045"); });
  refuse("the request while the release document is held", (copy) => { copy.cpi["120010"].credit.info_url = request("120010"); });
  refuse("a release document link with no document held", (copy) => { copy.cpi["120010"].months.at(-1).release_document = null; });
  refuse("a request for more than 24 months", (copy) => { copy.cpi["140690"].credit.info_url = request("140690", 25); });
  refuse("a request with another parameter", (copy) => { copy.cpi["140690"].credit.info_url = `${request("140690")}&key=1`; });
  refuse("a request on another host", (copy) => {
    copy.cpi["140690"].credit.info_url = request("140690").replace("api.cbs.gov.il", "apiXcbs.gov.il"); });
  refuse("a link that is not https", (copy) => {
    copy.cpi["140690"].credit.info_url = request("140690").replace("https:", "http:"); });
  refuse("a product naming another code", (copy) => {
    copy.cpi["140690"].credit.product = copy.cpi["140690"].credit.product.replace("140690", "120010"); });
  refuse("another month than the tile's", (copy) => { copy.cpi["140690"].credit.period = "2031-09"; });
  refuse("another day than the month's retrieval", (copy) => { copy.cpi["120010"].credit.extracted_on = "16/11/2031"; });
  refuse("no credit for a month shown", (copy) => { copy.cpi["110045"].credit = null; });
  refuse("a licence link that is not https", (copy) => { copy.cpi["110045"].credit.licence_url = "http://example.invalid/"; });
  const never = raw("never");
  never.cpi["120010"].credit = { ...raw("full").cpi["120010"].credit };
  assert.throws(() => readIsrael(never), Refused, "a credit with no month shown");
});

test("the charts' series: one axis, the publisher's text, the two palette colours", () => {
  const full = view("full");
  const cpi = cpiSeries(full.cpi["120010"]);
  assert.equal(cpi.points.length, 24);
  assert.equal(cpi.points[0].text, `${full.cpi["120010"].months[0].percent_year}%`);
  const usd = fxSeries(full.fx.RER_USD_ILS);
  assert.ok(usd.points.length > 200 && usd.points.length < 300);
  assert.equal(usd.points.at(-1)?.text, "3.605");
  const [dollars, shekels] = caseSeries(full.case);
  assert.equal(shekels.color, "#1a76a0");
  assert.equal(dollars.color, "#b4472c");
  assert.equal(SERIES_COLORS.shekels, "#1a76a0");
  assert.equal(shekels.points.length, 12);
  assert.equal(shekels.points[0].text, "100.0");
  assert.deepEqual(caseSeries(view("no-boi").case), []);
  assert.deepEqual(cpiSeries(view("never").cpi["120010"]).points, []);
  assert.equal(nearestIndex([10, 20, 40], 29), 1);
  assert.equal(nearestIndex([10, 20, 40], 31), 2);
});

// ---------------------------------------------------------------- fix round 1

/** Every sentence the page builds from a reply, as one list, for the words-only checks. */
function pageWords(read: IsraelView): string[] {
  const out: string[] = [];
  for (const tile of tileLines(read)) out.push(tile.label, tile.figure, tile.sub, tile.note ?? "", ...tile.meta, tile.scope ?? "",
    ...tile.dates.map((date) => date.text));
  for (const row of sourceRows(read)) out.push(...Object.values(row).filter((part): part is string => typeof part === "string"));
  out.push(nextReleaseLine(read.next_cbs_release, read.faults.find((fault) => fault.part === "calendar") ?? null),
    notesLine(read), creditNote(read) ?? "", ...read.faults.map((fault) => fault.text), fxStripNote(read) ?? "",
    ...uncertainties(read).flatMap((item) => [item.title, item.text]), ...creditLines(read).map((line) => line.before));
  return out;
}

test("a Brent day with no value is kept as none, never as a figure", () => {
  const edited = raw("full");
  const days = edited.brent.days;
  days[10].value = null;
  const lastWithValue = days[days.length - 2].day;
  days[days.length - 1].value = null;
  const read = readIsrael(edited);
  assert.equal(read.brent.days[10].value, null);
  const row = sourceRows(read)[5];
  assert.equal(row.lastRequest, `Snapshot of 6 Nov 2026 · values to ${dayWords(lastWithValue).slice(4)}`);
  for (const text of pageWords(read)) assert.doesNotMatch(text, /null|NaN|undefined/, text);
  // the case draws from its own computed lines, so a day with none adds no point
  assert.equal(caseSeries(read.case)[0].points.length, 12);
  // the text of a number stays text; any other kind is refused
  for (const bad of [80, "", "abc", true, {}]) {
    const copy = raw("full");
    copy.brent.days[3].value = bad;
    assert.throws(() => readIsrael(copy), Refused, String(bad));
  }
  // every day with none: the row says no value is read
  const none = raw("full");
  for (const day of none.brent.days) day.value = null;
  assert.equal(sourceRows(readIsrael(none))[5].lastRequest, "No Brent value is read.");
});

test("BoI wording appears only with held BoI rates", () => {
  const full = view("full");
  assert.equal(boiShown(full), true);
  const fullRows = sourceRows(full);
  assert.equal(fullRows[3].schedule, WORDS.boiSchedule);
  assert.match(fullRows[3].terms, /written consent/);
  assert.equal(fullRows[3].scope, "Personal research use");
  const empty = raw("never");
  empty.sources = {};
  empty.content = null;
  const states: [string, IsraelView][] = [["no-boi", view("no-boi")], ["never", view("never")], ["public tree", readIsrael(empty)]];
  for (const [name, read] of states) {
    assert.equal(boiShown(read), false, name);
    for (const row of sourceRows(read).slice(3, 5)) {
      assert.doesNotMatch([row.schedule, row.terms, row.lastRequest].join(" "), /written consent|15:15|permission/i, name);
      assert.equal(row.scope, null, name);
    }
    for (const tile of tileLines(read).slice(3)) assert.equal(tile.scope, null, name);
    for (const text of pageWords(read)) assert.doesNotMatch(text, /Personal research use|personal research use only/, `${name}: ${text}`);
  }
  // no record on the server: the row says so and carries no terms from the code
  const publicRow = sourceRows(readIsrael(empty))[3];
  assert.equal(publicRow.terms, "No source record on this server.");
  // with the record and BoI not connected: the state says so
  assert.equal(sourceRows(view("no-boi"))[3].lastRequest, "Not connected on this server.");
  // the EIA row takes its terms and scope from its own record
  assert.equal(fullRows[5].terms, full.sources["eia:RBRTE"].terms[0].title);
  assert.equal(fullRows[5].scope, "Personal use and private demonstration");
  const gone = sourceRows(readIsrael(empty))[5];
  assert.equal(gone.terms, "No source record on this server.");
  assert.equal(gone.scope, null);
});

const SAMPLING = /13:15|15:15|10:15|12:15|sampled|sampling|explanatory notes|notes give|set this rate/i;
const BOI_SCHEDULE_OR_TERMS = /business days|no fixed time|made available|written consent|permission|terms require|sampling/i;
const PUBLISHED_AT = /soon after|fixed between|fixed at|published (soon|at|around)|publishes (at|around)|15:45|3:45/i;

test("BoI's sampling window and availability words appear only with held rates", () => {
  const full = view("full");
  const [, , , usd, eur] = tileLines(full);
  const rows = sourceRows(full);
  // the window's full words live in the strip note, once; the tile, the row and Timing only refer to it
  assert.match(fxStripNote(full) ?? "", /13:15.15:15/);
  assert.equal(usd.dates[1].text, WORDS.methodRef);
  assert.equal(eur.dates[1].text, WORDS.methodRef);
  assert.equal(WORDS.methodRef, "How BoI sets this rate: see The shekel.");
  assert.equal(usd.sub, `Representative rate · ${dayWords(full.fx.RER_USD_ILS.days.at(-1)?.day ?? "")}`);
  for (const tile of tileLines(full).slice(3)) assert.doesNotMatch(tile.sub, SAMPLING, tile.sub);
  assert.equal(rows[3].schedule, WORDS.boiSchedule);
  assert.equal(rows[4].schedule, WORDS.boiSchedule);
  // no word gives a publication time of BoI's rates
  for (const text of [...pageWords(full), ...Object.values(WORDS).flat()]) assert.doesNotMatch(text, PUBLISHED_AT, text);
  // without held rates: no sampling window anywhere on the page, and no BoI schedule or terms reading in the BoI parts
  const empty = raw("never");
  empty.sources = {};
  empty.content = null;
  const states: [string, IsraelView][] = [["no-boi", view("no-boi")], ["never", view("never")], ["public tree", readIsrael(empty)]];
  for (const [name, read] of states) {
    assert.equal(fxStripNote(read), null, name);
    assert.equal(uncertainties(read)[0].text, WORDS.timingGeneral, name);
    for (const text of pageWords(read)) assert.doesNotMatch(text, SAMPLING, `${name}: ${text}`);
    const boiParts = [...tileLines(read).slice(3).flatMap((tile) => [tile.sub, tile.note ?? "", ...tile.meta, ...tile.dates.map((date) => date.text)]),
      ...sourceRows(read).slice(3, 5).flatMap((row) => [row.schedule, row.terms, row.lastRequest]), fxStripNote(read) ?? ""];
    for (const text of boiParts) assert.doesNotMatch(text, BOI_SCHEDULE_OR_TERMS, `${name}: ${text}`);
    for (const row of sourceRows(read).slice(3, 5)) assert.equal(row.schedule, "—", name);
  }
});

// ---------------------------------------------------------------- wording round: BoI words only with the rates they describe

const fullRaw = (change: (copy: any) => void): IsraelView => { const copy = raw("full"); change(copy); return readIsrael(copy); };
const publicTree = (): IsraelView => { const copy = raw("never"); copy.sources = {}; copy.content = null; return readIsrael(copy); };
type Held = { usd: boolean; eur: boolean };
const WORDING_STATES: [string, IsraelView, Held][] = [
  ["no-rate never", view("never"), { usd: false, eur: false }],
  ["no-rate no-boi", view("no-boi"), { usd: false, eur: false }],
  ["no-rate public tree", publicTree(), { usd: false, eur: false }],
  ["USD only", fullRaw((copy) => { copy.fx.RER_EUR_ILS.days = []; }), { usd: true, eur: false }],
  ["EUR only", fullRaw((copy) => { copy.fx.RER_USD_ILS.days = []; }), { usd: false, eur: true }],
  ["both", view("full"), { usd: true, eur: true }],
  ["missing case", fullRaw((copy) => { copy.content = null; }), { usd: true, eur: true }],
];
// built from pieces so that this published file does not itself hold the words it proves absent
const ABSENT = [/5\.4/, /end.of.day/i, /random.moment/i, /bank.quotes/i, /normally.between/i, /causal/i, /policy.response/i,
  /response.of.monetary/i, /soon.after/i, /published.on/i];
const WINDOW_TIMES = ["13:15", "15:15", "10:15", "12:15"];
const count = (texts: string[], pattern: RegExp): number => texts.filter((text) => pattern.test(text)).length;
const everyWord = (read: IsraelView): string[] => [...wordsOf(read), ...NOT_CONNECTED.flatMap((row) => [row.title, row.note, row.status])];
const uncertainty = (read: IsraelView, title: string): string => uncertainties(read).find((item) => item.title === title)?.text ?? "";

test("each state shows the sampling window once, only with USD/ILS held, and the EUR derivation only with EUR/ILS held", () => {
  for (const [name, read, held] of WORDING_STATES) {
    const words = everyWord(read);
    for (const time of WINDOW_TIMES) assert.equal(count(words, new RegExp(time)), held.usd ? 1 : 0, `${name}: ${time}`);
    assert.equal(count(words, /euro's dollar rate/), held.eur ? 1 : 0, `${name}: derivation`);
    const note = fxStripNote(read);
    if (!held.usd && !held.eur) assert.equal(note, null, name);
    else {
      assert.equal(/13:15/.test(note ?? ""), held.usd, name);
      assert.equal(/euro's dollar rate/.test(note ?? ""), held.eur, name);
      assert.match(note ?? "", held.usd ? /notes state no time zone/ : /moment the USD\/ILS rate is set/, name);
      if (held.usd) {
        assert.match(note ?? "", /not when a rate is published or made available/, name);
        assert.match(note ?? "", /assigns no window to a given day/, name);
      }
    }
    // the tile, the row and Timing refer to the strip and repeat none of it
    const [, , , usd, eur] = tileLines(read);
    for (const [tile, shown] of [[usd, held.usd], [eur, held.eur]] as const) {
      assert.deepEqual(tile.dates.filter((date) => date.kind === "sampling").map((date) => date.text), shown ? [WORDS.methodRef] : [], name);
      assert.deepEqual(tile.dates.map((date) => date.kind), shown ? ["observation", "sampling", "retrieval"] : [], name);
    }
    assert.equal(WORDS.methodRef, "How BoI sets this rate: see The shekel.");
  }
});

test("availability words stand only in the BoI source rows of held series; no word claims a time zone or a publication", () => {
  for (const [name, read, held] of WORDING_STATES) {
    const rows = sourceRows(read);
    const words = everyWord(read);
    assert.equal(count(words, /afternoon/), Number(held.usd) + Number(held.eur), name);
    for (const [row, shown] of [[rows[3], held.usd], [rows[4], held.eur]] as const) {
      if (shown) {
        assert.match(row.schedule, /business days only/i, name);
        assert.match(row.schedule, /in the afternoon/, name);
        assert.match(row.schedule, /no fixed time/, name);
        assert.doesNotMatch(row.schedule, /\d\d:\d\d/, name);
      } else assert.equal(row.schedule, "—", name);
    }
    const boiWords = [...tileLines(read).slice(3).flatMap((tile) => tile.dates.map((date) => date.text)), ...rows.slice(3, 5).map((row) => row.schedule),
      fxStripNote(read) ?? "", fxSubLine(read) ?? "", uncertainty(read, "Timing"), uncertainty(read, "Calendars"), uncertainty(read, "Revisions"),
      NOT_CONNECTED[0].note, ...Object.values(WORDS).flat().filter((text) => !/CBS/.test(text))];
    for (const text of boiWords) {
      assert.doesNotMatch(text, /Israel time/, `${name}: ${text}`);
      for (const absent of ABSENT) assert.doesNotMatch(text, absent, `${name}: ${text}`);
    }
    assert.equal(count(words, /Israel time/), read.next_cbs_release === null ? 0 : 1, `${name}: only CBS's calendar line names a time zone`);
  }
});

test("the FX strip heading line and the Timing, Calendars, Revisions and Use items carry BoI clauses only with held rates", () => {
  for (const [name, read, held] of WORDING_STATES) {
    const rates = held.usd || held.eur;
    const sub = fxSubLine(read);
    const timing = uncertainty(read, "Timing");
    const calendars = uncertainty(read, "Calendars");
    const revisions = uncertainty(read, "Revisions");
    const use = uncertainty(read, "Use");
    // always: the two independent uncertainties
    assert.doesNotMatch(timing, /not simultaneous/, name);
    assert.match(timing, /Nothing held here states the time of day a Brent value reflects/, name);
    assert.match(timing, /EIA's notes name no data provider for this series/, name);
    assert.match(calendars, /only days both inputs hold enter a month/, name);
    assert.match(revisions, /CPI values are not revised/, name);
    assert.match(use, /narrowest scope/, name);
    assert.equal(uncertainty(read, "Estimates"), "Published pass-through estimates vary by sample, method and sign.", name);
    if (rates) {
      assert.match(sub ?? "", /^Representative rates, shekels per unit, for the last 12 months\. No rate on Saturdays/, name);
      assert.match(sub ?? "", /BoI may also publish no rate on other days/, name);
      assert.match(timing, /A Brent value and a BoI rate for the same day are not known to be simultaneous/, name);
      assert.match(timing, /BoI sets its rates as described under The shekel and makes them available at no fixed time \(see Sources and access\)/, name);
      assert.doesNotMatch(timing, /\d\d:\d\d/, name);
      assert.match(calendars, /No representative rate on Saturdays/, name);
      assert.match(calendars, /BoI may also publish no rate on other days/, name);
      assert.match(revisions, /BoI reserves discretion to change its rates, or how they are set or released, without notice, and describes no correction procedure/, name);
      assert.match(use, /BoI: personal research use/, name);
    } else {
      assert.equal(sub, null, name);
      for (const item of uncertainties(read)) assert.doesNotMatch(item.text, /BoI|Bank of Israel/, `${name}: ${item.title}`);
      assert.doesNotMatch(calendars, /Saturdays/, name);
    }
  }
});

test("Estimates is the general sentence in every state, and no BoI figure or research-note word is anywhere", () => {
  for (const [name, read] of WORDING_STATES) {
    for (const text of everyWord(read)) for (const absent of ABSENT) assert.doesNotMatch(text, absent, `${name}: ${text}`);
  }
  for (const text of Object.values(WORDS).flat()) for (const absent of ABSENT) assert.doesNotMatch(text, absent, text);
});

const VENDOR = /Refin.tiv/;
const COPIED = /some.other.Jewish.holidays/;

test("no word names a vendor EIA does not name for Brent, or copies a phrase of BoI's notes", () => {
  for (const [name, read] of WORDING_STATES) {
    for (const text of everyWord(read)) {
      assert.doesNotMatch(text, VENDOR, `${name}: ${text}`);
      assert.doesNotMatch(text, COPIED, `${name}: ${text}`);
    }
  }
  for (const text of Object.values(WORDS).flat()) assert.doesNotMatch(text, VENDOR, text), assert.doesNotMatch(text, COPIED, text);
  assert.match(WORDS.samplingUsd, /on Fridays, the eves of holidays and certain Jewish holidays/);
});

test("the vehicle-fuel item carries only CBS context, each figure with its unit and period", () => {
  for (const [name, read] of WORDING_STATES) {
    const text = uncertainty(read, "The vehicle-fuel item");
    assert.match(text, /includes EV charging and lubricants/, name);
    assert.match(text, /26\.46 per 1,000 in the CPI basket in force from January 2025/, name);
    assert.match(text, /CBS refreshes the weights every second year/, name);
    assert.match(text, /CBS publishes no single energy weight/, name);
    assert.match(text, /1,000 minus the ex-energy index's weight of 948\.32 per 1,000 gives an implied 51\.68 per 1,000/, name);
    assert.match(text, /four energy items add to 53\.99 per 1,000 \(same basket\)/, name);
    assert.match(text, /derives no energy index of its own/, name);
    assert.match(text, /charges that go with energy, for example installing gas or the fixed payment for electricity, stay in the ex-energy index/, name);
    assert.doesNotMatch(text, /fixed gas/i, name);
    assert.match(text, /per 1,000/, name);
    assert.match(text, /January 2025/, name);
    assert.doesNotMatch(text, /BoI|Bank of Israel|5\.4/, name);
  }
});

test("Timing points to Sources and access only where the availability words are shown", () => {
  const SEE = /\(see Sources and access\)/;
  const timingOf = (read: IsraelView) => uncertainty(read, "Timing");
  for (const [name, read, held] of WORDING_STATES) {
    const rows = sourceRows(read);
    const shown = rows.slice(3, 5).some((row) => /afternoon/.test(row.schedule));
    assert.equal(SEE.test(timingOf(read)), shown, name);
    if (held.usd || held.eur) assert.match(timingOf(read), /makes them available at no fixed time/, name);
  }
  // rates held, but no source record: the schedule cell says nothing, so Timing does not point at it
  const noRecord = fullRaw((copy) => { copy.sources = {}; copy.content = null; });
  assert.equal(boiShown(noRecord), true);
  assert.deepEqual(sourceRows(noRecord).slice(3, 5).map((row) => row.schedule), ["—", "—"]);
  assert.doesNotMatch(timingOf(noRecord), SEE);
  assert.match(timingOf(noRecord), /not known to be simultaneous/);
  assert.match(timingOf(noRecord), /described under The shekel/);
  assert.doesNotMatch(timingOf(noRecord), /Sources and access/);
});

test("the policy-rate row states its cadence with no time and no time zone", () => {
  assert.equal(NOT_CONNECTED[0].note, "Usually eight decisions a year, on the dates of BoI's published calendar");
  assert.doesNotMatch(NOT_CONNECTED[0].note, /\d\d:\d\d|Israel time|zone/);
});

test("parts that cannot be read say so in their own place, and an absent part keeps its absent words", () => {
  const faulty = view("faults");
  const fault = (part: string) => faulty.faults.find((one) => one.part === part)!;
  assert.equal(notesLine(faulty), fault("content").text);
  assert.match(notesLine(faulty), /cannot be read on this machine/);
  assert.doesNotMatch(notesLine(faulty), /not on this server/);
  const line = nextReleaseLine(faulty.next_cbs_release, fault("calendar"));
  assert.equal(line, fault("calendar").text);
  assert.doesNotMatch(line, /No later CPI release/);
  const tiles = tileLines(faulty);
  const withRelease = tiles.slice(0, 3).filter((tile) => tile.dates.length > 0);
  assert.ok(withRelease.length > 0, "a tile holds a month");
  for (const tile of withRelease) {
    assert.equal(tile.dates[1].text, fault("releases").text);
    assert.doesNotMatch(tile.dates[1].text, /No CBS release document held/);
  }
  const brent = sourceRows(faulty)[5].lastRequest;
  assert.match(brent, /^Snapshot of .* is held; no value from it can be used\.$/);
  assert.doesNotMatch(brent, /no value has been retrieved/);
  // a source record that cannot be read: each row and the credit lines say so
  const copy = raw("faults");
  copy.sources = {};
  copy.faults.push({ part: "sources", state: "unreadable", text: "The source record cannot be read on this machine (IsraelRefused)." });
  const unread = readIsrael(copy);
  for (const row of sourceRows(unread)) {
    assert.equal(row.terms, "The source record cannot be read on this machine (IsraelRefused).");
    assert.doesNotMatch(row.terms, /No source record/);
  }
  assert.equal(creditNote(unread), "The source record cannot be read on this machine (IsraelRefused).");
  // the genuinely absent case keeps its words
  const absent = view("never");
  assert.equal(notesLine(absent), WORDS.notesMissing);
  assert.equal(nextReleaseLine(absent.next_cbs_release, null), "No later CPI release is held in CBS's printed schedule on this server.");
  assert.equal(creditNote(absent), null);
  const publicTree = raw("never");
  publicTree.sources = {};
  publicTree.content = null;
  const demo = readIsrael(publicTree);
  assert.equal(notesLine(demo), "The case's notes are not on this server.");
  assert.equal(creditNote(demo), null);
  assert.ok(sourceRows(demo).every((row) => row.terms === "No source record on this server."));
  assert.equal(tileLines(demo)[0].dates.length, 0);
  const noDocument = raw("full");
  noDocument.cpi["120010"].months.at(-1).release_document = null;
  noDocument.cpi["120010"].credit.info_url = request("120010");
  assert.equal(tileLines(readIsrael(noDocument))[0].dates[1].text, "No CBS release document held");
});

test("a rate day missing from the latest answer is marked on the tile, and an unknown mark is refused", () => {
  const edited = raw("full");
  edited.fx.RER_USD_ILS.days.at(-1).latest = "missing_from_latest_answer";
  const tile = tileLines(readIsrael(edited))[3];
  assert.match(tile.note ?? "", /Missing from BoI's latest answer; held from an earlier one\./);
  assert.doesNotMatch(tile.note ?? "", REFUSED);
  assert.equal(tileLines(view("full"))[3].note, null);
  const outside = raw("full");
  outside.fx.RER_USD_ILS.days.at(-1).latest = "outside_latest_answer";
  assert.equal(tileLines(readIsrael(outside))[3].note, null);
  for (const bad of ["old", "", "Held", 1]) {
    const copy = raw("full");
    copy.fx.RER_USD_ILS.days[0].latest = bad;
    assert.throws(() => readIsrael(copy), Refused, String(bad));
  }
});
