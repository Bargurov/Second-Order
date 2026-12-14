// Browser check of the manual fuels event, step 1
// (docs/superpowers/specs/2026-11-19-fuels-manual-event-tracking-design.md (private; not in the public repository)),
// in one headless Chrome at 1280 and 390 px
// against tests/review_browser_server.py --home-world synthetic --fuels synthetic --fuels-weekly synthetic
// --manual-events synthetic --accounts synthetic: the Events home's SYNTHETIC world with the SYNTHETIC event of
// tests/manual_event_fakes.py (write_home_event with its weekly cites and its WTO background report), signed in as the
// SYNTHETIC administrator. Its numbered steps are the owner's acceptance items and the plan's Review Focus: 1 the feed's
// one event row and no member rows, 2 each report's own checkbox, Analyze, Open report, Follow and credit, and an "Also
// reported by" link, 3 Source and Topic (Review Focus 3), 4 the way back from Analyze on the feed, 5 the event page (the
// four blocks, no crack figure, the triage note, the measurements), 6 the way back from Analyze on the event page, 7
// Analyze reached later from another route, 8 Fuels at version 2 from the row and from the page, 9 the version 1 path
// (Review Focus 5) and the bar kept in view on arrival at #prices and #weekly, 10 unknown values on Fuels, 11 the phone
// at 390 px (no sideways scroll, 44 px targets, the way back, the bar in view on arrival); a second server with the Desk's clock on 2 Dec 2026 gives 12 the event under Older events and its way back,
// and 13 a stale return note (Review Focus 4: the event removed after Analyze was opened on one of its reports); 14
// requests and errors. Every page is checked for sideways scroll at both widths. Only local GET requests are made,
// apart from signing in. SECOND_ORDER_MANUAL_EVENT_SCREENS=<folder> also saves viewport screenshots at 1280x900 and
// 390x844 (20 of them, fuels-bar-* as Fuels lands from the event), each under a watchdog; they are not a check.
//
//   cd frontend; npm run build; npm run test:browser:manual-event
import { spawn } from "node:child_process";
import { existsSync, mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { checkEventCase } from "./event-case-checks.mjs";
import { pageReaders } from "./manual-event-kit.mjs";
import { freePort, leaks, sleep, startChrome } from "./metals-kit.mjs";

const repo = resolve(dirname(fileURLToPath(import.meta.url)), "../../..");
const python = process.env.SECOND_ORDER_PYTHON ?? "python";
const screens = process.env.SECOND_ORDER_MANUAL_EVENT_SCREENS ? resolve(process.env.SECOND_ORDER_MANUAL_EVENT_SCREENS)
  : undefined;
if (!existsSync(join(repo, "frontend/dist/index.html"))) throw new Error("Build the client first: npm run build");

// The world's event and reports (tests/manual_event_fakes.py), by title.
const EVENT = "synthetic-home-event";
const ROW = `event:${EVENT}`;
const TITLE = "SYNTHETIC: refinery runs and a shift to middle distillates";
const RUNS = "Synthetic refinery runs stay high at coastal plants";  // Core, 10 Nov, in the window; VOA repeats it.
const SHARE = "Synthetic distillate share of refinery output grew";  // Core, 28 Oct, before the window.
const BACKGROUND = "Synthetic background on diesel markets";  // Background, EIA, 2 Nov.
const WTO_NOTE = "SYNTHETIC WTO note on trade in refined products";  // Background: the WTO's one report in the event.
// The publishers' names, as the Source menu's values hold them.
const VOA = "Voice of America";
const WTO = "World Trade Organization";
const EIA = "U.S. Energy Information Administration";
const FED = "Board of Governors of the Federal Reserve System";
const PASSWORD = "synthetic-admin-pass";  // tests/account_fakes.py: a test value.
const LATER_CLOCK = "2026-12-02T12:00:00+00:00";  // The second server's Desk clock: the event lies under Older events.
const HOME_NOTE = "second-order:events-home-return";
const V1_MARK = "Version 1 cites 2 Nov 2026, not the observation shown";

const root = mkdtempSync(join(tmpdir(), "second-order-manual-event-"));
const children = [];
const results = [];
const check = (name, ok, detail = "") => {
  results.push(ok);
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}${detail && !ok ? `  (${detail})` : ""}`);
};
const q = JSON.stringify;
const same = (a, b) => q(a) === q(b);
/** "6 Nov 2026" for "2026-11-06", as the pages write a day. */
const dayWords = (day) => new Date(`${day}T00:00:00Z`).toLocaleDateString("en-GB", { day: "numeric", month: "short",
  year: "numeric", timeZone: "UTC" }).replace("Sept", "Sep");
const bases = [];  // Every review server's address: a request to any other leaves the local server.
const WORLD = ["--home-world", "synthetic", "--fuels", "synthetic", "--fuels-weekly", "synthetic", "--manual-events",
  "synthetic", "--accounts", "synthetic"];

/** The review server on a new folder of its own, with `extra` arguments; resolves to its address. */
async function startServer(folder, extra = []) {
  mkdirSync(folder);
  const port = await freePort();
  const at = `http://127.0.0.1:${port}`;
  const server = spawn(python, [join(repo, "tests/review_browser_server.py"), "--root", folder, "--port", String(port),
    ...WORLD, ...extra], { cwd: repo, stdio: ["ignore", "inherit", "inherit"] });
  children.push(server);
  let started = false;
  for (let i = 0; i < 400 && !started; i++) {
    try { started = (await fetch(`${at}/api/session`)).status < 500; } catch { await sleep(200); }
  }
  if (!started) throw new Error("The review server did not start.");
  bases.push(at);
  return at;
}

try {
  const served = join(root, "served");
  let base = await startServer(served);
  const chrome = await startChrome({ profile: join(root, "chrome"), children });
  const { send, evaluate, waitFor, on } = chrome;
  const dialogs = [];  // A dialog would stop the check: each is recorded and accepted.
  on(async (message) => {
    if (message.method !== "Page.javascriptDialogOpening") return;
    dialogs.push(message.params.message);
    await send("Page.handleJavaScriptDialog", { accept: true });
  });
  await send("Page.enable");
  await send("Runtime.enable");
  await send("Network.enable");
  await send("Log.enable");
  const DESKTOP = { width: 1280, height: 900, deviceScaleFactor: 1, mobile: false };
  const PHONE = { width: 390, height: 844, deviceScaleFactor: 1, mobile: true };
  await send("Emulation.setDeviceMetricsOverride", DESKTOP);

  const click = (selector) => evaluate(`(() => { const e = document.querySelector(${q(selector)}); if (!e) return false;
    e.click(); return true; })()`);
  const setValue = (selector, value) => evaluate(`(() => { const e = document.querySelector(${q(selector)});
    if (!e) return false; const proto = e instanceof HTMLSelectElement ? HTMLSelectElement.prototype : HTMLInputElement.prototype;
    Object.getOwnPropertyDescriptor(proto, "value").set.call(e, ${q(value)});
    e.dispatchEvent(new Event("input", { bubbles: true })); e.dispatchEvent(new Event("change", { bubbles: true }));
    return true; })()`);
  const text = (selector) => evaluate(`document.querySelector(${q(selector)})?.textContent.replace(/\\s+/g, " ").trim() ?? null`);
  const address = () => evaluate(`location.pathname + location.search`);
  /** A local read, as the page would make it (GET). */
  const read = (path) => evaluate(`fetch(${q(path)}, { headers: { Accept: "application/json" } }).then((r) => r.json())`);

  // The states each step waits for.
  const HOME = `!!document.querySelector('article[data-page="home"] #desk-sources')`;
  const ROW_SEL = `li[data-home-item="${ROW}"]`;
  const PAGE = "article.me-page";
  /** The event page at `version`, once the Desk read has answered (every verified report has its Follow). */
  const pageReady = (version) => `!!document.querySelector('${PAGE}[data-version="${version}"]')
    && !!document.querySelector('${PAGE} a[data-follow]') && !document.querySelector('${PAGE} [data-follow-why]')`;
  const ANALYZE = `location.pathname === "/events/analyze" && !!document.querySelector(".intake-form")
    && !document.querySelector(".analyze-entry-state.is-loading")`;
  const FUELS = `!!document.querySelector('article.fu-page .fu-barrel-card svg[role="img"], article.fu-page .fu-problem')
    && !!document.querySelector("#weekly li.fw-tile")`;
  const go = async (path, ready) => {
    await send("Page.navigate", { url: `${base}${path}` });
    const ok = await waitFor(ready);
    await sleep(250);
    return ok;
  };
  const fits = () => evaluate(`document.documentElement.scrollWidth <= window.innerWidth`);

  /** Sign in on the current server through its sign-in page. */
  const signIn = async () => {
    await send("Page.navigate", { url: `${base}/sign-in` });
    await waitFor(`!!document.querySelector(".shell-form")`, 15000);
    await setValue('.shell-form input[name="username"]', "admin");
    await setValue('.shell-form input[name="password"]', PASSWORD);
    await click(".shell-form button[type=submit]");
    await waitFor(`!!document.querySelector(".admin-bar")`, 15000);
  };
  /** Show every row the feed lists, then open Older events and show every row it lists. */
  const showEverything = async () => {
    for (let i = 0; i < 20 && await click("button[data-show-more]"); i++) await sleep(150);
    if (!(await evaluate(`document.querySelector("#home-older")?.open ?? false`))) await click("#home-older > summary");
    await waitFor(`!!document.querySelector("#home-older .home-older-body")`);
    for (let i = 0; i < 20 && await click("button[data-older-more]"); i++) await sleep(150);
  };
  const foldOpen = () => evaluate(`document.querySelector(${q(`${ROW_SEL} button[data-event-more]`)})
    ?.getAttribute("aria-expanded") === "true"`);
  const openFold = async () => {
    if (!(await foldOpen())) await click(`${ROW_SEL} button[data-event-more]`);
    await waitFor(`!!document.querySelector(${q(`${ROW_SEL} ol[data-members="background"]`)})`);
  };
  const { homeRows, linesOf, clickLine, focusedLine, backLink, shownOf, tiles, bar, marks, wayBack, inViewOn, small,
    counted } = pageReaders(evaluate);
  const ROW_TARGETS = `${ROW_SEL} :is(.home-check, button, a[data-open-report], a[data-follow], p[data-also] a, `
    + "a[data-open-manual-event], a[data-in-fuels], a[data-chain])";
  const PAGE_TARGETS = `${PAGE} :is(a.analyze-back, button, a[data-open-report], a[data-follow], p[data-also] a, `
    + "a[data-in-fuels], a[data-chain], a[data-version-link])";
  const BAR_TARGETS = "nav.fu-event-bar a";

  /** A viewport screenshot (`label`: 1280 or 390) under a watchdog, after `subject` scrolled what it shows into view;
   * not a pass/fail check. */
  const shot = async (name, label, subject = "") => {
    if (!screens) return;
    mkdirSync(screens, { recursive: true });
    try {
      if (subject) await evaluate(`(() => { ${subject} })(); true`);
      await sleep(600);
      const picture = await Promise.race([send("Page.captureScreenshot", { format: "png" }),
        sleep(20000).then(() => { throw new Error("screenshot watchdog"); })]);
      writeFileSync(join(screens, `${name}-${label}.png`), Buffer.from(picture.data, "base64"));
    } catch (error) { console.log(`NOTE  no screenshot for ${name} at ${label}: ${error.message}`); }
  };
  const ROW_IN_VIEW = `const row = document.querySelector(${q(ROW_SEL)}); row?.scrollIntoView({ block: "start" });
    window.scrollBy(0, -12);`;
  const TOP = "window.scrollTo(0, 0);";
  // The bar and the first marked tile together when the viewport holds both, else the marked tile.
  const BAR_AND_TILE = `const bar = document.querySelector("nav.fu-event-bar");
    const tile = document.querySelector(".fu-cited-mark")?.closest("li");
    if (!bar || !tile) { window.scrollTo(0, 0); return; }
    const top = bar.getBoundingClientRect().top + window.scrollY, bottom = tile.getBoundingClientRect().bottom + window.scrollY;
    if (bottom - top + 16 <= window.innerHeight) window.scrollTo(0, Math.max(0, top - 8));
    else tile.scrollIntoView({ block: "center" });`;

  await signIn();

  // The served world, read as the pages read it (GET): the event at both versions, the Desk, Fuels and its weekly part.
  const view2 = await read(`/api/events/manual/${EVENT}`);
  const view1 = await read(`/api/events/manual/${EVENT}?version=1`);
  const desk = await read("/api/desk");
  const fuels = await read("/api/fuels");
  const weekly = await read("/api/fuels/weekly");
  const entry = (title) => view2.members.find((one) => one.title === title)?.entry_id ?? null;
  const ids = { runs: entry(RUNS), share: entry(SHARE), background: entry(BACKGROUND), wto: entry(WTO_NOTE),
    unverified: view2.members.find((one) => one.state !== "verified")?.entry_id ?? null };
  const deskEvent = [...desk.news.items, ...desk.news.older].find((item) => item.id === ROW);
  /** The Desk's feed item of each report inside the event (a state line's item for one that does not verify). */
  const deskItems = new Map([...(deskEvent?.members ?? []), ...(deskEvent?.background ?? [])]
    .map((line) => ("state" in line && "item" in line) ? [line.entry_id, line.item] : [line.entry_id, line]));
  const creditOf = (id) => { const item = deskItems.get(id);
    return item?.details?.credit_visible && item.details.credit ? `credited as “${item.details.credit}”` : null; };
  // The world's crack: its latest value and its values on the dates the two versions cite, as the Fuels page shows them.
  const crackValues = [...new Set([fuels.barrel?.crack?.shown, ...fuels.crack_history
    .filter(([day]) => ["2026-11-02", "2026-11-03"].includes(day)).map(([, value]) => Number(value).toFixed(2))]
    .filter(Boolean))];
  check("0. the served world holds the event at version 2 of 2 with its five reports, one that cannot be verified, and "
    + "the crack's values to look for", view2.version === 2 && view2.latest === 2 && view1.version === 1
    && Object.values(ids).every(Boolean) && !!deskEvent && crackValues.length >= 2,
  q({ ids, version: view2.version, crackValues, deskEvent: !!deskEvent }));

  await checkEventCase({ send, evaluate, waitFor, go, shot, check, click, setValue, text, fits, address, pageReady,
    event: EVENT, view: view2, earlier: view1, row: ROW_SEL, home: HOME });

  // 1. The feed: one row for the event, in the feed (its update of 17 Nov lies in the 14-day window), and no row of its
  // own for any of its reports, the VOA repeat included, in the feed or under Older events.
  await go("/", `${HOME} && !!document.querySelector(${q(ROW_SEL)})`);
  await showEverything();
  const everyRow = await homeRows();
  const memberIds = Object.values(ids);
  const memberTitles = [RUNS, SHARE, BACKGROUND, WTO_NOTE];
  check("1. the feed lists one row for the event, not under Older events", everyRow.filter((one) => one.id === ROW).length
    === 1 && everyRow.some((one) => one.id === ROW && !one.older), q(everyRow.filter((one) => one.id === ROW)));
  check("1. no report of the event is a row of its own, in the feed or under Older events (VOA's repeat included)",
    everyRow.length > 1 && !everyRow.some((one) => memberIds.includes(one.id) || memberTitles.includes(one.title)),
  q(everyRow));
  await go("/", `${HOME} && !!document.querySelector(${q(ROW_SEL)})`);
  const face = await evaluate(`(() => { const li = document.querySelector(${q(ROW_SEL)});
    const part = (s) => li.querySelector(s)?.textContent.replace(/\\s+/g, " ").trim() ?? null;
    return { tag: part(".desk-type"), meta: part("[data-event-meta]"), title: part("a[data-headline]"),
      href: li.querySelector("a[data-headline]")?.getAttribute("href"), updated: part("[data-updated] .home-tag"),
      what: part("[data-update-what]"),
      published: part('[data-time="published"]'), observed: part('[data-time="observed"]'),
      retrieved: part('[data-time="retrieved"]'), more: part("button[data-event-more]"),
      core: li.querySelectorAll('ol[data-members="core"] > li').length,
      background: li.querySelectorAll('ol[data-members="background"] > li').length,
      foot: [...li.querySelectorAll(".home-event-foot a")].map((a) => [a.textContent.trim(), a.getAttribute("href")]) }; })()`);
  check("1. the row: Manual event, Fuels with its counts, the title to the event page, Updated with its reason, and the "
    + "three times apart", face.tag === "Manual event" && face.meta === "Fuels · 2 reports · 3 background"
    && face.title === TITLE && face.href === `/events/event/${EVENT}`
    && face.updated === "Updated 17 Nov 2026 · new observation" && face.published === "Reports published 28 Oct to 10 Nov 2026"
    && face.observed === "Latest observation 3 Nov 2026 (prices) · week ending 6 Nov 2026"
    && face.retrieved === "Retrieved 17 Nov 2026", q(face));
  check("1. the row's update reads in words: the server's one short sentence, grouped by kind, with no ISO date or series "
    + "id", face.what === view2.update.what && face.what === "New observation: NY Harbor ULSD spot through 3 Nov 2026, and "
    + "the first weekly supply figures, through the week ending 6 Nov 2026." && !/\d{4}-\d{2}-\d{2}|EER_|WDIST/.test(face.what),
  q(face.what));
  check("1. the two core reports show; Show 3 background opens the rest; Open event, In Fuels (version 2) and Chain at "
    + "its foot", face.core === 2 && face.background === 0 && face.more === "Show 3 background" && same(face.foot, [
    ["Open event", `/events/event/${EVENT}`], ["In Fuels ›", `/fuels?event=${EVENT}&version=2#prices`],
    ["Chain ›", "/events/chains/eia-refinery-runs"]]), q(face));
  const rowShown = await shownOf(ROW_SEL);
  check("1. no crack figure on the row: none of the world's crack values occurs in its text or attributes",
    leaks(rowShown, crackValues).length === 0, q(leaks(rowShown, crackValues)));
  check("1. at 1280 px the home does not scroll sideways", await fits());
  await shot("feed-event-row", "1280", ROW_IN_VIEW);

  // 2. Each report inside the row keeps its own checkbox, Analyze, Open report and Follow, bound to its own Event Inbox
  // entry, and the credit its own row shows; the report that cannot be verified offers no action bound to a version.
  await openFold();
  const lines = await linesOf(ROW_SEL);
  const verified = lines.filter((line) => line.state === "verified");
  check("2. the opened row lists its five reports, core then background, four verified", same(lines.map((line) =>
    [line.id, line.role]), [[ids.runs, "core"], [ids.share, "core"], [ids.background, "background"],
    [ids.wto, "background"], [ids.unverified, "background"]]) && verified.length === 4 && await foldOpen(),
  q(lines.map((line) => [line.id, line.role, line.state])));
  check("2. each verified report has its checkbox, Analyze, Open report (its own page) and Follow (its own page)",
    verified.every((line) => line.triage && line.triageOn && line.analyze
      && line.open === deskItems.get(line.id)?.internal_path && line.follow === `${deskItems.get(line.id)?.internal_path}#follow-up`),
  q(verified));
  check("2. each verified report shows the credit its own row shows, in the same words", verified.every((line) =>
    line.credit === creditOf(line.id)) && verified.some((line) => line.credit !== null),
  q(verified.map((line) => [line.id, line.credit, creditOf(line.id)])));
  const unverifiedLine = lines.find((line) => line.id === ids.unverified);
  check("2. the report that cannot be verified says so and has no checkbox, Analyze or Follow (Review Focus 1)",
    unverifiedLine?.state === "cannot_be_verified" && unverifiedLine.cannot === "cannot be verified"
    && !unverifiedLine.triage && !unverifiedLine.analyze && unverifiedLine.follow === null, q(unverifiedLine));
  const runsLine = lines.find((line) => line.id === ids.runs);
  const voaAlso = deskItems.get(ids.runs)?.also?.find((also) => also.publisher === VOA);
  check("2. the 10 Nov report lists Also reported by Voice of America, its link the publisher's own, in a new tab",
    runsLine?.also.length === 1 && runsLine.also[0].name === VOA && runsLine.also[0].href === voaAlso?.link
    && runsLine.also[0].target === "_blank" && runsLine.also[0].inEvent && /^https:\/\//.test(voaAlso?.link ?? ""),
  q(runsLine?.also));
  // The link is followed as a reader's click would be; the window's listener, after the page's own handlers, records that
  // nothing stopped it and then keeps the browser from loading the publisher's page, so nothing leaves the local server.
  const opened = await evaluate(`new Promise((done) => {
    const a = [...document.querySelectorAll(${q(`${ROW_SEL} li[data-member] p[data-also] a`)})][0];
    window.addEventListener("click", (event) => { const target = event.target.closest("a");
      done({ prevented: event.defaultPrevented, href: target?.href ?? null, target: target?.target ?? null });
      event.preventDefault(); }, { once: true });
    a.dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true, button: 0 })); })`);
  check("2. clicking that Also reported by link opens the publisher's page in a new tab (nothing on the page stops it)",
    opened.prevented === false && opened.href === voaAlso?.link && opened.target === "_blank"
    && (await address()) === "/", q(opened));
  await shot("feed-event-open", "1280", ROW_IN_VIEW);

  // 3. Source and Topic list the event when one report inside it meets the choice, and the match is shown on that line:
  // a Source found only in an "Also reported by" (VOA) or only in a background report (the WTO), and a Topic held only by
  // the background report (Review Focus 3).
  const options = await evaluate(`({ sources: [...document.querySelectorAll("select[data-filter-publisher] option")]
    .map((o) => o.value), topics: [...document.querySelectorAll("select[data-filter-topic] option")].map((o) => o.value) })`);
  check("3. the Source and Topic menus offer Voice of America, the WTO, EIA, Energy and Trade", [VOA, WTO, EIA]
    .every((name) => options.sources.includes(name)) && ["energy", "trade"].every((name) => options.topics.includes(name)),
  q(options));
  const matched = (all) => all.filter((line) => line.match).map((line) => line.id);
  await go(`/?publisher=${encodeURIComponent(VOA)}`, `${HOME} && !!document.querySelector(${q(ROW_SEL)})`);
  const viaAlso = await linesOf(ROW_SEL);
  const runsVia = viaAlso.find((line) => line.id === ids.runs);
  check("3. Source = Voice of America lists the event: the 10 Nov line is the match, with VOA marked under Also reported "
    + "by", same(matched(viaAlso), [ids.runs]) && runsVia?.alsoMatch === VOA
    && runsVia.alsoWhy === "· matches the source filter" && runsVia.why === null
    && viaAlso.filter((line) => line.alsoMatch !== null).length === 1, q(viaAlso));
  await go("/", `${HOME} && !!document.querySelector(${q(ROW_SEL)})`);
  await setValue("select[data-filter-publisher]", WTO);
  await waitFor(`new URLSearchParams(location.search).get("publisher") === ${q(WTO)}
    && !!document.querySelector(${q(`${ROW_SEL} li[data-member][data-member-match]`)})`);
  await sleep(200);
  const viaBackground = await linesOf(ROW_SEL);
  check("3. Source = WTO, chosen in the menu, lists the event: its fold opens on the WTO background line, the match, "
    + "which says it matches the filters", same(matched(viaBackground), [ids.wto]) && await foldOpen()
    && viaBackground.find((line) => line.id === ids.wto)?.why === "· matches the filters"
    && viaBackground.every((line) => line.alsoMatch === null), q(viaBackground));
  await go(`/?publisher=${encodeURIComponent(EIA)}`, `${HOME} && !!document.querySelector(${q(ROW_SEL)})`);
  check("3. Source = EIA lists the event, its first core line the match", same(matched(await linesOf(ROW_SEL)), [ids.runs]));
  await go(`/?publisher=${encodeURIComponent(FED)}`, `${HOME} && document.querySelectorAll("li[data-home-item]").length > 0`);
  check("3. Source = Federal Reserve, which no report of the event comes from, does not list it",
    !(await evaluate(`!!document.querySelector(${q(ROW_SEL)})`)));
  await go("/", `${HOME} && !!document.querySelector(${q(ROW_SEL)})`);
  await setValue("select[data-filter-topic]", "energy");
  await waitFor(`!!document.querySelector(${q(`${ROW_SEL} li[data-member][data-member-match]`)})`);
  check("3. Topic = Energy lists the event, its first core line the match", same(matched(await linesOf(ROW_SEL)), [ids.runs]));
  await setValue("select[data-filter-topic]", "trade");
  await waitFor(`!!document.querySelector(${q(`${ROW_SEL} li[data-member="${ids.wto}"][data-member-match]`)})`);
  const viaTopic = await linesOf(ROW_SEL);
  check("3. Topic = Trade, held only by the WTO background report, lists the event with that line the match",
    same(matched(viaTopic), [ids.wto]) && await foldOpen(), q(viaTopic.map((line) => [line.id, line.match])));

  // 4. The way back from Analyze on the feed: Analyze on a report inside the row opens it by its own id, and "← Events"
  // lands on that report's line with its Analyze focused, the fold opened when the line lies in it.
  await go("/", `${HOME} && !!document.querySelector(${q(ROW_SEL)})`);
  await openFold();
  await clickLine(ROW_SEL, ids.background, "button[data-analyze]");
  await waitFor(ANALYZE);
  check("4. Analyze on the 2 Nov background report opens /events/analyze?inbox=<its id>, and its link reads ← Events",
    (await address()) === `/events/analyze?inbox=${encodeURIComponent(ids.background)}`
    && same(await backLink(), { text: "← Events", href: "/" }), `${await address()} ${q(await backLink())}`);
  await click("a.analyze-back");
  await waitFor(`${HOME} && document.activeElement?.closest("li[data-member]")?.dataset.member === ${q(ids.background)}`);
  const backFeed = await focusedLine();
  check("4. by ← Events the home opens the row's fold and focuses that report's Analyze, its line in view",
    backFeed.member === ids.background && backFeed.analyze && backFeed.inView && backFeed.row === ROW && !backFeed.older
    && await foldOpen(), q(backFeed));
  await shot("feed-back-from-analyze", "1280");
  await clickLine(ROW_SEL, ids.runs, "button[data-analyze]");
  await waitFor(ANALYZE);
  const runsAddress = await address();
  await click("a.analyze-back");
  await waitFor(`${HOME} && document.activeElement?.closest("li[data-member]")?.dataset.member === ${q(ids.runs)}`);
  const backRuns = await focusedLine();
  check("4. the same for the 10 Nov core report: its own id in Analyze, its Analyze focused on the way back",
    runsAddress === `/events/analyze?inbox=${encodeURIComponent(ids.runs)}` && backRuns.member === ids.runs
    && backRuns.analyze && backRuns.inView, q({ runsAddress, backRuns }));

  // 5. The event page (latest, version 2): the header, the four blocks in order and then the reports, no crack figure, the
  // triage note and no checkbox, each measurement with its series, snapshot, observation and retrieval, and each report's
  // actions once the Desk has answered.
  await click(`${ROW_SEL} a[data-open-manual-event]`);
  const pageOpened = await waitFor(pageReady(2));
  await sleep(250);
  const head = { address: await address(), tag: await text(`${PAGE} [data-event-tag]`),
    version: await text(`${PAGE} [data-event-version]`), title: await text(`${PAGE} h1[data-event-title]`) };
  check("5. Open event opens /events/event/<id>: Manual event, Version 2 of 2, its title", pageOpened
    && same(head, { address: `/events/event/${EVENT}`, tag: "Manual event", version: "Version 2 of 2", title: TITLE }),
  q(head));
  const order = await evaluate(`(() => { const blocks = [...document.querySelectorAll("${PAGE} section[data-block]")];
    const reports = document.querySelector('${PAGE} section[data-section="reports"]');
    return { blocks: blocks.map((s) => s.dataset.block), after: !!reports && blocks.length > 0
      && !!(blocks.at(-1).compareDocumentPosition(reports) & Node.DOCUMENT_POSITION_FOLLOWING) }; })()`);
  check("5. the four blocks in order S, P/C, M, E, then the reports", same(order.blocks, ["S", "PC", "M", "E"])
    && order.after, q(order));
  const update = await evaluate(`({ what: [...document.querySelectorAll("${PAGE} [data-change-what]")].map((p) => p.textContent.trim()),
    findings: [...document.querySelectorAll("${PAGE} li[data-finding]")].map((li) => li.textContent.replace(/\\s+/g, " ").trim()) })`);
  check("5. what changed: the row's sentence, then each series by its label, id and date in words", same(update.what,
    [view2.update.what]) && same(update.findings, view2.changes[0].findings.map((one) => `${one.label} ${one.series} · ${
      one.kind === "weekly" ? `week ending ${dayWords(one.observed)}` : dayWords(one.observed)}${one.first_time
      ? ", cited for the first time" : ""}`)), q(update));
  const crack = await evaluate(`(() => { const tr = document.querySelector("${PAGE} tr[data-crack]");
    return tr ? { text: tr.textContent.replace(/\\s+/g, " ").trim(), href: tr.querySelector("a[data-crack-link]")
      ?.getAttribute("href") ?? null } : null; })()`);
  check("5. the 3-2-1 crack line carries no number but 3-2-1, and links to the barrel in Fuels at version 2",
    !!crack && crack.text.includes("3-2-1 crack") && !/\d/.test(crack.text.replaceAll("3-2-1", ""))
    && crack.href === `/fuels?event=${EVENT}&version=2#barrel`, q(crack));
  const pageShown = await shownOf(PAGE);
  check("5. no element on the page shows the world's crack value", leaks(pageShown, crackValues).length === 0,
    q(leaks(pageShown, crackValues)));
  check("5. the triage note says where triage is, and the page has no checkbox", (await text(`${PAGE} [data-triage-note]`))
    === "Headline triage is on the Events home, in this event's row."
    && (await evaluate(`document.querySelectorAll('${PAGE} input[type="checkbox"]').length`)) === 0);
  const rowsOf = () => evaluate(`[...document.querySelectorAll("${PAGE} tr[data-measurement]")].map((tr) => ({
    kind: tr.dataset.measurement, state: tr.dataset.state, series: tr.querySelector("[data-series-id]")?.textContent.trim(),
    snapshot: tr.querySelector("[data-snapshot]")?.textContent.trim(), observed: tr.querySelector("[data-observed]")
      ?.textContent.trim(), value: tr.querySelector("[data-value]")?.textContent.trim() ?? null,
    retrieved: tr.querySelector("[data-retrieved]")?.textContent.trim() ?? null,
    link: tr.querySelector("a[data-in-fuels]")?.getAttribute("href") ?? null }))`);
  const UTC = /^\d{1,2} [A-Z][a-z]{2} 2026, \d{2}:\d{2} UTC$/;
  const measured2 = await rowsOf();
  check("5. every measurement row shows its series id, snapshot, observation date and retrieval, as version 2 cites them",
    measured2.length === 3 && measured2.every((row, at) => row.state === "verified"
      && row.series === view2.measured[at].series && row.snapshot === view2.measured[at].snapshot.slice(0, 8)
      && !!row.observed && !!row.value && UTC.test(row.retrieved ?? ""))
    && same(measured2.map((row) => row.kind), ["price", "weekly", "weekly"]), q(measured2));
  const dieselTile = fuels.series.find((row) => row.series_id === view2.measured[0].series)?.latest;
  check("5. the price reads as the Fuels tile shows it (the same observation): its figure, trailing zeros kept",
    measured2[0].value === `$${view2.measured[0].shown}/gal` && view2.measured[0].shown === dieselTile?.shown
    && dieselTile?.date === view2.measured[0].observed && fuels.snapshot.id === view2.measured[0].snapshot,
  q({ page: measured2[0].value, tile: dieselTile }));
  const pageLines = await linesOf(PAGE);
  const pageVerified = pageLines.filter((line) => line.state === "verified");
  check("5. each verified report on the page has Analyze, Open report and Follow (the Desk answered), and its credit",
    pageVerified.length === 4 && pageVerified.every((line) => line.analyze && !line.triage
      && line.open === deskItems.get(line.id)?.internal_path && line.follow === `${deskItems.get(line.id)?.internal_path}#follow-up`
      && line.credit === creditOf(line.id)) && !(await evaluate(`!!document.querySelector("${PAGE} [data-desk-problem]")`)),
  q(pageLines));
  const pageUnverified = pageLines.find((line) => line.id === ids.unverified);
  check("5. the report that cannot be verified says so on the page, with no Analyze or Follow", pageUnverified?.cannot
    === "cannot be verified" && !pageUnverified.analyze && pageUnverified.follow === null, q(pageUnverified));
  const links2 = await evaluate(`[...document.querySelectorAll("${PAGE} a[data-in-fuels]")].map((a) => a.getAttribute("href"))`);
  check("5. every In Fuels link on the page carries version 2", links2.length >= 5 && links2.every((href) =>
    new RegExp(`^/fuels\\?event=${EVENT}&version=2#(prices|weekly|barrel)$`).test(href)), q(links2));
  check("5. at 1280 px the event page does not scroll sideways", await fits());
  await shot("event-page-v2", "1280", TOP);

  // 6. The way back from Analyze on the event page: "← Back to the event" returns to the page (and to the version in its
  // address) with that report's Analyze focused.
  await clickLine(PAGE, ids.wto, "button[data-analyze]");
  await waitFor(ANALYZE);
  check("6. Analyze on the WTO report opens it by its own id; the link reads ← Back to the event, to the event page",
    (await address()) === `/events/analyze?inbox=${encodeURIComponent(ids.wto)}`
    && same(await backLink(), { text: "← Back to the event", href: `/events/event/${EVENT}` }),
  `${await address()} ${q(await backLink())}`);
  await click("a.analyze-back");
  await waitFor(`${pageReady(2)} && document.activeElement?.closest("li[data-member]")?.dataset.member === ${q(ids.wto)}`);
  const backPage = await focusedLine();
  check("6. by that link the event page opens with that report's Analyze focused, its line in view",
    (await address()) === `/events/event/${EVENT}` && backPage.member === ids.wto && backPage.analyze && backPage.inView,
  q(backPage));
  await shot("event-page-back-from-analyze", "1280");
  await go(`/events/event/${EVENT}?version=1`, pageReady(1));
  await clickLine(PAGE, ids.share, "button[data-analyze]");
  await waitFor(ANALYZE);
  const backV1 = await backLink();
  await click("a.analyze-back");
  await waitFor(`${pageReady(1)} && document.activeElement?.closest("li[data-member]")?.dataset.member === ${q(ids.share)}`);
  const focusV1 = await focusedLine();
  check("6. from version 1 the link returns to /events/event/<id>?version=1, which shows version 1 with the report focused",
    same(backV1, { text: "← Back to the event", href: `/events/event/${EVENT}?version=1` })
    && (await address()) === `/events/event/${EVENT}?version=1` && focusV1.member === ids.share && focusV1.analyze
    && (await text(`${PAGE} [data-event-version]`)) === "Version 1 of 2", q({ backV1, focusV1 }));

  // 7. Analyze reached later from another route leads back to the Events home, not to the event: the top bar's Analyze
  // an event (an empty form), the same report's Analyze in the feed's row, another report's Analyze by its address.
  const SUBNAV_ANALYZE = 'nav.site-subnav a[href="/events/analyze"]';
  await go(`/events/event/${EVENT}`, pageReady(2));
  await clickLine(PAGE, ids.share, "button[data-analyze]");
  await waitFor(ANALYZE);
  const fromPage = await backLink();
  await click(SUBNAV_ANALYZE);
  await waitFor(`${ANALYZE} && location.search === ""`);
  await sleep(200);
  check("7. after Analyze from the event page, the top bar's Analyze an event (an empty form) reads ← Events, to /",
    fromPage?.text === "← Back to the event" && same(await backLink(), { text: "← Events", href: "/" }),
  q({ fromPage, now: await backLink() }));
  await click('nav.site-subnav a[href="/"]');
  await waitFor(`${HOME} && !!document.querySelector(${q(ROW_SEL)})`);
  await clickLine(ROW_SEL, ids.share, "button[data-analyze]");
  await waitFor(ANALYZE);
  check("7. then the same report's Analyze in the feed's row reads ← Events, to /",
    (await address()) === `/events/analyze?inbox=${encodeURIComponent(ids.share)}`
    && same(await backLink(), { text: "← Events", href: "/" }), q(await backLink()));
  await go(`/events/event/${EVENT}`, pageReady(2));
  await clickLine(PAGE, ids.share, "button[data-analyze]");
  await waitFor(ANALYZE);
  await go(`/events/analyze?inbox=${encodeURIComponent(ids.runs)}`, ANALYZE);
  check("7. after Analyze from the event page, another report's Analyze opened by its address reads ← Events",
    same(await backLink(), { text: "← Events", href: "/" }), q(await backLink()));

  // 8. Fuels at version 2, from the feed's row and from the event page: the address carries the version, the bar names
  // it, and "cited by the event" sits only on the tiles that show the very observation version 2 cites.
  const citesOf = (version) => fuels.events.items.find((item) => item.id === EVENT)?.cited_by_version
    .find((entry) => entry.version === version)?.cites ?? [];
  /** Each tile's expected mark: from the version's cites, against the snapshot and the date the tile shows. */
  const expectedMarks = (version) => {
    const cites = citesOf(version);
    const tile = (role, series, snapshot, shown) => {
      const own = cites.filter((cite) => cite.series === series);
      if (own.length === 0) return { tile: role, mark: null };
      const exact = own.find((cite) => cite.snapshot === snapshot && cite.observed === shown);
      const sameDate = own.find((cite) => cite.observed === shown);  // the shown date, in another snapshot
      const observed = (exact ?? sameDate)?.observed ?? own.map((cite) => cite.observed).sort().at(-1);
      return { tile: role, mark: { state: exact ? "cited" : sameDate ? "same_date" : "other", version: String(version),
        observed, text: exact ? "cited by the event" : sameDate ? `Version ${version} cites this date in an earlier snapshot`
          : `Version ${version} cites ${dayWords(observed)}, not the observation shown` } };
    };
    return [...["brent", "gasoline", "diesel"].map((role) => { const row = fuels.series.find((one) => one.role === role);
      return tile(role, row.series_id, fuels.snapshot.id, row.latest?.date ?? null); }), { tile: "crack", mark: null },
    ...weekly.series.filter((row) => row.visible).map((row) => tile(row.role, row.series_id, weekly.snapshot.id,
      row.latest?.week ?? null))];
  };
  const marked = (all) => all.map(({ tile, mark }) => ({ tile, mark }));
  /** The way back in view at `label` px after landing on #weekly: by the event page's Weekly link (in the app), and by a
   * page load of the same address. */
  const barOnArrival = async (step, label, version) => {
    await go(`/events/event/${EVENT}?version=${version}`, pageReady(version));
    await click(`${PAGE} aside a[data-in-fuels="weekly"]`);
    await waitFor(FUELS);
    await sleep(400);
    const linked = await wayBack("weekly");
    await go(`/fuels?event=${EVENT}&version=${version}#weekly`, FUELS);
    await sleep(400);
    const loaded = await wayBack("weekly");
    check(`${step}. at ${label} px, landed on #weekly by the event page's link and by a page load: the page moved to the `
      + "weekly figures, below the sticky nav, and the bar's link is in view", inViewOn(linked) && inViewOn(loaded)
      && (await evaluate("location.hash")) === "#weekly", q({ linked, loaded }));
  };
  const fuelsAt = async (step, version, label) => {
    const where = { address: await address(), hash: await evaluate("location.hash"), bar: await bar() };
    check(`${step}. ${label}: In Fuels opens /fuels?event=<id>&version=${version}#prices and the bar names version ${version}`,
      same(where, { address: `/fuels?event=${EVENT}&version=${version}`, hash: "#prices", bar: { event: EVENT,
        version: String(version), text: `← Back to the event: ${TITLE} · version ${version}`,
        href: `/events/event/${EVENT}?version=${version}` } }), q(where));
  };
  await go("/", `${HOME} && !!document.querySelector(${q(ROW_SEL)})`);
  await click(`${ROW_SEL} a[data-in-fuels]`);
  await waitFor(FUELS);
  await sleep(300);
  await fuelsAt(8, 2, "from the feed's row");
  const fromRow = await wayBack("prices");
  check("8. at 1280 px, landed on #prices from the row: the page moved to the prices, below the sticky nav, and the bar's "
    + "link is in view", inViewOn(fromRow), q(fromRow));
  const shown2 = await tiles();
  const expected2 = expectedMarks(2);
  check("8. from the row, cited by the event sits exactly on the tiles showing the cited observation: diesel, gross inputs "
    + "and distillate stocks", same(marked(shown2), expected2) && same(shown2.filter((one) => one.mark?.state === "cited")
    .map((one) => one.tile).sort(), ["diesel", "distillate_stocks", "gross_inputs"]), q({ shown2, expected2 }));
  await go(`/events/event/${EVENT}`, pageReady(2));
  await click(`${PAGE} aside a[data-in-fuels="prices"]`);
  await waitFor(FUELS);
  await sleep(300);
  await fuelsAt(8, 2, "from the event page");
  check("8. from the event page, the same tiles carry cited by the event and no other tile a mark",
    same(marked(await tiles()), expected2), q(await tiles()));
  check("8. at 1280 px Fuels opened from the event does not scroll sideways", await fits());
  await shot("fuels-bar-from-v2", "1280");
  await shot("fuels-from-v2", "1280", BAR_AND_TILE);
  await barOnArrival(8, "1280", 2);

  // 9. The version 1 path (Review Focus 5): version 1 cites an older snapshot. Its page links to Fuels at version 1; there
  // the bar names version 1, no tile says "cited by the event", the price tile version 1 cites says which date it cites,
  // the weekly tiles (cited by version 2 only) carry nothing, and the bar leads back to version 1.
  await go(`/events/event/${EVENT}?version=1`, pageReady(1));
  const measured1 = await rowsOf();
  const links1 = await evaluate(`[...document.querySelectorAll("${PAGE} a[data-in-fuels]")].map((a) => a.getAttribute("href"))`);
  check("9. /events/event/<id>?version=1 shows Version 1 of 2: the diesel price on 2 Nov in the older snapshot",
    (await text(`${PAGE} [data-event-version]`)) === "Version 1 of 2" && measured1.length === 1
    && measured1[0].series === view1.measured[0].series && measured1[0].snapshot === view1.measured[0].snapshot.slice(0, 8)
    && view1.measured[0].snapshot !== fuels.snapshot.id && measured1[0].observed.includes("2 Nov 2026")
    && UTC.test(measured1[0].retrieved ?? ""), q(measured1));
  check("9. every In Fuels link on the version 1 page carries version 1", links1.length >= 4 && links1.every((href) =>
    new RegExp(`^/fuels\\?event=${EVENT}&version=1#(prices|weekly|barrel)$`).test(href)), q(links1));
  check("9. at 1280 px the version 1 page does not scroll sideways", await fits());
  await shot("event-page-v1", "1280", TOP);
  await click(`${PAGE} aside a[data-in-fuels="prices"]`);
  await waitFor(FUELS);
  await sleep(300);
  await fuelsAt(9, 1, "from version 1");
  const fromV1 = await wayBack("prices");
  check("9. at 1280 px, landed on #prices from version 1: the bar's link is in view", inViewOn(fromV1), q(fromV1));
  await shot("fuels-bar-from-v1", "1280");
  const shown1 = await tiles();
  const expected1 = expectedMarks(1);
  const diesel1 = shown1.find((one) => one.tile === "diesel")?.mark;
  check("9. no tile says cited by the event", shown1.every((one) => one.mark?.state !== "cited"), q(shown1));
  check("9. the price tile version 1 cites says “Version 1 cites 2 Nov 2026, not the observation shown”; the other price "
    + "tiles carry nothing", diesel1?.state === "other" && diesel1.text === V1_MARK && diesel1.observed === "2026-11-02"
    && shown1.filter((one) => !one.weekly && one.tile !== "diesel").every((one) => one.mark === null)
    && same(marked(shown1), expected1), q({ shown1, expected1 }));
  check("9. the weekly tiles carry nothing", shown1.filter((one) => one.weekly).length >= 4
    && shown1.filter((one) => one.weekly).every((one) => one.mark === null)
    && (await evaluate(`document.querySelectorAll("#weekly .fu-cited-mark").length`)) === 0);
  check("9. at 1280 px Fuels at version 1 does not scroll sideways", await fits());
  await shot("fuels-from-v1", "1280", BAR_AND_TILE);
  await click("nav.fu-event-bar a");
  await waitFor(pageReady(1));
  await sleep(250);
  check("9. the bar's link returns to /events/event/<id>?version=1, which shows version 1", (await address())
    === `/events/event/${EVENT}?version=1` && (await evaluate(`document.querySelector("${PAGE}")?.dataset.version`)) === "1"
    && (await text(`${PAGE} [data-event-version]`)) === "Version 1 of 2", await address());

  // 10. Unknown values: an event or version Fuels does not list shows no bar and no mark.
  for (const search of ["?event=no-such-event&version=2", `?event=${EVENT}&version=3`, `?event=${EVENT}&version=x`,
    `?event=${EVENT}&version=01`, `?event=${EVENT}`]) {
    await go(`/fuels${search}`, FUELS);
    check(`10. /fuels${search} shows no bar and no mark`, (await bar()) === null && (await marks()) === 0,
      q({ bar: await bar(), marks: await marks() }));
  }

  // 11. The phone, at 390 px: each page fits without sideways scroll, every target on the row, the page and the bar is
  // at least 44 px, and the way back from Analyze focuses the report's line, on the feed and on the event page.
  await send("Emulation.setDeviceMetricsOverride", PHONE);
  await go("/", `${HOME} && !!document.querySelector(${q(ROW_SEL)})`);
  const rowSmall = await small(ROW_TARGETS);
  check("11. at 390 px the home does not scroll sideways, and the row's targets are at least 44 px", await fits()
    && (await counted(ROW_TARGETS)) >= 8 && rowSmall.length === 0, q(rowSmall));
  await shot("feed-event-row", "390", ROW_IN_VIEW);
  await openFold();
  const openSmall = await small(ROW_TARGETS);
  check("11. opened, the row still fits, and every report's checkbox, actions and Also link are at least 44 px",
    await fits() && (await counted(ROW_TARGETS)) >= 20 && openSmall.length === 0, q(openSmall));
  await shot("feed-event-open", "390", ROW_IN_VIEW);
  await clickLine(ROW_SEL, ids.background, "button[data-analyze]");
  await waitFor(ANALYZE);
  await click("a.analyze-back");
  await waitFor(`${HOME} && document.activeElement?.closest("li[data-member]")?.dataset.member === ${q(ids.background)}`);
  const phoneFeed = await focusedLine();
  check("11. at 390 px the way back from Analyze focuses the report's Analyze in the opened row, its line in view",
    phoneFeed.member === ids.background && phoneFeed.analyze && phoneFeed.inView && await fits(), q(phoneFeed));
  await shot("feed-back-from-analyze", "390");
  await go(`/events/event/${EVENT}`, pageReady(2));
  const pageSmall = await small(PAGE_TARGETS);
  check("11. at 390 px the event page does not scroll sideways, and its targets are at least 44 px", await fits()
    && (await counted(PAGE_TARGETS)) >= 15 && pageSmall.length === 0, q(pageSmall));
  await shot("event-page-v2", "390", TOP);
  await clickLine(PAGE, ids.wto, "button[data-analyze]");
  await waitFor(ANALYZE);
  await click("a.analyze-back");
  await waitFor(`${pageReady(2)} && document.activeElement?.closest("li[data-member]")?.dataset.member === ${q(ids.wto)}`);
  const phonePage = await focusedLine();
  check("11. at 390 px the way back to the event page focuses the report's Analyze, its line in view",
    phonePage.member === ids.wto && phonePage.analyze && phonePage.inView && await fits(), q(phonePage));
  await shot("event-page-back-from-analyze", "390");
  await click(`${PAGE} aside a[data-in-fuels="prices"]`);
  await waitFor(FUELS);
  await sleep(300);
  const barSmall2 = await small(BAR_TARGETS);
  check("11. at 390 px Fuels at version 2 does not scroll sideways, and the bar's link is at least 44 px", await fits()
    && (await counted(BAR_TARGETS)) === 1 && barSmall2.length === 0, q(barSmall2));
  const phone2 = await wayBack("prices");
  check("11. at 390 px, landed on #prices from version 2: the bar's link is in view, the prices below the sticky nav",
    inViewOn(phone2), q(phone2));
  await shot("fuels-bar-from-v2", "390");
  await shot("fuels-from-v2", "390", BAR_AND_TILE);
  await barOnArrival(11, "390", 2);
  await go(`/events/event/${EVENT}?version=1`, pageReady(1));
  const pageSmall1 = await small(PAGE_TARGETS);
  check("11. at 390 px the version 1 page does not scroll sideways, and its targets are at least 44 px", await fits()
    && pageSmall1.length === 0, q(pageSmall1));
  await shot("event-page-v1", "390", TOP);
  await click(`${PAGE} aside a[data-in-fuels="prices"]`);
  await waitFor(FUELS);
  await sleep(300);
  const barSmall1 = await small(BAR_TARGETS);
  check("11. at 390 px Fuels at version 1 does not scroll sideways, and the bar's link is at least 44 px", await fits()
    && (await counted(BAR_TARGETS)) === 1 && barSmall1.length === 0 && (await bar())?.version === "1", q(barSmall1));
  const phone1 = await wayBack("prices");
  check("11. at 390 px, landed on #prices from version 1: the bar's link is in view", inViewOn(phone1), q(phone1));
  await shot("fuels-bar-from-v1", "390");
  await shot("fuels-from-v1", "390", BAR_AND_TILE);
  await send("Emulation.setDeviceMetricsOverride", DESKTOP);

  // 12. A second server on its own folder, its Desk clock on 2 Dec 2026: the event's update (17 Nov) is older than the
  // window, so its one row lies under Older events, and the way back from Analyze opens Older events on its line.
  const servedLater = join(root, "served-later");
  base = await startServer(servedLater, ["--desk-clock", LATER_CLOCK]);
  await signIn();
  await go("/", HOME);
  check("12. with the Desk's clock on 2 Dec the feed has no event row", !(await evaluate(
    `[...document.querySelectorAll(${q(ROW_SEL)})].some((li) => li.closest("#home-older") === null)`)));
  await showEverything();
  const laterRows = await homeRows();
  check("12. its one row lies under Older events, and no report of it is a row of its own", laterRows.filter((one) =>
    one.id === ROW && one.older).length === 1 && laterRows.filter((one) => one.id === ROW).length === 1
    && !laterRows.some((one) => memberIds.includes(one.id) || memberTitles.includes(one.title)), q(laterRows));
  await go("/", HOME);
  await click("#home-older > summary");
  await waitFor(`!!document.querySelector(${q(`#home-older ${ROW_SEL}`)})`);
  await clickLine(`#home-older ${ROW_SEL}`, ids.runs, "button[data-analyze]");
  await waitFor(ANALYZE);
  await click("a.analyze-back");
  await waitFor(`${HOME} && document.activeElement?.closest("li[data-member]")?.dataset.member === ${q(ids.runs)}`);
  const backOlder = await focusedLine();
  check("12. Analyze on its 10 Nov report and back by ← Events: Older events opens and that report's Analyze is focused",
    backOlder.member === ids.runs && backOlder.analyze && backOlder.older && backOlder.row === ROW && backOlder.inView
    && (await evaluate(`document.querySelector("#home-older")?.open`)) === true, q(backOlder));

  // 13. A stale return note (Review Focus 4): Analyze opened on a report inside the event, then the event is removed
  // from the server's folder. Back on the home the note names an event that no longer exists: the home opens normally,
  // its reports are rows of their own again, nothing is focused, the note is used up and the page logs no error.
  const errorsBefore = chrome.errors.length;
  await clickLine(`#home-older ${ROW_SEL}`, ids.share, "button[data-analyze]");
  await waitFor(ANALYZE);
  const note = await evaluate(`JSON.parse(sessionStorage.getItem(${q(HOME_NOTE)}) ?? "null")`);
  rmSync(join(servedLater, "manual-events", EVENT), { recursive: true, force: true });
  await click("a.analyze-back");
  await waitFor(`${HOME} && document.querySelectorAll("li[data-home-item]").length > 0`);
  await sleep(800);
  const stale = await evaluate(`({ event: !!document.querySelector(${q(ROW_SEL)}),
    focus: document.activeElement === document.body || document.activeElement === null
      || !document.activeElement.closest("#home-feed"), rows: document.querySelectorAll("li[data-home-item]").length,
    note: sessionStorage.getItem(${q(HOME_NOTE)}), problem: !!document.querySelector("[data-area-problem]") })`);
  check("13. the note named the event's row and the report", note?.anchor === ROW && note.member === ids.share, q(note));
  check("13. with the event gone the home opens normally: no event row, its rows listed, nothing in the feed focused, "
    + "the note used up", !stale.event && stale.rows > 0 && stale.focus && stale.note === null && !stale.problem, q(stale));
  await showEverything();
  const freed = await homeRows();
  check("13. the event's reports are rows of their own again", [ids.runs, ids.share, ids.background, ids.wto]
    .every((id) => freed.some((one) => one.id === id)), q(freed.map((one) => one.id)));
  check("13. the page logged no error on the way back", chrome.errors.length === errorsBefore,
    q(chrome.errors.slice(errorsBefore)));

  // 14. Requests: nothing left the local servers, and every request was a GET but signing in, once on each server.
  const outside = chrome.requests.filter((request) => !bases.some((at) => request.url.startsWith(at))
    && !request.url.startsWith("data:") && !request.url.startsWith("about:"));
  check("14. no request left the local servers", outside.length === 0, q(outside.slice(0, 3)));
  const writes = chrome.requests.filter((request) => request.method !== "GET");
  check("14. every request was a GET, but the two sign-ins (POST /api/session/login)", writes.length === 2
    && writes.every((request, at) => request.method === "POST" && request.url === `${bases[at]}/api/session/login`),
  q(writes));
  check("14. no dialog opened and the page logged no error", dialogs.length === 0 && chrome.errors.length === 0,
    q({ dialogs, errors: chrome.errors.slice(0, 3) }));
  chrome.close();
} finally {
  for (const child of children) child.kill();
  await sleep(300);
  rmSync(root, { recursive: true, force: true, maxRetries: 5 });
}
const failed = results.filter((ok) => !ok).length;
console.log(`${results.length - failed}/${results.length} passed`);
process.exit(failed ? 1 : 0);
