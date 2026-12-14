// Browser check for the Events home at /, in one headless Chrome against tests/review_browser_server.py --home-world
// synthetic (the SYNTHETIC world of tests/test_desk_api.py home_world, desk-home.json's world, with three more dated
// reports that fill the first view) --accounts synthetic --usage-policy synthetic --desk-publishers synthetic, signed in
// as the SYNTHETIC administrator. Its numbered steps are the acceptance items of
// docs/superpowers/specs/2026-11-18-events-home-feed-design.md (private; not in the public repository)
// section 11: 1 the home, 2 one feed and Older events
// (the split before grouping), 3 region, 4 dates, 5 undated rows one click away, 6 an identical refresh keeps the
// order and "6a" a refresh that adds an entry (the owner's refinement R1: the world's feeds hold one Fed entry more than
// its stored records), 7 Analyze, 8 groups, 9 the source filter and members and "9a" a source found only under Older
// events (the owner's refinement R2), 10 triage, 11 the refresh's account binding (a second administrator signs in from
// another tab), 12 old addresses, 13 the way back from Analyze, 14 the phone, 15 faults and sources, 16 read only on
// load, 17 credits. A second server on its own folder, with --home-regions broken and the Desk's clock four days later,
// gives "RF1" (the plan's Review Focus 1: a regions file that cannot be read) and the stale lines of step 15; a third,
// never refreshed, gives step 2's Older events and its BIS snapshot link before any refresh. Nothing leaves the local
// server.
//
//   cd frontend; npm run build; npm run test:browser:events-home
import { spawn, spawnSync } from "node:child_process";
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { freePort, sleep, startChrome } from "./metals-kit.mjs";

const repo = resolve(dirname(fileURLToPath(import.meta.url)), "../../..");
const python = process.env.SECOND_ORDER_PYTHON ?? "python";
if (!existsSync(join(repo, "frontend/dist/index.html"))) throw new Error("Build the client first: npm run build");

// The world's records (tests/test_desk_api.py and HOME_MORE in tests/review_browser_server.py), by title.
const WEIGH = "Synthetic traders weigh the October statement";  // VOA, in the feed; its story holds OCTOBER.
const OCTOBER = "SYNTHETIC statement on the policy path";  // The Fed's 20 Oct statement, under Older events.
const TWICE = "Synthetic board holds policy rate";  // Two Fed entries, 12 and 13 Nov; VOA repeats the 12 Nov one.
const OUTAGE = "Synthetic refinery outage cuts regional supply";  // EIA, 16 Nov 09:00 EST.
const NOTICE = "SYNTHETIC trade notice";  // WTO, dated 13 Nov without a time.
const UNDATED = "SYNTHETIC CPI release without a date";  // BLS CPI: no stated date, first seen 17 Nov 15:00 UTC.
const TALKS = "SYNTHETIC Israel and U.S. talks";  // TechCrunch: listed only when chosen; places in its headline only.
const BANK = "SYNTHETIC Bank of Canada holds its policy rate";  // Bank of Canada, 20 Oct: only under Older events.
const QUIET = "SYNTHETIC markets close a quiet week";  // VOA's second report in the window.
const FOUND = "SYNTHETIC statement found by the refresh";  // The Fed entry each refresh's feed holds beyond the stored.
const VOA = "Voice of America";  // The publishers' names, as the Source menu's values and the address hold them.
const BLS = "U.S. Bureau of Labor Statistics";
const BOC = "Bank of Canada";
// A second administrator, made through the Admin route during the check (11); a test value.
const SECOND_ADMIN = { username: "home-admin-b", display_name: "home-admin-b (synthetic)", role: "admin",
  password: "synthetic-home-admin-b-pass" };
const ACCOUNT_CHANGED = "The refresh did not complete: This page was opened for another account than the one now signed "
  + "in on this browser. Nothing was read or changed. Reload the page to continue as the account now signed in.";
const HEADLINE = `.intake-form input:not([type="url"]):not([type="date"]):not([type="time"]):not([type="checkbox"])`;
const LATER_CLOCK = "2026-11-22T12:00:00+00:00";  // The second server's Desk clock: both feed families are stale.
const PASSWORD = "synthetic-admin-pass";  // tests/account_fakes.py: a test value.
const FED_DEFINITION = "https://www.federalreserve.gov/monetarypolicy.htm";
// The world's imported entry whose record cannot be read (HOME_BROKEN_IMPORT), in the Inbox read's words.
const BROKEN = "0123456789abcdef0bad";
const BROKEN_LINE = `The imported entry bis-snapshot:${BROKEN} cannot be used: a version is not readable JSON. It was left `
  + "as it is.";

const root = mkdtempSync(join(tmpdir(), "second-order-events-home-"));
const served = join(root, "served");
mkdirSync(served);
const children = [];
const results = [];
const check = (name, ok, detail = "") => {
  results.push(ok);
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}${detail && !ok ? `  (${detail})` : ""}`);
};
const q = JSON.stringify;
const same = (a, b) => q(a) === q(b);
const logged = (path) => existsSync(path)
  ? readFileSync(path, "utf8").trim().split("\n").filter(Boolean).map(JSON.parse) : [];
/** How many feed requests a served folder's simulated networks have received: the five official feeds and the three
 * publisher feeds (each request after startup is appended to its log). */
const feedLogs = (folder) => ({ inbox: logged(join(folder, "simulated-feeds", "requests.jsonl")).length,
  publishers: logged(join(folder, "simulated-publishers", "requests.jsonl")).length });
/** Who took each feed-refresh reservation in a served accounts store, oldest first, released or not (read only). */
const reservations = (folder) => {
  const run = spawnSync(python, ["-c", "import json, sqlite3, sys; from pathlib import Path; "
    + "c = sqlite3.connect(Path(sys.argv[1]).as_uri() + '?mode=ro', uri=True); print(json.dumps([row[0] for row in "
    + "c.execute(\"SELECT user_id FROM usage_events WHERE operation = 'refresh' ORDER BY event_id\")])); c.close()",
    join(folder, "accounts", "accounts.db")], { encoding: "utf8" });
  if (run.status !== 0) throw new Error(`The refresh reservations could not be read: ${run.stderr}`);
  return JSON.parse(run.stdout);
};
const bases = [];  // Every review server's address: a request to any other leaves the local server.
const WORLD = ["--home-world", "synthetic", "--accounts", "synthetic", "--usage-policy", "synthetic",
  "--desk-publishers", "synthetic"];
/** The review server on a folder of its own, with `world` (the home's world unless stated) and `extra`; resolves to its
 * address. */
async function startServer(folder, extra = [], world = WORLD) {
  const port = await freePort();
  const at = `http://127.0.0.1:${port}`;
  const server = spawn(python, [join(repo, "tests/review_browser_server.py"), "--root", folder, "--port", String(port),
    ...world, ...extra], { cwd: repo, stdio: ["ignore", "inherit", "inherit"] });
  children.push(server);
  let started = false;
  for (let i = 0; i < 300 && !started; i++) {
    try { started = (await fetch(`${at}/api/session`)).status < 500; } catch { await sleep(200); }
  }
  if (!started) throw new Error("The review server did not start.");
  bases.push(at);
  return at;
}

try {
  let base = await startServer(served);

  const chrome = await startChrome({ profile: join(root, "chrome"), children });
  const { send, evaluate, waitFor, on } = chrome;
  const questions = [];  // A dialog would stop the check: each is recorded and accepted.
  on(async (message) => {
    if (message.method !== "Page.javascriptDialogOpening") return;
    questions.push(message.params.message);
    await send("Page.handleJavaScriptDialog", { accept: true });
  });
  const sent = [];  // Every request the page sent, with the account it names (X-Second-Order-Account), in order.
  on((message) => {
    if (message.method !== "Network.requestWillBeSent") return;
    const account = Object.entries(message.params.request.headers ?? {})
      .find(([name]) => name.toLowerCase() === "x-second-order-account");
    sent.push({ method: message.params.request.method, url: message.params.request.url, account: account?.[1] ?? null });
  });
  await send("Page.enable");
  await send("Runtime.enable");
  await send("Network.enable");
  await send("Log.enable");
  await send("Emulation.setDeviceMetricsOverride", { width: 1280, height: 900, deviceScaleFactor: 1, mobile: false });

  const click = (selector) => evaluate(`(() => { const e = document.querySelector(${q(selector)}); if (!e) return false;
    e.click(); return true; })()`);
  const setValue = (selector, value) => evaluate(`(() => { const e = document.querySelector(${q(selector)});
    if (!e) return false; const proto = e instanceof HTMLSelectElement ? HTMLSelectElement.prototype : HTMLInputElement.prototype;
    Object.getOwnPropertyDescriptor(proto, "value").set.call(e, ${q(value)});
    e.dispatchEvent(new Event("input", { bubbles: true })); e.dispatchEvent(new Event("change", { bubbles: true }));
    return true; })()`);
  const text = (selector) => evaluate(`document.querySelector(${q(selector)})?.textContent.trim() ?? null`);
  const address = () => evaluate(`location.pathname + location.search`);
  const homeReady = `!!document.querySelector('article[data-page="home"] #desk-sources')`;
  const open = async (path) => {
    await send("Page.navigate", { url: `${base}${path}` });
    await waitFor(homeReady);
  };
  /** The rows of the feed (not under Older events), or of Older events: id, record kind and headline, in order. */
  const rowsOf = (where) => evaluate(`[...document.querySelectorAll("li[data-home-item]")]
    .filter((li) => (li.closest("#home-older") !== null) === ${where === "older"})
    .map((li) => ({ id: li.dataset.homeItem, record: li.dataset.record,
      title: li.querySelector("[data-headline]")?.textContent.replace(/\\s*↗\\s*$/, "").trim() ?? null }))`);
  const titles = async (where = "feed") => (await rowsOf(where)).map((row) => row.title);
  /** A row's own parts, found by its headline in the feed or under Older events. */
  const row = (title, where = "feed") => evaluate(`(() => {
    const li = [...document.querySelectorAll("li[data-home-item]")].find((one) =>
      (one.closest("#home-older") !== null) === ${where === "older"} &&
      one.querySelector("[data-headline]")?.textContent.replace(/\\s*↗\\s*$/, "").trim() === ${q(title)});
    if (!li) return null;
    const part = (selector) => li.querySelector(selector)?.textContent.trim() ?? null;
    return { id: li.dataset.homeItem, record: li.dataset.record, source: part("[data-row-source]"),
      topic: part("[data-topic]"), published: part("[data-published]"), firstSeen: part("[data-first-seen]"),
      region: part("[data-region-tag]"), note: part("[data-region-note]"), also: part("[data-also]"),
      triage: !!li.querySelector("input[data-triage]"), analyze: !!li.querySelector("button[data-analyze]"),
      open: li.querySelector("a[data-open-event]")?.getAttribute("href") ?? null,
      importLabel: part("[data-import-label]"), details: li.querySelector("details")?.textContent ?? "",
      definitions: [...li.querySelectorAll("details a")].map((a) => a.getAttribute("href")),
      match: li.querySelector("mark[data-also-match]")?.textContent.replace(/\\s*↗\\s*$/, "").trim() ?? null,
      credit: part("span[data-credit]"), creditShown: (li.querySelector("span[data-credit]")?.getClientRects().length ?? 0) > 0,
      detailsOpen: li.querySelector("details")?.open ?? null, detailCredit: part('[data-detail="credit"]'),
      checked: li.querySelector("input[data-triage]")?.checked ?? null };
  })()`);
  /** Every row with this headline, in the feed or under Older events, in order. */
  const rowsTitled = (title, where = "feed") => evaluate(`[...document.querySelectorAll("li[data-home-item]")]
    .filter((li) => (li.closest("#home-older") !== null) === ${where === "older"} && li.querySelector("[data-headline]")
      ?.textContent.replace(/\\s*↗\\s*$/, "").trim() === ${q(title)})
    .map((li) => ({ id: li.dataset.homeItem, record: li.dataset.record, triage: !!li.querySelector("input[data-triage]"),
      analyze: !!li.querySelector("button[data-analyze]"), source: li.querySelector("[data-row-source]")?.textContent.trim(),
      published: li.querySelector("[data-published]")?.textContent.trim() ?? null,
      also: li.querySelector("[data-also]")?.textContent.trim() ?? null }))`);
  /** Click a part of the row with this id, in the feed or under Older events. */
  const clickIn = (id, selector) => evaluate(`(() => { const li = [...document.querySelectorAll("li[data-home-item]")]
    .find((one) => one.dataset.homeItem === ${q(id)}); const e = li?.querySelector(${q(selector)}); if (!e) return false;
    e.click(); return true; })()`);
  /** Show every row the feed lists under the current filters, Show more by Show more. */
  const showAll = async () => {
    for (let i = 0; i < 20 && await click("button[data-show-more]"); i++) await sleep(150);
  };
  /** Open Older events and show every row it lists (it may list none). */
  const showOlder = async () => {
    if (!(await evaluate(`document.querySelector("#home-older")?.open ?? false`))) await click("#home-older > summary");
    await waitFor(`!!document.querySelector("#home-older .home-older-body")`);
    for (let i = 0; i < 20 && await click("button[data-older-more]"); i++) await sleep(150);
  };
  /** The page's GET reads of one API path since request `from` (chrome.requests). */
  const readsOf = (path, from) => chrome.requests.slice(from).filter((request) => request.method === "GET"
    && request.url === `${base}${path}`).length;
  const formReady = `location.pathname === "/events/analyze" && !!document.querySelector(".intake-form")
    && !document.querySelector(".analyze-entry-state.is-loading")`;
  const headlineValue = () => evaluate(`document.querySelector(${q(HEADLINE)})?.value ?? null`);
  const countLine = () => text("[data-count-line]");
  const pressed = () => evaluate(`[...document.querySelectorAll("button[data-region]")]
    .filter((b) => b.getAttribute("aria-pressed") === "true").map((b) => b.dataset.region)`);
  const openOlder = async () => {
    if (!(await evaluate(`document.querySelector("#home-older")?.open ?? false`))) await click("#home-older > summary");
    await waitFor(`!!document.querySelector("#home-older li[data-home-item]")`);
  };
  const back = async () => {
    await evaluate(`history.back(); true`);
    await waitFor(homeReady);
    await sleep(300);
  };

  /** Sign in on the current server through its sign-in page. */
  const signIn = async (username, password) => {
    await send("Page.navigate", { url: `${base}/sign-in` });
    await waitFor(`!!document.querySelector(".shell-form")`, 15000);
    await setValue('.shell-form input[name="username"]', username);
    await setValue('.shell-form input[name="password"]', password);
    await click(".shell-form button[type=submit]");
    await waitFor(`!!document.querySelector(".admin-bar")`, 15000);
  };
  await signIn("admin", PASSWORD);  // The SYNTHETIC administrator.

  // 1. The home: the feed, My tracking (at most five rows) and Sources and data status, closed; Events is the current
  // top-bar section on /, and there is no Desk item.
  await open("/");
  check("1. / is the Events home, titled Events", await evaluate(`document.querySelector('article[data-page="home"] h1')
    ?.textContent.trim() === "Events" && document.title.startsWith("Events")`), await evaluate(`document.title`));
  check("1. the home lists the feed", (await rowsOf("feed")).length > 0);
  check("1. My tracking is on the page, with at most five rows", await evaluate(`!!document.querySelector("#desk-tracking")
    && document.querySelectorAll("#desk-tracking [data-track]").length <= 5`));
  check("1. Sources and data status is a closed fold", await evaluate(`document.querySelector("details#desk-sources")?.open
    === false`));
  check("1. Events is the current section and Feed its current page", await evaluate(`(() => {
    const section = document.querySelector('nav.site-nav a[aria-current="page"]')?.textContent.trim();
    const page = document.querySelector('nav.site-subnav a[aria-current="page"]');
    return section === "Events" && page?.textContent.trim() === "Feed" && page.getAttribute("href") === "/"; })()`));
  check("1. the top bar has no Desk item", await evaluate(`![...document.querySelectorAll("nav.site-nav a, nav.site-subnav a")]
    .some((a) => a.textContent.trim() === "Desk")`));

  // 2. One feed and Older events: one row per record, the split before grouping, the first view's rules, Show 8 more.
  const feed = await rowsOf("feed");
  await openOlder();
  const older = await rowsOf("older");
  const ids = [...feed, ...older].map((one) => one.id);
  check("2. no record is listed twice, in the feed or under Older events", feed.length > 0 && older.length > 0
    && new Set(ids).size === ids.length, q(ids));
  const weigh = await row(WEIGH);
  const october = await row(OCTOBER, "older");
  check("2. the story's news article is a row in the feed, with no Inbox action", weigh?.record === "publisher"
    && !weigh.triage && !weigh.analyze && weigh.open === null, q(weigh));
  check("2. the story's October Inbox entry is a row under Older events, with its checkbox and Analyze",
    october?.record === "inbox" && october.triage && october.analyze, q(october));
  check("2. neither is listed under the other's Also reported by", weigh?.also === null && october?.also === null
    && !(await titles("feed")).includes(OCTOBER) && !(await titles("older")).includes(WEIGH));
  check("2. Older events also holds the Bank of Canada release and the BIS import", (await titles("older")).includes(BANK)
    && older.some((one) => one.record === "imported"), q(older));
  check("2. Older events gives the imports' statement and names the imported record that cannot be read", await evaluate(
    `(() => { const block = document.querySelector("#home-older [data-imports]");
      return block?.querySelector("h3")?.textContent.trim() === "Imported from a retained snapshot (1)"
        && block.querySelector("[data-imports-statement]").textContent.startsWith("Records explicitly imported from the retained BIS")
        && block.querySelector('[data-import-unreadable=${q(BROKEN)}]')?.textContent.trim() === ${q(BROKEN_LINE)}; })()`),
  String(await text("#home-older [data-imports]")));
  const parts = await evaluate(`[...document.querySelectorAll("li[data-home-item]")].map((li) => ({
    source: li.querySelector("[data-row-source]")?.textContent.trim() ?? "", type: li.querySelector("[data-row-source] .desk-type")
      ?.textContent.trim() ?? "", topic: li.querySelector("[data-topic]")?.textContent.trim() ?? "" }))`);
  check("2. each row shows its type mark, publisher and kind, and its topic", parts.length > 0 && parts.every((one) => one.type !== ""
    && one.source.includes("·") && one.topic !== ""), q(parts.filter((one) => !one.type || !one.topic)));
  check("2. a publisher row carries no processing tag", await evaluate(`!!document.querySelector('li[data-record="publisher"]')
    && !document.querySelector('li[data-record="publisher"] [data-processing]')`));
  check("2. the default view leaves out TechCrunch, listed only when chosen, and a line counts it",
    !(await titles("feed")).includes(TALKS) && (await text("[data-news-hidden-count]"))?.includes("TechCrunch"));
  const first = await rowsOf("feed");
  const perPublisher = {};
  for (const one of first) {
    const name = (await row(one.title)).source.split("·")[0];
    perPublisher[name] = (perPublisher[name] ?? 0) + 1;
  }
  check("2. the first view shows eight rows, at most two per publisher", first.length === 8
    && Object.values(perPublisher).every((n) => n <= 2), q(perPublisher));
  check("2. Show 8 more offers the rest", (await text("button[data-show-more]"))?.startsWith("Show 1 more"),
    String(await text("button[data-show-more]")));
  await click("button[data-show-more]");
  await waitFor(`document.querySelectorAll("li[data-home-item]:not(#home-older li)").length > 8`);
  const more = await titles("feed");
  check("2. Show 8 more appends the next row in order and nothing moves", same(more.slice(0, 8), first.map((one) => one.title))
    && more.length === 9 && more[8] === UNDATED, q(more));
  // Analyze on the October entry under Older events opens it in Analyze an event.
  await evaluate(`[...document.querySelectorAll("#home-older li[data-home-item]")].find((li) => li.dataset.homeItem
    === ${q(october?.id)})?.querySelector("button[data-analyze]").click(); true`);
  await waitFor(`location.pathname === "/events/analyze"`);
  check("2. its Analyze opens /events/analyze?inbox=<its id>", (await address())
    === `/events/analyze?inbox=${encodeURIComponent(october?.id ?? "")}`, await address());
  await back();

  // 3. Region: All regions opens; U.S. and Israel quick filters in the address; the words on the rows; a group's region
  // is its leader's; words in a headline and the publisher's country are not attributions.
  await open("/");
  check("3. / opens on All regions, with no region in the address", (await address()) === "/" && same(await pressed(), [""]));
  const regions = await evaluate(`[...document.querySelectorAll("li[data-home-item] [data-region-tag]")]
    .map((tag) => tag.textContent.trim())`);
  check("3. All regions lists attributed rows and rows with no stated region", regions.includes("U.S.")
    && regions.includes("No stated region"), q(regions));
  await click('button[data-region="us"]');
  await waitFor(`location.search === "?region=us"`);
  const us = await titles("feed");
  const usTags = await evaluate(`[...document.querySelectorAll("li[data-home-item]:not(#home-older li) [data-region-tag]")]
    .map((tag) => tag.textContent.trim())`);
  check("3. U.S. sets /?region=us and lists only rows attributed to the U.S.", same(us, [TWICE, TWICE, UNDATED])
    && usTags.every((tag) => tag === "U.S."), q(us));
  check("3. its count line names what it hides and the Older events part", (await countLine())
    === "Showing 3 of 3 attributed to the U.S. · 6 more in other regions or without a stated region · 1 under Older events",
  String(await countLine()));
  const fed = await row(TWICE);
  check("3. a scoped row shows U.S. with proposed series scope", fed?.region === "U.S." && fed.note === "proposed series scope",
    q(fed));
  check("3. its details give the scope, its status and the publisher's definition link", fed?.details
    .includes("series scope (proposed)") && fed.definitions.includes(FED_DEFINITION), q(fed?.definitions));
  check("3. the group led by the Fed entry keeps the leader's region; the VOA rows are not listed", !us.includes(WEIGH)
    && !us.includes(QUIET));
  await click("button[data-all-regions]");
  await waitFor(`location.search === ""`);
  check("3. the count line's All regions goes back to All regions", (await address()) === "/" && same(await pressed(), [""]));
  await click('button[data-region="il"]');
  await waitFor(`location.search === "?region=il"`);
  check("3. Israel sets /?region=il and says no Israeli source is connected", (await countLine())
    === "No Israeli source is connected yet, so no record is attributed to Israel." && (await titles("feed")).length === 0,
  String(await countLine()));
  await open("/?region=xx");
  check("3. an unknown region reads as All regions", same(await pressed(), [""]) && (await titles("feed")).length === 8);
  const eia = await row(OUTAGE);
  const wto = await row(NOTICE);
  check("3. EIA and WTO rows show No stated region, with no scope note", eia?.region === "No stated region"
    && wto?.region === "No stated region" && eia.note === null && wto.note === null, q([eia?.region, wto?.region]));
  check("3. a VOA report (a U.S. publisher) shows No stated region", (await row(WEIGH))?.region === "No stated region");
  await open("/?publisher=TechCrunch");
  check("3. a headline naming Israel and the U.S. stays at No stated region", (await row(TALKS))?.region === "No stated region",
    q(await row(TALKS)));

  // 4. Dates: Published with its basis on the row; First seen apart, never in the Published slot; Retrieved in Details.
  await open("/");
  await click("button[data-show-more]");
  await waitFor(`document.querySelectorAll("li[data-home-item]:not(#home-older li)").length > 8`);
  const outage = await row(OUTAGE);
  check("4. a published instant reads Published <day>, <time> UTC", outage?.published === "Published 16 Nov 2026, 14:00 UTC"
    && outage.firstSeen === null, q(outage));
  check("4. a date only reads Published <day> (date only)", (await row(NOTICE))?.published
    === "Published 13 Nov 2026 (date only)", String((await row(NOTICE))?.published));
  const undated = await row(UNDATED);
  check("4. no readable date reads Publication date not stated, First seen apart", undated?.published
    === "Publication date not stated" && undated.firstSeen === "First seen 17 Nov 2026, 15:00 UTC", q(undated));
  check("4. First seen never stands in the Published slot", await evaluate(`[...document.querySelectorAll("[data-published]")]
    .every((slot) => !slot.textContent.includes("First seen"))`));
  check("4. Details show Retrieved and no observation, which no record states", outage?.details.includes("Retrieved")
    && !outage.details.includes("Observation"), outage?.details);
  await openOlder();
  const imported = (await rowsOf("older")).find((one) => one.record === "imported");
  const importRow = imported ? await row(imported.title, "older") : null;
  check("4. the BIS import shows its listing date and label, and its details say it is not offered for triage",
    importRow?.published?.startsWith("Listed 30 Sep 2026") && importRow.importLabel !== null && !importRow.triage
    && importRow.details.includes("Not offered for headline triage."), q(importRow));
  check("4. its details call that date listing metadata, not the release's dateline (spec 8)", importRow?.details
    .includes("Listing metadata, not the release's dateline."), importRow?.details);
  check("4. a publisher row's details say where Analyze is available", (await row(BANK, "older"))?.details
    .includes("Available for the official feeds' entries; this report comes from a publisher feed"));

  // 5. Undated rows, one click away: after every dated row, a count while one lies past the rows shown, Show only these
  // under the current filters until Back to the full list, and the narrowed view, the filters and the rows shown kept
  // through a visit to an overview.
  await open("/");
  check("5. the undated row lies past the rows shown, and a line says how many there are", !(await titles("feed"))
    .includes(UNDATED) && (await text("p[data-undated-count]"))?.startsWith(
    "1 report without a readable publication date is listed after the dated ones."), String(await text("p[data-undated-count]")));
  await click("button[data-undated-only]");
  await waitFor(`!!document.querySelector("button[data-undated-back]")`);
  check("5. Show only these lists just the undated rows, with a counter", same(await titles("feed"), [UNDATED])
    && (await countLine()) === "Showing 1 of 1 without a readable publication date", String(await countLine()));
  await click('button[data-region="us"]');
  await waitFor(`location.search === "?region=us"`);
  check("5. the narrowed view keeps the current filters", same(await titles("feed"), [UNDATED])
    && (await countLine()) === "Showing 1 of 1 without a readable publication date");
  const left = (await row(UNDATED)).open;
  await click("li[data-home-item] a[data-open-event]");
  await waitFor(`location.pathname.startsWith("/events/inbox/")`);
  check("5. Open event leads to the row's overview", (await address()) === left, `${await address()} ${left}`);
  await back();
  check("5. back from the overview, the narrowed view and the filter are kept", (await address()) === "/?region=us"
    && same(await titles("feed"), [UNDATED]) && same(await pressed(), ["us"]) && !!(await text("button[data-undated-back]")));
  await click("li[data-home-item] button[data-analyze]");
  await waitFor(`location.pathname === "/events/analyze" && !!document.querySelector(".intake-form")
    && !document.querySelector(".analyze-entry-state.is-loading")`);
  check("5. Analyze's way back reads ← Events and leads to /", await evaluate(`(() => {
    const link = document.querySelector("a.analyze-back");
    return link?.textContent.trim() === "← Events" && link.getAttribute("href") === "/"; })()`));
  await click("a.analyze-back");
  await waitFor(homeReady);
  await sleep(300);
  check("5. by that link too, the narrowed view and the filter come back", (await address()) === "/?region=us"
    && same(await titles("feed"), [UNDATED]) && same(await pressed(), ["us"]) && questions.length === 0,
  `${await address()} ${q(questions)}`);
  await click("button[data-undated-back]");
  await waitFor(`!document.querySelector("button[data-undated-back]")`);
  check("5. Back to the full list lists the filter's rows again", same(await titles("feed"), [TWICE, TWICE, UNDATED]));
  await click("button[data-all-regions]");
  await waitFor(`location.search === ""`);
  await click("button[data-show-more]");
  await waitFor(`document.querySelectorAll("li[data-home-item]:not(#home-older li)").length > 8`);
  await evaluate(`[...document.querySelectorAll("li[data-home-item]")].find((li) => li.querySelector("[data-headline]")
    ?.textContent.trim().startsWith(${q(UNDATED)}))?.querySelector("a[data-open-event]").click(); true`);
  await waitFor(`location.pathname.startsWith("/events/inbox/")`);
  await back();
  check("5. back from an overview, the rows shown are kept and the row left from has the focus",
    (await titles("feed")).length === 9 && await evaluate(`document.activeElement?.closest("li[data-home-item]")
      ?.querySelector("[data-headline]")?.textContent.trim().startsWith(${q(UNDATED)}) ?? false`));

  // 6a. A refresh that adds an entry (the owner's refinement R1): the world's feeds hold one Fed entry more than its
  // stored records. Refresh feeds sends the one POST, then the page reads the home read, the Event Inbox and the
  // processing records once each; the new entry's row is in the feed at once, its checkbox selects it for triage and its
  // Analyze opens it in Analyze an event, all without a page reload (a marker set on window survives).
  await open("/");
  const beforeFound = await titles("feed");
  await evaluate(`window.homeMarker = "set before the refresh"; true`);
  let mark = chrome.requests.length;
  await click("button[data-refresh]");
  const added = await waitFor(`!!document.querySelector("[data-refresh-outcome]")
    && !document.querySelector("button[data-refresh]").disabled && [...document.querySelectorAll("li[data-home-item]")]
      .some((li) => li.querySelector("[data-headline]")?.textContent.trim() === ${q(FOUND)})`, 30000);
  await sleep(500);  // Time for a further read to go out, were the page to send one.
  const refreshed = chrome.requests.slice(mark);
  const posted = refreshed.findIndex((request) => request.method === "POST" && request.url === `${base}/api/desk/refresh`);
  const reads = ["/api/desk", "/api/inbox", "/api/events/processing"];
  check("6a. Refresh feeds sends one POST /api/desk/refresh, then exactly one GET each of /api/desk, /api/inbox and "
    + "/api/events/processing", added && !beforeFound.includes(FOUND) && posted >= 0
    && refreshed.filter((request) => request.method === "POST").length === 1
    && reads.every((path) => readsOf(path, mark + posted + 1) === 1 && readsOf(path, mark) === 1)
    && (await text("[data-refresh-outcome]"))?.startsWith("Refresh finished"),
  q(refreshed.map((request) => `${request.method} ${request.url.replace(base, "")}`)));
  const found = await row(FOUND);
  check("6a. the new entry's row is in the feed, first, with its checkbox and Analyze, and the page was not reloaded",
    found?.record === "inbox" && found.triage && found.analyze && (await titles("feed"))[0] === FOUND
    && (await evaluate(`window.homeMarker`)) === "set before the refresh", q(found));
  await clickIn(found?.id, "input[data-triage]");
  await waitFor(`!!document.querySelector("button[data-go-triage]")`);
  await click("button[data-go-triage]");
  check("6a. its checkbox selects it, and Go to triage brings the triage panel, holding it", await waitFor(
    `document.activeElement?.id === "triage-title" && document.querySelector(".triage-count")?.textContent.trim()
      === "1 of 25 selected"`) && (await row(FOUND))?.checked === true, String(await text(".triage-count")));
  await click(".triage-preview");
  check("6a. Preview triage lists the new entry in the triage panel", await waitFor(
    `!!document.querySelector('.triage-panel li.triage-input[data-entry=${q(found?.id ?? "")}]')`, 15000),
  String(await text(".triage-message")));
  await clickIn(found?.id, "button[data-analyze]");
  await waitFor(formReady);
  check("6a. its Analyze opens /events/analyze?inbox=<its id> with the form holding its headline, still without a reload",
    (await address()) === `/events/analyze?inbox=${encodeURIComponent(found?.id ?? "")}`
    && (await headlineValue()) === FOUND && (await evaluate(`window.homeMarker`)) === "set before the refresh",
  `${await address()} ${await headlineValue()}`);
  await back();
  check("6a. back on the home, the entry is still selected and the triage panel shows it again", await waitFor(
    `!!document.querySelector('.triage-panel li.triage-input[data-entry=${q(found?.id ?? "")}]')`, 15000)
    && (await row(FOUND))?.checked === true);

  // 6. An identical refresh keeps the order: every row the feed and Older events list, before and after a second
  // Refresh feeds with the same feed content, has the same id, place, dates, counts and words (Details aside, where
  // Retrieved moves), and no mark; the count line, the region buttons and the Source and Topic menus (each choice with
  // its numbers) read the same too. The second refresh is shown to have run: its outcome line says it finished, and
  // every feed was requested once more.
  await open("/");
  await showAll();
  await showOlder();
  const listing = () => evaluate(`({ rows: [...document.querySelectorAll("li[data-home-item]")].map((li) => {
      const face = li.cloneNode(true); face.querySelectorAll("details").forEach((d) => d.remove());
      return [li.dataset.homeItem, face.textContent.replace(/\\s+/g, " ").trim()]; }),
    count: document.querySelector("[data-count-line]")?.textContent ?? null,
    older: document.querySelector("#home-older")?.dataset.older ?? null,
    regions: [...document.querySelectorAll("button[data-region]")].map((b) => b.textContent.trim()),
    menus: ["topic", "publisher"].map((name) => [...document.querySelectorAll("select[data-filter-" + name + "] option")]
      .map((option) => option.textContent.trim())) })`);
  const first6 = await listing();
  const feeds6 = feedLogs(served);
  const outcomeBefore6 = await evaluate(`!!document.querySelector("[data-refresh-outcome]")`);
  mark = chrome.requests.length;
  await click("button[data-refresh]");
  await waitFor(`!!document.querySelector("[data-refresh-outcome]") && !document.querySelector("button[data-refresh]")
    .disabled`, 30000);
  for (let i = 0; i < 50 && readsOf("/api/events/processing", mark) === 0; i++) await sleep(100);
  await sleep(500);  // The reads answered: time for the page to draw them.
  const second6 = await listing();
  const outcome6 = await text("[data-refresh-outcome]");
  const grown6 = feedLogs(served);
  check("6. the second Refresh feeds finished: a new outcome line reads Refresh finished, and each of the 5 official "
    + "and 3 publisher feeds was requested once more", !outcomeBefore6 && (outcome6 ?? "").startsWith("Refresh finished")
    && grown6.inbox === feeds6.inbox + 5 && grown6.publishers === feeds6.publishers + 3,
  q({ outcomeBefore6, outcome6, feeds6, grown6 }));
  check("6. the row ids before and after a second Refresh feeds are equal, in the same order",
    first6.rows.length === 13 && same(first6.rows.map(([id]) => id), second6.rows.map(([id]) => id))
    && readsOf("/api/desk", mark) === 1,
  q({ before: first6.rows.map(([id]) => id), after: second6.rows.map(([id]) => id) }));
  check("6. each row reads the same (dates, First seen, counts, no mark), and so do the count line, the region buttons "
    + "and the Source and Topic menus with their numbers", same(first6, second6) && first6.menus[0].length > 1
    && first6.menus[1].length > 1, q({ before: first6, after: second6 }));

  // 7. Analyze shows only on the rows the server can analyse: Event Inbox entries with an official link and imported
  // BIS records, never a publisher-feed row; it opens /events/analyze?inbox=<the row's leading Inbox record>.
  const eligible = await evaluate(`[...document.querySelectorAll("li[data-home-item]")].map((li) => ({
    id: li.dataset.homeItem, record: li.dataset.record, analyze: !!li.querySelector("button[data-analyze]") }))`);
  check("7. Analyze is on every Event Inbox entry and imported BIS record, and on no publisher-feed row",
    eligible.some((one) => one.record === "publisher") && eligible.some((one) => one.record === "imported")
    && eligible.every((one) => one.analyze === (one.record !== "publisher")), q(eligible));
  const importedRow = eligible.find((one) => one.record === "imported");
  await clickIn(importedRow?.id, "button[data-analyze]");
  await waitFor(formReady);
  check("7. Analyze on the imported BIS record opens /events/analyze?inbox=<its id> with the form filled",
    (await address()) === `/events/analyze?inbox=${encodeURIComponent(importedRow?.id ?? "")}`
    && ((await headlineValue()) ?? "") !== "", `${await address()} ${await headlineValue()}`);
  await back();

  // 8. Groups: the VOA report repeating the Fed's title sits once, under "Also reported by" on the Fed entry it repeats;
  // the two Fed entries with that title a day apart are two rows, each with its own checkbox and Analyze, and the
  // repeat sits under the earlier.
  await open("/");
  await showAll();
  await showOlder();
  const pair = await rowsTitled(TWICE);
  check("8. the two Fed entries with one title a day apart are two rows, each with its own checkbox and Analyze",
    pair.length === 2 && pair[0].id !== pair[1].id && pair.every((one) => one.record === "inbox" && one.triage
      && one.analyze && one.source.startsWith("Official release Federal Reserve")), q(pair));
  check("8. the VOA report repeating them sits under the earlier one, with Also reported by Voice of America",
    pair[0]?.published === "Published 13 Nov 2026, 12:00 UTC" && pair[0].also === null
    && pair[1]?.published === "Published 12 Nov 2026, 12:00 UTC"
    && pair[1].also?.startsWith("Also reported by Voice of America"), q(pair));
  check("8. the repeat is no row of its own, in the feed or under Older events",
    (await rowsTitled(TWICE, "older")).length === 0 && pair.every((one) => one.record !== "publisher"));

  // 9. The source filter finds members: Source = Voice of America lists the rows it leads and the Fed row where it is
  // reported under "Also"; that row's Also line marks the match, and its Analyze and its selection carry the Fed entry.
  await open(`/?publisher=${encodeURIComponent(VOA)}`);
  check("9. Source = Voice of America lists its own rows and the Fed row where it is a member, in order",
    same(await titles("feed"), [WEIGH, QUIET, TWICE]) && (await evaluate(`document.querySelector(
      "select[data-filter-publisher]").value`)) === VOA, q(await titles("feed")));
  const member = await row(TWICE);
  check("9. on the member match the Also line is open, with Voice of America marked as the match", member?.match === VOA
    && member.also.includes("matches the source filter") && member.source.startsWith("Official release Federal Reserve")
    && member.id.startsWith("fed-monetary:"), q(member));
  await clickIn(member?.id, "input[data-triage]");
  await waitFor(`!!document.querySelector("button[data-go-triage]")`);
  await click("button[data-go-triage]");
  await waitFor(`document.activeElement?.id === "triage-title"`);
  await click(".triage-preview");
  check("9. selecting it and Go to triage carry the Fed entry's id, never the matching report's", await waitFor(
    `!!document.querySelector('.triage-panel li.triage-input[data-entry=${q(member?.id ?? "")}]')
      && document.querySelectorAll(".triage-panel li.triage-input:not(.is-context)").length === 1`, 15000)
    && (await text(".triage-count")) === "1 of 25 selected", String(await text(".triage-message")));
  await clickIn(member?.id, "button[data-analyze]");
  await waitFor(formReady);
  check("9. its Analyze opens /events/analyze?inbox=<the Fed entry's id>", (await address())
    === `/events/analyze?inbox=${encodeURIComponent(member?.id ?? "")}` && (await headlineValue()) === TWICE,
  await address());
  await back();
  const option = (name) => evaluate(`[...document.querySelectorAll("select[data-filter-publisher] option")]
    .find((one) => one.value === ${q(name)})?.textContent.trim() ?? null`);

  // 9a. A source found only under Older events is a choice too (the owner's refinement R2): the Bank of Canada's one
  // release lies under Older events. Its address keeps the choice after load, its menu number counts that row apart,
  // the count line names the Older events part, and Older events lists exactly its row. The numbers of VOA and BLS equal
  // the rows each lists in the feed and under Older events.
  await open(`/?publisher=${encodeURIComponent(BOC)}`);
  check("9a. after load the Source menu holds the Bank of Canada and the address keeps it", (await evaluate(
    `document.querySelector("select[data-filter-publisher]").value`)) === BOC && (await evaluate(
    `new URLSearchParams(location.search).get("publisher")`)) === BOC, await address());
  check("9a. the feed lists no row and the count line ends with the Older events part", (await titles("feed")).length === 0
    && (await countLine())?.endsWith("· 1 under Older events"), String(await countLine()));
  check("9a. its menu choice reads Bank of Canada (0 · 1 older)", (await option(BOC)) === "Bank of Canada (0 · 1 older)",
    String(await option(BOC)));
  await showOlder();
  check("9a. opening Older events lists exactly its row", same(await titles("older"), [BANK]), q(await titles("older")));
  const numbers = {};
  for (const name of [VOA, BLS]) {
    const label = await option(name);
    const [, count, older] = label?.match(/\((\d+)(?: · (\d+) older)?\)$/) ?? [];
    await setValue("select[data-filter-publisher]", name);
    await waitFor(`new URLSearchParams(location.search).get("publisher") === ${q(name)}`);
    await showAll();
    await showOlder();
    numbers[name] = { label, menu: [Number(count), Number(older ?? 0)], listed: [(await rowsOf("feed")).length,
      (await rowsOf("older")).length] };
  }
  check("9a. the menu numbers of VOA and BLS equal the rows each lists in the feed and under Older events",
    Object.values(numbers).every((one) => same(one.menu, one.listed)) && numbers[VOA].listed[0] === 3
    && numbers[BLS].listed[0] === 1, q(numbers));

  // 10. Triage from /: checkboxes only on Event Inbox entries; rows selected in the feed and under Older events, and Go to
  // triage holds them all.
  await open("/");
  await showAll();
  await showOlder();
  const boxes = await evaluate(`[...document.querySelectorAll("li[data-home-item]")].map((li) => ({
    record: li.dataset.record, triage: !!li.querySelector("input[data-triage]") }))`);
  check("10. the triage checkbox is on every Event Inbox entry and on no imported or publisher-feed row",
    boxes.some((one) => one.record !== "inbox") && boxes.every((one) => one.triage === (one.record === "inbox")), q(boxes));
  const october10 = await row(OCTOBER, "older");
  const later10 = (await rowsTitled(TWICE))[0];
  await clickIn(later10?.id, "input[data-triage]");
  await clickIn(october10?.id, "input[data-triage]");
  await click("#home-older > summary");
  await waitFor(`document.querySelector("#home-older")?.open === false`);
  check("10. the selection bar counts both and says the one under the closed Older events stays selected",
    await waitFor(`document.querySelector(".home-selected [role=status]")?.textContent.trim()
      === "2 selected · 1 not shown; it stays selected for triage"`), String(await text(".home-selected [role=status]")));
  await click("button[data-go-triage]");
  await waitFor(`document.activeElement?.id === "triage-title"`);
  await click(".triage-preview");
  check("10. Go to triage holds both, and the preview lists both entries", (await text(".triage-count"))
    === "2 of 25 selected" && await waitFor(`[${q(later10?.id ?? "")}, ${q(october10?.id ?? "")}].every((id) =>
      !!document.querySelector('.triage-panel li.triage-input[data-entry="' + id + '"]'))`, 15000),
  String(await text(".triage-message")));
  await click(".triage-clear");

  // 12. Old addresses: /events lands on / with its query and hash; the old draft addresses land on Analyze an event; the
  // overview, BIS snapshot and chains addresses are unchanged; the Not Found page links back to Events.
  await send("Page.navigate", { url: `${base}/events?region=us#home-older` });
  check("12. /events lands on /, keeping its query and hash", await waitFor(`${homeReady} && location.pathname === "/"`)
    && (await evaluate(`location.pathname + location.search + location.hash`)) === "/?region=us#home-older"
    && same(await pressed(), ["us"]), await evaluate(`location.href`));
  const draft = await evaluate(`fetch("/api/drafts").then((r) => r.json()).then((index) => index.drafts[0]?.id ?? null)`);
  await send("Page.navigate", { url: `${base}/events?draft=${draft}` });
  check("12. /events?draft=<id> lands on /events/analyze?draft=<id>", !!draft && await waitFor(
    `location.pathname === "/events/analyze" && !!document.querySelector("#draft-review-panel")`)
    && (await address()) === `/events/analyze?draft=${draft}`, await address());
  await send("Page.navigate", { url: `${base}/?draft=${draft}` });
  check("12. /?draft=<id> lands there too", await waitFor(`location.pathname === "/events/analyze"
    && !!document.querySelector("#draft-review-panel")`) && (await address()) === `/events/analyze?draft=${draft}`,
  await address());
  const overview = `/events/inbox/${encodeURIComponent(found?.id ?? "")}`;
  await send("Page.navigate", { url: `${base}${overview}` });
  check("12. the overview address is unchanged and opens the entry's overview", await waitFor(
    `!!document.querySelector("article.overview[data-kind=inbox]")`) && (await address()) === overview, await address());
  await send("Page.navigate", { url: `${base}/inbox/bis-snapshot` });
  check("12. the BIS snapshot address is unchanged", await waitFor(`!!document.querySelector("article.snapshot-page")`)
    && (await address()) === "/inbox/bis-snapshot", await address());
  await send("Page.navigate", { url: `${base}/events/chains` });
  check("12. the chains address is unchanged, with Chains its current item", await waitFor(
    `!!document.querySelector('[data-page="chains"]')`) && (await address()) === "/events/chains" && (await evaluate(
    `document.querySelector('nav.site-subnav a[aria-current="page"]')?.getAttribute("href")`)) === "/events/chains");
  await send("Page.navigate", { url: `${base}/no-such-page` });
  check("12. the Not Found page links Back to Events, to /", await waitFor(`!!document.querySelector("#missing-title")`)
    && await evaluate(`[...document.querySelectorAll(".state-panel a")].some((a) => a.textContent.trim() === "Back to Events"
      && a.getAttribute("href") === "/")`));

  // 13. The way back from Analyze restores the filters, Older events, the selection, the open triage results and the
  // focus; in the default view, the rows shown. Both by the Analyze page's "← Events".
  await open("/?region=us");
  await showOlder();
  const later13 = (await rowsTitled(TWICE))[0];
  const october13 = await row(OCTOBER, "older");
  await clickIn(later13?.id, "input[data-triage]");
  await clickIn(october13?.id, "input[data-triage]");
  await click("button[data-go-triage]");
  await click(".triage-preview");
  await waitFor(`!!document.querySelector('.triage-panel li.triage-input[data-entry=${q(october13?.id ?? "")}]')`, 15000);
  await clickIn(october13?.id, "button[data-analyze]");
  await waitFor(formReady);
  await click("a.analyze-back");
  await waitFor(`${homeReady} && document.querySelector("#home-older")?.open === true`);
  await sleep(300);
  const back13 = await evaluate(`(() => { const li = document.activeElement?.closest("li[data-home-item]");
    return { at: location.pathname + location.search, olderOpen: document.querySelector("#home-older")?.open ?? null,
      focused: li ? [li.dataset.homeItem, document.activeElement.matches("button[data-analyze]")] : null,
      checked: [...document.querySelectorAll("li[data-home-item] input[data-triage]:checked")]
        .map((box) => box.closest("li").dataset.homeItem) }; })()`);
  check("13. back from Analyze by ← Events: the region filter, Older events open, and the focus on the Analyze left from",
    back13.at === "/?region=us" && same(await pressed(), ["us"]) && back13.olderOpen === true
    && same(back13.focused, [october13?.id, true]), q(back13));
  check("13. the selection and the open triage results come back", same([...back13.checked].sort(),
    [later13?.id, october13?.id].sort()) && await waitFor(`[${q(later13?.id ?? "")}, ${q(october13?.id ?? "")}]
      .every((id) => !!document.querySelector('.triage-panel li.triage-input[data-entry="' + id + '"]'))`, 15000), q(back13));
  await click(".triage-clear");
  await open("/");
  await showAll();
  const shown13 = await titles("feed");
  await evaluate(`[...document.querySelectorAll("li[data-home-item]")].find((li) => li.querySelector("[data-headline]")
    ?.textContent.trim() === ${q(UNDATED)})?.querySelector("button[data-analyze]").click(); true`);
  await waitFor(formReady);
  await click("a.analyze-back");
  await waitFor(homeReady);
  await sleep(300);
  check("13. in the default view, the rows shown come back and the row left from has the focus, Older events closed",
    shown13.length === 10 && same(await titles("feed"), shown13) && (await evaluate(`document.querySelector("#home-older")
      ?.open`)) === false && await evaluate(`document.activeElement?.matches("button[data-analyze]")
      && document.activeElement.closest("li[data-home-item]")?.querySelector("[data-headline]")?.textContent.trim()
        === ${q(UNDATED)}`), q(shown13));

  // 13b. The top bar's Analyze an event (an empty form) notes the feed's place too, and "← Events" restores it: the
  // filter, the selection and Older events open, then in the default view the rows shown. A Ctrl-click (a new tab)
  // leaves this tab where it is with no note, as before.
  const subnavAnalyze = 'nav.site-subnav a[href="/events/analyze"]';
  const noteKey = "second-order:events-home-return";
  await open("/?region=us");
  await showOlder();
  const picked = [(await rowsTitled(TWICE))[0]?.id, (await row(OCTOBER, "older"))?.id];
  for (const id of picked) await clickIn(id, "input[data-triage]");
  const ctrl = await evaluate(`(() => {
    const cancel = (event) => event.preventDefault(); window.addEventListener("click", cancel, true);
    document.querySelector(${q(subnavAnalyze)}).dispatchEvent(new MouseEvent("click", { bubbles: true,
      cancelable: true, ctrlKey: true, button: 0 }));
    window.removeEventListener("click", cancel, true);
    return { note: sessionStorage.getItem(${q(noteKey)}), at: location.pathname + location.search }; })()`);
  check("13b. a Ctrl-click on the top bar's Analyze an event leaves this tab where it is and writes no note",
    ctrl.note === null && ctrl.at === "/?region=us", q(ctrl));
  await click(subnavAnalyze);
  await waitFor(formReady);
  const leftB = { at: await address(), headline: await headlineValue(),
    note: await evaluate(`sessionStorage.getItem(${q(noteKey)}) !== null`) };
  check("13b. the top bar's Analyze an event opens an empty form and notes the feed's place in this tab",
    leftB.at === "/events/analyze" && leftB.headline === "" && leftB.note === true, q(leftB));
  await click("a.analyze-back");
  await waitFor(`${homeReady} && document.querySelector("#home-older")?.open === true`);
  await sleep(300);
  const backB = await evaluate(`({ at: location.pathname + location.search,
    checked: [...document.querySelectorAll("li[data-home-item] input[data-triage]:checked")]
      .map((box) => box.closest("li").dataset.homeItem), note: sessionStorage.getItem(${q(noteKey)}) })`);
  check("13b. back by ← Events: the region filter, the selection and Older events open come back, the note used once",
    picked.every(Boolean) && backB.at === "/?region=us" && same(await pressed(), ["us"])
    && same([...backB.checked].sort(), [...picked].sort()) && backB.note === null, q({ backB, picked }));
  await open("/");
  await showAll();
  const pagedB = await titles("feed");
  await click(subnavAnalyze);
  await waitFor(formReady);
  await click("a.analyze-back");
  await waitFor(homeReady);
  await sleep(300);
  check("13b. in the default view, the rows shown after Show more come back, Older events closed",
    pagedB.length > 8 && same(await titles("feed"), pagedB) && (await evaluate(`document.querySelector("#home-older")
      ?.open`)) === false, q({ pagedB, now: await titles("feed") }));

  // 14. The phone: at 375 and 390 px nothing scrolls sideways; My tracking is a one-line strip that opens in place; the
  // region quick filters stay on the face and the other filters sit behind one button with the active count; the region
  // buttons, the actions and the checkbox tap areas are at least 44 px.
  const phone = () => evaluate(`(() => {
    const shown = (e) => !!e && e.getClientRects().length > 0 && getComputedStyle(e).display !== "none";
    const tall = (list) => [...document.querySelectorAll(list)].filter(shown)
      .map((e) => Math.round(e.getBoundingClientRect().height));
    const strip = document.querySelector("button[data-tracking-strip]");
    return { fits: document.documentElement.scrollWidth <= window.innerWidth, strip: shown(strip),
      stripText: strip?.textContent.trim() ?? null, stripTall: strip ? Math.round(strip.getBoundingClientRect().height) : 0,
      tracking: shown(document.querySelector(".home-tracking")), regions: tall("button[data-region]"),
      filters: shown(document.querySelector("#home-filters")), toggle: document.querySelector("button[data-filters-toggle]")
        ?.textContent.trim() ?? null, toggleShown: shown(document.querySelector("button[data-filters-toggle]")),
      actions: tall("li[data-home-item] button[data-analyze], li[data-home-item] a[data-open-event], "
        + "li[data-home-item] a[data-follow]"),
      checks: [...document.querySelectorAll("li[data-home-item] .home-check")].filter(shown).map((e) => {
        const box = e.getBoundingClientRect(); return [Math.round(box.width), Math.round(box.height)]; }) };
  })()`);
  const narrow = [];
  for (const width of [375, 390]) {
    await send("Emulation.setDeviceMetricsOverride", { width, height: 812, deviceScaleFactor: 2, mobile: true });
    await open("/");
    const closed = await phone();
    await click("button[data-tracking-strip]");
    await sleep(200);
    const tracked = await phone();
    await click("button[data-filters-toggle]");
    await sleep(200);
    const opened = await phone();
    await click('button[data-filter-type="official"]');
    await sleep(200);
    const chosen = await phone();
    await evaluate(`document.querySelectorAll('article[data-page="home"] details').forEach((d) => { d.open = true; }); true`);
    await sleep(400);
    const unfolded = await phone();
    const ok = closed.fits && closed.strip && /^My tracking: \d+ due · \d+ changed/.test(closed.stripText ?? "")
      && closed.stripTall >= 44 && !closed.tracking && tracked.tracking && closed.regions.length === 3
      && closed.regions.every((h) => h >= 44) && !closed.filters && closed.toggleShown
      && closed.toggle === "Filters · 0 active" && opened.filters && chosen.toggle === "Filters · 1 active"
      && closed.actions.length > 0 && closed.actions.every((h) => h >= 44) && closed.checks.length > 0
      && closed.checks.every(([w, h]) => w >= 44 && h >= 44) && tracked.fits && opened.fits && chosen.fits && unfolded.fits;
    if (!ok) narrow.push(`${width}: ${q({ closed, tracked, opened, chosen, unfolded })}`);
    check(`14. at ${width} px: no sideways scroll, the My tracking strip opens in place, three region buttons on the face, `
      + "the other filters behind one button with the active count, and 44 px region buttons, actions and checkboxes",
    ok, narrow.at(-1));
  }
  await send("Emulation.setDeviceMetricsOverride", { width: 1280, height: 900, deviceScaleFactor: 1, mobile: false });

  // 15. Sources: the fold gives each feed's latest request and each family's newest publication held, and lists the four
  // series scopes with their status and definition links. (The fault lines are read on the second server below.)
  await open("/");
  check("15. this world's feeds are current: no fault line", (await evaluate(`document.querySelectorAll("p[data-fault]")
    .length`)) === 0);
  await click("#desk-sources > summary");
  await waitFor(`document.querySelector("#desk-sources")?.open === true`);
  const fold = await evaluate(`({
    sources: [...document.querySelectorAll("#desk-sources li[data-source]")].map((li) => [li.dataset.source,
      li.querySelector(".desk-meta")?.textContent.trim() ?? ""]),
    scopes: [...document.querySelectorAll("#desk-sources table[data-scopes] tr[data-scope]")].map((tr) => [tr.dataset.scope,
      tr.dataset.scopeStatus, [...tr.querySelectorAll("a")].map((a) => a.getAttribute("href"))]),
    members: Object.fromEntries([...document.querySelectorAll('#desk-sources li[data-family="official-feeds"] '
      + 'li[data-member], #desk-sources li[data-family="publisher-feeds"] li[data-member]')]
      .map((li) => [li.dataset.member, [...li.querySelectorAll(".desk-meta")].map((p) => p.textContent.trim())
        .find((line) => line.startsWith("Requested ")) ?? null])) })`);
  // The refresh of step 1 ran on the machine's own clock, so the day is matched, not fixed.
  const summary15 = await evaluate(`document.querySelector("#desk-sources summary")?.textContent ?? ""`);
  check("15. the fold's summary gives each family's last retrieval", ["official", "publisher"].every((family) =>
    new RegExp(`${family} feeds retrieved \\d{1,2} [A-Z][a-z]{2}, \\d{2}:\\d{2} UTC`).test(summary15)), summary15);
  check("15. the fold lists each of the eight feeds with its latest request", fold.sources.length === 8
    && fold.sources.every(([, line]) => line.startsWith("Requested ")), q(fold.sources));
  // Each feed member's dates line: its last retrieval, then the newest publication it holds (Ruling 10), a date-only one
  // said so. The CPI feed holds only the undated release and the Employment Situation feed nothing: no date follows.
  const requested = "Requested \\d{1,2} [A-Z][a-z]{2} 2026, \\d{2}:\\d{2} UTC \\([^)]+\\)";
  const datesLine = (rest) => new RegExp(`^${requested}${rest}$`);
  const lines15 = { "fed-monetary": " · data through 2026-11-18 \\(today\\)",
    "eia-todayinenergy": " · data through 2026-11-16 \\(2 days ago\\)",
    "wto-news": " · data through 13 Nov 2026 \\(date only\\), 5 days ago", "bls-cpi": "", "bls-empsit": "",
    "voa-news": " · data through 2026-11-17 \\(1 day ago\\)", techcrunch: " · data through 2026-11-15 \\(3 days ago\\)",
    "boc-press": " · data through 2026-10-20 \\(29 days ago\\)" };
  check("15. the WTO's newest publication held is its date-only notice: data through 13 Nov 2026 (date only)",
    datesLine(lines15["wto-news"]).test(fold.members["wto-news"] ?? ""), String(fold.members["wto-news"]));
  check("15. the CPI feed (only an undated release) and the Employment Situation feed (nothing held) give their last "
    + "retrieval and no date", datesLine("").test(fold.members["bls-cpi"] ?? "")
    && datesLine("").test(fold.members["bls-empsit"] ?? ""), q([fold.members["bls-cpi"], fold.members["bls-empsit"]]));
  check("15. every feed member gives its last retrieval and the newest publication it holds",
    same(Object.keys(fold.members).sort(), Object.keys(lines15).sort())
    && Object.entries(lines15).every(([key, rest]) => datesLine(rest).test(fold.members[key] ?? "")), q(fold.members));
  check("15. the fold lists the four series scopes, each proposed, with https definition links", same(fold.scopes.map(
    ([source, status]) => [source, status]), [["fed-monetary", "proposed"], ["bls-cpi", "proposed"],
    ["bls-empsit", "proposed"], ["census-indicators", "proposed"]]) && fold.scopes.every(([, , links]) => links.length > 0
    && links.every((link) => link.startsWith("https://"))), q(fold.scopes));

  // 16. Read only on load: loading / sends GET requests only, reads the three reads once each, requests no feed and calls
  // no model.
  const feedsBefore16 = feedLogs(served);
  mark = chrome.requests.length;
  await open("/");
  await sleep(800);
  const loaded16 = chrome.requests.slice(mark).filter((request) => request.url.startsWith(base));
  check("16. loading / sends GET requests only and reads the home read, the Event Inbox and the processing records once each",
    loaded16.length > 0 && loaded16.every((request) => request.method === "GET")
    && reads.every((path) => readsOf(path, mark) === 1), q(loaded16.map((request) => `${request.method} ${request.url}`)));
  check("16. no feed was requested: both simulated networks' logs are unchanged (and with GET only, nothing was sent to "
    + "triage or a model)", same(feedLogs(served), feedsBefore16), q({ before: feedsBefore16, after: feedLogs(served) }));

  // 17. Credits: with Details closed, the EIA and WTO rows show their publishers' credits beside the headline, as do VOA's
  // rows; the Fed's credit stays in Details.
  const outage17 = await row(OUTAGE);
  const notice17 = await row(NOTICE);
  const weigh17 = await row(WEIGH);
  const fed17 = await row(TWICE);
  check("17. with Details closed, the EIA row reads credited as “Source: U.S. Energy Information Administration”",
    outage17?.detailsOpen === false && outage17.creditShown
    && outage17.credit === "credited as “Source: U.S. Energy Information Administration”", q(outage17));
  check("17. with Details closed, the WTO row reads credited as “WTO news”", notice17?.detailsOpen === false
    && notice17.creditShown && notice17.credit === "credited as “WTO news”", q(notice17));
  check("17. VOA's credit is on its row's face too", weigh17?.detailsOpen === false && weigh17.creditShown
    && weigh17.credit?.startsWith("credited as “"), q(weigh17));
  check("17. the Fed's credit is in Details only", fed17?.credit === null && (fed17?.detailCredit ?? "").startsWith("Credit: "),
    q(fed17));

  // 11. Refresh and its account binding: a second administrator is made through the Admin route, and signs in from
  // another tab of this browser while this home, opened for the first, stays open. Its Refresh names the first, is
  // refused in the server's words before anything is reserved or requested, and the page reads nothing again.
  const firstAdmin = (await evaluate(`fetch("/api/session").then((r) => r.json())`)).user?.user_id;
  const made = await evaluate(`fetch("/api/admin/users", { method: "POST", headers: { "Content-Type": "application/json",
    "X-Second-Order-Admin": "1", "X-Second-Order-Account": ${q(firstAdmin)} }, body: ${q(q(SECOND_ADMIN))} })
    .then(async (r) => ({ status: r.status, body: await r.json() }))`);
  const secondAdmin = made.body?.user?.user_id;
  const devtools = readFileSync(join(root, "chrome", "DevToolsActivePort"), "utf8").split("\n")[0].trim();
  const tab = await (await fetch(`http://127.0.0.1:${devtools}/json/new?about:blank`, { method: "PUT" })).json();
  const other = new WebSocket(tab.webSocketDebuggerUrl);
  await new Promise((done) => other.addEventListener("open", done, { once: true }));
  let calls = 0;
  const waiting = new Map();
  other.addEventListener("message", (event) => {
    const message = JSON.parse(event.data);
    if (message.id && waiting.has(message.id)) { waiting.get(message.id)(message); waiting.delete(message.id); }
  });
  const otherEval = (expression) => new Promise((done) => {
    const id = ++calls;
    waiting.set(id, (message) => done(message.result?.result?.value));
    other.send(JSON.stringify({ id, method: "Runtime.evaluate",
      params: { expression, returnByValue: true, awaitPromise: true } }));
  });
  const otherWait = async (expression, timeout = 15000) => {
    for (const start = Date.now(); Date.now() - start < timeout; await sleep(80)) if (await otherEval(expression)) return true;
    return false;
  };
  const otherGo = async (path) => {
    const id = ++calls;
    await new Promise((done) => { waiting.set(id, done); other.send(JSON.stringify({ id, method: "Page.navigate",
      params: { url: base + path } })); });
    await otherWait(`document.readyState === "complete"`);
  };
  const valueIn = (selector, value) => `(() => { const e = document.querySelector(${q(selector)});
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value").set.call(e, ${q(value)});
    e.dispatchEvent(new Event("input", { bubbles: true })); return true; })()`;
  await otherGo("/");
  await otherWait(`!!document.querySelector(".admin-bar button")`);
  await otherEval(`[...document.querySelectorAll(".admin-bar button")].find((b) => b.textContent.includes("Sign out"))
    ?.click(); true`);
  await otherWait(`!document.querySelector(".admin-bar")`);
  await otherGo("/sign-in");
  await otherWait(`!!document.querySelector(".shell-form")`);
  await otherEval(valueIn('.shell-form input[name="username"]', SECOND_ADMIN.username));
  await otherEval(valueIn('.shell-form input[name="password"]', SECOND_ADMIN.password));
  await otherEval(`document.querySelector(".shell-form button[type=submit]")?.click(); true`);
  const switched = await otherWait(`document.querySelector(".admin-account span")?.textContent
    === ${q(SECOND_ADMIN.display_name)}`);
  const cookieNow = (await evaluate(`fetch("/api/session").then((r) => r.json())`)).user?.user_id;
  check("11. a second administrator signs in from another tab; this browser's one session is now the second's while "
    + "this home, opened for the first, stays open", made.status === 201 && !!secondAdmin && secondAdmin !== firstAdmin
    && switched && cookieNow === secondAdmin && !!(await evaluate(`!!document.querySelector('article[data-page="home"]')`)),
  q({ made: made.status, cookieNow, secondAdmin }));
  const held11 = { feeds: feedLogs(served), reserved: reservations(served) };
  const sentMark = sent.length;
  mark = chrome.requests.length;
  await click("button[data-refresh]");
  const refused = await waitFor(`document.querySelector("[data-refresh-outcome] p")?.textContent === ${q(ACCOUNT_CHANGED)}
    && !document.querySelector("button[data-refresh]").disabled`, 15000);
  await sleep(500);  // Time for a read to go out, were the page to send one.
  const posts11 = sent.slice(sentMark).filter((request) => request.method === "POST");
  check("11. Refresh feeds sends the one POST naming the account the page was opened for, and the page says it was refused",
    refused && posts11.length === 1 && posts11[0].url === `${base}/api/desk/refresh` && posts11[0].account === firstAdmin
    && (await evaluate(`document.querySelector("[data-refresh-outcome]")?.dataset.refreshOutcome`)) === "error",
  q({ posts11, outcome: await text("[data-refresh-outcome]") }));
  check("11. it was refused before anything was reserved or requested: no feed requested, no reservation taken",
    same({ feeds: feedLogs(served), reserved: reservations(served) }, held11) && held11.reserved.length === 2,
  q({ held11, now: { feeds: feedLogs(served), reserved: reservations(served) } }));
  check("11. after the refusal the page reads nothing again", chrome.requests.slice(mark).filter((request) =>
    request.method === "GET" && request.url.startsWith(`${base}/api/`)).length === 0);
  other.close();
  await fetch(`http://127.0.0.1:${devtools}/json/close/${tab.id}`).catch(() => {});

  // RF1 and 15 on a second server: its regions file cannot be read (--home-regions broken), and its Desk clock is four
  // days later, so both feed families are stale.
  const servedBroken = join(root, "served-broken");
  mkdirSync(servedBroken);
  base = await startServer(servedBroken, ["--home-regions", "broken", "--desk-clock", LATER_CLOCK]);
  await signIn("admin", PASSWORD);
  await open("/");
  await showAll();
  await showOlder();
  const tags = await evaluate(`[...document.querySelectorAll("li[data-home-item]")].map((li) => [li.querySelector(
    "[data-region-tag]")?.textContent.trim(), !!li.querySelector("[data-region-note]")])`);
  check("RF1. with the regions file unreadable the home still renders, and every row reads No stated region",
    tags.length > 0 && tags.every(([tag, note]) => tag === "No stated region" && !note), q(tags));
  const faults = await evaluate(`[...document.querySelectorAll("p[data-fault]")].map((p) => [p.dataset.fault,
    p.textContent.replace(/\\s*Sources and data ›\\s*$/, "").trim(), p.querySelector('a[href="#desk-sources"]') !== null])`);
  check("RF1. one fault line names the regions file", faults.filter(([kind]) => kind === "regions").length === 1
    && same(faults.find(([kind]) => kind === "regions"), ["regions", "regions: the file cannot be read as JSON", true]),
  q(faults));
  await click('button[data-region="us"]');
  await waitFor(`location.search === "?region=us"`);
  check("RF1. the U.S. quick filter says attribution is unavailable, and lists no row", (await countLine())
    === "Regions cannot be attributed: the regions file cannot be read." && (await titles("feed")).length === 0
    && !(await evaluate(`!!document.querySelector("#home-feed > [data-empty]")`)), String(await countLine()));
  check("15. one stale line per feed family, each linking into Sources and data", same(faults.filter(([kind]) =>
    kind === "stale").map(([, words, link]) => [words.split(" were last refreshed on 17 Nov")[0], link]),
  [["The 5 inbox feeds", true], ["The 3 publisher feeds (1 official, 2 news)", true]]), q(faults));
  await evaluate(`document.querySelector('p[data-fault="stale"] a[href="#desk-sources"]').click(); true`);
  check("15. a fault line's link opens Sources and data, which says why the regions are missing", await waitFor(
    `document.querySelector("#desk-sources")?.open === true`) && (await text("#desk-sources [data-regions-problem]"))
    === "regions: the file cannot be read as JSON");

  // 2 on a third server, never refreshed (a new folder, the local operator, nothing fetched or imported): Older events,
  // with its count and the BIS snapshot link, is on the home before any refresh (spec 4.4; Ruling 11).
  const servedNew = join(root, "served-new");
  mkdirSync(servedNew);
  base = await startServer(servedNew, [], []);
  await open("/");
  check("2. a home never refreshed says so, and still shows Older events with its count", (await text(
    '[data-empty="never-refreshed"]'))?.startsWith("No feed has been requested on this machine yet.")
    && (await evaluate(`document.querySelector("#home-older")?.dataset.older`)) === "0"
    && (await text("#home-older > summary"))?.startsWith("Older events (0)"), String(await text("#home-older > summary")));
  await click("#home-older > summary");
  await waitFor(`!!document.querySelector("#home-older .home-older-body")`);
  check("2. opened before any refresh, Older events links to the retained BIS snapshot and lists nothing older",
    (await evaluate(`document.querySelector("#home-older .inbox-snapshot-link a")?.getAttribute("href")`))
      === "/inbox/bis-snapshot" && (await text("#home-older .inbox-snapshot-link"))?.includes("not a live feed")
    && (await text('#home-older [data-empty="older"]')) === "Nothing older is listed.",
  String(await text("#home-older")));

  // Nothing left the local servers, and the page logged no error.
  const outside = chrome.requests.filter((request) => !bases.some((at) => request.url.startsWith(at))
    && !request.url.startsWith("data:") && !request.url.startsWith("about:"));
  check("no request left the local server", outside.length === 0, q(outside.slice(0, 3)));
  // The one error expected: the browser's own line for the refused refresh of step 11 (401, account changed).
  const errors = chrome.errors.filter((error) => !(error.url.endsWith("/api/desk/refresh")
    && error.text.includes("status of 401")));
  check("the page logged no error but the refused refresh's 401", errors.length === 0
    && chrome.errors.length - errors.length === 1, q(chrome.errors.slice(0, 3)));
  chrome.close();
} finally {
  for (const child of children) child.kill();
  await sleep(300);
  rmSync(root, { recursive: true, force: true, maxRetries: 5 });
}
const failed = results.filter((ok) => !ok).length;
console.log(`${results.length - failed}/${results.length} passed`);
process.exit(failed ? 1 : 0);
