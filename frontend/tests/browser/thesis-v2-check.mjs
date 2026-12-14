// Browser check of copper version 2 (thesis-0.2, a draft) on the thesis page, against tests/review_browser_server.py
// serving the committed content/theses read-only over a temporary COPY of the retained data/sector-sources/copper
// folder (SECOND_ORDER_THESIS_SOURCES, default the repository's own; the copy is what the missing and changed steps
// alter, so the retained folder is never touched). The IEA commentary's page is removed from the copy first, as main's
// data will not hold it: its selection of sentences must be enough. It checks:
// - /theses/copper opens version 2 as a draft; the contents list the four new sections after the balance and the
//   sources outside the retained set before the footer;
// - the supply chain table: 25 cells, 8 covered and 13 partial, all checked, each with its statement, period, scope
//   (for a partial cell, what was measured), what is missing (partial cells) and source, and 4 not covered, each with
//   its reason; the three counts in the map's caption are those of the cells shown and add up to 25; the map agrees;
// - the ICSG link beside smelting and refining quantity with its attributed direction, the BHP link without its
//   estimate, and S&P Global as a source not used;
// - the two readings side by side on a wide screen and stacked on a phone, each with its economic logic marked as such
//   and what would weaken it, and the statement of how they relate;
// - five dated observations, apart from the structural readings, beside the line saying they reach 2 March 2026 and
//   what period each price describes; the October ICSG forecast shown apart from them, as a link;
// - the Sources footer's entry for the IEA commentary: verified without the page, saying what was kept (a selection,
//   not the whole page, and what was left out), the page's SHA-256 as received apart from the kept selection's, and
//   how to find each sentence under the page's own section headings; no other source carries those rows;
// - version 1 at /theses/copper/versions/1 exactly as before: no version 2 part;
// - with the commentary removed from the copy, exactly its 15 parts unavailable (7 cells, both readings, the together
//   statement, 3 observations, the line on how far they reach and the ICSG contrast), every other part checked, every
//   Not covered reason and every partial cell's Missing line kept; the classes still read 8, 13 and 4 from the 25
//   cells, while the caption, the map and each cell show apart the 7 cells not verified on this read (5 covered, 2
//   partial), on a wide screen and on a phone;
//   with it altered, the same parts need revalidation; restored, all available again;
// - a 390 px wide screen without sideways scrolling; GET requests to the local server only; no page errors; reads
//   write nothing; the page's own words make no recommendation and state no price direction.
// Screenshots (viewport-sized, scrolled) go to SECOND_ORDER_SHOTS, or a temporary folder that is printed.
//
//   cd frontend; npm run build; node tests/browser/thesis-v2-check.mjs
import { spawn } from "node:child_process";
import { createHash } from "node:crypto";
import { cpSync, existsSync, mkdirSync, mkdtempSync, readFileSync, readdirSync, rmSync, statSync, writeFileSync }
  from "node:fs";
import { createServer } from "node:net";
import { tmpdir } from "node:os";
import { dirname, join, relative, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const repo = resolve(dirname(fileURLToPath(import.meta.url)), "../../..");
const python = process.env.SECOND_ORDER_PYTHON ?? "python";
const retained = resolve(repo, process.env.SECOND_ORDER_THESIS_SOURCES ?? "data/sector-sources/copper");
const chromePath = [process.env.SECOND_ORDER_CHROME, "C:/Program Files/Google/Chrome/Application/chrome.exe",
  "C:/Program Files (x86)/Google/Chrome/Application/chrome.exe",
  "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "/usr/bin/google-chrome", "/usr/bin/chromium"]
  .find((path) => path && existsSync(path));
if (!chromePath) throw new Error("Chrome was not found; set SECOND_ORDER_CHROME to its executable.");
if (!existsSync(join(repo, "frontend/dist/index.html"))) throw new Error("Build the client first: npm run build");
if (!existsSync(join(retained, "acquisitions"))) throw new Error(`No retained sources at ${retained}.`);

const COMMENTARY = "iea-commentary-2026-03/copper-smelters-commentary-iea-sentences.json";  // The kept selection.
const PAGE = "iea-commentary-2026-03/copper-smelters-commentary.html";  // Removed from the copy: not kept in main.
const PAGE_SHA = "6c510452e4d9310e", SELECTION_SHA = "d7a43aa73d864ba4";  // The first 16 hex digits the page shows.
const CITE_COMMENTARY = ["cell-mining-rigidity", "cell-concentrate-price", "cell-concentrate-control",
  "cell-concentrate-rigidity", "cell-smelting-refining-price", "cell-smelting-refining-control",
  "cell-smelting-refining-rigidity", "mine-supply-constrained", "smelting-overcapacity", "readings-together",
  "obs-benchmark-2026", "obs-spot-terms", "obs-smelter-economics", "observations-through",
  "reference-icsg-forecast-2026-10"];
const PARTS = 54;  // 23 version 1 parts, 21 covered or partial cells, 2 readings, together, 5 observations, the line on
// how far they reach, and the ICSG contrast.
const NEW_SECTIONS = ["chain", "readings", "observations", "outside"];
const AFFIRMATIVE = [
  /\b(?:we|i) (?:recommend|suggest|advise)\b/, /(?<!not a )\brecommendation to (?:buy|sell|hold)\b/,
  /\b(?:should|must|time to|consider) (?:buy|sell)(?:ing)?\b/, /\b(?:buy|sell|hold) (?:signal|rating|now|call)\b/,
  /\bgo (?:long|short)\b/, /\b(?:over|under)weight\b/, /\bprice target (?:of|is)\b/, /\btarget price\b/,
  /\bprices? (?:will|would|should|could|may|is likely to|are likely to|is expected to) (?:rise|fall|climb|drop|increase|decrease|go up|go down)\b/,
  /\b(?:higher|lower|rising|falling) (?:copper )?prices?\b/, /\b(?:upside|downside)\b/, /\b(?:bullish|bearish)\b/,
  /\b(?:upward|downward|price) pressure\b/,
];

const sleep = (ms) => new Promise((done) => setTimeout(done, ms));
const freePort = () => new Promise((done) => {
  const server = createServer().listen(0, "127.0.0.1", () => { const { port } = server.address(); server.close(() => done(port)); });
});
const root = mkdtempSync(join(tmpdir(), "second-order-thesis-v2-check-"));
const served = join(root, "served");
const copy = join(root, "copper");
const profile = join(root, "chrome");
const shots = process.env.SECOND_ORDER_SHOTS ?? join(root, "shots");
mkdirSync(shots, { recursive: true });
const children = [];
const results = [];
const check = (name, ok, detail = "") => {
  results.push(ok);
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}${detail && !ok ? `  (${detail})` : ""}`);
};
const tree = (folder) => {
  const found = {};
  const walk = (path) => {
    for (const name of readdirSync(path)) {
      const full = join(path, name);
      if (statSync(full).isDirectory()) walk(full);
      else found[relative(folder, full).replaceAll("\\", "/")] = createHash("sha256").update(readFileSync(full)).digest("hex");
    }
  };
  walk(folder);
  return found;
};
const strings = (value, out = []) => {
  if (typeof value === "string") out.push(value);
  else if (Array.isArray(value)) value.forEach((item) => strings(item, out));
  else if (value && typeof value === "object") Object.values(value).forEach((item) => strings(item, out));
  return out;
};
const lower = (value) => value.toLowerCase().replace(/\s+/g, " ");
const chromeWords = (pageText, reply) => {  // The page's own words: the served reply's multi-word strings set aside.
  let rest = lower(pageText);
  for (const value of [...new Set(strings(reply))].filter((s) => /\s/.test(s.trim())).map(lower)
    .sort((a, b) => b.length - a.length)) rest = rest.split(value).join(" ¦ ");
  return AFFIRMATIVE.filter((pattern) => pattern.test(rest)).map(String);
};

try {
  cpSync(retained, copy, { recursive: true });
  rmSync(join(copy, PAGE), { force: true });
  mkdirSync(served);
  const port = await freePort();
  const base = `http://127.0.0.1:${port}`;
  const server = spawn(python, [join(repo, "tests/review_browser_server.py"), "--root", served, "--port", String(port),
    "--thesis", copy], { cwd: repo, stdio: ["ignore", "inherit", "inherit"] });
  children.push(server);
  let up = false;
  for (let i = 0; i < 300 && !up; i++) {
    try { up = (await fetch(`${base}/api/theses`)).ok; } catch { /* starting */ }
    if (!up) await sleep(200);
  }
  if (!up) throw new Error("The review server did not start.");
  const contentBefore = tree(join(repo, "content/theses"));
  const copyBefore = tree(copy);
  const getJson = async (path) => (await fetch(`${base}${path}`)).json();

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
      errors.push(message.params.exceptionDetails.exception?.description ?? message.params.exceptionDetails.text);
    } else if (message.method === "Log.entryAdded" && message.params.entry.level === "error") {
      errors.push(`${message.params.entry.text} (${message.params.entry.url ?? ""})`);
    }
  });
  const send = (method, params = {}) => new Promise((done, fail) => {
    const id = ++counter;
    const timer = setTimeout(() => fail(new Error(`${method} timed out`)), 30000);
    pending.set(id, (message) => { clearTimeout(timer); message.error ? fail(new Error(message.error.message)) : done(message.result); });
    ws.send(JSON.stringify({ id, method, params }));
  });
  const evaluate = async (expression) =>
    (await send("Runtime.evaluate", { expression, returnByValue: true, awaitPromise: true })).result.value;
  const waitFor = async (expression, timeout = 30000) => {
    for (const start = Date.now(); Date.now() - start < timeout; await sleep(80)) if (await evaluate(expression)) return true;
    return false;
  };
  const q = JSON.stringify;
  const count = (selector) => evaluate(`document.querySelectorAll(${q(selector)}).length`);
  const open = async (path, version) => {
    await send("Page.navigate", { url: `${base}${path}` });
    return waitFor(`!!document.querySelector('article.thesis[data-version="${version}"] h1')`);
  };
  const shoot = async (name, selector) => {
    if (selector) await evaluate(`document.querySelector(${q(selector)})?.scrollIntoView({ block: "start" })`);
    else await evaluate("window.scrollTo(0, 0)");
    await sleep(250);
    const shot = await send("Page.captureScreenshot", { format: "png" });
    writeFileSync(join(shots, `${name}.png`), Buffer.from(shot.data, "base64"));
  };
  await send("Page.enable"); await send("Runtime.enable"); await send("Network.enable"); await send("Log.enable");
  await send("Emulation.setDeviceMetricsOverride", { width: 1280, height: 900, deviceScaleFactor: 1, mobile: false });

  // 1. Version 2, a draft, at the thesis's own address.
  const latest = await getJson("/api/theses/copper");
  check("the latest reply is version 2, thesis-0.2, a draft, with every part checked on this read",
    latest.version === 2 && latest.thesis_version === "thesis-0.2" && latest.draft === true &&
    latest.counts.elements.available === PARTS && latest.counts.sources.verified === 14, JSON.stringify(latest.counts));
  check("/theses/copper opens version 2 with the draft banner", await open("/theses/copper", 2) &&
    (await evaluate(`document.querySelector(".thesis-draft")?.textContent ?? ""`)).includes("Draft"));
  const toc = await evaluate(`[...document.querySelectorAll(".thesis-toc li a")].map((a) => a.getAttribute("href").slice(1))`);
  check("the contents list the table, readings and observations after the balance, and the links before the footer",
    toc.join(",") === ["overview", "view", "balance", "chain", "readings", "observations", "differs", "reasons",
      "risks", "conditions", "exposure", "log", "price", "plain", "not-claimed", "outside", "sources"].join(","),
    toc.join(","));
  check("every new section is on the page", (await Promise.all(NEW_SECTIONS.map((id) => count(`section#${id}`))))
    .every((n) => n === 1));

  // 2. The table.
  const cells = await evaluate(`[...document.querySelectorAll("[data-cell]")].map((c) => ({ id: c.dataset.cell,
    coverage: c.dataset.coverage, state: c.dataset.state ?? null, reason: c.querySelector(".thesis-cell-reason")?.textContent ?? "",
    facts: [...c.querySelectorAll(".thesis-cell-facts dt")].map((d) => d.textContent),
    statement: c.querySelector(".thesis-statement-text")?.textContent ?? "" }))`);
  const covered = cells.filter((c) => c.coverage === "covered");
  const partial = cells.filter((c) => c.coverage === "partial");
  const openCells = cells.filter((c) => c.coverage === "not_covered");
  check("25 cells: 8 covered, 13 partial, all checked, and 4 not covered", cells.length === 25 &&
    covered.length === 8 && partial.length === 13 && openCells.length === 4 &&
    [...covered, ...partial].every((c) => c.state === "available"), JSON.stringify(cells.map((c) => c.coverage)));
  check("each covered cell shows its statement, period, scope and source",
    covered.every((c) => c.statement.length > 20 && c.facts.join(",") === "Period,Scope,Source"));
  check("each partial cell shows its statement, period, what was measured, what is missing and source",
    partial.every((c) => c.statement.length > 20 && c.facts.join(",") === "Period,Measured,Missing,Source"));
  check("each cell not covered says why", openCells.every((c) => c.reason.startsWith("No retained source states")));
  const caption = await evaluate(`(() => { const c = document.querySelector("#coverage-caption");
    return { text: c.textContent, covered: Number(c.dataset.covered), partial: Number(c.dataset.partial),
      open: Number(c.dataset.notCovered) }; })()`);
  check("with every source verified, the caption says so and no cell is marked not verified",
    caption.text.includes("Every covered and partial cell is verified on this read.") &&
    (await count("[data-cell] [data-unverified]")) === 0, caption.text);
  check("the caption's three counts are those of the cells shown, and add up to 25",
    caption.covered === covered.length && caption.partial === partial.length && caption.open === openCells.length &&
    caption.covered + caption.partial + caption.open === 25 &&
    caption.text.includes("8 covered") && caption.text.includes("13 partial") && caption.text.includes("4 not covered"),
    JSON.stringify(caption));
  const marks = await evaluate(`[...document.querySelectorAll(".thesis-coverage-grid .thesis-coverage-mark")]
    .map((m) => m.dataset.coverage)`);
  check("the coverage map agrees: 8 covered, 13 partial, 4 open",
    marks.length === 25 && marks.filter((m) => m === "available").length === 8 &&
    marks.filter((m) => m === "partial").length === 13 && marks.filter((m) => m === "open").length === 4,
    marks.join(","));
  const terms = await evaluate(`(() => { const facts = (id) => Object.fromEntries([...document.querySelectorAll(
    "#" + id + " .thesis-cell-facts div")].map((d) => [d.querySelector("dt").textContent, d.querySelector("dd").textContent]));
    return { mueller: facts("cell-semis-price"), muellerText: document.querySelector("#cell-semis-price .thesis-statement-text").textContent,
      fcx: facts("cell-mining-price"), us: facts("cell-smelting-refining-inventories"),
      stockpiles: facts("cell-mining-inventories"), fabricator: facts("cell-semis-inventories") }; })()`);
  check("pricing terms are not a price: Mueller's cell is partial, says no price is given and shows no figure",
    terms.mueller.Measured.includes("no price") && !/\d/.test(terms.muellerText), JSON.stringify(terms.mueller));
  check("Freeport's terms and price, U.S. refined stocks and the two company stock cells read as partial",
    terms.fcx.Measured.startsWith("One producer, Freeport-McMoRan") && terms.us.Measured.startsWith("United States only") &&
    terms.stockpiles.Source.includes("Freeport-McMoRan") && terms.fabricator.Source.includes("Mueller Industries") &&
    [terms.fcx, terms.us, terms.stockpiles, terms.fabricator].every((f) => f.Missing.length > 20), JSON.stringify(terms));
  const icsg = latest.references.find((item) => item.id === "icsg-forecast-2026-10");
  const links = await evaluate(`(() => { const c = document.querySelector("[data-cell=cell-smelting-refining-quantity]");
    const l = c.querySelector("[data-reference=icsg-forecast-2026-10]");
    const b = document.querySelector("[data-cell=cell-mining-rigidity] [data-reference=bhp-ore-grades]");
    const s = document.querySelector("[data-cell=cell-mining-rigidity] [data-reference=spglobal-discoveries]");
    return { icsg: l?.textContent ?? "", href: l?.querySelector("a.library-external")?.getAttribute("href"),
      bhp: b?.textContent ?? "", sp: s?.textContent ?? "", page: document.body.innerText }; })()`);
  check("the ICSG link sits beside smelting and refining quantity with its attributed direction and date",
    links.href === icsg.url && links.icsg.includes(icsg.note) && links.icsg.includes("14 Oct 2026"), links.icsg);
  check("the BHP link shows no estimate, and S&P Global reads as not used",
    links.bhp.includes("Not checked in the original") && !links.page.includes("40%") && links.sp.includes("Not used"));

  // 3. Readings, observations, version 1.
  const readings = await evaluate(`[...document.querySelectorAll("[data-reading]")].map((e) => { const r = e.getBoundingClientRect();
    return { top: Math.round(r.top), left: Math.round(r.left), bottom: Math.round(r.bottom),
      logic: [...e.querySelectorAll(".thesis-logic-tag")].map((t) => t.textContent),
      weakeners: e.querySelectorAll(".thesis-weakeners li").length }; })`);
  check("two readings side by side on a wide screen, each with economic logic marked and what would weaken it",
    readings.length === 2 && readings[0].top === readings[1].top && readings[0].left < readings[1].left &&
    readings.every((r) => r.logic.length > 0 && r.logic.every((t) => t === "Economic logic") && r.weakeners > 0) &&
    readings.flatMap((r) => r.logic).length === 3, JSON.stringify(readings));
  const together = await evaluate(`document.querySelector("[data-element=readings-together]")?.innerText ?? ""`);
  check("the together statement says both can operate at once and low charges alone do not decide",
    together.includes("can operate at the same time") && together.includes("do not decide between the two readings"));
  const observations = await evaluate(`[...document.querySelectorAll("[data-observation]")]
    .map((o) => o.querySelector(".thesis-observation-when")?.textContent ?? "")`);
  check("five dated observations, apart from the readings", observations.length === 5 &&
    observations.every((when) => /\d{4}/.test(when)), observations.join(" | "));
  const reach = await evaluate(`(() => { const s = document.querySelector("section#observations");
    const t = s.querySelector("[data-element=observations-through]"); const a = s.querySelector(".thesis-apart");
    const list = s.querySelector(".thesis-observations");
    return { through: t?.innerText ?? "", state: t?.dataset.state, before: !!(t && list &&
      (t.compareDocumentPosition(list) & Node.DOCUMENT_POSITION_FOLLOWING)), apart: a?.innerText ?? "",
      href: a?.querySelector("a.library-external")?.getAttribute("href"), inList: list.innerText }; })()`);
  check("beside the observations, the line says they reach 2 March 2026 and the period of each price",
    reach.state === "available" && reach.before && ["2 March 2026", "January 2026", "since 2024",
      "2025 annual average", "31 December 2025"].every((words) => reach.through.includes(words)), reach.through);
  check("the October ICSG forecast is shown apart from the observations, as a link with its attributed direction",
    reach.href === icsg.url && reach.apart.includes(icsg.note) && reach.apart.includes("14 Oct 2026") &&
    reach.apart.toLowerCase().includes("not an observation") && !reach.inList.includes("ICSG"), reach.apart);
  check("no claim about a peak or a later fall is added to the observations",
    !/September|November|peak/.test(reach.through + reach.inList), reach.inList);
  check("the page's own words make no recommendation and state no price direction",
    chromeWords(await evaluate("document.body.innerText"), latest).length === 0);
  await shoot("desktop-1-header");
  await shoot("desktop-2-coverage-map", "section#chain");
  await shoot("desktop-3-concentrate", "[data-stage=concentrate]");
  await shoot("desktop-4-smelting", "[data-stage=smelting-refining]");
  await shoot("desktop-4b-semis", "[data-stage=semis]");
  await shoot("desktop-5-readings", "section#readings");
  await shoot("desktop-6-observations", "section#observations");
  await shoot("desktop-6b-apart", ".thesis-apart");
  await shoot("desktop-7-outside", "section#outside");
  const footer = await evaluate(`(() => { const e = document.querySelector("[data-source=iea-commentary-2026-03]");
    const row = (name) => e?.querySelector("[data-selection-" + name + "]")?.innerText ?? "";
    return { state: e?.dataset.state, detail: e?.querySelector(".thesis-source-state")?.innerText ?? "",
      kept: row("kept"), hashes: row("hashes"), find: row("find"),
      headings: [...(e?.querySelectorAll(".thesis-selection-headings li") ?? [])].map((li) => li.textContent),
      others: document.querySelectorAll("[data-source]:not([data-source=iea-commentary-2026-03]) [data-selection-kept]")
        .length }; })()`);
  check("the commentary verifies on its selection alone, the page not on this machine",
    footer.state === "verified" && footer.detail.includes("page itself is not kept here"), footer.detail);
  check("the footer says what was kept: a selection of the IEA's own sentences, not the whole page, and what was left out",
    footer.kept.includes("not the whole page") && footer.kept.includes("154, 155, 159, 173, 174, 175, 181, 185, 186") &&
    footer.kept.includes("attributes by a link to another publisher") && footer.others === 0, footer.kept);
  check("the footer gives the page's SHA-256 as received apart from the kept selection's",
    footer.hashes.includes(`Page as received (not kept here): SHA-256 ${PAGE_SHA}`) &&
    footer.hashes.includes("296,395 bytes") && footer.hashes.includes(`Selection kept: SHA-256 ${SELECTION_SHA}`),
    footer.hashes);
  check("the footer tells a reader how to find each sentence, under the page's own section headings",
    footer.find.includes("search for the quoted words") && footer.headings.length === 4 &&
    footer.headings[0].startsWith("¶ 154, 155: under “Copper is set to face a major supply deficit") &&
    footer.headings[3].startsWith("¶ 181, 185, 186: under"), JSON.stringify(footer.headings));
  await shoot("desktop-9-source-selection", "[data-source=iea-commentary-2026-03]");
  check("version 1 opens at its own address with no version 2 part", await open("/theses/copper/versions/1", 1) &&
    (await count("[data-cell]")) === 0 && (await count("section#chain")) === 0 &&
    (await count("[data-thesis-section]")) === 12);  // The header and the 11 sections after it.
  await shoot("desktop-8-version-1");

  // 4. A phone.
  await send("Emulation.setDeviceMetricsOverride", { width: 390, height: 844, deviceScaleFactor: 2, mobile: true });
  await open("/theses/copper", 2);
  await sleep(300);
  const phone = await evaluate(`(() => { const r = [...document.querySelectorAll("[data-reading]")].map((e) => e.getBoundingClientRect());
    return { wide: document.documentElement.scrollWidth, stacked: r[1].top >= r[0].bottom,
      grid: document.querySelector(".thesis-coverage-grid").getBoundingClientRect().right }; })()`);
  check("a 390 px screen: no sideways scrolling, readings stacked, the coverage map inside the screen",
    phone.wide <= 390 && phone.stacked && phone.grid <= 390, JSON.stringify(phone));
  await shoot("phone-1-header");
  await shoot("phone-2-coverage-map", "section#chain");
  await shoot("phone-3-cell", "#cell-concentrate-price");
  await shoot("phone-3b-partial", "#cell-semis-price");
  await shoot("phone-3c-observations", "section#observations");
  await shoot("phone-3d-apart", ".thesis-apart");
  await shoot("phone-4-readings", "section#readings");
  await shoot("phone-5-together", "[data-element=readings-together]");
  await shoot("phone-6-outside", "section#outside");
  await shoot("phone-7-source-selection", "[data-source=iea-commentary-2026-03]");
  await send("Emulation.setDeviceMetricsOverride", { width: 1280, height: 900, deviceScaleFactor: 1, mobile: false });

  // 5. The commentary missing, then changed, in the copy.
  const original = readFileSync(join(copy, COMMENTARY));
  const states = () => evaluate(`Object.fromEntries([...document.querySelectorAll("[data-state]")]
    .map((e) => [e.dataset.cell ?? e.dataset.reading ?? e.dataset.observation ?? e.dataset.element ?? e.id, e.dataset.state])
    .filter(([id]) => id))`);
  for (const [name, change, expected] of [["removed", () => rmSync(join(copy, COMMENTARY)), "unavailable"],
    ["altered", () => writeFileSync(join(copy, COMMENTARY), Buffer.concat([original, Buffer.from("\n")])),
      "needs_revalidation"]]) {
    change();
    await open("/theses/copper", 2);
    await waitFor(`!!document.querySelector("[data-cell] .thesis-withheld")`);
    const found = await states();
    const withheld = Object.entries(found).filter(([, state]) => state !== "available").map(([id]) => id).sort();
    check(`the commentary ${name}: exactly its 15 parts read ${expected}, every other part checked`,
      JSON.stringify(withheld) === JSON.stringify([...CITE_COMMENTARY].sort()) &&
      withheld.every((id) => found[id] === expected), JSON.stringify(withheld));
    check(`the commentary ${name}: withheld cells show their problems; every Not covered reason and Missing line stays`,
      (await count("[data-cell] .thesis-withheld")) === 7 && (await count(".thesis-cell-reason")) === 4 &&
      (await count("[data-cell] .thesis-cell-missing")) === 13);
    const split = () => evaluate(`(() => { const c = document.querySelector("#coverage-caption");
      const marks = [...document.querySelectorAll(".thesis-coverage-grid .thesis-coverage-mark")];
      const withheld = (k) => marks.filter((m) => /unavailable|needs_revalidation/.test(m.dataset.coverage) &&
        m.dataset.class === k).length;
      return { classes: [c.dataset.covered, c.dataset.partial, c.dataset.notCovered].map(Number),
        unverified: [c.dataset.unverifiedCovered, c.dataset.unverifiedPartial].map(Number), text: c.textContent,
        marks: [withheld("covered"), withheld("partial"), marks.filter((m) => m.dataset.coverage === "available").length,
          marks.filter((m) => m.dataset.coverage === "partial").length],
        tagged: [...document.querySelectorAll("[data-cell]")].filter((e) => e.querySelector("[data-unverified]"))
          .map((e) => [e.dataset.cell, e.dataset.coverage, e.querySelector(".thesis-cell-head .thesis-tag").textContent,
            !!e.querySelector(".thesis-cell-missing")]),
        wide: document.documentElement.scrollWidth }; })()`);
    const kept = await split();
    check(`the commentary ${name}: the classes still read 8, 13 and 4 from the 25 cells; 7 read not verified (5, 2)`,
      JSON.stringify(kept.classes) === "[8,13,4]" && JSON.stringify(kept.unverified) === "[5,2]" &&
      kept.text.includes("7 not verified on this read"), JSON.stringify(kept.classes) + kept.text);
    check(`the commentary ${name}: the map keeps covered and partial apart while not verified (5, 2; checked 3, 11)`,
      JSON.stringify(kept.marks) === "[5,2,3,11]", JSON.stringify(kept.marks));
    check(`the commentary ${name}: each such cell keeps its class, is marked not verified, and partial ones keep Missing`,
      kept.tagged.length === 7 && kept.tagged.every(([id, coverage, tag, missing]) => CITE_COMMENTARY.includes(id) &&
        tag === (coverage === "partial" ? "Partial" : "Covered") && missing === (coverage === "partial")) &&
      kept.tagged.filter((t) => t[1] === "partial").map((t) => t[0]).sort().join(",") ===
        "cell-smelting-refining-control,cell-smelting-refining-price", JSON.stringify(kept.tagged));
    await shoot(`withheld-${name}`, "[data-stage=concentrate]");
    await shoot(`withheld-${name}-map`, "section#chain");
    await shoot(`withheld-${name}-smelting`, "[data-stage=smelting-refining]");
    if (name === "removed") {
      await send("Emulation.setDeviceMetricsOverride", { width: 390, height: 844, deviceScaleFactor: 2, mobile: true });
      await open("/theses/copper", 2);
      await waitFor(`!!document.querySelector("[data-cell] .thesis-withheld")`);
      await sleep(300);
      const phoneKept = await split();
      check("the commentary removed, on a phone: the same split, no sideways scrolling",
        JSON.stringify(phoneKept.unverified) === "[5,2]" && phoneKept.tagged.length === 7 && phoneKept.wide <= 390,
        JSON.stringify(phoneKept.unverified) + phoneKept.wide);
      await shoot("phone-withheld-removed-map", "section#chain");
      await shoot("phone-withheld-removed-partial", "#cell-smelting-refining-price");
      await send("Emulation.setDeviceMetricsOverride", { width: 1280, height: 900, deviceScaleFactor: 1, mobile: false });
    }
    writeFileSync(join(copy, COMMENTARY), original);
  }
  await open("/theses/copper", 2);
  check("restored, every part is checked again",
    await waitFor(`document.querySelectorAll('[data-cell][data-state="available"]').length === 21`) &&
    (await count("[data-cell] .thesis-withheld")) === 0);

  check("reads write nothing: the committed content and the retained copy are unchanged",
    JSON.stringify(tree(join(repo, "content/theses"))) === JSON.stringify(contentBefore) &&
    JSON.stringify(tree(copy)) === JSON.stringify(copyBefore));
  const outside = requests.filter((r) => !r.url.startsWith(base) && !r.url.startsWith("data:"));
  check("only GET requests, to the local server only", requests.every((r) => r.method === "GET") &&
    outside.length === 0, JSON.stringify(outside.slice(0, 3)));
  check("no page errors", errors.length === 0, errors.slice(0, 3).join(" | "));
  console.log(`Screenshots: ${shots}`);
} catch (error) {
  check("the check ran to the end", false, error.stack ?? String(error));
} finally {
  for (const child of children) child.kill();
  await sleep(300);
  try { rmSync(join(root, "chrome"), { recursive: true, force: true }); } catch { /* Chrome may hold it briefly */ }
}
process.exit(results.every(Boolean) ? 0 : 1);
