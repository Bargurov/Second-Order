// Browser check of the copper decision sheet (/theses/copper/decision, decision-sheet-0.1), against
// tests/review_browser_server.py serving the SYNTHETIC event-chain world with the synthetic copper thesis version 2 and
// magnitudes version 1, both drafts (--decision-sheet synthetic). Nothing here reads data/. It checks:
// - at 1280x800: the page shows "AI-prepared draft · not reviewed", the thesis and magnitudes versions as drafts and
//   the magnitudes SHA-256 shortened to 12 characters; the Grasberg sentence and "Loss not computed" with every example
//   the reply serves; the two reading columns side by side (equal top); "No stance is recorded on this sheet." and no
//   input, textarea, select or button anywhere on the sheet outside the site's own navigation;
// - on a 375x667 phone: the reading columns stack, the watch list is a stacked list, and nothing scrolls sideways
//   (document.documentElement.scrollWidth <= 375);
// - from the copper thesis page, the "Decision sheet" link leads to /theses/copper/decision;
// - reads write nothing below the served root's theses; only GET requests, to the local server only; no page errors.
// Screenshots (viewport-sized, scrolled) go to SECOND_ORDER_SHOTS, or a temporary folder that is printed.
//
//   cd frontend; npm run build; node tests/browser/decision-sheet-check.mjs
import { spawn } from "node:child_process";
import { createHash } from "node:crypto";
import { existsSync, mkdirSync, mkdtempSync, readFileSync, readdirSync, rmSync, statSync, writeFileSync } from "node:fs";
import { createServer } from "node:net";
import { tmpdir } from "node:os";
import { dirname, join, relative, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const repo = resolve(dirname(fileURLToPath(import.meta.url)), "../../..");
const python = process.env.SECOND_ORDER_PYTHON ?? "python";
const chromePath = [process.env.SECOND_ORDER_CHROME, "C:/Program Files/Google/Chrome/Application/chrome.exe",
  "C:/Program Files (x86)/Google/Chrome/Application/chrome.exe",
  "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "/usr/bin/google-chrome", "/usr/bin/chromium"]
  .find((path) => path && existsSync(path));
if (!chromePath) throw new Error("Chrome was not found; set SECOND_ORDER_CHROME to its executable.");
if (!existsSync(join(repo, "frontend/dist/index.html"))) throw new Error("Build the client first: npm run build");

const NO_STANCE = "No stance is recorded on this sheet.";
const DRAFT = "AI-prepared draft · not reviewed";
const PHONE = { width: 375, height: 667 };

const sleep = (ms) => new Promise((done) => setTimeout(done, ms));
const freePort = () => new Promise((done) => {
  const server = createServer().listen(0, "127.0.0.1", () => { const { port } = server.address(); server.close(() => done(port)); });
});
const root = mkdtempSync(join(tmpdir(), "second-order-decision-sheet-check-"));
const served = join(root, "served");
const profile = join(root, "chrome");
const shots = process.env.SECOND_ORDER_SHOTS ?? join(root, "shots");
mkdirSync(shots, { recursive: true });
const children = [];
const results = [];
const check = (name, ok, detail = "") => {
  results.push(ok);
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}${detail && !ok ? `  (${detail})` : ""}`);
};
const tree = (folder) => {
  const found = {};
  const walk = (path) => {
    for (const name of readdirSync(path)) {
      const full = join(path, name);
      if (statSync(full).isDirectory()) walk(full);
      else found[relative(folder, full).replaceAll("\\", "/")] = createHash("sha256").update(readFileSync(full)).digest("hex");
    }
  };
  walk(folder);
  return found;
};
const squash = (value) => value.replace(/\s+/g, " ").trim();

try {
  mkdirSync(served);
  const port = await freePort();
  const base = `http://127.0.0.1:${port}`;
  const server = spawn(python, [join(repo, "tests/review_browser_server.py"), "--root", served, "--port", String(port),
    "--company-fcx", "synthetic", "--metals", "synthetic", "--copper-events", "synthetic", "--decision-sheet", "synthetic"],
  { cwd: repo, stdio: ["ignore", "inherit", "inherit"] });
  children.push(server);
  let up = false;
  for (let i = 0; i < 300 && !up; i++) {
    try { up = (await fetch(`${base}/api/theses`)).ok; } catch { /* starting */ }
    if (!up) await sleep(200);
  }
  if (!up) throw new Error("The review server did not start.");
  const reply = await (await fetch(`${base}/api/theses/copper/decision-sheet`)).json();
  check("the reply is decision-sheet-0.1 on thesis version 2 and magnitudes version 1, both drafts",
    reply.view_version === "decision-sheet-0.1" && reply.thesis?.version === 2 && reply.thesis.draft === true
    && reply.magnitudes?.state === "available" && reply.magnitudes.version === 1 && reply.magnitudes.draft === true,
    JSON.stringify({ thesis: reply.thesis, magnitudes: reply.magnitudes }));
  const thesesBefore = tree(join(served, "theses"));

  const chrome = spawn(chromePath, ["--headless=new", "--remote-debugging-port=0", `--user-data-dir=${profile}`,
    "--no-first-run", "--disable-gpu", "about:blank"], { stdio: "ignore" });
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
      errors.push(message.params.exceptionDetails.exception?.description ?? message.params.exceptionDetails.text);
    } else if (message.method === "Log.entryAdded" && message.params.entry.level === "error") {
      errors.push(`${message.params.entry.text} (${message.params.entry.url ?? ""})`);
    }
  });
  const send = (method, params = {}) => new Promise((done, fail) => {
    const id = ++counter;
    const timer = setTimeout(() => fail(new Error(`${method} timed out`)), 30000);
    pending.set(id, (message) => { clearTimeout(timer); message.error ? fail(new Error(message.error.message)) : done(message.result); });
    ws.send(JSON.stringify({ id, method, params }));
  });
  const evaluate = async (expression) =>
    (await send("Runtime.evaluate", { expression, returnByValue: true, awaitPromise: true })).result.value;
  const waitFor = async (expression, timeout = 30000) => {
    for (const start = Date.now(); Date.now() - start < timeout; await sleep(80)) if (await evaluate(expression)) return true;
    return false;
  };
  const q = JSON.stringify;
  const SHEET = `document.querySelector('article[data-page="copper-decision"]')`;
  const openSheet = async () => {
    await send("Page.navigate", { url: `${base}/theses/copper/decision` });
    return waitFor(`!!${SHEET}?.querySelector("[data-stance]")`);
  };
  const shoot = async (name, selector) => {
    if (selector) await evaluate(`document.querySelector(${q(selector)})?.scrollIntoView({ block: "start" })`);
    else await evaluate("window.scrollTo(0, 0)");
    await sleep(250);
    const shot = await send("Page.captureScreenshot", { format: "png" });
    writeFileSync(join(shots, `${name}.png`), Buffer.from(shot.data, "base64"));
  };
  const columns = () => evaluate(`[...document.querySelectorAll(".ds-readings > .ds-reading")].map((el) => {
    const box = el.getBoundingClientRect();
    return { top: Math.round(box.top), bottom: Math.round(box.bottom), left: Math.round(box.left), width: Math.round(box.width) };
  })`);
  await send("Page.enable"); await send("Runtime.enable"); await send("Network.enable"); await send("Log.enable");

  // 1. A wide screen.
  await send("Emulation.setDeviceMetricsOverride", { width: 1280, height: 800, deviceScaleFactor: 1, mobile: false });
  check("/theses/copper/decision opens the sheet", await openSheet());
  const text = squash(await evaluate(`${SHEET}.innerText`));
  const header = squash(await evaluate(`${SHEET}.querySelector("header").textContent`));
  check("the header says AI-prepared draft, not reviewed, with the thesis and magnitudes versions as drafts",
    header.includes(DRAFT) && header.includes("Thesis version 2 (draft)") && header.includes("Magnitudes version 1 (draft)"),
    header);
  check("the page shows the latest retained price and the watch list", text.includes("Latest retained price")
    && text.includes("Watch list"));
  check("the magnitudes SHA-256 is shown shortened to 12 characters",
    await evaluate(`${SHEET}.querySelector(".ds-facts code")?.textContent`) === reply.magnitudes.sha256.slice(0, 12));
  const grasberg = squash(await evaluate(`${SHEET}.querySelector('[data-section="grasberg"]').innerText`));
  check("the Grasberg sentence is shown", reply.grasberg.sentence.text !== null
    && grasberg.includes(squash(reply.grasberg.sentence.text)), reply.grasberg.sentence.text ?? reply.grasberg.sentence.problem);
  const examples = reply.grasberg.loss.examples.map((item) => item.text);
  check("\"Loss not computed\" is shown with every example the reply serves",
    grasberg.includes("Loss not computed") && examples.length > 0
    && examples.every((example) => example !== null && grasberg.includes(squash(example))), JSON.stringify(examples));
  const lossCount = grasberg.split("Loss not computed").length - 1;
  check("the Grasberg section says \"Loss not computed\" once", lossCount === 1, `${lossCount} times`);
  check("the method note sits under a closed <details> labelled Method note",
    await evaluate(`(() => { const d = ${SHEET}.querySelector("details.ds-method");
      return !!d && !d.open && d.querySelector("summary")?.textContent === "Method note"; })()`));
  const wide = await columns();
  check("the two reading columns sit side by side", wide.length === 2 && wide[0].top === wide[1].top
    && wide[1].left > wide[0].left + wide[0].width - 1, JSON.stringify(wide));
  check("the stance section shows only the fixed line", squash(await evaluate(
    `${SHEET}.querySelector('[data-section="stance"]').innerText`)) === `My stance ${NO_STANCE}`);
  check("no input, textarea, select or button on the sheet outside the site's navigation", await evaluate(
    `[...${SHEET}.querySelectorAll("input, textarea, select, button")].filter((el) => !el.closest("nav")).length`) === 0);
  check("the watch list is a table on a wide screen", reply.watch.length > 0 && await evaluate(
    `getComputedStyle(document.querySelector("table.ds-watch")).display`) === "table"
    && await evaluate(`document.querySelectorAll("table.ds-watch tbody tr").length`) === reply.watch.length);
  check("no sideways scrolling on a wide screen", await evaluate("document.documentElement.scrollWidth") <= 1280);
  await shoot("wide-header");
  await shoot("wide-readings", '[data-section="readings"]');
  await shoot("wide-grasberg", '[data-section="grasberg"]');
  await shoot("wide-watch", '[data-section="watch"]');

  // 2. A 375x667 phone.
  await send("Emulation.setDeviceMetricsOverride", { ...PHONE, deviceScaleFactor: 2, mobile: true });
  check("the sheet opens on a 375x667 phone", await openSheet());
  await sleep(300);
  const phone = await columns();
  check("on a phone the reading columns stack", phone.length === 2 && phone[1].top >= phone[0].bottom
    && phone[0].left === phone[1].left, JSON.stringify(phone));
  check("on a phone the watch list is a stacked list", await evaluate(
    `getComputedStyle(document.querySelector("table.ds-watch tbody tr")).display`) === "block");
  const scroll = await evaluate("document.documentElement.scrollWidth");
  check("on a phone nothing scrolls sideways (scrollWidth <= 375)", scroll <= PHONE.width, String(scroll));
  const overflowing = await evaluate(`[...${SHEET}.querySelectorAll("*")]
    .filter((el) => el.getBoundingClientRect().right > ${PHONE.width} + 0.5).map((el) => el.className || el.tagName).slice(0, 5)`);
  check("on a phone no element of the sheet reaches past the right edge", overflowing.length === 0, JSON.stringify(overflowing));
  await shoot("phone-header");
  await shoot("phone-readings", '[data-section="readings"]');
  await shoot("phone-grasberg", '[data-section="grasberg"]');
  await shoot("phone-watch", '[data-section="watch"]');
  await shoot("phone-stance", '[data-section="stance"]');
  await send("Emulation.setDeviceMetricsOverride", { width: 1280, height: 800, deviceScaleFactor: 1, mobile: false });

  // 3. From the copper thesis page.
  await send("Page.navigate", { url: `${base}/theses/copper` });
  const linked = await waitFor(`!!document.querySelector('a[href="/theses/copper/decision"]')`);
  check("the copper thesis page links to the decision sheet", linked && (await evaluate(
    `document.querySelector('a[href="/theses/copper/decision"]').textContent`)).startsWith("Decision sheet"));
  await evaluate(`document.querySelector('a[href="/theses/copper/decision"]').click()`);
  check("the link leads to /theses/copper/decision and the sheet", await waitFor(`!!${SHEET}?.querySelector("[data-stance]")`)
    && await evaluate("location.pathname") === "/theses/copper/decision");

  check("reads write nothing below the served theses", JSON.stringify(tree(join(served, "theses"))) === JSON.stringify(thesesBefore));
  const outside = requests.filter((r) => !r.url.startsWith(base) && !r.url.startsWith("data:"));
  check("only GET requests, to the local server only", requests.every((r) => r.method === "GET") &&
    outside.length === 0, JSON.stringify([...outside, ...requests.filter((r) => r.method !== "GET")].slice(0, 3)));
  check("no page errors", errors.length === 0, errors.slice(0, 3).join(" | "));
  console.log(`Screenshots: ${shots}`);
} catch (error) {
  check("the check ran to the end", false, error.stack ?? String(error));
} finally {
  for (const child of children) child.kill();
  await sleep(300);
  try { rmSync(join(root, "chrome"), { recursive: true, force: true }); } catch { /* Chrome may hold it briefly */ }
}
const passed = results.filter(Boolean).length;
console.log(`${passed === results.length ? "PASS" : "FAIL"}  decision-sheet check: ${passed} of ${results.length} checks passed`);
process.exit(results.every(Boolean) ? 0 : 1);
