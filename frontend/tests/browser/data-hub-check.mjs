// Browser check of the Data section (/data and /data/series/<id>), against tests/review_browser_server.py --data-hub:
// the Data Hub's SYNTHETIC view world (tests/data_hub_world.py write_view_world) in a temporary folder, clock fixed at
// 14 Dec 2026. No real figure, no data/ folder and no provider is involved. It checks, at 1280 and 375 px, the
// overview's families and the WPULEUS3 "Never stored" row (its Retrieved cell never "never"), that a series refused
// once and stored later (WOCLEUS2) never reads "Never stored", that no H.15 row or page says "Never requested", a series
// page's timeline, revisions line and conditions list, that the FRED page shows no chart and no value, that a refused
// timeline row shows its own reason (a stored row and FRED's none), that RNGWHHD's older price file, held under an
// earlier source-terms record, is marked in the chart caption and the revisions (and, once chosen, in the observations
// summary) while an unflagged series shows no mark anywhere, the Copy button,
// that no request is started but local GETs (no write, no provider), and that the top bar shows every section at 375,
// 390 and 1280 px with no sideways scroll and no overlapping or clipped item (it counts the sections it finds, so a
// later section needs no change here).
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
const root = mkdtempSync(join(tmpdir(), "second-order-data-hub-check-"));
const served = join(root, "served");
const profile = join(root, "chrome");
const children = [];
const results = [];
const check = (name, ok, detail = "") => {
  results.push(ok);
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}${detail && !ok ? `  (${detail})` : ""}`);
};
const FRED_SENTINEL = "9.87";  // SYNTHETIC: the value of the FRED snapshot, which no page may show

async function startServer(port) {
  const server = spawn(python, [join(repo, "tests/review_browser_server.py"), "--root", served, "--port", String(port),
    "--data-hub"], { cwd: repo, stdio: ["ignore", "inherit", "inherit"] });
  children.push(server);
  for (let i = 0; i < 300; i++) {
    try { if ((await fetch(`http://127.0.0.1:${port}/api/data`)).ok) return server; } catch { /* starting */ }
    await sleep(200);
  }
  throw new Error("The review server did not start.");
}

try {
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
  const size = (width) => send("Emulation.setDeviceMetricsOverride",
    { width, height: 900, deviceScaleFactor: 1, mobile: width < 600 });
  const open = async (path, ready) => {
    await send("Page.navigate", { url: `${base}${path}` });
    const ok = await waitFor(ready);
    await sleep(200);
    return ok;
  };
  const sideways = () => evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth");
  const SERIES = "[data-page='data-series']:not(.busy)";
  const WPULEUS3 = "eia:WPULEUS3", TWO = "h15:RIFLGFCY02_N.B", FRED = "fred:DGS2", STORED_LATER = "eia:WOCLEUS2";
  const TERMS = "eia:RNGWHHD", PLAIN = "eia:RBRTE";  // the world's older RNGWHHD file is flagged; RBRTE's are not
  const EARLIER = "held under an earlier source-terms record";
  // Every terms mark on a series page, and its state line.
  const MARKS = `(() => { const p = document.querySelector("[data-page='data-series']");
    return { caption: p?.querySelector("figcaption")?.textContent ?? "",
      compared: p?.querySelector("figcaption [data-terms='compared']")?.textContent ?? "",
      selected: p?.querySelector("figcaption [data-terms='selected']")?.textContent ?? "",
      observations: p?.querySelector("[data-observations] summary [data-terms]")?.textContent ?? "",
      line: !!p?.querySelector(".dh-selected [data-terms]"),
      revisions: p?.querySelector("[data-terms='revisions']")?.textContent ?? "",
      rows: [...(p?.querySelectorAll(".dh-tl-row") ?? [])].filter((r) => r.querySelector("[data-terms]")).map((r) => r.dataset.vintage),
      selectedId: p?.querySelector("[data-selected]")?.dataset.selected ?? "",
      marks: p?.querySelectorAll("[data-terms]").length ?? 0, state: p?.querySelector(".dh-state-line")?.dataset.state ?? "",
      text: p?.textContent ?? "" }; })()`;
  const seriesPath = (id) => `/data/series/${encodeURIComponent(id)}`;
  const h15Pages = [];  // the whole text of each H.15 series page, at each width
  const H15 = ["h15:RIFLGFCY02_N.B", "h15:RIFLGFCY10_N.B"];
  let firstNav = null;  // the top bar at 1280 px: every other width must show the same sections

  // The top bar: every section label, inside the viewport, no overlap, no sideways scroll.
  const NAV = `(() => {
    const links = [...document.querySelectorAll("nav.site-nav a.site-link")];
    const boxes = links.map((a) => { const r = a.getBoundingClientRect();
      return { label: a.textContent.trim(), left: r.left, right: r.right, top: r.top, bottom: r.bottom, width: r.width, height: r.height }; });
    const overlap = [];
    for (let i = 0; i < boxes.length; i++) for (let j = i + 1; j < boxes.length; j++) {
      const a = boxes[i], b = boxes[j];
      const w = Math.min(a.right, b.right) - Math.max(a.left, b.left), h = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
      if (w > 1 && h > 1) overlap.push(a.label + "/" + b.label);
    }
    const clipped = links.filter((a) => a.scrollWidth > a.clientWidth + 1).map((a) => a.textContent.trim());
    return { count: boxes.length, labels: boxes.map((b) => b.label), overlap,
      outside: boxes.filter((b) => b.left < -0.5 || b.right > window.innerWidth + 0.5 || b.width < 8 || b.height < 8).map((b) => b.label),
      clipped, rows: new Set(boxes.map((b) => Math.round(b.top))).size, width: window.innerWidth,
      sideways: document.documentElement.scrollWidth - document.documentElement.clientWidth };
  })()`;
  await size(1280);
  await open("/data", "!!document.querySelector(\"[data-page='data'] [data-family]\")");
  firstNav = (await evaluate(NAV)).labels;
  for (const width of [1280, 390, 375]) {
    await size(width);
    check(`the Data page loads at ${width} px`, await open("/data", "!!document.querySelector(\"[data-page='data'] [data-family]\")"));
    const nav = await evaluate(NAV);
    const detail = JSON.stringify(nav);
    check(`at ${width} px the top bar shows every section (${nav.count} found, Data among them), none outside the view, clipped or overlapping`,
      nav.count >= 5 && nav.labels.includes("Data") && (firstNav === null || JSON.stringify(nav.labels) === JSON.stringify(firstNav)) && new Set(nav.labels).size === nav.count && nav.width === width &&
      nav.outside.length === 0 && nav.clipped.length === 0 && nav.overlap.length === 0, detail);
    check(`at ${width} px the top bar and the page do not scroll sideways`, nav.sideways <= 0, detail);
    check(`at ${width} px the Data section is current and its row offers Overview`, await evaluate(`(() => {
      const current = document.querySelector("nav.site-nav a[aria-current='page']");
      const sub = document.querySelector("nav.site-subnav a[aria-current='page']");
      return current?.textContent.trim() === "Data" && sub?.textContent.trim() === "Overview"; })()`));
  }

  for (const width of [1280, 375]) {
    await size(width);
    // The overview.
    await open("/data", "!!document.querySelector(\"[data-page='data'] [data-family]\")");
    check(`Revised filter shows the CBS change, excludes FRED and resets at ${width} px`, await evaluate(`(async () => {
      const select = async id => {
        document.querySelector('[data-quality="' + id + '"]')?.click();
        await new Promise(done => requestAnimationFrame(done));
      };
      await select("Revised");
      const revised = document.querySelector('tr[data-series="cbs:120010"] .dh-check')?.textContent.includes("2026-09")
        && !document.querySelector('[data-family="fred"]');
      await select("All");
      return revised && !!document.querySelector('[data-family="fred"]');
    })()`));
    const overview = await evaluate(`(() => ({
      families: [...document.querySelectorAll("[data-family]")].map((f) => f.dataset.family),
      rows: document.querySelectorAll("tr[data-series]").length,
      never: (document.querySelector("tr[data-series='${WPULEUS3}']")?.querySelector(".dh-badge")?.textContent ?? ""),
      neverState: document.querySelector("tr[data-series='${WPULEUS3}']")?.dataset.state ?? "",
      termsState: document.querySelector("tr[data-series='${TERMS}']")?.dataset.state ?? "",
      neverRetrieved: [...(document.querySelector("tr[data-series='${WPULEUS3}']")?.querySelectorAll("td:nth-child(4), .dh-meta") ?? [])]
        .map((cell) => cell.textContent.trim()),
      h15: [...document.querySelectorAll("tr[data-series^='h15:']")].map((r) => r.textContent),
      text: document.querySelector("[data-page='data']")?.textContent ?? "" }))()`);
    check(`at ${width} px the overview holds five families and every catalog series`,
      overview.families.length === 5 && overview.families.join() === "eia-prices,eia-weekly,h15,fred,cbs" && overview.rows === 27,
      JSON.stringify(overview.families) + ` rows ${overview.rows}`);
    check(`at ${width} px the WPULEUS3 row reads "Never stored"`,
      overview.never === "Never stored" && overview.neverState === "never_stored", `${overview.never} / ${overview.neverState}`);
    check(`at ${width} px the WPULEUS3 row's Retrieved cell and card line name its refused retrieval, never "never retrieved"`,
      overview.neverRetrieved.length === 2 && overview.neverRetrieved.every((text) => text.length > 0 && !/never/i.test(text)),
      JSON.stringify(overview.neverRetrieved));
    check(`at ${width} px the RNGWHHD row keeps an ordinary state (its newest file is not flagged)`,
      overview.termsState !== "" && !["terms_changed", "unverifiable"].includes(overview.termsState), overview.termsState);
    check(`at ${width} px no H.15 row on the overview says "Never requested"`,
      overview.h15.length === 2 && overview.h15.every((text) => !/never requested/i.test(text)), JSON.stringify(overview.h15));
    check(`at ${width} px the overview does not scroll sideways`, await sideways() <= 0, String(await sideways()));

    // An H.15 series with two retrievals: timeline, revisions line, conditions list, chart and the Copy button.
    check(`at ${width} px the H.15 series page loads`, await open(seriesPath(TWO), `!!document.querySelector("${SERIES}")`));
    const two = await evaluate(`(() => { const p = document.querySelector("[data-page='data-series']");
      return { id: p?.dataset.hubId, timeline: p?.querySelectorAll(".dh-tl-row").length ?? 0,
        revisions: p?.querySelector("[data-revisions]")?.dataset.revisions ?? "",
        revisionsText: p?.querySelector("[data-revisions]")?.textContent.trim().length ?? 0,
        conditions: p?.querySelector("[data-conditions]")?.dataset.conditions ?? "",
        conditionItems: p?.querySelectorAll("[data-conditions] li[data-condition]").length ?? 0,
        chart: !!p?.querySelector("[data-chart='line']"),
        copy: [...(p?.querySelectorAll(".dh-refresh button") ?? [])].map((b) => b.textContent.trim()),
        text: p?.textContent ?? "" }; })()`);
    for (const id of H15) {
      await open(seriesPath(id), `!!document.querySelector("${SERIES}[data-hub-id='${id}']")`);
      h15Pages.push({ id, text: await evaluate(`document.querySelector("[data-page='data-series']")?.textContent ?? ""`) });
    }
    await open(seriesPath(TWO), `!!document.querySelector("${SERIES}")`);
    const twoDetail = JSON.stringify({ ...two, text: undefined });
    check(`at ${width} px the series page has a timeline of retrievals`, two.id === TWO && two.timeline >= 2, twoDetail);
    check(`at ${width} px the series page has its revisions line and its conditions list`,
      two.revisions === "shown" && two.revisionsText > 0 && two.conditions === "shown" && two.conditionItems > 0, twoDetail);
    check(`at ${width} px the H.15 page draws a chart, has a Copy button`,
      two.chart && two.copy.includes("Copy"), twoDetail);
    check(`at ${width} px the series page does not scroll sideways`, await sideways() <= 0, String(await sideways()));

    // Replay the two loaded weekly files, keeping every current-page figure out of the earlier view.
    await open(seriesPath("eia:WDISTUS1"), `!!document.querySelector("${SERIES} [data-chart='line']")`);
    const replayStart = requests.length;
    await evaluate(`document.querySelector("[data-replay-toggle]")?.click()`);
    const weekly = `(() => {
      const p = document.querySelector("[data-page='data-series']");
      return { first: p?.querySelector("[data-replay-period]")?.dataset.replayPeriod,
        empty: p?.querySelector("[role=status]")?.textContent?.includes("No verified receipt") ?? false,
        latest: p?.querySelector("[data-replay-period='2026-11-20']")?.textContent,
        row: p?.querySelector("[data-replay-period='2026-11-06']")?.textContent,
        filled: p?.querySelector("[data-replay-period='2026-11-13']")?.textContent,
        current: !!p?.querySelector("[data-revisions], [data-chart], [data-conditions], [data-selected], .dh-state-line") };
    })()`;
    const first = await evaluate(weekly);
    check(`at ${width} px the first receipt hides later periods and revisions`,
      !first.current && first.first === "2026-11-06" && first.row?.includes("114444") && !first.filled && !first.row.includes("Revised"),
      JSON.stringify(first));
    await evaluate(`(() => { const date = document.querySelector(".dh-replay input[type=date]");
      if (date) {
        Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value").set.call(date, "2026-11-18");
        date.dispatchEvent(new Event("input", { bubbles: true }));
      }
    })()`);
    const beforeReceipt = await evaluate(weekly);
    check(`at ${width} px a day before either receipt shows no rows or current figures`,
      beforeReceipt.empty && !beforeReceipt.first && !beforeReceipt.current, JSON.stringify(beforeReceipt));
    await evaluate(`(() => { const s = document.querySelector("[data-replay-receipt]");
      if (s) { s.selectedIndex = s.options.length - 1; s.dispatchEvent(new Event("change", { bubbles: true })); }
    })()`);
    const last = await evaluate(weekly);
    check(`at ${width} px the second receipt shows the revision, newly listed period and null`,
      last.first === "2026-11-20" && last.latest?.includes("No value") && last.row?.includes("Revised") && last.filled?.includes("Now listed")
      && await sideways() <= 0, JSON.stringify(last));
    await evaluate(`document.querySelector("[data-replay-toggle]")?.click()`);
    // Chrome loads the native date input's calendar icon from an inline SVG.
    const network = requests.slice(replayStart).filter(r => !r.url.startsWith("data:image/svg+xml;"));
    check(`at ${width} px leaving replay restores the chart without a network request`,
      (await evaluate(weekly)).current && network.length === 0, JSON.stringify(network));

    const pin = await evaluate('document.querySelector("[data-selected]")?.dataset.selected');
    const exactPath = seriesPath("eia:WDISTUS1") + "?vintage=" + pin;
    check(`at ${width} px a direct EIA snapshot link shows the requested receipt`,
      /^[a-f0-9]{64}$/.test(pin) && await open(exactPath, `!!document.querySelector("[data-selected='${pin}']")`)
      && await sideways() <= 0);
    check(`at ${width} px the pinned day is singled out in the file`,
      await open(exactPath + "&observed=2026-11-06", `!!document.querySelector("[data-source-day='2026-11-06']")`));
    check(`at ${width} px duplicate pins do not fall back to the current vintage`,
      await open(exactPath + "&vintage=" + pin, '!!document.querySelector("section.state-panel[role=alert]")')
      && !await evaluate('!!document.querySelector("[data-selected]")'));

    // CBS: an annual rate on a distinct month version, not an index level or the last refresh.
    await open(seriesPath("cbs:120010"), `!!document.querySelector("${SERIES}")`);
    check(`at ${width} px the CBS page labels the printed release as a plan`,
      await evaluate(`document.querySelector("[data-cbs-plan]")?.textContent.includes("2026-12-15 18:30")`));
    const rateLabel = "CPI change from a year earlier (%)";
    check(`at ${width} px the composite and its observations table label annual rates`,
      await evaluate(`[".dh-facts", "table thead"].every(s =>
        [...document.querySelectorAll(s)].some(e => e.textContent.includes(${JSON.stringify(rateLabel)})))`));
    await evaluate(`(() => { const s = document.querySelector("select[aria-label='Vintage']");
      s.value = "2026-09:Average 2030:v2"; s.dispatchEvent(new Event("change", {bubbles:true})); })()`);
    const cbsReady = await waitFor(`!!document.querySelector("${SERIES} [data-replay-toggle]")`, 5000);
    if (cbsReady) await evaluate(`document.querySelector("[data-replay-toggle]").click()`);
    // As for weekly files, replay starts with the earliest loaded receipt.
    const cbsFirst = await waitFor(`(() => {
      const r = document.querySelector(".dh-replay");
      const row = r?.querySelector("[data-replay-period='2026-09']");
      return r?.querySelector("[data-replay-receipt]")?.value === "2026-10-16T09:00:01.000000Z"
        && row?.textContent.includes("2.1") && !row.textContent.includes("2.3");
    })()`, 2500);
    check(`at ${width} px the first September version has only the first reported rate`, cbsFirst);
    await evaluate(`(() => {
      const s = document.querySelector("[data-replay-receipt]");
      if (s) { s.value = "2026-11-16T09:00:01.000000Z"; s.dispatchEvent(new Event("change", { bubbles: true })); }
    })()`);
    const cbsLabelled = await waitFor(`(() => {
      const r = document.querySelector(".dh-replay");
      return r?.textContent.includes(${JSON.stringify(rateLabel)}) && r.textContent.includes("Month version first received")
        && r.querySelector("[data-replay-receipt]")?.value === "2026-11-16T09:00:01.000000Z"
        && r.querySelector("[data-replay-period='2026-09']")?.textContent.includes("2.3")
        && r.querySelectorAll("[data-replay-period]").length === 1 && document.documentElement.scrollWidth <= innerWidth;
    })()`, 4000);
    check(`at ${width} px September's distinct CBS version has its own timestamp, rate and scope`, cbsLabelled);

    // The refused weekly series.
    await open(seriesPath(WPULEUS3), `!!document.querySelector("${SERIES}")`);
    const refused = await evaluate(`(() => { const p = document.querySelector("[data-page='data-series']");
      return { refusal: p?.querySelector("[data-refusal='newest']")?.textContent ?? "",
        row: p?.querySelector(".dh-tl-row[data-state='refused'] [data-timeline-state]")?.textContent ?? "",
        text: p?.textContent ?? "" }; })()`);
    check(`at ${width} px the WPULEUS3 page says it was never stored and why`, refused.refusal.includes("Never stored."), refused.refusal);
    const reason = refused.row.replace(/^Refused: /, "");
    check(`at ${width} px the WPULEUS3 refused timeline row shows its own reason after its state`,
      refused.row.startsWith("Refused: ") && reason.length > 10 && refused.refusal.includes(reason), refused.row);

    // A series refused once and stored later: the old refusal is a timeline fact, never "Never stored".
    await open(seriesPath(STORED_LATER), `!!document.querySelector("${SERIES}[data-hub-id='${STORED_LATER}']")`);
    const later = await evaluate(`(() => { const p = document.querySelector("[data-page='data-series']");
      return { refusal: !!p?.querySelector("[data-refusal]"), chart: !!p?.querySelector("[data-chart='line']"),
        text: p?.textContent ?? "" }; })()`);
    check(`at ${width} px a series refused once and stored later charts its values and never says "Never stored"`,
      !later.refusal && later.chart && !/never stored/i.test(later.text), JSON.stringify({ ...later, text: later.text.length }));
    const lines = await evaluate(`[...document.querySelectorAll(".dh-tl-row")].map((r) => [r.dataset.state, r.querySelector("[data-timeline-state]")?.textContent ?? null])`);
    check(`at ${width} px its refused row shows its reason and its stored row none`,
      lines.length === 2 && lines.some(([s, l]) => s === "refused" && /^Refused: ./.test(l ?? "")) && lines.some(([s, l]) => s === "stored" && l === null),
      JSON.stringify(lines));

    // A price series whose older file was held under an earlier source-terms record, compared by default.
    await open(seriesPath(TERMS), `!!document.querySelector("${SERIES}[data-hub-id='${TERMS}'] [data-chart='line']")`);
    const terms = await evaluate(MARKS);
    const termsDetail = JSON.stringify({ ...terms, text: undefined });
    check(`at ${width} px the dashed compared vintage held under an earlier record is marked in the chart caption, the solid one not`,
      terms.compared.includes(EARLIER) && terms.caption.includes("Dashed") && terms.selected === "" && terms.observations === "" && !terms.line, termsDetail);
    check(`at ${width} px the revisions name the older side as held under an earlier record, the newer not`,
      terms.revisions.startsWith(`The older retrieval was ${EARLIER}`) && terms.revisions.includes("not a revision by the provider")
      && !/newer retrieval was|Both retrievals/.test(terms.revisions), termsDetail);
    check(`at ${width} px the series state stays ordinary and only the older timeline row is marked`,
      typeof terms.state === "string" && terms.state !== "" && !["terms_changed", "unverifiable"].includes(terms.state)
      && terms.rows.length === 1 && terms.rows[0] !== terms.selectedId, termsDetail);
    // Choose the older (flagged) file: the solid line, the selected line and the observations summary carry the mark.
    const older = terms.rows[0];
    await evaluate(`(() => { const s = document.querySelector("select[aria-label='Vintage']"); s.value = ${JSON.stringify(older ?? "")};
      s.dispatchEvent(new Event("change", { bubbles: true })); return true; })()`);
    await waitFor(`!!document.querySelector("${SERIES} [data-selected='${older}']")`);
    await sleep(200);
    const chosen = await evaluate(MARKS);
    check(`at ${width} px a chosen flagged vintage is marked on its solid line, selected line and observations summary`,
      chosen.selectedId === older && chosen.selected.includes(EARLIER) && chosen.observations.includes(EARLIER) && chosen.line,
      JSON.stringify({ ...chosen, text: undefined }));
    check(`at ${width} px the marked series page does not scroll sideways`, await sideways() <= 0, String(await sideways()));

    // An unflagged series: no terms mark anywhere.
    await open(seriesPath(PLAIN), `!!document.querySelector("${SERIES}[data-hub-id='${PLAIN}'] [data-chart='line']")`);
    const plain = await evaluate(MARKS);
    check(`at ${width} px an unflagged series shows no terms mark anywhere`,
      plain.marks === 0 && !plain.text.includes("earlier source-terms record") && plain.caption.includes("Dashed"),
      JSON.stringify({ ...plain, text: plain.text.length }));

    // FRED: coverage only, no chart, no value.
    await open(seriesPath(FRED), `!!document.querySelector("${SERIES}")`);
    const fred = await evaluate(`(() => { const p = document.querySelector("[data-page='data-series']");
      return { chart: !!p?.querySelector("[data-chart='line'], svg"), table: !!p?.querySelector("[data-observations], [data-replay-toggle]"),
        restriction: p?.querySelector("[data-restriction='series']")?.textContent ?? "", text: p?.textContent ?? "" }; })()`);
    check(`at ${width} px the FRED page shows no chart, no table and no value, and says why`,
      !fred.chart && !fred.table && fred.restriction.length > 0 && !fred.text.includes(FRED_SENTINEL), JSON.stringify({ ...fred, text: fred.text.length }));
    const fredMarks = await evaluate(`document.querySelectorAll("[data-page='data-series'] [data-timeline-state], [data-page='data-series'] [data-terms]").length`);
    check(`at ${width} px the FRED page shows no timeline problem and no terms mark`, fredMarks === 0, String(fredMarks));
  }
  await size(1280);

  // Nothing starts a request: pressing Copy and changing a selector send no write and nothing off this machine.
  await open(seriesPath(TWO), `!!document.querySelector("${SERIES}")`);
  const before = requests.length;
  await evaluate(`document.querySelector(".dh-refresh button")?.click(); true`);
  await sleep(500);
  check("pressing Copy starts no request", requests.length === before, JSON.stringify(requests.slice(before)));
  const buttons = await evaluate(`[...document.querySelectorAll("[data-page='data-series'] button, [data-page='data-series'] form, [data-page='data-series'] input[type='submit']")].map((e) => e.tagName + ":" + e.textContent.trim()).join("|")`);
  check("the series page offers only Copy and local replay, with no form", buttons.split("|").every((one) =>
    ["BUTTON:Copy", "BUTTON:Copied", "BUTTON:Point-in-time replay"].includes(one)) && !buttons.includes("FORM"), buttons);

  check("no H.15 series page says \"Never requested\", at either width",
    h15Pages.length === 4 && h15Pages.every((page) => page.text.length > 100 && !/never requested/i.test(page.text)),
    JSON.stringify(h15Pages.map((page) => [page.id, page.text.length])));

  const outside = requests.filter((r) => !r.url.startsWith(base) && !r.url.startsWith("data:") && !r.url.startsWith("about:"));
  check("only requests to the local server, none to a provider", outside.length === 0, outside.map((r) => r.url).join());
  const writes = requests.filter((r) => r.method !== "GET" && r.method !== "HEAD");
  check("the pages make no write request", writes.length === 0, writes.map((r) => `${r.method} ${r.url}`).join());
  // Every /api/ request is the Data Hub's own or the shell's two known reads (the Dossier index and the session).
  const SHELL = new Set(["/api/dossiers", "/api/session"]);
  const apiPaths = [...new Set(requests.filter((r) => r.url.startsWith(`${base}/api/`)).map((r) => new URL(r.url).pathname))];
  const strays = apiPaths.filter((path) => path !== "/api/data" && !path.startsWith("/api/data/series/") && !SHELL.has(path));
  check("every /api request is /api/data, /api/data/series/... or the shell's index and session reads", strays.length === 0, strays.join());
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
