// The Valero company page (/companies/valero) in headless Chrome, over the review server and the SYNTHETIC Valero
// package (tests/review_valero.py: made-up documents below a temporary root; data/ is never read). Four servers:
// - synthetic (all five documents verified): 1 the header, 2 the overview (What changed first: three answers, each
//   with its quarter and nine-month rows, the pointer, the folds with their tables and bars; four tiles; no market
//   reference value), 3 the Numbers views, 4 the figure detail, 5 the differences recorded, 6 the review stamp, 9 the
//   index and routes, 10 the phone width;
// - 7 missing (no results release): what rests on it is withheld in place, words and details included; a bridge's
//   withheld cells say why and its check row is withheld, never recomputed; the payout open question, citing it, is
//   withheld and the general questions stay; card 2's quarter row is withheld while its nine-month row and the Bridge C
//   bars stay drawn, and the margin bars draw no track (spec 2026-12-03 §4.8); the rest renders;
// - 11 10q-missing (no third-quarter 10-Q), the reverse of 7 for the answers: card 2's quarter row shown, its
//   nine-month row withheld, neither bars part drawn, each saying why;
// - 8 changed (one byte of the Houston release's exhibit): the Houston card and the Houston open question are
//   withheld, the general questions stay; the rest renders.
// Throughout: only local GET requests, no page error, and the committed research folder unchanged. The page's
// readers and fixed words are in company-valero-kit.mjs.
import { existsSync, mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { chromePath, same, sleep, startChrome, strings, tree } from "./metals-kit.mjs";
import {
  answersScript, bridgeScript, blocks, CAPTION, CRUMBS, dealScript, detailScript, differencesScript, digits, FOUND, HASHES,
  headerScript,
  MINUS, misread, NEWS, NON_GAAP, noSideways, openFolds, openQuestionsScript, overviewScript, q, RELEASE, replyLeaks,
  replyOf, restsOn,
  ROUNDING, ROUTES, STAMP, startServer, status, statusText, tabScript, TABS, tabState, viewScript, VIEWS, withheldIn,
  wordsOf, YEARS_AND_FORMS,
} from "./company-valero-kit.mjs";

const repo = resolve(dirname(fileURLToPath(import.meta.url)), "../../..");
const python = process.env.SECOND_ORDER_PYTHON ?? "python";
const research = join(repo, "research/valero");
if (!chromePath) throw new Error("Chrome was not found; set SECOND_ORDER_CHROME to its executable.");
if (!existsSync(join(repo, "frontend/dist/index.html"))) throw new Error("Build the client first: npm run build");

const root = mkdtempSync(join(tmpdir(), "second-order-company-valero-check-"));
const children = [];
const servers = [];
const results = [];
const check = (name, ok, detail = "") => {
  results.push(!!ok);
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}${detail && !ok ? `  (${detail})` : ""}`);
};
const serve = (mode) => startServer({ python, repo, root, children, servers }, mode);
/** Where each bar of a bars part should sit, from the reply's records (spec 2026-12-03 §4.7): every running sum and total
 * on one scale for all panels; a driver signed by the company's word, billions × 1,000. Floats, compared within 0.01. */
const expectedBars = (bars, records) => {
  const value = (row) => { const r = records[row.record]; const v = Number(r.value) * (r.unit === "USD billions" ? 1000 : 1);
    return row.role !== "driver" ? v : ["unfavorable", "decrease"].includes(r.direction) ? -Math.abs(v) : Math.abs(v); };
  const spans = bars.panels.map((panel) => { let run = 0; return panel.rows.map((row) => { const from = row.role === "total"
    ? 0 : run; const to = from + value(row); if (row.role !== "total") run = to; return [from, to]; }); });
  const ends = spans.flat(2); const low = Math.min(0, ...ends), high = Math.max(0, ...ends);
  return spans.map((rows) => rows.map(([from, to]) => ({ left: (Math.min(from, to) - low) / (high - low) * 100,
    width: Math.abs(to - from) / (high - low) * 100 })));
};
const barsOf = (reply, id) => reply.page.answers.items.find((i) => i.id === id).detail.parts.find((p) => p.bars).bars;
const near = (a, b) => a !== null && Math.abs(a - b) <= 0.011;
const textOf = (tabs) => Object.values(tabs).map((tab) => tab.text).join("\n");
const figuresOf = (tabs) => Object.values(tabs).flatMap((tab) => tab.figures);
/** The Open questions shown against a broken world's reply: the one question citing ``passage`` (a passage of the
 * broken document) is withheld in place with none of the words it has in the verified world, and every general question
 * (naming no record or passage) stays shown, words included. */
const openQuestionsRight = (verified, world, lines, passage) => {
  const group = (reply) => reply.page.questions.find((g) => g.id === "open").items;
  const general = (b) => b.refs.length === 0 && b.passages.length === 0;
  const [before, after] = [group(verified), group(world)];
  const cited = after.flatMap((b, at) => (b.passages.includes(passage) ? [at] : []));
  const [at] = cited;
  return lines.length === after.length && cited.length === 1 && after[at].state === "withheld" &&
    lines[at].state === "withheld" && lines[at].withheld && wordsOf(before[at]).length > 0 &&
    wordsOf(before[at]).every((t) => !lines[at].text.includes(t)) && after.some(general) &&
    after.every((b, i) => !general(b) || (b.state === "available" && lines[i].state === "available" &&
      wordsOf(b).every((t) => lines[i].text.includes(t))));
};

try {
  const researchBefore = tree(research);
  // ---------------------------------------------------------------- synthetic: all five documents verified
  const base = await serve("synthetic");
  const reply = await replyOf(base);
  const records = reply.records;
  const refIds = Object.values(records).filter((r) => r.reference === true).map((r) => r.id);
  check("the server verifies all five documents and shows every record; no provider is called", reply.verified === 5 &&
    reply.sources.length === 5 && withheldIn(reply).length === 0 && reply.provider_called === false && refIds.length > 100,
    `${reply.verified} verified, ${refIds.length} references`);
  const { send, evaluate, waitFor, press, requests, errors, close } = await startChrome({ profile: join(root, "chrome"), children });
  await send("Page.enable"); await send("Runtime.enable"); await send("Log.enable"); await send("Network.enable");
  const ready = `!!document.querySelector('article[data-company="valero"] h1') && !!document.querySelector('[data-read]')`;
  let at = base;
  const load = async (path, wait = ready) => {
    await send("Page.navigate", { url: "about:blank" });
    await waitFor(`location.href === "about:blank"`, 5000);
    await send("Page.navigate", { url: `${at}${path}` });
    return waitFor(`document.readyState === "complete" && (${wait})`, 30000);
  };
  const size = (width, height, mobile = false) =>
    send("Emulation.setDeviceMetricsOverride", { width, height, deviceScaleFactor: mobile ? 2 : 1, mobile });
  /** Open a figure's detail by a click on it (the first match of `selector`, or the figure anywhere on the tab). */
  const detail = async (id, selector = `article[data-company] .co-fig[data-figure="${id}"]`) => {
    if (await evaluate(`document.querySelector("aside.co-detail") !== null`)) await press("Escape");
    await evaluate(`document.querySelector(${q(selector)})?.click(); true`);
    return (await waitFor(`document.querySelector("aside.co-detail")?.dataset.detail === ${q(id)}`, 3000))
      ? evaluate(detailScript) : null;
  };
  /** Every tab, every fold open: what tabScript reads, by hash. */
  const sweepTabs = async () => {
    const out = {};
    for (const hash of HASHES) {
      await load(`/companies/valero${hash}`);
      await evaluate(openFolds);
      await sleep(100);
      out[hash] = await evaluate(tabScript(refIds));
    }
    return out;
  };
  await size(1280, 900);

  // 1. Header
  check("1. the page opens at /companies/valero", await load("/companies/valero"));
  const header = await evaluate(headerScript);
  check("1. the crumbs read ← Sectors (/sectors) · Companies (/companies) · Valero Energy", same(header.crumbs, CRUMBS),
    q(header.crumbs));
  check("1. the title names the company and the status line says 5 of 5, figures to 30 Sep 2026, no valuation",
    header.title === `${reply.page.company.name} (${reply.page.company.short})` && header.status === status(5) &&
    header.read === "available", q([header.title, header.status]));
  const wrongTabs = [];
  for (const [hash, tab, view] of ROUTES) {
    await load(`/companies/valero${hash}`);
    const state = await evaluate(tabState);
    if (!same(state, { tab, panels: [tab], view })) wrongTabs.push(`${hash || "(none)"}: ${q(state)}`);
  }
  check("1. six tabs, each opened by its hash (Numbers by :q, :9m and :year), only its panel built",
    same(header.tabs, TABS) && wrongTabs.length === 0, `${q(header.tabs)} ${wrongTabs.join("; ")}`);

  // Every tab of the verified world, read once for items 2, 3 and 6 and for the missing world's words.
  const tabs = await sweepTabs();
  const allFigures = figuresOf(tabs);
  check("every figure on every tab reads as its record (shown, as printed or as computed)",
    allFigures.length > 1000 && misread(allFigures, reply).length === 0,
    `${allFigures.length} figures; ${misread(allFigures, reply).slice(0, 4).join("; ")}`);

  // 2. Overview
  await load("/companies/valero");
  const overview = await evaluate(overviewScript);
  const tileWrong = reply.page.tiles.filter((tile, i) => {
    const shown = overview.tiles[i];
    return !shown || shown.id !== tile.id || shown.value !== tile.value || shown.compare !== (tile.compare ?? null) ||
      (tile.compare && !shown.label.startsWith(`${tile.compare_label}: `)) ||
      (tile.note?.kind === "reading" && shown.reading !== "Interpretation");
  }).map((tile) => tile.id);
  const answers = await evaluate(answersScript);
  const ROWS = ["Q3 · Jul–Sep", "9M · Jan–Sep"];
  check("2. three answers first: income, cash, margin, each with a Q3 · Jul–Sep row and a 9M · Jan–Sep row",
    answers.first && answers.title === "What changed" && same(answers.cards.map((c) => c.id), ["income", "cash", "margin"]) &&
    answers.cards.every((c, i) => same(c.rows.map((r) => r.head), ROWS) && same(c.rows.map((r) => r.cells.map((x) => x.id)),
      reply.page.answers.items[i].table.rows.map((r) => r.ids)) && c.rows.every((r) => r.cells.every((x) =>
      x.state === "available")) && c.why.length === 0 && /· (?:GAAP|Non-GAAP)/.test(c.source)) &&
    answers.sub.startsWith("Two periods of 2026, each against the same months of 2025"),
    q({ first: answers.first, title: answers.title, cards: answers.cards.map((c) => [c.id, c.rows, c.source]) }));
  check("2. four tiles, each with its value and, where it has one, its comparison under its label",
    overview.tiles.length === 4 && tileWrong.length === 0 && reply.page.tiles.filter((t) => t.compare).length === 3 &&
    same(overview.tiles.map((t) => t.id), ["throughput", "margin-per-barrel", "capital-investments", "debt"]),
    q({ tileWrong, tiles: overview.tiles }));
  const refSet = new Set(refIds);
  const answerIds = (node) => Object.values(blocks(node)).flatMap((b) => b.refs).concat(JSON.stringify(node)
    .match(/"(?:ids|record)":(?:\[[^\]]*\]|"[^"]*")/g)?.join(" ").match(/[a-z0-9]+(?:-[a-z0-9]+)+/g) ?? []);
  const replyIds = [...reply.page.tiles.flatMap((t) => [t.value, t.compare]), ...answerIds(reply.page.answers),
    ...Object.values(blocks({ tiles: reply.page.tiles })).flatMap((b) => b.refs)].filter((id) => id && refSet.has(id));
  await evaluate(openFolds);
  await sleep(100);
  const withFolds = await evaluate(overviewScript);
  const pageIds = withFolds.all.filter((id) => refSet.has(id));
  check("2. no company market reference anywhere in the overview: tiles, answers, folds open, in the reply or on the page",
    replyIds.length === 0 && pageIds.length === 0 && withFolds.tables === 0 && withFolds.tileIds.length >= 7 &&
    withFolds.answerIds.length > 100, q({ replyIds, pageIds, tiles: withFolds.tileIds.length, answers: withFolds.answerIds.length }));
  check("2. the change that points to the market references holds no value, only the caption and a control",
    overview.pointer?.figures === 0 && overview.pointer.caption === CAPTION, q(overview.pointer));
  const card = overview.measures;
  check("2. the three-measures card: three measures in words, the /fuels link, no value",
    card?.items === 3 && same(card.links, ["/fuels"]) && card.figures === 0 &&
    !/\d/.test(card.text.replace(YEARS_AND_FORMS, "")), q(card && { ...card, text: card.text.slice(0, 120) }));
  // Each card's link opens its fold, scrolls to it and focuses its summary; each fold holds its tables and bars.
  await load("/companies/valero");
  const foldWrong = [];
  for (const id of ["income", "cash", "margin"]) {
    await evaluate(`document.querySelector('[data-more="${id}"]').click(); true`);
    const reached = await waitFor(`(() => { const f = document.getElementById("co-fold-${id}"), d = f?.querySelector("details");
      const top = f?.getBoundingClientRect().top ?? -1; return !!d?.open && document.activeElement === d.querySelector("summary")
      && top >= -1 && top < innerHeight; })()`, 3000);
    if (!reached) foldWrong.push(`${id}: not opened and reached`);
  }
  const folds = Object.fromEntries((await evaluate(answersScript)).folds.map((f) => [f.id, f]));
  const barsRight = (fold, id) => {
    const expected = expectedBars(barsOf(reply, id), records);
    return fold.bars.length === 1 && fold.bars[0].drawn === "yes" && fold.bars[0].panels.every((rows, p) =>
      rows.every((row, r) => near(row.left, expected[p][r].left) && near(row.width, expected[p][r].width)));
  };
  check("2. each card's link opens its fold and scrolls to it; the fold holds its tables and bars", foldWrong.length === 0 &&
    folds.income.open && folds.income.tables.length === 2 && folds.income.tables.every((t) => t.heads === 5) &&
    folds.cash.bars.length === 1 && folds.cash.bars[0].panels.length === 1 && folds.cash.boxes === 2 &&
    barsRight(folds.cash, "cash") && folds.margin.bars[0]?.panels.length === 2 && barsRight(folds.margin, "margin") &&
    folds.margin.bars[0].panels[0].find((r) => r.role === "total").width < folds.margin.bars[0].panels[1]
      .find((r) => r.role === "total").width, q({ foldWrong, folds }));
  const workingCapital = folds.cash.bars[0].panels[0].find((r) => r.record === "c-bridge-c-change-working-capital-9m-2026");
  check("2. the −280 reads as a lower contribution of the change in working capital to cash",
    await evaluate(`[...document.querySelectorAll('#co-fold-cash .co-bar-row')].some((r) =>
      r.dataset.record === "c-bridge-c-change-working-capital-9m-2026" && r.querySelector(".co-bar-label").textContent ===
      "Contribution of the change in working capital to cash, lower")`) && workingCapital?.value.startsWith(MINUS),
    q(workingCapital));
  await evaluate(`document.querySelector('[data-panel="overview"] [data-pointer]').click(); true`);
  check("2. the pointer opens the quarter's market references, focus on their heading",
    await waitFor(`location.hash === "#numbers:q" && document.activeElement?.id === "co-references"`, 3000));

  // 3. Numbers
  await load("/companies/valero#numbers:q");
  const comparison = `(() => {
    const c = document.querySelector(".co-comparison");
    return { figures: [...c.querySelectorAll("[data-figure]")].map(b => b.dataset.figure),
      effects: [...c.querySelectorAll(".co-comparison-effects dd")].map(d => d.textContent),
      volume: c.textContent.includes("1,033.72"), matches: c.textContent.split("Both quarters match").length - 1,
      blocked: c.textContent.includes("Comparison unavailable") };
  })()`;
  const matched = await evaluate(comparison);
  check("3. the quarter comparison keeps the release and filing separate and shows the rounded-input residual",
    matched.figures.length === 12 && matched.figures.every(id => !records[id].reference) && matched.matches === 2 &&
    matched.volume && same(matched.effects, ["+7,274.44", "−277.09", "+6,997.35", "+1.65"]), q(matched));
  const rateId = "r3-refining-margin-per-bbl-q3-2025";
  const rateSource = await detail(rateId, `.co-comparison [data-figure="${rateId}"]`);
  check("3. the baseline opens the precise source table, row and quarter",
    ["location", "row", "column"].every(key => rateSource?.rows.Where?.includes(records[rateId][key])), q(rateSource));
  await press("Escape");
  await size(375, 812, true);
  await evaluate(openFolds);
  check("3. the comparison and its source fingerprints fit at 375 px", await evaluate(`(() => {
    const c = document.querySelector(".co-comparison");
    return c.scrollWidth <= c.clientWidth + 1 && c.getBoundingClientRect().right <= innerWidth + 1;
  })()`));
  await size(1280, 900);
  const views = {};
  for (const id of VIEWS) {
    await load(`/companies/valero#numbers:${id}`);
    views[id] = await evaluate(viewScript);
  }
  const periods = VIEWS.map((id) => views[id].periods);
  const shared = periods.flatMap((list, i) => list.filter((p) => periods.some((other, j) => j !== i && other.includes(p))));
  check("3. the :q, :9m and :year views never share a column", periods.every((list) => list.length >= 2) &&
    shared.length === 0 && VIEWS.every((id) => views[id].view === id), q(periods));
  const refRows = (id) => reply.page.sections.references.tables.filter((t) => t.view === id)
    .reduce((n, t) => n + t.rows.length, 0);
  const captionWrong = VIEWS.filter((id) => views[id].rows.length === 0 || views[id].rows.length !== refRows(id) ||
    !views[id].rows.every((r) => r.caption === CAPTION && r.described === CAPTION && r.seen));
  check("3. every references row carries the caption (data-caption, and aria-describedby to the visible caption)",
    captionWrong.length === 0 && reply.page.sections.references.caption === CAPTION,
    q(captionWrong.map((id) => [id, views[id].rows.length, views[id].rows.slice(0, 2)])));
  const placed = Object.entries(tabs).flatMap(([hash, tab]) => tab.figures.filter((f) => f.reference).map((f) => ({ hash, ...f })));
  const misplaced = placed.filter((f) => f.hash.startsWith("#numbers") ? !f.table : f.hash !== "#mechanisms" || !f.captioned);
  check("3. market references appear only in Numbers' references tables and in From prices to cash under a visible caption",
    placed.some((f) => f.hash === "#mechanisms") && placed.length > 100 && misplaced.length === 0, q(misplaced.slice(0, 4)));
  const regionWrong = VIEWS.filter((id) => {
    const expected = reply.page.sections.regions.tables.filter((t) => t.view === id);
    const shown = views[id].regions;
    return shown.length !== expected.length || shown.length === 0 || !shown.every((t, i) => t.view === id &&
      same(t.checks, [t.last]) && t.last === expected[i].rows.at(-1).label && t.computed.length > 0 &&
      t.computed.every((rid) => records[rid]?.kind === "computed"));
  });
  check("3. each region table has its check row, the regions added, computed", regionWrong.length === 0,
    q(regionWrong.map((id) => views[id].regions)));
  const titles = (id) => views[id].bridges.map((b) => b.title);
  const expectedBridges = (id) => reply.page.numbers.views.find((v) => v.id === id).more
    .filter((t) => t.rows.some((r) => r.ids.some((rid) => rid?.startsWith("c-bridge-")))).map((t) => t.title);
  const bridgeC = views["9m"].bridges.find((b) => b.title.startsWith("Bridge C"));
  check("3. three bridge tables (A, B, C) in nine months, each with check rows; Bridge C starts at consolidated net income",
    VIEWS.every((id) => same(titles(id), expectedBridges(id)) && views[id].bridges.every((b) => b.checks > 0)) &&
    same(titles("9m").map((t) => t.slice(0, 8)), ["Bridge A", "Bridge B", "Bridge C"]) &&
    /^Net income, consolidated/.test(bridgeC?.first ?? "") && bridgeC.unit.includes("consolidated") &&
    records[bridgeC.figure]?.basis === "consolidated", q(VIEWS.map((id) => views[id].bridges)));

  // 4. The figure detail
  const margin = reply.page.tiles.find((t) => t.id === "margin-per-barrel").value;
  const income = reply.page.answers.items.find((i) => i.id === "income").table.rows[0].ids[0];  // answer 1's first row
  const tile = (id) => `.co-tile .co-fig[data-figure="${id}"]`;
  const answerCell = (id) => `[data-answer] .co-fig[data-figure="${id}"]`;
  await load("/companies/valero");
  const md = await detail(margin, tile(margin));
  const mr = records[margin], source = reply.sources.find((s) => s.id === mr.source);
  check("4. a published figure's detail: source and page, period and basis, the non-GAAP badge, as printed, the rounding check",
    md?.rows.Source === source.title && md.rows.Page === `${mr.printed_page} (file page ${mr.page})` &&
    md.rows.Period === `${mr.period.label} (${mr.period.start} to ${mr.period.end})` && md.rows.Basis === "segment: Refining" &&
    mr.non_gaap === true && same(md.nonGaap, [NON_GAAP]) && md.rows.Measure === NON_GAAP && md.printed === mr.display &&
    md.checks.some(([kind, text]) => kind === "rounding" && text.startsWith(ROUNDING) && text.includes("days = 92")), q(md));
  const incomeDetail = await detail(income, answerCell(income));
  check("4. refining operating income's detail carries no non-GAAP badge, and keeps its source and page",
    records[income].non_gaap !== true && incomeDetail?.nonGaap.length === 0 && !("Measure" in incomeDetail.rows) &&
    incomeDetail.rows.Source === reply.sources.find((s) => s.id === records[income].source).title &&
    !!incomeDetail.rows.Page, q(incomeDetail));
  await press("Escape");
  await load("/companies/valero#numbers:q");
  await evaluate(openFolds);
  const bridgeId = "c-bridge-a-oi-q3-2026", br = records[bridgeId];
  const bd = await detail(bridgeId, `table[data-bridge] .co-fig[data-figure="${bridgeId}"]`);
  const pairOf = reply.checks.pairs.find((p) => Array.isArray(p) && p.includes(bridgeId))?.find((x) => x !== bridgeId);
  check("4. a computed figure's detail: its formula and inputs, half-even rounding, and the record it pairs with",
    bd?.rows.Formula === br.formula && bd.inputs === Object.keys(br.inputs).length && bd.rows.Rounding.includes("half to even") &&
    bd.rows.Period.startsWith(br.period.label) && !!pairOf && bd.checks.some(([kind, text]) => kind === "pair" &&
      text.startsWith(`The same figure as ${records[pairOf].metric}`)), q(bd));
  await press("Escape");
  await load("/companies/valero#mechanisms");
  const drivers = ["q3-driver-ref-distillate-margin-chg-q3-2026", "q3-driver-ref-throughput-impact-chg-q3-2026"];
  const driverWrong = [];
  for (const id of drivers) {
    const d = await detail(id);
    if (!d || !records[id].direction || d.direction !== records[id].direction ||
      d.rows.Direction !== `${records[id].direction}, in the company's words` || d.rows["As printed"] !== records[id].display ||
      d.printed !== records[id].display) driverWrong.push(q(d?.rows ?? id));
  }
  check("4. a driver's detail gives the company's direction word and the figure as printed (favorable, unfavorable)",
    driverWrong.length === 0 && same(drivers.map((id) => records[id].direction), ["favorable", "unfavorable"]),
    driverWrong.join("; "));
  await press("Escape");

  // 5. Open questions: the differences recorded
  await load("/companies/valero#questions");
  const diffs = await evaluate(differencesScript);
  const da = diffs.items.find((d) => d.id === "c-difference-da-per-bbl-9m-2025");
  const rest = diffs.items.find((d) => d.id === "c-margin-drivers-unexplained-q3-2026");
  const remainder = records["c-margin-drivers-unexplained-q3-2026"];
  check("5. Differences recorded: the D&A difference with both figures and its record's note",
    diffs.title === "Differences recorded" &&
    diffs.items.length === reply.page.questions.find((g) => g.id === "differences").items.length &&
    ["r3-da-per-bbl-9m-2025", "c-da-per-bbl-9m-2025"].every((id) => da?.refs.includes(id)) &&
    da.note === records[da.id].note, q(da));
  check("5. the −381 remainder: the record, its figure and its note",
    rest?.record.startsWith(`${remainder.metric}, ${remainder.period.label}: `) && rest.figure.startsWith(MINUS) &&
    digits(rest.figure).startsWith("381") && digits(rest.figure) === digits(remainder.value) &&
    rest.note === remainder.note, q(rest));
  check("5. each difference is recorded as found, with no reading and no tag",
    diffs.items.every((d) => d.found === FOUND) && diffs.tags === 0, q(diffs.items.map((d) => d.found)));
  const printedDa = "r3-da-per-bbl-9m-2025", daDiff = records["c-difference-da-per-bbl-9m-2025"];
  const dd = await detail(printedDa, `.co-difference-text .co-fig[data-figure="${printedDa}"]`);
  check("5. the printed D&A figure's detail links to the difference it is recorded in, with no rounding confirmation",
    dd?.rows.Difference?.startsWith(`Part of a difference recorded as found: ${daDiff.metric}, ${daDiff.period.label}`) &&
    !dd.checks.some(([kind]) => kind === "rounding") && await evaluate(`document.querySelector(
      'aside.co-detail [data-difference-link="c-difference-da-per-bbl-9m-2025"] button') !== null`), q(dd?.rows));
  await press("Escape");

  // 6. The review stamp
  const readingBlocks = Object.entries(blocks(reply.page)).filter(([, b]) => b.kind === "reading").map(([path]) => path);
  const tileReadings = readingBlocks.filter((path) => path.startsWith(".tiles")).length;
  const readings = Object.values(tabs).reduce((n, tab) => n + tab.readings, 0);
  check("6. every reading remains on the page and interpretation tags are distinct from reported figures",
    readings === readingBlocks.length - tileReadings && readings > 0 &&
    Object.values(tabs).every((tab) => tab.tags.every((t) => t === "Interpretation")));
  check("6. Method alone credits AI once and dates the display approval. No tab calls it unreviewed",
    HASHES.every((hash) => same(tabs[hash].stamps, hash === "#method" ? [STAMP] : []) &&
      !/not reviewed|awaiting .*review|AI draft|AI reading|AI-drafted/i.test(tabs[hash].text)),
    q(HASHES.map((h) => [h, tabs[h].stamps])));

  // 9. Index and routes
  await load("/companies", `!!document.querySelector("[data-companies-index]")`);
  const index = await evaluate(`[...document.querySelectorAll("[data-company-card]")].map((c) =>
    [c.dataset.companyCard, c.querySelector("a")?.getAttribute("href")])`);
  check("9. /companies lists FCX and Valero, each with its link",
    same(index, [["fcx", "/companies/fcx"], ["valero", "/companies/valero"]]), q(index));
  await evaluate(`document.querySelector('[data-company-card="valero"] a').click(); true`);
  check("9. the Valero card opens the Valero page", await waitFor(`location.pathname === "/companies/valero" && ${ready}`, 10000));
  await evaluate(`document.querySelector('nav.library-crumbs a[href="/companies"]').click(); true`);
  check("9. the Companies crumb returns to the index",
    await waitFor(`location.pathname === "/companies" && !!document.querySelector("[data-companies-index]")`, 10000));
  await load("/companies/xom", `!!document.querySelector("#missing-title")`);
  check("9. /companies/xom shows Not Found and no company page", await evaluate(`document.querySelector(".state-panel .kicker")
    ?.textContent === "404 · Not found" && !document.querySelector("article[data-company]")`));

  // 10. Phone
  await size(375, 812, true);
  const phone = [];
  for (const hash of HASHES) {
    await load(`/companies/valero${hash}`);
    await evaluate(openFolds);
    await sleep(120);
    if (!(await evaluate(noSideways))) phone.push(hash || "#overview");
  }
  await load("/companies/valero#numbers:q");
  await evaluate(openFolds);
  const frame = await evaluate(`(() => { const w = document.querySelector("table[data-bridge]").closest(".co-table-wrap");
    return { inFrame: !!w, page: ${noSideways}, right: w?.getBoundingClientRect().right ?? null }; })()`);
  check("10. at 375 px no tab scrolls sideways, every fold open; a wide bridge scrolls inside its own frame",
    phone.length === 0 && frame.inFrame && frame.page && frame.right <= 375, `${phone.join(", ")} ${q(frame)}`);
  await load("/companies/valero");
  await evaluate(openFolds);
  await sleep(150);
  const small = await evaluate(answersScript);
  const xs = small.cards.map((c) => c.x), ys = small.cards.map((c) => c.y);
  const wide = small.folds.flatMap((f) => f.tables.filter((t) => !t.box));
  const labels = small.folds.flatMap((f) => f.bars.flatMap((b) => b.panels.flat()));
  check("10. at 375 px: the cards stacked, no sideways scroll with every fold open; each wide table scrolls in its frame; "
    + "each bar's label above its bar", new Set(xs).size === 1 && ys[0] < ys[1] && ys[1] < ys[2] &&
    small.cards.every((c) => c.right <= 375) && await evaluate(noSideways) && wide.length >= 4 &&
    wide.every((t) => t.frame && t.frame.right <= 375) && wide.filter((t) => t.heads === 5).every((t) => t.frame.scrolls) &&
    labels.length === 14 && labels.every((l) => l.above === true), q({ xs, ys, wide, labels: labels.map((l) => l.above) }));
  await size(1280, 900);

  // ---------------------------------------------------------------- 7. missing: no results release
  at = await serve("missing");
  const missing = await replyOf(at);
  const onRelease = new Set(restsOn(reply, RELEASE));
  const withheldIds = withheldIn(missing);
  check("7. (missing) the server withholds exactly the records that rest on the release, and sends only identification",
    missing.verified === 4 && missing.sources.find((s) => s.id === RELEASE).state === "missing" && onRelease.size > 500 &&
    withheldIds.length === onRelease.size && withheldIds.every((id) => onRelease.has(id)) && replyLeaks(missing).length === 0,
    `${withheldIds.length} withheld of ${onRelease.size}; ${replyLeaks(missing).slice(0, 3)}`);
  await load("/companies/valero");
  check("7. (missing) the status line says 4 of 5", await evaluate(`document.querySelector("[data-read]").dataset.read ===
    "withheld" && ${statusText} === ${q(status(4))}`));
  const missingTabs = await sweepTabs();
  await load("/companies/valero#numbers:q");
  const onlyFiling = await evaluate(comparison);
  check("7. without the release the filing stays separate and no break-even figure is shown",
    onlyFiling.blocked && !onlyFiling.volume && !onlyFiling.effects.length && onlyFiling.figures.length === 4 &&
    onlyFiling.figures.every(id => records[id].source === "10q-2026q3"), q(onlyFiling));
  const missingFigures = figuresOf(missingTabs);
  const shownCount = missingFigures.filter((f) => f.state === "available").length;
  check("7. (missing) every figure on every tab reads as its record: the release's withheld in place, the rest shown",
    misread(missingFigures, missing).length === 0 && shownCount > 300 && missingFigures.length - shownCount > 500,
    `${shownCount} shown, ${missingFigures.length - shownCount} withheld; ${misread(missingFigures, missing).slice(0, 4).join("; ")}`);
  // The words of each block the missing reply withholds, as the verified reply has them, less any the missing reply
  // still carries elsewhere: each shows in the verified world (so the scan can see it) and none in this one.
  const withheldBlocks = Object.entries(blocks(missing.page)).filter(([, b]) => b.state !== "available").map(([p]) => p);
  const verifiedBlocks = blocks(reply.page);
  const everything = strings(missing).join("\n");
  const forbidden = [...new Set(withheldBlocks.flatMap((path) => wordsOf(verifiedBlocks[path])))]
    .filter((text) => !everything.includes(text));
  const verifiedText = textOf(tabs), missingText = textOf(missingTabs);
  const sensed = forbidden.filter((text) => verifiedText.includes(text));
  const leaked = forbidden.filter((text) => missingText.includes(text));
  check(`7. (missing) the release's texts are withheld in place, words included (${sensed.length} of ${forbidden.length} `
    + "shown in the verified world, none here)", withheldBlocks.length > 30 && forbidden.length > 30 &&
    sensed.length === forbidden.length && leaked.length === 0, leaked.slice(0, 3).map((t) => t.slice(0, 60)).join(" | "));
  const releaseQuotes = Object.values(reply.passages).filter((p) => p.source === RELEASE).map((p) => p.quote)
    .concat([...onRelease].map((id) => records[id].quote)).filter((t) => t?.length >= 20 && !everything.includes(t));
  check("7. (missing) no quote from the release appears on any tab", releaseQuotes.length > 100 &&
    releaseQuotes.every((t) => !missingText.includes(t)), `${releaseQuotes.length} quotes`);
  // The details of the release's figures: on the overview, in the quarter's bridges and on From prices to cash.
  const detailWrong = [];
  let opened = 0;
  for (const hash of ["", "#numbers:q", "#mechanisms"]) {
    await load(`/companies/valero${hash}`);
    await evaluate(openFolds);
    const scope = `article[data-company] ${hash === "#numbers:q" ? "table[data-bridge] " : ""}`;
    const ids = await evaluate(`[...new Set([...document.querySelectorAll('${scope}.co-fig[data-state="withheld"]')]
      .map((b) => b.dataset.figure))]`);
    for (const id of ids) {
      const d = await detail(id, `${scope}.co-fig[data-figure="${id}"]`);
      if (!d) { detailWrong.push(`${id}: not opened`); continue; }
      opened += 1;
      const extra = ["Quote", "Note", "As printed", "Bases", "Periods", "Units"].filter((term) => term in d.rows);
      if (d.rows["Why it is not shown"] !== missing.records[id].problem || extra.length || /row "|column "/.test(d.rows.Where ?? "") ||
        [records[id].quote, records[id].note].some((t) => t && d.text.includes(t)) || d.text.includes(ROUNDING)) {
        detailWrong.push(`${id}: ${extra} ${d.rows["Why it is not shown"]}`);
      }
    }
  }
  check(`7. (missing) each withheld figure's detail (${opened} opened) says why, with no quote, note, printed form or check`,
    opened > 50 && detailWrong.length === 0, detailWrong.slice(0, 3).join("; "));
  await load("/companies/valero");
  const marginWithheld = await detail(margin, tile(margin));
  await load("/companies/valero#numbers:9m");
  await evaluate(openFolds);
  const daId = "q3-cf-da-9m-2026";
  const daShown = await detail(daId, `table[data-bridge] .co-fig[data-figure="${daId}"]`);
  check("7. (missing) a check resting on the release says why it is not shown: the margin's rounding, the 10-Q D&A's pair",
    marginWithheld?.checks.some(([kind, text]) => kind === "withheld" && text.includes("printed rounding of its inputs is not shown")) &&
    !!daShown?.rows.Quote && daShown.checks.some(([kind, text]) => kind === "withheld" &&
      text.startsWith("The check against the record it pairs with is not shown")) &&
    !daShown.checks.some(([kind]) => kind === "pair"), q([marginWithheld?.checks, daShown?.checks]));
  await press("Escape");
  await load("/companies/valero#questions");
  const missingDiffs = await evaluate(differencesScript);
  const missingLines = missing.page.questions.find((g) => g.id === "differences").items;
  check("7. (missing) a withheld difference shows only why it is withheld: no record, figure, note or found words",
    missingDiffs.items.length === missingLines.length && missingLines.some((b) => b.state !== "available") &&
    missingLines.some((b) => b.state === "available") && missingDiffs.items.every((d, at) => missingLines[at].state ===
      "available" ? d.state === "available" && d.record !== null && d.found === FOUND
      : d.state === "withheld" && d.text.endsWith(missingLines[at].problem) && d.record === null && d.figure === null &&
        d.note === null && d.found === null), q(missingDiffs.items));
  const missingOpen = await evaluate(openQuestionsScript);
  check("7. (missing) the payout open question, citing the release, is withheld with no words; the general questions stay",
    openQuestionsRight(reply, missing, missingOpen, "r3-p-payout-ratio"), q(missingOpen));
  // Review focus 3: a withheld bridge cell says why; a check row shows its own withheld record, never a recomputation.
  const bridgeWrong = [];
  let cells = 0, checkRows = 0;
  for (const id of VIEWS) {
    await load(`/companies/valero#numbers:${id}`);
    await evaluate(openFolds);
    for (const table of await evaluate(bridgeScript)) {
      for (const cell of table.cells) {
        cells += 1;
        const ok = cell.state === "available" ? cell.why === null
          : cell.text === "Withheld" && cell.why === missing.records[cell.id].problem && cell.seen;
        if (!ok) bridgeWrong.push(`${id} ${table.title.slice(0, 8)} ${cell.id} ${cell.state} ${cell.why}`);
        if (id === "q" && table.title.startsWith("Bridge A") && cell.check) {
          checkRows += 1;
          if (!cell.id.startsWith("c-bridge-a-") || cell.state !== "withheld" || digits(cell.text) !== "") {
            bridgeWrong.push(`check row ${cell.id} ${cell.text}`);
          }
        }
      }
    }
  }
  check("7. (missing) review focus 3: each withheld bridge cell shows why; Bridge A's check rows are withheld with their "
    + `own reason, not recomputed (${cells} cells)`, cells > 100 && checkRows === 4 && bridgeWrong.length === 0,
    bridgeWrong.slice(0, 4).join("; "));
  // Spec 2026-12-03 §4.8 (the owner's correction): the 10-Q verified, the release missing.
  await load("/companies/valero");
  await evaluate(openFolds);
  await sleep(100);
  const lost = await evaluate(answersScript);
  const cashCard = lost.cards.find((c) => c.id === "cash");
  const [quarterRow, nineRow] = cashCard.rows;
  const lostFolds = Object.fromEntries(lost.folds.map((f) => [f.id, f]));
  check("7. (missing) card 2's quarter row reads Withheld with its reason; its nine-month row shows its figures; the "
    + "Bridge C bars are drawn; the margin bars draw no track", quarterRow.cells.every((x) => x.state === "withheld" &&
      x.text === "Withheld") && cashCard.why.length === 1 && cashCard.why[0].row === "The third quarter" &&
    cashCard.why[0].text.includes(missing.records["r3-ocf-q3-2026"].problem) &&
    nineRow.cells.every((x) => x.state === "available" && digits(x.text).length > 0) &&
    lostFolds.cash.bars[0].drawn === "yes" && barsRight(lostFolds.cash, "cash") && !lostFolds.cash.bars[0].why &&
    lostFolds.margin.bars[0].drawn === "no" && lostFolds.margin.bars[0].panels.flat().every((r) => r.width === null) &&
    !!lostFolds.margin.bars[0].why, q({ cash: cashCard, bars: [lostFolds.cash.bars, lostFolds.margin.bars] }));
  /** At 375 px, every fold open: nothing scrolls sideways, and each card's table (or its frame) stays inside its card. */
  const phoneFits = async () => {
    await size(375, 812, true);
    await load("/companies/valero");
    await evaluate(openFolds);
    await sleep(150);
    const fit = await evaluate(`(() => ({ page: ${noSideways}, cards: [...document.querySelectorAll("[data-answer]")]
      .map((c) => { const t = c.querySelector("[data-answer-table]"), f = t.closest(".co-table-wrap") ?? t;
        return { id: c.dataset.answer, card: c.getBoundingClientRect().right, table: f.getBoundingClientRect().right }; }) }))()`);
    await size(1280, 900);
    return fit;
  };
  const lostPhone = await phoneFits();
  check("7. (missing) at 375 px, with the quarter's cash row withheld, nothing scrolls sideways and each card's table "
    + "stays in its card", lostPhone.page && lostPhone.cards.length === 3 &&
    lostPhone.cards.every((c) => c.table <= c.card + 0.5), q(lostPhone));
  await load("/companies/valero#method");
  check("7. (missing) the rest renders: the sources say the release is missing and the others verified",
    await evaluate(`[...document.querySelectorAll("[data-source]")].map((s) => s.dataset.source + ":" + s.dataset.state).join()`)
      === reply.sources.map((s) => `${s.id}:${s.id === RELEASE ? "missing" : "verified"}`).join());

  // ---------------------------------------------------------------- 8. changed: one byte of the Houston release
  at = await serve("changed");
  const changed = await replyOf(at);
  const onNews = new Set(restsOn(reply, NEWS));
  const changedIds = withheldIn(changed);
  check("8. (changed) the server withholds exactly the records resting on the Houston release, with identification only",
    changed.verified === 4 && changed.sources.find((s) => s.id === NEWS).state === "changed" && onNews.size > 3 &&
    changedIds.length === onNews.size && changedIds.every((id) => onNews.has(id)) && replyLeaks(changed).length === 0,
    `${changedIds.length} of ${onNews.size}`);
  await load("/companies/valero#business");
  await evaluate(openFolds);
  const deal = await evaluate(dealScript);
  const dealBlocks = Object.values(blocks(changed.page.sections.deal));
  const dealWords = Object.values(blocks(reply.page.sections.deal)).filter((b, i) => dealBlocks[i].state !== "available")
    .flatMap(wordsOf);
  check("8. (changed) the Houston card is withheld in place: its figures, the decision and the plans, words included",
    deal?.figures.length === changed.page.sections.deal.estimates.length && deal.figures.length > 0 &&
    deal.figures.every(([, state, text]) => state === "withheld" && text === "Withheld") &&
    same(deal.lines, dealBlocks.map((b) => [b.state, b.state !== "available"])) && deal.quotes === 0 &&
    dealBlocks.filter((b) => b.state !== "available").length === 5 && dealWords.length > 0 &&
    dealWords.every((t) => !deal.text.includes(t)), q(deal && { ...deal, text: deal.text.slice(0, 200) }));
  await load("/companies/valero#questions");
  const changedOpen = await evaluate(openQuestionsScript);
  check("8. (changed) the Houston open question is withheld with no words; the general questions stay",
    openQuestionsRight(reply, changed, changedOpen, "nr-p-presentation"), q(changedOpen));
  const changedTabs = await sweepTabs();
  const changedFigures = figuresOf(changedTabs);
  const newsQuotes = Object.values(reply.passages).filter((p) => p.source === NEWS).map((p) => p.quote)
    .filter((t) => t.length >= 20);
  check("8. (changed) the rest renders: every other figure on every tab is shown as its record, and no Houston quote appears",
    misread(changedFigures, changed).length === 0 && changedFigures.filter((f) => f.state === "available").length > 1000 &&
    changedFigures.filter((f) => f.state !== "available").every((f) => onNews.has(f.id)) && newsQuotes.length > 5 &&
    newsQuotes.every((t) => !textOf(changedTabs).includes(t)), misread(changedFigures, changed).slice(0, 4).join("; "));
  check("8. (changed) the status line says 4 of 5 and the refineries table still shows its figures",
    await load("/companies/valero#business") && await evaluate(`(() => {
      const r = [...document.querySelectorAll(".co-refineries .co-fig")];
      return ${statusText} === ${q(status(4))} && r.length > 5 && r.every((b) => b.dataset.state === "available"); })()`));
  // ---------------------------------------------------------------- 11. 10q-missing: no third-quarter 10-Q
  at = await serve("10q-missing");
  const noTenQ = await replyOf(at);
  check("11. (10-Q missing) the server says the 10-Q is missing and the others verified",
    noTenQ.verified === 4 && noTenQ.sources.find((s) => s.id === "10q-2026q3").state === "missing" &&
    replyLeaks(noTenQ).length === 0, q(noTenQ.sources.map((s) => [s.id, s.state])));
  await load("/companies/valero");
  await evaluate(openFolds);
  await sleep(100);
  const reverse = await evaluate(answersScript);
  const tenqCash = reverse.cards.find((c) => c.id === "cash");
  const tenqFolds = Object.fromEntries(reverse.folds.map((f) => [f.id, f]));
  check("11. (10-Q missing) the reverse: card 2's quarter row shows its figures; its nine-month row reads Withheld with "
    + "its reason; neither bars part draws a track, and each says why",
    tenqCash.rows[0].cells.every((x) => x.state === "available" && digits(x.text).length > 0) &&
    tenqCash.rows[1].cells.every((x) => x.state === "withheld" && x.text === "Withheld") &&
    tenqCash.why.length === 1 && tenqCash.why[0].row === "The first nine months" &&
    ["cash", "margin"].every((id) => tenqFolds[id].bars[0].drawn === "no" && !!tenqFolds[id].bars[0].why &&
      tenqFolds[id].bars[0].panels.flat().every((r) => r.width === null)),
    q({ cash: tenqCash, bars: [tenqFolds.cash.bars, tenqFolds.margin.bars] }));
  const tenqPhone = await phoneFits();
  check("11. (10-Q missing) at 375 px, with cards 1 and 3 and card 2's nine months withheld, nothing scrolls sideways "
    + "and each card's table stays in its card", tenqPhone.page && tenqPhone.cards.length === 3 &&
    tenqPhone.cards.every((c) => c.table <= c.card + 0.5), q(tenqPhone));
  const tenqFigures = figuresOf(await sweepTabs());
  await load("/companies/valero#numbers:q");
  const onlyRelease = await evaluate(comparison);
  check("11. without the filing the release calculation remains available and agreement is unknown",
    onlyRelease.blocked && onlyRelease.volume && !onlyRelease.matches && onlyRelease.figures.length === 8 &&
    onlyRelease.figures.every(id => records[id].source === RELEASE), q(onlyRelease));
  check("11. (10-Q missing) every figure on every tab reads as its record", misread(tenqFigures, noTenQ).length === 0 &&
    tenqFigures.some((f) => f.state === "withheld") && tenqFigures.some((f) => f.state === "available"),
    misread(tenqFigures, noTenQ).slice(0, 4).join("; "));
  close();

  // Throughout
  check("no page error or console error", errors.length === 0, q(errors.slice(0, 3)));
  const local = (url) => servers.some((b) => url.startsWith(`${b}/`)) || url.startsWith("about:") || url.startsWith("data:");
  check("the browser asked only the local servers, and only to read (GET)", requests.length > 50 &&
    requests.every((r) => local(r.url) && r.method === "GET"),
    q(requests.filter((r) => !local(r.url) || r.method !== "GET").slice(0, 3)));
  check("the committed research folder is unchanged after every read", same(tree(research), researchBefore));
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
