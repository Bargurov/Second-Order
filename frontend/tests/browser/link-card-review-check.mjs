// Browser check of the link-card review page on UNCTAD's Hormuz report (/link-cards/unctad-hormuz-2026-03-10), inside
// the site's own navigation, against tests/link_card_browser_server.py serving copies of the two committed UNCTAD
// cards from a new, empty folder, beside a SYNTHETIC report whose one card's path rests on text alone, with SYNTHETIC
// accounts (the owner "admin", a second administrator "admin-b", a third "admin-c" shown as "admin (TEST, opening
// check)", the user "reader-a") and an owner file naming "admin"
// under the synthetic public name "Synthetic Reviewer". Every decision below is a SYNTHETIC test value saved to that
// folder only, never the owner's. The numbers:
// 1. signed out, the address serves the sign-in build and the API answers 401;
// 2. the owner at 1280x900: one card at a time, read as one page; the AI-draft mark and the label right above the claim;
//    the mechanism: for fertilizer Natural gas → Ammonia → Urea drawn in one row (each name in the card's own words),
//    then every path step as the card words it, steps 1 and 2 opening their IEA passages in place and steps 3 and 4
//    linking to their evidence rows; the key evidence read from the card's fields: the 67% with its caption (the card's
//    label and 2024), what it is a share of (16 million tonnes) and its scope, then the 1/3 with no period stated and no
//    tonnage, no number inside either bar, never combined, and a note that their wholes differ; for helium the computed
//    about 33% with its two parts drawn above the bar, no question mark, a note that the bar is the share alone, and
//    "What remains uncertain" right after it with the strait question and the step it leaves open; each Source opens its
//    source in place (both USGS rows for helium, each with its locator) and Close returns to the button; what would
//    weaken it is in view, the details start closed and still hold every field (reasoning, exposures, figures with
//    denominators, locators, the other open questions), and a link to an item in a closed part opens it; the tabs
//    switch by click and by the arrow keys; on the new, empty ledger each tab and the review say No decision yet;
// 3. phones, before any decision, read only (another administrator), with an account name long enough to put Sign out
//    on a line of its own, and as the owner: at 375x667 and 375x812, inside the site's navigation, the AI-draft mark,
//    the label and the claim, and then the chain's three names or the 33% with the caption that says what it is, are all
//    on the first screen (at 812 the helium bar too); helium, with no drawn flow, shows its evidence before its mechanism
//    on a phone; no sideways scrolling, no text under 12 px, no control under 44 px; each step's evidence link keeps the
//    space measured at 1280 between Evidence, its figure and ↓, as spaces of text under one underline (as a 44 px flex
//    box it once ran them together, as "EVIDENCE67%↓"; a flex gap would break the underline); the helium source opens
//    and closes at 375; History (after the reading layer on a phone) and Read only jump to their places; 390 px fits too;
// 4. the form offers only what the label allows (no verified on a hypothesis); a rejection cannot be sent without a
//    reason; evidence checked is saved, keeps the label and shows in the history;
// 5. a rejection with its reason, then a later decision: the rejection stays in the history, superseded;
// 6. a stale revision: a reason typed, the card's next version published, Save gives 409, nothing is written, the typed
//    reason and the message stay; the reload shows revision 2 and the earlier decision on an earlier revision; before
//    saving again the tab and the history say No decision on revision 2 and the history keeps the earlier decision with
//    its revision number; saving again binds revision 2 and the tab then shows it; revision 2 has another SHA-256, so
//    the fertilizer chain shows its steps as worded, not the drawing made for revision 1; and a SYNTHETIC revision 3
//    whose steps keep the names but deny the link shows those steps, never the drawing;
// 7. another administrator reads the page but cannot save (403): the header says Read only, the review column says why
//    and shows no form; with no owner file the column says so in one line and keeps the setup behind "How to enable
//    reviews"; a user is served the client build (403 on the API); a POST without the account binding is 428;
// 8. the SYNTHETIC text-only card: its key passage is the card's summary, attributed and never quoted, with its exact
//    locator and a Source button; no chart; the step left open is read under what remains uncertain; at 375x812 the
//    passage is on the first screen;
// 9. the export of this session's history is complete (rejections and superseded decisions included), names only the
//    public reviewer and is the same bytes twice; with the ledger's head then removed, the history cannot be verified,
//    and each tab and the history say Decision history unavailable, never No decision yet;
// 10. the committed tree and data/ are unchanged, only local requests are made, and no page error occurs.
//
//   cd frontend; npm run build; node tests/browser/link-card-review-check.mjs   (SECOND_ORDER_SCREENSHOTS=<folder>)
import { spawn, spawnSync } from "node:child_process";
import { existsSync, mkdirSync, mkdtempSync, readFileSync, readdirSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { chromePath, freePort, same, sleep, startChrome, tree } from "./metals-kit.mjs";

const repo = resolve(dirname(fileURLToPath(import.meta.url)), "../../..");
const python = process.env.SECOND_ORDER_PYTHON ?? "python";
if (!chromePath) throw new Error("Chrome was not found; set SECOND_ORDER_CHROME to its executable.");
if (!existsSync(join(repo, "frontend/dist/index.html"))) throw new Error("Build the client first: npm run build");

const ANCHOR = "unctad-hormuz-2026-03-10";
const PAGE = `/link-cards/${ANCHOR}`;
const API = `/api/link-cards/${ANCHOR}`;
const TEXT_ANCHOR = "test-text-report-2026-03-10";
const TEXT_PAGE = `/link-cards/${TEXT_ANCHOR}`;
const FERTILIZER = "hormuz-nitrogen-fertilizer";
const HELIUM = "hormuz-helium";
const UREA = "hormuz-nitrogen-urea-share-gulf-seaborne-2024";
const THIRD = "hormuz-nitrogen-global-seaborne-share-via-hormuz";
const QATAR = "hormuz-helium-qatar-share-2025";
const PAGE_SENTENCE = "Each card is the assistant's draft of one possible link from the report to a product, labelled "
  + "affected or may be affected. A card is not evidence that the disruption caused anything and is not a forecast. "
  + "Your decision is recorded in the review ledger, never in the card.";
const PASSWORDS = { admin: "synthetic-admin-pass", "admin-b": "synthetic-admin-b-pass", "admin-c": "synthetic-admin-c-pass",
  "reader-a": "synthetic-reader-a" };
// SYNTHETIC test values, not the owner's decisions.
const CHECKED = "Synthetic test: each cited figure and passage read at its locator.";
const REASON = "Synthetic test: the strait step rests on a share of all fertilizer trade, not this region's loadings.";
const LATER = "Synthetic test: checked again after the rejection.";
const HELD = "Synthetic test: typed before the card's next version was published.";
const shots = process.env.SECOND_ORDER_SCREENSHOTS ?? null;

const root = mkdtempSync(join(tmpdir(), "second-order-link-card-review-check-"));
const served = join(root, "served");
const decisions = join(served, "records", ANCHOR, "decisions");
const cardFile = (id) => JSON.parse(readFileSync(join(repo, "content", "link-cards", ANCHOR, id, "v1.json"), "utf8"));
const fertilizerCard = cardFile(FERTILIZER);
const heliumCard = cardFile(HELIUM);
const figureOf = (card, id) => card.figures.find((item) => item.id === id);
const children = [];
const results = [];
const check = (name, ok, detail = "") => {
  results.push(!!ok);
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}${detail && !ok ? `  (${detail})` : ""}`);
};
const q = JSON.stringify;
const recordFiles = () => (existsSync(decisions) ? readdirSync(decisions).sort() : []);
const record = (number) => JSON.parse(readFileSync(join(decisions, `${String(number).padStart(6, "0")}.json`), "utf8"));
const helper = (...args) => {
  const run = spawnSync(python, [join(repo, "tests/link_card_browser_server.py"), ...args, "--root", served],
    { cwd: repo, encoding: "utf8" });
  if (run.status !== 0) throw new Error(`link_card_browser_server.py ${args[0]} failed: ${run.stderr}`);
};

try {
  const committedBefore = tree(join(repo, "content", "link-cards"));
  const dataBefore = existsSync(join(repo, "data", "link-cards"));
  mkdirSync(served);
  const port = await freePort();
  const base = `http://127.0.0.1:${port}`;
  children.push(spawn(python, [join(repo, "tests/link_card_browser_server.py"), "serve", "--root", served, "--port",
    String(port)], { cwd: repo, stdio: ["ignore", "inherit", "inherit"] }));
  let signedOut = null;
  for (let i = 0; i < 300 && signedOut === null; i++) {
    try { const reply = await fetch(`${base}${API}`); signedOut = reply.status; } catch { /* starting */ }
    if (signedOut === null) await sleep(200);
  }
  if (signedOut === null) throw new Error("The review server did not start.");
  check("1. signed out, the API answers 401", signedOut === 401, String(signedOut));

  const signIn = async (username) => {
    const login = await fetch(`${base}/api/session/login`, { method: "POST",
      body: JSON.stringify({ username, password: PASSWORDS[username] }),
      headers: { Origin: base, "Content-Type": "application/json", "X-Second-Order-Session": "1" } });
    const cookie = (login.headers.get("set-cookie") ?? "").split(";")[0];
    return { cookie, id: (await login.json()).user?.user_id };
  };
  const owner = await signIn("admin");
  if (!owner.cookie || !owner.id) throw new Error("The synthetic owner could not sign in.");
  const second = await signIn("admin-b");
  const long = await signIn("admin-c"); // shown as "admin (TEST, opening check)": Sign out takes a line of its own
  const view = async (cookie = owner.cookie, api = API) => (await fetch(`${base}${api}`, { headers: { Cookie: cookie } })).json();
  const post = async (cookie, account, cardId, body) => fetch(`${base}${API}/cards/${cardId}/decisions`, {
    method: "POST", body: JSON.stringify(body), headers: { Cookie: cookie, Origin: base, "Content-Type": "application/json",
      "X-Second-Order-Link-Card-Review": "1", ...(account ? { "X-Second-Order-Account": account } : {}) } });

  const { send, evaluate, waitFor, press, type, on, requests, errors, close } =
    await startChrome({ profile: join(root, "chrome"), children });
  on(({ method }) => {
    if (method === "Page.javascriptDialogOpening") send("Page.handleJavaScriptDialog", { accept: true }).catch(() => undefined);
  });
  await send("Page.enable"); await send("Runtime.enable"); await send("Network.enable"); await send("Log.enable");
  await send("Emulation.setFocusEmulationEnabled", { enabled: true });
  let viewport = { width: 1280, height: 900 };
  const size = (width, height) => {
    viewport = { width, height };
    return send("Emulation.setDeviceMetricsOverride", { width, height, deviceScaleFactor: width < 700 ? 2 : 1,
      mobile: width < 700 });
  };
  const desktop = () => size(1280, 900);
  await desktop();
  const ready = `!!document.querySelector('article[data-page="link-cards"] [data-card]')`;
  const load = async (path = PAGE, wait = ready) => {
    await send("Page.navigate", { url: "about:blank" });
    await waitFor(`location.href === "about:blank"`, 5000);
    await send("Page.navigate", { url: `${base}${path}` });
    const done = await waitFor(`document.readyState === "complete" && (${wait})`, 30000);
    await evaluate(`document.fonts.ready.then(() => true)`);
    return done;
  };
  const shot = async (name) => {
    if (!shots) return;
    mkdirSync(shots, { recursive: true });
    await sleep(400);
    const image = await send("Page.captureScreenshot", { format: "png" });
    writeFileSync(join(shots, `${name}.png`), Buffer.from(image.data, "base64"));
  };
  /** The whole page, in segments (a single capture of a tall page can hang). */
  const fullShot = async (name) => {
    if (!shots) return;
    mkdirSync(shots, { recursive: true });
    await sleep(400);
    const total = await evaluate(`Math.ceil(document.documentElement.scrollHeight)`);
    const step = viewport.width < 700 ? 1200 : 2400;
    for (let y = 0, part = 1; y < total; y += step, part++) {
      const image = await send("Page.captureScreenshot", { format: "png", captureBeyondViewport: true,
        clip: { x: 0, y, width: viewport.width, height: Math.min(step, total - y), scale: 1 } });
      writeFileSync(join(shots, `${name}-${part}.png`), Buffer.from(image.data, "base64"));
    }
  };
  const text = (selector) => evaluate(`document.querySelector(${q(selector)})?.textContent.replace(/\\s+/g, " ").trim() ?? null`);
  const count = (selector) => evaluate(`document.querySelectorAll(${q(selector)}).length`);
  const click = (selector) => evaluate(`(() => { const e = document.querySelector(${q(selector)}); if (!e) return false;
    e.click(); return true; })()`);
  const scrollTo = (selector, block = "start") => evaluate(`(() => { const e = document.querySelector(${q(selector)});
    if (!e) return false; e.scrollIntoView({ block: ${q(block)} }); return true; })()`);
  /** An element's box in page coordinates (top and bottom from the top of the page), or null. */
  const box = (selector) => evaluate(`(() => { const e = document.querySelector(${q(selector)}); if (!e) return null;
    const r = e.getBoundingClientRect(); return { top: Math.round(r.top + scrollY), bottom: Math.round(r.bottom + scrollY),
    left: Math.round(r.left), right: Math.round(r.right), width: r.width }; })()`);
  const focusReason = async () => { await evaluate(`document.querySelector('form[data-form="decision"] textarea').focus()`); };
  const reasonValue = () => evaluate(`document.querySelector('form[data-form="decision"] textarea').value`);
  const saveEnabled = () => evaluate(`!document.querySelector('form[data-form="decision"] button[type="submit"]').disabled`);
  const options = () => evaluate(`[...document.querySelectorAll('form[data-form="decision"] input[type="radio"]')].map((e) => e.value)`);
  const historyStates = () => evaluate(`[...document.querySelectorAll('[data-history] li[data-decision]')]
    .map((e) => [e.dataset.decision, e.dataset.state])`);
  const tabTo = (id) => click(`[data-tab=${q(id)}]`);
  const tabStatus = (id) => text(`[data-tab=${q(id)}] [data-tab-status]`);
  const waitRecords = (n) => waitFor(`true`, 10).then(async () => {
    for (let i = 0; i < 100 && recordFiles().length < n; i++) await sleep(100);
    return recordFiles().length;
  });
  const setCookie = (cookie) => send("Network.setCookie", { name: cookie.slice(0, cookie.indexOf("=")),
    value: cookie.slice(cookie.indexOf("=") + 1), url: base });
  /** Opens one evidence item's source in place, reads it, scrolls to its Close button and closes it. */
  const sourceRoundTrip = async (name, shotName) => {
    const toggle = `[data-source-toggle=${q(name)}]`;
    const panel = `[data-source-panel=${q(name)}]`;
    await scrollTo(toggle, "center");
    const closedFirst = await evaluate(`document.querySelector(${q(panel)}).hidden
      && document.querySelector(${q(toggle)}).getAttribute("aria-expanded") === "false"`);
    await click(toggle);
    const opened = await evaluate(`(() => { const p = document.querySelector(${q(panel)}), b = document.querySelector(${q(toggle)});
      const above = { bottom: Math.max(...[...p.parentElement.children].filter((e) => e !== p
        && e.compareDocumentPosition(p) & Node.DOCUMENT_POSITION_FOLLOWING).map((e) => e.getBoundingClientRect().bottom)) };
      return { hidden: p.hidden, expanded: b.getAttribute("aria-expanded"), rows: p.querySelectorAll("[data-source-row]").length,
        text: p.textContent.replace(/\\s+/g, " "), gap: Math.round(p.getBoundingClientRect().top - above.bottom),
        links: [...p.querySelectorAll("a[data-source-link]")].map((a) => [a.target, a.rel.includes("noopener"), a.href]) }; })()`);
    if (shotName) { await scrollTo(toggle, "start"); await shot(shotName); }
    await scrollTo(`[data-source-close=${q(name)}]`, "end");
    await click(`[data-source-close=${q(name)}]`);
    await sleep(150);
    const closed = await evaluate(`(() => { const p = document.querySelector(${q(panel)}), b = document.querySelector(${q(toggle)});
      const r = b.getBoundingClientRect(); return { hidden: p.hidden, expanded: b.getAttribute("aria-expanded"),
      focused: document.activeElement === b, inView: r.top > -1 && r.bottom < innerHeight + 1 }; })()`);
    return { closedFirst, opened, closed };
  };
  /** Text under 12 px and controls under 44 px tall on the page (inline links in running text excepted). */
  const smallText = () => evaluate(`[...document.querySelectorAll('article[data-page="link-cards"] *')].filter((e) =>
    e.getClientRects().length && [...e.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim())
    && parseFloat(getComputedStyle(e).fontSize) < 12).map((e) => e.tagName + "." + e.className).slice(0, 3)`);
  const CONTROLS = 'article[data-page="link-cards"] :is(button, summary, [role="tab"], a.lc-readonly, a.lc-jump, '
    + 'a.lc-step-ref, a.lc-step-open, .lc-choice)';
  const slots = () => evaluate(`[...document.querySelectorAll("[data-card] [data-slot]")].map((e) => e.dataset.slot)`);
  const facts = (id) => evaluate(`[...document.querySelectorAll('[data-key-share=${q(id)}] [data-share-facts] dt')]
    .map((e) => [e.textContent, e.nextElementSibling.textContent])`);
  const smallControls = () => evaluate(`[...document.querySelectorAll(${q(CONTROLS)})].filter((e) => { const r = e.getBoundingClientRect();
    return r.width > 0 && r.height < 43.5; }).map((e) => e.tagName + "." + e.className + ":" + Math.round(
    e.getBoundingClientRect().height)).slice(0, 3)`);
  const overflow = () => evaluate(`document.documentElement.scrollWidth - document.documentElement.clientWidth`);
  /**
   * Each step link's measured space (CSS px) from the end of "Evidence" to its figure and from the figure to ↓, and the
   * width of each space laid out as text there. A flex gap is a space with no text in it: the link's underline breaks
   * there, where on a desktop it runs through the space.
   */
  const stepLinkGaps = () => evaluate(`[...document.querySelectorAll("[data-step-row]")].map((a) => {
    const label = a.querySelector(".lc-src-k").getBoundingClientRect();
    const rectsOf = (node, start, end) => {
      const range = document.createRange();
      range.setStart(node, start);
      range.setEnd(node, end);
      return [...range.getClientRects()];
    };
    const parts = [];
    const spaces = [];
    const walker = document.createTreeWalker(a, NodeFilter.SHOW_TEXT);
    for (let n = walker.nextNode(); n; n = walker.nextNode()) {
      if (n.parentElement.classList.contains("lc-src-k")) continue;
      const text = n.textContent;
      const at = text.length - text.trimStart().length;
      const end = text.trimEnd().length;
      if (at > 0) spaces.push(rectsOf(n, 0, at).reduce((sum, r) => sum + r.width, 0));
      if (end <= at) continue;
      if (end < text.length) spaces.push(rectsOf(n, end, text.length).reduce((sum, r) => sum + r.width, 0));
      const rects = rectsOf(n, at, end);
      parts.push({ left: rects[0].left, right: rects[rects.length - 1].right });
    }
    const px = (value) => Math.round(value * 100) / 100;
    return { row: a.dataset.stepRow, label: px(parts[0].left - label.right),
      arrow: parts.length === 2 ? px(parts[1].left - parts[0].right) : null,
      spaces: spaces.filter((width) => width > 0).map(px) };
  })`);

  // 1. Signed out: the address serves the sign-in build, not the review page.
  await load(PAGE, `!!document.querySelector("form, [data-shell], main, #root > *")`);
  await sleep(800);
  check("1. signed out, the page address serves no review page",
    await count('article[data-page="link-cards"]') === 0 && await evaluate(`!document.body.innerText.includes(${q(PAGE_SENTENCE)})`));

  // 2. The owner, one card at a time, inside the site's navigation.
  await setCookie(owner.cookie);
  check("2. the owner's page loads inside the site's navigation", await load()
    && (await text(".topbar .site-nav") ?? "").includes("Events") && await count(".topbar") === 1);
  check("2. the header: the short title and the report it reads", await text("#lc-title") === "Hormuz: two possible links"
    && (await text("[data-report] a") ?? "").includes("Strait of Hormuz Disruptions"));
  check("2. the page sentence, verbatim", await text('[data-sentence="page"]') === PAGE_SENTENCE);
  check("2. two tabs, one card shown", same(await evaluate(`[...document.querySelectorAll("[data-tab]")].map((e) => e.dataset.tab)`),
    [FERTILIZER, HELIUM]) && await count("[data-card]") === 1 && await count(`[data-card=${q(FERTILIZER)}]`) === 1);
  check("2. the new, empty ledger: each tab and the history say No decision yet",
    same([await tabStatus(FERTILIZER), await tabStatus(HELIUM)], ["No decision yet", "No decision yet"])
    && await text("[data-history-note]") === "No decision yet");
  const ai = await box("[data-ai-draft]");
  const claim = await box(".lc-claim");
  check("2. the AI-draft mark and the label sit right above the claim, as written",
    ai !== null && claim !== null && ai.bottom <= claim.top && claim.top - ai.bottom < 16
    && await text("[data-ai-draft]") === "AI draft" && await text("[data-label]") === "May be affected: a hypothesis"
    && await text(".lc-claim") === fertilizerCard.claim);
  const keyOrder = await evaluate(`[...document.querySelectorAll("[data-key-chain], [data-key-share], [data-key-passage]")]
    .map((e) => e.dataset.keyShare ?? (e.hasAttribute("data-key-chain") ? "chain" : e.dataset.keyPassage))`);
  check("2. fertilizer: the chain of path steps 1 and 2 first, then the 67%, then the 1/3",
    same(keyOrder, ["chain", UREA, THIRD]), q(keyOrder));
  check("2. the chain is drawn as Natural gas → Ammonia → Urea, the three names in one row",
    same(await evaluate(`[...document.querySelectorAll("[data-chain-name]")].map((e) => e.dataset.chainName)`),
      ["Natural gas", "Ammonia", "Urea"]) && await evaluate(`new Set([...document.querySelectorAll("[data-chain-name]")]
      .map((e) => Math.round(e.getBoundingClientRect().top))).size === 1`));
  check("2. the reading order: hypothesis, mechanism, key evidence, what remains uncertain, what would weaken it, details",
    same(await slots(), ["hypothesis", "mechanism", "evidence", "uncertain", "weaken", "full"]), q(await slots()));
  check("2. the mechanism lists every path step as the card words it; steps 3 and 4 link to the 67% and the 1/3 rows",
    same(await evaluate(`[...document.querySelectorAll("[data-step] .lc-step-text")].map((e) => e.textContent)`),
      fertilizerCard.path.map((step) => step.step))
    && same(await evaluate(`[...document.querySelectorAll("[data-step-row]")].map((e) => [e.closest("[data-step]").dataset.step,
      e.dataset.stepRow])`), [[fertilizerCard.path[2].id, UREA], [fertilizerCard.path[3].id, THIRD]])
    && await count('[data-source-toggle="hormuz-nitrogen-step-through-the-strait"]') === 1);
  const desktopGaps = await stepLinkGaps();
  const desktopSpace = desktopGaps[0]?.label ?? 0;
  /**
   * A space, not run together: at least 2 px and within half a pixel of the desktop's (one 13 px space), on each side of
   * the figure, and each laid out as a space of text, so the link keeps one underline.
   */
  const spaced = (one) => [one.label, one.arrow].every((gap) => gap >= 2 && Math.abs(gap - desktopSpace) <= 0.5)
    && one.spaces.length === 2 && one.spaces.every((width) => Math.abs(width - desktopSpace) <= 0.5);
  check("2. each step link reads Evidence, its figure and ↓ apart: a measured space of text after the label and before ↓",
    desktopGaps.length === 2 && desktopSpace >= 2 && desktopGaps.every(spaced), q(desktopGaps));
  const urea = figureOf(fertilizerCard, UREA);
  check("2. the 67%: its caption is the card's label and 2024, a share of the 16 million tonnes, with its scope",
    await text(`[data-key-share=${q(UREA)}] [data-key-value]`) === "67%"
    && await text(`[data-key-share=${q(UREA)}] [data-caption]`) === `${urea.label} in 2024`
    && same(await facts(UREA), [["Share of", "Fertilizer transported by sea from the Persian Gulf region in 2024 · "
      + "16 million tonnes"], ["Scope", urea.scope]]), q(await facts(UREA)));
  check("2. the 1/3: a share of a whole whose tonnage the report does not give, no period stated, no note or question in its row",
    await text(`[data-key-share=${q(THIRD)}] [data-key-value]`) === "1/3"
    && await text(`[data-key-share=${q(THIRD)}] [data-caption]`) === figureOf(fertilizerCard, THIRD).label
    && await count(`[data-key-share=${q(THIRD)}] :is([data-bar-note], [data-key-question], [data-parts])`) === 0
    && same(await facts(THIRD), [["Share of", "Global seaborne trade in fertilizers, whose absolute tonnage the report does "
      + "not give"], ["Period", "Not stated by the source"], ["Scope", figureOf(fertilizerCard, THIRD).scope]])
    && await evaluate(`document.querySelector('[data-bar=${q(THIRD)}] [data-whole-given]').dataset.wholeGiven === "false"`),
    q(await facts(THIRD)));
  check("2. no number inside a bar", await evaluate(`[...document.querySelectorAll("[data-bar]")]
    .every((e) => e.textContent.trim() === "")`));
  const bars = await evaluate(`[...document.querySelectorAll("[data-bar-fill]")].map((e) =>
    Math.round(e.getBoundingClientRect().width / e.parentElement.getBoundingClientRect().width * 1000) / 10)`);
  check("2. each bar's length is its own share: 67% and one third", same(bars.map(Math.round), [67, 33]), q(bars));
  check("2. the two shares are never combined: a note says their wholes differ, and no product of them is shown",
    await text("[data-two-wholes]") === "Two different wholes. Each figure is a share of the whole named under it. The "
      + "wholes differ, so the 67% and the 1/3 are never added, multiplied or read as one share." && !(await evaluate(`/\\b(?:22|44|127)\\b/.test(document.querySelector(
      '[data-slot="evidence"]').textContent)`)));
  await shot("desktop-1-fertilizer-first-screen");
  const ureaSource = await sourceRoundTrip(UREA, "desktop-2-fertilizer-67-source-open");
  check("2. the 67%'s Source opens in place: UNCTAD's page 7 with its exact locator, checked, a link in a new tab",
    ureaSource.closedFirst && !ureaSource.opened.hidden && ureaSource.opened.expanded === "true"
    && ureaSource.opened.rows === 1 && ureaSource.opened.text.includes(urea.source.locator)
    && ureaSource.opened.text.includes("Checked at the locator on 2026-12-06") && ureaSource.opened.gap >= 0
    && ureaSource.opened.gap < 24 && same(ureaSource.opened.links, [["_blank", true, urea.source.url]]), q(ureaSource));
  check("2. Close returns to the card: the panel shuts and the focus is back on its Source button, in view",
    ureaSource.closed.hidden && ureaSource.closed.expanded === "false" && ureaSource.closed.focused
    && ureaSource.closed.inView, q(ureaSource.closed));
  for (const [at, step] of fertilizerCard.path.slice(0, 2).entries()) {
    const stepSource = await sourceRoundTrip(step.id, at === 0 ? "desktop-2-fertilizer-step-1-source-open" : undefined);
    const item = fertilizerCard.passages[at];
    check(`2. step ${at + 1}'s Source opens its IEA passage in place, as the card's summary with its locator`,
      stepSource.opened.rows === 1 && stepSource.opened.text.includes(item.states)
      && stepSource.opened.text.includes(item.source.locator) && stepSource.opened.gap >= 0 && stepSource.opened.gap < 24
      && stepSource.closed.hidden && stepSource.closed.focused, q(stepSource));
  }
  check("2. what would weaken it is in view, and the details start closed and hold every other field",
    await count("details.lc-more") === 4 && await count("details.lc-more[open]") === 0
    && await text("[data-falsifier]") === fertilizerCard.falsifier
    && await evaluate(`!document.querySelector("[data-falsifier]").closest("details")`)
    && await count('ol[aria-label="Conditional reasoning"] li') === 4);
  const figureText = (id) => text(`[data-figure=${q(id)}]`);
  check("2. the urea share names its denominator, the 16 million tonnes", (await figureText(UREA) ?? "")
    .includes("16 million tonnes"), await figureText(UREA));
  check("2. the one-third share's denominator is left blank", (await figureText(THIRD) ?? "").includes("left blank"));
  check("2. CF Industries' locator and source check are shown", (await figureText("hormuz-nitrogen-cf-granular-urea-net-sales-2025")
    ?? "").includes("p. 49, Granular Urea Segment, Net sales row, 2025") && (await figureText(
    "hormuz-nitrogen-cf-granular-urea-net-sales-2025") ?? "").includes("checked at the locator on 2026-12-06"));
  check("2. three exposures with roles and empty company figure; two open questions read with the card, one in the details",
    await count("[data-exposure]") === 3 && (await text('[data-exposure="hormuz-nitrogen-company-cf-industries"]') ?? "")
      .includes("Empty: no figure in a source measures this exposure")
    && same(await evaluate(`[...document.querySelectorAll("[data-key-question]")].map((e) => e.dataset.keyQuestion)`),
      ["hormuz-nitrogen-question-global-tonnage", "hormuz-nitrogen-question-gulf-loading"])
    && same(await evaluate(`[...document.querySelectorAll("[data-question]")].map((e) => e.dataset.question)`),
      ["hormuz-nitrogen-question-cf-exposure"])
    && await text('[data-key-question="hormuz-nitrogen-question-gulf-loading"] .lc-q-about')
      === "About the 67% with its whole and path step 4.");
  await click('[data-more="exposures"] summary');
  await click(`[data-exposure="hormuz-nitrogen-sector-import-dependent-farmers"] a[href$=${q(`--${UREA}`)}]`);
  check("2. a link to an item in a closed part opens that part and shows the item",
    await waitFor(`document.querySelector('[data-more="figures"]').open`, 3000)
    && await waitFor(`(() => { const r = document.getElementById(${q(`${FERTILIZER}--${UREA}`)}).getBoundingClientRect();
      return r.top > -1 && r.top < innerHeight; })()`, 3000));
  await shot("desktop-2-fertilizer-linked-figure");
  await load();
  await fullShot("desktop-1-fertilizer-full");
  await tabTo(HELIUM);
  await waitFor(`!!document.querySelector('[data-card=${q(HELIUM)}]')`, 5000);
  check("2. a click on the helium tab shows the helium card only", await count("[data-card]") === 1
    && (await text('[data-step="hormuz-helium-step-through-the-strait"]') ?? "").includes("Open · no evidence"));
  const qatar = figureOf(heliumCard, QATAR);
  check("2. helium leads with the computed share: about 33%, captioned with its label and period, the estimate said once",
    await count("[data-key-chain]") === 0 && await count("[data-key-share]") === 1
    && await text(`[data-key-share=${q(QATAR)}] [data-key-value]`) === "about 33%"
    && qatar.label === "Qatar's share of world helium production, estimated" && qatar.period === "2025 (estimated)"
    && await text(`[data-key-share=${q(QATAR)}] [data-caption]`) === "Qatar's share of world helium production, 2025 (estimated)");
  const bar = await box(`[data-bar=${q(QATAR)}]`);
  const fill = await box(`[data-bar=${q(QATAR)}] [data-bar-fill]`);
  check("2. one composition bar whose length is Qatar's share alone, its two parts named above it, and no question mark",
    bar !== null && fill !== null && Math.abs(fill.width / bar.width - 0.33) < 0.005
    && await count("[data-question-mark]") === 0
    && await text(`[data-key-share=${q(QATAR)}] [data-parts]`) === "Qatar 63 million cubic meters World total (rounded) "
      + "190 million cubic meters"
    && await text(`[data-key-share=${q(QATAR)}] [data-bar-note]`) === `The bar's length shows only ${qatar.label}.`,
    q({ bar, fill }));
  const strait = "[data-key-question=\"hormuz-helium-question-strait-share\"]";
  const [ask, explained] = [heliumCard.open_questions[0].question.split("? ")[0] + "?",
    heliumCard.open_questions[0].question.split("? ").slice(1).join("? ")];
  check("2. what remains uncertain follows the production share: the strait share is unknown, step 3 left open",
    same(await slots(), ["hypothesis", "mechanism", "evidence", "uncertain", "weaken", "full"])
    && await text(`${strait} .lc-q-ask`) === ask && ask === "What share of Qatar's helium shipments passes through the "
      + "Strait of Hormuz?" && await text(`${strait} .lc-q-more`) === explained
    && await text(`${strait} .lc-q-about`) === "Path step 3 has no evidence yet. About the 33% with the figures it is "
      + "computed from." && await evaluate(`!document.querySelector(${q(strait)}).closest("details")`));
  await shot("desktop-3-helium-first-screen");
  const heliumSource = await sourceRoundTrip(QATAR, "desktop-3-helium-source-open");
  const rows = ["hormuz-helium-qatar-production-2025", "hormuz-helium-world-production-2025"].map((id) => figureOf(heliumCard, id));
  check("2. the helium Source holds both USGS rows, each with its locator, and how the 33% is computed",
    heliumSource.opened.rows === 2 && rows.every((row) => heliumSource.opened.text.includes(row.source.locator))
    && heliumSource.opened.text.includes(qatar.calculation.note) && heliumSource.closed.hidden
    && heliumSource.closed.focused, q(heliumSource));
  await load(`${PAGE}?card=${HELIUM}`);
  await fullShot("desktop-3-helium-full");
  await evaluate(`document.querySelector('[data-tab=${q(HELIUM)}]').focus()`);
  await press("ArrowLeft");
  check("2. the arrow keys move between the tabs", await waitFor(`!!document.querySelector('[data-card=${q(FERTILIZER)}]')`, 5000)
    && await evaluate(`document.activeElement?.dataset.tab === ${q(FERTILIZER)}`));
  await press("ArrowRight");
  await waitFor(`!!document.querySelector('[data-card=${q(HELIUM)}]')`, 5000);

  // 3. Phones, read only (as on a server without an owner file) and as the owner.
  const firstScreen = [];
  for (const [who, cookie] of [["read only", second.cookie], ["long account name", long.cookie], ["owner", owner.cookie]]) {
    await setCookie(cookie);
    for (const height of [812, 667]) {
      await size(375, height);
      for (const id of [FERTILIZER, HELIUM]) {
        const name = id === FERTILIZER ? "fertilizer" : "helium";
        const loaded = await load(`${PAGE}?card=${id}`);
        const nav = await box(".topbar");
        const marks = await box(".lc-marks");
        const words = await box(".lc-claim");
        const bottoms = id === FERTILIZER
          ? await evaluate(`[...document.querySelectorAll("[data-chain-name]")].map((e) =>
              Math.round(e.getBoundingClientRect().bottom + scrollY))`)
          : [(await box("[data-key-value]"))?.bottom, (await box("[data-caption]"))?.bottom];
        const barBox = id === HELIUM ? await box(`[data-bar=${q(QATAR)}]`) : null;
        firstScreen.push({ who, height, card: name, nav: nav?.bottom, marks: marks?.bottom, claim: words?.bottom,
          [id === FERTILIZER ? "names" : "value_caption"]: bottoms, ...(barBox ? { bar: barBox.bottom } : {}) });
        const order = await slots();
        const phoneOrder = id === FERTILIZER ? order[1] === "mechanism" : same(order.slice(1, 4), ["evidence", "uncertain", "mechanism"]);
        const meaning = !phoneOrder ? false : id === FERTILIZER ? bottoms.length === 3
          : (await text("[data-caption]") ?? "").startsWith("Qatar's share of world helium production");
        const ok = loaded && await overflow() <= 0 && marks !== null && marks.top > nav.bottom && marks.bottom <= height
          && words.bottom <= height && meaning && bottoms.every((bottom) => bottom !== undefined && bottom <= height)
          && (height === 667 || barBox === null || barBox.bottom <= height);
        check(`3. ${who}, 375x${height}, ${name}: the hypothesis marks and claim, then ${id === FERTILIZER
          ? "Natural gas → Ammonia → Urea" : "about 33% with its caption"}, before any scrolling`, ok,
          q(firstScreen[firstScreen.length - 1]));
        if (height === 812) {
          const tiny = await smallText();
          const short = await smallControls();
          check(`3. ${who}, 375, ${name}: no text under 12 px, no control under 44 px`,
            tiny.length === 0 && short.length === 0, q([tiny, short]));
        }
        const gaps = await stepLinkGaps();
        check(`3. ${who}, 375x${height}, ${name}: each step's evidence link shows Evidence, its figure and ↓ apart, `
          + `the same space of text as on a desktop (${desktopSpace} px), under one underline`,
          gaps.length === (id === FERTILIZER ? 2 : 1) && gaps.every(spaced), q(gaps));
        if (who !== "owner") await shot(`phone-375x${height}-${name}${who === "long account name" ? "-long-name" : ""}`);
        if (who === "read only" && height === 812) await fullShot(`phone-375-${name}-full`);
      }
    }
  }
  console.log(`      first screens (page px): ${q(firstScreen)}`);
  const navOf = (who) => firstScreen.find((one) => one.who === who && one.height === 667)?.nav ?? 0;
  check("3. the long account name puts Sign out on a line of its own, so the site's navigation ends lower",
    navOf("long account name") > navOf("read only"), `${navOf("long account name")} vs ${navOf("read only")}`);
  await setCookie(long.cookie);
  await size(375, 667);
  await load(`${PAGE}?card=${FERTILIZER}`);
  const longChain = await sourceRoundTrip(fertilizerCard.path[0].id);
  check("3. long account name, 375x667: the fertilizer drawing stays, and step 1's Source opens in place and closes back",
    await count("[data-chain-name]") === 3 && longChain.opened.rows === 1 && !longChain.opened.hidden
    && longChain.closed.hidden && longChain.closed.focused && longChain.closed.inView, q(longChain));
  await load(`${PAGE}?card=${HELIUM}`);
  const longHelium = await sourceRoundTrip(QATAR);
  check("3. long account name, 375x667: the helium Source opens both rows in place and closes back",
    longHelium.opened.rows === 2 && longHelium.closed.hidden && longHelium.closed.focused && longHelium.closed.inView,
    q(longHelium));
  await setCookie(second.cookie);
  await size(375, 812);
  await load(`${PAGE}?card=${HELIUM}`);
  const phoneSource = await sourceRoundTrip(QATAR, "phone-375x812-helium-source-open");
  await shot("phone-375x812-helium-source-closed");
  check("3. 375: the helium Source opens in place with both rows, and Close brings the focus back to the button in view",
    phoneSource.opened.rows === 2 && rows.every((row) => phoneSource.opened.text.includes(row.source.locator))
    && phoneSource.closed.hidden && phoneSource.closed.focused && phoneSource.closed.inView && await overflow() <= 0,
    q(phoneSource));
  await evaluate(`scrollTo(0, 0)`);
  await click('[data-byline="after"] [data-history-link]');
  check("3. 375: History, after the reading layer, jumps to the decision history", await waitFor(`(() => { const r = document.getElementById(
    ${q(`history-${HELIUM}`)}).getBoundingClientRect(); return r.top > -1 && r.top < innerHeight; })()`, 3000));
  await evaluate(`scrollTo(0, 0)`);
  await click('[data-owner="read-only"]');
  check("3. 375: Read only jumps to the review, where the reason is given", await waitFor(`(() => { const r =
    document.getElementById(${q(`review-${HELIUM}`)}).getBoundingClientRect(); return r.top > -1 && r.top < innerHeight; })()`,
    3000) && (await text(`#review-${HELIUM} [data-blocked]`) ?? "").includes("Only the owner"));
  await shot("phone-375x812-read-only-review");
  await size(390, 844);
  check("3. 390 px: loads with no sideways scrolling, tabs fit", await load() && await overflow() <= 0
    && await evaluate(`[...document.querySelectorAll("[data-tab]")].every((e) => { const r = e.getBoundingClientRect();
      return r.left >= 0 && r.right <= document.documentElement.clientWidth + 0.5; })`));
  await setCookie(owner.cookie);
  await desktop();
  await load(`${PAGE}?card=${HELIUM}`);

  // 4. Only what the label allows; evidence checked saved on helium.
  check("4. a hypothesis offers evidence checked and rejected, never verified",
    same(await options(), ["evidence_checked", "rejected"]) && await count('[data-note="hypothesis"]') === 1);
  await click('form[data-form="decision"] input[value="rejected"]');
  check("4. a rejection without a reason cannot be sent", !(await saveEnabled())
    && (await text("[data-problem]")) === "A rejection needs a reason.");
  await click('form[data-form="decision"] input[value="evidence_checked"]');
  await focusReason();
  await type(CHECKED);
  check("4. evidence checked with a note can be sent", await saveEnabled());
  const heliumBefore = readFileSync(join(served, "link-cards", ANCHOR, HELIUM, "v1.json"), "utf8");
  await click('form[data-form="decision"] button[type="submit"]');
  check("4. evidence checked is saved", await waitFor(`document.querySelector('[data-history] li[data-decision]') !== null`, 10000)
    && await waitRecords(1) === 1 && record(1).decision === "evidence_checked" && record(1).label === "may_be_affected"
    && record(1).card.id === HELIUM && record(1).reviewer.public_name === "Synthetic Reviewer");
  check("4. the card file keeps its label", readFileSync(join(served, "link-cards", ANCHOR, HELIUM, "v1.json"), "utf8")
    === heliumBefore && (await view()).cards[1].label === "may_be_affected");
  check("4. the history shows it as current", same(await historyStates(), [["evidence_checked", "current"]]));

  // 5. A rejection with its reason, then a later decision: the rejection stays, superseded.
  await tabTo(FERTILIZER);
  await waitFor(`!!document.querySelector('[data-card=${q(FERTILIZER)}]')`, 5000);
  await click('form[data-form="decision"] input[value="rejected"]');
  await focusReason();
  await type(REASON);
  await click('form[data-form="decision"] button[type="submit"]');
  check("5. the rejection is saved with its reason", await waitRecords(2) === 2 && record(2).decision === "rejected"
    && record(2).reason === REASON);
  await waitFor(`document.querySelectorAll('[data-history] li[data-decision]').length === 1`, 10000);
  await click('form[data-form="decision"] input[value="evidence_checked"]');
  await focusReason();
  await type(LATER);
  await click('form[data-form="decision"] button[type="submit"]');
  check("5. a later decision supersedes it", await waitRecords(3) === 3 && record(3).supersedes === record(2).decision_id);
  await waitFor(`document.querySelectorAll('[data-history] li[data-decision]').length === 2`, 10000);
  check("5. the rejection stays in the history, superseded", same(await historyStates(),
    [["rejected", "superseded"], ["evidence_checked", "current"]])
    && (await text('[data-history] li[data-decision="rejected"]') ?? "").includes(REASON));
  await scrollTo("[data-history]");
  await shot("desktop-4-history-with-rejection");

  // 6. A stale revision: 409, nothing written, the typed reason kept; then revision 2.
  await click('form[data-form="decision"] input[value="rejected"]');
  await focusReason();
  await type(HELD);
  helper("publish-next", "--card", FERTILIZER);
  await click('form[data-form="decision"] button[type="submit"]');
  check("6. the stale save shows the 409 message", await waitFor(`(document.querySelector('form[data-form="decision"] [role="status"]')
    ?.textContent ?? "").includes("revision 2 is current")`, 10000));
  check("6. nothing was written", recordFiles().length === 3);
  check("6. the typed reason is kept", await reasonValue() === HELD);
  check("6. the reload shows revision 2, the earlier decision on an earlier revision",
    await waitFor(`(document.querySelector('[data-card] [data-revision]')?.textContent ?? "").includes("Revision 2 of 2")`, 10000)
    && same(await historyStates(), [["rejected", "superseded"], ["evidence_checked", "earlier_revision"]]));
  check("6. before saving again, the tab says No decision on revision 2, not the decision on revision 1",
    await tabStatus(FERTILIZER) === "No decision on revision 2" && await tabStatus(HELIUM) === "Evidence checked");
  check("6. the history says so and keeps the earlier decision with its revision number",
    await text("[data-history-note]") === "No decision on revision 2"
    && await text('[data-history] li[data-state="earlier_revision"] .lc-record-state') === "On revision 1, not the current revision"
    && (await text('[data-history] li[data-state="earlier_revision"] .lc-record-meta') ?? "").startsWith("Revision 1,"));
  await scrollTo(".lc-tabs");
  await shot("desktop-5-tab-before-saving-again");
  await scrollTo('form[data-form="decision"]');
  await shot("desktop-5-stale-revision-409");
  await click('form[data-form="decision"] button[type="submit"]');
  check("6. saving again binds revision 2", await waitRecords(4) === 4 && record(4).card.version === 2
    && record(4).reason === HELD && record(4).supersedes === record(3).decision_id);
  check("6. then the tab shows the decision on revision 2", await waitFor(`document.querySelector(
    '[data-tab=${q(FERTILIZER)}] [data-tab-status]')?.textContent === "Rejected"`, 10000)
    && await text("[data-history-note]") === "Rejected");
  const stepTexts = () => evaluate(`[...document.querySelectorAll("[data-step] .lc-step-text")].slice(0, 2).map((e) => e.textContent)`);
  const DRAWN_FOR = "279f75f6fa7d2b6a5262016c1b70a60b55f90fc9ca28c78a479d713750ed9e80";
  check("6. revision 2 has another SHA-256, so the chain shows its steps as worded, not the drawing made for revision 1",
    await count("[data-chain-name]") === 0 && await count("[data-chain-drawn]") === 0
    && same(await stepTexts(), fertilizerCard.path.slice(0, 2).map((step) => step.step))
    && (await view()).cards[0].binding.card_sha256 !== DRAWN_FOR);
  helper("publish-next", "--card", FERTILIZER, "--deny-chain");
  await load(`${PAGE}?card=${FERTILIZER}`);
  const denied = await stepTexts();
  const keeps = (text, names) => names.every((name) => text.toLowerCase().includes(name.toLowerCase()));
  check("6. SYNTHETIC: revision 3 keeps the names but its steps deny the link; it shows those steps, never the drawing",
    await count("[data-chain-name]") === 0 && denied.length === 2 && denied[0].startsWith("Natural gas is not")
    && denied[1].startsWith("Ammonia is not") && keeps(denied[0], ["Natural gas", "Ammonia"])
    && keeps(denied[1], ["Ammonia", "Urea"]) && (await view()).cards[0].binding.card_version === 3, q(denied));
  await scrollTo('[data-slot="mechanism"]');
  await shot("desktop-6-denied-chain-revision-3");

  // 7. Nobody else saves.
  const unbound = await post(owner.cookie, null, HELIUM, { ...(await view()).cards[1].binding, decision: "rejected",
    reason: "Synthetic." });
  check("7. a POST without the account binding is 428", unbound.status === 428);
  const secondView = await view(second.cookie);
  const refused = await post(second.cookie, second.id, HELIUM, { ...secondView.cards[1].binding, decision: "rejected",
    reason: "Synthetic." });
  check("7. another administrator is refused (403)", refused.status === 403 && secondView.owner.can_save === false);
  const reader = await signIn("reader-a");
  check("7. a user gets 403 from the API", (await fetch(`${base}${API}`, { headers: { Cookie: reader.cookie } })).status === 403
    && (await post(reader.cookie, reader.id, HELIUM, { decision: "rejected" })).status === 403);
  check("7. nothing was written by them", recordFiles().length === 4);
  await setCookie(second.cookie);
  await load();
  check("7. the second administrator's page says Read only in the header and why in the review column, with no form",
    (await text('[data-owner="read-only"]') ?? "") === "Read only ↓"
    && await evaluate(`document.querySelector('[data-owner="read-only"]').getAttribute("href") === "#review-${FERTILIZER}"`)
    && (await text(".lc-review [data-blocked]") ?? "") === "Read only. Only the owner named in the owner file can save a "
      + "decision; this account can read the cards." && await count('form[data-form="decision"]') === 0
    && await count("[data-enable]") === 0);
  await shot("desktop-6-other-admin-read-only");
  const ownerFile = join(served, "records", "owner.json");
  const ownerBytes = readFileSync(ownerFile);
  rmSync(ownerFile);
  await setCookie(owner.cookie);
  await load();
  const noOwner = { line: await text(".lc-review [data-blocked]"), forms: await count('form[data-form="decision"]'),
    closed: await evaluate(`!document.querySelector("[data-enable]")?.open`) };
  await click("[data-enable] summary");
  noOwner.setup = await text("[data-enable] .lc-enable-body");
  // The card's decision state is said once in the review column (here, after the decisions above, on an earlier revision).
  noOwner.state = await text(".lc-review [data-history-note]");
  noOwner.once = await evaluate(`(() => { const said = document.querySelector(".lc-review [data-history-note]").textContent;
    return [...document.querySelectorAll(".lc-review *")].filter((e) => e.children.length === 0
      && e.textContent === said).length; })()`);
  await scrollTo(".lc-review");
  await shot("desktop-7-no-owner-setup-open");
  writeFileSync(ownerFile, ownerBytes);
  check("7. with no owner file: Read only in one line, no form, the setup closed behind How to enable reviews",
    noOwner.line === "Read only. No owner is set for link-card reviews, so no decision can be saved." && noOwner.forms === 0
    && noOwner.closed && (noOwner.setup ?? "").includes("Write owner.json in the review records folder")
    && (noOwner.setup ?? "").includes('{"user_id": "...", "public_name": "..."}') && noOwner.once === 1
    && noOwner.state === await tabStatus(FERTILIZER), q(noOwner));
  check("7. the owner file is back and the owner can save again", await load()
    && await count('form[data-form="decision"]') === 1 && recordFiles().length === 4);
  await setCookie(second.cookie);
  await setCookie(reader.cookie);
  await load(PAGE, `document.readyState === "complete"`);
  await sleep(1000);
  check("7. a user is not served the review page", await count('article[data-page="link-cards"]') === 0);

  // 8. A SYNTHETIC card whose path rests on text alone lays out from its fields.
  await setCookie(owner.cookie);
  await desktop();
  const synthetic = (await view(owner.cookie, `/api/link-cards/${TEXT_ANCHOR}`)).cards[0].card;
  const passage = synthetic.passages[0];
  check("8. the text-only card loads", await load(TEXT_PAGE));
  const states = await evaluate(`(() => { const e = document.querySelector("[data-key-passage] [data-states]");
    return e && { text: e.textContent, tag: e.tagName, quoted: !!e.closest("q, blockquote")
      || /^["\\u201c\\u2018']/.test(e.textContent) }; })()`);
  check("8. its key passage is the card's own summary, attributed, never set in quotation marks",
    states !== null && states.text === passage.states && states.tag === "P" && !states.quoted
    && (await text("[data-key-passage] [data-attribution]") ?? "").startsWith(passage.source.publisher)
    && await count('[data-slot="evidence"] :is(q, blockquote)') === 0, q(states));
  check("8. with its exact locator; no chart, and a line says so; the step left open is read under what remains uncertain",
    (await text("[data-key-passage] [data-key-locator] dd") ?? "") === passage.source.locator
    && await count("[data-bar]") === 0 && await count("[data-no-chart]") === 1
    && await text('[data-key-question="card-test-question-route"] .lc-q-about') === "Path step 2 has no evidence yet."
    && same(await slots(), ["hypothesis", "mechanism", "evidence", "uncertain", "weaken", "full"]));
  const textSource = await sourceRoundTrip(passage.id);
  check("8. its Source opens in place and closes back to the button", textSource.opened.rows === 1
    && textSource.opened.text.includes(passage.source.locator) && textSource.closed.hidden && textSource.closed.focused);
  await evaluate(`scrollTo(0, 0)`);
  await shot("text-only-1280");
  await size(375, 812);
  await load(TEXT_PAGE);
  const passageBox = await box("[data-key-passage] [data-states]");
  check("8. 375x812: the key passage is on the first screen, with no sideways scrolling",
    passageBox !== null && passageBox.bottom <= 812 && await overflow() <= 0, q(passageBox));
  await shot("text-only-375x812");
  await desktop();

  // 9. The export of this session's history.
  const first = join(root, "export-1.json");
  const again = join(root, "export-2.json");
  helper("export", "--out", first);
  helper("export", "--out", again);
  const exported = JSON.parse(readFileSync(first, "utf8"));
  check("9. the export holds every decision, the rejection and the superseded ones included",
    exported.decision_count === 4 && same(exported.decisions.map((d) => [d.card.id, d.card.version, d.decision]),
      [[HELIUM, 1, "evidence_checked"], [FERTILIZER, 1, "rejected"], [FERTILIZER, 1, "evidence_checked"],
        [FERTILIZER, 2, "rejected"]]) && exported.decisions[1].superseded_by === exported.decisions[2].decision_id);
  const exportText = readFileSync(first, "utf8");
  check("9. it names the public reviewer and no account", exportText.includes("Synthetic Reviewer")
    && !exportText.includes(owner.id) && !exportText.includes("user_id") && !exportText.includes("username"));
  check("9. the same history gives the same bytes", readFileSync(first).equals(readFileSync(again)));
  if (shots) writeFileSync(join(shots, "export-example.json"), readFileSync(first));

  // 9. Then a ledger that cannot be verified (the head removed from this session's folder): unavailable, not empty.
  rmSync(join(served, "records", ANCHOR, "head.json"));
  check("9. a ledger without its head loads as one that cannot be verified", await load()
    && await count('[data-history-state="invalid"]') === 1);
  check("9. each tab and the history say Decision history unavailable, never No decision yet",
    same([await tabStatus(FERTILIZER), await tabStatus(HELIUM)],
      ["Decision history unavailable", "Decision history unavailable"])
    && await text("[data-history-note]") === "Decision history unavailable"
    && await count("[data-history] li[data-decision]") === 0 && await count('form[data-form="decision"]') === 0
    && await text(".lc-review [data-blocked]") === "The saved decisions cannot be verified, so nothing can be saved.");
  await shot("desktop-9-history-unavailable");

  // 10. Nothing else changed.
  check("10. the committed cards are unchanged", same(tree(join(repo, "content", "link-cards")), committedBefore));
  check("10. data/link-cards is untouched", existsSync(join(repo, "data", "link-cards")) === dataBefore);
  const foreign = requests.filter((r) => !r.url.startsWith(base) && !r.url.startsWith("about:") && !r.url.startsWith("data:"));
  check("10. only local requests", foreign.length === 0, q(foreign.slice(0, 3)));
  // The deliberate refusals (401 signed out, 403 for others, 409 stale) and the top bar's own Dossier index read, which
  // answers 503 because this server has no prepared Dossiers; anything else is a page error.
  const pageErrors = errors.filter((e) => !/status of 40[139]/.test(e.text)
    && !(e.url.endsWith("/api/dossiers") && /status of 503/.test(e.text)));
  check("10. no page error", pageErrors.length === 0, q(pageErrors.slice(0, 3)));
  close();
} catch (error) {
  check(`the check ran to its end: ${error.message}`, false);
} finally {
  for (const child of children) child.kill();
  await sleep(500);
  try { rmSync(root, { recursive: true, force: true }); } catch { /* Chrome may hold its profile briefly */ }
}
const failed = results.filter((ok) => !ok).length;
console.log(`\n${results.length - failed} passed, ${failed} failed`);
process.exit(failed ? 1 : 0);
