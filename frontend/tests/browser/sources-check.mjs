// Browser acceptance check for the Event Inbox's energy and trade sources on the Events home (/), in one headless Chrome
// against tests/review_browser_server.py with --simulated-feeds sources (SYNTHETIC feeds behind the five allowlisted
// URLs, the energy and trade ones shaped like EIA's and WTO's real feeds) and --simulated-triage (an in-process fake
// that records every triage request it receives), on a server without accounts. The entries are dated September and
// October 2026, so the home lists them under Older events. The journey: the five sources in the sources fold, never
// refreshed -> Refresh: each feed once -> energy articles and trade news labelled apart from statistical releases, with
// their kinds, topics and credits on their rows and their feed timestamps undisturbed on their overviews -> topic and
// source filters over what is held, requesting nothing -> a second refresh in which one energy article leaves its feed
// (retained history) and the trade feed fails (its entries kept) -> triage of energy and trade entries, current and
// retained, on the simulated fake -> Analyze this event fills only the headline and official link -> a reload served
// from the local cache. No model, provider or real feed is contacted, and the page requests nothing outside the local
// server.
//
//   cd frontend; npm run build; npm run test:browser:sources
import { spawn } from "node:child_process";
import { existsSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, rmSync } from "node:fs";
import { createServer } from "node:net";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const repo = resolve(dirname(fileURLToPath(import.meta.url)), "../../..");
const python = process.env.SECOND_ORDER_PYTHON ?? "python";
const chromePath = [process.env.SECOND_ORDER_CHROME, "C:/Program Files/Google/Chrome/Application/chrome.exe",
  "C:/Program Files (x86)/Google/Chrome/Application/chrome.exe",
  "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "/usr/bin/google-chrome", "/usr/bin/chromium",
  "/usr/bin/chromium-browser"].find((path) => path && existsSync(path));
if (!chromePath) throw new Error("Chrome was not found; set SECOND_ORDER_CHROME to its executable.");
if (!existsSync(join(repo, "frontend/dist/index.html"))) throw new Error("Build the client first: npm run build");

const FEEDS = ["https://www.federalreserve.gov/feeds/press_monetary.xml", "https://www.bls.gov/feed/empsit.rss",
               "https://www.bls.gov/feed/cpi.rss", "https://www.eia.gov/rss/todayinenergy.xml",
               "https://www.wto.org/library/rss/latest_news_e.xml"];
const KEYS = ["fed-monetary", "bls-empsit", "bls-cpi", "eia-todayinenergy", "wto-news"];
const STATEMENT = "Simulated: Federal Reserve issues FOMC statement";
const PAYROLL = "Simulated: Payroll employment changes little in September";
const CPI = "Simulated: CPI rises 0.4 percent in August";
const EXPORTS = "Simulated: Hydro-Québec electricity exports to New England fell";
const MARGINS = "Simulated: Refinery margins rose in the third quarter";
const WINTER = "Simulated: Winter heating expenditures will vary by fuel";
const MORATORIUM = "Simulated: Members agree to extend the e-commerce moratorium";
const FORECAST = "Simulated: Trade forecast raised for 2026";
const EXPORTS_LINK = "https://www.eia.gov/todayinenergy/detail.php?id=90001";
const MORATORIUM_LINK = "https://www.wto.org/english/news_e/news26_e/synth_08oct26_e.htm";

const sleep = (ms) => new Promise((done) => setTimeout(done, ms));
const freePort = () => new Promise((done) => {
  const server = createServer().listen(0, "127.0.0.1", () => {
    const { port } = server.address();
    server.close(() => done(port));
  });
});
const root = mkdtempSync(join(tmpdir(), "second-order-sources-check-"));
const served = join(root, "served");
const profile = join(root, "chrome");
const children = [];
const results = [];
const check = (name, ok, detail = "") => {
  results.push(ok);
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}${detail && !ok ? `  (${detail})` : ""}`);
};
const folder = (...parts) => (existsSync(join(served, ...parts)) ? readdirSync(join(served, ...parts)).sort() : []);
const feedRequests = () => existsSync(join(served, "simulated-feeds", "requests.jsonl"))
  ? readFileSync(join(served, "simulated-feeds", "requests.jsonl"), "utf8").trim().split("\n").filter(Boolean).map(JSON.parse)
  : [];
const calls = () => folder("simulated-triage").filter((name) => name.startsWith("request-")).length;
const sent = (n) => JSON.parse(readFileSync(join(served, "simulated-triage", `request-${n}.json`), "utf8"));
const payload = (request) => { const text = request.messages[0].content; return JSON.parse(text.slice(text.indexOf("\n\n{") + 2)); };

try {
  mkdirSync(served);
  const port = await freePort();
  const base = `http://127.0.0.1:${port}`;
  const server = spawn(python, [join(repo, "tests/review_browser_server.py"), "--root", served, "--port", String(port),
    "--simulated-feeds", "sources", "--simulated-triage"], { cwd: repo, stdio: ["ignore", "inherit", "inherit"] });
  children.push(server);
  let started = false;
  for (let i = 0; i < 150 && !started; i++) {
    try { started = (await fetch(`${base}/api/drafts`)).ok; } catch { await sleep(200); }
  }
  if (!started) throw new Error("The review server did not start.");

  const chrome = spawn(chromePath, ["--headless=new", "--remote-debugging-port=0", `--user-data-dir=${profile}`,
    "--no-first-run", "--disable-gpu", "about:blank"], { stdio: "ignore" });
  children.push(chrome);
  let socketUrl;
  for (let i = 0; i < 150 && !socketUrl; i++) {
    try {
      const devtools = readFileSync(join(profile, "DevToolsActivePort"), "utf8").split("\n")[0].trim();
      socketUrl = (await (await fetch(`http://127.0.0.1:${devtools}/json/list`)).json())
        .find((target) => target.type === "page")?.webSocketDebuggerUrl;
    } catch { /* starting */ }
    if (!socketUrl) await sleep(200);
  }
  if (!socketUrl) throw new Error("Chrome's DevTools endpoint did not start.");

  const ws = new WebSocket(socketUrl);
  await new Promise((done) => ws.addEventListener("open", done, { once: true }));
  let counter = 0;
  const pending = new Map();
  const listeners = [];
  ws.addEventListener("message", (event) => {
    const message = JSON.parse(event.data);
    if (message.id && pending.has(message.id)) {
      pending.get(message.id)(message);
      pending.delete(message.id);
    } else listeners.forEach((listener) => listener(message));
  });
  const send = (method, params = {}) => new Promise((done, fail) => {
    const id = ++counter;
    pending.set(id, (message) => message.error ? fail(new Error(message.error.message)) : done(message.result));
    ws.send(JSON.stringify({ id, method, params }));
  });
  const evaluate = async (expression) =>
    (await send("Runtime.evaluate", { expression, returnByValue: true, awaitPromise: true })).result.value;
  const waitFor = async (expression, timeout = 10000) => {
    for (const start = Date.now(); Date.now() - start < timeout; await sleep(80)) {
      if (await evaluate(expression)) return true;
    }
    return false;
  };
  const setValue = (selector, value) => evaluate(`(() => {
    const element = document.querySelector(${JSON.stringify(selector)});
    if (!element) return false;
    Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, "value").set.call(element, ${JSON.stringify(value)});
    element.dispatchEvent(new Event("change", { bubbles: true }));
    return true;
  })()`);
  const click = (selector) => evaluate(`document.querySelector(${JSON.stringify(selector)})?.click()`);
  const text = (selector) => evaluate(`document.querySelector(${JSON.stringify(selector)})?.textContent ?? ""`);

  const requests = [];
  const consoleErrors = [];
  listeners.push((message) => {
    if (message.method === "Network.requestWillBeSent") {
      requests.push({ url: message.params.request.url, method: message.params.request.method });
    }
    if (message.method === "Runtime.exceptionThrown") consoleErrors.push({ text: message.params.exceptionDetails.text, url: "" });
    if (message.method === "Log.entryAdded" && message.params.entry.level === "error") {
      consoleErrors.push({ text: message.params.entry.text, url: message.params.entry.url ?? "" });
    }
  });
  await send("Page.enable");
  await send("Runtime.enable");
  await send("Network.enable");
  await send("Log.enable");
  await send("Emulation.setDeviceMetricsOverride", { width: 1280, height: 900, deviceScaleFactor: 1, mobile: false });
  const homeReady = `!!document.querySelector('article[data-page="home"] #desk-sources')`;
  const open = async (path) => {
    await send("Page.navigate", { url: base + path });
    await waitFor(`document.readyState === 'complete' && ${homeReady}`);
  };
  /** Opens the sources fold and waits for it. */
  const openSources = async () => {
    await evaluate(`(() => { const d = document.querySelector("#desk-sources"); if (d && !d.open) d.querySelector("summary")
      .click(); return true; })()`);
    return waitFor(`document.querySelector("#desk-sources")?.open === true`);
  };
  /** Shows every row: the feed's after Show more, and Older events', opened. */
  const showAll = async () => {
    for (let i = 0; i < 10 && await evaluate(`!!document.querySelector("button[data-show-more]")`); i++) {
      await click("button[data-show-more]");
      await sleep(80);
    }
    await evaluate(`(() => { const d = document.querySelector("#home-older"); if (d && !d.open) d.querySelector("summary")
      .click(); return true; })()`);
    await waitFor(`!!document.querySelector("#home-older .home-older-body")`);
  };
  const apiCalls = () => requests.filter((r) => r.url.startsWith(`${base}/api/`)).length;
  const headlineOf = `(li) => li.querySelector("[data-headline]")?.textContent.replace(/\\s*↗\\s*$/, "").trim()`;
  /** The headlines of the feed's rows, or of those under Older events (`older`), in order. */
  const entries = (older = false) => evaluate(`[...document.querySelectorAll("li[data-home-item]")]
    .filter((li) => (li.closest("#home-older") !== null) === ${older}).map(${headlineOf})`);
  const entryJs = (title) => `[...document.querySelectorAll("li[data-home-item]")].find((li) =>
    (${headlineOf})(li) === ${JSON.stringify(title)})`;
  const entry = (title) => evaluate(`(() => { const li = ${entryJs(title)}; if (!li) return null;
    const part = (selector) => li.querySelector(selector)?.textContent.trim() ?? null;
    return { source: part("[data-row-source]"), topic: part("[data-topic]"), published: part("[data-published]"),
      credit: part("span[data-credit]"), terms: li.querySelector('[data-detail="credit"] a')?.getAttribute("href") ?? null,
      retrieved: part('[data-detail="retrieved"]') ?? "", record: li.dataset.record,
      overview: li.querySelector("a[data-open-event]")?.getAttribute("href") ?? null, text: li.textContent }; })()`);
  /** The entry's Event overview facts (official link, raw feed timestamp and its problem); returns to the home after. */
  const overviewFacts = async (title) => {
    const href = (await entry(title))?.overview;
    if (!href) return "";
    await send("Page.navigate", { url: base + href });
    await waitFor(`!!document.querySelector(".overview-facts")`);
    const facts = await text(".overview-facts");
    await open("/");
    await showAll();
    return facts;
  };
  const sourceLine = async (key) => { await openSources(); return text(`#desk-sources li[data-source="${key}"] .desk-meta`); };
  const refreshLines = async () => { await openSources(); return text("#desk-sources .desk-refresh-lines"); };
  const select = (title) => evaluate(`(() => { const input = (${entryJs(title)})?.querySelector("input[data-triage]");
    if (!input || input.disabled) return false; input.click(); return true; })()`);
  // Analyze on an entry opens the Analyze an event page; from that page the way back leads to the home first.
  const choose = async (title) => {
    if (await evaluate(`!!document.querySelector("a.analyze-back")`)) {
      await evaluate(`document.querySelector("a.analyze-back").click(); true`);
      await waitFor(`location.pathname === "/" && !!document.querySelector("[data-home-count]")`);
      await showAll();
    }
    return evaluate(`(() => { const button = (${entryJs(title)})?.querySelector("button[data-analyze]");
      if (!button || button.disabled) return false; button.click(); return true; })()`);
  };
  const options = (name) => evaluate(`[...document.querySelectorAll('select[data-filter-${name}] option')].map((o) => o.textContent)`);
  const preview = async () => {
    const before = await evaluate(`document.querySelector(".triage-message")?.textContent ?? ""`);
    await click(".triage-preview");
    await waitFor(`!document.querySelector(".triage-preview").textContent.includes("Resolving")`);
    return waitFor(`!!document.querySelector(".triage-plan") && (document.querySelector(".triage-message")?.textContent ?? "") !== ${JSON.stringify(before)}`);
  };
  const counts = () => evaluate(`Object.fromEntries([...document.querySelectorAll(".triage-plan-counts span")].map((s) =>
    [s.textContent.replace(/^\\d+\\s*/, ""), Number(s.querySelector("strong").textContent)]))`);
  const formValues = () => evaluate(`({
    headline: document.querySelector('.intake-form input:not([type="url"]):not([type="date"]):not([type="time"]):not([type="checkbox"])')?.value,
    url: document.querySelector('.intake-form input[type="url"]')?.value,
    date: document.querySelector('.intake-form input[type="date"]')?.value,
    time: document.querySelector('.intake-form input[type="time"]')?.value,
    offset: document.querySelector(".intake-time select")?.value,
    text: document.querySelector(".intake-form textarea")?.value })`);
  const LAST_SEEN = "when it was last seen in its feed";
  const ORDER = [MORATORIUM, EXPORTS, MARGINS, FORECAST, WINTER, PAYROLL, STATEMENT, CPI];

  // 1. A first visit: the five sources in the sources fold, never refreshed; nothing requested.
  await open("/");
  await openSources();
  check("the Events home's sources fold lists the five fixed sources in order, never refreshed",
    JSON.stringify(await evaluate(`[...document.querySelectorAll("#desk-sources li[data-source]")].map((li) => li.dataset.source)`)) ===
      JSON.stringify(KEYS) &&
    await evaluate(`[...document.querySelectorAll("#desk-sources li[data-source]")].every((li) => li.dataset.sourceState === "never_refreshed")`));
  await sleep(300);
  check("loading the page requested no feed", feedRequests().length === 0 && !existsSync(join(served, "event-inbox")));

  // 2. Refresh: each of the five feeds once. The entries are dated September and October 2026, before the home's
  // 14-day window, so every one is a row under Older events.
  await click("button[data-refresh]");
  await waitFor(`!!document.querySelector("[data-home-count]") && !document.querySelector("button[data-refresh]").disabled`, 15000);
  await showAll();
  check("Refresh lists every usable entry of the five feeds, under Older events",
    await waitFor(`document.querySelectorAll("#home-older li[data-home-item]").length === 8`, 15000) &&
    (await entries()).length === 0, JSON.stringify(await entries(true)));
  const first = feedRequests();
  check("the refresh requested each allowlisted feed exactly once, in order, and nothing else",
    JSON.stringify(first.map((r) => r.url)) === JSON.stringify(FEEDS) && first.every((r) => r.method === "GET"),
    JSON.stringify(first.map((r) => r.url)));
  check("the rows are newest first by their dates; the energy and trade stamps are read as their days only",
    JSON.stringify(await entries(true)) === JSON.stringify(ORDER), JSON.stringify(await entries(true)));
  const firstLines = await refreshLines();
  check("the refresh says, per source, what was kept and what was skipped",
    firstLines.includes("EIA: Today in Energy: 3 new, 0 unchanged, 0 changed; refused: 2 skipped.") &&
    firstLines.includes("WTO: Latest news: 2 new, 0 unchanged, 0 changed; refused: 1 skipped."), firstLines);
  const energy = await entry(EXPORTS);
  check("an energy article keeps its ISO-8859-1 headline; its row shows its source, kind, topic and the credit EIA's "
    + "reuse terms ask for, beside the headline, with its terms linked in Details",
    energy?.source === "Official release EIA · analysis article" && energy.topic === "Energy, Trade" &&
    energy.credit === "credited as “Source: U.S. Energy Information Administration”" &&
    energy.terms === "https://www.eia.gov/about/copyrights_reuse.php", JSON.stringify(energy));
  check("its contradictory 09:00:00 EST stamp gives only its day, never a time",
    energy?.published === "Published 7 Oct 2026 (date only)" && !/\d{2}:\d{2}/.test(energy.published), energy?.published);
  const trade = await entry(MORATORIUM);
  check("a trade item's row shows its source, kind, topic, the credit the WTO asks for and its terms, and only its day",
    trade?.source === "Official release WTO · news announcement" && trade.topic === "Trade" &&
    trade.credit === "credited as “WTO news”" &&
    trade.terms === "https://www.wto.org/english/info_e/copyrights_permissions_e.htm" &&
    trade.published === "Published 8 Oct 2026 (date only)", JSON.stringify(trade));
  const kinds = await evaluate(`[...document.querySelectorAll("li[data-home-item]")].map((li) =>
    li.querySelector("[data-row-source]").textContent.replace(/^Official release /, ""))`);
  check("only the BLS rows are labelled statistical releases, apart from articles, news and policy announcements",
    kinds.filter((kind) => kind.endsWith("· statistical release")).length === 2 &&
    kinds.filter((kind) => kind.endsWith("· statistical release")).every((kind) => kind.startsWith("BLS ·")) &&
    (await entry(STATEMENT))?.source === "Official release Federal Reserve · policy announcement", JSON.stringify(kinds));
  const energyFacts = await overviewFacts(EXPORTS);
  check("its overview shows the official link and the fixed 09:00:00 EST stamp raw, with no instant, because EST contradicts an October date",
    energyFacts.includes(EXPORTS_LINK) && energyFacts.includes("Wed, 07 Oct 2026  09:00:00 EST") &&
    !energyFacts.includes("09:00:00 EST (pubDate) =") && energyFacts.includes("names EST (UTC-05:00), but US Eastern time was UTC-04:00"),
    energyFacts);
  const tradeFacts = await overviewFacts(MORATORIUM);
  check("the trade item's overview shows its link and only its date",
    tradeFacts.includes(MORATORIUM_LINK) && tradeFacts.includes("Thu, 08 Oct 2026 00:00:00 GMT") &&
    tradeFacts.includes("the date 2026-10-08 with a 00:00:00 placeholder time") && !tradeFacts.includes("2026-10-08 00:00 UTC"),
    tradeFacts);
  check("the trade feed's full-article content is never stored or shown",
    !(await text('article[data-page="home"]')).includes("full article body") &&
    !readFileSync(join(served, "event-inbox", "wto-news.json"), "utf8").includes("full article body"));

  // 3. Topic and source filters narrow what is held and request nothing; their menus count the rows under Older events.
  check("the filters offer every topic and every source held, each counting its rows under Older events",
    JSON.stringify(await options("topic")) === JSON.stringify(["All topics", "Monetary policy (0 · 1 older)",
      "Employment (0 · 1 older)", "Inflation (0 · 1 older)", "Energy (0 · 3 older)", "Trade (0 · 3 older)"]) &&
    JSON.stringify(await options("publisher")) === JSON.stringify(["All sources", "BLS (0 · 2 older)", "EIA (0 · 3 older)",
      "Federal Reserve (0 · 1 older)", "WTO (0 · 2 older)"]),
    JSON.stringify([await options("topic"), await options("publisher")]));
  const quiet = { api: apiCalls(), feeds: feedRequests().length };
  await setValue("select[data-filter-topic]", "energy");
  check("the Energy topic shows only the three energy articles, and the count line names them under Older events",
    await waitFor(`document.querySelectorAll("li[data-home-item]").length === 3`) &&
    JSON.stringify(await entries(true)) === JSON.stringify([EXPORTS, MARGINS, WINTER]) &&
    (await text("[data-count-line]")) === "Showing 0 of 0 · 3 under Older events", await text("[data-count-line]"));
  await setValue("select[data-filter-topic]", "");
  await setValue("select[data-filter-publisher]", "World Trade Organization");
  check("the WTO source shows only its two news items",
    await waitFor(`document.querySelectorAll("li[data-home-item]").length === 2`) &&
    JSON.stringify(await entries(true)) === JSON.stringify([MORATORIUM, FORECAST]));
  await setValue("select[data-filter-topic]", "energy");
  check("a topic and a source that do not meet show none, and say so",
    await waitFor(`document.querySelectorAll("li[data-home-item]").length === 0`) &&
    (await text('#home-older [data-empty="older"]')) === "No older row matches these filters." &&
    (await text('[data-empty="filtered"]')).startsWith("Nothing in the last 14 days matches these filters."));
  await click("button[data-clear-filters]");
  check("Clear filters clears both",
    await waitFor(`document.querySelectorAll("li[data-home-item]").length === 8`) &&
    (await evaluate(`document.querySelector("select[data-filter-topic]").value + "|" + document.querySelector("select[data-filter-publisher]").value`)) === "|");
  await sleep(200);
  check("filtering requested nothing: no API call and no feed request",
    apiCalls() === quiet.api && feedRequests().length === quiet.feeds, JSON.stringify({ quiet, api: apiCalls() }));

  // 4. A second refresh: one energy article leaves its feed, and the trade feed fails.
  await click("button[data-refresh]");
  check("a partly failed refresh says so",
    await waitFor(`(document.querySelector("[data-refresh-outcome]")?.textContent ?? "").includes("did not refresh")
      && !document.querySelector("button[data-refresh]").disabled`, 15000));
  await waitFor(`!!document.querySelector('p[data-fault="failed"]')`);
  check("the second refresh again requested each feed once, with no retry",
    feedRequests().length === 10 && JSON.stringify(feedRequests().slice(5).map((r) => r.url)) === JSON.stringify(FEEDS));
  const secondLines = await refreshLines();
  check("the failed trade source reports the error and keeps its last good entries, retrieved at its last success",
    secondLines.includes("WTO: Latest news: did not refresh (HTTP 503); its earlier entries are kept.") &&
    (await sourceLine("wto-news")).endsWith("The last request failed.") &&
    (await entry(MORATORIUM))?.retrieved.endsWith("at its feed's latest successful request") &&
    (await entry(FORECAST))?.retrieved.endsWith("at its feed's latest successful request") &&
    (await text('p[data-fault="failed"]')).startsWith("WTO: the last request failed; entries shown are from "),
    JSON.stringify({ secondLines, fault: await text('p[data-fault="failed"]') }));
  check("the energy source refreshed: its departed article is kept as history, saying where it was last seen",
    secondLines.includes("EIA: Today in Energy: 0 new, 2 unchanged, 0 changed; refused: 2 skipped; 1 no longer listed.") &&
    (await entry(WINTER))?.retrieved.endsWith(LAST_SEEN) && (await entry(EXPORTS))?.retrieved.endsWith(
      "at its feed's latest successful request"), JSON.stringify({ secondLines, winter: await entry(WINTER) }));
  await setValue("select[data-filter-topic]", "energy");
  check("the retained energy article is shown under the Energy filter, as history",
    await waitFor(`document.querySelectorAll("li[data-home-item]").length === 3`) &&
    JSON.stringify(await entries(true)) === JSON.stringify([EXPORTS, MARGINS, WINTER]) &&
    (await entry(WINTER))?.retrieved.endsWith(LAST_SEEN));
  await setValue("select[data-filter-topic]", "");
  await setValue("select[data-filter-publisher]", "World Trade Organization");
  check("the trade filter holds no retained history",
    await waitFor(`document.querySelectorAll("li[data-home-item]").length === 2`) &&
    !(await evaluate(`[...document.querySelectorAll("li[data-home-item]")].some((li) =>
      (li.querySelector('[data-detail="retrieved"]')?.textContent ?? "").endsWith(${JSON.stringify(LAST_SEEN)}))`)));
  await click("button[data-clear-filters]");
  await waitFor(`document.querySelectorAll("li[data-home-item]").length === 8`);

  // 5. Triage of energy and trade entries, current and retained, on the simulated fake.
  for (const title of [EXPORTS, WINTER, MORATORIUM, FORECAST, STATEMENT]) await select(title);
  check("five entries from three publishers are selected, the retained article included",
    (await text(".triage-count")) === "5 of 25 selected");
  await preview();
  check("the plan triages all five and compares only within each publisher",
    JSON.stringify(await counts()) === JSON.stringify({ "saved results reused": 0, "need a result": 5,
      "earlier entries as comparison context only": 0, "unresolved": 0, "from an earlier version": 0 }) &&
    (await text(".triage-plan-requests")).startsWith("Planned requests: 1, with 5 entries to triage and 2 pairs to compare") &&
    (await text(".triage-plan-pairs")).includes("0 of 2 candidate"), JSON.stringify(await counts()));
  check("previewing sent nothing", calls() === 0);
  await click(".triage-confirm input");
  await click(".triage-approve");
  await waitFor(`(document.querySelector(".triage-message")?.textContent ?? "").includes("recorded")`, 15000);
  const request = payload(sent(1));
  const byTitle = Object.fromEntries(request.entries.map((item) => [item.title, item]));
  check("one simulated request carried the five entries as recorded, timestamps unconverted and no article text",
    calls() === 1 && request.entries.length === 5 && request.comparison_context.length === 0 &&
    byTitle[EXPORTS].feed_timestamp.raw === "Wed, 07 Oct 2026  09:00:00 EST" && byTitle[EXPORTS].feed_timestamp.utc === null &&
    byTitle[MORATORIUM].feed_timestamp.utc === null && byTitle[EXPORTS].feed_category === "Energy" &&
    byTitle[MORATORIUM].publisher === "World Trade Organization" && !JSON.stringify(request).includes("full article body"),
    JSON.stringify(request.entries.map((item) => [item.title, item.feed_timestamp])));
  check("all five then reuse their saved results",
    await waitFor(`[...document.querySelectorAll(".triage-results .triage-row")].length === 5 &&
      [...document.querySelectorAll(".triage-results .triage-row")].every((r) => r.dataset.status === "reuse")`));
  await preview();
  check("previewing the same entries again requests nothing",
    (await text(".triage-message")).includes("Nothing to request") && calls() === 1);

  // 6. Analyze this event fills only the headline and official link, for an article and for a news item.
  const before = { feeds: feedRequests().length, calls: calls() };
  check("Analyze this event on an energy article fills only its headline and link",
    await choose(EXPORTS) && await waitFor(`!!document.querySelector(".intake-origin")`) &&
    JSON.stringify(await formValues()) === JSON.stringify({ headline: EXPORTS, url: EXPORTS_LINK, date: "", time: "",
                                                             offset: "", text: "" }), JSON.stringify(await formValues()));
  const energyOrigin = await text(".intake-origin");
  check("the form says what the entry is and how to credit it, and offers no time from the contradictory stamp",
    energyOrigin.includes("U.S. Energy Information Administration · Energy · Official article") &&
    energyOrigin.includes("Analysis article, not a statistical release.") &&
    energyOrigin.includes("Credit the publisher as “Source: U.S. Energy Information Administration”.") &&
    energyOrigin.includes("No suggestion: The feed's timestamp names EST") &&
    !(await evaluate(`!!document.querySelector(".intake-use-suggestion")`)), energyOrigin);
  check("Analyze this event on a trade item fills only its headline and link, with no time from its placeholder",
    await choose(MORATORIUM) && await waitFor(`(document.querySelector(".intake-origin")?.textContent ?? "").includes("WTO news")`) &&
    JSON.stringify(await formValues()) === JSON.stringify({ headline: MORATORIUM, url: MORATORIUM_LINK, date: "", time: "",
                                                             offset: "", text: "" }) &&
    (await text(".intake-origin")).includes("No suggestion: The feed gives the date 2026-10-08 with a 00:00:00 placeholder time"));
  await sleep(300);
  check("choosing entries fetched no article, requested no feed and sent nothing",
    feedRequests().length === before.feeds && calls() === before.calls &&
    requests.filter((r) => r.method === "POST" && r.url.includes("/api/intake")).length === 0);

  // 7. A reload and a narrow window: everything comes from the local cache.
  await open("/");
  await showAll();
  await waitFor(`document.querySelectorAll("li[data-home-item]").length === 8`);
  check("after a reload the same entries, the retained one among them, are read locally, with no feed request",
    JSON.stringify(await entries(true)) === JSON.stringify(ORDER) && (await entry(WINTER))?.retrieved.endsWith(LAST_SEEN) &&
    feedRequests().length === 10);
  await openSources();
  await send("Emulation.setDeviceMetricsOverride", { width: 375, height: 812, deviceScaleFactor: 1, mobile: true });
  await sleep(300);
  await click("button[data-filters-toggle]");
  await sleep(200);
  check("at phone width the filters and the sources fold fit without horizontal scrolling",
    await evaluate(`document.documentElement.scrollWidth <= window.innerWidth &&
      [...document.querySelectorAll("#home-filters select")].every((s) => s.getClientRects().length > 0 &&
        s.getBoundingClientRect().right <= window.innerWidth)`));
  await send("Emulation.setDeviceMetricsOverride", { width: 1280, height: 900, deviceScaleFactor: 1, mobile: false });

  // 8. Only explicit actions wrote, and nothing outside the local server was requested.
  const writes = requests.filter((r) => r.method !== "GET").map((r) => new URL(r.url).pathname
    .replace(/\/api\/triage\/triage-[0-9a-f]{24}\//, "/api/triage/*/"));
  const allowed = new Set(["/api/desk/refresh", "/api/triage", "/api/triage/*/simulated"]);
  check("every write was an explicit action: two refreshes (the home's one Refresh), triage previews and one approval",
    writes.every((path) => allowed.has(path)) && writes.filter((p) => p === "/api/desk/refresh").length === 2 &&
    writes.filter((p) => p.endsWith("/simulated")).length === 1, JSON.stringify(writes));
  check("no paid triage was possible or attempted", !folder("headline-triage", "requests").some((id) =>
    folder("headline-triage", "requests", id).includes("paid")));
  const outside = requests.filter(({ url }) => !url.startsWith(base) && !url.startsWith("data:") && url !== "about:blank");
  check("the page requested nothing outside the local server", outside.length === 0, outside.map((r) => r.url).join(", "));
  const pageErrors = consoleErrors.filter((error) => !/\/favicon\.ico$/.test(error.url));
  check("the page logged no errors (the favicon probe aside)", pageErrors.length === 0, JSON.stringify(pageErrors));
  ws.close();
} catch (error) {
  check("the sources browser check ran to completion", false, error.stack ?? String(error));
} finally {
  for (const child of children) child.kill();
  await sleep(500);
  rmSync(root, { recursive: true, force: true, maxRetries: 10, retryDelay: 200 });
}

const failed = results.filter((ok) => !ok).length;
console.log(`\n${results.length - failed}/${results.length} passed`);
process.exit(failed === 0 ? 0 : 1);
