// Browser acceptance check for the Event Inbox's entries on the Events home (/), in one headless Chrome against
// tests/review_browser_server.py with --simulated-feeds: SYNTHETIC feeds behind the five allowlisted URLs, served by an
// in-process fake installed at startup, on a server without accounts (the local operator), whose one Refresh requests
// the five official feeds only. The entries are dated September and October 2026, so the home lists them under Older
// events; the one without a feed timestamp is placed by its first sighting, in the feed. The journey: an empty home ->
// Refresh -> choose an entry -> check its metadata -> enter the published text and a verified time -> preview the
// exact request -> approve one local mock -> save a human review -> reload and find the saved result. Then a mock
// refusal, an entry with no feed timestamp, protection of unsaved edits and of a loaded preview, no switching while an
// action is in flight, a second refresh in which one source fails and one entry's title changes (saved captures
// unchanged), and a reload served from the local cache. No model, provider or real feed is contacted, and the page
// requests nothing outside the local server.
//
//   cd frontend; npm run build; npm run test:browser:inbox
import { spawn } from "node:child_process";
import { createHash } from "node:crypto";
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
               "https://www.wto.org/library/rss/latest_news_e.xml"];  // The energy and trade feeds list nothing here.
const STATEMENT = "Simulated: Federal Reserve issues FOMC statement";
const STATEMENT_LINK = "https://www.federalreserve.gov/newsevents/pressreleases/monetary20260916a.htm";
const CPI = "Simulated: CPI rises 0.4 percent in August";
const PAYROLL = "Simulated: Payroll employment changes little in September";
const NO_TIME = "Simulated: Employment Situation entry without a timestamp";
const NEVER = "No feed has been requested on this machine yet. Refresh requests each connected feed once; there is no "
  + "charge.";  // The home before any refresh (desk.ts NEVER_REFRESHED).
const FED = "Board of Governors of the Federal Reserve System";  // The Source menu's value for the Fed.

const sleep = (ms) => new Promise((done) => setTimeout(done, ms));
const until = async (condition, timeout = 10000) => {
  for (const start = Date.now(); Date.now() - start < timeout; await sleep(50)) if (condition()) return true;
  return false;
};
const freePort = () => new Promise((done) => {
  const server = createServer().listen(0, "127.0.0.1", () => {
    const { port } = server.address();
    server.close(() => done(port));
  });
});
const root = mkdtempSync(join(tmpdir(), "second-order-inbox-check-"));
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
const captureHashes = () => Object.fromEntries(folder("intake").flatMap((capture) => folder("intake", capture)
  .map((name) => [`${capture}/${name}`, createHash("sha256").update(readFileSync(join(served, "intake", capture, name))).digest("hex")])));

try {
  mkdirSync(served);
  const port = await freePort();
  const base = `http://127.0.0.1:${port}`;
  const server = spawn(python, [join(repo, "tests/review_browser_server.py"), "--root", served, "--port", String(port),
    "--simulated-feeds"], { cwd: repo, stdio: ["ignore", "inherit", "inherit"] });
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
    const prototype = element instanceof HTMLTextAreaElement ? HTMLTextAreaElement.prototype
      : element instanceof HTMLSelectElement ? HTMLSelectElement.prototype : HTMLInputElement.prototype;
    Object.getOwnPropertyDescriptor(prototype, "value").set.call(element, ${JSON.stringify(value)});
    element.dispatchEvent(new Event("input", { bubbles: true }));
    element.dispatchEvent(new Event("change", { bubbles: true }));
    return true;
  })()`);
  const click = (selector) => evaluate(`document.querySelector(${JSON.stringify(selector)})?.click()`);
  const text = (selector) => evaluate(`document.querySelector(${JSON.stringify(selector)})?.textContent ?? ""`);
  const value = (selector) => evaluate(`document.querySelector(${JSON.stringify(selector)})?.value ?? null`);

  const requests = [];
  listeners.push((message) => {
    if (message.method === "Network.requestWillBeSent") {
      requests.push({ url: message.params.request.url, method: message.params.request.method });
    }
  });
  const held = [];
  listeners.push((message) => {
    if (message.method === "Fetch.requestPaused") held.push(message.params.requestId);
  });
  const posts = (part) => requests.filter((request) => request.method === "POST" && request.url.includes(part)).length;
  // window.confirm: answered from `answer`, each question recorded; leaving the page itself is always allowed.
  let answer = false;
  const questions = [];
  listeners.push((message) => {
    if (message.method !== "Page.javascriptDialogOpening") return;
    questions.push(message.params.message);
    void send("Page.handleJavaScriptDialog", { accept: message.params.type === "beforeunload" ? true : answer });
  });
  await send("Page.enable");
  await send("Runtime.enable");
  await send("Network.enable");
  await send("Emulation.setDeviceMetricsOverride", { width: 1280, height: 900, deviceScaleFactor: 1, mobile: false });
  const open = async (path) => {
    await send("Page.navigate", { url: base + path });
    await waitFor("document.readyState === 'complete'");
  };
  const homeReady = `!!document.querySelector('article[data-page="home"] #desk-sources')`;
  const headlineOf = `(li) => li.querySelector("[data-headline]")?.textContent.replace(/\\s*↗\\s*$/, "").trim()`;
  /** The rows' headlines: those of the feed, or those under Older events (`older`), in order. */
  const entries = (older = false) => evaluate(`[...document.querySelectorAll("li[data-home-item]")]
    .filter((li) => (li.closest("#home-older") !== null) === ${older}).map(${headlineOf})`);
  /** Shows every row the feed lists: the default view opens on its first view (dated rows first; undated rows fill it
   * only while no dated row is held back), and Show more adds the rest. */
  const showFeed = async () => {
    for (let i = 0; i < 10 && await evaluate(`!!document.querySelector("button[data-show-more]")`); i++) {
      await click("button[data-show-more]");
      await sleep(100);
    }
  };
  /** Opens Older events and shows every row it lists. */
  const showOlder = async () => {
    await evaluate(`(() => { const d = document.querySelector("#home-older"); if (d && !d.open) d.querySelector("summary")
      .click(); return true; })()`);
    await waitFor(`!!document.querySelector("#home-older .home-older-body")`);
    for (let i = 0; i < 10 && await evaluate(`!!document.querySelector("button[data-older-more]")`); i++) {
      await click("button[data-older-more]");
      await sleep(100);
    }
  };
  /** Every row's headline, the feed's then Older events', with every row shown. */
  const allEntries = async () => { await showFeed(); await showOlder(); return [...await entries(), ...await entries(true)]; };
  /** One row, by its headline, wherever it is listed; every row is shown first. */
  const rowOf = async (title) => { await showFeed(); await showOlder(); return `[...document.querySelectorAll("li[data-home-item]")]
    .find((li) => (${headlineOf})(li) === ${JSON.stringify(title)})`; };
  const openSources = async () => {
    await evaluate(`(() => { const d = document.querySelector("#desk-sources"); if (d && !d.open) d.querySelector("summary")
      .click(); return true; })()`);
    return waitFor(`document.querySelector("#desk-sources")?.open === true`);
  };
  /** Each feed's state as the sources fold lists it. */
  const sourceStates = async () => {
    await openSources();
    return evaluate(`Object.fromEntries([...document.querySelectorAll("#desk-sources li[data-source]")]
      .map((li) => [li.dataset.source, li.dataset.sourceState]))`);
  };
  const sourceLine = async (key) => { await openSources(); return text(`#desk-sources li[data-source="${key}"] .desk-meta`); };
  /** An official feed's recorded-request line, from its card in Sources and data (the Event Inbox read; Ruling 15). */
  const retrievalOf = async (key) => {
    await openSources();
    return text(`#desk-sources li[data-inbox-source="${key}"] .inbox-source-retrieval`);
  };
  const refreshLines = async () => { await openSources(); return text("#desk-sources .desk-refresh-lines"); };
  // The Events home, by the Analyze an event page's link back when it is shown (as a reader goes), else by address.
  const toInbox = async () => {
    if (await evaluate(`location.pathname === "/" && ${homeReady}`)) return true;
    if (await evaluate(`!!document.querySelector("a.analyze-back")`)) await click("a.analyze-back");
    else await open("/");
    return waitFor(`location.pathname === "/" && document.querySelectorAll("li[data-home-item]").length > 0`);
  };
  // Analyze on an entry's row, which opens the Analyze an event page with it.
  const choose = async (title) => (await toInbox()) && evaluate(`(() => { const li = ${await rowOf(title)};
    const button = li?.querySelector("button[data-analyze]"); if (!button || button.disabled) return false; button.click();
    return true; })()`);
  const formValues = () => evaluate(`({
    headline: document.querySelector('.intake-form input:not([type="url"]):not([type="date"]):not([type="time"]):not([type="checkbox"])')?.value,
    url: document.querySelector('.intake-form input[type="url"]')?.value,
    date: document.querySelector('.intake-form input[type="date"]')?.value,
    time: document.querySelector('.intake-form input[type="time"]')?.value,
    offset: document.querySelector(".intake-time select")?.value,
    text: document.querySelector(".intake-form textarea")?.value })`);
  const approve = ".intake-preview .intake-actions .button:not(.button-quiet)";
  const notes = ".human-review .review-field textarea";
  const preview = async (submit = true) => {
    if (submit) await click(".intake-form button[type=submit]");
    return waitFor(`!!document.querySelector(".intake-preview")`);
  };

  // 1. A first visit: nothing cached, nothing requested, nothing written.
  await open("/");
  check("the Events home shows its feed, never refreshed, with nothing held",
    await waitFor(`${homeReady} && !!document.querySelector('[data-empty="never-refreshed"]')`) &&
    Object.values(await sourceStates()).every((state) => state === "never_refreshed") &&
    Object.keys(await sourceStates()).length === 5 && (await entries()).length === 0 &&
    (await text('[data-empty="never-refreshed"]')) === NEVER);
  check("before any refresh there is no counter and no Show more, and the one fault line says the publisher feeds are "
    + "read on a server with accounts", !(await evaluate(`!!document.querySelector("[data-home-count]")`)) &&
    !(await evaluate(`!!document.querySelector("button[data-show-more]")`)) && JSON.stringify(await evaluate(
      `[...document.querySelectorAll("p[data-fault]")].map((p) => p.dataset.fault)`)) === JSON.stringify(["not_read"]));
  await sleep(300);
  check("loading the page requested no feed and wrote no inbox record",
    feedRequests().length === 0 && !existsSync(join(served, "event-inbox")) && posts("/api/") === 0);

  // 2. Refresh: the five listed feeds, once each, with the operator's contact; nothing else.
  await click("button[data-refresh]");
  const refreshDone = await waitFor(`!!document.querySelector("[data-refresh-outcome]") &&
    !document.querySelector("button[data-refresh]").disabled && !!document.querySelector("[data-home-count]")`, 15000);
  // The window holds one row, without a readable date; no dated row is held back, so it fills the first view (Ruling 14).
  check("the feed opens on its one row without a readable publication date, with no Show more and no line saying it "
    + "follows", refreshDone && JSON.stringify(await entries()) === JSON.stringify([NO_TIME]) &&
    !(await evaluate(`!!document.querySelector("button[data-show-more]") || !!document.querySelector("p[data-undated-count]")`)) &&
    (await text("[data-count-line]")) === "Showing 1 of 1 in the last 14 days, newest first", await text("[data-home-count]"));
  check("Refresh shows every entry the simulated feeds list, in the feed and under Older events",
    (await allEntries()).length === 5, JSON.stringify(await allEntries()));
  const firstRequests = feedRequests();
  check("the refresh requested exactly the five allowlisted feeds, once each, as an identified non-browser client",
    JSON.stringify(firstRequests.map((r) => r.url)) === JSON.stringify(FEEDS) &&
    firstRequests.every((r) => r.method === "GET" && r.user_agent.includes("contact: simulated-operator@example.invalid") &&
      !r.user_agent.includes("Mozilla")), JSON.stringify(firstRequests));
  check("each source reports its successful retrieval, with no fault line but the publisher feeds'",
    Object.values(await sourceStates()).every((state) => state === "ok") &&
    /^Requested \d{1,2} [A-Z][a-z]{2} 2026, \d{2}:\d{2} UTC · 2 new · 0 changed$/.test(await sourceLine("fed-monetary")) &&
    JSON.stringify(await evaluate(`[...document.querySelectorAll("p[data-fault]")].map((p) => p.dataset.fault)`))
      === JSON.stringify(["not_read"]), await sourceLine("fed-monetary"));
  check("Older events lists the dated entries by their feed timestamps; the one without a timestamp is placed by its "
    + "first sighting, in the feed", JSON.stringify(await entries(true)) === JSON.stringify([
    "Simulated: Minutes of the Federal Open Market Committee", PAYROLL, STATEMENT, CPI]) &&
    JSON.stringify(await entries()) === JSON.stringify([NO_TIME]), JSON.stringify([await entries(), await entries(true)]));
  // Read before the overview visit: a reload clears them.
  const refreshed = `${await text("[data-refresh-outcome]")} ${await refreshLines()}`;
  const statement = await evaluate(`(() => { const li = ${await rowOf(STATEMENT)};
    return { source: li.querySelector("[data-row-source]").textContent, published: li.querySelector("[data-published]")
      .textContent, topic: li.querySelector("[data-topic]").textContent,
      href: li.querySelector("a[data-open-event]").getAttribute("href") }; })()`);
  check("an entry's row shows its source, the feed's date and its topic, and links to its overview",
    statement.source.includes("Federal Reserve") && statement.published === "Published 16 Sep 2026, 18:00 UTC" &&
    statement.topic === "Monetary policy" && statement.href.startsWith("/events/"), JSON.stringify(statement));
  check("no row claims a processing state before any is recorded",
    !(await evaluate(`!!document.querySelector("li[data-home-item] [data-processing]")`)));
  await open(statement.href);
  await waitFor(`!!document.querySelector(".overview-facts")`);
  const facts = await text(".overview-facts");
  check("its overview shows the publisher, official link, raw feed timestamp, retrieval time and held text",
    facts.includes("Board of Governors of the Federal Reserve System") && facts.includes(STATEMENT_LINK) &&
    facts.includes("Wed, 16 Sep 2026 18:00:00 GMT (RSS pubDate) = 2026-09-16 18:00 UTC") &&
    /retrieved \d{4}-\d{2}-\d{2} \d{2}:\d{2} UTC/.test(facts) && facts.includes("Held text: the headline") &&
    facts.includes("when this inbox first saw the entry, not when it was published"), facts);
  await open("/");
  await waitFor(`document.querySelectorAll("li[data-home-item]").length > 0`);
  check("the refresh says when it finished, that each feed was requested once, and what each source added",
    /^Refresh finished \d{1,2} [A-Z][a-z]{2}, \d{2}:\d{2} UTC\. Each feed was requested once: 5 updated\./.test(refreshed) &&
    refreshed.includes("Federal Reserve: monetary policy press releases: 2 new, 0 unchanged, 0 changed."), refreshed);
  check("each requested source has one write-once retrieval record and its response kept beside the inbox",
    ["bls-cpi", "bls-empsit", "eia-todayinenergy", "fed-monetary", "wto-news"].every((key) =>
      JSON.stringify(folder("event-inbox", "acquisitions", key)) === JSON.stringify(["000001.json"]) &&
      folder("event-inbox", "raw", key).length === 1));
  const fedCard = await retrievalOf("fed-monetary");
  check("each official feed states its recorded request in Sources and data: status, complete body, hash, kept copy, "
    + "validators, parser, counts",
  /^Request 1, \d{4}-\d{2}-\d{2} \d{2}:\d{2} UTC: HTTP 200, body received complete, [\d,]+ bytes \(SHA-256 [0-9a-f]{12}…\), kept privately\. The response gave no cache validators\. Parsed by event-inbox-parser-0\.1\. Entries: 2 new, 0 unchanged, 0 changed\. 1 recorded request\.$/
    .test(fedCard), fedCard);
  const cards = await evaluate(`[...document.querySelectorAll("#desk-sources li[data-inbox-source]")].map((li) =>
    li.dataset.inboxSource)`);
  check("Sources and data holds a card for each of the five official feeds, with the retention statement under them",
    JSON.stringify(cards) === JSON.stringify(["fed-monetary", "bls-empsit", "bls-cpi", "eia-todayinenergy", "wto-news"])
    && (await text("#desk-sources .desk-retrievals .inbox-retention")).startsWith("Each source keeps at most ")
    && (await text("#desk-sources .desk-retrievals .inbox-retention")).includes("nothing there expires or is deleted."),
  JSON.stringify(cards));
  const noTime = await evaluate(`(() => { const li = ${await rowOf(NO_TIME)};
    return [li.querySelector("[data-published]").textContent, li.querySelector("[data-first-seen]")?.textContent ?? ""]; })()`);
  check("an entry without a feed timestamp says so, with its first sighting apart",
    noTime[0] === "Publication date not stated" && /^First seen \d{1,2} [A-Z][a-z]{2} 2026, \d{2}:\d{2} UTC$/.test(noTime[1]),
    JSON.stringify(noTime));
  await setValue("select[data-filter-publisher]", FED);
  check("a filter matching nothing in the feed says so, with no Show more, and counts its rows under Older events",
    await waitFor(`!!document.querySelector('[data-empty="filtered"]')`) &&
    !(await evaluate(`!!document.querySelector("button[data-show-more]")`)) &&
    (await text("[data-count-line]")) === "Showing 0 of 0 · 2 under Older events", await text("[data-count-line]"));
  await click("button[data-clear-filters]");
  check("clearing it shows the entries again", await waitFor(`location.search === "" &&
    document.querySelectorAll("li[data-home-item]").length > 0`) && (await allEntries()).length === 5);

  // 3. Choosing an entry fills only the headline and official link; the form is complete only with the operator's work.
  await send("Emulation.setTimezoneOverride", { timezoneId: "Pacific/Pago_Pago" });
  check("Analyze this event fills the form's headline and official link, nothing else",
    await choose(STATEMENT) && await waitFor(`!!document.querySelector(".intake-origin")`) &&
    JSON.stringify(await formValues()) === JSON.stringify({ headline: STATEMENT, url: STATEMENT_LINK, date: "", time: "",
                                                             offset: "", text: "" }), JSON.stringify(await formValues()));
  const origin = await text(".intake-origin");
  check("the form shows the feed timestamp as a suggestion, apart from the published text",
    origin.includes("Feed timestamp (RSS pubDate)") && origin.includes("Wed, 16 Sep 2026 18:00:00 GMT") &&
    origin.includes("Suggestion: 2026-09-16 18:00:00 UTC+00:00") && origin.includes("not a verified release") &&
    origin.includes("Feed excerpt, not the published text") && origin.includes("only repeats the headline"), origin);
  await click(".intake-form button[type=submit]");
  await sleep(300);
  check("without a time and text nothing is captured", posts("/api/intake") === 0);
  await click(".intake-use-suggestion");
  const filled = await formValues();
  check("the suggestion fills exactly the feed's date, time and offset, even in another browser time zone",
    filled.date === "2026-09-16" && filled.time === "18:00:00" && filled.offset === "+00:00", JSON.stringify(filled));
  const pasted = "Simulated published text of the statement, pasted by the operator.\nSecond paragraph.";
  await setValue(".intake-form textarea", pasted);
  await click(".intake-form button[type=submit]");
  await sleep(300);
  check("a suggested time must be confirmed against the release before previewing",
    posts("/api/intake") === 0 && (await text(".intake-message")).includes("checked the date, time and offset"));
  await click(".intake-time-verified input");
  check("the exact request preview appears once the operator confirms the time", await preview());
  const times = { supplied: await text(".intake-time-supplied strong"), utc: await text(".intake-time-utc strong") };
  const requestText = await evaluate(`document.querySelector(".intake-request pre").textContent`);
  check("the preview holds the verified time and the operator's text, unshifted by the browser's zone",
    times.supplied === "2026-09-16T18:00:00+00:00" && times.utc === "2026-09-16T18:00:00Z" &&
    requestText.includes("Simulated published text of the statement") && requestText.includes(STATEMENT_LINK),
    JSON.stringify(times));
  await send("Emulation.setTimezoneOverride", { timezoneId: "" });

  // 4. One explicitly approved local mock, a saved human review, and a reload.
  check("approval stays explicit and the local mock is the default",
    await evaluate(`document.querySelector('.intake-source-choice input[value="mock"]').checked &&
      document.querySelector(${JSON.stringify(approve)}).disabled`));
  await click(".intake-confirm input");
  await click(approve);
  check("one mock draft opens in the review screen",
    await waitFor(`!!document.querySelector(".human-review") && location.search.startsWith("?draft=")`, 15000));
  const draft = (await evaluate("location.search")).slice(7);
  await evaluate(`[...document.querySelectorAll(".review-status input")][1].click()`);
  await setValue(notes, "Reviewed after choosing the event from the inbox.");
  await click(".review-save-bar button");
  check("the human review is saved", await waitFor(`document.querySelector(".review-message.is-saved")?.textContent.includes("Saved version 1")`));
  check("exactly one capture and one attempt, sent from the approved saved request",
    folder("intake").length === 1 && folder("tracker-attempts").length === 1 &&
    readFileSync(join(served, "intake", folder("intake")[0], "request.json"))
      .equals(readFileSync(join(served, "tracker-attempts", folder("tracker-attempts")[0], "request.json"))));

  // 5. Back to the inbox with a saved preview open: it is saved, so nothing is asked; another entry starts the form afresh.
  questions.length = 0;
  check("going back over a saved preview asks nothing", await toInbox() && questions.length === 0, JSON.stringify(questions));
  await choose(CPI);
  check("another entry starts the form from it, approvals cleared, the earlier capture kept in Saved events",
    await waitFor(`!document.querySelector(".intake-preview") && !!document.querySelector(".intake-origin")`) &&
    (await formValues()).headline === CPI && folder("intake").length === 1 &&
    await waitFor(`document.querySelectorAll(".intake-saved-list li").length === 1`));

  // 6. A mock refusal from the CPI entry; the feed's excerpt never enters the request.
  await click(".intake-use-suggestion");
  await click(".intake-time-verified input");
  await setValue(".intake-form textarea", "Simulated CPI release text pasted by the operator.");
  await preview();
  check("the new preview starts with every approval cleared",
    !(await evaluate(`document.querySelector(".intake-confirm input").checked`)) &&
    await evaluate(`document.querySelector('.intake-source-choice input[value="mock"]').checked`));
  check("the feed excerpt is not the published text in the request",
    !(await evaluate(`document.querySelector(".intake-request pre").textContent`)).includes("the all items index rose"));
  await evaluate(`document.querySelectorAll(".intake-mock-choice input")[1].click()`);
  await click(".intake-confirm input");
  await click(approve);
  check("a mock refusal opens for review", await waitFor(`location.search !== "?draft=${draft}" &&
    document.querySelector(".draft-panel h3")?.textContent === ${JSON.stringify(CPI)}`, 15000) &&
    await waitFor(`document.querySelector(".draft-outcome .outcome-chip")?.textContent === "No draft"`));

  // 7. The saved review survives a reload, and the inbox is read again from its cache only.
  const requestsBefore = feedRequests().length;
  await open(`/events/analyze?draft=${draft}`);
  check("after a reload the review is still saved",
    await waitFor(`document.querySelector(".review-dirty")?.textContent === "All changes saved · version 1"`) &&
    (await value(notes)) === "Reviewed after choosing the event from the inbox.");
  await open("/");
  check("the reload shows the cached entries without requesting any feed",
    await waitFor(`document.querySelectorAll("li[data-home-item]").length > 0`) && (await allEntries()).length === 5 &&
    feedRequests().length === requestsBefore);
  const chips = () => evaluate(`Object.fromEntries([...document.querySelectorAll("li[data-home-item]")].map((li) =>
    [(${headlineOf})(li), li.querySelector("[data-processing]")?.textContent]))`);
  check("each entry's processing is read from local records: captured entries name their saved events, the rest stay not processed",
    await waitFor(`!!document.querySelector("li[data-home-item] [data-processing]")`) && (await chips())[STATEMENT] === "1 saved event" && (await chips())[CPI] === "1 saved event" &&
    (await chips())[PAYROLL] === undefined && (await chips())[NO_TIME] === undefined, JSON.stringify(await chips()));

  // 8. An entry with no feed timestamp: no suggestion, and the operator's own time is used.
  await choose(NO_TIME);
  await waitFor(`!!document.querySelector(".intake-origin")`);
  check("an entry without a timestamp offers no suggestion and leaves the time empty",
    !(await evaluate(`!!document.querySelector(".intake-use-suggestion")`)) &&
    (await text(".intake-origin-suggestion")).includes("The feed gives no timestamp") &&
    (await formValues()).date === "" && (await formValues()).time === "");
  await setValue(".intake-form textarea", "Simulated employment text typed by the operator.");
  // 9. Unsaved edits are protected: leaving the form for the inbox asks first, and staying keeps them.
  answer = false;
  questions.length = 0;
  await click("a.analyze-back");
  await sleep(200);
  check("leaving the form with unsaved edits asks first",
    questions.includes("Discard your unsaved edits to Analyze an event?"), JSON.stringify(questions));
  check("staying keeps the edits in place, on the same page",
    (await formValues()).text === "Simulated employment text typed by the operator." && (await formValues()).headline === NO_TIME &&
    await evaluate(`location.pathname === "/events/analyze"`));
  await setValue('.intake-form input[type="date"]', "2026-09-04");
  await setValue('.intake-form input[type="time"]', "08:30");
  await setValue(".intake-time select", "-04:00");
  // 10. No switching while an action is in flight; the capture still completes.
  await send("Fetch.enable", { patterns: [{ urlPattern: "*/api/intake", requestStage: "Request" }] });
  await click(".intake-form button[type=submit]");
  const pausedCapture = await until(() => held.length > 0);
  check("while the capture is in flight, no preview is shown yet", pausedCapture &&
    await evaluate(`!document.querySelector(".intake-preview")`));
  for (const requestId of held.splice(0)) await send("Fetch.continueRequest", { requestId });
  await send("Fetch.disable");
  check("the operator's own time is previewed without a feed suggestion",
    await preview(false) && (await text(".intake-time-supplied strong")) === "2026-09-04T08:30:00-04:00");

  // 11. A second refresh: one source fails and keeps its earlier entry; a changed title never touches saved captures.
  const saved = captureHashes();
  check("with the capture saved, the way back to the inbox asks nothing", (questions.length = 0, await toInbox()) &&
    questions.length === 0, JSON.stringify(questions));
  await click("button[data-refresh]");
  check("a partly failed refresh says so", await waitFor(`(document.querySelector("[data-refresh-outcome]")?.textContent ?? "")
    .includes("did not refresh") && !document.querySelector("button[data-refresh]").disabled`, 15000),
    await text("[data-refresh-outcome]"));
  await waitFor(`!!document.querySelector('p[data-fault="failed"]')`);
  const states = await sourceStates();
  const cpiLine = await sourceLine("bls-cpi");
  const cpiDetails = await evaluate(`(${await rowOf(CPI)})?.querySelector('[data-detail="retrieved"]')?.textContent ?? ""`);
  check("the failed source keeps its last good entry, retrieved at its last successful request, with the error shown",
    states["bls-cpi"] === "failed" && states["fed-monetary"] === "ok" && cpiLine.endsWith("The last request failed.") &&
    (await allEntries()).includes(CPI) && cpiDetails.endsWith("at its feed's latest successful request") &&
    (await text('p[data-fault="failed"]')).startsWith("BLS: the last request failed; entries shown are from "),
    JSON.stringify({ cpiLine, cpiDetails, fault: await text('p[data-fault="failed"]') }));
  check("the edited title appears on the home", (await allEntries()).includes(`${STATEMENT} (title edited in the feed)`));
  const second = `${await text("[data-refresh-outcome]")} ${await refreshLines()}`;
  check("the second refresh reports the changed entry, the reused ones and the failed source",
    second.includes("Federal Reserve: monetary policy press releases: 0 new, 1 unchanged, 1 changed.") &&
    second.includes("BLS: Consumer Price Index: did not refresh (HTTP 503); its earlier entries are kept."), second);
  const cpiRetrieval = await retrievalOf("bls-cpi");
  check("the failed request is recorded as such, beside the earlier one, and its card in Sources and data says so",
    /^Request 2, .*: HTTP 503, not retrieved\. HTTP 503 from the publisher\..* 2 recorded requests\.$/.test(cpiRetrieval) &&
    JSON.stringify(folder("event-inbox", "acquisitions", "bls-cpi")) === JSON.stringify(["000001.json", "000002.json"]),
  cpiRetrieval);
  const edited = await evaluate(`(${await rowOf(`${STATEMENT} (title edited in the feed)`)})
    ?.querySelector("[data-detail-version]")?.textContent ?? ""`);
  check("the edited entry's Details give its new version with when it was seen (spec 6.2)",
    /^version 2 of 2, seen \d{1,2} [A-Z][a-z]{2} 2026, \d{2}:\d{2} UTC$/.test(edited), edited);
  check("saved captures and their requests are byte-for-byte unchanged by the refresh",
    JSON.stringify(captureHashes()) === JSON.stringify(saved) && Object.keys(saved).length >= 9, Object.keys(saved).length);
  check("only the two refreshes reached the feeds: ten requests to the allowlisted URLs",
    feedRequests().length === 10 && feedRequests().every((r) => FEEDS.includes(r.url)));

  // 12. Reads only, and nothing outside the local server.
  const writes = requests.filter((r) => r.method !== "GET").map((r) => new URL(r.url).pathname.replace(/\/api\/intake\/[^/]+\//, "/api/intake/*/")
    .replace(/\/api\/drafts\/[^/]+\//, "/api/drafts/*/"));
  const allowed = new Set(["/api/desk/refresh", "/api/intake", "/api/intake/*/mock-drafts", "/api/drafts/*/reviews"]);
  check("every write was an explicit action: two refreshes (the home's one Refresh), three captures, two mocks, one review",
    writes.every((path) => allowed.has(path)) && posts("/api/desk/refresh") === 2 && writes.filter((p) => p === "/api/intake").length === 3 &&
    writes.filter((p) => p.endsWith("mock-drafts")).length === 2 && writes.filter((p) => p.endsWith("reviews")).length === 1,
    JSON.stringify(writes));
  const outside = requests.filter(({ url }) => !url.startsWith(base) && !url.startsWith("data:") && url !== "about:blank");
  check("the page requested nothing outside the local server", outside.length === 0, outside.map((r) => r.url).join(", "));
  ws.close();
} catch (error) {
  check("the inbox browser check ran to completion", false, error.stack ?? String(error));
} finally {
  for (const child of children) child.kill();
  await sleep(500);
  rmSync(root, { recursive: true, force: true, maxRetries: 10, retryDelay: 200 });
}

const failed = results.filter((ok) => !ok).length;
console.log(`\n${results.length - failed}/${results.length} passed`);
process.exit(failed === 0 ? 0 : 1);
