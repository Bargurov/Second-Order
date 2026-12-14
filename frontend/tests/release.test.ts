// The CBS release row (spec 2.2, 2.3, 2.7): the captured reply (fixtures/desk-release.json) passes the fail-closed
// reader only with exactly the release block's keys; the row's words are the spec's, every number as CBS wrote it.
// The values are SYNTHETIC (months of 2031).
import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import { test } from "node:test";
import { deskRefusal, type DeskView } from "../src/desk.ts";
import type { NewsItem } from "../src/deskNews.ts";
import {
  changedLine, CREDIT_BEFORE, CREDIT_MIDDLE, creditText, documentWords, figuresLine, releaseDateParts, releaseOf, type Release,
  versionWords,
} from "../src/release.ts";

// The June 2031 credit line of the approved screens, tags removed. A copy, so that the test needs no file outside
// the repository; the test after it compares the copy with the screens wherever they exist.
const APPROVED_CREDIT = "הלשכה המרכזית לסטטיסטיקה (הלמ\"ס), מדד המחירים לצרכן - כללי (קוד 120010), (15/06/2031), "
  + "ניתן לצפייה באתר: קישור למידע מועתק ומופץ כמות שהוא – as is – "
  + "על פי רישיון שימוש של הלמ\"ס בכתובת אתר האינטרנט תנאי השימוש.";
const PRIVATE_SCREENS = new URL("../../docs/superpowers/specs/2026-12-03-events-freshness-cbs-cpi-screens.html",
  import.meta.url);
const fixture = (): DeskView => JSON.parse(readFileSync(new URL("./fixtures/desk-release.json", import.meta.url), "utf8"));
const view = fixture();
const may = view.news.items[0] as NewsItem;
const april = view.news.older[2] as NewsItem;
const mayRelease = may.release as Release;
const aprilRelease = april.release as Release;
const loose = (value: unknown) => value as Record<string, unknown>;

function refusedAt(place: string, change: (copy: DeskView) => void): void {
  const copy = fixture();
  change(copy);
  const refusal = deskRefusal(copy);
  assert.ok(refusal !== null && refusal.includes(place), `${place}: ${refusal}`);
}

test("the captured reply with a release row passes the reader", () => {
  assert.equal(deskRefusal(view), null);
  assert.equal(may.record, "release");
  assert.equal(april.record, "release");
});

test("the release row's words are the spec's", () => {
  assert.equal(figuresLine(aprilRelease), "Monthly change 0.4% · 12-month change 2.7% (CBS's figures)");
  assert.deepEqual(releaseDateParts(aprilRelease), ["Index month April 2031",
    "CBS release dated 15 May 2031 (140/2031)", "Placed by its first retrieval here: 16 May 2031, 06:02 UTC"]);
  assert.deepEqual(releaseDateParts(mayRelease), ["Index month May 2031", "No CBS release document held",
    "Placed by its first retrieval here: 15 Jun 2031, 06:00 UTC"]);
  assert.equal(changedLine(mayRelease), null);
});

test("the Changed line names each figure that changed, the first with the retrieval dates", () => {
  const line = (changed: Release["changed"]) => changedLine({ ...aprilRelease, changed });
  assert.equal(changedLine(aprilRelease), "Changed at the source: 117.4 (retrieved 16 May 2031) → 117.5 (retrieved 15 Jun "
    + "2031); monthly change 0.3% → 0.4%; 12-month change 2.6% → 2.7%.");
  const base = aprilRelease.changed!;
  assert.equal(line({ ...base, fields: ["value"] }),
    "Changed at the source: 117.4 (retrieved 16 May 2031) → 117.5 (retrieved 15 Jun 2031).");
  assert.equal(line({ ...base, fields: ["percent"] }),
    "Changed at the source: monthly change 0.3% (retrieved 16 May 2031) → 0.4% (retrieved 15 Jun 2031).");
  assert.equal(line({ ...base, fields: ["percent_year"] }),
    "Changed at the source: 12-month change 2.6% (retrieved 16 May 2031) → 2.7% (retrieved 15 Jun 2031).");
  assert.equal(line({ ...base, fields: ["percent", "percent_year"] }), "Changed at the source: monthly change 0.3% "
    + "(retrieved 16 May 2031) → 0.4% (retrieved 15 Jun 2031); 12-month change 2.6% → 2.7%.");
});

test("the credit is the licence template with the product, the extraction date and both links", () => {
  const { credit } = aprilRelease;
  const text = CREDIT_BEFORE(credit.product, credit.extracted_on) + "קישור למידע" + CREDIT_MIDDLE + "תנאי השימוש" + ".";
  assert.equal(creditText(aprilRelease), text);
  assert.equal(text, APPROVED_CREDIT);
  assert.ok(!/approv|permit|endors|אישור/i.test(text));
});

test("the copy of the approved credit line is the screens' own line, wherever the screens file exists", {
  skip: existsSync(PRIVATE_SCREENS) ? false : "the approved screens are private and not in this checkout",
}, () => {
  const screens = readFileSync(PRIVATE_SCREENS, "utf8");
  const line = /<p class="credit"[^>]*>(.*?\(15\/06\/2031\).*?)<\/p>/.exec(screens)![1].replace(/<[^>]+>/g, "");
  assert.equal(line, APPROVED_CREDIT);
});

test("a release row offers nothing but Open source and Details, and no credit in its details", () => {
  for (const row of [may, april]) {
    assert.deepEqual([row.analyze, row.triage, row.follow, row.followed, row.internal_path], [false, false, false, false, null]);
    assert.deepEqual([row.details.credit, row.details.credit_visible], [null, false]);
  }
});

test("a release row is refused when it offers an action, a credit, or holds a release block of other keys", () => {
  refusedAt("news.items[0]", (copy) => { loose(copy.news.items[0]).analyze = true; });
  refusedAt("news.items[0]", (copy) => { loose(copy.news.items[0]).triage = true; });
  refusedAt("news.items[0]", (copy) => { loose(copy.news.items[0]).internal_path = "/events/inbox/x"; });
  refusedAt("news.items[0]", (copy) => { loose(copy.news.items[0]).details = { ...copy.news.items[0].details, credit: "x" }; });
  refusedAt("news.items[0].release", (copy) => { loose(loose(copy.news.items[0]).release).extra = 1; });
  refusedAt("news.items[0]", (copy) => { delete loose(copy.news.items[0]).release; });
  refusedAt("news.items[0].release", (copy) => { loose(loose(copy.news.items[0]).release).series = 120011; });
  refusedAt("news.items[0].release", (copy) => { loose(loose(copy.news.items[0]).release).value = 117.8; });
  refusedAt("news.items[0].release", (copy) => { loose(loose(copy.news.items[0]).release).percent = "about 0.3"; });
  refusedAt("news.items[0].release", (copy) => { loose(loose(copy.news.items[0]).release).period = "2031-13"; });
  refusedAt("news.older[2].release.changed", (copy) => { loose(loose(loose(copy.news.older[2]).release).changed).fields = []; });
  refusedAt("news.older[2].release.changed", (copy) => {
    loose(loose(loose(copy.news.older[2]).release).changed).fields = ["percent", "value"];
  });
  refusedAt("news.older[2].release.changed", (copy) => { delete loose(loose(loose(copy.news.older[2]).release).changed).from_percent; });
  refusedAt("news.older[2].release.credit", (copy) => { loose(loose(loose(copy.news.older[2]).release).credit).info_url = "http://x.example/"; });
  refusedAt("news.older[2].release.document", (copy) => { loose(loose(loose(copy.news.older[2]).release).document).number = "140"; });
});

test("a release key on a row of another record is refused", () => {
  refusedAt("news.older[0]", (copy) => { loose(copy.news.older[0]).release = loose(may).release; });
});

test("releaseOf throws a refusal naming the place, never the served value", () => {
  assert.throws(() => releaseOf({ ...mayRelease, value: "secret-117" }, "here"), (error: Error) =>
    error.message.includes("here") && !error.message.includes("secret-117"));
  assert.doesNotThrow(() => releaseOf(mayRelease, "here"));
});

test("the CBS source line is an ordinary line in the fixture's list", () => {
  const line = view.news.sources.find((one) => one.key === "cbs-cpi")!;
  assert.equal(line.label, "CBS: Consumer Price Index – General (120010)");
  assert.equal(deskRefusal(view), null);
  const never = fixture();
  Object.assign(never.news.sources.find((one) => one.key === "cbs-cpi")!,
    { state: "never_refreshed", requested_at: null, new: null, changed: null });
  assert.equal(deskRefusal(never), null);
});

test("Details names the release document's number and date", () => {
  assert.equal(documentWords(aprilRelease.document!), "CBS release 140/2031 dated 15 May 2031");
});

test("Details names the first retrieval, this version's retrieval and the last that held it", () => {
  assert.equal(versionWords(aprilRelease), "version 2 of 2 · first retrieved 16 May 2031, 06:02 UTC · this version "
    + "retrieved 15 Jun 2031, 06:00 UTC · last held by the retrieval of 15 Jun 2031, 06:00 UTC");
  assert.equal(versionWords(mayRelease), "version 1 of 1 · first retrieved 15 Jun 2031, 06:00 UTC · this version "
    + "retrieved 15 Jun 2031, 06:00 UTC · last held by the retrieval of 15 Jun 2031, 06:00 UTC");
  const later = { ...aprilRelease, retrieved_at: "2031-07-17T06:02:02+00:00", last_held_at: "2031-07-18T06:02:02+00:00" };
  assert.equal(versionWords(later), "version 2 of 2 · first retrieved 16 May 2031, 06:02 UTC · this version retrieved "
    + "17 Jul 2031, 06:02 UTC · last held by the retrieval of 18 Jul 2031, 06:02 UTC");
});
