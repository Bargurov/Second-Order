// Browser acceptance check for the Desk, whose news list, My tracking and sources fold are now the Events home at /
// (docs/superpowers/specs/2026-11-18-events-home-feed-design.md (private; not in the public repository):
// the Desk section left the top bar, and "Latest" is the
// home's feed), in one headless Chrome against tests/review_browser_server.py --desk: SYNTHETIC
// feeds behind the five allowlisted URLs, the synthetic copper world with two copper notes about one comparison, a
// synthetic fuels snapshot whose data ends 12 days before it was requested, a fixed copy of the freshness rules and a
// synthetic pilot whose statements are dated from the Desk's clock, all in temporary folders. The server is started three times: A, the local operator with a feed contact
// from the injected reader; B, accounts mode without a contact and with --desk-publishers synthetic (SYNTHETIC publisher
// feeds behind a simulated network: the administrator, partial coverage, a user's session); C, A's folder again with the
// Desk's clock three days later.
//
// Two numberings. "1." to "15." are the steps of the 2026-11-11 design (section 9), kept on the news-first page: the
// follow-up saves, the version binding, the closings, the copper closing with the copper files unchanged, the status
// rows, the roles and the address table. "N1." to "N11." are the steps of the news-first design
// (docs/superpowers/specs/2026-11-16-desk-news-first-design.md (private; not in the public repository),
// section 11): the one Refresh, Latest and its filter, the
// older fold (now Older events), the same-headline item, the fault lines, My tracking and the phone layout; "N12." binds
// the home's one Refresh to the account its page was opened for, in two tabs of the home (a second administrator signs in
// in a third tab of the browser while both stay open), shows the two tabs spend one quota, and dates the outcome line.
// Two proofs go beyond both lists:
// a lost reply on both writers (the DevTools Fetch domain fails the response after the server saved, or the request
// before it arrived) and the copper closing listed under Closed follow-ups with the copper files unchanged. Every owner
// text is a marked test value. No model, provider or real feed is contacted, and the feed contact appears in no reply and
// in no record.
//
// The inbox's SYNTHETIC feeds carry fixed dates (September and October 2026), so after a refresh only their entry with no
// stated time (first seen today) is in the feed, after Show more (the default view opens on its dated rows); the others
// are listed under Older events. The feed's own steps (N1-N7, N9, N11) therefore run on server B, whose SYNTHETIC
// publisher feeds are dated from its clock.
//
//   cd frontend; npm run build; npm run test:browser:desk
import { spawn, spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import { chmodSync, existsSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, rmSync, statSync, unlinkSync,
  writeFileSync } from "node:fs";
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

const CONTACT = "simulated-operator@example.invalid";  // The launcher's dummy contact; never a real address.
const MARK = "TEST VALUE, not the owner's view: ";
const PASSWORDS = { admin: "synthetic-admin-pass", "reader-a": "synthetic-reader-a" };
// SYNTHETIC: a second administrator, made through the Admin route by the first during the check (N12).
const SECOND_ADMIN = { username: "desk-admin-b", display_name: "desk-admin-b (synthetic)", role: "admin",
  password: "synthetic-desk-admin-b-pass" };
const FEEDS = ["https://www.federalreserve.gov/feeds/press_monetary.xml", "https://www.bls.gov/feed/empsit.rss",
  "https://www.bls.gov/feed/cpi.rss", "https://www.eia.gov/rss/todayinenergy.xml",
  "https://www.wto.org/library/rss/latest_news_e.xml"];
// The publisher feeds of --desk-publishers synthetic (tests/review_browser_server.py, DESK_PUBLISHER_FEEDS): the registry's
// TechCrunch and PR Newswire addresses and the five SYNTHETIC publishers', each answered with a SYNTHETIC feed.
const PUBLISHER_FEEDS = ["https://techcrunch.com/feed/",
  "https://www.prnewswire.com/rss/general-business-latest-news/general-business-latest-news-list.rss",
  "https://ledger.example.org/feed.xml", "https://courier.example.org/feed.xml", "https://gazette.example.org/feed.xml",
  "https://releases.example.org/feed.xml", "https://energy-office.example.org/feed.xml"];
const STATEMENT = "Simulated: Federal Reserve issues FOMC statement";
const EDITED = `${STATEMENT} (title edited in the feed)`;
const UNDATED = "Simulated: Employment Situation entry without a timestamp";  // No stated time: first seen today.
const CPI = "Simulated: CPI rises 0.4 percent in August";
const SAME_HEADLINE = "Synthetic Republic announces 15% tariff on imported steel";  // Gazette, then Courier 3 h later.
const OLDER_TITLE = "Synthetic Gazette looks back at the port strike of last month";  // Dated 30 days before.
const PRN_TITLE = "Synthetic Widgets Inc. announces a new plant";
const THIRD_LEDGER = "Synthetic Ledger: shipping insurers raised premiums";  // The Ledger's third report in the window.
const COMPARISON = "synthetic-annual-to-quarter";
const CITED = "k25-iupk-application-2026";  // A passage the world's comparison cites (tests/event_chain_fakes.py).
const COPPER_QUESTION = "TEST VALUE, not the owner's view: does the next quarter agree?";
// The SYNTHETIC pilot's waiting line and the note of its statement due within 7 days (tests/test_desk_view.py PILOT_NOTE;
// second_order/desk_view.py PILOT_WAITING).
const PILOT_WAITING = "The next scheduled statement of the approved pilot";
const PILOT_NOTE = "SYNTHETIC: a test pilot's statement, not a scheduled one";
const SECTIONS = ["Events", "Sectors", "Hypotheses", "Library", "Israel", "Data"];
const SUB_ROW = ["/", "/events/analyze", "/analyses", "/events/chains", "/market-context"];  // The Events row's items.
const NEVER = "No feed has been requested on this machine yet. Refresh requests each connected feed once; there is no "
  + "charge.";
const DESK = ["--desk", "--simulated-feeds", "inbox", "--copper-events", "synthetic", "--company-fcx", "synthetic",
  "--metals", "synthetic"];
/** The outcome line of a refresh: the time it finished ("Refresh finished 17 Nov, 09:42 UTC. "), then `rest` as written. */
const FINISHED_THEN = (rest) => new RegExp(`^Refresh finished \\d{1,2} [A-Z][a-z]{2}, \\d{2}:\\d{2} UTC\\. `
  + rest.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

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
const plusDays = (day, days) => new Date(Date.parse(`${day}T00:00:00Z`) + days * 86400000).toISOString().slice(0, 10);
/** "17 Nov", as the page writes a day (with the year when it is not today's). */
const dayLabel = (day, today) => `${Number(day.slice(8, 10))} ${MONTHS[Number(day.slice(5, 7)) - 1]}`
  + (day.slice(0, 4) === today.slice(0, 4) ? "" : ` ${day.slice(0, 4)}`);
const sha256 = (path) => createHash("sha256").update(readFileSync(path)).digest("hex");
const walk = (folder) => readdirSync(folder, { withFileTypes: true }).flatMap((entry) => entry.isDirectory()
  ? walk(join(folder, entry.name)) : [join(folder, entry.name)]);
const root = mkdtempSync(join(tmpdir(), "second-order-desk-check-"));
const profile = join(root, "chrome");
const rootA = join(root, "a"), rootB = join(root, "b");
const children = [];
const results = [];
const check = (name, ok, detail = "") => {
  results.push(ok);
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}${detail && !ok ? `  (${detail})` : ""}`);
};
const ledger = (served) => join(served, "research-notes", "follow-ups");
const records = (served) => existsSync(ledger(served))
  ? readdirSync(ledger(served)).filter((name) => /^\d{6}\.json$/.test(name)).sort() : [];
const lastRecord = (served) => JSON.parse(readFileSync(join(ledger(served), records(served).at(-1)), "utf8"));
const logged = (path) => existsSync(path)
  ? readFileSync(path, "utf8").trim().split("\n").filter(Boolean).map(JSON.parse) : [];
const feedRequests = (served) => logged(join(served, "simulated-feeds", "requests.jsonl"));
const publisherRequests = (served) => logged(join(served, "simulated-publishers", "requests.jsonl"));
/** Who took each feed-refresh reservation in a served accounts store, oldest first, released or not (read only). */
const refreshReservations = (served) => {
  const run = spawnSync(python, ["-c", "import json, sqlite3, sys; from pathlib import Path; "
    + "c = sqlite3.connect(Path(sys.argv[1]).as_uri() + '?mode=ro', uri=True); print(json.dumps([row[0] for row in "
    + "c.execute(\"SELECT user_id FROM usage_events WHERE operation = 'refresh' ORDER BY event_id\")])); c.close()",
    join(served, "accounts", "accounts.db")], { encoding: "utf8" });
  if (run.status !== 0) throw new Error(`The refresh reservations could not be read: ${run.stderr}`);
  return JSON.parse(run.stdout);
};
/** One change below a served folder, by tests/event_chain_browser_helpers.py. */
const helper = (served, command, ...args) => {
  const run = spawnSync(python, [join(repo, "tests/event_chain_browser_helpers.py"), command, "--root", served, ...args],
    { cwd: repo, encoding: "utf8" });
  if (run.status !== 0) throw new Error(`event_chain_browser_helpers.py ${command} failed: ${run.stderr}`);
};

let base = "";
async function startServer(served, options) {
  const port = await freePort();
  const server = spawn(python, [join(repo, "tests/review_browser_server.py"), "--root", served, "--port", String(port),
    ...options], { cwd: repo, stdio: ["ignore", "inherit", "inherit"] });
  children.push(server);
  base = `http://127.0.0.1:${port}`;
  let started = false;
  for (let i = 0; i < 300 && !started; i++) {
    try { started = (await fetch(`${base}/api/session`)).status < 500; } catch { await sleep(200); }
  }
  if (!started) throw new Error("The review server did not start.");
  return server;
}
const stopServer = (server) => new Promise((done) => {
  if (server.exitCode !== null) return done();
  server.once("exit", () => done());
  server.kill();
});

try {
  mkdirSync(rootA);
  mkdirSync(rootB);
  const serverA = await startServer(rootA, DESK);
  const chrome = spawn(chromePath, ["--headless=new", "--remote-debugging-port=0", `--user-data-dir=${profile}`,
    "--no-first-run", "--disable-gpu", "about:blank"], { stdio: "ignore" });
  children.push(chrome);
  let socketUrl;
  let devtools;
  for (let i = 0; i < 150 && !socketUrl; i++) {
    try {
      devtools = readFileSync(join(profile, "DevToolsActivePort"), "utf8").split("\n")[0].trim();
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
  const valueScript = (selector, value) => `(() => {
    const element = document.querySelector(${JSON.stringify(selector)});
    if (!element) return false;
    const prototype = element instanceof HTMLTextAreaElement ? HTMLTextAreaElement.prototype
      : element instanceof HTMLSelectElement ? HTMLSelectElement.prototype : HTMLInputElement.prototype;
    Object.getOwnPropertyDescriptor(prototype, "value").set.call(element, ${JSON.stringify(value)});
    element.dispatchEvent(new Event("input", { bubbles: true }));
    element.dispatchEvent(new Event("change", { bubbles: true }));
    return true;
  })()`;
  const setValue = (selector, value) => evaluate(valueScript(selector, value));
  const click = (selector) => evaluate(`document.querySelector(${JSON.stringify(selector)})?.click()`);
  const text = (selector) => evaluate(`document.querySelector(${JSON.stringify(selector)})?.textContent ?? ""`);
  const count = (selector) => evaluate(`document.querySelectorAll(${JSON.stringify(selector)}).length`);
  const isOpen = (selector) => evaluate(`document.querySelector(${JSON.stringify(selector)})?.open ?? null`);
  /** Opens a closed fold by its summary, as the owner does; true once it is open. */
  const openFold = async (selector) => {
    if ((await isOpen(selector)) === false) await click(`${selector} > summary`);
    return waitFor(`document.querySelector(${JSON.stringify(selector)})?.open === true`);
  };

  // Every request the page sends, every response body it receives from the server, and every request held by Fetch.
  const requests = [];
  const bodies = [];
  const reading = [];
  const paused = [];
  const urls = new Map();
  listeners.push((message) => {
    if (message.method === "Network.requestWillBeSent") {
      const headers = message.params.request.headers ?? {};
      const account = Object.entries(headers).find(([name]) => name.toLowerCase() === "x-second-order-account");
      requests.push({ url: message.params.request.url, method: message.params.request.method,
        account: account ? account[1] : null });
      urls.set(message.params.requestId, message.params.request.url);
    } else if (message.method === "Network.loadingFinished" && urls.get(message.params.requestId)?.startsWith(base)) {
      reading.push(send("Network.getResponseBody", { requestId: message.params.requestId })
        .then((reply) => bodies.push(reply.base64Encoded ? Buffer.from(reply.body, "base64").toString("utf8") : reply.body))
        .catch(() => {}));
    } else if (message.method === "Fetch.requestPaused") {
      paused.push(message.params);
    } else if (message.method === "Page.javascriptDialogOpening") {
      void send("Page.handleJavaScriptDialog", { accept: true });  // Leaving a page with typed words.
    }
  });
  const nextPaused = async (part) => {
    const found = await until(() => paused.some((item) => item.request.url.includes(part)));
    return found ? paused.splice(paused.findIndex((item) => item.request.url.includes(part)), 1)[0] : null;
  };
  const since = (mark, method, part) => requests.slice(mark)
    .filter((request) => request.method === method && request.url.includes(part)).length;
  await send("Page.enable");
  await send("Runtime.enable");
  await send("Network.enable");
  await send("Emulation.setDeviceMetricsOverride", { width: 1280, height: 900, deviceScaleFactor: 1, mobile: false });
  const open = async (path) => {
    await send("Page.navigate", { url: base + path });
    await waitFor("document.readyState === 'complete'");
  };
  const deskReady = `!!document.querySelector('[data-page="home"] #desk-sources')`;
  const openDesk = async () => {
    await open("/");
    return waitFor(deskReady, 15000);
  };
  const FEED = 'ol[data-home-list="feed"] > li[data-home-item]';
  const homeRow = (id) => `li[data-home-item="${id}"]`;
  /** Every row of the home: the feed's after Show more, and Older events', opened (its rows render only when open). */
  const showRows = async () => {
    for (let i = 0; i < 10 && await count("button[data-show-more]"); i++) {
      await click("button[data-show-more]");
      await sleep(80);
    }
    if ((await isOpen("#home-older")) === false) await click("#home-older > summary");
    await waitFor(`!!document.querySelector("#home-older .home-older-body")`);
  };
  // The Desk as served, read by the page itself (so a signed-in session's cookie goes with it).
  const deskView = () => evaluate(`fetch("/api/desk").then((r) => r.json())`);
  const itemOf = (view, title) => [...view.news.items, ...view.news.older].find((item) => item.title === title) ?? null;
  const cards = () => evaluate(`[...document.querySelectorAll(${JSON.stringify(FEED)})].map((li) => li.dataset.homeItem)`);
  const outcome = () => evaluate(`document.querySelector("[data-refresh-outcome] p")?.textContent ?? ""`);
  const pagePost = (path, header, body) => evaluate(`fetch(${JSON.stringify(path)}, { method: "POST",
    headers: { "Content-Type": "application/json", ${JSON.stringify(header)}: "1" }, body: ${JSON.stringify(JSON.stringify(body))} })
    .then(async (r) => ({ status: r.status, body: await r.json().catch(() => null) }))`);
  const json = async (path) => (await fetch(base + path)).json();
  const latest = async () => (await json(`/api/desk/follow-ups/after?parent=${"0".repeat(64)}`)).ledger.latest;
  const noteBy = async (id, text, served) => {  // Another writer saves a note through the route.
    const view = await json(`/api/events/inbox/${encodeURIComponent(id)}/follow-up`);
    const reply = await pagePost(`/api/events/inbox/${encodeURIComponent(id)}/notes`, "X-Second-Order-Follow-Up",
      { parent_note_id: await latest(), origin: { item_id: id, content_sha256: view.current.content_sha256 },
        follows: view.thread?.latest_note_id ?? null, text, question: null, expectation: null, check_by: null });
    return reply.status === 201 && records(served).length > 0;
  };
  const block = "[data-follow-up-block]";
  const noteForm = '[data-form="note"]';
  const openEvent = async (id) => {
    await open(`/events/inbox/${encodeURIComponent(id)}#follow-up`);
    return waitFor(`!!document.querySelector('${block} [data-thread]') && !!document.querySelector('${noteForm}')`, 15000);
  };
  // Every read of the event page has finished: the follow-up block and its form are shown, and the sections that read
  // on their own (findings, related cases, related research; the last two read the inbox archives) left their loading
  // state.
  const eventRead = `!!document.querySelector('${block} [data-thread]') && !!document.querySelector('${noteForm}') &&
    !!document.querySelector('#overview-findings') && !document.querySelector('#overview-findings [role="status"]') &&
    ['#overview-related', '#overview-research'].every((id) =>
      (document.querySelector(id)?.dataset.state ?? 'loading') !== 'loading')`;
  const fillNote = async ({ note, question = "", expectation = "", checkBy = "" }) => {
    await setValue(`${noteForm} [data-field="text"]`, note);
    await setValue(`${noteForm} [data-field="question"]`, question);
    await setValue(`${noteForm} [data-field="expectation"]`, expectation);
    await setValue(`${noteForm} [data-field="check-by"]`, checkBy);
  };
  const saveNote = async (fields) => {
    const before = await count(`${block} li[data-record]`);
    await fillNote(fields);
    await click(`${noteForm} button[type=submit]`);
    return waitFor(`document.querySelectorAll('${block} li[data-record]').length === ${before + 1}`, 15000);
  };
  const refused = async (fields, words) => {
    const before = records(rootA).length;
    await fillNote(fields);
    await click(`${noteForm} button[type=submit]`);
    const shown = await waitFor(`(document.querySelector("[data-note-message]")?.textContent ?? "")
      .includes(${JSON.stringify(words)})`);
    return shown && records(rootA).length === before;
  };
  // A thread row of the full open list (inside the fold "All open follow-ups"; rendered while the fold is closed).
  const threadRow = (about) => `li[data-thread="${about}"]`;
  const row = (about) => evaluate(`(() => { const li = document.querySelector('${threadRow(about)}');
    return li ? { due: li.dataset.due, label: li.querySelector("[data-due-label]")?.textContent,
      question: li.querySelector("[data-question] .desk-own")?.textContent ?? null,
      expectation: li.querySelector("[data-expectation] .desk-own")?.textContent ?? null,
      marks: [...li.querySelectorAll("[data-mark]")].map((m) => m.textContent) } : null; })()`);
  // A row of My tracking: its group, title link and line.
  const track = (key) => evaluate(`(() => { const li = document.querySelector('li[data-track-key="${key}"]');
    return li ? { group: li.dataset.track, href: li.querySelector("a")?.getAttribute("href") ?? null,
      line: li.querySelector(".desk-track-line")?.textContent ?? null } : null; })()`);
  const family = (id) => evaluate(`(() => { const li = document.querySelector('[data-family="${id}"]');
    return li ? { state: li.dataset.familyState, held: li.querySelector("[data-held-state]")?.dataset.heldState ?? null,
      text: li.textContent, coverage: li.querySelector("[data-coverage]")?.textContent ?? null,
      missing: li.querySelector("[data-not-held]")?.textContent ?? null,
      members: Object.fromEntries([...li.querySelectorAll("[data-member]")].map((m) => [m.dataset.member,
        { state: m.dataset.memberState, text: m.textContent }])) } : null; })()`);
  const stepOne = async (who, served) => {
    const mark = requests.length;
    const shown = await openDesk();
    const nav = await evaluate(`[...document.querySelectorAll(".site-nav a")].map((a) => [a.textContent.trim(),
      a.getAttribute("href"), a.getAttribute("aria-current")])`);
    const sub = await evaluate(`[...document.querySelectorAll(".site-subnav a")].map((a) => [a.getAttribute("href"),
      a.getAttribute("aria-current")])`);
    check(`1. ${who}: / shows the six sections, Events current with Feed its current item, no Desk, and the home's `
      + "three areas (the feed, My tracking, the sources fold, closed)", shown &&
      JSON.stringify(nav.map(([label]) => label)) === JSON.stringify(SECTIONS) &&
      JSON.stringify(nav.map(([, href]) => href)) === JSON.stringify(["/", "/sectors", "/hypotheses", "/library", "/israel", "/data"]) &&
      nav[0][2] === "page" && nav.slice(1).every(([, , current]) => current === null) &&
      JSON.stringify(sub.map(([href]) => href)) === JSON.stringify(SUB_ROW) && sub[0][1] === "page" &&
      sub.slice(1).every(([, current]) => current === null) &&
      (await count("#home-feed, #desk-tracking, #desk-sources")) === 3 && (await isOpen("#desk-sources")) === false,
      JSON.stringify({ nav, sub }));
    await sleep(300);
    check(`1. ${who}: never refreshed, said in the fixed words, and the page requested no feed and wrote nothing`,
      (await text('[data-empty="never-refreshed"]')) === NEVER && feedRequests(served).length === 0 &&
      publisherRequests(served).length === 0 && requests.slice(mark).every((request) => request.method === "GET") &&
      !existsSync(join(served, "event-inbox")) && !existsSync(join(served, "news-feeds")));
  };

  // ================================================================ server A: the local operator, a contact injected
  const baseA = base;
  await stepOne("the local operator", rootA);
  check("5.5: the two copper notes are one open, undated thread with the later note's question, in the closed fold of "
    + "the full open list", (await isOpen("#desk-open-follow-ups")) === false &&
    JSON.stringify(await row(`comparison:${COMPARISON}`)) === JSON.stringify({ due: "undated", label: "Undated",
      question: COPPER_QUESTION, expectation: null, marks: [] }), JSON.stringify(await row(`comparison:${COMPARISON}`)));
  const today = (await json("/api/desk")).today;
  const [due1, due2, due3] = [plusDays(today, 2), plusDays(today, 10), plusDays(today, 1)];

  // N10 and 2. The one Refresh on a server without accounts: the five inbox feeds only, each once, with the contact the
  // injected reader supplies; the outcome says the publisher feeds are refreshed on a server with accounts.
  let mark = requests.length;
  await click("[data-refresh]");
  // The window holds only the entry with no stated time; no dated row is held back, so it opens the feed (Ruling 14).
  const refreshedA = await waitFor(`!!document.querySelector("[data-refresh-outcome]") &&
    document.querySelectorAll(${JSON.stringify(FEED)}).length === 1 && !document.querySelector("button[data-show-more]")
    && !document.querySelector("p[data-undated-count]")`, 15000);
  await showRows();
  check("2. Refresh lists the simulated inbox entries: the one with no stated time in the feed (on its opening view), "
    + "the four dated in September and October under Older events", refreshedA &&
    (await count(FEED)) === 1 && (await count("#home-older li[data-home-item]")) === 4);
  check("N10. server A: one POST requests only the five inbox feeds; the outcome says the publisher feeds are refreshed "
    + "on a server with accounts", since(mark, "POST", "/api/desk/refresh") === 1 && feedRequests(rootA).length === 5 &&
    !existsSync(join(rootA, "simulated-publishers")) && FINISHED_THEN("Each feed was requested once: 5 updated. The "
      + "publisher feeds are refreshed on a server with accounts.").test(await outcome()), await outcome());
  check("N10. the not_read fault line stands above the list and links into the sources fold",
    /^The \d+ publisher feeds are read on a server with accounts\. Sources and data ›$/
      .test(await text('[data-fault="not_read"]')) &&
    (await evaluate(`document.querySelector('[data-fault="not_read"] a')?.getAttribute("href")`)) === "#desk-sources",
    await text('[data-fault="not_read"]'));
  const first = feedRequests(rootA);
  check("2. each allowlisted feed was requested once; the BLS feeds carried the contact in their User-Agent only",
    JSON.stringify(first.map((request) => request.url)) === JSON.stringify(FEEDS) &&
    first.filter((request) => request.url.includes("bls.gov")).every((request) => request.user_agent.includes(`contact: ${CONTACT}`)),
    JSON.stringify(first.map((request) => request.url)));
  const feeds = await family("official-feeds");
  check("2. with the contact, all five feeds are held and the official-feeds row is Current",
    feeds.state === "current" && feeds.held === "current" && feeds.coverage === null &&
    Object.values(feeds.members).every((member) => member.state === "current"), JSON.stringify(feeds));
  check("2. the Desk says the contact is set and where it was found, never its text",
    (await text('[data-contact="set"]')) === "Feed contact: set, found in the Windows user's environment." &&
    !(await evaluate("document.documentElement.outerHTML")).includes(CONTACT));
  const viewA = await json("/api/desk");
  const statement = itemOf(viewA, STATEMENT)?.id, undated = itemOf(viewA, UNDATED)?.id, cpi = itemOf(viewA, CPI)?.id;
  const undatedCard = `${FEED}[data-home-item="${undated}"]`;
  check("N7. an inbox item in the feed has both Follow and Open event", viewA.news.items.length === 1 &&
    viewA.news.items[0].id === undated && (await evaluate(`document.querySelector('${undatedCard} a[data-follow]')
      ?.getAttribute("href")`)) === `/events/inbox/${encodeURIComponent(undated)}#follow-up` &&
    (await evaluate(`document.querySelector('${undatedCard} a[data-open-event]')?.getAttribute("href")`)) ===
      `/events/inbox/${encodeURIComponent(undated)}` && (await count(`${undatedCard} [data-following]`)) === 0);

  // 4. Follow, then the refusals that write nothing, then a note with a question and a date.
  await click(`${undatedCard} a[data-follow]`);
  check("4. Follow on a feed row opens the entry's event page at its follow-up block",
    await waitFor(`location.pathname === ${JSON.stringify(`/events/inbox/${encodeURIComponent(undated)}`)} &&
      location.hash === "#follow-up" && !!document.querySelector("#follow-up ${block} [data-thread='none']")`, 15000) &&
    (await text(`${block} [data-version-on-screen] .desk-title`)) === UNDATED);
  check("4. the statement, a row under Older events, opens at its follow-up block by its address",
    await openEvent(statement) && (await count(`${block} [data-thread='none']`)) === 1 &&
    (await text(`${block} [data-version-on-screen] .desk-title`)) === STATEMENT);
  await fillNote({ note: "   " });
  const mark4 = requests.length;
  await click(`${noteForm} button[type=submit]`);
  await sleep(300);
  check("4. refused: an empty note cannot be sent, and nothing is written",
    await evaluate(`document.querySelector('${noteForm} button[type=submit]').disabled`) &&
    since(mark4, "POST", "/notes") === 0 && records(rootA).length === 0);
  check("4. refused: a check-by date before today, nothing written", await refused(
    { note: `${MARK}a note with a date in the past.`, checkBy: plusDays(today, -1) }, "not before today"));
  const excerpt = (await json(`/api/events/inbox/${encodeURIComponent(statement)}/follow-up`)).current.excerpt;
  check("4. refused: six consecutive words of the entry's excerpt, nothing written", typeof excerpt === "string" &&
    excerpt.split(/\s+/).length >= 6 && await refused({ note: `${MARK}${excerpt}` }, "repeats 6 words of a source"));
  check("4. another writer saves a note on another entry (the page's parent is now stale)",
    await noteBy(cpi, `${MARK}a note saved by another writer, so the open page's parent is stale.`, rootA));
  check("4. refused: a stale parent, nothing written", await refused(
    { note: `${MARK}a note sent with a stale parent.` }, "The parent is not the latest record"));
  const question1 = `${MARK}does the next statement keep the same range?`;
  check("4. a note with a question and a date is saved, as one record",
    await saveNote({ note: `${MARK}the first note on this statement.`, question: question1, checkBy: due1 }) &&
    records(rootA).length === 2 && lastRecord(rootA).check_by === due1 && lastRecord(rootA).question === question1);

  // 5. Back on the Desk: the thread with its date and state; the entry is followed.
  await openDesk();
  check("5. the Desk lists the thread with its date and state, and its question",
    JSON.stringify(await row(`event:${statement}`)) === JSON.stringify({ due: "due", label: `Due · ${due1}`,
      question: question1, expectation: null, marks: [] }), JSON.stringify(await row(`event:${statement}`)));
  await showRows();
  check("5. the entry is served as followed; it stays under Older events, where its row reads Following, offers no "
    + "Follow and keeps Open event",
    (await json("/api/desk")).news.older.find((item) => item.id === statement)?.followed === true &&
    (await count(`#home-older ${homeRow(statement)}`)) === 1 &&
    (await text(`${homeRow(statement)} [data-following]`)) === "Following" &&
    (await count(`${homeRow(statement)} a[data-follow]`)) === 0 && (await count(`${homeRow(statement)} a[data-open-event]`)) === 1);
  check("N9. a thread due within 7 days is a Due row of My tracking, with its date",
    JSON.stringify(await track(`thread:event:${statement}`)) === JSON.stringify({ group: "due",
      href: `/events/inbox/${encodeURIComponent(statement)}`, line: `Due · ${due1}` }),
    JSON.stringify(await track(`thread:event:${statement}`)));

  // 6. An expectation without a date, from Follow on the feed's row: an open, undated thread that stays listed.
  const expectation = `${MARK}employment growth stays weak in the next release.`;
  await showRows();
  await click(`${undatedCard} a[data-follow]`);
  await waitFor(`!!document.querySelector('${noteForm}') && !!document.querySelector('${block} [data-thread]')`, 15000);
  check("6. a note with an expectation and no question or date is saved",
    await saveNote({ note: `${MARK}an expectation, without a date.`, expectation }) &&
    (await text(`${block} [data-thread]`)).includes("open until you close it"));
  await openDesk();
  check("6. it is an open, undated thread on the Desk", JSON.stringify(await row(`event:${undated}`)) ===
    JSON.stringify({ due: "undated", label: "Undated", question: null, expectation, marks: [] }));
  await showRows();
  check("N7. after a note the feed's row reads Following, offers no Follow and keeps Open event",
    (await text(`${undatedCard} [data-following]`)) === "Following" &&
    (await count(`${undatedCard} a[data-follow]`)) === 0 && (await count(`${undatedCard} a[data-open-event]`)) === 1);

  // 7. A further note does not close, sent while its reply is lost (the response fails after the server saved).
  await openEvent(statement);
  await send("Fetch.enable", { patterns: [{ urlPattern: "*/api/events/inbox/*/notes", requestStage: "Response" },
    { urlPattern: "*/api/desk/follow-ups/after*", requestStage: "Request" }] });
  mark = requests.length;
  let before = records(rootA).length;
  await fillNote({ note: `${MARK}a second note, with no question and no date.` });
  await click(`${noteForm} button[type=submit]`);
  const lost = await nextPaused("/notes");
  check("lost reply (note): the server answered 201 before the reply was lost", lost?.responseStatusCode === 201);
  await send("Fetch.failRequest", { requestId: lost.requestId, errorReason: "Failed" });
  const asked = await nextPaused("/follow-ups/after");
  check("lost reply (note): the form locks while the saved follow-ups are read, and one record exists", asked !== null &&
    await evaluate(`document.querySelector('${noteForm} [data-field="text"]').readOnly &&
      document.querySelector('${noteForm} button[type=submit]').disabled`) &&
    (await text(noteForm)).includes("No confirmed reply: reading the saved follow-ups") && records(rootA).length === before + 1);
  await send("Fetch.continueRequest", { requestId: asked.requestId });
  await send("Fetch.disable");
  const settled = lastRecord(rootA);
  check("lost reply (note): the settling read shows the note as saved, with its time; exactly one POST was sent",
    await waitFor(`!!document.querySelector('${block} li[data-record="${settled.note_id}"]')`, 15000) &&
    (await text(`${block} li[data-record="${settled.note_id}"] .desk-meta`)).startsWith("Note saved ") &&
    since(mark, "POST", "/notes") === 1 && since(mark, "GET", "/follow-ups/after") === 1 && records(rootA).length === before + 1);
  check("7. the further note leaves the thread open", (await evaluate(`document.querySelector('${block} [data-thread]')
    .dataset.thread`)) === "open");
  await openDesk();
  check("7. the first note's question and date still stand", JSON.stringify(await row(`event:${statement}`)) ===
    JSON.stringify({ due: "due", label: `Due · ${due1}`, question: question1, expectation: null, marks: [] }));
  // A note that never arrived (the request fails before the server): nothing is saved and the form is released.
  await openEvent(statement);
  await send("Fetch.enable", { patterns: [{ urlPattern: "*/api/events/inbox/*/notes", requestStage: "Request" }] });
  mark = requests.length, before = records(rootA).length;
  const later = `${MARK}a later date for this follow-up.`;
  await fillNote({ note: later, checkBy: due2 });
  await click(`${noteForm} button[type=submit]`);
  const held = await nextPaused("/notes");
  await send("Fetch.failRequest", { requestId: held.requestId, errorReason: "Failed" });
  await send("Fetch.disable");
  check("never arrived (note): the settling read finds nothing, the form is released with the words kept, one POST",
    await waitFor(`(document.querySelector("[data-note-message]")?.textContent ?? "").startsWith("Not saved: the saved follow-ups hold no such note")`, 15000) &&
    await evaluate(`!document.querySelector('${noteForm} [data-field="text"]').readOnly &&
      document.querySelector('${noteForm} [data-field="text"]').value === ${JSON.stringify(later)} &&
      !document.querySelector('${noteForm} button[type=submit]').disabled`) &&
    since(mark, "POST", "/notes") === 1 && records(rootA).length === before);
  check("7. sent again by the owner, the note with a new date is saved", await saveNote({ note: later, checkBy: due2 }) &&
    since(mark, "POST", "/notes") === 2 && records(rootA).length === before + 1);
  await openDesk();
  check("7. the new date moves the thread's date; its question stands", JSON.stringify(await row(`event:${statement}`)) ===
    JSON.stringify({ due: "later", label: `Later · ${due2}`, question: question1, expectation: null, marks: [] }));

  // 8. The feed changes the title. A page loaded before the change cannot save on the old version. The refresh is sent
  // only once the event page's own reads have finished, so no read holds an archive while the refresh replaces it.
  const opened = await openEvent(statement) && await waitFor(eventRead, 15000);
  await fillNote({ note: `${MARK}written on the version shown before the refresh.` });
  // As the home's one Refresh sends it (on this server without accounts: the five inbox feeds).
  const refreshed = await pagePost("/api/desk/refresh", "X-Second-Order-Desk-Refresh", {});
  const outcomes = (refreshed.body?.inbox ?? [])
    .map(({ source, outcome, detail }) => ({ source, outcome, detail }));
  // The launcher's second answers (tests/review_browser_server.py, SIMULATED_FEEDS): every feed answers except the
  // CPI feed, whose HTTP 503 is built in (its earlier success is kept). Any other outcome, or an archive that could
  // not be read or written, names its cause here.
  check("8. the refresh is sent after the event page's reads finished: every feed that answered is ok, each archive "
    + "written; the CPI feed's built-in 503 is the only failure",
    opened && refreshed.status === 200 && JSON.stringify(outcomes.map(({ source, outcome }) => [source, outcome])) ===
      JSON.stringify([["fed-monetary", "ok"], ["bls-empsit", "ok"], ["bls-cpi", "failed"], ["eia-todayinenergy", "ok"],
        ["wto-news", "ok"]]) && outcomes[2].detail === "HTTP 503 from the publisher." &&
    !outcomes.some((outcome) => /local archive (could not be|of earlier entries cannot be read)/
      .test(outcome.detail ?? "")),
    JSON.stringify({ opened, status: refreshed.status, outcomes }));
  before = records(rootA).length;
  await click(`${noteForm} button[type=submit]`);
  check("4/8. refused: a version that is no longer the entry's latest, nothing written", refreshed.status === 200 &&
    await waitFor(`(document.querySelector("[data-note-message]")?.textContent ?? "").includes("The entry changed since this page was loaded")`) &&
    records(rootA).length === before && feedRequests(rootA).length === 10);
  check("8. the page reads the entry again: version 2 of 2 on screen, with the edited title",
    await waitFor(`(document.querySelector('${block} [data-version-on-screen] .desk-label')?.textContent ?? "").includes("(version 2 of 2)")`) &&
    (await text(`${block} [data-version-on-screen] .desk-title`)) === EDITED);
  const earlier = await evaluate(`[...document.querySelectorAll('${block} li[data-record-kind="note"]')].map((li) => ({
    latest: li.dataset.onLatest, meta: li.querySelector(".desk-meta").textContent,
    saw: li.querySelector("[data-what-you-saw] .desk-title")?.textContent ?? null,
    now: li.querySelector("[data-now] .desk-title")?.textContent ?? null,
    differs: li.querySelector("[data-differs]")?.textContent ?? "", whole: li.textContent }))`);
  check("8. each earlier note shows What you saw beside Now; the first is still bound to version 1",
    earlier.length === 3 && earlier.every((note) => note.latest === "no" && note.saw === STATEMENT && note.now === EDITED &&
      note.differs.includes("title")) && /Saved on version 1 of 1(?!\d)/.test(earlier[0].meta) &&
      earlier[0].whole.includes("Saved on an earlier version of this entry."), JSON.stringify(earlier));
  const deskShown = await openDesk();
  await showRows();
  const olderRow = await evaluate(`(() => { const li = document.querySelector('#home-older ${homeRow(statement)}');
    return li ? { title: li.querySelector("[data-headline]")?.textContent.trim() ?? "",
      seen: li.querySelector('[data-detail="first-seen"]')?.textContent ?? "" } : null; })()`);
  check("8. after the refresh the thread reads \"entry changed since your note\"; Older events shows the edited title, "
    + "its new version with when it was seen in its details (not as a move)", deskShown &&
    (await row(`event:${statement}`))?.marks.includes("entry changed since your note") &&
    olderRow?.title === EDITED && /· version 2 of 2, seen \d{1,2} [A-Z][a-z]{2} \d{4}, \d{2}:\d{2} UTC$/.test(olderRow.seen),
    deskShown ? JSON.stringify(olderRow) : "the home did not load");
  check("N9. the thread whose entry changed, dated later than 7 days, is a Basis changed row of My tracking",
    JSON.stringify(await track(`thread:event:${statement}`)) === JSON.stringify({ group: "changed",
      href: `/events/inbox/${encodeURIComponent(statement)}`, line: "Entry changed since your note" }),
    JSON.stringify(await track(`thread:event:${statement}`)));
  const eventShown = await openEvent(statement);
  check("8. the next note binds version 2", eventShown &&
    await saveNote({ note: `${MARK}a note on the edited version.` }) && lastRecord(rootA).basis.event.version === 2 &&
    (await evaluate(`[...document.querySelectorAll('${block} li[data-record-kind="note"]')].at(-1)
      .dataset.onLatest`)) === "yes",
    eventShown ? "" : "the event page did not load");

  // 10. Explicit closing on the event page; a closing on a note that is no longer the latest is refused.
  const words = `${MARK}nothing is left to check on this statement.`;
  await click(`${block} [data-close-block] [data-close]`);
  await setValue(`${block} [data-close-form] [data-field="closing"]`, words);
  await click(`${block} [data-close-form] button[type=submit]`);
  await waitFor(`!!document.querySelector('${block} [data-confirm-close]')`);
  check("10. another writer saves a note on the same entry after the page loaded",
    await noteBy(statement, `${MARK}a note saved by another writer before the closing.`, rootA));
  before = records(rootA).length;
  await click(`${block} [data-confirm-close]`);
  check("10. refused: a closing that names a note that is no longer the latest, nothing written",
    await waitFor(`/newer note exists|not the latest record/.test(document.querySelector('${block} [data-close-form]')?.textContent ?? "")`) &&
    records(rootA).length === before);
  await waitFor(`!!document.querySelector('${block} [data-close-form] button[type=submit]')`);
  await click(`${block} [data-close-form] button[type=submit]`);
  await waitFor(`!!document.querySelector('${block} [data-confirm-close]')`);
  await click(`${block} [data-confirm-close]`);
  check("10. Close this follow-up with closing words writes one new record and the thread is closed",
    await waitFor(`document.querySelector('${block} [data-thread]')?.dataset.thread === "closed"`, 15000) &&
    records(rootA).length === before + 1 && lastRecord(rootA).record_kind === "closing" && lastRecord(rootA).text === words);
  const listed = await evaluate(`[...document.querySelectorAll('${block} li[data-record]')].map((li) => li.dataset.recordKind)`);
  check("10. the event page shows every note and the closing, in order",
    JSON.stringify(listed) === JSON.stringify(["note", "note", "note", "note", "note", "closing"]) &&
    (await text(`${block} li[data-record-kind="closing"] [data-closing-words]`)) === words &&
    (await text(`${block} li[data-record-kind="closing"] [data-closed-at]`)).startsWith("Closed "), JSON.stringify(listed));
  await openDesk();
  check("10. the thread leaves the Desk's open list and is listed under Closed follow-ups, in its fold",
    (await row(`event:${statement}`)) === null && await openFold("[data-closed-count]") &&
    (await text("[data-closing] [data-closing-words]")) === words);
  await openEvent(statement);
  check("10. a note saved after the closing opens the thread again", await saveNote({
    note: `${MARK}a new development reopens this follow-up.`, checkBy: due3 }) &&
    (await evaluate(`document.querySelector('${block} [data-thread]').dataset.thread`)) === "open");
  await openDesk();
  check("10. the reopened thread is listed again with its new date, and its closing says it was reopened",
    (await row(`event:${statement}`))?.label === `Due · ${due3}` &&
    (await text(`li[data-closing] [data-reopened]`)) === "Reopened by a later note.");

  // 10 and N9. The copper thread, closed from the full open list in its fold: first a closing that never arrives, then
  // one whose reply is lost.
  const copperFolder = join(rootA, "research-notes", "copper");
  const copper = Object.fromEntries(readdirSync(copperFolder).map((name) => [name, sha256(join(copperFolder, name))]));
  const copperRow = threadRow(`comparison:${COMPARISON}`);
  const copperWords = `${MARK}the comparison needs no further check for now.`;
  const closeCopper = async () => {
    await waitFor(`!!document.querySelector('${copperRow} [data-close-form] button[type=submit]')`);
    await click(`${copperRow} [data-close-form] button[type=submit]`);
    await waitFor(`!!document.querySelector('${copperRow} [data-confirm-close]')`);
    await click(`${copperRow} [data-confirm-close]`);
  };
  const foldClosed = (await isOpen("#desk-open-follow-ups")) === false;
  check("N9. the full open list is a closed fold that states its count; opened, it shows the copper thread's Close…",
    foldClosed && (await evaluate(`document.querySelector("#desk-open-follow-ups").dataset.openCount`)) ===
      String(await count('#desk-open-follow-ups li[data-waiting]')) && await openFold("#desk-open-follow-ups") &&
    await evaluate(`document.querySelector('${copperRow} [data-close]')?.offsetParent !== null`));
  await click(`${copperRow} [data-close]`);
  await setValue(`${copperRow} [data-close-form] [data-field="closing"]`, copperWords);
  await send("Fetch.enable", { patterns: [{ urlPattern: "*/api/desk/follow-ups/closings", requestStage: "Request" }] });
  mark = requests.length, before = records(rootA).length;
  await closeCopper();
  const never = await nextPaused("/closings");
  await send("Fetch.failRequest", { requestId: never.requestId, errorReason: "Failed" });
  await send("Fetch.disable");
  check("never arrived (closing): nothing is saved, the words are kept and the form is released, one POST",
    await waitFor(`(document.querySelector('${copperRow}')?.textContent ?? "").includes("Not saved: the saved follow-ups hold no such closing")`, 15000) &&
    await evaluate(`document.querySelector('${copperRow} [data-field="closing"]')?.value === ${JSON.stringify(copperWords)} &&
      !document.querySelector('${copperRow} [data-field="closing"]').readOnly`) &&
    since(mark, "POST", "/closings") === 1 && records(rootA).length === before);
  await send("Fetch.enable", { patterns: [{ urlPattern: "*/api/desk/follow-ups/closings", requestStage: "Response" },
    { urlPattern: "*/api/desk/follow-ups/after*", requestStage: "Request" }] });
  mark = requests.length;
  await closeCopper();
  const gone = await nextPaused("/closings");
  await send("Fetch.failRequest", { requestId: gone.requestId, errorReason: "Failed" });
  const unread = await nextPaused("/follow-ups/after");
  await send("Fetch.failRequest", { requestId: unread.requestId, errorReason: "Failed" });  // The check fails too.
  check("lost reply (closing): the server saved it once; the page says it is not confirmed and locks the words",
    gone.responseStatusCode === 201 && await waitFor(`[...document.querySelectorAll('${copperRow} button')]
      .some((b) => b.textContent.trim() === "Check again")`) &&
    await evaluate(`document.querySelector('${copperRow} [data-field="closing"]').readOnly &&
      !document.querySelector('${copperRow} [data-confirm-close]') &&
      !document.querySelector('${copperRow} [data-close-form] button[type=submit]')`) &&
    records(rootA).length === before + 1 && lastRecord(rootA).about.kind === "comparison");
  await send("Fetch.disable");
  const checking = requests.length;
  await evaluate(`[...document.querySelectorAll('${copperRow} button')].find((b) => b.textContent.trim() === "Check again").click()`);
  check("lost reply (closing): Check again sends only a read and shows the closing as saved, with its time",
    await waitFor(`(document.querySelector("[data-closing-saved]")?.textContent ?? "").startsWith("Closed: the closing was saved ")`, 15000) &&
    requests.slice(checking).every((request) => request.method === "GET") && since(checking, "GET", "/follow-ups/after") === 1 &&
    since(mark, "POST", "/closings") === 1 && records(rootA).length === before + 1);
  await openDesk();
  const copperClosing = lastRecord(rootA);
  const closed = await evaluate(`(() => { const li = document.querySelector('li[data-closing="${copperClosing.note_id}"]');
    return li && { words: li.querySelector("[data-closing-words]").textContent, at: li.querySelector("[data-closed-at]").textContent,
      href: li.querySelector(".desk-title a").getAttribute("href") }; })()`);
  check("10. the copper thread leaves the open list; its closing is under Closed follow-ups with its words and time",
    (await row(`comparison:${COMPARISON}`)) === null && closed?.words === copperWords && closed.at.startsWith("Closed ") &&
    closed.at.includes(" UTC by operator") && closed.href === `/copper/comparisons/${COMPARISON}` &&
    (await evaluate(`document.querySelector("[data-closed-count]").dataset.closedCount`)) === "2", JSON.stringify(closed));
  check("10. the two copper files are byte for byte unchanged", JSON.stringify(Object.fromEntries(readdirSync(copperFolder)
    .map((name) => [name, sha256(join(copperFolder, name))]))) === JSON.stringify(copper) && Object.keys(copper).length === 2);

  // 11 (first half). The fuels snapshot requested today whose data ends 12 days ago.
  const fuels = await family("fuel-prices");
  const through = plusDays(today, -12);
  const requestedOn = (row) => row.text.match(/[Rr]equested (.+?) \(today\)/)?.[1] ?? null;
  check("11. a fuels snapshot requested today whose data ends 12 days ago reads No newer data returned, with both dates",
    fuels.state === "no_newer_data" && requestedOn(fuels) !== null && fuels.text.includes(`data through ${through} (12 days ago)`) &&
    fuels.text.includes("No newer data returned"), fuels.text);

  // 12. Links: the old draft address, the Tracker, and every address of section 3.3 in its section (the copper
  // addresses under the row's Metals item since
  // docs/superpowers/specs/2026-11-16-metals-single-entry-navigation.md (private; not in the public repository)).
  const draft = (await json("/api/drafts")).drafts[0].id;
  await open(`/?draft=${draft}`);
  check("12. /?draft=<id> lands on Analyze an event (/events/analyze) with that draft open", await waitFor(`location.pathname === "/events/analyze" &&
    location.search === "?draft=${draft}" && !!document.querySelector(".human-review")`, 15000));
  await open("/tracker");
  check("12. /tracker shows the frozen cases and their Dossier links", await waitFor(
    `document.querySelectorAll('main a[href^="/h/"]').length > 0 && !!document.querySelector('.case-nav')`, 15000));
  const dossier = (await json("/api/dossiers")).dossiers[0].id;
  const ev = encodeURIComponent(statement);
  const addresses = [["/", "Events", "/"], ["/events", "Events", "/"], ["/events/analyze", "Events", "/events/analyze"],
    ["/inbox/bis-snapshot", "Events", "/"],
    [`/events/inbox/${ev}`, "Events", "/"], ["/events/capture/synthetic-capture", "Events", "/"],
    ["/analyses", "Events", "/analyses"], ["/events/capture/synthetic-capture/research", "Events", "/analyses"],
    ["/market-context", "Events", "/market-context"], [`/market-context/inbox/${ev}`, "Events", "/market-context"],
    ["/market-context/capture/synthetic-capture", "Events", "/market-context"], ["/sectors", "Sectors", null],
    ["/metals", "Sectors", "/metals"], ["/copper", "Sectors", "/metals"], [`/copper/comparisons/${COMPARISON}`, "Sectors", "/metals"],
    ["/theses/copper", "Sectors", "/metals"], ["/theses/copper/versions/1", "Sectors", "/metals"],
    ["/theses/copper/tools", "Sectors", "/metals"], ["/theses/copper/events", "Sectors", "/metals"],
    ["/theses/synthetic-other", "Sectors", null], ["/fuels", "Sectors", "/fuels"], ["/companies/fcx", "Sectors", "/companies"], ["/companies/valero", "Sectors", "/companies"], ["/companies", "Sectors", "/companies"],
    ["/tracker", "Hypotheses", "/tracker"], [`/h/${dossier}`, "Hypotheses", "/tracker"], ["/hypotheses", "Hypotheses", "/hypotheses"],
    ["/hypotheses/synthetic-id", "Hypotheses", "/hypotheses"], ["/hypotheses/synthetic-id/assessments/synthetic-e", "Hypotheses", "/hypotheses"],
    ["/hypotheses/synthetic-id/dossiers/synthetic-e", "Hypotheses", "/hypotheses"], ["/findings", "Hypotheses", "/findings"],
    ["/findings/2026-09-16", "Hypotheses", "/findings"], ["/findings/g17", "Hypotheses", "/findings"], ["/method", "Hypotheses", "/method"],
    ["/library", "Library", "/library"], ["/library/synthetic-case", "Library", "/library"],
    ["/library/historical/synthetic-case", "Library", "/library"], ["/library/research/synthetic-view", "Library", "/library"]];
  const misplaced = [];
  for (const [path, section, item] of addresses) {
    await open(path);
    const placed = await waitFor(`document.querySelector('.site-nav a[aria-current="page"]')?.textContent.trim() === ${JSON.stringify(section)}
      && (document.querySelector('.site-subnav a[aria-current="page"]')?.getAttribute("href") ?? null) === ${JSON.stringify(item)}
      && !document.querySelector("#missing-title")`, 8000);
    if (!placed) misplaced.push(path);
  }
  check("12. every address of section 3.3 opens its page in its section and second-row item", misplaced.length === 0,
    misplaced.join(", "));
  await open("/no-such-page");
  check("12. the Not Found page links Back to Events, to /", await waitFor(`!!document.querySelector("#missing-title")`) &&
    (await evaluate(`[...document.querySelectorAll("main a")].some((a) => a.textContent === "Back to Events" && a.getAttribute("href") === "/")`)));

  // 13 (first half). A server without accounts shows the Desk and saves notes; every write was an explicit action.
  check("13. a server without accounts shows the Desk and saves notes as the local operator: ten records",
    records(rootA).length === 10 && records(rootA).every((name) =>
      JSON.parse(readFileSync(join(ledger(rootA), name), "utf8")).account.username === "operator"));
  const writes = requests.filter((request) => request.method !== "GET" && request.url.startsWith(baseA))
    .map((request) => new URL(request.url).pathname.replace(/^\/api\/events\/inbox\/[^/]+\/notes$/, "/api/events/inbox/*/notes"));
  check("every write on server A was an explicit action: the home's one Refresh (clicked, then sent from the event page "
    + "in step 8), the notes and the closings", writes.every((path) => ["/api/desk/refresh", "/api/events/inbox/*/notes",
      "/api/desk/follow-ups/closings"].includes(path)) &&
    writes.filter((path) => path === "/api/desk/refresh").length === 2 &&
    writes.filter((path) => path.endsWith("/notes")).length === 13 && writes.filter((path) => path.endsWith("/closings")).length === 4,
    JSON.stringify(writes));

  // 15. At 375 pixels wide the two rows wrap and nothing scrolls sideways.
  await send("Emulation.setDeviceMetricsOverride", { width: 375, height: 800, deviceScaleFactor: 2, mobile: true });
  const narrow = [];
  for (const path of ["/", "/events", "/sectors", "/tracker", `/events/inbox/${ev}`]) {
    await open(path);
    await waitFor(`!!document.querySelector(".site-nav") && !document.querySelector('[role="status"].desk-loading')`, 15000);
    await sleep(400);
    const layout = await evaluate(`(() => { const rows = [...document.querySelectorAll(".site-nav, .site-subnav")];
      return { page: document.documentElement.scrollWidth <= window.innerWidth, rows: rows.length,
        fit: rows.every((r) => getComputedStyle(r).flexWrap === "wrap" && r.scrollWidth <= r.clientWidth + 1 &&
          [...r.querySelectorAll("a")].every((a) => a.getBoundingClientRect().right <= window.innerWidth + 0.5)) }; })()`);
    if (!layout.page || !layout.fit || layout.rows !== 2) narrow.push(`${path} ${JSON.stringify(layout)}`);
  }
  check("15. at 375 px the bar's two rows (/ has the Events row too) wrap inside the page and no page scrolls sideways",
    narrow.length === 0, narrow.join("; "));
  await send("Emulation.setDeviceMetricsOverride", { width: 1280, height: 900, deviceScaleFactor: 1, mobile: false });
  await stopServer(serverA);

  // ================================================================ server B: accounts, no contact, SYNTHETIC publishers
  const serverB = await startServer(rootB, [...DESK, "--no-feed-contact", "--accounts", "synthetic", "--usage-policy",
    "synthetic", "--desk-publishers", "synthetic"]);
  const signIn = async (username) => {
    await open("/sign-in");
    await waitFor(`!!document.querySelector(".shell-form")`, 15000);
    await setValue('.shell-form input[name="username"]', username);
    await setValue('.shell-form input[name="password"]', PASSWORDS[username]);
    await click(".shell-form button[type=submit]");
  };
  await signIn("admin");
  await waitFor(`!!document.querySelector(".admin-bar")`, 15000);
  await stepOne("the administrator", rootB);

  // N1. One click on Refresh requests every feed it may request exactly once: the inbox feeds that need no contact and
  // every publisher feed. The two BLS feeds need the contact, which this server lacks, so they are not requested (3).
  mark = requests.length;
  await click("[data-refresh]");
  await waitFor(`!!document.querySelector("[data-refresh-outcome]") &&
    document.querySelectorAll(${JSON.stringify(FEED)}).length > 0 &&
    !!document.querySelector('li[data-source="fed-monetary"][data-source-state="ok"]')`, 15000);
  const publisherUrls = publisherRequests(rootB).map((request) => request.url);
  check("N1. server B: one click sends one POST; each inbox feed that needs no contact and each publisher feed was "
    + "requested exactly once (both request logs)", since(mark, "POST", "/api/desk/refresh") === 1 &&
    JSON.stringify(feedRequests(rootB).map((request) => request.url)) === JSON.stringify([FEEDS[0], FEEDS[3], FEEDS[4]]) &&
    publisherUrls.length === PUBLISHER_FEEDS.length &&
    JSON.stringify([...publisherUrls].sort()) === JSON.stringify([...PUBLISHER_FEEDS].sort()),
    JSON.stringify({ inbox: feedRequests(rootB).map((request) => request.url), publishers: publisherUrls }));
  check("N1. the outcome line reads \"Feeds requested: …\" (two feeds were not requested, so not \"Each feed was "
    + "requested once\")",
    FINISHED_THEN("Feeds requested: 10 updated, 2 not requested.").test(await outcome()), await outcome());
  const partial = await family("official-feeds");
  const labels = await evaluate(`["bls-empsit", "bls-cpi"].map((key) =>
    document.querySelector('li[data-source="' + key + '"] .desk-label')?.textContent)`);
  check("3. the row reads Partial coverage, 3 of 5 retrieved, names the two feeds and that no contact was set then",
    partial.state === "partial_coverage" && partial.coverage.startsWith("Partial coverage: 3 of 5 retrieved") &&
    partial.coverage.includes("2 not requested at the last attempt: the contact was not set then") &&
    labels.every((label) => label && partial.missing.includes(label)), JSON.stringify({ partial, labels }));
  const todayB = (await deskView()).today;
  const stillNot = "The feed contact is still not set: a refresh does not request the feeds that need one.";
  check("3. the contact as it is now is said apart, on the row; the attempt is said as history, in the request lines "
    + "and the fault line, never as the contact now",
    (await text('[data-contact-now="official-feeds"]')) === stillNot &&
    (await text('li[data-source="bls-cpi"] .desk-meta')).includes("the contact was not set then") &&
    (await text('[data-fault="not_requested"]')).startsWith(`BLS: not requested on ${dayLabel(todayB, todayB)}; the `
      + "contact was not set then.") &&
    !`${await text("#home-feed")} ${await text("#desk-sources")}`.includes("contact is not set"),
    await text('[data-fault="not_requested"]'));
  check("3. beside it the three retrieved feeds are Current, and the row never reads Current as a whole",
    partial.held === "current" && partial.state !== "current" &&
    Object.values(partial.members).filter((member) => member.state === "current").length === 3 &&
    (await text('[data-contact="not_set"]')).startsWith("Feed contact: not set."), JSON.stringify(partial.members));

  // N2. The first view: 8 items, at most 2 per publisher, without the sources listed only when chosen.
  const viewB = await deskView();
  const itemsB = viewB.news.items;
  const byId = new Map(itemsB.map((item) => [item.id, item]));
  const shownB = await cards();
  const perPublisher = {};
  for (const id of shownB) perPublisher[byId.get(id)?.publisher] = (perPublisher[byId.get(id)?.publisher] ?? 0) + 1;
  const ledgerItems = itemsB.filter((item) => item.publisher === "Synthetic Ledger");
  check("N2. the feed shows 8 of the window's 10 rows, at most 2 per publisher (the Ledger's third waits for Show more), "
    + "and no TechCrunch or PR Newswire row", shownB.length === 8 && itemsB.length === 12 &&
    Object.values(perPublisher).every((n) => n <= 2) && ledgerItems.length === 3 && perPublisher["Synthetic Ledger"] === 2 &&
    !shownB.includes(itemOf(viewB, THIRD_LEDGER)?.id) &&
    shownB.every((id) => !["techcrunch", "prnewswire-business"].includes(byId.get(id)?.source)) &&
    (await text("[data-count-line]")) === "Showing 8 of 10 in the last 14 days, newest first", JSON.stringify(perPublisher));
  const hiddenB = itemsB.filter((item) => item.default_hidden);
  check("N2. data-news-hidden-count equals the window's TechCrunch and PR Newswire items",
    JSON.stringify(hiddenB.map((item) => item.source).sort()) === JSON.stringify(["prnewswire-business", "techcrunch"]) &&
    (await evaluate(`document.querySelector("[data-news-hidden-count]")?.dataset.newsHiddenCount`)) === String(hiddenB.length) &&
    (await text("[data-news-hidden-count]")) === "2 items from TechCrunch and PR Newswire are listed only when their type or "
      + "publisher is chosen.", await text("[data-news-hidden-count]"));
  const prn = itemOf(viewB, PRN_TITLE)?.id;
  await click('[data-filter-type="company"]');
  check("N2. choosing Company shows the PR Newswire row", !!prn && await waitFor(`location.search === "?type=company" &&
    [...document.querySelectorAll(${JSON.stringify(FEED)})].some((li) => li.dataset.homeItem === ${JSON.stringify(prn)}) &&
    [...document.querySelectorAll(${JSON.stringify(FEED)})].every((li) => li.dataset.type === "company")`) &&
    (await count(FEED)) === 2);
  await click('[data-filter-type="all"]');  // The type switch's All: the home offers Clear filters only on an empty list.
  await waitFor(`location.search === "" && document.querySelectorAll(${JSON.stringify(FEED)}).length === 8`);

  // N3. An entry dated 30 days ago, first seen today: not in the feed; under Older events (closed on load), its
  // publication date on the row and its first sighting, today, in its details.
  const olderItem = itemOf(viewB, OLDER_TITLE);
  const olderClosed = (await isOpen("#home-older")) === false;
  await click("#home-older > summary");
  await waitFor(`!!document.querySelector('#home-older ${homeRow(olderItem?.id)}')`);
  const olderShown = await evaluate(`(() => { const li = document.querySelector('#home-older ${homeRow(olderItem?.id)}');
    return li ? { source: li.querySelector("[data-row-source]")?.textContent.trim(),
      published: li.querySelector("[data-published]")?.textContent, seen: li.querySelector('[data-detail="first-seen"]')
        ?.textContent ?? "" } : null; })()`);
  check("N3. an entry whose feed date is 30 days old and first seen today is absent from the feed and listed under "
    + "Older events, closed on load, with its date on the row and its first sighting today in its details",
    !!olderItem && viewB.news.older.some((item) => item.id === olderItem.id) &&
    !itemsB.some((item) => item.id === olderItem.id) && !(await cards()).includes(olderItem.id) && olderClosed &&
    olderShown?.source.includes("Synthetic Gazette") &&
    olderShown.published.startsWith(`Published ${Number(plusDays(todayB, -30).slice(8, 10))} `) &&
    olderShown.seen.startsWith(`First seen here ${Number(todayB.slice(8, 10))} `), JSON.stringify(olderShown));
  await click("#home-older > summary");

  // N4. The same headline from two SYNTHETIC publishers within 72 hours: one item, placed by the earlier report.
  const pair = itemsB.filter((item) => item.title === SAME_HEADLINE);
  check("N4. two SYNTHETIC publishers with the same headline 3 hours apart show one row with Also reported by, placed "
    + "and dated by the earlier report", pair.length === 1 && pair[0].publisher === "Synthetic Gazette" &&
    pair[0].also.length === 1 && pair[0].also[0].publisher === "Synthetic Courier" &&
    pair[0].also[0].basis === "same_headline" && Date.parse(pair[0].at) < Date.parse(pair[0].also[0].at) &&
    (await evaluate(`document.querySelector('${homeRow(pair[0]?.id)} [data-also]')?.dataset.also`)) === "1" &&
    (await text(`${homeRow(pair[0]?.id)} [data-also]`)).replace(/\s*↗\s*$/, "") === "Also reported by Synthetic Courier",
    JSON.stringify(pair.map((item) => ({ publisher: item.publisher, also: item.also }))));

  // N7. A publisher-feed item: its outside link only.
  check("N7. a publisher-feed row has no Follow and no Open event", shownB.length > 0 &&
    shownB.every((id) => byId.get(id)?.internal_path === null) &&
    (await count(`${FEED} a[data-follow], ${FEED} a[data-open-event]`)) === 0);

  // N6. Show more reveals the rest of the window in place, with no request.
  const beforeMore = { page: requests.length, inbox: feedRequests(rootB).length, publishers: publisherRequests(rootB).length };
  const moreCount = await evaluate(`document.querySelector("[data-show-more]")?.dataset.showMore ?? null`);
  await click("[data-show-more]");
  const revealed = await waitFor(`document.querySelectorAll(${JSON.stringify(FEED)}).length === 10 &&
    !document.querySelector("[data-show-more]")`);
  await sleep(300);
  check("N6. Show more reveals the rest of the window (the Ledger's third among it) with no request; the request logs "
    + "are unchanged", moreCount === "2" && revealed && (await cards()).includes(itemOf(viewB, THIRD_LEDGER)?.id) &&
    requests.length === beforeMore.page && feedRequests(rootB).length === beforeMore.inbox &&
    publisherRequests(rootB).length === beforeMore.publishers,
    JSON.stringify({ moreCount, revealed, sent: requests.slice(beforeMore.page).map((request) => request.url) }));

  // N5. Type and topic filters, kept in the address; reload keeps them; Clear filters; an unknown value is ignored.
  await click('[data-filter-type="official"]');
  await waitFor(`location.search === "?type=official"`);
  await setValue("[data-filter-topic]", "energy");
  const officialEnergy = `location.search === "?type=official&topic=energy" &&
    document.querySelector('[data-filter-type="official"]')?.getAttribute("aria-pressed") === "true" &&
    document.querySelector("[data-filter-topic]")?.value === "energy" &&
    document.querySelectorAll(${JSON.stringify(FEED)}).length === 2 &&
    [...document.querySelectorAll(${JSON.stringify(FEED)})].every((li) => li.dataset.type === "official")`;
  check("N5. Official and Energy: the address becomes /?type=official&topic=energy, listing the official energy rows",
    await waitFor(officialEnergy) && (await text("[data-count-line]")) === "Showing 2 of 2");
  await evaluate("window.beforeReload = true");
  await send("Page.reload");
  check("N5. a reload keeps both filters", await waitFor(`!window.beforeReload && document.readyState === "complete" &&
    ${deskReady} && ${officialEnergy}`, 15000));
  await click('[data-filter-type="all"]');  // Back to the default view by the controls themselves.
  await setValue("[data-filter-topic]", "");
  const defaultView = `document.querySelectorAll(${JSON.stringify(FEED)}).length === 8 &&
    document.querySelector('[data-filter-type="all"]')?.getAttribute("aria-pressed") === "true" &&
    document.querySelector("[data-filter-topic]")?.value === "" && document.querySelector("[data-filter-publisher]")?.value === "" &&
    !!document.querySelector("[data-news-hidden-count]")`;
  check("N5. All types and All topics restore the default view and an address without a query",
    await waitFor(`location.search === "" && ${defaultView}`));
  await open("/?type=bogus&topic=nothing&publisher=x");
  check("N5. an address with unknown filter values shows the default view", await waitFor(`${deskReady} && ${defaultView}`,
    15000));

  // N9. My tracking on B. The launcher dates the SYNTHETIC pilot from the clock's day (DESK_PILOT_DAYS: 14 days before,
  // 2 and 30 days after) and the Desk serves only its next statement: the one in 2 days is a Due row; marked not held
  // (B's pilot file is rewritten, then put back) it is skipped, nothing is due, and Next names the one in 30 days. The
  // copper thread is under Basis changed only once its mark applies (a passage its comparison cites is edited below B's
  // folder, then put back).
  const [pilotDue, pilotNext] = [plusDays(todayB, 2), plusDays(todayB, 30)];
  await openDesk();
  check("N9. the pilot's statement in 2 days is a Due row of My tracking, led by its due word and date, with its "
    + "marked SYNTHETIC note, and no Next",
    JSON.stringify(await track(`hypothesis:fomc-${pilotDue}`)) === JSON.stringify({ group: "due", href: "/hypotheses",
      line: `Due · ${pilotDue} · ${PILOT_WAITING} (${PILOT_NOTE})` }) &&
    (await text(`li[data-track-key="hypothesis:fomc-${pilotDue}"] a`)) === `FOMC pilot: statement of ${pilotDue}` &&
    (await count("[data-track-next]")) === 0, JSON.stringify(await track(`hypothesis:fomc-${pilotDue}`)));
  const pilotFile = join(rootB, "desk-content", "fomc-pilot.json");
  const pilotBytes = readFileSync(pilotFile);
  const notHeld = JSON.parse(pilotBytes.toString("utf8"));
  notHeld.statements.find((statement) => statement.date === pilotDue).not_held = "SYNTHETIC: a test statement not held.";
  writeFileSync(pilotFile, `${JSON.stringify(notHeld, null, 2)}\n`);
  await openDesk();
  check("N9. with that statement not held, nothing is due this week, followed by Next: the statement in 30 days",
    (await text("[data-track-empty]")).startsWith("Nothing due this week") && (await count('li[data-track="due"]')) === 0 &&
    (await evaluate(`document.querySelector("[data-track-next]")?.dataset.trackNext`)) === pilotNext &&
    (await text("[data-track-next]")) === `${dayLabel(pilotNext, todayB)}, FOMC pilot: statement of ${pilotNext}`,
    await text("[data-track-empty]"));
  writeFileSync(pilotFile, pilotBytes);
  check("N9. before its mark applies, the copper thread is not a row of My tracking",
    (await row(`comparison:${COMPARISON}`))?.marks.length === 0 && (await track(`thread:comparison:${COMPARISON}`)) === null);
  helper(rootB, "edit-record", "--passage", CITED, "--field", "printed_page", "--value", "23");
  await openDesk();
  check("N9. once a passage its comparison cites changed, the copper thread is under Basis changed: Saved on an earlier "
    + "basis", (await row(`comparison:${COMPARISON}`))?.marks.includes("saved on an earlier basis") &&
    JSON.stringify(await track(`thread:comparison:${COMPARISON}`)) === JSON.stringify({ group: "changed",
      href: `/copper/comparisons/${COMPARISON}`, line: "Saved on an earlier basis" }),
    JSON.stringify(await track(`thread:comparison:${COMPARISON}`)));
  helper(rootB, "undo-record");

  // N11. At 375 pixels: no sideways scroll, every control at least 44 pixels high (folds closed, then every fold open);
  // the region buttons stay on the face and the other filters open from one button, inside the screen.
  await send("Emulation.setDeviceMetricsOverride", { width: 375, height: 800, deviceScaleFactor: 2, mobile: true });
  await openDesk();
  await sleep(400);
  // A control is shown when it has a size and no closed fold hides it (a closed details element still lays out its
  // contents when a script measures them, so the size alone does not tell).
  const phone = () => evaluate(`(() => {
    const folded = (el) => {
      for (let d = el.parentElement?.closest("details"); d; d = d.parentElement?.closest("details")) {
        if (!d.open && !d.querySelector(":scope > summary")?.contains(el)) return true;
      }
      return false;
    };
    const shown = (el) => { const r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0 && !folded(el); };
    const controls = [...document.querySelectorAll('[data-page="home"] button, [data-page="home"] select, ' +
      '[data-page="home"] summary, .home-actions a, .desk-awaiting a, .desk-faults a, ' +
      '.desk-message a')].filter(shown);
    const regions = [...document.querySelectorAll("button[data-region]")].filter(shown).map((b) => b.getBoundingClientRect());
    const filters = document.querySelector("#home-filters");
    const types = document.querySelector(".desk-types")?.getBoundingClientRect();
    const selects = [...document.querySelectorAll("#home-filters select")].map((s) => s.getBoundingClientRect());
    return { page: document.documentElement.scrollWidth <= window.innerWidth, controls: controls.length,
      low: controls.filter((el) => el.getBoundingClientRect().height < 43.5)
        .map((el) => el.tagName + " " + el.textContent.trim().slice(0, 30) + " " + el.getBoundingClientRect().height),
      regions: regions.length === 3 && regions.every((r) => r.right <= window.innerWidth + 0.5),
      filtersShown: !!filters && getComputedStyle(filters).display !== "none",
      fits: !!types && types.right <= window.innerWidth + 0.5 && selects.length === 2 &&
        selects.every((s) => s.width > 0 && s.right <= window.innerWidth + 0.5) };
  })()`);
  const closedFolds = await phone();
  check("N11. at 375 px (folds closed): no sideways scroll, three region buttons on the face, the other filters behind "
    + "one button, every control at least 44 px high", closedFolds.page && closedFolds.regions &&
    !closedFolds.filtersShown && closedFolds.controls > 5 && closedFolds.low.length === 0, JSON.stringify(closedFolds));
  await click("button[data-filters-toggle]");
  await sleep(300);
  const filtersOpen = await phone();
  check("N11. opened from that button, the type switch and the two menus fit inside the screen, every control at least "
    + "44 px high", filtersOpen.page && filtersOpen.filtersShown && filtersOpen.fits && filtersOpen.low.length === 0,
    JSON.stringify(filtersOpen));
  await evaluate(`document.querySelectorAll('[data-page="home"] details').forEach((d) => { d.open = true; })`);
  await sleep(400);
  const openFolds = await phone();
  check("N11. at 375 px with every fold open: no sideways scroll and every control at least 44 px high",
    openFolds.page && openFolds.controls > closedFolds.controls && openFolds.low.length === 0, JSON.stringify(openFolds));
  await send("Emulation.setDeviceMetricsOverride", { width: 1280, height: 900, deviceScaleFactor: 1, mobile: false });

  // N12. The home's one Refresh names the account its page was opened for (the Events page's own refresh is gone: the
  // home has one Refresh). The administrator makes a second administrator through the Admin route and opens the home in
  // a third tab. In a second tab of this browser (one session cookie for all three) the first signs out and the second
  // signs in, while this home and that one, both opened for the first, stay open. Each one's click is refused by the
  // server in the server's words, with no feed requested and no reservation taken, and neither page reads anything
  // again. Read again, both are the second administrator's: each click takes one reservation in that account's name,
  // from the one quota both tabs share, and the outcome line says when the refresh finished.
  /** Another tab of this browser over its own DevTools socket: evaluate, waitFor, go (a full page load), the requests
   * it sends (each with the account it names) and close. */
  const openTab = async () => {
    const opened = await (await fetch(`http://127.0.0.1:${devtools}/json/new?about:blank`, { method: "PUT" })).json();
    const socket = new WebSocket(opened.webSocketDebuggerUrl);
    await new Promise((done) => socket.addEventListener("open", done, { once: true }));
    let counter = 0;
    const waiting = new Map();
    const sent = [];
    socket.addEventListener("message", (event) => {
      const message = JSON.parse(event.data);
      if (message.id && waiting.has(message.id)) {
        waiting.get(message.id)(message);
        waiting.delete(message.id);
      } else if (message.method === "Network.requestWillBeSent") {
        const headers = message.params.request.headers ?? {};
        const account = Object.entries(headers).find(([name]) => name.toLowerCase() === "x-second-order-account");
        sent.push({ url: message.params.request.url, method: message.params.request.method,
          account: account ? account[1] : null });
      }
    });
    const tabSend = (method, params = {}) => new Promise((done, fail) => {
      const id = ++counter;
      waiting.set(id, (message) => message.error ? fail(new Error(message.error.message)) : done(message.result));
      socket.send(JSON.stringify({ id, method, params }));
    });
    const tabEvaluate = async (expression) =>
      (await tabSend("Runtime.evaluate", { expression, returnByValue: true, awaitPromise: true })).result.value;
    const tabWaitFor = async (expression, timeout = 10000) => {
      for (const start = Date.now(); Date.now() - start < timeout; await sleep(80)) {
        if (await tabEvaluate(expression)) return true;
      }
      return false;
    };
    await tabSend("Page.enable");
    await tabSend("Runtime.enable");
    await tabSend("Network.enable");
    const go = async (path) => {
      await tabSend("Page.navigate", { url: base + path });
      await tabWaitFor("document.readyState === 'complete'");
    };
    const close = async () => {
      socket.close();
      await fetch(`http://127.0.0.1:${devtools}/json/close/${opened.id}`).catch(() => {});
    };
    return { evaluate: tabEvaluate, waitFor: tabWaitFor, go, sent, close };
  };
  const logs = () => ({ inbox: feedRequests(rootB).length, publishers: publisherRequests(rootB).length,
    reserved: refreshReservations(rootB) });
  const counted = async () => (await evaluate(`fetch("/api/admin/usage").then((r) => r.json())`)).server?.refreshes;
  const signedInAs = (name) => `document.querySelector(".admin-account span")?.textContent === ${JSON.stringify(name)}`;
  // The home in the third tab, read and its Refresh ready.
  const eventsReady = `!!document.querySelector('[data-page="home"] #desk-sources') &&
    !!document.querySelector("button[data-refresh]") && !document.querySelector("button[data-refresh]").disabled`;

  const firstAdmin = (await evaluate(`fetch("/api/session").then((r) => r.json())`)).user?.user_id;
  const made = await evaluate(`fetch("/api/admin/users", { method: "POST", headers: { "Content-Type": "application/json",
    "X-Second-Order-Admin": "1", "X-Second-Order-Account": ${JSON.stringify(firstAdmin)} },
    body: ${JSON.stringify(JSON.stringify(SECOND_ADMIN))} }).then(async (r) => ({ status: r.status, body: await r.json() }))`);
  const secondAdmin = made.body?.user?.user_id;
  const eventsTab = await openTab();
  await eventsTab.go("/");
  const eventsForFirst = await eventsTab.waitFor(`${signedInAs("admin (synthetic)")} && ${eventsReady}`, 15000);
  const switcher = await openTab();
  await switcher.go("/");
  const tabSignedInAsFirst = await switcher.waitFor(`!!document.querySelector(".admin-bar button")`, 15000);
  await switcher.evaluate(`[...document.querySelectorAll(".admin-bar button")].find((b) => b.textContent.includes("Sign out"))?.click()`);
  const tabSignedOut = await switcher.waitFor(`!document.querySelector(".admin-bar")`, 15000);
  await switcher.go("/sign-in");
  await switcher.waitFor(`!!document.querySelector(".shell-form")`, 15000);
  await switcher.evaluate(valueScript('.shell-form input[name="username"]', SECOND_ADMIN.username));
  await switcher.evaluate(valueScript('.shell-form input[name="password"]', SECOND_ADMIN.password));
  await switcher.evaluate(`document.querySelector(".shell-form button[type=submit]")?.click()`);
  const tabSignedInAsSecond = await switcher.waitFor(signedInAs(SECOND_ADMIN.display_name), 15000);
  const cookieNow = (await evaluate(`fetch("/api/session").then((r) => r.json())`)).user?.user_id;
  check("N12. a second administrator is made through the Admin route and the home is opened in a third tab; in a second "
    + "tab the first signs out and the second signs in: this browser's one cookie is now the second's, while this home "
    + "and that one stay open, opened for the first",
    made.status === 201 && !!firstAdmin && !!secondAdmin && secondAdmin !== firstAdmin && eventsForFirst &&
    tabSignedInAsFirst && tabSignedOut && tabSignedInAsSecond && cookieNow === secondAdmin &&
    !!(await evaluate(`${signedInAs("admin (synthetic)")} && !!document.querySelector("[data-refresh]")`)) &&
    !!(await eventsTab.evaluate(signedInAs("admin (synthetic)"))), JSON.stringify({ made: made.status, cookieNow }));

  const changed = "The refresh did not complete: This page was opened for another account than the one now signed in "
    + "on this browser. Nothing was read or changed. Reload the page to continue as the account now signed in.";
  const heldBefore = logs();
  mark = requests.length;
  await click("[data-refresh]");
  const refusedShown = await waitFor(`document.querySelector("[data-refresh-outcome] p")?.textContent === ${JSON.stringify(changed)}
    && !document.querySelector("[data-refresh]").disabled`, 15000);
  const stalePosts = requests.slice(mark).filter((request) => request.method === "POST" &&
    request.url.includes("/api/desk/refresh"));
  check("N12. the open home's Refresh names the first administrator and is refused in the server's words (account "
    + "changed)", refusedShown && stalePosts.length === 1 && stalePosts[0].account === firstAdmin &&
    (await evaluate(`document.querySelector("[data-refresh-outcome]")?.dataset.refreshOutcome`)) === "error",
    JSON.stringify({ outcome: await outcome(), posts: stalePosts }));
  await sleep(500);  // Time for a read of the Desk to go out, were the page to send one.
  const staleReads = requests.slice(mark).filter((request) => request.method === "GET" &&
    request.url === `${base}/api/desk`);
  check("N12. after that refusal the home does not read the Desk again under the second administrator's session",
    staleReads.length === 0, JSON.stringify(staleReads));
  const heldAfter = logs();
  check("N12. the refused click requested no feed (both request logs unchanged) and took no reservation, not even "
    + "one taken and released", JSON.stringify(heldAfter) === JSON.stringify(heldBefore),
    JSON.stringify({ heldBefore, heldAfter }));

  const eventsMark = eventsTab.sent.length;
  await eventsTab.evaluate(`document.querySelector("button[data-refresh]")?.click()`);
  const eventsRefused = await eventsTab.waitFor(`document.querySelector("[data-refresh-outcome] p")?.textContent ===
    ${JSON.stringify(changed)} && !document.querySelector("button[data-refresh]").disabled`, 15000);
  await sleep(500);  // Time for any read to go out, were the page to send one.
  const eventsPosts = eventsTab.sent.slice(eventsMark).filter((request) => request.method === "POST" &&
    request.url === `${base}/api/desk/refresh`);
  const eventsReads = eventsTab.sent.slice(eventsMark).filter((request) => request.method === "GET" &&
    request.url.startsWith(`${base}/api/`));
  check("N12. the second home left open for the first administrator: its Refresh names the first administrator, is "
    + "refused in the server's words and reads nothing again", eventsRefused && eventsPosts.length === 1 &&
    eventsPosts[0].account === firstAdmin && eventsReads.length === 0,
    JSON.stringify({ message: await eventsTab.evaluate(`document.querySelector("[data-refresh-outcome] p")?.textContent ?? ""`),
      posts: eventsPosts, reads: eventsReads }));
  const eventsHeld = logs();
  check("N12. that refused click requested no feed and took no reservation, not even one taken and released",
    JSON.stringify(eventsHeld) === JSON.stringify(heldBefore), JSON.stringify({ heldBefore, eventsHeld }));

  check("N12. read again, the home is opened for the second administrator", await openDesk() &&
    !!(await evaluate(signedInAs(SECOND_ADMIN.display_name))));
  const quotaAtStart = await counted();
  const beforeRight = logs();
  const clickedAt = Date.now();
  mark = requests.length;
  await click("[data-refresh]");
  const doneShown = await waitFor(`/^Refresh finished /.test(document.querySelector("[data-refresh-outcome] p")
    ?.textContent ?? "") && !document.querySelector("[data-refresh]").disabled`, 15000);
  const shownAt = Date.now();
  const rightPosts = requests.slice(mark).filter((request) => request.method === "POST" &&
    request.url.includes("/api/desk/refresh"));
  const afterRight = logs();
  const quotaAfterDesk = await counted();
  const newReservations = afterRight.reserved.slice(beforeRight.reserved.length);
  check("N12. from the account now signed in, one click on the home's Refresh sends one POST naming it, requests each "
    + "feed it may request once and takes exactly one reservation, in that account's name", doneShown && rightPosts.length === 1 &&
    rightPosts[0].account === secondAdmin && afterRight.inbox - beforeRight.inbox === 3 &&
    afterRight.publishers - beforeRight.publishers === PUBLISHER_FEEDS.length &&
    JSON.stringify(newReservations) === JSON.stringify([secondAdmin]),
    JSON.stringify({ posts: rightPosts, beforeRight: { ...beforeRight, reserved: beforeRight.reserved.length },
      afterRight: { ...afterRight, reserved: afterRight.reserved.length }, newReservations }));
  const finishedLine = (await outcome()).match(/^Refresh finished (\d{1,2}) ([A-Z][a-z]{2}), (\d{2}):(\d{2}) UTC\. (.*)$/);
  const finishedAt = finishedLine ? Date.UTC(new Date(shownAt).getUTCFullYear(), MONTHS.indexOf(finishedLine[2]),
    Number(finishedLine[1]), Number(finishedLine[3]), Number(finishedLine[4])) : NaN;
  check("N12. the outcome line opens with the time the refresh finished (UTC, between the click and the line), then "
    + "what it did", !!finishedLine && finishedAt >= Math.floor(clickedAt / 60000) * 60000 && finishedAt <= shownAt &&
    finishedLine[5].startsWith("Feeds requested: 10 updated, 2 not requested."), await outcome());

  await eventsTab.go("/");
  const eventsForSecond = await eventsTab.waitFor(`${signedInAs(SECOND_ADMIN.display_name)} && ${eventsReady}`, 15000);
  const beforeEvents = logs();
  const eventsRightMark = eventsTab.sent.length;
  await eventsTab.evaluate(`document.querySelector("button[data-refresh]")?.click()`);
  const eventsDone = await eventsTab.waitFor(`/^Refresh finished /.test(document.querySelector("[data-refresh-outcome] p")
    ?.textContent ?? "") && !document.querySelector("button[data-refresh]").disabled`, 15000);
  const eventsRightPosts = eventsTab.sent.slice(eventsRightMark).filter((request) => request.method === "POST" &&
    request.url === `${base}/api/desk/refresh`);
  const afterEvents = logs();
  const quotaAfterEvents = await counted();
  check("N12. read again, the second home is the second administrator's: one click sends one POST naming it, requests "
    + "the three inbox feeds it may request and each publisher feed once, and takes exactly one reservation in that "
    + "account's name", eventsForSecond && eventsDone && eventsRightPosts.length === 1 &&
    eventsRightPosts[0].account === secondAdmin && afterEvents.inbox - beforeEvents.inbox === 3 &&
    afterEvents.publishers - beforeEvents.publishers === PUBLISHER_FEEDS.length &&
    JSON.stringify(afterEvents.reserved.slice(beforeEvents.reserved.length)) === JSON.stringify([secondAdmin]),
    JSON.stringify({ posts: eventsRightPosts, message: await eventsTab.evaluate(`document.querySelector(
      "[data-refresh-outcome] p")?.textContent ?? ""`), inbox: afterEvents.inbox - beforeEvents.inbox }));
  check("N12. the two tabs spend one shared quota: the server's one refresh count rose by one for this tab's click "
    + "and by one more for the other tab's, against the same daily limit", !!quotaAtStart &&
    quotaAfterDesk?.used === quotaAtStart.used + 1 && quotaAfterEvents?.used === quotaAtStart.used + 2 &&
    quotaAfterEvents?.limit === quotaAtStart.limit && typeof quotaAtStart.limit === "number",
    JSON.stringify({ quotaAtStart, quotaAfterDesk, quotaAfterEvents }));
  await eventsTab.close();
  await switcher.close();

  await evaluate(`[...document.querySelectorAll(".admin-bar button")].find((b) => b.textContent.includes("Sign out"))?.click()`);
  await waitFor(`!document.querySelector(".admin-bar")`, 15000);
  await signIn("reader-a");
  check("13. a user's session still gets the Client build", await waitFor(`!!document.querySelector("main.page.client") &&
    !document.querySelector(".admin-bar") && [...document.querySelectorAll("script[src]")].every((s) => /\\/assets\\/client-/.test(s.src))`, 15000));
  const refusedDesk = await evaluate(`fetch("/api/desk").then((r) => r.status)`);
  check("13. GET /api/desk refuses a user", refusedDesk === 403, String(refusedDesk));
  await stopServer(serverB);

  // ================================================================ server C: A's folder, the Desk's clock 3 days on
  const serverC = await startServer(rootA, [...DESK, "--keep-records", "--desk-clock", `${plusDays(today, 3)}T12:00:00+00:00`]);
  await openDesk();
  // N8. No refresh since: the stale line names the inbox feeds and opens the closed sources fold.
  const sourcesClosed = (await isOpen("#desk-sources")) === false;
  check("N8. server C, three days on with no refresh: the sources fold is closed on load and the stale fault line names "
    + "the inbox feeds", sourcesClosed && (await text('[data-fault="stale"]'))
    .startsWith(`The 5 inbox feeds were last refreshed on ${dayLabel(today, today)}, 3 days ago.`),
    await text('[data-fault="stale"]'));
  const place = await evaluate("[location.hash, history.length]");
  await click('[data-fault="stale"] a[href="#desk-sources"]');
  check("N8. its link opens the sources fold, with no history entry", await waitFor(`document.querySelector("#desk-sources")
    .open === true`) && JSON.stringify(await evaluate("[location.hash, history.length]")) === JSON.stringify(place));
  check("9. with the clock past the check-by date, the row is overdue and still open, and a Due row of My tracking",
    (await row(`event:${statement}`))?.due === "overdue" && (await row(`event:${statement}`))?.label === `Overdue · ${due3}` &&
    JSON.stringify(await track(`thread:event:${statement}`)) === JSON.stringify({ group: "due",
      href: `/events/inbox/${encodeURIComponent(statement)}`, line: `Overdue · ${due3}` }));
  check("6. the undated expectation is still listed", (await row(`event:${undated}`))?.due === "undated");
  // The pilot kept from A's first day: its statement of that day + 2 has passed, so the Desk serves the one of day + 30.
  const [pilotPassed, pilotFollowing] = [plusDays(today, 2), plusDays(today, 30)];
  const pilotRow = await evaluate(`(() => { const li = [...document.querySelectorAll('li[data-waiting="hypothesis"]')]
    .find((one) => (one.querySelector(".desk-title a")?.textContent ?? "").startsWith("FOMC pilot"));
    return li ? { due: li.dataset.due, label: li.querySelector("[data-due-label]")?.textContent,
      title: li.querySelector(".desk-title a")?.textContent } : null; })()`);
  check("N9. three days on, the pilot's statement due on the first day has passed: the full open list holds the next one, "
    + "Later, and neither is a row of My tracking", JSON.stringify(pilotRow) === JSON.stringify({ due: "later",
      label: `Later · ${pilotFollowing}`, title: `FOMC pilot: statement of ${pilotFollowing}` }) &&
    (await track(`hypothesis:fomc-${pilotPassed}`)) === null && (await track(`hypothesis:fomc-${pilotFollowing}`)) === null,
    JSON.stringify(pilotRow));
  const again = await family("fuel-prices");
  check("11. requested again with the same data: the request date moves, data through and the state do not",
    again.state === "no_newer_data" && requestedOn(again) !== null && requestedOn(again) !== requestedOn(fuels) &&
    again.text.includes(`data through ${through} (15 days ago)`), again.text);
  const stale = await family("official-feeds");
  check("11. feeds requested 3 days ago read Refresh due", stale.state === "refresh_due" && stale.text.includes("3 days ago"),
    stale.text);
  const sector = await family("sector-data");
  check("11. an annual edition past its twelve months reads Newer publication expected (not confirmed), with its basis",
    sector.members["synthetic-iea-2021-report"]?.state === "newer_expected" &&
    sector.members["synthetic-iea-2021-report"].text.includes("edition dated 2021-05-05 + 12 months") &&
    sector.members["synthetic-iea-2021-report"].text.includes("Not confirmed"), JSON.stringify(sector.members));
  const csv = walk(join(rootA, "metals-sources")).find((path) => path.endsWith("MCS2026_Commodities_Data.csv"));
  chmodSync(csv, 0o666);
  unlinkSync(csv);
  await openDesk();
  check("11. a missing retained file reads Cannot be verified",
    (await family("sector-data")).members["synthetic-usgs-csv-2026"]?.state === "cannot_verify");
  const status = await text("#desk-status");
  check("11. no row says a retained copy is the publisher's latest", !status
    .replaceAll("does not confirm that the retained copy is the publisher's latest", "")
    .replaceAll("No state confirms that a retained copy is the publisher's latest", "").includes("publisher's latest"));

  // 14. Failure: an unreadable archive and an inconsistent ledger.
  const archive = join(rootA, "event-inbox", "archive", "fed-monetary.json");
  chmodSync(archive, 0o666);
  writeFileSync(archive, "not json");
  await openDesk();
  const fed = await text('li[data-source="fed-monetary"]');
  await showRows();
  const listedIds = await evaluate(`[...document.querySelectorAll("li[data-home-item]")].map((li) => li.dataset.homeItem)`);
  const fedListed = listedIds.filter((id) => id.startsWith("fed-monetary:"));
  check("14. an official feed whose archive cannot be read keeps its current entries, with its sentence; the other "
    + "areas render",
    fed.includes("The local archive is not readable JSON; its current entries are listed without their version history")
    && fedListed.length > 0 && (await row(`event:${undated}`)) !== null && (await count("[data-family]")) === 7, fed);
  const served14 = (await json("/api/desk")).news;
  const fedServed = [...served14.items, ...served14.older].filter((item) => item.source === "fed-monetary");
  const fedActions = await evaluate(`[...document.querySelectorAll('li[data-home-item^="fed-monetary:"]')].map((li) =>
    [!!li.querySelector("button[data-analyze]"), !!li.querySelector("input[data-triage]"),
     !!li.querySelector("[data-detail-version]")])`);
  check("14. its rows keep Analyze and the triage checkbox and show nothing only its archive held (no version)",
    fedServed.length > 0 && fedServed.every((item) => item.details.version === null && item.details.versions === null
      && item.updated_at === null) && fedActions.length === fedListed.length &&
    fedActions.every(([analyze, triage, version]) => analyze && triage && !version),
    JSON.stringify({ fedActions, details: fedServed.map((item) => item.details) }));
  const faultsC = served14.faults;
  check("14. its fault line is served after the three shown (the not_read, stale and failed lines) and counted in "
    + "\"and 1 more\"", JSON.stringify(faultsC.map((fault) => fault.kind)) ===
      JSON.stringify(["not_read", "stale", "failed", "archive"]) &&
    faultsC[3].text === "Federal Reserve: its archive cannot be read, so its current entries are listed without their "
      + "version history." &&
    (await count("[data-fault]")) === 3 && (await count('[data-fault-more="1"]')) === 1,
    JSON.stringify(faultsC.map((fault) => fault.text)));
  const feeds14 = await family("official-feeds");
  const archiveRow = await text('[data-family="official-feeds"] [data-archive-problem]');
  check("14. Data status shows the archive that cannot be read, apart from the feed record, which still reads",
    archiveRow.startsWith("Version history cannot be verified for ") &&
    archiveRow.includes("(The local archive is not readable JSON). Its feed record reads") &&
    feeds14.state !== "cannot_verify" && feeds14.members["fed-monetary"]?.state !== "cannot_verify" &&
    feeds14.members["fed-monetary"].text.includes("Version history cannot be verified (The local archive is not "
      + "readable JSON)"), JSON.stringify({ archiveRow, state: feeds14.state, fed: feeds14.members["fed-monetary"] }));
  await open(`/events/inbox/${encodeURIComponent(statement)}#follow-up`);
  const numbered = await waitFor(`!!document.querySelector('${block} [data-version-note="unreadable"]')`, 15000);
  const note14 = numbered ? await text(`${block} [data-version-note="unreadable"]`) : "";
  check("14. the follow-up block says why its version has no number and what can still be verified",
    note14.startsWith("No version number: this source's local archive cannot be read (The local archive is not "
      + "readable JSON)") && note14.includes("What can be verified: the version on screen, by its content SHA-256") &&
    (await text(`${block} [data-version-on-screen] .desk-label`)) === "The version on screen", note14);
  const stray = join(ledger(rootA), "copied note.json");
  writeFileSync(stray, "{}");
  await openDesk();
  check("14. an inconsistent ledger is reported on the home and no follow-up is listed",
    (await text('[data-ledger="invalid"]')).includes("The saved follow-ups are inconsistent") &&
    (await count('li[data-waiting="thread"]')) === 0 && (await count("[data-family]")) === 7);
  before = records(rootA).length;
  await open(`/events/inbox/${encodeURIComponent(undated)}#follow-up`);
  const reported = await waitFor(`(document.querySelector('${block} [data-ledger="invalid"]')?.textContent ?? "")
    .includes("The saved follow-ups are inconsistent")`, 15000);
  const view = await json(`/api/events/inbox/${encodeURIComponent(undated)}/follow-up`);
  const direct = await pagePost(`/api/events/inbox/${encodeURIComponent(undated)}/notes`, "X-Second-Order-Follow-Up",
    { parent_note_id: null, origin: { item_id: undated, content_sha256: view.current.content_sha256 }, follows: null,
      text: `${MARK}a note while the ledger cannot be verified.`, question: null, expectation: null, check_by: null });
  check("14. saving is refused: the event page reports the ledger and offers no note form; the route refuses, nothing written",
    reported && !(await evaluate(`!!document.querySelector('${noteForm}')`)) && direct.status === 500 &&
    records(rootA).length === before && existsSync(stray), JSON.stringify(direct));
  await stopServer(serverC);

  // The contact: in no reply and in no record; the simulated publisher's log of what it received holds it only in the
  // User-Agent of the BLS requests, where it belongs.
  await Promise.all(reading);
  check("the contact's text is in no response body the page received", bodies.length > 50 &&
    bodies.every((body) => !body.includes(CONTACT)), `${bodies.length} bodies`);
  const holding = [rootA, rootB].flatMap(walk).filter((path) => statSync(path).size < 50_000_000 &&
    readFileSync(path).includes(CONTACT));
  const received = holding.every((path) => path.endsWith(join("simulated-feeds", "requests.jsonl")) &&
    feedRequests(dirname(dirname(path))).every((request) => !JSON.stringify({ ...request, user_agent: null }).includes(CONTACT)));
  check("the contact's text is in no file under the folders, but in the fake publisher's record of a User-Agent",
    holding.length === 1 && received, holding.join(", "));
  const outside = requests.filter(({ url }) => !url.startsWith("http://127.0.0.1:") && !url.startsWith("data:") &&
    url !== "about:blank");
  check("the page requested nothing outside the local servers", outside.length === 0, outside.map((r) => r.url).join(", "));
  ws.close();
} catch (error) {
  check("the Desk browser check ran to completion", false, error.stack ?? String(error));
} finally {
  for (const child of children) child.kill();
  await sleep(500);
  rmSync(root, { recursive: true, force: true, maxRetries: 10, retryDelay: 200 });
}

const failed = results.filter((ok) => !ok).length;
console.log(`\n${results.length - failed}/${results.length} passed`);
process.exit(failed === 0 ? 0 : 1);
