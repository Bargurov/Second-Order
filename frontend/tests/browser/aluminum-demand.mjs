// Browser check of the aluminium page's "What drives demand" block (spec 2026-11-24-what-drives-demand-plates-design.md,
// section 6 and section 9 "Aluminium"), written and run before the block exists. It reads the page only through the DOM
// contract below and the visible words, over tests/review_browser_server.py (--aluminum), at 1280 px and at 375 px
// (mobile emulation), in headless Chrome.
//
// One run per invocation, each its own npm script, exit code and log (spec 9, "Three browser runs"):
//   --run retained   (default) the committed research/aluminum and copper thesis over the data root --data <root>
//                    (default <repo>/data), read-only: the real retained files; every share is shown.
//                    Precondition, before any server or browser starts: under --data, every file research/aluminum/
//                    sources.json names (its file and, where present, its cover), the two files reused from the copper
//                    thesis (content/theses/copper/v1.json: sector-sources/copper/<folder>/<name>) and those two
//                    files' copper acquisition records (sector-sources/copper/acquisitions/<approval_id>/
//                    outcome-<attempt>.json). Any one missing: "INCOMPLETE: <the missing paths>" and exit code 2,
//                    never counted as a pass or a fail.
//   --run withheld   the controlled scenario: the SYNTHETIC package of tests/aluminum_fakes.py with the USGS aluminium
//                    chapter missing (mode pdf-missing), below a temporary root. The page loads and every share is
//                    withheld. It reads no data/, has no precondition and never prints INCOMPLETE; --data is refused
//                    with it (a usage error, exit 1).
// The output's first line names the run. Exit 0 when every check passes, 1 on any FAIL or a usage error.
//
// The DOM contract (spec 6; the block of Task 7 meets it):
//   section[data-demand]#demand after #case and before the lower folds, holding:
//     article[data-demand-plate="<use>"], one per use in USGS's order, data-demand-lead on Transportation alone;
//     in each plate img[data-demand-drawing="<drawing id>"], [data-demand-sentence], [data-demand-tag] and, when every
//     passage it names verified, [data-demand-backing]; in the lead [data-demand-illustration-label] too;
//     [data-demand-tile="share"] in each plate, holding [data-demand-share] (the printed share; absent when withheld),
//     [data-demand-withheld] (the reason; only when withheld), a dt/dd row each for Year, Out of, Source and Kind, and
//     [data-demand-basis-note];
//     [data-demand-opener] (a button) and [data-demand-opened], rendered only while open;
//     opened: [data-demand-step] (lead) with [data-demand-step-label]; [data-demand-quote], one per quoted passage;
//     [data-demand-substitute], one per substitute sentence USGS names, holding its quote; [data-demand-unchecked], the
//     line of a lead step or a plate whose passage did not verify; [data-demand-key] li, the lead's key lines;
//     [data-demand-passage="shown"|"withheld"], a box of passages read from one place, holding its source line
//     [data-demand-source] (a quote stands in a "shown" box);
//     the folds details[data-fold="uses"] (today's "Uses and substitution", moved whole) and
//     details[data-fold="demand-not-shown"].
//   On /metals#by-metal:aluminum: p[data-aluminum-demand-link] inside section[data-research], before the "Industrial
//   uses" fold, holding a[href="/metals/aluminum#demand"].
//
// Checks, each named, PASS or FAIL with a reason; at both widths. 1, 2, 7, 8, 9, 11 and 12 run in both runs; 3, 4, 5
// and 6 in retained only; 10 in withheld only; a check that does not run in a run is not printed. When check 1 fails,
// the checks 2 to 7 and 12 of the run are SKIPPED.
// Every plate is opened by a real tap on its opener; a tap that does not open it fails the checks that read it opened.
//   1  section[data-demand]#demand follows the case (not inside it), before the lower folds; the plates are
//      Transportation (the lead), Packaging, Building, Electrical, Consumer durables, Machinery, Other; at 1280 the six
//      after the lead sit in rows of three.
//   2  closed, the lead shows the label, the drawing, one sentence with one tag, the backing line, then the tile; at 375
//      the tile lies below the sentence, at 1280 beside the drawing (spec 6.3); closed, it holds no step label,
//      quotation mark, quote or key line.
//   3  every tile shows its share, 2025, Out of, Source, Kind and "Basis not stated in the source"; the shares read
//      36%, 24%, 13%, 9%, 8%, 8%, 2%, in order.
//   4  closed (before anything is opened) and after opening each plate and both folds, every N% in the section's text is
//      one of those seven, compared whole: a sign or approximation mark before it (+ - − ± ~ ≈), or anything standing
//      against the number, makes it foreign (the attributes inside it are read too, as check 10 reads them, a drawing's
//      src left out).
//   5  opened, the lead has three steps with the labels of spec 6.3 and six quotes (the records' own words); its key
//      has two "General illustration" lines and "Not marked as aluminium"; its substitutes are two quotes.
//   6  the section's uses fold holds seven bullets with their record ids, "They add to 100." and "Substitution runs
//      both ways" with two quotes; "Not shown, and why" is in the section too; no "Uses and substitution" fold remains
//      outside the section, the lower folds are the page's other three, and the old note is gone ([data-demand-note],
//      and "a separate stage" nowhere in the page).
//   7  every drawing loaded, is the plate's drawing, and its alt begins "General illustration".
//   8  no sideways scroll, closed and on opening each plate and fold.
//   9  only local GET requests, and no page or console error (read last in each width, over all of its requests).
//  10  (withheld) the page loads: GET /api/metals/aluminum answers 200 with the USGS aluminium chapter missing and the
//      seven shares withheld, and the page's header and figure are shown; every tile shows [data-demand-withheld] with a
//      reason and no [data-demand-share], and no digit but the "2026" of its source's title and reason (a bare share
//      number fails); closed (before anything is opened) and after opening each plate and both folds no \d+% appears in
//      the section's text or in any attribute inside it (a drawing's src, its own address, is left out: an inlined
//      SVG's data URI holds "0%20" and the like); every sentence stays; Electrical alone loses its backing line and says
//      why; lead step 3 shows [data-demand-unchecked] while steps 1 and 2 keep their quotes.
//  11  on /metals#by-metal:aluminum the link line stands in the research section before "Industrial uses", in the words
//      of spec 6 (Placement), its link's href /metals/aluminum#demand; tapped, the address becomes
//      /metals/aluminum#demand without a page load and, once the block is shown, its top lies 0 to 120 px below the
//      view's top with the page scrolled (scrollY > 0); loading /metals/aluminum#demand directly lands the same way.
//  12  opening each plate in turn, each quote stands in a shown box whose source line ends "· verified on this read"
//      (spec 6.2: each passage with its source line and its state on this read), every plate holding at least one
//      (withheld: but Other, whose one passage is its withheld share); no withheld box says "verified on this read"
//      (retained: there is none; withheld: there is at least one); the substitutes' closing line ("Each sentence says a
//      substitute exists...") stands in a plate only beside a shown substitute (retained: the five plates that name
//      one; withheld: none, every substitute being withheld).
// SECOND_ORDER_SCREENSHOTS=<folder> saves al-demand-<run>-<desktop|phone>-<closed|opened>-N.png (2,400 px segments at
// most, as aluminum-kit shoots) and al-demand-<run>-<desktop|phone>-link.png, the view right after the link lands.
//
//   cd frontend; npm run build; npm run test:browser:aluminum-demand
//   cd frontend; npm run test:browser:aluminum-demand:withheld
//   cd frontend; npm run test:browser:aluminum-demand:missing        (expected: INCOMPLETE, exit code 2)
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { chromePath, sleep, startChrome } from "./metals-kit.mjs";
import { AI_DRAFT, noSideways, q, shoot, startServer, tap } from "./aluminum-kit.mjs";

const repo = resolve(dirname(fileURLToPath(import.meta.url)), "../../..");
const python = process.env.SECOND_ORDER_PYTHON ?? "python";
const shots = process.env.SECOND_ORDER_SCREENSHOTS ?? null;
const readJson = (path) => JSON.parse(readFileSync(path, "utf8"));

// --- The run, and its arguments ------------------------------------------------------------------------------------
const USAGE = "usage: node tests/browser/aluminum-demand.mjs [--run retained|withheld] [--data <root>]  "
  + "(--data is read by the retained run only)";
const usage = (why) => {
  console.log(`${why}\n${USAGE}`);
  process.exit(1);
};
const argv = process.argv.slice(2);
const options = {};
for (let i = 0; i < argv.length; i += 2) {
  const [name, value] = [argv[i], argv[i + 1]];
  if (!["--run", "--data"].includes(name)) usage(`unknown argument ${name}`);
  if (value === undefined || value.startsWith("--")) usage(`${name} needs a value`);
  if (name in options) usage(`${name} is given twice`);
  options[name] = value;
}
const RUN = options["--run"] ?? "retained";
if (!["retained", "withheld"].includes(RUN)) usage(`unknown run ${RUN}`);
if (RUN === "withheld" && options["--data"] !== undefined) {
  usage("--data is refused with --run withheld: the withheld run serves the SYNTHETIC package and reads no data/");
}
const dataRoot = RUN === "retained" ? resolve(options["--data"] ?? join(repo, "data")) : null;
console.log(RUN === "retained"
  ? `aluminum-demand: run retained (the committed package over the retained files under ${dataRoot}, read-only)`
  : "aluminum-demand: run withheld (the SYNTHETIC package with the USGS aluminium chapter missing; data/ is not read)");

// --- Precondition, retained only: every retained file and record the app reads, before any server or browser ------
if (RUN === "retained") {
  const listing = readJson(join(repo, "research/aluminum/sources.json")).sources;
  const thesis = new Map(readJson(join(repo, "content/theses/copper/v1.json")).sources.map((entry) => [entry.id, entry]));
  const under = (retained) => {
    if (typeof retained !== "string" || !retained.startsWith("data/")) throw new Error(`not a retained path: ${retained}`);
    return retained.slice("data/".length);
  };
  const required = [];
  for (const entry of listing) {
    required.push(under(entry.retained));
    if (entry.cover) required.push(under(entry.cover.retained));
    if (entry.reused) {
      const reused = thesis.get(entry.reused.source);
      if (!reused) throw new Error(`The copper thesis names no ${entry.reused.source}.`);
      required.push(`sector-sources/copper/${reused.folder}/${reused.name}`,
        `sector-sources/copper/acquisitions/${reused.approval_id}/outcome-${reused.attempt}.json`);
    }
  }
  const missing = [...new Set(required)].filter((path) => !existsSync(join(dataRoot, path)));
  if (missing.length > 0) {
    console.log(`INCOMPLETE: ${missing.join(", ")}`);
    process.exit(2);
  }
}
if (!chromePath) throw new Error("Chrome was not found; set SECOND_ORDER_CHROME to its executable.");
if (!existsSync(join(repo, "frontend/dist/index.html"))) throw new Error("Build the client first: npm run build");

// --- Reporting -----------------------------------------------------------------------------------------------------
const results = [];
let skips = 0;
let tag = "";
const check = (name, ok, detail = "") => {
  results.push(!!ok);
  console.log(`${ok ? "PASS" : "FAIL"}  ${tag}${name}${detail && !ok ? `  (${detail})` : ""}`);
};
const skipped = (name, why) => {
  skips += 1;
  console.log(`SKIPPED  ${tag}${name}  (${why})`);
};
const squash = (text) => String(text ?? "").replace(/[\s ]+/g, " ").trim();
/** A quote's words without the quotation marks a page may set around them. */
const bare = (text) => squash(text).replace(/^[“"]+|[”"]+$/g, "").trim();
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);

// --- The words the block must show (spec 6, verbatim) --------------------------------------------------------------
const USES = ["Transportation", "Packaging", "Building", "Electrical", "Consumer durables", "Machinery", "Other"];
const SHARES = ["36%", "24%", "13%", "9%", "8%", "8%", "2%"];
/** Every N% token in a text, whole: the number with whatever stands against it (letters, digits, a decimal point or a
 * comma) and any sign or approximation mark before it (+ - − ± ~ ≈), whitespace closed up, so "+8%", "≈36%" and "8.0%"
 * stay as they are written and none reads as a share. */
const PERCENT = /(?:[+\-−±~≈]\s*)?[\p{L}\p{N}.,]*\d\s*%/gu;
const percents = (text) => (String(text ?? "").match(PERCENT) ?? []).map((p) => p.replace(/\s+/g, ""));
/** The tokens that are not one of the seven printed shares, whole; a signed or approximate one never is. */
const foreignPercents = (tokens) => tokens.filter((p) => /^[+\-−±~≈]/.test(p) || !SHARES.includes(p));
/** The section's N% tokens: in its text, and in its attributes (each named by its element and attribute). */
const percentsIn = (shown) => ({ text: percents(shown?.text),
  attributes: (shown?.attributes ?? []).flatMap((a) => percents(a.value).map((p) => `${a.el.toLowerCase()} ${a.name}: ${p}`)) });
/** Any figure with a percent sign at all, in the section's text (with some context) or attributes: the withheld run's
 * test, where none may stand. */
const anyPercentIn = (shown) => ({ text: String(shown?.text ?? "").match(/.{0,30}\d+\s*%.{0,10}/g) ?? [],
  attributes: (shown?.attributes ?? []).filter((a) => /\d+\s*%/.test(a.value)) });
const ILLUSTRATION = "General illustration · not to scale";
const LEAD_SENTENCE = "Aluminium is light for its strength, and a lighter vehicle needs less fuel to move.";
const LEAD_BACKING = "Backed by JRC (page 13), Alcoa, 10-K for 2025 (page 15) and DOE (page 18).";
const LEAD_AFTER = "The steps behind the sentence, with the quotes, are in the opened plate.";
const TILE_HEAD = "Share of US use, as printed";
const OUT_OF = "US domestic consumption; no tonnage given";
const KIND = "Published by USGS";
const BASIS_NOTE = "Basis not stated in the source";
const STEP_LABELS = ["It is light", "Less mass, less fuel", "Where it goes in a vehicle"];
const UNCHECKED_STEP = "The passage that backs this step could not be checked on this read.";
const UNCHECKED_PLATE = "A passage behind this sentence could not be checked on this read, so its backing line is not shown.";
const VERIFIED = "verified on this read";
const NOT_SHOWN_TITLE = "Not shown, and why";
const USES_TITLE = "Uses and substitution";
const LINK_LINE = "What drives demand for aluminum, use by use, is on its research page. Go to What drives demand";
const LINK_WORDS = "Go to What drives demand";
const LINK_HREF = "/metals/aluminum#demand";

// --- Selectors and page scripts ------------------------------------------------------------------------------------
const SECTION = "section[data-demand]";
const plateOf = (use) => `${SECTION} article[data-demand-plate=${q(use)}]`;
const LEAD = plateOf("Transportation");
const ready = `!!document.querySelector("article[data-aluminum] h1") && !!document.querySelector("article[data-aluminum] .al-figure")`;
const shownSection = `(() => { const s = document.querySelector(${q(SECTION)}); return !!s && s.getClientRects().length > 0; })()`;

const placementScript = `(() => { const page = document.querySelector("article[data-aluminum]");
  const s = document.querySelector(${q(SECTION)});
  const head = !!page?.querySelector("h1"), figure = !!page?.querySelector(".al-figure");
  if (!s) return { found: false, head, figure };
  const after = (a, b) => !!a && !!b && (a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING) !== 0;
  const lower = [...page.querySelectorAll("details[data-fold]")].filter((d) => !s.contains(d) && !d.closest("#case"));
  const plates = [...s.querySelectorAll("article[data-demand-plate]")].map((e) => { const r = e.getBoundingClientRect();
    return { name: e.dataset.demandPlate, lead: e.hasAttribute("data-demand-lead"), top: Math.round(r.top + scrollY),
      left: Math.round(r.left) }; });
  const caseEl = document.getElementById("case");
  return { found: true, head, figure, id: s.id, afterCase: after(caseEl, s) && !caseEl.contains(s),
    lowerAfter: lower.every((d) => after(s, d)), plates }; })()`;

const closedLeadScript = `(() => { const plate = document.querySelector(${q(LEAD)}); if (!plate) return null;
  const one = (s) => plate.querySelector(s);
  const order = ["[data-demand-illustration-label]", "img[data-demand-drawing]", "[data-demand-sentence]", "[data-demand-tag]",
    "[data-demand-backing]", '[data-demand-tile="share"]'];
  const found = order.map(one);
  const absent = order.filter((s, i) => !found[i]);
  const inOrder = absent.length === 0 && found.every((e, i) => i === 0 || (found[i - 1].compareDocumentPosition(e) & 4) !== 0);
  const box = (e) => (e ? e.getBoundingClientRect() : null);
  const tags = [...plate.querySelectorAll("[data-demand-tag]")].filter((e) => e.getClientRects().length > 0)
    .map((e) => e.innerText.trim()).filter((t) => t !== "");
  return { label: one("[data-demand-illustration-label]")?.innerText ?? "", absent, inOrder,
    sentences: [...plate.querySelectorAll("[data-demand-sentence]")].map((e) => e.innerText), tags,
    backing: one("[data-demand-backing]")?.innerText ?? "", text: plate.innerText,
    sentenceBottom: box(found[2])?.bottom ?? null, tileTop: box(found[5])?.top ?? null, tileLeft: box(found[5])?.left ?? null,
    drawingRight: box(found[1])?.right ?? null,
    stepLabels: plate.querySelectorAll("[data-demand-step-label]").length, keyLines: plate.querySelectorAll("[data-demand-key] li").length,
    quotes: plate.querySelectorAll("[data-demand-quote]").length,
    marks: (plate.textContent.match(/[“”"]/g) ?? []).length }; })()`;

const tilesScript = `[...document.querySelectorAll(${q(`${SECTION} [data-demand-tile="share"]`)})].map((t) => ({
  plate: t.closest("[data-demand-plate]")?.dataset.demandPlate ?? "",
  share: t.querySelector("[data-demand-share]")?.textContent ?? null,
  withheld: t.querySelector("[data-demand-withheld]")?.textContent ?? null,
  basis: t.querySelector("[data-demand-basis-note]")?.textContent ?? null, text: t.textContent,
  rows: [...t.querySelectorAll("dt")].map((dt) => [dt.textContent, dt.nextElementSibling?.tagName === "DD"
    ? dt.nextElementSibling.textContent : null]) }))`;

/** The section's text nodes (hidden ones too) and every attribute value inside it but a drawing's src. */
const sectionShown = `(() => { const s = document.querySelector(${q(SECTION)}); if (!s) return null; const texts = [];
  const walk = document.createTreeWalker(s, NodeFilter.SHOW_TEXT);
  while (walk.nextNode()) texts.push(walk.currentNode.nodeValue);
  return { text: texts.join(" \\n "), attributes: [s, ...s.querySelectorAll("*")].flatMap((e) => [...e.attributes]
    .filter((a) => !(a.name === "src" && e.matches("img[data-demand-drawing]"))).map((a) => ({ el: e.tagName, name: a.name, value: a.value }))) }; })()`;

const openedLeadScript = `(() => { const plate = document.querySelector(${q(LEAD)}); if (!plate) return null;
  const words = (e) => (e?.textContent ?? "").replace(/[\\s\\u00a0]+/g, " ").trim();
  const steps = [...plate.querySelectorAll("[data-demand-step]")];
  return { opened: words(plate.querySelector("[data-demand-opened]")) !== "",
    steps: steps.map((s) => ({ label: words(s.querySelector("[data-demand-step-label]")),
      quotes: [...s.querySelectorAll("[data-demand-quote]")].map(words),
      unchecked: words(s.querySelector("[data-demand-unchecked]")) })),
    keys: [...plate.querySelectorAll("[data-demand-key] li")].map(words),
    substitutes: [...plate.querySelectorAll("[data-demand-substitute]")].map((e) =>
      words(e.matches("[data-demand-quote], blockquote") ? e : e.querySelector("[data-demand-quote], blockquote") ?? e)) }; })()`;

const usesFoldScript = `(() => { const s = document.querySelector(${q(SECTION)}); const page = document.querySelector("article[data-aluminum]");
  const words = (e) => (e?.textContent ?? "").replace(/[\\s\\u00a0]+/g, " ").trim();
  const title = (d) => words(d.querySelector("summary .mt-fold-title") ?? d.querySelector("summary"));
  const inside = s ? [...s.querySelectorAll('details[data-fold="uses"]')] : [];
  const fold = inside[0] ?? null;
  const items = fold ? [...fold.querySelectorAll("li[data-record]")] : [];
  const heading = fold ? [...fold.querySelectorAll("h1, h2, h3, h4, h5, h6")].find((h) => words(h) === "Substitution runs both ways") ?? null : null;
  const quotes = fold ? [...fold.querySelectorAll("blockquote")].filter((b) => !heading || (heading.compareDocumentPosition(b) & 4) !== 0) : [];
  const notShown = s ? [...s.querySelectorAll('details[data-fold="demand-not-shown"]')] : [];
  const outside = [...page.querySelectorAll("details")].filter((d) => !s || !s.contains(d));
  return { inside: inside.length, title: fold ? title(fold) : "", ids: items.map((li) => li.dataset.record),
    itemsWithIds: items.filter((li) => words(li).includes(li.dataset.record)).length, text: words(fold),
    heading: !!heading, quotes: quotes.map(words), notShown: notShown.map((d) => ({ title: title(d), text: words(d) })),
    outsideUses: outside.filter((d) => d.dataset.fold === "uses" || title(d) === ${q(USES_TITLE)}).length,
    lowerFolds: outside.filter((d) => d.dataset.fold && !d.closest("#case")).map((d) => d.dataset.fold),
    notes: document.querySelectorAll("[data-demand-note], aside.al-demand").length,
    oldNote: document.body.textContent.includes("a separate stage") }; })()`;

const drawingsScript = `[...document.querySelectorAll(${q(`${SECTION} img[data-demand-drawing]`)})].map((i) => ({
  plate: i.closest("[data-demand-plate]")?.dataset.demandPlate ?? "", id: i.dataset.demandDrawing,
  loaded: i.complete && i.naturalWidth > 0, alt: i.getAttribute("alt") ?? "" }))`;

/** Every quote's box and source line, every withheld box, and each plate's opened words with its shown substitutes,
 * inside the section. */
const passagesScript = `(() => { const s = document.querySelector(${q(SECTION)}); if (!s) return null;
  const words = (e) => (e?.textContent ?? "").replace(/[\\s\\u00a0]+/g, " ").trim();
  const plate = (e) => e.closest("[data-demand-plate]")?.dataset.demandPlate ?? "";
  return { quotes: [...s.querySelectorAll("[data-demand-quote]")].map((e) => { const box = e.closest("[data-demand-passage]");
      return { plate: plate(e), state: box?.dataset.demandPassage ?? null, source: words(box?.querySelector("[data-demand-source]")) }; }),
    withheld: [...s.querySelectorAll('[data-demand-passage="withheld"]')].map((box) => ({ plate: plate(box), text: words(box) })),
    plates: [...s.querySelectorAll("article[data-demand-plate]")].map((p) => ({ plate: p.dataset.demandPlate,
      opened: words(p.querySelector("[data-demand-opened]")), substitutes: p.querySelectorAll("[data-demand-substitute]").length })) }; })()`;

const withheldScript = `(() => { const s = document.querySelector(${q(SECTION)}); if (!s) return null;
  const words = (e) => (e?.textContent ?? "").replace(/[\\s\\u00a0]+/g, " ").trim();
  const plates = [...s.querySelectorAll("article[data-demand-plate]")];
  const lead = s.querySelector(${q(LEAD)});
  const steps = lead ? [...lead.querySelectorAll("[data-demand-step]")] : [];
  return { sentences: plates.map((p) => words(p.querySelector("[data-demand-sentence]"))),
    backed: plates.filter((p) => p.querySelector("[data-demand-backing]")).map((p) => p.dataset.demandPlate),
    shares: s.querySelectorAll("[data-demand-share]").length,
    electrical: [...(s.querySelector('article[data-demand-plate="Electrical"]')?.querySelectorAll("[data-demand-unchecked]") ?? [])].map(words),
    steps: steps.map((st) => ({ quotes: st.querySelectorAll("[data-demand-quote]").length, unchecked: words(st.querySelector("[data-demand-unchecked]")) })) }; })()`;

const linkScript = `(() => { const line = document.querySelector("[data-aluminum-demand-link]");
  const panel = document.querySelector('#mt-metal-panel[data-metal="aluminum"]');
  const words = (e) => (e?.textContent ?? "").replace(/[\\s\\u00a0]+/g, " ").trim();
  const research = line?.closest("section[data-research]") ?? null;
  const fold = research ? [...research.querySelectorAll('details[data-part="uses"]')]
    .find((d) => words(d.querySelector("summary .mt-fold-title") ?? d.querySelector("summary")) === "Industrial uses") ?? null : null;
  const nextFold = line ? [...document.querySelectorAll("details")].find((d) => (line.compareDocumentPosition(d) & 4) !== 0) ?? null : null;
  const a = line?.querySelector("a") ?? null;
  return { panel: !!panel, entry: !!document.querySelector("[data-aluminum-entry]"), lines: document.querySelectorAll("[data-aluminum-demand-link]").length,
    tag: line?.tagName ?? null, inPanel: !!panel && !!line && panel.contains(line), inResearch: !!research,
    beforeUses: !!fold && nextFold === fold, words: words(line), href: a?.getAttribute("href") ?? null, linkWords: words(a) }; })()`;

/** The block's head where it lands: the section's top in the view, the page's scroll, the address. */
const whereScript = `({ top: document.querySelector(${q(SECTION)})?.getBoundingClientRect().top ?? null, scrollY,
  address: location.pathname + location.hash, mark: window.__alDemandMark ?? null })`;

// --- The run -------------------------------------------------------------------------------------------------------
const root = mkdtempSync(join(tmpdir(), "second-order-aluminum-demand-"));
const children = [];

try {
  const served = join(root, "served");
  mkdirSync(served);
  const base = RUN === "retained"
    ? await startServer({ python, repo, served, children, args: ["--aluminum-data", dataRoot] }, "retained")
    : await startServer({ python, repo, served, children }, "pdf-missing");
  const answer = await fetch(`${base}/api/metals/aluminum`);
  const reply = answer.status === 200 ? await answer.json() : null;
  if (reply === null) throw new Error(`GET /api/metals/aluminum answered ${answer.status}`);
  const shareIds = reply.page.uses.records;
  const withheldIds = Object.values(reply.records).filter((r) => r.state !== "available").map((r) => r.id);
  console.log(`NOTE  the reply: ${reply.view_version}, ${reply.verified.sources} of ${reply.verified.of} sources verified, `
    + `${withheldIds.length} records withheld`);
  const quoteOf = (id) => reply.records[id]?.quote ?? null;
  const demand = reply.page.demand;
  const drawingFor = new Map([[demand.lead.use, demand.lead.drawing], ...demand.plates.map((p) => [p.use, p.drawing]),
    [demand.other.use, demand.other.drawing]]);
  const sentences = [demand.lead.sentence, ...demand.plates.map((p) => p.sentence), demand.other.sentence].map(squash);
  const backedUses = [demand.lead, ...demand.plates].filter((p) => p.backs.length > 0).map((p) => p.use);

  const chrome = await startChrome({ profile: join(root, "chrome"), children });
  const { send, evaluate, waitFor, requests, errors } = chrome;
  await send("Page.enable"); await send("Runtime.enable"); await send("Network.enable"); await send("Log.enable");
  const load = async (path, wait) => {
    await send("Page.navigate", { url: "about:blank" });
    await waitFor(`location.href === "about:blank"`, 5000);
    await send("Page.navigate", { url: `${base}${path}` });
    return waitFor(`document.readyState === "complete" && (${wait})`, 30000);
  };
  /** Wait for the section, then for the scroll to stand still; where the block's head is then. */
  const landing = async () => {
    const pageReady = await waitFor(`document.readyState === "complete" && (${ready})`, 30000);
    const shown = pageReady && await waitFor(shownSection, 5000);
    let last = null;
    for (let i = 0, still = 0; i < 40 && still < 3; i++) {
      await sleep(150);
      const y = await evaluate("scrollY");
      still = y === last ? still + 1 : 0;
      last = y;
    }
    return { pageReady, shown, ...(await evaluate(whereScript)) };
  };
  const lands = (w) => w.shown && w.top !== null && w.top >= 0 && w.top <= 120 && w.scrollY > 0;
  const landedWhy = (w) => !w.pageReady ? "the page's header and figure were not shown"
    : !w.shown ? `section[data-demand] was not found (address ${w.address})`
      : `the block's top at ${Math.round(w.top)} px, scrollY ${w.scrollY}, address ${w.address}`;
  const capture = async (name) => {
    mkdirSync(shots, { recursive: true });
    const image = await send("Page.captureScreenshot", { format: "png" });
    writeFileSync(join(shots, `${name}.png`), Buffer.from(image.data, "base64"));
  };

  for (const [width, mobile, label] of [[1280, false, "desktop"], [375, true, "phone"]]) {
    tag = `[${RUN} ${width}] `;
    console.log(`\n--- ${RUN}, ${width} px ---`);
    await send("Emulation.setDeviceMetricsOverride", { width, height: mobile ? 812 : 900, deviceScaleFactor: mobile ? 2 : 1, mobile });
    const firstRequest = requests.length;
    const firstError = errors.length;
    const pageReady = await load("/metals/aluminum", ready);
    await waitFor(shownSection, 3000);
    await sleep(400);
    if (shots) await shoot(shots, `al-demand-${RUN}-${label}-closed`, chrome);
    const sidewaysClosed = await evaluate(noSideways);

    // 1. Placement and the plates.
    const place = await evaluate(placementScript);
    let ok1 = place.found && place.id === "demand" && place.afterCase && place.lowerAfter;
    let why1 = !place.found ? `section[data-demand] was not found; the page's figure is ${place.figure ? "present" : "absent"}, `
      + `its header ${place.head ? "present" : "absent"}${pageReady ? "" : " (the page did not finish loading)"}`
      : `id "${place.id}", after the case and not inside it ${place.afterCase}, before the lower folds ${place.lowerAfter}`;
    if (place.found) {
      const names = place.plates.map((p) => p.name);
      const leads = place.plates.filter((p) => p.lead).map((p) => p.name);
      ok1 = ok1 && same(names, USES) && same(leads, ["Transportation"]);
      why1 += `; plates ${JSON.stringify(names)}, data-demand-lead on ${JSON.stringify(leads)}`;
      if (ok1 && !mobile) {
        const rows = [place.plates.slice(1, 4), place.plates.slice(4, 7)];
        const flat = (row) => Math.max(...row.map((p) => p.top)) - Math.min(...row.map((p) => p.top)) <= 2;
        const across = (row) => row.every((p, i) => i === 0 || p.left > row[i - 1].left);
        ok1 = rows.every(flat) && rows.every(across) && rows[1][0].top > rows[0][0].top;
        why1 += `; the rows start at ${JSON.stringify(rows.map((row) => row.map((p) => [p.top, p.left])))} (top, left)`;
      }
    }
    check("1. section[data-demand]#demand follows the case (not inside it), before the lower folds; the plates are Transportation (the lead), Packaging, Building, Electrical, Consumer durables, Machinery, Other; at 1280 the six after the lead sit in rows of three",
      ok1, why1);

    const blockChecks = ["2. the closed lead plate", ...(RUN === "retained" ? ["3. the tiles and their shares",
      "4. every percentage in the section, closed and opened", "5. the opened lead plate", "6. the kept uses fold, inside the section"] : []),
    "12. each passage's state on this read", "7. the drawings"];
    const opening = { taps: [], folds: false, samples: [] };
    const inspected = { quotes: [], withheld: [], plates: [] };
    const geometry = `[...document.querySelectorAll("article[data-demand-plate]")].map(p =>
      [p.offsetTop, p.offsetLeft, p.offsetHeight, p.offsetWidth])`;
    const allSamples = async () => {
      const samples = [...opening.samples, await evaluate(sectionShown)];
      return { text: samples.map(x => x.text).join(" "), attributes: samples.flatMap(x => x.attributes) };
    };
    let sidewaysOpened = null;
    let closedShown = null;
    if (!ok1) {
      for (const name of blockChecks) skipped(name, "check 1 failed: there is no block to read");
    } else {
      // 2. The closed lead plate.
      const closed = await evaluate(closedLeadScript);
      const sideBySide = mobile ? closed.tileTop !== null && closed.tileTop >= closed.sentenceBottom - 1
        : closed.tileLeft !== null && closed.tileLeft >= closed.drawingRight - 1;
      check("2. closed, the lead shows the label, the drawing, one sentence with one tag, the backing line, then the tile (at 375 below the sentence, at 1280 beside the drawing); closed it holds no step label, quotation mark, quote or key line",
        squash(closed.label) === ILLUSTRATION && closed.inOrder && closed.sentences.length === 1 &&
        squash(closed.sentences[0]) === LEAD_SENTENCE && same(closed.tags, [AI_DRAFT]) &&
        squash(closed.backing).startsWith(LEAD_BACKING) && squash(closed.text).includes(LEAD_AFTER) && sideBySide &&
        closed.stepLabels === 0 && closed.keyLines === 0 && closed.quotes === 0 && closed.marks === 0,
        `label "${squash(closed.label)}", absent ${JSON.stringify(closed.absent)}, in order ${closed.inOrder}, sentences ` +
        `${JSON.stringify(closed.sentences.map(squash))}, tags ${JSON.stringify(closed.tags)}, backing "${squash(closed.backing)}", ` +
        `"${LEAD_AFTER}" shown ${squash(closed.text).includes(LEAD_AFTER)}, tile top ${closed.tileTop} / left ${closed.tileLeft} vs ` +
        `sentence bottom ${closed.sentenceBottom} / drawing right ${closed.drawingRight}, step labels ${closed.stepLabels}, ` +
        `key lines ${closed.keyLines}, quotes ${closed.quotes}, quotation marks ${closed.marks}`);

      // 3. The tiles (retained).
      if (RUN === "retained") {
        const tiles = await evaluate(tilesScript);
        const bad = tiles.flatMap((t, i) => {
          const found = [];
          const record = reply.records[shareIds[i]];
          const source = reply.sources.find((s) => s.id === record?.source);
          const rows = t.rows.map(([dt, dd]) => [squash(dt).toUpperCase(), squash(dd)]);
          const wanted = [["YEAR", "2025"], ["OUT OF", OUT_OF], ["SOURCE", `${source?.title}, ${record?.locator_text}`], ["KIND", KIND]];
          if (t.plate !== USES[i]) found.push(`in plate "${t.plate}"`);
          if (squash(t.share) !== SHARES[i]) found.push(`share "${squash(t.share)}"`);
          if (t.withheld !== null) found.push(`withheld "${squash(t.withheld)}"`);
          if (!squash(t.text).includes(TILE_HEAD)) found.push(`no head "${TILE_HEAD}"`);
          if (!same(rows, wanted)) found.push(`rows ${JSON.stringify(rows)}`);
          if (!squash(t.basis).includes(BASIS_NOTE)) found.push(`basis note "${squash(t.basis)}"`);
          return found.map((m) => `${USES[i]}: ${m}`);
        });
        check("3. every tile shows its share, 2025, Out of, Source, Kind and \"Basis not stated in the source\"; the shares read 36%, 24%, 13%, 9%, 8%, 8%, 2%, in order",
          tiles.length === 7 && bad.length === 0,
          `${tiles.length} tiles; ${JSON.stringify(bad.slice(0, 6))}; shares ${JSON.stringify(tiles.map((t) => squash(t.share)))}`);
      }

      // The section closed, before anything is opened: its text and attributes, for checks 4 and 10.
      closedShown = await evaluate(sectionShown);

      // Open every plate (a real tap on its opener; a tap that does not open it is a FAIL, never retried by script)
      // and both folds.
      for (const use of await evaluate(`[...document.querySelectorAll(${q(`${SECTION} article[data-demand-plate]`)})].map((e) => e.dataset.demandPlate)`)) {
        const plate = plateOf(use);
        const isOpen = `(() => { const o = document.querySelector(${q(`${plate} [data-demand-opened]`)});
          return !!o && o.textContent.trim() !== "" && o.getClientRects().length > 0; })()`;
        const before = await evaluate(geometry);
        const tapped = await tap(chrome, `${plate} [data-demand-opener]`);
        const opened = await waitFor(isOpen, 3000);
        opening.taps.push({ use, found: tapped.found, hit: tapped.hit, opened });
        opening.samples.push(await evaluate(sectionShown));
        const modal = await evaluate(`(() => {
          const dialog = document.querySelector("dialog[open]");
          if (!dialog || !dialog.closest(${q(plate)}) || !dialog.contains(document.activeElement)) return false;
          const r = dialog.getBoundingClientRect();
          return document.querySelectorAll("dialog[open]").length === 1 && r.top >= 0 && r.bottom <= innerHeight + 1 &&
            Math.abs((r.left+r.right)/2 - innerWidth/2) < 12 && dialog.scrollWidth <= dialog.clientWidth + 1 &&
            !!dialog.querySelector("[data-demand-opened]");
        })()`);
        check("Only " + use + " opens in a centered dialog without resizing the grid",
          modal && same(before, await evaluate(geometry)), "wrong modal, focus, size or grid shifted");
        check(use + " keeps the same qualification with the selected card", await evaluate(`(() => {
          const plate = document.querySelector(${q(plate)});
          const why = plate.querySelector(".dm-reason-line");
          return !!why && why.innerText === plate.querySelector("dialog .dm-reason-line")?.innerText;
        })()`), "missing status or qualification");
        const sample = await evaluate(passagesScript);
        inspected.quotes.push(...sample.quotes);
        inspected.withheld.push(...sample.withheld);
        inspected.plates.push(...sample.plates.filter(p => p.plate === use));
        if (use === "Transportation") {
          opening.lead = await evaluate(openedLeadScript);
          opening.withheld = await evaluate(withheldScript);
        }
        if (use === "Electrical") opening.withheld.electrical = (await evaluate(withheldScript)).electrical;
        if (modal) {
          if (use === "Transportation") {
            await send("Input.dispatchKeyEvent", { type: "keyDown", key: "Escape", code: "Escape", windowsVirtualKeyCode: 27 });
            await send("Input.dispatchKeyEvent", { type: "keyUp", key: "Escape", code: "Escape", windowsVirtualKeyCode: 27 });
          } else await tap(chrome, "dialog[open] .metal-dismiss");
          check(use + " closes back to its opener", await waitFor(`!document.querySelector("dialog[open]") &&
            document.activeElement === document.querySelector(${q(plate + " [data-demand-opener]")})`, 1500), "focus lost");
        }
      }
      await evaluate(`[...document.querySelectorAll(${q(`${SECTION} details`)})].forEach((d) => { d.open = true; }); true`);
      opening.folds = await waitFor(`(() => { const folds = [...document.querySelectorAll(${q(`${SECTION} details[data-fold]`)})];
        return folds.length >= 2 && folds.every((d) => d.textContent.length > (d.querySelector("summary")?.textContent.length ?? 0)); })()`, 3000);
      await sleep(300);
      const allOpen = opening.taps.length === 7 && opening.taps.every((t) => t.found && t.hit && t.opened) && opening.folds;
      const openWhy = `taps ${JSON.stringify(opening.taps.filter((t) => !(t.found && t.hit && t.opened)))}, both folds open ${opening.folds}`;

      if (RUN === "retained") {
        // 4. Every percentage in the section, closed (before anything was opened) and opened.
        const foreignIn = ({ text, attributes }) => [...new Set([...foreignPercents(text),
          ...attributes.filter((p) => foreignPercents([p.split(": ").pop()]).length > 0)])];
        const atClosed = percentsIn(closedShown);
        const atOpened = percentsIn(await allSamples());
        const [closedForeign, openedForeign] = [foreignIn(atClosed), foreignIn(atOpened)];
        check("4. closed (before anything is opened) and after opening each plate and both folds, every N% in the section's text and attributes is one of the seven printed shares, whole: none signed or approximate",
          closedForeign.length === 0 && SHARES.every((p) => atClosed.text.includes(p)) &&
          allOpen && openedForeign.length === 0 && atOpened.text.length >= 14 && SHARES.every((p) => atOpened.text.includes(p)),
          `closed: ${atClosed.text.length} percentages, foreign ${JSON.stringify(closedForeign)}, seen ${JSON.stringify([...new Set(atClosed.text)])}; ` +
          `opened (${openWhy}): ${atOpened.text.length} percentages, foreign ${JSON.stringify(openedForeign)}, seen ${JSON.stringify([...new Set(atOpened.text)])}`);

        // 5. The opened lead plate.
        const lead = opening.lead;
        const stepQuotes = demand.lead.steps.map((s) => s.passages.map(quoteOf));
        const labelsOk = lead.steps.length === 3 && lead.steps.every((s, i) =>
          new RegExp(`^${i + 1}\\s*·\\s*`).test(s.label) && s.label.replace(/^\d+\s*·\s*/, "") === STEP_LABELS[i]);
        const quotesOk = same(lead.steps.map((s) => s.quotes.map(bare)), stepQuotes) && stepQuotes.flat().length === 6;
        const keyOk = lead.keys.length === 3 && lead.keys.filter((k) => k.includes("General illustration")).length === 2 &&
          lead.keys.some((k) => k.includes("Not marked as aluminium"));
        const substitutesOk = same(lead.substitutes.map(bare), demand.lead.substitutes.map(quoteOf)) && lead.substitutes.length === 2;
        check("5. opened, the lead has three steps with the labels of spec 6.3 and six quotes in the records' words; its key has two \"General illustration\" lines and \"Not marked as aluminium\"; its substitutes are two quotes",
          lead.opened && labelsOk && quotesOk && keyOk && substitutesOk && lead.steps.every((s) => s.unchecked === ""),
          `opened ${lead.opened} (${openWhy}), step labels ${JSON.stringify(lead.steps.map((s) => s.label))}, quotes per step ` +
          `${JSON.stringify(lead.steps.map((s) => s.quotes.length))} (in the records' words ${quotesOk}), key ${JSON.stringify(lead.keys)}, ` +
          `substitutes ${JSON.stringify(lead.substitutes)}, unchecked ${JSON.stringify(lead.steps.map((s) => s.unchecked))}`);

        // 6. The kept uses fold, inside the section.
        const uses = await evaluate(usesFoldScript);
        const lowerIds = reply.page.lower.map((item) => item.id);
        const substitution = reply.page.uses.substitution.map(quoteOf);
        const notShownOk = uses.notShown.length === 1 && uses.notShown[0].title === NOT_SHOWN_TITLE &&
          demand.not_shown.every((line) => uses.notShown[0].text.includes(squash(line)));
        check("6. the section's uses fold holds seven bullets with their record ids, \"They add to 100.\" and \"Substitution runs both ways\" with two quotes; \"Not shown, and why\" is in the section too; no \"Uses and substitution\" fold outside the section, the lower folds are the page's other three, and the old note ([data-demand-note], \"a separate stage\") is gone",
          uses.inside === 1 && uses.title === USES_TITLE && same(uses.ids, shareIds) && uses.itemsWithIds === 7 &&
          uses.text.includes("They add to 100.") && uses.heading && same(uses.quotes.map(bare), substitution) && notShownOk &&
          uses.outsideUses === 0 && same(uses.lowerFolds, lowerIds) && uses.notes === 0 && !uses.oldNote,
          `uses folds in the section ${uses.inside} ("${uses.title}"), ids ${JSON.stringify(uses.ids)}, bullets with their id ` +
          `${uses.itemsWithIds}, "They add to 100." ${uses.text.includes("They add to 100.")}, heading ${uses.heading}, quotes ` +
          `${JSON.stringify(uses.quotes)}, not shown ${JSON.stringify(uses.notShown.map((d) => d.title))} (lines ${notShownOk}), ` +
          `uses folds outside ${uses.outsideUses}, lower folds ${JSON.stringify(uses.lowerFolds)}, notes ${uses.notes}, ` +
          `"a separate stage" in the page ${uses.oldNote}`);
      }

      // 12. Each passage's state on this read, every plate opened.
      const passages = inspected;
      const unverified = passages.quotes.filter((p) => p.state !== "shown" || !p.source.endsWith(` · ${VERIFIED}`));
      const claimed = passages.withheld.filter((p) => p.text.includes(VERIFIED));
      const quoted = USES.filter((use) => passages.quotes.some((p) => p.plate === use));
      // Withheld, Other's one passage is its share, which is withheld; every other plate keeps a quote.
      const mustQuote = RUN === "retained" ? USES : USES.filter((use) => use !== "Other");
      // The substitutes' closing line speaks of the sentences shown: it stands in a plate only beside a shown substitute
      // (retained: every plate that names one; withheld: none, every substitute being USGS's aluminium chapter's).
      const after = squash(demand.substitutes_after);
      const withLine = passages.plates.filter((p) => p.opened.includes(after)).map((p) => p.plate);
      const withShown = passages.plates.filter((p) => p.substitutes > 0).map((p) => p.plate);
      const naming = RUN === "retained" ? [demand.lead, ...demand.plates].filter((p) => p.substitutes.length > 0).map((p) => p.use) : [];
      check("12. opening each plate in turn, each quote stands in a shown box whose source line ends \"· verified on this read\", every plate holding one (withheld: but Other); no withheld box says \"verified on this read\"; the substitutes' closing line stands only beside a shown substitute",
        allOpen && passages.quotes.length > 0 && unverified.length === 0 && same(quoted, mustQuote) && claimed.length === 0 &&
        (RUN === "retained" ? passages.withheld.length === 0 : passages.withheld.length > 0) &&
        same(withLine, withShown) && same(withShown, naming),
        `${openWhy}; ${passages.quotes.length} quotes, plates quoted ${JSON.stringify(quoted)}, not stated verified ` +
        `${JSON.stringify(unverified.slice(0, 3))}; ${passages.withheld.length} withheld boxes, saying verified ${JSON.stringify(claimed.slice(0, 3))}; ` +
        `the substitutes' line in ${JSON.stringify(withLine)}, shown substitutes in ${JSON.stringify(withShown)}, expected ${JSON.stringify(naming)}`);

      // 7. The drawings: each scrolled into view, then loaded.
      await evaluate(`(async () => { for (const i of document.querySelectorAll(${q(`${SECTION} img[data-demand-drawing]`)})) {
        i.scrollIntoView({ block: "center" }); await new Promise((done) => setTimeout(done, 60)); } return true; })()`);
      await waitFor(`[...document.querySelectorAll(${q(`${SECTION} img[data-demand-drawing]`)})].every((i) => i.complete && i.naturalWidth > 0)`, 5000);
      const drawings = await evaluate(drawingsScript);
      const wrong = drawings.filter((d) => !d.loaded || !d.alt.startsWith("General illustration") || drawingFor.get(d.plate) !== d.id);
      check("7. every drawing loaded, is its plate's drawing, and its alt begins \"General illustration\"",
        drawings.length === 7 && same(drawings.map((d) => d.plate), USES) && wrong.length === 0,
        `${drawings.length} drawings in ${JSON.stringify(drawings.map((d) => d.plate))}; wrong ${JSON.stringify(wrong.map((d) => ({ ...d, alt: d.alt.slice(0, 50) })))}`);
      sidewaysOpened = await evaluate(noSideways);
      if (shots) await shoot(shots, `al-demand-${RUN}-${label}-opened`, chrome);
    }

    // 8. No sideways scroll, closed and opened (without the block, with the page's own folds open).
    if (sidewaysOpened === null) {
      await evaluate(`[...document.querySelectorAll("article[data-aluminum] details")].forEach((d) => { d.open = true; }); true`);
      await sleep(300);
      sidewaysOpened = await evaluate(noSideways);
    }
    const widths = await evaluate(`({ scroll: document.documentElement.scrollWidth, client: document.documentElement.clientWidth })`);
    check("8. no sideways scroll, closed and on opening each plate and fold", sidewaysClosed && sidewaysOpened,
      `closed ${sidewaysClosed}, opened ${sidewaysOpened}; now scrollWidth ${widths.scroll} vs clientWidth ${widths.client}`);

    // 10. The withheld world.
    if (RUN === "withheld") {
      const chapter = reply.sources.find((s) => s.id === "usgs-mcs2026-aluminum");
      const sharesWithheld = shareIds.every((id) => reply.records[id]?.state === "withheld");
      const header = await evaluate(`({ h1: document.querySelector("article[data-aluminum] h1")?.textContent ?? "",
        figure: !!document.querySelector("article[data-aluminum] .al-figure") })`);
      check("10. (withheld) the page loads: GET /api/metals/aluminum answers 200 with the USGS aluminium chapter missing and the seven shares withheld; the page's header and figure are shown",
        answer.status === 200 && chapter?.state === "missing" && sharesWithheld && header.h1.trim() !== "" && header.figure,
        `status ${answer.status}, the chapter ${chapter?.state}, shares withheld ${sharesWithheld}, header "${header.h1}", figure ${header.figure}`);
      if (!ok1) {
        check("10. (withheld) every tile shows its reason and no share, and no digit but its source's \"2026\"; no \\d+% in the section's text or attributes, closed (before anything is opened) or opened; every sentence stays; Electrical alone loses its backing line; lead step 3 unchecked, steps 1 and 2 quoted",
          false, "section[data-demand] was not found");
      } else {
        const allOpen = opening.taps.length === 7 && opening.taps.every((t) => t.found && t.hit && t.opened) && opening.folds;
        const tiles = await evaluate(tilesScript);
        const closedHits = anyPercentIn(closedShown);
        const openedHits = anyPercentIn(await allSamples());
        const w = opening.withheld;
        const tilesOk = tiles.length === 7 && tiles.every((t, i) => t.plate === USES[i] && t.share === null && t.withheld !== null &&
          squash(t.withheld).length > 10 && squash(t.withheld).includes(squash(reply.records[shareIds[i]]?.reason)));
        // No digit in a withheld tile but the "2026" its source's title and its reason name ("usgs-mcs2026-aluminum"):
        // a bare share number (36, without its %) fails too.
        const digits = tiles.flatMap((t, i) => {
          const record = reply.records[shareIds[i]];
          const title = reply.sources.find((s) => s.id === record?.source)?.title ?? null;
          let text = squash(t.text);
          for (const excused of [title, record?.reason].filter((x) => typeof x === "string" && x !== "").map(squash)) {
            text = text.split(excused).join(excused.replaceAll("2026", ""));
          }
          const hits = text.match(/.{0,24}\d.{0,8}/g) ?? [];
          return hits.length > 0 ? [`${t.plate}: ${JSON.stringify(hits.slice(0, 2))}`] : [];
        });
        const backedNow = backedUses.filter((use) => use !== "Electrical");
        const stepsOk = w.steps.length === 3 && w.steps[0].quotes === 2 && w.steps[1].quotes === 1 &&
          w.steps[0].unchecked === "" && w.steps[1].unchecked === "" && w.steps[2].unchecked === UNCHECKED_STEP;
        const noPercent = (hits) => hits.text.length === 0 && hits.attributes.length === 0;
        check("10. (withheld) every tile shows its reason and no share, and no digit but its source's \"2026\"; no \\d+% in the section's text or attributes, closed (before anything is opened) or opened; every sentence stays; Electrical alone loses its backing line; lead step 3 unchecked, steps 1 and 2 quoted",
          allOpen && tilesOk && digits.length === 0 && w.shares === 0 && noPercent(closedHits) && noPercent(openedHits) &&
          same(w.sentences, sentences) && same(w.backed, backedNow) && w.electrical.includes(UNCHECKED_PLATE) && stepsOk,
          `opened: ${allOpen ? "all" : `${JSON.stringify(opening.taps.filter((t) => !(t.found && t.hit && t.opened)))}, folds ${opening.folds}`}; ` +
          `tiles ${JSON.stringify(tiles.map((t) => [t.plate, t.share, squash(t.withheld).slice(0, 40)]))}, digits in tiles ${JSON.stringify(digits)}, ` +
          `shares shown ${w.shares}, percent closed: in text ${JSON.stringify(closedHits.text.slice(0, 3))}, in attributes ` +
          `${JSON.stringify(closedHits.attributes.slice(0, 3))}; opened: in text ${JSON.stringify(openedHits.text.slice(0, 3))}, in attributes ` +
          `${JSON.stringify(openedHits.attributes.slice(0, 3))}; sentences kept ${same(w.sentences, sentences)}, backing lines on ` +
          `${JSON.stringify(w.backed)}, Electrical says ${JSON.stringify(w.electrical)}, steps ${JSON.stringify(w.steps)}`);
      }
    }

    // 11. The link from Metals › By metal › Aluminum, tapped; then the address loaded directly.
    await load("/metals#by-metal:aluminum", `!!document.querySelector("[data-aluminum-entry]")`);
    await sleep(300);
    const link = await evaluate(linkScript);
    const lineOk = link.lines === 1 && link.tag === "P" && link.inPanel && link.inResearch && link.beforeUses &&
      link.words === LINK_LINE && link.href === LINK_HREF && link.linkWords === LINK_WORDS;
    check("11. on Metals › By metal › Aluminum the link line stands in the research section before \"Industrial uses\", in the words of spec 6, its link to /metals/aluminum#demand",
      lineOk, link.lines === 0 ? `the link line [data-aluminum-demand-link] was not found (the aluminum panel is ${link.panel
        ? "shown" : "absent"}, its entry line ${link.entry ? "present" : "absent"})` : JSON.stringify(link));
    if (link.lines === 0) {
      check("11. tapped, the address becomes /metals/aluminum#demand without a page load, and the block's head lands 0 to 120 px below the view's top, the page scrolled",
        false, "there is no link line to tap");
    } else {
      await evaluate(`window.__alDemandMark = "tapped"; true`);
      const tapped = await tap(chrome, "[data-aluminum-demand-link] a");
      const moved = await waitFor(`location.pathname + location.hash === ${q(LINK_HREF)}`, 5000);
      const at = await landing();
      if (shots) await capture(`al-demand-${RUN}-${label}-link`);
      check("11. tapped, the address becomes /metals/aluminum#demand without a page load, and the block's head lands 0 to 120 px below the view's top, the page scrolled",
        tapped.found && tapped.hit && moved && at.mark === "tapped" && lands(at),
        `tap ${JSON.stringify(tapped)}, address ${at.address}, page kept (no load) ${at.mark === "tapped"}; ${landedWhy(at)}`);
    }
    await send("Page.navigate", { url: "about:blank" });
    await waitFor(`location.href === "about:blank"`, 5000);
    await send("Page.navigate", { url: `${base}${LINK_HREF}` });
    const direct = await landing();
    check("11. loading /metals/aluminum#demand directly lands the same way", lands(direct), landedWhy(direct));

    // 9. Requests and errors, over everything this width did.
    const sent = requests.slice(firstRequest);
    const away = sent.filter((r) => r.method !== "GET" || (!r.url.startsWith(`${base}/`) && !/^(data|blob|about):/.test(r.url)));
    const errs = errors.slice(firstError);
    check("9. only local GET requests, and no page or console error", sent.length > 0 && away.length === 0 && errs.length === 0,
      `${sent.length} requests, other: ${JSON.stringify(away.slice(0, 5))}; errors ${JSON.stringify(errs.slice(0, 3))}`);
  }
  chrome.close();
} catch (error) {
  results.push(false);
  console.log(`FAIL  ${tag}the check did not complete: ${error?.stack ?? error}`);
} finally {
  for (const child of children) child.kill();
  await sleep(400);
  try { rmSync(root, { recursive: true, force: true }); } catch { /* Windows may hold a file briefly */ }
  const failed = results.filter((ok) => !ok).length;
  console.log(`\n${RUN}: ${results.length - failed} passed, ${failed} failed, ${skips} skipped`);
  if (shots) console.log(`screenshots: ${shots}`);
  process.exitCode = failed ? 1 : 0;
}
