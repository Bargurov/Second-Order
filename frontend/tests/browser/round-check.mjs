// Browser check of the EIA weekly expectation trial's pages: the rounds in the Events home's My tracking, the round page
// (/events/watch/<round id>) and the "Your rounds on this series" line under the distillate tile of the Fuels weekly
// section, against tests/review_browser_server.py serving a new, empty folder with --fuels synthetic --trial-world
// (tests/round_world.py: an approved two-round trial file, full SYNTHETIC weekly snapshots and a test-only clock file the
// check rewrites to move the server's clock). No real figure, no data/ folder and no EIA request is involved; every
// text the check types is a marked test value. It walks round 1 before its window closes (open), saves a Hebrew
// expectation and a change through the page, round 2 postponed (an expectation refused after the first scheduled time;
// the page reads the round again, its state words change and every typed word stays, the expectation's apart and unsent
// until the owner moves them into the note: Review Focus 1), round 1 waiting and then after the figure is held (the
// expectation of record, "Saved before the scheduled time", "When saved", "Publication time not known"), its closing in
// the owner's words, the Fuels line (also with no weekly figures held, and its one sentence when the trial file cannot
// be read), and, on a second server, a week first held without a value and then with a number (A28), where an
// expectation is refused as changed evidence. A further server (--trial-world standing) holds an approved standing
// round file and checks round 3's My tracking line and page, with nothing saved. The call record (slice 2) adds: the
// panel of what is held above the expectation field and the history-file command; two tabs on a fresh "synthetic"
// world, where a refresh between loading and saving gets EVIDENCE_CHANGED with every typed word kept, then a save, then
// the other tab's STALE; a closing with words only while the figure is pending, then a verdict once it is held; Can't
// judge on EIA's null with the value listed after it; nothing to judge on a round with no expectation; and the "judged"
// world (part 1, the loaded-after mark, the three lanes with their scheduled and date-only tags, the panel above a note
// once the figure is held, marked when a refresh refuses the note, and a verdict of record). Across the loads: no crack
// or barrel figure on a round page, the round page asks for nothing but its own routes, only local requests, no page
// error, no sideways scroll at 375 px, buttons and verdict words at least 44 px high, and neither "today" nor a banned
// phrase. The page clock is pinned to the server's clock at each step. With SECOND_ORDER_SHOTS set, one PNG per board
// at 1280 and 375 px is saved into that folder.
import { spawn } from "node:child_process";
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { createServer } from "node:net";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const repo = resolve(dirname(fileURLToPath(import.meta.url)), "../../..");
const python = process.env.SECOND_ORDER_PYTHON ?? "python";
const shots = process.env.SECOND_ORDER_SHOTS ? resolve(process.env.SECOND_ORDER_SHOTS) : null;
const chromePath = [process.env.SECOND_ORDER_CHROME, "C:/Program Files/Google/Chrome/Application/chrome.exe",
  "C:/Program Files (x86)/Google/Chrome/Application/chrome.exe",
  "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "/usr/bin/google-chrome", "/usr/bin/chromium",
  "/usr/bin/chromium-browser"].find((path) => path && existsSync(path));
if (!chromePath) throw new Error("Chrome was not found; set SECOND_ORDER_CHROME to its executable.");
if (!existsSync(join(repo, "frontend/dist/index.html"))) throw new Error("Build the client first: npm run build");

const sleep = (ms) => new Promise((done) => setTimeout(done, ms));
const freePort = () => new Promise((done) => {
  const server = createServer().listen(0, "127.0.0.1", () => { const { port } = server.address(); server.close(() => done(port)); });
});
const q = (value) => JSON.stringify(value);
const root = mkdtempSync(join(tmpdir(), "second-order-round-check-"));
const profile = join(root, "chrome");
const children = [];
const results = [];
const check = (name, ok, detail = "") => {
  results.push(ok);
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}${detail && !ok ? `  (${detail})` : ""}`);
};
const lower = (value) => value.toLowerCase().replace(/\s+/g, " ");
// Affirmative recommendation and price-direction phrasings (fuels-weekly-check's list), plus the word "today".
const AFFIRMATIVE = [
  /\b(?:we|i) (?:recommend|suggest|advise)\b/, /(?<!not a )\brecommendation to (?:buy|sell|hold)\b/,
  /\b(?:should|must|time to|consider) (?:buy|sell)(?:ing)?\b/, /\b(?:buy|sell|hold) (?:signal|rating|now|call)\b/,
  /\bstrong (?:buy|sell)\b/, /\bgo (?:long|short)\b/, /\b(?:over|under)weight\b/, /\b(?:out|under)perform/,
  /\bprice target (?:of|is)\b/, /\btarget price\b/,
  /\bprices? (?:will|would|should|could|may|is likely to|are likely to|is expected to|are expected to) (?:rise|fall|climb|drop|increase|decrease|go up|go down)\b/,
  /\bprices? (?:rises?|rising|falls?|falling|climbs?|climbing|drops?|dropping|rall(?:y|ies)|surges?|slumps?|spikes?)\b/,
  /\b(?:higher|lower|rising|falling) (?:copper )?prices?\b/, /\b(?:upside|downside)\b/, /\b(?:bullish|bearish)\b/,
  /\b(?:upward|downward|price) pressure\b/,
  /\b(?:there is|there will be|faces?|facing) a (?:copper )?(?:shortage|deficit)\b/, /\bshortage of \d/,
  /\bwill (?:close|be built)\b/, /\bnot at risk of clos/,
  /\btoday\b/,
];
const affirmative = (text) => AFFIRMATIVE.filter((pattern) => pattern.test(lower(text))).map(String);

const ROUND_1 = "eia-weekly:WDISTUS1:2026-10-30";
const ROUND_2 = "eia-weekly:WDISTUS1:2026-11-06";
const path = (id) => `/events/watch/${encodeURIComponent(id)}`;
const HEBREW = "ערך בדיקה, לא דעתו של הבעלים: ירידה קטנה במלאי השבוע.";  // "Test value, not the owner's view: a small draw."
const TEST = "TEST VALUE, not the owner's view: ";
const AFTER_TIME = "The first scheduled time has passed; a note can still be saved, without an expectation.";
const COMMAND = "python -m second_order fuels refresh --weekly-only --series WDISTUS1 --history-file";
const EVIDENCE_CHANGED = "The weekly snapshots held here changed after this page was loaded (a refresh ran), so nothing "
  + "was saved: read what is held now, then save again. Your words are kept.";
const STALE = "The parent is not the latest record; reload to see it";
const FIGURE_NOW_HELD = "The figure for this week is held now, so this closing needs your verdict and nothing "
  + "was saved";
const FIRST_1 = "Wed 4 Nov 2026, 10:30 New York · 15:30 UTC · 17:30 Israel";
const MOVED_2 = "Thu 12 Nov 2026, 10:30 New York · 15:30 UTC · 17:30 Israel";
const WHEN_SAVED = "The week ending 30 Oct 2026 was not held here · 1 verified weekly snapshot checked, the newest "
  + "retrieved Wed 28 Oct 2026, 06:00 UTC · latest week held then: Fri 23 Oct 2026";

async function startServer(served, port, world) {
  mkdirSync(served, { recursive: true });
  const server = spawn(python, [join(repo, "tests/review_browser_server.py"), "--root", served, "--port", String(port),
    "--fuels", "synthetic", "--trial-world", world], { cwd: repo, stdio: ["ignore", "inherit", "inherit"] });
  children.push(server);
  for (let i = 0; i < 300; i++) {
    try { if ((await fetch(`http://127.0.0.1:${port}/api/fuels`)).ok) return server; } catch { /* starting */ }
    await sleep(200);
  }
  throw new Error("The review server did not start.");
}
/** A full SYNTHETIC weekly snapshot added to the served weekly folder while the server runs (tests/round_world.py). */
const snapshot = (served, retrieved, ...extra) => new Promise((done) => spawn(python,
  [join(repo, "tests/round_world.py"), join(served, "fuels-weekly"), "--retrieved", retrieved, ...extra],
  { cwd: repo, stdio: ["ignore", "ignore", "inherit"] }).on("close", done));
/** Move the server's clock: the test-only clock file of --trial-world. */
const setClock = (served, instant) => writeFileSync(join(served, "trial-clock.txt"), instant);
/** A cut of the lanes table: each row's key, lane, timing, tag and the value's text. */
const LANES = `[...document.querySelectorAll("[data-lanes] tbody tr")].map((tr) => ({ key: tr.dataset.time,
  lane: tr.dataset.lane, timing: tr.dataset.timing, tag: tr.querySelector("[data-tag-timing]")?.textContent ?? null,
  value: tr.querySelector("[data-time-value]")?.textContent ?? "" }))`;

try {
  check("the phrasing scan flags affirmative phrasings and the word today, and passes the lines that name what they deny",
    affirmative("The page puts them side by side and does not compare them. No price view.").length === 0 &&
    ["PRICES WILL RISE", "the upside case", "time to sell", "stocks today"].every((phrase) => affirmative(phrase).length > 0));

  const servedA = join(root, "served-a");
  const port = await freePort();
  const base = `http://127.0.0.1:${port}`;
  let server = await startServer(servedA, port, "synthetic");
  const fuelsView = await (await fetch(`${base}/api/fuels`)).json();
  const crackFigures = [fuelsView.barrel?.crack?.shown, fuelsView.barrel?.basket?.shown,
    fuelsView.barrel?.inputs?.brent?.shown].filter(Boolean);
  check("the SYNTHETIC fuels world has a computed barrel whose figures the round pages must not show",
    fuelsView.barrel?.state === "computed" && crackFigures.length === 3, JSON.stringify(crackFigures));

  const chrome = spawn(chromePath, ["--headless=new", "--remote-debugging-port=0", `--user-data-dir=${profile}`,
    "--no-first-run", "--disable-gpu", "about:blank"], { stdio: "ignore" });
  children.push(chrome);
  let socketUrl;
  let devtools = null;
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
  const requests = [];
  const errors = [];
  let send;
  ws.addEventListener("message", (event) => {
    const message = JSON.parse(event.data);
    if (message.id && pending.has(message.id)) {
      pending.get(message.id)(message);
      pending.delete(message.id);
    } else if (message.method === "Network.requestWillBeSent") {
      requests.push({ method: message.params.request.method, url: message.params.request.url });
    } else if (message.method === "Runtime.exceptionThrown") {
      const details = message.params.exceptionDetails;
      errors.push({ text: details.exception?.description ?? details.text, url: details.url ?? "" });
    } else if (message.method === "Log.entryAdded" && message.params.entry.level === "error") {
      errors.push({ text: message.params.entry.text, url: message.params.entry.url ?? "" });
    } else if (message.method === "Page.javascriptDialogOpening") {
      void send("Page.handleJavaScriptDialog", { accept: true });
    }
  });
  send = (method, params = {}) => new Promise((done, fail) => {
    const id = ++counter;
    pending.set(id, (message) => message.error ? fail(new Error(message.error.message)) : done(message.result));
    ws.send(JSON.stringify({ id, method, params }));
  });
  const evaluate = async (expression) =>
    (await send("Runtime.evaluate", { expression, returnByValue: true, awaitPromise: true })).result.value;
  const waitFor = async (expression, timeout = 30000) => {
    for (const start = Date.now(); Date.now() - start < timeout; await sleep(80)) {
      if (await evaluate(expression)) return true;
    }
    return false;
  };
  await send("Page.enable"); await send("Runtime.enable"); await send("Network.enable"); await send("Log.enable");
  await send("Emulation.setDeviceMetricsOverride", { width: 1280, height: 900, deviceScaleFactor: 1, mobile: false });

  /** The page clock: Date with no argument and Date.now() give `instant` on every later load. */
  let pinned = null;
  const pinSource = (instant) => `(() => {
      const fixed = ${Date.parse(instant)}; const RealDate = Date;
      class PinnedDate extends RealDate {
        constructor(...args) { if (args.length === 0) super(fixed); else super(...args); }
        static now() { return fixed; }
      }
      globalThis.Date = PinnedDate; })();`;
  const pinPage = async (instant) => {
    if (pinned !== null) await send("Page.removeScriptToEvaluateOnNewDocument", { identifier: pinned });
    pinned = (await send("Page.addScriptToEvaluateOnNewDocument", { source: pinSource(instant) })).identifier;
  };
  /** Pin both clocks to one instant: the server's (its clock file) and the page's. */
  const at = async (served, instant) => { setClock(served, instant); await pinPage(instant); };

  const texts = [];  // The round pages, My tracking and the Fuels line as loaded, for the banned-phrase scan.
  const text = (selector) => evaluate(`(document.querySelector(${q(selector)})?.textContent ?? "").replace(/\\s+/g, " ").trim()`);
  const all = (selector) => evaluate(`[...document.querySelectorAll(${q(selector)})].map((e) => e.textContent.replace(/\\s+/g, " ").trim())`);
  const navigate = async (target, ready) => {
    // An address with a fragment, opened from the same page, would only scroll: leave the page first so it loads anew.
    if (target.includes("#")) {
      await send("Page.navigate", { url: "about:blank" });
      await waitFor(`location.href === "about:blank"`);
    }
    await send("Page.navigate", { url: `${base}${target}` });
    const loaded = await waitFor(ready);
    await sleep(250);
    return loaded;
  };
  /** Load a round page: it has left its loading state when its article or its alert is there. */
  const loadRound = async (id) => {
    const before = requests.length;
    const ok = await navigate(path(id), `!!document.querySelector("article.rd-page") || !!document.querySelector(".state-panel")`);
    texts.push(await text("article.rd-page"));
    const asked = requests.slice(before).filter((r) => r.url.startsWith(`${base}/api/`)).map((r) => new URL(r.url).pathname);
    return ok && asked.includes(`/api/watch/rounds/${encodeURIComponent(id)}`)
      && !asked.some((p) => p.startsWith("/api/fuels") || p.startsWith("/api/desk"));
  };
  const loadHome = async () => {
    const ok = await navigate("/", `!!document.querySelector("#desk-tracking")`);
    texts.push(await text("#desk-tracking"));
    return ok;
  };
  const roundState = () => evaluate(`document.querySelector("article.rd-page")?.dataset.state ?? ""`);
  const time = (key) => evaluate(`(() => { const row = document.querySelector('[data-time="${key}"]');
    return row ? { label: row.querySelector("[data-time-label]")?.textContent ?? "",
      value: row.querySelector("[data-time-value]")?.textContent ?? "", tag: row.querySelector("[data-tag-timing]")?.textContent ?? null,
      note: row.querySelector(".rd-src")?.textContent ?? "" } : null; })()`);
  /** Choose a verdict word in the open close form, as a click does. */
  const choose = (word) => click(`[data-verdict-word="${word}"] input`);
  /** Type into a field as React hears it. */
  const type = (selector, value) => evaluate(`(() => { const e = document.querySelector(${q(selector)}); if (!e) return false;
    const setter = Object.getOwnPropertyDescriptor(Object.getPrototypeOf(e), "value").set; setter.call(e, ${q(value)});
    e.dispatchEvent(new Event("input", { bubbles: true })); return true; })()`);
  const value = (selector) => evaluate(`document.querySelector(${q(selector)})?.value ?? null`);
  const click = (selector) => evaluate(`(() => { const e = document.querySelector(${q(selector)}); if (!e || e.disabled) return false;
    e.click(); return true; })()`);
  const sideways = () => evaluate(`document.documentElement.scrollWidth - document.documentElement.clientWidth`);
  const SMALL_BUTTONS = `[...document.querySelectorAll("article.rd-page button, article.rd-page a.desk-button")]
    .filter((e) => e.getBoundingClientRect().height < 44).map((e) => e.textContent.trim() + " " + Math.round(e.getBoundingClientRect().height))`;
  const noCrack = async () => {
    const page = await text("article.rd-page");
    return crackFigures.every((figure) => !page.includes(figure)) && !page.includes("$/bbl") && !/\bbasket\b/i.test(page);
  };
  const phone = () => send("Emulation.setDeviceMetricsOverride", { width: 375, height: 812, deviceScaleFactor: 2, mobile: true });
  const wide = () => send("Emulation.setDeviceMetricsOverride", { width: 1280, height: 900, deviceScaleFactor: 1, mobile: false });
  /** One PNG per board at 1280 and 375 px when SECOND_ORDER_SHOTS is set: the whole page up to 4,200 px for a round
   * page, else the viewport scrolled to `selector`; each under a watchdog, never a pass or fail. */
  const capture = async (name, load, selector = null) => {
    if (!shots) return;
    mkdirSync(shots, { recursive: true });
    for (const [label, width, height, mobile, scale] of [["1280", 1280, 900, false, 1], ["375", 375, 812, true, 2]]) {
      try {
        await send("Emulation.setDeviceMetricsOverride", { width, height, deviceScaleFactor: scale, mobile });
        await load();
        let tall = height;
        if (selector === null) {
          tall = Math.min(4200, await evaluate(`document.documentElement.scrollHeight`));
          await send("Emulation.setDeviceMetricsOverride", { width, height: tall, deviceScaleFactor: scale, mobile });
          await sleep(300);
        } else {
          // Scrolled so the target sits below a sticky section bar, which would otherwise cover its top.
          await evaluate(`window.scrollTo(0, Math.max(0, (document.querySelector(${q(selector)}) ?? document.body)
            .getBoundingClientRect().top + scrollY - 120)); true`);
          await sleep(400);
        }
        const shot = await Promise.race([send("Page.captureScreenshot", { format: "png" }),
          sleep(20000).then(() => { throw new Error("screenshot watchdog"); })]);
        const file = join(shots, `round-${name}-${label}.png`);
        writeFileSync(file, Buffer.from(shot.data, "base64"));
        console.log(`NOTE  screenshot ${file}`);
      } catch (error) { console.log(`NOTE  no screenshot for ${name} at ${label}: ${error.message}`); }
    }
    await wide();
  };
  /** At 375 px: the page does not scroll sideways and every button is at least 44 px high. */
  const narrow = async (name, load, buttons = true) => {
    await phone();
    await load();
    const over = await sideways();
    const small = buttons ? await evaluate(SMALL_BUTTONS) : [];
    check(`${name} at 375 px: no sideways scroll${buttons ? ", buttons at least 44 px high" : ""}`,
      over <= 0 && small.length === 0, `${over} px; ${small.join(" | ")}`);
    await wide();
  };
  /** A second tab of this browser over its own DevTools socket (as desk-check's), its clock pinned to `instant`: it
   * opens a page and reads, types and clicks there as the first tab's helpers do. */
  const openTab = async (instant) => {
    const opened = await (await fetch(`http://127.0.0.1:${devtools}/json/new?about:blank`, { method: "PUT" })).json();
    const socket = new WebSocket(opened.webSocketDebuggerUrl);
    await new Promise((done) => socket.addEventListener("open", done, { once: true }));
    let id = 0;
    const waiting = new Map();
    socket.addEventListener("message", (event) => {
      const message = JSON.parse(event.data);
      if (message.id && waiting.has(message.id)) {
        waiting.get(message.id)(message);
        waiting.delete(message.id);
      } else if (message.method === "Page.javascriptDialogOpening") {
        void tabSend("Page.handleJavaScriptDialog", { accept: true });
      }
    });
    const tabSend = (method, params = {}) => new Promise((done, fail) => {
      const one = ++id;
      waiting.set(one, (message) => message.error ? fail(new Error(message.error.message)) : done(message.result));
      socket.send(JSON.stringify({ id: one, method, params }));
    });
    const tabEvaluate = async (expression) =>
      (await tabSend("Runtime.evaluate", { expression, returnByValue: true, awaitPromise: true })).result.value;
    const tabWaitFor = async (expression, timeout = 30000) => {
      for (const start = Date.now(); Date.now() - start < timeout; await sleep(80)) {
        if (await tabEvaluate(expression)) return true;
      }
      return false;
    };
    await tabSend("Page.enable");
    await tabSend("Runtime.enable");
    await tabSend("Emulation.setDeviceMetricsOverride", { width: 1280, height: 900, deviceScaleFactor: 1, mobile: false });
    await tabSend("Page.addScriptToEvaluateOnNewDocument", { source: pinSource(instant) });
    return {
      go: async (target) => {
        await tabSend("Page.navigate", { url: `${base}${target}` });
        const ok = await tabWaitFor(`!!document.querySelector("article.rd-page")`);
        await sleep(250);
        return ok;
      },
      waitFor: tabWaitFor,
      text: (selector) => tabEvaluate(`(document.querySelector(${q(selector)})?.textContent ?? "").replace(/\\s+/g, " ").trim()`),
      value: (selector) => tabEvaluate(`document.querySelector(${q(selector)})?.value ?? null`),
      type: (selector, value) => tabEvaluate(`(() => { const e = document.querySelector(${q(selector)}); if (!e) return false;
        const setter = Object.getOwnPropertyDescriptor(Object.getPrototypeOf(e), "value").set; setter.call(e, ${q(value)});
        e.dispatchEvent(new Event("input", { bubbles: true })); return true; })()`),
      click: (selector) => tabEvaluate(`(() => { const e = document.querySelector(${q(selector)}); if (!e || e.disabled)
        return false; e.click(); return true; })()`),
      close: async () => {
        socket.close();
        await fetch(`http://127.0.0.1:${devtools}/json/close/${opened.id}`).catch(() => {});
      },
    };
  };
  /** Leave the page, stop the server and start another on the same port over a new folder and world. */
  const restart = async (folder, world) => {
    // Leave the page first, so no late asset request of it meets the closed port while the servers change.
    await send("Page.navigate", { url: "about:blank" });
    await waitFor(`location.href === "about:blank"`);
    server.kill();
    await sleep(1500);  // the port is let go
    const served = join(root, folder);
    server = await startServer(served, port, world);
    return served;
  };

  // ---- Phase A: 3 Nov 2026, 21:10 UTC. Both rounds open; round 1's window closes 4 Nov 15:30 UTC.
  await at(servedA, "2026-11-03T21:10:00Z");
  check("the Events home loads", await loadHome());
  const rows = await evaluate(`[...document.querySelectorAll('#desk-tracking [data-track="round"]')].map((li) => ({
    key: li.dataset.trackKey, state: li.dataset.roundState, text: li.textContent.replace(/\\s+/g, " ").trim(),
    href: li.querySelector("a")?.getAttribute("href") ?? "" }))`);
  check("My tracking lists both rounds with their state, first scheduled time (New York, UTC, Israel) and page",
    rows.length === 2 && rows.every((row) => row.state === "open" && row.text.includes("Expectation not recorded")) &&
    rows[0].text.includes(`First scheduled ${FIRST_1}`) && rows[0].text.includes("EIA weekly: distillate stocks, week ending Fri 30 Oct") &&
    rows[0].href === path(ROUND_1) && rows[1].href === path(ROUND_2), JSON.stringify(rows).slice(0, 600));
  const order = await evaluate(`(() => { const a = document.querySelector('#desk-tracking [data-track="round"]');
    const later = document.querySelector('#desk-tracking [data-track="due"], #desk-tracking [data-track="changed"], #desk-tracking .desk-track-empty');
    return !!a && (!later || !!(a.compareDocumentPosition(later) & Node.DOCUMENT_POSITION_FOLLOWING)); })()`);
  check("the rounds come before the due rows, and no round line carries a due word",
    order && rows.every((row) => !/\b(Overdue|Due ·|Later ·|Undated)\b/.test(row.text)));
  await capture("1-home-tracking", loadHome, "#desk-tracking");
  await narrow("the Events home with the rounds", loadHome, false);

  check("round 1's page loads and asks for its own round, never for the fuels view or the desk", await loadRound(ROUND_1));
  const openState = { state: await roundState(), tag: await text(".rd-tag"), line: await text("[data-state-line]") };
  check("round 1 before: Open, \"Expectation not recorded · the window closes ...\", with the page clock's countdown",
    openState.state === "open" && openState.tag === "Open" &&
    openState.line === "Expectation not recorded · the window closes Wed 4 Nov 2026, 15:30 UTC (scheduled), in 18 h 20 min",
    JSON.stringify(openState));
  const before = { first: await time("first-scheduled"), publication: await time("publication"), week: await time("week-ending"),
    held: await time("first-held"), saved: await time("saved") };
  check("round 1 before: the times kept apart, each under its own label, computed from the instant",
    before.first?.value === FIRST_1 && before.first.tag === "Scheduled" &&
    before.first.note.startsWith("the window closes here · from the trial file") &&
    before.publication?.value === "Publication time not known" && before.week?.value === "Fri 30 Oct 2026" &&
    before.held?.label === "First held" && before.held.value === "This week is not held here" &&
    before.held.note === "checked in 1 verified weekly snapshot, the newest retrieved Wed 28 Oct 2026, 06:00 UTC" &&
    before.saved?.value === "No expectation yet", JSON.stringify(before));
  check("round 1 before: the panel of what is held sits above the expectation field, then the form, the window sentence "
    + "and the link to Fuels' weekly section",
    (await text("[data-before-entry]")).includes("Last week held: Fri 23 Oct 2026") &&
    await evaluate(`!!(document.querySelector("[data-before-entry]")?.compareDocumentPosition(
      document.querySelector('[data-field="expectation"]')) & Node.DOCUMENT_POSITION_FOLLOWING)`) &&
    await evaluate(`!!document.querySelector('[data-field="expectation"]') && !!document.querySelector('[data-field="text"]')`) &&
    (await text("[data-window]")).includes("A postponement does not reopen it") &&
    await evaluate(`document.querySelector("[data-fuels-link]")?.getAttribute("href")`) === "/fuels#weekly");
  check("the round page recommends the history-file refresh, and the state line says its time is scheduled",
    (await text("[data-refresh-command]")) === COMMAND && (await text("[data-state-line]")).includes("(scheduled)"),
    await text("[data-refresh-command]"));
  check("a page of test figures says so", (await text("[data-synthetic]")).includes("Synthetic figures"));
  check("round 1 before shows no crack or barrel figure", await noCrack());
  await capture("2-before", () => loadRound(ROUND_1));
  await narrow("round 1 before", () => loadRound(ROUND_1));

  // A Hebrew expectation and a note, saved through the page.
  await loadRound(ROUND_1);
  await type('[data-field="expectation"]', HEBREW);
  await type('[data-field="text"]', `${TEST}what the expectation rests on.`);
  check("the save button names the expectation", (await text("[data-save]")) === "Save the expectation and the note");
  await click("[data-save]");
  check("the expectation is saved and the round reads Expectation recorded",
    await waitFor(`document.querySelector("article.rd-page")?.dataset.state === "expectation_recorded"
      && !!document.querySelector("[data-expectation-of-record]")`));
  const mine = await evaluate(`(() => { const q = document.querySelector("[data-expectation]");
    return { words: q?.textContent ?? "", dir: q?.getAttribute("dir") ?? "", direction: q ? getComputedStyle(q).direction : "",
      badge: document.querySelector("[data-saved-before]")?.textContent ?? "",
      lead: document.querySelector("[data-lead]")?.textContent.replace(/\\s+/g, " ").trim() ?? "",
      when: document.querySelector("[data-when-saved]")?.textContent ?? "",
      fields: [...document.querySelectorAll("[data-field]")].map((e) => e.value).join("") }; })()`);
  check("the Hebrew expectation is shown right to left (dir=auto), with \"Saved before the scheduled time\", its lead "
    + "time and \"When saved\" (A16, A27)",
    mine.words === HEBREW && mine.dir === "auto" && mine.direction === "rtl" && mine.badge === "Saved before the scheduled time" &&
    /^18 h (19|20) min before the first scheduled time, Wed 4 Nov 2026, 15:30 UTC \(scheduled\)$/.test(mine.lead) &&
    mine.when === WHEN_SAVED &&
    mine.fields === "", JSON.stringify(mine));
  check("every owner text on the page is dir=auto",
    await evaluate(`[...document.querySelectorAll("article.rd-page .desk-own, article.rd-page textarea")].every((e) => e.getAttribute("dir") === "auto")`));
  await type('[data-field="expectation"]', `${TEST}a larger draw than first written.`);
  await type('[data-field="text"]', `${TEST}a change before the scheduled time.`);
  await click("[data-save]");
  check("a second expectation before the close is listed apart as a change; the first stays the expectation of record",
    await waitFor(`!!document.querySelector("[data-later]")`) &&
    /^Changed before the scheduled time, at Tue 3 Nov 2026, 21:1\d UTC/.test(await text("[data-later]")) &&
    (await text("[data-expectation]")) === HEBREW);

  check("round 2's page loads", await loadRound(ROUND_2));
  await type('[data-field="expectation"]', `${TEST}a build this week.`);
  await type('[data-field="text"]', `${TEST}round 2's expectation.`);
  await click("[data-save]");
  check("round 2's expectation is saved", await waitFor(`!!document.querySelector("[data-expectation-of-record]")`));

  // ---- Phase B: 11 Nov 2026, 15:29 UTC. EIA moved round 2 to Thursday; its window still closes at the first time.
  const trialFile = join(servedA, "expectation-trial.json");
  const trial = JSON.parse(readFileSync(trialFile, "utf8"));
  trial.rounds[1].moves.push({ to: "2026-11-12T10:30:00-05:00", reason: "SYNTHETIC: the federal holiday on Wednesday",
    recorded_on: "2026-11-09" });
  writeFileSync(trialFile, `${JSON.stringify(trial, null, 1)}\n`);
  await at(servedA, "2026-11-11T15:29:00Z");
  await loadRound(ROUND_1);
  const waiting = { state: await roundState(), line: await text("[data-state-line]"), command: await text(".rd-command pre"),
    copy: await text(".rd-command button"), first: await time("first-scheduled") };
  check("round 1 after its expected time with no snapshot holding the week: Waiting for the figure, the refresh command "
    + "and its copy button; the window closed here",
    waiting.state === "waiting" && waiting.line === "Not held yet. Run the refresh command:" && waiting.command === COMMAND &&
    waiting.copy === "Copy command" && waiting.first?.note.startsWith("the window closed here"), JSON.stringify(waiting));

  await loadRound(ROUND_2);
  const moved = { state: await roundState(), tags: await all(".rd-tag"), first: await time("first-scheduled"),
    move: await time("moved-0") };
  check("round 2 before its close, postponed: the first time closes the window, the moved time is when the figure is expected",
    moved.state === "expectation_recorded" && moved.tags.join("|") === "Expectation recorded|Postponed" &&
    moved.first?.note.startsWith("the window closes here") && moved.move?.label === "Moved to" &&
    moved.move.value === MOVED_2 && moved.move.note.endsWith("the figure is expected after this"), JSON.stringify(moved));
  // Review Focus 1: the page was opened before the close; the server's clock passes it before the owner submits.
  const typedExpectation = `${TEST}a change typed before the close and sent after it.`;
  const typedNote = `${TEST}a note typed before the close.`;
  await type('[data-field="expectation"]', typedExpectation);
  await type('[data-field="text"]', typedNote);
  setClock(servedA, "2026-11-11T15:31:00Z");
  await click("[data-save]");
  check("an expectation sent after the first scheduled time is refused with the first sentence (Review Focus 1)",
    await waitFor(`document.querySelector("[data-note-message]")?.textContent === ${q(AFTER_TIME)}`),
    await text("[data-note-message]"));
  // The page reads the round again after the refusal: its state words change, and every typed word stays on screen.
  check("after the refusal the round is read again: the state words change from the open window to the postponed one",
    await waitFor(`document.querySelector("article.rd-page")?.dataset.state === "postponed"`) &&
    (await text(".rd-tag")) === "Postponed" &&
    (await text("[data-state-line]")).startsWith("The window closed at the first scheduled time · the figure is expected "
      + "after Thu 12 Nov 2026, 15:30 UTC (scheduled)") && (await text("[data-note-message]")) === AFTER_TIME,
    JSON.stringify({ state: await roundState(), line: await text("[data-state-line]") }));
  const kept = { note: await value('[data-field="text"]'), field: await evaluate(`!!document.querySelector('[data-field="expectation"]')`),
    words: await text("[data-kept-words]"), dir: await evaluate(`document.querySelector("[data-kept-words]")?.getAttribute("dir") ?? ""`),
    save: await text("[data-save]"), title: await text("#rd-form-title") };
  check("the typed words remain: the note in its field, the expectation shown apart (dir=auto), no longer a field and "
    + "not sent with the note",
    kept.note === typedNote && !kept.field && kept.words === typedExpectation && kept.dir === "auto" &&
    kept.save === "Save the note" && kept.title === "Add a note", JSON.stringify(kept));
  await click("[data-move-kept]");
  check("the owner moves the kept words into the note with the labelled button",
    await value('[data-field="text"]') === `${typedNote}\n${typedExpectation}` &&
    !(await evaluate(`!!document.querySelector("[data-kept-words]")`)));
  const notesBefore = (await all('[data-record-kind="note"]')).length;
  await click("[data-save]");
  check("the note saves, holding the moved words and no expectation; the round reads Postponed",
    await waitFor(`document.querySelectorAll('[data-record-kind="note"]').length === ${notesBefore + 1}`) &&
    await roundState() === "postponed" &&
    (await all("[data-record-line]")).at(-1)?.endsWith("after the first scheduled time · no expectation") &&
    (await all("[data-note-text]")).at(-1) === `${typedNote} ${typedExpectation}`);
  await pinPage("2026-11-11T15:31:00Z");
  await loadRound(ROUND_2);
  const postponed = { line: await text("[data-state-line]"), first: await time("first-scheduled"), move: await time("moved-0"),
    records: await all("[data-record-line]"), form: await text("#rd-form-title"),
    field: await evaluate(`!!document.querySelector('[data-field="expectation"]')`) };
  check("round 2 postponed: the first time \"the window closed here\", the moved time \"the figure is expected after this\", "
    + "the note after it saved with no expectation, and no expectation field",
    postponed.line === "The window closed at the first scheduled time · the figure is expected after Thu 12 Nov 2026, "
      + "15:30 UTC (scheduled), in 23 h 59 min" && postponed.first?.note.startsWith("the window closed here") &&
    postponed.move?.note.endsWith("the figure is expected after this") &&
    /^Note saved Wed 11 Nov 2026, 15:3\d UTC · after the first scheduled time · no expectation$/.test(postponed.records.at(-1) ?? "") &&
    postponed.form === "Add a note" && !postponed.field, JSON.stringify(postponed));
  check("round 2 postponed shows no crack or barrel figure", await noCrack());
  await capture("4-postponed", () => loadRound(ROUND_2));
  await narrow("round 2 postponed", () => loadRound(ROUND_2));

  // ---- Phase C: 18 Nov 2026, 06:30 UTC, after the operator's refresh at 05:56 UTC held both weeks.
  check("the round world writes the snapshot of 18 Nov 05:56 UTC",
    await snapshot(servedA, "2026-11-18T05:56:00+00:00") === 0);
  await at(servedA, "2026-11-18T06:30:00Z");
  await loadRound(ROUND_1);
  const after = { state: await roundState(), line: await text("[data-state-line]"), value: await text(".rd-value"),
    change: await text("[data-change]"), range: await text("[data-range]"), held: await time("first-held"),
    publication: await time("publication"), saved: await time("saved"), words: await text("[data-expectation]"),
    badge: await text("[data-saved-before]"), when: await text("[data-when-saved]"), side: await text("[data-side-by-side]") };
  check("round 1 after: Figure held, the figure with its change and five-year range",
    after.state === "figure_held" && after.line === "Figure held. Close the round in your own words when you are ready." &&
    /^[\d,]+ thousand barrels$/.test(after.value) && /^A (build|draw) of [\d,]+ from [\d,]+ on Fri 23 Oct 2026$/.test(after.change) &&
    /^Five-year range for this week: [\d,]+ to [\d,]+ · (below|within|above) the range$/.test(after.range), JSON.stringify(after));
  check("round 1 after: the expectation of record under \"Saved before the scheduled time\", \"When saved\", "
    + "\"Publication time not known\", first held with its time, side by side and not compared (A16)",
    after.words === HEBREW && after.badge === "Saved before the scheduled time" && after.when === WHEN_SAVED &&
    after.publication?.value === "Publication time not known" && after.held?.label === "First held" &&
    after.held.value === "Wed 18 Nov 2026, 05:56 UTC" && after.held.tag === null &&
    after.held.note === "possession, not publication · by your refresh, 13 d 14 h 26 min after the scheduled time" &&
    /^Tue 3 Nov 2026, 21:1\d UTC$/.test(after.saved?.value ?? "") &&
    after.side === "The page puts them side by side and does not compare them. Your closing words do.", JSON.stringify(after));
  check("round 1 after shows no crack or barrel figure", await noCrack());
  const smallWide = await evaluate(SMALL_BUTTONS);
  check("round 1 after at 1280 px: buttons at least 44 px high", smallWide.length === 0, smallWide.join(" | "));
  await capture("3-after", () => loadRound(ROUND_1));
  await narrow("round 1 after", () => loadRound(ROUND_1));

  await loadRound(ROUND_1);
  await click("[data-close]");
  check("with an expectation and a figure, the close form offers the four verdict words, and Close stays off until one "
    + "is chosen",
    (await all("[data-verdict-word]")).join("|") === "Held|Didn't hold|Partly|Can't judge" &&
    (await type('[data-field="closing"]', `${TEST}the round is done.`)) &&
    await evaluate(`document.querySelector('[data-close-form] button[type="submit"]')?.disabled === true`));
  await choose("held");
  await click('[data-close-form] button[type="submit"]');
  check("the confirmation names the verdict", (await text(".desk-confirm p")) === "Close this round with the verdict "
    + "“Held” and these words?", await text(".desk-confirm p"));
  await click("[data-confirm-close]");
  check("round 1 is closed through the page, in the owner's words, with its verdict of record",
    await waitFor(`document.querySelector("article.rd-page")?.dataset.state === "closed"`) &&
    (await text("[data-state-line]")).startsWith("Closed Wed 18 Nov 2026, 06:3") &&
    (await text(".rd-head [data-closing-words]")) === `${TEST}the round is done.` &&
    await evaluate(`document.querySelector(".rd-head [data-closing-words]")?.getAttribute("dir") === "auto"`) &&
    (await text("[data-verdict-of-record] h2")) === "Your verdict of record: Held");

  const loadFuels = async () => {
    const ok = await navigate("/fuels#weekly", `!!document.querySelector('#weekly [data-rounds]')`);
    texts.push(await text("#weekly [data-rounds]"));
    return ok;
  };
  check("the Fuels page loads with the rounds line", await loadFuels());
  const line = await evaluate(`(() => { const box = document.querySelector('#weekly [data-rounds]');
    return { inTile: box?.closest("li.fw-tile")?.dataset.tile ?? "", count: document.querySelectorAll("#weekly [data-rounds]").length,
      head: box?.querySelector(".fw-rounds-head")?.textContent ?? "",
      items: [...(box?.querySelectorAll("li") ?? [])].map((li) => ({ state: li.dataset.roundState,
        text: li.textContent.replace(/\\s+/g, " ").trim(), href: li.querySelector("a")?.getAttribute("href") ?? "" })) }; })()`);
  check("\"Your rounds on this series\" sits under the distillate figure only, each round with its state and a link to its page",
    line.inTile === "distillate_stocks" && line.count === 1 && line.head === "Your rounds on this series" &&
    line.items.length === 2 && line.items[0].state === "closed" && line.items[0].text.startsWith("Round 1 · week ending 30 Oct 2026 · Closed") &&
    line.items[0].href === path(ROUND_1) && line.items[1].state === "figure_held" &&
    line.items[1].text.includes("Figure held · postponed") && line.items[1].href === path(ROUND_2), JSON.stringify(line));
  check("the round's link to Fuels lands on the weekly section",
    await evaluate(`Math.abs(document.querySelector("#weekly").getBoundingClientRect().top) < 120`));
  await capture("6-fuels-line", loadFuels, '#weekly li[data-tile="distillate_stocks"]');
  await narrow("the Fuels weekly section with the rounds line", loadFuels, false);

  // No weekly figures held: no tile renders, and the rounds line stays in the weekly section (spec 5.3); then a trial
  // file that cannot be read gives the line its one sentence, and the rest of the page renders.
  rmSync(join(servedA, "fuels-weekly"), { recursive: true, force: true });
  const loadBare = async () => {
    const ok = await navigate("/fuels#weekly", `!!document.querySelector("#weekly[data-snapshot]")
      && !!document.querySelector("#weekly [data-rounds]")`);
    texts.push(await text("#weekly [data-rounds]"));
    return ok;
  };
  check("the Fuels page loads with no weekly figures held", await loadBare());
  const bare = await evaluate(`(() => { const s = document.querySelector("#weekly");
    return { state: s?.dataset.snapshot ?? "", tiles: s?.querySelectorAll("li.fw-tile").length ?? -1,
      rounds: [...(s?.querySelectorAll("[data-rounds] li") ?? [])].map((li) => li.dataset.round) }; })()`);
  check("with no weekly figures held, no tile renders and the rounds line still lists both rounds in the weekly section",
    bare.state === "missing" && bare.tiles === 0 && bare.rounds.join() === [ROUND_1, ROUND_2].join(), JSON.stringify(bare));
  writeFileSync(trialFile, "not json, a trial file that cannot be read");
  await loadBare();
  const sentence = await text("#weekly [data-rounds-problem]");
  check("a trial file that cannot be read gives the rounds line its one sentence, and the price sections still render",
    sentence.startsWith("The trial file cannot be read") &&
    await evaluate(`!!document.querySelector("#prices .fu-tile") && !!document.querySelector(".fu-barrel-card svg")`),
    sentence);

  // ---- Phase D: a week first held without a value, then with a number (A28), on a second server.
  // Leave the page first, so no late asset request of it meets the closed port while the servers change.
  await send("Page.navigate", { url: "about:blank" });
  await waitFor(`location.href === "about:blank"`);
  server.kill();
  await sleep(1500);  // the port is let go
  const servedD = join(root, "served-d");
  server = await startServer(servedD, port, "null-then-number");
  await at(servedD, "2026-11-04T08:30:00Z");
  await loadRound(ROUND_1);
  check("the A28 world: round 1 holds an expectation saved before the null was held",
    await roundState() === "expectation_recorded" && !!(await text("[data-saved-before]")));
  const typedChange = `${TEST}a change sent after the null was held.`;
  const noteD = `${TEST}a note after the week was held.`;
  await type('[data-field="expectation"]', typedChange);
  await type('[data-field="text"]', noteD);
  check("the round world writes a snapshot of 4 Nov 09:00 UTC holding the week without a value",
    await snapshot(servedD, "2026-11-04T09:00:00+00:00", "--null-week", "2026-10-30") === 0);
  setClock(servedD, "2026-11-04T10:00:00Z");
  await click("[data-save]");
  // The snapshot is new evidence: the save is refused before the expectation's own rules, and nothing is written.
  check("an expectation sent once a snapshot holds the week (with a null), before the close, is refused as changed "
    + "evidence; the round is read again (Already held), the panel is marked, and the words stay, the expectation's apart",
    await waitFor(`document.querySelector("[data-note-message]")?.textContent === ${q(EVIDENCE_CHANGED)}`) &&
    await waitFor(`document.querySelector("article.rd-page")?.dataset.state === "already_held"`) &&
    await waitFor(`!!document.querySelector("[data-before-entry][data-evidence-changed]")`) &&
    (await text("[data-kept-words]")) === typedChange && await value('[data-field="text"]') === noteD &&
    !(await evaluate(`!!document.querySelector('[data-field="expectation"]')`)), await text("[data-note-message]"));
  const notesD = (await all('[data-record-kind="note"]')).length;
  await click("[data-save]");
  check("the note saves without the expectation, which is never sent and stays apart; the round reads Already held",
    await waitFor(`document.querySelectorAll('[data-record-kind="note"]').length === ${notesD + 1}`) &&
    (await all("[data-record-line]")).at(-1)?.endsWith("· no expectation") &&
    (await text("[data-kept-words]")) === typedChange && await value('[data-field="text"]') === "" &&
    (await text("[data-state-line]")) === "Held before the scheduled time: check the time in the trial file");
  // The owner moves the unsent words into the note and clears it, so nothing typed is left when the page is left.
  await click("[data-move-kept]");
  check("the kept words move into the empty note field", await value('[data-field="text"]') === typedChange &&
    !(await evaluate(`!!document.querySelector("[data-kept-words]")`)));
  await type('[data-field="text"]', "");
  await at(servedD, "2026-11-06T12:00:00Z");
  await loadRound(ROUND_1);
  check("after the close, only a null held: No value, with the time the null was first held",
    await roundState() === "no_value" && (await text("[data-state-line]")) ===
      "EIA gave no value for the week ending 30 October 2026. First held without a value Wed 4 Nov 2026, 09:00 UTC.");
  await click("[data-close]");
  check("at EIA's null the close form offers Can't judge only, with the hint",
    (await all("[data-verdict-word]")).join("|") === "Can't judge" &&
    (await text("[data-verdict-hint]")).startsWith("EIA published no value for this week, so the only verdict is Can't judge"));
  await type('[data-field="closing"]', `${TEST}EIA gave no figure.`);
  await choose("cant_judge");
  await click('[data-close-form] button[type="submit"]');
  await click("[data-confirm-close]");
  check("closing on the null gives the verdict of record Can't judge, judged against EIA's published no value",
    await waitFor(`document.querySelector("article.rd-page")?.dataset.state === "closed"`) &&
    (await text("[data-verdict-of-record] h2")) === "Your verdict of record: Can't judge" &&
    (await text("[data-verdict-basis]")).startsWith("Judged against EIA's published “no value”, from the snapshot "
      + "retrieved Wed 4 Nov 2026, 09:00 UTC"), await text("[data-verdict-of-record]"));
  check("the round world writes the snapshot of 12 Nov 06:00 UTC with the number",
    await snapshot(servedD, "2026-11-12T06:00:00+00:00") === 0);
  await at(servedD, "2026-11-18T12:00:00Z");
  await loadRound(ROUND_1);
  const numbered = { state: await roundState(), held: await time("first-held"), value: await time("first-value"),
    badge: await text("[data-saved-before]"), flagged: await evaluate(`!!document.querySelector("[data-held-before]")`),
    snapshot: await text("[data-snapshot-shown]") };
  check("a number held later: Figure held, the first value held with its time, and \"First held without a value\" kept "
    + "with the null's time; the expectation saved before the null stays \"Saved before the scheduled time\" (A28)",
    numbered.state === "closed" && numbered.held?.label === "First held without a value" &&
    numbered.held.value === "Wed 4 Nov 2026, 09:00 UTC" && numbered.value?.label === "First value held" &&
    numbered.value.value === "Thu 12 Nov 2026, 06:00 UTC" && numbered.badge === "Saved before the scheduled time" &&
    !numbered.flagged && numbered.snapshot === "Snapshot shown: retrieved Thu 12 Nov 2026, 06:00 UTC", JSON.stringify(numbered));
  check("the A28 round shows no crack or barrel figure", await noCrack());
  await capture("5-null-then-number", () => loadRound(ROUND_1));
  await narrow("the A28 round", () => loadRound(ROUND_1));
  await loadRound(ROUND_1);
  check("the value held after the Can't judge is listed under the verdict, which stays as saved",
    /^Held after your verdict: a value of [\d,]+, /.test(await text("[data-revision-after]")) &&
    (await text("[data-revision-after]")).endsWith(", from the snapshot retrieved Thu 12 Nov 2026, 06:00 UTC. Your "
      + "verdict stays as saved.") && (await text("[data-verdict-of-record] h2")) === "Your verdict of record: Can't judge",
    await text("[data-revision-after]"));

  // ---- Phase E: round 1 read from EIA's history file (--history-file) after its window closed, with no expectation,
  // on a third server: a history file retrieved 5 Nov 09:00 UTC holding the weeks to 30 Oct, released 4 Nov.
  await send("Page.navigate", { url: "about:blank" });
  await waitFor(`location.href === "about:blank"`);
  server.kill();
  await sleep(1500);  // the port is let go
  const servedE = join(root, "served-e");
  server = await startServer(servedE, port, "history-file");
  await at(servedE, "2026-11-05T12:00:00Z");
  await loadRound(ROUND_1);
  const fromFile = { state: await roundState(), source: await text("[data-source-file]"),
    href: await evaluate(`document.querySelector("[data-source-file] a")?.getAttribute("href") ?? ""`),
    publication: await time("publication"), held: await time("first-held"), saved: await time("saved") };
  check("round 1 read from EIA's history file: Figure held, the file named with its signature and the server's time, "
    + "its stated release as the publication, no expectation recorded",
    fromFile.state === "figure_held" && fromFile.source.startsWith("From EIA's history file for WDISTUS1 (WDISTUS1w.xls), "
      + "released Wed 4 Nov 2026 (date only) · SHA-256 ")
    && fromFile.source.endsWith(" · Last-Modified from EIA's server (a file time, not a stated publication): Wed, 04 Nov "
      + "2026 15:39:05 GMT")
    && fromFile.href === "https://www.eia.gov/dnav/pet/hist_xls/WDISTUS1w.xls"
    && fromFile.publication?.value === "Wed 4 Nov 2026 (date only)" && fromFile.publication.tag === "Date only"
    && !!fromFile.held?.note.includes(" · from EIA's history file")
    && fromFile.saved?.value === "Not recorded", JSON.stringify(fromFile));
  check("the history-file round shows no crack or barrel figure", await noCrack());
  await loadRound(ROUND_1);
  await type('[data-field="text"]', `${TEST}a note on a round with no expectation.`);
  await click("[data-save]");
  check("a note saves on the round with no expectation, which offers the close",
    await waitFor(`!!document.querySelector("[data-close]")`));
  await click("[data-close]");
  check("a round with no expectation offers no verdict word: nothing to judge",
    !(await evaluate(`!!document.querySelector("[data-verdict-word]")`)) &&
    (await text("[data-no-verdict]")).startsWith("Nothing to judge: no expectation was recorded for this round"),
    await text("[data-close-form]"));
  await type('[data-field="closing"]', `${TEST}closed with nothing to judge.`);
  await click('[data-close-form] button[type="submit"]');
  await click("[data-confirm-close]");
  check("it closes with words only, listed as nothing to judge, and no verdict of record",
    await waitFor(`document.querySelector("article.rd-page")?.dataset.state === "closed"`) &&
    (await text("[data-closing-line][data-text-only]")) === "Closed with your words only: no expectation was recorded "
      + "for this round, so there was nothing to judge." &&
    !(await evaluate(`!!document.querySelector("[data-verdict-of-record]")`)), await text("[data-closing-line]"));
  await capture("6-history-file", () => loadRound(ROUND_1));
  await narrow("the history-file round", () => loadRound(ROUND_1));

  // ---- Phase F: the standing weekly round (--trial-world standing): the approved standing round file from the week
  // ending 13 Nov 2026 (round 3), the clock at 12 Nov 12:00 UTC. Nothing is saved on this server.
  await send("Page.navigate", { url: "about:blank" });
  await waitFor(`location.href === "about:blank"`);
  server.kill();
  await sleep(1500);  // the port is let go
  const servedF = join(root, "served-f");
  server = await startServer(servedF, port, "standing");
  await at(servedF, "2026-11-12T12:00:00Z");
  const STANDING_3 = "eia-weekly:WDISTUS1:2026-11-13";
  check("the Events home loads (standing world)", await loadHome());
  const standingRows = await evaluate(`[...document.querySelectorAll('#desk-tracking [data-track="round"]')].map((li) =>
    li.textContent.replace(/\\s+/g, " ").trim())`);
  check("My tracking shows a round line whose kind is \"Release · EIA weekly round · round 3\"",
    standingRows.some((row) => row.includes("Release · EIA weekly round · round 3")), JSON.stringify(standingRows).slice(0, 600));
  check("the standing round's page loads", await loadRound(STANDING_3));
  const standing = { kicker: await text("article.rd-page p.kicker"), tag: await text(".rd-tag"), state: await roundState(),
    field: await evaluate(`!!document.querySelector('[data-field="expectation"]')`), first: await time("first-scheduled") };
  check("the standing round 3 page: the kicker \"Release · standing weekly round · round 3\", the tag Open, the "
    + "expectation field, and a first-scheduled note naming the standing round file",
    standing.kicker.includes("Release · standing weekly round · round 3") && standing.tag === "Open" &&
    standing.state === "open" && standing.field && !!standing.first?.note.includes("from the standing round file"),
    JSON.stringify(standing));
  check("the standing round shows no crack or barrel figure", await noCrack());
  await narrow("the standing round", () => loadRound(STANDING_3));

  // ---- Phase G: two tabs on a fresh "synthetic" world, 3 Nov 21:10 UTC, round 1 open. Tab A types; a refresh adds the
  // snapshot of 29 Oct 06:00 UTC (the weeks to 23 Oct); tab B opens after it. Tab A's save is refused as changed
  // evidence with every typed word kept and nothing written, then saves; tab B, never read again, is refused as stale.
  // Then round 1 closes with words only after its window while its figure is pending, and with a verdict once the figure
  // is held and a note opens it again.
  const servedG = await restart("served-g", "synthetic");
  await at(servedG, "2026-11-03T21:10:00Z");
  check("tab A loads round 1 on a fresh synthetic world", await loadRound(ROUND_1));
  const typedA = { expectation: `${TEST}tab A's expectation.`, text: `${TEST}tab A's note.`,
    question: `${TEST}tab A's question.`, checkBy: "2026-11-09" };
  await type('[data-field="expectation"]', typedA.expectation);
  await type('[data-field="text"]', typedA.text);
  await type('[data-field="question"]', typedA.question);
  await type('[data-field="check-by"]', typedA.checkBy);
  check("a refresh adds the snapshot of 29 Oct 06:00 UTC while tab A is open",
    await snapshot(servedG, "2026-10-29T06:00:00+00:00") === 0);
  const NEW_SNAPSHOT = "From the snapshot retrieved Thu 29 Oct 2026, 06:00 UTC";
  const tabB = await openTab("2026-11-03T21:10:00Z");
  check("tab B, opened after the refresh, names the new snapshot in the panel above its expectation field",
    await tabB.go(path(ROUND_1)) && (await tabB.text("[data-before-entry]")).includes(NEW_SNAPSHOT),
    await tabB.text("[data-before-entry]"));
  await click("[data-save]");
  const fields = async () => ({ expectation: await value('[data-field="expectation"]'), text: await value('[data-field="text"]'),
    question: await value('[data-field="question"]'), checkBy: await value('[data-field="check-by"]') });
  const roundRead = `fetch(${q(`/api/watch/rounds/${encodeURIComponent(ROUND_1)}`)}).then((r) => r.json())`;
  check("tab A's save after the refresh is refused as changed evidence: the four fields keep their words, the panel "
    + "names the new snapshot and is marked, and the round holds no record",
    await waitFor(`document.querySelector("[data-note-message]")?.textContent === ${q(EVIDENCE_CHANGED)}`) &&
    await waitFor(`!!document.querySelector("[data-before-entry][data-evidence-changed]")`) &&
    (await text("[data-before-entry]")).includes(NEW_SNAPSHOT) &&
    JSON.stringify(await fields()) === JSON.stringify(typedA) &&
    (await evaluate(`${roundRead}.then((view) => view.thread.records.length)`)) === 0,
    JSON.stringify({ message: await text("[data-note-message]"), fields: await fields() }));
  await click("[data-save]");
  check("tab A saves again: the expectation of record, its part 1 naming the new snapshot, the fields emptied",
    await waitFor(`!!document.querySelector("[data-expectation-of-record]")`) &&
    (await text("[data-held-saved]")).includes(NEW_SNAPSHOT) && (await value('[data-field="text"]')) === "",
    await text("[data-held-saved]"));
  const typedB = `${TEST}tab B's note, on a page not read again.`;
  await tabB.type('[data-field="text"]', typedB);
  await tabB.click("[data-save]");
  check("tab B, not read again, is refused as stale, with its words kept",
    await tabB.waitFor(`(document.querySelector("[data-note-message]")?.textContent ?? "").startsWith(${q(STALE)})`) &&
    (await tabB.value('[data-field="text"]')) === typedB, await tabB.text("[data-note-message]"));
  await tabB.type('[data-field="text"]', "");
  await tabB.close();
  check("the round holds the one note tab A saved",
    (await evaluate(`${roundRead}.then((view) => view.thread.records.length)`)) === 1);

  await at(servedG, "2026-11-04T16:00:00Z");
  await loadRound(ROUND_1);
  await click("[data-close]");
  check("after the window, with the figure pending, the close form offers no verdict word and says the closing carries "
    + "words only",
    await roundState() === "waiting" && !(await evaluate(`!!document.querySelector("[data-verdict-word]")`)) &&
    (await text("[data-close-form] [data-text-only]")).startsWith("No figure for this week can be judged here yet"),
    JSON.stringify({ state: await roundState(), line: await text("[data-close-form] [data-text-only]") }));
  await type('[data-field="closing"]', `${TEST}closed before the figure.`);
  await click('[data-close-form] button[type="submit"]');
  check("the confirmation asks for words only", (await text(".desk-confirm p")) === "Close this round with your words "
    + "only, and no verdict?", await text(".desk-confirm p"));
  await click("[data-confirm-close]");
  check("the closing is listed as words only, and the round has no verdict of record",
    await waitFor(`document.querySelector("article.rd-page")?.dataset.state === "closed"`) &&
    (await text("[data-closing-line][data-text-only]")).startsWith("Closed with your words only") &&
    !(await evaluate(`!!document.querySelector("[data-verdict-of-record]")`)), await text("[data-closing-line]"));
  // A note opens the round again with the figure still pending, and a closing is begun in words only; the figure is
  // held before it is sent, so the server refuses it, the round is read again and the verdict words appear.
  await at(servedG, "2026-11-04T16:30:00Z");
  await loadRound(ROUND_1);
  await type('[data-field="text"]', `${TEST}a note while the figure is pending.`);
  await click("[data-save]");
  check("a note opens the closed round again, its figure still pending",
    await waitFor(`document.querySelector("article.rd-page")?.dataset.state === "waiting"
      && !!document.querySelector("[data-close]")`), await roundState());
  await click("[data-close]");
  const pendingWords = `${TEST}closing words begun before the figure was held.`;
  await type('[data-field="closing"]', pendingWords);
  await click('[data-close-form] button[type="submit"]');
  check("the round world writes the snapshot of 5 Nov 06:00 UTC holding the week while the closing is being confirmed",
    await snapshot(servedG, "2026-11-05T06:00:00+00:00") === 0);
  setClock(servedG, "2026-11-05T09:00:00Z");
  await click("[data-confirm-close]");
  check("the closing in words only, sent once the figure is held, is refused: the round is read again, the four verdict "
    + "words are offered and the words are kept",
    await waitFor(`(document.querySelector("[data-close-form] .desk-message")?.textContent ?? "")
      .startsWith(${q(FIGURE_NOW_HELD)})`) &&
    await waitFor(`document.querySelector("article.rd-page")?.dataset.state === "figure_held"`) &&
    await waitFor(`document.querySelectorAll("[data-verdict-word]").length === 4`) &&
    (await value('[data-field="closing"]')) === pendingWords &&
    (await evaluate(`${roundRead}.then((view) => view.thread.records.length)`)) === 3,
    JSON.stringify({ message: await text("[data-close-form] .desk-message"), state: await roundState() }));
  await choose("held");
  await click('[data-close-form] button[type="submit"]');
  check("the confirmation names the verdict", (await text(".desk-confirm p")) === "Close this round with the verdict "
    + "“Held” and these words?", await text(".desk-confirm p"));
  await click("[data-confirm-close]");
  check("closed again with Held: the verdict of record, and the words-only closing stays listed",
    await waitFor(`document.querySelector("article.rd-page")?.dataset.state === "closed"`) &&
    (await text("[data-verdict-of-record] h2")) === "Your verdict of record: Held" &&
    (await all("[data-closing-line][data-text-only]")).length === 1 &&
    (await text(".rd-head [data-closing-words]")) === pendingWords, await text("[data-verdict-of-record]"));
  check("the round with two closings shows no crack or barrel figure", await noCrack());

  // ---- Phase H: the "judged" world: round 1's expectation saved 3 Nov 21:00 UTC over the snapshot of 21 Oct (weeks to
  // 16 Oct); EIA's history file retrieved 5 Nov 09:00 UTC holds the weeks to 30 Oct and states the release of 4 Nov, so
  // the change's week (23 Oct) was loaded after the saving time; the clock at 5 Nov 12:00 UTC.
  const servedH = await restart("served-h", "judged");
  await at(servedH, "2026-11-05T12:00:00Z");
  check("the judged round's page loads", await loadRound(ROUND_1));
  const judged = { state: await roundState(), saved: await text("[data-held-saved]"), set: await text("[data-set-line]"),
    mark: await evaluate(`!!document.querySelector('[data-change] [data-loaded-after="change"]')`),
    lanes: await evaluate(LANES) };
  check("the judged round: part 1 shows the week held when saved, the set matches, and the change carries the "
    + "loaded-after mark",
    judged.state === "figure_held" && judged.saved.includes("Last week held: Fri 16 Oct 2026") &&
    judged.set === "Matches the snapshots held here" && judged.mark, JSON.stringify(judged).slice(0, 900));
  const lanes = judged.lanes;
  const scheduled = lanes.filter((row) => row.timing === "scheduled");
  const dateOnly = lanes.filter((row) => row.timing === "date_only");
  check("the times in three lanes, in time order: every scheduled row tagged Scheduled, the one date-only row tagged "
    + "Date only with no hour",
    new Set(lanes.map((row) => row.lane)).size === 3 &&
    lanes.map((row) => row.key).join() === "saved,publication,first-scheduled,first-held,loaded-2026-10-23" &&
    scheduled.length > 0 && scheduled.every((row) => row.tag === "Scheduled") &&
    dateOnly.length === 1 && dateOnly[0].tag === "Date only" && !/\d\d:\d\d/.test(dateOnly[0].value),
    JSON.stringify(lanes));
  const verdictForm = async () => { await loadRound(ROUND_1); await click("[data-close]"); };
  await phone();
  await verdictForm();
  const narrowForm = { over: await sideways(), small: await evaluate(SMALL_BUTTONS),
    words: await evaluate(`[...document.querySelectorAll("[data-verdict-word]")].map((e) =>
      Math.round(e.getBoundingClientRect().height))`) };
  check("the judged round at 375 px with the close form open: no sideways scroll, buttons and each verdict word at "
    + "least 44 px high",
    narrowForm.over <= 0 && narrowForm.small.length === 0 && narrowForm.words.length === 4 &&
    narrowForm.words.every((height) => height >= 44), JSON.stringify(narrowForm));
  await wide();
  await capture("7-judged", () => loadRound(ROUND_1));
  // The owner's ruling of 10 Dec: the panel the save is bound to sits above every note, the figure held or not.
  await loadRound(ROUND_1);
  check("with the figure held, the note form still opens with the panel the save is bound to, shown once on the page",
    (await text('[data-form="note"] [data-before-entry]')).includes("Last week held: Fri 30 Oct 2026") &&
    (await evaluate(`document.querySelectorAll("[data-before-entry]").length`)) === 1,
    await text('[data-form="note"] [data-before-entry]'));
  const draftH = { text: `${TEST}a note with the figure held.`, question: `${TEST}a question with the figure held.`,
    checkBy: "2026-11-12" };
  const draftOf = async () => ({ text: await value('[data-field="text"]'), question: await value('[data-field="question"]'),
    checkBy: await value('[data-field="check-by"]') });
  const notesH = (await all('[data-record-kind="note"]')).length;
  await type('[data-field="text"]', draftH.text);
  await type('[data-field="question"]', draftH.question);
  await type('[data-field="check-by"]', draftH.checkBy);
  check("a refresh adds the snapshot of 5 Nov 10:00 UTC while the note is typed",
    await snapshot(servedH, "2026-11-05T10:00:00+00:00") === 0);
  await click("[data-save]");
  check("the note is refused as changed evidence: the panel above it is marked and names the new snapshot, and the "
    + "whole draft (note, question, check-by) stays",
    await waitFor(`document.querySelector("[data-note-message]")?.textContent === ${q(EVIDENCE_CHANGED)}`) &&
    await waitFor(`!!document.querySelector('[data-form="note"] [data-before-entry][data-evidence-changed]')`) &&
    (await text("[data-before-entry]")).includes("From the snapshot retrieved Thu 5 Nov 2026, 10:00 UTC") &&
    JSON.stringify(await draftOf()) === JSON.stringify(draftH),
    JSON.stringify({ message: await text("[data-note-message]"), draft: await draftOf() }));
  await click("[data-save]");
  const roundReadH = `fetch(${q(`/api/watch/rounds/${encodeURIComponent(ROUND_1)}`)}).then((r) => r.json())`;
  check("saved again: the note stores the panel that was on screen, and the form is emptied",
    await waitFor(`document.querySelectorAll('[data-record-kind="note"]').length === ${notesH + 1}`) &&
    JSON.stringify(await draftOf()) === JSON.stringify({ text: "", question: "", checkBy: "" }) &&
    await evaluate(`${roundReadH}.then((view) => { const note = view.thread.records.at(-1);
      return note.record_kind === "release_note" && note.basis.shown.snapshot_id === view.before_entry.shown.snapshot_id
        && note.basis.shown.retrieved_at.startsWith("2026-11-05T10:00"); })`));
  await verdictForm();
  check("the judged round's close form offers the four verdict words",
    (await all("[data-verdict-word]")).join("|") === "Held|Didn't hold|Partly|Can't judge");
  await type('[data-field="closing"]', `${TEST}part of it held.`);
  await choose("partly");
  await click('[data-close-form] button[type="submit"]');
  await click("[data-confirm-close]");
  check("choosing Partly gives the verdict of record Partly",
    await waitFor(`document.querySelector("[data-verdict-of-record]")?.dataset.verdictOfRecord === "partly"`) &&
    (await text("[data-verdict-of-record] h2")) === "Your verdict of record: Partly", await text("[data-verdict-of-record]"));
  check("the judged round shows no crack or barrel figure", await noCrack());
  await narrow("the judged round, closed", () => loadRound(ROUND_1));

  const found = texts.flatMap((page) => affirmative(page));
  check("no round page, My tracking or the Fuels line contains today or a banned phrase", found.length === 0,
    [...new Set(found)].join());
  const outside = requests.filter((r) => !r.url.startsWith(base) && !r.url.startsWith("data:") && !r.url.startsWith("about:"));
  check("only requests to the local server", outside.length === 0, outside.map((r) => r.url).join());
  const writes = requests.filter((r) => r.method !== "GET" && r.method !== "HEAD").map((r) => new URL(r.url).pathname);
  check("the only writes are the round notes and closings sent through the page",
    writes.length > 0 && writes.every((p) => /^\/api\/watch\/rounds\/[^/]+\/(notes|closings)$/.test(p)), writes.join());
  // The refusals the check provokes answer 422 and 409 (changed evidence, a stale tab, a figure held before a closing
  // in words only was sent), which Chrome logs as a failed resource; nothing else may fail.
  const real = errors.filter((e) => !e.url.endsWith("/favicon.ico")
    && !(/\/(notes|closings)$/.test(e.url) && /\b(422|409)\b/.test(e.text)));
  check("no page errors", real.length === 0, real.map((e) => `${e.text} @ ${e.url}`).join(" | "));
} catch (error) {
  check("the check ran to completion", false, error.stack ?? String(error));
} finally {
  for (const child of children) child.kill();
  await sleep(300);
  try { rmSync(root, { recursive: true, force: true }); } catch { /* Windows may hold a file briefly */ }
  const failed = results.filter((ok) => !ok).length;
  console.log(`\n${results.length - failed}/${results.length} checks passed`);
  process.exitCode = failed ? 1 : 0;
}
