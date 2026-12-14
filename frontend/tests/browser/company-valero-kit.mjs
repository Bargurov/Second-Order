// Plumbing for the Valero company page's browser check (company-valero-check.mjs): the page's fixed words, the review
// server with --company-valero, readers of the company-research-0.4 reply (its text blocks, what rests on a source,
// what a withheld part carries) and the scripts that read the page over one headless Chrome page (metals-kit.mjs's
// startChrome). Nothing here checks the page itself.
import { spawn } from "node:child_process";
import { mkdirSync } from "node:fs";
import { join } from "node:path";
import { freePort, sleep } from "./metals-kit.mjs";

export const q = JSON.stringify;
export const digits = (text) => String(text ?? "").replace(/\D/g, "");
export const CAPTION = "Valero's published market reference. Not Valero's margin and not this project's crack.";
export const STAMP = "Drafted by AI · Approved for display by the owner on 14 Dec 2026";
export const FOUND = "Recorded as found; the documents do not explain it.";
export const ROUNDING = "Consistent with the printed rounding of its inputs";
export const NON_GAAP = "Non-GAAP (company definition)";
export const MINUS = "−";
export const RELEASE = "release-2026q3", NEWS = "news-2026-10-30";
export const status = (n) => `${n} of 5 source files match their acquisition records. Figures to 30 Sep 2026. `
  + "No valuation, target price or advice.";
export const CRUMBS = [["a", "← Sectors", "/sectors"], ["a", "Companies", "/companies"], ["span", "Valero Energy", null]];
export const TABS = [["overview", "Overview"], ["business", "Business"], ["numbers", "Numbers"],
  ["mechanisms", "From prices to cash"], ["questions", "Open questions"], ["method", "Method & sources"]];
/** Each address of the page: the hash, the tab it opens and the Numbers view (the bare #numbers opens the quarter). */
export const ROUTES = [["", "overview", null], ["#overview", "overview", null], ["#business", "business", null],
  ["#numbers", "numbers", "q"], ["#numbers:q", "numbers", "q"], ["#numbers:9m", "numbers", "9m"],
  ["#numbers:year", "numbers", "year"], ["#mechanisms", "mechanisms", null], ["#questions", "questions", null],
  ["#method", "method", null]];
export const HASHES = ["", "#business", "#numbers:q", "#numbers:9m", "#numbers:year", "#mechanisms", "#questions", "#method"];
export const VIEWS = ["q", "9m", "year"];
export const YEARS_AND_FORMS = /\b(?:19|20)\d{2}\b|\b(?:10-K|10-Q|8-K)\b/g;
const LEAKS = ["note", "row", "column", "basis_mix", "period_mix", "unit_mix", "statement"];  // never on a withheld record

/** The review server with `--company-valero mode` below `root`; resolves to its base once the Valero reply answers. */
export async function startServer({ python, repo, root, children, servers }, mode) {
  const served = join(root, `served-${mode}`);
  mkdirSync(served);
  const port = await freePort();
  children.push(spawn(python, [join(repo, "tests/review_browser_server.py"), "--root", served, "--port", String(port),
    "--company-valero", mode], { cwd: repo, stdio: ["ignore", "inherit", "inherit"] }));
  const base = `http://127.0.0.1:${port}`;
  for (let i = 0; i < 300; i++) {
    try { if ((await fetch(`${base}/api/companies/valero`)).ok) { servers.push(base); return base; } } catch { /* starting */ }
    await sleep(200);
  }
  throw new Error(`The review server (${mode}) did not start.`);
}
export const replyOf = async (base) => (await fetch(`${base}/api/companies/valero`)).json();

/** Every text block of a page (an object with segments and refs), by its path in the reply. */
export const blocks = (node, path = "", out = {}) => {
  if (Array.isArray(node)) node.forEach((item, at) => blocks(item, `${path}[${at}]`, out));
  else if (node && typeof node === "object") {
    if ("segments" in node && "refs" in node) out[path] = node;
    for (const [key, value] of Object.entries(node)) blocks(value, `${path}.${key}`, out);
  }
  return out;
};
/** A block's own words long enough to be its own (a segment of 25 characters or more). */
export const wordsOf = (block) => (block.segments ?? []).filter((part) => "text" in part).map((part) => part.text.trim())
  .filter((text) => text.length >= 25);
/** The figures a page shows that do not read as their records: a wrong state, a withheld one with more than
 * "Withheld", or a shown one whose digits are not its record's (display as printed; a computed value as stated). */
export const misread = (list, reply) => list.filter(({ id, state, text }) => {
  const record = reply.records[id];
  if (!record || record.kind === "assumption" || state !== record.state) return true;
  if (state !== "available") return text !== "Withheld";
  return digits(text) !== digits(record.kind === "published" ? record.display : record.value);
}).map(({ id, state, text }) => `${id} ${state} ${text}`);
/** What a withheld record, passage or block carries beyond identification and why (nothing, when the reply is right). */
export const replyLeaks = (reply) => [
  ...Object.values(reply.records).filter((r) => r.state !== "available").filter((r) =>
    LEAKS.some((key) => key in r) || ["value", "display", "quote"].some((key) => r[key] != null)).map((r) => r.id),
  ...Object.values(reply.passages).filter((p) => p.state !== "available" && p.quote !== null).map((p) => p.id),
  ...Object.entries(blocks(reply.page)).filter(([, b]) => b.state !== "available" && b.segments !== null).map(([p]) => p)];
/** The records that rest on a source, by the verified reply's rests_on. */
export const restsOn = (reply, source) => Object.values(reply.records).filter((r) => (r.rests_on ?? []).includes(source))
  .map((r) => r.id);
export const withheldIn = (reply) => Object.values(reply.records).filter((r) => r.state !== "available").map((r) => r.id);

// ---------------------------------------------------------------- scripts that read the page
export const openFolds = `document.querySelectorAll("article[data-company] details").forEach((d) => { d.open = true; }); true`;
// Against the layout width: under mobile emulation window.innerWidth grows to the content's width, so it cannot see this.
export const noSideways = `document.documentElement.scrollWidth <= document.documentElement.clientWidth`;
export const statusText = `document.querySelector("[data-read]").textContent.replace(/\\s+/g, " ").trim()`;
export const headerScript = `({ crumbs: [...document.querySelector("nav.library-crumbs").children].map((e) =>
    [e.tagName.toLowerCase(), e.textContent, e.getAttribute("href")]), title: document.querySelector("#co-title").textContent,
  status: ${statusText}, read: document.querySelector("[data-read]").dataset.read,
  tabs: [...document.querySelectorAll('.co-tabs [role="tab"]')].map((t) => [t.dataset.tab, t.textContent]) })`;
/** The selected tab, the panels that are shown and built, and the Numbers view. */
export const tabState = `({ tab: document.querySelector('.co-tabs [aria-selected="true"]')?.dataset.tab,
  panels: [...document.querySelectorAll("[data-panel]")].filter((p) => !p.hidden && p.childElementCount > 0).map((p) => p.dataset.panel),
  view: document.querySelector("[data-view]")?.dataset.view ?? null })`;
/** One tab, folds open: its figures (and whether a reference sits in a references table or under a visible caption),
 * its interpretations, statement tags, authorship credits and text. */
export const tabScript = (refIds) => `(() => { const REFS = new Set(${q(refIds)});
  const page = document.querySelector("article[data-company]");
  const seen = (e) => !!e && e.getClientRects().length > 0 && getComputedStyle(e).visibility !== "hidden";
  const lines = [...page.querySelectorAll('.co-line[data-kind="reading"]')];
  return { figures: [...page.querySelectorAll(".co-fig")].map((b) => { const c = b.closest(".co-line")
      ?.querySelector(":scope > .co-ref-caption"); return { id: b.dataset.figure, state: b.dataset.state,
      text: b.querySelector(".co-fig-text").textContent, reference: REFS.has(b.dataset.figure),
      table: !!b.closest("table[data-references]"), captioned: !!c && c.textContent === ${q(CAPTION)} && seen(c) }; }),
    readings: lines.length,
    tags: [...page.querySelectorAll('[data-tag="reading"]')].map((t) => t.textContent),
    stamps: [...page.querySelectorAll(".co-stamp")].map((s) => s.textContent), text: page.textContent }; })()`;
/** The overview: each tile's value and comparison, the figures of the tiles, the changes and the whole panel, the
 * change that points to the market references, and the three-measures card. */
export const overviewScript = `(() => { const panel = document.querySelector('[data-panel="overview"]');
  const ids = (s) => [...panel.querySelectorAll(s)].map((b) => b.dataset.figure);
  const pointer = [...panel.querySelectorAll(".co-change")].find((c) => c.querySelector("[data-pointer]"));
  const m = panel.querySelector("[data-measures]");
  return { tiles: [...panel.querySelectorAll(".co-tile")].map((t) => ({ id: t.dataset.tile,
      value: t.querySelector(".co-tile-value .co-fig")?.dataset.figure ?? null,
      compare: t.querySelector(".co-tile-compare .co-fig")?.dataset.figure ?? null,
      label: t.querySelector(".co-tile-compare")?.textContent ?? null,
      reading: t.querySelector('.co-tile-note > .co-tag[data-tag="reading"]')?.textContent ?? null })),
    tileIds: ids(".co-tile .co-fig"), changeIds: ids(".co-change .co-fig"), answerIds: ids("[data-answers] .co-fig"),
    all: ids(".co-fig"),
    tables: panel.querySelectorAll("[data-references]").length,
    pointer: pointer ? { id: pointer.dataset.change, figures: pointer.querySelectorAll(".co-fig").length,
      caption: pointer.querySelector(":scope > .co-ref-caption")?.textContent ?? null } : null,
    measures: m ? { items: m.querySelectorAll("[data-measure]").length, links: [...m.querySelectorAll("a")].map((a) =>
      a.getAttribute("href")), figures: m.querySelectorAll(".co-fig").length, text: m.textContent } : null }; })()`;
/** What changed (spec 2026-12-03): whether it is the overview's first part, its title and sub-line; each card's rows
 * (the period head and each cell's figure), its withheld rows' reasons, its source line and its place on the page; each
 * fold's state, tables (columns, in a box or not, and the frame it scrolls in), boxes and bars (drawn or not, why not,
 * and each row's record, role, left and width in percent, value and whether its label sits above its bar). */
export const answersScript = `(() => { const panel = document.querySelector('[data-panel="overview"]');
  const section = panel.querySelector("[data-answers]");
  const figure = (td) => { const b = td.querySelector(".co-fig"); return b ? { id: b.dataset.figure, state: b.dataset.state,
    text: b.querySelector(".co-fig-text").textContent } : null; };
  const frame = (t) => { const w = t.closest(".co-table-wrap"); return w ? { right: Math.round(w.getBoundingClientRect().right),
    scrolls: w.scrollWidth > w.clientWidth } : null; };
  const row = (r) => { const bar = r.querySelector(".co-bar"), label = r.querySelector(".co-bar-label").getBoundingClientRect(),
    track = r.querySelector(".co-bar-track")?.getBoundingClientRect();
    return { record: r.dataset.record, role: r.dataset.role, left: bar ? parseFloat(bar.style.left) : null,
      width: bar ? parseFloat(bar.style.width) : null, value: r.querySelector(".co-bar-value").textContent,
      above: track ? label.bottom <= track.top + 0.5 : null }; };
  return { first: panel.firstElementChild === section, title: section?.querySelector("h2")?.textContent ?? null,
    sub: section?.querySelector(".co-answers-sub")?.textContent ?? "",
    cards: [...(section?.querySelectorAll("[data-answer]") ?? [])].map((c) => { const r = c.getBoundingClientRect();
      return { id: c.dataset.answer, rows: [...c.querySelectorAll("[data-answer-table] tbody tr[data-row]")].map((tr) => ({
          head: tr.querySelector("th span[aria-hidden]")?.textContent ?? null,
          cells: [...tr.querySelectorAll("td")].map(figure).filter(Boolean) })),
        why: [...c.querySelectorAll("tr.co-row-why")].map((tr) => ({ row: tr.dataset.why, text: tr.textContent })),
        source: c.querySelector("[data-source-line]")?.textContent ?? "",
        x: Math.round(r.left), y: Math.round(r.top), right: Math.round(r.right) }; }),
    folds: [...(section?.querySelectorAll("[data-fold]") ?? [])].map((f) => ({ id: f.dataset.fold,
      open: !!f.querySelector("details")?.open,
      tables: [...f.querySelectorAll("table[data-detail-table]")].map((t) => ({ heads: t.querySelectorAll("thead th").length,
        box: !!t.closest(".co-box"), frame: frame(t) })),
      boxes: f.querySelectorAll(".co-box").length,
      bars: [...f.querySelectorAll("[data-bars]")].map((b) => ({ drawn: b.dataset.drawn,
        why: b.querySelector("[data-bars-why]")?.textContent ?? null,
        panels: [...b.querySelectorAll("[data-bars-panel]")].map((p) => [...p.querySelectorAll(".co-bar-row")].map(row)) })) }))
  }; })()`;
/** The open Numbers view: its period columns (region tables aside), its region tables, every references row with its
 * caption attributes, and each bridge's title, check rows and first row. */
export const viewScript = `(() => { const v = document.querySelector("[data-view]");
  const head = (t) => [...t.querySelectorAll("thead th")].map((th) => th.textContent).slice(1, -1);
  const first = (t) => t.querySelector("tbody tr[data-row]");
  return { view: v.dataset.view, periods: [...new Set([...v.querySelectorAll("table.co-table:not(.co-regions)")].flatMap(head))],
    regions: [...v.querySelectorAll("table[data-regions]")].map((t) => ({ view: t.dataset.regions,
      checks: [...t.querySelectorAll("tr[data-check]")].map((r) => r.dataset.row),
      last: [...t.querySelectorAll("tbody tr[data-row]")].pop()?.dataset.row,
      computed: [...t.querySelectorAll("tr[data-check] .co-fig")].map((b) => b.dataset.figure) })),
    rows: [...v.querySelectorAll("table[data-references] tbody tr")].map((r) => {
      const c = document.getElementById(r.querySelector('th[scope="row"]')?.getAttribute("aria-describedby") ?? "");
      return { caption: r.dataset.caption ?? null, described: c?.textContent ?? null,
        seen: !!c && c.getClientRects().length > 0 && getComputedStyle(c).visibility !== "hidden" }; }),
    bridges: [...v.querySelectorAll("table[data-bridge]")].map((t) => ({ title: t.querySelector("caption").textContent,
      checks: t.querySelectorAll("tr[data-check]").length, first: first(t)?.dataset.row ?? null,
      unit: first(t)?.querySelector(".co-unit-cell")?.textContent ?? null,
      figure: first(t)?.querySelector(".co-fig")?.dataset.figure ?? null })) }; })()`;
/** The open figure detail: its rows (term and description), the non-GAAP badge, direction, printed form, checks. */
export const detailScript = `(() => { const a = document.querySelector("aside.co-detail"); if (!a) return null;
  return { id: a.dataset.detail, text: a.innerText, rows: Object.fromEntries([...a.querySelectorAll("dl.co-detail-list > dt")]
      .filter((dt) => dt.textContent !== "Cross-check").map((dt) => [dt.textContent, dt.nextElementSibling?.textContent ?? ""])),
    nonGaap: [...a.querySelectorAll("[data-non-gaap]")].map((b) => b.textContent),
    direction: a.querySelector("[data-direction]")?.dataset.direction ?? null,
    printed: a.querySelector("[data-printed]")?.textContent ?? null, inputs: a.querySelectorAll(".co-inputs li").length,
    checks: [...a.querySelectorAll("dd[data-check]")].map((d) => [d.dataset.check, d.textContent]) }; })()`;
/** The Open questions list: each line's state, its text, and whether it shows only why it is withheld. */
export const openQuestionsScript = `[...document.querySelectorAll('[data-questions="open"] li.co-line')].map((l) => ({
  state: l.dataset.state, text: l.textContent, withheld: !!l.querySelector(".co-withheld") }))`;
/** "Differences recorded": its title, any tag or reading in it, and each entry's state, text, record, figure, the
 * record's note and words. */
export const differencesScript = `(() => { const s = document.querySelector('[data-questions="differences"]');
  return { title: s?.querySelector("h3").textContent, tags: s?.querySelectorAll(".co-tag, [data-kind='reading']").length,
    items: [...(s?.querySelectorAll("li.co-difference") ?? [])].map((li) => ({ id: li.dataset.difference,
      state: li.dataset.state, text: li.querySelector(".co-difference-text")?.textContent ?? null,
      refs: [...li.querySelectorAll(".co-difference-text .co-fig")].map((b) => b.dataset.figure),
      record: li.querySelector(".co-difference-terms dd")?.textContent ?? null,
      figure: li.querySelector(".co-difference-terms .co-fig-text")?.textContent ?? null,
      note: li.querySelector("[data-record-note]")?.textContent ?? null,
      found: li.querySelector(".co-found")?.textContent ?? null })) }; })()`;
/** Every bridge of the open Numbers view: each figure cell, its state, text, reason (if any) and whether it is a check row. */
export const bridgeScript = `[...document.querySelectorAll("[data-view] table[data-bridge]")].map((t) => ({
  title: t.querySelector("caption").textContent, cells: [...t.querySelectorAll("tbody td")].filter((td) =>
    td.querySelector(".co-fig")).map((td) => { const b = td.querySelector(".co-fig"), why = td.querySelector(".co-cell-why");
    return { id: b.dataset.figure, state: b.dataset.state, text: b.querySelector(".co-fig-text").textContent,
      why: why?.textContent ?? null, seen: !!why && why.getClientRects().length > 0, check: !!td.closest("tr[data-check]") }; }) }))`;
/** The Houston card: its figures, its lines (state, and whether a withheld one says why), its quotes and its text. */
export const dealScript = `(() => { const d = document.querySelector("[data-deal]"); return d ? {
  figures: [...d.querySelectorAll(".co-fig")].map((b) => [b.dataset.figure, b.dataset.state, b.querySelector(".co-fig-text").textContent]),
  lines: [...d.querySelectorAll(".co-line")].map((l) => [l.dataset.state, !!l.querySelector(".co-withheld")]),
  quotes: d.querySelectorAll(".co-quote").length, text: d.textContent } : null; })()`;
