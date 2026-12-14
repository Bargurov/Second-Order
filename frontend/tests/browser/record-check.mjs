// Browser check of the Call record page (/events/record, slice 3 of the EIA round work). Two servers on SYNTHETIC worlds
// of tests/round_world.py (tests/review_browser_server.py --fuels synthetic --trial-world NAME, a temporary folder each):
// "record" at 26 Nov 2026 12:00 UTC (five rounds: 27 Nov open with a Hebrew test expectation, 20 Nov waiting for a
// figure, 13 Nov missed, 6 Nov with a verdict under release-note-0.2, 30 Oct waiting for a verdict under
// release-note-0.1) and "standing" at 12 Nov 2026 (an empty history: 13 Nov open, 6 Nov and 30 Oct missed).
// The first server: My tracking's "Call record" link opens the page and the page sends one GET /api/record; the
// counters read 1, 1, 1, 1, 1 under their label "EIA round counts" and the line saying what they count; five rounds,
// newest first, with their stages and their cells' lines; the notes and the FOMC pilot sit after the rounds and
// outside the counters group; the 30 Oct and 6 Nov round pages say RECOMPUTED_01 and PANEL_RECORDED in their "Held when
// you saved" part. The second server: the empty history's lines. On both: every word of the owner's has dir="auto", no
// page error, no sideways scroll at 375 px, no write request, and neither "today" nor a banned phrase. With
// SECOND_ORDER_SHOTS=<folder>, one PNG per server at 1280 and 375 px (and the 30 Oct round page).
//   cd frontend; npm run build; npm run test:browser:record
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
const root = mkdtempSync(join(tmpdir(), "second-order-record-check-"));
const profile = join(root, "chrome");
const children = [];
const results = [];
const check = (name, ok, detail = "") => {
  results.push(ok);
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}${detail && !ok ? `  (${detail})` : ""}`);
};
const lower = (value) => value.toLowerCase().replace(/\s+/g, " ");
// Affirmative recommendation and price-direction phrasings (round-check's list), plus the word "today".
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

const ROUNDS = ["27", "20", "13"].map((day) => `eia-weekly:WDISTUS1:2026-11-${day}`)
  .concat(["eia-weekly:WDISTUS1:2026-11-06", "eia-weekly:WDISTUS1:2026-10-30"]);
const [OPEN, WAITING_FIGURE, MISSED_ROUND, JUDGED, WAITING_VERDICT] = ROUNDS;
const roundPath = (id) => `/events/watch/${encodeURIComponent(id)}`;
const HEBREW = "ערך בדיקה, לא דעתו של הבעלים: ירידה קטנה במלאי השבוע.";
const TEST = "TEST VALUE, not the owner's view: ";
// The page's words (recordText.ts and roundText.ts), as the owner reads them.
const COUNTS_LABEL = "EIA round counts";
const COUNTS_SCOPE = "Counted from the EIA weekly rounds only: the expectations in your notes and the FOMC pilot below "
  + "are not part of these counts.";
const NO_NOTE_CALLS = "No expectation is saved in a note yet.";
const SHOWCASE_APART = "Read only · never in research scores, and never in your counts above";
const WAIT_FIGURE = "Nothing to judge yet: no figure for this week is held here.";
const REOPEN_TO_JUDGE = "To record a verdict, add a note on the round's page (it opens the round again), then close it "
  + "with your verdict.";
const PANEL_RECORDED = "The panel above your note form, as the note recorded it.";
const RECOMPUTED_01 = "Saved under release-note-0.1, which did not record what the page showed: these lines are "
  + "recomputed from the snapshots retrieved by the time you saved.";
const PUBLICATION = "Publication time not known";
const NOT_HELD_YET = "Not held yet. Run the refresh command:";
const REFRESH_COMMAND = "python -m second_order fuels refresh --weekly-only --series WDISTUS1 --history-file";
const MISSED_LINE = /^No expectation was recorded before the scheduled time, .*\(scheduled\)$/;
const NOTHING_SAVED = "No expectation is saved yet.";
const COUNTERS = ["with_verdict", "waiting_for_verdict", "waiting_for_figure", "open", "missed"];
const ONES = JSON.stringify(Object.fromEntries(COUNTERS.map((name) => [name, "1"])));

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

try {
  check("the phrasing scan flags affirmative phrasings and the word today, and passes the lines that name what they deny",
    affirmative("The page puts them side by side and does not compare them. No price view.").length === 0 &&
    ["PRICES WILL RISE", "the upside case", "time to sell", "stocks today"].every((phrase) => affirmative(phrase).length > 0));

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
  const requests = [];
  const errors = [];
  const send = (method, params = {}) => new Promise((done, fail) => {
    const id = ++counter;
    pending.set(id, (message) => message.error ? fail(new Error(message.error.message)) : done(message.result));
    ws.send(JSON.stringify({ id, method, params }));
  });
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
    }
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
  const wide = () => send("Emulation.setDeviceMetricsOverride", { width: 1280, height: 900, deviceScaleFactor: 1, mobile: false });
  const phone = () => send("Emulation.setDeviceMetricsOverride", { width: 375, height: 812, deviceScaleFactor: 2, mobile: true });
  await wide();

  const squash = `.replace(/\\s+/g, " ").trim()`;
  const text = (selector) => evaluate(`(document.querySelector(${q(selector)})?.textContent ?? "")${squash}`);
  const all = (selector) => evaluate(`[...document.querySelectorAll(${q(selector)})].map((e) => e.textContent${squash})`);
  const sideways = () => evaluate(`document.documentElement.scrollWidth - document.documentElement.clientWidth`);
  const texts = [];  // Every page as loaded, for the banned-phrase scan.
  const RECORD_READY = `!!document.querySelector('[data-page="record"]') || !!document.querySelector(".state-panel")`;
  /** Load `target` from nothing (a full load) and wait until `ready` holds. */
  const navigate = async (base, target, ready) => {
    await send("Page.navigate", { url: "about:blank" });
    await waitFor(`location.href === "about:blank"`);
    await send("Page.navigate", { url: `${base}${target}` });
    const loaded = await waitFor(ready);
    await sleep(250);
    return loaded;
  };
  /** The row of one round and its cells: each line or owner's part as `{ key, text, dir }`. */
  const row = (id) => `document.querySelector('[data-round=${q(id)}]')`;
  const parts = (id, cell) => evaluate(`[...(${row(id)}?.querySelector('[data-cell="${cell}"]')?.querySelectorAll("[data-part]") ?? [])]
    .map((e) => ({ key: e.dataset.part, text: e.textContent${squash}, dir: e.querySelector("[dir]")?.getAttribute("dir") ?? null }))`);
  const partText = async (id, cell, key) => (await parts(id, cell)).filter((p) => p.key === key).map((p) => p.text);
  const counters = () => evaluate(`Object.fromEntries([...document.querySelectorAll("[data-counter]")]
    .map((e) => [e.dataset.counter, e.querySelector(".rc-count")?.textContent ?? null]))`);
  const apiCalls = (base, from) => requests.slice(from).filter((r) => r.url.startsWith(`${base}/api/`))
    .map((r) => `${r.method} ${new URL(r.url).pathname}`);
  /** One PNG per page at 1280 and 375 px when SECOND_ORDER_SHOTS is set (the whole page up to 4,200 px), never a pass. */
  const capture = async (name, load) => {
    if (!shots) return;
    mkdirSync(shots, { recursive: true });
    for (const [label, width, height, mobile, scale] of [["1280", 1280, 900, false, 1], ["375", 375, 812, true, 2]]) {
      try {
        await send("Emulation.setDeviceMetricsOverride", { width, height, deviceScaleFactor: scale, mobile });
        await load();
        const tall = Math.min(4200, await evaluate(`document.documentElement.scrollHeight`));
        await send("Emulation.setDeviceMetricsOverride", { width, height: tall, deviceScaleFactor: scale, mobile });
        await sleep(400);
        const shot = await Promise.race([send("Page.captureScreenshot", { format: "png" }),
          sleep(20000).then(() => { throw new Error("screenshot watchdog"); })]);
        const file = join(shots, `${name}-${label}.png`);
        writeFileSync(file, Buffer.from(shot.data, "base64"));
        console.log(`NOTE  screenshot ${file}`);
      } catch (error) { console.log(`NOTE  no screenshot for ${name} at ${label}: ${error.message}`); }
    }
    await wide();
  };

  // ------------------------------------------------------------------ the record world
  const portA = await freePort();
  const baseA = `http://127.0.0.1:${portA}`;
  await startServer(join(root, "served-record"), portA, "record");
  const view = await (await fetch(`${baseA}/api/record`)).json();
  check("the record world's own read: five rounds and the counters 1, 1, 1, 1, 1",
    view.rounds.items.length === 5 && view.counts.state === "known" && COUNTERS.every((name) => view.counts[name] === 1),
    JSON.stringify(view.counts));

  // A1: from the Events home.
  check("the Events home loads with My tracking",
    await navigate(baseA, "/", `!!document.querySelector("#desk-tracking")`));
  const link = await evaluate(`(() => { const a = document.querySelector("#desk-tracking a[data-call-record]");
    return a ? { href: a.getAttribute("href"), text: a.textContent.replace(/\\s+/g, " ").trim() } : null; })()`);
  check("My tracking has a Call record link to /events/record", link !== null && link.href === "/events/record"
    && link.text.startsWith("Call record"), JSON.stringify(link));
  let before = requests.length;
  await evaluate(`document.querySelector("#desk-tracking a[data-call-record]").click(); true`);
  check("the link opens the Call record page", await waitFor(RECORD_READY)
    && (await evaluate(`location.pathname`)) === "/events/record" && (await evaluate(`!!document.querySelector('[data-page="record"]')`)));
  await sleep(500);
  const afterClick = apiCalls(baseA, before);
  check("opening the page from My tracking sends exactly one GET /api/record and nothing else",
    afterClick.length === 1 && afterClick[0] === "GET /api/record", afterClick.join());

  const loadRecord = () => navigate(baseA, "/events/record", RECORD_READY);
  before = requests.length;
  check("a full load of the page shows it", await loadRecord());
  const direct = apiCalls(baseA, before);
  check("a full load sends exactly one request to /api/record, a GET (the shell's own session and dossier reads aside)",
    direct.filter((call) => call.endsWith("/api/record")).join() === "GET /api/record"
    && direct.every((call) => call.startsWith("GET ")), direct.join());
  texts.push(await text("article.rc-page"));

  check("the head says what the page is", (await text("article.rc-page h1")) === "Your calls"
    && (await text("[data-read-at]")).startsWith("As read ") && (await evaluate(`document.title`)) === "Call record · Second Order");
  // R2: the counters.
  check("the counters read 1, 1, 1, 1, 1 in the stages' order", JSON.stringify(await counters()) === ONES,
    JSON.stringify(await counters()));
  check("the counters' visible label is EIA round counts and the group is named by it",
    (await text("[data-counts] h2")) === COUNTS_LABEL && await evaluate(`(() => { const g = document.querySelector("[data-counts]");
      const id = g.getAttribute("aria-labelledby"); return !!id && document.getElementById(id)?.textContent === ${q(COUNTS_LABEL)}; })()`));
  check("the line under the counters says what they count", (await text("[data-counts-scope]")) === COUNTS_SCOPE
    && await evaluate(`document.querySelector("[data-counts]").contains(document.querySelector("[data-counts-scope]"))`));
  check("the aim line is beside With your verdict",
    (await text('[data-counter="with_verdict"] [data-aim]')).includes("8 dated expectations with an outcome by 31 Jan 2027"));
  check("the notes section and the FOMC pilot section lie outside the counters group",
    await evaluate(`(() => { const g = document.querySelector("[data-counts]"), n = document.querySelector("[data-notes]"),
      s = document.querySelector("[data-showcase]"); return !!g && !!n && !!s && !g.contains(n) && !g.contains(s)
      && !n.contains(g) && !s.contains(g); })()`));
  check("the counters group holds exactly the five counters", (await evaluate(`document.querySelectorAll("[data-counts] [data-counter]").length`)) === 5);
  check("no counter reads not known and no problem line is shown", !(await text("[data-counts]")).includes("not known")
    && (await evaluate(`!document.querySelector("[data-counts-problem]")`)));

  // The five rounds.
  const ids = await evaluate(`[...document.querySelectorAll("[data-round]")].map((e) => e.dataset.round)`);
  const stages = await evaluate(`[...document.querySelectorAll("[data-round]")].map((e) => e.dataset.stage)`);
  check("five rounds, newest first, with their stages", JSON.stringify(ids) === JSON.stringify(ROUNDS)
    && JSON.stringify(stages) === JSON.stringify(["open", "waiting_for_figure", "missed", "with_verdict", "waiting_for_verdict"]),
    `${ids.join()} ${stages.join()}`);
  const tags = await all("[data-round] [data-stage-tag]");
  check("each row shows its stage beside its title", JSON.stringify(tags) === JSON.stringify(["Open now",
    "Waiting for a figure", "Missed", "With your verdict", "Waiting for your verdict"]), tags.join());
  check("no 'nothing saved' line while expectations are saved", await evaluate(`!document.querySelector("[data-nothing-saved]")`));

  // 27 Nov: the Hebrew test expectation, an open window.
  const openYours = await parts(OPEN, "yours");
  check("the open round shows the Hebrew test expectation under the personal mark, dir=auto",
    openYours.some((p) => p.key === "expectation" && p.text.includes(HEBREW) && p.dir === "auto"), JSON.stringify(openYours));
  check("the open round's expectation says when it was saved by the server's clock",
    (await partText(OPEN, "yours", "saved")).some((t) => /^Saved .*2026.*UTC/.test(t)), JSON.stringify(await partText(OPEN, "yours", "saved")));
  // 20 Nov: waiting for a figure, a closing in words only.
  const figureYours = await parts(WAITING_FIGURE, "yours");
  check("the waiting-for-figure round shows the expectation (marked test value)",
    figureYours.some((p) => p.key === "expectation" && p.text.includes(TEST) && p.dir === "auto"), JSON.stringify(figureYours));
  check("the waiting-for-figure round says no figure is held here",
    (await partText(WAITING_FIGURE, "verdict", "waiting")).includes(WAIT_FIGURE), JSON.stringify(await parts(WAITING_FIGURE, "verdict")));
  check("its closing in words only is shown with the owner's words, dir=auto",
    (await parts(WAITING_FIGURE, "verdict")).some((p) => p.key === "closing-words" && p.text.includes(TEST) && p.dir === "auto"));
  // R10: the refresh command where the round page would wait for the figure, whether or not the thread is closed.
  const commandsIn = (id) => evaluate(`[...(${row(id)}?.querySelectorAll("[data-refresh-command]") ?? [])].map((e) => e.textContent)`);
  const figureCommands = await commandsIn(WAITING_FIGURE);
  check("R10: the round closed in words only, its figure awaited after its expected time, shows the waiting line and the refresh command",
    (await partText(WAITING_FIGURE, "arrived", "state")).includes(NOT_HELD_YET) && figureCommands.length === 1
    && figureCommands[0].includes(REFRESH_COMMAND), JSON.stringify([await parts(WAITING_FIGURE, "arrived"), figureCommands]));
  const elsewhere = await Promise.all([MISSED_ROUND, OPEN, JUDGED, WAITING_VERDICT].map(commandsIn));
  check("R10: the missed round waiting for its figure keeps its command; the open, judged and 0.1 rounds show none",
    JSON.stringify(elsewhere.map((one) => one.length)) === JSON.stringify([1, 0, 0, 0])
    && elsewhere[0][0].includes(REFRESH_COMMAND), JSON.stringify(elsewhere));
  // 13 Nov: missed.
  check("the missed round says no expectation was recorded before the scheduled time (scheduled) and shows nothing of the owner's",
    (await partText(MISSED_ROUND, "yours", "missed")).some((t) => MISSED_LINE.test(t))
    && (await evaluate(`${row(MISSED_ROUND)}.querySelectorAll(".desk-own").length`)) === 0,
    JSON.stringify(await parts(MISSED_ROUND, "yours")));
  // 6 Nov: a 0.2 expectation, the figure, the verdict.
  const judgedYours = await parts(JUDGED, "yours");
  check("Q1: the 0.2 round shows your words, the saving time, the lead (scheduled) and the recorded panel with PANEL_RECORDED",
    judgedYours.some((p) => p.key === "expectation" && p.text.includes(TEST) && p.dir === "auto")
    && judgedYours.some((p) => p.key === "saved" && /^Saved /.test(p.text))
    && judgedYours.some((p) => p.key === "lead" && p.text.includes("(scheduled)"))
    && judgedYours.some((p) => p.key === "panel" && p.text.includes(PANEL_RECORDED) && p.text.includes("Held when you saved"))
    && judgedYours.some((p) => p.key === "set" && p.text.includes("Matches the snapshots held here")), JSON.stringify(judgedYours));
  const judgedArrived = await parts(JUDGED, "arrived");
  check("Q2: the figure, its change and its range",
    ["value", "change", "range"].every((key) => judgedArrived.some((p) => p.key === key))
    && judgedArrived.find((p) => p.key === "value")?.text.endsWith("thousand barrels"), JSON.stringify(judgedArrived));
  check("Q2: the publication is a date only or not known",
    judgedArrived.some((p) => p.key === "published" && (p.text === PUBLICATION || /^Published by EIA: .*\(date only\)$/.test(p.text))),
    JSON.stringify(judgedArrived));
  check("Q2: retrieved here, possession not publication, by your refresh, after the scheduled time",
    judgedArrived.some((p) => p.key === "retrieved"
      && /^Retrieved here: .*possession, not publication.*by your refresh.* after the scheduled time/.test(p.text)),
    JSON.stringify(judgedArrived.filter((p) => p.key === "retrieved")));
  const judgedVerdict = await parts(JUDGED, "verdict");
  check("Q3: the verdict of record with its word, your closing's words and what it was judged against (nothing was held after it in this world)",
    judgedVerdict.some((p) => p.key === "verdict" && /Held/.test(p.text))
    && judgedVerdict.some((p) => p.key === "closing-words" && p.text.includes(TEST) && p.dir === "auto")
    && judgedVerdict.some((p) => p.key === "basis" && /^Judged against /.test(p.text)), JSON.stringify(judgedVerdict));
  // 30 Oct: waiting for a verdict, thread closed, a 0.1 closing.
  const waitingVerdict = await parts(WAITING_VERDICT, "verdict");
  check("Q3, waiting: the closed 0.1 round says how a verdict can still be recorded",
    waitingVerdict.some((p) => p.key === "waiting" && p.text.includes(REOPEN_TO_JUDGE)), JSON.stringify(waitingVerdict));
  check("the 0.1 round's closing words are shown with dir=auto",
    waitingVerdict.some((p) => p.key === "closing-words" && p.dir === "auto"));
  const oldYours = await parts(WAITING_VERDICT, "yours");
  check("the 0.1 round's recomputed panel is labelled RECOMPUTED_01 on the record too",
    oldYours.some((p) => p.key === "panel" && p.text.includes(RECOMPUTED_01)), JSON.stringify(oldYours));
  check("each round's cells carry their labels as text",
    JSON.stringify(await evaluate(`[...document.querySelectorAll(${q(`[data-round=${q(JUDGED)}] .rc-cell-label`)})].map((e) => e.textContent)`))
    === JSON.stringify(["Yours", "Published · retrieved here", "Your verdict"]));

  // The notes and the FOMC pilot: after the rounds, apart, never counted.
  // --trial-world record keeps copper notes in research-notes/copper, as a real machine does, beside the round ledger.
  const noteLines = await all("[data-notes-line]");
  check("the notes section says no expectation is saved in a note, and no inconsistent sentence stands on the page",
    noteLines.includes(NO_NOTE_CALLS) && (await evaluate(`document.querySelectorAll("[data-notes] [data-note]").length`)) === 0
    && !/inconsistent|unexpected file/i.test(await text("article.rc-page")), JSON.stringify(noteLines));
  check("the FOMC pilot section comes after the notes, apart from the rounds",
    await evaluate(`(() => { const r = document.querySelector("[data-rounds]"), n = document.querySelector("[data-notes]"),
      s = document.querySelector("[data-showcase]"); const after = (a, b) => !!(a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING);
      return after(r, n) && after(n, s) && !r.contains(s); })()`));
  check("no pilot row lies inside the rounds list, and the pilot's rows are in its own section",
    (await evaluate(`document.querySelectorAll("[data-rounds] [data-statement]").length`)) === 0
    && (await evaluate(`document.querySelectorAll("[data-showcase] [data-statement]").length`)) > 0);
  check("the pilot section says it is read only and never in your counts", (await text("[data-showcase-apart]")) === SHOWCASE_APART);
  const showcase = await text("[data-showcase]");
  check("the pilot section never names the store's path", !/research-notes|\.db\b|[A-Za-z]:[\\/]|\/data\/|\\/.test(showcase), showcase.slice(0, 300));
  check("the counters are unchanged with the pilot below them", JSON.stringify(await counters()) === ONES);
  check("each round's title links to its page",
    JSON.stringify(await evaluate(`[...document.querySelectorAll("[data-round] .rc-row-title a")].map((a) => a.getAttribute("href"))`))
    === JSON.stringify(ROUNDS.map(roundPath)));

  // A13: dir="auto" on every word of the owner's, and no sideways scroll at 375 px.
  const own = await evaluate(`[...document.querySelectorAll(".desk-own")].map((e) => e.getAttribute("dir"))`);
  check(`record world: every word of the owner's has dir="auto" (${own.length} of them)`,
    own.length > 0 && own.every((dir) => dir === "auto"), JSON.stringify(own));
  check("record world: each of the owner's words sits under the personal mark",
    await evaluate(`[...document.querySelectorAll(".desk-own")].every((e) => e.previousElementSibling?.dataset.mark === "personal")`));
  await phone();
  await loadRecord();
  const overRecord = await sideways();
  check("record world: no sideways scroll at 375 px", overRecord <= 0, String(overRecord));
  await wide();
  await capture("record-world", loadRecord);

  // R13: the round pages' "Held when you saved" part.
  const loadRound = async (id) => {
    const ok = await navigate(baseA, roundPath(id), `!!document.querySelector("article.rd-page") || !!document.querySelector(".state-panel")`);
    texts.push(await text("article.rd-page"));
    return ok;
  };
  check("the 30 Oct round (release-note-0.1) page loads", await loadRound(WAITING_VERDICT));
  check("R13: its Held when you saved part says RECOMPUTED_01",
    (await text('.rd-when-saved [data-shown-from="recomputed"]')) === RECOMPUTED_01 && (await text("[data-held-saved]")).includes("Held when you saved"),
    await text(".rd-when-saved"));
  await capture("record-round-0.1", () => loadRound(WAITING_VERDICT));
  check("the 6 Nov round (release-note-0.2) page loads", await loadRound(JUDGED));
  check("R13: its Held when you saved part says PANEL_RECORDED",
    (await text('.rd-when-saved [data-shown-from="record"]')) === PANEL_RECORDED && (await text("[data-held-saved]")).includes("Held when you saved"),
    await text(".rd-when-saved"));

  // ------------------------------------------------------------------ the empty history
  const portB = await freePort();
  const baseB = `http://127.0.0.1:${portB}`;
  await startServer(join(root, "served-standing"), portB, "standing");
  const EMPTY = ["eia-weekly:WDISTUS1:2026-11-13", "eia-weekly:WDISTUS1:2026-11-06", "eia-weekly:WDISTUS1:2026-10-30"];
  const loadEmpty = () => navigate(baseB, "/events/record", RECORD_READY);
  before = requests.length;
  check("the empty-history page loads", await loadEmpty());
  const emptyApi = apiCalls(baseB, before);
  check("the empty-history page sends exactly one request to /api/record, a GET",
    emptyApi.filter((call) => call.endsWith("/api/record")).join() === "GET /api/record"
    && emptyApi.every((call) => call.startsWith("GET ")), emptyApi.join());
  texts.push(await text("article.rc-page"));
  const emptyIds = await evaluate(`[...document.querySelectorAll("[data-round]")].map((e) => e.dataset.round)`);
  const emptyStages = await evaluate(`[...document.querySelectorAll("[data-round]")].map((e) => e.dataset.stage)`);
  check("every round is listed, missed ones included: 13 Nov open, 6 Nov and 30 Oct missed",
    JSON.stringify(emptyIds) === JSON.stringify(EMPTY) && JSON.stringify(emptyStages) === JSON.stringify(["open", "missed", "missed"]),
    `${emptyIds.join()} ${emptyStages.join()}`);
  const emptyCounters = await counters();
  check("the counters read Missed 2, Open 1 and zero elsewhere (known zeroes, never not known)",
    JSON.stringify(emptyCounters) === JSON.stringify({ with_verdict: "0", waiting_for_verdict: "0", waiting_for_figure: "0", open: "1", missed: "2" })
    && (await text('[data-counter="missed"]')).replace(/\s+/g, "").startsWith("2Missed"), JSON.stringify(emptyCounters));
  const nothing = await text("[data-nothing-saved]");
  check("it says no expectation is saved and names the open round's close (scheduled)",
    nothing.startsWith(`${NOTHING_SAVED} Round 3 takes one until `) && nothing.includes("(scheduled)"), nothing);
  check("the notes section says NO_NOTE_CALLS", (await all("[data-notes-line]")).includes(NO_NOTE_CALLS));
  check("the empty history shows the label and the scope line too",
    (await text("[data-counts] h2")) === COUNTS_LABEL && (await text("[data-counts-scope]")) === COUNTS_SCOPE);
  check("the missed rounds say no expectation was recorded before the scheduled time (scheduled)",
    (await partText(EMPTY[1], "yours", "missed")).some((t) => MISSED_LINE.test(t))
    && (await partText(EMPTY[2], "yours", "missed")).some((t) => MISSED_LINE.test(t)));
  check("the empty history has no word of the owner's", (await evaluate(`document.querySelectorAll(".desk-own").length`)) === 0);
  check("the empty history's notes and pilot lie outside its counters group",
    await evaluate(`(() => { const g = document.querySelector("[data-counts]"); return !g.contains(document.querySelector("[data-notes]"))
      && !g.contains(document.querySelector("[data-showcase]")); })()`));
  await phone();
  await loadEmpty();
  const overEmpty = await sideways();
  check("empty history: no sideways scroll at 375 px", overEmpty <= 0, String(overEmpty));
  await wide();
  await capture("record-empty", loadEmpty);

  // ------------------------------------------------------------------ across the run
  const found = texts.flatMap((page) => affirmative(page));
  check("no page contains today or a banned phrase", found.length === 0, [...new Set(found)].join());
  const outside = requests.filter((r) => !r.url.startsWith(baseA) && !r.url.startsWith(baseB)
    && !r.url.startsWith("data:") && !r.url.startsWith("about:"));
  check("only requests to the local servers", outside.length === 0, outside.map((r) => r.url).join());
  const writes = requests.filter((r) => r.method !== "GET" && r.method !== "HEAD").map((r) => `${r.method} ${new URL(r.url).pathname}`);
  check("no POST or other write request in the whole run", writes.length === 0, writes.join());
  const recordCalls = requests.filter((r) => new URL(r.url).pathname === "/api/record").map((r) => r.method);
  check("every request to /api/record is a GET", recordCalls.length > 0 && recordCalls.every((m) => m === "GET"), recordCalls.join());
  const real = errors.filter((e) => !e.url.endsWith("/favicon.ico"));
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
