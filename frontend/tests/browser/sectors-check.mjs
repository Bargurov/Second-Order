// Browser check of the Sectors catalogue (/sectors), against tests/review_browser_server.py serving a new, empty folder.
// The page reads and fetches nothing: it is one card per item of the top bar's Sectors row (src/sectors.ts). It checks
// each card's name, sentence and one link; that the links enter where the row's items enter (so Companies follows its
// item, whatever its address); that no card enters a copper page; the grid at 1280, 820 and 375 px (three, two and one
// columns, never scrolling sideways); the site's type and the room around the grid; and by keyboard alone that Tab
// reaches every card's link in order with a visible focus ring and Enter opens it. Across the loads: only local
// requests, no write request and no page error. SECOND_ORDER_SECTORS_SCREENS=<folder> also saves screenshots of the
// page at 1280 and 375 px, under a watchdog; not a pass/fail check.
import { spawn } from "node:child_process";
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { createServer } from "node:net";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const repo = resolve(dirname(fileURLToPath(import.meta.url)), "../../..");
const python = process.env.SECOND_ORDER_PYTHON ?? "python";
const screens = process.env.SECOND_ORDER_SECTORS_SCREENS ? resolve(process.env.SECOND_ORDER_SECTORS_SCREENS) : undefined;
const chromePath = [process.env.SECOND_ORDER_CHROME, "C:/Program Files/Google/Chrome/Application/chrome.exe",
  "C:/Program Files (x86)/Google/Chrome/Application/chrome.exe",
  "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "/usr/bin/google-chrome", "/usr/bin/chromium",
  "/usr/bin/chromium-browser"].find((path) => path && existsSync(path));
if (!chromePath) throw new Error("Chrome was not found; set SECOND_ORDER_CHROME to its executable.");
if (!existsSync(join(repo, "frontend/dist/index.html"))) throw new Error("Build the client first: npm run build");

const sleep = (ms) => new Promise((done) => setTimeout(done, ms));
const freePort = () => new Promise((done) => {
  const server = createServer().listen(0, "127.0.0.1", () => { const { port } = server.address(); server.close(() => done(port)); });
});
const root = mkdtempSync(join(tmpdir(), "second-order-sectors-check-"));
const served = join(root, "served");
const profile = join(root, "chrome");
const children = [];
const results = [];
const check = (name, ok, detail = "") => {
  results.push(ok);
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}${detail && !ok ? `  (${detail})` : ""}`);
};

try {
  mkdirSync(served);
  const port = await freePort();
  const base = `http://127.0.0.1:${port}`;
  const server = spawn(python, [join(repo, "tests/review_browser_server.py"), "--root", served, "--port", String(port)],
    { cwd: repo, stdio: ["ignore", "inherit", "inherit"] });
  children.push(server);
  let up = false;
  for (let i = 0; i < 300 && !up; i++) {
    try { up = (await fetch(`${base}/sectors`)).ok; } catch { /* starting */ }
    if (!up) await sleep(200);
  }
  if (!up) throw new Error("The review server did not start.");

  const chrome = spawn(chromePath, ["--headless=new", "--remote-debugging-port=0", `--user-data-dir=${profile}`,
    "--no-first-run", "--disable-gpu", "--hide-scrollbars", "about:blank"], { stdio: "ignore" });
  children.push(chrome);
  let socketUrl;
  for (let i = 0; i < 150 && !socketUrl; i++) {
    try {
      const devtools = readFileSync(join(profile, "DevToolsActivePort"), "utf8").split("\n")[0].trim();
      socketUrl = (await (await fetch(`http://127.0.0.1:${devtools}/json/list`)).json())
        .find((target) => target.type === "page")?.webSocketDebuggerUrl;
    } catch { /* starting */ }
    if (!socketUrl) await sleep(200);
  }
  if (!socketUrl) throw new Error("Chrome's DevTools endpoint did not start.");
  const ws = new WebSocket(socketUrl);
  await new Promise((done) => ws.addEventListener("open", done, { once: true }));
  let counter = 0;
  const pending = new Map();
  const requests = [];
  const errors = [];
  ws.addEventListener("message", (event) => {
    const message = JSON.parse(event.data);
    if (message.id && pending.has(message.id)) {
      pending.get(message.id)(message);
      pending.delete(message.id);
    } else if (message.method === "Network.requestWillBeSent") {
      requests.push({ method: message.params.request.method, url: message.params.request.url });
    } else if (message.method === "Runtime.exceptionThrown") {
      const details = message.params.exceptionDetails;
      errors.push({ text: details.exception?.description ?? details.text, url: details.url ?? "" });
    } else if (message.method === "Log.entryAdded" && message.params.entry.level === "error") {
      errors.push({ text: message.params.entry.text, url: message.params.entry.url ?? "" });
    }
  });
  const send = (method, params = {}) => new Promise((done, fail) => {
    const id = ++counter;
    pending.set(id, (message) => message.error ? fail(new Error(message.error.message)) : done(message.result));
    ws.send(JSON.stringify({ id, method, params }));
  });
  const evaluate = async (expression) =>
    (await send("Runtime.evaluate", { expression, returnByValue: true, awaitPromise: true })).result.value;
  const waitFor = async (expression, timeout = 20000) => {
    for (const start = Date.now(); Date.now() - start < timeout; await sleep(80)) {
      if (await evaluate(expression)) return true;
    }
    return false;
  };
  await send("Page.enable"); await send("Runtime.enable"); await send("Network.enable"); await send("Log.enable");
  const size = (width, height, mobile = false) => send("Emulation.setDeviceMetricsOverride",
    { width, height, deviceScaleFactor: mobile ? 2 : 1, mobile });
  const READY = `!!document.querySelector(".site-subnav a") && !!document.querySelector("article.sectors-page h1")`;
  const load = async (path = "/sectors") => {
    await send("Page.navigate", { url: `${base}${path}` });
    const ready = await waitFor(READY);
    await sleep(200);
    return ready;
  };
  const CARDS = `[...document.querySelectorAll("article.sectors-page li.sx-card")]`;
  const sideways = () => evaluate(`document.documentElement.scrollWidth - document.documentElement.clientWidth`);
  const columns = () => evaluate(`(() => { const tops = ${CARDS}.map((c) => Math.round(c.getBoundingClientRect().top));
    return tops.filter((t) => t === tops[0]).length; })()`);
  const shoot = async (label) => {
    if (!screens) return;
    mkdirSync(screens, { recursive: true });
    try {
      const height = await evaluate(`Math.ceil(document.querySelector("article.sectors-page").getBoundingClientRect().bottom + scrollY + 24)`);
      const width = await evaluate(`document.documentElement.clientWidth`);
      const shot = await Promise.race([send("Page.captureScreenshot",
        { format: "png", captureBeyondViewport: true, clip: { x: 0, y: 0, width, height: Math.min(height, 2400), scale: 1 } }),
      sleep(20000).then(() => { throw new Error("screenshot watchdog"); })]);
      writeFileSync(join(screens, `sectors-${label}.png`), Buffer.from(shot.data, "base64"));
    } catch (error) { console.log(`NOTE  no screenshot at ${label}: ${error.message}`); }
  };

  // 1. The catalogue at 1280 px.
  await size(1280, 900);
  check("the Sectors page loads with its heading and the Sectors row", await load());
  const page = await evaluate(`(() => ({
    row: [...document.querySelectorAll(".site-subnav a")].map((a) => [a.textContent.trim(), a.getAttribute("href")]),
    cards: ${CARDS}.map((c) => ({ name: c.querySelector("h2")?.textContent ?? "", line: c.querySelector("p")?.textContent ?? "",
      links: [...c.querySelectorAll("a")].map((a) => [a.textContent.trim(), a.getAttribute("href")]),
      paragraphs: c.querySelectorAll("p").length, lists: c.querySelectorAll("ul, ol").length })),
  }))()`);
  const detail = JSON.stringify(page).slice(0, 900);
  check("one card per item of the Sectors row: Metals, Energy / Fuels, Companies",
    page.cards.length === page.row.length && page.cards.map((c) => c.name).join("|") === "Metals|Energy / Fuels|Companies", detail);
  check("each card holds a name, one sentence and exactly one link, and no list of links",
    page.cards.length > 0 && page.cards.every((c) => c.name && /^[A-Z].*\.$/.test(c.line.trim()) && c.paragraphs === 1 &&
      c.links.length === 1 && c.lists === 0), detail);
  check("each card's link enters where its item in the Sectors row enters, Companies included",
    page.cards.length === page.row.length && page.cards.every((c, i) => c.links[0]?.[1] === page.row[i][1]) &&
    page.cards[2]?.links[0]?.[1] === page.row.find(([label]) => label === "Companies")?.[1], detail);
  check("the links are told apart by their words",
    page.cards.length > 0 && new Set(page.cards.map((c) => c.links[0]?.[0])).size === page.cards.length, detail);
  check("no card enters a copper page: copper is reached from Metals",
    page.cards.every((c) => !/copper/.test(c.links[0]?.[1] ?? "")) && /copper/i.test(page.cards[0]?.line ?? ""), detail);
  check("at 1280 px the three cards share one row of the grid", await columns() === 3, String(await columns()));
  const look = await evaluate(`(() => { const s = (q, p) => getComputedStyle(document.querySelector(q))[p];
    const grid = document.querySelector("article.sectors-page .sx-grid"), header = document.querySelector("article.sectors-page header");
    const card = document.querySelector("article.sectors-page li.sx-card");
    return { name: s("article.sectors-page li.sx-card h2", "fontFamily"), line: s("article.sectors-page li.sx-card p", "fontFamily"),
      h1: s("article.sectors-page h1", "fontFamily"), gap: parseFloat(getComputedStyle(grid).columnGap),
      above: grid.getBoundingClientRect().top - header.getBoundingClientRect().bottom,
      top: document.querySelector("article.sectors-page .kicker").getBoundingClientRect().top
        - document.querySelector(".topbar").getBoundingClientRect().bottom,
      padding: parseFloat(getComputedStyle(card).paddingLeft), heights: ${CARDS}.map((c) => Math.round(c.getBoundingClientRect().height)) }; })()`);
  check("the site's type: serif names and heading, sans sentences",
    /Newsreader/.test(look.name) && /Newsreader/.test(look.h1) && /Instrument Sans/.test(look.line), JSON.stringify(look));
  check("room around the catalogue: at least 16 px under the top bar, 20 px under the header, a gap of 16 px, padding of 18 px",
    look.top >= 16 && look.above >= 20 && look.gap >= 16 && look.padding >= 18, JSON.stringify(look));
  check("the cards of a row share one height", new Set(look.heights).size === 1, JSON.stringify(look.heights));
  check("at 1280 px the page does not scroll sideways", await sideways() <= 0);
  await shoot("1280");

  // 2. Narrower widths: two columns, then one.
  await size(820, 1000);
  await load();
  check("at 820 px the grid holds two columns", await columns() === 2, String(await columns()));
  check("at 820 px the page does not scroll sideways", await sideways() <= 0);
  await size(375, 812, true);
  await load();
  const narrow = await evaluate(`(() => { const main = document.querySelector("article.sectors-page .sx-grid").getBoundingClientRect();
    return ${CARDS}.map((c) => Math.round(c.getBoundingClientRect().width - main.width)); })()`);
  check("at 375 px the grid holds one column, each card the grid's full width",
    await columns() === 1 && narrow.every((d) => d === 0), JSON.stringify(narrow));
  check("at 375 px the page does not scroll sideways", await sideways() <= 0, String(await sideways()));
  await shoot("375");

  // 3. By keyboard alone: Tab reaches each card's link in order, with a visible ring; Enter opens it.
  await size(1280, 900);
  const key = (name, code, keyCode, text) => ({ key: name, code, windowsVirtualKeyCode: keyCode, ...(text ? { text } : {}) });
  const press = async (k) => {
    await send("Input.dispatchKeyEvent", { type: "keyDown", ...k });
    await send("Input.dispatchKeyEvent", { type: "keyUp", ...k });
  };
  const TAB = key("Tab", "Tab", 9);
  const ENTER = key("Enter", "Enter", 13, "\r");
  const FOCUSED = `(() => { const a = document.activeElement; const card = a?.closest?.("li.sx-card");
    const style = a ? getComputedStyle(a) : null;
    return { card: card ? card.querySelector("h2")?.textContent ?? "" : null, href: a?.getAttribute?.("href") ?? null,
      ring: style ? style.outlineStyle !== "none" && parseFloat(style.outlineWidth) >= 2 : false,
      visible: a?.matches?.(":focus-visible") ?? false }; })()`;
  /** From a fresh load, Tab until the focus has passed every card (or 80 presses); the card links met, in order. */
  const tabThrough = async () => {
    await load();
    await evaluate(`document.activeElement?.blur(); document.body.focus(); true`);
    const met = [];
    for (let i = 0; i < 80; i++) {
      await press(TAB);
      const focused = await evaluate(FOCUSED);
      if (focused.card !== null) met.push(focused);
      else if (met.length > 0) break;
    }
    return met;
  };
  const met = await tabThrough();
  check("Tab reaches each card's link once, in the catalogue's order",
    met.map((m) => m.card).join("|") === "Metals|Energy / Fuels|Companies", JSON.stringify(met));
  check("each focused card link shows a visible focus ring", met.length === 3 && met.every((m) => m.ring && m.visible), JSON.stringify(met));
  for (const [index, name] of ["Metals", "Energy / Fuels", "Companies"].entries()) {
    await load();
    await evaluate(`document.activeElement?.blur(); document.body.focus(); true`);
    let focused = null;
    for (let i = 0; i < 80; i++) {
      await press(TAB);
      focused = await evaluate(FOCUSED);
      if (focused.card === name) break;
    }
    const href = page.cards[index]?.links[0]?.[1];
    await press(ENTER);
    const opened = await waitFor(`location.pathname === ${JSON.stringify(href ?? "")}`, 10000);
    check(`Enter on the ${name} card's link opens ${href}`, focused?.card === name && opened,
      `${JSON.stringify(focused)} -> ${await evaluate("location.pathname")}`);
  }

  const outside = requests.filter((r) => !r.url.startsWith(base) && !r.url.startsWith("data:") && !r.url.startsWith("about:"));
  check("only requests to the local server", outside.length === 0, outside.map((r) => r.url).join());
  const writes = requests.filter((r) => r.method !== "GET" && r.method !== "HEAD");
  check("the page makes no write request", writes.length === 0, writes.map((r) => r.url).join());
  // A destination page reading data this empty folder lacks may log a failed load; an exception is never ignored.
  const real = errors.filter((e) => !e.url.endsWith("/favicon.ico") && !/^Failed to load resource/.test(e.text));
  check("no page errors", real.length === 0, real.map((e) => `${e.text} @ ${e.url}`).join(" | "));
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
