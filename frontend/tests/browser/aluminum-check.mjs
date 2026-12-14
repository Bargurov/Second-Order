// The aluminium page (/metals/aluminum) in headless Chrome, over the review server and the SYNTHETIC aluminium package
// (tests/review_aluminum.py: made-up documents below a temporary root; data/ is never read). Desktop 1280 x 900 and a
// phone 375 x 812 with mobile emulation. Servers: verified (every file verified), csv-changed (the USGS CSV changed by a
// byte), copper-missing (the copper chapter PDF missing) and one with no --aluminum (an empty package: 503).
//  1 the Metals entry opens the page, Metals current, the crumbs      2 By metal's entry line opens it
//  3 the first view's figure holds no digit but the stage ordinals and the case pin's years; the caption; the arrows
//  4 the fills at 4 : 2 : 1       5 electricity at the smelting stage, the only gold   6 each part's control and detail
//  7 the case pin moves focus     8 at 375 px: nothing sideways, stacked vessels, each stage control and arrow once
//  9 csv-changed: outlines, the note, the partial header, no withheld record's number anywhere, no withheld row's words
// 10 copper-missing: only the copper chapter's quote is withheld   11 the uses fold: seven bullets, the basis
// 12 every detail row: a kind letter and a source line (or the AI-draft label), each calculation its formula; the
//    stages detail quotes USGS's rule in its own words
// 13 the figure's tiles and the case pin at 721, 1000 and 1280 px   14 no package: 503 and the not-prepared panel
// Throughout: only local GET requests and no page error. Screenshots go to SECOND_ORDER_SCREENSHOTS when it is set.
import { existsSync, mkdirSync, mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { chromePath, occurs, same, sleep, startChrome } from "./metals-kit.mjs";
import {
  AI_DRAFT, controlNamesIn, noSideways, NOT_TO_SCALE, openFolds, PARTS, q, replyOf, shoot, shownScript, startServer, tap,
} from "./aluminum-kit.mjs";

const repo = resolve(dirname(fileURLToPath(import.meta.url)), "../../..");
const python = process.env.SECOND_ORDER_PYTHON ?? "python";
if (!chromePath) throw new Error("Chrome was not found; set SECOND_ORDER_CHROME to its executable.");
if (!existsSync(join(repo, "frontend/dist/index.html"))) throw new Error("Build the client first: npm run build");

const root = mkdtempSync(join(tmpdir(), "second-order-aluminum-check-"));
const children = [];
const servers = [];
const results = [];
const check = (name, ok, detail = "") => {
  results.push(!!ok);
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}${detail && !ok ? `  (${detail})` : ""}`);
};
const serve = async (mode) => {
  const served = join(root, `served-${mode ?? "none"}`);
  mkdirSync(served);
  const base = await startServer({ python, repo, served, children }, mode);
  servers.push(base);
  return base;
};
const shots = process.env.SECOND_ORDER_SCREENSHOTS ?? null;

const CAPTION = "The fills stand in the proportion of a rule of thumb that USGS prints for the chain from ore to metal. "
  + "It is a rule of thumb, not a measurement of any plant or year, and nothing else in the drawing is to scale. "
  + "Arrows show material moving on, not trade between countries.";
const RULE = "Why these proportions?";
/** USGS's rule in its data release's own words: the stages detail quotes it (spec 4.4). */
const USGS_RULE = "As a general rule, 4 tons of dried bauxite is required to produce 2 tons of alumina, which, in turn, "
  + "can be used to produce 1 ton of aluminum.";
const ORDINALS = /[123] · (?:Mined|Refined|Smelted)/g;
/** The two arrows' accessible names: the visible verb, then what the arrow opens. */
const ARROW_NAMES = ["Refined: through the stages, the rule and its source", "Smelted: through the stages, the rule and its source"];
const arrowWords = (layout) => `[...document.querySelectorAll(${JSON.stringify(layout)})].filter((b) => b.getClientRects().length > 0)
  .map((b) => b.querySelector("span:not([aria-hidden])")?.textContent ?? "")`;
const ID = /^[a-z]{1,3}\.[\w.-]+$/;
const squash = (text) => String(text ?? "").replace(/\s+/g, " ").trim();

// ---------------------------------------------------------------- scripts that read the page
const ready = `!!document.querySelector("article[data-aluminum] h1") && !!document.querySelector(".al-figure")`;
const figureScript = `(() => { const f = document.querySelector(".al-figure"); const attrs = [f, ...f.querySelectorAll("*")]
  .flatMap((e) => ["aria-label", "title"].map((n) => e.getAttribute(n))).filter(Boolean);
  return { text: f.textContent, attrs, caption: f.querySelector("figcaption .al-caption-text")?.textContent ?? null,
    rule: f.querySelector(".al-rule-control")?.textContent ?? null, pin: f.querySelector(".al-pin")?.textContent ?? null,
    note: f.querySelector(".al-note")?.textContent ?? null, drawable: f.dataset.drawable,
    detailHidden: !document.querySelector("dialog[open] #al-detail") }; })()`;
/** The rendered heights of the three fills in pixels, from the 14-unit marks drawn at each fill's top (floor at 300), in the layout `within`. */
const fillScript = (within) => `(() => [...document.querySelectorAll(${q(within)} + " svg line")].filter((l) =>
  l.getAttribute("y1") === l.getAttribute("y2") && Math.abs(l.getAttribute("x2") - l.getAttribute("x1")) === 14)
  .map((l) => (300 - Number(l.getAttribute("y1"))) * l.getScreenCTM().d))()`;
const fillsPainted = `[...document.querySelectorAll(".al-stage svg [fill^='url(#']")].filter((e) =>
  /(ore|alumina|metal)\\)$/.test(e.getAttribute("fill"))).length`;
const measureLines = `document.querySelectorAll('.al-stage svg line[stroke-dasharray="1 5"]').length`;
const goldScript = `(() => { const probe = document.createElement("span"); document.body.appendChild(probe);
  const colour = (v) => { probe.style.color = "var(" + v + ")"; return getComputedStyle(probe).color; };
  const gold = new Set([colour("--barrel-crack"), colour("--barrel-crack-hatch")]); probe.remove();
  const props = ["fill", "stroke", "color", "backgroundColor", "borderTopColor", "borderLeftColor", "outlineColor"];
  const found = [...document.querySelectorAll("article[data-aluminum] *")].filter((e) => {
    const s = getComputedStyle(e); return props.some((p) => gold.has(s[p])); });
  return { gold: [...gold], count: found.length,
    outside: found.filter((e) => !e.closest(".al-power")).map((e) => e.tagName + "." + (e.getAttribute("class") ?? "")) }; })()`;
const electricityScript = `(() => { const rect = (e) => e.getBoundingClientRect();
  const of = (s) => [...document.querySelectorAll(s)].find((e) => e.getClientRects().length > 0) ?? null;
  const label = of(".al-power-label"); if (!label) return null;
  const cell = of('.al-stage[data-part="aluminum"]'), r = rect(cell), l = rect(label);
  return { text: label.textContent, stageProduct: cell.querySelector(".al-product").textContent,
    underCell: l.top >= r.bottom - 1 && l.left >= r.left - 1 && l.right <= r.right + 1 }; })()`;
const detailRows = `[...document.querySelectorAll("#al-detail .al-row")].map((r) => ({ state: r.dataset.state,
  kinds: [...r.querySelectorAll(".al-kind[data-kind]")].map((k) => k.dataset.kind),
  src: r.querySelector(".al-src")?.textContent ?? "", labels: [...r.querySelectorAll("[data-label]")].map((t) => t.textContent),
  formulas: [...r.querySelectorAll(".al-formula")].map((p) => p.textContent), fig: r.querySelector(".al-row-figure")?.textContent ?? "",
  why: r.querySelector(".al-withheld")?.textContent ?? null, text: r.querySelector(".al-text")?.textContent ?? null,
  quote: r.querySelector("blockquote")?.textContent ?? null }))`;
const ruleRowScript = `(() => { const r = document.querySelector('#al-detail .al-row[data-show="quote"]');
  return r ? { quote: r.querySelector("blockquote")?.textContent ?? null, text: r.textContent,
    record: r.querySelector("figure.al-quote")?.dataset.record ?? null, src: r.querySelector(".al-src")?.textContent ?? "" } : null; })()`;
const detailState = `(() => {
  const modal = document.querySelector("dialog:modal"), detail = modal?.querySelector("#al-detail");
  const tiles = [...(modal?.querySelectorAll("[data-stage]") ?? [])];
  const box = modal?.getBoundingClientRect();
  return { detail: detail?.dataset.detail, focused: modal?.contains(document.activeElement), closed: !modal && !document.querySelector("#al-detail"),
    title: detail?.querySelector("h2")?.textContent, activePart: document.activeElement?.dataset?.part,
    activeVisible: document.activeElement?.getClientRects().length > 0, tiles: tiles.map(t => t.dataset.stage),
    repeatedTitle: tiles.some(t => t.querySelector(".al-product")?.textContent === detail.querySelector("h2")?.textContent &&
      detail.querySelector("h2").getBoundingClientRect().width > 1),
    above: tiles.every(t => t.getBoundingClientRect().bottom <= detail.getBoundingClientRect().top + 1),
    centered: !!box && Math.abs(box.x + box.width/2 - innerWidth/2) <= 10 && Math.abs(box.y + box.height/2 - innerHeight/2) <= 10,
    fits: modal?.scrollWidth <= modal?.clientWidth }; })()`;
const withheldRows = `(() => { const page = document.querySelector("article[data-aluminum]"); const rows = new Set();
  page.querySelectorAll('[data-state="withheld"], [data-withheld]').forEach((e) => rows.add(e.closest(
    ".al-row, .al-item, .al-step-row, li, figure.al-quote, tr, .al-plant dd, td") ?? e));
  return { count: rows.size, text: [...rows].map((r) => r.textContent).join(" \\n "),
    attributes: [...rows].flatMap((r) => [r, ...r.querySelectorAll("*")]).flatMap((e) => [...e.attributes].map((a) => a.value)) }; })()`;
/** The Metals page's Deep research strip: each row's entry and line, with their boxes, and whether the page scrolls
 * sideways. */
const stripScript = `(() => { const box = document.querySelector("[data-deep-research]"), d = document.documentElement;
  const rect = (e) => { if (!e) return null; const b = e.getBoundingClientRect(); return { t: b.top, b: b.bottom, l: b.left, r: b.right }; };
  return { entries: box.querySelectorAll("[data-deep-entry]").length, sideways: d.scrollWidth > d.clientWidth,
    rows: [...box.querySelectorAll(".mt-deep-row")].map((row) => { const a = row.querySelector("[data-deep-entry]");
      const lines = row.querySelectorAll(".mt-deep-line");
      return { entry: a?.dataset.deepEntry ?? null, lines: lines.length, line: lines[0]?.textContent ?? "", a: rect(a), ln: rect(lines[0]) }; }) }; })()`;
/** Copper's row, then Aluminum's, each with exactly its own line, Copper's row ending before Aluminum's begins, and each
 * line on its link's row or below the link: never under the other entry. */
const pairedStrip = (s) => {
  const [cu, al] = s.rows;
  return s.entries === 2 && s.rows.length === 2 && !s.sideways && cu.entry === "copper" && al.entry === "aluminum" &&
    cu.lines === 1 && al.lines === 1 && cu.line.startsWith("Mine supply, recycling") && al.line.startsWith("From bauxite to metal") &&
    Math.max(cu.a.b, cu.ln.b) <= al.a.t + 1 && cu.ln.t >= cu.a.t - 2 && al.ln.t >= al.a.t - 2;
};
const geometryScript = `(() => {
  const figure = document.querySelector(".al-figure"), r = e => e.getBoundingClientRect(), frame = r(figure);
  const controls = [...figure.querySelectorAll("button")].map(r);
  const tiles = [...figure.querySelectorAll(".al-stage")];
  return { heights: tiles.map(t => r(t.querySelector("svg")).height),
    aligned: tiles.every(t => Math.abs(r(t).top - r(tiles[0]).top) < 1),
    separate: controls.every((a, i) => controls.slice(i+1).every(b =>
      a.right <= b.left + 1 || b.right <= a.left + 1 || a.top >= b.bottom - 1 || a.bottom <= b.top + 1)),
    inside: controls.every(b => b.left >= frame.left - 1 && b.right <= frame.right + 1 &&
      b.top >= frame.top - 1 && b.bottom <= frame.bottom + 1),
    unified: tiles.every(t => t.matches('button[aria-haspopup="dialog"]') && !!t.querySelector('.al-product')) }; })()`;
const smallControls = `[...document.querySelectorAll("article[data-aluminum] :is(button, summary, .al-crumbs a)")]
  .filter((e) => e.getClientRects().length > 0).map((e) => { const b = e.getBoundingClientRect();
  return { name: (e.getAttribute("aria-label") ?? e.textContent).trim().slice(0, 40), w: Math.round(b.width), h: Math.round(b.height) }; })
  .filter((c) => c.h < 43.5 || c.w < 43.5)`;
const navScript = `({ primary: [...document.querySelectorAll('.site-nav [aria-current="page"]')].map((e) => e.textContent),
  sub: [...document.querySelectorAll('.site-subnav [aria-current="page"]')].map((e) => e.textContent),
  topItems: [...document.querySelectorAll(".topbar a")].map((e) => e.textContent) })`;

try {
  // ---------------------------------------------------------------- the worlds
  const verifiedBase = await serve("verified");
  const verified = await replyOf(verifiedBase);
  check("the verified server shows every record: 23 of 23 files, nothing withheld, no provider called",
    verified.verified.sources === 23 && verified.verified.of === 23 &&
    Object.values(verified.records).every((r) => r.state === "available") && verified.provider_called === false,
    JSON.stringify(verified.verified));
  const csvBase = await serve("csv-changed");
  const csv = await replyOf(csvBase);
  const copperBase = await serve("copper-missing");
  const copper = await replyOf(copperBase);
  const noneBase = await serve(null);

  const { send, evaluate, waitFor, requests, errors, close } = await startChrome({ profile: join(root, "chrome"), children });
  await send("Page.enable"); await send("Runtime.enable"); await send("Log.enable"); await send("Network.enable");
  await send("DOM.enable"); await send("Accessibility.enable");
  const chrome = { send, evaluate };
  let at = verifiedBase;
  const load = async (path, wait = ready) => {
    await send("Page.navigate", { url: "about:blank" });
    await waitFor(`location.href === "about:blank"`, 5000);
    await send("Page.navigate", { url: `${at}${path}` });
    return waitFor(`document.readyState === "complete" && (${wait})`, 30000);
  };
  const size = (width, height, mobile = false) =>
    send("Emulation.setDeviceMetricsOverride", { width, height, deviceScaleFactor: mobile ? 2 : 1, mobile });
  const missed = [];
  const dismiss = async () => {
    await send("Input.dispatchKeyEvent", { type: "keyDown", key: "Escape", code: "Escape", windowsVirtualKeyCode: 27 });
    await send("Input.dispatchKeyEvent", { type: "keyUp", key: "Escape", code: "Escape", windowsVirtualKeyCode: 27 });
    await waitFor('!document.querySelector("dialog:modal")', 1000);
  };
  /** Choose `part` and wait until its detail stands open; a missed tap or a detail that does not open is recorded. */
  const open = async (part, where) => {
    if (await evaluate('!!document.querySelector("dialog:modal")')) await dismiss();
    const result = await tap(chrome, `.al-figure [data-part="${part}"]`);
    const shown = await waitFor(`document.getElementById("al-detail")?.dataset.detail === ${q(part)} && !!document.querySelector("dialog[open] #al-detail")`, 3000);
    if (!result.found || !result.hit || !shown) missed.push(`${where}: ${part}`);
    await sleep(100);
    return result;
  };
  const choose = async (part) => {
    const result = await tap(chrome, `.al-figure [data-part="${part}"]`);
    await sleep(100);
    return result;
  };

  // ---------------------------------------------------------------- 1 and 2: the entries
  await size(1280, 900);
  await load("/metals", `!!document.querySelector('[data-deep-entry="aluminum"]')`);
  const nav = await evaluate(navScript);
  const strips = [[1280, await evaluate(stripScript)]];
  await size(375, 812, true);
  await load("/metals", `!!document.querySelector('[data-deep-entry="aluminum"]')`);
  strips.push([375, await evaluate(stripScript)]);
  await size(1280, 900);
  await load("/metals", `!!document.querySelector('[data-deep-entry="aluminum"]')`);
  check("1. Deep research: Copper and Aluminum each stand in a row of their own, each link with its own line, at 1280 and 375 px",
    strips.every(([, s]) => pairedStrip(s)), JSON.stringify(strips));
  await tap(chrome, '[data-deep-entry="aluminum"]');
  const opened = await waitFor(`location.pathname === "/metals/aluminum" && (${ready})`, 10000);
  const crumbs = await evaluate(`(() => { const n = document.querySelector('nav.crumb-trail[data-crumbs="aluminum"]');
    return n ? { items: [...n.querySelectorAll("li")].map((li) => li.textContent), hrefs: [...n.querySelectorAll("a")]
      .map((a) => a.getAttribute("href")), current: n.querySelector('[aria-current="page"]')?.textContent,
      sep: [...n.querySelectorAll("li")].slice(1).map((li) => getComputedStyle(li, "::before").content) } : null; })()`);
  const nav2 = await evaluate(navScript);
  check("1. from /metals the Aluminum entry opens /metals/aluminum", opened);
  check("1. Metals stays current in the Sectors row on both pages; the bar has no aluminum item",
    nav.sub.includes("Metals") && nav2.sub.includes("Metals") && nav.primary.includes("Sectors") &&
    nav2.primary.includes("Sectors") && !nav2.topItems.some((t) => /alumin/i.test(t)), JSON.stringify([nav, nav2]));
  check("1. the crumbs read Sectors › Metals › Aluminum, Aluminum being the current page",
    crumbs && same(crumbs.items, ["← Sectors", "Metals", "Aluminum"]) && same(crumbs.hrefs, ["/sectors", "/metals"]) &&
    crumbs.current === "Aluminum" && crumbs.sep[0].includes("·") && crumbs.sep[1].includes("›"), JSON.stringify(crumbs));
  await load("/metals#by-metal:aluminum", `!!document.querySelector("[data-aluminum-entry]")`);
  const entryLine = await evaluate(`document.querySelector("[data-aluminum-entry]")?.textContent ?? null`);
  await tap(chrome, "[data-aluminum-entry] a");
  check("2. from By metal with aluminum shown, the entry line opens the page",
    entryLine !== null && await waitFor(`location.pathname === "/metals/aluminum" && (${ready})`, 10000), String(entryLine));

  // ---------------------------------------------------------------- 3: the first view
  await load("/metals/aluminum");
  const first = await evaluate(figureScript);
  const digitsLeft = (first.text + " " + first.attrs.join(" ")).replace(ORDINALS, "").match(/\d+/g) ?? [];
  check("3. with nothing open the figure's text holds no digit but the stage ordinals; the pin reads Century Aluminum case",
    digitsLeft.length === 0 && first.pin.includes("Century Aluminum case") && first.detailHidden,
    JSON.stringify([digitsLeft, first.pin]));
  check("3. the caption is the rule-of-thumb sentence, with no digit; the rule control stands under it",
    squash(first.caption) === CAPTION && first.caption.includes("rule of thumb") && !/\d/.test(first.caption) &&
    squash(first.rule) === RULE, squash(first.caption));
  check("3. the figure is drawn to scale and carries no not-to-scale note", first.drawable === "true" && first.note === null);
  const wideNames = (await controlNamesIn(send)).filter((c) => !c.ignored);
  const wideWords = await evaluate(arrowWords(".al-stages .al-arrow"));
  check("3. (desktop) each arrow shows its verb and is named for what it opens, once each",
    ARROW_NAMES.every((n) => wideNames.filter((c) => c.name === n).length === 1) && same(wideWords, ["refined", "smelted"]),
    JSON.stringify([wideWords, wideNames.filter((c) => c.part === "stages").map((c) => c.name)]));

  // ---------------------------------------------------------------- 4: the fills
  const wideFills = await evaluate(fillScript(".al-stage"));
  const ratio = (a, b, k) => Math.abs(a / b - k) / k <= 0.01;
  check("4. the three fills stand at 4 : 2 : 1 within 1% (desktop layout)", wideFills.length === 3 &&
    ratio(wideFills[0], wideFills[2], 4) && ratio(wideFills[1], wideFills[2], 2), JSON.stringify(wideFills));
  const fromRecords = ["bauxite", "alumina", "aluminum"].map((p) => Number(verified.records[`r.s0.stage-rule.${p}`].number));
  check("4. and they match the three stage-rule records", fromRecords.length === 3 &&
    ratio(fromRecords[0] / fromRecords[2], wideFills[0] / wideFills[2], 1) &&
    ratio(fromRecords[1] / fromRecords[2], wideFills[1] / wideFills[2], 1), JSON.stringify([fromRecords, wideFills]));

  // ---------------------------------------------------------------- 5: electricity
  const power = await evaluate(electricityScript);
  const gold = await evaluate(goldScript);
  const label = verified.page.figure.electricity;

  check("5. desktop: Electricity and \"the input this stage runs on\" sit at the smelting stage (right of the alumina vessel, within the cell's column)",
    power && power.text.toUpperCase().includes(label.label.toUpperCase()) && power.text.includes(label.line) &&
    power.underCell,
    JSON.stringify(power));
  check("5. only .al-power elements carry the barrel's gold", gold.count > 0 && gold.outside.length === 0,
    JSON.stringify(gold));

  // ---------------------------------------------------------------- 6 and 7: the controls, desktop then phone
  for (const [name, width, height, mobile] of [["desktop", 1280, 900, false], ["phone", 375, 812, true]]) {
    await size(width, height, mobile);
    await load("/metals/aluminum");
    const bad = [];
    for (const part of PARTS) {
      const open = await choose(part);
      const s = await evaluate(detailState);
      const rows = await evaluate(`document.querySelectorAll("#al-detail .al-row").length`);
      const stage = verified.page.figure.stages.find(item => item.id === part);
      const opens = open.found && open.hit && s.detail === part && s.focused && s.centered && s.fits && s.above && !s.repeatedTitle &&
        same(s.tiles, stage ? [part] : []) && s.title === verified.page.details.find(d => d.id === part).title && rows > 0;
      await dismiss();
      const t = await evaluate(detailState);
      const closes = t.closed && t.activePart === part && t.activeVisible;
      if (!opens || !closes) bad.push(`${part}: ${JSON.stringify({ open, s, t })}`);
    }
    check(`6. (${name}) each part opens one centered dialog with only the selected stage above its detail, Escape restores focus`,
      bad.length === 0, bad.join(" | ").slice(0, 700));
    await load("/metals/aluminum");
    // A tap in browsers that do not focus buttons must still set a return target.
    await evaluate(`document.querySelector('.al-stage').click(); true`);
    const simulated = await waitFor('!!document.querySelector("dialog:modal")', 1000);
    await dismiss();
    check("closing after activation without pointer focus restores the selected stage", simulated &&
      await evaluate(`document.activeElement === document.querySelector(".al-stage")`));
    const pin = await tap(chrome, ".al-pin");
    check(`7. (${name}) the case pin moves focus to the case heading`, pin.found && pin.hit &&
      await evaluate(`document.activeElement?.id === "al-case-title" && document.getElementById("case").contains(document.activeElement)`));
    const small = await evaluate(smallControls);
    check(`(${name}) every visible control has a 44 px area`, small.length === 0, JSON.stringify(small));
  }

  // ---------------------------------------------------------------- 8: the phone
  await size(375, 812, true);
  await load("/metals/aluminum");
  const layout = await evaluate(`(() => {
    const tiles = [...document.querySelectorAll(".al-stage")].map(t => t.getBoundingClientRect());
    return { stacked: tiles.length === 3 && tiles.every((r,i) => r.height <= 145 &&
      (i === 0 || (r.top >= tiles[i-1].bottom && Math.abs(r.left - tiles[i-1].left) < 1))) }; })()`);
  const live = (await controlNamesIn(send)).filter(c => !c.ignored);
  const count = (name) => live.filter((c) => c.name === name).length;
  check("8. at 375 px the three compact stages are stacked", layout.stacked, JSON.stringify(layout));
  check("8. every control has an accessible name", live.every(c => c.name !== ""));
  check("8. one named control per stage, with no separate Numbers and sources buttons",
    !/numbers and sources/i.test(first.text) && verified.page.figure.stages.every(({ id, product }) => {
      const controls = live.filter(c => c.part === id);
      return controls.length === 1 && controls[0].name.includes(product);
    }), JSON.stringify(live.filter(c => c.part)));
  const phoneWords = await evaluate(arrowWords(".al-stages .al-arrow"));
  check("8. each stacked arrow shows its verb and is named for what it opens, once each",
    ARROW_NAMES.every((n) => count(n) === 1) && same(phoneWords, ["refined", "smelted"]),
    JSON.stringify([phoneWords, ARROW_NAMES.map((n) => [n, count(n)])]));
  const phoneFills = await evaluate(fillScript(".al-stage"));
  const phonePower = await evaluate(electricityScript);
  const phoneGold = await evaluate(goldScript);
  await evaluate(openFolds);
  await choose("electricity");
  await sleep(200);
  await evaluate(openFolds);
  await sleep(200);
  check("8. at 375 px nothing scrolls sideways, closed, and with every fold and a detail open",
    await evaluate(noSideways) === true);
  check("4. (phone) the stacked vessels' fills stand at 4 : 2 : 1 too", phoneFills.length === 3 &&
    ratio(phoneFills[0], phoneFills[2], 4) && ratio(phoneFills[1], phoneFills[2], 2), JSON.stringify(phoneFills));
  check("5. phone: the electricity label stands in the smelting stage; only .al-power elements carry the gold",
    phonePower && phonePower.underCell && phonePower.stageProduct === verified.page.figure.stages[2].product &&
    phonePower.text.toUpperCase().includes(label.label.toUpperCase()) && phonePower.text.includes(label.line) &&
    phoneGold.count > 0 && phoneGold.outside.length === 0, JSON.stringify([phonePower, phoneGold.outside]));

  // ---------------------------------------------------------------- 11 and 12: the uses fold, every detail (verified)
  await size(1280, 900);
  await load("/metals/aluminum");
  await evaluate(`document.querySelector('details[data-fold="uses"]').open = true; true`);
  await waitFor(`document.querySelectorAll("ul.al-uses li[data-record]").length > 0`, 3000);
  const uses = await evaluate(`(() => { const ul = document.querySelector("ul.al-uses"), items = [...ul.querySelectorAll("li[data-record]")];
    return { tag: ul.tagName, type: getComputedStyle(ul).listStyleType, itemDisplay: getComputedStyle(items[0]).display, count: items.length,
      note: document.querySelector(".al-basis-note")?.textContent ?? "", items: items.map((li) => li.textContent),
      ids: items.map((li) => li.dataset.record) }; })()`);
  check("11. the uses fold is a bulleted list of seven, under \"Basis not stated in the source\"",
    uses.tag === "UL" && uses.type !== "none" && uses.itemDisplay === "list-item" && uses.count === 7 &&
    uses.note.includes("Basis not stated in the source") &&
    uses.ids.every((id) => verified.records[id] !== undefined) && same(uses.ids, verified.page.uses.records),
    JSON.stringify(uses));
  check("11. each bullet carries its percentage and no tonnes per use", uses.items.every((t) => /\d/.test(t) && t.includes("%")) &&
    uses.items.every((t) => !/tonne|ton\b|thousand|million|kt\b|Mt\b/i.test(t)), JSON.stringify(uses.items));
  const detailLog = [];
  let ruleRow = null;
  for (const part of PARTS) {
    await open(part, "12");
    const rows = await evaluate(detailRows);
    if (part === "stages") ruleRow = await evaluate(ruleRowScript);
    const bad = rows.flatMap((r, i) => {
      const found = [];
      if (r.state !== "shown") found.push("not shown");
      if (r.kinds.length === 0) found.push("no kind letter");
      const sourced = r.src.split(" · ").some((p) => p !== "" && !ID.test(p));
      if (!sourced && !r.labels.includes(AI_DRAFT)) found.push("no source line and no AI-draft label");
      if (r.kinds.includes("C") && !(r.formulas.length > 0 && r.formulas.every((f) =>
        f.includes("=") && /=\s*[a-z]{1,3}\.[\w.-]+/.test(f)))) found.push("calculation without a formula with record ids");
      return found.map((m) => `${part}#${i}: ${m} ${JSON.stringify(r).slice(0, 160)}`);
    });
    detailLog.push([part, rows.length, bad]);
  }
  check("12. every detail row shows a kind letter and a source line (or the AI-draft label), each calculation its formula",
    detailLog.every(([, n]) => n > 0) && detailLog.every(([, , bad]) => bad.length === 0) && missed.every((m) => !m.startsWith("12")),
    JSON.stringify(detailLog.flatMap(([p, n, bad]) => [[p, n], ...bad]).slice(0, 8)));
  check("12. the stages detail quotes USGS's rule in USGS's own words, with its row in the data release, not the package's paraphrase",
    ruleRow !== null && ruleRow.quote === `“${USGS_RULE}”` && ruleRow.record === "r.s0.stage-rule" &&
    ruleRow.src.includes("row: BAUXITE AND ALUMINA") && !ruleRow.text.includes(verified.records["r.s0.stage-rule"].statement),
    JSON.stringify(ruleRow));

  // ---------------------------------------------------------------- 9: csv-changed
  at = csvBase;
  await size(1280, 900);
  await load("/metals/aluminum");
  const outlines = await evaluate(`({ fig: ${figureScript}, painted: ${fillsPainted}, lines: ${measureLines},
    marks: ${fillScript(".al-stage")}, header: document.querySelector(".al-status")?.textContent ?? "",
    partial: document.querySelector(".al-status")?.dataset.verified ?? "" })`);
  check("9. (csv-changed) the figure shows outlines, the note, and no measure lines or fills",
    outlines.fig.drawable === "false" && squash(outlines.fig.note) === NOT_TO_SCALE && outlines.painted === 0 &&
    outlines.lines === 0 && outlines.marks.length === 0, JSON.stringify([outlines.fig.drawable, outlines.fig.note, outlines.painted,
      outlines.lines, outlines.marks]));
  check("9. (csv-changed) the header shows the partial form: 22 of 23 sources verified", outlines.partial === "partial" &&
    outlines.header.includes("22 of 23 sources verified on this read"), outlines.header);
  const withheld = Object.values(csv.records).filter((r) => r.state !== "available").map((r) => r.id);
  const WITHHELD_KEYS = ["id", "kind", "state", "source", "stage", "reason"];
  const carries = Object.values(csv.records).filter((r) => r.state !== "available").every((r) =>
    same(Object.keys(r).sort(), [...WITHHELD_KEYS].sort()));
  check("9. (csv-changed) the reply withholds 58 records, each carrying exactly id, kind, state, source, stage and reason",
    withheld.length === 58 && carries && withheld.every((id) => verified.records[id] !== undefined), `${withheld.length}`);
  // what the verified world shows for each withheld record (value, number, quote), less what a shown record also prints
  // A calculation's number is printed with thousands separators in its integer part (aluminum.ts figureText).
  const grouped = (n) => { const [whole, ...rest] = String(n).replace(/^-/, "").split(".");
    let out = "";
    for (let i = 0; i < whole.length; i++) out += (i > 0 && (whole.length - i) % 3 === 0 ? "," : "") + whole[i];
    return `${String(n).startsWith("-") ? "-" : ""}${[out, ...rest].join(".")}`; };
  const printed = (r) => [r.value, r.number, typeof r.number === "string" ? grouped(r.number) : null, r.quote].filter((v) => typeof v === "string" && v.trim() !== "");
  const stillShown = new Set(Object.values(csv.records).filter((r) => r.state === "available").flatMap(printed));
  const secrets = [...new Set(withheld.flatMap((id) => printed(verified.records[id])))].filter((v) => !stillShown.has(v));
  const long = secrets.filter((v) => v.length > 3), short = secrets.filter((v) => v.length <= 3);
  const leaked = new Set(), leakedShort = new Set();
  let shownFigures = 0, withheldSeen = 0, rowsSeen = 0;
  await evaluate(openFolds);
  for (const part of [null, ...PARTS]) {
    if (part !== null) await open(part, "9");
    await evaluate(openFolds);
    await sleep(250);
    const shown = await evaluate(shownScript);
    const rows = await evaluate(withheldRows);
    rowsSeen += rows.count > 0 ? 1 : 0;
    for (const v of long) if (occurs(v, shown.text) || shown.attributes.some((a) => occurs(v, a.value))) leaked.add(v);
    for (const v of short) if (occurs(v, rows.text) || rows.attributes.some((a) => occurs(v, a))) leakedShort.add(v);
    if (part !== null) {
      const dr = await evaluate(detailRows);
      withheldSeen += dr.filter((r) => r.state === "withheld").length;
      shownFigures += dr.filter((r) => r.state === "shown" && /\d/.test(r.fig)).length;
      check(`9. (csv-changed, ${part}) every row shows a kind letter; a withheld row shows Withheld and why, and no figure, words or quote of its own`,
        dr.every((r) => r.kinds.length > 0) && dr.filter((r) => r.state === "withheld").every((r) =>
          r.fig === "Withheld" && r.why !== null && r.why.length > 10 && r.text === null && r.quote === null),
        JSON.stringify(dr.filter((r) => r.state === "withheld").slice(0, 1)));
    }
  }
  check("9. (csv-changed) no withheld record's verified number or quote appears in visible text, hidden text or any attribute (every fold open, every detail chosen)",
    long.length > 20 && leaked.size === 0, `${long.length} numbers checked; ${[...leaked].join(", ")}`);
  check("9. (csv-changed) a short number (3 characters or fewer) does not appear inside a withheld row itself",
    short.length > 5 && leakedShort.size === 0, `${short.length} checked; ${[...leakedShort].join(", ")}`);
  check("9. (csv-changed) the other details still show figures", shownFigures > 0, `${shownFigures}`);
  check("9. (csv-changed) every chosen detail opened, and the scans had withheld rows to read",
    missed.filter((m) => m.startsWith("9")).length === 0 && withheldSeen > 0 && rowsSeen >= PARTS.length,
    `${missed} withheld detail rows ${withheldSeen}, scans with withheld rows ${rowsSeen}`);
  // positive control: the same scan on the verified world finds the numbers it is looking for
  at = verifiedBase;
  await load("/metals/aluminum");
  await evaluate(openFolds);
  const control = { text: "" };
  for (const part of PARTS) {
    await open(part, "control");
    await evaluate(openFolds);
    await sleep(150);
    control.text += " " + (await evaluate(shownScript)).text;
  }
  check("9. (control) the verified world shows those numbers, so the scan can find them",
    long.filter((v) => occurs(v, control.text)).length > 3 && secrets.includes("1,308") && occurs("1,308", control.text) &&
    !occurs("1308", control.text),
    JSON.stringify([long.filter((v) => occurs(v, control.text)).length, secrets.includes("3,600"), secrets.includes("1,308"),
      occurs("3,600", control.text), occurs("1,308", control.text), occurs("3600", control.text)]));

  // ---------------------------------------------------------------- 10: copper-missing
  at = copperBase;
  await load("/metals/aluminum");
  await evaluate(openFolds);
  for (const part of PARTS) { await open(part, "10"); await evaluate(openFolds); await sleep(150); }
  const quotes = await evaluate(`({ withheldQuotes: [...document.querySelectorAll("figure.al-quote[data-record]")]
      .filter((f) => f.querySelector("[data-withheld]")).map((f) => f.dataset.record),
    shownQuotes: [...document.querySelectorAll("figure.al-quote[data-record]")].filter((f) => f.querySelector("blockquote"))
      .map((f) => f.dataset.record), anyWithheld: document.querySelectorAll("[data-withheld], [data-state='withheld']").length,
    status: document.querySelector(".al-status")?.dataset.verified ?? "" })`);
  const cuWithheld = Object.values(copper.records).filter((r) => r.state !== "available").map((r) => r.id);
  check("10. (copper-missing) only the copper chapter's substitution quote is withheld; the aluminum records show",
    same(cuWithheld, ["r.mcs-cu.aluminum-for-copper"]) && same(quotes.withheldQuotes, ["r.mcs-cu.aluminum-for-copper"]) &&
    quotes.shownQuotes.length >= 3 && quotes.anyWithheld === 1 && quotes.status === "partial" && copper.verified.sources === 22,
    JSON.stringify([cuWithheld, quotes]));

  // ---------------------------------------------------------------- 13: the figure's tiles
  at = verifiedBase;
  const widths = [];
  for (const width of [721, 1000, 1280]) {
    await size(width, 900);
    await load("/metals/aluminum");
    widths.push([width, await evaluate(geometryScript)]);
  }
  check("13. at 721, 1000 and 1280 px three compact illustrated tiles share a baseline",
    widths.every(([, g]) => g.aligned && g.unified && g.heights.length === 3 && g.heights.every(h => h >= 90 && h <= 130)),
    JSON.stringify(widths));
  check("13. the tiles, arrows, electricity, recycling, rule and case controls fit without overlap",
    widths.every(([, g]) => g.inside && g.separate), JSON.stringify(widths));

  // ---------------------------------------------------------------- 14: no package
  const none = await fetch(`${noneBase}/api/metals/aluminum`);
  at = noneBase;
  await size(1280, 900);
  await load("/metals/aluminum", `!!document.querySelector("article[data-aluminum] section.state-panel")`);
  check("14. with no --aluminum an empty package is served: the route answers 503 and the page says it is not prepared; data/ is not read",
    none.status === 503 && await evaluate(`document.querySelector("section.state-panel")?.dataset.state === "not-prepared"`),
    String(none.status));

  // ---------------------------------------------------------------- screenshots
  if (shots) {
    at = verifiedBase;
    for (const [name, width, height, mobile] of [["desktop", 1280, 900, false], ["phone", 375, 812, true]]) {
      await size(width, height, mobile);
      await load("/metals/aluminum");
      await shoot(shots, `aluminum-${name}-closed`, chrome);
      await tap(chrome, `.al-figure [data-part="electricity"]`);
      await sleep(300);
      await shoot(shots, `aluminum-${name}-electricity`, chrome);
    }
    console.log(`screenshots: ${shots}`);
  }
  close();

  // ---------------------------------------------------------------- throughout
  // The one console error expected is the empty package's 503 (check 14).
  const unexpected = errors.filter((e) => e.url !== `${noneBase}/api/metals/aluminum`);
  check("no page error or console error (but the empty package's 503)", unexpected.length === 0 &&
    errors.length - unexpected.length === 1, JSON.stringify(errors.slice(0, 3)));
  const local = (url) => servers.some((b) => url.startsWith(`${b}/`)) || url.startsWith("about:") || url.startsWith("data:");
  check("the browser asked only the local servers, and only to read (GET)", requests.length > 20 &&
    requests.every((r) => local(r.url) && r.method === "GET"),
    JSON.stringify(requests.filter((r) => !local(r.url) || r.method !== "GET").slice(0, 3)));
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
