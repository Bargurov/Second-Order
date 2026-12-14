// Browser check of the fuels page's freshness line and stale-data notice (spec 0.5.62), against
// tests/review_browser_server.py serving a new, empty folder with --fuels synthetic (a SYNTHETIC EIA-shaped snapshot
// retrieved 6 Nov 2026 and a SYNTHETIC note bound to it; see tests/fuels_fakes.py). No real price, no data/ folder and
// no EIA request is involved. The page clock is pinned to 18 Nov 2026, 12:00 UTC before the first load. On the old
// snapshot it checks the line's two dates and the notice (12 days, the exact command), the copy button (the clipboard
// holds exactly the command; "Copied" for about two seconds, announced politely; without a clipboard the command is
// selected and the page says so), the note bound as current, and 375 px without sideways scrolling. Then the fake's
// successful refresh (the real importer against the fake EIA) writes a snapshot retrieved that morning: the notice and
// the button are gone, the line reads current, the refresh log shows the new snapshot and the note reads earlier.
// Across the loads: only local requests, no write request, no page error and no banned phrase.
// SECOND_ORDER_FUELS_SCREENS=<folder> (or a first argument) saves screenshots of the barrel card at 1280 and 375 px, with
// and without the notice (not a check).
import { spawn } from "node:child_process";
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { createServer } from "node:net";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const repo = resolve(dirname(fileURLToPath(import.meta.url)), "../../..");
const python = process.env.SECOND_ORDER_PYTHON ?? "python";
const screensArg = process.env.SECOND_ORDER_FUELS_SCREENS ?? process.argv[2];
const screens = screensArg ? resolve(screensArg) : undefined;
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
const root = mkdtempSync(join(tmpdir(), "second-order-fuels-freshness-check-"));
const served = join(root, "served");
const snapshots = join(served, "fuels-snapshots");
const profile = join(root, "chrome");
const children = [];
const results = [];
const check = (name, ok, detail = "") => {
  results.push(ok);
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}${detail && !ok ? `  (${detail})` : ""}`);
};
const lower = (value) => value.toLowerCase().replace(/\s+/g, " ");
const squash = (value) => String(value ?? "").replace(/\s+/g, " ").trim();
// Affirmative recommendation and price-direction phrasings (the copper-tools list), plus the word "today".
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
const COMMAND = "python -m second_order fuels refresh";
const NOTICE = "Saved prices: this page shows the figures from the refresh on 6 Nov 2026, 12 days ago. It never fetches "
  + "prices itself. To update them, run the refresh command:";

// The page clock: Date with no argument and Date.now() give this instant; every other form of Date passes through.
const PINNED = "2026-11-18T12:00:00.000Z";
const PIN_CLOCK = `(() => {
  const fixed = ${Date.parse(PINNED)};
  const RealDate = Date;
  class PinnedDate extends RealDate {
    constructor(...args) { if (args.length === 0) super(fixed); else super(...args); }
    static now() { return fixed; }
  }
  globalThis.Date = PinnedDate;
})();`;

async function startServer(port) {
  const server = spawn(python, [join(repo, "tests/review_browser_server.py"), "--root", served, "--port", String(port),
    "--fuels", "synthetic"], { cwd: repo, stdio: ["ignore", "inherit", "inherit"] });
  children.push(server);
  for (let i = 0; i < 300; i++) {
    try { if ((await fetch(`http://127.0.0.1:${port}/api/fuels`)).ok) return server; } catch { /* starting */ }
    await sleep(200);
  }
  throw new Error("The review server did not start.");
}

try {
  check("the phrasing scan flags affirmative phrasings and the word today, and passes the notice's words",
    affirmative(NOTICE).length === 0 &&
    ["PRICES WILL RISE", "the upside case", "time to sell", "Brent today"].every((phrase) => affirmative(phrase).length > 0));

  mkdirSync(served);
  const port = await freePort();
  const base = `http://127.0.0.1:${port}`;
  await startServer(port);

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
  const send = (method, params = {}) => new Promise((done, fail) => {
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
  // Before the first navigation: the pinned clock, a focused page (the clipboard needs focus) and the clipboard grant.
  await send("Page.addScriptToEvaluateOnNewDocument", { source: PIN_CLOCK });
  await send("Emulation.setFocusEmulationEnabled", { enabled: true });
  await send("Browser.grantPermissions", { origin: base, permissions: ["clipboardReadWrite", "clipboardSanitizedWrite"] });
  await send("Emulation.setDeviceMetricsOverride", { width: 1280, height: 900, deviceScaleFactor: 1, mobile: false });

  const q = JSON.stringify;
  const pageReady = `!!document.querySelector('article.fu-page .fu-barrel-card svg[role="img"], article.fu-page .fu-problem')`;
  const texts = [];  // The text of every load of the page, for the banned-phrase scan.
  const load = async () => {
    await send("Page.navigate", { url: `${base}/fuels` });
    const ready = await waitFor(pageReady);
    await sleep(250);
    texts.push(await evaluate(`document.querySelector("article.fu-page")?.textContent ?? ""`));
    return ready;
  };
  const sideways = () => evaluate(`document.documentElement.scrollWidth - document.documentElement.clientWidth`);
  const STATE = `(() => { const card = document.querySelector("figure.fu-barrel-card");
    const line = document.querySelector("p.fu-freshness"); const notice = document.querySelector(".fu-stale");
    const times = [...(line?.querySelectorAll("time") ?? [])];
    const frame = card?.querySelector(".fu-barrel-frame");
    const before = (a, b) => !!a && !!b && (a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING) !== 0;
    const button = notice?.querySelector("button");
    const status = notice?.querySelector("[aria-live]");
    return { line: line?.textContent ?? "", state: line?.dataset.freshness ?? "",
      times: times.map((t) => [t.getAttribute("datetime"), t.textContent]),
      inCard: !!line && card?.contains(line) && (!notice || card.contains(notice)),
      aboveFrame: before(line, frame) && (!notice || before(notice, frame)),
      notice: notice ? { text: notice.textContent, role: notice.getAttribute("role"), data: notice.dataset.freshness,
        head: notice.querySelector("p")?.textContent ?? "", code: notice.querySelector("code")?.textContent ?? null,
        button: button?.textContent ?? null, type: button?.getAttribute("type") ?? null,
        live: status?.getAttribute("aria-live") ?? null, status: status?.textContent ?? null } : null,
      buttons: [...document.querySelectorAll("article.fu-page button")].map((b) => b.closest(".fu-stale") ? "copy" : b.className),
      dates: document.querySelector("#barrel .fu-dates")?.textContent ?? "" }; })()`;

  /** A screenshot of the barrel card alone at 1280 and at 375 px, each under a watchdog; not a pass/fail check. */
  const captureCard = async (state) => {
    if (!screens) return;
    mkdirSync(screens, { recursive: true });
    for (const [label, width, height, mobile] of [["1280", 1280, 900, false], ["375", 375, 812, true]]) {
      try {
        await send("Emulation.setDeviceMetricsOverride", { width, height, deviceScaleFactor: 1, mobile });
        await sleep(200);
        // Scrolled so the card sits below the sticky section nav, which would otherwise cover its top.
        await evaluate(`window.scrollTo(0, Math.max(0, document.querySelector("figure.fu-barrel-card").getBoundingClientRect().top
          + scrollY - 140)); true`);
        await sleep(3200);  // The load animation runs about 2.6 s.
        const box = await evaluate(`(() => { const r = document.querySelector("figure.fu-barrel-card").getBoundingClientRect();
          return { x: Math.max(0, r.left + scrollX - 12), y: Math.max(0, r.top + scrollY - 12), width: r.width + 24, height: r.height + 24 }; })()`);
        const shot = await Promise.race([send("Page.captureScreenshot", { format: "png", captureBeyondViewport: true,
          clip: { ...box, scale: 1 } }), sleep(20000).then(() => { throw new Error("screenshot watchdog"); })]);
        const file = join(screens, `fuels-freshness-${state}-${label}.png`);
        writeFileSync(file, Buffer.from(shot.data, "base64"));
        console.log(`NOTE  screenshot ${file}`);
      } catch (error) { console.log(`NOTE  no screenshot for ${state} at ${label}: ${error.message}`); }
    }
    await send("Emulation.setDeviceMetricsOverride", { width: 1280, height: 900, deviceScaleFactor: 1, mobile: false });
  };
  /** Click an element with a real mouse press and release at its centre, after scrolling it into view. */
  const click = async (selector) => {
    const point = await evaluate(`(() => { const e = document.querySelector(${q(selector)}); if (!e) return null;
      e.scrollIntoView({ block: "center" }); const r = e.getBoundingClientRect();
      return { x: r.left + r.width / 2, y: r.top + r.height / 2 }; })()`);
    if (!point) return false;
    for (const type of ["mousePressed", "mouseReleased"]) {
      await send("Input.dispatchMouseEvent", { type, x: point.x, y: point.y, button: "left", clickCount: 1 });
    }
    return true;
  };

  // 0. The pinned clock.
  check("the page loads", await load());
  const clock = await evaluate(`({ now: new Date().toISOString(), stamp: Date.now(), other: new Date(0).getTime(),
    parsed: new Date("2026-11-06T14:00:00Z").getTime(), utc: Date.UTC(2026, 10, 6) })`);
  check("the page clock reads 18 Nov 2026, 12:00 UTC, and other forms of Date pass through",
    clock.now === PINNED && clock.stamp === Date.parse(PINNED) && clock.other === 0 &&
    clock.parsed === Date.parse("2026-11-06T14:00:00Z") && clock.utc === Date.UTC(2026, 10, 6), JSON.stringify(clock));

  // 1. The old snapshot (retrieved 6 Nov 2026), 12 days before the clock.
  const old = await evaluate(STATE);
  const oldDetail = JSON.stringify(old).slice(0, 700);
  check("the line reads Prices as of 3 Nov 2026 · retrieved 6 Nov 2026, marked due",
    squash(old.line) === "Prices as of 3 Nov 2026 · retrieved 6 Nov 2026" && old.state === "due", oldDetail);
  check("its two dates are separate time elements: the observation date and the retrieval instant",
    JSON.stringify(old.times) === JSON.stringify([["2026-11-03", "3 Nov 2026"], ["2026-11-06T14:00:00.000Z", "6 Nov 2026"]]), oldDetail);
  check("the line and the notice sit inside the barrel card, above the barrel's frame", old.inCard && old.aboveFrame, oldDetail);
  check("the hero's dates line keeps the publication date only; the retrieval day appears once, in the line",
    squash(old.dates) === "publication date not given by EIA", old.dates);
  check("the notice is a note naming the refresh day, 12 days ago, that the page never fetches, and the exact command",
    !!old.notice && old.notice.role === "note" && old.notice.data === "notice" && squash(old.notice.head) === NOTICE &&
    old.notice.code === COMMAND, oldDetail);
  check("the only button in the page is the notice's Copy command button",
    JSON.stringify(old.buttons) === JSON.stringify(["copy"]) && old.notice?.button === "Copy command" && old.notice?.type === "button" &&
    old.notice?.live === "polite" && squash(old.notice?.status) === "", oldDetail);

  // 2. The copy button: the clipboard then holds exactly the command; "Copied" for about two seconds.
  check("the copy button is clicked", await click(".fu-stale button"));
  const copied = await waitFor(`document.querySelector(".fu-stale button")?.textContent === "Copied"`, 3000);
  const seenCopied = Date.now();
  const clipboard = await evaluate(`navigator.clipboard.readText().catch((error) => "ERROR " + error.message)`);
  const announced = await evaluate(`document.querySelector(".fu-stale [aria-live]")?.textContent ?? ""`);
  check("the clipboard holds exactly the refresh command", clipboard === COMMAND, q(clipboard));
  check("the button reads Copied, and the polite live region announces it", copied && announced === "Copied", announced);
  const reverted = await waitFor(`document.querySelector(".fu-stale button")?.textContent === "Copy command"`, 5000);
  const held = Date.now() - seenCopied;
  check("after about two seconds the button reads Copy command again and the live region is empty",
    reverted && held >= 1200 && held <= 3500 && await evaluate(`document.querySelector(".fu-stale [aria-live]")?.textContent ?? "x"`) === "",
    `${held} ms`);
  const page = await evaluate(`document.querySelector("article.fu-page")?.textContent ?? ""`);
  check("the page still names the command and fetched nothing on the click",
    page.includes(COMMAND) && requests.every((r) => r.url.startsWith(base) || /^(data|about):/.test(r.url)));

  // 2b. No clipboard: the command is selected and the page says to copy it.
  await load();
  await evaluate(`Object.defineProperty(navigator, "clipboard", { value: undefined, configurable: true }); true`);
  await click(".fu-stale button");
  const manual = await waitFor(`document.querySelector(".fu-stale [aria-live]")?.textContent === "Select the command and copy it"`, 3000);
  const selected = await evaluate(`String(getSelection())`);
  check("without a clipboard the command is selected and the page says to select and copy it",
    manual && selected === COMMAND && await evaluate(`document.querySelector(".fu-stale button")?.textContent`) === "Copy command",
    `${manual} ${q(selected)}`);

  // 3. The note is bound to the snapshot it was written for: current.
  await load();
  await evaluate(`document.querySelector("details.fu-more").open = true; true`);
  const noteRow = await evaluate(`(() => { const li = document.querySelector('ol.fu-notes li[data-note="1"]');
    return { state: li?.dataset.state ?? "", text: li?.textContent ?? "" }; })()`);
  check("the note's row in the Method reads current", noteRow.state === "current" &&
    noteRow.text.includes("current: written for the prices shown"), JSON.stringify(noteRow));
  await captureCard("notice");

  // 4. 375 px with the notice shown.
  await send("Emulation.setDeviceMetricsOverride", { width: 375, height: 812, deviceScaleFactor: 2, mobile: true });
  await load();
  const narrow = await evaluate(`(() => { const line = document.querySelector("p.fu-freshness")?.getBoundingClientRect();
    const text = document.querySelector(".fu-hero-text")?.getBoundingClientRect();
    const notice = document.querySelector(".fu-stale")?.getBoundingClientRect();
    return { line: line?.top ?? null, text: text?.top ?? null, notice: !!notice, right: notice ? notice.right : null,
      width: innerWidth }; })()`);
  check("at 375 px the line and the notice come first in the barrel's row, above the hero text",
    narrow.line !== null && narrow.text !== null && narrow.notice && narrow.line < narrow.text, JSON.stringify(narrow));
  check("at 375 px with the notice shown nothing scrolls sideways",
    narrow.notice && await sideways() <= 0 && narrow.right <= narrow.width,
    `${await sideways()} ${JSON.stringify(narrow)}`);
  await send("Emulation.setDeviceMetricsOverride", { width: 1280, height: 900, deviceScaleFactor: 1, mobile: false });

  // 5. A successful refresh: the real importer against the fake EIA, retrieved that morning.
  const written = await new Promise((done) => spawn(python, [join(repo, "tests/fuels_fakes.py"), "snapshot", snapshots,
    "--retrieved", "2026-11-18T10:00:00+00:00"], { cwd: repo, stdio: ["ignore", "ignore", "inherit"] }).on("exit", done));
  check("the fake's refresh writes a snapshot retrieved 18 Nov 2026, 10:00 UTC", written === 0, String(written));
  await load();
  const fresh = await evaluate(STATE);
  const freshDetail = JSON.stringify(fresh).slice(0, 700);
  check("after the refresh the notice is gone and no button is in the page",
    fresh.notice === null && fresh.buttons.length === 0, freshDetail);
  check("the line reads retrieved 18 Nov 2026, marked current",
    squash(fresh.line) === "Prices as of 3 Nov 2026 · retrieved 18 Nov 2026" && fresh.state === "current" &&
    fresh.times[1]?.[0] === "2026-11-18T10:00:00.000Z", freshDetail);
  await evaluate(`document.querySelector("details.fu-more").open = true; true`);
  const log = await evaluate(`[...document.querySelectorAll("details.fu-more tr[data-snapshot]")].map((tr) => tr.textContent)`);
  check("the refresh log lists both snapshots and shows the new one",
    log.length === 2 && log.some((row) => row.includes("18 Nov 2026, 10:00 UTC") && row.includes("· shown")) &&
    log.some((row) => row.includes("6 Nov 2026, 14:00 UTC") && !row.includes("shown")), JSON.stringify(log));
  const bound = await evaluate(`(() => { const li = document.querySelector('ol.fu-notes li[data-note="1"]');
    return { state: li?.dataset.state ?? "", text: li?.textContent ?? "",
      refreshed: document.querySelector("#barrel .fu-refreshed")?.textContent ?? "" }; })()`);
  check("the note stays bound to its snapshot: its row reads earlier: written for an earlier refresh",
    bound.state === "earlier" && bound.text.includes("earlier: written for an earlier refresh") &&
    bound.refreshed.startsWith("Prices have been refreshed since this note"), JSON.stringify(bound));
  await captureCard("current");

  // 6. Across the loads.
  const found = texts.flatMap((text) => affirmative(text));
  check("no page load contains today or a banned phrase", found.length === 0, [...new Set(found)].join());
  const outside = requests.filter((r) => !r.url.startsWith(base) && !r.url.startsWith("data:") && !r.url.startsWith("about:"));
  check("every request the page made went to the local server, none to a provider", requests.length > 0 && outside.length === 0,
    outside.map((r) => r.url).join());
  const writes = requests.filter((r) => r.method !== "GET" && r.method !== "HEAD");
  check("the page makes no write request", writes.length === 0, writes.map((r) => r.url).join());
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
