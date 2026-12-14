// Browser check for the Event Inbox's entries on a large list, on the Events home (/), in one headless Chrome against
// tests/review_browser_server.py with --simulated-feeds many and the Desk's clock on 18 Nov 2026 (so the 14-day window
// holds every entry): 58 SYNTHETIC entries across the five feeds, and a second refresh in which the energy and trade
// feeds answer HTTP 503 and three Fed entries leave their feed. It checks an Event Inbox that cannot be read, the first
// screen (eight rows, at most two per publisher), Show more (by key, with focus on the first new row), filters over the
// whole list and kept through an overview, the WTO entries' dates (a day without a time is a readable date on the home,
// "date only"), the selected count and Go to triage (by key, after Show more and with the selection filtered out),
// Analyze from a later row, the fault lines and the sources fold they open, the entries that left their feed, a phone
// width with a 44 px tap area per checkbox, and that nothing leaves the local server.
//
//   cd frontend; npm run build; npm run test:browser:inbox-list
import { spawn } from "node:child_process";
import { existsSync, mkdirSync, mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { freePort, sleep, startChrome } from "./metals-kit.mjs";

const repo = resolve(dirname(fileURLToPath(import.meta.url)), "../../..");
const python = process.env.SECOND_ORDER_PYTHON ?? "python";
if (!existsSync(join(repo, "frontend/dist/index.html"))) throw new Error("Build the client first: npm run build");

const root = mkdtempSync(join(tmpdir(), "second-order-inbox-list-"));
const served = join(root, "served");
mkdirSync(served);
const children = [];
const results = [];
const check = (name, ok, detail = "") => {
  results.push(ok);
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}${detail && !ok ? `  (${detail})` : ""}`);
};
const q = JSON.stringify;
const CLOCK = "2026-11-18T12:00:00+00:00";  // The Desk's clock: the entries run back from 16 Nov 18:00 UTC.

try {
  const port = await freePort();
  const base = `http://127.0.0.1:${port}`;
  const server = spawn(python, [join(repo, "tests/review_browser_server.py"), "--root", served, "--port", String(port),
    "--simulated-feeds", "many", "--desk-clock", CLOCK], { cwd: repo, stdio: ["ignore", "inherit", "inherit"] });
  children.push(server);
  let started = false;
  for (let i = 0; i < 300 && !started; i++) {
    try { started = (await fetch(`${base}/api/inbox`)).ok; } catch { await sleep(200); }
  }
  if (!started) throw new Error("The review server did not start.");

  const chrome = await startChrome({ profile: join(root, "chrome"), children });
  const { send, evaluate, waitFor, press, tabTo } = chrome;
  await send("Page.enable");
  await send("Runtime.enable");
  await send("Network.enable");
  await send("Log.enable");
  const viewport = (width, height, mobile) =>
    send("Emulation.setDeviceMetricsOverride", { width, height, deviceScaleFactor: 1, mobile });
  const homeReady = `!!document.querySelector('article[data-page="home"] #desk-sources')`;
  const load = async () => {
    await send("Page.navigate", { url: `${base}/` });
    await waitFor(homeReady);
  };
  const FEED = `ol[data-home-list="feed"] > li[data-home-item]`;
  const rows = () => evaluate(`document.querySelectorAll(${q(FEED)}).length`);
  const count = () => evaluate(`document.querySelector("[data-count-line]")?.textContent.trim() ?? ""`);
  const titles = () => evaluate(`[...document.querySelectorAll(${q(FEED)})].map((li) =>
    li.querySelector("[data-headline]").textContent.trim())`);
  const sources = () => evaluate(`[...document.querySelectorAll(${q(FEED)})].map((li) =>
    li.querySelector("[data-row-source]").textContent.replace(/^Official release /, "").split(" · ")[0])`);
  const click = (selector) => evaluate(`(() => { const e = document.querySelector(${q(selector)}); if (!e) return false;
    e.click(); return true; })()`);
  const choose = (name, value) => evaluate(`(() => { const s = document.querySelector('select[data-filter-${name}]');
    const setter = Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, "value").set; setter.call(s, ${q(value)});
    s.dispatchEvent(new Event("change", { bubbles: true })); return true; })()`);
  const activeIs = (expression) => evaluate(`(() => { const e = document.activeElement; return !!e && (${expression}); })()`);
  const DEFAULT_COUNT = "Showing 8 of 58 in the last 14 days, newest first";

  // 0. An Event Inbox that cannot be read: the home still renders the feed's read, says the Inbox could not be read and
  // that headline triage waits, and claims no refresh state.
  await viewport(1280, 900, false);
  let failInbox = true;
  chrome.on(async (message) => {
    if (message.method !== "Fetch.requestPaused") return;
    if (failInbox) {
      await send("Fetch.fulfillRequest", { requestId: message.params.requestId, responseCode: 500,
        responseHeaders: [{ name: "Content-Type", value: "application/json" }],
        body: Buffer.from(JSON.stringify({ detail: "Simulated failure" })).toString("base64") });
    } else {
      await send("Fetch.continueRequest", { requestId: message.params.requestId });
    }
  });
  await send("Fetch.enable", { patterns: [{ urlPattern: "*/api/inbox" }] });
  await send("Page.navigate", { url: `${base}/` });
  await waitFor(`!!document.querySelector("[data-inbox-problem]")`);
  check("an Event Inbox that cannot be read: the home says so, headline triage waits, and nothing claims a last retrieval",
    await evaluate(`document.querySelector("[data-inbox-problem]").textContent.includes("The Event Inbox could not be read")
      && document.querySelector("[data-inbox-problem]").textContent.includes("Headline triage waits until it can be read again.")
      && !document.querySelector(".triage-bar") && !document.querySelector("[data-last-retrieved]")`));
  failInbox = false;
  await send("Fetch.disable");

  // 1. First screen and a first refresh.
  await load();
  check("before any refresh the empty state shows, with no counter and no Show more; the one fault line says the "
    + "publisher feeds are read on a server with accounts", await evaluate(`!!document.querySelector('[data-empty="never-refreshed"]')
      && !document.querySelector("button[data-show-more]") && !document.querySelector("[data-home-count]")
      && [...document.querySelectorAll("p[data-fault]")].map((p) => p.dataset.fault).join() === "not_read"`));
  await click("button[data-refresh]");
  await waitFor(`document.querySelectorAll(${q(FEED)}).length > 0 && !document.querySelector("button[data-refresh]").disabled`);
  check("eight rows show after the refresh", (await rows()) === 8, String(await rows()));
  check("the counter reads Showing 8 of 58 in the last 14 days", (await count()) === DEFAULT_COUNT, await count());
  const perPublisher = Object.values((await sources()).reduce((counts, name) => ({ ...counts, [name]: (counts[name] ?? 0) + 1 }),
    {}));
  check("the first eight hold at most two rows of one publisher", perPublisher.every((n) => n <= 2), q(await sources()));
  check("the header names the last retrieval of the official feeds (this server has no accounts)", await evaluate(
    `/^Last retrieved: official feeds \\d{1,2} [A-Z][a-z]{2}, \\d{2}:\\d{2} UTC$/.test(document.querySelector("[data-last-retrieved]")?.textContent.trim() ?? "")`));
  check("the first headline is on the first desktop screen", await evaluate(
    `document.querySelector(${q(FEED)}).getBoundingClientRect().top < 900`));
  check("each row offers the overview, the date, triage and Analyze", await evaluate(`[...document.querySelectorAll(${q(FEED)})]
    .every((li) => li.querySelector("a[data-headline]")?.getAttribute("href")?.startsWith("/events/") &&
      /\\d{1,2} [A-Z][a-z]{2} 2026/.test(li.querySelector("[data-published]").textContent) &&
      li.querySelector("input[data-triage]") && li.querySelector("button[data-analyze]"))`));

  // 2. Show more by key: eight more, focus on the first new row, then to the end.
  const pressesToMore = await tabTo((now) => now.tag === "button" && now.text === "Show 8 more");
  check("Show 8 more is reached by Tab", pressesToMore > 0);
  await press("Enter");
  await sleep(200);
  check("Enter on Show 8 more shows sixteen rows", (await rows()) === 16, String(await rows()));
  check("focus moves to the ninth row's title", await activeIs(
    `e.matches("[data-headline]") && e.closest("li") === document.querySelectorAll(${q(FEED)})[8]`));
  for (let i = 0; i < 10 && await evaluate(`!!document.querySelector("button[data-show-more]")`); i++) {
    await click("button[data-show-more]");
    await sleep(80);
  }
  check("Show more reaches the end and then goes away", (await rows()) === 58 &&
    !(await evaluate(`!!document.querySelector("button[data-show-more]")`)), String(await rows()));
  check("the counter reads Showing 58 of 58", (await count()) === "Showing 58 of 58 in the last 14 days, newest first",
    await count());

  // 3. Filters apply to the whole list, and a filter change returns to eight rows.
  await choose("topic", "energy");
  await sleep(150);
  check("the topic filter counts the whole list", (await count()) === "Showing 8 of 12", await count());
  check("every row shown is an energy entry", (await sources()).every((name) => name === "EIA"), q(await sources()));
  await click("button[data-show-more]");
  await sleep(100);
  check("Show more within a filter reaches its end", (await rows()) === 12 && (await count()) === "Showing 12 of 12");
  await choose("topic", "");
  await choose("publisher", "World Trade Organization");
  await sleep(150);
  check("the source filter counts the whole list", (await count()) === "Showing 8 of 12", await count());
  await choose("publisher", "");
  await sleep(150);
  check("clearing the filters returns to eight rows", (await rows()) === 8 && (await count()) === DEFAULT_COUNT);

  // 3b. Back from an entry's overview: the filter and the rows shown are kept (a reload starts afresh).
  await choose("topic", "energy");
  await sleep(150);
  await click("button[data-show-more]");
  await sleep(100);
  await evaluate(`document.querySelector(${q(`${FEED} a[data-headline]`)}).click(); true`);
  await waitFor(`!!document.querySelector(".overview-facts")`);
  await evaluate(`history.back(); true`);
  await waitFor(`document.querySelectorAll(${q(FEED)}).length > 0`);
  check("back from an overview the filter and the rows shown are kept",
    (await evaluate(`document.querySelector("select[data-filter-topic]").value`)) === "energy" && (await rows()) === 12,
    `${await evaluate(`document.querySelector("select[data-filter-topic]")?.value`)} ${await rows()}`);
  await choose("topic", "");
  await sleep(150);

  // 3c. The WTO entries carry no instant, only their day: on the home that is a readable publication date (spec 6.1),
  // "Published <day> (date only)", placed among the dated rows; no row lacks a readable date, so no line offers them.
  const dateOnly = await evaluate(`fetch("/api/inbox").then((r) => r.json()).then((view) => view.items
    .filter((item) => !item.feed_timestamp.instant_utc).map((item) => item.title))`);
  check("the many set lists its twelve WTO entries without a readable feed time", dateOnly.length === 12 &&
    dateOnly.every((title) => title.includes("WTO many")), q(dateOnly));
  check("no row lacks a readable publication date, so no line offers Show only these", !(await evaluate(
    `!!document.querySelector("p[data-undated-count]") || !!document.querySelector("button[data-undated-only]")`)));
  await choose("publisher", "World Trade Organization");
  await sleep(150);
  await click("button[data-show-more]");
  await sleep(100);
  check("under the WTO they read Published <day> (date only), with no time guessed and no First seen in its place",
    (await rows()) === 12 && await evaluate(`[...document.querySelectorAll(${q(FEED)})].every((li) =>
      /^Published \\d{1,2} Nov 2026 \\(date only\\)$/.test(li.querySelector("[data-published]").textContent) &&
      !li.querySelector("[data-first-seen]"))`));
  await choose("publisher", "");
  await sleep(150);

  // 4. The selected count and Go to triage, by key, after Show more, and with the selection filtered out.
  check("without a selection there is no selected bar", !(await evaluate(`!!document.querySelector(".home-selected")`)));
  // Measured against the list's own top, so nothing drawn above it counts as a move.
  const rowTop = (index) => evaluate(`document.querySelectorAll(${q(FEED)})[${index}].getBoundingClientRect().top -
    document.querySelector('ol[data-home-list="feed"]').getBoundingClientRect().top`);
  const listTop = () => evaluate(`document.querySelector('ol[data-home-list="feed"]').getBoundingClientRect().top`);
  const firstNotEnergy = (await sources()).findIndex((name) => name !== "EIA");
  const fourthBefore = await rowTop(3);
  const headBefore = await listTop();
  await evaluate(`document.querySelectorAll(${q(`${FEED} input[data-triage]`)})[${firstNotEnergy}].click()`);
  await sleep(100);
  check("ticking a row moves no row", Math.abs((await rowTop(3)) - fourthBefore) < 1, `${fourthBefore} -> ${await rowTop(3)}`);
  check("nothing is inserted above the list", Math.abs((await listTop()) - headBefore) < 1 && !(await evaluate(
    `document.querySelector(".home-selected").compareDocumentPosition(document.querySelector('ol[data-home-list="feed"]')) & Node.DOCUMENT_POSITION_FOLLOWING`)));
  check("the selected count is announced", await evaluate(`!!document.querySelector('.home-selected [role="status"]')`));
  check("one selection shows 1 selected and Go to triage", await evaluate(
    `document.querySelector(".home-selected")?.textContent.includes("1 selected") && !!document.querySelector("button[data-go-triage]")`));
  await click("button[data-show-more]");
  await sleep(100);
  await evaluate(`document.querySelector("article[data-page=home] h1").scrollIntoView(); document.activeElement?.blur(); true`);
  const pressesToTriage = await tabTo((now) => now.tag === "button" && now.text === "Go to triage");
  check("Go to triage is reached by Tab after Show more", pressesToTriage > 0);
  await press("Space");
  await sleep(150);
  check("Space on Go to triage focuses the triage heading", await activeIs(`e.id === "triage-title"`));
  await choose("topic", "energy");
  await sleep(150);
  const shownSelected = await evaluate(`document.querySelectorAll(${q(`${FEED}.is-selected`)}).length`);
  check("a filter can hide the selected entry", shownSelected === 0, String(shownSelected));
  check("the hidden selection is still counted, and said to stay selected", await evaluate(
    `document.querySelector(".home-selected [role=status]")?.textContent.trim() === "1 selected · 1 not shown; it stays selected for triage"`));
  await click("button[data-go-triage]");
  await sleep(150);
  check("Go to triage still focuses the heading", await activeIs(`e.id === "triage-title"`));
  await choose("topic", "");
  await sleep(150);
  for (let i = 0; i < 3; i++) { await click("button[data-show-more]"); await sleep(80); }
  await evaluate(`(() => { const row = document.querySelectorAll(${q(FEED)})[29]; row.scrollIntoView({ block: "center" });
    row.querySelector("input[data-triage]").click(); return true; })()`);
  await sleep(150);
  check("far down the list the selected bar stays in view", await evaluate(`(() => {
    const box = document.querySelector(".home-selected").getBoundingClientRect(); return box.top >= 0 && box.bottom <= innerHeight; })()`));
  await evaluate(`[...document.querySelectorAll(${q(`${FEED}.is-selected input[data-triage]`)})].forEach((box) => box.click()); true`);
  await sleep(100);

  // 5. Into analysis from a later row.
  const twelfth = await evaluate(`document.querySelectorAll(${q(FEED)})[11].querySelector("[data-headline]").textContent.trim()`);
  await evaluate(`document.querySelectorAll(${q(FEED)})[11].querySelector("button[data-analyze]").click()`);
  check("Analyze on the twelfth row fills the form's headline", await waitFor(
    `document.querySelector('.intake-form input:not([type="url"]):not([type="date"]):not([type="time"]):not([type="checkbox"])')?.value === ${q(twelfth)}`,
    5000), twelfth);

  // 6. A second refresh with two sources failing: a fault line for each, linking into the sources fold, which marks
  // both failed; the three Fed entries that left their feed are still rows (their dates lie inside the 14 days), each
  // saying where it was last seen, and the filters find them.
  await load();
  await click("button[data-refresh]");
  await waitFor(`document.querySelectorAll('p[data-fault="failed"]').length > 0`);
  const failedLines = await evaluate(`[...document.querySelectorAll("p[data-fault]")].map((p) => [p.dataset.fault,
    p.textContent.replace(/\\s*Sources and data ›\\s*$/, "").trim()])`);
  check("a fault line names each of the two failed sources, apart from the publisher feeds' line",
    q(failedLines.filter(([kind]) => kind === "failed").map(([, line]) => line.split(":")[0]).sort()) === q(["EIA", "WTO"]) &&
    failedLines.every(([kind]) => kind === "failed" || kind === "not_read"), q(failedLines));
  await evaluate(`document.querySelector('p[data-fault="failed"] a[href="#desk-sources"]').click(); true`);
  await sleep(200);
  check("its link opens Sources and data", await evaluate(`document.querySelector("#desk-sources").open`));
  check("two sources there are marked failed", await evaluate(
    `document.querySelectorAll('#desk-sources li[data-source][data-source-state="failed"]').length === 2`));
  const left = async () => evaluate(`[...document.querySelectorAll("li[data-home-item]")].filter((li) =>
    (li.querySelector('[data-detail="retrieved"]')?.textContent ?? "").endsWith("when it was last seen in its feed"))
    .map((li) => li.querySelector("[data-headline]").textContent.trim())`);
  for (let i = 0; i < 10 && await evaluate(`!!document.querySelector("button[data-show-more]")`); i++) {
    await click("button[data-show-more]");
    await sleep(80);
  }
  check("the three entries that left their feed are still rows of the feed, each saying where it was last seen",
    q(await left()) === q(["Simulated: Fed many 12", "Simulated: Fed many 13", "Simulated: Fed many 14"]), q(await left()));
  await click("#home-older > summary");
  await sleep(150);
  check("Older events lists nothing: every entry lies inside the 14 days", await evaluate(
    `document.querySelector('#home-older [data-empty="older"]')?.textContent === "Nothing older is listed."`));
  await choose("topic", "employment");
  await sleep(150);
  for (let i = 0; i < 3; i++) { await click("button[data-show-more]"); await sleep(80); }
  check("the filters apply to them", (await left()).length === 0);
  await choose("topic", "monetary-policy");
  await sleep(150);
  for (let i = 0; i < 3; i++) { await click("button[data-show-more]"); await sleep(80); }
  check("they show under their topic", (await left()).length === 3 && (await rows()) === 14, `${await rows()}`);
  await choose("topic", "");

  // 7. Phone width.
  await viewport(390, 844, true);
  await load();
  check("no horizontal scroll on a phone", await evaluate(`document.documentElement.scrollWidth <= innerWidth`),
    String(await evaluate(`document.documentElement.scrollWidth`)));
  check("the first headline is on the first phone screen", await evaluate(
    `document.querySelector(${q(`${FEED} [data-headline]`)}).getBoundingClientRect().top < 844`),
    String(await evaluate(`document.querySelector(${q(`${FEED} [data-headline]`)})?.getBoundingClientRect().top`)));
  check("each checkbox has a tap area of at least 44 by 44 px on a phone, inside the screen", await evaluate(
    `[...document.querySelectorAll(${q(`${FEED} .home-check`)})].every((label) => { const box = label.getBoundingClientRect();
      return box.width >= 44 && box.height >= 44 && box.left >= 0; })`),
    q(await evaluate(`[...document.querySelectorAll(${q(`${FEED} .home-check`)})].slice(0, 2).map((label) => {
      const box = label.getBoundingClientRect(); return [box.left, box.width, box.height]; })`)));
  const tapPoint = await evaluate(`(() => { const label = document.querySelectorAll(${q(`${FEED} .home-check`)})[1];
    label.scrollIntoView({ block: "center" });
    const box = label.getBoundingClientRect(); const input = label.querySelector("input").getBoundingClientRect();
    const x = box.left + 3, y = box.top + 3; const outside = x < input.left || y < input.top;
    return { x, y, ok: outside && label.contains(document.elementFromPoint(x, y)) }; })()`);
  const tap = async ({ x, y }) => {
    await send("Input.dispatchMouseEvent", { type: "mousePressed", x, y, button: "left", clickCount: 1 });
    await send("Input.dispatchMouseEvent", { type: "mouseReleased", x, y, button: "left", clickCount: 1 });
    await sleep(120);
  };
  await tap(tapPoint);
  check("a tap near the edge of that area, off the box itself, ticks the entry", tapPoint.ok && await evaluate(
    `document.querySelectorAll(${q(FEED)})[1].classList.contains("is-selected")`), q(tapPoint));
  await tap(tapPoint);
  check("a second tap there unticks it", !(await evaluate(`document.querySelectorAll(${q(FEED)})[1].classList.contains("is-selected")`)));
  await click("button[data-show-more]");
  await sleep(150);
  check("Show more works on a phone", (await rows()) === 16, String(await rows()));

  // 8. Nothing left the local server, and the page logged no error.
  const outside = chrome.requests.filter((request) => !request.url.startsWith(base) && !request.url.startsWith("data:") &&
    !request.url.startsWith("about:"));
  check("no request left the local server", outside.length === 0, q(outside.slice(0, 3)));
  // Step 0's simulated 500 is logged by Chrome as a failed resource; it is the only error allowed.
  const errors = chrome.errors.filter((error) => !(error.url.endsWith("/api/inbox") && error.text.includes("500")));
  check("the page logged no error", errors.length === 0, q(errors.slice(0, 3)));
  chrome.close();
} finally {
  for (const child of children) child.kill();
  await sleep(300);
  rmSync(root, { recursive: true, force: true, maxRetries: 5 });
}
const failed = results.filter((ok) => !ok).length;
console.log(`${results.length - failed}/${results.length} passed`);
process.exit(failed ? 1 : 0);
