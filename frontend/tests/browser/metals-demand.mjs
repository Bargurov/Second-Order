// Browser check of the copper page's "What drives demand" block (spec 2026-11-24-what-drives-demand-plates-design.md,
// sections 1 (round two), 3 and 4), written and run before the block exists. It reads the page only through the DOM
// contract's attributes and visible text (data-demand-*), against tests/review_browser_server.py serving the committed
// content/metals against the retained copper sources folder, read-only.
//
//   sources folder: --sources <folder>, else SECOND_ORDER_COPPER_SOURCES, else <repo>/data/sector-sources/copper.
//   It must hold every file the committed sources.json names (the USGS CSV, the IEA workbook), the copper thesis's three
//   SEC filings (sec-tsla-2025, sec-scco-2025, sec-fcx-2025) and the acquisition records of all of them. Any one missing:
//   "INCOMPLETE: <the missing paths>" and exit code 2, before any server or browser starts.
//
// Two runs, each at 1280 px and at 375 px (mobile emulation):
//   retained        the folder as it is;
//   tesla-changed   a temporary copy with one byte of sec-tsla-2025/tsla-20251231.htm flipped (deleted afterwards).
// Checks, named, PASS or FAIL with a reason (exit 1 on any FAIL); when check 1 fails the block checks that follow
// (2, 3, 4, 5, 9) are SKIPPED, while the page-wide checks (6, 7, 8) still run:
//   1. the first plate is "Electric vehicles", the second "Other uses"; at 1280 the next three share one row;
//   2. the closed lead plate: label, drawing, one sentence with one AI tag, summary, in that order; both summary lines;
//      at 375 the summary lies below the sentence and above the figure; no step label, quotation mark, key line or sum;
//   3. the opened lead plate: three steps (step 3 headed "Tesla lists copper among its raw materials"), six quotes (two when the Tesla file is changed),
//      the key (4 lines, with its "General illustration" and "Not marked as copper" marks), the formula line;
//   4. the figure: "The rise, enlarged 8.7 times", the two labels under the bars, and "10.2 times" for Current Policies
//      2030 (set through the two selects with real input events);
//   5. every tile shows YEAR (or YEARS), OUT OF, SOURCE and KIND; Other uses shows "71.2%" and "one combined row";
//   6. neither "①" nor "②" in document.body.innerText;
//   7. no sideways scroll, and every image loaded;
//   8. only GET requests to the local host;
//   9. (tesla-changed run only) every sentence still shows, the EV backing line is absent, steps 1 and 3 say their
//      passage could not be checked, step 2's Southern Copper quote is shown;
//  10. the drawn enlargement (ruling R19): the upper bar's end piece ([data-demand-upper-end]) is 1/10.2 of the lower
//      bar's width ([data-demand-lower-bar]) for Current Policies 2030 and 1/8.7 for Stated Policies 2030, within 1 px.
// SECOND_ORDER_SCREENSHOTS=<folder> saves demand-<run>-<desktop|phone>-<closed|opened>-N.png (2,400 px segments; run
// retained or tesla-changed), the lead plate closed and opened.
//
//   cd frontend; npm run build; npm run test:browser:metals-demand
//   cd frontend; npm run test:browser:metals-demand:missing       (expected: INCOMPLETE, exit code 2)
import { cpSync, existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { chromePath, freePort, startChrome, startServer } from "./metals-kit.mjs";
import { noSideways, q, shoot, tap } from "./aluminum-kit.mjs";

const repo = resolve(dirname(fileURLToPath(import.meta.url)), "../../..");
const python = process.env.SECOND_ORDER_PYTHON ?? "python";
const shots = process.env.SECOND_ORDER_SCREENSHOTS ?? null;

// --- The sources folder, and what it must hold ---------------------------------------------------------------------
const argAt = process.argv.indexOf("--sources");
const sourcesArg = argAt >= 0 ? process.argv[argAt + 1] : undefined;
const sources = resolve(sourcesArg ?? process.env.SECOND_ORDER_COPPER_SOURCES ?? join(repo, "data/sector-sources/copper"));
const readJson = (path) => JSON.parse(readFileSync(path, "utf8"));
const THESIS_SOURCES = ["sec-tsla-2025", "sec-scco-2025", "sec-fcx-2025"];
// The copper thesis's latest version, as the server reads it (metals_demand_text.passages: the index's last entry).
const thesisIndex = readJson(join(repo, "content/theses/copper/index.json"));
const thesisLatest = thesisIndex.versions[thesisIndex.versions.length - 1].file;
const entries = [...readJson(join(repo, "content/metals/sources.json")).sources,
  ...readJson(join(repo, "content/theses/copper", thesisLatest)).sources.filter((entry) => THESIS_SOURCES.includes(entry.id))];
for (const id of THESIS_SOURCES) if (!entries.some((entry) => entry.id === id)) throw new Error(`The copper thesis names no ${id}.`);
const required = [...new Set(entries.flatMap((entry) => [`${entry.folder}/${entry.name}`,
  `acquisitions/${entry.approval_id}/outcome-${entry.attempt}.json`]))];
const missing = required.filter((path) => !existsSync(join(sources, path)));
if (missing.length > 0) {
  console.log(`INCOMPLETE: ${missing.join(", ")}`);
  process.exit(2);
}
if (!chromePath) throw new Error("Chrome was not found; set SECOND_ORDER_CHROME to its executable.");
if (!existsSync(join(repo, "frontend/dist/index.html"))) throw new Error("Build the client first: npm run build");

// --- Reporting -----------------------------------------------------------------------------------------------------
const results = [];
let tag = "";
const check = (name, ok, detail = "") => {
  results.push(!!ok);
  console.log(`${ok ? "PASS" : "FAIL"}  ${tag}${name}${detail && !ok ? `  (${detail})` : ""}`);
};
const skipped = (name, why) => console.log(`SKIPPED  ${tag}${name}  (${why})`);
const squash = (text) => String(text ?? "").replace(/[\s ]+/g, " ").trim();

const AI_DRAFT = "AI draft, awaiting your review";
const LEAD = "article[data-demand-plate=\"Electric vehicles\"]";
const SHARE_LINE = "2.9% of all copper demand in 2025 · 794 of 27,775 kt";
const PART_LINE = "27.0% of the projected rise, 2025 → 2030, Stated Policies scenario · +969 of +3,595 kt";
const FORMULA = "(27,775 + 3,595) ÷ 3,595 = 8.7 times";
const UNCHECKED = "The passage that backs this step could not be checked on this read.";

const root = mkdtempSync(join(tmpdir(), "second-order-demand-check-"));
const children = [];

/** One run: the server on `folder`, one Chrome, both widths. */
async function run({ name, folder, changed }) {
  const served = join(root, `served-${name}`);
  mkdirSync(served);
  const port = await freePort();
  const base = `http://127.0.0.1:${port}`;
  await startServer({ python, repo, served, port, args: ["--metals", folder], children });
  const chrome = await startChrome({ profile: join(root, `chrome-${name}`), children });
  const { send, evaluate, waitFor, requests, errors } = chrome;
  await send("Page.enable"); await send("Runtime.enable"); await send("Network.enable"); await send("Log.enable");
  const text = (selector, scope = "document") => evaluate(`${scope}.querySelector(${q(selector)})?.innerText ?? ""`);
  const count = (selector) => evaluate(`document.querySelectorAll(${q(selector)}).length`);

  for (const [width, mobile, label] of [[1280, false, "desktop"], [375, true, "phone"]]) {
    tag = `[${name} ${width}] `;
    console.log(`\n--- ${name}, ${width} px ---`);
    await send("Emulation.setDeviceMetricsOverride",
      { width, height: mobile ? 812 : 900, deviceScaleFactor: mobile ? 2 : 1, mobile });
    const firstRequest = requests.length;
    await send("Page.navigate", { url: "about:blank" });
    await waitFor(`location.href === "about:blank"`, 5000);
    await send("Page.navigate", { url: `${base}/metals#by-metal:copper` });
    // The block when it exists; before it, the page's existing "Industrial uses" block shows the page itself loaded.
    const loaded = await waitFor(`document.readyState === "complete" && (!!document.querySelector("section[data-demand]") ||
      document.body.textContent.includes("Industrial uses"))`, 20000);
    await evaluate(`new Promise((done) => setTimeout(done, 600))`);
    const industrial = await evaluate(`document.body.textContent.includes("Industrial uses")`);

    // 1. The first and second plates, and the row of three.
    const plates = await evaluate(`[...document.querySelectorAll("section[data-demand] article[data-demand-plate]")]
      .map((e) => ({ name: e.dataset.demandPlate, top: Math.round(e.getBoundingClientRect().top + scrollY) }))`);
    const haveLead = (await count(LEAD)) > 0;
    let ok1 = haveLead && plates[0]?.name === "Electric vehicles" && plates[1]?.name === "Other uses" && plates.length >= 5;
    let why1 = haveLead ? `the plates are ${plates.map((p) => p.name).join(", ") || "none"}` : "the Electric vehicles plate was not found";
    if (ok1 && !mobile) {
      const row = plates.slice(2, 5).map((p) => p.top);
      ok1 = Math.max(...row) - Math.min(...row) <= 2;
      why1 = `the next three plates start at ${row.join(", ")} px`;
    }
    if (!haveLead) why1 += loaded && industrial ? `; the page's existing "Industrial uses" block is present`
      : `; the page's "Industrial uses" block is ${industrial ? "present" : "absent"}`;
    check("1. the first plate is Electric vehicles, the second Other uses; at 1280 the next three share one row", ok1, why1);

    const blockChecks = {
      "2. the closed lead plate": null, "3. the opened lead plate": null, "4. the figure": null,
      "10. the drawn enlargement": null,
      "5. every tile shows its four rows; Other uses": null, ...(changed ? { "9. the changed Tesla file": null } : {}),
    };
    if (!ok1) {
      for (const name2 of Object.keys(blockChecks)) skipped(name2, "check 1 failed: there is no block to read");
    } else {
      // 2. The closed lead plate.
      if (shots) await shoot(shots, `demand-${name}-${label}-closed`, chrome);
      const closed = await evaluate(`(() => { const plate = document.querySelector(${q(LEAD)});
        const one = (s) => plate.querySelector(s);
        const order = ["[data-demand-illustration-label]", "img[data-demand-drawing]", "[data-demand-sentence]",
          "[data-demand-summary]"].map(one);
        const inOrder = order.every((e, i) => e && (i === 0 || (order[i - 1].compareDocumentPosition(e) & 4) !== 0));
        const visibleTags = [...plate.querySelectorAll("[data-demand-tag]")].filter((e) => e.innerText.trim() !== "")
          .map((e) => e.innerText.trim());
        const sentence = one("[data-demand-sentence]"), summary = one("[data-demand-summary]"), figure = one("figure[data-demand-figure]");
        const box = (e) => e ? e.getBoundingClientRect() : null;
        return { label: one("[data-demand-illustration-label]")?.innerText ?? "", inOrder, sentences: plate.querySelectorAll("[data-demand-sentence]").length,
          tags: visibleTags, share: one('[data-demand-summary-line="share"]')?.innerText ?? "",
          part: one('[data-demand-summary-line="part"]')?.innerText ?? "", summary: summary?.innerText ?? "",
          sentenceBottom: box(sentence)?.bottom ?? null, summaryTop: box(summary)?.top ?? null, figureTop: box(figure)?.top ?? null,
          stepLabels: [...plate.querySelectorAll("[data-demand-step-label]")].filter((e) => e.innerText.trim() !== "").length,
          text: plate.innerText }; })()`);
      const illustration = squash(closed.label);
      const tagsOk = closed.tags.length === 1 && closed.tags[0] === AI_DRAFT;
      const summaryOk = squash(closed.share).includes(SHARE_LINE) && squash(closed.part).includes(PART_LINE);
      const phoneOk = !mobile || (closed.summaryTop > closed.sentenceBottom && closed.summaryTop < closed.figureTop);
      const shown = closed.text;
      const stray = ["“", "”", "Left circle", "(27,775 + 3,595)"].filter((s) => shown.includes(s));
      check("2. closed, the lead plate reads label, drawing, one sentence with one AI draft tag, then the summary; closed it shows no step label, quotation mark, key line or sum",
        illustration.includes("General illustration · not to scale") && closed.inOrder && closed.sentences === 1 && tagsOk &&
        summaryOk && phoneOk && closed.stepLabels === 0 && stray.length === 0,
        `label "${illustration}", in order ${closed.inOrder}, sentences ${closed.sentences}, tags ${JSON.stringify(closed.tags)}, ` +
        `share "${squash(closed.share)}", part "${squash(closed.part)}", summary top ${closed.summaryTop} vs sentence bottom ` +
        `${closed.sentenceBottom} and figure top ${closed.figureTop}, step labels ${closed.stepLabels}, shown anyway ${JSON.stringify(stray)}`);

      // 3. Open the lead plate and read it.
      const opened = async () => {
        const tapped = await tap(chrome, `${LEAD} [data-demand-opener]`);
        const isOpen = `(() => { const o = document.querySelector(${q(LEAD)} + " [data-demand-opened]");
          return !!o && o.innerText.trim() !== ""; })()`;
        if (!(await waitFor(isOpen, 3000))) {
          await evaluate(`document.querySelector(${q(LEAD)} + " [data-demand-opener]")?.click(); true`);
          await waitFor(isOpen, 3000);
        }
        return tapped;
      };
      const tapped = await opened();
      const open = await evaluate(`(() => { const plate = document.querySelector(${q(LEAD)});
        const steps = [...plate.querySelectorAll("[data-demand-step]")];
        const keys = [...plate.querySelectorAll("[data-demand-key] li")].map((e) => e.textContent.replace(/\\s+/g, " ").trim());
        return { opener: !!plate.querySelector("[data-demand-opener]"), steps: steps.length,
          step3: steps[2]?.querySelector("[data-demand-step-label]")?.textContent.replace(/\\s+/g, " ").trim() ?? "",
          quotes: plate.querySelectorAll("[data-demand-quote]").length, keys,
          formula: plate.querySelector("[data-demand-formula]")?.textContent.replace(/\\s+/g, " ").trim() ?? "" }; })()`);
      const keyWith = (start, mark) => open.keys.some((line) => line.includes(start) && line.includes(mark));
      const keyOk = open.keys.length === 4 && keyWith("Left circle", "General illustration") &&
        keyWith("Right circle", "General illustration") && keyWith("Under the floor", "Not marked as copper");
      check("3. opened, the lead plate holds three steps (step 3 headed \"Tesla lists copper among its raw materials\"), six quotes (two when the Tesla file is changed), the key and the formula line",
        open.steps === 3 && open.step3.includes("Tesla lists copper among its raw materials") && open.quotes === (changed ? 2 : 6) && keyOk &&
        open.formula.includes(FORMULA),
        `opener ${open.opener}, tap ${JSON.stringify(tapped)}, steps ${open.steps}, step 3 "${open.step3}", quotes ${open.quotes}, ` +
        `key lines ${JSON.stringify(open.keys)}, formula "${open.formula}"`);
      if (shots) await shoot(shots, `demand-${name}-${label}-opened`, chrome);

      check("Demand uses a single focused dialog", await evaluate(`!!document.querySelector('dialog[open] [data-demand-opened]')`), "no detail dialog");
      await tap(chrome, "dialog[open] .metal-dismiss");
      check("Closing restores focus to the original copper card",
        await waitFor(`document.activeElement.matches('[data-demand-opener]') && !document.querySelector('dialog[open]')`, 1500),
        "focus lost");

      // 4. The figure, and the scenario and year selects.
      const figure = () => evaluate(`(() => { const f = document.querySelector(${q(LEAD)} + " figure[data-demand-figure]");
        const t = (s) => f?.querySelector(s)?.textContent.replace(/\\s+/g, " ").trim() ?? "";
        return { enlarged: t("[data-demand-enlarged]"), upper: t("[data-demand-under-upper]"), lower: t("[data-demand-under-lower]") }; })()`);
      const first = await figure();
      const drawn = () => evaluate(`(() => { const f = document.querySelector(${q(LEAD)} + " figure[data-demand-figure]");
        const w = (s) => f?.querySelector(s)?.getBoundingClientRect().width ?? null;
        return { end: w("[data-demand-upper-end]"), lower: w("[data-demand-lower-bar]") }; })()`);
      const choose = (selector, value) => evaluate(`(() => { const s = document.querySelector(${q(selector)}); if (!s) return false;
        const set = Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, "value").set; set.call(s, ${q(value)});
        s.dispatchEvent(new Event("input", { bubbles: true })); s.dispatchEvent(new Event("change", { bubbles: true }));
        return s.value === ${q(value)}; })()`);
      const set1 = await choose("select[data-demand-scenario]", "cps");
      const set2 = await choose("select[data-demand-year]", "2030");
      const changedUp = await waitFor(`document.querySelector(${q(LEAD)} + " [data-demand-enlarged]")?.textContent.includes("10.2 times")`, 5000);
      const second = await figure();
      const drawnCps = await drawn();
      await choose("select[data-demand-scenario]", "steps");
      await choose("select[data-demand-year]", "2030");
      await waitFor(`document.querySelector(${q(LEAD)} + " [data-demand-enlarged]")?.textContent.includes("8.7 times")`, 5000);
      const drawnSteps = await drawn();
      check("4. the figure reads \"The rise, enlarged 8.7 times\", names the two shares under its bars, and reads \"10.2 times\" for Current Policies 2030",
        first.enlarged.includes("The rise, enlarged 8.7 times") && first.upper.includes("2.9% of all copper demand in 2025") &&
        first.lower.includes("27.0% of the projected rise") && set1 && set2 && changedUp &&
        second.enlarged.includes("The rise, enlarged 10.2 times"),
        `enlarged "${first.enlarged}", upper "${first.upper}", lower "${first.lower}", selects set ${set1}/${set2}, after the change "${second.enlarged}"`);

      // 10. The drawn enlargement: the lower bar is the end piece of the upper one enlarged by the stated factor.
      const fits = (d, factor) => d.end !== null && d.lower !== null && Math.abs(d.end - d.lower / factor) <= 1;
      const px = (value) => (value === null ? "none" : value.toFixed(2));
      check("10. the drawing enlarges the rise by the stated factor: the upper bar's end piece is 1/10.2 of the lower bar for Current Policies 2030 and 1/8.7 for Stated Policies 2030, within 1 px",
        fits(drawnCps, 10.2) && fits(drawnSteps, 8.7),
        `Current Policies 2030: end piece ${px(drawnCps.end)} px, lower bar ${px(drawnCps.lower)} px ÷ 10.2 = ` +
        `${drawnCps.lower === null ? "none" : px(drawnCps.lower / 10.2)} px; Stated Policies 2030: end piece ${px(drawnSteps.end)} px, ` +
        `lower bar ${px(drawnSteps.lower)} px ÷ 8.7 = ${drawnSteps.lower === null ? "none" : px(drawnSteps.lower / 8.7)} px`);

      // 5. The tiles, and Other uses.
      const tiles = await evaluate(`[...document.querySelectorAll("section[data-demand] [data-demand-tile]")].map((tile) => ({
        plate: tile.closest("[data-demand-plate]")?.dataset.demandPlate ?? "", kind: tile.dataset.demandTile,
        rows: [...tile.querySelectorAll("dt")].map((e) => e.textContent.replace(/\\s+/g, " ").trim().toUpperCase()) }))`);
      const wanted = [["YEAR", "YEARS"], ["OUT OF"], ["SOURCE"], ["KIND"]];
      const lacking = tiles.filter((t) => !wanted.every((alts) => alts.some((a) => t.rows.includes(a))))
        .map((t) => `${t.plate}/${t.kind}: ${t.rows.join("|")}`);
      const platesWithTiles = new Set(tiles.map((t) => t.plate));
      const everyPlate = plates.every((p) => platesWithTiles.has(p.name));
      const other = await evaluate(`document.querySelector('article[data-demand-plate="Other uses"]')?.textContent.replace(/\\s+/g, " ") ?? ""`);
      check("5. every tile shows YEAR (or YEARS), OUT OF, SOURCE and KIND; Other uses shows 71.2% and \"one combined row\"",
        tiles.length > 0 && lacking.length === 0 && everyPlate && other.includes("71.2%") && other.includes("one combined row"),
        `${tiles.length} tiles, lacking rows: ${JSON.stringify(lacking)}, plates without a tile ${JSON.stringify(plates.filter((p) => !platesWithTiles.has(p.name)).map((p) => p.name))}, ` +
        `Other uses "${other.slice(0, 120)}"`);

      // 9. The changed Tesla file.
      if (changed) {
        await opened();
        const t = await evaluate(`(() => { const plates = [...document.querySelectorAll("section[data-demand] article[data-demand-plate]")];
          const lead = document.querySelector(${q(LEAD)});
          const steps = [...lead.querySelectorAll("[data-demand-step]")];
          const norm = (e) => (e?.textContent ?? "").replace(/\\s+/g, " ").trim();
          return { sentenceLess: plates.filter((p) => p.dataset.demandPlate !== "Other uses" &&
              norm(p.querySelector("[data-demand-sentence]")) === "").map((p) => p.dataset.demandPlate),
            backing: lead.querySelectorAll("[data-demand-backing]").length,
            unchecked: steps.map((s) => norm(s.querySelector("[data-demand-unchecked]"))),
            quotes: steps.map((s) => [...s.querySelectorAll("[data-demand-quote]")].length),
            step2: norm(steps[1]) }; })()`);
        check("9. with the Tesla file changed, every sentence still shows, the EV backing line is gone, steps 1 and 3 say their passage could not be checked, step 2's Southern Copper quote shows",
          t.sentenceLess.length === 0 && t.backing === 0 && t.unchecked[0] === UNCHECKED && t.unchecked[2] === UNCHECKED &&
          t.quotes[0] === 0 && t.quotes[2] === 0 && t.quotes[1] === 2 && t.step2.includes("Southern Copper"),
          `plates without a sentence ${JSON.stringify(t.sentenceLess)}, EV backing lines ${t.backing}, unchecked lines ${JSON.stringify(t.unchecked)}, ` +
          `quotes per step ${JSON.stringify(t.quotes)}, step 2 names Southern Copper ${t.step2.includes("Southern Copper")}`);
      }
    }

    // Page-wide checks, whether or not the block exists.
    const body = await evaluate(`document.body.innerText`);
    check("6. neither ① nor ② appears in the page's text", !body.includes("①") && !body.includes("②"),
      `found ${["①", "②"].filter((c) => body.includes(c)).join(" ")}`);
    const sideways = await evaluate(noSideways);
    const images = await evaluate(`[...document.images].filter((i) => !(i.complete && i.naturalWidth > 0)).map((i) => i.currentSrc || i.src)`);
    const widths = await evaluate(`({ scroll: document.documentElement.scrollWidth, client: document.documentElement.clientWidth })`);
    check("7. the page does not scroll sideways, and every image loaded", sideways && images.length === 0,
      `scrollWidth ${widths.scroll} vs clientWidth ${widths.client}, images not loaded ${JSON.stringify(images)}`);
    const sent = requests.slice(firstRequest);
    const away = sent.filter((r) => r.method !== "GET" || (!r.url.startsWith(`${base}/`) && !/^(data|blob|about):/.test(r.url)));
    check("8. only GET requests to the local host", sent.length > 0 && away.length === 0,
      `${sent.length} requests, other: ${JSON.stringify(away.slice(0, 5))}`);
    if (errors.length > 0) console.log(`NOTE  ${tag}page errors: ${JSON.stringify(errors.slice(0, 3))}`);
    if (shots && !ok1) await shoot(shots, `demand-${name}-${label}-closed`, chrome);
  }
  chrome.close();
}

try {
  await run({ name: "retained", folder: sources, changed: false });

  // The changed Tesla file: a temporary copy with one byte of the middle flipped.
  const copy = join(root, "sources-tesla-changed");
  try {
    cpSync(sources, copy, { recursive: true });
    const file = join(copy, "sec-tsla-2025/tsla-20251231.htm");
    const bytes = readFileSync(file);
    bytes[Math.floor(bytes.length / 2)] ^= 0xff;
    writeFileSync(file, bytes);
    await run({ name: "tesla-changed", folder: copy, changed: true });
  } finally {
    try { rmSync(copy, { recursive: true, force: true }); } catch { /* Windows may hold a file briefly */ }
  }
} catch (error) {
  results.push(false);
  console.log(`FAIL  the check did not complete: ${error?.stack ?? error}`);
} finally {
  for (const child of children) child.kill();
  await new Promise((done) => setTimeout(done, 400));
  try { rmSync(root, { recursive: true, force: true }); } catch { /* Windows may hold a file briefly */ }
  const failed = results.filter((ok) => !ok).length;
  console.log(`\n${results.length - failed} passed, ${failed} failed`);
  process.exitCode = failed ? 1 : 0;
}
