// --routed checks the built admin app and the link from Fuels with SYNTHETIC replies. Otherwise the page alone uses
// esbuild (analogues-isolated-mount.tsx) and served from 127.0.0.1 with the captured SYNTHETIC replies
// (tests/fixtures/analogues-*.json); every request is answered by this script, and a POST only by its stub. At 1280
// and at 375 px (device emulation) it checks each state: the "not a forecast" caption and the -13..0 window note, every
// episode's date, the gap in a path that lacks a week (never drawn through), core and edge, no match, a short history,
// the commands of the missing and draft states, first-held versus reconstructed, stored reports with their labels and
// a record that does not verify (the live report stays), a target with no state (no diamond, no panel 1) and a Friday
// the file does not list (the calendar breaks there). Saving: no request before the click, one request per click,
// 201 then 200 with the first time, the stored list read again for the shown week (never the page's default), a
// failed re-read named, a report that changed meanwhile named, an unconfirmed answer never called "not stored", and
// 409 with the report still on the page. Across loads: only local requests, no page error, and 375 px
// never scrolls sideways. SECOND_ORDER_FRONTEND names a frontend folder with node_modules (default: this one);
// SECOND_ORDER_SHOTS a folder for screenshots (default: none).
import { spawn } from "node:child_process";
import { existsSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { createServer } from "node:http";
import { createRequire } from "node:module";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const frontend = resolve(process.env.SECOND_ORDER_FRONTEND ?? join(here, "../.."));
const fixtures = join(here, "../fixtures");
const shots = process.env.SECOND_ORDER_SHOTS ?? null;
const chromePath = [process.env.SECOND_ORDER_CHROME, "C:/Program Files/Google/Chrome/Application/chrome.exe",
  "C:/Program Files (x86)/Google/Chrome/Application/chrome.exe",
  "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "/usr/bin/google-chrome", "/usr/bin/chromium",
  "/usr/bin/chromium-browser"].find((path) => path && existsSync(path));
if (!chromePath) throw new Error("Chrome was not found; set SECOND_ORDER_CHROME to its executable.");
const esbuild = createRequire(join(frontend, "package.json"))("esbuild");

const fixture = (name) => JSON.parse(readFileSync(join(fixtures, `analogues-${name}.json`), "utf-8"));
const sleep = (ms) => new Promise((done) => setTimeout(done, ms));
const root = mkdtempSync(join(tmpdir(), "second-order-analogues-isolated-"));
const routed = process.argv.includes("--routed");
const site = routed ? join(frontend, "dist") : join(root, "site");
const assets = new Set(routed ? readdirSync(join(site, "assets")) : []);
const account = "u-5ca1ab1e0000a001";
const profile = join(root, "chrome");
const results = [];
const check = (name, ok, detail = "") => {
  results.push(ok);
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}${detail && !ok ? `  (${detail})` : ""}`);
};

if (!routed) await esbuild.build({
  entryPoints: [join(here, "analogues-isolated-mount.tsx")], bundle: true, outdir: site, entryNames: "app",
  format: "esm", jsx: "automatic", loader: { ".woff": "empty", ".woff2": "empty" }, logLevel: "error",
  nodePaths: [join(frontend, "node_modules")], define: { "import.meta.env.DEV": "false" },
});
if (!routed) writeFileSync(join(site, "index.html"), `<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><link rel="stylesheet" href="/app.css">
<title>Historical analogues (isolated check)</title></head><body><div id="root"></div>
<script type="module" src="/app.js"></script></body></html>`);

// The stub server: one view per load, and a queue of answers for the POST.
let view = { status: 200, body: fixture("view-ready") };
let byWeek = {};  // views for ?week=, when a check sets them
let posts = [];
const failures = [];  // error statuses served: Chrome logs each one as "Failed to load resource"
const server = createServer((request, response) => {
  const url = new URL(request.url, "http://127.0.0.1");
  const send = (status, body, type = "application/json") => {
    if (status >= 400) failures.push(status);
    response.writeHead(status, { "content-type": type });
    response.end(type === "application/json" ? JSON.stringify(body) : body);
  };
  if (routed) {
    if (url.pathname === "/api/session") return send(200, {
      contract: "user-api-0.5", mode: "accounts", state: "signed_in", expires_at: "2099-01-01T00:00:00+00:00",
      user: { user_id: account, role: "admin", username: "tester", display_name: "Synthetic admin" },
    });
    if (url.pathname === "/api/dossiers") return send(200, { dossiers: [] });
    if (url.pathname === "/api/fuels") return send(200, JSON.parse(readFileSync(join(fixtures, "fuels-view.json"))));
    if (url.pathname === "/api/fuels/weekly") {
      return send(200, JSON.parse(readFileSync(join(fixtures, "fuels-weekly-series.json"))));
    }
    if (url.pathname.startsWith("/api/analogues/") && request.headers["x-second-order-account"] !== account) {
      return send(401, { detail: "Missing or stale administrator binding" });
    }
    if (url.pathname.startsWith("/assets/")) {
      const name = url.pathname.slice("/assets/".length);
      if (!assets.has(name)) return send(404, {});
      const mime = { js: "text/javascript", css: "text/css", woff2: "font/woff2", woff: "font/woff", svg: "image/svg+xml" };
      return send(200, readFileSync(join(site, "assets", name)), mime[name.split(".").pop()] ?? "application/octet-stream");
    }
  }
  if (url.pathname === "/api/analogues/WDISTUS1" && request.method === "GET") {
    const own = byWeek[url.searchParams.get("week")] ?? view;
    return send(own.status, own.body);
  }
  if (url.pathname === "/api/analogues/WDISTUS1/reports" && request.method === "POST") {
    const next = posts.shift();
    if (next?.after) byWeek = { ...byWeek, ...next.after };
    return next ? send(next.status, next.body) : send(500, { detail: "no stub" });
  }
  if (url.pathname === "/app.js") return send(200, readFileSync(join(site, "app.js")), "text/javascript");
  if (url.pathname === "/app.css") return send(200, readFileSync(join(site, "app.css")), "text/css");
  return send(200, readFileSync(join(site, "index.html")), "text/html");
});
await new Promise((done) => server.listen(0, "127.0.0.1", done));
const base = `http://127.0.0.1:${server.address().port}`;

const chrome = spawn(chromePath, ["--headless=new", "--remote-debugging-port=0", `--user-data-dir=${profile}`,
  "--no-first-run", "--disable-gpu", "about:blank"], { stdio: "ignore" });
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
ws.addEventListener("message", (event) => {
  const message = JSON.parse(event.data);
  if (message.id && pending.has(message.id)) {
    pending.get(message.id)(message);
    pending.delete(message.id);
  } else if (message.method === "Network.requestWillBeSent") {
    requests.push({ method: message.params.request.method, url: message.params.request.url });
  } else if (message.method === "Runtime.exceptionThrown") {
    errors.push(message.params.exceptionDetails.exception?.description ?? message.params.exceptionDetails.text);
  } else if (message.method === "Log.entryAdded" && message.params.entry.level === "error") {
    errors.push(message.params.entry.text);
  }
});
const send = (method, params = {}) => new Promise((done, fail) => {
  const id = ++counter;
  pending.set(id, (message) => (message.error ? fail(new Error(message.error.message)) : done(message.result)));
  ws.send(JSON.stringify({ id, method, params }));
});
const evaluate = async (expression) =>
  (await send("Runtime.evaluate", { expression, returnByValue: true, awaitPromise: true })).result.value;
const waitFor = async (expression, timeout = 20000) => {
  for (const start = Date.now(); Date.now() - start < timeout; await sleep(60)) if (await evaluate(expression)) return true;
  return false;
};
const text = () => evaluate("document.body.innerText");
const has = async (words) => (await text()).includes(words);
const sizes = { 1280: { width: 1280, height: 900, deviceScaleFactor: 1, mobile: false },
  375: { width: 375, height: 812, deviceScaleFactor: 2, mobile: true } };
const load = async (name, width, status = 200) => {
  view = { status, body: fixture(`view-${name}`) };
  byWeek = {};
  await send("Emulation.setDeviceMetricsOverride", sizes[width]);
  await send("Page.navigate", { url: `${base}/fuels/analogues` });
  return waitFor("document.querySelector('.an-page h1') !== null");
};
const shot = async (name) => {
  if (!shots) return;
  mkdirSync(shots, { recursive: true });
  const { data } = await send("Page.captureScreenshot", { format: "png", captureBeyondViewport: false });
  writeFileSync(join(shots, `${name}.png`), Buffer.from(data, "base64"));
};
const noOverflow = () => evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1");

try {
  await send("Page.enable"); await send("Runtime.enable"); await send("Network.enable"); await send("Log.enable");
  const ready = fixture("view-ready");
  const gap = fixture("view-gap");
  if (routed) {
    // The distillate file is one week newer than the page's shared week. No fallback to a different week.
    byWeek = { "2026-11-13": { status: 404, body: { detail: "Synthetic week outside this history" } } };
    await send("Emulation.setDeviceMetricsOverride", sizes[375]);
    await send("Page.navigate", { url: `${base}/fuels#weekly` });
    const link = "#weekly [data-tile=distillate_stocks] a[href='/fuels/analogues?week=2026-11-13']";
    const found = await waitFor(`document.querySelector(${JSON.stringify(link)}) !== null`);
    check("375: only the distillate tile links to its own week", found
      && await evaluate(`document.querySelectorAll("#weekly a[href^='/fuels/analogues']").length === 1`));
    if (found) await evaluate(`document.querySelector(${JSON.stringify(link)}).click()`);
    check("375: the requested week is unavailable and Fuels stays active", found
      && await waitFor("document.body.innerText.includes('Synthetic week outside this history')")
      && await evaluate(`!!document.querySelector("a[aria-current=page][href='/fuels']")`) && await noOverflow());
    check("a missing pinned week offers an explicit way to read the available history",
      await evaluate(`!!document.querySelector(".an-page a[href='/fuels/analogues']")`));
    const reads = () => requests.filter((r) => r.url.startsWith(`${base}/api/analogues/`)).length;
    const before = reads();
    await send("Page.navigate", { url: `${base}/fuels/analogues?week=bad` });
    check("a malformed week shows Not Found without reading a report",
      await waitFor("!!document.querySelector('#missing-title')") && reads() === before);
  }
  for (const width of [1280, 375]) {
    const posted = requests.filter((request) => request.method === "POST").length;
    check(`${width}: the ready report loads`, await load("ready", width));
    check(`${width}: the caption says "not a forecast"`, await has("not a forecast"));
    check(`${width}: the window note says -13 to 0 includes week 0`, await has("Weeks -13 to 0 are 14 weeks"));
    const labels = ready.report.result.episodes.map((episode) => episode.label);
    const shown = await text();
    check(`${width}: every episode's date is shown`, labels.every((label) => shown.includes(label)),
      labels.filter((label) => !shown.includes(label)).join(", "));
    check(`${width}: core and edge both drawn`, await evaluate(`(() => {
      const lines = [...document.querySelectorAll("svg")[0].querySelectorAll("polyline[stroke='#007f9e']")];
      const opacity = new Set(lines.map((line) => line.getAttribute("opacity")));
      return opacity.has("0.9") && opacity.has("0.5"); })()`));
    check(`${width}: the target lane is held at the time, the past reconstructed`,
      await has("HELD AT THE TIME") && await has("revised after it was first held") && await has("RECONSTRUCTED"));
    check(`${width}: the newer weeks are named with their commands`,
      await has("2 weeks after the long history's last week") && await has("fuels long-history --series WDISTUS1"));
    check(`${width}: the save button is shown and loading posted nothing`, await has("Save this report")
      && requests.filter((request) => request.method === "POST").length === posted);
    check(`${width}: the page does not scroll sideways`, await noOverflow());
    await shot(`ready-${width}`);

    check(`${width}: the gap report loads`, await load("gap", width));
    check(`${width}: now's line is broken at week -5, never drawn through`, await evaluate(`(() => {
      const panel = document.querySelectorAll("svg")[0];
      const red = panel.querySelectorAll("polyline[stroke='#a33a20']");
      const marks = [...panel.querySelectorAll(".an-gap-mark title")].map((t) => t.textContent);
      return red.length === 2 && marks.some((m) => m.startsWith("Now, week -5")); })()`));
    check(`${width}: the path line names the week not compared`, await has("Weeks not compared: week -5"));
    check(`${width}: the path cross-check is unavailable with its reason`,
      await has("C. Path is unavailable: the target's 13-week path"));
    const gapText = await text();
    check(`${width}: the gap report's episodes are shown`, gap.report.result.episodes
      .every((episode) => gapText.includes(episode.label)));
    check(`${width}: the calendar breaks at the Friday the file does not list`, await evaluate(`[...document
      .querySelectorAll(".an-gap-mark title")].some((t) => t.textContent.includes("the file does not list this Friday"))`));
    check(`${width}: the page does not scroll sideways (gap)`, await noOverflow());
    await shot(`gap-${width}`);

    check(`${width}: no match loads`, await load("no-match", width));
    check(`${width}: the nearest week is drawn and named`, await has("No credible analogue")
      && await evaluate(`[...document.querySelectorAll("svg text")].some((t) => t.textContent.startsWith("nearest, outside the bands"))`));
    check(`${width}: no match does not scroll sideways`, await noOverflow());
    check(`${width}: a short history says so`, await load("short", width) && await has("the history is too short")
      && await noOverflow());
    check(`${width}: the missing state gives the command`, await load("missing", width)
      && await has("python -m second_order fuels long-history --series WDISTUS1") && await noOverflow());
    check(`${width}: the draft state gives the command (409)`, await load("draft", width, 409)
      && await has("python -m second_order analogues calibrate --series WDISTUS1") && await noOverflow());
    check(`${width}: a target with no state loads`, await load("not-computable", width)
      && await has("cannot be computed"));
    check(`${width}: no state: no diamond, no aligned panel, a titled mark instead`, await evaluate(`(() => {
      const svgs = document.querySelectorAll("svg");
      const marks = [...document.querySelectorAll(".an-gap-mark title")].map((t) => t.textContent);
      return svgs.length === 1 && !svgs[0].querySelector("path[fill='#a33a20']")
        && marks.some((m) => m.startsWith("Now: no state is computed")); })()`) && await noOverflow());
    await shot(`not-computable-${width}`);

    check(`${width}: stored reports load`, await load("stored", width));
    check(`${width}: earlier and current are labelled, with what differs`, await has("EARLIER") && await has("CURRENT")
      && await has("differs: long history, report as computed now"));
    check(`${width}: isolated parallels have no summary row`, !(await has("Episodes: median (range)")));
    check(`${width}: the page does not scroll sideways (stored)`, await noOverflow());
    await shot(`stored-${width}`);

    check(`${width}: a record that does not verify loads`, await load("stored-problem", width));
    check(`${width}: the stored list is withheld and the live report stands`,
      await has("Stored reports are withheld") && await has("kept and not overwritten") && await has("Past episodes that looked like"));
    posts = [{ status: 409, body: fixture("post-conflict") }];
    await evaluate("[...document.querySelectorAll('button')].find((b) => b.textContent === 'Save this report').click()");
    check(`${width}: a 409 save says so and the report stays`, await waitFor(
      "document.body.innerText.includes('Not stored:') && document.body.innerText.includes('Past episodes that looked like')"));
    await evaluate("document.querySelector('.an-stored').scrollIntoView()");
    await shot(`stored-problem-${width}`);
  }

  // Saving on the ready report, loaded with no week: one request per click; 201, the stored list read again for the
  // shown week (the default view would still list nothing); then 200 with the first time in the status line.
  const created = fixture("post-created");
  const reused = fixture("post-reused");
  const target = ready.report.target.week;
  const withRecord = (report = ready.report) => ({ status: 200, body: { ...ready, report, stored: [{
    record_id: created.record_id, computed_at: created.computed_at, standing: "current", differs: [], report }] } });
  const click = (times = 1) => evaluate(`(() => { const b = [...document.querySelectorAll("button")]
    .find((b) => b.textContent === "Save this report"); for (let i = 0; i < ${times}; i++) b.click(); })()`);
  const posts0 = () => requests.filter((request) => request.method === "POST").length;
  const status = () => evaluate("document.querySelector('[role=status]').textContent");
  await load("ready", 1280);
  posts = [{ status: 201, body: created, after: { [target]: withRecord() } }, { status: 200, body: reused }];
  const before = posts0();
  await click(2);  // two clicks in one task: one request
  check("1280: 201 stores and the list, read again for the shown week, shows it as current", await waitFor(
    "document.body.innerText.includes('Stored as a new record.') && document.body.innerText.includes('CURRENT')")
    && requests.some((request) => request.url === `${base}/api/analogues/WDISTUS1?week=${target}`));
  check("1280: two clicks in one task sent one request", posts0() === before + 1);
  await click();
  check("1280: 200 says already stored, with the first time, in the status line", await waitFor(
    `document.querySelector('[role=status]').textContent.includes('Already stored')`)
    && (await status()).includes(`first computed ${created.computed_at}`));
  check("1280: one request per click", posts0() === before + 2);

  await load("ready", 1280);
  posts = [{ status: 500, body: "not json" }];
  await click();
  check("1280: an unconfirmed answer is not called 'not stored', and the list is read again", await waitFor(
    "document.querySelector('[role=status]').textContent.startsWith('Whether a record was written is not confirmed')")
    && !(await status()).includes("Not stored") && await has("Past episodes that looked like"));

  await load("ready", 1280);
  posts = [{ status: 201, body: created, after: { [target]: { status: 409, body: fixture("view-draft") } } }];
  await click();
  check("1280: a failed re-read is named and the report stays", await waitFor(
    "document.body.innerText.includes('The stored list could not be read again')")
    && await has(ready.report.result.words));

  await load("ready", 1280);
  const changed = { ...ready.report, result: { ...ready.report.result, words: `${ready.report.result.words} (recomputed)` } };
  posts = [{ status: 201, body: created, after: { [target]: withRecord(changed) } }];
  await click();
  check("1280: a report that changed meanwhile is named; the shown report stays", await waitFor(
    "document.body.innerText.includes('The report as computed now differs from the one shown')")
    && await evaluate(`document.querySelector(".an-lede").textContent === ${JSON.stringify(ready.report.result.words)}`));
  const network = requests.filter((request) => !request.url.startsWith("data:"));  // inline images of styles.css
  check("no request left this server", network.length > 0 && network.every((request) => request.url.startsWith(base)),
    network.filter((request) => !request.url.startsWith(base)).map((request) => request.url).join(", "));
  const logged = errors.map((e) => /^Failed to load resource: the server responded with a status of (\d+) /.exec(e)?.[1]);
  const sorted = (items) => [...items].map(String).sort().join(",");
  check("each error status served is logged once, and no other page error", logged.every(Boolean)
    && sorted(logged) === sorted(failures), `${sorted(failures)} served; ${errors.join(" | ")}`);
} finally {
  ws.close();
  chrome.kill();
  server.close();
  await sleep(300);
  rmSync(root, { recursive: true, force: true, maxRetries: 5 });
}
const failed = results.filter((ok) => !ok).length;
console.log(`${results.length - failed} passed, ${failed} failed`);
process.exit(failed ? 1 : 0);
