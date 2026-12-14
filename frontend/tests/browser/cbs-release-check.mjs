// Browser check for the CBS release rows of the Events home (spec 2026-12-03 events-freshness-cbs-cpi, 2.3, 2.5, 2.8
// criteria 7 to 11), in one headless Chrome against tests/review_browser_server.py --home-world synthetic --cbs synthetic
// with the Desk's clock at 2031-07-18T12:00Z, signed in as the SYNTHETIC administrator. The world is SYNTHETIC: three
// retrievals below root/cbs written by cbs_cpi.refresh over a fake network (months 2031-04, 2031-05, 2031-06 on the
// fictional base "Average 2030"; 2031-05 is 117.4, then 117.5 on 16 Jul, then 117.4 again on 17 Jul) and one release
// record for 2031-06 (196/2031, dated 15 Jul 2031). The same steps run at 1280 and at 390 px. Nothing leaves the local
// server. Screenshots go to the run's temp folder, and are copied to the folder named by SECOND_ORDER_SHOTS when set.
//
//   cd frontend; npm run build; npm run test:browser:cbs-release
import { spawn } from "node:child_process";
import { copyFileSync, existsSync, mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { freePort, sleep, startChrome } from "./metals-kit.mjs";

const repo = resolve(dirname(fileURLToPath(import.meta.url)), "../../..");
const python = process.env.SECOND_ORDER_PYTHON ?? "python";
if (!existsSync(join(repo, "frontend/dist/index.html"))) throw new Error("Build the client first: npm run build");

const PASSWORD = "synthetic-admin-pass";  // tests/account_fakes.py: a test value.
const CLOCK = "2031-07-18T12:00:00+00:00";
const PRODUCT = "מדד המחירים לצרכן - כללי (קוד 120010)";
const LICENCE_URL = "https://www.cbs.gov.il/he/Pages/%D7%A8%D7%99%D7%A9%D7%99%D7%95%D7%9F-%D7%A9%D7%99%D7%9E%D7%95%D7%A9.aspx";
const REQUEST = "https://api.cbs.gov.il/index/data/price?id=120010&format=json&download=false&lang=en&coef=false&last=3";
const DOCUMENT_URL = "https://www.cbs.gov.il/he/mediarelease/Madad/DocLib/2031/196/10_31_196b.pdf";
const SOURCE_LINE = "CBS: Consumer Price Index – General (120010)";
// The credit's template (spec 2.2), written here from the spec and not from the client's constants.
const credit = (day) => `הלשכה המרכזית לסטטיסטיקה (הלמ"ס), ${PRODUCT}, (${day}), ניתן לצפייה באתר: קישור למידע `
  + 'מועתק ומופץ כמות שהוא – as is – על פי רישיון שימוש של הלמ"ס בכתובת אתר האינטרנט תנאי השימוש.';
// Details' retrievals (spec 2.3): the month's first, the version's own, and the last that still held it.
const retrievals = (version) => `first retrieved 15 Jul 2031, 06:02 UTC · this version retrieved ${version}, 06:02 UTC · `
  + "last held by the retrieval of 17 Jul 2031, 06:02 UTC";
const ROWS = {  // index month -> what its row says
  "2031-04": { title: "Consumer Price Index – General, April 2031: 116.8 (base: Average 2030)", day: "15/07/2031",
    dates: "Index month April 2031 · No CBS release document held · Placed by its first retrieval here: 15 Jul 2031, 06:02 UTC",
    info: null, changed: null, version: "version 1 of 1", retrievals: retrievals("15 Jul 2031") },
  "2031-05": { title: "Consumer Price Index – General, May 2031: 117.4 (base: Average 2030)", day: "17/07/2031",
    dates: "Index month May 2031 · No CBS release document held · Placed by its first retrieval here: 15 Jul 2031, 06:02 UTC",
    info: null, changed: "Changed at the source: 117.5 (retrieved 16 Jul 2031) → 117.4 (retrieved 17 Jul 2031).",
    version: "version 3 of 3", retrievals: retrievals("17 Jul 2031") },
  "2031-06": { title: "Consumer Price Index – General, June 2031: 117.9 (base: Average 2030)", day: "15/07/2031",
    dates: "Index month June 2031 · CBS release dated 15 Jul 2031 (196/2031) · Placed by its first retrieval here: 15 Jul 2031, 06:02 UTC",
    info: DOCUMENT_URL, changed: null, version: "version 1 of 1", retrievals: retrievals("15 Jul 2031") },
};
const APPROVAL = /approv|permit|endors|authori[sz]ed|אישר|אושר|מאשר/i;
const ABOUT_CBS = /CBS|Central Bureau|הלמ"ס|הלשכה המרכזית/;

const root = mkdtempSync(join(tmpdir(), "second-order-cbs-release-"));
const served = join(root, "served");
const shots = join(root, "shots");
mkdirSync(served);
mkdirSync(shots);
const children = [];
const results = [];
const check = (name, ok, detail = "") => {
  results.push(ok);
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}${detail && !ok ? `  (${detail})` : ""}`);
};
const q = JSON.stringify;

try {
  const port = await freePort();
  const base = `http://127.0.0.1:${port}`;
  children.push(spawn(python, [join(repo, "tests/review_browser_server.py"), "--root", served, "--port", String(port),
    "--home-world", "synthetic", "--accounts", "synthetic", "--desk-clock", CLOCK, "--cbs", "synthetic"],
  { cwd: repo, stdio: ["ignore", "inherit", "inherit"] }));
  let started = false;
  for (let i = 0; i < 300 && !started; i++) {
    try { started = (await fetch(`${base}/api/session`)).status < 500; } catch { await sleep(200); }
  }
  if (!started) throw new Error("The review server did not start.");

  const chrome = await startChrome({ profile: join(root, "chrome"), children });
  const { send, evaluate, waitFor } = chrome;
  await send("Page.enable");
  await send("Runtime.enable");
  await send("Network.enable");
  await send("Log.enable");
  const click = (selector) => evaluate(`(() => { const e = document.querySelector(${q(selector)}); if (!e) return false;
    e.click(); return true; })()`);
  const setValue = (selector, value) => evaluate(`(() => { const e = document.querySelector(${q(selector)}); if (!e) return false;
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value").set.call(e, ${q(value)});
    e.dispatchEvent(new Event("input", { bubbles: true })); e.dispatchEvent(new Event("change", { bubbles: true }));
    return true; })()`);
  const homeReady = `!!document.querySelector('article[data-page="home"] #desk-sources')`;
  const open = async (path) => {
    await send("Page.navigate", { url: `${base}${path}` });
    await waitFor(homeReady);
    await sleep(300);
  };
  /** Take the page (or a part of it, by selector) as a PNG into the temp folder. */
  const shoot = async (name, selector) => {
    const box = await evaluate(`(() => { const e = document.querySelector(${q(selector ?? "body")}); const r = e.getBoundingClientRect();
      return { x: Math.max(0, r.left + scrollX - 8), y: Math.max(0, r.top + scrollY - 8), width: Math.min(r.width + 16, innerWidth),
      height: Math.min(r.height + 16, 2600) }; })()`);
    const image = await send("Page.captureScreenshot", { format: "png", captureBeyondViewport: true,
      clip: { ...box, scale: 1 } });
    const file = join(shots, `${name}.png`);
    writeFileSync(file, Buffer.from(image.data, "base64"));
    if (process.env.SECOND_ORDER_SHOTS) {
      mkdirSync(process.env.SECOND_ORDER_SHOTS, { recursive: true });
      copyFileSync(file, join(process.env.SECOND_ORDER_SHOTS, `${name}.png`));
    }
  };
  /** One CBS row's parts, by its index month. */
  const rowOf = (period) => evaluate(`(() => {
    const li = document.querySelector('li[data-release$=":${period}"]');
    if (!li) return null;
    const part = (selector) => li.querySelector(selector)?.textContent.trim() ?? null;
    const links = [...li.querySelectorAll("[data-release-credit] a")].map((a) => a.getAttribute("href"));
    const open = li.querySelector("[data-open-source]");
    const details = li.querySelector("details");
    return { id: li.dataset.release, title: part("[data-headline]")?.replace(/\\s*↗$/, ""), source: part("[data-row-source]"),
      figures: part("[data-release-figures]"), changed: part("[data-release-changed]"), dates: part("[data-release-dates]"),
      credit: part("[data-release-credit]"), links, text: li.textContent, hasChanged: !!li.querySelector("[data-release-changed]"),
      detailsText: details?.textContent ?? "", detailsOpen: details?.open ?? null, document: part('[data-detail="document"]'),
      answer: part('[data-detail="answer"]'), publication: part('[data-detail="publication"]'),
      triage: !!li.querySelector("input[data-triage], button[data-analyze], a[data-follow]"),
      overflow: li.scrollWidth > li.clientWidth + 1, openHeight: open ? Math.round(open.getBoundingClientRect().height) : 0,
      openHref: open?.getAttribute("href") ?? null, headlineHref: li.querySelector("[data-headline]")?.getAttribute("href") ?? null };
  })()`);
  const releaseIds = () => evaluate(`[...document.querySelectorAll("li[data-release]")].map((li) => li.dataset.release)`);
  const inFeed = () => evaluate(`[...document.querySelectorAll("li[data-release]")].filter((li) => !li.closest("#home-older"))
    .map((li) => li.dataset.release.slice(-7))`);

  await send("Page.navigate", { url: `${base}/sign-in` });
  await waitFor(`!!document.querySelector(".shell-form")`, 15000);
  await setValue('.shell-form input[name="username"]', "admin");
  await setValue('.shell-form input[name="password"]', PASSWORD);
  await click(".shell-form button[type=submit]");
  await waitFor(`!!document.querySelector(".admin-bar")`, 15000);

  for (const [width, mobile] of [[1280, false], [390, true]]) {
    const at = `${width}: `;
    await send("Emulation.setDeviceMetricsOverride", { width, height: mobile ? 812 : 900, deviceScaleFactor: mobile ? 2 : 1, mobile });

    // The Israel filter lists the three CBS rows, newest month first (one retrieval first held all three: R8); the
    // U.S. filter none of them.
    await open("/?region=il");
    const israel = await inFeed();
    check(`${at}the Israel filter lists the three CBS rows, newest month first`,
      JSON.stringify(israel) === q(["2031-06", "2031-05", "2031-04"]), q(israel));
    await shoot(`cbs-rows-${width}`, "#home-feed");
    await open("/?region=us");
    check(`${at}the U.S. filter lists none of them`, (await releaseIds()).length === 0, q(await releaseIds()));
    await open("/?region=il");

    for (const [period, want] of Object.entries(ROWS)) {
      const row = await rowOf(period);
      const name = `${at}${period} `;
      check(`${name}row is there, with its headline and its figures`, row !== null && row.title === want.title
        && row.figures?.startsWith("Monthly change ") && row.figures.endsWith("(CBS's figures)"), q(row));
      if (row === null) continue;
      check(`${name}meta line names the official release and CBS, statistical release`, /^Official release\s+CBS · statistical release$/
        .test(row.source ?? ""), q(row.source));
      check(`${name}three dates apart`, row.dates === want.dates, q(row.dates));
      check(`${name}Changed line ${want.changed === null ? "absent" : "as written"}`,
        want.changed === null ? !row.hasChanged : row.changed === want.changed, q(row.changed));
      check(`${name}says "${want.version}" in its Details`, row.answer?.includes(want.version) ?? false, q(row.answer));
      check(`${name}Details names the first retrieval, this version's own and the last that held it`,
        row.answer?.endsWith(`${want.version} · ${want.retrievals}`) ?? false, q(row.answer));
      check(`${name}Details: the API's answer states no publication date`, row.publication === "The API's answer states no publication date.",
        q(row.publication));
      check(`${name}no row text says Published`, !/Published/.test(row.text));
      check(`${name}no triage, Analyze or Follow`, !row.triage);
      check(`${name}rendered credit equals the template`, row.credit === credit(want.day), q(row.credit));
      check(`${name}credit links: information, then the licence`, row.links.length === 2
        && row.links[0] === (want.info ?? REQUEST) && row.links[1] === LICENCE_URL, q(row.links));
      check(`${name}Details holds the request, ${want.info ? "the document" : "no document"}`,
        row.detailsText.includes(REQUEST) && (want.info
          ? row.document?.startsWith("CBS release 196/2031 dated 15 Jul 2031 · ") && row.document.includes(DOCUMENT_URL.replace("https://", ""))
          : row.document === "No CBS release document is held."), q(row.document));
      check(`${name}Details is closed on load`, row.detailsOpen === false);
      check(`${name}Open source goes to the information address`, row.openHref === (want.info ?? REQUEST)
        && row.headlineHref === row.openHref, q([row.openHref, row.headlineHref]));
      if (mobile) {
        check(`${name}no horizontal overflow in the row`, !row.overflow);
        check(`${name}Open source is at least 44 px high`, row.openHeight >= 44, String(row.openHeight));
      }
    }
    if (mobile) {
      check(`${at}the page has no sideways scroll`, await evaluate(`document.documentElement.scrollWidth <= innerWidth`));
    }

    // Details opened, and the fold.
    await click('li[data-release$=":2031-06"] details > summary');
    await sleep(250);
    const opened = await rowOf("2031-06");
    check(`${at}Details opens on its summary`, opened.detailsOpen === true);
    await evaluate(`document.querySelector('li[data-release$=":2031-06"]').scrollIntoView(); true`);
    await shoot(`cbs-2031-06-details-${width}`, 'li[data-release$=":2031-06"]');
    await click("#desk-sources > summary");
    await waitFor(`document.querySelector("#desk-sources")?.open === true`);
    const fold = await evaluate(`[...document.querySelectorAll("#desk-sources li[data-source]")].map((li) => li.textContent.replace(/\\s+/g, " ").trim())`);
    check(`${at}the Sources and data fold lists the CBS line`, fold.some((line) => line.includes(SOURCE_LINE)), q(fold));
    await shoot(`cbs-sources-fold-${width}`, "#desk-sources");
    // No sentence on the page says CBS approved, permitted or endorsed anything.
    await evaluate(`document.querySelectorAll("details").forEach((d) => { d.open = true; }); true`);
    const sentences = await evaluate(`[...document.querySelectorAll("p, li, span, summary")].map((e) => e.textContent.trim())
      .filter((text) => text.length < 600)`);
    const bad = sentences.filter((text) => ABOUT_CBS.test(text) && APPROVAL.test(text));
    check(`${at}no word on the page says CBS approved, permitted or endorsed anything`, bad.length === 0, q(bad.slice(0, 3)));
  }

  const outside = chrome.requests.filter((request) => !request.url.startsWith(base) && !request.url.startsWith("data:")
    && !request.url.startsWith("about:"));
  check("no request left the local server", outside.length === 0, q(outside.slice(0, 3)));
  const writes = chrome.requests.filter((request) => request.method !== "GET" && !request.url.includes("/api/session"));
  check("the page sent only GET requests after signing in", writes.length === 0, q(writes.slice(0, 3)));
  check("the page logged no error", chrome.errors.length === 0, q(chrome.errors.slice(0, 3)));
  chrome.close();
} finally {
  for (const child of children) child.kill();
  await sleep(300);
  if (process.env.SECOND_ORDER_KEEP_SHOTS) console.log(`screenshots: ${shots}`);
  else rmSync(root, { recursive: true, force: true, maxRetries: 5 });
}
const failed = results.filter((ok) => !ok).length;
console.log(`${results.length - failed}/${results.length} passed`);
process.exit(failed ? 1 : 0);
