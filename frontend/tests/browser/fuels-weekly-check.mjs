// Browser check of the Weekly section of the fuels page (/fuels#weekly), against tests/review_browser_server.py serving a
// new, empty folder with --fuels synthetic --fuels-weekly synthetic (SYNTHETIC EIA-shaped weekly figures; see
// tests/fuels_weekly_fakes.py). No real figure, no data/ folder and no EIA request is involved. It checks the four tiles
// with their dates line, the range on the two stock tiles only, the closed expansion and what it holds when opened, the
// distillate wording, the missing state beside the price sections, then each state in place (a refused series, a series
// behind, a null latest, a gap in a reference year, a capacity week EIA gave no value for, utilization ending a year
// before capacity with capacity held, not held or null on its weeks, a price file in the weekly folder), that every
// table's column heads sit above their values at 1280 and 375 px, and across the loads: only local requests, no write
// request, no page error, 375 px does not scroll sideways and no banned phrase appears. The page clock is pinned to
// 17 Nov 2026, 12:00 UTC, a day after the weekly world's retrieval (16 Nov) and 11 days after the price snapshot's (6 Nov),
// so the freshness line (0.5.62) is due and the saved-prices notice is on every load, whatever day the check runs; the
// Weekly section itself reads no clock.
import { spawn } from "node:child_process";
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync } from "node:fs";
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

const sleep = (ms) => new Promise((done) => setTimeout(done, ms));
const freePort = () => new Promise((done) => {
  const server = createServer().listen(0, "127.0.0.1", () => { const { port } = server.address(); server.close(() => done(port)); });
});
const root = mkdtempSync(join(tmpdir(), "second-order-fuels-weekly-check-"));
const served = join(root, "served");
const weekly = join(served, "fuels-weekly");
const profile = join(root, "chrome");
const children = [];
const results = [];
const check = (name, ok, detail = "") => {
  results.push(ok);
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}${detail && !ok ? `  (${detail})` : ""}`);
};
const lower = (value) => value.toLowerCase().replace(/\s+/g, " ");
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
// The page clock: Date with no argument and Date.now() give this instant; every other form of Date passes through.
const PINNED = "2026-11-17T12:00:00.000Z";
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
    "--fuels", "synthetic", "--fuels-weekly", "synthetic"], { cwd: repo, stdio: ["ignore", "inherit", "inherit"] });
  children.push(server);
  for (let i = 0; i < 300; i++) {
    try { if ((await fetch(`http://127.0.0.1:${port}/api/fuels`)).ok) return server; } catch { /* starting */ }
    await sleep(200);
  }
  throw new Error("The review server did not start.");
}

try {
  check("the phrasing scan flags affirmative phrasings and the word today, and passes the lines that name what they deny",
    affirmative("The range is not a reconstruction of EIA's chart. No price view.").length === 0 &&
    ["PRICES WILL RISE", "the upside case", "time to sell", "stocks today"].every((phrase) => affirmative(phrase).length > 0));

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
  await send("Page.addScriptToEvaluateOnNewDocument", { source: PIN_CLOCK });  // before the first navigation
  await send("Emulation.setDeviceMetricsOverride", { width: 1280, height: 900, deviceScaleFactor: 1, mobile: false });

  const texts = [];  // The text of every load of the page, for the banned-phrase scan.
  /** Load /fuels and wait until the price page and the Weekly section have both left their loading state. */
  const load = async () => {
    await send("Page.navigate", { url: `${base}/fuels` });
    const ready = await waitFor(`!!document.querySelector("article.fu-page") && !!document.querySelector("#weekly[data-snapshot]")
      && !document.querySelector("#weekly[aria-busy]")`);
    await sleep(250);
    texts.push(await evaluate(`document.querySelector("article.fu-page")?.textContent ?? ""`));
    return ready;
  };
  const fake = (...args) => new Promise((done) => spawn(python, [join(repo, "tests/fuels_weekly_fakes.py"), ...args],
    { cwd: repo, stdio: ["ignore", "ignore", "inherit"] }).on("close", done));
  /** Empty the weekly folder, so exactly one snapshot is there, then write the fake's snapshot into it. */
  const swap = async (command, ...extra) => {
    rmSync(weekly, { recursive: true, force: true });
    return await fake(command, weekly, ...extra);
  };
  const text = async (selector) => evaluate(`document.querySelector(${JSON.stringify(selector)})?.textContent ?? ""`);
  const SECTION = `(() => { const s = document.querySelector("#weekly");
    return { state: s?.dataset.snapshot ?? "", text: s?.textContent ?? "",
      tiles: [...(s?.querySelectorAll("li.fw-tile") ?? [])].map((e) => e.dataset.tile) }; })()`;
  const TILE = (role) => `document.querySelector('#weekly li.fw-tile[data-tile="${role}"]')`;
  const tile = (role, field = "textContent") => evaluate(`${TILE(role)}?.${field} ?? ""`);
  const TILES = ["utilization", "gross_inputs", "gasoline_stocks", "distillate_stocks"];
  const sideways = () => evaluate(`document.documentElement.scrollWidth - document.documentElement.clientWidth`);
  const pricesRender = () => evaluate(`!!document.querySelector("#prices .fu-tile") && !!document.querySelector(".fu-barrel-card svg")`);
  /** The opened section's tables: per column, the head and each value share one alignment, and the head's text edge
   * meets the value's (right edges in a right-aligned column, left edges otherwise) within a pixel. An indented part
   * row's label is left out of the edge test: its indent is the hierarchy, not an offset. */
  const ALIGNMENT = `(() => {
    const text = (e) => { const r = document.createRange(); r.selectNodeContents(e); return r.getBoundingClientRect(); };
    const tables = [...document.querySelectorAll("#weekly details table")];
    const off = [];
    const right = {};
    for (const table of tables) {
      const wrap = table.closest("[data-range-table]")?.dataset.rangeTable ?? table.closest("[data-table]")?.dataset.table;
      const heads = [...table.querySelectorAll("thead tr:first-child > th")];
      right[wrap] = heads.filter((h) => getComputedStyle(h).textAlign === "right").map((h) => h.textContent).join("|");
      for (const row of table.querySelectorAll("tbody tr")) {
        [...row.children].forEach((cell, i) => {
          const head = heads[i];
          if (!head || cell.textContent.trim() === "") return;
          const ha = getComputedStyle(head).textAlign, ca = getComputedStyle(cell).textAlign;
          const indented = cell.tagName === "TH" && row.classList.contains("fw-part");
          const gap = ca === "right" ? Math.abs(text(head).right - text(cell).right) : Math.abs(text(head).left - text(cell).left);
          if (ha !== ca || (!indented && gap > 1)) off.push(wrap + " " + head.textContent + ": head " + ha + ", value " + ca + ", " + gap.toFixed(1) + " px");
        });
      }
    }
    return { tables: tables.length, off: [...new Set(off)].slice(0, 8), right };
  })()`;
  const aligned = (found) => found.tables === 4 && found.off.length === 0 && found.right.detail === "Latest|Week before" &&
    found.right.gasoline_stocks === "kb" && found.right.distillate_stocks === "kb" && found.right.history.split("|").length === 4;

  // 1. The positive snapshot: four tiles, each with value, change, week and dates.
  check("the fake writes the positive weekly snapshot", await swap("snapshot", "--variant", "positive") === 0);
  check("the page and the Weekly section load", await load());
  const clock = await evaluate(`(() => { const p = document.querySelector("figure.fu-barrel-card p.fu-freshness");
    return { now: new Date().toISOString(), line: (p?.textContent ?? "").replace(/\\s+/g, " ").trim(), state: p?.dataset.freshness ?? "",
      notice: [...document.querySelectorAll(".fu-stale")].map((e) => e.textContent.replace(/\\s+/g, " ").trim()),
      weekly: (document.querySelector(".fw-dates")?.textContent ?? "").replace(/\\s+/g, " ").trim() }; })()`);
  check("the page clock is pinned a day after the weekly retrieval: the prices, retrieved 11 days earlier, show the saved-prices notice once",
    clock.now === PINNED && clock.weekly.endsWith("retrieved 16 Nov 2026") && clock.state === "due" &&
    clock.line === "Prices as of 3 Nov 2026 · retrieved 6 Nov 2026" && clock.notice.length === 1 &&
    clock.notice[0].includes("the refresh on 6 Nov 2026, 11 days ago"), JSON.stringify(clock));
  const tiles = await evaluate(`[...document.querySelectorAll("#weekly li.fw-tile")].map((e) => ({ role: e.dataset.tile, state: e.dataset.state,
    value: e.querySelector(".fw-value")?.textContent ?? "", change: e.querySelector(".fw-change")?.textContent ?? "",
    when: e.querySelector(".fw-when")?.textContent ?? "", range: !!e.querySelector("[data-range]"),
    problem: e.querySelector(".fw-problem")?.textContent ?? "" }))`);
  const dates = (await text(".fw-dates")).replace(/\s+/g, " ").trim();
  const detail = JSON.stringify(tiles).slice(0, 700);
  check("the section holds four verified tiles in order, each with a value, a change and a computed-here line",
    tiles.map((t) => t.role).join() === TILES.join() && tiles.every((t) => t.state === "verified" && /\d/.test(t.value) &&
      /\d/.test(t.change) && t.when.includes("on the week") && t.problem === ""), detail);
  check("the utilization change is in pts, runs in kb/d, and the two stock changes carry build or draw",
    tiles[0].change.includes(" pts") && tiles[1].change.includes("kb/d") && !/build|draw/.test(tiles[0].change + tiles[1].change) &&
    tiles.slice(2).every((t) => /kb (build|draw)$/.test(t.change.trim())), detail);
  check("the dates line gives the week, 'publication date not known' and the retrieval day",
    /^Week ending Fri \d+ \w+ \d{4} · publication date not known · retrieved \d+ \w+ \d{4}$/.test(dates), dates);
  check("no tile names its own week when all four share the section's week",
    await evaluate(`document.querySelectorAll("#weekly [data-own-week]").length`) === 0);

  // 2. The range sits on the two stock tiles only.
  check("the range and its position are on the two stock tiles only",
    tiles.map((t) => t.range).join() === "false,false,true,true" &&
    /5-year range, same week/.test(await tile("gasoline_stocks", "querySelector('.fw-range')?.textContent")) &&
    /(below|within|above) the range/.test(await tile("gasoline_stocks", "querySelector('.fw-range')?.textContent")) &&
    /(below|within|above) the range/.test(await tile("distillate_stocks", "querySelector('.fw-range')?.textContent")),
    JSON.stringify(tiles.map((t) => t.range)));
  check("the range note says it is computed here and not a reconstruction of EIA's chart",
    (await text("#weekly .fw-season")).includes("computed here from EIA's weekly figures by this project's matching of weeks; not a reconstruction of EIA's chart"));

  // 3. The expansion: closed on load; opened it holds the detail, the range tables, the history and the method.
  check("the expansion is closed on load", await evaluate(`document.querySelector("#weekly details")?.open === false`));
  await evaluate(`document.querySelector("#weekly details > summary").click(); true`);
  check("the expansion opens", await evaluate(`document.querySelector("#weekly details")?.open === true`));
  const open = await evaluate(`(() => { const d = document.querySelector("#weekly details");
    const range = (r) => d.querySelector('[data-range-table="' + r + '"]');
    const dates = (r) => [...(range(r)?.querySelectorAll("tbody tr td:nth-child(2)") ?? [])].map((e) => e.textContent).filter((t) => t);
    return { detail: d.querySelectorAll('[data-table="detail"] tbody tr').length, history: d.querySelectorAll('[data-table="history"] tbody tr').length,
      gasoline: dates("gasoline_stocks"), distillate: dates("distillate_stocks"),
      method: d.querySelector(".fw-method")?.textContent ?? "", ids: [...d.querySelectorAll(".fw-ids a")].length,
      links: [...d.querySelectorAll(".fw-ids a")].every((a) => a.href.startsWith("https://www.eia.gov/")),
      credit: d.querySelector("[data-notice=credit]")?.textContent ?? "" }; })()`);
  const openDetail = JSON.stringify(open).slice(0, 600);
  check("opened: the detail table has eleven rows", open.detail === 11, openDetail);
  check("opened: each stock's range table has five full dates",
    open.gasoline.length === 5 && open.distillate.length === 5 && [...open.gasoline, ...open.distillate].every((d) => /\d{4}/.test(d)), openDetail);
  check("opened: the history table holds eight weeks", open.history === 8, openDetail);
  check("opened: the method, eleven series ids with EIA links and the credit are there",
    open.method.includes("Three kinds of figure.") && open.method.includes("not a reconstruction of EIA's chart") &&
    open.ids === 11 && open.links && open.credit.length > 0, openDetail);
  const wide = await evaluate(ALIGNMENT);
  check("opened at 1280 px: in the detail, range and history tables each column head sits above its values, figures right-aligned",
    aligned(wide), JSON.stringify(wide));

  // 4. The distillate wording.
  const opened = lower(await text("#weekly"));
  check("distillate is 'Distillate fuel oil' or 'diesel fuels and fuel oils', never diesel alone, with the three sulfur rows",
    opened.includes("distillate fuel oil") && opened.includes("diesel fuels and fuel oils") &&
    opened.includes("15 ppm sulfur and under") && opened.includes("over 15 to 500 ppm sulfur") && opened.includes("over 500 ppm sulfur") &&
    [...opened.matchAll(/diesel(?! fuels and fuel oils)/g)].length === 0, opened.match(/.{20}diesel.{20}/g)?.join(" | ") ?? "");
  const gasoline = lower(await tile("gasoline_stocks", "querySelector('.fw-kind')?.textContent"));
  const gasolineRows = lower(await evaluate(`[...document.querySelectorAll('#weekly [data-table="detail"] tbody tr')]
    .filter((r) => /gasoline/i.test(r.querySelector("th")?.textContent ?? "")).map((r) => r.querySelector("th").textContent).join(" | ")`));
  check("total motor gasoline's tile text names finished motor gasoline and blending components, and its detail rows do too",
    gasoline.includes("total motor gasoline") && gasoline.includes("finished motor gasoline") && gasoline.includes("blending components") &&
    gasolineRows.includes("total motor gasoline") && gasolineRows.includes("finished motor gasoline") &&
    gasolineRows.includes("blending components"), `${gasoline} || ${gasolineRows}`);
  check("a change in a percentage is never called percent in the tiles",
    !/\d\s*percent\b/i.test(await text("#weekly .fw-tiles")));

  // 6. Each state in place.
  check("the fake writes a snapshot with the distillate stocks refused", await swap("refused-snapshot") === 0);
  await load();
  const refusedText = await tile("distillate_stocks");
  check("a refused series says so in its tile and shows no value; the other tiles stay",
    await tile("distillate_stocks", "dataset.state") === "refused" && /Refused at retrieval/.test(refusedText) &&
    await evaluate(`!${TILE("distillate_stocks")}.querySelector(".fw-value")`) &&
    await tile("gasoline_stocks", "dataset.state") === "verified" && (await evaluate(SECTION)).tiles.length === 4, refusedText.slice(0, 300));

  check("the fake writes a snapshot with gross inputs a week behind", await swap("snapshot", "--variant", "behind") === 0);
  await load();
  const behind = await evaluate(`(() => { const t = ${TILE("gross_inputs")};
    return { own: t?.querySelector("[data-own-week]")?.textContent ?? "", behind: t?.querySelector("[data-behind]")?.textContent ?? "",
      all: document.querySelectorAll("#weekly [data-own-week]").length }; })()`);
  check("a series on an earlier week names its own week and says how far behind it is",
    /week ending Fri/.test(behind.own) && behind.all === 1 && /Behind: its latest week ended/.test(behind.behind) &&
    /\d+ days before this retrieval/.test(behind.behind), JSON.stringify(behind));

  await evaluate(`document.querySelector("#weekly details > summary").click(); true`);
  const grossRow = await evaluate(`(() => { const r = document.querySelector('#weekly [data-table="detail"] tr[data-series="WGIRIUS2"]')
    ?? [...document.querySelectorAll('#weekly [data-table="detail"] tbody tr')].find((e) => /gross inputs/i.test(e.querySelector("th")?.textContent ?? ""));
    return { latest: r?.querySelector('[data-cell="latest"]')?.textContent ?? "", own: r?.querySelector('[data-cell="latest"] [data-row-week]')?.dataset.rowWeek ?? "",
      heads: [...document.querySelectorAll('#weekly [data-table="detail"] thead th')].map((e) => e.textContent).join("|") }; })()`);
  check("detail table: generic column heads, and the gross-inputs row names 30 October 2026 as its own latest week",
    grossRow.heads === "Series|Latest|Week before|Change|Unit" && grossRow.own === "2026-10-30" && grossRow.latest.includes("30 October 2026"),
    JSON.stringify(grossRow));

  check("the fake writes a snapshot with gross inputs null on a week that is also behind", await swap("snapshot", "--variant", "behind_null") === 0);
  await load();
  const behindNull = await tile("gross_inputs");
  check("a null latest that is also behind says no value and says how far behind it is",
    await tile("gross_inputs", "dataset.state") === "no-value" && /EIA gave no value/.test(behindNull) &&
    /Behind: its latest week ended/.test(behindNull) && /\d+ days before this retrieval/.test(behindNull), behindNull.slice(0, 300));

  check("the fake writes a snapshot with no gross-inputs row for the week before the latest", await swap("snapshot", "--variant", "previous_gap") === 0);
  await load();
  const withheld = await tile("gross_inputs");
  check("a withheld change shows no change and names the missing week; the figure stays",
    await tile("gross_inputs", "dataset.state") === "verified" && await evaluate(`!${TILE("gross_inputs")}.querySelector(".fw-change")`) &&
    await evaluate(`${TILE("gross_inputs")}.querySelector("[data-change]")?.dataset.change`) === "withheld" &&
    /Change withheld/.test(withheld) && withheld.includes("30 October 2026") && withheld.includes("No figure is held") &&
    await evaluate(`!!${TILE("gross_inputs")}.querySelector(".fw-value")`), withheld.slice(0, 300));

  check("the fake writes a snapshot with a null latest for gasoline stocks", await swap("snapshot", "--variant", "null_latest") === 0);
  await load();
  const nullLatest = await tile("gasoline_stocks");
  check("a null latest says EIA gave no value, with no figure or change shown in its place",
    await tile("gasoline_stocks", "dataset.state") === "no-value" && /EIA gave no value/.test(nullLatest) &&
    await evaluate(`!${TILE("gasoline_stocks")}.querySelector(".fw-value, .fw-change")`) &&
    await tile("utilization", "dataset.state") === "verified", nullLatest.slice(0, 300));

  check("the fake writes a snapshot with a 2023 week missing from distillate stocks", await swap("snapshot", "--variant", "gap_2023") === 0);
  await load();
  const gap = await tile("distillate_stocks");
  check("a withheld range names its date and the case, and the tile keeps its value",
    await evaluate(`${TILE("distillate_stocks")}.querySelector("[data-range]")?.dataset.range`) === "unavailable" &&
    /Five-year range not available/.test(gap) && /2023/.test(gap) &&
    await evaluate(`!!${TILE("distillate_stocks")}.querySelector(".fw-value")`), gap.slice(0, 400));

  check("the fake writes a snapshot with a capacity week EIA gave no value for", await swap("snapshot", "--variant", "capacity_null") === 0);
  await load();
  const capacity = await evaluate(`document.querySelector('#weekly [data-capacity="unavailable"]')?.textContent ?? ""`);
  check("capacity unavailable names its week and why, and the utilization figure stays",
    capacity === "The capacity comparison is not available: EIA gave no value for the week ending 30 October 2026." &&
    await tile("utilization", "dataset.state") === "verified", capacity);

  // Utilization's latest week (5 September 2025) lies before the 52 weeks of capacity's line (to 6 November 2026).
  const LATE = `(() => { const s = document.querySelector("#weekly"); const t = ${TILE("utilization")};
    return { state: s?.dataset.snapshot ?? "", alert: s?.querySelector("[role=alert]")?.textContent ?? "",
      tiles: s?.querySelectorAll("li.fw-tile").length ?? 0, util: t?.dataset.state ?? "",
      own: t?.querySelector("[data-own-week]")?.dataset.ownWeek ?? "", behind: t?.querySelector("[data-behind]")?.textContent ?? "",
      capacity: [...(t?.querySelectorAll("[data-capacity]") ?? [])].map((e) => e.dataset.capacity + ": " + e.textContent).join(" | ") }; })()`;
  check("the fake writes a snapshot with utilization ending 5 September 2025 and capacity on to 6 November 2026",
    await swap("snapshot", "--variant", "utilization_late") === 0);
  await load();
  const late = await evaluate(LATE);
  check("utilization a year behind capacity: the Weekly section is shown, not refused, with its four tiles",
    late.state === "verified" && late.alert === "" && late.tiles === 4, JSON.stringify(late));
  check("utilization a year behind capacity: its tile names its own week and is marked behind by 437 days",
    late.util === "verified" && late.own === "2025-09-05" &&
    late.behind.replace(/\s+/g, " ").includes("Behind: its latest week ended 5 Sep 2025, 437 days before this retrieval."),
    JSON.stringify(late));
  check("utilization a year behind capacity: capacity equal on its two weeks adds no note", late.capacity === "", late.capacity);
  for (const [variant, label, reason] of [
    ["utilization_late_capacity_gap", "capacity not held on 29 August 2025", "No figure is held for the week ending 29 August 2025."],
    ["utilization_late_capacity_null", "capacity null on 5 September 2025", "EIA gave no value for the week ending 5 September 2025."]]) {
    check(`the fake writes a snapshot with utilization a year behind and ${label}`, await swap("snapshot", "--variant", variant) === 0);
    await load();
    const shown = await evaluate(LATE);
    check(`utilization a year behind, ${label}: the section is shown, the figure stays behind, and the note gives that week and reason`,
      shown.state === "verified" && shown.tiles === 4 && shown.util === "verified" && /Behind: its latest week ended 5 Sep 2025/.test(shown.behind) &&
      shown.capacity === `unavailable: The capacity comparison is not available: ${reason}`, JSON.stringify(shown));
  }

  check("the fake writes a price snapshot into the weekly folder", await swap("price-file") === 0);
  await load();
  const priceFile = await evaluate(SECTION);
  check("a price snapshot in the weekly folder withholds every weekly value, and the price sections render",
    priceFile.state !== "verified" && priceFile.tiles.length === 0 && await pricesRender(), priceFile.text.slice(0, 300));

  // A one-series file (fuels refresh --weekly-only --series): distillate stocks from a newer file, the rest from the full one.
  check("the fake writes a full snapshot, then a newer distillate-stocks-only one", await swap("mixed-store") === 0);
  await load();
  const MIXED = `(() => ({ dates: document.querySelector("#weekly .fw-dates")?.textContent ?? "",
    own: ${TILE("distillate_stocks")}?.querySelector(".fw-retrieved")?.textContent ?? "",
    others: document.querySelectorAll("#weekly li.fw-tile:not([data-tile='distillate_stocks']) .fw-retrieved").length,
    behind: document.querySelectorAll("#weekly li.fw-tile [data-behind]").length,
    state: ${TILE("distillate_stocks")}?.dataset.state ?? "", tiles: document.querySelectorAll("#weekly li.fw-tile").length }))()`;
  const mixed = await evaluate(MIXED);
  check("a one-series file: the dates line keeps the other figures' retrieval day, and only the distillate tile names its own",
    /retrieved 16 Nov 2026/.test(mixed.dates) && mixed.own === "Retrieved 19 Nov 2026, on its own." && mixed.others === 0 &&
    mixed.behind === 0 && mixed.state === "verified" && mixed.tiles === 4, JSON.stringify(mixed));

  // A file read from EIA's history file (fuels refresh --weekly-only --series ID --history-file): the tile says so.
  const HISTORY_LINE = "Retrieved 19 Nov 2026 from EIA's history file, on its own.";
  check("the fake writes a full snapshot, then a newer distillate file read from EIA's history file",
    await swap("history-store") === 0);
  await load();
  const history = await evaluate(MIXED);
  check("a history file: the distillate tile says it came from EIA's history file, on its own; no other tile has a line",
    history.own === HISTORY_LINE && history.others === 0 && history.state === "verified" && history.tiles === 4,
    JSON.stringify(history));

  // 5. The missing state: no weekly folder; the command is named, the price sections render.
  rmSync(weekly, { recursive: true, force: true });
  await load();
  const missing = await evaluate(SECTION);
  check("a missing weekly folder shows the refresh command and no tile",
    missing.tiles.length === 0 && missing.text.includes("python -m second_order fuels refresh"), `${missing.state} ${missing.text.slice(0, 300)}`);
  check("with the weekly folder missing the price sections still render", await pricesRender());

  // 7. 375 px.
  await send("Emulation.setDeviceMetricsOverride", { width: 375, height: 812, deviceScaleFactor: 2, mobile: true });
  await load();
  check("at 375 px the missing state does not scroll sideways", await sideways() <= 0);
  check("the fake writes the positive snapshot again", await swap("snapshot", "--variant", "positive") === 0);
  await load();
  check("at 375 px the Weekly section, closed, does not scroll sideways", await sideways() <= 0);
  await evaluate(`document.querySelector("#weekly details > summary").click(); true`);
  await sleep(300);
  check("at 375 px the Weekly section, open, does not scroll sideways", await sideways() <= 0, String(await sideways()));
  const narrow = await evaluate(ALIGNMENT);
  check("opened at 375 px: in the detail, range and history tables each column head sits above its values, figures right-aligned",
    aligned(narrow), JSON.stringify(narrow));
  check("the fake writes the mixed store again", await swap("mixed-store") === 0);
  await load();
  const narrowMixed = { ...(await evaluate(MIXED)), width: await evaluate("window.innerWidth"), sideways: await sideways() };
  check("at 375 px the mixed store shows the distillate tile's own day and does not scroll sideways",
    narrowMixed.width === 375 && narrowMixed.own === "Retrieved 19 Nov 2026, on its own." && narrowMixed.sideways <= 0,
    JSON.stringify(narrowMixed));
  check("the fake writes the history store again", await swap("history-store") === 0);
  await load();
  const narrowHistory = { ...(await evaluate(MIXED)), width: await evaluate("window.innerWidth"), sideways: await sideways() };
  check("at 375 px the history-file tile says where it came from and does not scroll sideways",
    narrowHistory.width === 375 && narrowHistory.own === HISTORY_LINE && narrowHistory.sideways <= 0,
    JSON.stringify(narrowHistory));
  await send("Emulation.setDeviceMetricsOverride", { width: 1280, height: 900, deviceScaleFactor: 1, mobile: false });

  const found = texts.flatMap((page) => affirmative(page));
  check("no page load contains today or a banned phrase", found.length === 0, [...new Set(found)].join());
  const outside = requests.filter((r) => !r.url.startsWith(base) && !r.url.startsWith("data:") && !r.url.startsWith("about:"));
  check("only requests to the local server", outside.length === 0, outside.map((r) => r.url).join());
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
