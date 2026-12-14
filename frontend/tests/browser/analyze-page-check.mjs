// Browser check for Analyze an event on its own page, /events/analyze, reached from the Events home (/), in one headless
// Chrome against tests/review_browser_server.py with --simulated-feeds many (58 SYNTHETIC entries, then a refresh in
// which two feeds fail and three Fed entries leave their feed), the Desk's clock on 18 Nov 2026 (the home's 14-day
// window holds every entry) and --simulated-triage (an in-process fake; no network). The launcher's synthetic drafts
// stand in for saved drafts. It checks: the home holds no form, and Analyze an event is the Events row's item after
// Feed; that link opens an empty form, with the saved drafts and the way back, "← Events" to /; Analyze on an entry, on
// a retained entry and in the triage results opens the form with that entry, read again by its id after a reload; a
// missing or malformed entry id; leaving with unsaved edits asks first, by the link, the nav bar and Back; the way back
// restores the filters (after Back, and the region by "← Events"), the rows shown and the selection, and focuses the
// entry left from; old draft addresses forward with their whole query; and the same journeys at a phone width. Nothing
// leaves the local server.
//
//   cd frontend; npm run build; npm run test:browser:analyze-page
import { spawn } from "node:child_process";
import { existsSync, mkdirSync, mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { freePort, sleep, startChrome } from "./metals-kit.mjs";

const repo = resolve(dirname(fileURLToPath(import.meta.url)), "../../..");
const python = process.env.SECOND_ORDER_PYTHON ?? "python";
if (!existsSync(join(repo, "frontend/dist/index.html"))) throw new Error("Build the client first: npm run build");

const root = mkdtempSync(join(tmpdir(), "second-order-analyze-page-"));
const served = join(root, "served");
mkdirSync(served);
const children = [];
const results = [];
const check = (name, ok, detail = "") => {
  results.push(ok);
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}${detail && !ok ? `  (${detail})` : ""}`);
};
const q = JSON.stringify;
const HEADLINE = `.intake-form input:not([type="url"]):not([type="date"]):not([type="time"]):not([type="checkbox"])`;
const LEAVE_QUESTION = "Discard your unsaved edits to Analyze an event?";
const CLOCK = "2026-11-18T12:00:00+00:00";  // The Desk's clock: the entries run back from 16 Nov 18:00 UTC.

try {
  const port = await freePort();
  const base = `http://127.0.0.1:${port}`;
  const server = spawn(python, [join(repo, "tests/review_browser_server.py"), "--root", served, "--port", String(port),
    "--simulated-feeds", "many", "--simulated-triage", "--desk-clock", CLOCK], { cwd: repo, stdio: ["ignore", "inherit", "inherit"] });
  children.push(server);
  let started = false;
  for (let i = 0; i < 300 && !started; i++) {
    try { started = (await fetch(`${base}/api/inbox`)).ok; } catch { await sleep(200); }
  }
  if (!started) throw new Error("The review server did not start.");

  const chrome = await startChrome({ profile: join(root, "chrome"), children });
  const { send, evaluate, waitFor, press, tabTo, on } = chrome;
  await send("Page.enable");
  await send("Runtime.enable");
  await send("Network.enable");
  await send("Log.enable");
  // window.confirm: answered from `answer`, each question recorded.
  let answer = false;
  const questions = [];
  on(async (message) => {
    if (message.method !== "Page.javascriptDialogOpening") return;
    questions.push(message.params.message);
    await send("Page.handleJavaScriptDialog", { accept: message.params.type === "beforeunload" ? true : answer });
  });
  const viewport = (width, height, mobile) =>
    send("Emulation.setDeviceMetricsOverride", { width, height, deviceScaleFactor: 1, mobile });
  const FEED = `ol[data-home-list="feed"] > li[data-home-item]`;
  const homeReady = `!!document.querySelector('article[data-page="home"] #desk-sources')
    && !!document.querySelector('article[data-page="home"] [data-home-count]')`;
  const open = async (path, ready = homeReady) => {
    await send("Page.navigate", { url: `${base}${path}` });
    await waitFor(ready);
  };
  const path = () => evaluate(`location.pathname + location.search`);
  const rows = () => evaluate(`document.querySelectorAll(${q(FEED)}).length`);
  const line = () => evaluate(`document.querySelector("[data-count-line]")?.textContent.trim() ?? ""`);
  const click = (selector) => evaluate(`(() => { const e = document.querySelector(${q(selector)}); if (!e) return false;
    e.click(); return true; })()`);
  const choose = (name, value) => evaluate(`(() => { const s = document.querySelector('select[data-filter-${name}]');
    const setter = Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, "value").set; setter.call(s, ${q(value)});
    s.dispatchEvent(new Event("change", { bubbles: true })); return true; })()`);
  const headline = () => evaluate(`document.querySelector(${q(HEADLINE)})?.value ?? null`);
  const formReady = `!!document.querySelector(".intake-form") && !document.querySelector(".analyze-entry-state.is-loading")`;
  const rowTitle = (index) => evaluate(`document.querySelectorAll(${q(FEED)})[${index}].querySelector("[data-headline]")
    .textContent.trim()`);
  const rowId = (index) => evaluate(`document.querySelectorAll(${q(FEED)})[${index}].dataset.homeItem`);
  const analyzeRow = (index) => evaluate(`document.querySelectorAll(${q(FEED)})[${index}]
    .querySelector("button[data-analyze]").click(); true`);
  const focusedRow = () => evaluate(`(() => { const e = document.activeElement; const li = e?.closest("li[data-home-item]");
    return e?.matches("button[data-analyze]") && li ? li.dataset.homeItem : null; })()`);
  const inView = (id) => evaluate(`(() => { const li = document.querySelector('li[data-home-item=${q(id)}]');
    if (!li) return false; const box = li.getBoundingClientRect(); return box.top >= 0 && box.bottom <= innerHeight; })()`);
  const typeText = (selector, text) => evaluate(`(() => { const e = document.querySelector(${q(selector)});
    const proto = e instanceof HTMLTextAreaElement ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
    Object.getOwnPropertyDescriptor(proto, "value").set.call(e, ${q(text)});
    e.dispatchEvent(new Event("input", { bubbles: true })); return true; })()`);
  const showMore = async (times) => {
    for (let i = 0; i < times; i++) { await click("button[data-show-more]"); await sleep(80); }
  };

  // 1. The Events home holds the feed and no form; Analyze an event is the Events row's second item, not a link beside
  // the home's title.
  await viewport(1280, 900, false);
  await open("/");
  await click("button[data-refresh]");
  await waitFor(`document.querySelectorAll(${q(FEED)}).length > 0 && !document.querySelector("button[data-refresh]").disabled`);
  check("the Events home has no form and no drafts", await evaluate(
    `!document.querySelector(".intake-form") && !document.querySelector("#drafts-title") && !document.querySelector("#event-intake-title")`));
  check("the home has no Analyze an event link beside its title; the Events row offers it, after Feed", await evaluate(`(() => {
    const items = [...document.querySelectorAll("nav.site-subnav a")];
    return !document.querySelector('article[data-page="home"] a[href="/events/analyze"]') && items[0]?.textContent.trim() === "Feed"
      && items[1]?.textContent.trim() === "Analyze an event" && items[1].getAttribute("href") === "/events/analyze"; })()`));
  // A Ctrl-click (a new tab) leaves this tab where it is, and leaves no note to be restored later. The capturing
  // listener cancels the browser's own new tab; the app's handler still sees the click.
  check("a Ctrl-click on Analyze an event leaves no return note in this tab", await evaluate(`(() => {
    const cancel = (event) => event.preventDefault(); window.addEventListener("click", cancel, true);
    document.querySelector('nav.site-subnav a[href="/events/analyze"]').dispatchEvent(new MouseEvent("click", { bubbles: true,
      cancelable: true, ctrlKey: true, button: 0 }));
    window.removeEventListener("click", cancel, true);
    return sessionStorage.getItem("second-order:events-home-return") === null && location.pathname === "/"; })()`));

  // 2. By key: the link opens an empty form, with the drafts and a way back.
  await evaluate(`window.scrollTo(0, 0); document.querySelector("nav.site-nav a")?.focus(); true`);  // Tab from the top bar.
  // The Events row sets its links in capitals (CSS), which innerText returns.
  const presses = await tabTo((now) => now.tag === "a" && now.text.toLowerCase() === "analyze an event");
  check("Analyze an event is reached by Tab from the top bar", presses > 0);
  await press("Enter");
  await waitFor(formReady);
  check("it opens /events/analyze with an empty form", (await path()) === "/events/analyze" && (await headline()) === "",
    `${await path()} ${q(await headline())}`);
  check("the page offers the saved drafts and a link back, ← Events, to /", await evaluate(
    `!!document.querySelector("#drafts-title") && document.querySelector("a.analyze-back")?.getAttribute("href") === "/" &&
     document.querySelector("a.analyze-back").textContent.trim() === "← Events"`));
  check("the page is titled Analyze an event", await evaluate(`document.title.startsWith("Analyze an event")`));
  check("Events is the current section and Analyze an event its current item", await evaluate(`(() => {
    const section = document.querySelector('nav.site-nav a[aria-current="page"]');
    const item = document.querySelector('nav.site-subnav a[aria-current="page"]');
    return section?.textContent.trim() === "Events" && item?.textContent.trim() === "Analyze an event"
      && item.getAttribute("href") === "/events/analyze"; })()`));
  await click("a.analyze-back");
  await waitFor(homeReady);
  check("the link back returns to the home at its first eight rows", (await path()) === "/" && (await rows()) === 8);

  // 3. From an entry deep in the list, with a selection: the form is filled from it, and a reload keeps it.
  await showMore(2);
  await evaluate(`document.querySelectorAll(${q(`${FEED} input[data-triage]`)})[2].click(); true`);
  await sleep(80);
  const chosenTitle = await rowTitle(19);
  const chosenId = await rowId(19);
  await analyzeRow(19);
  await waitFor(`!!document.querySelector(${q(HEADLINE)})?.value`);
  check("Analyze on the twentieth row opens the form at that entry's address",
    (await path()) === `/events/analyze?inbox=${encodeURIComponent(chosenId)}`, await path());
  check("the form is filled from that entry", (await headline()) === chosenTitle, `${await headline()} vs ${chosenTitle}`);
  await send("Page.reload");
  await waitFor(`!!document.querySelector(${q(HEADLINE)})?.value`);
  check("after a reload the entry is read again by its id", (await headline()) === chosenTitle, String(await headline()));
  const origin = await evaluate(`(() => { const box = document.querySelector(".intake-origin"); if (!box) return null;
    const style = getComputedStyle(box);
    return { display: style.display, border: style.borderTopStyle, width: style.borderTopWidth }; })()`);
  check("loaded directly, the form draws the entry's origin box from its own stylesheet (intake.css)",
    origin !== null && origin.display === "grid" && origin.border === "solid" && origin.width === "1px", q(origin));

  // 4. Leaving with unsaved edits asks first: the link back, the nav bar and Back; staying keeps everything.
  await typeText(".intake-form textarea", "Synthetic published text typed by the check.");
  await sleep(80);
  answer = false;
  questions.length = 0;
  await click("a.analyze-back");
  await sleep(200);
  check("the link back asks before discarding unsaved edits", questions.includes(LEAVE_QUESTION), q(questions));
  check("staying keeps the address and the edits", (await path()).startsWith("/events/analyze?inbox=") &&
    (await evaluate(`document.querySelector(".intake-form textarea").value`)).startsWith("Synthetic published"));
  questions.length = 0;
  await click('nav.site-nav a[href="/sectors"]');
  await sleep(200);
  check("the nav bar asks too", questions.includes(LEAVE_QUESTION) && (await path()).startsWith("/events/analyze"), q(questions));
  questions.length = 0;
  await evaluate(`history.back(); true`);
  await sleep(300);
  check("Back asks too, and staying puts the address back", questions.includes(LEAVE_QUESTION) &&
    (await path()).startsWith("/events/analyze?inbox="), `${q(questions)} ${await path()}`);
  answer = true;
  await click("a.analyze-back");
  await waitFor(homeReady);
  await sleep(300);

  // 5. The way back restores the place, after the reload above: rows shown, selection, the entry focused and in view.
  check("back on the home, the rows shown are restored", (await rows()) === 24 &&
    (await line()) === "Showing 24 of 58 in the last 14 days, newest first", `${await rows()} ${await line()}`);
  check("the selection is restored", await evaluate(`document.querySelector(".home-selected")?.textContent.includes("1 selected")`));
  check("the entry left from has focus and is in view", (await focusedRow()) === chosenId && await inView(chosenId),
    String(await focusedRow()));

  // 6. Filters, restored after Back and by ← Events.
  await evaluate(`document.querySelector(${q(`${FEED}.is-selected input[data-triage]`)})?.click(); true`);
  await choose("topic", "energy");
  await sleep(150);
  const energyId = await rowId(1);
  await analyzeRow(1);
  await waitFor(`!!document.querySelector(${q(HEADLINE)})?.value`);
  await evaluate(`history.back(); true`);
  await waitFor(homeReady);
  await sleep(300);
  check("after Back the topic filter is restored", (await evaluate(`document.querySelector("select[data-filter-topic]").value`)) === "energy" &&
    (await line()) === "Showing 8 of 12" && (await focusedRow()) === energyId, `${await line()} ${await focusedRow()}`);
  await choose("topic", "");
  await sleep(150);
  await click('button[data-region="us"]');
  await waitFor(`location.search === "?region=us"`);
  const usLine = await line();
  const usId = await rowId(2);
  await analyzeRow(2);
  await waitFor(`!!document.querySelector(${q(HEADLINE)})?.value`);
  await click("a.analyze-back");
  await waitFor(homeReady);
  await sleep(300);
  check("by ← Events, the region quick filter comes back, with the address and the entry left from focused",
    (await path()) === "/?region=us" && (await line()) === usLine && usLine.startsWith("Showing 8 of 34 attributed to the U.S.")
    && (await focusedRow()) === usId, `${await path()} ${await line()} ${await focusedRow()}`);
  await click("button[data-all-regions]");
  await waitFor(`location.search === ""`);

  // 7. A missing or malformed entry id: a line says so, and the form starts empty.
  await open("/events/analyze?inbox=fed-monetary%3A0000000000000000dead", `!!document.querySelector(".analyze-entry-state:not(.is-loading)")`);
  check("an entry no longer held: a line says so and the form is empty", await evaluate(
    `document.querySelector(".analyze-entry-state").textContent.includes("not held")`) && (await headline()) === "");
  await open("/events/analyze?inbox=%3Cscript%3E", formReady);
  check("a malformed entry id is ignored: the form is empty and nothing is read", (await headline()) === "" &&
    !(await evaluate(`!!document.querySelector(".analyze-entry-state")`)));

  // 8. A retained entry (left its feed in the second refresh; still inside the 14 days, so a row of the feed): Analyze
  // opens the form with it, and the way back focuses it. (The way back into an open Older events is
  // events-home-check's step 13.)
  await open("/");
  await click("button[data-refresh]");
  await waitFor(`!!document.querySelector('p[data-fault="failed"]')`);
  await showMore(7);
  const retained = await evaluate(`(() => { const li = [...document.querySelectorAll(${q(FEED)})].find((one) =>
    (one.querySelector('[data-detail="retrieved"]')?.textContent ?? "").endsWith("when it was last seen in its feed"));
    return li ? { id: li.dataset.homeItem, title: li.querySelector("[data-headline]").textContent.trim() } : null; })()`);
  await evaluate(`document.querySelector('li[data-home-item=${q(retained?.id ?? "")}] button[data-analyze]').click(); true`);
  await waitFor(`!!document.querySelector(${q(HEADLINE)})?.value`);
  check("Analyze on a retained entry opens the form with it", !!retained && (await headline()) === retained.title,
    q(retained));
  await click("a.analyze-back");
  await waitFor(homeReady);
  await sleep(300);
  check("back on the home, the retained entry has focus and is in view", (await focusedRow()) === retained?.id &&
    await inView(retained?.id ?? ""), String(await focusedRow()));

  // 9. The triage results: Analyze this event opens the form; the selection survives the round trip.
  await open("/");
  await evaluate(`[...document.querySelectorAll(${q(`${FEED} input[data-triage]`)})].slice(0, 2).forEach((box) => box.click()); true`);
  await sleep(100);
  await click("button[data-go-triage]");
  await click(".triage-preview");
  await waitFor(`!!document.querySelector(".triage-plan")`);
  await click(".triage-confirm input");
  await click(".triage-approve");
  await waitFor(`!!document.querySelector(".triage-results .triage-analyze:not([disabled])")`, 15000);
  const triagedTitle = await evaluate(`document.querySelector(".triage-results .triage-row .triage-row-title").textContent`);
  await click(".triage-results .triage-analyze:not([disabled])");
  await waitFor(`!!document.querySelector(${q(HEADLINE)})?.value`);
  check("Analyze this event in the triage results opens the form with that entry", (await headline()) === triagedTitle &&
    (await path()).startsWith("/events/analyze?inbox="), `${await headline()} vs ${triagedTitle}`);
  await click("a.analyze-back");
  await waitFor(homeReady);
  await sleep(300);
  check("back on the home, the two entries are still selected for triage", await evaluate(
    `document.querySelector(".home-selected")?.textContent.includes("2 selected")`));
  check("the triage results are open again, read from the saved records, with no new request",
    await waitFor(`document.querySelectorAll(".triage-results .triage-row").length === 2`) &&
    (await evaluate(`(document.querySelector(".triage-message")?.textContent ?? "")`)) === "" &&
    !(await evaluate(`!!document.querySelector(".triage-approve")`)), String(await evaluate(`document.querySelectorAll(".triage-results .triage-row").length`)));
  check("the result row left from has focus", await waitFor(`document.activeElement?.matches(".triage-analyze") &&
    document.activeElement.closest(".triage-row")?.querySelector(".triage-row-title")?.textContent === ${q(triagedTitle)}`));

  // 10. Old draft addresses forward with their whole query and open the draft.
  const draftId = await evaluate(`fetch("/api/drafts").then((r) => r.json()).then((index) => index.drafts[0].id)`);
  await open(`/events?draft=${draftId}&from=%2Fanalyses`, `location.pathname === "/events/analyze" && !!document.querySelector("#draft-review-panel")`);
  check("/events?draft= forwards to the Analyze an event page with its whole query",
    (await path()) === `/events/analyze?draft=${draftId}&from=%2Fanalyses`, await path());
  check("the forwarded draft is open for review, with its way back to My analyses", await evaluate(
    `!!document.querySelector("#draft-review-panel") && [...document.querySelectorAll("a")].some((a) => a.textContent.includes("Back to My analyses"))`));
  await open(`/?draft=${draftId}`, `location.pathname === "/events/analyze" && !!document.querySelector("#draft-review-panel")`);
  check("the oldest form, /?draft=, forwards there too", (await path()) === `/events/analyze?draft=${draftId}`, await path());

  // 11. A phone: the Events row's link, the form from an entry, and the way back.
  await viewport(390, 844, true);
  await open("/");
  check("on a phone, Analyze an event is on the first screen", await evaluate(`(() => {
    const box = document.querySelector('nav.site-subnav a[href="/events/analyze"]').getBoundingClientRect();
    return box.top >= 0 && box.bottom <= innerHeight; })()`));
  const phoneId = await rowId(3);
  await analyzeRow(3);
  await waitFor(`!!document.querySelector(${q(HEADLINE)})?.value`);
  check("on a phone, the form opens with no sideways scroll and the way back on the first screen", await evaluate(`(() => {
    const back = document.querySelector("a.analyze-back").getBoundingClientRect();
    return document.documentElement.scrollWidth <= innerWidth && back.top >= 0 && back.bottom <= innerHeight; })()`));
  check("on a phone, the way back is at least 44 px tall to tap", await evaluate(
    `document.querySelector("a.analyze-back").getBoundingClientRect().height >= 44`),
    String(await evaluate(`document.querySelector("a.analyze-back").getBoundingClientRect().height`)));
  await click("a.analyze-back");
  await waitFor(homeReady);
  await sleep(300);
  check("on a phone, the way back focuses the entry left from, in view", (await focusedRow()) === phoneId && await inView(phoneId),
    String(await focusedRow()));
  check("on a phone, the home has no sideways scroll", await evaluate(`document.documentElement.scrollWidth <= innerWidth`));

  // 12. Nothing left the local server, and the page logged no error.
  const outside = chrome.requests.filter((request) => !request.url.startsWith(base) && !request.url.startsWith("data:") &&
    !request.url.startsWith("about:"));
  check("no request left the local server", outside.length === 0, q(outside.slice(0, 3)));
  check("the page logged no error", chrome.errors.length === 0, q(chrome.errors.slice(0, 3)));
  chrome.close();
} finally {
  for (const child of children) child.kill();
  await sleep(300);
  rmSync(root, { recursive: true, force: true, maxRetries: 5 });
}
const failed = results.filter((ok) => !ok).length;
console.log(`${results.length - failed}/${results.length} passed`);
process.exit(failed ? 1 : 0);
