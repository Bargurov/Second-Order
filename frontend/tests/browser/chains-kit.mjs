// Plumbing for the chains browser check (chains-check.mjs, and chains-reproductions.mjs, which it calls): the words and
// values both use, the step runner, the review servers with the world commands of tests/chains_browser_world.py, the
// served folder's files, and the page helpers over one headless Chrome page (metals-kit.mjs's startChrome). Nothing
// here checks the page itself.
import { spawn, spawnSync } from "node:child_process";
import { existsSync, readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { freePort, sleep } from "./metals-kit.mjs";

export const MARK = "TEST VALUE, not the owner's view: ";
export const CHAINS = ["--chains", "--simulated-feeds", "inbox", "--copper-events", "synthetic", "--company-fcx",
  "synthetic", "--metals", "synthetic"];
export const CHAIN = "refinery-runs";  // tests/test_chain_pin.py CHAIN
export const CHAIN_PATH = `/events/chains/${CHAIN}`;
export const CHAIN_TITLE = "Simulated: refinery runs and the crack";
export const LINK_IDS = ["event", "basket", "split", "run-rates", "capacity", "season", "cargo-owners",
  "fixed-carriers", "producers", "cracks-apart"];
// The fixed words of a reading that cannot be saved (frontend/src/chainWords.ts; second_order/chain_records.py).
export const NEEDS_APPROVAL = "A reading is saved against an approved version of this chain; this version has no "
  + "current approval.";
export const NO_APPROVAL = "The chain has no current approval, or it is not this one; reload to see it";
export const FIRST_JUDGMENTS = { "cargo-owners": { short_term: "holds", long_term: "not_sure" },
  "fixed-carriers": { short_term: "holds", long_term: "not_sure" } };

export const q = JSON.stringify;
export const readJson = (path) => JSON.parse(readFileSync(path, "utf8"));
export const eventPath = (id) => `/events/inbox/${encodeURIComponent(id)}`;
export const until = async (condition, timeout = 10000) => {
  for (const start = Date.now(); Date.now() - start < timeout; await sleep(50)) if (condition()) return true;
  return false;
};

/** The steps, each its own block: a step passes when every check in it passes; a check outside a step is an extra. */
export function stepRunner() {
  const outcomes = new Map();  // step number -> passed
  const extras = [];
  let current = null;
  const check = (name, ok, detail = "") => {
    if (current) current.ok = current.ok && !!ok;
    else extras.push(!!ok);
    console.log(`${ok ? "PASS" : "FAIL"}  ${name}${detail && !ok ? `  (${detail})` : ""}`);
  };
  async function step(number, title, body) {
    current = { ok: true };
    console.log(`\n-- step ${number}: ${title}`);
    try {
      await body();
    } catch (error) {
      check(`${number}. the step ran to completion`, false, error.stack ?? String(error));
    }
    outcomes.set(number, current.ok);
    current = null;
  }
  return { check, step, outcomes, extras };
}

// The served folder's files: the chain's version, the owner's chain records and the follow-ups ledger.
export const versionFile = (served) => join(served, "chains", CHAIN, "v1.json");
export const recordFolder = (served, kind) => join(served, "chain-records", kind, CHAIN);
export const chainRecords = (served, kind) => existsSync(recordFolder(served, kind))
  ? readdirSync(recordFolder(served, kind)).filter((name) => /^\d{6}\.json$/.test(name)).sort() : [];
export const lastChainRecord = (served, kind) => readJson(join(recordFolder(served, kind),
  chainRecords(served, kind).at(-1)));
const ledger = (served) => join(served, "follow-ups");
export const notes = (served) => existsSync(ledger(served))
  ? readdirSync(ledger(served)).filter((name) => /^\d{6}\.json$/.test(name)).sort() : [];
export const lastNote = (served) => readJson(join(ledger(served), notes(served).at(-1)));

/** The check's review servers (tests/review_browser_server.py), each on a free port and never 8000, every one kept in
 * `children` so the check can stop them all; `base()` is the address of the one started last. `world` makes one
 * change below a served folder by tests/chains_browser_world.py and returns what it printed. */
export function reviewServers({ repo, python, children }) {
  let base = "";
  /** A server on a free port; ready once /api/session answers (in accounts mode every other route needs one). */
  async function start(served, options) {
    const port = await freePort();
    if (port === 8000) throw new Error("port 8000 belongs to the owner's server");
    const server = spawn(python, [join(repo, "tests/review_browser_server.py"), "--root", served, "--port",
      String(port), ...options], { cwd: repo, stdio: ["ignore", "inherit", "inherit"] });
    children.push(server);
    base = `http://127.0.0.1:${port}`;
    for (let i = 0; i < 300; i++) {
      try { if ((await fetch(`${base}/api/session`)).status < 500) return server; } catch { await sleep(200); }
    }
    throw new Error("The review server did not start.");
  }
  const stop = (server) => new Promise((done) => {
    if (server.exitCode !== null) return done();
    server.once("exit", () => done());
    server.kill();
  });
  const world = (served, command, ...args) => {
    const run = spawnSync(python, [join(repo, "tests/chains_browser_world.py"), command, "--root", served, ...args],
      { cwd: repo, encoding: "utf8" });
    if (run.status !== 0) throw new Error(`chains_browser_world.py ${command} failed: ${run.stderr}`);
    return run.stdout.trim();
  };
  return { start, stop, world, base: () => base };
}

/** The page helpers over one Chrome page (startChrome's `browser`), each against the address `base()` gives. Leaving a
 * page with typed words answers its dialog; every request the Fetch domain holds is kept for `nextPaused`. */
export function pageKit(browser, base) {
  const { send, evaluate, waitFor, requests } = browser;
  const setValue = (selector, value) => evaluate(`(() => {
    const element = document.querySelector(${q(selector)});
    if (!element) return false;
    const prototype = element instanceof HTMLTextAreaElement ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
    Object.getOwnPropertyDescriptor(prototype, "value").set.call(element, ${q(value)});
    element.dispatchEvent(new Event("input", { bubbles: true }));
    element.dispatchEvent(new Event("change", { bubbles: true }));
    return true;
  })()`);
  const click = (selector) => evaluate(`(() => { const found = document.querySelector(${q(selector)});
    if (found) found.click(); return !!found; })()`);
  const text = (selector) => evaluate(`document.querySelector(${q(selector)})?.textContent ?? ""`);
  const texts = (selector) => evaluate(`[...document.querySelectorAll(${q(selector)})].map((e) => e.textContent)`);
  const count = (selector) => evaluate(`document.querySelectorAll(${q(selector)}).length`);

  const paused = [];
  browser.on((message) => {
    if (message.method === "Fetch.requestPaused") {
      paused.push(message.params);
    } else if (message.method === "Page.javascriptDialogOpening") {
      void send("Page.handleJavaScriptDialog", { accept: true });  // Leaving a page with typed words.
    }
  });
  const nextPaused = async (part) => {
    const found = await until(() => paused.some((item) => item.request.url.includes(part)));
    return found ? paused.splice(paused.findIndex((item) => item.request.url.includes(part)), 1)[0] : null;
  };
  const since = (mark, method, part) => requests.slice(mark)
    .filter((request) => request.method === method && request.url.includes(part)).length;
  const open = async (path) => {
    await send("Page.navigate", { url: base() + path });
    await waitFor("document.readyState === 'complete'");
  };
  const blank = async () => {  // No page holds a file open while the check changes one below the folder.
    await send("Page.navigate", { url: "about:blank" });
    await waitFor("location.href === 'about:blank'");
    await sleep(200);
  };
  const json = async (path) => (await fetch(base() + path)).json();
  const pagePost = (path, header, body) => evaluate(`fetch(${q(path)}, { method: "POST",
    headers: { "Content-Type": "application/json", ${q(header)}: "1" }, body: ${q(JSON.stringify(body))} })
    .then(async (r) => ({ status: r.status, body: await r.json().catch(() => null) }))`);

  // The pages.
  const chainsReady = `!!document.querySelector('[data-page="chains"]')`;
  const chainReady = `document.querySelector('[data-page="chain"]')?.dataset.chain === ${q(CHAIN)} &&
    !!document.querySelector("[data-links]") && !!document.querySelector('#follow-up [data-follow-up-block] [data-thread]')`;
  const openChain = async () => {
    await open(CHAIN_PATH);
    return waitFor(chainReady, 15000);
  };
  // The Events home (/), which holds My tracking and the data status the Desk held.
  const deskReady = `!!document.querySelector('[data-page="home"] #desk-status')`;
  const openDesk = async () => {
    await open("/");
    return waitFor(deskReady, 15000);
  };
  const block = "[data-follow-up-block]";
  const noteForm = '[data-form="note"]';
  const openEvent = async (id) => {
    await open(`${eventPath(id)}#follow-up`);
    return waitFor(`!!document.querySelector('${block} [data-thread]') && !!document.querySelector('${noteForm}') &&
      ["none", "some"].includes(document.querySelector('#chain-analysis [data-entry-chains]')?.dataset.entryChains)`, 15000);
  };
  const saveNote = async (within, { note, question = "", expectation = "", checkBy = "" }) => {
    const before = await count(`${within} ${block} li[data-record]`);
    await setValue(`${within} ${noteForm} [data-field="text"]`, note);
    await setValue(`${within} ${noteForm} [data-field="question"]`, question);
    await setValue(`${within} ${noteForm} [data-field="expectation"]`, expectation);
    await setValue(`${within} ${noteForm} [data-field="check-by"]`, checkBy);
    await click(`${within} ${noteForm} button[type=submit]`);
    return waitFor(`document.querySelectorAll('${within} ${block} li[data-record]').length === ${before + 1}`, 15000);
  };
  const threadRow = (entry) => `li[data-thread="event:${entry}"]`;
  const chainMarks = (entry) => texts(`${threadRow(entry)} [data-chain-of="${CHAIN}"] [data-chain-mark]`);
  const generalRows = () => evaluate(`[...document.querySelectorAll('li[data-waiting="chain"]')]
    .filter((li) => li.querySelector(".desk-title a")?.getAttribute("href") === ${q(CHAIN_PATH)})
    .map((li) => ({ title: li.querySelector(".desk-title").textContent, waiting: li.querySelector(".desk-line").textContent }))`);
  const pick = (exposure, horizon, judgment) =>
    click(`[data-form="reading"] input[name="${exposure}:${horizon}"][data-judgment="${judgment}"]`);
  const picks = () => evaluate(`Object.fromEntries([...document.querySelectorAll('[data-form="reading"] [data-exposure]')]
    .map((section) => [section.dataset.exposure, Object.fromEntries(["short_term", "long_term"].map((horizon) =>
      [horizon, section.querySelector('input[name="' + section.dataset.exposure + ':' + horizon + '"]:checked')?.value ?? null]))]))`);
  const choose = async (judgments) => {
    for (const [exposure, pair] of Object.entries(judgments)) {
      for (const [horizon, judgment] of Object.entries(pair)) await pick(exposure, horizon, judgment);
    }
  };
  const lineInput = "[data-form=\"reading\"] [data-reading-line-input]";
  const sideOf = (link, side) => evaluate(`(() => { const box = document.querySelector('li[data-link="${link}"] [data-side="${side}"]');
    return box ? { heading: box.querySelector(".ch-h").textContent, figure: box.querySelector("[data-figure]")?.textContent ?? null,
      withheld: box.querySelector("[data-withheld]")?.textContent ?? null } : null; })()`);
  return { setValue, click, text, texts, count, nextPaused, since, open, blank, json, pagePost, chainsReady,
    chainReady, openChain, deskReady, openDesk, block, noteForm, openEvent, saveNote, threadRow, chainMarks,
    generalRows, pick, picks, choose, lineInput, sideOf };
}
